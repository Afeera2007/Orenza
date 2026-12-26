import json
import unittest
from unittest.mock import patch

from flask import Flask, jsonify

from tutor_api import register_tutor_routes
from tutor_engine import build_instructions, detect_intent, understand

PYTHON = 'Python Programming'
JAVA = 'Object Oriented Programming Using Java'


def conversation(questions, selected=''):
    history, results = [], []
    for question in questions:
        results.append(understand(question, history, selected))
        history += [dict(role='user', content=question), dict(role='assistant', content='Answer.')]
    return results


class SubjectDetectionTest(unittest.TestCase):
    def test_spec_examples_reach_the_right_course(self):
        expected = {
            'python': ['What is Python?', 'Features of Python', 'Explain list in Python', 'Give example of tuple',
                       'Difference between list and tuple', 'Write a program to check palindrome',
                       'Explain loops for 10 marks'],
            'database': ['What is normalization?', 'Explain normalization for 10 marks',
                         'Difference between primary key and foreign key', 'Explain ER diagram',
                         'Types of database models'],
            'networks': ['What is computer network?', 'Explain OSI model', 'Difference between TCP and UDP',
                         'Types of network topology'],
            'operating-system': ['What is an operating system?', 'Explain deadlock', 'Explain process scheduling',
                                 'Difference between paging and segmentation'],
            'ai': ['What is artificial intelligence?', 'Explain intelligent agents', 'Explain A* algorithm',
                   'Difference between AI and ML'],
            'machine-learning': ['What is machine learning?', 'Explain supervised learning',
                                 'Difference between supervised and unsupervised learning', 'Explain overfitting',
                                 'normalization in machine learning'],
            'java': ['What is polymorphism?', 'Explain inheritance', 'Difference between method overloading and overriding',
                     'Explain exception handling in Java'],
            'ethical-hacking': ['explain sql injection'],
            'data-structures': ['what is a stack'],
        }
        for course, questions in expected.items():
            for question in questions:
                with self.subTest(question=question):
                    self.assertEqual(understand(question).subject, course)

    def test_selected_course_decides_shared_terms_but_not_clear_subjects(self):
        self.assertEqual(understand('explain loops', selected_title=JAVA).subject, 'java')
        self.assertEqual(understand('explain loops', selected_title=PYTHON).subject, 'python')
        self.assertEqual(understand('what is a tuple', selected_title='Database Management System').subject, 'database')
        self.assertEqual(understand('what is a tuple', selected_title=PYTHON).subject, 'python')
        # A clearly different subject wins over the selected course, and a named subject always wins.
        self.assertEqual(understand('explain deadlock', selected_title=PYTHON).subject, 'operating-system')
        self.assertEqual(understand('normalization in machine learning', selected_title='Database Management System').subject,
                         'machine-learning')
        self.assertIsNone(understand('hello').subject)


class IntentTest(unittest.TestCase):
    def test_intents_and_marks(self):
        cases = {
            'What is Python?': ('definition', None), 'Define deadlock': ('definition', None),
            'Features of Python': ('features', None), 'Types of database models': ('types', None),
            'Advantages of DBMS': ('advantages', None), 'Limitations of the waterfall model': ('disadvantages', None),
            'Advantages and disadvantages of cloud': ('pros_cons', None), 'Applications of AI': ('applications', None),
            'Difference between TCP and UDP': ('difference', None), 'paging vs segmentation': ('difference', None),
            'Give example of tuple': ('example', None), 'Draw the OSI model diagram': ('diagram', None),
            'Write a program to check palindrome': ('program', None), 'Calculate 2^10': ('calculation', None),
            'Explain Python from basics in detail': ('detailed', None), 'Explain deadlock': ('explain', None),
            'Now explain deadlock': ('explain', None), 'Explain the third feature': ('explain', None),
            'Explain loops for 10 marks': ('marks', 10), 'normalization 5 marks': ('marks', 5),
            'what is a stack 2 marks': ('marks', 2),
        }
        for question, expected in cases.items():
            with self.subTest(question=question):
                self.assertEqual(detect_intent(question), expected)

    def test_compared_items_and_topic(self):
        result = understand('Difference between primary key and foreign key')
        self.assertEqual(result.items, ['primary key', 'foreign key'])
        self.assertEqual(understand('Explain normalization for 10 marks').topic, 'normalization')
        self.assertEqual(understand('What is an operating system?').topic, 'operating system')


