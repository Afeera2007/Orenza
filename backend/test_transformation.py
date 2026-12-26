"""Regression checks for Groq-backed and account-owned study workflows."""
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from app import create_app
from groq_service import completion_text


class TransformationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.app = create_app(dict(TESTING=True, DB_DRIVER='sqlite',
                                   SQLITE_PATH=str(Path(self.tmp.name) / 'test.sqlite'),
                                   GROQ_API_KEY='', GROQ_MODEL='', GROQ_VISION_MODEL=''))
        self.app.check_database()
        self.first = self.app.test_client()
        self.second = self.app.test_client()
        for client, name in ((self.first, 'Alex'), (self.second, 'Sam')):
            self.assertEqual(client.post('/api/auth/register',
                             json=dict(name=name, email=f'{name}@example.invalid', password='Test-Learner-123')).status_code, 200)

    def configure(self):
        self.app.config.update(GROQ_API_KEY='fixture', GROQ_MODEL='test-model')

    def test_transport_contract(self):
        result = {'choices': [{'finish_reason': 'stop', 'message': {'content': '{"ok":true}'}}]}
        with patch('groq_service.urlopen', return_value=BytesIO(json.dumps(result).encode())) as upstream:
            self.assertEqual(completion_text('fixture', {'model':'test-model'}), '{"ok":true}')
        sent = upstream.call_args.args[0]
        self.assertEqual(sent.full_url, 'https://api.groq.com/openai/v1/chat/completions')
        self.assertEqual(sent.get_header('Authorization'), 'Bearer fixture')
        self.assertEqual(sent.get_header('User-agent'), 'Orenza-AI-Tutor/1.0')
        self.assertEqual(upstream.call_args.kwargs['timeout'], 30)

    def test_tutor_history_opt_in_and_account_ownership(self):
        payload = {'question': 'Explain Python generators.', 'style': 'simple', 'save': 'yes'}
        response = self.first.post('/api/tutor/ask', data=payload)
        self.assertEqual(response.status_code, 503)
        self.assertIn('configuration required', response.json['error'])
        self.configure()
        with patch('groq_service.completion_text', return_value='A generator yields values as needed.'):
            reply = self.first.post('/api/tutor/ask', data=payload)
            self.assertEqual(reply.status_code, 200)
            replacement = self.second.post('/api/tutor/ask', data=dict(payload, replaceTurn=reply.json['turnId']))
            self.assertEqual(replacement.status_code, 404)
        self.assertEqual(self.first.get('/api/tutor/history').json['turns'][0]['style'], 'simple')
        self.assertEqual(self.second.get('/api/tutor/history').json['turns'], [])
        self.assertEqual(self.first.post('/api/tutor/history/clear', json={}).json['turns'], [])
        self.assertEqual(self.first.get('/api/tutor/history').json['turns'], [])

    def test_topic_progress_is_account_owned(self):
        base = '/api/learning/courses/python/lessons/'
        for number in (101, 104):
            self.assertEqual(self.first.post(base + str(number), json={'bookmarked': True}).status_code, 200)
            self.assertEqual(self.first.post(base + str(number), json={'completed': True}).status_code, 200)
        modules = {row['number']: row for row in self.first.get('/api/learning/progress').json['lessons']}
        self.assertEqual(set(modules), {101, 104})
        self.assertTrue(all(row['completed'] and row['bookmarked'] for row in modules.values()))
        for missing in ('4', '999'):
            self.assertEqual(self.first.post(base + missing, json={'completed': True}).status_code, 404)
        self.assertEqual(self.second.get('/api/learning/progress').json['lessons'], [])

    def test_syllabus_lessons_reuse_library_or_generate_once(self):
        base = '/api/learning/courses/python/lessons/'
        library = self.first.get(base + '101').json['lesson']
        self.assertEqual(library['source'], 'library')
        self.assertTrue(library['overview'] and library['exercise']['solution'])
        self.assertIsNone(self.first.get(base + '102').json['lesson'])
        self.assertEqual(self.first.post(base + '102/generate', json={}).status_code, 503)
        self.configure()
        fixture = dict(definition='Python was created by Guido van Rossum.', overview='Python appeared in 1991.\n\nIt is readable.',
                       keyPoints=['Readable syntax', 'Interpreted', 'Large standard library'],
                       example='```python\nimport sys\nprint(sys.version)\n```', exampleNote='Prints the version.',
                       application='Used for automation.', commonMistake='Confusing Python 2 and 3.',
                       examPoints='Name the creator and features.',
                       exercise=dict(prompt='List three features.', hint='Think about syntax.', solution='Readable, interpreted, portable.'),
                       check=dict(question='Who created Python?', options=['Guido van Rossum', 'James Gosling', 'Dennis Ritchie', 'Brendan Eich'],
                                  answer=0, explanation='Guido van Rossum released Python in 1991.'),
                       summary='Python is a readable, general-purpose language.')
        with patch('groq_service.completion_text', return_value=json.dumps(fixture)) as provider:
            lesson = self.first.post(base + '102/generate', json={}).json['lesson']
            self.assertEqual(lesson['source'], 'generated')
            self.assertEqual(lesson['example'], 'import sys\nprint(sys.version)')
            self.assertEqual(lesson['check']['options'][lesson['check']['answer']], 'Guido van Rossum')
            self.assertEqual(self.second.get(base + '102').json['lesson'], lesson)
            self.assertEqual(self.second.post(base + '102/generate', json={}).json['lesson'], lesson)
            self.assertEqual(provider.call_count, 1)
            material = json.loads(provider.call_args.args[1]['messages'][-1]['content'])
            self.assertEqual((material['topic'], material['previousTopic'], material['position']),
                             ('History and features of Python', 'What is Python?', 'Topic 2 of 47'))
        invalid_json = HTTPError('https://api.groq.com', 400, 'Bad Request', {},
                                 BytesIO(b'{"error":{"code":"json_validate_failed"}}'))
        with patch('groq_service.completion_text', side_effect=[invalid_json, json.dumps(fixture)]) as provider:
            self.assertEqual(self.second.post(base + '104/generate', json={}).status_code, 200)
            self.assertEqual(provider.call_count, 2)
        time.sleep(6.1)  # per-account AI cooldown
        broken = dict(fixture, keyPoints=['Only one'])
        with patch('groq_service.completion_text', return_value=json.dumps(broken)):
            self.assertEqual(self.second.post(base + '103/generate', json={}).status_code, 502)
        self.assertIsNone(self.first.get(base + '103').json['lesson'])
        self.assertEqual(self.app.test_client().get(base + '101').status_code, 401)

    def test_planner_edit_and_service_validation(self):
        endpoint = '/api/study/tasks/save'
        task = {'title':'Review', 'date':'2026-11-28', 'time':'09:00', 'priority':'High'}
        saved = self.first.post(endpoint, json={'create': [task]}).json['tasks'][0]
        edit = {'update': [{'id':saved['id'], 'edit':dict(task, title='Review Python', priority='Low')}]}
        self.assertEqual(self.second.post(endpoint, json=edit).status_code, 404)
        updated = self.first.post(endpoint, json=edit).json['tasks'][0]
        self.assertEqual((updated['title'], updated['priority']), ('Review Python', 'Low'))
        self.configure()
        valid = dict(tasks=[dict(title='Summarize', minutes=20, priority='High')])
        with patch('groq_service.completion_text', return_value=json.dumps(valid)):
            self.assertEqual(self.first.post('/api/study/plan', json={'goal':'Revise units','minutes':30}).json, valid)
            self.assertEqual(self.second.post('/api/study/plan', json={'goal':'Revise units','minutes':15}).status_code, 502)

    def test_omni_brief_validation_and_ownership(self):
        journey = self.first.post('/api/explore/resources/omni/save', json={
            'title':'Python loops', 'content':{'subject':'python', 'difficulty':'Easy'}}).json['item']
        endpoint = f"/api/explore/omni/{journey['id']}/brief"
        self.assertEqual(self.second.post(endpoint, json={}).status_code, 404)
        self.configure()
        fixture = {'explanation':'Loops repeat steps.', 'notes':'Review for and while.', 'concepts':['For','While','Break'],
                   'plan':['Read a loop', 'Write one loop'],
                   'questions':[dict(prompt=f'Loop question {i}?', topic='Loops', difficulty='easy', kind='Multiple-Choice',
                                     options=['Correct choice','Choice B','Choice C','Choice D'], correct=0,
                                     model='The loop repeats the body.', rubric=['Identify iteration']) for i in range(3)]}
        with patch('groq_service.completion_text', return_value=json.dumps(fixture)):
            response = self.first.post(endpoint, json={})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(len(response.json['questions']), 3)
        self.assertEqual(response.json['questions'][0]['kind'], 'multiple choice')
        self.assertNotIn('diagram', response.json)

    def test_group_links_are_members_only(self):
        group = self.first.post('/api/groups/create', json={'name':'Revision','subject':'Python'}).json['groups'][0]
        endpoint = f"/api/groups/{group['id']}/resources"
        self.assertEqual(self.second.get(endpoint).status_code, 403)
        self.second.post('/api/groups/join', json={'code':group['code']})
        self.assertEqual(self.first.post(endpoint, json={'title':'Bad URL','url':'javascript:alert(1)'}).status_code, 400)
        link = {'title':'Python handout','url':'https://example.invalid/python'}
        self.assertEqual(self.first.post(endpoint, json=link).status_code, 201)
        self.assertEqual(self.second.get(endpoint).json['links'][0]['title'], link['title'])
        member = self.second.get('/api/auth/me').json['user']['id']
        remove = f"/api/groups/{group['id']}/members/remove"
        self.assertEqual(self.second.post(remove, json={'userId':member}).status_code, 403)
        self.assertEqual(self.first.post(remove, json={'userId':member}).status_code, 200)
        self.assertEqual(self.second.get(endpoint).status_code, 403)
