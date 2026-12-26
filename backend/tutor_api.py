"""Authenticated AI tutoring and account-owned text history."""
import base64
import json
import re
import secrets

from flask import jsonify, request
from groq_service import AIError, groq_service
from tutor_engine import build_instructions, describe, understand

IMAGE_LIMIT = 10 * 1024 * 1024
IMAGE_SIGNATURES = {
    'image/png': b'\x89PNG\r\n\x1a\n',
    'image/jpeg': b'\xff\xd8\xff',
    'image/webp': b'RIFF',
    'image/gif': b'GIF8',
}
# 'auto' lets the question decide the answer format; the others adjust the tone (tutor_engine.STYLE_TONES).
STYLES = ('auto', 'simple', 'step-by-step', 'detailed', 'socratic')
HISTORY_LIMIT = 10      # earlier messages (5 exchanges) sent back for follow-up questions


def register_tutor_routes(app, current_user, error, query=None, connection=None):
    ai = groq_service(app)

    @app.post('/api/tutor/ask')
    def ask_tutor():
        user = current_user()
        if not user:
            return error('Sign in to use the tutor.', 401)
        question = request.form.get('question', '').strip()
        style = request.form.get('style', 'auto')
        subject = request.form.get('subject', '').strip()
        save = request.form.get('save') == 'yes'
        replace_turn = request.form.get('replaceTurn', '')
        if style not in STYLES or len(subject) > 120:
            return error('Choose a valid subject and explanation style.')
        if replace_turn and (not query or not re.fullmatch(r'[a-f0-9]{32}', replace_turn)):
            return error('Choose a valid saved tutor reply.')
        if replace_turn and not query('SELECT 1 FROM orenza_tutor_turns WHERE turn_id=? AND user_id=?',
                                      (replace_turn, user['id']), one=True):
            return error('Saved tutor reply was not found.', 404)
        if replace_turn:
            connection().rollback()
        image = request.files.get('image')
        try:
            history = json.loads(request.form.get('history', '[]'))
        except ValueError:
            return error('Invalid conversation history.')
        if (not isinstance(history, list) or len(history) > HISTORY_LIMIT or len(history) % 2
                or any(not isinstance(item, dict)
                       or item.get('role') != ('user' if i % 2 == 0 else 'assistant')
                       or not isinstance(item.get('text'), str) or len(item['text']) > 2000
                       for i, item in enumerate(history))):
            return error('Invalid conversation history.')
        history = [{'role': item['role'], 'content': item['text']} for item in history]
        if len(question) > 2000:
            return error('Keep your question to 2,000 characters.')
        if not question and image is None:
            return error('Enter a question or attach an image.')
        prompt = question or 'Explain the attached study question.'
        image_url = None
        if image is not None:
            media_type = image.mimetype
            signature = IMAGE_SIGNATURES.get(media_type)
            binary = image.read(IMAGE_LIMIT + 1)
            if len(binary) > IMAGE_LIMIT:
                return error('Choose an image no larger than 10 MB.', 413)
            if not signature or not binary.startswith(signature) or (media_type == 'image/webp' and binary[8:12] != b'WEBP'):
                return error('Choose a valid PNG, JPEG, WebP, or GIF image.')
            encoded = base64.b64encode(binary).decode('ascii')
            image_url = f'data:{media_type};base64,{encoded}'

        # Subject, topic and intent are resolved locally from the question, the selected course and earlier turns.
        understanding = understand(prompt, history, subject)
        instructions, tokens = build_instructions(understanding, style)
        details = describe(understanding)
        subject = details['subject'] or subject
        try:
            answer = ai.complete(user['id'], instructions, prompt, history=history, image=image_url, tokens=tokens)
        except AIError as exc:
            return error(str(exc), exc.status)
        turn_id = None
        if replace_turn:
            query('UPDATE orenza_tutor_turns SET answer=?, subject=?, style=? WHERE turn_id=? AND user_id=?',
                  (answer, subject, style, replace_turn, user['id']))
            connection().commit()
            turn_id = replace_turn
        elif save and query:
            turn_id = secrets.token_hex(16)
            query('INSERT INTO orenza_tutor_turns (turn_id,user_id,question,answer,subject,style) VALUES (?,?,?,?,?,?)',
                  (turn_id, user['id'], prompt, answer, subject, style))
            connection().commit()
        return jsonify(answer=answer, turnId=turn_id, **details)

    if not query:
        return

    @app.get('/api/tutor/history')
    def history():
        user = current_user()
        if not user:
            return error('Sign in to view tutor history.', 401)
        turns = query('SELECT turn_id AS id,question,answer,subject,style FROM orenza_tutor_turns '
                      'WHERE user_id=? ORDER BY created_at DESC,turn_id DESC LIMIT 20', (user['id'],), all_rows=True)
        return jsonify(turns=list(reversed(turns)))

    @app.post('/api/tutor/history/clear')
    def clear_history():
        user = current_user()
        if not user:
            return error('Sign in to clear tutor history.', 401)
        query('DELETE FROM orenza_tutor_turns WHERE user_id=?', (user['id'],))
        connection().commit()
        return jsonify(turns=[])
