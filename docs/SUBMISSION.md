# Devpost submission kit

## Title
Kettle

## Tagline (≤ 200 chars)
If Mum doesn't make her morning tea, someone who loves her knows within minutes, and she never has to press a button.

## Description: paste into "About the project"

### Inspiration
80% of people over 90 who fell while alone never pressed their alarm, and 30% of fallers lay on the floor for an hour or more (Fleming & Brayne, BMJ 2008). The pendant was in a drawer, or they didn't want to make a fuss. Meanwhile their families phone every morning and panic when nobody answers. Then two of them drive over, or nobody does.

### What it does
Kettle learns the shape of one person's normal day from simple sensors: motion per room and the front door. No cameras, no microphones, nothing to wear. When today breaks that shape, it:
1. **asks her first** ("Good morning, are you all right?"). If she taps "I'm fine", nobody is bothered;
2. asks **the nearest person who has a key and is available right now**, then the next;
3. lets **exactly one person** claim the case with "I'm going". Everyone else sees who is on the way;
4. records the outcome.

Every alert explains itself from her own history. For example: *"No kitchen activity yet. On 20 of the last 20 weekdays she was in the kitchen by 07:33."* Or: *"No movement for 45 minutes since the bathroom. In the last 28 days the longest she ever stayed still after the bathroom was 16 minutes."*

### Real data, real numbers
We ran Kettle on a real older adult living alone (CASAS home hh113, Washington State University, CC BY 4.0). That gave 464 evaluated days, each judged by a routine learned from the 28 days before it. We compared it with a fixed rule (no motion by 10:00, or 3 h still):
- **Ordinary real days:** 2.35 alerts per 2 weeks vs 8.48 for the fixed rule (3.6× fewer). That is 72 days with any alert vs 250.
- **Scripted "nothing after a daytime bathroom visit"** (real days cut short, 462 cases): alert after a median **79 min** vs 180 min.
- **Scripted "she doesn't get up"** (402 cases): Kettle is slower, 175 vs 155 min, because it waits past her own latest usual morning. We report that.

### How we built it, and how it uses Relate
- One Relate **directory** store (`data/home`). Kettle is the single writer.
- The graph holds:
  - her home, rooms and 246 real days, each with a **vector** of the day's 24 h × room shape (vector index);
  - the **routines** learned from those days (`LEARNED_FROM` edges);
  - the care circle: `HAS_KEY`, `AVAILABLE` windows, and **points** for distance;
  - every run, event, case, step and claim, **append-only**.
- **The ladder is one Cypher query:** people with a key, available at this minute, ordered by `point.distance`.
- **"I'm going" is a conditional write inside a transaction.** 100 simultaneous taps → exactly 1 claim (tested).
- **We chose directory mode for the live WAL.** `relate --read-only=live` and `relate serve --read-only=live --mcp` follow the store from another process while Kettle writes. So a dashboard or an AI agent can ask "is Mum OK, who is going?" and can never write.
- Python (`relate-db` 1.6.0), FastAPI, plain HTML/CSS/JS. **No LLM at runtime**, so judges need no key.

### Challenges
- The first stillness model (99th percentile of gaps) cried wolf 13.5 times per fortnight. Using **her longest quiet spell per room per day** over 4 weeks brought it to 2.35.
- We found a Relate WAL-follow issue after `DETACH DELETE`. We switched to an append-only design, which suits the problem anyway (see docs/RELATE-NOTES.md).

### What's next
A Home Assistant source to run it live in a real home (the engine already consumes a plain `Event(at, room, value)` stream), native push notifications, and a weekly "how was Mum" summary from the same graph.

### Built with
relate, neo4j, cypher, python, fastapi, javascript, casas-dataset

## Required statement: capabilities, third-party tools, AI tools
- **Relate capabilities used:** directory store (WAL + Parquet), Python embedded API, transactions, vector index + `SEARCH`, `point.distance`, temporal types, CLI `--read-only=live`, `relate serve` (HTTP Query API, MCP).
- **Third-party:** FastAPI, uvicorn, pytest. Data: CASAS (WSU), Zenodo 15708568, CC BY 4.0.
- **AI tools:** Kiro (AI coding assistant) was used during development for research, code and documentation. No AI model runs inside Kettle.

## Video script (≤ 2 min)

Record the screen at http://127.0.0.1:8780. Speed slider at about 4 for the ordinary part.

| Time | Screen | Say |
|---|---|---|
| 0:00-0:15 | Title, then the four phones | "Eighty percent of people over ninety who fell while alone never pressed their alarm. Kettle is for the person living alone, and for the family who worry." |
| 0:15-0:30 | "An ordinary real morning", kitchen appears | "This is a real woman's real day, from a public research dataset. Kettle learned her routine from the 28 days before. She's in the kitchen at seven. Nothing happens. That is the point." |
| 0:30-0:55 | Choose "She doesn't get up", Play. Mum's phone asks | "Same real day, but we remove everything after 6 am. The badge says scripted. By 07:54 she's later than any weekday in a month. Kettle asks her first." |
| 0:55-1:15 | Nadia and Rahim get asked; point at the reason text | "No answer. It asks the neighbour, who is closest and has a key, then her son. Every phone says why, from her own history." |
| 1:15-1:35 | Press "Race: both press I'm going" | "Two people tap at the same moment. One Relate transaction: exactly one wins, and everyone sees who is going." |
| 1:35-1:50 | Terminal: `relate --read-only=live -d data/home "MATCH (c:Case)…"` | "The store is a Relate directory. Any process can follow the live WAL read-only: here the CLI, or an agent over MCP." |
| 1:50-2:00 | README results table | "On 464 real days: 3.6 times fewer false alarms than a fixed rule, and it notices stillness after the bathroom 101 minutes sooner." |

## Before you press Submit
- [ ] Repo is public, and the topics `relate` and `relate-neo4j-hackathon` are added (gear icon next to About)
- [ ] Video uploaded (YouTube, unlisted is fine) and linked
- [ ] Screenshots from `docs/img/` added to the gallery
- [ ] "Try it out" link = the GitHub repo
