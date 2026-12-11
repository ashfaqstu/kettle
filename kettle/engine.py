"""kettle-core: Sense -> Watch -> Act on one Relate store, driven by a virtual clock.

Sources (the badge always says which):
  REPLAY    a real recorded day from the CASAS home, played back                     (default)
  SCRIPTED  the same real day with events removed after a stated moment               (labelled)
  LIVE      Home Assistant events, when KETTLE_HA_URL and KETTLE_HA_TOKEN are set     (see ha.py)
"""
from __future__ import annotations

import asyncio
import itertools
import json
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from .data import ROOT, Event, complete_days, features, load_events, minutes, rooms_of, split_days
from .routine import LEARN_DAYS, Routine, Watcher, hhmm, learn, wclass
from .store import Store

CHECKIN_WAIT = 10   # virtual minutes to wait for her own answer
RUNG_WAIT = 10      # virtual minutes per person on the ladder


@dataclass
class Scenario:
    id: str
    title: str
    badge: str
    start_min: int
    cut: datetime | None = None
    note: str = ""


@dataclass
class CaseState:
    id: str
    kind: str
    reason: str
    facts: dict
    opened_at: datetime
    state: str = "CHECKIN"
    ladder: list[dict] = field(default_factory=list)
    rung: int = -1
    rung_since: datetime | None = None
    claimed_by: str | None = None
    claimed_at: datetime | None = None
    outcome: str | None = None
    steps: list[dict] = field(default_factory=list)


