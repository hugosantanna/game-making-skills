"""Check an art critique and turn it into a marked-up page. Local files only.

critique.py new FOLDER --asset NAME --stage STAGE --maker WHO --reviewer WHO --views IMAGE...
critique.py check FOLDER     validate critique.json, print the result, write index.html

The result is advice for the director and the user. It never records an approval.
"""
import argparse
import hashlib
import html
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

CATEGORIES = {
    "composition": "Composition and focus",
    "light": "Light and shade",
    "depth": "Depth and distance",
    "geometry": "Shape and construction",
    "materials": "Materials",
    "variety": "Variety",
    "ground": "Ground and contact",
    "wear": "Wear with a cause",
    "life": "Life and use",
    "period": "Period and place",
}
STAGES = ("baseline", "drawings", "model", "import", "world")
OWNERS = ("drawings", "model", "import", "world")
WHO = {"drawings": "Director, drawing", "model": "Claude in Blender",
       "import": "Codex in the engine", "world": "Codex in the engine"}
SEVERITY = ("blocker", "high", "medium", "low")
STOPS = ("blocker", "high")
TARGET = 9  # Docs/QUALITY_CONTROL.md


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def stored(path, folder):
    path = path.resolve(strict=True)
    try:
        return Path(os.path.relpath(path, folder)).as_posix()
    except ValueError:  # another drive
        return path.as_posix()


def new(a):
    folder = a.folder.resolve()
    target = folder / "critique.json"
    if target.exists():
        raise ValueError(f"{target} exists. Use a new folder for each round.")
    if a.maker.casefold() == a.reviewer.casefold():
        raise ValueError("The maker cannot review their own work.")
    views = [{"id": f"V{i}", "image": stored(p, folder), "sha256": digest(p),
              "camera": "", "light": "", "build": ""} for i, p in enumerate(a.views, 1)]
    folder.mkdir(parents=True, exist_ok=True)
    data = {"format": 1, "asset": a.asset, "stage": a.stage, "revision": a.revision,
            "maker": a.maker, "reviewer": a.reviewer,
            "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "summary": "", "views": views,
            "scores": {k: {"score": None, "why": ""} for k in CATEGORIES},
            "keep": [], "defects": [], "performance": "", "untested": []}
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(target)


def problems(d, folder):
    """Everything that makes a critique unusable, listed together."""
    bad = []
    need = lambda ok, message: ok or bad.append(message)
    need(d.get("format") == 1, "Unknown critique format.")
    for key in ("asset", "maker", "reviewer", "summary"):
        need(str(d.get(key) or "").strip(), f"Missing {key}.")
    need(d.get("stage") in STAGES, f"Stage must be one of {', '.join(STAGES)}.")
    need(str(d.get("maker", "")).casefold() != str(d.get("reviewer", "")).casefold(),
         "The maker cannot review their own work.")
    views = d.get("views") or []
    need(views, "Add at least one view.")
    ids = [v.get("id") for v in views]
    need(len(set(ids)) == len(ids), "View ids repeat.")
    for v in views:
        path = folder / str(v.get("image", ""))
        if not path.is_file():
            bad.append(f"{v.get('id')}: image is missing.")
        elif digest(path) != v.get("sha256"):
            bad.append(f"{v.get('id')}: image changed after the review began.")
        need(v.get("camera") and v.get("light"),
             f"{v.get('id')}: record the camera and the light so the view can be repeated.")
    scores = d.get("scores") or {}
    need(set(scores) == set(CATEGORIES), "Scores must cover exactly the ten categories.")
    for key, row in scores.items():
        n = row.get("score")
        need(n is None or (type(n) in (int, float) and 0 <= n <= 10), f"{key}: score 0 to 10 or null.")
        need(str(row.get("why") or "").strip(), f"{key}: say what in the picture supports this.")
    need(d.get("keep"), "Name at least one thing the next pass must protect.")
    seen = set()
    for x in d.get("defects") or []:
        name = x.get("id") or "defect"
        need(name not in seen, f"{name}: id repeats.")
        seen.add(name)
        need(x.get("severity") in SEVERITY, f"{name}: unknown severity.")
        need(x.get("category") in CATEGORIES, f"{name}: unknown category.")
        need(x.get("owner") in OWNERS, f"{name}: owner must be one of {', '.join(OWNERS)}.")
        need(x.get("status", "open") in ("open", "fixed"), f"{name}: status is open or fixed.")
        need(x.get("view") in ids, f"{name}: points to an unknown view.")
        box = x.get("box")
        need(isinstance(box, list) and len(box) == 4 and all(type(n) in (int, float) for n in box)
             and 0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1,
             f"{name}: box is [left, top, right, bottom] as fractions of the frame.")
        for key in ("see", "fix", "retest"):
            need(str(x.get(key) or "").strip(), f"{name}: missing {key}.")
    return bad


