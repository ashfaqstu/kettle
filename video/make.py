"""Record every segment of the Kettle video from the real running app, then assemble it with ffmpeg.

  python video/make.py            (Kettle must be running on :8780)

Footage slots you provide later are rendered as labelled slates; drop your clip into video/footage/
with the same name (e.g. 01_interview.mp4) and re-run `python video/make.py --assemble` to swap it in.
"""
import asyncio
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

import imageio_ffmpeg
from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:8780"
V = Path(__file__).resolve().parent
RAW, SEG, FOOT = V / "raw", V / "segments", V / "footage"
for d in (RAW, SEG, FOOT):
    d.mkdir(exist_ok=True)
FF = imageio_ffmpeg.get_ffmpeg_exe()
W, H = 1920, 1080

# order, name, kind, seconds, slate text
PLAN = [
    ("01_interview", "slate", 12, "Real interview: an older person / family on living alone",
     "Your YouTube clip, with the owner's written permission. Save as video/footage/01_interview.mp4"),
    ("02_problem", "scene:problem", 21, None, None),
    ("03_solution", "scene:solution", 6, None, None),
    ("04_demo", "demo", 0, None, None),
    ("05_live", "slate", 8, "Live: Raspberry Pi + webcam in the kitchen, real phones buzzing",
     "Your own footage. Save as video/footage/05_live.mp4"),
    ("06_impact", "scene:impact", 9, None, None),
    ("07_ending", "slate", 8, "Emotional ending: family / reunion moment",
     "Your YouTube clip, with the owner's written permission. Save as video/footage/07_ending.mp4"),
    ("08_end", "scene:end", 5, None, None),
]


def post(path, body=None):
    req = urllib.request.Request(BASE + path, json.dumps(body or {}).encode(), {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req).read())


def state():
    return json.loads(urllib.request.urlopen(BASE + "/api/state").read())


def ff(*args):
    subprocess.run([FF, "-y", "-loglevel", "error", *args], check=True)


def to_mp4(webm: Path, out: Path, skip: float = 0.8, dur: float | None = None):
    a = ["-ss", str(skip), "-i", str(webm)]
    if dur:
        a += ["-t", str(dur)]
    ff(*a, "-vf", f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=0xfdf8e8,fps=30,format=yuv420p",
       "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-an", str(out))


async def wait_for(pred, timeout=150):
    for _ in range(timeout * 10):
        s = state()
        if pred(s):
            return s
        await asyncio.sleep(0.1)
    raise TimeoutError


async def record(browser, name, url, seconds=None, action=None):
    ctx = await browser.new_context(viewport={"width": W, "height": H}, record_video_dir=str(RAW / name),
                                    record_video_size={"width": W, "height": H})
    page = await ctx.new_page()
    await page.goto(url)
    if action:
        await action(page)
    else:
        await page.wait_for_timeout(int((seconds + 0.8) * 1000))
    path = await page.video.path()
    await ctx.close()
    return Path(path)


async def demo_action(page):
    """The end-to-end flow on the real app, with checkpoints and live Relate queries."""
    await page.wait_for_timeout(1200)

    async def step(k, cap, hold=2.6):
        await page.evaluate("([k, c]) => setStep(k, c)", [k, cap])
        await page.wait_for_timeout(int(hold * 1000))

    async def show(title, q, p=None, fmt=None, run=None):
        rows = post("/api/cypher", {"q": run or q, "p": p or {}})
        res = fmt(rows) if fmt else json.dumps(rows, indent=1)[:600]
        await page.evaluate("([t, q, r]) => relate(t, q, r)", [title, q.replace("  ", " "), res])

    post("/api/start", {"scenario": "no_morning", "speed": 6})
    await show("her real home", "MATCH (h:Home)-[:HAS_ROOM]->(r:Room)\nRETURN collect(r.name) AS rooms",
               fmt=lambda r: ", ".join(r[0]["rooms"]))
    await step(0, "A real home: motion per room and the front door. Nothing is recorded but movement.", 4)
    await show("learned from 28 real days",
               "MATCH (r:Routine:Morning {wclass:'weekday'})\n  -[:LEARNED_FROM]->(d:Day)\nRETURN r.p50, r.deadline, count(d)",
               fmt=lambda r: f"usual kitchen: {int(r[0]['r.p50'])//60:02d}:{int(r[0]['r.p50'])%60:02d}\nalert after: {r[0]['r.deadline']//60:02d}:{r[0]['r.deadline']%60:02d}\nfrom {r[0]['count(d)']} days")
    await step(1, "Kettle learns HER normal day: usually in the kitchen around 07:10.", 4)
    await step(2, "Today she stops at 06:00 (real day, scripted cut). Kettle keeps watching.", 1)
    await wait_for(lambda s: s["case"] is not None)
    await show("why the case opened", "MATCH (run:Run)-[:RAISED]->(c:Case)\n  -[:BECAUSE]->(r:Routine)\nRETURN c.reason\nORDER BY run.started DESC LIMIT 1",
               fmt=lambda r: r[0]["c.reason"])
    await step(3, "Later than any weekday in four weeks: Kettle asks Mum first.", 4)
    post("/api/speed", {"speed": 3})
    await wait_for(lambda s: s["case"]["state"] == "NOTIFYING")
    await show("the ladder: one query",
               "MATCH (h:Home)<-[:HAS_KEY]-(p:Person)\n  -[a:AVAILABLE]->(h)\nWHERE a.from_min <= $m < a.to_min\nRETURN p.name,\n toInteger(point.distance(p.at,h.at)) AS m\nORDER BY m",
               {"m": 484}, fmt=lambda r: "\n".join(f"{x['p.name']}: {x['m']} m" for x in r))
    await step(4, "No answer. Kettle asks the nearest person with a key who is available now.", 4.5)
    a, b = post("/api/claim", {"who": "rahim"}), post("/api/claim", {"who": "nadia"})
    await show("one transaction, one winner",
               "MATCH (c:Case) WHERE c.state IN [...]\nSET c.state='CLAIMED'\nCREATE (p)-[:CLAIMED]->(c)\n\nMATCH (p)-[:CLAIMED]->(c:Case)\nRETURN p.name, count(*)",
               fmt=lambda r: f"Rahim: {'won' if a['ok'] else a.get('msg')}\nNadia: {'won' if b['ok'] else b.get('msg')}\nclaims stored: {r[-1]['count(*)']}", run="MATCH (p:Person)-[:CLAIMED]->(c:Case) WITH c, count(*) AS n ORDER BY c.opened_at DESC LIMIT 1 RETURN n AS `count(*)`")
    await step(5, "Two people tap \"I'm going\" at once. One Relate transaction: exactly one goes.", 5)
    post("/api/resolve", {"who": "rahim" if a["ok"] else "nadia", "outcome": "she is fine"})
    await show("the whole case is a path",
               "MATCH (run:Run)-[:RAISED]->(c:Case)\nWITH c ORDER BY run.started DESC LIMIT 1\nMATCH (c)-[s:STEP]->(p:Person)\nRETURN s.n, s.kind, p.name ORDER BY s.n",
               fmt=lambda r: "\n".join(f"{x['s.n']}. {x['s.kind']}: {x['p.name']}" for x in r))
    await step(6, "Rahim arrives: she's fine. Every step is stored in Relate, live for any reader.", 5)


