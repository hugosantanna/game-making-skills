"""Scan a project, check a build plan, draw its flowchart and track progress. Python 3.10+, no packages, no network."""
import argparse
from html import escape
import json
import os
from pathlib import Path
import re
import sys
import textwrap

STATES = {"waiting": "", "working": "● Working", "needs-you": "▲ Needs you", "done": "✓ Done",
          "failed": "✕ Failed", "skipped": "– Skipped"}
SKIP = {".git", "node_modules", "Intermediate", "Saved", "DerivedDataCache", "Binaries", "Library", "Temp",
        "__pycache__", ".venv", "venv", "dist"}
PACKS = {"manifest.json", "blueprint.json", "kit.json", "materials.json", "site.json", "camera.json",
         "timing.json", "plan.json", "production.json", "staging.json"}
ASSETS = {".blend", ".glb", ".gltf", ".fbx", ".uasset", ".umap", ".png", ".jpg", ".exr", ".wav"}
WORK = ("<!-- master-build:work -->", "<!-- /master-build:work -->")
OLD = re.compile(r"archive|backup|(^|/)old/", re.I)
FILE_LIMIT = 400000
WIDE, GAP, ROW_GAP, THIN = 216, 26, 44, 14


# ---------- scan

def about(file):
    """Name and description from the top of a SKILL.md."""
    lines = file.read_text(encoding="utf8", errors="replace").splitlines()
    found = {}
    if lines and lines[0].strip() == "---":
        key = None
        for line in lines[1:]:
            if line.strip() == "---":
                break
            if line[:1].isspace() and key:
                found[key] = (found[key] + " " + line.strip()).strip()
            elif ":" in line:
                key, value = line.split(":", 1)
                value = value.strip()
                found[key] = "" if value in (">", "|", ">-", "|-") else value.strip("\"'")
    return found.get("name") or file.parent.name, found.get("description", "")


def skill_roots(project):
    home = Path.home()
    claude = Path(os.environ.get("CLAUDE_CONFIG_DIR") or home/".claude")
    codex = Path(os.environ.get("CODEX_HOME") or home/".codex")
    return [("Claude", claude/"skills"), ("Codex", codex/"skills"), ("Codex", home/".agents/skills"),
            ("Claude", project/".claude/skills"), ("Codex", project/".codex/skills"), ("Codex", project/".agents/skills")]


def skills(roots):
    found = {}
    for agent, root in roots:
        for file in sorted(root.glob("*/SKILL.md")) if root.is_dir() else []:
            name, text = about(file)
            row = found.setdefault(name, {"name": name, "description": text, "agents": {}})
            row["agents"].setdefault(agent, str(file))
    return sorted(found.values(), key=lambda row: row["name"])


def scan(project):
    engines, packs, counts, seen, cut = set(), [], {}, 0, False
    for folder, dirs, files in os.walk(project):
        dirs[:] = sorted(d for d in dirs if d not in SKIP)
        here = Path(folder)
        for name in files:
            seen += 1
            path, kind = here/name, Path(name).suffix.lower()
            if kind == ".uproject":
                engines.add(f"Unreal Engine ({path.relative_to(project).as_posix()})")
            elif name == "project.godot":
                engines.add("Godot")
            elif name == "ProjectVersion.txt" and here.name == "ProjectSettings":
                engines.add("Unity")
            elif name == "package.json":
                try:
                    data = json.loads(path.read_text(encoding="utf8"))
                    if "three" in {**data.get("dependencies", {}), **data.get("devDependencies", {})}:
                        engines.add("Three.js")
                except (OSError, ValueError, AttributeError, TypeError):
                    pass
            if kind in ASSETS:
                counts[kind] = counts.get(kind, 0) + 1
            if name in PACKS and not OLD.search(path.relative_to(project).as_posix()):
                try:
                    packs.append((path.stat().st_mtime, path.relative_to(project).as_posix()))
                except OSError:
                    pass
        if seen >= FILE_LIMIT:
            cut = True
            break
    return {"project": str(project), "engines": sorted(engines),
            "instructions": [n for n in ("PROJECT-SCOPE.md", "AGENTS.md", "CLAUDE.md", "README.md") if (project/n).is_file()],
            "newest_packs": [p for _, p in sorted(packs, reverse=True)[:30]], "packs_found": len(packs),
            "assets": dict(sorted(counts.items())), "files_seen": seen,
            "stopped_early": cut, "skills": skills(skill_roots(project))}


# ---------- plan

def text(value):
    return isinstance(value, str) and bool(value.strip())


