"""Local, deterministic output packs. No network, services or other skills needed."""
import argparse
import hashlib
import json
import sys
from pathlib import Path


def encode(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def read(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate field {key}")
            result[key] = value
        return result

    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write_new(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def pack_files(source, render, title):
    files = {"brief.json": encode(source), **render(source)}
    manifest = {"format": 1, "generator": title, "inputs": "brief.json",
                "sha256": {name: digest(text) for name, text in files.items()}}
    return {**files, "manifest.json": encode(manifest)}


def run(title, starter, render, default_name, extra=None, alternatives=None):
    p = argparse.ArgumentParser(description=title)
    commands = p.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="Write a new editable example brief")
    init.add_argument("path", type=Path)
    init.add_argument("--name", default=default_name)
    init.add_argument("--seed", type=int, default=21)
    build = commands.add_parser("build", help="Build a new output directory from an edited brief")
    build.add_argument("brief", type=Path)
    build.add_argument("folder", type=Path)
    check = commands.add_parser("verify", help="Reproduce the pack in memory and verify all generated files")
    check.add_argument("folder", type=Path)
    if extra:
        extra(commands)
    args = p.parse_args()
    try:
        if hasattr(args, "action"):
            return args.action(args)
        if args.command == "init":
            sample = starter(args.name, args.seed)
            render(sample)
            write_new(args.path, encode(sample))
            print(args.path.resolve())
            return
        checking = args.command == "verify"
        brief = args.folder / "brief.json" if checking else args.brief
        if checking and alternatives:
            generator = read(args.folder / "manifest.json")["generator"]
            if generator in alternatives:
                title, render = generator, alternatives[generator]
        files = pack_files(read(brief), render, title)
        if not checking:
            args.folder.mkdir(parents=True, exist_ok=False)
        for name, content in files.items():
            path = args.folder / name
            if checking:
                if path.is_symlink() or path.read_bytes() != content.encode("utf-8"):
                    raise ValueError(f"Changed output {name}. Keep the old set and build a new revision.")
            else:
                write_new(path, content)
        print("Verified" if checking else "Built", len(files), "files in", args.folder.resolve())
    except FileExistsError as error:
        sys.exit(f"Choose a fresh output path. Already exists: {error.filename}")
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, OverflowError) as error:
        sys.exit(f"{title} stopped: {error}")
