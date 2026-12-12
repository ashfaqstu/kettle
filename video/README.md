# The Kettle video

`kettle.mp4` (1:56, 1920×1080) is recorded from the **real running app** by `make.py`. The four phones, the checkpoint bar and the "Inside Relate" panel show live queries against the store.

| # | Segment | Length | Source |
|---|---|---|---|
| 01 | Real interview (slot) | 12 s | **your footage**: `footage/01_interview.mp4` |
| 02 | The problem: animatic (Pew, CDC, BMJ figures) | 21 s | `scenes.html?s=problem` |
| 03 | The solution: Kettle | 6 s | `scenes.html?s=solution` |
| 04 | End to end, 7 checkpoints, with "Inside Relate" | 47 s | the real app, `demo.html` |
| 05 | Live Pi + webcam (slot) | 8 s | **your footage**: `footage/05_live.mp4` |
| 06 | Impact: 3.6× fewer false alarms, 101 min sooner, 1 person goes | 9 s | `scenes.html?s=impact` |
| 07 | Emotional ending (slot) | 8 s | **your footage**: `footage/07_ending.mp4` |
| 08 | End card | 5 s | `scenes.html?s=end` |

## Add your footage
1. Save each clip into `video/footage/` with the exact names above, trimmed to roughly the slot length.
2. Run `python video/make.py --assemble`. It swaps every slot that has a file and rebuilds `kettle.mp4` without re-recording.
3. Keep the total under 2:00. If a clip runs long, trim it first.

## Third-party clips: permission first
The hackathon rules say third-party material in the video must be used **with permission**, and the video must otherwise be your own work. Get the owner's written OK **before** you upload the video to Devpost. If you don't have it by the deadline, leave the slot as your own footage, for example:
- you or a family member speaking to camera,
- a quote on screen with its source (like the BMJ figure in segment 02).

## Re-record everything
With Kettle running (`python -m kettle start`): `python video/make.py`. This also rebuilds `docs/img/kettle-flow.gif` and `docs/img/kettle-relate.gif`.
