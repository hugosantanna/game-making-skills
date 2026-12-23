"""Read a prop manifest or a small modeling brief without executing pack code."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys

AXES = ("width", "depth", "height")
ANGLES = {
    "front": (0, 0), "front-right": (45, 0), "right": (90, 0), "rear-right": (135, 0),
    "back": (180, 0), "rear-left": (-135, 0), "left": (-90, 0), "front-left": (-45, 0),
    "top": (0, 90), "hero": (-45, 30), "low": (135, -25), "bottom": (0, -90),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    hashed = hashlib.sha256()
    with path.open("rb") as src:
        for data in iter(lambda: src.read(1024 * 1024), b""):
            hashed.update(data)
    return hashed.hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def text(value):
    return isinstance(value, str) and bool(value.strip())


def check_id(key):
    require(text(key) and re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", key)
            and len(key) <= 55 and not re.fullmatch(r"con|prn|aux|nul|com\d|lpt\d", key),
            f"Invalid view ID {key!r}")


def check_angle(target):
    if target is None:
        return None
    require(isinstance(target, dict), "Expected a camera target")
    pair = [target.get("azimuth_deg"), target.get("elevation_deg")]
    require(all(type(n) in (int, float) and -limit <= n <= limit for n, limit in zip(pair, (180, 90))),
            "Check azimuth and elevation")
    return pair


def picture(root, filename):
    require(text(filename) and not Path(filename).is_absolute(), "Use relative image paths")
    path = (root / filename).resolve()
    require(path.is_relative_to(root) and path.is_file() and path.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"),
            f"Missing or unsafe image {filename}")
    with path.open("rb") as src:
        header = src.read(12)
    require(header.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff"))
            or (header.startswith(b"RIFF") and header[8:] == b"WEBP"), f"Unrecognized image {filename}")
    return path


def source_file(path):
    return (path / "manifest.json" if path.is_dir() else path).resolve()


def drawing_info(root, meta, dims, views):
    require(meta.get("unit") == "mm" and meta.get("data") == "blueprint.json"
            and meta.get("drawing") == "blueprint.svg", "Expected the two blueprint files in millimeters")
    for name in ("blueprint.json", "blueprint.svg"):
        path = root / name
        require(path.resolve().is_relative_to(root) and path.is_file() and digest(path) == meta["sha256"][name],
                f"Changed or missing {name}")
    sheet = read(root / "blueprint.json")
    require(sheet["unit"] == "mm" and sheet["schema"] == 1 and sheet["status"] == meta["status"],
            "Inconsistent blueprint revision or units")
    require(sheet["dimensions_mm"] == {axis: round(n * 10, 6) for axis, n in dims.items()},
            "Blueprint millimeters disagree with the resting dimensions in centimeters")
    for key in ("front", "right", "top"):
        view = sheet["views"][key]
        if view["id"] is not None:
            require(views[view["id"]]["sha256"] == view["sha256"], f"Changed source for {key} drawing")
    return {k: sheet[k] for k in ("status", "origin", "dimensions_mm", "evidence", "features", "caution")}


def load_source(path):
    path = source_file(path)
    data = read(path)
    require(isinstance(data, dict), "Expected a prop manifest or a brief")
    pack = "subject" in data or "views" in data or "status" in data
    if pack:
        require(data.get("subject") == "prop" and data.get("schema") == 1, "Use a prop reference manifest")
        require(data.get("status") in ("complete", "partial") and data.get("views"),
                "A shot plan has no reviewed views. Use the underlying brief for a concept model")
    brief = data["brief"] if pack else data
    require(isinstance(brief, dict) and isinstance(brief.get("references"), list),
            "Resolve the real reference first. Set references to [] for a design from text")
    for key in ("name", "front", "rest_state", "contact"):
        require(text(brief.get(key)), f"Describe {key}")
    dims = brief.get("dimensions_cm", {})
    require(isinstance(dims, dict) and set(dims) <= set(AXES)
            and all(type(n) in (int, float) and math.isfinite(n) and n > 0 for n in dims.values()),
            "Use positive width, depth or height in dimensions_cm")
    require(not dims or text(brief.get("dimension_basis")), "Give the basis of the resting dimensions")
    originals = {}
    for ref in brief["references"]:
        require(isinstance(ref, dict) and ("id" in ref) != ("view" in ref), "Use id or view per input")
        key = ref.get("id", ref.get("view"))
        check_id(key)
        require(key not in originals, f"Repeated original {key}")
        require(ref.get("kind") in ("photo", "drawing", "other", "generated"), f"Identify the source kind for {key}")
        require(text(ref.get("note")), f"Record what {key} shows")
        originals[key] = ref

    views = {}
    for record in data["views"] if pack else brief["references"]:
        shot = record["shot"] if pack else record
        key = shot["id"] if pack else shot.get("id", shot.get("view"))
        check_id(key)
        require(key not in views, f"Duplicate view {key}")
        filename = record["file"]
        image = picture(path.parent, filename)
        sha = digest(image)
        original = originals.get(key)
        if pack:
            require(sha == record.get("sha256"), f"Source pixels changed for {key}")
            refs = shot["references"]
            require(isinstance(refs, list) and len(set(refs)) == len(refs) and all(r in views for r in refs)
                    and record.get("inputs") == {r: views[r]["sha256"] for r in refs},
                    f"Missing or changed dependencies for {key}")
            require(text(record.get("source")) != text(record.get("prompt")), f"Unclear provenance of {key}")
            if original:
                require(original["file"] == filename and original["credit"] == record["source"]
                        and original["note"] == record["note"] and not refs, f"Changed original {key}")
                if "provenance" in record:
                    require(record["provenance"] == {k: original[k] for k in ("kind", "role", "rights", "url")
                                                     if k in original}, f"Changed source metadata for {key}")
        kind = original["kind"] if original else "provided" if record.get("source") else "generated"
        angle = check_angle(shot.get("target"))
        if not pack and "view" in shot and angle is None and key in ANGLES:
            angle = list(ANGLES[key])
        views[key] = dict(file=filename, sha256=sha, kind=kind, note=record["note"], angle=angle,
                          role=(original or {}).get("role", shot.get("group", "form")),
                          credit=(original or {}).get("credit", record.get("source")),
                          rights=(original or {}).get("rights"))
    require(set(originals) <= set(views), "The pack is missing a listed original")
    fields = ("name", "description", "front", "rest_state", "alternate_state", "contact", "dimension_basis",
              "identity", "style", "assumptions", "limitations")
    pictures = {k: v["sha256"] for k, v in views.items()}
    drawing = drawing_info(path.parent, data["blueprint"], dims, views) if "blueprint" in data else None
    return {**{k: brief[k] for k in fields if k in brief}, "dimensions_cm": dims, "source_sha256": digest(path),
            "blueprint": drawing,
            "images_sha256": hashlib.sha256(json.dumps(pictures, sort_keys=True).encode()).hexdigest(),
            "coverage": data.get("status", "brief"), "missing": data.get("missing", []), "views": views}


def camera(source, key):
    check_id(key)
    view = source["views"].get(key)
    if view:
        require(view["angle"] is not None and view["role"] != "style",
                f"{key} has no usable neutral camera. Choose a different view")
        return view["angle"]
    require(key in ANGLES, f"Unknown direction {key}")
    return ANGLES[key]


def verify_review(source, master, folder):
    report = read(folder / "review.json")
    require(report["source_sha256"] == source["source_sha256"], "The source changed since review")
    require(report["images_sha256"] == source["images_sha256"], "Reference images changed since review")
    require(report["master_sha256"] == digest(master), "The master changed since review")
    require(report["renders"], "No review images")
    for item in report["renders"]:
        check_id(item["id"])
        require(item["file"] == item["id"] + ".png", "Changed render filename")
        try:
            actual = digest(picture(folder.resolve(), item["file"]))
        except (OSError, ValueError):
            actual = None
        require(actual == item["sha256"], f"Changed render {item['file']}")
    require(report["gallery_sha256"] == digest(folder / "index.html"), "Changed review gallery")
    require(not report["errors"], "Outstanding model checks: " + ", ".join(report["errors"]))
    print(f'Checked source, master, gallery and {len(report["renders"])} renders. Visual review still applies.')


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--verify", type=Path, nargs=2, metavar=("MASTER", "REVIEW"))
    options = parser.parse_args()
    try:
        source = load_source(options.source)
        if options.verify:
            verify_review(source, *options.verify)
        else:
            print(json.dumps(source, indent=2, ensure_ascii=False, allow_nan=False))
    except (ValueError, OSError, KeyError, TypeError, OverflowError, AttributeError) as error:
        sys.exit(f"Prop input: {error}")
