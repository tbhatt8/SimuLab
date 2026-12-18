import asyncio
import logging
import math
import time

import thermal
from sqlalchemy import select

from database.v1 import devices, events, frames, models, runs, samples
from ml.detector import VERSION, Detector, train

from .contracts import Config, Settings
from .devices import Instrument


class Lab:
    def __init__(self, store):
        self.store = store
        store.init()
        self.settings = Settings(
            **store.rows(select(models).where(models.c.version == VERSION))[0]["settings"]
        )
        self.model = train()
        self.devices = {}
        self.detectors = {}
        self.latest = {}
        self.active = None
        self.jobs = set()
        self.load = 0
        self.error = None
        for row in store.rows(select(devices)):
            self.install(row)

    def install(self, row):
        key = row["name"]
        self.devices[key] = Instrument(key, row["kind"], Config(**row["config"]), row["id"])
        self.detectors[key] = Detector(self.model)
        self.latest.pop(key, None)

    def snapshot(self):
        return dict(
            devices=[d.describe() for d in self.devices.values()],
            latest=self.latest,
            run=self.active,
            settings=self.settings.model_dump(),
            error=self.error,
        )

    def transform(self, d, value, ts):
        if value is not None and not math.isfinite(value):
            value = None
        z = (value - d.center) / d.sigma if value is not None else None
        return dict(
            device=d.name,
            ts=ts,
            value=value,
            result=self.detectors[d.name].evaluate(z, self.settings),
            version=VERSION,
        )

    async def cycle(self):
        now = time.monotonic()
        due = [d for d in self.devices.values() if d.config.connected and now >= d.due]
        if not due:
            return
        old = [d.state for d in due]
        cooling = any(
            d.kind == "Cooling" and d.config.connected and d.config.fault == "cooling"
            for d in self.devices.values()
        )
        self.load = max(0, min(20, self.load + (0.9 if cooling else -1)))
        values = await asyncio.gather(*(d.poll(now, self.load) for d in due))
        batch = []
        for d, v, state in zip(due, values, old, strict=True):
            if self.devices[d.name] is not d:
                continue
            if state != d.state:
                self.store.log(d.state, d.name, "info" if d.state == "online" else "warning")
            batch.append(self.transform(d, v, time.time()))
        await asyncio.to_thread(self.store.ingest, batch)
        for row in batch:
            if self.devices[row["device"]] in due:
                self.latest[row["device"]] = row

    async def loop(self):
        last = 0
        while True:
            try:
                await self.cycle()
                if time.time() - last > 3600:
                    cutoff = time.time() - 7 * 86400
                    for table in (samples, events):
                        self.store.write(table.delete().where(table.c.ts < cutoff))
                    last = time.time()
                self.error = None
            except Exception:
                logging.exception("Acquisition failed")
                self.error = "Acquisition interrupted"
                await asyncio.sleep(1)
            await asyncio.sleep(0.04)

    def start(self, c):
        row = dict(
            ts=time.time(),
            config=c.model_dump(),
            status="running",
            step=0,
            peak=c.initial,
        )
        row["id"] = self.store.write(runs.insert().values(**row)).inserted_primary_key[0]
        self.active = row
        job = asyncio.create_task(self.solve(c, row))
        self.jobs.add(job)
        job.add_done_callback(self.jobs.discard)
        return row

    def persist(self, row, grid=None):
        with self.store.db.begin() as conn:
            conn.execute(
                runs.update()
                .where(runs.c.id == row["id"])
                .values(status=row["status"], step=row["step"], peak=row["peak"])
            )
            if grid is not None:
                conn.execute(
                    frames.insert().values(run=row["id"], step=row["step"], grid=grid)
                )

    async def solve(self, c, row):
        try:
            self.store.log(f"Run {row['id']} started")
            p = thermal.Plate(
                c.n,
                c.initial,
                c.ratio,
                c.boundary == "insulated",
                c.solver == "implicit",
            )
            sources = [
                thermal.Source(round(s.x * (c.n - 1)), round(s.y * (c.n - 1)), s.rate * c.dt)
                for s in c.sources
            ]
            p.advance(0, c.wall, [])
            self.persist(row, p.values())
            while row["step"] < c.steps:
                await asyncio.sleep(0.12)
                if row["status"] == "paused":
                    continue
                if row["status"] == "stopped":
                    break
                count = min(math.ceil(c.steps / 60), c.steps - row["step"])
                await asyncio.to_thread(
                    p.advance,
                    count,
                    c.wall + c.ramp * c.dt * (row["step"] + count),
                    sources,
                )
                if row["status"] == "stopped":
                    break
                grid = p.values()
                row.update(step=row["step"] + count, peak=max(grid))
                self.persist(row, grid)
            if row["status"] != "stopped":
                row["status"] = "complete"
            self.store.log(f"Run {row['id']} {row['status']}")
        except Exception:
            logging.exception("Solver failed")
            row["status"] = "failed"
            self.store.log("Simulation failed", level="error")
        finally:
            self.persist(row)
