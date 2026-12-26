"""Account-scoped planner API using the existing study_tasks and subjects tables."""
from datetime import date, time, timedelta

from flask import jsonify, request
from explore_ai import StudyError, ai_service, array, number, object_value, text
from learning_api import COURSES
from streak import record_activity


PRIORITIES = ('Low', 'Medium', 'High')
# Older subject rows named differently from the course catalog.
SUBJECT_ALIASES = {'internet-technologies': ('Internet Technology',)}


def catalog_courses():
    return sorted(COURSES.items(), key=lambda item: (item[1].get('semester') or 99, item[1]['title']))


def course_names(course_id, course):
    return [name.casefold() for name in (course['title'], *SUBJECT_ALIASES.get(course_id, ()))]


def sync_course_subjects(query):
    """Add a subjects row for each My Learning course that has none. Existing rows are never changed."""
    known = {row['name'].strip().casefold() for row in query('SELECT subject_name AS name FROM subjects', all_rows=True)}
    for course_id, course in catalog_courses():
        if not known.intersection(course_names(course_id, course)):
            query('INSERT INTO subjects (subject_name,semester) VALUES (?,?)', (course['title'], course.get('semester')))


def register_study_routes(app, connection, query, current_user, error):
    generate = ai_service(app)

    def course_catalog():
        """Courses offered in the planner, plus a map from every subject row to its course (id, name)."""
        rows = query('SELECT subject_id AS id,subject_name AS name,semester FROM subjects ORDER BY subject_id', all_rows=True)
        by_name = {}
        for row in rows:
            by_name.setdefault(row['name'].strip().casefold(), []).append(row)
        courses, owner = [], {}
        for course_id, course in catalog_courses():
            matches = [row for name in course_names(course_id, course) for row in by_name.pop(name, [])]
            if not matches:
                continue
            main = min(row['id'] for row in matches)
            courses.append(dict(id=main, name=course['title'], semester=course.get('semester')))
            owner.update({row['id']: (main, course['title']) for row in matches})
        by_name.pop('general study', [])  # Shown as the planner's own "General Study" choice.
        for group in by_name.values():  # Subjects outside the catalog stay selectable, once each.
            main = min(group, key=lambda row: row['id'])
            courses.append(dict(id=main['id'], name=main['name'].strip(), semester=main['semester']))
            owner.update({row['id']: (main['id'], main['name'].strip()) for row in group})
        return courses, owner

    def subjects():
        return course_catalog()[0]

    def time_text(value):
        # MySQL TIME is returned as timedelta, DATE as date; SQLite uses strings.
        if isinstance(value, timedelta):
            seconds = int(value.total_seconds())
            return f'{seconds // 3600:02d}:{seconds % 3600 // 60:02d}'
        return str(value)[:5]

    def tasks(user_id):
        rows = query('''SELECT t.task_id,t.task_title,t.subject_id,s.subject_name,t.scheduled_date,
            t.scheduled_time,t.duration_minutes,t.status,t.priority FROM study_tasks t
            LEFT JOIN subjects s ON s.subject_id=t.subject_id
            WHERE t.user_id=? ORDER BY t.scheduled_date,t.scheduled_time,t.task_id''', (user_id,), all_rows=True)
        owner = course_catalog()[1]
        # Duplicate or renamed subject rows are reported as the course they belong to.
        course = lambda row: owner.get(row['subject_id'], (None, 'General Study')) if row['subject_id'] else (None, 'General Study')
        return [dict(id=str(row['task_id']), title=row['task_title'], subjectId=course(row)[0],
                     subject=course(row)[1], date=str(row['scheduled_date']),
                     time=time_text(row['scheduled_time']), minutes=row['duration_minutes'] or 30,
                     done=row['status'] == 'Completed', priority=row['priority'] or 'Medium') for row in rows]

    def task_id(value):
        if not isinstance(value, str) or not value.isascii() or not value.isdecimal() or not 0 < int(value) <= 2147483647:
            raise ValueError('Invalid task ID.')
        return value

    def validate_task(item, available):
        if not isinstance(item, dict):
            raise ValueError('Invalid task.')
        title = item.get('title')
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 150:
            raise ValueError('Task names must contain 1-150 characters.')
        scheduled_date, scheduled_time = item.get('date'), item.get('time', '09:00')
        try:
            if not isinstance(scheduled_date, str) or len(scheduled_date) != 10:
                raise ValueError()
            if date.fromisoformat(scheduled_date).isoformat() != scheduled_date:
                raise ValueError()
            if not isinstance(scheduled_time, str) or len(scheduled_time) != 5:
                raise ValueError()
            time.fromisoformat(scheduled_time)
        except (ValueError, TypeError):
            raise ValueError('Enter a valid date and start time.') from None
        minutes, done = item.get('minutes', 30), item.get('done', False)
        if type(minutes) is not int or not 5 <= minutes <= 480 or minutes % 5:
            raise ValueError('Duration must be 5-480 minutes, in steps of 5.')
        if type(done) is not bool:
            raise ValueError('Task completion must be true or false.')
        priority = item.get('priority', 'Medium')
        if priority not in PRIORITIES:
            raise ValueError('Choose a valid priority.')
        subject_id = item.get('subjectId')
        if subject_id is not None:
            if type(subject_id) is not int or subject_id not in {row['id'] for row in available}:
                raise ValueError('Choose an available subject.')
        elif item.get('subject'):
            # Old browser tasks/exam plans may use a name instead of an ID.
            subject_id = next((row['id'] for row in available if row['name'] == item['subject']), None)
            if subject_id is None and item['subject'] != 'General Study':
                # Retain the subject in the title if it is absent from the catalog.
                prefix = str(item['subject']) + ': '
                if not title.startswith(prefix):
                    title = prefix + title
                if len(title.strip()) > 150:
                    raise ValueError('Task name including the original subject exceeds 150 characters. Shorten it before importing.')
        return dict(title=title.strip(), subjectId=subject_id, date=scheduled_date,
                    time=scheduled_time, minutes=minutes, done=done, priority=priority)

    @app.post('/api/study/plan')
    def suggest_plan():
        user = current_user()
        if not user:
            return error('Sign in to build a study plan.', 401)
        try:
            data = object_value(request.get_json(silent=True))
            goal = text(data.get('goal'), 300)
            budget = number(data.get('minutes'), 15, 240)
            if budget % 5:
                return error('Use five-minute increments.')

            def validate(result):
                tasks = []
                for item in array(result.get('tasks'), 1, 5):
                    item = object_value(item)
                    minutes = number(item.get('minutes'), 5, budget)
                    priority = item.get('priority')
                    if minutes % 5 or priority not in PRIORITIES:
                        raise ValueError('Invalid time or priority')
                    tasks.append(dict(title=text(item.get('title'), 150), minutes=minutes, priority=priority))
                if sum(item['minutes'] for item in tasks) > budget:
                    raise ValueError('Plan exceeds the time budget')
                return tasks

            plan = generate(user['id'],
                            'Build one focused study session using at most the time budget. Return '
                            '{"tasks":[{"title":"specific action up to 150 characters","minutes":15,"priority":"Medium"}]}. '
                            'Use 1 to 5 tasks, times in 5-minute increments, and Low, Medium, or High priority.',
                            {'goal': goal, 'minutes': budget}, validate)
        except StudyError as exc:
            return error(str(exc), exc.status)
        return jsonify(tasks=plan)

    @app.get('/api/study/tasks')
    def list_tasks():
        user = current_user()
        if not user:
            return error('Sign in to load your study tasks.', 401)
        return jsonify(tasks=tasks(user['id']), subjects=subjects())

    @app.post('/api/study/tasks/save')
    def save_tasks():
        user = current_user()
        if not user:
            return error('Sign in to save your study tasks.', 401)
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return error('Invalid task changes.')
        creates, updates, deletes = data.get('create', []), data.get('update', []), data.get('delete', [])
        importing = data.get('import', False)
        if any(not isinstance(items, list) for items in (creates, updates, deletes)) or type(importing) is not bool:
            return error('Invalid task changes.')
        if not 1 <= len(creates) + len(updates) + len(deletes) <= 50:
            return error('Save between 1 and 50 task changes at a time.')
        try:
            available = subjects()
            creates = [validate_task(item, available) for item in creates]
            changes = []
            for item in updates:
                if (not isinstance(item, dict) or not ('edit' in item or 'done' in item)
                        or ('done' in item and type(item['done']) is not bool)):
                    raise ValueError('Task completion must be true or false.')
                edit = validate_task(item['edit'], available) if 'edit' in item else None
                changes.append((task_id(item.get('id')), item.get('done'), edit))
            deletes = [task_id(value) for value in deletes]
            ids = [item[0] for item in changes] + deletes
            if len(set(ids)) != len(ids):
                raise ValueError('A task can only be changed once per request.')
        except ValueError as exc:
            return error(str(exc))

        # Serialize per-account writes so concurrent imports cannot duplicate rows.
        if app.config['DB_DRIVER'] == 'sqlite':
            connection().execute('BEGIN IMMEDIATE')
        else:
            # End the read-only authentication snapshot before taking the lock.
            connection().commit()
            query('SELECT user_id FROM users WHERE user_id=? FOR UPDATE', (user['id'],), one=True)
        existing = tasks(user['id'])
        owned = {item['id'] for item in existing}
        if any(value not in owned for value in ids):
            return error('Task not found for your account.', 404)

        def fingerprint(item):
            return tuple(item[key] for key in ('title', 'subjectId', 'date', 'time', 'minutes'))

        known = {fingerprint(item) for item in existing}
        inserted, skipped = 0, 0
        for item in creates:
            marker = fingerprint(item)
            if importing and marker in known:
                skipped += 1
                continue
            query('''INSERT INTO study_tasks (user_id,subject_id,task_title,scheduled_date,
                scheduled_time,duration_minutes,status,priority) VALUES (?,?,?,?,?,?,?,?)''',
                (user['id'], item['subjectId'], item['title'], item['date'], item['time'],
                 item['minutes'], 'Completed' if item['done'] else 'Pending', item['priority']))
            known.add(marker)
            inserted += 1
        for value, done, edit in changes:
            if edit:
                query('''UPDATE study_tasks SET task_title=?,subject_id=?,scheduled_date=?,scheduled_time=?,
                      duration_minutes=?,priority=? WHERE task_id=? AND user_id=?''',
                      (edit['title'], edit['subjectId'], edit['date'], edit['time'], edit['minutes'], edit['priority'],
                       value, user['id']))
            if done is not None:
                query('UPDATE study_tasks SET status=? WHERE task_id=? AND user_id=?',
                      ('Completed' if done else 'Pending', value, user['id']))
        for value in deletes:
            query('DELETE FROM study_tasks WHERE task_id=? AND user_id=?', (value, user['id']))
        if (not importing and any(item['done'] for item in creates)) or any(done is True for _, done, _ in changes):
            record_activity(query, user['id'])
        result = tasks(user['id'])
        connection().commit()
        return jsonify(tasks=result, inserted=inserted, skipped=skipped)
