"""Build the director's board from art records and critiques. Reads them, never edits them.

board.py ROOT [ROOT ...] --out board.html [--verify]

Looks for review.json (written by review.py) and critique.json (written by
critique.py). Shows whose turn it is, what waits for the user, and the latest findings.
"""
import argparse
import base64
import hashlib
import html
import io
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import critique  # noqa: E402

try:
    from PIL import Image
except ImportError:
    Image = None

STAGES = ("sketches", "drawings", "model", "import", "world")
NEXT = ("choose", "approve", "approve", None, None)
STEP = {"sketches": ("Sketches", "Director"), "drawings": ("Drawings", "Director"),
        "model": ("Blender", "Claude Opus 5.6"), "import": ("Engine", "Codex"),
        "world": ("Scene integration", "Codex")}
SKIP = {"node_modules", ".git", "DerivedDataCache", "Intermediate", "Binaries", "Content", ".venv"}


def find(roots):
    reviews, critiques, seen = [], [], set()
    for root in roots:
        if not root.is_dir():
            raise ValueError(f"No such folder: {root}")
        for here, folders, files in os.walk(root):
            folders[:] = [f for f in folders if f not in SKIP]
            for name, into in (("review.json", reviews), ("critique.json", critiques)):
                path = Path(here, name)
                if name in files and (real := path.resolve()) not in seen:
                    seen.add(real)
                    into.append(path)
    return reviews, critiques


def damaged(folder, rows):
    lost = []
    for row in rows:
        for item in row["views"] + row["sources"] + ([row["critique"]] if "critique" in row else []):
            path = folder / item["path"]
            if not path.is_file():
                lost.append(f"{row['id']}: missing {path.name}")
            elif critique.digest(path) != item["sha256"]:
                lost.append(f"{row['id']}: changed {path.name}")
    return lost


def read_review(path, verify):
    d = json.loads(path.read_text(encoding="utf-8"))
    if d.get("format") != 1 or "entries" not in d or "active" not in d:
        return None  # Another tool also uses this filename.
    rows = [d["entries"][i] for i in d["active"]]
    if [r["stage"] for r in rows] != list(STAGES[:len(rows)]):
        raise ValueError("stages are out of order")
    waiting = bool(rows) and NEXT[len(rows) - 1] and not rows[-1].get("decision")
    if waiting:
        turn, step = "User", f"{NEXT[len(rows) - 1]} {rows[-1]['id']}"
    elif len(rows) == len(STAGES):
        turn, step = "Done", "all stages recorded"
    else:
        turn, step = STEP[STAGES[len(rows)]][1], f"next is {STEP[STAGES[len(rows)]][0].lower()}"
    dates = [r.get("decided") or r["submitted"] for r in rows]
    views = rows[-1]["views"] if rows else []
    return {"folder": path.parent.resolve(), "brief": d["brief"], "rows": rows, "turn": turn, "step": step,
            "waiting": waiting, "when": max(dates, default=""), "revised": len(d.get("revisions", [])),
            "picture": path.parent / views[0]["path"] if views else None,
            "lost": damaged(path.parent, rows) if verify else [], "critiques": []}


def read_critique(path):
    d = json.loads(path.read_text(encoding="utf-8"))
    folder = path.parent
    bad = critique.problems(d, folder)
    word, reason = ("DRAFT", bad[0]) if bad else critique.verdict(d)
    views = d.get("views") or []
    return {"folder": folder.resolve(), "asset": d.get("asset", folder.name), "stage": d.get("stage", ""),
            "revision": d.get("revision") or "", "date": d.get("date", ""), "word": word, "reason": reason,
            "reviewer": d.get("reviewer", ""),
            "open": sum(x.get("status", "open") == "open" for x in d.get("defects") or []),
            "picture": folder / views[0]["image"] if views else None}


def thumb(path):
    if not path or not path.is_file():
        return ""
    if Image is None:
        return path.resolve().as_uri()
    with Image.open(path) as im:
        im = im.convert("RGB")
        im.thumbnail((640, 360))
        buffer = io.BytesIO()
        im.save(buffer, "JPEG", quality=80)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()


CSS = critique.CSS + """
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,21rem),1fr));gap:1.2rem}
.card{background:var(--card);border:1px solid var(--line);display:flex;flex-direction:column}
.card img{width:100%;aspect-ratio:16/9;object-fit:cover;display:block}.card div{padding:.8rem 1rem}
.card h3{margin:0 0 .3rem}.card p{margin:.35rem 0}.steps{display:flex;list-style:none;margin:.7rem 0;padding:0;gap:3px}
.steps li{flex:1;border-top:4px solid var(--line);font-size:.75rem;padding-top:.25rem;color:var(--mut)}
.steps .done{border-color:var(--ok);color:var(--fg)}.steps .now{border-color:#d49a1f;color:var(--fg);font-weight:600}"""