async def main():
    if "--assemble" not in sys.argv:
        async with async_playwright() as p:
            b = await p.chromium.launch(channel="chrome")
            for name, kind, sec, title, desc in PLAN:
                if kind == "slate":
                    from urllib.parse import quote
                    w = await record(b, name, f"{BASE}/video/scenes?s=slate&t={quote(title)}&d={quote(desc)}", sec)
                    to_mp4(w, SEG / f"{name}.mp4", dur=sec)
                elif kind.startswith("scene:"):
                    w = await record(b, name, f"{BASE}/video/scenes?s={kind[6:]}", sec)
                    to_mp4(w, SEG / f"{name}.mp4", dur=sec)
                else:
                    w = await record(b, name, f"{BASE}/video/demo", action=demo_action)
                    to_mp4(w, SEG / f"{name}.mp4", skip=1.2)
                print("recorded", name, flush=True)
            # GIFs for Devpost from the real app
            gp = await b.new_context(viewport={"width": 1600, "height": 1000}, record_video_dir=str(RAW / "gif_try"),
                                     record_video_size={"width": 1600, "height": 1000})
            pg = await gp.new_page()
            await pg.goto(BASE + "/try")
            post("/api/start", {"scenario": "no_morning", "speed": 12})
            await wait_for(lambda s: s["case"] is not None)
            await pg.wait_for_timeout(2500)
            post("/api/speed", {"speed": 6})
            await wait_for(lambda s: s["case"]["state"] == "NOTIFYING")
            await pg.wait_for_timeout(1500)
            await pg.click("#race")
            await pg.wait_for_timeout(3500)
            gif_try = Path(await pg.video.path())
            await gp.close()
            await b.close()
        make_gif(gif_try, V.parent / "docs" / "img" / "kettle-flow.gif", skip=1.0, width=960)
        make_gif(SEG / "04_demo.mp4", V.parent / "docs" / "img" / "kettle-relate.gif", skip=0, width=960, dur=24)
    assemble()


def make_gif(src: Path, out: Path, skip=0.0, width=960, dur=None, fps=10):
    a = ["-ss", str(skip), "-i", str(src)] + (["-t", str(dur)] if dur else [])
    ff(*a, "-vf", f"fps={fps},scale={width}:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128[p];[b][p]paletteuse=dither=bayer",
       str(out))
    print("gif", out.name, out.stat().st_size // 1024, "KB")


def assemble():
    parts = []
    for name, kind, sec, *_ in PLAN:
        own = FOOT / f"{name}.mp4"
        if own.exists():
            fixed = SEG / f"{name}_own.mp4"
            ff("-i", str(own), "-vf", f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,fps=30,format=yuv420p",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-an", str(fixed))
            parts.append(fixed)
        else:
            parts.append(SEG / f"{name}.mp4")
    lst = V / "concat.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts))
    out = V / "kettle.mp4"
    ff("-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out))
    probe = subprocess.run([FF, "-i", str(out)], capture_output=True, text=True).stderr
    print("video", out, [l.strip() for l in probe.splitlines() if "Duration" in l])


if __name__ == "__main__":
    asyncio.run(main())
