> Status (submission): built from this plan against a real recorded home (CASAS hh113) instead of our own: gates 1-6 and 8 done; gate 7 (a live Home Assistant home) is the next step.

# Kettle: project plan (locked)

**One line:** If Mum doesn't make her morning tea, someone who loves her knows within minutes, and she never has to press a button.

**The one core flow (everything else serves it):**
her normal day breaks → Kettle notices → asks *her* first → gets **exactly one** person with a key to her door → records the outcome.

Not in scope: cameras, microphones, wearables, fall-detection hardware, medical advice, medication tracking, chat companion, weekly analytics dashboards (a summary is a stretch goal only).

---

## 0. Ground rules

### 0.1 Honesty about data
Judges can't use our sensors, so the project runs from three sources through **one** interface. The source is always visible.

| Source | What it is | When it runs | Badge on every screen and every alert |
|---|---|---|---|
| **LIVE** | Home Assistant WebSocket, real devices | Home Assistant URL + token configured and reachable | `LIVE · <home name>` |
| **REPLAY** | Events recorded from the real home during Gate 7, played back (speed adjustable) | Default for judges when there is no Home Assistant | `REPLAY · real data recorded <dates>` |
| **SIMULATED** | A seeded persona generator plus scripted scenarios | `--sim`, or when no recording exists | `SIMULATED · persona "<name>" · seed <n>` |

Rules:
1. Detection checks **"is Home Assistant reachable"**, not "is this a Raspberry Pi". Kettle runs the same on a laptop, a Pi or a VM.
2. **Headline numbers in the README and video come from LIVE or REPLAY data only.** Simulator numbers are reported separately and labelled (stress tests: 60 synthetic days, edge cases).
3. A scripted event injected into a replay (e.g. "skip the kettle today") is labelled `REPLAY + scripted: kettle skipped`. Never pass it off as real.
4. The real "skipped kettle" morning filmed in Gate 7 is **recorded**, so judges can replay a real incident, not a simulated one.
5. The committed store contains real event *shape*: timestamps and device kinds. Names, address and phone numbers are replaced (`Mum`, `Brother`, a fake address in the same city).

### 0.2 Consent and dignity (README section from day 1)
- The person being watched agrees in writing, can pause it ("I'm away till Sunday"), and can see everything that is shared.
- Kettle records **events** (kettle on, door opened, motion in hallway). It never records audio, video or location.

### 0.3 How Relate is used (fixed by what Relate actually is)
Relate is embedded, **one writer process per store**, and connections are thread-affine. Its README says one user or agent per process. So:

- **`kettle-core`** is the only process that writes. It runs the four agents (Sense, Learn, Watch, Act) as tasks, each with its own connection on its own thread, against one store.
- **Store mode: directory** (`data/home/`), not a single `.rl` file. A native directory's WAL can be followed live by other processes with `--read-only=live`. That is the reason for the choice, and the README says so.
  - A single-file copy for judges is produced with `relate clone data/home data/home.rl`.
- **`kettle-view`** is a separate read-only process that follows the WAL live. It serves the family screens and the MCP endpoint and can never corrupt the store.
- **The claim is a real Relate transaction in core.** The family app's "I'm going" button calls core's API, and core runs a conditional write in a transaction. Two taps produce one winner.

### 0.4 Stack (proposed, confirm in the questions at the end)
- Python 3.12, `relate-db==1.6.0`, `websockets` (Home Assistant), FastAPI + uvicorn (core API + server-sent events), pytest, Playwright (end-to-end tests).
- Frontend: mobile-first web app served by `kettle-view` (framework to be decided, see questions).
- **No LLM in the core flow.** Judges need no API key. An LLM can optionally phrase the weekly summary (stretch).

