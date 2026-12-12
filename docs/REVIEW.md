# Kettle: honest review and the one thing to fix next

## Score today (out of the official 100)

| Criterion | Points | Score | Out of 10 | Why it isn't 9 |
|---|---|---|---|---|
| Creativity | 10 | 7 | 7 | Passive monitoring for older people exists commercially (Howz, Caru, Alarm.com Wellness). "Ask her first" and "exactly one person goes" are new; the category isn't |
| Relate and connected context | 30 | 19 | 6.3 | The decisions (routine, thresholds, timing) are computed in Python. The graph does the ladder, the claim and the reason path, but the vector index decides nothing |
| Functionality | 25 | 18 | 7.2 | The flow works end to end, but only for a family written into the code. Pi hardware is untested |
| Usefulness | 20 | 15 | 7.5 | Strong evidence, but one home and no real family has used it |
| Documentation | 15 | 13 | 8.7 | Template, one-command start, verified queries. CI doesn't run |
| **Total** | **100** | **72** | | |

**Brutal truth:** 9/10 on every criterion is not reachable tonight. It is reachable in about 3 weeks, with the steps below.

## How a real user meets Kettle today

| Step | What the user expects | What happens now | Verdict |
|---|---|---|---|
| 1 | Install on a Pi or laptop | One command; works | ✅ |
| 2 | **Add Mum, me, my brother, the neighbour** | Impossible: Mum, Rahim, Nadia and Sara are hard-coded | ❌ **blocker** |
| 3 | Put a sensor in the kitchen | `/sensor`, Pi webcam, or GPIO | ✅ (Pi untested) |
| 4 | Get my link on my phone | Links exist, but for the made-up people | ❌ follows from 2 |
| 5 | First week | Starter routine, labelled | ✅ |
| 6 | A real alert reaches me | Works for the made-up people; web notifications only when the page is open | ⚠️ |
| 7 | One of us goes | Works (transaction) | ✅ |
| 8 | See what happened | Works | ✅ |

## The one pick: "Set up your family" onboarding, stored in the graph

**Why this one, of everything:**
- It is the only **blocker**. Without it no real family can use Kettle, so usefulness, functionality and creativity are all capped.
- It turns the care circle from four constants into **real connected data**: people, keys, places, availability windows, who cares for whom. That is exactly the "connected context" judges score at 30 points.
- Every other improvement (similar-day check, multi-home benchmark, native push) is worth less if nobody can set it up.
- It is small: one page, one write path, one migration. About a day of work.

**Rejected alternatives:**
- *Vector similar-day check*: raises the Relate score, but a real family still can't use it.
- *Multi-home benchmark*: raises usefulness evidence, but changes nothing for users.
- *Native push*: needed later; web push works for a pilot.
- *New idea*: throws away everything that already works.

## The end-to-end flow after the fix (one smooth path)

1. **Install.** `python -m kettle start --lan` on a Pi or laptop. It opens `/setup` the first time.
2. **Who lives here?** Her name and the home's address (or just a pin on a map). → `(:Home {at: point})`, `(:Person {role:'resident'})`
3. **Who can help?** For each person: name, relation, phone, "has a key?", where they live, when they're usually free. → `(:Person)-[:HAS_KEY]->(:Home)`, `-[:AVAILABLE {from,to}]->`, `-[:CARES_FOR]->`
4. **Invite.** Each person gets a personal link and QR code (`/phone/<id>`). Opening it asks for notification permission.
5. **Sensors.** Pick a room per sensor (webcam, phone camera or GPIO). → `(:Room)<-[:IN]-(:Event)`
6. **First week.** Each family screen says "Learning Mum's routine: day 3 of 7". The starter routine is used and labelled.
7. **Normal day.** "Mum's morning is normal: kitchen at 07:03."
8. **Unusual day.** Mum is asked first → the nearest available person with a key → the next → emergency number.
9. **One goes.** "I'm going" claims the case in one transaction; everyone sees who.
10. **Close.** "She's fine" / "She needs help"; the case is a stored path anyone can review.
11. **Weekly.** "How was Mum this week" from the same graph (later).

## What 9/10 on every criterion needs (about 3 weeks)

| Criterion | To reach 9 |
|---|---|
| Creativity | The onboarding plus "ask her first" plus one-goes flow, shown with a real family |
| Relate | Onboarding writes the care circle; the vector index holds alerts when today matches a past normal-but-unusual day; the routine stored as graph rules the watcher reads |
| Functionality | The flow above working for any family; Pi + webcam run for 14 days |
| Usefulness | All ~25 single-resident CASAS homes benchmarked; one real family's two weeks with a diary |
| Documentation | CI green (fix billing), a 5-minute fresh-machine test on Windows and Pi |
