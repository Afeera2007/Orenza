"""Account-owned, untimed multiple-choice practice quizzes."""
import json
import random

from explore_ai import number, object_value, require, text
from explore_api import dump, identifier, new_id, now_ms
from explore_content import (
    DIFFICULTIES, MULTIPLE_CHOICE_JSON, QUESTION_RULES, catalog_questions,
    checked_questions, course_subject, make_question, public_question, shuffled_objective,
)
from learning_api import COURSES, COURSE_MODULES
from streak import record_activity


def practice_questions(subject):
    questions = catalog_questions(subject)
    for module in COURSE_MODULES[subject]:
        if 'quiz' in module:
            prompt, correct, *distractors = module['quiz']
            difficulty = 'Easy' if module['level'] == 'Basic' else 'Medium'
            questions.append(make_question(prompt, module['title'], [correct, *distractors], 0, correct, difficulty))
    return questions


def quiz_content(serialized):
    content = json.loads(serialized)
    if isinstance(content, list):
        return None, content
    return content['course_id'], content['items']


def register_quizzes(w):
    def attempt(user, quiz_id, lock=False):
        row = w.query('SELECT id,title,questions,answers,submitted_ms FROM orenza_practice_quizzes '
                      'WHERE user_id=? AND id=?' + (w.lock if lock else ''),
                      (user, identifier(quiz_id)), one=True)
        require(row is not None, 'Practice quiz could not be found.', 404)
        return row

    def view(row):
        submitted = row['submitted_ms']
        _, questions = quiz_content(row['questions'])
        items = [public_question(question) for question in questions]
        if submitted is not None:
            for item, question in zip(items, questions):
                item.update(correct=question['correct'], model=question['model'])
        return dict(id=row['id'], title=row['title'], submitted=submitted,
                    questions=items, answers=json.loads(row['answers']))

    def create(user, title, course_id, questions):
        quiz_id = new_id()
        content = dump(dict(course_id=course_id, items=questions))
        row = dict(id=quiz_id, title=title, questions=content, answers='{}', submitted_ms=None)
        w.query('INSERT INTO orenza_practice_quizzes (user_id,id,title,questions,answers,created_ms) '
                'VALUES (?,?,?,?,?,?)', (user, quiz_id, title, row['questions'], row['answers'], now_ms()))
        w.commit()
        return dict(quiz=view(row))

    @w.route('/quizzes')
    def quiz_history(user, _):
        return dict(quizzes=w.query('SELECT id,title,submitted_ms AS submitted FROM orenza_practice_quizzes '
                                   'WHERE user_id=? ORDER BY created_ms DESC,id DESC LIMIT 40', (user,), all_rows=True))

    @w.route('/quizzes/generate', 'POST', background=True)
    def generate_quiz(user, data):
        subject = course_subject(data.get('subject'))
        title = COURSES[subject]['title']
        topic = text(data.get('topic', ''), 160, optional=True)
        source = text(data.get('source', ''), 10000, optional=True)
        count = number(data.get('count'), 1, 12)
        difficulty, origin = data.get('difficulty'), data.get('origin')
        require(difficulty in DIFFICULTIES and origin in ('catalog', 'ai'), 'Choose a difficulty and question source.')
        if origin == 'catalog':
            topics = [part.strip().casefold() for part in topic.split(',') if part.strip()]
            pool = [item for item in practice_questions(subject) if item['kind'] == 'multiple choice'
                    and (difficulty == 'Mixed' or item['difficulty'] == difficulty)
                    and (not topics or any(part in item['topic'].casefold() for part in topics))]
            require(len(pool) >= count, f'The course bank has {len(pool)} matching questions. Adjust the filters or choose AI generation.')
            questions = [shuffled_objective(item) for item in random.sample(pool, count)]
        else:
            questions = w.ai(user, 'Create a practice quiz with exactly the requested number of multiple-choice questions. '
                             'Return {"questions":[' + MULTIPLE_CHOICE_JSON + ']}.' + QUESTION_RULES,
                             dict(subject=title, topic=topic, source=source, difficulty=difficulty, count=count),
                             lambda result: checked_questions(result, count, ('multiple choice',), ''))
        return create(user, topic or title, subject, questions)

    @w.route('/quizzes/<quiz_id>')
    def get_quiz(user, _, quiz_id):
        return dict(quiz=view(attempt(user, quiz_id)))

    @w.route('/quizzes/<quiz_id>/save', 'POST')
    def save_quiz(user, data, quiz_id):
        w.begin()
        row = attempt(user, quiz_id, lock=True)
        if row['submitted_ms'] is None:
            course_id, questions = quiz_content(row['questions'])
            answers = object_value(data.get('answers'))
            require(answers.keys() <= {str(index) for index in range(len(questions))}, 'Choose a valid question.')
            answers = {index: number(choice, 0, len(questions[int(index)]['options']) - 1)
                       for index, choice in answers.items()}
            submit = data.get('submit', False)
            require(type(submit) is bool, 'Choose whether to submit the quiz.')
            row.update(answers=dump(answers), submitted_ms=now_ms() if submit else None)
            w.query('UPDATE orenza_practice_quizzes SET answers=?,submitted_ms=? WHERE user_id=? AND id=?',
                    (row['answers'], row['submitted_ms'], user, quiz_id))
            if submit and course_id is not None:
                for index, choice in answers.items():
                    w.query('INSERT INTO orenza_quiz_attempts (attempt_id,user_id,course_id,answer,correct) VALUES (?,?,?,?,?)',
                            (new_id(), user, course_id, choice, int(choice == questions[int(index)]['correct'])))
            if submit:
                record_activity(w.query, user)
        w.commit()
        return dict(quiz=view(row))

    @w.route('/quizzes/<quiz_id>/retry', 'POST')
    def retry_quiz(user, _, quiz_id):
        row = attempt(user, quiz_id)
        require(row['submitted_ms'] is not None, 'Submit your current quiz first.', 409)
        course_id, questions = quiz_content(row['questions'])
        return create(user, row['title'], course_id, questions)