### 0.5 Repository layout (target)
```
kettle/
  kettle/
    store.py          # open store, schema, migrations
    sources/          # base.py (EventSource), ha.py, replay.py, sim/ (persona.py, scenarios/)
    agents/           # sense.py, learn.py, watch.py, act.py
    channels/         # base.py, sim.py, telegram.py?, ha_tts.py?   (decided in Gate 5)
    core.py           # kettle-core: one writer, agents, API
    view.py           # kettle-view: read-only live follower, web app, MCP
    cli.py            # kettle start | demo | replay | sim | bench | doctor
  web/                # frontend
  data/home/          # committed store (real, scrubbed), plus data/home.rl
  data/recordings/    # raw recorded event logs (scrubbed)
  scenarios/          # YAML scenario scripts
  bench/              # metrics scripts and committed results
  tests/
  docs/PLAN.md, docs/DATA.md (what is real), docs/CONSENT.md
```

---

## The graph model (shared by all gates)

```
(:Home {id, name, tz, location: point})
(:Device {id, kind: 'kettle'|'door'|'fridge'|'motion'|'phone', room})-[:IN]->(:Home)
(:Event {at: datetime, kind, value, source: 'live'|'replay'|'sim'})-[:FROM]->(:Device)
(:Day {date, weekday, embedding: vector(...)})-[:HAD]->(:Activity {kind, room, at})
(:Activity)-[:USUALLY_FOLLOWED_BY {p, gap_min}]->(:Activity)            // learned
(:Routine {kind, weekday_class, p05, p50, p95, support})-[:FOR]->(:Home) // learned windows
(:Person {name, role:'resident'|'family'|'neighbour'})-[:HAS_KEY]->(:Home)
(:Person)-[:LIVES {at: point}]  (:Person)-[:AVAILABLE {weekday, from, to}]->(:Home)
(:Person)-[:REACHED_BY {priority}]->(:Channel {kind, address})
(:Case {id, opened_at, reason, state})-[:ABOUT]->(:Home)
(:Case)-[:BECAUSE]->(:Routine)          // the reason path
(:Case)-[:STEP {n, at, kind, result}]->(:Person)     // check-in, notify
(:Person)-[:CLAIMED {at}]->(:Case)      // exactly one, enforced by transaction
(:Case)-[:RESOLVED {at, outcome}]->(:Person)
(:Pause {from, until, by})-[:ON]->(:Home)
```

---

## The gates

Each gate does **one thing**. It ends with automated tests plus a human check. **Do not start the next gate until every exit criterion passes.** If a gate fails, fix it or cut scope inside that gate; don't push the problem forward.

### Gate 1: Relate foundation spike
**One thing:** prove every Relate capability Kettle depends on works in `relate-db 1.6.0` on your machine, before writing product code.

Build `spike/` scripts, each one an assertion:
1. Open a directory store. Create the schema and indexes. Write 10k events. Close, reopen, count them (durability).
2. **Claim race:** two connections on two threads both try to claim the same Case in a transaction. Exactly one commits; the other gets a typed conflict, or sees the claim and backs off.
3. **Live follow:** process A writes an event every second. Process B opens with `--read-only=live` (Python API or CLI) and sees each event within ≤2 s.
4. **Vector index:** create a vector index on `Day.embedding`; `SEARCH` returns the 5 most similar days.
5. **Point index:** the nearest Person with `HAS_KEY` by `point.distance`.
6. **Temporal:** `datetime` with an IANA zone (e.g. `Asia/Dhaka`), duration arithmetic, `time()` windows across midnight.
7. `relate clone data/home data/home.rl`, then open the `.rl` read-only from the CLI.

Tests: `pytest spike/` all green.

Exit criteria:
- All 7 pass.
- Each failure or workaround is written in `docs/RELATE-NOTES.md`. If live follow does not work from Python, decide here: `kettle-view` uses the CLI/`relate serve` follower, or core pushes server-sent events.
- **Decision recorded:** how the claim conflict surfaces (exception type, or a conditional-write pattern).

Not in this gate: any UI or real devices.

### Gate 2: Event sources (LIVE / REPLAY / SIMULATED) behind one interface
**One thing:** every source produces identical `Event` objects into the store, and Kettle picks the right source automatically and says which one it picked.

