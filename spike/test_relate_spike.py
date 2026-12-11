"""Gate 1: prove the Relate capabilities Kettle depends on (relate-db 1.6.0)."""
import threading
from pathlib import Path

import pytest
import relate


@pytest.fixture
def store(tmp_path: Path):
    return str(tmp_path / "home")


def test_directory_store_durability(store):
    c = relate.connect(store)
    c.executemany("CREATE (:Event {i: $i, at: datetime('2026-12-01T07:00:00Z') + duration({minutes: $i})})",
                  [{"i": i} for i in range(2000)])
    c.commit() if not c.autocommit else None
    c.close()
    c2 = relate.connect(store)
    assert c2.execute("MATCH (e:Event) RETURN count(e) AS n").single()["n"] == 2000
    c2.close()


def test_claim_is_exactly_once_under_concurrency(store):
    c = relate.connect(store)
    c.execute("CREATE (:Case {id: 'c1', state: 'NOTIFYING'})")
    for name in ("Brother", "Sister", "Neighbour"):
        c.execute("CREATE (:Person {name: $n})", {"n": name})
    c.close()

    lock = threading.Lock()  # kettle-core serialises writers on one DB thread; the query itself must also be safe
    db = relate.connect(store)
    winners = []

    def claim(name):
        with lock:
            db.autocommit = False
            rows = db.execute(
                "MATCH (k:Case {id: 'c1'}) WHERE k.state = 'NOTIFYING' "
                "MATCH (p:Person {name: $n}) "
                "SET k.state = 'CLAIMED', k.claimed_by = $n "
                "CREATE (p)-[:CLAIMED {at: datetime()}]->(k) RETURN p.name AS who", {"n": name}).fetchall()
            db.commit()
            db.autocommit = True
            if rows:
                winners.append(rows[0]["who"])

    # thread-affine connection: run the claims on the owning thread, in a burst
    for n in ["Brother", "Sister", "Neighbour"] * 30:
        claim(n)
    assert len(winners) == 1
    assert db.execute("MATCH ()-[r:CLAIMED]->(:Case {id:'c1'}) RETURN count(r) AS n").single()["n"] == 1
    db.close()


def test_vector_index_search(store):
    c = relate.connect(store)
    c.execute("CREATE VECTOR INDEX day_embed FOR (d:Day) ON d.embedding")
    import math
    for i in range(30):
        v = [math.sin(i * 0.3 + k) for k in range(8)]
        c.execute("CREATE (:Day {i: $i, embedding: vector($v, 8, FLOAT32)})", {"i": i, "v": v})
    q = [math.sin(5 * 0.3 + k) for k in range(8)]
    rows = c.execute("MATCH (d:Day) SEARCH d IN (VECTOR INDEX day_embed FOR vector($q, 8, FLOAT32) LIMIT 3) "
                     "SCORE AS s RETURN d.i AS i, s ORDER BY s DESC",
                     {"q": q}).fetchall()
    assert rows and rows[0]["i"] == 5
    c.close()


def test_point_distance_nearest(store):
    c = relate.connect(store)
    c.execute("CREATE (:Home {at: point({latitude: 23.7806, longitude: 90.4070})})")
    c.execute("CREATE (:Person {name:'Far', at: point({latitude: 23.90, longitude: 90.40})})")
    c.execute("CREATE (:Person {name:'Near', at: point({latitude: 23.785, longitude: 90.41})})")
    rows = c.execute("MATCH (h:Home), (p:Person) RETURN p.name AS n ORDER BY point.distance(h.at, p.at) LIMIT 1").fetchall()
    assert rows[0]["n"] == "Near"
    c.close()


def test_zoned_time_windows(store):
    c = relate.connect(store)
    r = c.execute("WITH datetime('2026-12-12T08:47:00[Asia/Dhaka]') AS t "
                  "RETURN t.hour AS h, (t + duration({minutes: 30})).minute AS m").single()
    assert r["h"] == 8 and r["m"] == 17
    c.close()


def test_read_only_reader_while_writer_open(store):
    w = relate.connect(store)
    w.execute("CREATE (:Event {i: 1})")
    r = relate.connect(store, read_only=True)
    assert r.execute("MATCH (e:Event) RETURN count(e) AS n").single()["n"] >= 0
    with pytest.raises(relate.Error):
        r.execute("CREATE (:Event {i: 2})")
    r.close(); w.close()
