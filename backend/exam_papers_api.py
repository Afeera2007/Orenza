"""University question papers for Exam Preparation.

The papers are transcribed word for word in exam_papers.json and copied into MySQL (or SQLite in development)
at server start. Each paper keeps its original parts, question numbers, sub-questions and marks. Students read
the papers, see which questions repeat across papers, practise question by question, and bookmark questions.
"""
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path
import re
import time

from flask import jsonify, request

from admin_api import access, course_subjects, exam_rows
from learning_api import COURSES

SOURCE = Path(__file__).with_name('exam_papers.json')
PAPER_ID = re.compile(r'[a-z0-9][a-z0-9-]{1,50}')
SECTION_KEY = re.compile(r'[A-Z]{1,2}')
QUESTION_ID = re.compile(r'[a-z0-9][a-z0-9-]{1,79}')
# Words that say what to do rather than what the question is about; they are ignored when comparing questions.
GENERIC = set('''a an the of in on to and or for by is are be if then that this with from as at it its using use
    used find define explain write show prove state construct solve examine whether following given example
    consider let us their these each any all can made how many what which do does not no only also give
    following term terms question questions defined assume assuming different type types note short mention
    briefly neat diagram draw list what basic two three four five same'''.split())
# Words found all over one subject (most Discrete Structures questions mention a matrix, graph, set or relation;
# most Computer Architecture questions a computer, system or circuit); sharing only these does not make two
# questions alike.
WEAK = {'matrix', 'determinant', 'graph', 'relation', 'set', 'element', 'number', 'function',
        'computer', 'system', 'circuit'}
EXACT = 0.9        # wording similarity for "same question"
SIMILAR = 0.6      # share of topic words for "similar question"
WORDING = 0.66     # wording similarity that, with a shared topic word, also makes a "similar question"


def now_ms():
    return time.time_ns() // 1_000_000


def load_papers(path=SOURCE):
    papers = json.loads(Path(path).read_text(encoding='utf-8'))['papers']
    # Model answers live beside the papers in exam_answers.json: {paper id: {question number: answer}}.
    answers_file = Path(path).with_name('exam_answers.json')
    if answers_file.exists():
        answers = json.loads(answers_file.read_text(encoding='utf-8'))
        for paper in papers:
            for section in paper['sections']:
                for question in section['questions']:
                    answer = (answers.get(paper['id']) or {}).get(str(question['number']))
                    if answer:
                        question['answer'] = answer
    return papers


def validate_paper(paper):
    """Raise ValueError when a transcribed paper is incomplete, so a typo never reaches students."""
    name = paper.get('id', '?')
    if not PAPER_ID.fullmatch(str(paper.get('id', ''))):
        raise ValueError(f'{name}: id must be lowercase letters, digits and hyphens')
    if paper.get('course') not in COURSES:
        raise ValueError(f'{name}: unknown course {paper.get("course")!r}')
    for field in ('title', 'examType', 'duration'):
        if not str(paper.get(field) or '').strip():
            raise ValueError(f'{name}: {field} is required')
    if not isinstance(paper.get('maxMarks'), int) or paper['maxMarks'] <= 0:
        raise ValueError(f'{name}: maxMarks must be a positive number')
    sections, numbers = paper.get('sections') or [], set()
    if not sections:
        raise ValueError(f'{name}: a paper needs at least one section')
    for section in sections:
        if not SECTION_KEY.fullmatch(str(section.get('key', ''))) or not section.get('title'):
            raise ValueError(f'{name}: every section needs a key such as A and a title')
        if not section.get('questions'):
            raise ValueError(f'{name} {section["title"]}: the section has no questions')
        for question in section['questions']:
            number, marks = question.get('number'), question.get('marks')
            if not isinstance(number, int) or number in numbers:
                raise ValueError(f'{name}: question numbers must be unique numbers (check {number!r})')
            numbers.add(number)
            if not isinstance(marks, int) or marks <= 0:
                raise ValueError(f'{name} Q{number}: marks must be a positive number')
            parts = question.get('parts') or []
            if not str(question.get('text') or '').strip() and not parts:
                raise ValueError(f'{name} Q{number}: the question has no text')
            if any(not str(part.get('text') or '').strip() or not part.get('label') for part in parts):
                raise ValueError(f'{name} Q{number}: every sub-question needs a label and text')
            part_marks = [part.get('marks') for part in parts]
            if parts and all(isinstance(value, int) for value in part_marks) and sum(part_marks) != marks:
                raise ValueError(f'{name} Q{number}: sub-question marks add up to {sum(part_marks)}, not {marks}')


