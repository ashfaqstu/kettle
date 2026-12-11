"""Kettle tests. Run with:  python -m pytest -q
Needs data/raw/labeled_data.zip (python -m kettle.cli setup downloads it)."""
import asyncio
import shutil
import threading
from datetime import datetime, timedelta

import pytest

from kettle.data import complete_days, features, load_events, rooms_of, split_days
from kettle.routine import LEARN_DAYS, Watcher, learn


@pytest.fixture(scope="module")
def home():
    ev = load_events("hh113")
    days = split_days(ev)
    rooms = rooms_of(ev)
    cd = complete_days(days)
    return days, rooms, cd


def pick(home, want):
    return want if len(home[2]) > want else len(home[2]) - 1


def hist(home, i):
    days, rooms, cd = home
    return [(features(d, days[d], rooms), days[d]) for d in cd[i - LEARN_DAYS:i]]


def test_cold_start_never_alerts(home):
    days, rooms, cd = home
    i = pick(home, 40)
    r = learn(hist(home, i)[:5])
    assert r.learning
    w = Watcher(r, cd[i])
    t = datetime.combine(cd[i], datetime.min.time()) + timedelta(hours=11)
    assert w.check(t) is None


def test_routine_is_her_own(home):
    days, rooms, cd = home
    r = learn(hist(home, pick(home, 100)))
    m = r.morning["weekday"]
    assert 6 * 60 <= m["p50"] <= 9 * 60          # she is usually in the kitchen between 06:00 and 09:00
    assert m["deadline"] >= m["p95"]              # never alert before her usual latest
    assert "Bathroom" in r.stillness and "LivingRoom" in r.stillness
    assert r.stillness["Bathroom"]["threshold"] >= 45


def test_ordinary_real_day_no_alert(home):
    days, rooms, cd = home
    i = pick(home, 120)
    r = learn(hist(home, i))
    w = Watcher(r, cd[i])
    start = datetime.combine(cd[i], datetime.min.time()) + timedelta(hours=4)
    evs, k, fired = days[cd[i]], 0, []
    for m in range(0, 7 * 60):        # 04:00 -> 11:00
        t = start + timedelta(minutes=m)
        while k < len(evs) and evs[k].at <= t:
            w.add(evs[k]); k += 1
        v = w.check(t)
        if v:
            fired.append(v)
    assert not [v for v in fired if v.kind == "morning"]


def test_she_went_out_is_not_an_alarm(home):
    days, rooms, cd = home
    from kettle.data import Event
    i = pick(home, 120)
    r = learn(hist(home, i))
    d = cd[i]
    w = Watcher(r, d)
    t0 = datetime.combine(d, datetime.min.time()) + timedelta(hours=6)
    w.add(Event(t0, "Kitchen", "ON"))
    w.add(Event(t0 + timedelta(minutes=5), "OutsideDoor", "OPEN"))
    for m in range(10, 6 * 60):
        assert w.check(t0 + timedelta(minutes=m)) is None   # home is empty: never alarm


def test_stillness_after_bathroom_alerts(home):
    days, rooms, cd = home
    from kettle.data import Event
    i = pick(home, 120)
    r = learn(hist(home, i))
    d = cd[i]
    w = Watcher(r, d)
    t0 = datetime.combine(d, datetime.min.time()) + timedelta(hours=7)
    w.add(Event(t0, "LivingRoom", "ON"))
    w.add(Event(t0 + timedelta(minutes=1), "Kitchen", "ON"))
    w.add(Event(t0 + timedelta(hours=3), "Bathroom", "ON"))
    thr = r.stillness["Bathroom"]["threshold"]
    t = t0 + timedelta(hours=3)
    assert w.check(t + timedelta(minutes=thr - 1)) is None
    v = w.check(t + timedelta(minutes=thr))
    assert v and v.kind == "stillness" and "bathroom" in v.reason


