"""Play the three scenarios headless and close the store cleanly, so the committed data/home holds
example runs, cases, steps and a claim.  python -m kettle.record"""
import asyncio

from .engine import Engine
from .store import Store


async def until(pred, timeout=120):
    for _ in range(timeout * 20):
        if pred():
            return
        await asyncio.sleep(0.05)
    raise TimeoutError


async def main():
    e = Engine(Store())
    await e.start("ordinary", speed=30)
    await until(lambda: e.kitchen_at)
    await e.start("no_morning", speed=30)
    await until(lambda: e.case and e.case.state == "NOTIFYING")
    print(e.claim("rahim"), e.claim("nadia"))
    print(e.resolve("rahim", "she is fine"))
    await e.start("bathroom", speed=30)
    await until(lambda: e.case)
    print(e.resident_ok())
    e.running = False
    if e.task:
        e.task.cancel()
    await asyncio.sleep(0.2)
    e.s.close()
    print("store closed")


if __name__ == "__main__":
    asyncio.run(main())