def verdict(d):
    """Defects decide. Scores show the distance to the target."""
    still = [x for x in d.get("defects", []) if x.get("status", "open") == "open"]
    stops = [x for x in still if x["severity"] in STOPS]
    unrated = [CATEGORIES[k] for k, v in d["scores"].items() if v["score"] is None]
    if d["stage"] in ("import", "world") and not str(d.get("performance") or "").strip():
        unrated.append("Frame time")
    if d["stage"] == "baseline":
        return "BASELINE", f"{len(still)} open findings to work from."
    if stops:
        first = min((x["owner"] for x in stops), key=OWNERS.index)
        return "RETURN", f"Send back to {first} ({WHO[first]}). {len(stops)} serious findings open."
    if unrated:
        return "INCOMPLETE", "Not judged yet: " + ", ".join(unrated) + "."
    return "READY FOR USER", f"No serious findings. {len(still)} smaller ones listed."


CSS = """:root{color-scheme:light dark;--bg:#f6f4ee;--fg:#24302e;--mut:#5f6b67;--line:#cfccc0;--card:#fffdf7;--hot:#a32d17;--ok:#1d6a50}
@media(prefers-color-scheme:dark){:root{--bg:#151c1c;--fg:#e4e4da;--mut:#9ba8a3;--line:#36413f;--card:#1d2626;--hot:#ff9478;--ok:#83d3b1}}
*{box-sizing:border-box}body{margin:0 auto;max-width:76rem;padding:1.5rem;background:var(--bg);color:var(--fg);font:1rem/1.5 system-ui,sans-serif}
h1,h2,h3{font-family:Georgia,serif;font-weight:normal;line-height:1.2}h1{margin:.2rem 0}h2{margin-top:2rem}.mut{color:var(--mut)}
.v{font-weight:600}.RETURN,.high,.blocker{color:var(--hot)}.READY{color:var(--ok)}
figure{margin:1rem 0;position:relative}figure img{display:block;width:100%}figcaption{color:var(--mut);font-size:.9rem;margin-top:.3rem}
.frame{position:relative}.box{position:absolute;border:2px solid #ffd23f;box-shadow:0 0 0 1px #000}
.box b{position:absolute;left:0;top:0;background:#ffd23f;color:#000;font-size:.8rem;padding:0 .35rem}
.wrap{overflow-x:auto}table{border-collapse:collapse;width:100%}td,th{text-align:left;vertical-align:top;padding:.5rem .6rem;border-top:1px solid var(--line)}
td.n{font-variant-numeric:tabular-nums;white-space:nowrap}a{color:inherit}"""


