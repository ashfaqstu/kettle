"""Build data/home (Relate directory store) from the real CASAS home.

What goes in:
  (:Home)-[:HAS_ROOM]->(:Room)
  (:Day {date, kitchen_min, wake_min, out_minutes, shape: vector})-[:OF]->(:Home)   one per real day
  (:Day)-[:ALERTED {by:'kettle'|'fixed', kind, at, reason}]->(:Home)               from the benchmark run
  (:Routine:Morning {wclass, p50, p95, latest, deadline, n}) / (:Routine:Stillness {room, max, threshold, n})
        -[:LEARNED_FROM]->(:Day)   (the 28 days before the demo day)
  (:Person)-[:HAS_KEY]->(:Home), (:Person)-[:CARES_FOR]->(:Person {role:'resident'}), AVAILABLE windows
"""
from __future__ import annotations

import json
import shutil
from datetime import date

from .data import ROOT, complete_days, features, load_events, rooms_of, split_days
from .routine import LEARN_DAYS, learn
from .store import CIRCLE, STORE, Store

HOME = "hh113"


def shape(f, rooms) -> list[float]:
    """24 hours x rooms of motion counts, log-scaled and L2-normalised: the 'shape' of a day."""
    import math
    v = [math.log1p(c) for row in f.hourly for c in row]
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [round(x / n, 5) for x in v]


def pick_demo_day(cd, feats, per_day) -> date:
    alerts = {x["day"]: x for x in per_day}
    ok = [d for d in cd[LEARN_DAYS:] if not alerts.get(d.isoformat(), {}).get("kettle")
          and feats[d].kitchen_min and 7 * 60 <= feats[d].kitchen_min <= 7 * 60 + 50 and d.weekday() < 5
          and feats[d].out_minutes < 240]
    return ok[len(ok) // 2]


def main():
    ev = load_events(HOME)
    days = split_days(ev)
    rooms = rooms_of(ev)
    cd = complete_days(days)
    feats = {d: features(d, days[d], rooms) for d in cd}
    per_day = json.loads((ROOT / "bench" / "per_day.json").read_text())["per_day"]
    demo = pick_demo_day(cd, feats, per_day)
    di = cd.index(demo)
    history = [(feats[x], days[x]) for x in cd[di - LEARN_DAYS:di]]
    r = learn(history)

    if STORE.exists():
        shutil.rmtree(STORE)
    s = Store()
    s.q("CREATE VECTOR INDEX day_shape FOR (d:Day) ON d.shape")
    s.q("CREATE (:Home {id: 'home', name: \"Mum's flat\", source: $src, casas_home: $h, "
        "at: point({latitude: 23.7806, longitude: 90.4070}), tz: 'local (CASAS timestamps)'})",
        {"src": "CASAS labeled free-living, Zenodo 15708568, CC BY 4.0", "h": HOME})
    for room in rooms + ["OutsideDoor"]:
        s.q("MATCH (h:Home) CREATE (h)-[:HAS_ROOM]->(:Room {name: $r})", {"r": room})
    dim = len(rooms) * 24
    rows = [{"date": d.isoformat(), "wd": d.weekday(), "k": feats[d].kitchen_min, "w": feats[d].wake_min,
             "out": feats[d].out_minutes, "gap": feats[d].max_gap_min, "n": feats[d].n_events,
             "v": shape(feats[d], rooms)} for d in cd if d < demo]
    s.call(lambda: s._conn.executemany(
        f"MATCH (h:Home) CREATE (:Day {{date: date($date), weekday: $wd, kitchen_min: $k, wake_min: $w, "
        f"out_minutes: $out, max_gap_min: $gap, events: $n, shape: vector($v, {dim}, FLOAT32)}})-[:OF]->(h)", rows))
    alert_rows = []
    for x in per_day:
        if x["day"] >= demo.isoformat():
            continue
        for kind, at, reason in x["kettle"]:
            alert_rows.append({"d": x["day"], "by": "kettle", "kind": kind, "at": at, "reason": reason})
        for kind, at in x["fixed"]:
            alert_rows.append({"d": x["day"], "by": "fixed", "kind": kind, "at": at, "reason": "fixed rule"})
    s.call(lambda: s._conn.executemany(
        "MATCH (d:Day {date: date($d)})-[:OF]->(h:Home) CREATE (d)-[:ALERTED {by: $by, kind: $kind, at: $at, "
        "reason: $reason}]->(h)", alert_rows))
    learned = [{"d": f.day.isoformat()} for f, _ in history]
    for cls, m in r.morning.items():
        s.q("MATCH (h:Home) CREATE (h)-[:HAS_ROUTINE]->(:Routine:Morning {wclass: $c, p05: $p05, p50: $p50, "
            "p95: $p95, latest: $latest, deadline: $dl, n: $n})", {"c": cls, "p05": m["p05"], "p50": m["p50"],
                                                                   "p95": m["p95"], "latest": m["latest"],
                                                                   "dl": m["deadline"], "n": m["n"]})
    for room, st_ in r.stillness.items():
        s.q("MATCH (h:Home) CREATE (h)-[:HAS_ROUTINE]->(:Routine:Stillness {room: $r, p50: $p50, max: $mx, "
            "threshold: $t, n: $n})", {"r": room, "p50": st_["p50"], "mx": st_["max"], "t": st_["threshold"],
                                       "n": st_["n"]})
    s.call(lambda: s._conn.executemany(
        "MATCH (r:Routine), (d:Day {date: date($d)}) CREATE (r)-[:LEARNED_FROM]->(d)", learned))
    for p in CIRCLE:
        s.q("MATCH (h:Home) CREATE (p:Person {id: $id, name: $name, role: $role, "
            "at: point({latitude: $lat, longitude: $lon})}) "
            "FOREACH (_ IN CASE WHEN $key THEN [1] ELSE [] END | CREATE (p)-[:HAS_KEY]->(h))",
            {k: p[k] for k in ("id", "name", "role", "lat", "lon", "key")})
        for a, b in p.get("avail", []):
            s.q("MATCH (p:Person {id: $id}), (h:Home) CREATE (p)-[:AVAILABLE {from_min: $a, to_min: $b}]->(h)",
                {"id": p["id"], "a": a, "b": b})
        if p["role"] != "resident":
            s.q("MATCH (p:Person {id: $id}), (m:Person {id: 'mum'}) CREATE (p)-[:CARES_FOR]->(m)", {"id": p["id"]})
    s.q("MATCH (h:Home) SET h.demo_day = date($d)", {"d": demo.isoformat()})
    counts = s.q("MATCH (n) RETURN labels(n)[0] AS l, count(*) AS c ORDER BY c DESC")
    s.close()
    (ROOT / "data" / "demo_day.json").write_text(json.dumps({"home": HOME, "demo_day": demo.isoformat()}))
    print("demo day", demo, counts)


if __name__ == "__main__":
    main()
