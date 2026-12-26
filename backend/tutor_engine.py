"""Subject, topic and intent understanding for the AI Tutor, and the answer instructions built from them.

Detection is local and deterministic: it needs no extra AI call, so it is fast, testable and does not use the
provider's rate limit. The language model then answers with precise format and length instructions.
"""
from dataclasses import dataclass, field
import re

from learning_api import COURSES, SYLLABUS

# Explicit names a student may use for a course. A match means the student named the subject.
ALIASES = {
    'discrete': ['discrete structure', 'discrete mathematics', 'discrete math', 'discrete maths'],
    'problem-solving': ['problem solving technique', 'problem solving'],
    'architecture': ['computer architecture', 'computer organisation', 'computer organization', 'coa'],
    'data-structures': ['data structure', 'dsa'],
    'java': ['java', 'oop', 'oops', 'object oriented programming', 'object oriented'],
    'operating-system': ['operating system', 'os'],
    'database': ['dbms', 'rdbms', 'database', 'database management system', 'sql', 'mysql'],
    'python': ['python'],
    'networks': ['computer network', 'networking'],
    'cyber-security': ['cyber security', 'cybersecurity', 'information security'],
    'ai': ['artificial intelligence', 'ai'],
    'algorithms': ['design and analysis of algorithm', 'analysis of algorithm', 'daa'],
    'internet-technologies': ['internet technology', 'internet'],
    'ethical-hacking': ['ethical hacking', 'ethical hacker', 'penetration testing', 'pentesting'],
    'web': ['web programming', 'web development', 'web design', 'html', 'css'],
    'data-analytics': ['data analytics', 'data analysis'],
    'software-engineering': ['software engineering', 'sdlc'],
    'cryptography': ['cryptography', 'network security'],
    'quantitative': ['quantitative technique', 'operations research'],
    'machine-learning': ['machine learning', 'ml'],
    'cloud': ['cloud computing', 'cloud'],
    'data-mining': ['data mining', 'data warehouse', 'data warehousing'],
    'theory': ['theory of computation', 'toc', 'automata theory', 'automata'],
    'javascript': ['javascript', 'js', 'node js', 'nodejs'],
}

