"""Validate a 2D performance plan, then bundle its images into an offline storyboard."""
import argparse
import base64
import hashlib
import html
import json
import math
from pathlib import Path

MIME = {".png": "image/png", ".webp": "image/webp", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


def value(n, label, minimum=0):
    if type(n) not in (int, float) or not math.isfinite(n) or n < minimum:
        raise ValueError(f"Invalid {label}")
    return n


def text(s, label):
    if not isinstance(s, str) or not s.strip():
        raise ValueError(f"Missing {label}")
    return s


def validate(plan):
    if plan.get("schema") != 1 or plan.get("mode") not in ("in-place", "root-motion"):
        raise ValueError("Expected a version 1 plan and an explicit travel mode")
    fps = value(plan["fps"], "frame rate", 1)
    for k in ("character", "camera", "scale"):
        text(plan[k], k)
    for k in ("seat_height_m", "seat_center_behind_start_m"):
        if k in plan:
            value(plan[k], k, 0.001)
    if not isinstance(plan["clips"], dict) or not plan["clips"]:
        raise ValueError("At least one clip is required")
    for name, clip in plan["clips"].items():
        text(name, "clip name")
        text(clip["cue"], "pose direction")
        total = fps * value(clip["duration_s"], "duration", 1 / fps)
        value(clip["travel_m"], "travel distance")
        if not math.isclose(total, round(total), abs_tol=1e-6) or type(clip["loop"]) is not bool:
            raise ValueError(f"{name} needs an integer frame count and true or false for loop")
        beats = clip["beats"]
        if not beats or beats[0][0] != 0 or beats[-1][0] != round(total):
            raise ValueError(f"{name} must start at 0 and end at frame {round(total)}")
        last = -1
        for frame, note in beats:
            if type(frame) is not int or frame <= last:
                raise ValueError(f"{name} needs increasing integer frame offsets")
            last = frame
            text(note, "pose label")


def render(plan, images):
    """Image names are relative to the supplied art root. Absent poses remain visible gaps."""
    validate(plan)
    root = images.resolve(strict=True)
    media, evidence, missing, sections = {}, {}, [], []
    esc = html.escape
    for name, clip in plan["clips"].items():
        picture = clip.get("art", "")
        if picture:
            path = (root / picture).resolve()
            if Path(picture).is_absolute() or not path.is_relative_to(root):
                raise ValueError("Pose image must be inside the art folder")
        if not picture or not path.is_file():
            missing.append(name)
            art = '<div class="absent">Pose image needed</div>'
        else:
            mime = MIME.get(path.suffix.lower())
            if not mime:
                raise ValueError("Use PNG, JPEG or WebP pose images")
            if picture not in media:
                raw = path.read_bytes()
                evidence[picture] = hashlib.sha256(raw).hexdigest()
                media[picture] = "data:" + mime + ";base64," + base64.b64encode(raw).decode("ascii")
            art = '<img src="' + media[picture] + '" alt="' + esc(name) + ' · 2D reference">'
        steps = "".join(f"<li><b>{frame / plan['fps']:.2f} s</b><span>{esc(note)}</span><small>F{frame}</small></li>"
                        for frame, note in clip["beats"])
        policy = "Loop" if clip["loop"] else "Play once"
        travel = (f" · {clip['travel_m']/clip['duration_s']:.2f} m/s" if clip["travel_m"] else "")
        sections.append(f'<article><figure>{art}</figure><div><small>{policy} · {clip["duration_s"]:g} s{travel}</small>'
                        f'<h2>{esc(name)}</h2><p>{esc(clip["cue"])}</p><ol>{steps}</ol></div></article>')
    status = "Draft · missing art for " + ", ".join(missing) if missing else "2D pose references"
    seat = ""
    if "seat_height_m" in plan:
        seat += f" Seat top {plan['seat_height_m'] * 100:g} cm above the floor."
    if "seat_center_behind_start_m" in plan:
        seat += f" Seat center {plan['seat_center_behind_start_m'] * 100:g} cm behind the starting point."
    title = esc(plan["character"])
    page = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · 2D storyboard</title><style>
*{{box-sizing:border-box}}body{{margin:0 auto;padding:4vw;max-width:1280px;background:#f6f4ef;color:#282a29;font:16px/1.5 system-ui}}
header{{max-width:76ch;margin-bottom:32px}}h1,h2{{font:normal clamp(36px,5vw,64px)/1.1 Georgia,serif;margin:10px 0;letter-spacing:-.04em}}
h2{{font-size:34px}}small{{font-weight:600;letter-spacing:.04em;color:#663688}}
article{{break-inside:avoid;margin:22px 0;display:grid;grid-template-columns:1.15fr 1fr;gap:2.5vw;background:white;border-radius:14px;overflow:hidden}}
article>div{{padding:25px 25px 25px 0}}figure{{margin:0;display:grid;place-items:center;background:#e6e4e3}}
img{{width:100%;object-fit:contain;max-height:530px;display:block}}ol{{list-style:none;margin:0;padding:0}}
li{{display:grid;grid-template-columns:4.5em 1fr 3em;align-items:baseline;gap:8px;font-size:14px;padding:10px 0;border-top:1px solid #e5e1e6}}
li small{{text-align:right}}li b{{font-variant-numeric:tabular-nums}}.absent{{padding:40px;color:#80401a}}
@media(max-width:740px){{article{{display:block}}article>div{{padding:18px}}}}
</style><header><small>ANIMATE REFERENCE · CODEX · {esc(status)}</small><h1>{title}</h1>
<p>{esc(plan['camera'])} {esc(plan['scale'])}{seat}</p><b>{plan['fps']:g} fps · {esc(plan['mode'])}</b>
<p>Frame numbers start at zero. These timings are proposed targets. Compare them with the actual exported actions before connecting playback.</p></header>
{''.join(sections)}</html>"""
    return page, {"art_sha256": evidence, "missing_art": missing}


def build(plan_path, images, output):
    plan = json.loads(plan_path.read_text(encoding="utf-8-sig"))
    page, report = render(plan, images)
    output.mkdir(parents=True, exist_ok=False)
    (output / "index.html").write_text(page, encoding="utf8")
    for name, data in (("performance", plan), ("report", report)):
        (output / (name + ".json")).write_text(json.dumps(data, indent=2, ensure_ascii=False)+"\n", encoding="utf8")
    print(f"{output / 'index.html'} · {len(plan['clips'])} clips · {len(report['missing_art'])} missing images")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("plan", "images", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    try:
        build(args.plan, args.images, args.output)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        parser.error(str(exc))
