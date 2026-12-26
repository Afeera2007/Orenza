import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from contextlib import closing
from werkzeug.security import generate_password_hash
sys.path.insert(0, str(Path(__file__).resolve().parent))
from app import create_app, digest, password_hash, verify_password


class AuthTests(unittest.TestCase):
    auth_schema = 'legacy'

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.app = create_app({'TESTING': True, 'DB_DRIVER': 'sqlite', 'AUTH_SCHEMA': self.auth_schema, 'SQLITE_PATH': str(Path(self.temp.name)/'test.sqlite')})
        self.app.check_database()
        self.client = self.app.test_client()
        self.account = dict(name='Learner', email='learner@example.com', password='test-password-123')

    def tearDown(self):
        self.temp.cleanup()

    def post(self, path, data):
        return self.client.post('/api/auth/' + path, json=data)

    def test_login_needs_the_registered_email_and_password(self):
        self.assertEqual(self.post('register', self.account).status_code, 200)
        self.client.post('/api/auth/logout')
        ok = self.post('login', {'email': self.account['email'], 'password': self.account['password']})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json['user']['email'], self.account['email'])
        self.client.post('/api/auth/logout')
        wrong = self.post('login', {'email': self.account['email'], 'password': 'different-pass-1'})
        self.assertEqual((wrong.status_code, wrong.json['error']), (401, 'Incorrect password. Please try again.'))
        missing = self.post('login', {'email': 'nobody@example.com', 'password': self.account['password']})
        self.assertEqual(missing.status_code, 401)
        self.assertIn('No account found', missing.json['error'])
        self.assertEqual(self.client.get('/api/auth/me').json['user'], None)

    def test_full_account_and_reset_flow(self):
        response = self.post('register', self.account)
        self.assertEqual(response.status_code, 200)
        self.assertIn('HttpOnly', response.headers['Set-Cookie'])
        self.assertNotIn('password', response.json['user'])
        self.assertEqual(self.client.get('/api/auth/me').json['user']['name'], 'Learner')
        self.assertEqual(self.post('register', self.account).status_code, 409)
        self.assertEqual(self.post('login', {**self.account, 'password':'incorrect'}).status_code, 401)
        token = self.post('forgot-password', {'email':self.account['email']}).json['resetToken']
        replacement = 'new-password-456'
        self.assertEqual(self.post('reset-password', {'token':token,'password':replacement}).status_code, 200)
        self.assertIsNone(self.client.get('/api/auth/me').json['user'])
        self.assertEqual(self.post('login', self.account).status_code, 401)
        self.assertEqual(self.post('login', {**self.account,'password':replacement}).status_code, 200)
        self.assertEqual(self.post('reset-password', {'token':token,'password':replacement}).status_code,400)
        self.assertEqual(self.post('logout',{}).status_code,200)
        self.assertIsNone(self.client.get('/api/auth/me').json['user'])

    @patch('reset_email.smtplib.SMTP')
    def test_production_password_reset_is_delivered_with_tls(self, smtp):
        self.app.config.update(
            PRODUCTION=True, SMTP_HOST='smtp.example.com', SMTP_FROM='reset@example.com',
            SMTP_USERNAME='mailer', SMTP_PASSWORD='smtp-test-password',
            PASSWORD_RESET_URL='https://orenza.example.com/',
        )
        self.assertEqual(self.post('register', self.account).status_code, 200)
        response = self.post('forgot-password', {'email': self.account['email']})
        unknown = self.post('forgot-password', {'email': 'unknown@example.com'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, unknown.json)
        self.assertNotIn('resetToken', response.json)
        smtp.assert_called_once_with('smtp.example.com', 587, timeout=8)
        smtp.return_value.starttls.assert_called_once()
        smtp.return_value.login.assert_called_once_with('mailer', 'smtp-test-password')
        message = smtp.return_value.send_message.call_args.args[0]
        self.assertEqual(message['To'], self.account['email'])
        import re
        token = re.search(r'https://orenza\.example\.com/\?reset=([a-f0-9]{64})', message.get_content()).group(1)
        self.assertEqual(self.post('reset-password', {'token': token, 'password': 'new-password-123'}).status_code, 200)
        self.assertEqual(self.post('reset-password', {'token': token, 'password': 'new-password-123'}).status_code, 400)

    @patch('app.send_password_reset', side_effect=OSError('offline'))
    def test_reset_delivery_failure_does_not_disclose_account(self, mail):
        self.app.config.update(
            SMTP_HOST='smtp.example.com', SMTP_FROM='reset@example.com',
            PASSWORD_RESET_URL='http://localhost:5173/',
        )
        self.assertEqual(self.post('register', self.account).status_code, 200)
        response = self.post('forgot-password', {'email': self.account['email']})
        unknown = self.post('forgot-password', {'email': 'unknown@example.com'})
        self.assertEqual(response.json, unknown.json)
        token = mail.call_args.args[2]
        self.assertEqual(self.post('reset-password', {'token': token, 'password': 'new-password-123'}).status_code, 400)

    def test_origin_and_validation(self):
        self.assertEqual(self.client.post('/api/auth/login',json=self.account,headers={'Origin':'http://localhost:5174'}).status_code,401)
        self.assertEqual(self.client.post('/api/auth/login',json=self.account,headers={'Origin':'https://untrusted.example'}).status_code,403)
        self.assertEqual(self.post('register',{**self.account,'email':'invalid'}).status_code,400)
        self.assertEqual(self.client.post('/api/auth/login',data='{',content_type='application/json').status_code,400)
        self.assertEqual(self.client.post('/api/auth/login',data='x'*5000,content_type='application/json').status_code,413)
        self.assertEqual(self.client.get('/api/missing').status_code,404)
        self.assertEqual(self.client.get('/api/health').json['backend'],'python')

    def test_production_and_rate_limit(self):
        self.app.config['PRODUCTION']=True
        self.assertEqual(self.post('forgot-password',{'email':self.account['email']}).status_code,503)
        self.assertEqual(self.client.post('/api/auth/login',json=self.account,headers={'Origin':'http://localhost:5174'}).status_code,403)
        response = self.post('register',self.account)
        self.assertIn('Secure',response.headers['Set-Cookie'])
        for _ in range(20):
            response=self.post('login',{**self.account,'password':'incorrect'})
        self.assertEqual(response.status_code,429)

    def test_settings_profile_and_password(self):
        self.assertEqual(self.post('profile', dict(name='New', email='new@example.com')).status_code, 401)
        self.assertEqual(self.post('change-password', {}).status_code, 401)
        self.post('register', self.account)
        other = self.app.test_client()
        other.post('/api/auth/login', json=self.account)
        self.assertEqual(self.post('profile', dict(name='', email='invalid')).status_code, 400)
        updated = self.post('profile', dict(name='Updated Learner', email='updated@example.com'))
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(self.client.get('/api/auth/me').json['user']['name'], 'Updated Learner')
        self.assertNotIn('password', updated.json['user'])
        data = dict(currentPassword='wrong', password='new-password-456')
        self.assertEqual(self.post('change-password', data).status_code, 400)
        data['currentPassword'] = self.account['password']
        self.assertEqual(self.post('change-password', data).status_code, 200)
        self.assertIsNotNone(self.client.get('/api/auth/me').json['user'])
        self.assertIsNone(other.get('/api/auth/me').json['user'])
        self.assertEqual(self.post('login', dict(email='updated@example.com', password=self.account['password'])).status_code, 401)
        self.assertEqual(self.post('login', dict(email='updated@example.com', password=data['password'])).status_code, 200)
        other.post('/api/auth/register', json={**self.account, 'email':'taken@example.com'})
        self.assertEqual(self.post('profile', dict(name='New', email='taken@example.com')).status_code, 409)

    def test_node_password_compatibility(self):
        code="const c=require('crypto');const salt='1234567890abcdef1234567890abcdef';console.log(salt+':'+c.scryptSync('existing-password',salt,64).toString('hex'))"
        saved = subprocess.check_output(['node','-e',code],text=True).strip()
        self.assertTrue(verify_password('existing-password',saved))
        self.assertFalse(verify_password('incorrect',saved))
        self.assertEqual(password_hash('existing-password',saved.split(':')[0]), saved)


class CurrentSchemaAuthTests(AuthTests):
    auth_schema = 'current'

    def test_existing_werkzeug_account(self):
        import sqlite3
        with closing(sqlite3.connect(self.app.config['SQLITE_PATH'])) as db, db:
            db.execute('INSERT INTO users (full_name,email,password_hash) VALUES (?,?,?)',
                       ('Existing Learner', self.account['email'], generate_password_hash(self.account['password'])))
        self.assertEqual(self.post('login', self.account).status_code, 200)
        self.assertEqual(self.client.get('/api/auth/me').json['user']['name'], 'Existing Learner')
        self.assertEqual(self.post('login', {**self.account, 'password':'wrong'}).status_code, 401)

    def test_auth_version_and_used_or_expired_reset(self):
        import sqlite3
        self.post('register', self.account)
        token = self.post('forgot-password', {'email':self.account['email']}).json['resetToken']
        with closing(sqlite3.connect(self.app.config['SQLITE_PATH'])) as db, db:
            db.execute('UPDATE users SET auth_version=auth_version+1')
            db.execute("UPDATE password_reset_tokens SET used_at='2026-01-01 00:00:00'")
        self.assertIsNone(self.client.get('/api/auth/me').json['user'])
        self.assertEqual(self.post('reset-password', dict(token=token,password='replacement-123')).status_code, 400)
        with closing(sqlite3.connect(self.app.config['SQLITE_PATH'])) as db, db:
            db.execute("UPDATE password_reset_tokens SET used_at=NULL,expires_at='2000-01-01 00:00:00'")
        self.assertEqual(self.post('reset-password', dict(token=token,password='replacement-123')).status_code, 400)

    def test_email_column_limit(self):
        self.assertEqual(self.post('register', {**self.account, 'email':'a'*140+'@example.com'}).status_code, 400)


if __name__ == '__main__':
    unittest.main()