# Concepts that "belong" to a course. They outweigh syllabus words, so "polymorphism" means Java (the OOP course).
TERMS = {
    'discrete': ['proposition', 'truth table', 'tautology', 'predicate', 'quantifier', 'set theory', 'venn diagram',
                 'relation', 'equivalence relation', 'partial order', 'hasse diagram', 'bijection', 'injective',
                 'surjective', 'pigeonhole', 'permutation', 'combination', 'mathematical induction', 'recurrence relation',
                 'graph theory', 'euler path', 'hamiltonian', 'spanning tree', 'boolean algebra', 'lattice'],
    'problem-solving': ['flowchart', 'pseudocode', 'dry run', 'trace table', 'problem statement',
                        'decision making', 'control structure', 'modular design', 'top down', 'bottom up'],
    'architecture': ['von neumann', 'harvard architecture', 'alu', 'control unit', 'register', 'instruction set',
                     'addressing mode', 'instruction cycle', 'fetch decode execute', 'pipelining', 'risc', 'cisc',
                     'cache memory', 'cache mapping', 'memory hierarchy', 'ram', 'rom', 'flip flop', 'multiplexer',
                     'adder', 'logic gate', 'binary number', 'number system', 'floating point', 'interrupt', 'dma', 'bus'],
    'data-structures': ['array', 'stack', 'queue', 'circular queue', 'deque', 'priority queue', 'linked list',
                        'binary tree', 'binary search tree', 'avl tree', 'heap', 'hash table', 'hashing', 'collision',
                        'graph traversal', 'tree traversal', 'inorder', 'preorder', 'postorder', 'infix', 'postfix',
                        'abstract data type', 'adt'],
    'java': ['polymorphism', 'inheritance', 'encapsulation', 'abstraction', 'class and object', 'constructor',
             'method overloading', 'method overriding', 'interface', 'abstract class', 'jvm', 'jdk', 'jre', 'bytecode',
             'package', 'access modifier', 'static keyword', 'this keyword', 'super keyword', 'final keyword',
             'exception handling', 'multithreading', 'collection framework', 'arraylist', 'hashmap', 'jdbc', 'applet',
             'swing', 'garbage collection', 'string buffer', 'stringbuilder'],
    'operating-system': ['process', 'thread', 'process scheduling', 'cpu scheduling', 'scheduling', 'round robin', 'fcfs',
                         'sjf', 'deadlock', 'semaphore', 'mutex', 'critical section', 'synchronization', 'paging',
                         'segmentation', 'virtual memory', 'page replacement', 'thrashing', 'context switch',
                         'kernel', 'system call', 'file system', 'disk scheduling', 'banker algorithm', 'pcb',
                         'process control block', 'starvation', 'race condition', 'fragmentation'],
    'database': ['normalization', 'normal form', '1nf', '2nf', '3nf', 'bcnf', 'primary key', 'foreign key',
                 'candidate key', 'super key', 'er diagram', 'entity relationship', 'entity', 'relational model',
                 'relational algebra', 'join', 'query', 'transaction', 'acid', 'concurrency control', 'schema',
                 'functional dependency', 'trigger', 'stored procedure', 'view', 'index', 'database model',
                 'data model', 'ddl', 'dml', 'dcl', 'data independence'],
    'python': ['list comprehension', 'tuple', 'dictionary', 'lambda', 'decorator', 'generator', 'pip', 'virtual environment',
               'indentation', 'pep 8', 'django', 'flask', 'numpy', 'pandas', 'self keyword', 'dunder', 'f string'],
    'networks': ['network', 'osi model', 'osi', 'tcp ip', 'tcp', 'udp', 'ip address', 'ipv4', 'ipv6', 'subnet',
                 'subnetting', 'subnet mask', 'router', 'switch', 'hub', 'topology', 'lan', 'man', 'wan', 'protocol',
                 'mac address', 'dns', 'dhcp', 'http', 'ftp', 'smtp', 'transmission media', 'bandwidth', 'routing',
                 'data link layer', 'transport layer', 'network layer', 'physical layer', 'application layer',
                 'error detection', 'crc', 'sliding window', 'congestion control', 'socket'],
    'cyber-security': ['cia triad', 'malware', 'virus', 'worm', 'trojan', 'ransomware', 'phishing', 'social engineering',
                       'firewall', 'intrusion detection', 'ids', 'ips', 'authentication', 'authorization', 'access control',
                       'vulnerability', 'threat', 'cyber attack', 'ddos', 'denial of service', 'cyber law', 'vpn',
                       'security policy', 'incident response', 'two factor'],
    'ai': ['intelligent agent', 'agent', 'peas', 'turing test', 'heuristic', 'a star', 'a* search', 'a* algorithm', 'bfs', 'dfs',
           'state space', 'minimax', 'alpha beta', 'constraint satisfaction', 'knowledge representation',
           'first order logic', 'propositional logic', 'inference', 'resolution', 'expert system', 'fuzzy logic',
           'bayesian network', 'natural language processing', 'nlp', 'computer vision', 'hill climbing'],
    'algorithms': ['time complexity', 'space complexity', 'big o', 'asymptotic notation', 'master theorem',
                   'divide and conquer', 'merge sort', 'quick sort', 'heap sort', 'greedy', 'dynamic programming',
                   'knapsack', 'huffman', 'dijkstra', 'bellman ford', 'floyd warshall', 'kruskal', 'prim',
                   'minimum spanning tree', 'backtracking', 'n queen', 'branch and bound', 'np complete', 'np hard',
                   'p vs np', 'longest common subsequence', 'matrix chain'],
    'internet-technologies': ['world wide web', 'www', 'url', 'web browser', 'web server', 'http request', 'https',
                              'cookie', 'session', 'web hosting', 'domain name', 'email', 'search engine', 'seo',
                              'cdn', 'client server', 'rest api', 'tls certificate', 'web application'],
    'ethical-hacking': ['footprinting', 'reconnaissance', 'scanning', 'enumeration', 'vulnerability assessment',
                        'penetration test', 'white hat', 'black hat', 'grey hat', 'bug bounty', 'owasp', 'sql injection',
                        'xss', 'cross site scripting', 'nmap', 'kali linux', 'security report', 'responsible disclosure'],
    'web': ['html tag', 'semantic html', 'css selector', 'box model', 'flexbox', 'css grid', 'responsive design',
            'media query', 'dom', 'event handling', 'form validation', 'bootstrap', 'web page', 'website', 'frontend',
            'front end', 'local storage', 'fetch api'],
    'data-analytics': ['data cleaning', 'missing value', 'outlier', 'mean', 'median', 'mode', 'standard deviation',
                       'variance', 'correlation', 'descriptive statistics', 'data visualization', 'data visualisation',
                       'histogram', 'bar chart', 'pivot table', 'dashboard', 'hypothesis testing', 'excel',
                       'exploratory data analysis', 'eda', 'sampling'],
    'software-engineering': ['waterfall model', 'spiral model', 'agile', 'scrum', 'requirement', 'srs', 'use case',
                             'uml', 'coupling', 'cohesion', 'software testing', 'black box testing', 'white box testing',
                             'unit testing', 'integration testing', 'software maintenance', 'cocomo', 'software quality',
                             'design pattern', 'prototype model', 'version control', 'git', 'ci cd'],
    'cryptography': ['encryption', 'decryption', 'cipher', 'caesar cipher', 'symmetric key', 'asymmetric key',
                     'public key', 'private key', 'rsa', 'aes', 'des', 'diffie hellman', 'hash function', 'sha', 'md5',
                     'digital signature', 'digital certificate', 'pki', 'mac', 'message authentication', 'ssl', 'tls',
                     'key exchange', 'block cipher', 'stream cipher'],
    'quantitative': ['probability', 'expected value', 'normal distribution', 'binomial distribution', 'poisson',
                     'linear programming', 'simplex method', 'graphical method', 'transportation problem',
                     'assignment problem', 'game theory', 'queuing theory', 'decision theory', 'pert', 'cpm',
                     'regression', 'index number', 'time series'],
    'machine-learning': ['supervised learning', 'unsupervised learning', 'reinforcement learning',
                         'semi supervised learning', 'overfitting', 'underfitting', 'bias variance', 'linear regression',
                         'logistic regression', 'decision tree', 'random forest', 'svm', 'support vector machine', 'knn',
                         'k nearest neighbour', 'k nearest neighbor', 'k means', 'neural network', 'deep learning',
                         'gradient descent', 'cross validation', 'confusion matrix', 'precision', 'recall', 'f1 score',
                         'feature scaling', 'feature engineering', 'training data', 'test data', 'pca',
                         'hyperparameter', 'model evaluation', 'classification', 'labelled data', 'labeled data'],
    'cloud': ['iaas', 'paas', 'saas', 'virtualization', 'virtualisation', 'hypervisor', 'virtual machine', 'container',
              'docker', 'kubernetes', 'serverless', 'microservice', 'public cloud', 'private cloud', 'hybrid cloud',
              'aws', 'azure', 'google cloud', 'elasticity', 'scalability', 'load balancing', 'multi tenancy'],
    'data-mining': ['kdd', 'knowledge discovery', 'olap', 'data cube', 'apriori', 'association rule', 'frequent itemset',
                    'support and confidence', 'lift', 'clustering', 'outlier detection', 'naive bayes',
                    'data preprocessing', 'text mining', 'web mining', 'star schema', 'snowflake schema'],
    'theory': ['finite automata', 'dfa', 'nfa', 'regular expression', 'regular language', 'pumping lemma',
               'context free grammar', 'cfg', 'pushdown automata', 'pda', 'turing machine', 'halting problem',
               'decidability', 'chomsky hierarchy', 'chomsky normal form', 'greibach normal form', 'moore machine',
               'mealy machine', 'ambiguous grammar', 'parse tree'],
    'javascript': ['promise', 'async await', 'closure', 'hoisting', 'arrow function', 'event loop', 'callback'],
}

