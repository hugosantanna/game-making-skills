"""Prepare a project folder that Claude and Codex share. Adds what is missing and never overwrites. Python 3.10+."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys

import plan as planner

SKILL = Path(__file__).resolve().parents[1]
ASSETS = SKILL/"assets"
RECORD = ".agents/skills.json"
HOOK = ".agents/hooks/project_hook.py"
# Finds the hook from any subfolder. The same text works in sh, cmd and PowerShell.
FIND = ("-B -c \"import pathlib,runpy;p=pathlib.Path.cwd();n='" + HOOK + "';"
        "runpy.run_path(str(next(d/n for d in [p,*p.parents] if (d/n).is_file())),run_name='__main__')\"")
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")


def digest(folder):
    h = hashlib.sha256()
    for file in sorted(p for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.name != ".DS_Store"):
        h.update(file.relative_to(folder).as_posix().encode() + b"\0" + hashlib.sha256(file.read_bytes()).digest())
    return h.hexdigest()


def read_json(file):
    if not file.is_file():
        return {}
    try:
        data = json.loads(file.read_text(encoding="utf-8-sig"))
    except ValueError as error:
        raise ValueError(f"{file} is not valid JSON ({error}). Fix it first. Nothing was changed.") from None
    if not isinstance(data, dict):
        raise ValueError(f"{file} should hold a JSON object. Nothing was changed.")
    return data


def put_json(file, data):
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf8")


def with_hooks(data, agent):
    """Add the two hooks beside any existing ones. Returns None when they are already there."""
    if HOOK in json.dumps(data):
        return None
    hook = {"type": "command", "command": ("python " if sys.platform == "win32" else "python3 ") + FIND, "timeout": 20}
    if agent == "Codex":
        hook.update(command="python3 " + FIND, commandWindows="python " + FIND)
    edit = "Edit|Write|NotebookEdit" if agent == "Claude" else "apply_patch"
    hooks = data.setdefault("hooks", {})
    if not isinstance(hooks, dict) or not all(isinstance(hooks.get(e, []), list) for e in ("SessionStart", "PreToolUse")):
        raise ValueError(f"The existing {agent} hooks have an unexpected shape. Nothing was changed.")
    hooks.setdefault("SessionStart", []).append({"matcher": "startup|resume|clear|compact", "hooks": [hook]})
    hooks.setdefault("PreToolUse", []).append({"matcher": edit, "hooks": [dict(hook)]})
    return data


def source(name):
    """This skill's neighbours first, then the user's installed skills."""
    if name == SKILL.name:
        return SKILL
    here = [SKILL.parent] + [root for _, root in planner.skill_roots(SKILL)]
    found = next((root/name for root in here if (root/name/"SKILL.md").is_file()), None)
    if not found:
        raise ValueError(f"No installed skill is called {name}. Nothing was changed.")
    if any(p.is_symlink() for p in found.rglob("*")):
        raise ValueError(f"{found} contains links, so it was not copied. Nothing was changed.")
    return found


def add(file, text):
    old = file.read_bytes().decode("utf-8-sig") if file.is_file() else ""
    line = "\r\n" if "\r\n" in old else "\n"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(((old.rstrip() + line*2 if old.strip() else "") + text.replace("\n", line)).encode("utf8"))


def prepare(project, name, goal, names):
    """Work out every change first. Returns (what it does, how) pairs, so a fault stops before any write."""
    todo, asset = [], lambda n: (ASSETS/n).read_text(encoding="utf8")
    rules, claude, scope = project/"AGENTS.md", project/"CLAUDE.md", project/"PROJECT-SCOPE.md"
    text = rules.read_text(encoding="utf-8-sig") if rules.is_file() else ""
    if "<!-- master-build:rules -->" not in text:
        block = asset("AGENTS.md")
        if text.strip():
            todo.append(("ADD to AGENTS.md: a section on how to work here. Your existing text stays", lambda: add(rules, block)))
        else:
            todo.append(("NEW AGENTS.md: the rules both agents follow",
                         lambda: add(rules, f"# {name}\n\n{block}\n## Project rules\n\n_None yet._\n")))
    text = claude.read_text(encoding="utf-8-sig") if claude.is_file() else ""
    if not re.search(r"^\s*(?:[-*] )?@(?:\./)?AGENTS\.md\s*$", text, re.M):
        todo.append((("ADD to" if text.strip() else "NEW") + " CLAUDE.md: one line that loads AGENTS.md", lambda: add(claude, "@AGENTS.md\n")))
    text = scope.read_text(encoding="utf-8-sig") if scope.is_file() else ""
    if not text.strip():
        todo.append(("NEW PROJECT-SCOPE.md: goal, current work, decisions and what must not change",
                     lambda: add(scope, asset("PROJECT-SCOPE.md").replace("{name}", name).replace("{goal}", goal))))
    elif planner.WORK[0] not in text:
        todo.append(("ADD to PROJECT-SCOPE.md: a part for current work", lambda: add(scope, "## Current work\n\n" + "\n".join(planner.WORK) + "\n")))
    if not (project/HOOK).exists():
        def copy_hook():
            (project/HOOK).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ASSETS/"project_hook.py", project/HOOK)
        todo.append((f"NEW {HOOK}: shows the scope at the start and protects files", copy_hook))
    for agent, path in (("Claude", ".claude/settings.json"), ("Codex", ".codex/hooks.json")):
        data = with_hooks(read_json(project/path), agent)
        if data:
            todo.append((("ADD to" if (project/path).exists() else "NEW") + f" {path}: runs that hook in {agent}",
                         lambda f=project/path, d=data: put_json(f, d)))
    record = read_json(project/RECORD)
    for skill in names:
        shared, copy = project/".agents/skills"/skill, project/".claude/skills"/skill
        origin = shared if shared.exists() else copy if copy.exists() else source(skill)
        made = [p for p in (shared, copy) if not p.exists()]
        if made:
            def copy_skill(origin=origin, made=made, skill=skill, shared=shared):
                for target in made:
                    shutil.copytree(origin, target, ignore=IGNORE)
                record[skill] = digest(shared)
                put_json(project/RECORD, dict(sorted(record.items())))
            todo.append((f"NEW skill {skill} for " + " and ".join("Codex" if p == shared else "Claude" for p in made), copy_skill))
    return todo


def sync(project):
    """Copy edited skills from .agents to .claude, unless the .claude copy was edited too."""
    record, ok = read_json(project/RECORD), True
    for skill, last in list(record.items()):
        shared, copy = project/".agents/skills"/skill, project/".claude/skills"/skill
        if not (shared/"SKILL.md").is_file():
            print(f"MISSING {shared}")
            ok = False
            continue
        new, old = digest(shared), digest(copy) if copy.is_dir() else None
        if new == old:
            record[skill] = new
        elif old in (None, last):
            if old:
                shutil.rmtree(copy)
            shutil.copytree(shared, copy, ignore=IGNORE)
            record[skill] = new
            print(f"UPDATED {skill} for Claude")
        else:
            ok = False
            print(f"DIFFERENT {skill}: the copy in .claude/skills was edited. Move that edit to .agents/skills, then make both the same.")
    put_json(project/RECORD, record)
    print("Both agents have the same skills." if ok else "Some skills need attention.")
    return ok


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("folder", help="list what would be added, or add it with --write")
    p.add_argument("project", type=Path)
    p.add_argument("--name", required=True)
    p.add_argument("--goal", required=True, help="what the user is building, in their words")
    p.add_argument("--skills", nargs="*", default=[], help="skills to keep inside the project, besides master-build")
    p.add_argument("--write", action="store_true")
    sub.add_parser("sync", help="give Claude the skills edited in .agents/skills").add_argument("project", type=Path)
    args = parser.parse_args(argv)
    project = args.project.resolve()
    if args.command == "sync":
        return 0 if sync(project) else 1
    if project == Path.home() or project == Path(project.anchor) or SKILL.is_relative_to(project) and (project/"skills").is_dir() and not (project/".agents").exists():
        raise ValueError(f"{project} is not a project folder.")
    if project.exists() and not project.is_dir():
        raise ValueError(f"{project} is a file.")
    todo = prepare(project, args.name.strip(), args.goal.strip(), list(dict.fromkeys([SKILL.name, *args.skills])))
    for words, act in todo:
        if args.write:
            act()
        print(words)
    print("Everything is already in place." if not todo else "Done." if args.write else "Nothing was written. Add --write to do this.")
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        sys.exit(str(error))
