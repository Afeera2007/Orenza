"""Original BCA prototype curriculum. Stable course and lesson IDs protect saved progress."""
from pathlib import Path

SEMESTERS = [
    'Computer Science Foundations', 'Programming and System Fundamentals',
    'Databases, Programming and Networking', 'Artificial Intelligence and Advanced Computing',
    'Software Development and Data Analytics', 'Advanced Computing Technologies',
]

# IDs for Python, databases and web programming match the existing catalog.
# JavaScript remains available as a supplementary course without a semester.
COURSE_ROWS = """
discrete|1|Discrete Structure|Build and evaluate logical statements, counting arguments and graph models.|School algebra|chart
problem-solving|1|Problem Solving Technique|Turn a written problem into a precise, testable algorithm.|Basic arithmetic|tutor
architecture|1|Computer Architecture|Explain how processors represent data, execute instructions and access memory.|Binary arithmetic is helpful|visual
data-structures|2|Data Structures|Choose arrays, queues, trees and other structures based on the operations needed.|Problem Solving Technique|visual
java|2|Object Oriented Programming Using Java|Model a problem with classes, interfaces and reusable Java collections.|Problem Solving Technique|book
operating-system|2|Operating System|Reason about scheduling, virtual memory and shared resources.|Computer Architecture|settings
database|3|Database Management System|Design relational tables, write queries and reason about transaction safety.|Basic logic|book
python|3|Python Programming|Write and test Python programs that process data and coordinate tasks.|No programming experience needed|tutor
networks|3|Computer Networks|Trace communication across layers, subnets and transport protocols.|Computer Architecture is helpful|visual
cyber-security|3|Cyber Security|Identify security risks and choose controls for protecting information and services.|Computer Networks is helpful|check
ai|4|Artificial Intelligence|Model intelligent agents, compare search strategies and evaluate AI systems.|Discrete Structure and Python Programming|tutor
algorithms|4|Design and Analysis of Algorithms|Analyze algorithm cost and select a strategy you can justify.|Data Structures and Discrete Structure|chart
internet-technologies|4|Internet Technologies|Trace how names, requests, certificates and caches support web applications.|Computer Networks|visual
ethical-hacking|4|Ethical Hacking|Define authorization boundaries and practice defensive review and reporting.|Cyber Security and Computer Networks|check
web|5|Web Programming|Build accessible, responsive web pages and reason about browser application behavior.|No web programming experience needed|book
data-analytics|5|Data Analytics|Clean data, visualize variation and communicate conclusions with appropriate caveats.|Basic arithmetic and statistics|chart
software-engineering|5|Software Engineering|Translate requirements into testable, maintainable software deliverables.|A programming course|settings
cryptography|5|Cryptography and Network Security|Choose protection for confidentiality, integrity and authenticity.|Discrete Structure and Computer Networks|check
quantitative|5|Quantitative Technique|Use probability, optimization and quantitative models to support decisions.|School algebra|chart
machine-learning|6|Machine Learning|Train and evaluate predictive models with attention to leakage and generalization.|Python Programming and basic statistics|chart
cloud|6|Cloud Computing|Select cloud services and design for reliability, recovery and predictable cost.|Operating System and Computer Networks|visual
data-mining|6|Data Mining|Discover patterns in data and distinguish descriptive patterns from useful decisions.|Data Analytics and Python Programming|chart
theory|6|Theory of Computation|Model languages with automata and reason about computability.|Discrete Structure|book
"""


def load_bca_catalog():
    courses = {}
    for row in COURSE_ROWS.strip().splitlines():
        course_id, semester, title, description, prerequisite, icon = row.split('|')
        courses[course_id] = dict(id=course_id, semester=int(semester), title=title, description=description,
                                  prerequisite=prerequisite, icon=icon, color='#7955bf', modules=[])
    for line in Path(__file__).with_name('bca_lessons.txt').read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        (course_id, level, title, overview, application, example, prompt, hint, solution,
         question, correct, distractor, other) = line.split('|')
        modules = courses[course_id]['modules']
        modules.append(dict(
            number=8 + len(modules), level=level, title=title, overview=overview, application=application,
            example=example.replace('\\n', '\n'), exercise=dict(prompt=prompt, hint=hint, solution=solution),
            quiz=[question, correct, distractor, other], minutes={'Basic': 20, 'Intermediate': 25, 'Advanced': 30}[level],
        ))
    return courses
