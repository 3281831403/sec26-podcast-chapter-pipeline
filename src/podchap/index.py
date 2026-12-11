"""Chapter index for the podcast console.

Chapters are filed under the show and the episode they belong to.  A cell keeps
how many chapters landed there and the identifiers of the most recent ones, so
the console can list a show or an episode without opening the sheet.

The byte encoding is written with an indent while the sheet schema is still
under review.
"""

from __future__ import annotations

import json

from .ingest import ID_FIELD, bump

TOP = 5
HEADER = b'PCS1'
KINDS = ('show', 'episode')


def _offer(top, chapter):
    if chapter not in top:
        top.append(chapter)
    del top[:-TOP]


class Index:
    """Chapter counters per show and episode."""

    def __init__(self):
        self._cells = {}
        self.rows = []
        self.version = 0

    def add(self, record, meter=None):
        self.rows.append(record)
        self.version += 1
        for kind in KINDS:
            bump(meter, 'index_ops')
            value = record[kind]
            cell = self._cells.get((kind, value))
            if cell is None:
                cell = {'n': 0, 'top': []}
                self._cells[(kind, value)] = cell
            cell['n'] += 1
            _offer(cell['top'], record[ID_FIELD])
        return True

    def examine(self, kind, value):
        cell = self._cells.get((kind, value))
        if cell is None:
            return {'n': 0, 'aux': 0, 'top': []}
        return {'n': cell['n'], 'aux': 0, 'top': list(cell['top'])}

    def lookup(self, kind, value, meter=None):
        for _record in self.rows:
            bump(meter, 'query_ops')
        bump(meter, 'index_reads')
        return self.examine(kind, value)

    def entries(self):
        return len(self._cells)

    def keys(self):
        return list(self._cells)

    def dump(self):
        cells = [[kind, value, cell['n'], cell['top']]
                 for (kind, value), cell in self._cells.items()]
        payload = {'rows': self.rows, 'cells': cells, 'version': self.version}
        return HEADER + json.dumps(payload, indent=1, ensure_ascii=False).encode('utf-8')

    @classmethod
    def load(cls, data):
        if not data.startswith(HEADER):
            raise ValueError('unknown index payload')
        payload = json.loads(data[len(HEADER):].decode('utf-8'))
        instance = cls()
        instance.rows = list(payload.get('rows', []))
        instance.version = int(payload.get('version', 0))
        for kind, value, n, top in payload.get('cells', []):
            instance._cells[(kind, value)] = {'n': int(n), 'top': list(top)}
        return instance