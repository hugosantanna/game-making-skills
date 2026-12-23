"""Render synchronized surface and skeleton views from an offline Three.js review."""
import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile


def capture(page, clip, meta, fps, directory, joint):
    page.locator("nav button").filter(has_text="Sit down" if clip=="SitDown" else clip).first.click()
    if page.locator("body").get_attribute("data-clip") != clip:
        raise ValueError(f"Could not select {clip}")
    slider = page.locator('input[type=range]')
    duration = float(slider.get_attribute("max"))
    if abs(duration-meta["duration_s"]) > .0001:
        raise ValueError(f"Duration mismatch for {clip}")
    count = round(fps*duration)
    if count < 1 or not math.isclose(fps*duration, count, abs_tol=.001):
        raise ValueError(f"Expected a whole frame count for {clip}")
    if clip in ("Walk","SitDown"):
        page.locator("#side").click()
        page.locator("#guide").click()
    # Hold a one-shot's final contact for half a second. Do not double the seam of a loop.
    times = list(range(count))
    if not meta["loop"]:
        times.extend([count] * max(1, round(fps/2)))
    for layer in ("surface","bones"):
        if layer == "bones":
            page.locator("#rig").click()
            if joint:
                page.locator("#joint").select_option(label=joint, timeout=4000)
        last = None
        for i, frame in enumerate(times):
            destination = directory/f"{layer}-{i:05}.jpg"
            if frame == last:
                shutil.copyfile(directory/f"{layer}-{i-1:05}.jpg", destination)
                continue
            actual = slider.evaluate("""async (s,t)=>{
                s.value=t;s.dispatchEvent(new Event('input'));
                await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
                return document.querySelector('#frame').value
            }""",frame/fps)
            if actual != f"F{frame}":
                raise ValueError(f"Frame offset {actual}, expected {frame}")
            page.screenshot(path=destination,type="jpeg",quality=94)
            last = frame
        print(layer, len(times), "frames", flush=True)


def record(args):
    from playwright.sync_api import sync_playwright
    target = args.output.resolve()
    if target.suffix.lower() != ".mp4" or target.exists():
        raise ValueError("Choose an unused MP4 path")
    report = args.report or args.page.with_name("motion.json")
    timing = json.loads(report.read_text(encoding="utf-8-sig"))
    fps = float(timing["fps"])
    if not 1 <= fps <= 240:
        raise ValueError("Invalid capture frame rate")
    clip = timing["clips"][args.clip]
    if not shutil.which(args.ffmpeg):
        raise ValueError("FFmpeg is required for MP4 review exports")
    with tempfile.TemporaryDirectory(prefix="motion-check-") as tmp:
        directory = Path(tmp)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=args.chrome, args=["--enable-unsafe-swiftshader"])
            try:
                page = browser.new_page(offline=True, viewport={"width":960,"height":820})
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(args.page.resolve(strict=True).as_uri())
                page.wait_for_function("Number(document.body.dataset.bones)>0", timeout=30000)
                capture(page,args.clip,clip,fps,directory,args.joint)
                if errors:
                    raise ValueError(errors[0])
            finally:
                browser.close()
        inputs = [opt for prefix in ("surface","bones")
                  for opt in ("-framerate",str(fps),"-i",str(directory/f"{prefix}-%05d.jpg"))]
        video = directory/"review.mp4"
        subprocess.run([args.ffmpeg,"-hide_banner","-loglevel","error","-nostdin","-n",*inputs,
                        "-filter_complex","[0:v][1:v]hstack=inputs=2[v]","-map","[v]",
                        "-c:v","libx264","-threads","4","-crf","17","-pix_fmt","yuv420p",
                        "-movflags","+faststart",str(video)], check=True)
        with video.open("rb") as source, target.open("xb") as output:
            shutil.copyfileobj(source, output)
        print(target)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("page",type=Path)
    cli.add_argument("output",type=Path)
    cli.add_argument("--report",type=Path)
    cli.add_argument("--clip",default="Walk")
    cli.add_argument("--joint")
    cli.add_argument("--chrome")
    cli.add_argument("--ffmpeg", default="ffmpeg")
    try:
        record(cli.parse_args())
    except (KeyError, ValueError, OSError, subprocess.CalledProcessError) as e:
        cli.error(str(e))
