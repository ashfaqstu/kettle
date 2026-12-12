# Changelog

## 2026-12-12: hackathon submission

### Product
- Mobile web app with one screen per person: Mum, Rahim (son, key), Nadia (neighbour, key), Sara (daughter, far away). Installable to the home screen.
- Family screens: **Today** (status, the reason, "I'm going"), **What happened** (case timeline), **Care circle** (key, distance, availability), **Settings** (sensors, when to check).
- Mum's screen: one big **I'm fine** button, plus "I'm going away" to pause, and a plain statement of what Kettle can see.
- `/try`: all four phones side by side, with scenario picker and the two-person race.
- `/sensor`: any phone or laptop camera becomes a room's motion sensor. Frames stay on the device; only "movement in <room> at <time>" is sent.
- Playful visual redesign: colour blocks with curved bottoms, round icon tiles, speech-bubble reasons, dark floating nav.

### Engine
- Learns per person from the last 28 days: morning window (weekday/weekend) and the longest quiet spell after each room.
- Watches every minute. Never alarms an empty home (door opened, no movement since). Never alerts with fewer than 7 days learned.
- Asks her first, then the nearest person with a key who is available now, then the next, then shows the emergency number.
- "I'm going" is a conditional write in one Relate transaction: exactly one claim under a 100-tap race.
- Live mode: Raspberry Pi GPIO (PIR, door reed), USB webcam (V4L2 on Linux), browser camera. `sensors.json` mixes cameras and GPIO. A Pi with `/dev/video0` goes live automatically.
- Learns each live home's own days after 7 complete days, read back from the Relate store.
- Family settings: check after 1 h / 30 min / 2 min; wait 1 or 10 min per step.
- Append-only store: every play is a `(:Run)`; nothing is deleted.

### Relate
- Directory store `data/home`, chosen so the CLI and `relate serve --read-only=live` (HTTP, MCP) follow the live WAL.
- Vector index on each real day's 24 h × room shape; `point.distance` for the ladder; temporal types throughout.
- Worked around a WAL-follow failure after `DETACH DELETE` (see `docs/RELATE-NOTES.md`).
- Store files marked binary in `.gitattributes`; git's line-ending conversion had corrupted them on clone.

### Evidence
- Benchmark on 464 real days of CASAS home hh113: 2.35 vs 8.48 alerts per 2 weeks; 79 vs 180 min after a bathroom visit (scripted cut); 175 vs 155 min when she doesn't get up (Kettle slower, reported).

### Docs and media
- README in the organisers' template; `docs/DATA.md`, `docs/RASPBERRY_PI.md`, `docs/RELATE-NOTES.md`, `docs/DEVPOST.md`.
- `video/kettle.mp4` (1:56) recorded from the real app, with footage slots; `docs/img/kettle-flow.gif`, `docs/img/kettle-relate.gif`.

### Tests
- 11 pytest tests (routine, cold start, empty home, bathroom stillness, family limit, live start after deadline, sensors.json, claim race, no-key claim, ladder order) + Playwright end-to-end screenshot run + README query check.

### Known gaps
- The care circle is fixed in code (`kettle/store.py`). A real family cannot yet enter their own people. See `docs/REVIEW.md`.
- The Pi GPIO and USB-webcam paths have not run on real hardware.
- GitHub Actions does not run: the account is locked for billing.
