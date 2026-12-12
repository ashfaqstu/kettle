# Devpost submission: Kettle

Copy each block into the matching Devpost field. Text in **[square brackets]** is for you to fill in or delete, and only if it is true.

---

## Project name
Kettle

## Elevator pitch (tagline, 200 characters max)
If Mum doesn't make her morning tea, someone who loves her knows. Kettle learns her day from simple sensors, asks her first, then sends exactly one person with a key.

## Image gallery (upload in this order, with these captions)

| File (in `docs/img/`) | Caption |
|---|---|
| `kettle-flow.gif` | The whole morning in 30 seconds: Mum is asked, the neighbour is asked, two people tap "I'm going", one goes |
| `kettle-relate.gif` | End to end with "Inside Relate": the live Cypher behind each step |
| `home.png` | Who's using Kettle? Mum, her son, the neighbour and her daughter each have their own screen |
| `app-today.png` | Rahim's screen: Mum's morning is normal, kitchen at 07:03, usually around 07:10 |
| `2-asking-mum-first.png` | Something is unusual: Kettle asks Mum first |
| `3-asking-nearest-with-key.png` | No answer: Kettle asks the nearest person with a key, with the reason |
| `4-one-person-is-going.png` | One tap, one person: everyone sees Rahim is on the way |
| `6-mum-says-she-is-fine.png` | Mum taps "I'm fine" and nobody is bothered |
| `app-timeline.png` | What happened, minute by minute, from the Relate store |
| `app-circle.png` | The care circle in the order Kettle asks: key, distance, availability |
| `sensor.png` | Any old phone or laptop becomes a motion sensor. Frames never leave the device |
| `5-resolved.png` | Rahim arrives: "She's fine". The case closes |
| **[a photo of your Pi + webcam in the kitchen, if you set it up]** | Kettle on a Raspberry Pi with a USB webcam as a motion sensor |

---

## About the project (paste into the story field)

Kettle lets an older person who lives alone get help **without pressing anything**, and lets the family stop guessing.

It learns the shape of her normal day from simple home sensors: which room has movement, and when the front door opens. When today breaks that shape, Kettle **asks her first** ("Good morning, are you all right?"). If she doesn't answer, it asks **the nearest person who has a key and is available right now**, then the next. When someone taps **"I'm going"**, everyone else instantly sees who is on the way, and **exactly one person goes**. Every alert explains itself from her own history, in plain words.

- **Source code (MIT):** https://github.com/ashfaqstu/kettle
- **Runs anywhere:** a laptop, a Raspberry Pi with a USB webcam or PIR sensors, or any spare phone or laptop turned into a room sensor at `/sensor`.
- **Built on:** Relate by Neo4j (embedded graph database, directory store), Python, FastAPI.
- **Evaluated on:** 464 real days of one older adult living alone (CASAS, Washington State University, CC BY 4.0).

## The fall nobody hears