def test_family_quiet_limit_alerts_sooner_and_says_why(home):
    days, rooms, cd = home
    from kettle.data import Event
    i = pick(home, 120)
    r = learn(hist(home, i))
    d = cd[i]
    t0 = datetime.combine(d, datetime.min.time()) + timedelta(hours=10)
    w = Watcher(r, d, started=t0, quiet_limit=2)
    w.add(Event(t0, "Kitchen", "ON"))
    assert w.check(t0 + timedelta(minutes=1)) is None
    v = w.check(t0 + timedelta(minutes=2))
    assert v and v.kind == "stillness" and "asked Kettle to check after 2" in v.reason


def test_sensors_json_builds_camera_and_gpio_together():
    from kettle.sensors import GpioSensor, MultiSensor, WebcamSensor, from_config
    s = from_config({"camera": [{"index": 0, "room": "Kitchen"}],
                     "gpio": [{"pin": 17, "kind": "motion", "room": "Bathroom"}, {"pin": 27, "kind": "door"}]})
    assert isinstance(s, MultiSensor)
    assert [type(x) for x in s.sensors] == [WebcamSensor, GpioSensor]
    assert "Kitchen" in s.name and "GPIO17" in s.name
    one = from_config({"camera": [{"index": 0, "room": "LivingRoom"}]})
    assert isinstance(one, WebcamSensor) and one.room == "LivingRoom"
    assert from_config({}) is None


def test_live_start_after_deadline_does_not_alarm_the_morning(home):
    days, rooms, cd = home
    i = pick(home, 120)
    r = learn(hist(home, i))
    d = cd[i]
    started = datetime.combine(d, datetime.min.time()) + timedelta(hours=11)   # Kettle switched on at 11:00
    w = Watcher(r, d, started=started)
    assert w.check(started + timedelta(minutes=5)) is None


@pytest.fixture(scope="module")
def engine(tmp_path_factory):
    from kettle.data import ROOT
    from kettle.engine import Engine
    from kettle.store import Store
    p = tmp_path_factory.mktemp("store") / "home"
    shutil.copytree(ROOT / "data" / "home", p)
    e = Engine(Store(p))
    yield e
    e.running = False
    e.s.close()


def test_claim_has_exactly_one_winner(engine):
    from kettle.routine import Verdict

    async def setup():
        await engine.start("no_morning", speed=0.5)
        engine.running = False
        await asyncio.sleep(0.1)
    asyncio.run(setup())
    engine.now = datetime.combine(engine.day, datetime.min.time()) + timedelta(hours=8)
    engine.case = None
    engine._open_case(Verdict("morning", engine.now, "test reason", {}))
    results = []
    lock = threading.Lock()

    def tap(who):
        r = engine.claim(who)
        with lock:
            results.append(r)

    ts = [threading.Thread(target=tap, args=(w,)) for w in ["rahim", "nadia"] * 50]
    [t.start() for t in ts]
    [t.join() for t in ts]
    winners = [r for r in results if r["ok"]]
    assert len(winners) == 1
    losers = [r for r in results if not r["ok"]]
    assert all(r["winner"] == winners[0]["winner"] for r in losers)
    n = engine.s.q("MATCH (:Person)-[c:CLAIMED]->(:Case {id: $id}) RETURN count(c) AS n", {"id": engine.case.id})[0]["n"]
    assert n == 1


def test_someone_without_a_key_cannot_claim(engine):
    from kettle.routine import Verdict
    engine.now = engine.now + timedelta(hours=1)
    engine.case = None
    engine._open_case(Verdict("morning", engine.now, "test reason 2", {}))
    assert engine.claim("sara")["ok"] is False


def test_ladder_is_nearest_available_with_key(engine):
    engine.now = datetime.combine(engine.day, datetime.min.time()) + timedelta(hours=8)
    lad = engine._ladder()
    assert [p["id"] for p in lad] == ["nadia", "rahim"]      # neighbour (39 m) before son (1.5 km)
    engine.now = datetime.combine(engine.day, datetime.min.time()) + timedelta(hours=6)
    assert [p["id"] for p in engine._ladder()] == ["rahim"]  # Nadia is only available from 07:00
