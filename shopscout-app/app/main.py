"""FastAPI server: POST a profile, stream the brief over SSE, re-check with change detection."""
from __future__ import annotations

import asyncio
import json
import os
import pathlib
import time
import uuid

from dotenv import load_dotenv

ROOT = pathlib.Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
load_dotenv(ROOT.parent / ".env")  # parent folder fallback

from fastapi import FastAPI, HTTPException  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from sse_starlette.sse import EventSourceResponse  # noqa: E402

from app.monitor import load_snapshot, save_snapshot  # noqa: E402
from app.orchestrator import run_brief  # noqa: E402
from app.schemas import Profile  # noqa: E402

WEB = ROOT / "web"
FIXTURE = ROOT / "data" / "fixtures" / "demo_run.json"
DEMO_PROFILE = ROOT / "data" / "profiles" / "demo.json"

app = FastAPI(title="Shopfront Scout")
BRIEFS: dict[str, dict] = {}  # brief_id -> {"profile": Profile, "recheck": bool}


@app.post("/api/brief")
async def create_brief(profile: Profile):
    bid = uuid.uuid4().hex[:12]
    BRIEFS[bid] = {"profile": profile, "recheck": False}
    return {"brief_id": bid}


@app.post("/api/brief/{bid}/recheck")
async def recheck(bid: str):
    if bid not in BRIEFS:
        raise HTTPException(404, "unknown brief")
    nid = uuid.uuid4().hex[:12]
    BRIEFS[nid] = {"profile": BRIEFS[bid]["profile"], "recheck": True}
    return {"brief_id": nid}


@app.get("/api/demo-profile")
async def demo_profile():
    return JSONResponse(json.loads(DEMO_PROFILE.read_text()))


async def _replay(bid: str):
    events = json.loads(FIXTURE.read_text())
    last = 0.0
    for ev in events:
        t = float(ev.get("t", 0))
        await asyncio.sleep(min(max(t - last, 0), 0.6))
        last = t
        data = ev["data"]
        if ev["event"] == "done":
            data = {"brief_id": bid}
        yield {"event": ev["event"], "data": json.dumps(data)}


async def _live(bid: str):
    entry = BRIEFS[bid]
    profile: Profile = entry["profile"]
    prior = load_snapshot(profile) if entry["recheck"] else None
    queue: asyncio.Queue = asyncio.Queue()
    record: list[dict] = []
    start = time.monotonic()

    async def emit(event: str, data: dict) -> None:
        record.append({"event": event, "data": data, "t": round(time.monotonic() - start, 2)})
        await queue.put((event, data))

    async def worker():
        try:
            result = await run_brief(profile, emit, prior_snapshot=prior)
            save_snapshot(profile, result["findings"])
        except Exception as e:
            await emit("error", {"section": None, "message": f"{type(e).__name__}: {str(e)[:200]}"})
        finally:
            await emit("done", {"brief_id": bid})
            if os.environ.get("SCOUT_RECORD") == "1":
                FIXTURE.parent.mkdir(parents=True, exist_ok=True)
                FIXTURE.write_text(json.dumps(record, indent=1))

    task = asyncio.create_task(worker())
    try:
        while True:
            event, data = await queue.get()
            yield {"event": event, "data": json.dumps(data)}
            if event == "done":
                break
    finally:
        if not task.done():
            task.cancel()


@app.get("/api/brief/{bid}/events")
async def events(bid: str):
    if bid not in BRIEFS:
        raise HTTPException(404, "unknown brief")
    if os.environ.get("SCOUT_DEMO") == "1" and FIXTURE.exists():
        return EventSourceResponse(_replay(bid))
    return EventSourceResponse(_live(bid))


@app.get("/")
async def index():
    idx = WEB / "index.html"
    if idx.exists():
        return FileResponse(idx)
    return JSONResponse({"status": "Shopfront Scout API running; web/index.html not built yet"})


if WEB.exists():
    app.mount("/", StaticFiles(directory=str(WEB)), name="web")
