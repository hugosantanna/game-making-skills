"""Assemble and verify a local character study. This helper makes no network calls."""

import argparse
import hashlib
import html
import json
import math
from pathlib import Path
import re
import shutil
import struct
import sys
import zlib

from views import GROUPS, RING, SETS, make_prompt, shot_list

ASSETS = Path(__file__).resolve().parents[1] / "assets"
ID = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
RESERVED = re.compile(r"(?:con|prn|aux|nul|com[0-9]|lpt[0-9])")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def dump(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n"


def write(path, text):
    require(not path.is_symlink(), f"Refusing to replace symlink {path.name}")
    path.write_text(text, encoding="utf-8", newline="\n")


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def check_brief(b):
    require(isinstance(b, dict), "Expected a brief object")
    style = b.get("style")
    require(isinstance(style, dict) and style.get("kind") in ("ultra-realistic", "artistic"),
            "Ask for the visual style before starting a pack")
    require(nonempty(style.get("direction")), "Specify a concrete style direction")
    if style["kind"] == "artistic":
        require(style["direction"].strip().lower() not in ("artistic", "stylized", "non-photorealistic"),
                "Ask which specific artistic style the user wants")
    for key in ("name", "description", "generator"):
        require(nonempty(b.get(key)), f"Missing {key}")
    for key in ("identity", "assumptions", "limitations"):
        require(isinstance(b.get(key), list) and all(nonempty(i) for i in b[key]), f"Expected list of strings: {key}")
    require(b["identity"], "List the traits to keep fixed")
    height = b.get("height_cm")
    if height is not None:
        require(type(height) in (int, float) and math.isfinite(height) and height > 0
                and nonempty(b.get("height_basis")), "For a known height give positive height_cm and height_basis")
    return b


def check_shots(shots):
    require(isinstance(shots, list) and shots, "Provide at least one shot")
    seen = set()
    for s in shots:
        require(isinstance(s, dict), "Invalid shot")
        key = s.get("id")
        require(nonempty(key) and ID.fullmatch(key) and len(key) <= 80 and not RESERVED.fullmatch(key),
                f"Invalid shot id: {key!r}")
        require(key not in seen, f"Duplicate shot: {key}")
        require(s.get("group") in GROUPS and nonempty(s.get("guide")), f"Check group and guide for {key}")
        require("framing" not in s or nonempty(s["framing"]), f"Invalid framing for {key}")
        if "target" in s:
            target = s["target"]
            require(isinstance(target, dict) and s["group"] in ("Head", "Body"),
                    f"Use camera targets for neutral Head or Body shots: {key}")
            for axis, limit in (("azimuth_deg", 180), ("elevation_deg", 90)):
                value = target.get(axis)
                require(type(value) in (int, float) and -limit <= value <= limit, f"Invalid {axis} for {key}")
        refs = s.get("references")
        require(isinstance(refs, list) and all(nonempty(r) and r in seen for r in refs)
                and len(set(refs)) == len(refs), f"{key} must refer to distinct, earlier shots")
        seen.add(key)
    return shots


def start(folder, brief_file, scope):
    brief = check_brief(read(brief_file))
    shots = check_shots(shot_list(scope))
    folder.mkdir(parents=True, exist_ok=False)
    for name in ("images", "records"):
        (folder / name).mkdir()
    write(folder / "brief.json", dump(brief))
    write(folder / "shots.json", dump(shots))
    print(f"Prepared {len(shots)} planned views in {folder}")


def plan(folder):
    return check_brief(read(folder / "brief.json")), check_shots(read(folder / "shots.json"))


def png_dimensions(data):
    # Check chunk boundaries and checksums even when Pillow is unavailable.
    require(data[:8] == b"\x89PNG\r\n\x1a\n", "Expected an original PNG")
    offset, size, pixels = 8, None, False
    while offset + 12 <= len(data):
        length, tag = struct.unpack_from(">I4s", data, offset)
        end = offset + 8 + length
        require(end + 4 <= len(data), "Truncated PNG")
        require(zlib.crc32(data[offset + 4:end]) == struct.unpack_from(">I", data, end)[0],
                "PNG checksum mismatch")
        if size is None:
            require(tag == b"IHDR" and length == 13, "Invalid PNG header")
            size = struct.unpack_from(">II", data, offset + 8)
        if tag == b"IDAT" and length:
            pixels = True
        if tag == b"IEND":
            require(pixels and length == 0 and end + 4 == len(data), "Invalid PNG end")
            return size
        offset = end + 4
    raise ValueError("Incomplete PNG")


def inspect_image(path):
    data = path.read_bytes()
    try:
        from PIL import Image
    except ImportError:
        require(path.suffix.lower() == ".png", "Use a PNG original or install Pillow to check JPEG and WebP")
        kind, size = "png", png_dimensions(data)
    else:
        with Image.open(path, formats=["PNG", "JPEG", "WEBP"]) as im:
            kind, size = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}[im.format], im.size
            require(getattr(im, "n_frames", 1) == 1, "Use a single still")
            if kind == "png":
                png_dimensions(data)
            im.load()
    require(min(size) > 0, "Image has no pixels")
    return dict(format=kind, width=size[0], height=size[1], sha256=hashlib.sha256(data).hexdigest())


