"""Intake for podcast chapter sheets.

A chapter sheet lists the chapters of one episode: the chapter identifier,
the show and episode it belongs to, the start and end of the span in
milliseconds, and the topic label.  The feed tool that produces these sheets
already filters most junk, so this stage copies rows across and leaves the
numbers alone.

Cost: one ``ingest_ops`` unit per schema field plus one per character of every
string a row carries.
"""

from __future__ import annotations

SCHEMA = ('chapter', 'show', 'episode', 'start_ms', 'end_ms', 'topic')

SHOWS = tuple('sh%02d' % n for n in range(1, 9))
EPISODES = tuple('ep%02d' % n for n in range(1, 13))
TOPICS = ('intro', 'story', 'qa', 'sponsor', 'outro')
SPANS = (('brief', 180000), ('half', 600000), ('long', 1200000), ('epic', 10 ** 9))
FAMILIES = ('show', 'episode', 'topic', 'span')
MAX_K = 5
ID_FIELD = SCHEMA[0]

START_MIN = 0
END_MAX = 3600000


class Rejected(ValueError):
    """A raw row or request that cannot be read."""


def bump(meter, key, n=1):
    """Add ``n`` to ``meter[key]`` when a meter is supplied."""
    if meter is not None:
        meter[key] = meter.get(key, 0) + n


def span_of(start, end):
    """Span label of one chapter."""
    length = int(end) - int(start)
    for label, edge in SPANS:
        if length < edge:
            return label
    return SPANS[-1][0]


def normalize_record(raw, meter=None):
    """Copy one raw row into the working shape."""
    if not isinstance(raw, dict):
        bump(meter, 'ingest_ops', len(SCHEMA))
        raise Rejected('not-a-mapping')
    out = {}
    for name in SCHEMA:
        bump(meter, 'ingest_ops')
        if name not in raw:
            raise Rejected('missing:' + name)
        out[name] = raw[name]
        if isinstance(out[name], str):
            bump(meter, 'ingest_ops', len(out[name]))
    return out


def normalize_request(raw, meter=None):
    """Copy one raw request into the working shape."""
    if not isinstance(raw, dict):
        raise Rejected('not-a-mapping')
    for name in ('qid', 'family', 'value', 'k'):
        if name not in raw:
            raise Rejected('missing:' + name)
    return {
        'qid': raw['qid'],
        'family': raw['family'],
        'value': raw['value'],
        'k': raw['k'],
        'at': raw.get('at', 0),
    }


def ingest_batch(rows, meter=None):
    """Split a batch into the rows that parse and the ones that do not."""
    accepted = []
    rejected = []
    for position, raw in enumerate(rows):
        try:
            accepted.append(normalize_record(raw, meter))
        except Rejected as error:
            rejected.append({'index': position, 'reason': str(error)})
    return {'accepted': accepted, 'rejected': rejected}


def request_batch(requests, meter=None):
    """Split a request batch the same way."""
    accepted = []
    rejected = []
    for position, raw in enumerate(requests):
        try:
            accepted.append(normalize_request(raw, meter))
        except Rejected as error:
            rejected.append({'index': position, 'reason': str(error)})
    return {'accepted': accepted, 'rejected': rejected}