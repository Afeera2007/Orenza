"""Phased, topic-by-topic syllabus for every course, read from course_syllabus.txt."""
from pathlib import Path

FIRST_TOPIC = 101


def stage(level):
    """Map a phase label such as 'Intermediate to Advanced' to the Basic/Intermediate/Advanced scale."""
    if 'Advanced' in level or level == 'Practical':
        return 'Advanced'
    return 'Intermediate' if 'Intermediate' in level else 'Basic'


def load_syllabus(path=None):
    path = path or Path(__file__).with_name('course_syllabus.txt')
    courses = {}
    course = phase = None
    for number, raw in enumerate(path.read_text(encoding='utf-8').splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith('# '):
            continue
        if line.startswith('@ '):
            course_id = line[2:].strip()
            if course_id in courses:
                raise ValueError(f'Line {number}: duplicate course {course_id}')
            course = courses[course_id] = dict(phases=[], topics=[])
            phase = None
        elif line.startswith('## '):
            if course is None:
                raise ValueError(f'Line {number}: phase before any course')
            title, days, level = (part.strip() for part in line[3:].split('|'))
            phase = dict(number=len(course['phases']) + 1, title=title, days=days, level=level, stage=stage(level))
            course['phases'].append(phase)
        else:
            if phase is None:
                raise ValueError(f'Line {number}: topic before any phase')
            title, _, reuse = line.partition(' = ')
            course['topics'].append(dict(
                number=FIRST_TOPIC + len(course['topics']), title=title.strip(), phase=phase['number'],
                level=phase['stage'], reuse=int(reuse) if reuse else None))
    return courses
