"""Test the actual exported WebGL viewer in offline Chromium, including direct dragging."""

import hashlib
import json
import os
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright


def check(browser, path, width, touch):
    messages = []
    page = browser.new_page(viewport={"width": width, "height": 970}, has_touch=touch, offline=True,
                            reduced_motion="reduce", device_scale_factor=1)
    page.on("pageerror", lambda exc: messages.append(str(exc)))
    requests = []
    page.on("request", lambda req: requests.append(req.url))
    page.goto(path.as_uri())
    canvas = page.locator("#scene")
    page.wait_for_function("""() => document.querySelector('#scene').dataset.ready ||
                            !document.querySelector('#problem').hidden""", timeout=30000)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    assert not page.locator("#problem").is_visible(), page.locator("#problem").inner_text()
    assert len(requests) == 1, requests
    info = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
    assert info["html_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert info["moving"] and info["fixed"]
    box = canvas.bounding_box()
    assert box and box["height"] > 250
    client = page.context.new_cdp_session(page) if touch else None

    def grip():
        x, y = map(float, canvas.get_attribute("data-handle").split(","))
        return box["x"] + x, box["y"] + y

    def fraction():
        return float(canvas.get_attribute("data-fraction"))

    def drag(steps):
        x, y = grip()
        if touch:
            client.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
        else:
            page.mouse.move(x, y)
            page.mouse.down()
        values = []
        for dx, dy in steps:
            if touch:
                client.send("Input.dispatchTouchEvent", {"type": "touchMove",
                            "touchPoints": [{"x": x + dx, "y": y + dy}]})
            else:
                page.mouse.move(x + dx, y + dy, steps=3)
            values.append(fraction())
        if touch:
            client.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        else:
            page.mouse.up()
        assert values[-1] == fraction()
        return values

    def pixels():
        # Capture only the canvas, excluding text and controls. A label change cannot satisfy this test.
        return canvas.evaluate("""e => {
          let g=e.getContext('webgl2'),p=new Uint8Array(e.width*e.height*4);
          g.readPixels(0,0,e.width,e.height,g.RGBA,g.UNSIGNED_BYTE,p);
          let h=17,n=0;
          for(let i=0;i<p.length;i+=4){
            if(p[i+3])n++;
            h=(Math.imul(31,h)+p[i]+p[i+1]*3+p[i+2]*7+p[i+3])|0;
          } return [h,n];
        }""")

    assert fraction() == 0
    closed = pixels()
    assert closed[1] > 1000
    a, b, c = drag([(0, -13), (0, -55), (0, -24)])
    assert 0 < a < c < b < 1, (a, b, c)
    held = pixels()
    assert held != closed and 0 < fraction() < 1
    assert drag([(0, -box["height"] * .50)])[-1] == 1
    assert page.locator("#angle").inner_text() == str(round(info["angle_deg"])) + "°"
    opened = pixels()
    assert opened != held and opened != closed
    assert drag([(0, box["height"]*.50)])[-1] == 0
    assert pixels() == closed, "Returning the lid to its seat changed the body or camera"
    # An oversized drag reverses as soon as the grip changes direction.
    full, back = drag([(0, -box["height"]*.49), (0, -box["height"]*.49+20)])
    assert full == 1 and 0 < back < full
    page.locator("#close").click()
    page.locator("#open").click()
    assert fraction() == 1
    canvas.press("ArrowDown")
    assert .94 < fraction() < .96
    canvas.press("Home")
    assert fraction() == 0
    for view in ("lid", "above", "object"):
        page.locator(f'[data-view="{view}"]').click()
        assert pixels()[1] > 1000
        assert 0 < drag([(0, -22)])[0] < 1
        page.locator("#close").click()
    assert pixels() == closed, "Full view changed after switching between the viewing angles"
    # Drag outside the moving assembly and confirm the camera changes without lifting the lid.
    x, y = box["x"] + 23, box["y"] + box["height"] * .4
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 82, y - 17, steps=3)
    page.mouse.up()
    assert fraction() == 0 and pixels() != closed
    page.locator('[data-view="object"]').click()
    assert pixels() == closed
    assert not messages, messages
    page.close()
    print(f"{width} px · {'touch' if touch else 'mouse'} · direct drag, reversal, partial hold, stops, keyboard and all angles passed")


if __name__ == "__main__":
    file = Path(sys.argv[1]).resolve()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=os.environ.get("CHROMIUM_BIN"))
        check(browser, file, 860, False)
        check(browser, file, 390, True)
        browser.close()
