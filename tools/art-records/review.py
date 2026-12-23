"""Record an art director's handoffs locally. No agent, editor or network calls."""
import argparse
import hashlib
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

STAGES = ("sketches", "drawings", "model", "import", "world")
NEXT = ("choose", "approve", "approve", None, None)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def text(s):
    if not s.strip():
        raise argparse.ArgumentTypeError("Supply a nonempty value.")
    return s.strip()


def parse():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path, help="Private review directory for one asset")
    commands = p.add_subparsers(dest="command", required=True)
    commands.add_parser("init").add_argument("brief", type=text)
    commands.add_parser("status")
    sub = commands.add_parser("submit")
    sub.add_argument("stage", choices=STAGES)
    sub.add_argument("--views", nargs="+", required=True, type=Path)
    sub.add_argument("--sources", nargs="+", default=[], type=Path)
    sub.add_argument("--agent", type=text, help="Distinct agent handle for delegated work")
    sub.add_argument("--artist-provider", type=text, help="Actual 2D artist driver for sketches and drawings")
    sub.add_argument("--critique", type=Path, help="Accepted art review folder or its critique.json")
    sub.add_argument("--check", required=True, type=text, help="Director's critique and checks")
    for cmd in ("choose", "approve"):
        sub = commands.add_parser(cmd)
        sub.add_argument("revision", type=text)
        if cmd == "choose":
            sub.add_argument("choice", choices=("A", "B", "C"), type=str.upper)
        sub.add_argument("--decision", type=text, required=True, help="User reply reference")
    sub = commands.add_parser("revise")
    sub.add_argument("stage", choices=STAGES)
    sub.add_argument("--reason", type=text, required=True)
    return p.parse_args()


def digest(path):
    require(path.is_file() and path.stat().st_size, f"Missing or empty file: {path}")
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def evidence(root, path, view=False):
    path = path.resolve(strict=True)
    require(path != root / "review.json", "The record cannot be an exhibit.")
    if view:
        require(path.suffix.lower() in {".png", ".jpeg", ".jpg", ".webp"},
                "Use PNG, JPEG or WebP review images.")
    key = str(path.relative_to(root)) if path.is_relative_to(root) else str(path)
    return {"path": key, "sha256": digest(path)}


def art_review(root, path, stage):
    """Accept a finished critique of this stage with no serious finding open."""
    path = path / "critique.json" if path.is_dir() else path
    item = evidence(root, path)
    data = json.loads(path.read_text(encoding="utf-8"))
    require(data.get("format") == 1 and isinstance(data.get("defects"), list),
            "Unrecognized art review.")
    require(data.get("stage") == stage, f"That art review covers {data.get('stage')}, not {stage}.")
    maker, reviewer = (str(data.get(k) or "").strip() for k in ("maker", "reviewer"))
    require(maker and reviewer and maker.casefold() != reviewer.casefold(),
            "The art review needs a reviewer who did not make the work.")
    require(str(data.get("summary") or "").strip(), "The art review is unfinished.")
    serious = [str(x.get("id")) for x in data["defects"]
               if x.get("severity") in ("blocker", "high") and x.get("status", "open") == "open"]
    require(not serious, f"Serious findings are still open: {', '.join(serious)}.")
    return item


def active(state):
    return [state["entries"][i] for i in state["active"]]


def pending(rows):
    if not rows:
        return None
    return NEXT[len(rows) - 1] if "decision" not in rows[-1] else None


def check_files(root, rows):
    for row in rows:
        for item in row["views"] + row["sources"] + ([row["critique"]] if "critique" in row else []):
            path = root / item["path"]
            try:
                if digest(path) == item["sha256"]:
                    continue
            except (OSError, ValueError):
                pass
            raise ValueError(f"{row['id']} changed or is missing: {path}. "
                             f"Restore that exact file or revise {row['stage']} first.")


