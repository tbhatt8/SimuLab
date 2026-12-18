"""Run against a disposable lab. Captures the real UI with --capture."""

import os
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

url = os.getenv("LAB_URL", "http://localhost:8000")


def exercise():
    expect.set_options(timeout=35000)
    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel=os.getenv("CHROME_CHANNEL") or None,
            args=["--enable-unsafe-swiftshader"],
        )
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(45000)

        def button(name):
            page.get_by_role("button", name=name, exact=True).click()

        def shot(name):
            if "--capture" in sys.argv:
                Path("assets").mkdir(exist_ok=True)
                page.wait_for_timeout(550)
                page.screenshot(path=f"assets/{name}.png")

        page.goto(url)
        expect(page.get_by_text("Stream connected")).to_be_visible()
        page.locator(".js-plotly-plot").first.wait_for()
        shot("overview")
        button("New simulation")
        button("Start run")
        expect(page.get_by_text("running", exact=False).first).to_be_visible()
        button("Pause")
        button("Resume")
        expect(page.get_by_text("complete", exact=False).first).to_be_visible()
        shot("studio")
        button("3D surface")
        page.wait_for_timeout(1200)
        shot("surface")
        with page.expect_download() as dl:
            button("Export frame")
        assert dl.value.suggested_filename == "plate.json"
        button("Devices")
        fault = page.get_by_label("Fault injection")
        try:
            fault.select_option("failure")
            button("Apply configuration")
            expect(page.get_by_text("failed ·", exact=False).first).to_be_visible()
            button("Diagnostics")
            expect(page.get_by_text("No sample received", exact=False).first).to_be_visible()
            shot("diagnostics")
        finally:
            button("Devices")
            fault.select_option("normal")
            button("Apply configuration")
        expect(page.get_by_text("online ·", exact=False).first).to_be_visible()
        button("Historical analytics")
        page.get_by_role("button", name="Inspect").first.wait_for()
        button("Overview")
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_function("document.documentElement.scrollWidth <= 390")
        assert page.evaluate("document.documentElement.scrollWidth") <= 390
        assert not errors, errors
        browser.close()
        print("PASS: stream, solver, playback export, fault, recovery, history, mobile width")


if __name__ == "__main__":
    exercise()
