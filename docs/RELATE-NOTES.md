# Notes from building on Relate 1.6.0

Checked in `spike/test_relate_spike.py` (pytest) and `spike/live_follow.py`:

| Capability | Result |
|---|---|
| Directory store survives close/reopen | ok |
| Conditional write in a transaction as an exactly-once claim | ok (100 concurrent taps → 1 claim, `tests/test_kettle.py`) |
| `CREATE VECTOR INDEX` + `MATCH … SEARCH … SCORE AS` | ok (`SEARCH` must follow a `MATCH`, and `SCORE AS` names the score) |
| `point.distance` for the nearest person with a key | ok |
| Zoned datetimes and duration arithmetic | ok |
| Python `read_only=True` while a writer has the store open | ok (snapshot, refuses writes) |
| CLI `--read-only=live` following a Python writer | ok, sees each commit within one query |
| `relate serve --read-only=live --http --mcp` on the live store | ok: HTTP Query API v2 and MCP see cases as they commit |

**One issue we hit, and how we worked around it.**
After `MATCH (e:Event) DETACH DELETE e` followed by new `CREATE (:Event)-[:IN]->(:Room)`
statements, the writer kept working, but a `--read-only=live` follower failed to open the store with
`semantic error: cannot create relationship on missing node`. That suggests WAL replay of a
relationship whose endpoint id was deleted and reused in the same un-checkpointed WAL span. We did not
build a minimal reproduction in the time we had.

Kettle now never deletes. Every play is a `(:Run)`, and events, cases and steps hang off it. The
store is an append-only log, which suits this use case anyway: what happened to Mum should never be
rewritten.