Build:
- `EventSource` interface: `async iter_events()`, `name`, `badge`, `is_real`.
- **HA source:** WebSocket auth, `subscribe_events state_changed`. Map an entity allowlist to `Device` kinds; ignore everything else. Reconnect with backoff.
- **Simulator:** a persona, e.g. "Mum, 78, wakes 6:30-7:15, kettle within 25 min of first hallway motion, fridge twice before noon, market on Tuesdays 9-11 (door out/in), naps 14:00-15:30".
  - Seeded and deterministic. Weekday/weekend variation. Sensor noise: missed events, duplicates, a flaky device.
  - **Scenarios** (YAML): `normal`, `kettle_skipped`, `bathroom_long`, `market_day`, `away_paused`, `late_riser`, `device_offline`.
- **Replay:** read recorded events (from the store or `data/recordings/*.jsonl`) and re-emit them at ×1, ×60 or ×600 speed, keeping their original timestamps in a "virtual clock".
- **Clock abstraction:** all agents read `clock.now()`, never the wall clock. This is what makes replay and simulation honest and testable.
- **Auto-detect:** `kettle start` → is Home Assistant configured and reachable within 3 s? LIVE : (recording exists ? REPLAY : SIMULATED). The console and UI print the badge.
- **Start recording real data now**, if any real device exists. Every day recorded from here on feeds Gate 7.

Tests:
- Contract test: the same 20-event fixture through all three sources gives identical store contents (except `source`).
- Sim determinism: same seed → same events.
- HA source against a recorded WebSocket transcript (no live Home Assistant needed in CI).
- Detection: unreachable Home Assistant → falls back to replay or sim, with the correct badge.

Exit criteria: all tests pass, and `kettle doctor` prints the source chosen and why.

### Gate 3: Learn the routine (Learn agent)
**One thing:** from N days of events, build the routine graph (activities, windows, sequences, day embeddings) that matches reality.

Build:
- Events become **Activities**: debounce, and use the first kettle power spike above a threshold as "kettle used".
- `Routine` windows per kind × weekday class (weekday/weekend, plus any recurring special day the data supports, like market Tuesday): p05/p50/p95 and support.
- `USUALLY_FOLLOWED_BY` edges with probability and typical gap.
- Day embedding: a fixed-length vector (e.g. 96 × 15-minute bins × device kinds, normalised), stored as `vector(...)` with a vector index.
- Relearn nightly, over a rolling 28-day window, so the routine drifts with seasons.

Tests:
- **Ground truth from the simulator:** learned p50 within ±10 min of the persona's true value; p95 contains ≥90% of held-out days.
- Similar-day search: for a market Tuesday, ≥4 of its top-5 similar days are Tuesdays.
- Cold start: with fewer than 7 days, Kettle **says "still learning"** and never alerts on routine.

Exit criteria: tests pass, and a CLI `kettle routine` prints a readable table of her day.

### Gate 4: Notice when the day breaks (Watch agent)
**One thing:** raise a Case only when it should be raised, with a reason path a family member understands.

Build:
- Every minute (virtual clock), one query: routines whose p95 has passed with no matching activity today, plus "still in bathroom" (door closed and no motion elsewhere for more than X min, X learned from history).
- **Day-similarity check before alerting:** if today so far looks like a known normal variant (e.g. similar to past market days), suppress or delay the alert.
- Paused homes never alert.
- `Case` with a `BECAUSE` path rendered as text: "Kettle used by 8:30 on 41 of the last 45 weekdays. Today: nothing since hallway motion at 23:10."
- **Baseline for comparison:** a fixed rule ("no motion by 10:00", "no kettle by 9:00").

Tests and metrics (`kettle bench watch`):
- On 60 simulated days with scripted incidents: detection latency per scenario, and false alerts per 14 normal days, for Kettle and for the baseline.
- Targets: **≤1 false alert per 14 days**, `kettle_skipped` detected within 30 min of p95, `bathroom_long` within the learned X + 5 min, `market_day` **no alert**.

Exit criteria: targets met on the simulator, results committed to `bench/watch-sim.json`, labelled SIMULATED.