In a study of people over 90 in Cambridge, 80% of those who fell could not get up again, and 30% lay on the floor for an hour or more. **Of those who were alone when they fell, 80% did not use their alarm** ([Fleming & Brayne, BMJ 2008](https://www.bmj.com/content/337/bmj.a2227)). The pendant was in a drawer, on the bedside table, or they didn't want to "make a fuss".

The person isn't the only one hurting. Picture the daughter two cities away. She rings every morning at 8. When nobody answers, she spends the next hour deciding whether to panic. She phones her brother, who is at work. She phones the neighbour, whose number she isn't sure of. Either two people drive over, or nobody does.

Kettle is built for both of them: the mother who won't press a button, and the family who can't be there every morning.

## Inspiration

Four findings shaped what we built.

- **The audience is large and growing.** 26% of US adults 65+ lived alone in 2023 ([Pew Research, 2025](https://www.pewresearch.org/short-reads/2025/12/04/a-smaller-share-of-older-us-adults-live-alone-today-than-in-1990/)), about 15 million people.
- **Falls are common and serious.** More than 1 in 4 people 65+ fall each year, over 14 million in the US, and about 3 million are treated in emergency departments ([CDC](https://www.cdc.gov/steadi/about/index.html)).
- **The button is not the answer.** The BMJ cohort above shows that the people most at risk are the least likely to press it.
- **Fixed rules cry wolf.** Simple monitors use rules like "no motion by 10:00" or "3 hours without motion". On a real older adult's home, that fixed rule raised an alarm on 250 of 464 ordinary days. Families switch those systems off.

So the gap isn't another sensor. It's a system that knows **what normal looks like for this one person**, explains why today is different, and gets **the right person** there without a phone-tree panic.

## What it does

From the family's side, Kettle is a calm app on their phones. Behind it, four workflows share one Relate graph.

1. **Sense.** Motion per room and the front door, from a Raspberry Pi (USB webcam or PIR on GPIO), a spare phone or laptop camera at `/sensor`, or, with no sensors, a real recorded home. The camera is only a motion detector: tiny frames are compared in memory and thrown away, and only "movement in the kitchen at 10:42" is stored.
2. **Learn.** From her last 28 days, Kettle learns two things:
   - when her morning usually starts, separately for weekdays and weekends;
   - the longest she ever stays still after each room. Two hours after the living room is normal; 16 minutes after the bathroom is a lot.
3. **Watch.** Every minute, one question: has something that always happens by now not happened, or has she been still longer than she ever is after that room? If the front door opened and nobody has moved since, she has gone out, and Kettle never raises the alarm over an empty home.
4. **Ask her first.** Her screen says *"Good morning. Are you all right?"* One tap on **I'm fine** closes everything, and nobody is bothered.
5. **Then the nearest person with a key.** One Cypher query finds who has a key, who is available at this minute of the day, and who is closest. It asks them in that order, with the reason on their screen.
6. **Exactly one goes.** "I'm going" is a conditional write inside a Relate transaction. If two people tap at the same moment, one wins and the other is told who is already going.
7. **Close the loop.** The person who went taps "She's fine" or "She needs help". If nobody with a key answers, every phone shows the emergency number.
8. **She stays in control.** "I'm going away" pauses Kettle. Her screen says exactly what Kettle can and cannot see.

## A real day, minute by minute

This run uses **real recorded sensor data** from an older adult living alone (CASAS home hh113, Friday 2 March 2012). For the "she doesn't get up" case, every event after 06:00 is removed, and the app labels that on every screen. Nothing else is invented. The people in the care circle are made up.

- **05:47** Her last movement: the living room.
- **07:10** Her usual kitchen time on weekdays. On 20 of the last 20 weekdays she was in the kitchen by 07:33.
- **07:54** Later than any weekday in four weeks, plus a margin. Kettle opens a case and **asks Mum first**.
- **08:04** No answer in 10 minutes. Kettle asks **Nadia**, the neighbour upstairs, 39 m away, available from 07:00, with a key. Rahim, the son 1.5 km away, is next.
- **08:04** Rahim taps **I'm going**. Nadia's tap a moment later is told *"Rahim is already going."* Exactly one `CLAIMED` relationship exists in the store.
- Rahim arrives and taps **She's fine**. The case closes with every step stored as a relationship.

**Second case, same day:** after a bathroom visit at **10:05** there is no more movement (real data, scripted cut). In the previous 28 days, the longest she ever stayed still after the bathroom was **16 minutes**. Kettle opens a case at **10:51**, and Mum taps **I'm fine**.

Both runs are committed in the repo's Relate store (`data/home`). Any judge can query them with the `relate` CLI.

**[ONLY IF YOU DID IT: "A live morning at home". Describe your Pi + webcam run with its real times, e.g. "07:42 the webcam saw the kitchen…". Add the photo.]**

## Results on a real home

We ran Kettle on **464 real days** of one older adult living alone. Each day was judged by a routine learned only from the 28 days before it. The comparison was a fixed rule of the kind simple monitors use: *no motion by 10:00, or 3 hours without motion between 08:00 and 21:00*.

| | Kettle | Fixed rule |
|---|---|---|
| **Real ordinary days:** alerts per 2 weeks | **2.35** | 8.48 |
| Real ordinary days: days with any alert (of 464) | **72** | 250 |
| **Scripted** "nothing after a daytime bathroom visit" (462 cases): median minutes to alert | **79** | 180 |
| Scripted "nothing after 06:00" (402 cases): median minutes to alert | 175 | **155** |

- **3.6× fewer false alarms** on ordinary days.
- **Stillness after the bathroom is noticed 101 minutes sooner**, because for her 16 quiet minutes there is unusual.
- **We publish the case where Kettle is slower.** When she doesn't get up at all, Kettle waits past her own latest usual morning, while the fixed rule's 3-hour timer can fire earlier.
- There is no record of real emergencies in this home, so every alert on an ordinary day counts as false.

Anyone can reproduce the numbers: `python -m kettle setup --full && python -m kettle bench`.

## How we built it

Kettle has four layers, each doing one job: **sensors** produce events, **Relate** holds the home's connected context, the **engine** watches and acts, and the **app** puts it in people's hands.

### Relate by Neo4j: the home's memory and the source of truth

Relate is embedded in Kettle, and it runs the same on a laptop and on a Raspberry Pi.

**Mode: directory store (`data/home/`).** We chose it because a directory store's WAL can be **followed live by other processes**. While Kettle writes, the `relate` CLI, or `relate serve --read-only=live` over HTTP and MCP, sees every new event, case and claim as it commits, and can never write. A dashboard or an AI assistant can ask *"is Mum OK, and who is going?"* without any risk to the store.

**What the graph models:**

```
(:Home)-[:HAS_ROOM]->(:Room)<-[:IN]-(:Event)<-[:SAW]-(:Run)
(:Day {kitchen_min, wake_min, shape: vector})-[:OF]->(:Home)
(:Home)-[:HAS_ROUTINE]->(:Routine:Morning | :Routine:Stillness)-[:LEARNED_FROM]->(:Day)
(:Person)-[:HAS_KEY]->(:Home)   (:Person)-[:AVAILABLE {from_min, to_min}]->(:Home)   Person.at: point
(:Run)-[:RAISED]->(:Case)-[:BECAUSE]->(:Routine)
(:Case)-[:STEP {n, kind, at}]->(:Person)    (:Person)-[:CLAIMED]->(:Case)    (:Case)-[:RESOLVED]->(:Person)
```

| Relate feature | What it does in Kettle |
|---|---|
| Graph patterns | The ladder: people with a key, available at this minute, ordered by distance, in one query |
| **Transactions** | "I'm going" is a conditional write. 100 simultaneous taps give exactly one claim (tested) |
| `point.distance` | The nearest person with a key |
| Temporal types | Event times, availability windows, case steps |
| Vector index + `SEARCH` | Each real day's 24 h × room shape, to find her most similar past days |
| `--read-only=live` | Live followers: CLI, HTTP Query API and MCP, all read-only, on the same store |
| WAL + Parquet checkpoints | Nothing is lost on a power cut; the committed store is the one the app uses |
| Append-only design | Nothing is ever deleted. What happened to Mum is never rewritten |

**Every alert has a path.** A case points to the routine it broke (`BECAUSE`), that routine points to the 28 days it was learned from (`LEARNED_FROM`), and each step points to the person asked. "Why did Kettle wake me?" is a graph walk, not a log search.

### The alert rules: learned per person, explained in plain words

| Rule | What it checks | Value | Learned from |
|---|---|---|---|
| **Morning** | No kitchen activity after her usual morning | her 95th-percentile kitchen time + 25 min, never before 07:30 | the last 28 days, weekday and weekend separately |
| **Stillness** | No movement for longer than she ever stays still after **this room** | her longest daily quiet spell after that room × 1.1 + 10 min, never under 45 min | the last 28 days, per room |
| **Away** | Door opened and no movement since | never alarm an empty home | live |
| **Learning** | Fewer than 7 days of history | never alert on a routine it doesn't know | |
| **Family limit** (optional) | Check sooner after a fixed quiet spell (1 h, 30 min) | set in Settings | the family |

Every alert says why. For example: *"No kitchen activity yet. On 20 of the last 20 weekdays she was in the kitchen by 07:33 (usually around 07:10). Last movement: living room at 05:47."*

### Sensors: whatever the home has

| Sensor | How | What reaches Kettle |
|---|---|---|
| Raspberry Pi + USB webcam | `sensors.json`, or auto-detected at `/dev/video0` | "movement in the kitchen" at most every 8 s |
| Raspberry Pi + PIR / door reed | GPIO via gpiozero, listed in `sensors.json` | motion per room, front door opened |
| Any phone or laptop | open `/sensor`, pick the room | motion worked out on the device, frames discarded |
| No sensors yet | the real CASAS home | the recorded events, labelled as such |

Until a home has 7 complete days of its own, Kettle uses a starter routine learned from the CASAS home. After that it learns from the home's own days, read back from Relate.

### The app

A mobile web app, installable to the home screen, with one screen per person:
- **Mum's** calm screen with one big **I'm fine** button;
- the **family's** screens: Today (status, the reason, I'm going), What happened (the case timeline from the store), Care circle (key, distance, availability) and Settings (sensors, when to check).

## Safety and dignity by design

- **She agrees, and she is in control.** She can pause Kettle when she goes away, and her screen says exactly what it notices.
- **No cameras recording, no microphones, no location.** A webcam is used only as a motion detector; frames never leave memory.
- **Local first.** The graph lives on the Pi or laptop in her home, with no cloud account.
- **Readers can't write.** Dashboards and assistants follow the store with `--read-only=live`.
- **Nothing is deleted.** Every event, case and claim is append-only.
- **Not a medical device.** Kettle doesn't detect falls; it notices when a day stops looking like hers, and it gets a person there.

## Before and after

| | Before Kettle | With Kettle |
|---|---|---|
| She falls | Waits for someone to notice; 80% of people alone never press the pendant | Her day stops looking like hers; Kettle notices from her own routine |
| First contact | The daughter rings at 8 and gets no answer | Kettle asks **her** first; "I'm fine" ends it |
| Who goes | A phone tree: whoever picks up, sometimes two people, sometimes nobody | The nearest person with a key who is available now, then the next; **exactly one** goes |
| Why | "Something feels wrong" | "On 20 of the last 20 weekdays she was in the kitchen by 07:33" |
| False alarms | A fixed rule: 8.48 per 2 weeks on a real home | Kettle: 2.35 per 2 weeks on the same days |
| Afterwards | Nothing written down | Every step is a relationship in Relate, queryable live |

## Challenges we ran into

- **Our first stillness model cried wolf 13.5 times per fortnight.** It used the 99th percentile of gaps between sensor events, which are seconds apart. Switching to *her longest quiet spell per room per day* brought it down to 2.35, below the fixed rule's 8.48.
- **We found a Relate WAL-follow issue.** After `DETACH DELETE` plus new `CREATE`s, a live read-only follower failed to open the store ("cannot create relationship on missing node"). We moved to an append-only design, which suits the problem better anyway, and documented it in `docs/RELATE-NOTES.md`.
- **Git corrupted our Relate store** by converting line endings in its lock and manifest files. Marking `data/**` as binary fixed it, and a fresh-clone test now guards it.
- **Thread affinity.** Relate connections belong to one thread, so all database work runs on one dedicated Relate thread inside the single writer process.

## Accomplishments that we're proud of

- **3.6× fewer false alarms than a fixed rule** on 464 real days, and **101 minutes sooner** after a bathroom visit.
- **Exactly-once claims under a 100-tap race**, enforced by one Relate transaction.
- **Every alert explains itself** from her own history, and every case is a path you can query.
- **It runs anywhere** with nothing to sign up for: laptop, Raspberry Pi, or an old phone as a sensor.
- **Honest results:** the case where Kettle is slower is in the table.

## What we learned

- "Normal" has to be **per person and per room**. A single threshold for everyone is the reason families switch monitors off.
- **Asking her first** changes everything. Most unusual mornings are just unusual mornings.
- An embedded graph is a good fit for a home. The routine, the people with keys and the case history are all connected, and they have to stay in her house.

## What's next for Kettle

- **Multi-home evaluation** across every single-resident older adult in the CASAS dataset (about 25 homes).
- **Similar-day check:** use the vector index to hold an alert when today matches one of her past normal-but-unusual days (a market day, a visitor).
- **Native push** and a **Home Assistant** source.
- A **weekly "how was Mum"** summary from the same graph.

## Why Kettle deserves to win

| Criterion | Kettle |
|---|---|
| **Relate and connected context** | The ladder, the claim, the reason path and the routine's evidence are all relationships. The directory store is chosen for live read-only followers (CLI, HTTP, MCP) |
| **Functionality** | The whole flow works: sense → learn → watch → ask her → ask the nearest with a key → one claim → resolve. Tests cover the race, the empty home, cold start and the ladder order |
| **Usefulness** | A named problem with hard evidence (BMJ, CDC, Pew), a named user (the person living alone and her family), and measured results on a real home |
| **Documentation** | README in the organisers' template, one-command start, CLI queries that run against the committed store, a Pi guide |
| **Creativity** | The first entry that turns a quiet home into a care circle that acts, with "ask her first" and "exactly one person goes" |

## What makes Kettle different

- **It acts, not just alerts.** Most monitors send one alarm to one person. Kettle runs the whole morning: her first, then the right person, then exactly one.
- **It's her normal, not a rule.** Thresholds are learned from her own days, per room.
- **It explains itself.** Every alert carries its reason from her history.
- **It's local and dignified.** No recording, no cloud, she can pause it.

## Research behind Kettle

- Fleming J, Brayne C. *Inability to get up after falling, subsequent time on floor, and summoning help: prospective cohort study in people over 90.* BMJ 2008;337:a2227.
- CDC STEADI: older adult fall facts.
- Pew Research Center (2025): share of older US adults living alone.
- CASAS smart home datasets, Washington State University (Zenodo 15708568, CC BY 4.0); Cook et al., *CASAS: A smart home in a box*, IEEE Computer 2013.

## Built with
relate, neo4j, cypher, python, fastapi, uvicorn, raspberry-pi, opencv, gpiozero, javascript, html, css, casas-dataset

## Try it out
- GitHub: https://github.com/ashfaqstu/kettle
- **[Video link: upload `video/kettle.mp4` after adding your footage]**

---

## Statement of Relate capabilities, third-party tools and AI tools (required by the rules)

- **Relate capabilities used:** embedded Python API (`relate-db` 1.6.0), directory store (WAL + Parquet checkpoints), transactions, vector index and `SEARCH`, `point.distance`, temporal types, CLI `--read-only=live`, `relate serve` (HTTP Query API v2, MCP).
- **Third-party tools:** FastAPI, uvicorn, OpenCV (camera as motion detector), gpiozero (Raspberry Pi GPIO), pytest, Playwright (screenshots).
- **Data:** CASAS (Washington State University), CC BY 4.0.
- **AI tools:** Kiro (AI coding assistant) was used during development for research, code and documentation. **No AI model runs inside Kettle**, and judges need no API key.