class Engine:
    def __init__(self, store: Store):
        self.s = store
        self.home = "hh113"
        print("loading real events (CASAS hh113)...", flush=True)
        ev = load_events(self.home)
        self.days = split_days(ev)
        self.rooms = rooms_of(ev)
        self.cd = complete_days(self.days)
        self.feats = {}
        self.demo_day = date.fromisoformat(json.loads((ROOT / "data" / "demo_day.json").read_text())["demo_day"])
        self.listeners: set[asyncio.Queue] = set()
        self.task: asyncio.Task | None = None
        self.speed = 2.0  # virtual minutes per real second
        self.paused_by_resident = False
        self.mode = "replay"
        self.sensor = None
        self.quiet_limit: int | None = None   # family setting, minutes
        self.checkin_wait = CHECKIN_WAIT
        self.rung_wait = RUNG_WAIT
        self.reset_state()

    # ---------- setup ----------
    def feat(self, d):
        if d not in self.feats:
            self.feats[d] = features(d, self.days[d], self.rooms)
        return self.feats[d]

    def routine_for(self, d: date) -> Routine:
        i = self.cd.index(d)
        return learn([(self.feat(x), self.days[x]) for x in self.cd[max(0, i - LEARN_DAYS):i]])

    def scenarios(self, d: date) -> dict[str, Scenario]:
        base = datetime.combine(d, datetime.min.time())
        evs = self.days[d]
        bath = next((e for e in evs if e.is_motion and e.room == "Bathroom" and 10 * 60 <= minutes(e.at) <= 12 * 60),
                    None)
        real = f"REPLAY · real day {d:%a %d %b %Y} · CASAS home {self.home}"
        sc = {
            "ordinary": Scenario("ordinary", "An ordinary real morning", real + " · nothing scripted", 5 * 60 + 30),
            "no_morning": Scenario("no_morning", "She doesn't get up", real + " · SCRIPTED: every event after 06:00 removed",
                                   5 * 60 + 30, base + timedelta(hours=6),
                                   "Real data until 06:00, then nothing, standing in for 'she did not get up'."),
        }
        if bath:
            sc["bathroom"] = Scenario("bathroom", "Quiet after the bathroom",
                                      real + f" · SCRIPTED: every event after the bathroom at {bath.at:%H:%M} removed",
                                      minutes(bath.at) - 30, bath.at,
                                      "Real data until a bathroom visit, then nothing, standing in for a fall.")
        return sc

    def reset_state(self):
        self.now: datetime | None = None
        self.scenario: Scenario | None = None
        self.case: CaseState | None = None
        self.watch: Watcher | None = None
        self.routine: Routine | None = None
        self.last_seen: Event | None = None
        self.kitchen_at: datetime | None = None
        self.feed: list[dict] = []
        self.running = False

    # ---------- live ----------
    async def start_live(self, sensor):
        """Real sensors, real clock. Until this home has 7 days of its own, Kettle judges it with a starter
        routine learned from a real older adult's home (the same one used in the evaluation)."""
        if self.task:
            self.task.cancel()
        self.stop_sensor()
        self.reset_state()
        self.mode = "live"
        self.sensor = sensor
        now = datetime.now()
        self.day = (now - timedelta(hours=4)).date()
        own = await asyncio.to_thread(self._own_history)
        if len(own) >= 7:
            self.routine = learn(own[-LEARN_DAYS:])
            hist = [f for f, _ in own[-LEARN_DAYS:]]
            how = f"routine learned from {len(hist)} days of this home"
        else:
            self.routine = await asyncio.to_thread(self.routine_for, self.demo_day)
            i = self.cd.index(self.demo_day)
            hist = [self.feat(x) for x in self.cd[max(0, i - 28):i]]
            how = f"starter routine ({len(own)} of 7 days of this home so far)"
        self.usual_hours = [round(sum(sum(row[h] for row in f.hourly) for f in hist) / max(1, len(hist)), 1)
                            for h in range(24)]
        self.watch = Watcher(self.routine, self.day, started=now, quiet_limit=self.quiet_limit)
        self.scenario = Scenario("live", "Live", f"LIVE · {sensor.name} · {how}", 0)
        self.run_id = f"run-{int(time.time() * 1000)}"
        self.s.q("MATCH (h:Home) SET h.source = $b, h.scenario = 'Live' "
                 "CREATE (h)-[:PLAYED]->(:Run {id: $id, scenario: 'live', badge: $b, day: date($d), started: localdatetime()})",
                 {"b": self.scenario.badge, "id": self.run_id, "d": self.day.isoformat()})
        q: asyncio.Queue = asyncio.Queue()
        loop = asyncio.get_running_loop()
        sensor.start(lambda e: loop.call_soon_threadsafe(q.put_nowait, e))
        self.running = True
        self.now = now
        self._feed(f"Kettle is live: {sensor.name}.", "info")
        self.task = asyncio.create_task(self._run_live(q))
        await self.emit()

    async def _run_live(self, q: asyncio.Queue):
        last_min = None
        try:
            while self.running:
                batch = []
                try:
                    batch.append(await asyncio.wait_for(q.get(), timeout=1.0))
                    while not q.empty():
                        batch.append(q.get_nowait())
                except asyncio.TimeoutError:
                    pass
                self.now = datetime.now()
                for e in batch:
                    self._observe(e)
                if batch:
                    self._write_events(batch)
                    self._feed(f"Movement: {batch[-1].room.lower()} at {batch[-1].at:%H:%M}.", "ok") if not self.kitchen_at or batch[-1].room != "Kitchen" else None
                m = self.now.replace(second=0, microsecond=0)
                if m != last_min:
                    last_min = m
                    if not self.case and not self.paused_by_resident:
                        v = self.watch.check(self.now)
                        if v:
                            self._open_case(v)
                self._advance_case()
                await self.emit()
        except asyncio.CancelledError:
            pass

    def _own_history(self) -> list:
        """Every complete past day this home recorded live (read back from the Relate store)."""
        rows = self.s.q("MATCH (:Run {scenario: 'live'})-[:SAW]->(e:Event)-[:IN]->(r:Room) "
                        "RETURN e.at AS at, r.name AS room, e.value AS v ORDER BY at")
        evs = []
        for r in rows:
            at = r["at"].to_native() if hasattr(r["at"], "to_native") else r["at"]
            evs.append(Event(at.replace(tzinfo=None), r["room"], r["v"]))
        if not evs:
            return []
        days = split_days(evs)
        today = (datetime.now() - timedelta(hours=4)).date()
        rooms = rooms_of(evs)
        return [(features(d, days[d], rooms), days[d]) for d in sorted(days) if d < today and len(days[d]) >= 30]

    def stop_sensor(self):
        s = getattr(self, "sensor", None)
        if s:
            s.stop()
        self.sensor = None

    # ---------- run ----------
    async def start(self, scenario_id: str, d: date | None = None, speed: float | None = None):
        if self.task:
            self.task.cancel()
        self.stop_sensor()
        self.mode = "replay"
        d = d or self.demo_day
        if speed:
            self.speed = speed
        self.reset_state()
        self.day = d
        self.scenario = self.scenarios(d)[scenario_id]
        self.routine = await asyncio.to_thread(self.routine_for, d)
        i = self.cd.index(d)
        hist = [self.feat(x) for x in self.cd[max(0, i - 28):i]]
        self.usual_hours = [round(sum(sum(row[h] for row in f.hourly) for f in hist) / max(1, len(hist)), 1)
                            for h in range(24)]
        self.watch = Watcher(self.routine, d, quiet_limit=self.quiet_limit)
        # Every play is a (:Run). Events are never deleted: the store stays an append-only log, and a
        # follower replaying the WAL never meets a relationship to a deleted node (see docs/RELATE-NOTES.md).
        self.run_id = f"run-{int(time.time() * 1000)}"
        self.s.q("MATCH (h:Home) SET h.source = $b, h.scenario = $t "
                 "CREATE (h)-[:PLAYED]->(:Run {id: $id, scenario: $sid, badge: $b, day: date($d), started: localdatetime()})",
                 {"b": self.scenario.badge, "t": self.scenario.title, "id": self.run_id, "sid": self.scenario.id,
                  "d": d.isoformat()})
        self.running = True
        self.task = asyncio.create_task(self._run())
        await self.emit()

    async def _run(self):
        d, sc = self.day, self.scenario
        evs = [e for e in self.days[d] if sc.cut is None or e.at <= sc.cut]
        t = datetime.combine(d, datetime.min.time()) + timedelta(minutes=sc.start_min)
        # pre-load everything before the start time silently (the morning so far)
        i = 0
        pre = []
        while i < len(evs) and evs[i].at <= t:
            self._observe(evs[i]); pre.append(evs[i]); i += 1
        self._write_events(pre)
        end = datetime.combine(d, datetime.min.time()) + timedelta(hours=22)
        self.now = t
        try:
            while self.running and t < end:
                await asyncio.sleep(max(0.02, 1.0 / self.speed))
                t += timedelta(minutes=1)
                self.now = t
                batch = []
                while i < len(evs) and evs[i].at <= t:
                    self._observe(evs[i]); batch.append(evs[i]); i += 1
                if batch:
                    self._write_events(batch)
                if not self.case and not self.paused_by_resident:
                    v = self.watch.check(t)
                    if v:
                        self._open_case(v)
                self._advance_case()
                await self.emit()
                if self.case and self.case.state in ("CLOSED",):
                    await asyncio.sleep(0.5)
        except asyncio.CancelledError:
            pass
        self.running = False
        await self.emit()

    def _observe(self, e: Event):
        self.watch.add(e)
        if e.is_motion:
            self.last_seen = e
            if self.watch.kitchen_seen and not self.kitchen_at:
                self.kitchen_at = self.watch.kitchen_seen
                self._feed(f"Kitchen at {e.at:%H:%M}. Morning is on track.", "ok")
        if e.is_door:
            self._feed(f"Front door at {e.at:%H:%M}.", "info")

    def _write_events(self, batch: list[Event]):
        rows = [{"at": e.at.isoformat(), "room": e.room, "v": e.value} for e in batch]
        self.s.q("MATCH (r:Room), (run:Run {id: $run}) UNWIND $rows AS row WITH r, run, row WHERE r.name = row.room "
                 "CREATE (run)-[:SAW]->(:Event {at: localdatetime(row.at), value: row.v})-[:IN]->(r)",
                 {"rows": rows, "run": self.run_id})

    def _feed(self, text: str, tone: str):
        self.feed.append({"at": self.now.strftime("%H:%M") if self.now else "", "text": text, "tone": tone})
        self.feed = self.feed[-30:]

    # ---------- act ----------
    def _ladder(self) -> list[dict]:
        m = minutes(self.now)
        return self.s.q(
            "MATCH (h:Home)<-[:HAS_KEY]-(p:Person)-[a:AVAILABLE]->(h) "
            "WHERE a.from_min <= $m AND $m < a.to_min "
            "RETURN p.id AS id, p.name AS name, p.role AS role, "
            "toInteger(point.distance(p.at, h.at)) AS metres ORDER BY metres", {"m": m})

    def _open_case(self, v):
        cid = f"case-{self.day.isoformat()}-{self.now:%H%M}-{self.run_id[-6:]}"
        c = CaseState(cid, v.kind, v.reason, v.facts, self.now)
        c.ladder = self._ladder()
        because = ("MATCH (r:Routine:Morning) WHERE r.wclass IN [$wc, 'all'] WITH r ORDER BY r.wclass = $wc DESC LIMIT 1"
                   if v.kind == "morning" else "MATCH (r:Routine:Stillness {room: $room}) WITH r LIMIT 1")
        self.s.tx([
            ("MATCH (h:Home), (run:Run {id: $run}) CREATE (run)-[:RAISED]->(c:Case {id: $id, kind: $k, reason: $r, "
             "state: 'CHECKIN', opened_at: localdatetime($t), source: h.source})-[:ABOUT]->(h)",
             {"id": cid, "k": v.kind, "r": v.reason, "t": self.now.isoformat(), "run": self.run_id}),
            (because + " MATCH (c:Case {id: $id}) CREATE (c)-[:BECAUSE]->(r)",
             {"id": cid, "wc": wclass(self.day), "room": v.facts.get("room", "")}),
            ("MATCH (c:Case {id: $id}), (m:Person {id: 'mum'}) CREATE (c)-[:STEP {n: 1, kind: 'checkin', "
             "at: localdatetime($t)}]->(m)", {"id": cid, "t": self.now.isoformat()}),
        ])
        c.steps.append({"at": self.now.strftime("%H:%M"), "text": "Asked Mum on her phone: \"Good morning, are you all right?\""})
        self.case = c
        self.speed = min(self.speed, 1.0)  # slow the virtual clock so people can follow the case in real time
        self._feed("Something is unusual. Asking Mum first.", "warn")

    def _advance_case(self):
        c = self.case
        if not c or c.state in ("CLAIMED", "CLOSED"):
            return
        if c.state == "CHECKIN" and (self.now - c.opened_at).total_seconds() / 60 >= self.checkin_wait:
            c.state = "NOTIFYING"
            self.s.q("MATCH (c:Case {id: $id}) SET c.state = 'NOTIFYING'", {"id": c.id})
            c.steps.append({"at": self.now.strftime("%H:%M"), "text": f"No answer from Mum in {self.checkin_wait} min."})
            self._next_rung()
        elif c.state == "NOTIFYING" and c.rung_since and (self.now - c.rung_since).total_seconds() / 60 >= self.rung_wait:
            self._next_rung()

    def _next_rung(self):
        c = self.case
        c.rung += 1
        c.rung_since = self.now
        if c.rung < len(c.ladder):
            p = c.ladder[c.rung]
            self.s.q("MATCH (c:Case {id: $id}), (p:Person {id: $p}) CREATE (c)-[:STEP {n: $n, kind: 'asked', "
                     "at: localdatetime($t)}]->(p)", {"id": c.id, "p": p["id"], "n": c.rung + 2, "t": self.now.isoformat()})
            c.steps.append({"at": self.now.strftime("%H:%M"),
                            "text": f"Asked {p['name']} ({p['role']}, {fmt_m(p['metres'])} away, has a key)."})
            self._feed(f"Asking {p['name']} to check on Mum.", "warn")
        else:
            c.state = "EMERGENCY"
            self.s.q("MATCH (c:Case {id: $id}) SET c.state = 'EMERGENCY'", {"id": c.id})
            c.steps.append({"at": self.now.strftime("%H:%M"),
                            "text": "Nobody with a key answered. Showing the emergency number to everyone."})
            self._feed("Nobody could go. Call emergency services.", "urgent")

    def claim(self, pid: str) -> dict:
        """'I'm going'. One Relate transaction with a conditional write: exactly one person wins."""
        c = self.case
        if not c:
            return {"ok": False, "msg": "There is nothing to respond to."}
        t = (self.now or datetime.now()).isoformat()
        won = self.s.tx([(
            "MATCH (c:Case {id: $id}) WHERE c.state IN ['CHECKIN', 'NOTIFYING', 'EMERGENCY'] "
            "MATCH (p:Person {id: $p})-[:HAS_KEY]->(:Home) "
            "SET c.state = 'CLAIMED', c.claimed_by = p.name, c.claimed_at = localdatetime($t) "
            "CREATE (p)-[:CLAIMED {at: localdatetime($t)}]->(c) RETURN p.name AS name", {"id": c.id, "p": pid, "t": t})])[0]
        if won:
            c.state, c.claimed_by, c.claimed_at = "CLAIMED", won[0]["name"], self.now
            c.steps.append({"at": self.now.strftime("%H:%M"), "text": f"{won[0]['name']}: \"I'm going.\""})
            self._feed(f"{won[0]['name']} is on the way.", "ok")
            return {"ok": True, "winner": won[0]["name"]}
        who = self.s.q("MATCH (c:Case {id: $id}) RETURN c.claimed_by AS w, c.state AS s", {"id": c.id})
        w = who[0]["w"] if who else None
        return {"ok": False, "winner": w, "msg": f"{w} is already going." if w else "You can't claim this case."}

    def resident_ok(self) -> dict:
        c = self.case
        if not c or c.state == "CLOSED":
            return {"ok": True}
        self.s.q("MATCH (c:Case {id: $id}), (m:Person {id: 'mum'}) SET c.state = 'CLOSED', c.outcome = 'resident_ok' "
                 "CREATE (c)-[:RESOLVED {at: localdatetime($t), outcome: 'resident said she is fine'}]->(m)",
                 {"id": c.id, "t": self.now.isoformat()})
        c.state, c.outcome = "CLOSED", "Mum said she is fine"
        c.steps.append({"at": self.now.strftime("%H:%M"), "text": "Mum: \"I'm fine.\" Case closed, nobody needs to go."})
        self._feed("Mum says she is fine.", "ok")
        return {"ok": True}

    def resolve(self, pid: str, outcome: str) -> dict:
        c = self.case
        if not c or c.state != "CLAIMED":
            return {"ok": False}
        self.s.q("MATCH (c:Case {id: $id}), (p:Person {id: $p}) SET c.state = 'CLOSED', c.outcome = $o "
                 "CREATE (c)-[:RESOLVED {at: localdatetime($t), outcome: $o}]->(p)",
                 {"id": c.id, "p": pid, "o": outcome, "t": self.now.isoformat()})
        c.state, c.outcome = "CLOSED", outcome
        c.steps.append({"at": self.now.strftime("%H:%M"), "text": f"{c.claimed_by} arrived: {outcome}."})
        self._feed(f"{c.claimed_by} is with Mum: {outcome}.", "ok")
        return {"ok": True}

    def pause(self, on: bool):
        self.paused_by_resident = on
        self._feed("Mum paused Kettle (away)." if on else "Mum turned Kettle back on.", "info")

    # ---------- view ----------
    def snapshot(self) -> dict:
        r = self.routine
        c = self.case
        m = (r.morning.get(wclass(self.day)) or r.morning.get("all")) if r else None
        return {
            "badge": self.scenario.badge if self.scenario else "",
            "scenario": self.scenario.id if self.scenario else None,
            "scenario_note": self.scenario.note if self.scenario else "",
            "running": self.running, "speed": self.speed,
            "now": self.now.strftime("%H:%M") if self.now else None,
            "day": self.now.strftime("%A %d %B %Y") if self.now else None,
            "paused": self.paused_by_resident,
            "learning": r.learning if r else True,
            "usual_kitchen": hhmm(m["p50"]) if m else None,
            "deadline": hhmm(m["deadline"]) if m else None,
            "kitchen_at": self.kitchen_at.strftime("%H:%M") if self.kitchen_at else None,
            "last_seen": {"room": self.last_seen.room, "at": self.last_seen.at.strftime("%H:%M")} if self.last_seen else None,
            "feed": self.feed[-12:],
            "hours_usual": getattr(self, "usual_hours", []),
            "hours_today": self._hours_today(),
            "learned_days": r.days_used if r else 0,
            "mode": self.mode,
            "sensor": None if not self.sensor else {"name": self.sensor.name, "ok": getattr(self.sensor, "ok", None),
                                                    "error": getattr(self.sensor, "error", "")},
            "settings": {"quiet_limit": self.quiet_limit, "checkin_wait": self.checkin_wait, "rung_wait": self.rung_wait},
            "case": None if not c else {
                "id": c.id, "kind": c.kind, "reason": c.reason, "state": c.state, "opened_at": c.opened_at.strftime("%H:%M"),
                "asked": [p["id"] for p in c.ladder[:c.rung + 1]] if c.rung >= 0 else [],
                "ladder": c.ladder, "claimed_by": c.claimed_by, "outcome": c.outcome, "steps": c.steps,
            },
        }

    def _hours_today(self) -> list[int]:
        """Motion events per hour today, hours 04:00..03:00, up to now."""
        out = [0] * 24
        if not self.watch:
            return out
        for e in self.watch.evs:
            if e.is_motion:
                out[(minutes(e.at) // 60 - 4) % 24] += 1
        return out

    async def emit(self):
        snap = self.snapshot()
        for q in list(self.listeners):
            if q.qsize() < 5:
                q.put_nowait(snap)


def fmt_m(m: int) -> str:
    return f"{m} m" if m < 1000 else f"{m / 1000:.1f} km"
