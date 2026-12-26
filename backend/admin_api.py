"""Admin panel: overview numbers, student accounts, exam content, saved AI lessons and announcements.

Admins sign in on the normal login page. An account becomes an admin only through make_admin.py on the server,
and every admin route checks the role again, so hiding the menu is never the only protection.
"""

from datetime import date, datetime, timedelta
import json
import re
import secrets
import time

from flask import jsonify, request

from learning_api import COURSES, SYLLABUS
from study_api import catalog_courses, course_names

DAY_MS = 24 * 60 * 60 * 1000
PAGE_SIZE = 20
MARKS = (2, 5, 10)
IMPORTANCE = ('High', 'Medium', 'Low')
# How to answer a question of each mark value; shown to students under admin-added questions.
MARK_GUIDANCE = {
    2: 'Write a definition and one key point in two to four sentences (about 30-60 words).',
    5: 'Write a definition, then 4 or 5 key points with one example (about 80-130 words).',
    10: 'Write a short introduction, the main points under headings, an example or diagram, and a one-line '
    'conclusion (about 150-250 words).',
}
NAME = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')


def now_ms():
    return time.time_ns() // 1_000_000


def initialize_admin(query, uid, sqlite):
    query(
        f"""CREATE TABLE IF NOT EXISTS orenza_user_access (
        user_id INT PRIMARY KEY, is_admin INT NOT NULL DEFAULT 0, blocked INT NOT NULL DEFAULT 0,
        updated_ms BIGINT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users({uid}) ON DELETE CASCADE
    )"""
    )
    query(
        """CREATE TABLE IF NOT EXISTS orenza_announcements (
        announcement_id VARCHAR(32) PRIMARY KEY, title VARCHAR(120) NOT NULL, body TEXT NOT NULL,
        created_ms BIGINT NOT NULL, updated_ms BIGINT NOT NULL
    )"""
    )
    # Exam content reuses the existing questions and model_papers tables of the MySQL schema.
    # They are created here only for a fresh SQLite development database.
    if sqlite:
        query(
            """CREATE TABLE IF NOT EXISTS questions (
            question_id INTEGER PRIMARY KEY, subject_id INT NOT NULL REFERENCES subjects(subject_id),
            chapter_name VARCHAR(150), question_text TEXT NOT NULL, marks INT, importance VARCHAR(20))"""
        )
        query(
            """CREATE TABLE IF NOT EXISTS model_papers (
            paper_id INTEGER PRIMARY KEY, subject_id INT NOT NULL REFERENCES subjects(subject_id),
            paper_year INT, paper_title VARCHAR(150), content TEXT)"""
        )


def access(query, user_id):
    row = query(
        'SELECT is_admin,blocked FROM orenza_user_access WHERE user_id=?', (user_id,), one=True
    )
    return dict(admin=bool(row and row['is_admin']), blocked=bool(row and row['blocked']))


def set_access(query, user_id, **changes):
    row = query(
        'SELECT is_admin,blocked FROM orenza_user_access WHERE user_id=?', (user_id,), one=True
    )
    values = dict(is_admin=row['is_admin'] if row else 0, blocked=row['blocked'] if row else 0)
    values.update({key: int(bool(value)) for key, value in changes.items()})
    if row:
        query(
            'UPDATE orenza_user_access SET is_admin=?,blocked=?,updated_ms=? WHERE user_id=?',
            (values['is_admin'], values['blocked'], now_ms(), user_id),
        )
    else:
        query(
            'INSERT INTO orenza_user_access (user_id,is_admin,blocked,updated_ms) VALUES (?,?,?,?)',
            (user_id, values['is_admin'], values['blocked'], now_ms()),
        )


def course_subjects(query):
    """Each course id with its subject row ids, smallest first (older databases can hold several rows per course)."""
    by_name = {}
    for row in query(
        'SELECT subject_id AS id,subject_name AS name FROM subjects ORDER BY subject_id',
        all_rows=True,
    ):
        by_name.setdefault(row['name'].strip().casefold(), []).append(row['id'])
    mapping = {}
    for course_id, course in catalog_courses():
        ids = sorted(
            identifier
            for name in course_names(course_id, course)
            for identifier in by_name.get(name, [])
        )
        if ids:
            mapping[course_id] = ids
    return mapping


def placeholders(values):
    return ','.join('?' * len(values))


