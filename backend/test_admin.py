import json
import sqlite3
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path

from app import create_app
import make_admin


class AdminTests(unittest.TestCase):
    schema = 'legacy'

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.temp.name) / 'admin.sqlite')
        self.app = create_app(dict(TESTING=True, DB_DRIVER='sqlite', AUTH_SCHEMA=self.schema, SQLITE_PATH=self.path))
        self.app.check_database()
        self.admin = self.account('Admin', 'admin@example.com')
        self.student = self.account('Student', 'student@example.com')
        with self.app.app_context():
            from admin_api import set_access
            set_access(self.app.query, self.admin_id, is_admin=True)
            self.app.connection().commit()

    def tearDown(self):
        self.temp.cleanup()

    def account(self, name, email):
        client = self.app.test_client()
        response = client.post('/api/auth/register', json=dict(name=name, email=email, password='password-12345'))
        self.assertEqual(response.status_code, 200)
        setattr(self, name.lower() + '_id', response.json['user']['id'])
        return client

    def get(self, client, path, expected=200):
        response = client.get('/api/' + path)
        self.assertEqual(response.status_code, expected, response.get_data(as_text=True))
        return response.json

    def post(self, client, path, body=None, expected=200):
        response = client.post('/api/' + path, json=body or {})
        self.assertEqual(response.status_code, expected, response.get_data(as_text=True))
        return response.json

    def test_only_admins_reach_admin_routes_and_role_is_reported(self):
        self.assertTrue(self.get(self.admin, 'auth/me')['user']['isAdmin'])
        self.assertFalse(self.get(self.student, 'auth/me')['user']['isAdmin'])
        for path in ('admin/overview', 'admin/students', 'admin/exam', 'admin/lessons', 'admin/announcements'):
            self.get(self.student, path, expected=403)
            self.get(self.app.test_client(), path, expected=401)
        self.post(self.student, f'admin/students/{self.admin_id}/block', {'blocked': True}, expected=403)
        self.post(self.student, 'announcements/save', expected=404)   # not a route at all
        self.post(self.student, 'admin/announcements/save', {'title': 'x', 'body': 'y'}, expected=403)

    def test_overview_and_student_list(self):
        self.post(self.student, 'learning/courses/python/enroll')
        overview = self.get(self.admin, 'admin/overview')
        self.assertEqual((overview['students'], overview['admins'], overview['enrollments']), (1, 1, 1))
        self.assertEqual(overview['popularCourses'], [{'title': 'Python Programming', 'count': 1}])
        listing = self.get(self.admin, 'admin/students?q=stud')
        self.assertEqual([row['email'] for row in listing['students']], ['student@example.com'])
        self.assertEqual((listing['students'][0]['courses'], listing['total']), (1, 1))
        self.assertEqual(self.get(self.admin, 'admin/students?q=%25')['students'], [])   # % is matched literally
        self.assertEqual(len(self.get(self.admin, 'admin/students')['students']), 2)

    def test_block_signs_out_and_stops_login_then_unblock(self):
        self.post(self.admin, f'admin/students/{self.student_id}/block', {'blocked': True})
        self.assertIsNone(self.get(self.student, 'auth/me')['user'])
        login = self.app.test_client().post('/api/auth/login', json=dict(email='student@example.com', password='password-12345'))
        self.assertEqual((login.status_code, login.json['error']), (403, 'This account has been blocked. Contact the administrator.'))
        wrong = self.app.test_client().post('/api/auth/login', json=dict(email='student@example.com', password='wrong-password'))
        self.assertEqual(wrong.status_code, 401)   # a wrong password never reveals that the account is blocked
        self.post(self.admin, f'admin/students/{self.student_id}/block', {'blocked': False})
        again = self.app.test_client().post('/api/auth/login', json=dict(email='student@example.com', password='password-12345'))
        self.assertEqual(again.status_code, 200)

    def test_admins_cannot_block_or_delete_themselves_or_other_admins(self):
        self.post(self.admin, f'admin/students/{self.admin_id}/block', {'blocked': True}, expected=400)
        self.post(self.admin, f'admin/students/{self.admin_id}/delete', expected=400)
        self.post(self.admin, 'admin/students/9999/delete', expected=404)

    def test_delete_removes_student_and_their_data(self):
        self.post(self.student, 'learning/courses/python/enroll')
        self.post(self.student, 'study/tasks/save', {'create': [dict(title='Revise', subjectId=None, date='2026-12-17',
                                                                       time='09:00', minutes=30, done=False)]})
        self.post(self.admin, f'admin/students/{self.student_id}/delete')
        with closing(sqlite3.connect(self.path)) as db:
            for table in ('users', 'study_tasks', 'orenza_enrollments', 'sessions'):
                column = 'id' if table == 'users' and self.schema == 'legacy' else 'user_id'
                self.assertEqual(db.execute(f'SELECT COUNT(*) FROM {table} WHERE {column}=?', (self.student_id,)).fetchone()[0], 0, table)
        self.assertIsNone(self.get(self.student, 'auth/me')['user'])

    def test_exam_content_is_managed_and_shown_to_students(self):
        content = self.get(self.admin, 'admin/exam?course=database')
        self.assertEqual((content['course'], content['questions'], content['papers']), ('database', [], []))
        self.post(self.admin, 'admin/exam/questions/save', dict(course='database', chapter='Normalization',
                                                                  question='Explain 3NF with an example.', marks=5, importance='High'))
        self.post(self.admin, 'admin/exam/questions/save', dict(course='database', question='Bad marks', marks=7, importance='High'),
                  expected=400)
        self.post(self.admin, 'admin/exam/papers/save', dict(course='database', year=2026, title='DBMS Model Paper',
                                                               content='Section A\n1. Define DBMS.'))
        content = self.get(self.admin, 'admin/exam?course=database')
        question = content['questions'][0]
        self.assertEqual((question['chapter'], question['marks']), ('Normalization', 5))
        self.post(self.admin, 'admin/exam/questions/save', dict(question, course='database', question='Explain BCNF.'))
        exam = self.get(self.student, 'learning/exam')['materials']['Database Management System']
        self.assertEqual(exam['official']['questions'][0]['question'], 'Explain BCNF.')
        self.assertIn('80-130 words', exam['official']['questions'][0]['guidance'])
        self.assertEqual(exam['official']['papers'][0]['title'], 'DBMS Model Paper')
        self.assertNotIn('official', self.get(self.student, 'learning/exam')['materials']['Python Programming'])
        self.post(self.admin, f"admin/exam/questions/{question['id']}/delete")
        self.post(self.admin, f"admin/exam/papers/{content['papers'][0]['id']}/delete")
        self.assertNotIn('official', self.get(self.student, 'learning/exam')['materials']['Database Management System'])

    def test_saved_ai_lessons_can_be_viewed_and_deleted(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('INSERT INTO orenza_lesson_content (course_id,lesson_number,title,payload,created_ms) VALUES (?,?,?,?,?)',
                       ('python', 101, 'What is Python?', json.dumps({'definition': 'A language.'}), int(time.time() * 1000)))
        listing = self.get(self.admin, 'admin/lessons?course=python')
        self.assertEqual([(row['number'], row['title']) for row in listing['lessons']], [(101, 'What is Python?')])
        self.assertEqual(next(row for row in listing['courses'] if row['id'] == 'python')['saved'], 1)
        self.assertEqual(self.get(self.admin, 'admin/lessons/python/101')['lesson']['content'], {'definition': 'A language.'})
        self.post(self.admin, 'admin/lessons/python/101/delete')
        self.get(self.admin, 'admin/lessons/python/101', expected=404)

    def test_announcements_reach_students(self):
        self.post(self.admin, 'admin/announcements/save', {'title': 'Exams', 'body': 'Semester exams start on 10 January.'})
        self.post(self.admin, 'admin/announcements/save', {'title': '', 'body': 'Missing title'}, expected=400)
        notice = self.get(self.student, 'announcements')['announcements'][0]
        self.assertEqual((notice['title'], notice['body']), ('Exams', 'Semester exams start on 10 January.'))
        self.post(self.admin, 'admin/announcements/save', {'id': notice['id'], 'title': 'Exams moved', 'body': 'Now 12 January.'})
        self.assertEqual(self.get(self.student, 'announcements')['announcements'][0]['title'], 'Exams moved')
        self.post(self.admin, f"admin/announcements/{notice['id']}/delete")
        self.assertEqual(self.get(self.student, 'announcements')['announcements'], [])
        self.get(self.app.test_client(), 'announcements', expected=401)

    def test_make_admin_command(self):
        original = make_admin.create_app
        make_admin.create_app = lambda: self.app
        try:
            self.assertEqual(make_admin.main(['student@example.com']), 0)
            self.assertTrue(self.get(self.student, 'auth/me')['user']['isAdmin'])
            self.assertEqual(make_admin.main(['student@example.com', '--remove']), 0)
            self.assertFalse(self.get(self.student, 'auth/me')['user']['isAdmin'])
            self.assertEqual(make_admin.main(['nobody@example.com']), 1)
            self.assertEqual(make_admin.main([]), 2)
        finally:
            make_admin.create_app = original


class CurrentSchemaAdminTests(AdminTests):
    schema = 'current'


if __name__ == '__main__':
    unittest.main()
