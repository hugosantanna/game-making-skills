"""Copy one skill from this checkout into Codex or Claude Code."""

import argparse
import os
from pathlib import Path
import shutil
import sys


ROOT = Path(__file__).resolve().parent


def install(name, dest):
    available = {p.name: p for p in (ROOT / "skills").iterdir()
                 if not p.is_symlink() and (p / "SKILL.md").is_file()}
    if name not in available:
        raise ValueError(f"Choose a skill from {', '.join(sorted(available))}")
    source = available[name]
    target = dest.expanduser().resolve() / name
    if target.exists() or target.is_symlink():
        raise FileExistsError(f"Already exists: {target}. Back up your local changes before updating.")
    if source in target.parents:
        raise ValueError("Choose a destination outside the source skill")
    if any(p.is_symlink() for p in source.rglob("*")):
        raise ValueError("The source folder must not contain symbolic links")
    shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"))
    shutil.copy2(ROOT / "LICENSE", target / "LICENSE")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", help="Directory name inside skills/")
    parser.add_argument("--claude", action="store_true", help="Install for Claude Code instead of Codex")
    parser.add_argument("--dest", type=Path, help="Override the parent skills directory")
    args = parser.parse_args()
    if args.claude:
        home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    else:
        home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    try:
        installed = install(args.name, args.dest or home / "skills")
        print(f"Installed {installed}")
        if args.claude or installed.parent.parent.name == ".claude":
            print(f"Open a fresh Claude Code session to use /{args.name}")
        else:
            print(f"Open a fresh Codex session to use ${args.name}")
    except (OSError, ValueError) as error:
        sys.exit(str(error))
