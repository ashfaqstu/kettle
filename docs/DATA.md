# What is real, what is scripted, what is made up

| Thing | Status | Where |
|---|---|---|
| Sensor events (motion per room, front door) | **Real.** One older adult living alone in a retirement community, CASAS home `hh113`, 15 Jun 2011 - 5 Nov 2012 | Full file: Zenodo (downloaded by `python -m kettle setup --full`). Committed: `data/replay/hh113_demo_window.csv.gz`, 31 days copied unchanged |
| Her routine (morning window, quiet-spell limits per room) | **Learned** from the 28 real days before the day being judged | `(:Routine)` nodes in `data/home` |
| "An ordinary real morning" scenario | **Real day**, replayed unchanged (Fri 2 Mar 2012) | |
| "She doesn't get up" scenario | **Real day, SCRIPTED**: every event after 06:00 removed | badge says SCRIPTED |
| "Quiet after the bathroom" scenario | **Real day, SCRIPTED**: every event after a bathroom visit at 10:05 removed | badge says SCRIPTED |
| Benchmark: alerts on ordinary days | **Real**, 464 days | `bench/results.json`, `bench/per_day.json` |
| Benchmark: time to alert | **Scripted cuts of real days** (402 and 462 cases) | same files |
| People (Mum, Rahim, Nadia, Sara), their addresses, keys, availability | **Made up** | `kettle/store.py` (`CIRCLE`) |
| The clock | **Virtual.** The replay runs at 0.5-30 virtual minutes per second; a case slows it to 1 | `kettle/engine.py` |
| Activity labels in the CASAS file | **Not used** by Kettle. The annotator's labels are ignored by the rules | |

We have no record of emergencies in this home, so the benchmark counts every alert on an ordinary
day as a false alarm. Some of them may have been real bad days; we can't know.

## Source and citation

CASAS Smart Home dataset, free living, motion, door, activity labels. Washington State University,
Center for Advanced Studies in Adaptive Systems. Zenodo record 15708568, CC BY 4.0.
https://zenodo.org/records/15708568
D. Cook, A. Crandall, B. Thomas, N. Krishnan. "CASAS: A smart home in a box." IEEE Computer, 46(7):62-69, 2013.
