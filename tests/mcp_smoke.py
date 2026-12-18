"""Exercise the stdio protocol with the live HTTP backend."""

import asyncio
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def smoke():
    params = StdioServerParameters(
        command=sys.executable,
        args=["mcp-server/server.py"],
        env={"LAB_URL": os.getenv("LAB_URL", "http://127.0.0.1:8000")},
    )
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        assert len((await session.list_tools()).tools) == 7
        for tool, args in [
            ("connected_devices", {}),
            ("device_health", {"name": "Temperature 01"}),
            ("recent_samples", {"name": "Temperature 01"}),
            ("anomaly_summary", {}),
            ("system_diagnostics", {}),
            ("simulation_results", {}),
        ]:
            result = await session.call_tool(tool, args)
            assert result.structured_content, result.content
            print(tool, "OK")
        runs = result.structured_content["runs"]
        if len(runs) >= 2:
            result = await session.call_tool(
                "compare_runs", {"left": runs[0]["id"], "right": runs[1]["id"]}
            )
            assert "delta_c" in result.structured_content
            print("compare_runs OK")


if __name__ == "__main__":
    asyncio.run(smoke())