def submit(a, root, state, rows):
    require(not pending(rows), "The current revision needs the user's decision first.")
    index = len(rows)
    require(index < len(STAGES), "Already complete. Use revise to reopen a stage.")
    require(a.stage == STAGES[index], f"Next stage is {STAGES[index]}.")
    if a.stage in ("sketches", "drawings"):
        require(a.artist_provider == "codex",
                "Sketches and measured drawings require a Codex artist. Record Codex as the 2D artist.")
    else:
        require(a.artist_provider is None, "--artist-provider applies only to 2D work.")
    views = [evidence(root, p, True) for p in a.views]
    sources = [evidence(root, p) for p in a.sources]
    require(len({v["sha256"] for v in views}) == len(views), "Repeated review image.")
    if a.stage == "sketches":
        require(len(views) in (2, 3), "Supply two or three sketch images in A/B/C order.")
    elif a.stage == "drawings":
        require(sources, "Include the editable drawings or dimensional source.")
    else:
        require(len(views) >= 2, "Supply matched views including a player-height view.")
    if a.stage == "model":
        require(any(p.suffix.lower() == ".blend" for p in a.sources),
                "Include the editable .blend master.")
    if a.stage == "world":
        require(sources, "Include the editable world changes or generator.")
        previous = {v["sha256"] for v in rows[-1]["views"]}
        require(not any(v["sha256"] in previous for v in views),
                "Use fresh captures of the finished world, not the import images.")
    require(not (a.critique and a.stage == "sketches"), "Sketches take a written critique only.")
    reviewed = art_review(root, a.critique, a.stage) if a.critique else None
    if a.stage in ("sketches","drawings"):
        agent = a.agent or "director"
    elif a.stage in ("import", "world"):
        require(not a.agent or a.agent.casefold() in ("codex", "director", "astra"),
                "Codex owns engine import and scene integration.")
        agent = "director"
    else:
        agent = a.agent
        require(agent and agent.casefold() != "director", "Supply the delegated agent handle.")
        if a.stage == "model":
            others = {r["agent"].casefold() for r in state["entries"]
                      if r["stage"] != a.stage}
            require(agent.casefold() not in others, "This role needs a separate agent.")
    number = len(state["entries"])
    state["entries"].append({
        "id": f"{a.stage}-{number + 1}", "stage": a.stage, "agent": agent,
        **({"artist_provider": a.artist_provider} if a.artist_provider else {}),
        "views": views, "sources": sources, "check": a.check,
        **({"critique": reviewed} if reviewed else {}),
        "based_on": [row["id"] for row in rows], "submitted": now()
    })
    state["active"].append(number)


def decide(a, rows, history):
    require(pending(rows) == a.command, f"No pending {a.command} decision.")
    row = rows[-1]
    require(row["id"] == a.revision, f"Expected revision {row['id']}.")
    require(a.decision not in {r.get("decision") for r in history},
            "Use the distinct user reply for this revision.")
    if a.command == "choose":
        require(a.choice in "ABC"[:len(row["views"])], "That sketch was not presented.")
        row["choice"] = a.choice
    row["decision"] = a.decision
    row["decided"] = now()


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def save(path, state, old):
    work = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent,
                                         delete=False) as f:
            work = Path(f.name)
            json.dump(state, f, ensure_ascii=False, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        if old is None:
            require(not path.exists(), "Record already exists.")
        else:
            require(path.read_bytes() == old, "Record changed. Recheck status.")
        os.replace(work, path)
    finally:
        if work and work.exists():
            work.unlink()


def main():
    a = parse()
    root = a.folder.resolve()
    path = root / "review.json"
    require(not path.is_symlink(), "Use the original review directory.")
    if a.command == "init":
        root.mkdir(exist_ok=True, parents=True)
        old = None
        state = {"format": 1, "brief": a.brief, "active": [], "entries": [], "revisions": []}
    else:
        old = path.read_bytes()
        state = json.loads(old)
        require(state.get("format") == 1, "Unrecognized review format.")
        rows = active(state)
        require([r["stage"] for r in rows] == list(STAGES[:len(rows)]),
                "Invalid stage sequence.")
        require(not any(NEXT[i] and not r.get("decision") for i, r in enumerate(rows[:-1])),
                "Missing upstream decision.")
        if a.command == "revise":
            cut = STAGES.index(a.stage)
            require(cut < len(rows), "That stage has no active submission.")
            check_files(root, rows[:cut])
            state["revisions"].append({"reopened": a.stage, "time": now(),
                                       "reason": a.reason, "superseded": [r["id"] for r in rows[cut:]]})
            state["active"] = state["active"][:cut]
        else:
            check_files(root, rows)
            if a.command == "submit":
                submit(a, root, state, rows)
            elif a.command in ("choose", "approve"):
                decide(a, rows, state["entries"])
    if a.command != "status":
        save(path, state, old)
    rows = active(state)
    if a.command == "submit" and a.stage != "sketches" and not a.critique:
        print("NOTE no art review attached. Tell the user this work is unreviewed.")
    print(state["brief"])
    for row in rows:
        result = row.get("choice", "approved" if row.get("decision") else
                         "verified" if row["stage"] in STAGES[3:] else "awaiting user")
        print(f"{row['id']}  {result}")
    if pending(rows):
        print(f"WAIT for user to {pending(rows)} {rows[-1]['id']}")
    elif len(rows) == len(STAGES):
        print("Complete")
    else:
        print(f"Next: {STAGES[len(rows)]}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, IndexError, TypeError, AttributeError) as exc:
        print(f"Stopped: {exc}", file=sys.stderr)
        sys.exit(2)
