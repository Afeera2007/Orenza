"""Private concept diagrams and Omni topic sessions."""
import json

from explore_ai import array, number, object_value, require, text
from explore_content import MULTIPLE_CHOICE_JSON, QUESTION_RULES, checked_questions
from explore_api import RESOURCE_TYPES, dump, identifier, new_id, now_ms, topic_name
from learning_api import COURSES
VISUAL_TYPES = ('Mind map', 'Flowchart', 'Layers', 'Entity relationships', 'Architecture')
OMNI_MODES = ('Learn', 'Ask', 'Visualize', 'Knowledge Arena', 'Listen', 'Revise', 'Practise Viva', 'Study Plan')
RESPONSE_MODES = ('Learn', 'Revise', 'Practise Viva')


def visual_payload(value):
    kind = value.get('format')
    require(kind in VISUAL_TYPES, 'Choose a valid diagram format.')
    nodes = [dict(label=text(item.get('label'), 85), detail=text(item.get('detail'), 550),
                  example=text(item.get('example', ''), 280, optional=True))
             for item in map(object_value, array(value.get('nodes'), 2, 12))]
    edges = []
    for edge in array(value.get('edges'), 1, 28):
        left, right = array(edge, 2, 2)
        require(left != right, 'A diagram edge requires two distinct nodes.')
        edges.append([number(left, 0, len(nodes) - 1), number(right, 0, len(nodes) - 1)])
    return dict(format=kind, nodes=nodes, edges=edges)


def save_payload(kind, data):
    if kind == 'visual':
        if data.get('format') == 'Algorithm':
            from explore_visual_algorithms import ALGORITHMS
            require(data.get('algorithm') in ALGORITHMS, 'Choose a supported algorithm.')
            return dict(format='Algorithm', algorithm=data['algorithm'])
        return visual_payload(data)
    require(kind == 'omni', 'Unknown resource type.', 404)
    subject = data.get('subject', '')
    require(isinstance(subject, str) and (not subject or subject in COURSES), 'Choose a valid subject.')
    difficulty = data.get('difficulty')
    require(difficulty in ('Easy', 'Medium', 'Hard', 'Mixed'), 'Choose a valid difficulty.')
    return dict(subject=subject, difficulty=difficulty, source=text(data.get('source', ''), 10000, optional=True),
                objective=text(data.get('objective', ''), 300, optional=True))


