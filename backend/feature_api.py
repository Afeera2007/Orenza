from datetime import datetime, timezone
import re
import secrets
from urllib.parse import urlsplit

from flask import jsonify, request


def initialize_features(query, uid):
    # The referenced user key is selected from the existing account schema.
    query(f"""CREATE TABLE IF NOT EXISTS orenza_groups (
        group_id VARCHAR(32) PRIMARY KEY, name VARCHAR(80) NOT NULL,
        subject VARCHAR(80) NOT NULL, invite_code VARCHAR(16) NOT NULL UNIQUE,
        owner_id INT NOT NULL,
        public_group INT NOT NULL DEFAULT 0,
        FOREIGN KEY (owner_id) REFERENCES users({uid}) ON DELETE CASCADE
    )""")
    query(f"""CREATE TABLE IF NOT EXISTS orenza_group_members (
        group_id VARCHAR(32) NOT NULL, user_id INT NOT NULL,
        PRIMARY KEY (group_id, user_id),
        FOREIGN KEY (group_id) REFERENCES orenza_groups(group_id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users({uid}) ON DELETE CASCADE
    )""")
    query("""CREATE TABLE IF NOT EXISTS orenza_group_sessions (
        session_id VARCHAR(32) PRIMARY KEY, group_id VARCHAR(32) NOT NULL,
        title VARCHAR(100) NOT NULL, starts_at VARCHAR(24) NOT NULL,
        FOREIGN KEY (group_id) REFERENCES orenza_groups(group_id) ON DELETE CASCADE
    )""")
    query(f"""CREATE TABLE IF NOT EXISTS orenza_group_links (
        link_id VARCHAR(32) PRIMARY KEY, group_id VARCHAR(32) NOT NULL, user_id INT NOT NULL,
        title VARCHAR(100) NOT NULL, url VARCHAR(700) NOT NULL,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (group_id) REFERENCES orenza_groups(group_id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users({uid}) ON DELETE CASCADE
    )""")
    query(f"""CREATE TABLE IF NOT EXISTS orenza_preferences (
        user_id INT PRIMARY KEY, notifications INT NOT NULL, reminders INT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users({uid}) ON DELETE CASCADE
    )""")
    query(f"""CREATE TABLE IF NOT EXISTS orenza_enrollments (
        user_id INT NOT NULL, course_id VARCHAR(32) NOT NULL,
        PRIMARY KEY (user_id, course_id),
        FOREIGN KEY (user_id) REFERENCES users({uid}) ON DELETE CASCADE
    )""")
    query(f"""CREATE TABLE IF NOT EXISTS orenza_quiz_attempts (
        attempt_id VARCHAR(32) PRIMARY KEY, user_id INT NOT NULL,
        course_id VARCHAR(32) NOT NULL, answer INT NOT NULL, correct INT NOT NULL,
        attempted_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users({uid}) ON DELETE CASCADE
    )""")
    query(f"""CREATE TABLE IF NOT EXISTS orenza_tutor_turns (
        turn_id VARCHAR(32) PRIMARY KEY, user_id INT NOT NULL,
        question TEXT NOT NULL, answer TEXT NOT NULL, subject VARCHAR(120) NOT NULL,
        style VARCHAR(20) NOT NULL, created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users({uid}) ON DELETE CASCADE
    )""")
    query(f"""CREATE TABLE IF NOT EXISTS orenza_lesson_progress (
        user_id INT NOT NULL, course_id VARCHAR(32) NOT NULL, lesson_number INT NOT NULL,
        completed INT NOT NULL DEFAULT 0, bookmarked INT NOT NULL DEFAULT 0,
        touched_ms BIGINT NOT NULL,
        PRIMARY KEY (user_id, course_id, lesson_number),
        FOREIGN KEY (user_id) REFERENCES users({uid}) ON DELETE CASCADE
    )""")
    # AI-written syllabus lessons are shared by every learner, keyed by course and topic.
    query("""CREATE TABLE IF NOT EXISTS orenza_lesson_content (
        course_id VARCHAR(32) NOT NULL, lesson_number INT NOT NULL,
        title VARCHAR(200) NOT NULL, payload MEDIUMTEXT NOT NULL, created_ms BIGINT NOT NULL,
        PRIMARY KEY (course_id, lesson_number)
    )""")


