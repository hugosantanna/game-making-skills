"""Copy one skill from this checkout into a local Codex skills directory."""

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
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", help="Directory name inside skills/")
    parser.add_argument("--dest", type=Path, default=home / "skills",
                        help="Parent skills directory (defaults to CODEX_HOME/skills)")
    args = parser.parse_args()
    try:
        print(f"Installed {install(args.name, args.dest)}")
        print(f"Open a fresh Codex session to use ${args.name}")
    except (OSError, ValueError) as error:
        sys.exit(str(error))