def register_resources(w):
    def update_omni(user, session, activities):
        context = {key: session[key] for key in ('subject', 'difficulty', 'source', 'objective')}
        stamp = max(now_ms(), session['updated'] + 1)
        w.query("UPDATE orenza_resources SET payload=?,updated_ms=? WHERE user_id=? AND kind='omni' AND id=?",
                (dump(dict(context, activities=activities)), stamp, user, session['id']))
        w.commit()
        return dict(activities=activities)

    @w.route('/resources/<kind>')
    def list_study_resources(user, _, kind):
        require(kind in RESOURCE_TYPES, 'Unknown resource type.', 404)
        from flask import request
        page = number(request.args.get('page', 0, type=int), 0, 10000)
        rows = w.query('SELECT id,title,updated_ms AS updated FROM orenza_resources WHERE user_id=? AND kind=? '
                       'ORDER BY updated_ms DESC,id DESC LIMIT 21 OFFSET ?', (user, kind, page * 20), all_rows=True)
        return dict(items=rows[:20], more=len(rows) > 20)

    @w.route('/resources/<kind>/<resource_id>')
    def get_study_resource(user, _, kind, resource_id):
        return dict(item=w.resource(user, kind, identifier(resource_id)))

    @w.route('/resources/<kind>/save', 'POST')
    def save_study_resource(user, data, kind):
        require(kind in RESOURCE_TYPES, 'Unknown resource type.', 404)
        title = topic_name(data.get('title'))
        payload = save_payload(kind, object_value(data.get('content')))
        existing = data.get('id')
        stamp = now_ms()
        if existing is not None:
            identifier(existing)
            w.begin()
            old = w.resource(user, kind, existing, lock=True)
            require(data.get('updated') == old['updated'] or kind == 'omni',
                    'This resource changed in another tab. Reopen it before saving.', 409)
            stamp = max(stamp, old['updated'] + 1)
            if kind == 'omni':
                payload.update(activities=old['activities'])
            w.query('UPDATE orenza_resources SET title=?,payload=?,updated_ms=? WHERE user_id=? AND kind=? AND id=?',
                    (title, dump(payload), stamp, user, kind, existing))
        else:
            existing = new_id()
            if kind == 'omni':
                payload['activities'] = {}
            w.query('INSERT INTO orenza_resources (user_id,kind,id,title,payload,updated_ms) VALUES (?,?,?,?,?,?)',
                    (user, kind, existing, title, dump(payload), stamp))
        w.commit()
        return dict(item=dict(id=existing, title=title, updated=stamp, **payload))

    @w.route('/resources/<kind>/<resource_id>/delete', 'POST')
    def delete_study_resource(user, _, kind, resource_id):
        require(kind in RESOURCE_TYPES, 'Unknown resource type.', 404)
        w.query('DELETE FROM orenza_resources WHERE user_id=? AND kind=? AND id=?', (user, kind, identifier(resource_id)))
        w.commit()
        return dict(deleted=True)

    @w.route('/omni/<resource_id>/activity', 'POST')
    def omni_activity(user, data, resource_id):
        mode = data.get('mode')
        require(mode in OMNI_MODES, 'Choose a valid learning mode.')
        w.begin()
        session = w.resource(user, 'omni', identifier(resource_id), lock=True)
        activities = session['activities']
        reference = data.get('reference')
        previous = activities.get(mode, {})
        entry = dict(previous, opened=now_ms())
        if reference is not None:
            if mode == 'Visualize':
                w.resource(user, 'visual', identifier(reference))
            elif mode == 'Knowledge Arena':
                match = w.query('SELECT m.* FROM orenza_arena_matches m JOIN orenza_arena_players p ON p.code=m.code '
                                'WHERE m.id=? AND p.user_id=?', (identifier(reference), user), one=True)
                require(match and str(user) in json.loads(match['roster']) and
                        now_ms() >= match['start_ms'] + len(json.loads(match['paper'])) * match['round_seconds'] * 1000,
                        'Finish this arena match first.', 409)
            else:
                require(False, 'This learning mode does not support linked resources.')
            entry.update(reference=reference, completed=now_ms())
        activities[mode] = entry
        return update_omni(user, session, activities)

    @w.route('/omni/<resource_id>/responses/<mode>')
    def read_omni_response(user, _, resource_id, mode):
        require(mode in RESPONSE_MODES, 'Choose a valid study mode.', 404)
        session = w.resource(user, 'omni', identifier(resource_id))
        activity = session['activities'].get(mode, {})
        if 'body' in activity:
            return dict(body=activity['body'])
        if activity.get('reference'):
            row = w.query("SELECT payload FROM orenza_resources WHERE user_id=? AND kind='note' AND id=?",
                          (user, activity['reference']), one=True)
            if row:
                return dict(body=json.loads(row['payload'])['body'])
        return dict(body=None)

    @w.route('/omni/<resource_id>/responses/<mode>', 'POST')
    def save_omni_response(user, data, resource_id, mode):
        require(mode in RESPONSE_MODES, 'Choose a valid study mode.', 404)
        body = text(data.get('body'), 16000)
        w.begin()
        session = w.resource(user, 'omni', identifier(resource_id), lock=True)
        activities = session['activities']
        activities[mode] = dict(activities.get(mode, {}), body=body, completed=now_ms())
        return update_omni(user, session, activities)

    @w.route('/omni/<resource_id>/path', 'POST', background=True)
    def recommend_omni_path(user, _, resource_id):
        session = w.resource(user, 'omni', identifier(resource_id))
        completed = [mode for mode in OMNI_MODES if session['activities'].get(mode, {}).get('completed')]
        options = [mode for mode in OMNI_MODES if mode not in completed]
        require(options, 'All suggested learning modes are already recorded.')

        def validate(result):
            path = array(result.get('path'), 1, min(5, len(options)))
            steps = [dict(mode=text(item.get('mode'), 40), reason=text(item.get('reason'), 280))
                     for item in map(object_value, path)]
            require(all(item['mode'] in options for item in steps) and
                    len({item['mode'] for item in steps}) == len(steps), 'Invalid learning path.')
            return dict(path=steps)

        return w.ai(user, 'Recommend up to five optional next learning activities from the supplied options. '
                    'Use only supplied progress evidence. Return {"path":[{"mode":"allowed mode","reason":"why to try it"}]}.',
                    dict(topic=session['title'], objective=session['objective'], completed=completed, options=options), validate)

    @w.route('/omni/<resource_id>/brief', 'POST', background=True)
    def omni_brief(user, _, resource_id):
        session = w.resource(user, 'omni', identifier(resource_id))

        def validate(result):
            questions = checked_questions(result, 3, ['multiple choice'], session['title'])
            return dict(explanation=text(result.get('explanation'), 2600),
                        notes=text(result.get('notes'), 2600),
                        concepts=[text(item, 130) for item in array(result.get('concepts'), 3, 6)],
                        plan=[text(item, 160) for item in array(result.get('plan'), 2, 4)],
                        questions=questions)

        return w.ai(user, 'Create one study brief. Use these exact JSON keys and shapes: '
                    '{"explanation":"short explanation","notes":"revision notes","concepts":["idea"],'
                    '"plan":["action"],"questions":[' + MULTIPLE_CHOICE_JSON + ']}.'
                    + QUESTION_RULES
                    + ' Keep explanation and notes under 2600 characters each. '
                    'Give 3 to 6 short concepts, 2 to 4 short study actions, and exactly 3 questions with kind "multiple choice" '
                    'and 4 options each.',
                    {key: session[key] for key in ('title', 'subject', 'difficulty', 'source', 'objective')}, validate)

    @w.route('/omni/<resource_id>/generate', 'POST', background=True)
    def generate_omni_response(user, data, resource_id):
        mode = data.get('mode')
        require(mode in RESPONSE_MODES, 'Choose a valid study mode.')
        session = w.resource(user, 'omni', identifier(resource_id))
        material = {key: session[key] for key in ('title', 'subject', 'difficulty', 'source', 'objective')}
        material['answer'] = text(data.get('answer', ''), 600, optional=True)
        material['completed'] = [name for name in OMNI_MODES if session['activities'].get(name, {}).get('completed')]
        instructions = {
            'Learn': 'Give a structured explanation of the topic with a worked example.',
            'Revise': 'Give a focused review of the topic using the supplied activity and study context.',
            'Practise Viva': 'Ask one oral exam question. If an answer is supplied, give feedback and a follow-up question.',
        }[mode]
        return w.ai(user, instructions + ' Return {"body":"plain study text"}.', material,
                    lambda result: dict(body=text(result.get('body'), 16000)))

    @w.route('/visuals/generate', 'POST', background=True)
    def generate_study_diagram(user, data):
        topic = topic_name(data.get('topic'))
        source = text(data.get('source', ''), 10000, optional=True)
        kind = data.get('format')
        require(kind == 'Auto' or kind in VISUAL_TYPES, 'Choose a diagram format.')
        instructions = ('If the requested format is Auto, choose exactly one value from the allowed formats. Otherwise copy '
                        'the requested format exactly. Return JSON with keys format, nodes, and edges. Each node has label, '
                        'detail, and example strings. Use 2 to 12 nodes, labels up to 85 characters, details up to 550 '
                        'characters, examples up to 280 characters, and 1 to 28 edges. Each edge is a pair of node indices.')
        def validate(result):
            diagram = visual_payload(result)
            require(kind == 'Auto' or diagram['format'] == kind, 'Diagram format did not match.')
            return diagram
        return w.ai(user, instructions, dict(topic=topic, source=source, format=kind, allowed=list(VISUAL_TYPES)), validate)

