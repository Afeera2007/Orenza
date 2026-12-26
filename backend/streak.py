"""Snapchat-style study streaks: the streak survives only while study activities are at most 24 hours apart.

A streak's length is the number of the learner's local calendar days from its first to its latest activity.
Study activities are completing a My Learning topic, completing a planner task and submitting a practice quiz.
"""
import time

from flask import jsonify, request

DAY_MS = 24 * 60 * 60 * 1000


def initialize_streaks(query, uid):
    query(f"""CREATE TABLE IF NOT EXISTS orenza_streaks (
        user_id INT PRIMARY KEY, chain_start_ms BIGINT NOT NULL, last_ms BIGINT NOT NULL,
        best_days INT NOT NULL DEFAULT 0,
        FOREIGN KEY (user_id) REFERENCES users({uid}) ON DELETE CASCADE
    )""")


def now_ms():
    return time.time_ns() // 1_000_000


def timezone_offset():
    """Minutes from the browser's Date.getTimezoneOffset(), sent with every API request."""
    value = request.headers.get('X-Timezone-Offset', '0')
    try:
        offset = int(value)
    except ValueError:
        return 0
    return offset if -900 <= offset <= 900 else 0


def local_day(ms, offset):
    return (ms - offset * 60000) // DAY_MS


def chain_days(start, last, offset):
    return local_day(last, offset) - local_day(start, offset) + 1


def record_activity(query, user_id, at=None, offset=None):
    """Extend the user's streak, or start a new one when more than 24 hours have passed. The caller commits."""
    at = now_ms() if at is None else at
    offset = timezone_offset() if offset is None else offset
    row = query('SELECT chain_start_ms,last_ms,best_days FROM orenza_streaks WHERE user_id=?', (user_id,), one=True)
    if row and row['last_ms'] > at:  # A clock moved backwards; never shorten the saved streak.
        return
    start = row['chain_start_ms'] if row and at - row['last_ms'] <= DAY_MS else at
    best = max(row['best_days'] if row else 0, chain_days(start, at, offset))
    if row:
        query('UPDATE orenza_streaks SET chain_start_ms=?,last_ms=?,best_days=? WHERE user_id=?', (start, at, best, user_id))
    else:
        query('INSERT INTO orenza_streaks (user_id,chain_start_ms,last_ms,best_days) VALUES (?,?,?,?)', (user_id, start, at, best))


def streak_state(row, at, offset):
    if not row:
        return dict(current=0, best=0, deadline=None, studiedToday=False, lost=0, now=at)
    days = chain_days(row['chain_start_ms'], row['last_ms'], offset)
    alive = at - row['last_ms'] <= DAY_MS
    return dict(current=days if alive else 0, best=row['best_days'], now=at,
                deadline=row['last_ms'] + DAY_MS if alive else None,
                studiedToday=alive and local_day(row['last_ms'], offset) == local_day(at, offset),
                lost=0 if alive else days)


def register_streak_routes(app, query, current_user, error):
    @app.get('/api/streak')
    def read_streak():
        user = current_user()
        if not user:
            return error('Sign in to view your study streak.', 401)
        row = query('SELECT chain_start_ms,last_ms,best_days FROM orenza_streaks WHERE user_id=?', (user['id'],), one=True)
        return jsonify(streak=streak_state(row, now_ms(), timezone_offset()))
