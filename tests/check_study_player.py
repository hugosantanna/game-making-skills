"""Smoke-test a study player in a completely offline Chromium session."""

from pathlib import Path
import argparse
import base64
import hashlib
import re
from playwright.sync_api import sync_playwright


def check(movie, page_path, executable=None):
    movie, page_path = Path(movie).resolve(), Path(page_path).resolve()
    src = page_path.read_text(encoding="utf-8")
    data = re.search('data:video/mp4;base64,([^"]+)', src)[1]
    assert (
        hashlib.sha256(base64.b64decode(data)).digest()
        == hashlib.sha256(movie.read_bytes()).digest()
    )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=executable)
        page = browser.new_page(
            offline=True,
            reduced_motion="reduce",
            viewport={"width": 924, "height": 920},
        )
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "request",
            lambda r: errors.append(r.url[:90])
            if r.url.startswith(("http:", "https:"))
            else None,
        )
        page.set_default_timeout(8000)
        page.goto(page_path.as_uri())
        page.wait_for_function("document.querySelector('video').readyState >= 1")
        v = page.locator("#film")
        assert v.evaluate("el=>el.paused && el.muted")
        assert page.locator("nav img").evaluate_all(
            "els=>els.every(e=>e.naturalWidth>0)"
        )
        assert page.locator("#save").get_attribute("download") == movie.name
        count = int(page.locator("#seek").get_attribute("max")) + 1
        duration = v.evaluate("el=>el.duration")
        rate = count / duration
        buttons = page.locator("nav button")
        for i in reversed(range(buttons.count())):
            b = buttons.nth(i)
            target = int(b.get_attribute("data-frame")) / rate
            b.click()
            page.wait_for_function(
                "()=>!film.paused&&!film.seeking&&film.readyState>=2"
            )
            page.locator("#play").click()
            assert b.get_attribute("aria-current") == "true"
            assert target - 0.01 <= v.evaluate("el=>el.currentTime") < target + 0.85
        print("Video and chapters", count, duration, rate, buttons.count())
        first, second = map(
            int, buttons.evaluate_all("els=>els.slice(0,2).map(b=>b.dataset.frame)")
        )
        page.locator("#repeat").click()
        assert page.locator("#repeat").get_attribute("aria-pressed") == "true"
        page.evaluate("t=>{film.currentTime=t;film.play()}", (second - 3) / rate)
        page.wait_for_function(
            "t=>!film.seeking && !film.paused && film.currentTime<t",
            arg=(first + 15) / rate,
        )
        page.locator("#play").click()
        page.locator("#repeat").click()
        page.locator("#seek").evaluate(
            "(s,f)=>{s.value=f;s.dispatchEvent(new Event('input'))}", second + 3
        )
        page.wait_for_function("()=> !film.seeking")
        assert buttons.nth(1).get_attribute("aria-current") == "true"
        bounds = v.bounding_box()
        x, y = (
            bounds["x"] + bounds["width"] * 0.18,
            bounds["y"] + bounds["height"] * 0.42,
        )
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + bounds["width"] * 0.25, y, steps=4)
        page.mouse.up()
        page.wait_for_function("()=> !film.seeking")
        assert int(page.locator("#seek").input_value()) > second + 3
        assert v.evaluate("el=>el.paused")
        page.evaluate("()=>document.activeElement.blur()")
        old = int(page.locator("#seek").input_value())
        page.keyboard.press("ArrowRight")
        page.wait_for_function("()=> !film.seeking")
        assert int(page.locator("#seek").input_value()) == old + 1
        page.keyboard.press("Space")
        page.wait_for_function("()=> !film.paused")
        page.keyboard.press("Space")
        for width in (320, 360, 390, 540, 611, 728, 930, 1400):
            page.set_viewport_size({"width": width, "height": 850})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                width
            )
            assert v.bounding_box()["width"] > 230
        assert not errors, errors
        print(
            "Offline film matches its source. Checked chapter loops, scrubbing, drag, arrow keys and eight viewport widths."
        )
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("movie")
    parser.add_argument("page")
    parser.add_argument("--chrome")
    opt = parser.parse_args()
    check(opt.movie, opt.page, opt.chrome)