### Gate 5: Act (check-in → escalation ladder → claim → resolve)
**One thing:** from an open Case to exactly one person at the door, or emergency services, with every step recorded.

Build:
- State machine: `OPEN → CHECKIN_SENT → (RESIDENT_OK → CLOSED) | NOTIFYING(rank k) → CLAIMED → RESOLVED(outcome)`. Timeouts come from config (check-in 10 min, each rung 10 min).
- **Ladder query:** people with `HAS_KEY`, `AVAILABLE` now, ordered by distance (point index) then priority.
- **Claim:** a transaction with a conditional write. The winner is stored; the loser gets "Brother is already going (claimed 08:52)".
- Channel interface: `send(person, message) -> delivery`, `await_reply(...)`.
  - Simulated channels (in-browser phones) always exist.
  - Real channels are chosen from your answers below (e.g. Telegram for family, a Home Assistant TTS announcement on a smart speaker with a voice/button reply for Mum).
- The outcome is recorded (`fine`, `fell`, `unwell`, `hospital`, `false alarm`) and fed back. A false alarm widens that routine's window.

Tests:
- State machine unit tests, including the resident replying late after escalation started.
- **Race:** 100 concurrent "I'm going" requests produce exactly 1 claim, every time.
- End to end on the simulator: `kettle_skipped` → check-in unanswered → rung 1 doesn't answer → rung 2 claims → resolved. The full timeline is in the store.
- Pause: no Case while paused, and the resident's "I'm fine" closes everything immediately.

Exit criteria: all pass. One real message actually reaches a real phone through the chosen real channel.

### Gate 6: Family screens and the resident screen (kettle-view, read-only live)
**One thing:** the people involved can see and act on the case, calmly and instantly, from a phone.

Screens (final look comes from your UX input):
1. **Home status** (family): "Mum's morning: normal so far", the last activity, and the source badge.
2. **Alert card:** the reason path in plain words, a small timeline of today vs a normal day, and the big **"I'm going"** button. After a claim, everyone sees "Brother is going · 08:52".
3. **Case timeline:** each step with times (check-in sent, who was notified, who claimed, outcome).
4. **Resident screen:** a tablet by the door or her phone. "I'm fine", "Pause (I'm away)", and what is shared.
5. **Judge/demo panel** (only in REPLAY/SIM): pick a scenario, set speed, and open two "family phones" side by side to try the race.

Also: the MCP endpoint on `kettle-view` (read-only): `home_status`, `open_cases`, `explain_case`, `routine`.

Tests:
- Playwright: two browser contexts both press "I'm going", one wins, and the other updates within 2 s.
- The view process is read-only: any attempt to write from the view fails, by design.
- Live follow: an event written by core appears in the view within 2 s.
- Accessibility basics: large text and contrast, works at 360 px wide.

Exit criteria: tests pass, and a non-technical family member uses it unaided in a 5-minute test.

### Gate 7: Real home run
**One thing:** real data from a real home, and one real incident handled end to end.

Do:
- Install the real devices (from your answers). Get consent, and set up the care circle with real phones.
- Run LIVE for **at least 14 days** (7 to learn + 7 to watch). Keep a simple paper diary of what actually happened each day, as ground truth.
- **One planned real incident:** on an agreed morning the resident doesn't use the kettle and doesn't answer the check-in. Real phones buzz, a real person claims and goes. Film it.
- Scrub and commit: the recorded events, the store and the incident Case.

Metrics (`kettle bench real`, headline numbers):
- False alerts in the 7 watch days: Kettle vs the fixed rule, on the same real events.
- Real incident: time from p95 to Case, Case to first notification, notification to claim.
- Diary agreement: activities detected vs diary.

Exit criteria:
- ≥14 real days recorded.
- The real incident is captured in the store and on video.
- Metrics committed to `bench/real.json` and labelled REAL.
- Kettle's false alerts are fewer than the baseline's. If they are not, go back to Gate 4 with the real data; do not hide the result.

### Gate 8: Judge-ready packaging
**One thing:** a judge clones the repo, runs one command, and sees Kettle work without asking anything.

