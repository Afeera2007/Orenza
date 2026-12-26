"""Curriculum questions and server-graded mission activities."""
import random

from explore_ai import array, number, object_value, require, text
from learning_api import COURSES

CHOICES = {
    'python': [
        ('What happens if you sum the same generator twice?', 'The second sum is zero', 'Both sums are always equal', 'The generator rewinds'),
        ('What happens to a file when an exception escapes its with open block?', 'It is closed', 'It remains open until restarted', 'Its contents are erased'),
        ('Which delay lets other asyncio tasks run while it waits?', 'await asyncio.sleep(1)', 'time.sleep(1)', 'A busy loop'),
    ],
    'web': [
        ('A card should adapt to the width of its wrapper. What should it use?', 'A container query', 'A viewport-only media query', 'A click listener'),
        ('Why use closest() in a delegated click handler?', 'A nested element can be the original target', 'It prevents every click from bubbling', 'It changes CSS specificity'),
        ('How can a search UI prevent stale results from replacing newer ones?', 'Check that the result belongs to the latest request', 'Always render responses in arrival order', 'Increase the font size'),
    ],
    'database': [
        ('Which function gives tied values the same rank and leaves gaps?', 'RANK()', 'ROW_NUMBER()', 'DENSE_RANK()'),
        ('Which column normally leads a composite index for a frequent date-only range query?', 'The date column', 'An unrelated status column', 'Any column, because order is irrelevant'),
        ('How can an update safely reserve one of the remaining seats?', 'Update atomically only when seats remain', 'Read and decrement without checking again', 'Use a SELECT alone'),
    ],
    'javascript': [
        ('What can a closure retain access to?', 'The variable bindings in its enclosing scope', 'Only the value it returned last', 'Every variable in the browser'),
        ('After synchronous JavaScript finishes, which typically runs first?', 'A queued promise microtask', 'A zero-delay timer task', 'The next user click task'),
        ('When can for await...of process an item from a stream?', 'As each item arrives', 'Only after the entire stream closes', 'Before any item arrives'),
    ],
}
DIFFICULTIES = ('Easy', 'Medium', 'Hard', 'Mixed')


def course_subject(value):
    require(isinstance(value, str) and value in COURSES, 'Choose a subject from the course catalog.')
    return value


def make_question(prompt, topic, options, correct, model, difficulty='Medium', kind='multiple choice'):
    return dict(prompt=prompt, topic=topic, options=options, correct=correct, model=model,
                rubric=[model], difficulty=difficulty, kind=kind)


def catalog_questions(subject):
    course = COURSES[subject]
    base = make_question(course['question'], course['title'], course['options'], course['answer'],
                         course['options'][course['answer']], 'Easy')
    questions = [base]
    for lesson, choice in zip(course['lessons'], CHOICES.get(subject, [])):
        topic = lesson['title']
        prompt, correct, *wrong = choice
        questions.append(make_question(prompt, topic, [correct, *wrong], 0, correct))
        questions.append(make_question(f'True or false? {wrong[0]} is the correct answer to: {prompt}',
                                       topic, ['True', 'False'], 1, correct, kind='true or false'))
    return questions


def shuffled_objective(question):
    indices = list(range(len(question['options'])))
    if question['kind'] != 'true or false':
        random.shuffle(indices)
    return {**question, 'options': [question['options'][index] for index in indices],
            'correct': indices.index(question['correct'])}


def checked_questions(result, count, kinds, topic):
    questions = []
    for item in array(result.get('questions'), count, count):
        item = object_value(item)
        kind = text(item.get('kind'), 30).casefold().replace('-', ' ')
        if kind == 'mcq':
            kind = 'multiple choice'
        require(kind in kinds, 'Unexpected question format.')
        options = [text(option, 300) for option in array(item.get('options'), 3, 5)]
        require(len(set(option.casefold() for option in options)) == len(options), 'Duplicate choices.')
        correct = number(item.get('correct'), 0, len(options) - 1)
        difficulty = text(item.get('difficulty'), 10).capitalize()
        require(difficulty in DIFFICULTIES[:3], 'Invalid difficulty.')
        question = make_question(text(item.get('prompt'), 700), topic or text(item.get('topic'), 160),
                                 options, correct, text(item.get('model'), 1300), difficulty, kind)
        question['rubric'] = [text(value, 250) for value in array(item.get('rubric'), 1, 6)]
        questions.append(shuffled_objective(question))
    require(len({question['prompt'].casefold() for question in questions}) == count, 'Duplicate prompts.')
    return questions


QUESTION_JSON = ('{"prompt":"question text","topic":"topic","kind":"requested type",'
                 '"options":["choices"],"correct":0,"model":"short answer explanation",'
                 '"rubric":["one short grading point"],"difficulty":"Easy"}')
MULTIPLE_CHOICE_JSON = QUESTION_JSON.replace('"requested type"', '"multiple choice"')
QUESTION_RULES = (' Use exactly the requested count and provide 3 to 5 distinct choices per question. '
                  'Use a zero-based correct index. '
                  'Select Easy, Medium, or Hard for each question. Give each question a distinct prompt '
                  'under 700 characters. Keep model explanations under 1300 characters. Include 1 to 6 rubric strings.')
QUESTION_FORMAT = '{"questions":[' + QUESTION_JSON + ']}.' + QUESTION_RULES


def public_question(question):
    return {field: value for field, value in question.items() if field not in ('correct', 'model', 'rubric')}

