"""Use only on an isolated demo instance. Restores original configs on exit."""

import argparse
import os
import time

import httpx


def demo(name):
    with httpx.Client(
        base_url=os.getenv("LAB_URL", "http://127.0.0.1:8000") + "/api/v1/", timeout=10
    ) as client:
        if name == "materials":
            for k, density, capacity, material in [
                (205, 2700, 900, "Aluminum"),
                (16, 8000, 500, "Steel"),
            ]:
                run = (
                    client.post(
                        "runs",
                        json=dict(k=k, density=density, capacity=capacity, name=material),
                    )
                    .raise_for_status()
                    .json()
                )
                for _ in range(120):
                    time.sleep(0.5)
                    r = client.get("runs/" + str(run["id"])).raise_for_status().json()
                    if r["status"] != "running":
                        break
                print(material, r["status"], r["peak"])
            return
        key = {"cooling": "Cooling", "surge": "Voltage"}.get(name, "Temperature") + " 01"
        path = "devices/" + key
        original = next(
            d
            for d in client.get("state").raise_for_status().json()["devices"]
            if d["name"] == key
        )["config"]
        try:
            client.put(path, json={"fault": name, "hz": 2}).raise_for_status()
            for _ in range(25):
                time.sleep(1)
                print(client.get("state").raise_for_status().json()["latest"].get(key))
        finally:
            client.put(path, json=original).raise_for_status()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(
        "scenario",
        choices=[
            "normal",
            "drift",
            "cooling",
            "failure",
            "timeout",
            "missing",
            "surge",
            "overheat",
            "materials",
        ],
    )
    demo(p.parse_args().scenario)
