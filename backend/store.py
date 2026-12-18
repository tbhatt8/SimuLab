import logging
import os
import time

from sqlalchemy import create_engine, event, func, select

from database.v1 import alerts, devices, events, models, runs, samples
from ml.detector import VERSION

from .contracts import Config, Settings
from .devices import SPEC

engine = create_engine(os.getenv("DATABASE_URL", "sqlite:///lab.db"), pool_pre_ping=True)
if engine.dialect.name == "sqlite":

    @event.listens_for(engine, "connect")
    def enable(conn, _):
        conn.execute("pragma foreign_keys=ON")
        conn.execute("pragma journal_mode=WAL")


class Store:
    def __init__(self, db=engine):
        self.db = db

    def rows(self, q):
        with self.db.connect() as c:
            return [dict(r) for r in c.execute(q).mappings()]

    def write(self, q):
        with self.db.begin() as c:
            return c.execute(q)

    def log(self, message, device=None, level="info"):
        logging.getLogger("uvicorn.error").info(
            "%s", dict(device=device, message=message, level=level)
        )
        self.write(
            events.insert().values(ts=time.time(), message=message, device=device, level=level)
        )

    def init(self):
        self.write(
            runs.update()
            .where(runs.c.status.in_(["running", "paused"]))
            .values(status="interrupted")
        )
        if not self.rows(select(models).where(models.c.version == VERSION)):
            self.write(
                models.insert().values(version=VERSION, settings=Settings().model_dump())
            )
        if not self.rows(select(devices)):
            for kind in SPEC:
                self.write(
                    devices.insert().values(
                        name=kind + " 01", kind=kind, config=Config().model_dump()
                    )
                )

    def ingest(self, batch):
        if not batch:
            return
        with self.db.begin() as c:
            ids = c.execute(
                samples.insert().returning(samples.c.id, sort_by_parameter_order=True),
                batch,
            ).scalars()
            hits = [
                {"sample": i}
                for i, row in zip(ids, batch, strict=True)
                if row["result"]["severity"] != "normal"
            ]
            if hits:
                c.execute(alerts.insert(), hits)

    def history(self, device=None, limit=500, offset=0, since=0.0, ascending=False):
        q = select(samples).where(samples.c.ts >= since)
        if device:
            q = q.where(samples.c.device == device)
        return self.rows(
            q.order_by(samples.c.id if ascending else samples.c.id.desc())
            .limit(limit)
            .offset(offset)
        )

    def summary(self):
        return self.rows(
            select(
                samples.c.device,
                func.count().label("total"),
                func.count(samples.c.value).label("valid"),
                func.avg(samples.c.value).label("mean"),
                func.max(samples.c.value).label("peak"),
            ).group_by(samples.c.device)
        )