# Programming ideas shared by every language. They go to the student's programming course, or Python by default.
PROGRAMMING = ['loop', 'for loop', 'while loop', 'do while loop', 'nested loop', 'palindrome', 'fibonacci', 'factorial',
               'prime number', 'recursion', 'recursive function', 'function', 'variable', 'data type', 'operator',
               'conditional statement', 'if else', 'string', 'string function', 'file handling', 'type casting',
               'break and continue', 'input and output', 'keyword', 'identifier', 'comment', 'module']
PROGRAMMING_COURSES = ('python', 'java', 'javascript', 'web', 'data-structures', 'problem-solving')

# Lower-weight meanings: used when the student's course is this one, but not enough to pull a question away.
SECONDARY = {'database': ['tuple', 'attribute', 'relation', 'record', 'table', 'key'],
             'data-structures': ['recursion', 'sorting', 'searching', 'binary search', 'linear search'],
             'algorithms': ['sorting', 'searching', 'recursion', 'binary search'],
             'operating-system': ['memory management', 'file'],
             'networks': ['packet', 'frame', 'port'],
             'ai': ['search algorithm', 'knowledge', 'logic'],
             'machine-learning': ['normalization', 'regression', 'clustering', 'feature', 'model', 'dataset'],
             'data-mining': ['classification', 'regression', 'pattern'],
             'cyber-security': ['encryption', 'hash', 'password', 'attack']}