def child(folder, relative):
    path = folder / relative
    require(path.resolve().is_relative_to(folder.resolve()) and not path.is_symlink(),
            f"Path outside pack or symbolic link: {relative}")
    return path


def checked(folder, shots):
    """Reconstruct the reviewed subset, checking the entire chain back to the source."""
    records, hashes = {}, set()
    for s in shots:
        key = s["id"]
        path = child(folder, f"records/{key}.json")
        if not path.exists():
            continue
        rec = read(path)
        require(isinstance(rec, dict) and rec.get("shot") == s, f"Shot changed since review: {key}")
        require(nonempty(rec.get("note")), f"Missing review for {key}")
        require((nonempty(rec.get("prompt")) and rec.get("source") is None)
                or (nonempty(rec.get("source")) and rec.get("prompt") is None),
                f"Specify the actual prompt or supplied source for {key}")
        require(all(r in records for r in s["references"]), f"Missing input for {key}")
        require(rec.get("inputs") == {r: records[r]["sha256"] for r in s["references"]},
                f"Source changed for {key}")
        kind = rec.get("format")
        require(kind in ("png", "jpg", "webp") and rec.get("file") == f"images/{key}.{kind}", f"Invalid path for {key}")
        meta = inspect_image(child(folder, rec["file"]))
        require(all(rec.get(k) == v for k, v in meta.items()), f"Image changed since review: {key}")
        require(meta["sha256"] not in hashes, f"Identical image used twice: {key}")
        hashes.add(meta["sha256"])
        records[key] = rec
    extras = {p.name for p in child(folder, "records").glob("*.json")} - {k + ".json" for k in records}
    require(not extras, f"Reviewed shots no longer in plan: {sorted(extras)}")
    return records


def record(args, brief, shots, shot):
    folder, key = args.folder, shot["id"]
    records = checked(folder, shots)
    require(key not in records, f"{key} already reviewed. Start a revision in a fresh folder")
    missing = [r for r in shot["references"] if r not in records]
    require(not missing, f"Review these inputs first: {missing}")
    require(nonempty(args.note), "Add a specific review note")
    prompt = None
    if args.prompt_file:
        prompt = args.prompt_file.read_text(encoding="utf-8-sig").strip()
    elif args.suggested:
        prompt = make_prompt(brief, shot)
    require(nonempty(prompt) or nonempty(args.provided), "Give the actual prompt or source")
    meta = inspect_image(args.image)
    require(all(r["sha256"] != meta["sha256"] for r in records.values()), "Identical image used twice")
    filename = f"images/{key}.{meta['format']}"
    rec = dict(shot=shot, file=filename, **meta, prompt=prompt, source=args.provided,
               inputs={r: records[r]["sha256"] for r in shot["references"]}, note=args.note.strip())
    with args.image.open("rb") as src, child(folder, filename).open("xb") as dst:
        shutil.copyfileobj(src, dst)
    with child(folder, f"records/{key}.json").open("x", encoding="utf-8", newline="\n") as out:
        out.write(dump(rec))
    print(f"Recorded {key} at {meta['width']} x {meta['height']}")


def scale_note(brief):
    if brief.get("height_cm") is None:
        return "Height is unknown. Work in relative proportions until a scale is chosen."
    return f"Design height {brief['height_cm']} cm ({brief['height_basis']})."


CONVENTION = {
    "basis": "Intended camera directions, not calibrated measurements.",
    "azimuth": "0 front, +90 character right, -90 character left, 180 back.",
    "elevation": "0 level, positive above, negative below.",
    "blender": "Subject faces -Y, +Z up. Right profile camera on -X. Overhead image has forehead at bottom."
}


