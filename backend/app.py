"""Orenza Python API. Existing Node scrypt password hashes remain compatible."""
import hashlib
import hmac
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import re
import secrets
import sqlite3
import sys
import threading
import time
from urllib.parse import urlsplit

from dotenv import load_dotenv
from flask import Flask, g, jsonify, request
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'backend'))
from study_api import register_study_routes, sync_course_subjects
from reset_email import reset_email_settings, send_password_reset
from learning_api import register_learning_routes
from feature_api import initialize_features, register_feature_routes
from tutor_api import IMAGE_LIMIT, register_tutor_routes
from explore_api import initialize_explore, register_explore_routes
from streak import initialize_streaks, register_streak_routes
from admin_api import access, initialize_admin, register_admin_routes
from exam_papers_api import initialize_exam_papers, register_exam_paper_routes, sync_exam_papers

load_dotenv(ROOT / '.env')


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    # Node's scryptSync used the hexadecimal salt as a UTF-8 string.
    derived = hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1, dklen=64)
    return salt + ':' + derived.hex()


def verify_password(password, saved):
    try:
        if saved.startswith(('scrypt:', 'pbkdf2:')):
            return check_password_hash(saved, password)
        salt, expected = saved.split(':')
        return hmac.compare_digest(password_hash(password, salt).split(':')[1], expected)
    except (ValueError, TypeError, AttributeError):
        return False


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(DB_DRIVER=os.getenv('DB_DRIVER', 'mysql'),
                      SQLITE_PATH=os.getenv('ORENZA_SQLITE_PATH', str(ROOT / 'data/orenza.sqlite')),
                      PRODUCTION=os.getenv('NODE_ENV') == 'production', MAX_CONTENT_LENGTH=4096)
    app.config.update({name: os.getenv(name, '').strip() for name in
                       ('GROQ_API_KEY', 'GROQ_MODEL', 'GROQ_VISION_MODEL')})
    mail_fields = ('SMTP_HOST', 'SMTP_PORT', 'SMTP_SECURITY', 'SMTP_USERNAME',
                   'SMTP_PASSWORD', 'SMTP_FROM', 'PASSWORD_RESET_URL')
    app.config.update({name: os.getenv(name, '') for name in mail_fields})
    app.config.update(config or {})
    # Keep older SQLite development databases working; MySQL uses the user's
    # existing orenza_ai_tutor schema. All identifiers below are fixed constants.
    modern = app.config.get('AUTH_SCHEMA', 'legacy' if app.config['DB_DRIVER'] == 'sqlite' else 'current') == 'current'
    uid, uname, upassword = ('user_id', 'full_name', 'password_hash') if modern else ('id', 'name', 'password')
    reset_table, reset_token, reset_expiry = ('password_reset_tokens', 'token_hash', 'expires_at')if modern else('password_resets', 'token', 'expires')
    user_columns = f'{uid} AS id, {uname} AS name, email'
    attempts = {}
    rate_lock = threading.Lock()

    def connection():
        if 'db' not in g:
            if app.config['DB_DRIVER'] == 'sqlite':
                path = Path(app.config['SQLITE_PATH'])
                path.parent.mkdir(parents=True, exist_ok=True)
                g.db = sqlite3.connect(path, timeout=10)
                g.db.row_factory = sqlite3.Row
                g.db.execute('PRAGMA foreign_keys=ON')
            elif app.config['DB_DRIVER'] == 'mysql':
                import pymysql
                g.db = pymysql.connect(host=os.getenv('DB_HOST', 'localhost'),
                    port=int(os.getenv('DB_PORT', '3306')), user=os.getenv('DB_USER', 'Orenza'),
                    password=os.getenv('DB_PASSWORD', ''), database=os.getenv('DB_NAME', 'orenza_ai_tutor'),
                    charset='utf8mb4', cursorclass=pymysql.cursors.DictCursor,
                    connect_timeout=10, autocommit=False)
            else:
                raise RuntimeError('DB_DRIVER must be mysql or sqlite')
        return g.db

    def query(sql, params=(), one=False, all_rows=False):
        db = connection()
        cursor = db.cursor()
        try:
            if app.config['DB_DRIVER'] == 'sqlite':
                params = tuple(value.isoformat(sep=' ') if isinstance(value, datetime) else value for value in params)
            cursor.execute(sql if app.config['DB_DRIVER'] == 'sqlite' else sql.replace('?', '%s'), params)
            if all_rows:
                return [dict(row) for row in cursor.fetchall()]
            if one:
                row = cursor.fetchone()
                return dict(row) if row is not None else None
            return cursor.lastrowid
        finally:
            cursor.close()

    @app.teardown_appcontext
    def close_db(error):
        db = g.pop('db', None)
        if db is not None:
            db.rollback()
            db.close()

    def error(message, status=400):
        return jsonify(error=message), status

    def fields():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return {}
        return {key: value if isinstance(value, str) else '' for key, value in data.items()}

    typo_tlds = {'cim', 'con', 'cm', 'vom', 'xom', 'coom', 'ocm', 'comm', 'cpm', 'clm', 'c0m'}
    providers = ('gmail.com', 'yahoo.com', 'yahoo.in', 'outlook.com', 'hotmail.com', 'live.com', 'icloud.com')

    def valid_email(email):
        if len(email) > (150 if modern else 254) or re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email) is None:
            return False
        domain = email.rsplit('@', 1)[1]
        if domain.rsplit('.', 1)[1] in typo_tlds or not re.fullmatch(r'[a-z0-9.-]+', domain) or '..' in domain:
            return False
        # A one-letter slip of a well-known provider (gmial.com, gamil.com) is a typo.
        return not any(domain != p and len(domain) == len(p) and sum(a != b for a, b in zip(domain, p)) == 1 for p in providers)

    def reset_time(minutes=0):
        if modern:
            return datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=minutes)
        return int(time.time()*1000) + minutes*60000

    def session_key():
        return digest(request.cookies.get('orenza_session', ''))

    def set_cookie(response, token='', age=0):
        response.set_cookie('orenza_session', token, max_age=age, httponly=True,
                            secure=app.config['PRODUCTION'], samesite='Lax', path='/')
        return response

    @app.before_request
    def protect_requests():
        if request.path == '/api/study/tasks/save':
            request.max_content_length = 65536
        elif request.path == '/api/tutor/ask':
            request.max_content_length = IMAGE_LIMIT + 65536
        elif request.path.startswith('/api/explore/'):
            request.max_content_length = 180000
        elif request.path.startswith('/api/admin/'):
            request.max_content_length = 65536    # model papers can be several pages of text
        origin = request.headers.get('Origin')
        allowed = {request.host_url.rstrip('/')} | {x.strip() for x in os.getenv('APP_ORIGINS', '').split(',') if x.strip()}
        if origin and origin not in allowed:
            parsed = urlsplit(origin)
            local = (not app.config['PRODUCTION'] and parsed.scheme == 'http'
                     and parsed.hostname in ('localhost', '127.0.0.1', '::1')
                     and not parsed.path and not parsed.query and not parsed.fragment and not parsed.username)
            if not local:
                return error('Origin not allowed.', 403)
        if request.method == 'POST' and request.path in {
                '/api/auth/register', '/api/auth/login', '/api/auth/forgot-password', '/api/auth/reset-password', '/api/auth/change-password'}:
            now = time.monotonic()
            with rate_lock:
                for ip in list(attempts):
                    if attempts[ip][1] < now:
                        del attempts[ip]
                count, until = attempts.get(request.remote_addr, (0, now + 60))
                attempts[request.remote_addr] = (count + 1, until)
            if count >= 20:
                return error('Too many attempts. Please wait a minute.', 429)

    @app.after_request
    def no_cache(response):
        response.headers['Cache-Control'] = 'no-store'
        return response

    @app.errorhandler(Exception)
    def handle_error(exc):
        if isinstance(exc, HTTPException):
            return error(exc.description, exc.code)
        if isinstance(exc, sqlite3.IntegrityError) or getattr(exc, 'args', [None])[0] == 1062:
            return error('An account with this email already exists. Please sign in.', 409)
        app.logger.error('API failure: %s', type(exc).__name__)
        return error('The backend could not access the database. Check the server terminal and MySQL configuration.', 503)

    @app.get('/api/health')
    def health():
        query('SELECT 1', one=True)
        return jsonify(status='ok', project='AI-Tutor-ORENZA', database=app.config['DB_DRIVER'], backend='python')

    def account(user):
        """The signed-in account as sent to the browser; isAdmin only decides which menu items appear."""
        return dict(user, isAdmin=access(query, user['id'])['admin']) if user else None

    @app.get('/api/auth/me')
    def me():
        return jsonify(user=account(current_user()))

    @app.post('/api/auth/logout')
    def logout():
        query('DELETE FROM sessions WHERE token=?', (session_key(),))
        connection().commit()
        return set_cookie(jsonify(ok=True))

    def current_user():
        version_check = ' AND sessions.auth_version=users.auth_version' if modern else ''
        # A blocked account has no valid session, even with an unexpired cookie.
        not_blocked = f' AND NOT EXISTS (SELECT 1 FROM orenza_user_access a WHERE a.user_id=users.{uid} AND a.blocked=1)'
        return query(f'SELECT users.{uid} AS id, users.{uname} AS name, email FROM users JOIN sessions ON users.{uid}=sessions.user_id WHERE token=? AND expires>?' + version_check + not_blocked,
                     (session_key(), int(time.time()*1000)), one=True)

    @app.post('/api/auth/profile')
    def update_profile():
        user = current_user()
        if not user:
            return error('Sign in to update your profile.', 401)
        data = fields()
        name, email = data.get('name', '').strip(), data.get('email', '').strip().lower()
        if not 1 <= len(name) <= 80 or not valid_email(email):
            return error('Enter your name and a valid email address.')
        if query(f'SELECT {uid} FROM users WHERE email=? AND {uid}<>?', (email, user['id']), one=True):
            return error('This email is already in use.', 409)
        query(f'UPDATE users SET {uname}=?, email=? WHERE {uid}=?', (name, email, user['id']))
        connection().commit()
        return jsonify(user=account(dict(id=user['id'], name=name, email=email)))

    @app.post('/api/auth/change-password')
    def change_password():
        user = current_user()
        if not user:
            return error('Sign in to change your password.', 401)
        data = fields()
        password, current = data.get('password', ''), data.get('currentPassword', '')
        if not 8 <= len(password) <= 128 or not 1 <= len(current) <= 128:
            return error('Enter your current password and a new password of 8-128 characters.')
        saved = query(f'SELECT {upassword} AS password FROM users WHERE {uid}=?', (user['id'],), one=True)
        if not verify_password(current, saved['password']):
            return error('Current password is incorrect.', 400)
        version_update = ', auth_version=auth_version+1' if modern else ''
        query(f'UPDATE users SET {upassword}=?{version_update} WHERE {uid}=?', (password_hash(password), user['id']))
        if modern:
            query('UPDATE sessions SET auth_version=(SELECT auth_version FROM users WHERE user_id=?) WHERE token=?', (user['id'], session_key()))
        query('DELETE FROM sessions WHERE user_id=? AND token<>?', (user['id'], session_key()))
        query(f'DELETE FROM {reset_table} WHERE user_id=?', (user['id'],))
        connection().commit()
        return jsonify(message='Password updated. Other sessions have been signed out.')

    @app.post('/api/auth/register')
    @app.post('/api/auth/login')
    def authenticate():
        data = fields()
        email, password = data.get('email', '').strip().lower(), data.get('password', '')
        if not valid_email(email) or not 1 <= len(password) <= 128:
            return error('Enter a valid email and password.')
        if request.path.endswith('/register'):
            name = data.get('name', '').strip()
            if not 1 <= len(name) <= 80 or len(password) < 8:
                return error('Enter your name and a password with at least 8 characters.')
            if query(f'SELECT {uid} FROM users WHERE email=?', (email,), one=True):
                return error('An account with this email already exists. Please sign in.', 409)
            user_id = query(f'INSERT INTO users ({uname},email,{upassword}) VALUES (?,?,?)', (name, email, password_hash(password)))
            user = dict(id=user_id, name=name, email=email)
        else:
            found = query(f'SELECT {user_columns}, {upassword} AS password FROM users WHERE email=?', (email,), one=True)
            valid = verify_password(password, found['password'] if found else '0'*32 + ':' + '0'*128)
            if not found:
                return error('No account found with this email. Check the spelling or sign up.', 401)
            if not valid:
                return error('Incorrect password. Please try again.', 401)
            if access(query, found['id'])['blocked']:   # checked after the password, so it reveals nothing to guessers
                return error('This account has been blocked. Contact the administrator.', 403)
            user = {key: found[key] for key in ('id', 'name', 'email')}
        token = secrets.token_hex(32)
        now = int(time.time()*1000)
        query('DELETE FROM sessions WHERE expires<=?', (now,))
        if modern:
            query('INSERT INTO sessions (token,user_id,expires,auth_version) SELECT ?,user_id,?,auth_version FROM users WHERE user_id=?', (digest(token), now+604800000, user['id']))
        else:
            query('INSERT INTO sessions (token,user_id,expires) VALUES (?,?,?)', (digest(token), user['id'], now+604800000))
        connection().commit()
        return set_cookie(jsonify(user=account(user)), token, 604800)

    @app.post('/api/auth/forgot-password')
    def forgot_password():
        settings = None
        if app.config['PRODUCTION'] or any(app.config[name] for name in mail_fields):
            try:
                settings = reset_email_settings(app.config)
            except ValueError:
                app.logger.warning('Password reset email settings are incomplete or invalid.')
                return error('Password recovery email is not configured yet.', 503)

        email = fields().get('email', '').strip().lower()
        if not valid_email(email):
            return error('Enter a valid email address.')
        now = reset_time()
        query(f'DELETE FROM {reset_table} WHERE {reset_expiry}<=?', (now,))
        user = query(f'SELECT {uid} AS id FROM users WHERE email=?', (email,), one=True)
        result = dict(message='If this email has an account, a password reset link will be sent.')
        if settings is None:
            result['message'] = 'If this email has an account, a reset link is available below in local development.'
        if user is None:
            connection().commit()
            return jsonify(result)

        token = secrets.token_hex(32)
        if settings is None:
            query(f'DELETE FROM {reset_table} WHERE user_id=?', (user['id'],))
        query(f'INSERT INTO {reset_table} ({reset_token},user_id,{reset_expiry}) VALUES (?,?,?)', (digest(token), user['id'], reset_time(15)))
        connection().commit()
        if settings is None:
            result['resetToken'] = token
        else:
            try:
                send_password_reset(settings, email, token)
            except (OSError, ValueError) as exc:
                # Preserve the same response for registered and unknown email addresses.
                app.logger.warning('Password reset email delivery failed: %s', type(exc).__name__)
                query(f'DELETE FROM {reset_table} WHERE {reset_token}=?', (digest(token),))
                connection().commit()
        return jsonify(result)

    @app.post('/api/auth/reset-password')
    def reset_password():
        data = fields()
        password, token = data.get('password', ''), data.get('token', '')
        if not 8 <= len(password) <= 128 or not re.fullmatch(r'[a-f0-9]{64}', token):
            return error('Enter a valid reset token and a password of 8-128 characters.')
        now = reset_time()
        if app.config['DB_DRIVER'] == 'sqlite':
            connection().execute('BEGIN IMMEDIATE')
        sql = f'SELECT user_id FROM {reset_table} WHERE {reset_token}=? AND {reset_expiry}>?'
        if modern:
            sql += ' AND used_at IS NULL'
        if app.config['DB_DRIVER'] == 'mysql':
            sql += ' FOR UPDATE'
        reset = query(sql, (digest(token), now), one=True)
        if not reset:
            return error('This reset link has expired or was already used. Request a new one.')
        version_update = ', auth_version=auth_version+1' if modern else ''
        query(f'UPDATE users SET {upassword}=?{version_update} WHERE {uid}=?', (password_hash(password), reset['user_id']))
        query('DELETE FROM sessions WHERE user_id=?', (reset['user_id'],))
        if modern:
            query(f'UPDATE {reset_table} SET used_at=? WHERE user_id=? AND used_at IS NULL', (now, reset['user_id']))
        else:
            query(f'DELETE FROM {reset_table} WHERE user_id=?', (reset['user_id'],))
        connection().commit()
        return set_cookie(jsonify(message='Password updated. Sign in with your new password.'))

    register_study_routes(app, connection, query, current_user, error)
    register_learning_routes(app, error, current_user, query, connection)
    register_feature_routes(app, connection, query, current_user, error)
    register_tutor_routes(app, current_user, error, query, connection)
    register_explore_routes(app, connection, query, current_user, error)
    register_streak_routes(app, query, current_user, error)
    register_admin_routes(app, connection, query, current_user, error, uid, uname, app.config['DB_DRIVER'] == 'sqlite')
    register_exam_paper_routes(app, connection, query, current_user, error)

    def check_database():
        with app.app_context():
            if app.config['DB_DRIVER'] == 'sqlite':
                if modern:
                    connection().executescript('''CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, full_name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, auth_version INTEGER NOT NULL DEFAULT 0);
                        CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(user_id),expires INTEGER NOT NULL,auth_version INTEGER NOT NULL DEFAULT 0);
                        CREATE TABLE IF NOT EXISTS password_reset_tokens (token_hash TEXT PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(user_id),expires_at DATETIME NOT NULL,used_at DATETIME);''')
                else:
                    connection().executescript('''CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, password TEXT NOT NULL);
                    CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id),expires INTEGER NOT NULL);
                    CREATE TABLE IF NOT EXISTS password_resets (token TEXT PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id),expires INTEGER NOT NULL);''')
                connection().executescript(f'''CREATE TABLE IF NOT EXISTS subjects (
                    subject_id INTEGER PRIMARY KEY, subject_name TEXT NOT NULL, semester INTEGER);
                    CREATE TABLE IF NOT EXISTS study_tasks (
                        task_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users({uid}),
                        subject_id INTEGER REFERENCES subjects(subject_id), task_title TEXT NOT NULL,
                        task_description TEXT, scheduled_date TEXT NOT NULL, duration_minutes INTEGER DEFAULT 30,
                        status TEXT DEFAULT 'Pending', scheduled_time TEXT NOT NULL DEFAULT '09:00:00',
                        priority TEXT NOT NULL DEFAULT 'Medium');''')
                if not any(column['name'] == 'priority' for column in query('PRAGMA table_info(study_tasks)', all_rows=True)):
                    query("ALTER TABLE study_tasks ADD COLUMN priority TEXT NOT NULL DEFAULT 'Medium'")
            elif modern:
                # Only add session storage; existing account/learning tables are untouched.
                query('SELECT user_id,full_name,email,password_hash,auth_version FROM users LIMIT 0')
                query('SELECT token_hash,user_id,expires_at,used_at FROM password_reset_tokens LIMIT 0')
                query('''CREATE TABLE IF NOT EXISTS sessions (
                    token CHAR(64) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
                    user_id INT NOT NULL, expires BIGINT NOT NULL,
                    auth_version INT NOT NULL DEFAULT 0,
                    INDEX sessions_expiry (expires),
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
                ) ENGINE=InnoDB''')
                connection().commit()
            initialize_features(query, uid)
            initialize_explore(query, uid, app.config['DB_DRIVER'] == 'sqlite')
            sync_course_subjects(query)
            initialize_streaks(query, uid)
            initialize_admin(query, uid, app.config['DB_DRIVER'] == 'sqlite')
            initialize_exam_papers(query, uid, app.config['DB_DRIVER'] == 'sqlite')
            # Copies the transcribed university papers in exam_papers.json; unchanged papers are skipped.
            sync_exam_papers(query)
            connection().commit()
            for table in ('users', 'sessions', reset_table):
                query('SELECT * FROM ' + table + ' LIMIT 0')
            query('SELECT task_id, priority FROM study_tasks LIMIT 0')
    app.check_database = check_database
    # Used by make_admin.py, which runs on the server outside a web request.
    app.query, app.connection, app.user_key = query, connection, uid
    return app


