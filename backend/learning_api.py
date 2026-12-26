"""Stateless course catalog, quiz grading, and exam practice content."""
import json
import random
import re
import secrets
import time
from pathlib import Path

from flask import jsonify, request
from bca_catalog import SEMESTERS, load_bca_catalog
from explore_ai import StudyError, ai_service, array, number, object_value, text
from streak import record_activity
from syllabus import load_syllabus

CONTENT = json.loads(Path(__file__).with_name('learning_content.json').read_text(encoding='utf-8'))
COURSES = {course['id']: course for course in CONTENT['courses']}
CURRICULA = json.loads(Path(__file__).with_name('course_curriculum.json').read_text(encoding='utf-8'))
PYTHON_TEACHING = json.loads(Path(__file__).with_name('python_course.json').read_text(encoding='utf-8'))
for course_id, course in load_bca_catalog().items():
    previous = COURSES.get(course_id)
    if previous:
        # Preserve each existing course ID and its saved lesson numbers and content.
        course.update({key: previous[key] for key in ('question', 'options', 'answer') if key in previous})
        course['lessons'] = previous['lessons']
    else:
        course.update(icon='BCA', question='Which study step helps you check understanding?',
                      options=['Work through a relevant example', 'Skip the explanation', 'Memorize a title'], answer=0,
                      lessons=[])
    COURSES[course_id] = course
COURSE_MODULES = {}
for course_id, course in COURSES.items():
    # Keep existing lesson numbers so bookmarks and progress follow the advanced modules.
    previous = {lesson['number']: lesson for lesson in course['lessons']}
    modules = [{**previous.get(module['number'], {}), **module} for module in CURRICULA.get(course_id, [])]
    new_modules = list(course.get('modules', []))
    if course_id == 'python':
        beginner_path = []
        for index, lesson in enumerate(PYTHON_TEACHING['lessons'], start=11):
            chapter = PYTHON_TEACHING['chapters'][lesson['chapter'] - 1][0]
            level = 'Basic' if lesson['chapter'] <= 8 else 'Intermediate' if lesson['chapter'] <= 13 else 'Advanced'
            beginner_path.append(dict(lesson, number=index, level=level, chapter=chapter))
        modules = beginner_path + modules + new_modules
    else:
        modules.extend(new_modules)
    COURSE_MODULES[course_id] = modules
# COURSE_MODULES is the hand-written lesson library (it also feeds the course-bank quizzes).
# My Learning teaches each course through its phased syllabus of topics.
SYLLABUS = load_syllabus()
missing = set(COURSES) ^ set(SYLLABUS)
if missing:
    raise RuntimeError(f'Syllabus and course catalog differ: {sorted(missing)}')
COURSE_TOPICS = {}
for course_id, plan in SYLLABUS.items():
    library = {module['number']: module for module in COURSE_MODULES[course_id]}
    for topic in plan['topics']:
        if topic['reuse'] is not None and topic['reuse'] not in library:
            raise RuntimeError(f'{course_id}: topic {topic["title"]!r} reuses unknown lesson {topic["reuse"]}')
    COURSE_TOPICS[course_id] = {topic['number']: topic for topic in plan['topics']}
EXAM_UNITS = CONTENT['exam']['topics']
missing = {course_id for course_id, course in COURSES.items() if course.get('semester')} ^ set(EXAM_UNITS)
if missing:
    raise RuntimeError(f'Exam units and semester courses differ: {sorted(missing)}')
CATALOG_FIELDS = ('id', 'icon', 'title', 'description', 'color')
TOPIC_FIELDS = ('number', 'title', 'level', 'phase')
LANGUAGES = {'python': 'Python', 'java': 'Java', 'javascript': 'JavaScript', 'web': 'HTML, CSS and JavaScript',
             'database': 'SQL', 'data-analytics': 'Python', 'machine-learning': 'Python', 'data-mining': 'Python'}
LESSON_FORMAT = (
    'Return {"definition":"one or two sentences","overview":"two to four short paragraphs separated by blank lines",'
    '"keyPoints":["three to six short points"],"example":"an example","exampleNote":"what the example shows, '
    'including any output","application":"where this is used in practice","commonMistake":"one common mistake '
    'and how to avoid it","examPoints":"what to include in a university exam answer","exercise":{"prompt":"a '
    'practice task","hint":"a hint","solution":"the complete solution"},"check":{"question":"a multiple-choice '
    'question","options":["four options"],"answer":0,"explanation":"why the answer is correct"},'
    '"summary":"two or three sentences for quick revision"}.')