def target_label(shot):
    target = shot.get("target")
    if not target:
        return ""
    return f"Az {target['azimuth_deg']:+g}° · El {target['elevation_deg']:+g}°"


def review_order(record):
    s = record["shot"]
    t = s.get("target")
    return (GROUPS.index(s["group"]), t is None, bool(t and t["elevation_deg"]),
            t["azimuth_deg"] % 360 if t else 0)


def coverage(shots):
    result = {}
    for group in ("Head", "Body"):
        aimed = [s for s in shots if s["group"] == group and "target" in s]
        if not aimed:
            continue
        level = [s for s in aimed if s["target"]["elevation_deg"] == 0]
        angles = {s["target"]["azimuth_deg"] % 360 for s in level}
        ordered = sorted(aimed, key=lambda s: review_order({"shot": s}))
        result[group] = dict(
            camera_frames=[s["id"] for s in ordered],
            level_ids=[s["id"] for s in sorted(level, key=lambda s: s["target"]["azimuth_deg"] % 360)],
            missing_45deg=[az for az in RING if az % 360 not in angles],
            other_elevations=[s["id"] for s in ordered if s["target"]["elevation_deg"] != 0],
        )
    return result


def gallery(brief, records, state):
    esc = html.escape
    tiles = []
    for rec in sorted(records.values(), key=review_order):
        key = rec["shot"]["id"]
        angle = target_label(rec["shot"])
        target = rec["shot"].get("target")
        orbit = ""
        if target and target["elevation_deg"] == 0:
            orbit = f' data-azimuth="{target["azimuth_deg"] % 360:g}"'
        if angle:
            angle = f'<small title="Target direction, not a measured camera">{esc(angle)}</small>'
        title = esc(key.replace("-", " ").capitalize())
        group = esc(rec["shot"]["group"])
        size = f'{rec["width"]} × {rec["height"]}'
        tiles.append(f'''<article data-group="{group}" id="{key}"{orbit}>
<a class="photo" href="{rec['file']}" aria-label="Inspect {title}">
<img src="{rec['file']}" alt="{title}" loading="lazy" width="{rec['width']}" height="{rec['height']}"></a>
<div class="caption"><span>{group} &nbsp; / &nbsp; {size}</span>
<h2>{title}</h2>{angle}<p>{esc(rec['note'])}</p>
<button class="pin" hidden aria-pressed="false">Pin for comparison</button></div></article>''')
    values = dict(name=esc(brief["name"]), style=esc(brief["style"]["direction"]),
                  description=esc(brief["description"]), count=str(len(records)),
                  scale=esc(scale_note(brief)), state=esc(state), tiles="\n".join(tiles),
                  issues="".join(f"<li>{esc(item)}</li>" for item in brief["limitations"]))
    template = (ASSETS / "gallery.html").read_text(encoding="utf-8")
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values[m[1]], template)


def handoff(brief, records, missing):
    # Keep user text literal in Markdown. Paths are built only from validated IDs.
    def literal(text):
        return re.sub(r"([\\*_#\[\]()~|!>+\x60])", r"\\\1", html.escape(text.replace("\n", " "), quote=False))

    lines = [f"# {literal(brief['name'])}", "", literal(brief["description"]), "",
             literal(brief["style"]["direction"]), "", literal(scale_note(brief)),
             "", f"Image source — {literal(brief['generator'])}", ""]
    if missing:
        lines += ["**Partial study.** Still missing " + ", ".join(missing) + ".", ""]
    for key, title in (("identity", "Keep fixed"), ("assumptions", "Design choices"), ("limitations", "Review before modeling")):
        if brief[key]:
            lines += ["## " + title, ""] + ["- " + literal(x) for x in brief[key]] + [""]
    lines += ["## How to use the views", "",
              "Use the closest neutral views for shape and the body for proportion. Choose a common scale before tracing. "
              "Sides refer to the character. Use pose studies for weight, contact and clothing clearance. "
              "Generated views are approximate. They do not establish calibrated depth, a skeleton or motion timing.", "",
              "Open [the gallery](index.html) to compare the originals. The [manifest](manifest.json) records "
              "the exact prompts, input order and file hashes.", ""]
    rings = coverage([r["shot"] for r in records.values()])
    if rings:
        lines += ["## Camera targets", "", *CONVENTION.values(), ""]
        for group, info in rings.items():
            gaps = ", ".join(str(a) + "°" for a in info["missing_45deg"])
            note = "Missing at eye or waist level — " + gaps if gaps else "All eight 45° directions represented"
            lines.append(f"- {group} · {note} · {len(info['other_elevations'])} additional elevations")
        lines.append("")
    for group in GROUPS:
        items = [r for r in sorted(records.values(), key=review_order) if r["shot"]["group"] == group]
        if items:
            lines += [f"### {group}", ""]
            for r in items:
                angle = target_label(r["shot"])
                label = " · " + angle if angle else ""
                lines.append(f'- [{r["shot"]["id"]}]({r["file"]}){label} · {r["width"]} × {r["height"]} · {literal(r["note"])}')
            lines.append("")
    return "\n".join(lines)


