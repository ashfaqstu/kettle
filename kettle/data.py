"""Load a CASAS home (real ambient sensor data, CC BY 4.0) and derive per-day features.

CASAS labeled free-living dataset, Washington State University:
https://zenodo.org/records/15708568  (file labeled/<home>.csv inside labeled_data.zip)
Rows: date, time, sensor (room name), message (ON/OFF/OPEN/CLOSE), optional activity label.
"""
from __future__ import annotations

import csv
import io
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_ZIP = ROOT / "data" / "raw" / "labeled_data.zip"
ZENODO_URL = "https://zenodo.org/api/records/15708568/files/labeled_data.zip/content"

DAY_START_HOUR = 4          # a "day" runs 04:00 -> 04:00 next day
WAKE_EXCLUDE = {"Bedroom", "Bathroom"}  # night toilet trips are not "up for the day"
DOOR = "OutsideDoor"


@dataclass
class Event:
    at: datetime
    room: str
    value: str
    label: str | None = None

    @property
    def is_motion(self) -> bool:
        return self.room != DOOR and self.value == "ON"

    @property
    def is_door(self) -> bool:
        return self.room == DOOR and self.value in ("ON", "OPEN")


@dataclass
class DayFeatures:
    day: date
    weekday: int
    wake_min: int | None            # minutes after 00:00 of first motion outside bedroom/bathroom (>= 04:00)
    kitchen_min: int | None         # first kitchen motion after wake, before 12:00
    breakfast_label_min: int | None  # annotator's Cook_Breakfast begin (ground truth, never used by rules)
    max_gap_min: int                # longest gap between motions, wake..21:00, excluding time out of home
    out_minutes: int                # minutes judged out of home (door then silence)
    hourly: list[list[int]] = field(default_factory=list)  # [room][hour] motion counts, hours 04..03
    n_events: int = 0


def download(dest: Path = RAW_ZIP) -> Path:
    if dest.exists():
        return dest
    import shutil
    import urllib.request
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(ZENODO_URL) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f, length=1 << 20)
    return dest


SUBSET = ROOT / "data" / "replay" / "hh113_demo_window.csv.gz"


def load_events(home: str = "hh113", zip_path: Path = RAW_ZIP) -> list[Event]:
    """Full home from the Zenodo zip if present, else the committed 31-day window (enough for the demo)."""
    import gzip
    events: list[Event] = []
    if zip_path.exists():
        z = zipfile.ZipFile(zip_path)
        f = io.TextIOWrapper(z.open(f"labeled/{home}.csv"), encoding="utf-8", errors="replace")
    else:
        f = io.TextIOWrapper(gzip.open(SUBSET), encoding="utf-8", errors="replace")
    with f:
        for row in csv.reader(f):
            if len(row) < 4:
                continue
            try:
                at = datetime.fromisoformat(f"{row[0]}T{row[1]}")
            except ValueError:
                continue
            label = None
            if len(row) > 4 and row[4].endswith('"begin"'):
                label = row[4].split("=")[0]
            events.append(Event(at, row[2], row[3].upper(), label))
    events.sort(key=lambda e: e.at)
    return events


def day_of(at: datetime) -> date:
    return (at - timedelta(hours=DAY_START_HOUR)).date()


def minutes(at: datetime) -> int:
    """Minutes after midnight of the *day's* calendar date (so 01:30 next night = 25*60+30)."""
    base = datetime.combine(day_of(at), datetime.min.time())
    return int((at - base).total_seconds() // 60)


def split_days(events: list[Event]) -> dict[date, list[Event]]:
    days: dict[date, list[Event]] = {}
    for e in events:
        days.setdefault(day_of(e.at), []).append(e)
    return days


def out_intervals(evs: list[Event], quiet_min: int = 10) -> list[tuple[datetime, datetime]]:
    """Door opened, then no indoor motion for >= quiet_min -> out until the next indoor motion."""
    res = []
    i = 0
    while i < len(evs):
        e = evs[i]
        if e.is_door:
            j = i + 1
            while j < len(evs) and not evs[j].is_motion:
                j += 1
            nxt = evs[j].at if j < len(evs) else None
            if nxt is None or (nxt - e.at).total_seconds() >= quiet_min * 60:
                res.append((e.at, nxt or e.at + timedelta(hours=12)))
            i = j
        else:
            i += 1
    return res


def features(day: date, evs: list[Event], rooms: list[str]) -> DayFeatures:
    motion = [e for e in evs if e.is_motion]
    wake = next((e for e in motion if e.room not in WAKE_EXCLUDE and minutes(e.at) >= DAY_START_HOUR * 60), None)
    kitchen = None
    if wake:
        kitchen = next((e for e in motion if e.room == "Kitchen" and e.at >= wake.at and minutes(e.at) < 12 * 60), None)
    bl = next((e for e in evs if e.label == "Cook_Breakfast"), None)
    outs = out_intervals(evs)

    def is_out(t: datetime) -> bool:
        return any(a <= t < b for a, b in outs)

    max_gap = 0
    if wake:
        end = datetime.combine(day, datetime.min.time()) + timedelta(hours=21)
        ts = [e.at for e in motion if wake.at <= e.at <= end] + [end]
        for a, b in zip(ts, ts[1:]):
            mid = a + (b - a) / 2
            if not is_out(mid) and not is_out(a + timedelta(minutes=1)):
                max_gap = max(max_gap, int((b - a).total_seconds() // 60))
    out_min = int(sum(min((b - a).total_seconds(), 12 * 3600) for a, b in outs) // 60)
    hourly = [[0] * 24 for _ in rooms]
    idx = {r: k for k, r in enumerate(rooms)}
    for e in motion:
        if e.room in idx:
            h = (minutes(e.at) // 60 - DAY_START_HOUR) % 24
            hourly[idx[e.room]][h] += 1
    return DayFeatures(day, day.weekday(), minutes(wake.at) if wake else None,
                       minutes(kitchen.at) if kitchen else None, minutes(bl.at) if bl else None,
                       max_gap, out_min, hourly, len(evs))


def rooms_of(events: list[Event]) -> list[str]:
    return sorted({e.room for e in events if e.room != DOOR})


def complete_days(days: dict[date, list[Event]], min_events: int = 150) -> list[date]:
    """Drop partial days (first/last day, sensor outages) so they never count as 'normal'."""
    ds = sorted(days)
    return [d for d in ds[1:-1] if len(days[d]) >= min_events]
