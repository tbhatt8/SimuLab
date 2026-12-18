import asyncio
import csv
import io
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    FastAPI,
    HTTPException,
    Query,
    Request,
    Response,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from database.v1 import alerts, devices, events, frames, models, runs, samples
from ml.detector import VERSION

from .contracts import Config, Experiment, Registration, Settings
from .service import Lab
from .store import Store

origins = os.getenv(
    "ORIGINS", "http://localhost:8000,http://127.0.0.1:8000,http://localhost:5173"
).split(",")


@asynccontextmanager
async def lifespan(app):
    lab = Lab(Store())
    app.state.lab = lab
    worker = asyncio.create_task(lab.loop())
    lab.store.log("Virtual lab ready")
    yield
    worker.cancel()
    if lab.jobs:
        lab.active["status"] = "stopped"
    await asyncio.gather(worker, *lab.jobs, return_exceptions=True)


app = FastAPI(title="SimuLab · Synthetic telemetry", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.method in ("POST", "PUT"):
        if request.headers.get("origin") not in [None, *origins]:
            return Response(status_code=403)
        if int(request.headers.get("content-length", "0")) > 16384:
            return Response(status_code=413)
    return await call_next(request)


api = APIRouter(prefix="/api/v1")


def get_lab(request: Request) -> Lab:
    return request.app.state.lab


@api.get("/health")
def health():
    return {"status": "ok", "synthetic": True}


@api.get("/ready")
def ready(lab: Lab = Depends(get_lab)):
    lab.store.rows(select(1))
    if lab.error:
        raise HTTPException(503, lab.error)
    return {"status": "ready", "model": VERSION}


@api.get("/state")
async def state(lab: Lab = Depends(get_lab)):
    return lab.snapshot()


@api.websocket("/live")
async def stream(ws: WebSocket):
    if ws.headers.get("origin") not in [None, *origins]:
        return await ws.close(code=1008)
    await ws.accept()
    try:
        while True:
            await ws.send_json(ws.app.state.lab.snapshot())
            await asyncio.sleep(0.25)
    except (WebSocketDisconnect, RuntimeError):
        pass


@api.post("/devices", status_code=201)
async def register(body: Registration, lab: Lab = Depends(get_lab)):
    if body.name in lab.devices or len(lab.devices) >= 24:
        raise HTTPException(409, "Duplicate name or 24 device limit")
    row = dict(**body.model_dump(), config=Config().model_dump())
    row["id"] = lab.store.write(devices.insert().values(**row)).inserted_primary_key[0]
    lab.install(row)
    lab.store.log("Registered", body.name)
    return row


@api.put("/devices/{name}")
async def configure(name: str, body: Config, lab: Lab = Depends(get_lab)):
    if name not in lab.devices:
        raise HTTPException(404, "Unknown device")
    lab.store.write(
        devices.update().where(devices.c.name == name).values(config=body.model_dump())
    )
    lab.install(lab.store.rows(select(devices).where(devices.c.name == name))[0])
    lab.store.log(f"Configured · {body.fault} · {lab.devices[name].state}", name)
    return lab.devices[name].describe()


@api.put("/settings")
async def settings(body: Settings, lab: Lab = Depends(get_lab)):
    lab.store.write(
        models.update().where(models.c.version == VERSION).values(settings=body.model_dump())
    )
    lab.settings = body
    return body


@api.post("/runs", status_code=202)
async def start(body: Experiment, lab: Lab = Depends(get_lab)):
    if lab.jobs:
        raise HTTPException(409, "A solver job is already active")
    return lab.start(body)


@api.post("/runs/{rid}/{action}")
async def control(
    rid: int, action: Literal["pause", "resume", "stop"], lab: Lab = Depends(get_lab)
):
    row = lab.active
    transitions = {
        "running": {"pause": "paused", "stop": "stopped"},
        "paused": {"resume": "running", "stop": "stopped"},
    }
    if not row or rid != row["id"] or action not in transitions.get(row["status"], {}):
        raise HTTPException(409, "Invalid transition")
    row["status"] = transitions[row["status"]][action]
    lab.persist(row)
    return row


@api.get("/runs")
def history(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    lab: Lab = Depends(get_lab),
):
    return lab.store.rows(select(runs).order_by(runs.c.id.desc()).limit(limit).offset(offset))


@api.get("/runs/{rid}")
def result(rid: int, lab: Lab = Depends(get_lab)):
    rows = lab.store.rows(select(runs).where(runs.c.id == rid))
    if not rows:
        raise HTTPException(404, "Unknown simulation")
    return dict(
        **rows[0],
        steps=[
            r["step"]
            for r in lab.store.rows(
                select(frames.c.step).where(frames.c.run == rid).order_by(frames.c.step)
            )
        ],
    )


@api.get("/runs/{rid}/frame")
def frame(rid: int, step: int | None = None, lab: Lab = Depends(get_lab)):
    q = select(frames).where(frames.c.run == rid)
    if step is not None:
        q = q.where(frames.c.step == step)
    rows = lab.store.rows(q.order_by(frames.c.step.desc()).limit(1))
    if not rows:
        raise HTTPException(404, "Frame unavailable")
    return rows[0]


@api.get("/samples")
def readings(
    device: str | None = None,
    limit: int = Query(500, ge=1, le=10000),
    offset: int = Query(0, ge=0),
    since: float = 0,
    ascending: bool = False,
    format: Literal["json", "csv"] = "json",
    lab: Lab = Depends(get_lab),
):
    rows = lab.store.history(device, limit, offset, since, ascending)
    if format == "json":
        return rows
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["device", "unix_seconds", "value", "severity", "version"])
    for r in rows:
        writer.writerow(
            [r["device"], r["ts"], r["value"], r["result"]["severity"], r["version"]]
        )
    return Response(
        buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=samples.csv"},
    )


@api.get("/summary")
def summary(lab: Lab = Depends(get_lab)):
    return lab.store.summary()


@api.get("/alerts")
def findings(
    open_only: bool = False,
    limit: int = Query(100, ge=1, le=500),
    lab: Lab = Depends(get_lab),
):
    q = select(alerts, samples.c.ts, samples.c.device, samples.c.result, samples.c.value).join(
        samples
    )
    if open_only:
        q = q.where(alerts.c.ack.is_(False))
    return lab.store.rows(q.order_by(alerts.c.id.desc()).limit(limit))


@api.put("/alerts/{aid}")
def ack(aid: int, lab: Lab = Depends(get_lab)):
    if not lab.store.write(
        alerts.update().where(alerts.c.id == aid).values(ack=True)
    ).rowcount:
        raise HTTPException(404, "Alert not found")
    return {"ack": True}


@api.get("/events")
def logs(search: str = "", level: str = "", lab: Lab = Depends(get_lab)):
    q = select(events).where(events.c.message.icontains(search, autoescape=True))
    if level:
        q = q.where(events.c.level == level)
    return lab.store.rows(q.order_by(events.c.id.desc()).limit(200))


app.include_router(api)
if Path("frontend/dist").is_dir():
    app.mount("/", StaticFiles(directory="frontend/dist", html=True))