def add_column(query, sqlite, table, column, definition):
    """Add a column to a table created by an earlier version, leaving existing rows as they are."""
    if sqlite:
        present = any(row['name'] == column for row in query(f'PRAGMA table_info({table})', all_rows=True))
    else:
        present = query('SELECT 1 AS found FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() '
                        'AND TABLE_NAME=? AND COLUMN_NAME=?', (table, column), one=True)
    if not present:
        query(f'ALTER TABLE {table} ADD COLUMN {column} {definition}')


def initialize_exam_papers(query, uid, sqlite=False):
    query("""CREATE TABLE IF NOT EXISTS orenza_exam_papers (
        paper_id VARCHAR(60) PRIMARY KEY, course_id VARCHAR(40) NOT NULL, subject_id INT NULL,
        title VARCHAR(160) NOT NULL, heading VARCHAR(160), exam_type VARCHAR(60) NOT NULL,
        exam_session VARCHAR(60), exam_year INT, semester INT, semester_note VARCHAR(255),
        paper_code VARCHAR(40), scheme VARCHAR(120), duration VARCHAR(40) NOT NULL, max_marks INT NOT NULL,
        instructions TEXT, source_note TEXT, review_note TEXT, position INT NOT NULL DEFAULT 0,
        content_hash CHAR(64) NOT NULL, updated_ms BIGINT NOT NULL,
        FOREIGN KEY (subject_id) REFERENCES subjects(subject_id) ON DELETE SET NULL
    )""")
    # Which pages or sections of a paper were not supplied (for papers photographed only in part).
    add_column(query, sqlite, 'orenza_exam_papers', 'missing_note', 'TEXT')
    query("""CREATE TABLE IF NOT EXISTS orenza_exam_paper_sections (
        section_id VARCHAR(64) PRIMARY KEY, paper_id VARCHAR(60) NOT NULL, section_key VARCHAR(4) NOT NULL,
        title VARCHAR(60) NOT NULL, label VARCHAR(10), instruction VARCHAR(255), marks_note VARCHAR(255),
        scheme VARCHAR(40), marks INT, position INT NOT NULL,
        FOREIGN KEY (paper_id) REFERENCES orenza_exam_papers(paper_id) ON DELETE CASCADE
    )""")
    query("""CREATE TABLE IF NOT EXISTS orenza_exam_questions (
        question_id VARCHAR(80) PRIMARY KEY, paper_id VARCHAR(60) NOT NULL, section_id VARCHAR(64) NOT NULL,
        question_number INT NOT NULL, position INT NOT NULL, question_text TEXT NOT NULL, marks INT NOT NULL,
        mark_split VARCHAR(20), figure_src VARCHAR(200), figure_alt VARCHAR(300), review_note TEXT,
        admin_important INT NOT NULL DEFAULT 0,
        FOREIGN KEY (paper_id) REFERENCES orenza_exam_papers(paper_id) ON DELETE CASCADE,
        FOREIGN KEY (section_id) REFERENCES orenza_exam_paper_sections(section_id) ON DELETE CASCADE
    )""")
    # Model answer written for the question (all its parts together); shown to students on request.
    add_column(query, sqlite, 'orenza_exam_questions', 'answer_text', 'TEXT')
    query("""CREATE TABLE IF NOT EXISTS orenza_exam_question_parts (
        part_id VARCHAR(90) PRIMARY KEY, question_id VARCHAR(80) NOT NULL, label VARCHAR(10) NOT NULL,
        part_text TEXT NOT NULL, marks INT, figure_src VARCHAR(200), figure_alt VARCHAR(300), review_note TEXT,
        position INT NOT NULL,
        FOREIGN KEY (question_id) REFERENCES orenza_exam_questions(question_id) ON DELETE CASCADE
    )""")
    query(f"""CREATE TABLE IF NOT EXISTS orenza_bookmarked_questions (
        user_id INT NOT NULL, question_id VARCHAR(80) NOT NULL, created_ms BIGINT NOT NULL,
        PRIMARY KEY (user_id, question_id),
        FOREIGN KEY (user_id) REFERENCES users({uid}) ON DELETE CASCADE,
        FOREIGN KEY (question_id) REFERENCES orenza_exam_questions(question_id) ON DELETE CASCADE
    )""")
    query(f"""CREATE TABLE IF NOT EXISTS orenza_question_practice_progress (
        user_id INT NOT NULL, question_id VARCHAR(80) NOT NULL, completed INT NOT NULL DEFAULT 0,
        updated_ms BIGINT NOT NULL,
        PRIMARY KEY (user_id, question_id),
        FOREIGN KEY (user_id) REFERENCES users({uid}) ON DELETE CASCADE,
        FOREIGN KEY (question_id) REFERENCES orenza_exam_questions(question_id) ON DELETE CASCADE
    )""")


