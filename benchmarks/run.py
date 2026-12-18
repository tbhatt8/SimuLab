import asyncio
import json
import os
import statistics
import time

import httpx
import numpy as np
import thermal
import websockets

from backend.contracts import Settings
from backend.store import Store
from ml.detector import Detector, train


def measure(fn, n=10):
    fn()
    ts = []
    for _ in range(n):
        start = time.perf_counter()
        fn()
        ts.append((time.perf_counter() - start) * 1000)
    return round(statistics.median(ts), 4)


def plate(n):
    a = np.zeros((n, n))
    a[n // 2, n // 2] = 100
    p = thermal.Plate(n, 0, 0.2, False, False)

    def cpp():
        p.load(a.ravel().tolist())
        p.advance(100, 0, [])
        return np.array(p.values()).reshape(a.shape)

    def numpy():
        u = a.copy()
        for _ in range(100):
            v = u[1:-1, 1:-1]
            v += 0.2 * (u[2:, 1:-1] + u[:-2, 1:-1] + u[1:-1, 2:] + u[1:-1, :-2] - 4 * v)
        return u

    np.testing.assert_allclose(cpp(), numpy(), atol=1e-11)
    print(n, "C++ including conversion / NumPy ms", measure(cpp), measure(numpy))


async def live():
    url = os.getenv("LAB_URL", "http://127.0.0.1:8000").rstrip("/")
    with httpx.Client(base_url=url) as c:
        print(
            "State GET ms",
            measure(lambda: c.get("/api/v1/state").raise_for_status(), 30),
        )
    async with websockets.connect(url.replace("http", "ws", 1) + "/api/v1/live") as ws:
        await ws.recv()
        start = time.perf_counter()
        for _ in range(20):
            json.loads(await ws.recv())
        print("Snapshot interval ms", round((time.perf_counter() - start) * 50, 2))


if __name__ == "__main__":
    for n in (33, 65, 129):
        plate(n)
    d = Detector(train())
    cfg = Settings()
    ms = measure(lambda: d.evaluate(0.5, cfg), 100)
    print("Detector ms / sequential samples per second", ms, round(1000 / ms))
    store = Store()
    print(
        "Rows",
        sum(x["total"] for x in store.summary()),
        "latest 100 ms",
        measure(lambda: store.history("Temperature 01", 100), 30),
    )
    asyncio.run(live())
