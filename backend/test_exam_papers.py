import copy
import tempfile
import unittest
from pathlib import Path

from app import create_app
from exam_papers_api import load_papers, sync_exam_papers, validate_paper

PAPERS = load_papers()


class ExamPaperTests(unittest.TestCase):
    schema = 'legacy'

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.app = create_app(dict(TESTING=True, DB_DRIVER='sqlite', AUTH_SCHEMA=self.schema,
                                   SQLITE_PATH=str(Path(self.temp.name) / 'exam.sqlite')))
        self.app.check_database()
        self.student = self.account('Student', 'student@example.com')

    def tearDown(self):
        self.temp.cleanup()

    def account(self, name, email):
        client = self.app.test_client()
        response = client.post('/api/auth/register', json=dict(name=name, email=email, password='password-12345'))
        self.assertEqual(response.status_code, 200)
        setattr(self, name.lower() + '_id', response.json['user']['id'])
        return client

    def get(self, path, expected=200, client=None):
        response = (client or self.student).get('/api/exam-preparation/' + path)
        self.assertEqual(response.status_code, expected, response.get_data(as_text=True))
        return response.json

    def post(self, path, body, expected=200, client=None):
        response = (client or self.student).post('/api/exam-preparation/' + path, json=body)
        self.assertEqual(response.status_code, expected, response.get_data(as_text=True))
        return response.json

    def test_signed_out_students_cannot_read_papers(self):
        anonymous = self.app.test_client()
        for path in ('subjects', 'papers', 'papers/ds-model-paper-1', 'questions?course=discrete',
                     'important-questions?course=discrete', 'bookmarks'):
            self.get(path, 401, anonymous)

    def test_subjects_list_papers_per_semester(self):
        subjects = {item['id']: item for item in self.get('subjects')['subjects']}
        self.assertEqual((subjects['discrete']['semester'], subjects['discrete']['papers'],
                          subjects['discrete']['questions']), (1, 2, 36))
        self.assertEqual(subjects['discrete']['undated'], 0)       # missing years were filled in for display
        self.assertEqual((subjects['problem-solving']['semester'], subjects['problem-solving']['papers']), (1, 3))
        architecture = subjects['architecture']
        self.assertEqual((architecture['papers'], architecture['questions'], sorted(architecture['years'])), (3, 43, [2022, 2023, 2025]))
        papers = self.get('papers?course=architecture')['papers']
        # Every paper is listed under 1st semester, where Orenza teaches Computer Architecture.
        self.assertEqual([(paper['year'], paper['session'], paper['semester'], paper['maxMarks']) for paper in papers],
                         [(2022, 'March/April', 1, 100), (2023, 'August/September', 1, 60), (2025, 'January', 1, 80)])
        self.assertTrue(all(paper['missing'] for paper in papers))          # only page 1 of each was supplied
        self.assertTrue(all(paper['missing'] is None for paper in self.get('papers?course=discrete')['papers']))
        papers = self.get('papers?course=discrete')['papers']
        self.assertEqual([paper['id'] for paper in papers], ['ds-model-paper-1', 'ds-ca-cit-nep-2021'])
        self.assertEqual([(paper['maxMarks'], paper['duration']) for paper in papers], [(60, '2 hours'), (60, '2½ Hours')])
        self.get('papers?course=unknown', 404)

    def test_papers_are_stored_word_for_word(self):
        for source in PAPERS:
            paper = self.get('papers/' + source['id'])['paper']
            self.assertEqual((paper['title'], paper['paperCode'], paper['maxMarks']),
                             (source['title'], source.get('paperCode'), source['maxMarks']))
            self.assertEqual([section['key'] for section in paper['sections']], [s['key'] for s in source['sections']])
            for section, expected in zip(paper['sections'], source['sections']):
                self.assertEqual((section['title'], section['instruction'], section['scheme']),
                                 (expected['title'], expected['instruction'], expected['scheme']))
                self.assertEqual(len(section['questions']), len(expected['questions']))
                for question, original in zip(section['questions'], expected['questions']):
                    self.assertEqual((question['number'], question['text'], question['marks']),
                                     (original['number'], original.get('text') or '', original['marks']))
                    self.assertEqual([(part['label'], part['text'], part['marks']) for part in question['parts']],
                                     [(part['label'], part['text'], part.get('marks')) for part in original.get('parts', [])])
        model = self.get('papers/ds-model-paper-1')['paper']
        first = model['sections'][0]['questions'][0]
        self.assertEqual(first['text'], 'Find X and Y if (2x-4,5)=(10,3y-4)')
        self.assertEqual([part['label'] for part in model['sections'][1]['questions'][0]['parts']], ['a.', 'b.', 'c.'])
        self.assertEqual(model['sections'][1]['questions'][5]['figure'], '/exam-papers/ds-model-1-q12-graph.png')
        self.assertIsNone(model['previous'])
        self.assertEqual(model['next'], 'ds-ca-cit-nep-2021')
        self.get('papers/no-such-paper', 404)

    def test_import_runs_again_without_duplicates_and_keeps_bookmarks(self):
        self.post('bookmarks', dict(questionId='ds-model-paper-1-q5', bookmarked=True))
        with self.app.app_context():
            self.assertEqual(sync_exam_papers(self.app.query), [])          # unchanged: nothing written
            changed = copy.deepcopy(PAPERS)
            changed[0]['sections'][0]['questions'][4]['review'] = 'Checked by the teacher.'
            self.assertEqual(sync_exam_papers(self.app.query, changed), ['ds-model-paper-1'])
            self.app.connection().commit()
            counts = self.app.query('SELECT COUNT(*) AS n FROM orenza_exam_questions', one=True)['n']
        self.assertEqual(counts, sum(len(section['questions']) for paper in PAPERS for section in paper['sections']))
        saved = self.get('bookmarks')['questions']
        self.assertEqual([(item['id'], item['review']) for item in saved], [('ds-model-paper-1-q5', 'Checked by the teacher.')])

    def test_bookmarks_and_practice_progress(self):
        self.post('bookmarks', dict(questionId='ds-ca-cit-nep-2021-q13', bookmarked=True))
        self.post('bookmarks', dict(questionId='ds-ca-cit-nep-2021-q13', bookmarked=True))
        self.post('progress', dict(questionId='ds-ca-cit-nep-2021-q13', completed=True))
        self.post('progress', dict(questionId='ds-ca-cit-nep-2021-q1', completed=True))
        self.post('progress', dict(questionId='ds-ca-cit-nep-2021-q1', completed=False))
        questions = self.get('questions?paper=ds-ca-cit-nep-2021&section=C')['questions']
        self.assertEqual([question['number'] for question in questions], [13, 14, 15, 16, 17, 18])
        self.assertEqual((questions[0]['bookmarked'], questions[0]['completed']), (True, True))
        self.assertEqual(len(self.get('bookmarks?course=discrete')['questions']), 1)
        self.assertEqual(self.get('bookmarks?course=architecture')['questions'], [])
        discrete = next(item for item in self.get('subjects')['subjects'] if item['id'] == 'discrete')
        self.assertEqual(discrete['completed'], 1)
        other = self.account('Other', 'other@example.com')
        self.assertEqual(self.get('bookmarks', client=other)['questions'], [])
        self.post('bookmarks', dict(questionId='ds-ca-cit-nep-2021-q13', bookmarked=False))
        self.assertEqual(self.get('bookmarks')['questions'], [])
        self.post('bookmarks', dict(questionId='made-up-question', bookmarked=True), 404)
        self.post('progress', dict(questionId='ds-ca-cit-nep-2021-q2', completed='yes'), 400)
        self.get('questions', 400)

    def test_repeated_questions_are_found_across_papers(self):
        data = self.get('important-questions?course=discrete')
        self.assertEqual(data['papers'], 2)
        groups = {tuple(sorted(item['label'] for item in group['questions'])): group for group in data['repeated']}
        prim = groups[('12', '18')]
        self.assertEqual((prim['match'], prim['papers'], prim['marks']), ('same', 2, [5, 8]))
        self.assertEqual(groups[('11', '17a')]['match'], 'similar')      # inverse of a matrix, different numbers
        for group in data['repeated']:
            self.assertEqual(len({item['paperId'] for item in group['questions']}), 2)
        repeated = {(item['paperId'], item['label']) for group in data['repeated'] for item in group['questions']}
        self.assertNotIn(('ds-ca-cit-nep-2021', '17b'), repeated)   # "Define spanning tree" is not the Prim's question
        single = {(item['paperId'], item['label']) for item in data['single']}
        self.assertFalse(repeated & single)
        self.assertEqual(len(repeated) + len(single), 46)            # every question or sub-question with marks
        self.assertEqual(data['marked'], [])
        architecture = self.get('important-questions?course=architecture')
        groups = {tuple(sorted((item['paperId'], item['label']) for item in group['questions'])) for group in architecture['repeated']}
        self.assertIn((('ca-2022-march-april', '14'), ('ca-2023-august-september', '7'), ('ca-2025-january', '11')), groups)  # K-map
        self.assertIn((('ca-2023-august-september', '8'), ('ca-2025-january', '13')), groups)                               # shift register
        repeated = {item['label'] for group in architecture['repeated'] for item in group['questions'] if item['paperId'] == 'ca-2022-march-april'}
        self.assertNotIn('8', repeated)          # "Explain BSA instruction" is not "instruction formats"
        self.assertEqual(self.get('important-questions?course=problem-solving')['papers'], 3)

    def test_admin_marks_questions_important_and_deletes_students_with_bookmarks(self):
        admin = self.account('Admin', 'admin@example.com')
        with self.app.app_context():
            from admin_api import set_access
            set_access(self.app.query, self.admin_id, is_admin=True)
            self.app.connection().commit()
        path = '/api/admin/exam/paper-questions/ds-model-paper-1-q9/important'
        self.assertEqual(self.student.post(path, json=dict(important=True)).status_code, 403)
        self.assertEqual(admin.post(path, json=dict(important=True)).status_code, 200)
        listing = admin.get('/api/admin/exam/paper-questions?course=discrete').json['questions']
        self.assertEqual([item['id'] for item in listing if item['important']], ['ds-model-paper-1-q9'])
        marked = self.get('important-questions?course=discrete')['marked']
        self.assertEqual([item['text'] for item in marked], ['Explain Tower of Hanoi problem .'])
        with self.app.app_context():
            sync_exam_papers(self.app.query, [dict(paper, title=paper['title'] + ' ') for paper in PAPERS])
            self.app.connection().commit()
        self.assertEqual(len(self.get('important-questions?course=discrete')['marked']), 1)   # kept on re-import
        self.post('bookmarks', dict(questionId='ds-model-paper-1-q9', bookmarked=True))
        self.post('progress', dict(questionId='ds-model-paper-1-q9', completed=True))
        self.assertEqual(admin.post(f'/api/admin/students/{self.student_id}/delete', json={}).status_code, 200)

    def test_broken_transcriptions_are_rejected(self):
        paper = copy.deepcopy(PAPERS[0])
        paper['sections'][2]['questions'][0]['parts'][0]['marks'] = 5        # 5 + 4 is not 8
        with self.assertRaisesRegex(ValueError, 'add up to 9'):
            validate_paper(paper)
        paper = copy.deepcopy(PAPERS[0])
        paper['sections'][0]['questions'][1]['number'] = 1
        with self.assertRaisesRegex(ValueError, 'unique'):
            validate_paper(paper)
        for source in PAPERS:
            validate_paper(source)


class CurrentSchemaExamPaperTests(ExamPaperTests):
    schema = 'current'


if __name__ == '__main__':
    unittest.main()
