import asyncio
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine, select

import backend.main
from backend.contracts import Config, Experiment, Settings
from backend.devices import Instrument
from backend.main import app
from backend.store import Store
from database.seed import seed
from database.v1 import samples, schema
from ml.detector import Detector, train

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp-server"))
import server


@pytest.fixture()
def store(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    schema.create_all(engine)
    yield Store(engine)
    engine.dispose()


@pytest.fixture()
def client(store, monkeypatch):
    monkeypatch.setattr(backend.main, "Store", lambda: store)
    with TestClient(app, base_url="http://testserver/api/v1/") as c:
        yield c


def test_stream(client):
    with client.websocket_connect("/api/v1/live") as socket:
        assert len(socket.receive_json()["devices"]) == 8
        assert socket.receive_json()["latest"]
    assert client.get("health").json()["synthetic"]
    assert client.get("ready").status_code == 200


@pytest.mark.parametrize(
    "kwargs",
    [
        {"n": 8},
        {"k": -1},
        {"dt": 1},
        {"dt": float("nan")},
        {"n": 129, "solver": "implicit", "dt": 0.001, "steps": 5000},
        {"sources": [{"x": 1.1}]},
    ],
)
def test_limits(kwargs):
    with pytest.raises(ValidationError):
        Experiment(**kwargs)


def test_controls(client):
    assert client.post("runs", json={"dt": 1}).status_code == 422
    r = client.post("runs", json={"steps": 30}).json()
    path = f"runs/{r['id']}"
    assert client.post("runs", json={}).status_code == 409
    assert client.post(path + "/pause").json()["status"] == "paused"
    assert client.post(path + "/pause").status_code == 409
    assert client.post(path + "/resume").json()["status"] == "running"
    assert client.post(path + "/stop").json()["status"] == "stopped"
    assert client.get("runs").json()[0]["id"] == r["id"]
    assert client.get("runs/999").status_code == 404


def test_frame(client):
    r = client.post("runs", json={"n": 15, "steps": 2, "solver": "implicit"}).json()
    path = f"runs/{r['id']}"
    for _ in range(40):
        if client.get(path).json()["status"] == "complete":
            break
        time.sleep(0.05)
    assert client.get(path).json()["steps"] == [0, 1, 2]
    frame = client.get(path + "/frame?step=2").json()
    assert len(frame["grid"]) == 225 and max(frame["grid"]) > 22
    assert client.get(path + "/frame?step=99").status_code == 404


def test_fault(client):
    body = {"name": "Test", "kind": "Voltage"}
    assert client.post("devices", json=body).status_code == 201
    assert client.post("devices", json=body).status_code == 409
    assert client.put("devices/Test", json={"fault": "failure"}).status_code == 200
    for _ in range(40):
        hits = client.get("alerts?open_only=true").json()
        if any(a["device"] == "Test" for a in hits):
            break
        time.sleep(0.05)
    hit = next(a for a in hits if a["device"] == "Test")
    assert hit["result"]["severity"] == "critical"
    assert client.put("alerts/" + str(hit["id"])).json()["ack"]
    assert client.put("devices/Test", json={"connected": False}).json()["state"] == "offline"
    assert "failed" in client.get("events?level=warning").text
    assert client.get("samples?device=Test&format=csv").text.startswith("device,")
    assert client.get("summary").json()
    assert client.put("settings", json={"threshold": 5}).status_code == 200
    assert client.get("state").json()["settings"]["threshold"] == 5
    assert (
        client.put(
            "settings", headers={"Origin": "https://elsewhere.invalid"}, json={}
        ).status_code
        == 403
    )


def test_calibration():
    def read(offset):
        d = Instrument("v", "Voltage", Config(offset=offset, delay=0), 42)
        return asyncio.run(d.read(0))

    assert read(3) - read(0) == pytest.approx(3)


def test_retry():
    d = Instrument("t", "Temperature", Config(fault="timeout"), 10)
    assert asyncio.run(d.poll(0, 0)) is None and d.due == 2
    assert asyncio.run(d.poll(2, 0)) is None and d.due == 6
    assert asyncio.run(d.poll(6, 0)) and d.state == "online" and not d.retries


def test_missing(client):
    lab = app.state.lab
    row = lab.transform(lab.devices["Temperature 01"], float("nan"), 10)
    assert row["value"] is None and row["result"]["health"] == 0


def test_rollback(store):
    store.init()
    with pytest.raises(KeyError):
        store.ingest([dict(device="Temperature 01", ts=0, result={}, value=0, version=None)])
    assert store.rows(select(samples)) == []


def test_etl(store):
    assert seed(store) == 600
    assert store.summary()[0]["valid"] == 563
    assert len(store.history(limit=10, offset=590)) == 10


def test_trend():
    d = Detector(train())
    for i in range(15):
        r = d.evaluate(i, Settings())
    assert r["severity"] == "critical" and "Z" in r["votes"] and "Forest" in r["votes"]
    assert r["mean"] == 7


def test_mcp(monkeypatch):
    async def fake(path, **params):
        if path == "state":
            return {
                "devices": [{"name": "v", "state": "online", "config": {"connected": True}}],
                "latest": {},
            }
        if path == "alerts":
            return [{"device": "v", "result": {"severity": "warning"}}]
        return {"peak": int(path[-1])}

    monkeypatch.setattr(server, "get", fake)
    assert len(asyncio.run(server.server.list_tools())) == 7
    assert asyncio.run(server.compare_runs(4, 2))["delta_c"] == 2
    assert asyncio.run(server.anomaly_summary())["counts"] == {"v / warning": 1}
    assert asyncio.run(server.connected_devices())["devices"]
    assert asyncio.run(server.device_health("v"))["state"] == "online"
    with pytest.raises(ValueError):
        asyncio.run(server.device_health("bad"))
