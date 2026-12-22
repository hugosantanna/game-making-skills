"""Offline browser smoke test for the Rio example. Optional original stays local."""

import argparse
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("page", type=Path)
parser.add_argument("--original", type=Path)
args = parser.parse_args()
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"))
    page = browser.new_page(offline=True)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(args.page.resolve().as_uri())
    expect(page.locator("#hero")).to_be_visible()
    expect(page.locator("tbody tr")).to_have_count(5)
    expect(page.locator("#rms")).to_have_text("2.00 px")
    for width in (1200, 390):
        page.set_viewport_size({"width": width, "height": 800})
        page.locator("#fit").click()
        expect(page.locator("#render")).to_be_visible()
        page.locator("#marks").click()
        expect(page.locator("svg")).to_be_hidden()
        page.locator("#marks").click()
        page.locator("#zoom").click()
        assert page.locator("#stage").evaluate("e=>e.scrollWidth>e.clientWidth")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert page.locator("svg").bounding_box() == page.locator("#render").bounding_box()
        page.locator("#scene").click()
        expect(page.locator("#hero")).to_be_visible()
    page.locator("#fit").click()
    page.locator("#upload").set_input_files(
        {"name": "wrong.jpg", "mimeType": "image/jpeg", "buffer": b"wrong"}
    )
    expect(page.locator("#msg")).to_contain_text("differs")
    expect(page.locator("#blend")).to_be_disabled()
    if args.original:
        page.locator("#upload").set_input_files(args.original)
        expect(page.locator("#msg")).to_have_text("Original verified")
        page.locator("#blend").press("End")
        expect(page.locator("#photo")).to_have_css("opacity", "1")
        page.locator("#blend").press("Home")
        expect(page.locator("#photo")).to_have_css("opacity", "0")
    assert not errors, errors
    browser.close()
    print("Offline comparison passed")