def problems(plan):
    """Every fault in one pass, in words the agent can act on."""
    if not isinstance(plan, dict) or not isinstance(plan.get("steps"), list) or not plan["steps"]:
        return ["The plan needs a list of steps."]
    out = [f"The plan needs a {key}." for key in ("title", "goal") if not text(plan.get(key))]
    if not text(plan.get("choices")):
        out.append("Record the user's own words about who and what effort in choices. Ask if they have not said.")
    steps = plan["steps"]
    if not all(isinstance(s, dict) and text(s.get("id")) for s in steps):
        return out + ["Every step needs an id."]
    ids = [s["id"] for s in steps]
    out += [f"Two steps use the id {i}." for i in sorted({i for i in ids if ids.count(i) > 1})]
    for s in steps:
        for key, why in (("does", "what happens"), ("gives", "what the user gets")):
            if not text(s.get(key)):
                out.append(f"{s['id']}: say {why} in {key}.")
        for key in ("agent", "model", "effort"):
            if not text(s.get(key)):
                out.append(f"{s['id']}: the user has not chosen the {key}. Ask.")
        if "skill" not in s or not (s["skill"] is None or text(s["skill"])):
            out.append(f"{s['id']}: name the skill, or use null if none covers it.")
        if "stop" in s and not text(s["stop"]):
            out.append(f"{s['id']}: stop must be the question for the user. Remove it if there is none.")
        if s.get("status", "waiting") not in STATES:
            out.append(f"{s['id']}: unknown status {s['status']}.")
        needs = s.get("needs", [])
        if not isinstance(needs, list) or not all(isinstance(n, str) for n in needs):
            out.append(f"{s['id']}: needs must be a list of step ids.")
            return out
        out += [f"{s['id']}: needs {n}, which is not in the plan." for n in needs if n not in ids]
    if not out:
        left, done = {s["id"]: set(s.get("needs", [])) for s in steps}, set()
        while left:
            free = [i for i, needs in left.items() if needs <= done]
            if not free:
                return [f"These steps wait for each other: {', '.join(left)}."]
            done.update(free)
            for i in free:
                del left[i]
    return out


def load(file):
    plan = json.loads(file.read_text(encoding="utf8"))
    faults = problems(plan)
    if faults:
        raise ValueError("\n".join(faults))
    return plan


def missing_skills(plan, installed):
    out = []
    for s in plan["steps"]:
        row = next((r for r in installed if r["name"] == s["skill"]), None)
        if s["skill"] and not row:
            out.append(f"{s['id']}: the skill {s['skill']} is not installed.")
        elif row and s["agent"] in ("Claude", "Codex") and s["agent"] not in row["agents"]:
            out.append(f"{s['id']}: {s['agent']} does not have {s['skill']}. Give it this file: {next(iter(row['agents'].values()))}")
    return out


def ready(plan):
    over = {s["id"] for s in plan["steps"] if s.get("status") in ("done", "skipped")}
    return [s["id"] for s in plan["steps"] if s.get("status", "waiting") == "waiting" and set(s.get("needs", [])) <= over]


def mark(plan, step_id, state, files=(), note="", reply=""):
    steps = {s["id"]: s for s in plan["steps"]}
    if step_id not in steps:
        raise ValueError(f"No step {step_id}. Choose from {', '.join(steps)}.")
    s = steps[step_id]
    lost = [str(f) for f in files if not Path(f).exists()]
    if lost:
        raise ValueError(f"Not found: {', '.join(lost)}")
    if state in ("working", "needs-you", "done"):
        held = [n for n in s.get("needs", []) if steps[n].get("status") not in ("done", "skipped")]
        if held:
            raise ValueError(f"{step_id} needs {', '.join(held)} first.")
    if state == "done" and not (files or note.strip()):
        raise ValueError("Give the result with --files, or say what was checked with --note.")
    if state == "done" and s.get("stop") and not reply.strip():
        raise ValueError(f"The user must answer first: {s['stop']} Record it with --reply.")
    if state == "skipped" and not reply.strip():
        raise ValueError("Only the user can skip a step. Record their answer with --reply.")
    s["status"] = state
    s.setdefault("log", []).append({k: v for k, v in dict(status=state, files=[str(f) for f in files],
                                                          note=note.strip(), reply=reply.strip()).items() if v})
    if state in ("waiting", "failed"):
        stale = {step_id}
        while True:
            more = {i for i, x in steps.items() if set(x.get("needs", [])) & stale} - stale
            if not more:
                break
            stale |= more
        for i in stale - {step_id}:
            if steps[i].get("status", "waiting") != "waiting":
                steps[i]["status"] = "waiting"
                steps[i].setdefault("log", []).append({"status": "waiting", "note": f"{step_id} was reopened"})