LESSON_LIMITS = dict(definition=600, overview=3500, example=2500, exampleNote=1200, application=800,
                     commonMistake=800, examPoints=800, summary=800)


def course_phases(course_id):
    topics = SYLLABUS[course_id]['topics']
    return [dict(phase, topics=sum(topic['phase'] == phase['number'] for topic in topics))
            for phase in SYLLABUS[course_id]['phases']]


def course_topics(course_id):
    return [course_fields(topic, TOPIC_FIELDS) for topic in SYLLABUS[course_id]['topics']]


def library_lesson(course_id, topic):
    """Hand-written content for a topic, or None when the lesson must be generated."""
    if topic['reuse'] is None:
        return None
    module = next(item for item in COURSE_MODULES[course_id] if item['number'] == topic['reuse'])
    keys = ('definition', 'overview', 'application', 'example', 'commonMistake', 'examPoints',
            'exercise', 'assessment', 'summary', 'questions')
    lesson = {key: module[key] for key in keys if module.get(key)}
    if 'quiz' in module:
        question, *options = module['quiz']
        order = [(index + topic['number']) % len(options) for index in range(len(options))]
        lesson['check'] = dict(question=question, options=[options[index] for index in order], answer=order.index(0))
    return dict(lesson, source='library')


def checked_lesson(result):
    lesson = {key: text(result.get(key), limit) for key, limit in LESSON_LIMITS.items()}
    lesson['example'] = re.sub(r'^```[^\n]*\n|\n?```$', '', lesson['example']).strip()
    lesson['keyPoints'] = [text(point, 400) for point in array(result.get('keyPoints'), 3, 6)]
    exercise = object_value(result.get('exercise'))
    lesson['exercise'] = dict(prompt=text(exercise.get('prompt'), 800), hint=text(exercise.get('hint'), 500),
                              solution=text(exercise.get('solution'), 2500))
    check = object_value(result.get('check'))
    options = [text(option, 250) for option in array(check.get('options'), 4, 4)]
    if len(set(options)) != 4:
        raise ValueError('Duplicate options')
    correct = options[number(check.get('answer'), 0, 3)]
    random.shuffle(options)
    lesson['check'] = dict(question=text(check.get('question'), 400), options=options,
                           answer=options.index(correct), explanation=text(check.get('explanation'), 700))
    return dict(lesson, source='generated')


def course_fields(course, fields):
    return {field: course[field] for field in fields}


