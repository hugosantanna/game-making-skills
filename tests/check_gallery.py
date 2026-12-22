"""Optional local gallery smoke test. Requires Playwright and Chromium."""
from pathlib import Path
import os
import sys
from playwright.sync_api import sync_playwright

gallery = Path(sys.argv[1]).resolve().as_uri()
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, executable_path=os.environ.get("CHROMIUM_BIN"))
    for width, height in ((1440, 1024), (728, 900), (390, 844)):
        page = browser.new_page(viewport={"width": width, "height": height}, offline=True)
        issues = []
        page.on("pageerror", lambda e: issues.append(str(e)))
        page.goto(gallery)
        assert page.locator("article").count() == 24
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        for photo in page.locator("article img").all():
            photo.scroll_into_view_if_needed()
            photo.evaluate("async img => {await img.decode(); if(img.naturalWidth<1000) throw Error(img.src)}")
        page.locator("nav").get_by_text("Head", exact=True).click()
        assert page.locator("article:visible").count() == 11
        page.locator("#head-front button").click()
        page.locator("#head-profile-right .photo").click()
        assert page.locator("dialog[open] figure").count() == 2
        assert page.locator("#next").is_enabled()
        page.locator("#in").click()
        assert page.locator("#fit").inner_text().startswith("150%")
        panes = page.locator(".window")
        bb = panes.first.bounding_box()
        assert bb["height"]>100
        x, y = bb["x"]+bb["width"]/2, bb["y"]+bb["height"]/2
        page.mouse.move(x,y)
        page.mouse.down()
        page.mouse.move(x+36, y+12, steps=3)
        page.mouse.up()
        effects = page.locator("dialog img").evaluate_all("els => els.map(el => el.style.transform)")
        assert effects[0] == effects[1] and not effects[0].startswith("translate(0%"), effects
        page.keyboard.press("Escape")
        page.locator("nav").get_by_text("Body", exact=True).click()
        page.locator("#body-front .pin").click()
        page.keyboard.press("ArrowRight")
        assert page.locator("dialog figure").last.locator("img").get_attribute("alt") == "Body three quarter right"
        page.locator("#close").click()
        page.locator("nav").get_by_text("All", exact=True).click()
        page.locator("#head-front button").click()
        page.locator("#body-back .photo").click()
        assert page.locator("dialog figure").count() == 1
        page.locator("#close").click()
        page.locator("#orbit").click()
        for shot in ["front", "three-quarter-right", "profile-right", "rear-right", "back", "rear-left",
                     "profile-left", "three-quarter-left", "front"]:
            names = page.locator("dialog img").evaluate_all("imgs => imgs.map(img => img.getAttribute('src'))")
            assert names == [f"images/head-{shot}.png", f"images/body-{shot}.png"], names
            page.keyboard.press("ArrowRight")
        page.locator("#close").click()
        assert not issues, issues
        print(f"{width}: 24 originals, group filtering, pin / unpin, synced zoom, pan, arrows, close and paired turn passed")
        page.close()
    browser.close()