# ---------- flowchart

def graph(plan):
    """Steps, the user's stops, a start and an end, joined without shortcuts that repeat a longer path."""
    nodes = {"start": dict(kind="end", lines=[("big", plan["title"])])}
    edges, exits = set(), {}
    for n, s in enumerate(plan["steps"], 1):
        key = "s:" + s["id"]
        nodes[key] = dict(kind="step", state=s.get("status", "waiting"), lines=[
            ("big", f"{n}. {s['does']}"), ("who", f"{s['agent']} · {s['effort']} effort"), ("small", s["model"]),
            ("code", s["skill"] or "no skill for this"), ("small", "Gives: " + s["gives"])])
        if STATES[nodes[key]["state"]]:
            nodes[key]["lines"].append(("state", STATES[nodes[key]["state"]]))
        exits[s["id"]] = key
        if s.get("stop"):
            gate = "g:" + s["id"]
            nodes[gate] = dict(kind="gate", lines=[("who", "You decide"), ("text", s["stop"])])
            edges.add((key, gate))
            exits[s["id"]] = gate
    for s in plan["steps"]:
        edges |= {(exits[n], "s:"+s["id"]) for n in s.get("needs", [])} or {("start", "s:"+s["id"])}
    nodes["end"] = dict(kind="end", lines=[("who", "Result"), ("text", plan["goal"])])
    edges |= {(x, "end") for x in exits.values() if not any(a == x for a, _ in edges)}

    def reaches(a, b, without):
        todo, seen = [a], set()
        while todo:
            at = todo.pop()
            for x, y in edges:
                if x == at and (x, y) != without and y not in seen:
                    if y == b:
                        return True
                    seen.add(y)
                    todo.append(y)
        return False
    return nodes, sorted(e for e in edges if not reaches(*e, e))


def layout(nodes, edges):
    level = dict.fromkeys(nodes, 0)
    for _ in nodes:
        for a, b in edges:
            level[b] = max(level[b], level[a] + 1)
    rows = [[n for n in nodes if level[n] == i] for i in range(max(level.values()) + 1)]
    links = []
    for a, b in edges:                       # a long arrow gets a thin lane in every row it passes
        last = a
        for i in range(level[a] + 1, level[b]):
            lane = f"lane:{a}:{b}:{i}"
            nodes[lane] = dict(kind="lane", lines=[])
            rows[i].append(lane)
            links.append((last, lane))
            last = lane
        links.append((last, b))
    for turn in range(8):                    # put each box near the boxes it is joined to
        down = turn % 2 == 0
        for i in range(1, len(rows)) if down else range(len(rows) - 2, -1, -1):
            other = rows[i-1] if down else rows[i+1]
            place = {n: (k + .5) / len(other) for k, n in enumerate(other)}
            old = {n: (k + .5) / len(rows[i]) for k, n in enumerate(rows[i])}

            def middle(n):
                near = [place[a if down else b] for a, b in links if (b if down else a) == n]
                return sum(near) / len(near) if near else old[n]
            rows[i].sort(key=middle)
    size = lambda n: THIN if nodes[n]["kind"] == "lane" else WIDE
    total = max(sum(map(size, row)) + GAP * (len(row) - 1) for row in rows)
    y = 4
    for row in rows:
        x = 4 + (total - sum(map(size, row)) - GAP * (len(row) - 1)) / 2
        tall = max(height(nodes[n]) for n in row)
        for n in row:
            nodes[n].update(x=x, y=y, w=size(n), h=tall)
            x += size(n) + GAP
        y += tall + ROW_GAP
    return links, total + 8, y - ROW_GAP + 4


STEP = {"big": (15, 20, 25), "who": (13, 19, 29), "text": (13, 18, 29), "small": (12, 17, 31), "code": (12, 18, 25), "state": (13, 20, 28)}


def wrapped(node):
    for style, words in node["lines"]:
        for line in textwrap.wrap(words, STEP[style][2]) or [""]:
            yield style, line


def height(node):
    return sum(STEP[style][1] for style, _ in wrapped(node)) + 22 if node["lines"] else 0