def short(brief):
    """A readable name from a long brief."""
    text = brief
    name = ""
    for part in re.split(r"(?<=[a-z)])\.\s+", text):
        name += (". " if name else "") + part
        if len(name) >= 20:
            break
    name = name[:1].upper() + name[1:]
    return name if len(name) <= 90 else name[:87].rsplit(" ", 1)[0] + "…"


def finding(c):
    e = html.escape
    return (f"<p><span class='v {c['word'].split()[0]}'>{e(c['word'])}</span> "
            f"<a href='{(c['folder'] / 'index.html').as_uri()}'>{e(c['stage'])} {e(c['revision'])} review</a> · "
            f"{c['open']} open · {e(c['reviewer'])}<br><span class=mut>{e(c['reason'])}</span></p>")


def card(r):
    e = html.escape
    steps = "".join(
        f"<li class='{'done' if i < len(r['rows']) and not (r['waiting'] and i == len(r['rows']) - 1) else 'now' if i == len(r['rows']) - bool(r['waiting']) else ''}'>"
        f"{STEP[s][0]}</li>" for i, s in enumerate(STAGES))
    src = thumb(r["picture"])
    picture = f"<img src='{e(src)}' alt=''>" if src else ""
    lost = "".join(f"<p class=high>{e(x)}</p>" for x in r["lost"])
    latest = max(r["critiques"], key=lambda c: c["date"], default=None)
    notes = finding(latest) if latest else "<p class=mut>No art review yet.</p>"
    return (f"<article class=card>{picture}<div><h3>{e(short(r['brief']))}</h3>"
            f"<p><b>{e(r['turn'])}</b> · {e(r['step'])}</p><ol class=steps>{steps}</ol>{notes}{lost}"
            f"<p class=mut>{e(r['when'][:16].replace('T', ' '))} UTC · revisions: {r['revised']} · "
            f"<a href='{r['folder'].as_uri()}'>folder</a></p></div></article>")


def build(reviews, loose, broken, title):
    e = html.escape
    groups = [("Waiting for the user", [r for r in reviews if r["turn"] == "User"]),
              ("In production", [r for r in reviews if r["turn"] not in ("User", "Done")]),
              ("All stages recorded", [r for r in reviews if r["turn"] == "Done"])]
    out = ["<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width'>"
           f"<title>{e(title)}</title><style>{CSS}</style>"
           f"<p class=mut>Built {datetime.now():%d %b %Y, %H:%M}</p><h1>{e(title)}</h1>"
           "<p>" + " · ".join(f"{name}: {len(rows)}" for name, rows in groups) + "</p>"]
    for name, rows in groups:
        if rows:
            rows.sort(key=lambda r: r["when"], reverse=True)
            out.append(f"<h2>{name}</h2><div class=cards>{''.join(map(card, rows))}</div>")
    if loose:
        out.append("<h2>Views under study</h2><div class=cards>")
        for c in sorted(loose, key=lambda c: c["date"], reverse=True):
            src = thumb(c["picture"])
            picture = f"<img src='{e(src)}' alt=''>" if src else ""
            out.append(f"<article class=card>{picture}"
                       f"<div><h3>{e(c['asset'])}</h3>{finding(c)}</div></article>")
        out.append("</div>")
    if broken:
        out.append("<h2>Could not read</h2><ul>" + "".join(f"<li>{e(b)}</li>" for b in broken) + "</ul>")
    return "".join(out)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("roots", nargs="+", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--title", default="Art board")
    p.add_argument("--verify", action="store_true", help="Hash every recorded file. Slower.")
    a = p.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    found, notes = find(a.roots)
    reviews, loose, broken = [], [], []
    for path in found:
        try:
            if row := read_review(path, a.verify):
                reviews.append(row)
        except (ValueError, OSError, KeyError, IndexError, TypeError) as exc:
            broken.append(f"{path}: {exc}")
    for path in notes:
        try:
            c = read_critique(path)
        except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
            broken.append(f"{path}: {exc}")
            continue
        homes = [r for r in reviews if c["folder"].is_relative_to(r["folder"])]
        if homes:
            max(homes, key=lambda r: len(r["folder"].parts))["critiques"].append(c)
        else:
            loose.append(c)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(build(reviews, loose, broken, a.title), encoding="utf-8")
    for r in sorted(reviews, key=lambda r: (r["turn"] != "User", r["turn"])):
        print(f"{r['turn']:<20}{r['step']:<24}{short(r['brief'])}")
        for x in r["lost"]:
            print(f"{'':<20}! {x}")
    for b in broken:
        print("! " + b)
    print(a.out.resolve())


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        print(f"Stopped: {exc}", file=sys.stderr)
        sys.exit(2)
