from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app import create_app
from streak import DAY_MS, record_activity, streak_state

HOUR = 60 * 60 * 1000
# Monday 2026-12-07 08:00 in India (UTC+5:30); getTimezoneOffset() reports -330 there.
MONDAY_8AM = 1796610600000
INDIA = -330


class StreakRulesTest(unittest.TestCase):
    def setUp(self):
        self.row = None

    def query(self, sql, params=(), one=False, **_):
        if sql.startswith('SELECT'):
            return self.row
        start, last, best = params[:3] if sql.startswith('UPDATE') else params[1:]
        self.row = dict(chain_start_ms=start, last_ms=last, best_days=best)

    def study(self, at):
        record_activity(self.query, 1, at=at, offset=INDIA)

    def state(self, at):
        return streak_state(self.row, at, INDIA)

    def test_days_count_while_activity_stays_within_24_hours(self):
        self.assertEqual(self.state(MONDAY_8AM)['current'], 0)
        self.study(MONDAY_8AM)
        self.assertEqual(self.state(MONDAY_8AM + HOUR) | {'now': 0},
                         dict(current=1, best=1, deadline=MONDAY_8AM + DAY_MS, studiedToday=True, lost=0, now=0))
        self.study(MONDAY_8AM + 10 * HOUR)  # Same day: still one day, timer resets.
        self.assertEqual(self.state(MONDAY_8AM + 11 * HOUR)['current'], 1)
        self.assertEqual(self.state(MONDAY_8AM + 11 * HOUR)['deadline'], MONDAY_8AM + 34 * HOUR)
        self.study(MONDAY_8AM + 33 * HOUR)  # Tuesday 17:00, 23 hours later.
        tuesday = self.state(MONDAY_8AM + 34 * HOUR)
        self.assertEqual((tuesday['current'], tuesday['best'], tuesday['studiedToday']), (2, 2, True))
        wednesday = self.state(MONDAY_8AM + 48 * HOUR)
        self.assertEqual((wednesday['current'], wednesday['studiedToday']), (2, False))

    def test_streak_breaks_after_24_hours_without_study(self):
        self.study(MONDAY_8AM)
        self.study(MONDAY_8AM + 20 * HOUR)
        self.assertEqual(self.state(MONDAY_8AM + 44 * HOUR)['current'], 2)
        broken = self.state(MONDAY_8AM + 44 * HOUR + 1)
        self.assertEqual((broken['current'], broken['lost'], broken['deadline'], broken['best']), (0, 2, None, 2))
        self.study(MONDAY_8AM + 50 * HOUR)
        restarted = self.state(MONDAY_8AM + 51 * HOUR)
        self.assertEqual((restarted['current'], restarted['best']), (1, 2))


class StreakApiTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app = create_app(dict(TESTING=True, DB_DRIVER='sqlite', SQLITE_PATH=str(Path(self.temp.name) / 'streak.sqlite')))
        self.app.check_database()
        self.client = self.app.test_client()
        self.client.post('/api/auth/register', json=dict(name='Streak', email='streak@example.invalid', password='Test-Learner-123'))

    def streak(self):
        return self.client.get('/api/streak', headers={'X-Timezone-Offset': str(INDIA)}).json['streak']

    def test_study_actions_start_and_extend_the_streak(self):
        self.assertEqual(self.streak()['current'], 0)
        with patch('streak.now_ms', return_value=MONDAY_8AM):
            self.client.post('/api/learning/courses/python/lessons/101', json={'bookmarked': True})
            self.assertEqual(self.streak()['current'], 0)  # Opening or bookmarking is not studying.
            self.client.post('/api/learning/courses/python/lessons/101', json={'completed': True},
                             headers={'X-Timezone-Offset': str(INDIA)})
            self.assertEqual(self.streak()['current'], 1)
        task = dict(title='Revise loops', date='2026-12-08', time='09:00', minutes=30, done=False)
        with patch('streak.now_ms', return_value=MONDAY_8AM + 30 * HOUR):
            saved = self.client.post('/api/study/tasks/save', json={'create': [task]}).json['tasks'][0]
            self.assertEqual(self.streak()['current'], 0)  # Planning is not studying; 30 hours passed.
            self.client.post('/api/study/tasks/save', json={'update': [{'id': saved['id'], 'done': True}]},
                             headers={'X-Timezone-Offset': str(INDIA)})
            state = self.streak()
        self.assertEqual((state['current'], state['best'], state['deadline']), (1, 1, MONDAY_8AM + 54 * HOUR))
        self.assertEqual(self.app.test_client().get('/api/streak').status_code, 401)