STYLE = """
:root{--ink:var(--foreground,#1e2927);--soft:var(--muted-foreground,#5b6663);--line:var(--border,#c9cec9);--box:var(--card,#fff);
--c0:var(--chart-1,#2f6fb0);--c1:var(--chart-2,#b0592a);--c2:var(--chart-3,#2f7d5b);--c3:var(--chart-4,#7a4fa3);--ask:var(--warning,#a86a00)}
.flow{overflow-x:auto}.flow svg{display:block;margin:auto;font-family:var(--font-sans,system-ui,sans-serif)}
.box{fill:var(--box);stroke:var(--line);stroke-width:1.2}.gate{fill:var(--box);stroke:var(--ask);stroke-width:1.6;stroke-dasharray:5 4}
.done .box,.skipped .box{opacity:.6}.working .box,.needs-you .box,.failed .box{stroke-width:2.6;stroke:var(--ink)}
.wire{fill:none;stroke:var(--soft);stroke-width:1.5}.tip{fill:var(--soft)}
text{fill:var(--ink)}.big{font-size:15px;font-weight:650}.who{font-size:13px;font-weight:600}.text{font-size:13px}
.small{font-size:12px;fill:var(--soft)}.code{font-size:12px;font-family:var(--font-mono,ui-monospace,monospace);fill:var(--soft)}.state{font-size:13px;font-weight:650}
"""


def svg(plan):
    nodes, edges = graph(plan)
    links, wide, tall = layout(nodes, edges)
    agents = list(dict.fromkeys(s["agent"] for s in plan["steps"]))
    paint = {"s:"+s["id"]: f"var(--c{agents.index(s['agent']) % 4})" for s in plan["steps"]}
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{escape(plan["title"])}: flowchart" '
           f'width="{wide:.0f}" height="{tall:.0f}" viewBox="0 0 {wide:.0f} {tall:.0f}">',
           '<defs><marker id="tip" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto">'
           '<path class="tip" d="M0 0L8 4L0 8z"/></marker></defs>']
    for a, b in links:
        p, q = nodes[a], nodes[b]
        x1, y1, x2, y2 = p["x"]+p["w"]/2, p["y"]+p["h"], q["x"]+q["w"]/2, q["y"]
        bend = (y2 - y1) / 2
        lane = q["kind"] == "lane"
        out.append(f'<path class="wire" d="M{x1:.1f} {y1:.1f}C{x1:.1f} {y1+bend:.1f} {x2:.1f} {y2-bend:.1f} {x2:.1f} {y2:.1f}'
                   + (f'V{y2+q["h"]:.1f}"/>' if lane else '" marker-end="url(#tip)"/>'))
    for key, n in nodes.items():
        if n["kind"] == "lane":
            continue
        x, y, w, h = n["x"], n["y"], n["w"], n["h"]
        round_ = {"step": 8, "gate": 22, "end": 22}[n["kind"]]
        out.append(f'<g class="{n.get("state", "")}"><rect class="{"gate" if n["kind"] == "gate" else "box"}" '
                   f'x="{x:.1f}" y="{y:.1f}" width="{w}" height="{h}" rx="{round_}"/>')
        if key in paint:
            out.append(f'<rect x="{x:.1f}" y="{y+8:.1f}" width="5" height="{h-16}" rx="2" style="fill:{paint[key]}"/>')
        lines = list(wrapped(n))
        at = y + (h - sum(STEP[s][1] for s, _ in lines)) / 2
        for style, line in lines:
            at += STEP[style][1]
            colour = f' style="fill:{paint[key]}"' if style == "who" and key in paint else ""
            spot = f'x="{x+16:.1f}"' if n["kind"] == "step" else f'x="{x+w/2:.1f}" text-anchor="middle"'
            out.append(f'<text class="{style}" {spot} y="{at-5:.1f}"{colour}>{escape(line)}</text>')
        out.append("</g>")
    return "\n".join(out + ["</svg>"])


def mermaid(plan):
    nodes, edges = graph(plan)
    name = {key: f"n{i}" for i, key in enumerate(nodes)}
    shape = {"step": '["{}"]', "gate": '{{"{}"}}', "end": '(["{}"])'}
    clean = lambda s: escape(" ".join(s.split()), quote=False).replace('"', "#quot;")
    out = ["flowchart TD"]
    for key, n in nodes.items():
        out.append(f"  {name[key]}" + shape[n["kind"]].format("<br>".join(clean(words) for _, words in n["lines"])))
    return "\n".join(out + [f"  {name[a]} --> {name[b]}" for a, b in edges]) + "\n"


def draw(plan, folder):
    page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{escape(plan["title"])}</title><style>{STYLE}</style></head><body><div class="flow">{svg(plan)}</div></body></html>')
    (folder/"flow.html").write_text(page, encoding="utf8")
    (folder/"flow.mmd").write_text(mermaid(plan), encoding="utf8")
    return folder/"flow.html"