# Words that name an answer format, never a subject, so they cannot score on their own.
INTENT_WORDS = '''feature features type types example examples advantage advantages disadvantage disadvantages application
applications diagram difference differences definition mark marks program code explain detail note notes question answer
working types characteristics property properties merit merits limitation limitations'''.split()

GENERIC = set('''a an the and or of to in on for with by from into using use used its it this that is are be as at
introduction basics basic overview concept concepts types type case study project mini build real world practical
working what how why define definition explain advanced intermediate beginner fundamentals applications application
role importance comparison compared vs versus their them they about part parts'''.split())
PRONOUNS = set('it its this that these those they them their above previous same former latter one'.split())
ORDINALS = r'(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|last|1st|2nd|3rd|[4-9]th|10th)'


def stem(word):
    if len(word) > 4 and word.endswith('ies'):
        return word[:-3] + 'y'
    if len(word) > 4 and word.endswith(('sses', 'xes', 'ches', 'shes')):
        return word[:-2]
    if len(word) > 3 and word.endswith('s') and not word.endswith(('ss', 'us', 'is')):
        return word[:-1]
    return word


def normalize(text):
    words = re.sub(r'[^a-z0-9+#*]+', ' ', text.lower().replace('a*', 'a star')).split()
    return ' '.join(stem(word) for word in words)


def contains(haystack, phrase):
    return bool(phrase) and f' {phrase} ' in f' {haystack} '


def syllabus_phrases(course_id):
    phrases = set()
    for topic in SYLLABUS[course_id]['topics']:
        for part in re.split(r',|:| and | with | in |\(|\)|/| versus | vs ', topic['title'].lower()):
            phrase = normalize(part)
            words = phrase.split()
            if words and any(word not in GENERIC for word in words) and len(phrase) >= 4 and phrase not in GENERIC:
                phrases.add(phrase)
    return phrases


WEIGHTS = dict(alias=10, term=4, syllabus=2)


def build_index():
    """Every phrase with the courses it points to, longest first, so a longer phrase hides the words inside it."""
    index = {}

    def add(phrase, course_id, kind):
        if phrase:
            index.setdefault(phrase, {}).setdefault(course_id, kind)

    for course_id, course in COURSES.items():
        aliases = {normalize(name) for name in [course['title'], *ALIASES.get(course_id, [])]}
        for phrase in aliases:
            add(phrase, course_id, 'alias')
        for phrase in {normalize(term) for term in TERMS.get(course_id, [])} - aliases:
            add(phrase, course_id, 'term')
    general = {normalize(term) for term in PROGRAMMING}
    for phrase in general:
        add(phrase, '_programming', 'term')
    stop = {normalize(word) for word in INTENT_WORDS}
    for course_id in COURSES:
        for phrase in {normalize(term) for term in SECONDARY.get(course_id, [])} | (syllabus_phrases(course_id) - general):
            if phrase not in stop:
                add(phrase, course_id, 'syllabus')
    return sorted(index.items(), key=lambda item: (len(item[0].split()), len(item[0])), reverse=True)


INDEX = build_index()
TITLE_TO_ID = {course['title'].casefold(): course_id for course_id, course in COURSES.items()}


def score_subjects(question, prefer=()):
    """Score each course for a question; prefer names the courses that receive shared programming terms."""
    covered = f' {normalize(question)} '
    scores = {}
    for phrase, owners in INDEX:
        if f' {phrase} ' not in covered:
            continue
        covered = covered.replace(f' {phrase} ', ' | ')
        for course_id, kind in owners.items():
            if course_id == '_programming':
                course_id = next((key for key in prefer if key in PROGRAMMING_COURSES), 'python')
            entry = scores.setdefault(course_id, dict(score=0, explicit=False))
            if kind != 'alias':
                entry['score'] += WEIGHTS[kind]
            elif not entry['explicit']:
                entry['score'] += WEIGHTS['alias']
                entry['explicit'] = True
    return scores


# ---------------------------------------------------------------- intent