def outputs(folder, partial):
    brief, shots = plan(folder)
    records = checked(folder, shots)
    missing = [s["id"] for s in shots if s["id"] not in records]
    require(records, "No reviewed images yet. Use plan for a text-only handoff")
    require(not missing or partial, f"Missing {missing}. Use --partial to label an unfinished pack")
    status = "partial" if missing else "complete"
    manifest = dict(schema=1, status=status, brief=brief, views=list(records.values()), missing=missing,
                    camera_convention=CONVENTION, coverage=coverage([r["shot"] for r in records.values()]))
    state = f"Partial · {len(missing)} missing" if missing else "Complete"
    return {"manifest.json": dump(manifest), "index.html": gallery(brief, records, state),
            "HANDOFF.md": handoff(brief, records, missing)}


def verify(folder, partial=False):
    files = outputs(folder, partial)
    for name, text in files.items():
        actual = child(folder, name).read_text(encoding="utf-8")
        require(actual == text, f"Stale or modified {name}. Review the inputs, then run build")
    return json.loads(files["manifest.json"])


def require_modeling(manifest):
    """Require the biped preset directions even if the edited plan was shorter."""
    def angle(s):
        t = s["target"]
        return (s["group"], t["azimuth_deg"] % 360, t["elevation_deg"])

    present = {angle(r["shot"]) for r in manifest["views"] if "target" in r["shot"]}
    missing = [s["id"] for s in shot_list("modeling") if angle(s) not in present]
    require(not missing, f"Missing neutral modeling directions: {', '.join(missing)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="cmd", required=True)
    for name in ("init", "plan", "prompt", "record", "build", "verify"):
        command = commands.add_parser(name)
        command.add_argument("folder", type=Path)
        if name == "init":
            command.add_argument("--brief", required=True, type=Path)
            command.add_argument("--set", dest="scope", choices=SETS, default="full")
        if name in ("prompt", "record"):
            command.add_argument("id")
        if name == "record":
            command.add_argument("image", type=Path)
            command.add_argument("--note", required=True)
            origin = command.add_mutually_exclusive_group(required=True)
            origin.add_argument("--prompt-file", type=Path, help="Exact text used for this image")
            origin.add_argument("--suggested", action="store_true", help="Used the generated prompt verbatim")
            origin.add_argument("--provided", help="Source or credit for an existing reference")
        if name == "verify":
            command.add_argument("--require-modeling", action="store_true",
                                 help="Require all 22 neutral biped camera targets")
        if name in ("build", "verify"):
            command.add_argument("--partial", action="store_true")
    args = parser.parse_args()
    folder = args.folder
    if args.cmd == "init":
        return start(folder, args.brief, args.scope)
    if args.cmd == "build":
        for name, content in outputs(folder, args.partial).items():
            write(folder / name, content)
        print(f"Built {folder / 'index.html'}")
    elif args.cmd == "verify":
        result = verify(folder, args.partial)
        if args.require_modeling:
            require_modeling(result)
            print('All 22 neutral modeling directions represented')
        print(f"Verified {len(result['views'])} views ({result['status']})")
    else:
        brief, shots = plan(folder)
        if args.cmd == "plan":
            print(dump(dict(status="plan only", brief=brief, camera_convention=CONVENTION, coverage=coverage(shots),
                            shots=[dict(s, prompt=make_prompt(brief, s)) for s in shots])), end="")
            return
        shot = next((s for s in shots if s["id"] == args.id), None)
        require(shot, f"Unknown view: {args.id}")
        if args.cmd == "prompt":
            print(make_prompt(brief, shot))
        else:
            record(args, brief, shots, shot)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, OverflowError) as exc:
        sys.exit(f"Reference pack: {exc}")
