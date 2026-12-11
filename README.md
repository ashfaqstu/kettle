# Kettle

**If Mum doesn't make her morning tea, someone who loves her knows within minutes, and she never has to press a button.**

Kettle learns the shape of an older person's normal day from simple home sensors (motion per room, the front door). When today breaks that shape, it **asks her first**, then asks **the nearest person who has a key and is available now**, and makes sure **exactly one person goes**. Every alert says why, in plain words, from her own history.

![The case on four phones: Mum, her son, the neighbour, the daughter far away](docs/img/4-one-person-is-going.png)

<p><img src="docs/img/app-today.png" width="23%"> <img src="docs/img/app-timeline.png" width="23%"> <img src="docs/img/app-circle.png" width="23%"> <img src="docs/img/sensor.png" width="23%"></p>

## Use case

- **26%** of US adults 65+ live alone ([Pew Research, 2025](https://www.pewresearch.org/short-reads/2025/12/04/a-smaller-share-of-older-us-adults-live-alone-today-than-in-1990/)).
- **More than 1 in 4** people 65+ fall each year ([CDC](https://www.cdc.gov/steadi/about/index.html)).
- **The alarm button doesn't save them.** In a cohort of people over 90, 30% of fallers lay on the floor for an hour or more, and **80% of those who were alone when they fell did not use their alarm** ([Fleming & Brayne, BMJ 2008](https://www.bmj.com/content/337/bmj.a2227)).
- **The family's side:** a daughter far away rings every morning and panics when there's no answer. She phones around, and then either two people drive over or nobody does.

**Who benefits:** the person living alone (help comes without her doing anything, and she can say "I'm fine" or pause it), and the family and neighbours who share the worry.

**Which relationships matter:**
- her day → the routine learned from her own past days → why today is different
- her home → the people with a key → how near they are → when they're available
- the case → who was asked → who claimed it

## How it uses Relate

- **Mode: directory** (`data/home/`).
- **Why this mode:** a directory store's WAL can be followed live by other processes. While Kettle writes, the `relate` CLI or `relate serve --read-only=live` (HTTP, MCP) see each new event, case and claim as it commits, and can never write. A single `.rl` file is one `relate clone data/home data/home.rl` away if you want one file to inspect.
- **One writer process** (`kettle.server` → `kettle.engine`). All Relate calls run on one dedicated thread, because connections are thread-affine.
- **What the graph models:**

```
(:Home)-[:PLAYED]->(:Run {scenario, badge, day})-[:SAW]->(:Event {at, value})-[:IN]->(:Room)   append-only
(:Run)-[:RAISED]->(:Case)
(:Day {date, kitchen_min, wake_min, out_minutes, shape: vector})-[:OF]->(:Home)   246 real days
(:Day)-[:ALERTED {by: 'kettle'|'fixed', kind, at, reason}]->(:Home)   benchmark alerts per real day
(:Home)-[:HAS_ROUTINE]->(:Routine:Morning {wclass, p50, p95, latest, deadline, n})
(:Home)-[:HAS_ROUTINE]->(:Routine:Stillness {room, p50, max, threshold, n})
(:Routine)-[:LEARNED_FROM]->(:Day)                                    the 28 days it was learned from
(:Person)-[:HAS_KEY]->(:Home), (:Person)-[:AVAILABLE {from_min, to_min}]->(:Home), Person.at: point
(:Person)-[:CARES_FOR]->(:Person {id: 'mum'})
(:Case {state, reason, source})-[:ABOUT]->(:Home), (:Case)-[:BECAUSE]->(:Routine)
(:Case)-[:STEP {n, kind, at}]->(:Person)                              check-in, then each person asked
(:Person)-[:CLAIMED {at}]->(:Case), (:Case)-[:RESOLVED {at, outcome}]->(:Person)
```

**Relate features doing real work:**

| Feature | What it does in Kettle |
|---|---|
| Graph patterns | The ladder: `(p:Person)-[:HAS_KEY]->(h)<-[a:AVAILABLE]-(p)` filtered by the minute of the day, ordered by `point.distance(p.at, h.at)` |
| **Transactions** | **"I'm going" is a conditional write in one transaction**: `WHERE c.state IN [...] SET c.state='CLAIMED' CREATE (p)-[:CLAIMED]->(c)`. 100 simultaneous taps give exactly 1 claim (tested) |
| Point index / `point.distance` | Nearest person with a key |
| Temporal types | `localdatetime` on events and steps; minute-of-day availability windows |
| Vector index | Each real day's 24 h × room shape is a `vector(...)` with a vector index, so you can ask which past days were most like a given day |
| `--read-only=live` follow | The CLI or `relate serve` follow the live store from another process: dashboards, an agent over MCP |
| Persistence | WAL + Parquet checkpoints. The committed store is the same one the app uses |

## Setup and run

**Prerequisites:** Python 3.11+. There is no API key and no account, and nothing leaves the house.

```bash
git clone https://github.com/ashfaqstu/kettle && cd kettle
# Windows: double-click "Start Kettle.cmd"      macOS/Linux: ./start.sh
# or by hand:
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt      # macOS/Linux: .venv/bin/python
.venv/Scripts/python -m kettle start --lan
```

Open **http://127.0.0.1:8780** and pick who you are: **Mum** (her calm screen), **Rahim** (son, has a key), **Nadia** (neighbour, has a key) or **Sara** (daughter far away). With `--lan`, each family member opens their own screen on their phone over the same Wi-Fi, for example `http://<computer>:8780/phone/rahim`, and can add it to the home screen.

### Three ways to give Kettle its senses

| | How | What Kettle sees |
|---|---|---|
| **Raspberry Pi** | PIR motion sensors and a door reed switch on GPIO, listed in `sensors.json`. Kettle detects the Pi at start-up and goes live by itself. See [docs/RASPBERRY_PI.md](docs/RASPBERRY_PI.md) | motion per room, front door |
| **Any phone or laptop** | Open **`/sensor`** on it, pick the room, press *Start sensing*. Its camera becomes a motion sensor: frames are compared on the device and thrown away, and only "movement in the kitchen at 10:42" reaches Kettle | motion in that room |
| **No sensors yet** | Kettle opens with a **real home from the CASAS study** (one older adult living alone, Washington State University). You can watch an ordinary morning, a morning she doesn't get up, and a long stillness after the bathroom | the recorded sensors of that home |

The badge on every screen always says which one is running.

**Try a real alert in 3 minutes (live):**
1. On a laptop, open `/sensor`, choose *Kitchen*, and press *Start sensing*. Wave at the camera, and Rahim's screen shows *Kitchen at 10:42*.
2. In Rahim's **Settings**, set *When to check on Mum* to **2 min** and *Wait 1 min per step*.
3. Leave the kitchen. After 2 quiet minutes:
   - Mum's screen asks *"Are you all right?"*.
   - A minute later Nadia and then Rahim are asked, with the reason.
   - One of them taps **I'm going**. Everyone else sees who is on the way.

**Try the recorded home:** open **/try** to see all four phones side by side. Pick *She doesn't get up* and press Play. This is a real day with everything after 06:00 removed, and it is labelled as such. Then press *Both press "I'm going"*: exactly one claim wins.

**Explore the store with the Relate CLI** ([install](https://relatedb.ai/docs/get-started/install)). It works while Kettle is running:

```bash
# Her learned routine and the 28 real days it was learned from
relate --read-only=live -d data/home "MATCH (r:Routine)-[:LEARNED_FROM]->(d:Day) RETURN labels(r)[1] AS kind, coalesce(r.wclass, r.room) AS for, r.deadline AS deadline_min, r.threshold AS still_limit_min, count(d) AS days"

# Who would be asked at 08:00, nearest first
relate --read-only=live -d data/home "MATCH (h:Home)<-[:HAS_KEY]-(p:Person)-[a:AVAILABLE]->(h) WHERE a.from_min <= 480 < a.to_min RETURN p.name, p.role, toInteger(point.distance(p.at, h.at)) AS metres ORDER BY metres"

# Every case, why it opened, who was asked, who went
relate --read-only=live -d data/home "MATCH (c:Case)-[:BECAUSE]->(r:Routine) OPTIONAL MATCH (c)-[s:STEP]->(p:Person) OPTIONAL MATCH (w:Person)-[:CLAIMED]->(c) RETURN c.opened_at, c.state, labels(r)[1] AS because, collect(p.name) AS asked, w.name AS went"

# Real days on which the fixed rule raised an alarm but Kettle did not
relate --read-only=live -d data/home "MATCH (d:Day)-[f:ALERTED {by:'fixed'}]->(h) WHERE NOT (d)-[:ALERTED {by:'kettle'}]->(h) RETURN count(DISTINCT d) AS days"

# The 5 real days whose shape is closest to 1 Mar 2012 (vector index)
relate --read-only=live -d data/home "MATCH (x:Day {date: date('2012-03-01')}) MATCH (d:Day) SEARCH d IN (VECTOR INDEX day_shape FOR x.shape LIMIT 6) SCORE AS s RETURN d.date, d.kitchen_min, s ORDER BY s DESC"
```

**MCP for an agent** (read-only, live): `relate serve --database data/home --read-only=live --mcp 7475`. Then ask your assistant *"is Mum OK, and who is going?"*.

**Tests:** `python -m pytest -q` (routine learning, cold start never alerts, an empty home never alarms, stillness after the bathroom, the 100-tap claim race, no claim without a key, the ladder order). End-to-end with screenshots: `python tests/shots.py` while the demo runs.

## Results on a real home

**The data:** CASAS home `hh113`, one older adult living alone, 492 complete days. Each day is judged by a routine learned from the 28 days before it, giving **464 evaluated days**.

**The comparison:** a fixed rule of the kind simple monitors use: *no motion by 10:00, or 3 hours without motion between 08:00 and 21:00*. Reproduce with `python -m kettle setup --full && python -m kettle bench`.

| | Kettle | Fixed rule |
|---|---|---|
| **REAL ordinary days:** alerts per 14 days | **2.35** | 8.48 |
| REAL ordinary days: days with any alert (of 464) | **72** | 250 |
| **SCRIPTED** "nothing after a daytime bathroom visit" (462 cases): median minutes to alert | **79** | 180 |
| SCRIPTED "nothing after 06:00" (402 cases): median minutes to alert | 175 | **155** |

- Kettle raises **3.6× fewer alarms on ordinary days** and notices **stillness after the bathroom 101 minutes sooner**, because it knows that *for her* 16 quiet minutes after the bathroom is a lot, while 2 hours in the living room is normal.
- It is **slower** when she doesn't get up at all. It waits past her own latest usual morning, while the fixed rule's 3-hour stillness timer can fire earlier.
- With no record of real emergencies in this home, every alert on an ordinary day is counted as false.

## Where the data lives

- `data/home/`: the Relate store (directory mode: `nodes/`, `relationships/` Parquet shards, `wal/`, `manifest.json`).
- `data/replay/hh113_demo_window.csv.gz`: 31 real days copied unchanged from CASAS. These are the replay source.
- `bench/results.json`, `bench/per_day.json`: the benchmark output.
- What is real, scripted or made up: [docs/DATA.md](docs/DATA.md).
- What we verified about Relate, and the one WAL-follow issue we worked around: [docs/RELATE-NOTES.md](docs/RELATE-NOTES.md).

## Honest limits

- **The first week uses a starter routine.** Until a home has 7 complete days of its own, Kettle judges it with the routine of the CASAS home. After that it learns from the home's own days, read back from the Relate store.
- **The GPIO sensor path** (gpiozero) is written for a Raspberry Pi with PIR and reed sensors. The camera-as-sensor path (`/sensor`) and the recorded home are what the tests exercise.
- **Notifications are web notifications** from the installed web app, not native app-store push.
- **A phone's camera needs HTTPS** in the browser, so use a laptop's camera on `localhost` or a Pi with PIR sensors, or open `/sensor` through an HTTPS tunnel.
- **Not a medical device.** Kettle doesn't detect falls; it notices when a day stops looking like hers.
- **Commercial products** in this space exist: Howz, Caru, Alarm.com Wellness, Vayyar, pendant alarms. Kettle's difference: local-first, explains every alert from her own history, and the care-circle ladder with a transactional claim so exactly one person goes.

## Built with

- Relate 1.6.0 (Python `relate-db`, CLI), FastAPI, uvicorn, plain HTML/CSS/JS. No LLM at runtime, so judges need no API key.
- Data: CASAS (WSU), CC BY 4.0, [Zenodo 15708568](https://zenodo.org/records/15708568).
- AI tools used during development: Kiro (AI coding assistant) helped with research, code and docs.

License: MIT (code). Data: CC BY 4.0, see [docs/DATA.md](docs/DATA.md).