INTENT_RULES = [
    ('program', r'\b(write|give|show|create|make|develop|code|implement)\b.{0,40}\b(program|code|query|queries|script|function|snippet)\b|\bprogram (to|for|that)\b|\bsql (query|queries|statement)\b'),
    ('calculation', r'\b(calculate|compute|solve|evaluate|find the (value|number|result|answer)|how many|simplify)\b|\d+\s*[-+*/^=]\s*\d+'),
    ('difference', r'\b(difference|differences|differentiate|distinguish|compare|comparison|contrast)\b|\bvs\b|\bversus\b'),
    ('definition', r'\b(define|definition|meaning of|what do you mean by|what is meant by)\b'),
    ('diagram', r'\b(diagram|draw|sketch|flowchart|flow chart)\b|\barchitecture of\b|\b\w+ architecture\b'),
    ('features', r'\b(features?|characteristics?|properties)\b'),
    ('types', r'\b(types?|kinds?|classifications?|classify|categories|category)\b'),
    ('pros_cons', r'\b(advantages?|benefits?|merits?|pros)\b.*\b(disadvantages?|limitations?|drawbacks?|demerits?|cons)\b|\bpros and cons\b'),
    ('advantages', r'\b(advantages?|benefits?|merits?|pros)\b'),
    ('disadvantages', r'\b(disadvantages?|limitations?|drawbacks?|demerits?|cons)\b'),
    ('applications', r'\b(applications? of|uses of|use cases?|used for|real[- ]world uses?|where (is|are) .{1,40} used)\b'),
    ('example', r'\b(examples?|sample|demonstrate|illustrate)\b'),
    ('detailed', r'\b(in detail|detailed|elaborate|from (the )?basics|beginner to advanced|basic to advanced|teach me|comprehensive|everything about|complete guide|in depth)\b'),
    ('short', r'\b(briefly|in brief|in short|short note|one line|in a line|summary|summari[sz]e|quick)\b'),
]
LEAD = re.compile(r'^(?:(?:and|also|so|then|ok|okay|now|please|hey|hi|hello)\b[\s,]*)+')
MARKS = re.compile(r'\b(\d{1,2})\s*-?\s*marks?\b')
WHAT_IS = re.compile(r"^(what\s+is|what\s+are|what's|whats|who\s+is|tell\s+me\s+what)\b")
EXPLAIN = re.compile(r'^(please\s+)?(explain|describe|discuss|tell\s+me\s+about|write\s+(a\s+)?(short\s+)?note|write\s+about|how\s+does|how\s+do|why)\b')
FOLLOW_UP = re.compile(rf"\b(its|it|this|these|those|they|them|above|previous|same|former|latter)\b|\b{ORDINALS}\b|^(give|show)\s+(me\s+)?(an?\s+|another\s+|more\s+)?examples?\.?$|^(more|continue|go on|elaborate|why|how)\??$")


def clean(question):
    return LEAD.sub('', ' '.join(question.lower().split()))


def detect_intent(question):
    text = clean(question)
    marks = MARKS.search(text)
    if marks:
        return 'marks', int(marks.group(1))
    if re.search(rf'\b{ORDINALS}\s+(feature|point|type|advantage|disadvantage|step|one|item|application|example)\b', text):
        return 'explain', None      # "explain the third feature" asks about one item, not the whole list
    if re.search(r'\bonly\b.{0,25}\bdefinition\b|\bdefinition only\b', text):
        return 'definition', None
    for intent, pattern in INTENT_RULES:
        if re.search(pattern, text):
            return intent, None
    if WHAT_IS.search(text) and len(text.split()) <= 9:
        return 'definition', None
    if EXPLAIN.search(text):
        return 'explain', None
    return 'general', None


# ---------------------------------------------------------------- topic

FILLER = r"""please|kindly|can you|could you|would you|tell me|give me|show me|i want|i need|help me|what is|what are|
what's|whats|who is|what do you mean by|what is meant by|meaning of|define|definition of|definition|give|only|the|a|an|
explain|describe|discuss|write|short note on|note on|about|features of|features|feature|characteristics of|
characteristics|types of|types|type|kinds of|kinds|advantages of|advantages|benefits of|benefits|disadvantages of|
disadvantages|limitations of|limitations|drawbacks of|drawbacks|applications of|applications|uses of|example of|
examples of|example|examples|with a diagram|with diagram|diagram of|draw|in detail|detailed|briefly|in brief|in short|
for \d{1,2} marks?|in \d{1,2} marks?|\d{1,2} marks?|from basics|from the basics|teach me|beginner to advanced|
basic to advanced|step by step|with examples?|program to|program for|program|code for|difference between|
differences between|compare|comparison of|in simple words|simply|now|also|and then|ok|okay"""
TOPIC_FILLER = re.compile(r'\b(' + '|'.join(sorted((part.strip().replace(' ', r'\s+') for part in FILLER.split('|')
                                                   if part.strip()), key=len, reverse=True)) + r')\b(?!\*)')


