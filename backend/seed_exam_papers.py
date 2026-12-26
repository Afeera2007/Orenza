"""Check exam_papers.json and copy its university question papers into the database.

Usage (from the project folder):
    .\\.runtime\\python\\python.exe backend\\seed_exam_papers.py           # check and import
    .\\.runtime\\python\\python.exe backend\\seed_exam_papers.py --check   # only check the file

The server also does this at every start. Running it again adds no duplicates: unchanged papers are skipped and
a corrected paper is updated in place, so students keep their bookmarks and progress.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def main(arguments):
    from exam_papers_api import load_papers, validate_paper
    papers = load_papers()
    try:
        for paper in papers:
            validate_paper(paper)
    except ValueError as exc:
        print(f'exam_papers.json has a problem: {exc}')
        return 1
    count = sum(len(section['questions']) for paper in papers for section in paper['sections'])
    print(f'exam_papers.json is valid: {len(papers)} papers, {count} questions.')
    if '--check' in arguments:
        return 0
    from app import create_app
    app = create_app()
    app.check_database()          # creates the tables and imports the papers
    with app.app_context():
        rows = app.query('SELECT p.paper_id,p.title,COUNT(q.question_id) AS questions FROM orenza_exam_papers p '
                         'LEFT JOIN orenza_exam_questions q ON q.paper_id=p.paper_id '
                         'GROUP BY p.paper_id,p.title ORDER BY p.paper_id', all_rows=True)
    for row in rows:
        print(f'  {row["paper_id"]}: {row["title"]} ({row["questions"]} questions)')
    print('Done. Reload the website to see the papers.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