def upsert(query, table, key, values):
    """Insert a row, or update it in place so ids (and the bookmarks that point at them) stay the same."""
    if query(f'SELECT 1 AS found FROM {table} WHERE {key}=?', (values[key],), one=True):
        columns = [column for column in values if column != key]
        query(f'UPDATE {table} SET {",".join(column + "=?" for column in columns)} WHERE {key}=?',
              tuple(values[column] for column in columns) + (values[key],))
    else:
        query(f'INSERT INTO {table} ({",".join(values)}) VALUES ({",".join("?" * len(values))})', tuple(values.values()))


def sync_exam_papers(query, papers=None):
    """Copy the transcribed papers into the database. Unchanged papers are skipped, so running it again adds no
    duplicates; a corrected paper is updated in place. Returns the ids of the papers that were written."""
    papers = load_papers() if papers is None else papers
    for paper in papers:
        validate_paper(paper)
    subjects = course_subjects(query)
    written = []
    for position, paper in enumerate(papers):
        digest = hashlib.sha256(json.dumps(paper, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        row = query('SELECT content_hash FROM orenza_exam_papers WHERE paper_id=?', (paper['id'],), one=True)
        if row and row['content_hash'] == digest:
            continue
        upsert(query, 'orenza_exam_papers', 'paper_id', dict(
            paper_id=paper['id'], course_id=paper['course'], subject_id=(subjects.get(paper['course']) or [None])[0],
            title=paper['title'], heading=paper.get('heading'), exam_type=paper['examType'],
            exam_session=paper.get('session'), exam_year=paper.get('year'), semester=paper.get('semester'),
            semester_note=paper.get('semesterNote'), paper_code=paper.get('paperCode'), scheme=paper.get('scheme'),
            duration=paper['duration'], max_marks=paper['maxMarks'], instructions=paper.get('instructions'),
            source_note=paper.get('source'), review_note=paper.get('review'), missing_note=paper.get('missing'),
            position=position,
            content_hash=digest, updated_ms=now_ms()))
        sections, questions, order = set(), set(), 0
        for section_position, section in enumerate(paper['sections']):
            section_id = f'{paper["id"]}-{section["key"].lower()}'
            sections.add(section_id)
            upsert(query, 'orenza_exam_paper_sections', 'section_id', dict(
                section_id=section_id, paper_id=paper['id'], section_key=section['key'], title=section['title'],
                label=section.get('label'), instruction=section.get('instruction'), marks_note=section.get('note'),
                scheme=section.get('scheme'), marks=section.get('marks'), position=section_position))
            for question in section['questions']:
                question_id = f'{paper["id"]}-q{question["number"]}'
                questions.add(question_id)
                figure = question.get('figure') or {}
                upsert(query, 'orenza_exam_questions', 'question_id', dict(
                    question_id=question_id, paper_id=paper['id'], section_id=section_id,
                    question_number=question['number'], position=order, question_text=question.get('text') or '',
                    marks=question['marks'], mark_split=question.get('split'), figure_src=figure.get('src'),
                    figure_alt=figure.get('alt'), review_note=question.get('review'),
                    answer_text=question.get('answer')))
                order += 1
                query('DELETE FROM orenza_exam_question_parts WHERE question_id=?', (question_id,))
                for part_position, part in enumerate(question.get('parts') or []):
                    part_figure = part.get('figure') or {}
                    query('INSERT INTO orenza_exam_question_parts (part_id,question_id,label,part_text,marks,figure_src,'
                          'figure_alt,review_note,position) VALUES (?,?,?,?,?,?,?,?,?)',
                          (f'{question_id}-{part_position + 1}', question_id, part['label'], part['text'], part.get('marks'),
                           part_figure.get('src'), part_figure.get('alt'), part.get('review'), part_position))
        # Questions or parts removed from the source are removed here too (with their bookmarks).
        for stale in query('SELECT question_id FROM orenza_exam_questions WHERE paper_id=?', (paper['id'],), all_rows=True):
            if stale['question_id'] not in questions:
                query('DELETE FROM orenza_exam_questions WHERE question_id=?', (stale['question_id'],))
        for stale in query('SELECT section_id FROM orenza_exam_paper_sections WHERE paper_id=?', (paper['id'],), all_rows=True):
            if stale['section_id'] not in sections:
                query('DELETE FROM orenza_exam_paper_sections WHERE section_id=?', (stale['section_id'],))
        written.append(paper['id'])
    return written


# ---- reading papers -------------------------------------------------------------------------------------------

PAPER_COLUMNS = ('paper_id AS id,course_id AS course,title,heading,exam_type AS examType,exam_session AS session,'
                 'exam_year AS year,semester,semester_note AS semesterNote,paper_code AS paperCode,scheme,duration,'
                 'max_marks AS maxMarks,instructions,source_note AS source,review_note AS review,missing_note AS missing')


def paper_rows(query, course=None):
    where, params = ('WHERE course_id=?', (course,)) if course else ('', ())
    papers = query(f'SELECT {PAPER_COLUMNS} FROM orenza_exam_papers {where} ORDER BY course_id,position,paper_id',
                   params, all_rows=True)
    counts = {row['paper_id']: row['n'] for row in query(
        'SELECT paper_id,COUNT(*) AS n FROM orenza_exam_questions GROUP BY paper_id', all_rows=True)}
    for paper in papers:
        paper['questions'] = counts.get(paper['id'], 0)
        paper['subject'] = COURSES[paper['course']]['title'] if paper['course'] in COURSES else paper['course']
    return papers


def question_rows(query, user, course=None, paper=None, section=None, ids=None):
    """Questions with their sub-questions, the paper they come from, and this student's bookmark/progress."""
    clauses, params = [], []
    for column, value in (('p.course_id', course), ('q.paper_id', paper), ('s.section_key', section)):
        if value:
            clauses.append(f'{column}=?')
            params.append(value)
    if ids is not None:
        if not ids:
            return []
        clauses.append(f'q.question_id IN ({",".join("?" * len(ids))})')
        params.extend(ids)
    rows = query('SELECT q.question_id AS id,q.paper_id AS paperId,p.title AS paperTitle,p.course_id AS course,'
                 'p.exam_year AS year,p.exam_session AS session,s.section_key AS section,s.title AS sectionTitle,'
                 'q.question_number AS number,q.question_text AS text,q.marks,q.mark_split AS split,'
                 'q.figure_src AS figure,q.figure_alt AS figureAlt,q.review_note AS review,q.answer_text AS answer,'
                 'q.admin_important AS important '
                 'FROM orenza_exam_questions q JOIN orenza_exam_papers p ON p.paper_id=q.paper_id '
                 'JOIN orenza_exam_paper_sections s ON s.section_id=q.section_id '
                 + ('WHERE ' + ' AND '.join(clauses) if clauses else '') +
                 ' ORDER BY p.course_id,p.position,q.position', tuple(params), all_rows=True)
    if not rows:
        return []
    holders = ','.join('?' * len(rows))
    keys = tuple(row['id'] for row in rows)
    parts = {}
    for part in query(f'SELECT question_id,label,part_text AS text,marks,figure_src AS figure,figure_alt AS figureAlt,'
                      f'review_note AS review FROM orenza_exam_question_parts WHERE question_id IN ({holders}) '
                      f'ORDER BY question_id,position', keys, all_rows=True):
        parts.setdefault(part.pop('question_id'), []).append(part)
    bookmarked, completed = set(), set()
    if user:
        bookmarked = {row['question_id'] for row in query(
            f'SELECT question_id FROM orenza_bookmarked_questions WHERE user_id=? AND question_id IN ({holders})',
            (user['id'],) + keys, all_rows=True)}
        completed = {row['question_id'] for row in query(
            f'SELECT question_id FROM orenza_question_practice_progress WHERE user_id=? AND completed=1 '
            f'AND question_id IN ({holders})', (user['id'],) + keys, all_rows=True)}
    for row in rows:
        row.update(parts=parts.get(row['id'], []), important=bool(row['important']),
                   bookmarked=row['id'] in bookmarked, completed=row['id'] in completed)
    return rows


# ---- repeated questions ---------------------------------------------------------------------------------------

def plain_text(text):
    """Question text without LaTeX markup; a matrix or determinant becomes one word so it can still match."""
    def math(match):
        body = match.group(1)
        return ' determinant ' if 'vmatrix' in body else ' matrix ' if 'matrix' in body else ' '
    return re.sub(r'\$([^$]*)\$', math, text)


def stem(word):
    if len(word) > 7 and word.endswith('ation'):
        return word[:-5]                                     # representation -> represent
    if len(word) > 3 and word.endswith('s') and not word.endswith('ss'):
        return word[:-1]
    return word


def topic_words(text):
    """Words that say what a question is about (three letters or more, without instruction words)."""
    return {stem(word) for word in re.findall(r'[a-z]{3,}', plain_text(text).lower()) if word not in GENERIC}


def wording(text):
    return re.sub(r'[^a-z0-9]+', ' ', text.lower()).strip()


def compare(first, second):
    """('same' | 'similar' | None, strength): 'same' for near-identical wording, 'similar' for the same kind of
    question on the same topic."""
    ratio = SequenceMatcher(None, wording(first), wording(second)).ratio()
    if ratio >= EXACT:
        return 'same', 2 + ratio
    a, b = topic_words(first) - WEAK, topic_words(second) - WEAK
    shared = len(a & b)
    if not shared:
        return None, 0
    low, high = shared / min(len(a), len(b)), shared / max(len(a), len(b))
    strength = ratio + high
    if shared >= 2 and low >= SIMILAR and high >= 0.4:
        return 'similar', strength
    if ratio >= WORDING and high >= 0.5:
        return 'similar', strength
    if min(len(a), len(b)) == 1 and high >= 0.5:      # e.g. "Solve using K-map …" inside "Simplify … using K-map"
        return 'similar', strength
    return None, 0


def answer_units(questions):
    """The pieces a student answers: a sub-question with its own marks, otherwise the whole question."""
    units = []
    for question in questions:
        parts = question['parts']
        base = dict(questionId=question['id'], paperId=question['paperId'], paperTitle=question['paperTitle'],
                    year=question['year'], session=question['session'], section=question['section'],
                    sectionTitle=question['sectionTitle'], figure=question['figure'], figureAlt=question['figureAlt'],
                    important=question['important'], bookmarked=question['bookmarked'])
        if parts and all(part['marks'] for part in parts):
            for part in parts:
                units.append(dict(base, label=f'{question["number"]}{part["label"].rstrip(".)")}'.replace(' ', ''),
                                  number=question['number'], part=part['label'], marks=part['marks'],
                                  text='\n'.join(filter(None, [question['text'], part['text']])),
                                  figure=part['figure'] or question['figure'],
                                  figureAlt=part['figureAlt'] or question['figureAlt']))
        else:
            text = '\n'.join([question['text']] + [f'{part["label"]} {part["text"]}' for part in parts])
            units.append(dict(base, label=str(question['number']), number=question['number'], part=None,
                              marks=question['marks'], text=text.strip()))
    return units


def repeated_questions(units):
    """Group answer units that appear in two or more different papers.

    The strongest matches are joined first, and two groups are joined only when every question in one matches
    every question in the other, at most one question per paper. So one loose match never chains unrelated
    questions together."""
    kinds, pairs = {}, []
    for first in range(len(units)):
        for second in range(first + 1, len(units)):
            if units[first]['paperId'] == units[second]['paperId']:
                continue
            kind, strength = compare(units[first]['text'], units[second]['text'])
            if kind:
                kinds[(first, second)] = kind
                pairs.append((strength, first, second))
    groups = {index: [index] for index in range(len(units))}
    owner = list(range(len(units)))
    for _, first, second in sorted(pairs, reverse=True):
        a, b = owner[first], owner[second]
        if a == b:
            continue
        if {units[index]['paperId'] for index in groups[a]} & {units[index]['paperId'] for index in groups[b]}:
            continue
        if all((min(x, y), max(x, y)) in kinds for x in groups[a] for y in groups[b]):
            for index in groups[b]:
                owner[index] = a
            groups[a] = sorted(groups[a] + groups.pop(b))
    repeated, single = [], []
    for members in groups.values():
        papers = {units[index]['paperId'] for index in members}
        if len(papers) < 2:
            single.extend(units[index] for index in members)
            continue
        links = [kinds[(x, y)] for x in members for y in members if (x, y) in kinds]
        repeated.append(dict(match='same' if links and all(kind == 'same' for kind in links) else 'similar',
                             papers=len(papers), marks=sorted({units[index]['marks'] for index in members}),
                             questions=[units[index] for index in members]))
    repeated.sort(key=lambda group: (-group['papers'], group['match'] != 'same', -max(group['marks'])))
    return repeated, single


# ---- routes ---------------------------------------------------------------------------------------------------

def register_exam_paper_routes(app, connection, query, current_user, error):
    def signed_in(handler):
        def wrapper(*args, **kwargs):
            user = current_user()
            if not user:
                return error('Sign in to use Exam Preparation.', 401)
            return handler(user, *args, **kwargs)
        wrapper.__name__ = handler.__name__
        return wrapper

    def course_argument():
        course = request.args.get('course', '')
        return course if course in COURSES else None

    @app.get('/api/exam-preparation/subjects')
    @signed_in
    def exam_subjects(user):
        papers = paper_rows(query)
        totals, done = {}, {}
        for row in query('SELECT p.course_id AS course,COUNT(*) AS n FROM orenza_exam_questions q '
                         'JOIN orenza_exam_papers p ON p.paper_id=q.paper_id GROUP BY p.course_id', all_rows=True):
            totals[row['course']] = row['n']
        for row in query('SELECT p.course_id AS course,COUNT(*) AS n FROM orenza_question_practice_progress g '
                         'JOIN orenza_exam_questions q ON q.question_id=g.question_id '
                         'JOIN orenza_exam_papers p ON p.paper_id=q.paper_id WHERE g.user_id=? AND g.completed=1 '
                         'GROUP BY p.course_id', (user['id'],), all_rows=True):
            done[row['course']] = row['n']
        subjects = []
        for course_id, course in COURSES.items():
            if not course.get('semester'):
                continue
            own = [paper for paper in papers if paper['course'] == course_id]
            subjects.append(dict(
                id=course_id, title=course['title'], semester=course['semester'], papers=len(own),
                years=[paper['year'] for paper in own if paper['year']],
                undated=sum(1 for paper in own if not paper['year']),
                questions=totals.get(course_id, 0), completed=done.get(course_id, 0)))
        subjects.sort(key=lambda item: (item['semester'], item['title']))
        return jsonify(subjects=subjects)

    @app.get('/api/exam-preparation/papers')
    @signed_in
    def exam_papers(user):
        course = request.args.get('course')
        if course and course not in COURSES:
            return error('Subject not found.', 404)
        return jsonify(papers=paper_rows(query, course))

    @app.get('/api/exam-preparation/papers/<paper_id>')
    @signed_in
    def exam_paper(user, paper_id):
        if not PAPER_ID.fullmatch(paper_id):
            return error('Question paper not found.', 404)
        paper = query(f'SELECT {PAPER_COLUMNS} FROM orenza_exam_papers WHERE paper_id=?', (paper_id,), one=True)
        if not paper:
            return error('Question paper not found.', 404)
        # KEY is a reserved word in MySQL, so the column is read as section_key and renamed here.
        sections = query('SELECT section_key,title,label,instruction,marks_note AS note,scheme,marks '
                         'FROM orenza_exam_paper_sections WHERE paper_id=? ORDER BY position', (paper_id,), all_rows=True)
        questions = question_rows(query, user, paper=paper_id)
        for section in sections:
            section['key'] = section.pop('section_key')
            section['questions'] = [question for question in questions if question['section'] == section['key']]
        siblings = [row['id'] for row in paper_rows(query, paper['course'])]
        index = siblings.index(paper_id)
        paper.update(subject=COURSES.get(paper['course'], {}).get('title', paper['course']), sections=sections,
                     questions=len(questions),
                     previous=siblings[index - 1] if index > 0 else None,
                     next=siblings[index + 1] if index + 1 < len(siblings) else None)
        return jsonify(paper=paper)

    @app.get('/api/exam-preparation/questions')
    @signed_in
    def exam_question_list(user):
        course, paper, section = course_argument(), request.args.get('paper') or None, request.args.get('section') or None
        if not course and not paper:
            return error('Choose a subject or a question paper.', 400)
        if (paper and not PAPER_ID.fullmatch(paper)) or (section and not SECTION_KEY.fullmatch(section)):
            return error('Question paper not found.', 404)
        return jsonify(questions=question_rows(query, user, course=course, paper=paper, section=section))

    @app.get('/api/exam-preparation/important-questions')
    @signed_in
    def important_questions(user):
        course = course_argument()
        if not course:
            return error('Subject not found.', 404)
        questions = question_rows(query, user, course=course)
        repeated, single = repeated_questions(answer_units(questions))
        marked = [question for question in questions if question['important']]
        # Important questions an administrator typed in the admin panel (not tied to a paper).
        admin_questions, _ = exam_rows(query, course_subjects(query).get(course, []))
        return jsonify(repeated=repeated, single=single, marked=marked, adminQuestions=admin_questions,
                       papers=len({question['paperId'] for question in questions}))

    def question_exists(question_id):
        return isinstance(question_id, str) and QUESTION_ID.fullmatch(question_id) and query(
            'SELECT 1 AS found FROM orenza_exam_questions WHERE question_id=?', (question_id,), one=True)

    def toggle(table, column, user, question_id, value):
        exists = query(f'SELECT 1 AS found FROM {table} WHERE user_id=? AND question_id=?', (user['id'], question_id), one=True)
        if table == 'orenza_bookmarked_questions':
            if value and not exists:
                query(f'INSERT INTO {table} (user_id,question_id,created_ms) VALUES (?,?,?)', (user['id'], question_id, now_ms()))
            elif not value and exists:
                query(f'DELETE FROM {table} WHERE user_id=? AND question_id=?', (user['id'], question_id))
        elif exists:
            query(f'UPDATE {table} SET {column}=?,updated_ms=? WHERE user_id=? AND question_id=?',
                  (int(value), now_ms(), user['id'], question_id))
        else:
            query(f'INSERT INTO {table} (user_id,question_id,{column},updated_ms) VALUES (?,?,?,?)',
                  (user['id'], question_id, int(value), now_ms()))
        connection().commit()

    @app.get('/api/exam-preparation/bookmarks')
    @signed_in
    def bookmark_list(user):
        course = request.args.get('course')
        if course and course not in COURSES:
            return error('Subject not found.', 404)
        ids = [row['question_id'] for row in query(
            'SELECT question_id FROM orenza_bookmarked_questions WHERE user_id=? ORDER BY created_ms DESC',
            (user['id'],), all_rows=True)]
        return jsonify(questions=question_rows(query, user, course=course or None, ids=ids))

    @app.post('/api/exam-preparation/bookmarks')
    @signed_in
    def save_bookmark(user):
        data = request.get_json(silent=True) or {}
        question_id = data.get('questionId')
        if not question_exists(question_id):
            return error('Question not found.', 404)
        if not isinstance(data.get('bookmarked'), bool):
            return error('bookmarked must be true or false.')
        toggle('orenza_bookmarked_questions', None, user, question_id, data['bookmarked'])
        return jsonify(questionId=question_id, bookmarked=data['bookmarked'])

    @app.post('/api/exam-preparation/progress')
    @signed_in
    def save_progress(user):
        data = request.get_json(silent=True) or {}
        question_id = data.get('questionId')
        if not question_exists(question_id):
            return error('Question not found.', 404)
        if not isinstance(data.get('completed'), bool):
            return error('completed must be true or false.')
        toggle('orenza_question_practice_progress', 'completed', user, question_id, data['completed'])
        return jsonify(questionId=question_id, completed=data['completed'])

    @app.get('/api/admin/exam/paper-questions')
    def admin_paper_questions():
        user = current_user()
        if not user:
            return error('Sign in first.', 401)
        if not access(query, user['id'])['admin']:
            return error('Only administrators can open this page.', 403)
        course = course_argument()
        if not course:
            return error('Subject not found.', 404)
        return jsonify(questions=question_rows(query, None, course=course))

    @app.post('/api/admin/exam/paper-questions/<question_id>/important')
    def mark_important(question_id):
        user = current_user()
        if not user:
            return error('Sign in first.', 401)
        if not access(query, user['id'])['admin']:
            return error('Only administrators can open this page.', 403)
        if not question_exists(question_id):
            return error('Question not found.', 404)
        important = (request.get_json(silent=True) or {}).get('important')
        if not isinstance(important, bool):
            return error('important must be true or false.')
        query('UPDATE orenza_exam_questions SET admin_important=? WHERE question_id=?', (int(important), question_id))
        connection().commit()
        return jsonify(questionId=question_id, important=important)
