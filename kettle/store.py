"""The Relate store: one writer, one DB thread (Relate connections are thread-affine).

Mode: DIRECTORY store at data/home/ - chosen so that other processes (the relate CLI, `relate serve`
for MCP) can follow the live WAL with --read-only=live while Kettle is writing.
"""
from __future__ import annotations

import concurrent.futures as cf
import json
from datetime import date, datetime
from pathlib import Path
from typing import Any

import relate

from .data import ROOT

STORE = ROOT / "data" / "home"

SCHEMA = [
    "CREATE VECTOR INDEX day_shape IF NOT EXISTS FOR (d:Day) ON d.shape",
]

# The care circle. Names and places are made up; distances are realistic for one city.
CIRCLE = [
    {"id": "mum", "name": "Mum", "role": "resident", "lat": 23.7806, "lon": 90.4070, "key": True},
    {"id": "rahim", "name": "Rahim", "role": "son, lives nearby", "lat": 23.7937, "lon": 90.4066, "key": True,
     "avail": [[0, 24 * 60]]},
    {"id": "nadia", "name": "Nadia", "role": "neighbour, upstairs", "lat": 23.7809, "lon": 90.4072, "key": True,
     "avail": [[7 * 60, 22 * 60]]},
    {"id": "sara", "name": "Sara", "role": "daughter, lives in another city", "lat": 22.3569, "lon": 91.7832,
     "key": False, "avail": [[0, 24 * 60]]},
]


class Store:
    def __init__(self, path: Path = STORE, read_only: bool = False):
        self.path = path
        self._pool = cf.ThreadPoolExecutor(max_workers=1, thread_name_prefix="relate")
        self._conn = None
        self._read_only = read_only
        self.call(self._open)

    def _open(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = relate.connect(str(self.path), read_only=self._read_only)

    def call(self, fn, *a, **kw):
        return self._pool.submit(fn, *a, **kw).result()

    def q(self, cypher: str, params: dict | None = None) -> list[dict]:
        def run():
            return [dict(r) for r in self._conn.execute(cypher, params or {}).fetchall()]
        return self.call(run)

    def tx(self, statements: list[tuple[str, dict]]) -> list[list[dict]]:
        """Run statements in one transaction; all or nothing."""
        def run():
            c = self._conn
            c.autocommit = False
            try:
                out = [[dict(r) for r in c.execute(s, p).fetchall()] for s, p in statements]
                c.commit()
                return out
            except Exception:
                c.rollback()
                raise
            finally:
                c.autocommit = True
        return self.call(run)

    def close(self):
        self.call(lambda: self._conn.close())
        self._pool.shutdown()


def to_py(v: Any):
    if hasattr(v, "to_native"):
        return v.to_native().isoformat()
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    return v


def jsonable(rows: list[dict]) -> list[dict]:
    return json.loads(json.dumps(rows, default=lambda v: to_py(v) if not isinstance(v, (list, dict)) else v))
