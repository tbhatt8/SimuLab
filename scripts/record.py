"""Record actual runs with Playwright's video recorder. Use a disposable lab."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

with TemporaryDirectory() as temp, sync_playwright() as p:
    b = p.chromium.launch(channel=os.getenv("CHROME_CHANNEL") or None)
    size = {"width": 1360, "height": 920}
    ctx = b.new_context(viewport=size, record_video_dir=temp, record_video_size=size)
    page = ctx.new_page()
    page.goto(os.getenv("LAB_URL", "http://localhost:8000"))
    page.locator(".js-plotly-plot").first.wait_for()

    def click(name):
        page.wait_for_timeout(1200)
        page.get_by_role("button", name=name, exact=True).click()

    click("Voltage")
    click("New simulation")
    click("Start run")
    expect(page.get_by_text("complete", exact=False).first).to_be_visible(timeout=40000)
    click("3D surface")
    page.wait_for_timeout(2400)
    click("Historical analytics")
    page.wait_for_timeout(1600)
    ctx.close()
    Path("assets").mkdir(exist_ok=True)
    page.video.save_as("assets/demo.webm")
    b.close()
