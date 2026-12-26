"""Opt-in live MySQL account check. Uses unique test accounts and removes them.

Run from the project root: .runtime/python/python.exe backend/mysql_auth_check.py
Existing users are never modified. Startup adds sessions if it is missing.
"""
import os
import secrets
import sys
from contextlib import closing
from pathlib import Path

import pymysql
from werkzeug.security import generate_password_hash

sys.path.insert(0, str(Path(__file__).resolve().parent))
from app import create_app


def main():
    app = create_app({'DB_DRIVER': 'mysql', 'PRODUCTION': False})
    app.check_database()
    address = 'auth-check-' + secrets.token_hex(12)
    emails = [address + '@example.invalid', address + '-updated@example.invalid', address + '-werkzeug@example.invalid']
    password = secrets.token_urlsafe(24)
    replacement = secrets.token_urlsafe(24)
    with closing(pymysql.connect(host=os.getenv('DB_HOST', 'localhost'),
            port=int(os.getenv('DB_PORT', '3306')), user=os.getenv('DB_USER', 'Orenza'),
            password=os.getenv('DB_PASSWORD', ''), database=os.getenv('DB_NAME', 'orenza_ai_tutor'),
            autocommit=True)) as db:
        with db.cursor() as cursor:
            cursor.execute('SELECT COUNT(*) FROM users')
            before = cursor.fetchone()[0]
            try:
                client, other = app.test_client(), app.test_client()

                def post(path, data, status=200):
                    response = client.post('/api/auth/' + path, json=data)
                    assert response.status_code == status, f'{path}: expected {status}, got {response.status_code}'
                    return response.json

                account = dict(name='Temporary Auth Check', email=emails[0], password=password)
                post('register', account)
                assert client.get('/api/auth/me').json['user']['name'] == account['name']
                post('register', account, 409)
                post('login', {**account, 'password':'incorrect'}, 401)
                assert other.post('/api/auth/login', json=account).status_code == 200
                post('profile', dict(name='Updated Auth Check', email=emails[1]))
                assert client.get('/api/auth/me').json['user']['email'] == emails[1]
                post('change-password', dict(currentPassword='wrong', password=replacement), 400)
                post('change-password', dict(currentPassword=password, password=replacement))
                assert other.get('/api/auth/me').json['user'] is None
                assert client.get('/api/auth/me').json['user'] is not None
                token = post('forgot-password', dict(email=emails[1]))['resetToken']
                post('reset-password', dict(token=token, password=password))
                assert client.get('/api/auth/me').json['user'] is None
                post('reset-password', dict(token=token, password=password), 400)
                post('login', dict(email=emails[1], password=replacement), 401)
                post('login', dict(email=emails[1], password=password))
                post('logout', {})
                assert client.get('/api/auth/me').json['user'] is None
                cursor.execute('INSERT INTO users (full_name,email,password_hash) VALUES (%s,%s,%s)',
                               ('Temporary Existing-Format Check', emails[2], generate_password_hash(password)))
                post('login', dict(email=emails[2], password=password))
                print('Passed live MySQL: signup, duplicate/invalid login, session, profile, password change, recovery/reset, logout, Werkzeug password compatibility.')
                planner = client.get('/api/study/tasks')
                assert planner.status_code == 200
                catalog = planner.json['subjects']
                sample = dict(title='Temporary planner integration check', subjectId=catalog[0]['id'] if catalog else None,
                              date='2026-11-13', time='14:30', minutes=45, done=False)
                created = client.post('/api/study/tasks/save', json=dict(create=[sample]))
                assert created.status_code == 200, 'Create planner task failed'
                task = created.json['tasks'][0]
                device = app.test_client()
                assert device.post('/api/auth/login', json=dict(email=emails[2], password=password)).status_code == 200
                assert device.get('/api/study/tasks').json['tasks'][0] == task
                other.post('/api/auth/login', json=dict(email=emails[1], password=password))
                assert other.get('/api/study/tasks').json['tasks'] == []
                assert other.post('/api/study/tasks/save', json=dict(delete=[task['id']])).status_code == 404
                changed = client.post('/api/study/tasks/save', json=dict(update=[dict(id=task['id'], done=True)]))
                assert changed.status_code == 200
                assert device.get('/api/study/tasks').json['tasks'][0]['done'] is True
                imported = client.post('/api/study/tasks/save', json={'create':[sample], 'import':True})
                assert imported.status_code == 200 and imported.json['skipped'] == 1
                assert client.post('/api/study/tasks/save', json=dict(delete=[task['id']])).status_code == 200
                assert device.get('/api/study/tasks').json['tasks'] == []
                assert client.post('/api/preferences', json=dict(notifications=True, reminders=True)).status_code == 200
                assert device.get('/api/preferences').json['preferences']['reminders'] is True
                assert other.get('/api/preferences').json['preferences']['reminders'] is False
                groups = client.post('/api/groups/create', json=dict(name='Temporary group check', subject='Study')).json['groups']
                group = groups[0]
                assert other.get('/api/groups').json['groups'] == []
                session = dict(id=group['id'], title='Temporary session check', startsAt='2099-01-01T10:00:00.000Z')
                assert other.post('/api/groups/session', json=session).status_code == 403
                assert client.post('/api/groups/session', json=session).status_code == 201
                joined = other.post('/api/groups/join', json=dict(code=group['code']))
                assert joined.json['groups'][0]['members'] == 2
                assert joined.json['sessions'][0]['title'] == session['title']
                assert other.post('/api/groups/join', json=dict(code=group['code'])).json['groups'][0]['members'] == 2
                assert client.post('/api/learning/courses/python/enroll', json={}).status_code == 200
                assert client.post('/api/learning/courses/python/grade', json=dict(answer=1)).json['correct'] is True
                saved = device.get('/api/learning/progress').json
                assert saved['enrolled'] == ['python']
                assert saved['progress'] == [dict(id='python', attempts=1, correct=1)]
                assert len(saved['recent']) == 1
                assert saved['recent'][0]['courseId'] == 'python' and saved['recent'][0]['correct']
                assert len(saved['recent'][0]['date']) == 10
                assert other.get('/api/learning/progress').json == dict(enrolled=[], progress=[], recent=[], lessons=[])
                lesson = client.post('/api/learning/courses/python/lessons/1', json={'completed': True, 'bookmarked': True})
                assert lesson.status_code == 200 and lesson.json['lesson']['bookmarked']
                assert client.get('/api/learning/progress').json['lessons'][0]['completed']
                assert other.get('/api/learning/progress').json['lessons'] == []
                print('Passed live MySQL: preferences, group invitation and session permissions, enrollment, and quiz history.')
                print('Passed live MySQL planner: create, second-device reload, completion, account isolation, duplicate import, delete.')
            finally:
                # Only these randomly named test accounts belong to this check.
                cursor.execute('DELETE FROM study_tasks WHERE user_id IN (SELECT user_id FROM users WHERE email IN (%s,%s,%s))', emails)
                cursor.execute('DELETE FROM users WHERE email IN (%s,%s,%s)', emails)
                cursor.execute('SELECT COUNT(*) FROM users')
                after = cursor.fetchone()[0]
                print(f'Existing user count before/after: {before}/{after}. Temporary accounts removed.')


if __name__ == '__main__':
    main()
