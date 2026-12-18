from sqlalchemy import (
    JSON,
    Boolean,
    Float,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    UniqueConstraint,
)
from sqlalchemy import Column as C

schema = MetaData()


def table(name, *columns):
    return Table(name, schema, C("id", Integer, primary_key=True), *columns)


devices = table(
    "devices",
    C("name", String(40), unique=True, nullable=False),
    C("kind", String, nullable=False),
    C("config", JSON, nullable=False),
)
models = table("models", C("version", String, unique=True), C("settings", JSON))
runs = table(
    "runs",
    C("config", JSON, nullable=False),
    C("status", String, index=True),
    C("ts", Float),
    C("step", Integer),
    C("peak", Float),
)
frames = table(
    "frames",
    C("run", ForeignKey("runs.id", ondelete="CASCADE")),
    C("step", Integer),
    C("grid", JSON),
    UniqueConstraint("run", "step"),
)
events = table(
    "events",
    C("ts", Float, index=True),
    C("device", ForeignKey("devices.name")),
    C("message", String),
    C("level", String),
)
samples = table(
    "samples",
    C("device", ForeignKey("devices.name"), nullable=False),
    C("ts", Float, index=True, nullable=False),
    C("value", Float),
    C("result", JSON),
    C("version", ForeignKey("models.version")),
)
Index("sensor_time", samples.c.device, samples.c.ts)
alerts = table(
    "alerts",
    C("sample", ForeignKey("samples.id", ondelete="CASCADE"), unique=True),
    C("ack", Boolean, default=False, index=True),
)