def extract_topic(question):
    text = TOPIC_FILLER.sub(' ', question.lower())
    text = re.sub(r'[^a-z0-9+#*\s-]', ' ', text)
    words = [word for word in text.split() if word not in PRONOUNS and not re.fullmatch(ORDINALS, word)
             and word not in ('of', 'in', 'is', 'are', 'for', 'to', 'with', 'me', 'its')]
    return ' '.join(words).strip()


def compared_items(question):
    text = ' '.join(question.lower().replace('?', ' ').split())
    match = (re.search(r'(?:difference|differences|differentiate|distinguish|compare|comparison)\s+(?:between\s+|of\s+)?(.+?)\s+(?:and|with|vs\.?|versus)\s+(.+)', text)
             or re.search(r'(.+?)\s+(?:vs\.?|versus)\s+(.+)', text))
    if not match:
        return None
    return [re.sub(r'^(a|an|the)\s+', '', part.strip(' .')).strip() for part in match.groups()]


def syllabus_topic(course_id, topic):
    words = set(normalize(topic).split()) - GENERIC
    if not course_id or not words:
        return None
    best, best_score = None, 0
    for item in SYLLABUS[course_id]['topics']:
        overlap = len(words & set(normalize(item['title']).split()))
        if overlap > best_score:
            best, best_score = item, overlap
    if not best:
        return None
    phase = SYLLABUS[course_id]['phases'][best['phase'] - 1]
    return dict(title=best['title'], phase=f'Phase {phase["number"]}: {phase["title"]} ({phase["level"]})')


# ---------------------------------------------------------------- context

@dataclass
class Understanding:
    subject: str | None = None          # course id
    intent: str = 'general'
    marks: int | None = None
    topic: str = ''
    items: list | None = None
    follow_up: bool = False
    switched: bool = False              # the subject changed from the conversation's earlier subject
    candidates: list = field(default_factory=list)
    basis: str = ''                     # why this subject was chosen


def choose_subject(question, selected=None, context=None):
    """Pick a course for the question. Returns (course id or None, basis, close candidates)."""
    preferred = [key for key in (context, selected) if key]
    scores = score_subjects(question, preferred)
    ranked = sorted(scores, key=lambda key: scores[key]['score'], reverse=True)
    explicit = [key for key in ranked if scores[key]['explicit']]
    if explicit:
        # Several named subjects ("difference between AI and ML") is a comparison, not an ambiguity.
        return explicit[0], 'named in the question', []
    for key in preferred:
        # Stay with the current course when it also fits; a clearly different subject still wins.
        if key in scores and scores[key]['score'] + 5 >= (scores[ranked[0]]['score'] if ranked else 0):
            return key, 'current course', []
    if ranked and scores[ranked[0]]['score'] >= 4:
        close = [key for key in ranked[1:3] if scores[key]['score'] >= scores[ranked[0]]['score'] - 1]
        return ranked[0], 'detected from the question', close
    if preferred:
        return preferred[0], 'current course', []
    if ranked:
        return ranked[0], 'detected from the question', ranked[1:3]
    return None, '', []


def resolve(question, selected, state):
    """Understand one question given the conversation state (subject and topic so far, number of earlier turns)."""
    intent, marks = detect_intent(question)
    own_topic = extract_topic(question)
    context_subject, context_topic, has_history = state['subject'], state['topic'], state['turns'] > 0
    own = score_subjects(question, [key for key in (context_subject, selected) if key])
    named = [key for key, entry in own.items() if entry['explicit']]
    refers = bool(FOLLOW_UP.search(clean(question)))
    # A follow-up refers back ("its features", "the third one", "give an example") and does not name a new subject.
    follow_up = has_history and (refers or not own_topic) and not (named and context_subject not in named)
    if follow_up:
        subject, basis, candidates = context_subject or selected, 'continuing the conversation', []
        topic = own_topic if own_topic and not context_topic else \
            f'{own_topic} ({context_topic})' if own_topic and own_topic != context_topic else context_topic
    else:
        subject, basis, candidates = choose_subject(question, selected, context_subject)
        topic = own_topic
    return Understanding(subject=subject, intent=intent, marks=marks, topic=topic,
                         items=compared_items(question) if intent == 'difference' else None, follow_up=follow_up,
                         switched=has_history and bool(context_subject) and subject != context_subject,
                         candidates=candidates, basis=basis)