def exam_rows(query, subject_ids):
    """Admin-managed important questions and model papers for one course's subject rows."""
    if not subject_ids:
        return [], []
    questions = query(
        f'SELECT question_id AS id,chapter_name AS chapter,question_text AS question,marks,importance '
        f'FROM questions WHERE subject_id IN ({placeholders(subject_ids)}) ORDER BY question_id',
        tuple(subject_ids),
        all_rows=True,
    )
    papers = query(
        f'SELECT paper_id AS id,paper_year AS year,paper_title AS title,content FROM model_papers '
        f'WHERE subject_id IN ({placeholders(subject_ids)}) ORDER BY paper_year DESC,paper_id DESC',
        tuple(subject_ids),
        all_rows=True,
    )
    return questions, papers


def exam_materials(query):
    """Admin content for the student Exam Preparation page, keyed by course title. Papers without content are left out."""
    materials = {}
    for course_id, ids in course_subjects(query).items():
        questions, papers = exam_rows(query, ids)
        papers = [paper for paper in papers if (paper['content'] or '').strip()]
        if questions or papers:
            materials[COURSES[course_id]['title']] = dict(
                questions=[
                    dict(item, guidance=MARK_GUIDANCE.get(item['marks'], MARK_GUIDANCE[5]))
                    for item in questions
                ],
                papers=papers,
            )
    return materials


def as_date(value):
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)[:10] if value else None


def is_integrity_error(exc):
    return type(exc).__name__ == 'IntegrityError'


def user_references(query, sqlite):
    """Every (table, column) whose foreign key points at the users table."""
    if sqlite:
        tables = [
            row['name']
            for row in query("SELECT name FROM sqlite_master WHERE type='table'", all_rows=True)
        ]
        pairs = [
            (table, key['from'])
            for table in tables
            if NAME.fullmatch(table)
            for key in query(f'PRAGMA foreign_key_list({table})', all_rows=True)
            if key['table'] == 'users'
        ]
    else:
        pairs = [
            (row['t'], row['c'])
            for row in query(
                'SELECT TABLE_NAME AS t, COLUMN_NAME AS c FROM information_schema.KEY_COLUMN_USAGE '
                "WHERE TABLE_SCHEMA=DATABASE() AND REFERENCED_TABLE_NAME='users'",
                all_rows=True,
            )
        ]
    return [
        (table, column)
        for table, column in pairs
        if NAME.fullmatch(table) and NAME.fullmatch(column)
    ]