def report(plan):
    now = ready(plan)
    busy = [f"{s['id']} ({s['status']})" for s in plan["steps"] if s.get("status") in ("working", "needs-you", "failed")]
    if busy:
        print("In hand: " + ", ".join(busy))
    print("Can start now: " + ", ".join(now) if now else "Nothing new can start." if busy or any(
        s.get("status", "waiting") == "waiting" for s in plan["steps"]) else "Every step is finished.")


def tell_scope(plan, file):
    """Write this job into "Current work" in PROJECT-SCOPE.md, so any agent can see where it stands."""
    if not text(plan.get("project")):
        return
    root = Path(plan["project"]).resolve()
    scope = root/"PROJECT-SCOPE.md"
    if not scope.is_file():
        return
    raw = scope.read_bytes().decode("utf-8-sig")
    page = raw.replace("\r\n", "\n")
    start, stop = page.find(WORK[0]), page.find(WORK[1])
    if start < 0 or stop < start:
        print(f"NOTE {scope} has no part for current work, so it was not updated.")
        return
    file = file.resolve()
    key = file.relative_to(root).as_posix() if file.is_relative_to(root) else file.name
    safe = lambda words: " ".join(words.split()).replace("|", "/").replace("<", "‹").replace(">", "›")
    states = [s.get("status", "waiting") for s in plan["steps"]]
    if all(s in ("done", "skipped") for s in states):
        lines = [f"**{safe(plan['title'])}** is finished. Plan: `{key}`"]
    else:
        lines = [f"**{safe(plan['title'])}**: {safe(plan['goal'])}. Plan: `{key}`", "", "| Step | Who | Status |", "| --- | --- | --- |"]
        for n, (s, state) in enumerate(zip(plan["steps"], states), 1):
            words = f"Waiting for the user: {safe(s['stop'])}" if state == "needs-you" and s.get("stop") else state.replace("-", " ")
            lines.append(f"| {n}. {safe(s['does'])} | {safe(s['agent'])}, {safe(s['model'])}, {safe(s['effort'])} | {words} |")
    block = f"<!-- job {key} -->\n" + "\n".join(lines) + "\n<!-- /job -->\n"
    inside = page[start + len(WORK[0]):stop].strip("\n")
    old = re.compile(re.escape(f"<!-- job {key} -->") + r".*?<!-- /job -->\n?", re.S)
    inside = old.sub(lambda _: block, inside + "\n") if old.search(inside) else (inside + "\n\n" + block).lstrip("\n")
    page = page[:start] + WORK[0] + "\n" + inside.strip("\n") + "\n" + page[stop:]
    if "\r\n" in raw:
        page = page.replace("\n", "\r\n")
    if page != raw:
        spare = scope.with_name(scope.name + ".new")
        spare.write_bytes(page.encode("utf8"))
        os.replace(spare, scope)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("scan", help="read a project and list installed skills").add_argument("project", type=Path)
    for name, words in (("check", "find faults in a plan"), ("draw", "write flow.html and flow.mmd beside the plan")):
        sub.add_parser(name, help=words).add_argument("plan", type=Path)
    p = sub.add_parser("mark", help="record progress on a step and redraw")
    p.add_argument("plan", type=Path)
    p.add_argument("step")
    p.add_argument("state", choices=STATES)
    p.add_argument("--files", nargs="+", type=Path, default=[])
    p.add_argument("--note", default="")
    p.add_argument("--reply", default="", help="the user's own words")
    args = parser.parse_args(argv)
    if args.command == "scan":
        if not args.project.is_dir():
            raise ValueError(f"No folder at {args.project}")
        print(json.dumps(scan(args.project.resolve()), indent=1, ensure_ascii=False))
        return
    plan = load(args.plan)
    if args.command == "check":
        home = Path(plan["project"]) if text(plan.get("project")) else None
        if home is None or not home.is_dir():
            print("NOTE project is missing or is not a folder, so skills kept inside the game were not checked.")
            home = Path.cwd()
        for line in missing_skills(plan, skills(skill_roots(home))):
            print("NOTE " + line)
        print("The plan is complete.")
    elif args.command == "mark":
        mark(plan, args.step, args.state, args.files, args.note, args.reply)
        spare = args.plan.with_name(args.plan.name + ".new")
        spare.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
        os.replace(spare, args.plan)
    if args.command != "check":
        print(f"Drew {draw(plan, args.plan.parent)}")
        tell_scope(plan, args.plan)
    report(plan)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(str(error))
