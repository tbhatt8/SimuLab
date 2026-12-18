from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Source(Input):
    x: float = Field(0.5, ge=0, le=1)
    y: float = Field(0.5, ge=0, le=1)
    rate: float = Field(200, ge=-1000, le=1000)


class Experiment(Input):
    name: str = Field("Aluminum plate", min_length=1, max_length=60)
    n: int = Field(65, ge=9, le=129)
    steps: int = Field(600, ge=1, le=5000)
    dt: float = Field(0.004, gt=0, le=1)
    k: float = Field(205, gt=0, le=500)
    density: float = Field(2700, ge=1, le=25000)
    capacity: float = Field(900, ge=1, le=5000)
    initial: float = Field(22, ge=-273, le=2000)
    wall: float = Field(22, ge=-273, le=2000)
    ramp: float = Field(0, ge=-10, le=10)
    boundary: Literal["fixed", "insulated"] = "fixed"
    solver: Literal["explicit", "implicit"] = "explicit"
    sources: list[Source] = Field(default_factory=lambda: [Source()], max_length=8)

    @property
    def ratio(self):
        return self.k * self.dt / (self.density * self.capacity * (0.1 / (self.n - 1)) ** 2)

    @model_validator(mode="after")
    def stable(self):
        bound = 0.25 if self.solver == "explicit" else 2
        if self.ratio > bound:
            raise ValueError(
                f"Diffusion number {self.ratio:.3g} exceeds {bound}. Set dt below {bound * self.dt / self.ratio:.4g} s."
            )
        if self.solver == "implicit" and self.steps * self.n**2 > 5_000_000:
            raise ValueError("Reduce implicit workload below 5 million cell steps")
        return self


class Config(Input):
    hz: float = Field(1, ge=0.2, le=5)
    offset: float = Field(0, ge=-500, le=500)
    noise: float = Field(1, ge=0, le=5)
    delay: int = Field(10, ge=0, le=500)
    fault: Literal[
        "normal",
        "drift",
        "overheat",
        "cooling",
        "surge",
        "missing",
        "timeout",
        "failure",
    ] = "normal"
    connected: bool = True


class Registration(Input):
    name: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9 _-]{0,39}$")
    kind: Literal[
        "Temperature",
        "Pressure",
        "Voltage",
        "Current",
        "Camera",
        "Generator",
        "Cooling",
        "Heater",
    ]


class Settings(Input):
    threshold: float = Field(3, ge=1, le=10)
    method: Literal["Z", "IQR", "Forest", "Consensus"] = "Consensus"
