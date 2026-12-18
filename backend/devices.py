import asyncio
import math
import random
from typing import Protocol

from .contracts import Config

# Nominal process center, instrument standard deviation, engineering units.
SPEC = {
    "Temperature": (42, 0.55, "°C"),
    "Pressure": (101.3, 0.25, "kPa"),
    "Voltage": (24, 0.09, "V"),
    "Current": (4, 0.05, "A"),
    "Camera": (128, 2, "ADU"),
    "Generator": (60, 0.03, "Hz"),
    "Cooling": (12, 0.15, "L/min"),
    "Heater": (300, 2, "W"),
}


class Adapter(Protocol):
    async def read(self, thermal_load: float) -> float | None: ...


class Instrument:
    def __init__(self, name, kind, config: Config, seed):
        self.name, self.kind, self.config = name, kind, config
        self.rng = random.Random(seed)
        self.center, self.sigma, self.unit = SPEC[kind]
        self.count = self.retries = 0
        self.due = 0.0
        self.image = None
        self.state = "online" if config.connected else "offline"

    def describe(self):
        return dict(
            name=self.name,
            kind=self.kind,
            config=self.config.model_dump(),
            unit=self.unit,
            state=self.state,
            retries=self.retries,
            image=self.image,
        )

    async def read(self, thermal_load):
        c = self.config
        if not c.connected:
            return None
        self.count += 1
        await asyncio.sleep(c.delay / 1000)
        if c.fault == "timeout" and self.count % 10 in (1, 2):
            await asyncio.sleep(1)
        if c.fault == "failure":
            raise ConnectionError
        if c.fault == "missing" and self.count % 2:
            return None
        z = self.rng.gauss(0, c.noise) + 0.6 * math.sin(self.count * 0.18)
        z += {
            "drift": 0.22 * self.count,
            "overheat": 12,
            "cooling": -8,
            "surge": 9 * (-1) ** self.count,
        }.get(c.fault, 0)
        if self.kind == "Temperature":
            z += thermal_load
        value = self.center + self.sigma * z + c.offset
        if self.kind == "Camera":
            self.image = [round(value + self.rng.gauss(0, 3)) for _ in range(64)]
            value = sum(self.image) / 64
        return round(value, 4)

    async def poll(self, now, load):
        try:
            value = await asyncio.wait_for(self.read(load), 0.18)
            self.state = "online" if value is not None else "missing"
            self.retries = 0
        except (TimeoutError, ConnectionError) as exc:
            self.state = "timeout" if isinstance(exc, TimeoutError) else "failed"
            self.retries = min(4, self.retries + 1)
            value = None
        self.due = now + min(10, 2**self.retries / self.config.hz)
        return value
