import io
import unittest
from unittest.mock import patch

from flask import Flask, jsonify

from learning_api import register_learning_routes
from tutor_api import register_tutor_routes


class LearningApiTest(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config.update(TESTING=True, GROQ_API_KEY='test', GROQ_MODEL='test-model', GROQ_VISION_MODEL='test-vision')
        self.user = {'id': 1}
        error = lambda message, status=400: (jsonify(error=message), status)
        register_learning_routes(app, error)
        register_tutor_routes(app, lambda: self.user, error)
        self.client = app.test_client()

    def test_course_answer_hidden_until_graded(self):
        catalog = self.client.get('/api/learning/courses').json
        courses = catalog['courses']
        self.assertEqual(len(catalog['semesters']), 6)
        bca = [course for course in courses if course['semester']]
        self.assertEqual(len(bca), 23)
        self.assertEqual([sum(course['semester'] == number for course in bca) for number in range(1, 7)], [3, 3, 4, 4, 5, 4])
        for course in courses:
            self.assertNotIn('answer', course)
            url = f"/api/learning/courses/{course['id']}"
            guide = self.client.get(url).json['course']
            self.assertNotIn('answer', guide)
            self.assertNotIn('lesson', guide)
            modules = guide['modules']
            self.assertGreaterEqual(len(modules), 20)
            self.assertEqual([phase['number'] for phase in guide['phases']], [1, 2, 3, 4, 5, 6])
            self.assertEqual(sum(phase['topics'] for phase in guide['phases']), len(modules))
            self.assertEqual([module['phase'] for module in modules], sorted(module['phase'] for module in modules))
            self.assertTrue(all(any(module['level'] == level for module in modules)
                                for level in ('Basic', 'Intermediate', 'Advanced')))
            self.assertEqual(len({module['number'] for module in modules}), len(modules))
            self.assertEqual(course['modules'], modules)
            self.assertTrue(all(set(item) == {'number', 'title', 'level', 'phase'} for item in modules))
            for lesson in guide['lessons']:
                self.assertTrue(lesson['title'])
                self.assertEqual([item['marks'] for item in lesson['questions']], [2, 2, 5, 5, 10, 10])
                self.assertEqual(len({item['question'] for item in lesson['questions']}), 6)
                self.assertTrue(all(item['question'] and item['answer'] for item in lesson['questions']))
            results = [self.client.post(f'{url}/grade', json={'answer': index}).json for index in range(3)]
            self.assertEqual(sum(result['correct'] for result in results), 1)
            self.assertEqual(self.client.post(f'{url}/grade', json={'answer': True}).status_code, 400)
        self.assertEqual(self.client.get('/api/learning/courses/missing').status_code, 404)

    def test_python_follows_the_phased_syllabus(self):
        response = self.client.get('/api/learning/courses/python').json['course']
        self.assertEqual(response['modules'][0], dict(number=101, title='What is Python?', level='Basic', phase=1))
        self.assertEqual(response['modules'][-1]['title'], 'Build a mini-project')
        self.assertEqual([(phase['title'], phase['days'], phase['level']) for phase in response['phases']], [
            ('Python fundamentals', '1–5', 'Beginner'), ('Programming logic', '6–10', 'Beginner'),
            ('Core Python', '11–15', 'Intermediate'), ('Advanced Python', '16–20', 'Intermediate to Advanced'),
            ('Professional Python', '21–25', 'Advanced'), ('Real-world development', '26–30', 'Practical')])

    def test_exam_catalog_has_materials_for_every_subject(self):
        data = self.client.get('/api/learning/exam').json
        for semesters in data['catalog'].values():
            for subjects in semesters.values():
                for subject in subjects:
                    self.assertEqual(len(data['materials'][subject]['units']), 4)
                    # No made-up questions: only real papers and admin-added questions are shown.
                    self.assertNotIn('questions', data['materials'][subject])

    @patch('groq_service.completion_text', return_value='A study explanation.')
    def test_tutor_handles_image_text_auth_and_cooldown(self, provider):
        url = '/api/tutor/ask'
        self.user = None
        self.assertEqual(self.client.post(url, data={'question': 'Explain.'}).status_code, 401)
        self.user = {'id': 1}
        self.assertEqual(self.client.post(url, data={'image': (io.BytesIO(b'wrong'), 'study.png')}).status_code, 400)
        response = self.client.post(url, data={
            'question': 'Explain this.',
            'image': (io.BytesIO(b'\x89PNG\r\n\x1a\n'), 'study.png'),
        })
        self.assertEqual(response.json['answer'], 'A study explanation.')
        payload = provider.call_args.args[1]
        self.assertEqual(payload['model'], 'test-vision')
        content = payload['messages'][-1]['content']
        self.assertEqual(content[0], {'type': 'text', 'text': 'Explain this.'})
        self.assertTrue(content[1]['image_url']['url'].startswith('data:image/png;base64,'))
        self.assertEqual(self.client.post(url, data={'question': 'Explain.'}).status_code, 429)
        provider.assert_called_once()

    @patch('groq_service.completion_text', return_value='Let’s try a second example.')
    def test_tutor_bounded_followup(self, provider):
        import json
        history = [dict(role='user', text='What is a loop?'), dict(role='assistant', text='A repeated operation.')]
        for invalid in [{}, history * 6, [dict(role='system', text='test'), history[1]]]:
            result = self.client.post('/api/tutor/ask', data=dict(question='Another?', history=json.dumps(invalid)))
            self.assertEqual(result.status_code, 400)
        response = self.client.post('/api/tutor/ask', data=dict(question='Another?', history=json.dumps(history)))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(provider.call_args.args[1]['messages'][2], dict(role='assistant', content='A repeated operation.'))