def register_feature_routes(app, connection, query, current_user, error):
    sqlite = app.config['DB_DRIVER'] == 'sqlite'
    ignore = 'INSERT OR IGNORE' if sqlite else 'INSERT IGNORE'

    def data():
        value = request.get_json(silent=True)
        return value if isinstance(value, dict) else {}

    def list_groups(user_id):
        rows = query("""SELECT g.group_id AS id, g.name, g.subject, g.invite_code, g.public_group, g.owner_id,
            CASE WHEN m.user_id IS NULL THEN 0 ELSE 1 END AS joined,
            (SELECT COUNT(*) FROM orenza_group_members n WHERE n.group_id=g.group_id) AS members
            FROM orenza_groups g LEFT JOIN orenza_group_members m
            ON m.group_id=g.group_id AND m.user_id=?
            WHERE g.public_group=1 OR m.user_id IS NOT NULL
            ORDER BY g.name,g.group_id""", (user_id,), all_rows=True)
        sessions = query("""SELECT s.session_id AS id, s.title, s.starts_at AS startsAt, g.name AS groupName
            FROM orenza_group_sessions s JOIN orenza_groups g ON g.group_id=s.group_id
            JOIN orenza_group_members m ON m.group_id=g.group_id
            WHERE m.user_id=? AND s.starts_at>=? ORDER BY s.starts_at,s.session_id LIMIT 50""",
            (user_id, datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')), all_rows=True)
        return dict(
            sessions=sessions,
            catalog=[{k: row[k] for k in ('id','name','subject','members')} for row in rows if row['public_group']],
            groups=[dict(id=row['id'], name=row['name'], subject=row['subject'], members=row['members'],
                         code=row['invite_code'], owner=row['owner_id'] == user_id) for row in rows if row['joined']],
        )

    def group_details(group_id, user_id):
        membership = query('SELECT g.owner_id FROM orenza_groups g JOIN orenza_group_members m '
                           'ON g.group_id=m.group_id WHERE g.group_id=? AND m.user_id=?', (group_id, user_id), one=True)
        if not membership:
            return None
        members = query(f'SELECT u.{uid_column} AS id,u.{name_column} AS name FROM users u '
                        f'JOIN orenza_group_members m ON m.user_id=u.{uid_column} WHERE m.group_id=? ORDER BY name,id',
                        (group_id,), all_rows=True)
        links = query('SELECT link_id AS id,title,url FROM orenza_group_links WHERE group_id=? '
                      'ORDER BY created_at DESC,link_id DESC LIMIT 30', (group_id,), all_rows=True)
        return dict(members=[dict(row, owner=row['id'] == membership['owner_id']) for row in members], links=links)

    uid_column, name_column = (('user_id', 'full_name') if app.config.get('AUTH_SCHEMA', 'legacy' if sqlite else 'current')
                               == 'current' else ('id', 'name'))

    @app.route('/api/groups/<group_id>/resources', methods=['GET', 'POST'])
    def group_resources(group_id):
        user = current_user()
        if not user:
            return error('Sign in to view group resources.', 401)
        if not re.fullmatch('[a-f0-9]{32}', group_id):
            return error('Group not found.', 404)
        detail = group_details(group_id, user['id'])
        if not detail:
            return error('Join the group to view or share resources.', 403)
        if request.method == 'GET':
            return jsonify(detail)
        values = data()
        title, url = values.get('title'), values.get('url')
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 100:
            return error('Give the link a title of 1 to 100 characters.')
        try:
            if not isinstance(url, str) or len(url) > 700 or any(char.isspace() or char == '\\' for char in url):
                raise ValueError()
            parsed = urlsplit(url)
            if parsed.scheme != 'https' or not parsed.hostname or parsed.username is not None:
                raise ValueError()
        except ValueError:
            return error('Enter a complete HTTPS link.')
        query('INSERT INTO orenza_group_links (link_id,group_id,user_id,title,url) VALUES (?,?,?,?,?)',
              (secrets.token_hex(16), group_id, user['id'], title.strip(), url))
        connection().commit()
        return jsonify(group_details(group_id, user['id'])), 201

    @app.get('/api/groups')
    def groups():
        user = current_user()
        return jsonify(list_groups(user['id'])) if user else error('Sign in to view groups.', 401)

    @app.post('/api/groups/<group_id>/members/remove')
    def remove_group_member(group_id):
        user = current_user()
        if not user:
            return error('Sign in to manage group members.', 401)
        member_id = data().get('userId')
        if not re.fullmatch('[a-f0-9]{32}', group_id) or type(member_id) is not int or not 0 < member_id <= 2147483647:
            return error('Choose a valid group member.')
        owner = query('SELECT owner_id FROM orenza_groups WHERE group_id=? AND owner_id=?', (group_id, user['id']), one=True)
        if not owner:
            return error('Only the group owner can remove members.', 403)
        if member_id == user['id']:
            return error('The group owner cannot be removed.')
        query('DELETE FROM orenza_group_members WHERE group_id=? AND user_id=?', (group_id, member_id))
        connection().commit()
        return jsonify(group_details(group_id, user['id']))

    @app.post('/api/groups/create')
    def create_group():
        user = current_user()
        if not user:
            return error('Sign in to create a group.', 401)
        values = data()
        fields = [values.get(key) for key in ('name', 'subject')]
        if not all(isinstance(value, str) and 1 <= len(value.strip()) <= 80 for value in fields):
            return error('Enter a group name and subject of 1 to 80 characters each.')
        public_group = values.get('public', False)
        if type(public_group) is not bool:
            return error('Choose whether the group should be public.')
        group_id, code = secrets.token_hex(16), secrets.token_hex(8).upper()
        name, subject = (value.strip() for value in fields)
        query('INSERT INTO orenza_groups (group_id,name,subject,invite_code,owner_id,public_group) VALUES (?,?,?,?,?,?)',
              (group_id, name, subject, code, user['id'], int(public_group)))
        query('INSERT INTO orenza_group_members (group_id,user_id) VALUES (?,?)', (group_id, user['id']))
        connection().commit()
        return jsonify(list_groups(user['id'])), 201

    @app.post('/api/groups/join')
    def join_group():
        user = current_user()
        if not user:
            return error('Sign in to join a group.', 401)
        values = data()
        code, group_id = values.get('code'), values.get('id')
        if isinstance(code, str) and re.fullmatch('[0-9A-Fa-f]{16}', code.strip()):
            group = query('SELECT group_id FROM orenza_groups WHERE invite_code=?', (code.strip().upper(),), one=True)
        elif isinstance(group_id, str) and re.fullmatch('[a-f0-9]{32}', group_id):
            group = query('SELECT group_id FROM orenza_groups WHERE group_id=? AND public_group=1', (group_id,), one=True)
        else:
            return error('Enter a valid invitation code or choose a public group.')
        if not group:
            return error('Group not found.', 404)
        query(f'{ignore} INTO orenza_group_members (group_id,user_id) VALUES (?,?)', (group['group_id'], user['id']))
        connection().commit()
        return jsonify(list_groups(user['id']))

    @app.post('/api/groups/session')
    def schedule_group_session():
        user = current_user()
        if not user:
            return error('Sign in to schedule a session.', 401)
        values = data()
        group_id, title, start = (values.get(key) for key in ('id', 'title', 'startsAt'))
        if not isinstance(group_id, str) or not re.fullmatch('[a-f0-9]{32}', group_id):
            return error('Choose a study group.')
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 100:
            return error('Enter a session title of 1 to 100 characters.')
        try:
            if not isinstance(start, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z', start):
                raise ValueError()
            if datetime.fromisoformat(start) <= datetime.now(timezone.utc):
                raise ValueError()
        except ValueError:
            return error('Choose a future start time.')
        member = query('SELECT 1 FROM orenza_group_members WHERE group_id=? AND user_id=?',
                       (group_id, user['id']), one=True)
        if not member:
            return error('Join the group before scheduling a session.', 403)
        query('INSERT INTO orenza_group_sessions (session_id,group_id,title,starts_at) VALUES (?,?,?,?)',
              (secrets.token_hex(16), group_id, title.strip(), start))
        connection().commit()
        return jsonify(list_groups(user['id'])), 201

    @app.route('/api/preferences', methods=['GET', 'POST'])
    def preferences():
        user = current_user()
        if not user:
            return error('Sign in to access your preferences.', 401)
        if request.method == 'POST':
            values = data()
            flags = [values.get(key) for key in ('notifications', 'reminders')]
            if not all(type(flag) is bool for flag in flags):
                return error('Both preferences must be true or false.')
            update = ('ON CONFLICT(user_id) DO UPDATE SET notifications=excluded.notifications, reminders=excluded.reminders'
                      if sqlite else 'ON DUPLICATE KEY UPDATE notifications=VALUES(notifications), reminders=VALUES(reminders)')
            query(f'INSERT INTO orenza_preferences (user_id,notifications,reminders) VALUES (?,?,?) {update}',
                  (user['id'], *(int(flag) for flag in flags)))
            connection().commit()
        row = query('SELECT notifications,reminders FROM orenza_preferences WHERE user_id=?', (user['id'],), one=True)
        return jsonify(preferences={'notifications': bool(row['notifications']), 'reminders': bool(row['reminders'])}
                       if row else {'notifications': True, 'reminders': False})