class ContextTest(unittest.TestCase):
    def test_follow_ups_keep_subject_and_topic(self):
        results = conversation(['What is Python?', 'What are its features?', 'Explain the third feature', 'Give an example'])
        self.assertEqual([item.subject for item in results], ['python'] * 4)
        self.assertEqual([item.follow_up for item in results], [False, True, True, True])
        self.assertEqual([item.topic for item in results[1:]], ['python'] * 3)
        self.assertEqual([item.intent for item in results], ['definition', 'features', 'explain', 'example'])

    def test_new_subject_replaces_old_context(self):
        results = conversation(['What is normalization?', 'Explain its types', 'Now explain deadlock', 'its conditions',
                                'What is supervised learning?', 'give an example'])
        self.assertEqual([item.subject for item in results],
                         ['database', 'database', 'operating-system', 'operating-system', 'machine-learning',
                          'machine-learning'])
        self.assertTrue(results[2].switched)
        self.assertEqual(results[2].topic, 'deadlock')
        self.assertEqual(results[5].topic, 'supervised learning')


class InstructionTest(unittest.TestCase):
    def test_instructions_carry_subject_format_and_safety(self):
        text, tokens = build_instructions(understand('What is normalization?'))
        self.assertIn('Subject: Database Management System', text)
        self.assertIn('20 to 45 words', text)
        self.assertGreaterEqual(tokens, 1500)
        text, _ = build_instructions(understand('Difference between TCP and UDP'))
        self.assertIn('Markdown comparison table', text)
        self.assertIn('Items to compare: tcp and udp', text)
        text, tokens = build_instructions(understand('Explain normalization for 10 marks'))
        self.assertIn('10-mark', text)
        self.assertIn('150 to 250 words', text)
        text, _ = build_instructions(understand('explain sql injection'))
        self.assertIn('authorised, legal lab work', text)
        text, _ = build_instructions(understand('What is polymorphism?'), 'simple')
        self.assertIn('very simple', text)
        follow = conversation(['What is Python?', 'its features'])[1]
        self.assertIn('follow-up question', build_instructions(follow)[0])


class TutorEndpointTest(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config.update(TESTING=True, GROQ_API_KEY='test', GROQ_MODEL='test-model', GROQ_VISION_MODEL='test-vision')
        register_tutor_routes(app, lambda: {'id': 7}, lambda message, status=400: (jsonify(error=message), status))
        self.client = app.test_client()

    @patch('groq_service.completion_text', return_value='Normalization organises tables to reduce redundancy.')
    def test_endpoint_returns_detected_subject_and_uses_engine_prompt(self, provider):
        history = [dict(role='user', text='What is polymorphism?'), dict(role='assistant', text='It means many forms.')]
        response = self.client.post('/api/tutor/ask', data=dict(question='What is normalization?', subject=JAVA,
                                                                history=json.dumps(history)))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['subject'], 'Database Management System')
        self.assertEqual(response.json['intent'], 'definition')
        payload = provider.call_args.args[1]
        self.assertIn('Subject: Database Management System', payload['messages'][0]['content'])
        self.assertIn('moved to a new subject', payload['messages'][0]['content'])
        self.assertEqual(payload['messages'][-1], dict(role='user', content='What is normalization?'))
        self.assertEqual(payload['max_completion_tokens'], 1500)

    def test_unknown_style_is_rejected(self):
        response = self.client.post('/api/tutor/ask', data=dict(question='What is Python?', style='poetic'))
        self.assertEqual(response.status_code, 400)


if __name__ == '__main__':
    unittest.main()