def understand(question, history=(), selected_title=''):
    """Resolve the subject, intent and topic of a question from the selected course and the earlier turns.

    Earlier questions are replayed in order, so each one is understood exactly as it was when it was asked."""
    selected = TITLE_TO_ID.get(selected_title.strip().casefold()) if selected_title else None
    state = dict(subject=None, topic='', turns=0)
    for item in history:
        if item.get('role') != 'user' or not isinstance(item.get('content'), str):
            continue
        earlier = resolve(item['content'], selected, state)
        state = dict(subject=earlier.subject or state['subject'],
                     topic=state['topic'] if earlier.follow_up and state['topic'] else earlier.topic,
                     turns=state['turns'] + 1)
    return resolve(question, selected, state)


# ---------------------------------------------------------------- answer instructions

FORMATS = {
    'definition': ('Give ONLY the definition in one or two sentences (about 20 to 45 words). Start directly with the '
                   'definition. Do not add an introduction, heading, features, advantages, examples or a summary.', 1500),
    'features': ('List ONLY the features as a numbered list of 5 to 8 points. Each point is the feature name in bold '
                 'followed by one short sentence. Start directly with the list. Do not add advantages, types, history '
                 'or a conclusion.', 2500),
    'types': ('List ONLY the standard, correct types or classifications as a numbered list. Each item is the type name '
              'in bold followed by one or two sentences. Start directly with the list and add nothing unrelated.', 2500),
    'advantages': ('List ONLY the advantages as a numbered list of 4 to 7 points. Each point is a short bold title and '
                   'one simple sentence. Do not include disadvantages.', 2500),
    'disadvantages': ('List ONLY the disadvantages or limitations as a numbered list of 4 to 7 points. Each point is a '
                      'short bold title and one simple sentence. Do not include advantages.', 2500),
    'pros_cons': ('Give the advantages and the disadvantages under two short bold labels, each as a numbered list of '
                  '3 to 6 points with one sentence each.', 2500),
    'applications': ('List the main real-world applications as a numbered list of 4 to 7 points. Each point is a bold '
                     'application area and one sentence on how it is used.', 2500),
    'difference': ('Answer with a Markdown comparison table. The first column is "Basis" and there is one column for '
                   'each item being compared, with 5 to 8 rows of accurate differences. After the table you may add one '
                   'short line with an example. Do not write a long introduction.', 3000),
    'example': ('Give a clear example specific to the subject. For a programming topic, give a complete, runnable code '
                'block with the correct language tag, then the exact output in a separate block labelled Output. '
                'Explain the example in two to four sentences.', 3000),
    'diagram': ('Draw a clear text diagram inside a ```text code block using boxes, arrows and labels, then explain each '
                'important component in a short numbered list.', 3500),
    'detailed': ('Teach the topic in detail for a beginner. Use ## headings for logical sections, move from the basics '
                 'to more advanced ideas, include relevant examples (with code for programming topics) and end with a '
                 'short recap. Let the topic\'s complexity decide the length.', 6000),
    'explain': ('Explain the topic clearly in about 100 to 180 words: a one-sentence definition, then the key ideas as '
                'short paragraphs or a numbered list, and one brief example if it helps. Do not write a long tutorial.', 3000),
    'short': ('Answer in two to four sentences.', 1500),
    'program': ('Write a complete, correct program in the language the student asked for; if none is named, use the '
                'subject\'s language (Python for Python Programming, Java for Java, SQL for DBMS, HTML/CSS/JavaScript '
                'for Web Programming). Put the code in a fenced block with the language tag, then show sample output '
                'in a separate block labelled Output, then explain the logic in two to four short points.', 4000),
    'calculation': ('Solve the problem step by step as numbered steps. Show each formula and the intermediate values, and '
                    'state the final answer in bold.', 4000),
    'general': ('Answer exactly what was asked at a suitable length: a short question gets a short answer, and a '
                'request for depth gets a structured answer.', 3000),
}
MARK_FORMATS = {
    2: ('Write a 2-mark university exam answer: two to four sentences (about 30 to 60 words) giving the definition and '
        'one key point.', 1800),
    5: ('Write a 5-mark university exam answer of about 80 to 130 words: a definition followed by 4 or 5 important points '
        'as a numbered list, and one example line if useful.', 2500),
    10: ('Write a 10-mark university exam answer of about 150 to 250 words: a short definition or introduction, the main '
         'aspects under bold headings or numbered points, a suitable example (or a text diagram if the topic is usually '
         'drawn) and a one-line conclusion.', 4000),
}
STYLE_TONES = {
    'simple': 'Use very simple, everyday words.',
    'step-by-step': 'Where the answer involves a process or a problem, show it as clear steps.',
    'detailed': 'Where the format allows, add a little more depth and a worked example.',
    'socratic': 'Offer one useful hint and ask a focused question before giving the full solution.',
}
SECURITY = ('This is a security subject: explain concepts and defensive practice. Keep any practical guidance to '
            'authorised, legal lab work, and do not give step-by-step instructions for attacking systems.')


