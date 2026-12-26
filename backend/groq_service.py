"""Server-side Groq transport shared by all educational features."""
import json
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class AIError(Exception):
    def __init__(self, message, status):
        super().__init__(message)
        self.status = status


def completion_text(key, payload):
    request = Request('https://api.groq.com/openai/v1/chat/completions', json.dumps(payload).encode(),
                      headers={'Authorization': f'Bearer {key}', 'Content-Type': 'application/json',
                               'User-Agent': 'Orenza-AI-Tutor/1.0'})
    with urlopen(request, timeout=30) as response:
        result = json.loads(response.read(2 * 1024 * 1024))
    choice = result['choices'][0]
    content = choice['message']['content']
    if choice.get('finish_reason') == 'length' or not isinstance(content, str) or not content.strip():
        raise ValueError('Incomplete completion')
    return content.strip()


class GroqService:
    def __init__(self, app):
        self.app = app
        self.cooldowns = {}
        self.lock = threading.Lock()
        self.slots = threading.BoundedSemaphore(3)

    def complete(self, user, instructions, prompt, *, history=(), image=None, structured=False, tokens=2200):
        key = self.app.config.get('GROQ_API_KEY')
        text_model = self.app.config.get('GROQ_MODEL')
        if not key or not text_model:
            raise AIError('Groq configuration required. Set GROQ_API_KEY and GROQ_MODEL on the server.', 503)
        model = self.app.config.get('GROQ_VISION_MODEL') if image else text_model
        if not model:
            raise AIError('Image analysis requires GROQ_VISION_MODEL on the server. Text tools are available.', 503)

        if not self.slots.acquire(blocking=False):
            raise AIError('AI tools are busy. Try again in a moment.', 429)
        try:
            now = time.monotonic()
            with self.lock:
                self.cooldowns = {uid: end for uid, end in self.cooldowns.items() if end > now}
                if user in self.cooldowns:
                    raise AIError('Please wait a few seconds before requesting another AI result.', 429)
                self.cooldowns[user] = now + 6

            content = prompt if not image else [{'type': 'text', 'text': prompt},
                                                {'type': 'image_url', 'image_url': {'url': image}}]
            payload = {'model': model, 'messages': [{'role': 'system', 'content': instructions},
                                                   *history, {'role': 'user', 'content': content}],
                       'max_completion_tokens': tokens}
            if structured:
                payload['response_format'] = {'type': 'json_object'}
                payload['temperature'] = 0.2
            try:
                answer = completion_text(key, payload)
            except HTTPError as exc:
                # JSON mode occasionally rejects a malformed model reply; one fresh attempt usually succeeds.
                if not structured or exc.code != 400 or b'json_validate_failed' not in exc.read(8192):
                    raise
                exc.close()
                self.app.logger.warning('Groq returned invalid JSON; retrying once')
                answer = completion_text(key, payload)
            if structured:
                answer = json.loads(answer)
                if not isinstance(answer, dict):
                    raise ValueError('Expected a JSON object')
            return answer
        except HTTPError as exc:
            self.app.logger.warning('Groq request failed with HTTP %s', exc.code)
            exc.close()
            if exc.code == 429:
                raise AIError('The AI provider is limiting requests right now. Try again shortly.', 503) from exc
            if exc.code in (401, 403, 404):
                raise AIError('Groq could not authorize the configured key or model. Check the server settings.', 503) from exc
            if exc.code == 400:
                raise AIError('Groq rejected the request. Check that the configured model supports this input.', 502) from exc
            raise AIError('Groq is temporarily unavailable. Try again shortly.', 502) from exc
        except (URLError, TimeoutError, ValueError, TypeError, KeyError, IndexError) as exc:
            self.app.logger.warning('Groq completion failed: %s', type(exc).__name__)
            raise AIError('The AI service did not return a usable result. Please try again.', 502) from exc
        finally:
            self.slots.release()


def groq_service(app):
    if 'orenza_groq' not in app.extensions:
        app.extensions['orenza_groq'] = GroqService(app)
    return app.extensions['orenza_groq']
