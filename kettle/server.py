"""Kettle web server: one process, one writer (the Engine), phones over HTTP + server-sent events."""
from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .data import ROOT
from .engine import Engine
from .store import Store

WEB = ROOT / "web"
engine: Engine | None = None


@asynccontextmanager
async def lifespan(app):
    global engine
    engine = Engine(Store())
    await engine.start("ordinary")
    yield
    engine.running = False
    engine.s.close()


app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory=WEB), name="static")


@app.get("/")
def demo():
    return FileResponse(WEB / "index.html")


@app.get("/phone/{who}")
def phone(who: str):
    return FileResponse(WEB / ("resident.html" if who == "mum" else "phone.html"))


@app.get("/api/people")
def people():
    return engine.s.q("MATCH (p:Person) OPTIONAL MATCH (p)-[k:HAS_KEY]->(h:Home) "
                      "RETURN p.id AS id, p.name AS name, p.role AS role, k IS NOT NULL AS has_key, "
                      "toInteger(point.distance(p.at, h.at)) AS metres ORDER BY p.id")


@app.get("/api/scenarios")
def scenarios():
    return [{"id": s.id, "title": s.title, "badge": s.badge, "note": s.note}
            for s in engine.scenarios(engine.demo_day).values()]


@app.post("/api/start")
async def start(body: dict):
    d = date.fromisoformat(body["day"]) if body.get("day") else None
    await engine.start(body.get("scenario", "ordinary"), d, float(body.get("speed") or 0) or None)
    return {"ok": True}


@app.post("/api/speed")
async def speed(body: dict):
    engine.speed = max(0.5, min(30.0, float(body["speed"])))
    await engine.emit()
    return {"ok": True}


@app.post("/api/claim")
async def claim(body: dict):
    res = await asyncio.to_thread(engine.claim, body["who"])
    await engine.emit()
    return res


@app.post("/api/resident/ok")
async def resident_ok():
    res = engine.resident_ok()
    await engine.emit()
    return res


@app.post("/api/resident/pause")
async def resident_pause(body: dict):
    engine.pause(bool(body.get("on")))
    await engine.emit()
    return {"ok": True}


@app.post("/api/resolve")
async def resolve(body: dict):
    res = engine.resolve(body["who"], body.get("outcome", "she is fine"))
    await engine.emit()
    return res


@app.get("/api/state")
def state():
    return engine.snapshot()


@app.get("/api/stream")
async def stream(request: Request):
    q: asyncio.Queue = asyncio.Queue()
    engine.listeners.add(q)

    async def gen():
        try:
            yield f"data: {json.dumps(engine.snapshot())}\n\n"
            while not await request.is_disconnected():
                try:
                    snap = await asyncio.wait_for(q.get(), timeout=15)
                    yield f"data: {json.dumps(snap)}\n\n"
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
        finally:
            engine.listeners.discard(q)

    return StreamingResponse(gen(), media_type="text/event-stream")


@app.get("/api/graph/case")
def graph_case():
    """The current case as the graph holds it: the reason path, the steps, the claim."""
    from .store import jsonable
    return jsonable(engine.s.q(
        "MATCH (c:Case)-[:ABOUT]->(h:Home) WITH c ORDER BY c.opened_at DESC LIMIT 1 "
        "OPTIONAL MATCH (c)-[:BECAUSE]->(r:Routine) "
        "OPTIONAL MATCH (c)-[s:STEP]->(p:Person) "
        "OPTIONAL MATCH (w:Person)-[:CLAIMED]->(c) "
        "RETURN c.id AS case, c.state AS state, c.reason AS reason, properties(r) AS because, "
        "collect(DISTINCT {n: s.n, kind: s.kind, who: p.name}) AS steps, w.name AS claimed_by"))
