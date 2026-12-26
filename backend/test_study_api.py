from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from app import create_app


class StudyTaskTests(unittest.TestCase):
    schema = 'current'

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.temp.name) / 'planner.sqlite')
        self.app = create_app(dict(TESTING=True, DB_DRIVER='sqlite', AUTH_SCHEMA=self.schema, SQLITE_PATH=self.path))
        self.app.check_database()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO subjects (subject_id,subject_name,semester) VALUES (900,'Mathematics',3)")
        self.client = self.app.test_client()
        self.account = dict(name='Planner Test', email='planner@example.com', password='planner-password-123')
        self.client.post('/api/auth/register', json=self.account)
        self.task = dict(title='Revise matrices', subjectId=900, date='2026-11-13', time='09:30', minutes=45, done=False)

    def tearDown(self):
        self.temp.cleanup()

    def save(self, data, client=None):
        return (client or self.client).post('/api/study/tasks/save', json=data)

    def test_create_complete_reopen_delete_and_second_device(self):
        response = self.save(dict(create=[self.task]))
        self.assertEqual(response.status_code, 200)
        task = response.json['tasks'][0]
        self.assertEqual((task['subject'], task['time'], task['minutes']), ('Mathematics', '09:30', 45))
        second = self.app.test_client()
        second.post('/api/auth/login', json=self.account)
        self.assertEqual(second.get('/api/study/tasks').json['tasks'], [task])
        for done in (True, False):
            result = self.save(dict(update=[dict(id=task['id'], done=done)]))
            self.assertEqual(result.status_code, 200)
            self.assertEqual(second.get('/api/study/tasks').json['tasks'][0]['done'], done)
        self.assertEqual(self.save(dict(delete=[task['id']])).status_code, 200)
        self.assertEqual(second.get('/api/study/tasks').json['tasks'], [])

    def test_authentication_and_account_isolation(self):
        anonymous = self.app.test_client()
        self.assertEqual(anonymous.get('/api/study/tasks').status_code, 401)
        self.assertEqual(self.save(dict(create=[self.task]), anonymous).status_code, 401)
        own = self.save(dict(create=[self.task])).json['tasks'][0]
        foreign = self.app.test_client()
        foreign.post('/api/auth/register', json={**self.account, 'email':'other@example.com'})
        self.assertEqual(foreign.get('/api/study/tasks').json['tasks'], [])
        self.assertEqual(self.save(dict(update=[dict(id=own['id'], done=True)]), foreign).status_code, 404)
        self.assertEqual(self.save(dict(delete=[own['id']]), foreign).status_code, 404)
        result = self.save(dict(create=[{**self.task, 'title':'Another task'}], delete=['2147483647']))
        self.assertEqual(result.status_code, 404)
        self.assertEqual(self.client.get('/api/study/tasks').json['tasks'], [own])

    def test_planner_offers_every_course_once(self):
        with self.app.app_context():
            db = sqlite3.connect(self.app.config['SQLITE_PATH'])
            # A duplicate row and an older name both belong to existing catalog courses.
            db.execute("INSERT INTO subjects (subject_id,subject_name,semester) VALUES (901,'Python Programming',3)")
            db.execute("INSERT INTO subjects (subject_id,subject_name,semester) VALUES (902,'Internet Technology',4)")
            db.commit(); db.close()
        self.app.check_database()
        data = self.client.get('/api/study/tasks').json
        names = [item['name'] for item in data['subjects']]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(names[:3], ['Computer Architecture', 'Discrete Structure', 'Problem Solving Technique'])
        self.assertIn('Mathematics', names)
        self.assertEqual(len(names), 25)  # 24 catalog courses and the fixture subject
        python = next(item for item in data['subjects'] if item['name'] == 'Python Programming')
        internet = next(item for item in data['subjects'] if item['name'] == 'Internet Technologies')
        saved = self.client.post('/api/study/tasks/save', json={'create': [dict(self.task, subjectId=python['id'])]}).json['tasks']
        self.assertEqual(saved[0]['subject'], 'Python Programming')
        with self.app.app_context():
            db = sqlite3.connect(self.app.config['SQLITE_PATH'])
            db.execute('UPDATE study_tasks SET subject_id=901'); db.commit(); db.close()
        task = self.client.get('/api/study/tasks').json['tasks'][0]
        self.assertEqual((task['subjectId'], task['subject']), (python['id'], 'Python Programming'))
        self.assertNotEqual(internet['id'], 902)

    def test_import_deduplication_and_general_subject(self):
        imported = {**self.task, 'subjectId':None, 'subject':'Old Subject', 'done':True}
        first = self.save({'create':[imported, imported], 'import':True})
        self.assertEqual(first.status_code, 200)
        self.assertEqual((first.json['inserted'], first.json['skipped']), (1, 1))
        task = first.json['tasks'][0]
        self.assertEqual(task['title'], 'Old Subject: Revise matrices')
        self.assertEqual(task['subject'], 'General Study')
        self.assertTrue(task['done'])
        self.save(dict(update=[dict(id=task['id'], done=False)]))
        again = self.save({'create':[imported], 'import':True})
        self.assertEqual(again.json['inserted'], 0)
        self.assertFalse(again.json['tasks'][0]['done'])

    def test_validation_and_atomic_batch(self):
        for fields in (dict(title=''), dict(title='x'*151), dict(date='not-a-date'), dict(date='2026-02-30'),
                       dict(time='25:00'), dict(minutes=True), dict(minutes=9), dict(minutes=481),
                       dict(subjectId=999), dict(done='true')):
            with self.subTest(fields=fields):
                self.assertEqual(self.save(dict(create=[{**self.task, **fields}])).status_code, 400)
        self.assertEqual(self.save(dict(create=[self.task, {**self.task, 'minutes':0}])).status_code, 400)
        self.assertEqual(self.client.get('/api/study/tasks').json['tasks'], [])
        self.assertEqual(self.save(dict(create=[self.task]*51)).status_code, 400)
        self.assertEqual(self.save(dict(update=[dict(id="1 OR 1=1", done=True)])).status_code, 400)

    def test_batch_larger_than_auth_body_limit(self):
        batch = [{**self.task, 'title':f'Task {index} ' + 'x'*100} for index in range(30)]
        response = self.save(dict(create=batch))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json['tasks']), 30)


class LegacyStudyTaskTests(StudyTaskTests):
    schema = 'legacy'


if __name__ == '__main__':
    unittest.main()