def register_admin_routes(app, connection, query, current_user, error, uid, uname, sqlite):
    columns = {}

    def has_join_date():
        if 'created' not in columns:
            try:
                query('SELECT created_at FROM users LIMIT 0')
                columns['created'] = True
            except Exception:  # noqa: BLE001 - older schemas have no created_at column
                connection().rollback()
                columns['created'] = False
        return columns['created']

    def admin_route(path, methods=('GET',)):
        def decorator(view):
            def wrapped(*args, **kwargs):
                user = current_user()
                if not user:
                    return error('Sign in to continue.', 401)
                if not access(query, user['id'])['admin']:
                    return error('This page is for administrators only.', 403)
                return view(user, *args, **kwargs)

            wrapped.__name__ = 'admin_' + view.__name__
            return app.route('/api/admin/' + path, methods=list(methods))(wrapped)

        return decorator

    def body():
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}

    def clean(value, limit, required=True, label='This field'):
        text = value.strip() if isinstance(value, str) else ''
        if (required and not text) or len(text) > limit:
            raise ValueError(
                f'{label} is required and must be at most {limit} characters.'
                if required
                else f'{label} must be at most {limit} characters.'
            )
        return text

    def target(student_id, actor):
        if student_id == actor['id']:
            return None, error('You cannot change your own account here.')
        student = query(f'SELECT {uid} AS id FROM users WHERE {uid}=?', (student_id,), one=True)
        if not student:
            return None, error('Student not found.', 404)
        if access(query, student_id)['admin']:
            return None, error('Administrator accounts cannot be changed here.', 403)
        return student, None

    # ------------------------------------------------------------------ overview

    @admin_route('overview')
    def overview(_):
        now = now_ms()
        admins = query('SELECT COUNT(*) AS n FROM orenza_user_access WHERE is_admin=1', one=True)[
            'n'
        ]
        total = query('SELECT COUNT(*) AS n FROM users', one=True)['n']
        weekly, new_this_week = None, None
        if has_join_date():
            start = datetime.now() - timedelta(weeks=6)
            joined = [
                as_date(row['created_at'])
                for row in query(
                    'SELECT created_at FROM users WHERE created_at>=?', (start,), all_rows=True
                )
            ]
            today = date.today()
            weekly = []
            for weeks_back in range(5, -1, -1):
                end = today - timedelta(days=7 * weeks_back)
                begin = end - timedelta(days=6)
                weekly.append(
                    dict(
                        label=begin.strftime('%d %b'),
                        count=sum(
                            1
                            for day in joined
                            if day and begin.isoformat() <= day <= end.isoformat()
                        ),
                    )
                )
            new_this_week = weekly[-1]['count']
        popular = query(
            'SELECT course_id AS course, COUNT(*) AS n FROM orenza_enrollments GROUP BY course_id '
            'ORDER BY n DESC, course_id LIMIT 5',
            all_rows=True,
        )
        return jsonify(
            students=total - admins,
            admins=admins,
            blocked=query('SELECT COUNT(*) AS n FROM orenza_user_access WHERE blocked=1', one=True)[
                'n'
            ],
            newThisWeek=new_this_week,
            weekly=weekly,
            enrollments=query('SELECT COUNT(*) AS n FROM orenza_enrollments', one=True)['n'],
            quizAttempts=query('SELECT COUNT(*) AS n FROM orenza_quiz_attempts', one=True)['n'],
            activeStreaks=query(
                'SELECT COUNT(*) AS n FROM orenza_streaks WHERE last_ms>=?',
                (now - DAY_MS,),
                one=True,
            )['n'],
            aiLessons=query('SELECT COUNT(*) AS n FROM orenza_lesson_content', one=True)['n'],
            popularCourses=[
                dict(title=COURSES[row['course']]['title'], count=row['n'])
                for row in popular
                if row['course'] in COURSES
            ],
        )

    # ------------------------------------------------------------------ students

    @admin_route('students')
    def students(_):
        search = request.args.get('q', '').strip()[:100]
        try:
            page = max(0, int(request.args.get('page', '0')))
        except ValueError:
            page = 0
        pattern = '%' + re.sub(r'([!%_])', r'!\1', search) + '%'
        where = f"WHERE (u.{uname} LIKE ? ESCAPE '!' OR u.email LIKE ? ESCAPE '!')"
        joined = 'u.created_at' if has_join_date() else 'NULL'
        rows = query(
            f"""SELECT u.{uid} AS id, u.{uname} AS name, u.email, {joined} AS joined,
            COALESCE(a.is_admin,0) AS isAdmin, COALESCE(a.blocked,0) AS blocked,
            (SELECT COUNT(*) FROM orenza_enrollments e WHERE e.user_id=u.{uid}) AS courses,
            (SELECT COUNT(*) FROM orenza_quiz_attempts q WHERE q.user_id=u.{uid}) AS quizzes,
            s.last_ms AS lastStudied
            FROM users u LEFT JOIN orenza_user_access a ON a.user_id=u.{uid}
            LEFT JOIN orenza_streaks s ON s.user_id=u.{uid}
            {where} ORDER BY u.{uid} DESC LIMIT ? OFFSET ?""",
            (pattern, pattern, PAGE_SIZE + 1, page * PAGE_SIZE),
            all_rows=True,
        )
        total = query(f'SELECT COUNT(*) AS n FROM users u {where}', (pattern, pattern), one=True)[
            'n'
        ]
        items = [
            dict(
                row,
                joined=as_date(row['joined']),
                isAdmin=bool(row['isAdmin']),
                blocked=bool(row['blocked']),
            )
            for row in rows[:PAGE_SIZE]
        ]
        return jsonify(students=items, more=len(rows) > PAGE_SIZE, page=page, total=total)

    @admin_route('students/<int:student_id>/block', ('POST',))
    def block_student(actor, student_id):
        _, problem = target(student_id, actor)
        if problem:
            return problem
        blocked = body().get('blocked') is True
        set_access(query, student_id, blocked=blocked)
        if blocked:
            query(
                'DELETE FROM sessions WHERE user_id=?', (student_id,)
            )  # signs the student out everywhere
        connection().commit()
        return jsonify(id=student_id, blocked=blocked)

    @admin_route('students/<int:student_id>/delete', ('POST',))
    def delete_student(actor, student_id):
        _, problem = target(student_id, actor)
        if problem:
            return problem
        # Most tables delete a student's rows automatically; older tables do not, so clear every reference first.
        pending = user_references(query, sqlite)
        for _ in range(4):
            failed = []
            for table, column in pending:
                try:
                    query(f'DELETE FROM {table} WHERE {column}=?', (student_id,))
                except Exception as exc:  # noqa: BLE001
                    if not is_integrity_error(exc):
                        raise
                    failed.append((table, column))
            if not failed:
                break
            pending = failed
        try:
            query(f'DELETE FROM users WHERE {uid}=?', (student_id,))
        except Exception as exc:  # noqa: BLE001
            if not is_integrity_error(exc):
                raise
            connection().rollback()
            return error(
                'This account still has linked records and could not be deleted. Block it instead.',
                409,
            )
        connection().commit()
        return jsonify(deleted=True)

    # ------------------------------------------------------------------ exam content

    def course_or_error(course_id, mapping):
        if course_id not in mapping:
            raise ValueError('Choose a valid course.')
        return mapping[course_id]

    @admin_route('exam')
    def exam_content(_):
        mapping = course_subjects(query)
        courses = [
            dict(id=course_id, title=course['title'], semester=course.get('semester'))
            for course_id, course in catalog_courses()
            if course_id in mapping
        ]
        course_id = request.args.get('course') or (courses[0]['id'] if courses else '')
        if course_id not in mapping:
            return error('Choose a valid course.')
        questions, papers = exam_rows(query, mapping[course_id])
        return jsonify(courses=courses, course=course_id, questions=questions, papers=papers)

    @admin_route('exam/questions/save', ('POST',))
    def save_question(_):
        data = body()
        try:
            subject_id = course_or_error(data.get('course'), course_subjects(query))[0]
            chapter = clean(data.get('chapter'), 150, required=False, label='Chapter')
            question = clean(data.get('question'), 2000, label='Question')
            marks = data.get('marks')
            if marks not in MARKS:
                raise ValueError('Choose 2, 5 or 10 marks.')
            importance = data.get('importance')
            if importance not in IMPORTANCE:
                raise ValueError('Choose High, Medium or Low importance.')
        except ValueError as exc:
            return error(str(exc))
        values = (subject_id, chapter or None, question, marks, importance)
        if data.get('id') is not None:
            if not isinstance(data['id'], int) or not query(
                'SELECT 1 FROM questions WHERE question_id=?', (data['id'],), one=True
            ):
                return error('Question not found.', 404)
            query(
                'UPDATE questions SET subject_id=?,chapter_name=?,question_text=?,marks=?,importance=? WHERE question_id=?',
                (*values, data['id']),
            )
        else:
            query(
                'INSERT INTO questions (subject_id,chapter_name,question_text,marks,importance) VALUES (?,?,?,?,?)',
                values,
            )
        connection().commit()
        return jsonify(saved=True)

    @admin_route('exam/questions/<int:question_id>/delete', ('POST',))
    def delete_question(_, question_id):
        query('DELETE FROM questions WHERE question_id=?', (question_id,))
        connection().commit()
        return jsonify(deleted=True)

    @admin_route('exam/papers/save', ('POST',))
    def save_paper(_):
        data = body()
        try:
            subject_id = course_or_error(data.get('course'), course_subjects(query))[0]
            title = clean(data.get('title'), 150, label='Title')
            content = clean(data.get('content'), 20000, label='Paper content')
            year = data.get('year')
            if year is not None and (not isinstance(year, int) or not 2000 <= year <= 2100):
                raise ValueError('Enter a year between 2000 and 2100.')
        except ValueError as exc:
            return error(str(exc))
        values = (subject_id, year, title, content)
        if data.get('id') is not None:
            if not isinstance(data['id'], int) or not query(
                'SELECT 1 FROM model_papers WHERE paper_id=?', (data['id'],), one=True
            ):
                return error('Model paper not found.', 404)
            query(
                'UPDATE model_papers SET subject_id=?,paper_year=?,paper_title=?,content=? WHERE paper_id=?',
                (*values, data['id']),
            )
        else:
            query(
                'INSERT INTO model_papers (subject_id,paper_year,paper_title,content) VALUES (?,?,?,?)',
                values,
            )
        connection().commit()
        return jsonify(saved=True)

    @admin_route('exam/papers/<int:paper_id>/delete', ('POST',))
    def delete_paper(_, paper_id):
        query('DELETE FROM model_papers WHERE paper_id=?', (paper_id,))
        connection().commit()
        return jsonify(deleted=True)

    # ------------------------------------------------------------------ saved AI lessons

    @admin_route('lessons')
    def lessons(_):
        course_id = request.args.get('course', '')
        if course_id and course_id not in COURSES:
            return error('Choose a valid course.')
        rows = query(
            'SELECT course_id AS course,lesson_number AS number,title,created_ms AS created FROM orenza_lesson_content'
            + (' WHERE course_id=?' if course_id else '')
            + ' ORDER BY course_id,lesson_number',
            (course_id,) if course_id else (),
            all_rows=True,
        )
        counts = {
            row['course']: row['n']
            for row in query(
                'SELECT course_id AS course, COUNT(*) AS n FROM orenza_lesson_content GROUP BY course_id',
                all_rows=True,
            )
        }
        courses = [
            dict(
                id=key,
                title=course['title'],
                saved=counts.get(key, 0),
                topics=len(SYLLABUS.get(key, {}).get('topics', [])),
            )
            for key, course in catalog_courses()
        ]
        return jsonify(
            courses=courses,
            lessons=[
                dict(row, courseTitle=COURSES.get(row['course'], {}).get('title', row['course']))
                for row in rows
            ],
        )

    @admin_route('lessons/<course_id>/<int:number>')
    def lesson(_, course_id, number):
        row = query(
            'SELECT title,payload,created_ms FROM orenza_lesson_content WHERE course_id=? AND lesson_number=?',
            (course_id, number),
            one=True,
        )
        if not row:
            return error('Saved lesson not found.', 404)
        try:
            content = json.loads(row['payload'])
        except ValueError:
            content = {}
        return jsonify(
            lesson=dict(
                course=course_id,
                number=number,
                title=row['title'],
                created=row['created_ms'],
                content=content if isinstance(content, dict) else {},
            )
        )

    @admin_route('lessons/<course_id>/<int:number>/delete', ('POST',))
    def delete_lesson(_, course_id, number):
        query(
            'DELETE FROM orenza_lesson_content WHERE course_id=? AND lesson_number=?',
            (course_id, number),
        )
        connection().commit()
        return jsonify(deleted=True)

    # ------------------------------------------------------------------ announcements

    def announcement_rows(limit):
        return query(
            'SELECT announcement_id AS id,title,body,created_ms AS created,updated_ms AS updated '
            'FROM orenza_announcements ORDER BY created_ms DESC LIMIT ?',
            (limit,),
            all_rows=True,
        )

    @app.get('/api/announcements')
    def announcements():
        if not current_user():
            return error('Sign in to view announcements.', 401)
        return jsonify(announcements=announcement_rows(3))

    @admin_route('announcements')
    def admin_announcements(_):
        return jsonify(announcements=announcement_rows(50))

    @admin_route('announcements/save', ('POST',))
    def save_announcement(_):
        data = body()
        try:
            title = clean(data.get('title'), 120, label='Title')
            text = clean(data.get('body'), 2000, label='Message')
        except ValueError as exc:
            return error(str(exc))
        stamp = now_ms()
        existing = data.get('id')
        if existing is not None:
            if not isinstance(existing, str) or not query(
                'SELECT 1 FROM orenza_announcements WHERE announcement_id=?', (existing,), one=True
            ):
                return error('Announcement not found.', 404)
            query(
                'UPDATE orenza_announcements SET title=?,body=?,updated_ms=? WHERE announcement_id=?',
                (title, text, stamp, existing),
            )
        else:
            query(
                'INSERT INTO orenza_announcements (announcement_id,title,body,created_ms,updated_ms) VALUES (?,?,?,?,?)',
                (secrets.token_hex(16), title, text, stamp, stamp),
            )
        connection().commit()
        return jsonify(saved=True)

    @admin_route('announcements/<announcement_id>/delete', ('POST',))
    def delete_announcement(_, announcement_id):
        query('DELETE FROM orenza_announcements WHERE announcement_id=?', (announcement_id,))
        connection().commit()
        return jsonify(deleted=True)
