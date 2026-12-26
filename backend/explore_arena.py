"""Invite-only synchronized quizzes with server-owned timing and scoring."""
import json
import random
import re
import secrets

from explore_ai import number, require, text
from explore_api import dump, identifier, new_id, now_ms
from explore_content import QUESTION_FORMAT, catalog_questions, checked_questions, course_subject, public_question, shuffled_objective
from learning_api import COURSES


def register_arena(w):
    def room_for(user, code, locked=False):
        require(isinstance(code, str) and re.fullmatch('[A-F0-9]{10}', code), 'Enter a valid room code.', 404)
        room = w.query('SELECT * FROM orenza_arena_rooms WHERE code=?' + (w.lock if locked else ''), (code,), one=True)
        require(room is not None, 'This room could not be found.', 404)
        if user is not None:
            require(w.query('SELECT user_id FROM orenza_arena_players WHERE code=? AND user_id=?',
                            (code, user), one=True), 'Join this room with its invite code first.', 403)
        return room

    def latest(code, match_id=None):
        if match_id:
            return w.query('SELECT * FROM orenza_arena_matches WHERE code=? AND id=?', (code, identifier(match_id)), one=True)
        return w.query('SELECT * FROM orenza_arena_matches WHERE code=? ORDER BY start_ms DESC LIMIT 1', (code,), one=True)

    def match_end(match):
        return match['start_ms'] + len(json.loads(match['paper'])) * match['round_seconds'] * 1000

    def render_room(user, room, match_id=None):
        code = room['code']
        clock = now_ms()
        config = json.loads(room['config'])
        players = w.query('SELECT user_id,alias,ready,seen_ms FROM orenza_arena_players WHERE code=? ORDER BY alias',
                          (code,), all_rows=True)
        state = dict(code=code, title=room['topic'], mode=config['mode'], now=clock, host=room['host_id'] == user,
                     players=[dict(name=item['alias'], mine=item['user_id'] == user, ready=bool(item['ready']),
                                   online=clock - item['seen_ms'] < 30000, host=item['user_id'] == room['host_id'])
                              for item in players])
        host = next((player for player in players if player['user_id'] == room['host_id']), {})
        state['canTakeOver'] = clock - host.get('seen_ms', 0) >= 30000
        match = latest(code, match_id)
        require(not match_id or match, 'This match could not be found.', 404)
        if not match:
            state['stage'] = 'lobby'
            return state
        paper = json.loads(match['paper'])
        roster = json.loads(match['roster'])
        mine = roster.get(str(user))
        state.update(match=match['id'], count=len(paper), participating=mine is not None, start=match['start_ms'])
        if clock < match['start_ms']:
            return dict(state, stage='starting')
        index = (clock - match['start_ms']) // (match['round_seconds'] * 1000)
        finished = index >= len(paper)
        rows = w.query('SELECT user_id,question_index,answer_index,score FROM orenza_arena_answers WHERE code=? AND match_id=?',
                       (code, match['id']), all_rows=True)
        scores = {uid: 0 for uid in roster}
        own = {}
        for row in rows:
            if finished or row['question_index'] < index:
                scores[str(row['user_id'])] += row['score']
            if row['user_id'] == user:
                own[row['question_index']] = row['answer_index']
        if config['mode'] == 'Solo challenge':
            rng = random.Random(match['id'])
            scores['0'] = sum(100 if rng.random() < .65 else 0 for _ in range(min(index, len(paper))))
        leaderboard = [dict(name=participant['name'], mine=uid == str(user), points=scores[uid],
                            team=participant.get('team')) for uid, participant in roster.items()]
        state['scores'] = sorted(leaderboard, key=lambda item: (-item['points'], item['name']))
        if config['mode'] == 'Team battle':
            state['teams'] = {team: sum(item['points'] for item in leaderboard if item['team'] == team)
                              for team in ('Violet', 'Blue')}
        if finished:
            return dict(state, stage='finished', earnedXp=scores.get(str(user), 0) // 10, results=[
                dict(**question, answer=own.get(index)) for index, question in enumerate(paper)])
        return dict(state, stage='playing', index=index, question=public_question(paper[index]),
                    chosen=own.get(index), deadline=match['start_ms'] + (index + 1) * match['round_seconds'] * 1000)

    @w.route('/arena')
    def list_private_arena(user, _):
        rows = w.query('SELECT r.code,r.topic AS title,m.id,m.start_ms AS started FROM orenza_arena_players p '
                       'JOIN orenza_arena_rooms r ON p.code=r.code LEFT JOIN orenza_arena_matches m ON r.code=m.code '
                       'WHERE p.user_id=? ORDER BY COALESCE(m.start_ms,r.created_ms) DESC LIMIT 25', (user,), all_rows=True)
        return dict(rooms=rows)

    @w.route('/arena/create', 'POST', background=True)
    def create_arena_room(user, data):
        mode = data.get('mode')
        require(mode in ('Solo challenge', '1v1 challenge', 'Group arena', 'Team battle'), 'Choose an arena mode.')
        subject = course_subject(data.get('subject'))
        topic = text(data.get('topic', ''), 160, optional=True)
        count = number(data.get('count'), 1, 10)
        seconds = number(data.get('seconds'), 8, 90)
        difficulty = data.get('difficulty')
        require(difficulty in ('Easy', 'Medium', 'Hard', 'Mixed'), 'Choose a difficulty.')
        if data.get('origin') == 'ai':
            paper = w.ai(user, QUESTION_FORMAT, dict(topic=topic, subject=COURSES[subject]['title'], difficulty=difficulty,
                         count=count, kinds=['multiple choice']),
                         lambda result: checked_questions(result, count, ('multiple choice',), topic))
        else:
            bank = [item for item in catalog_questions(subject) if item['options']
                    and (difficulty == 'Mixed' or difficulty == item['difficulty'])
                    and (not topic or topic.casefold() in item['topic'].casefold())]
            require(len(bank) >= count, f'The course bank has {len(bank)} matching questions. Adjust the filters or choose AI.')
            paper = [shuffled_objective(item) for item in random.sample(bank, count)]
        code = secrets.token_hex(5).upper()
        config = dict(mode=mode, round_seconds=seconds, paper=paper)
        w.query('INSERT INTO orenza_arena_rooms (code,host_id,topic,config,created_ms) VALUES (?,?,?,?,?)',
                (code, user, topic or COURSES[subject]['title'], dump(config), now_ms()))
        w.query('INSERT INTO orenza_arena_players (code,user_id,alias,ready,seen_ms) VALUES (?,?,?,?,?)',
                (code, user, 'Player 1', 1, now_ms()))
        w.commit()
        return dict(room=render_room(user, room_for(user, code)))

    @w.route('/arena/join', 'POST')
    def join_private_arena(user, data):
        code = text(data.get('code'), 10).upper()
        w.begin()
        room = room_for(None, code, locked=True)
        config = json.loads(room['config'])
        require(config['mode'] != 'Solo challenge' or user == room['host_id'], 'This room is for solo practice.', 403)
        existing = w.query('SELECT user_id FROM orenza_arena_players WHERE code=? AND user_id=?', (code, user), one=True)
        if not existing:
            players = w.query('SELECT alias FROM orenza_arena_players WHERE code=?', (code,), all_rows=True)
            require(len(players) < (2 if config['mode'] == '1v1 challenge' else 8), 'This room is full.', 409)
            aliases = {player['alias'] for player in players}
            alias = next(f'Player {index}' for index in range(1, 9) if f'Player {index}' not in aliases)
            w.query('INSERT INTO orenza_arena_players (code,user_id,alias,seen_ms) VALUES (?,?,?,?)',
                    (code, user, alias, now_ms()))
        w.commit()
        return dict(room=render_room(user, room))

    @w.route('/arena/<code>/sync', 'POST')
    def sync_private_arena(user, data, code):
        room = room_for(user, code)
        instant = now_ms()
        w.query('UPDATE orenza_arena_players SET seen_ms=? WHERE code=? AND user_id=? AND seen_ms<?',
                (instant, code, user, instant - 4000))
        w.commit()
        return dict(room=render_room(user, room, data.get('match')))

    @w.route('/arena/<code>/ready', 'POST')
    def ready_private_arena(user, data, code):
        w.begin()
        room = room_for(user, code, locked=True)
        require(type(data.get('ready')) is bool, 'Choose a valid ready state.')
        w.query('UPDATE orenza_arena_players SET ready=?,seen_ms=? WHERE code=? AND user_id=?',
                (int(data['ready']), now_ms(), code, user))
        w.commit()
        return dict(room=render_room(user, room))

    @w.route('/arena/<code>/host', 'POST')
    def take_over_arena(user, _, code):
        w.begin()
        room = room_for(user, code, locked=True)
        host = w.query('SELECT seen_ms FROM orenza_arena_players WHERE code=? AND user_id=?',
                       (code, room['host_id']), one=True)
        require(host is None or now_ms() - host['seen_ms'] >= 30000, 'The host is still connected.', 409)
        w.query('UPDATE orenza_arena_rooms SET host_id=? WHERE code=?', (user, code))
        w.commit()
        return dict(room=render_room(user, room_for(user, code)))

    @w.route('/arena/<code>/start', 'POST')
    def start_private_arena(user, _, code):
        w.begin()
        room = room_for(user, code, locked=True)
        require(user == room['host_id'], 'Only the host can start a match.', 403)
        prior = latest(code)
        if prior and match_end(prior) > now_ms():
            w.commit()
            return dict(room=render_room(user, room))
        config = json.loads(room['config'])
        players = w.query('SELECT user_id,alias,ready,seen_ms FROM orenza_arena_players WHERE code=? ORDER BY alias',
                          (code,), all_rows=True)
        solo = config['mode'] == 'Solo challenge'
        active = [player for player in players if player['user_id'] == user or now_ms() - player['seen_ms'] < 30000]
        require(solo or (len(active) >= 2 and all(item['ready'] for item in active if item['user_id'] != user)),
                'At least two connected players must be ready.', 409)
        roster = {str(item['user_id']): dict(name=item['alias'],
                  team=('Violet', 'Blue')[index % 2] if config['mode'] == 'Team battle' else None)
                  for index, item in enumerate(active)}
        if solo:
            roster['0'] = dict(name='Computer', team=None)
        paper = [shuffled_objective(question) for question in config['paper']]
        random.shuffle(paper)
        w.query('INSERT INTO orenza_arena_matches (code,id,start_ms,round_seconds,paper,roster) VALUES (?,?,?,?,?,?)',
                (code, new_id(), now_ms() + 3500, config['round_seconds'], dump(paper), dump(roster)))
        w.query('UPDATE orenza_arena_players SET ready=0 WHERE code=? AND user_id<>?', (code, user))
        w.commit()
        return dict(room=render_room(user, room))

    @w.route('/arena/<code>/answer', 'POST')
    def answer_private_arena(user, data, code):
        w.begin()
        room = room_for(user, code, locked=True)
        match = latest(code, identifier(data.get('match')))
        require(match and str(user) in json.loads(match['roster']), 'You are not playing in this match.', 403)
        clock = now_ms()
        paper = json.loads(match['paper'])
        index = number(data.get('index'), 0, len(paper) - 1)
        require(clock >= match['start_ms'] and index == (clock - match['start_ms']) // (match['round_seconds'] * 1000),
                'This round has closed.', 409)
        answer = number(data.get('answer'), 0, len(paper[index]['options']) - 1)
        insert = 'INSERT OR IGNORE' if w.sqlite else 'INSERT IGNORE'
        w.query(insert + ' INTO orenza_arena_answers (code,match_id,user_id,question_index,answer_index,score) '
                'VALUES (?,?,?,?,?,?)', (code, match['id'], user, index, answer, 100 if answer == paper[index]['correct'] else 0))
        w.commit()
        return dict(room=render_room(user, room))
