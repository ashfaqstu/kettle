"""Benchmark Kettle vs a fixed-rule baseline on a real older adult's home (CASAS hh113).

REAL part:   every alert raised on ordinary recorded days (we have no record of emergencies in this
             home, so an alert on an ordinary day is counted as a false alarm).
SCRIPTED part (clearly labelled): real days cut short at a chosen moment - all events after it removed -
             to stand in for "she did not get up" or "she fell in the bathroom". We measure how long
             each method takes to raise an alert.
"""
from __future__ import annotations

import json
import random
from datetime import datetime, timedelta
from pathlib import Path

from .data import ROOT, complete_days, features, load_events, minutes, rooms_of, split_days
from .routine import LEARN_DAYS, FixedRule, Watcher, learn


def run_day(routine, day, evs, until=None, step_min=1):
    start = datetime.combine(day, datetime.min.time()) + timedelta(hours=4)
    end = start + timedelta(hours=20)  # 04:00 -> 24:00
    w, f = Watcher(routine, day), FixedRule(day)
    k_alerts, f_alerts = [], []
    i, t = 0, start
    while t <= end:
        while i < len(evs) and evs[i].at <= t and (until is None or evs[i].at <= until):
            w.add(evs[i]); f.add(evs[i]); i += 1
        v = w.check(t)
        if v:
            k_alerts.append(v)
        b = f.check(t)
        if b:
            f_alerts.append((b, t))
        t += timedelta(minutes=step_min)
    return k_alerts, f_alerts


def main(home: str = "hh113", out: Path = ROOT / "bench" / "results.json"):
    ev = load_events(home)
    days = split_days(ev)
    rooms = rooms_of(ev)
    cd = complete_days(days)
    feats = {d: features(d, days[d], rooms) for d in cd}
    rng = random.Random(7)
    ordinary = {"kettle": [], "fixed": []}
    per_day = []
    scripted = {"no_morning": [], "bathroom": []}
    for idx in range(LEARN_DAYS, len(cd)):
        d = cd[idx]
        hist = [(feats[x], days[x]) for x in cd[idx - LEARN_DAYS:idx]]
        r = learn(hist)
        evs = days[d]
        k, f = run_day(r, d, evs)
        ordinary["kettle"].append(len(k)); ordinary["fixed"].append(len(f))
        per_day.append({"day": d.isoformat(), "kettle": [(v.kind, v.at.strftime("%H:%M"), v.reason) for v in k],
                        "fixed": [(kind, t.strftime("%H:%M")) for kind, t in f]})
        # SCRIPTED A: she stops at 06:00 (did not get up / collapsed before the morning)
        cut = datetime.combine(d, datetime.min.time()) + timedelta(hours=6)
        if feats[d].kitchen_min and feats[d].kitchen_min > 6 * 60 + 5:
            k2, f2 = run_day(r, d, evs, until=cut)
            first_k = next((v.at for v in k2), None)
            first_f = next((t for _, t in f2), None)
            scripted["no_morning"].append({"day": d.isoformat(),
                                           "kettle_min": (first_k - cut).seconds // 60 if first_k else None,
                                           "fixed_min": (first_f - cut).seconds // 60 if first_f else None})
        # SCRIPTED B: last movement is a daytime bathroom visit, then nothing (a fall)
        bath = [e for e in evs if e.is_motion and e.room == "Bathroom" and 9 * 60 <= minutes(e.at) <= 18 * 60]
        if bath:
            e = rng.choice(bath)
            k3, f3 = run_day(r, d, evs, until=e.at)
            first_k = next((v.at for v in k3 if v.at > e.at), None)
            first_f = next((t for _, t in f3 if t > e.at), None)
            scripted["bathroom"].append({"day": d.isoformat(), "cut": e.at.strftime("%H:%M"),
                                         "kettle_min": int((first_k - e.at).total_seconds() // 60) if first_k else None,
                                         "fixed_min": int((first_f - e.at).total_seconds() // 60) if first_f else None})

    n = len(ordinary["kettle"])

    def per14(xs):
        return round(sum(xs) / len(xs) * 14, 2)

    def summ(rows, key, limit_min=None):
        xs = [r[key] for r in rows]
        caught = [x for x in xs if x is not None and (limit_min is None or x <= limit_min)]
        xs_sorted = sorted(x for x in xs if x is not None)
        med = xs_sorted[len(xs_sorted) // 2] if xs_sorted else None
        return {"cases": len(xs), "caught": len(caught), "median_min_to_alert": med}

    res = {
        "home": home, "source": "CASAS labeled free-living data, Zenodo 15708568 (CC BY 4.0); 1 older adult living alone",
        "days_evaluated": n, "learn_window_days": LEARN_DAYS,
        "REAL_ordinary_days": {
            "kettle_alerts_per_14_days": per14(ordinary["kettle"]),
            "fixed_rule_alerts_per_14_days": per14(ordinary["fixed"]),
            "kettle_days_with_any_alert": sum(1 for x in ordinary["kettle"] if x),
            "fixed_days_with_any_alert": sum(1 for x in ordinary["fixed"] if x),
        },
        "SCRIPTED_no_activity_after_06_00": {"kettle": summ(scripted["no_morning"], "kettle_min"),
                                             "fixed": summ(scripted["no_morning"], "fixed_min")},
        "SCRIPTED_nothing_after_daytime_bathroom_visit": {"kettle": summ(scripted["bathroom"], "kettle_min"),
                                                          "fixed": summ(scripted["bathroom"], "fixed_min")},
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2))
    (out.parent / "per_day.json").write_text(json.dumps({"per_day": per_day, "scripted": scripted}, indent=1))
    print(json.dumps(res, indent=2))
    return res


if __name__ == "__main__":
    main()