if __name__ == '__main__':
    app = create_app()
    try:
        app.check_database()
    except Exception as exc:
        code = exc.args[0] if exc.args and isinstance(exc.args[0], int) else type(exc).__name__
        if code == 1045:
            user = os.getenv('DB_USER', 'Orenza')
            host = os.getenv('DB_HOST', 'localhost')
            print(f'MySQL rejected login for user {user!r} at {host!r}.', flush=True)
            print('Set DB_USER and DB_PASSWORD in .env to the exact credentials that pass Test Connection in Workbench.', flush=True)
            print('Typing Orenza in connection settings does not create a MySQL user. Use root if that is your working Workbench account.', flush=True)
        elif code == 1054:
            print(f"Database column mismatch in {os.getenv('DB_NAME', 'orenza_ai_tutor')!r}: {exc.args[1]}", flush=True)
            print('The current backend expects the existing orenza_ai_tutor schema. A terminal DB_NAME variable overrides .env.', flush=True)
            print('In PowerShell run: $env:DB_NAME="orenza_ai_tutor" then npm.cmd run dev. Do not recreate existing tables.', flush=True)
        else:
            print(f'Database connection failed ({code}). Check .env and the orenza_ai_tutor account schema. Existing databases should not be recreated.', flush=True)
        raise SystemExit(1)
    from waitress import serve
    port = int(os.getenv('PORT', '3001'))
    print(f'Orenza API running on http://127.0.0.1:{port} (Python)', flush=True)
    serve(app, host='127.0.0.1', port=port, threads=4)
