"""Offline Three.js runtime smoke test for the four Edda motions."""
from pathlib import Path
import argparse
import json
from playwright.sync_api import sync_playwright

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('page',type=Path)
parser.add_argument('--chrome')
parser.add_argument('--report',type=Path,help="The motion.json used to build the page")
args=parser.parse_args()
report_path=args.report or args.page.with_name("motion.json")
timing=json.loads(report_path.read_text(encoding="utf-8-sig")) if report_path.is_file() else {}
clips=timing.get("clips",{})
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=args.chrome,args=['--enable-unsafe-swiftshader'])
    page=browser.new_page(offline=True,viewport={'width':960,'height':820})
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)[:400]))
    page.on('console',lambda msg:errors.append(msg.text[:400]) if msg.type=='error' else None)
    page.goto(args.page.resolve().as_uri())
    try:
        page.wait_for_function("Number(document.body.dataset.skins)>0",timeout=20000)
        print(page.evaluate("({...document.body.dataset})"))
        for name,default in [('Idle',3),('Walk',1),('SitDown',1.8),('Wave',2.4)]:
            label='Sit down' if name=='SitDown' else name
            seconds=clips.get(name,{}).get('duration_s',default)
            page.get_by_role('button',name=label,exact=True).click()
            page.wait_for_function("Number(document.querySelector('input').value)>0",timeout=9000)
            slider=page.locator('input')
            assert abs(float(slider.get_attribute("max"))-seconds)<.0001
            slider.evaluate("(s,t)=>{s.value=t;s.dispatchEvent(new Event('input'))}",seconds*(.99 if label=='Sit down' else .38))
            page.wait_for_function("document.querySelector('#toggle').textContent==='Play'")
            page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
            page.screenshot(path=args.page.parent/(label+'.jpg'),quality=90,type='jpeg')
            assert page.locator("body").get_attribute("data-clip")==name
            if name=="Walk":
                fps=timing.get("fps",30)
                page.locator("#speed").select_option(".25")
                page.locator("#guide").click()
                assert page.locator("#guide").get_attribute("aria-pressed")=="true"
                if clips.get(name,{}).get("travel_m"):
                    assert f"{clips[name]['travel_m']/seconds:.2f} m/s" in page.locator("#guide").inner_text()
                page.locator("#side").click()
                before=round(float(slider.input_value())*fps)
                current=slider.input_value()
                page.locator("#rig").click()
                assert page.locator("#rig-readout").is_visible()
                assert page.locator("#joint option").count()==int(page.locator("body").get_attribute("data-bones"))>0
                page.locator("#joint").select_option(label='Foot.R')
                page.wait_for_function("document.querySelector('#joint-value').value.includes('Z ')")
                page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
                pos=page.locator("#joint-value").inner_text()
                assert len(pos.splitlines())==3 and 'NaN' not in pos
                assert slider.input_value()==current
                page.screenshot(path=args.page.parent/"Skeleton.jpg",quality=90,type="jpeg")
                if page.locator("#compare").is_visible():
                    page.locator("#compare").click()
                    page.wait_for_function("document.querySelector('#source').naturalWidth>0")
                    assert '2D reference' in page.locator("#reference-label").inner_text()
                    assert slider.input_value()==current and page.locator("body").get_attribute("data-clip")=="Walk"
                    page.locator("#compare").click()
                    page.locator("#side").click()
                page.locator("#next").click()
                page.wait_for_function("f=>document.querySelector('#frame').value==='F'+f",arg=before+1)
                assert page.locator("#joint-value").inner_text()!=pos,"Foot.R did not move between walk samples"
                page.locator("#prev").click()
                page.wait_for_function("f=>document.querySelector('#frame').value==='F'+f",arg=before)
                page.locator("#rig").click()
                assert not page.locator("#rig-readout").is_visible()
                page.screenshot(path=args.page.parent/"Contact.jpg",quality=90,type="jpeg")
                page.locator("#guide").click()
                page.locator("#speed").select_option("1")
                page.locator("#reset").click()
            if name in ("Wave","SitDown"):
                slider.evaluate("(s,t)=>{s.value=t;s.dispatchEvent(new Event('input'))}",seconds-.05)
                page.locator("#toggle").click()
                page.wait_for_function("document.querySelector('#toggle').textContent==='Replay'",timeout=8000)
                assert abs(float(slider.input_value())-seconds)<.002
                page.locator("#toggle").click()
                page.wait_for_function("s=>Number(document.querySelector('input').value)<s/2",arg=seconds,timeout=8000)
        page.get_by_role('button',name='Reset view').click()
        if page.locator("#compare").is_visible():
            page.locator("#compare").click()
            page.locator("#framing").click()
            page.wait_for_function("document.querySelector('#source').naturalWidth>0")
            page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
            page.screenshot(path=args.page.parent/"Closeup.jpg",quality=92,type="jpeg")
            page.locator("#framing").click()
            page.locator("#compare").click()
        page.set_viewport_size({"width":390,"height":844})
        page.wait_for_function("document.querySelector('canvas').clientWidth===390")
        assert page.locator("footer").evaluate("e=>e.getBoundingClientRect().right<=innerWidth")
        assert page.evaluate("document.querySelector('nav').getBoundingClientRect().bottom <= document.querySelector('footer').getBoundingClientRect().top")
        page.screenshot(path=args.page.parent/"Mobile.jpg",type="jpeg")
        assert not errors,errors
        print("Offline playback, four clip ranges, replay, stepping, live skeleton, joint positions, reference, ground guide and mobile layout passed")
    finally:
        print(errors[:4])
        browser.close()
