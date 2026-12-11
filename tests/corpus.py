"""Deterministic chapter sheets and the independent answers for one sheet."""

from __future__ import annotations

import random

SCHEMA = ('chapter', 'show', 'episode', 'start_ms', 'end_ms', 'topic')
SHOWS = tuple('sh%02d' % n for n in range(1, 9))
EPISODES = tuple('ep%02d' % n for n in range(1, 13))
TOPICS = ('intro', 'story', 'qa', 'sponsor', 'outro')
FAMILIES = ('show', 'episode', 'topic', 'span')
MAX_K = 5


def span_of(start, end):
    length = int(end) - int(start)
    if length < 180000:
        return 'brief'
    if length < 600000:
        return 'half'
    if length < 1200000:
        return 'long'
    return 'epic'


def key_of(family, record):
    if family == 'span':
        return span_of(record['start_ms'], record['end_ms'])
    return record[family]


def canonical(row):
    return {
        'chapter': str(row['chapter']).strip(),
        'show': str(row['show']).strip().lower(),
        'episode': str(row['episode']).strip().lower(),
        'start_ms': int(row['start_ms']),
        'end_ms': int(row['end_ms']),
        'topic': str(row['topic']).strip().lower(),
    }


def make_corpus(seed, rows, queries, focus=None, prefix='ch'):
    rng = random.Random(seed)
    made = []
    for index in range(rows):
        start = rng.randrange(0, 2000000, 1000)
        length = rng.randrange(60000, 1500000, 1000)
        made.append({
            'chapter': '%s%05d' % (prefix, index),
            'show': rng.choice(SHOWS),
            'episode': focus if (focus and index % 3) else rng.choice(EPISODES),
            'start_ms': start,
            'end_ms': start + length,
            'topic': rng.choice(TOPICS),
        })
    requests = []
    for index in range(queries):
        family = FAMILIES[index % len(FAMILIES)]
        if made and rng.random() < 0.85:
            value = key_of(family, rng.choice(made))
        else:
            value = {'show': rng.choice(SHOWS), 'episode': rng.choice(EPISODES),
                     'topic': rng.choice(TOPICS),
                     'span': rng.choice(('brief', 'half', 'long', 'epic'))}[family]
        requests.append({
            'qid': 'q%05d' % index,
            'family': family,
            'value': value,
            'k': rng.randint(1, MAX_K),
            'at': rng.randrange(0, 3000000, 60000) if rng.random() < 0.6 else 0,
        })
    return made, requests


def expected(rows, requests):
    seen = set()
    records = []
    for row in rows:
        record = canonical(row)
        if record['chapter'] in seen:
            continue
        seen.add(record['chapter'])
        records.append(record)
    truth = {}
    for request in requests:
        family = request['family']
        value = request['value']
        at = int(request.get('at', 0))
        picked = [record for record in records
                  if key_of(family, record) == value and record['start_ms'] >= at]
        picked.sort(key=lambda record: (record['start_ms'], record['chapter']))
        truth[request['qid']] = {
            'n': len(picked),
            'top': [record['chapter'] for record in picked[:int(request['k'])]],
            'aux': sum(record['end_ms'] - record['start_ms'] for record in picked),
        }
    return truth


def quality(answers, truth):
    if not answers:
        return 0, 0.0
    correct = 0
    for answer in answers:
        want = truth.get(answer['qid'])
        if want is None:
            continue
        if (answer['n'], list(answer['top']), answer['aux']) == (want['n'], want['top'], want['aux']):
            correct += 1
    return correct, correct / float(len(answers))


def malformed_rows(count=60):
    base = {
        'chapter': 'bad0001', 'show': 'sh01', 'episode': 'ep01',
        'start_ms': 1000, 'end_ms': 200000, 'topic': 'intro',
    }
    kinds = (
        ('not-a-mapping', 'oops'),
        ('missing-topic', {key: value for key, value in base.items() if key != 'topic'}),
        ('bad-show', dict(base, show='sh99')),
        ('bad-episode', dict(base, episode='ep99')),
        ('negative-start', dict(base, start_ms=-1000)),
        ('end-before-start', dict(base, start_ms=200000, end_ms=100000)),
        ('end-too-far', dict(base, end_ms=4000000)),
        ('bad-topic', dict(base, topic='advert')),
        ('empty-id', dict(base, chapter='')),
        ('string-start', dict(base, start_ms='1000')),
        ('float-end', dict(base, end_ms=200000.5)),
        ('missing-all', {}),
    )
    rows = []
    for index in range(count):
        label, row = kinds[index % len(kinds)]
        if isinstance(row, dict):
            row = dict(row)
            if label != 'empty-id':
                row['chapter'] = 'bad%05d' % index
        rows.append(row)
    return rows


def malformed_requests(count=30):
    kinds = (
        ('no-qid', {'family': 'show', 'value': 'sh01', 'k': 2}),
        ('no-family', {'qid': 'z1', 'value': 'sh01', 'k': 2}),
        ('no-value', {'qid': 'z2', 'family': 'show', 'k': 2}),
        ('no-k', {'qid': 'z3', 'family': 'show', 'value': 'sh01'}),
        ('bad-family', {'qid': 'z4', 'family': 'season', 'value': 'sh01', 'k': 2}),
        ('k-zero', {'qid': 'z5', 'family': 'show', 'value': 'sh01', 'k': 0}),
        ('k-high', {'qid': 'z6', 'family': 'show', 'value': 'sh01', 'k': 6}),
        ('k-text', {'qid': 'z7', 'family': 'show', 'value': 'sh01', 'k': 'two'}),
        ('value-int', {'qid': 'z8', 'family': 'episode', 'value': 4, 'k': 2}),
        ('bad-value', {'qid': 'z9', 'family': 'topic', 'value': 'zz', 'k': 2}),
        ('negative-at', {'qid': 'z10', 'family': 'show', 'value': 'sh01', 'k': 2, 'at': -1}),
        ('not-a-mapping', 'oops'),
    )
    requests = []
    for index in range(count):
        label, request = kinds[index % len(kinds)]
        if isinstance(request, dict):
            request = dict(request)
        requests.append(request)
    return requests


def second_batch(seed, rows, prefix='nx'):
    made, _ = make_corpus(seed, rows, 0, prefix=prefix)
    return made