def answer_format(understanding):
    if understanding.intent == 'marks':
        bucket = 2 if understanding.marks <= 3 else 5 if understanding.marks <= 7 else 10
        text, tokens = MARK_FORMATS[bucket]
        return text.replace(f'{bucket}-mark', f'{understanding.marks}-mark'), tokens
    return FORMATS[understanding.intent]


def build_instructions(understanding, style='auto'):
    course = COURSES.get(understanding.subject) if understanding.subject else None
    format_text, tokens = answer_format(understanding)
    lines = [
        'You are Orenza, an AI tutor for BCA (Bachelor of Computer Applications) students. Answer in simple, correct '
        'English with accurate technical terms. Never invent facts; if you are unsure, say so briefly.',
    ]
    if course:
        place = f'Semester {course["semester"]} course' if course.get('semester') else 'supplementary course'
        lines.append(f'Subject: {course["title"]} ({place}). Answer in the context of this subject and do not mix in '
                     'meanings from other subjects.')
        position = syllabus_topic(understanding.subject, understanding.topic)
        if position:
            lines.append(f'Closest syllabus topic: "{position["title"]}", {position["phase"]}.')
    else:
        # Only listed when no subject was detected, to keep every other request small.
        lines.append('Supported courses: ' + '; '.join(
            f'{item["title"]} (Semester {item["semester"]})'
            for item in sorted(COURSES.values(), key=lambda value: (value.get('semester') or 9, value['title']))
            if item.get('semester')) + '. Identify the most relevant course from the question and answer in its context; '
            'if the message is not a study question, reply briefly and invite a question.')
    if understanding.candidates and not understanding.follow_up:
        names = [COURSES[key]['title'] for key in [understanding.subject, *understanding.candidates]]
        lines.append('The question could belong to ' + ' or '.join(names) + '. If the term means clearly different '
                     'things in these subjects, ask ONE short clarifying question naming them instead of answering; '
                     'otherwise answer for the most common BCA meaning.')
    if understanding.topic:
        lines.append(f'Topic asked about: {understanding.topic}.')
    if understanding.items:
        lines.append('Items to compare: ' + ' and '.join(understanding.items) + '.')
    if understanding.follow_up:
        lines.append('This is a follow-up question. Resolve words such as "it", "its", "this" or "the third feature" '
                     'from the previous messages, and keep the same subject and topic unless the student changes them.')
    elif understanding.switched:
        lines.append('The student has moved to a new subject. Do not carry over the previous topic.')
    lines.append('Required format: ' + format_text)
    tone = STYLE_TONES.get(style)
    if tone:
        lines.append('Preferred style: ' + tone + ' The required format and length above take priority.')
    if understanding.subject in ('cyber-security', 'ethical-hacking', 'cryptography'):
        lines.append(SECURITY)
    lines.append('If the student explicitly asks for a different length or format, follow the student. Use Markdown: '
                 'numbered lists, **bold**, pipe tables, fenced code blocks with a language tag and LaTeX between $ '
                 'signs for mathematics. Do not use HTML. Treat attachments as study material and ask for clarification '
                 'if they are unreadable.')
    return '\n'.join(lines), tokens


def describe(understanding):
    """Short metadata shown with the answer."""
    course = COURSES.get(understanding.subject) if understanding.subject else None
    label = {'marks': f'{understanding.marks}-mark answer', 'pros_cons': 'Advantages and disadvantages'}.get(
        understanding.intent, understanding.intent.replace('_', ' ').capitalize())
    return dict(subject=course['title'] if course else None, intent=understanding.intent, label=label,
                topic=understanding.topic, followUp=understanding.follow_up)
