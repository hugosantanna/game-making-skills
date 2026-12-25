"""Project hook for Claude Code and Codex. Shows the scope when a session starts and protects "Do not change" files.

It reads PROJECT-SCOPE.md and writes nothing. It sees file-editing tools only, not shell commands or other programs.
"""
import fnmatch
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
SCOPE = ROOT/"PROJECT-SCOPE.md"
LIMIT = 8000


def frozen(text):
    part = re.search(r"^## Do not change[ \t]*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    lines = part.group(1).splitlines() if part else []
    return [m.group(1).strip() for line in lines if (m := re.match(r"\s*(?:[-*]\s+)?`([^`]+)`", line))]


def edited(data):
    """Paths from Claude's edit tools and from Codex's apply_patch."""
    given = data.get("tool_input")
    given = given if isinstance(given, dict) else {}
    paths = [given[k] for k in ("file_path", "notebook_path", "path") if isinstance(given.get(k), str)]
    patch = given.get("command") or given.get("input") or ""
    if data.get("tool_name") == "apply_patch" and isinstance(patch, str):
        paths += re.findall(r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+?)\s*$", patch, re.M)
    return paths


def plain(path, base):
    return os.path.normcase(os.path.realpath(os.path.join(base, path))).replace("\\", "/")


def main():
    data = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace") or "{}")
    if not SCOPE.is_file():
        return 0
    text = SCOPE.read_text(encoding="utf-8-sig", errors="replace")
    if data.get("hook_event_name") == "SessionStart":
        more = "" if len(text) <= LIMIT else f"\n\n[Cut here. Read the rest in {SCOPE.name}.]"
        print("The project's current scope, from PROJECT-SCOPE.md:\n\n" + text[:LIMIT] + more)
    elif data.get("hook_event_name") == "PreToolUse":
        for path in edited(data):
            target = plain(path, data.get("cwd") or ROOT)
            for rule in frozen(text):
                guard = plain(rule.rstrip("/\\"), ROOT)
                if target == guard or target.startswith(guard + "/") or fnmatch.fnmatchcase(target, guard):
                    print(f"{path} is protected: PROJECT-SCOPE.md lists `{rule}` under \"Do not change\". "
                          "Ask the user. If they agree, update that list first.", file=sys.stderr)
                    return 2
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        code = main()
    except (OSError, ValueError, AttributeError) as error:
        print(f"Project hook skipped: {error}", file=sys.stderr)
        code = 1
    sys.exit(code)