def page(d, folder):
    e = lambda s: html.escape(str(s))
    word, reason = verdict(d)
    out = [f"<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width'>"
           f"<title>{e(d['asset'])} · art review</title><style>{CSS}</style>"
           f"<p class=mut>Art review · {e(d['stage'])} {e(d.get('revision') or '')} · {e(d['date'][:10])} · "
           f"made by {e(d['maker'])} · reviewed by {e(d['reviewer'])}</p><h1>{e(d['asset'])}</h1>"
           f"<p><span class='v {word.split()[0]}'>{word}</span> {e(reason)}</p><p>{e(d['summary'])}</p>"]
    defects = d.get("defects", [])
    for v in d["views"]:
        src = v["image"]
        if Path(src).is_absolute():
            src = Path(src).as_uri()
        marks = "".join(
            f"<span class=box style='left:{b[0]*100:.2f}%;top:{b[1]*100:.2f}%;width:{(b[2]-b[0])*100:.2f}%;"
            f"height:{(b[3]-b[1])*100:.2f}%'><b>{e(x['id'])}</b></span>"
            for x in defects if x["view"] == v["id"] and x.get("status", "open") == "open" for b in [x["box"]])
        out.append(f"<figure><div class=frame><img src='{e(src)}' alt='{e(v['id'])}'>{marks}</div>"
                   f"<figcaption>{e(v['id'])} · {e(v['camera'])} · {e(v['light'])} · {e(v.get('build') or '')}</figcaption></figure>")
    out.append("<h2>What to fix</h2><div class=wrap><table><tr><th>Mark<th>Seen<th>Fix<th>Retest<th>Goes to</tr>")
    for x in sorted(defects, key=lambda x: (x.get("status", "open") == "fixed", SEVERITY.index(x["severity"]))):
        done = " · fixed" if x.get("status") == "fixed" else ""
        out.append(f"<tr><td class='n {x['severity']}'>{e(x['id'])}<br>{x['severity']}{done}<td>{e(x['see'])}<td>{e(x['fix'])}"
                   f"<td>{e(x['retest'])}<td>{e(WHO[x['owner']])}</tr>")
    out.append("</table></div><h2>Keep</h2><ul>" + "".join(f"<li>{e(k)}</li>" for k in d["keep"]) + "</ul>")
    out.append(f"<h2>Scores</h2><p class=mut>The project target is {TARGET}. Findings decide the result, not these numbers.</p>"
               "<div class=wrap><table>")
    for k, name in CATEGORIES.items():
        n = d["scores"][k]["score"]
        out.append(f"<tr><th>{name}<td class=n>{'not judged' if n is None else f'{n:g} / 10'}<td>{e(d['scores'][k]['why'])}</tr>")
    out.append("</table></div>")
    if d.get("performance"):
        out.append(f"<h2>Frame time</h2><p>{e(d['performance'])}</p>")
    if d.get("untested"):
        out.append("<h2>Not tested</h2><ul>" + "".join(f"<li>{e(k)}</li>" for k in d["untested"]) + "</ul>")
    (folder / "index.html").write_text("".join(out), encoding="utf-8")


def check(a):
    folder = a.folder.resolve()
    d = json.loads((folder / "critique.json").read_text(encoding="utf-8"))
    bad = problems(d, folder)
    if bad:
        raise ValueError("Critique is not usable yet.\n  " + "\n  ".join(bad))
    page(d, folder)
    print(*verdict(d), sep="  ")
    print(folder / "index.html")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    c = p.add_subparsers(dest="command", required=True)
    s = c.add_parser("new")
    s.add_argument("folder", type=Path)
    for name in ("asset", "maker", "reviewer"):
        s.add_argument("--" + name, required=True)
    s.add_argument("--stage", choices=STAGES, required=True)
    s.add_argument("--revision", help="Id printed by review.py, such as model-4")
    s.add_argument("--views", nargs="+", type=Path, required=True)
    s.set_defaults(run=new)
    s = c.add_parser("check")
    s.add_argument("folder", type=Path)
    s.set_defaults(run=check)
    a = p.parse_args()
    a.run(a)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f"Stopped: {exc}", file=sys.stderr)
        sys.exit(2)
