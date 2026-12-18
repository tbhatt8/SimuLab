"""Append the deterministic evaluation trace to a migrated disposable lab."""

import time

from backend.contracts import Config, Settings
from backend.devices import Instrument
from backend.store import Store
from ml.detector import VERSION, Detector, train
from ml.evaluate import stream


def seed(store):
    store.init()
    d = Instrument("Temperature 01", "Temperature", Config(), 1)
    model = train()
    start = time.time() - 610
    rows = []
    for _kind, i, z, _ in stream():
        if i == 0:
            detector = Detector(model)
        rows.append(
            dict(
                ts=start + len(rows),
                device=d.name,
                value=None if z is None else float(d.center + d.sigma * z),
                result=detector.evaluate(z, Settings()),
                version=VERSION,
            )
        )
    store.ingest(rows)
    return len(rows)


if __name__ == "__main__":
    print(seed(Store()))
