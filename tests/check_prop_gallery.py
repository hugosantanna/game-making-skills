"""Exercise the bronze-lamp gallery locally with Playwright and Chromium."""

import json
import os
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright


def check(page, gallery, views, angles):
    issues = []
    page.on("pageerror", lambda error: issues.append(str(error)))
    page.goto(gallery.as_uri())
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    assert page.locator("article").count() == len(views)
    for key, view in views.items():
        card = page.locator("#view-" + key)
        assert card.get_attribute("data-origin") == ("Photo" if view["source"] else "Generated")
        img = card.locator("img")
        img.scroll_into_view_if_needed()
        assert img.get_attribute("src") == view["file"]
        assert img.evaluate("async i => {await i.decode(); return [i.naturalWidth, i.naturalHeight]}") == [
            view["width"], view["height"]
        ]

    def shown():
        return page.locator("dialog[open] img").evaluate_all("els => els.map(e => e.getAttribute('src'))")

    def click_group(name):
        page.locator("nav").get_by_text(name, exact=True).click()

    def urls(*ids):
        return [views[k]["file"] for k in ids]

    # The origin filter also controls which cards are allowed on the turntable.
    source = page.get_by_label("Image origin")
    source.select_option("supplied")
    assert page.locator("article:visible").count() == sum(bool(v["source"]) for v in views.values())
    page.locator("#orbit").click()
    photos = [k for k in angles if views[k]["source"]]
    for key in photos + photos[:1]:
        assert shown() == urls(key)
        page.keyboard.press("ArrowRight")
    page.keyboard.press("Escape")
    click_group("State")
    assert page.locator("article:visible").count() == 1
    page.locator("#view-alternate .pin").click()
    click_group("Form")
    page.locator("#view-top .photo").click()
    assert shown() == urls("alternate", "top")
    page.locator("#in").click()
    assert page.locator("#fit").inner_text().startswith("150%")
    box = page.locator(".window").first.bounding_box()
    assert box["height"] > 80
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 32, y + 14, steps=3)
    page.mouse.up()
    transforms = page.locator("dialog img").evaluate_all("els => els.map(e => e.style.transform)")
    assert transforms[0] == transforms[1] and not transforms[0].startswith("translate(0%")
    page.locator("#fit").click()
    assert page.locator("#out").is_disabled()
    page.locator("#close").click()
    click_group("All")
    page.locator("#view-alternate .pin").click()
    assert page.locator(".pin[aria-pressed=true]").count() == 0

    # Show every reference in actual attachment order even under the generated-only filter.
    source.select_option("generated")
    assert page.locator("article:visible").count() == sum(not v["source"] for v in views.values())
    for key, rec in views.items():
        refs = rec["shot"]["references"]
        if not refs:
            continue
        page.locator(f"#view-{key} .inputs").click()
        for ref in refs + refs[:1]:
            assert shown() == urls(ref, key)
            page.keyboard.press("ArrowRight")
        page.keyboard.press("Escape")
    source.select_option("all")
    page.locator("#orbit").click()
    page.locator("#opposite").click()
    for i, key in enumerate(angles + angles[:1]):
        assert shown() == urls(key, angles[(i + 4) % 8])
        page.keyboard.press("ArrowRight")
    page.locator("#opposite").click()
    page.keyboard.press("ArrowLeft")
    assert shown() == urls(angles[0])
    page.locator("#close").click()
    assert not issues, issues
    print(f'{page.viewport_size["width"]}: {len(views)} files, filters, paired zoom, sources and opposite angles passed')


def main(gallery):
    manifest = json.loads(gallery.with_name("manifest.json").read_text(encoding="utf-8"))
    views = {v["shot"]["id"]: v for v in manifest["views"]}
    angles = manifest["coverage"]["Form"]["level_ids"]
    assert manifest["status"] == "complete" and len(angles) == 8 and len(views) == len(manifest["views"])
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=os.environ.get("CHROMIUM_BIN"))
        for width, height in ((1440, 1024), (728, 900), (390, 844)):
            page = browser.new_page(viewport={"width": width, "height": height}, offline=True)
            check(page, gallery, views, angles)
            page.close()
        browser.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