def register_learning_routes(app, error, current_user=None, query=None, connection=None):
    generate = ai_service(app)

    @app.get('/api/learning/courses')
    def list_courses():
        return jsonify(semesters=[dict(number=index + 1, title=title) for index, title in enumerate(SEMESTERS)], courses=[dict(course_fields(course, CATALOG_FIELDS), semester=course.get('semester'),
            semesterTitle=SEMESTERS[course['semester'] - 1] if course.get('semester') else None,
            prerequisite=course.get('prerequisite', 'See course overview'),
            phases=course_phases(course_id), modules=course_topics(course_id),
        ) for course_id, course in COURSES.items()])

    @app.get('/api/learning/courses/<course_id>')
    def get_course(course_id):
        course = COURSES.get(course_id)
        if course is None:
            return error('Course not found.', 404)
        fields = CATALOG_FIELDS + ('lessons', 'question', 'options')
        details = course_fields(course, fields)
        details.update(semester=course.get('semester'), prerequisite=course.get('prerequisite', 'See course overview'))
        details['semesterTitle'] = SEMESTERS[course['semester'] - 1] if course.get('semester') else None
        return jsonify(course=dict(details, phases=course_phases(course_id), modules=course_topics(course_id)))

    def find_topic(course_id, number):
        return COURSE_TOPICS.get(course_id, {}).get(number)

    def cached_lesson(course_id, topic):
        row = query('SELECT title,payload FROM orenza_lesson_content WHERE course_id=? AND lesson_number=?',
                    (course_id, topic['number']), one=True)
        # A renamed topic gets a fresh lesson instead of the old topic's content.
        return json.loads(row['payload']) if row and row['title'] == topic['title'] else None

    @app.get('/api/learning/courses/<course_id>/lessons/<int:number>')
    def read_lesson(course_id, number):
        if not current_user():
            return error('Sign in to open course lessons.', 401)
        topic = find_topic(course_id, number)
        if topic is None:
            return error('Course topic not found.', 404)
        return jsonify(lesson=library_lesson(course_id, topic) or cached_lesson(course_id, topic))

    @app.post('/api/learning/courses/<course_id>/lessons/<int:number>/generate')
    def generate_lesson(course_id, number):
        user = current_user()
        if not user:
            return error('Sign in to open course lessons.', 401)
        topic = find_topic(course_id, number)
        if topic is None:
            return error('Course topic not found.', 404)
        lesson = library_lesson(course_id, topic) or cached_lesson(course_id, topic)
        if lesson:
            return jsonify(lesson=lesson)
        # End the read transaction before the slow provider call.
        connection().rollback()
        topics = SYLLABUS[course_id]['topics']
        index = topics.index(topic)
        phase = SYLLABUS[course_id]['phases'][topic['phase'] - 1]
        course = COURSES[course_id]
        material = dict(course=course['title'], semester=course.get('semester'),
                        phase=f'Phase {phase["number"]}: {phase["title"]}', phaseLevel=phase['level'],
                        days=phase['days'], topic=topic['title'], position=f'Topic {index + 1} of {len(topics)}',
                        previousTopic=topics[index - 1]['title'] if index else None,
                        nextTopic=topics[index + 1]['title'] if index + 1 < len(topics) else None,
                        programmingLanguage=LANGUAGES.get(course_id))
        try:
            lesson = generate(user['id'],
                              'Write one lesson for a BCA student who learns this course one topic at a time, '
                              'from basics to advanced. Teach only the given topic. Assume the earlier topics are '
                              'known and do not teach later topics. Match the depth to the phase level. Use clear, '
                              'simple English, short paragraphs and concrete examples. Write plain text without '
                              'Markdown, headings or bullet symbols. If programmingLanguage is set and the topic '
                              'involves code, the example is short runnable code in that language without code '
                              'fences; otherwise the example is a worked example in numbered steps. ' + LESSON_FORMAT,
                              material, checked_lesson)
        except StudyError as exc:
            return error(str(exc), exc.status)
        upsert = ('ON CONFLICT(course_id,lesson_number) DO UPDATE SET title=excluded.title,payload=excluded.payload,'
                  'created_ms=excluded.created_ms' if app.config['DB_DRIVER'] == 'sqlite' else
                  'ON DUPLICATE KEY UPDATE title=VALUES(title),payload=VALUES(payload),created_ms=VALUES(created_ms)')
        query('INSERT INTO orenza_lesson_content (course_id,lesson_number,title,payload,created_ms) '
              f'VALUES (?,?,?,?,?) {upsert}',
              (course_id, number, topic['title'], json.dumps(lesson, ensure_ascii=False), time.time_ns() // 1_000_000))
        connection().commit()
        return jsonify(lesson=lesson)

    @app.post('/api/learning/courses/<course_id>/grade')
    def grade_course(course_id):
        course = COURSES.get(course_id)
        if course is None:
            return error('Course not found.', 404)
        data = request.get_json(silent=True)
        answer = data.get('answer') if isinstance(data, dict) else None
        if type(answer) is not int or not 0 <= answer < len(course['options']):
            return error('Choose a valid answer.')
        correct = course['answer']
        if current_user is not None:
            user = current_user()
            if not user:
                return error('Sign in to save your practice result.', 401)
            query('INSERT INTO orenza_quiz_attempts (attempt_id,user_id,course_id,answer,correct) VALUES (?,?,?,?,?)',
                  (secrets.token_hex(16), user['id'], course_id, answer, int(answer == correct)))
            connection().commit()
        return jsonify(correct=answer == correct, correctAnswer=course['options'][correct])

    @app.post('/api/learning/courses/<course_id>/enroll')
    def enroll(course_id):
        user = current_user() if current_user else None
        if not user:
            return error('Sign in to enroll.', 401)
        if course_id not in COURSES:
            return error('Course not found.', 404)
        insert = 'INSERT OR IGNORE' if app.config['DB_DRIVER'] == 'sqlite' else 'INSERT IGNORE'
        query(f'{insert} INTO orenza_enrollments (user_id,course_id) VALUES (?,?)', (user['id'], course_id))
        connection().commit()
        return jsonify(enrolled=True)

    @app.get('/api/learning/progress')
    def learning_progress():
        user = current_user() if current_user else None
        if not user:
            return error('Sign in to view practice results.', 401)
        rows = query('SELECT course_id,COUNT(*) AS attempts,SUM(correct) AS correct FROM orenza_quiz_attempts WHERE user_id=? GROUP BY course_id',
                     (user['id'],), all_rows=True)
        enrolled = query('SELECT course_id FROM orenza_enrollments WHERE user_id=? ORDER BY course_id', (user['id'],), all_rows=True)
        attempts = query('SELECT course_id,correct,attempted_at FROM orenza_quiz_attempts WHERE user_id=? '
                         'ORDER BY attempted_at DESC,attempt_id DESC LIMIT 5', (user['id'],), all_rows=True)
        recent = [dict(courseId=row['course_id'], correct=bool(row['correct']),
                       date=str(row['attempted_at'])[:10]) for row in attempts]
        lessons = query('SELECT course_id AS courseId,lesson_number AS number,completed,bookmarked '
                        'FROM orenza_lesson_progress WHERE user_id=? ORDER BY touched_ms DESC,course_id,lesson_number',
                        (user['id'],), all_rows=True)
        # Progress saved against the previous module list stays stored but is not counted.
        lessons = [row for row in lessons if find_topic(row['courseId'], row['number'])]
        return jsonify(enrolled=[row['course_id'] for row in enrolled], recent=recent, lessons=lessons,
                       progress=[dict(id=row['course_id'], attempts=int(row['attempts']), correct=int(row['correct'])) for row in rows])

    @app.post('/api/learning/courses/<course_id>/lessons/<int:number>')
    def save_lesson(course_id, number):
        user = current_user() if current_user else None
        if not user:
            return error('Sign in to save course progress.', 401)
        if find_topic(course_id, number) is None:
            return error('Course topic not found.', 404)
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or any(key not in ('completed', 'bookmarked') or type(value) is not bool
                                             for key, value in data.items()):
            return error('Choose a valid module change.')
        sqlite = app.config['DB_DRIVER'] == 'sqlite'
        fields = ['touched_ms', *data]
        updates = ','.join(f'{field}=excluded.{field}' if sqlite else f'{field}=VALUES({field})' for field in fields)
        upsert = 'ON CONFLICT(user_id,course_id,lesson_number) DO UPDATE SET' if sqlite else 'ON DUPLICATE KEY UPDATE'
        query('INSERT INTO orenza_lesson_progress (user_id,course_id,lesson_number,completed,bookmarked,touched_ms) '
              f'VALUES (?,?,?,?,?,?) {upsert} {updates}',
              (user['id'], course_id, number, int(data.get('completed', False)),
               int(data.get('bookmarked', False)), time.time_ns() // 1_000_000))
        if data.get('completed') is True:
            record_activity(query, user['id'])
        lesson = query('SELECT course_id AS courseId,lesson_number AS number,completed,bookmarked '
                       'FROM orenza_lesson_progress WHERE user_id=? AND course_id=? AND lesson_number=?',
                       (user['id'], course_id, number), one=True)
        connection().commit()
        return jsonify(lesson=lesson)

    @app.get('/api/learning/exam')
    def exam_catalog():
        # BCA semesters 1 to 6 list the same courses as My Learning.
        semesters = {f'Semester {number}': [course['title'] for course in sorted(COURSES.values(), key=lambda item: item['title'])
                                            if course.get('semester') == number] for number in range(1, len(SEMESTERS) + 1)}
        # Questions and model papers an administrator typed in the admin panel. University question papers
        # (word for word, with parts and marks) come from /api/exam-preparation instead.
        admin_content = {}
        if query:
            from admin_api import exam_materials   # imported here: admin_api itself imports this module
            admin_content = exam_materials(query)
        return jsonify(catalog={'BCA': semesters}, materials={
            COURSES[course_id]['title']: {'units': units,
                                          **({'official': admin_content[COURSES[course_id]['title']]}
                                             if COURSES[course_id]['title'] in admin_content else {})}
            for course_id, units in EXAM_UNITS.items()
        })
