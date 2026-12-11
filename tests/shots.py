"""End-to-end smoke test + screenshots of the demo at key moments.  python tests/shots.py  (server must be running)"""
import asyncio
import json
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:8780"
OUT = Path(__file__).resolve().parent.parent / "docs" / "img"


def post(path, body=None):
    req = urllib.request.Request(BASE + path, json.dumps(body or {}).encode(), {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req).read())


def state():
    return json.loads(urllib.request.urlopen(BASE + "/api/state").read())


async def wait_for(pred, timeout=150):
    for _ in range(timeout * 4):
        s = state()
        if pred(s):
            return s
        await asyncio.sleep(0.25)
    raise TimeoutError(json.dumps(state())[:500])


async def main():
    OUT.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome")
        page = await b.new_page(viewport={"width": 1600, "height": 1000})
        await page.goto(BASE + "/try")
        post("/api/start", {"scenario": "ordinary", "speed": 20})
        await wait_for(lambda s: s["kitchen_at"])
        await page.wait_for_timeout(1500)
        await page.screenshot(path=str(OUT / "1-ordinary-morning.png"))
        print("ordinary: kitchen at", state()["kitchen_at"], "case", state()["case"])

        post("/api/start", {"scenario": "no_morning", "speed": 20})
        s = await wait_for(lambda s: s["case"] and s["case"]["state"] == "CHECKIN")
        await page.wait_for_timeout(1500)
        await page.screenshot(path=str(OUT / "2-asking-mum-first.png"))
        print("case opened", s["case"]["opened_at"], s["case"]["reason"])
        s = await wait_for(lambda s: s["case"]["state"] == "NOTIFYING")
        post("/api/speed", {"speed": 1})
        await page.wait_for_timeout(1500)
        await page.screenshot(path=str(OUT / "3-asking-nearest-with-key.png"))
        a, c = post("/api/claim", {"who": "rahim"}), post("/api/claim", {"who": "nadia"})
        print("race:", a, c)
        assert a["ok"] != c["ok"]
        await page.wait_for_timeout(1500)
        await page.screenshot(path=str(OUT / "4-one-person-is-going.png"))
        winner = "rahim" if a["ok"] else "nadia"
        post("/api/resolve", {"who": winner, "outcome": "she is fine"})
        await page.wait_for_timeout(1200)
        await page.screenshot(path=str(OUT / "5-resolved.png"))
        print("final", state()["case"]["state"], state()["case"]["outcome"])

        if any(x["id"] == "bathroom" for x in json.loads(urllib.request.urlopen(BASE + "/api/scenarios").read())):
            post("/api/start", {"scenario": "bathroom", "speed": 20})
            s = await wait_for(lambda s: s["case"])
            print("bathroom case:", s["case"]["opened_at"], s["case"]["reason"])
            post("/api/resident/ok")
            await page.wait_for_timeout(1200)
            await page.screenshot(path=str(OUT / "6-mum-says-she-is-fine.png"))
        await b.close()


asyncio.run(main())
