import json
from contextlib import closing
from io import BytesIO
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from app import create_app


def profile(name):
    return {'name': name, 'email': name.lower() + '@example.invalid', 'password': 'temporary-explore-password'}


class ExploreTests(unittest.TestCase):
    def setUp(self):
        self.files = tempfile.TemporaryDirectory()
        self.addCleanup(self.files.cleanup)
        self.database = Path(self.files.name) / 'explore.sqlite'
        self.app = create_app({'TESTING': True, 'DB_DRIVER': 'sqlite', 'AUTH_SCHEMA': 'legacy',
                               'SQLITE_PATH': str(self.database), 'GROQ_API_KEY': '', 'GROQ_MODEL': ''})
        self.app.check_database()
        self.first = self.app.test_client()
        self.second = self.app.test_client()
        for client, name in ((self.first, 'Alex'), (self.second, 'Sam')):
            self.assertEqual(client.post('/api/auth/register', json=profile(name)).status_code, 200)

    def api(self, client, path, body=None, expected=200):
        response = client.get('/api/explore/' + path) if body is None else client.post('/api/explore/' + path, json=body)
        self.assertEqual(response.status_code, expected, response.get_data(as_text=True))
        return response.json

    def journey(self):
        return self.api(self.first, 'resources/omni/save', {
            'title': 'Binary search', 'content': {'subject': 'python', 'difficulty': 'Mixed', 'source': 'Halve the range.'}
        })['item']

    def test_private_omni_and_visual_records(self):
        self.api(self.app.test_client(), 'resources/visual', expected=401)
        session = self.journey()
        visual = self.api(self.first, 'resources/visual/save', {
            'title': session['title'], 'content': {'format': 'Algorithm', 'algorithm': 'Binary search'}
        })['item']
        path = 'omni/' + session['id']
        self.api(self.second, path + '/activity', {'mode': 'Visualize', 'reference': visual['id']}, 404)
        self.api(self.first, path + '/activity', {'mode': 'Visualize', 'reference': visual['id']})
        self.api(self.first, 'resources/visual/save', {'title': 'Invalid', 'content': {
            'format': 'Flowchart', 'nodes': [{'label': 'A', 'detail': 'A'}, {'label': 'B', 'detail': 'B'}],
            'edges': [[0, 8]]
        }}, 400)
        response_path = path + '/responses/Revise'
        self.api(self.second, response_path, expected=404)
        saved = self.api(self.first, response_path, {'body': 'Use sorted input.'})
        self.assertTrue(saved['activities']['Revise']['completed'])
        self.assertEqual(self.api(self.first, response_path)['body'], 'Use sorted input.')
        reopened = self.api(self.first, 'resources/omni/' + session['id'])['item']
        self.assertEqual(reopened['source'], 'Halve the range.')
        self.assertEqual(reopened['activities']['Visualize']['reference'], visual['id'])
        self.assertEqual(self.api(self.first, 'resources/visual/' + visual['id'])['item']['id'], visual['id'])

    def test_remove_journey_only_for_its_owner(self):
        session = self.journey()
        self.api(self.second, f"resources/omni/{session['id']}/delete", {})
        self.assertEqual([item['id'] for item in self.api(self.first, 'resources/omni')['items']], [session['id']])
        self.api(self.first, f"resources/omni/{session['id']}/delete", {})
        self.assertEqual(self.api(self.first, 'resources/omni')['items'], [])
        self.api(self.first, 'resources/omni/' + session['id'], expected=404)

    def test_removed_features_and_legacy_records(self):
        for route in ('exams', 'quest', 'resources/note'):
            self.api(self.first, route, expected=404)
        for route in ('exams/generate', 'notes/generate', 'ocr'):
            self.api(self.first, route, {}, 404)
        self.assertEqual(self.first.post('/api/presentations/assist', json={}).status_code, 404)
        session = self.journey()
        path = 'omni/' + session['id']
        self.api(self.first, path + '/activity', {'mode': 'Magic Notes'}, 400)
        user = self.first.get('/api/auth/me').json['user']['id']
        note = 'a' * 32
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute('INSERT INTO orenza_resources VALUES (?,?,?,?,?,?)',
                       (user, 'note', note, 'Legacy content', '{"body":"Previously saved explanation."}', 0))
            payload = json.loads(db.execute('SELECT payload FROM orenza_resources WHERE id=?', (session['id'],)).fetchone()[0])
            payload['activities'] = {'Learn': {'reference': note, 'completed': 1}}
            db.execute('UPDATE orenza_resources SET payload=? WHERE id=?', (json.dumps(payload), session['id']))
        self.api(self.first, 'resources/note/' + note, expected=404)
        self.assertEqual(self.api(self.first, path + '/responses/Learn')['body'], 'Previously saved explanation.')
        self.assertEqual([item['kind'] for item in self.api(self.first, 'activity')['activity']], ['omni'])

    def test_quiz_history_drafts_and_immutable_submission(self):
        config = {'subject': 'python', 'origin': 'catalog', 'difficulty': 'Mixed', 'count': 1}
        quiz = self.api(self.first, 'quizzes/generate', config)['quiz']
        self.assertNotIn('correct', quiz['questions'][0])
        self.assertNotIn('model', quiz['questions'][0])
        path = 'quizzes/' + quiz['id']
        self.api(self.second, path, expected=404)
        self.api(self.first, path + '/save', {'answers': {'1': 0}}, 400)
        self.api(self.first, path + '/save', {'answers': {'0': 0}})
        self.assertEqual(self.api(self.first, path)['quiz']['answers'], {'0': 0})
        self.assertEqual(self.first.get('/api/learning/progress').json['progress'], [])
        result = self.api(self.first, path + '/save', {'answers': {'0': 1}, 'submit': True})['quiz']
        self.assertIsInstance(result['questions'][0]['correct'], int)
        self.assertEqual(result['answers'], {'0': 1})
        self.assertEqual(self.api(self.first, path + '/save', {'answers': {'0': 0}, 'submit': True})['quiz'], result)
        self.assertEqual(self.first.get('/api/learning/progress').json['progress'], [
            {'id': 'python', 'attempts': 1, 'correct': int(result['questions'][0]['correct'] == 1)}
        ])
        self.assertEqual(self.second.get('/api/learning/progress').json['progress'], [])
        self.assertEqual(self.api(self.first, 'quizzes')['quizzes'][0]['id'], quiz['id'])
        self.assertEqual(self.api(self.second, 'quizzes')['quizzes'], [])
        retry = self.api(self.first, path + '/retry', {})['quiz']
        self.assertNotEqual(retry['id'], quiz['id'])
        self.assertEqual(retry['answers'], {})

    def test_arena_two_accounts_reconnection_and_immutable_answers(self):
        config = {'mode':'1v1 challenge', 'subject':'python', 'difficulty':'Easy', 'count':1, 'seconds':8}
        code = self.api(self.first, 'arena/create', config)['room']['code']
        path = 'arena/' + code
        self.api(self.second, path + '/sync', {}, 403)
        self.api(self.second, 'arena/join', {'code': code})
        self.api(self.second, path + '/start', {}, 403)
        self.api(self.first, path + '/start', {}, 409)
        self.api(self.second, path + '/ready', {'ready': True})
        with patch('explore_arena.now_ms', return_value=100000):
            start = self.api(self.first, path + '/start', {})['room']
        self.assertEqual(start['stage'], 'starting')
        with patch('explore_arena.now_ms', return_value=104000):
            host = self.api(self.first, path + '/sync', {})['room']
            guest = self.api(self.second, path + '/sync', {})['room']
            self.assertEqual(host['question'], guest['question'])
            self.assertEqual(host['deadline'], guest['deadline'])
            self.assertNotIn('correct', guest['question'])
            choice = guest['question']['options'].index('True')
            payload = {'match': start['match'], 'index': 0, 'answer': choice}
            self.api(self.first, path + '/answer', payload)
            self.api(self.first, path + '/answer', dict(payload, answer=(choice + 1) % 3))
            self.api(self.second, path + '/answer', dict(payload, answer=(choice + 1) % 3))
            self.assertEqual(self.api(self.first, path + '/sync', {})['room']['chosen'], choice)
        with patch('explore_arena.now_ms', return_value=112000):
            self.api(self.second, path + '/answer', payload, 409)
            result = self.api(self.second, path + '/sync', {'match': start['match']})['room']
            self.assertEqual(result['stage'], 'finished')
            self.assertEqual([row['points'] for row in result['scores']], [100, 0])
        with closing(sqlite3.connect(self.database)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM orenza_arena_answers').fetchone()[0], 2)

    def test_omni_response_generation_and_validation(self):
        self.app.config.update(GROQ_API_KEY='test', GROQ_MODEL='test')
        endpoint = 'omni/' + self.journey()['id'] + '/generate'
        data = {'mode': 'Revise'}
        self.api(self.second, endpoint, data, 404)
        with patch('groq_service.completion_text', return_value='{"body":"Sorted input."}') as provider:
            self.assertEqual(self.api(self.first, endpoint, data)['body'], 'Sorted input.')
            self.assertEqual(provider.call_args.args[1]['response_format'], {'type': 'json_object'})
        with patch('groq_service.completion_text', return_value='{"body":""}'):
            self.api(self.second, 'quizzes/generate', {
                'subject': 'python', 'origin': 'ai', 'difficulty': 'Mixed', 'count': 1,
            }, 502)

    def test_background_results_are_private(self):
        self.app.config.update(GROQ_API_KEY='test', GROQ_MODEL='test')
        config = {'subject': 'python', 'origin': 'ai', 'difficulty': 'Mixed', 'count': 1}
        fixture = {'questions': [{'kind': 'multiple choice', 'topic': 'Binary search', 'difficulty': 'Easy',
                                  'prompt': 'Which range does binary search need?', 'options': ['Sorted', 'Unsorted', 'Empty'],
                                  'correct': 0, 'model': 'Binary search requires sorted input.', 'rubric': ['Sorted input']}]}
        with patch('groq_service.completion_text', return_value=json.dumps(fixture)):
            response = self.first.post('/api/explore/quizzes/generate', json=config, headers={'Prefer': 'respond-async'})
            self.assertEqual(response.status_code, 202)
            job = 'jobs/' + response.json['job']
            self.api(self.second, job, expected=404)
            for _ in range(60):
                result = self.api(self.first, job)
                if result['state'] == 'done':
                    break
                time.sleep(.025)
        self.assertEqual(result['state'], 'done')
        question, = result['result']['quiz']['questions']
        self.assertEqual(question['prompt'], fixture['questions'][0]['prompt'])
        self.assertNotIn('correct', question)

    def test_upstream_quota_message(self):
        self.app.config.update(GROQ_API_KEY='test', GROQ_MODEL='test')
        limit = HTTPError('https://example.invalid', 429, 'Too Many Requests', {},
                          BytesIO(b'{"error":{"code":"insufficient_quota"}}'))
        endpoint = 'omni/' + self.journey()['id'] + '/generate'
        with patch('groq_service.completion_text', side_effect=limit):
            data = self.api(self.first, endpoint, {'mode': 'Learn'}, 503)
        self.assertIn('limiting requests', data['error'])