Do:
- `kettle demo` (no Home Assistant) → REPLAY of the real recorded weeks at ×600 → reaches the **real recorded incident day** → the alert card, the reason path, the two family phones and the claim. The badge says REPLAY · real data.
- `kettle sim --scenario bathroom_long` for trying other cases (badge SIMULATED).
- CLI one-liners in the README against the committed store, e.g.:
  `relate --read-only -d data/home "MATCH (c:Case)-[:BECAUSE]->(r:Routine) RETURN c.reason, r.kind, r.p95"`
- README in the organisers' template: use case · how it uses Relate (mode: **directory**, why: live WAL follow by the read-only view, plus the `.rl` copy for inspection) · setup and run · where the data lives.
- Plus: `docs/DATA.md` (what's real, what's simulated, how it was scrubbed), `docs/CONSENT.md`, the benchmark results, and the honest comparison with Howz / Caru / Alarm.com Wellness / pendant alarms.
- Video, 2 minutes: problem with BMJ stat (15 s) → real home and devices (15 s) → the real incident on real phones (45 s) → why Relate: one writer, live view, claim transaction, the graph reason (30 s) → numbers (15 s).
- Devpost text, GitHub topics `relate` + `relate-neo4j-hackathon`, statement of tools and AI used.

Tests:
- **A fresh-clone test by someone else**, on a clean Windows machine and a clean Mac or Linux VM: from `git clone` to seeing the alert in **≤5 minutes**, with no questions. Time it.
- `pytest` all green in CI (GitHub Actions) with no Home Assistant and no keys.

Exit criteria: the fresh-clone test passes on both OSes, and everything in the organisers' checklist is ticked.

---

## Risks tracked across gates

| Risk | Gate where it's caught | Fallback |
|---|---|---|
| Live follow not usable from Python | 1 | View uses CLI follower, or core pushes server-sent events (documented) |
| Routine too irregular to learn | 3 (sim), 7 (real) | Add signals (phone unlock, front door), use weekday classes |
| Too many false alarms | 4, 7 | Day-similarity gate, wider windows from feedback |
| Check-in channel unreliable | 5 | Phone call/notification instead of speaker; never skip straight to family |
| Not enough real days before submission | 2 (start recording early) | Submit with the days you have; state the count honestly |
| Judges can't run it | 8 | `kettle demo` needs nothing but Python; CI proves it |

---

## Inputs I need from you

**Real-world setup**
1. **Whose home is the real run in** (your own, a grandparent's, a relative's)? Do they agree? What timezone and city? (City only, for the scrubbed fake address.)
2. **Devices:** do you already have Home Assistant or any smart plugs or sensors? Wi-Fi (Tuya/Sonoff/Shelly) or Zigbee (needs a USB dongle)? Is there a kettle, or is the morning ritual something else (tea flask, rice cooker, prayer-time lights, TV)? Kettle should follow *her* real ritual.
3. **The care circle for the demo:** how many people, who has a key, and roughly how far each lives (it can be fake for the committed data).

**Channels**
4. **Family notifications:** Telegram bot (free, easiest, real push), WhatsApp (via a paid API), SMS (paid), or a web push from the Kettle app?
5. **Check-in to the resident:** a smart speaker (Google/Alexa, through Home Assistant), an automatic phone call (paid), a notification on her phone, or a cheap tablet by the door with one big button?

**Frontend / UX**
6. **Framework:** plain HTML/JS (like your Missing Angle web/), or React/Svelte/Vue?
7. **Look and feel:** colours, typography, any reference apps you like. Should alerts feel calm (soft amber) or urgent (red)? I'd suggest calm by default and urgent only at the emergency rung.
8. **Language(s)** for messages and the resident screen: English only, or English + Bangla (or others)?
9. **Name and branding:** keep "Kettle"? A logo or mascot?
10. **Who opens the app most:** the worried daughter far away (status-first), or the brother nearby (action-first)? This decides the home screen.

**Optional**
11. An LLM for warmer wording of messages or a weekly summary? It's not needed for the core flow, and judges would need a key.
