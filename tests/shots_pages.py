"""Screenshots of single screens at phone size (server must be running)."""
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

OUT = Path(__file__).resolve().parent.parent / "docs" / "img"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome")
        pg = await b.new_page(viewport={"width": 400, "height": 860}, device_scale_factor=2)
        await pg.goto("http://127.0.0.1:8780/phone/rahim")
        await pg.wait_for_timeout(1500)
        await pg.screenshot(path=str(OUT / "app-today.png"))
        for tab in ("timeline", "circle", "settings"):
            await pg.click(f'.nav [data-tab="{tab}"]')
            await pg.wait_for_timeout(700)
            await pg.screenshot(path=str(OUT / f"app-{tab}.png"), full_page=True)
        await pg.goto("http://127.0.0.1:8780/sensor")
        await pg.wait_for_timeout(800)
        await pg.screenshot(path=str(OUT / "sensor.png"))
        await pg.goto("http://127.0.0.1:8780/")
        await pg.set_viewport_size({"width": 1300, "height": 820})
        await pg.wait_for_timeout(600)
        await pg.screenshot(path=str(OUT / "home.png"))
        await b.close()


asyncio.run(main())
