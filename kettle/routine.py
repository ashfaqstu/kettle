"""Learn one person's routine from past days, and judge 'now' against it.

Two signals, both learned per person (nothing hard-coded except safety floors):
  1. MORNING  - first kitchen motion after getting up ("the kettle"). Alert when it is later than
                anything usual for this weekday class, and she is home.
  2. STILLNESS - minutes since the last motion, judged by the room it happened in. A long quiet
                spell in the living room (TV, nap) is normal; the same spell after the bathroom is not.
"""
from __future__ import annotations

import statistics as st
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from .data import DOOR, Event, DayFeatures, minutes, out_intervals

LEARN_DAYS = 28
MIN_DAYS = 7
DAY_END_MIN = 21 * 60  # stillness is only judged in waking hours, wake..21:00


def wclass(d: date) -> str:
    return "weekend" if d.weekday() >= 5 else "weekday"


def q(xs: list[float], p: float) -> float:
    xs = sorted(xs)
    if not xs:
        return float("nan")
    k = (len(xs) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


@dataclass
class Routine:
    days_used: int
    morning: dict[str, dict] = field(default_factory=dict)    # wclass -> {p05,p50,p95,latest,n,on_time}
    stillness: dict[str, dict] = field(default_factory=dict)  # room -> {p95,p99,max,threshold,n}

    @property
    def learning(self) -> bool:
        return self.days_used < MIN_DAYS

    def morning_deadline(self, d: date) -> int | None:
        m = self.morning.get(wclass(d)) or self.morning.get("all")
        return None if not m else m["deadline"]


def gaps_by_room(evs: list[Event], day: date) -> list[tuple[str, int]]:
    """(room of last motion, minutes until next motion) for waking-hour gaps while home."""
    outs = out_intervals(evs)
    motion = [e for e in evs if e.is_motion]
    res = []
    for a, b in zip(motion, motion[1:]):
        ma = minutes(a.at)
        if ma < 6 * 60 or ma > DAY_END_MIN:
            continue
        if any(x <= a.at + timedelta(minutes=1) < y for x, y in outs):
            continue
        res.append((a.room, int((b.at - a.at).total_seconds() // 60)))
    return res


def learn(history: list[tuple[DayFeatures, list[Event]]]) -> Routine:
    r = Routine(days_used=len(history))
    for cls in ("weekday", "weekend", "all"):
        xs = [f.kitchen_min for f, _ in history if f.kitchen_min and (cls == "all" or wclass(f.day) == cls)]
        if len(xs) >= 5:
            p95, mx = q(xs, 0.95), max(xs)
            # deadline: later than every usual morning, with a 20-minute grace, and never before 08:00
            deadline = int(max(p95 + 25, 7 * 60 + 30))
            r.morning[cls] = {"p05": q(xs, .05), "p50": q(xs, .5), "p95": p95, "latest": mx, "n": len(xs),
                              "deadline": deadline,
                              "on_time": sum(1 for x in xs if x <= p95)}
    # For each room: the longest quiet spell that followed it, once per day. The alarm threshold is
    # "longer than anything she did in the last 4 weeks", plus a margin - so it is her own normal, per room.
    per_room: dict[str, list[int]] = {}
    for f, evs in history:
        longest: dict[str, int] = {}
        for room, g in gaps_by_room(evs, f.day):
            longest[room] = max(longest.get(room, 0), g)
        for room, g in longest.items():
            per_room.setdefault(room, []).append(g)
    for room, gs in per_room.items():
        if len(gs) < MIN_DAYS:
            continue
        mx = max(gs)
        threshold = int(max(mx * 1.1 + 10, 45))   # safety floor: never alert on < 45 quiet minutes
        r.stillness[room] = {"p50": q(gs, .5), "max": mx, "threshold": threshold, "n": len(gs)}
    return r


@dataclass
class Verdict:
    kind: str              # 'morning' | 'stillness'
    at: datetime           # when the alert fires
    reason: str            # plain-language reason path
    facts: dict


class Watcher:
    """Evaluate one day minute by minute as events arrive (works the same live, replayed or simulated)."""

    def __init__(self, routine: Routine, day: date, started: datetime | None = None, quiet_limit: int | None = None):
        self.r = routine
        self.day = day
        self.started = started          # live: Kettle only judges a morning it was running for
        self.quiet_limit = quiet_limit  # family setting: alert sooner than the learned limit
        self.evs: list[Event] = []
        self.kitchen_seen: datetime | None = None
        self.awake_seen: datetime | None = None
        self.last_motion: Event | None = None
        self.last_door: datetime | None = None
        self.fired: set[str] = set()

    def add(self, e: Event):
        self.evs.append(e)
        if e.is_door:
            self.last_door = e.at
        if e.is_motion:
            self.last_motion = e
            if not self.awake_seen and e.room not in ("Bedroom", "Bathroom") and minutes(e.at) >= 4 * 60:
                self.awake_seen = e.at
            if self.awake_seen and e.room == "Kitchen" and not self.kitchen_seen and minutes(e.at) < 12 * 60:
                self.kitchen_seen = e.at
            self.fired.discard("stillness")  # movement resets the stillness alarm

    def away(self, now: datetime) -> bool:
        """Door opened and no indoor motion since -> she went out; never alarm an empty home."""
        if not self.last_door:
            return False
        return not self.last_motion or self.last_motion.at < self.last_door

    def check(self, now: datetime) -> Verdict | None:
        if self.r.learning:
            return None
        if self.away(now):
            return None
        mnow = minutes(now)
        dl = self.r.morning_deadline(self.day)
        watched_morning = self.started is None or minutes(self.started) <= (dl or 0)
        if dl and watched_morning and "morning" not in self.fired and not self.kitchen_seen and dl <= mnow < 14 * 60:
            m = self.r.morning.get(wclass(self.day)) or self.r.morning["all"]
            last = self.last_motion
            self.fired.add("morning")
            return Verdict("morning", now,
                           f"No kitchen activity yet. On {m['n']} of the last {m['n']} {wclass(self.day)}s she was in the "
                           f"kitchen by {hhmm(m['latest'])} (usually around {hhmm(m['p50'])}). "
                           f"Last movement: {room(last.room)} at {last.at:%H:%M}." if last else
                           f"No kitchen activity and no movement at all today.",
                           {"deadline": hhmm(dl), "usual": hhmm(m["p50"]), "latest": hhmm(m["latest"]), "n": m["n"],
                            "last_room": last.room if last else None, "last_at": last.at.isoformat() if last else None})
        lm = self.last_motion
        if lm and self.awake_seen and "stillness" not in self.fired and 6 * 60 <= minutes(lm.at) <= DAY_END_MIN:
            s = self.r.stillness.get(lm.room)
            if s:
                quiet = int((now - lm.at).total_seconds() // 60)
                limit = min(s["threshold"], self.quiet_limit) if self.quiet_limit else s["threshold"]
                if quiet >= limit:
                    if self.quiet_limit and limit < s["threshold"]:
                        self.fired.add("stillness")
                        return Verdict("stillness", now,
                                       f"No movement for {quiet} minutes since the {room(lm.room)} at {lm.at:%H:%M}. "
                                       f"Your family asked Kettle to check after {self.quiet_limit} quiet minutes "
                                       f"(her own longest quiet spell there: {int(s['max'])} min).",
                                       {"room": lm.room, "quiet_min": quiet, "limit": limit, "max": int(s["max"])})
                    self.fired.add("stillness")
                    return Verdict("stillness", now,
                                   f"No movement for {quiet} minutes since the {room(lm.room)} at {lm.at:%H:%M}. "
                                   f"In the last {s['n']} days, the longest she ever stayed still after the "
                                   f"{room(lm.room)} was {int(s['max'])} min (a typical day: {int(s['p50'])} min).",
                                   {"room": lm.room, "quiet_min": quiet, "p50": int(s["p50"]), "max": int(s["max"]),
                                    "threshold": s["threshold"], "n": s["n"], "since": lm.at.isoformat()})
        return None


def room(name: str) -> str:
    import re
    return re.sub(r'([a-z])([A-Z])', r'\1 \2', name).lower()


def hhmm(m: float) -> str:
    m = int(round(m))
    return f"{(m // 60) % 24:02d}:{m % 60:02d}"


class FixedRule:
    """Baseline used by many simple monitoring setups: fixed clock and fixed inactivity limits."""

    def __init__(self, day: date, no_motion_by: int = 10 * 60, still_limit: int = 180):
        self.day, self.by, self.limit = day, no_motion_by, still_limit
        self.any_motion = False
        self.last: Event | None = None
        self.fired: set[str] = set()

    def add(self, e: Event):
        if e.is_motion:
            self.any_motion, self.last = True, e
            self.fired.discard("still")

    def check(self, now: datetime) -> str | None:
        m = minutes(now)
        if not self.any_motion and m >= self.by and "morning" not in self.fired and m < 14 * 60:
            self.fired.add("morning"); return "morning"
        if self.last and "still" not in self.fired and 8 * 60 <= m <= DAY_END_MIN:
            if (now - self.last.at).total_seconds() / 60 >= self.limit:
                self.fired.add("still"); return "still"
        return None
