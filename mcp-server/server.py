"""Read-only MCP facade. Start with python mcp-server/server.py."""

import os
from typing import Annotated

import httpx
from mcp.server.mcpserver import MCPServer
from pydantic import Field

server = MCPServer("SimuLab")
Id = Annotated[int, Field(gt=0)]
Limit = Annotated[int, Field(ge=1, le=200)]
Name = Annotated[str, Field(min_length=1, max_length=40)]


async def get(path, **params):
    async with httpx.AsyncClient(
        base_url=os.getenv("LAB_URL", "http://127.0.0.1:8000").rstrip("/") + "/api/v1/",
        timeout=6,
    ) as client:
        try:
            response = await client.get(path, params=params)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as exc:
            raise ValueError(f"Lab returned {exc.response.status_code} for {path}") from exc
        except httpx.RequestError as exc:
            raise ValueError("Lab API unavailable") from exc


@server.tool(structured_output=True)
async def connected_devices() -> dict[str, object]:
    """List enabled virtual instruments including failed devices."""
    return {
        "devices": [d for d in (await get("state"))["devices"] if d["config"]["connected"]]
    }


@server.tool(structured_output=True)
async def device_health(name: Name) -> dict[str, object]:
    """Return the latest measured synthetic sample and its diagnostic evidence."""
    s = await get("state")
    for d in s["devices"]:
        if d["name"] == name:
            return {"state": d["state"], "latest": s["latest"].get(name)}
    raise ValueError("Unknown device")


@server.tool(structured_output=True)
async def recent_samples(name: Name, limit: Limit = 20) -> dict[str, object]:
    """Newest synthetic readings first, with Unix timestamps."""
    return {"samples": await get("samples", device=name, limit=limit)}


@server.tool(structured_output=True)
async def simulation_results(limit: Limit = 10) -> dict[str, object]:
    """List recent run configurations and final or current peaks in Celsius."""
    return {"runs": await get("runs", limit=limit)}


@server.tool(structured_output=True)
async def compare_runs(left: Id, right: Id) -> dict[str, object]:
    """Compare two recorded peaks. Delta is left minus right in Celsius."""
    a, b = await get(f"runs/{left}"), await get(f"runs/{right}")
    return {"left": a, "right": b, "delta_c": a["peak"] - b["peak"]}


@server.tool(structured_output=True)
async def anomaly_summary(limit: Limit = 50) -> dict[str, object]:
    """Group recent alert samples by device and severity."""
    rows = await get("alerts", limit=limit)
    counts = {}
    for row in rows:
        key = row["device"] + " / " + row["result"]["severity"]
        counts[key] = counts.get(key, 0) + 1
    return {"counts": counts, "latest": rows[:3]}


@server.tool(structured_output=True)
async def system_diagnostics() -> dict[str, object]:
    """Read model version, readiness and aggregate sensor quality."""
    return {"ready": await get("ready"), "summary": await get("summary")}


if __name__ == "__main__":
    server.run()
