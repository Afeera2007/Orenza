"""Authenticated workspace storage and API registration."""
from functools import wraps
import json
from pathlib import Path
import re
import secrets
import time

from flask import jsonify, request

from explore_ai import StudyError, ai_service, object_value, require, text
from explore_jobs import StudyJobs

RESOURCE_TYPES = ('visual', 'omni')


def now_ms():
    return time.time_ns() // 1_000_000


def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


def initialize_explore(query, uid, sqlite):
    path = Path(__file__).resolve().parent.parent / 'database/002-explore.sql'
    sql = path.read_text(encoding='utf-8').replace('REFERENCES users(user_id)', f'REFERENCES users({uid})')
    for statement in sql.split(';'):
        if statement.strip():
            query(statement if sqlite else statement + ' ENGINE=InnoDB')


class Workspace:
    def __init__(self, app, connection, query, current_user, error):
        self.app = app
        self.connection = connection
        self.query = query
        self.current_user = current_user
        self.error = error
        self.sqlite = app.config['DB_DRIVER'] == 'sqlite'
        self.lock = '' if self.sqlite else ' FOR UPDATE'
        self.ai = ai_service(app)
        self.jobs = StudyJobs(app)

    def route(self, rule, method='GET', background=False):
        def decorate(handler):
            @wraps(handler)
            def authenticated(**params):
                user = self.current_user()
                if not user:
                    return self.error('Sign in to use Explore Orenza.', 401)
                try:
                    body = object_value(request.get_json(silent=True)) if method == 'POST' else {}
                    if background and request.headers.get('Prefer') == 'respond-async':
                        key = self.jobs.enqueue(user['id'], lambda: handler(user['id'], body, **params))
                        return jsonify(job=key), 202
                    return jsonify(handler(user['id'], body, **params))
                except StudyError as exc:
                    return self.error(str(exc), exc.status)
            self.app.add_url_rule('/api/explore' + rule, view_func=authenticated, methods=[method])
            return authenticated
        return decorate

    def begin(self):
        if self.sqlite:
            self.connection().execute('BEGIN IMMEDIATE')
        else:
            # Release the authentication read view before acquiring write locks.
            self.connection().rollback()

    def commit(self):
        self.connection().commit()

    def resource(self, user, kind, identifier, lock=False):
        require(kind in RESOURCE_TYPES, 'Unknown resource type.', 404)
        row = self.query('SELECT id, title, payload, updated_ms FROM orenza_resources WHERE user_id=? AND kind=? AND id=?'
                         + (self.lock if lock else ''), (user, kind, identifier), one=True)
        require(row is not None, 'This saved resource could not be found.', 404)
        return dict(id=row['id'], title=row['title'], updated=row['updated_ms'], **json.loads(row['payload']))


def register_explore_routes(app, connection, query, current_user, error):
    from explore_arena import register_arena
    from explore_quizzes import register_quizzes
    from explore_resources import register_resources

    workspace = Workspace(app, connection, query, current_user, error)
    register_quizzes(workspace)
    register_resources(workspace)
    register_arena(workspace)

    @workspace.route('/jobs/<job>')
    def explore_job_status(user, _, job):
        return workspace.jobs.status(user, identifier(job))

    @workspace.route('/activity')
    def explore_activity(user, _):
        resources = query('SELECT kind,id,title,updated_ms AS updated FROM orenza_resources WHERE user_id=? '
                          "AND kind IN ('visual','omni') ORDER BY updated_ms DESC LIMIT 12", (user,), all_rows=True)
        arena = query('SELECT a.match_id AS id,r.topic AS title,MAX(m.start_ms) AS updated FROM orenza_arena_answers a '
                      'JOIN orenza_arena_matches m ON m.code=a.code AND m.id=a.match_id '
                      'JOIN orenza_arena_rooms r ON r.code=a.code WHERE a.user_id=? GROUP BY a.match_id,r.topic '
                      'ORDER BY updated DESC LIMIT 12', (user,), all_rows=True)
        activity = resources + [dict(item, kind='arena') for item in arena]
        return dict(activity=sorted(activity, key=lambda entry: entry['updated'], reverse=True)[:12])


def identifier(value):
    require(isinstance(value, str) and re.fullmatch('[a-f0-9]{32}', value), 'Invalid resource identifier.', 404)
    return value


def new_id():
    return secrets.token_hex(16)


def topic_name(value):
    return text(value, 160)
