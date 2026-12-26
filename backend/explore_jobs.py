"""Bounded background work with private status and short-lived results."""
from concurrent.futures import ThreadPoolExecutor
import secrets
import threading
import time

from explore_ai import StudyError, require


class StudyJobs:
    def __init__(self, app):
        self.app = app
        self.executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix='orenza-ai')
        self.lock = threading.Lock()
        self.jobs = {}

    def enqueue(self, user, work):
        instant = time.monotonic()
        with self.lock:
            for key, job in list(self.jobs.items()):
                if job.get('expiry', instant + 1) <= instant:
                    del self.jobs[key]
            waiting = [job for job in self.jobs.values() if job['state'] == 'pending']
            require(not any(job['user'] == user for job in waiting), 'An AI request is already running for your account.', 429)
            require(len(waiting) < 6 and len(self.jobs) < 500, 'AI tools are busy. Try again shortly.', 503)
            key = secrets.token_hex(16)
            self.jobs[key] = {'user': user, 'state': 'pending'}
        self.executor.submit(self._execute, key, work)
        return key

    def _execute(self, key, work):
        try:
            with self.app.app_context():
                result = work()
            value = {'state': 'done', 'result': result}
        except StudyError as exc:
            value = {'state': 'error', 'message': str(exc), 'status': exc.status}
        except Exception as exc:
            self.app.logger.error('Explore background job failed: %s', type(exc).__name__)
            value = {'state': 'error', 'message': 'The request failed. Please try again.', 'status': 500}
        with self.lock:
            self.jobs[key].update(value, expiry=time.monotonic() + 300)

    def status(self, user, key):
        instant = time.monotonic()
        with self.lock:
            job = self.jobs.get(key)
            require(job and job['user'] == user and job.get('expiry', instant + 1) > instant,
                    'This request is unavailable. Start a new request.', 404)
            if job['state'] == 'error':
                raise StudyError(job['message'], job['status'])
            return {field: job[field] for field in ('state', 'result') if field in job}
