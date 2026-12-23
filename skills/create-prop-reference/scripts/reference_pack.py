"""Assemble and verify a local prop study. Adapted from maulmota’s character pack (MIT)."""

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
from urllib.parse import urlsplit

import blueprint
from prop_views import (CONVENTION, GROUPS, RING, ROLES, SETS, make_prompt, shot_list,
                        source_id, with_sources)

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


def check_id(key):
    # Image empties in Blender retain the full prop ID.
    require(nonempty(key) and ID.fullmatch(key) and len(key) <= 55 and not RESERVED.fullmatch(key),
            f"Invalid shot id: {key!r}")


def check_references(refs):
    require(isinstance(refs, list), "Check for a real reference first. Set references to [] to proceed without one")
    seen = set()
    for ref in refs:
        require(isinstance(ref, dict) and ("id" in ref) != ("view" in ref),
                "Give a reference its own id or use view for an exact match")
        key = source_id(ref)
        check_id(key)
        require(key not in seen, f"Duplicate reference: {key}")
        seen.add(key)
        require(ref.get("kind") in ("photo", "drawing", "other") and ref.get("role") in ROLES,
                f"Specify reference kind and role for {key}")
        for field in ("file", "credit", "rights", "note"):
            require(nonempty(ref.get(field)), f"Missing reference {field} for {key}")
        if "url" in ref:
            require(nonempty(ref["url"]), f"Missing source URL for {key}")
            url = urlsplit(ref["url"])
            require(url.scheme in ("http", "https") and url.hostname and not url.username and not url.password
                    and not re.search(r'[<>\\\s"]', ref["url"]),
                    f"Use a public http(s) source URL for {key}")
        if "view" in ref:
            require(ref["role"] != "style", f"A style reference cannot stand in for {key}")


def check_brief(b):
    require(isinstance(b, dict), "Expected a brief object")
    check_references(b.get("references"))
    style = b.get("style")
    require(isinstance(style, dict) and style.get("kind") in ("ultra-realistic", "artistic"),
            "Ask for the visual style before starting a pack")
    require(nonempty(style.get("direction")), "Specify a concrete style direction")
    if style["kind"] == "artistic":
        require(style["direction"].strip().lower() not in ("artistic", "stylized", "stylised", "non-photorealistic", "cinematic"),
                "Ask which specific artistic style the user wants")
    for key in ("name", "description", "generator", "front", "rest_state", "contact"):
        require(nonempty(b.get(key)), f"Missing {key}")
    for key in ("identity", "assumptions", "limitations"):
        require(isinstance(b.get(key), list) and all(nonempty(i) for i in b[key]), f"Expected list of strings: {key}")
    require(b["identity"], "List the traits to keep fixed")
    if b.get("alternate_state") is not None:
        require(nonempty(b["alternate_state"]) and b["alternate_state"] != b["rest_state"],
                "Describe a distinct alternate state or omit it")
    size = b.get("dimensions_cm")
    if size is not None:
        require(isinstance(size, dict) and size and set(size) <= {"width", "depth", "height"}
                and all(type(v) in (int, float) and math.isfinite(v) and v > 0 for v in size.values())
                and nonempty(b.get("dimension_basis")),
                "Use positive dimensions_cm (width, depth or height) with dimension_basis")
    return b


def check_shots(shots):
    require(isinstance(shots, list) and shots, "Provide at least one shot")
    seen = set()
    for s in shots:
        require(isinstance(s, dict), "Invalid shot")
        key = s.get("id")
        check_id(key)
        require(key not in seen, f"Duplicate shot: {key}")
        require(s.get("group") in GROUPS and nonempty(s.get("guide")), f"Check group and guide for {key}")
        require("framing" not in s or nonempty(s["framing"]), f"Invalid framing for {key}")
        if "state" in s:
            require(s["group"] in ("Detail", "State", "Use") and nonempty(s["state"]),
                    f"Use a state override only for a detail, state or use view: {key}")
        if "target" in s:
            target = s["target"]
            require(isinstance(target, dict) and s["group"] == "Form",
                    f"Use camera targets only for neutral Form shots: {key}")
            for axis, limit in (("azimuth_deg", 180), ("elevation_deg", 90)):
                value = target.get(axis)
                require(type(value) in (int, float) and -limit <= value <= limit, f"Invalid {axis} for {key}")
        refs = s.get("references")
        require(isinstance(refs, list) and all(nonempty(r) and r in seen for r in refs)
                and len(set(refs)) == len(refs), f"{key} must refer to distinct, earlier shots")
        seen.add(key)
    return shots


def provenance(ref):
    return {k: ref[k] for k in ("kind", "role", "rights", "url") if k in ref}


def start(folder, brief_file, scope):
    brief = check_brief(read(brief_file))
    shots = check_shots(with_sources(brief, scope))
    require(not folder.exists(), "Choose a new pack folder")
    # Inspect all inputs before creating anything. Only relative pack filenames travel.
    imports, hashes = [], set()
    for ref, shot in zip(brief["references"], shots):
        original = brief_file.parent / ref["file"]
        meta = inspect_image(original)
        require(meta["sha256"] not in hashes, "Identical reference used twice")
        hashes.add(meta["sha256"])
        ref["file"] = f'images/{shot["id"]}.{meta["format"]}'
        imports.append((original, dict(shot=shot, file=ref["file"], **meta, prompt=None, provenance=provenance(ref),
                                       source=ref["credit"], inputs={}, note=ref["note"])))
    folder.mkdir(parents=True, exist_ok=False)
    for name in ("images", "records"):
        (folder / name).mkdir()
    for original, rec in imports:
        save_record(folder, original, rec)
    write(folder / "brief.json", dump(brief))
    write(folder / "shots.json", dump(shots))
    print(f"Imported {len(imports)} references. Planned {len(shots) - len(imports)} new views in {folder}")


def plan(folder):
    brief = check_brief(read(folder / "brief.json"))
    shots = check_shots(read(folder / "shots.json"))
    by_id = {s["id"]: s for s in shots}
    for ref in brief["references"]:
        shot = by_id.get(source_id(ref))
        require(shot and not shot["references"] and (shot["group"] == "Source") == ("id" in ref),
                f"Missing or reclassified original: {source_id(ref)}")
    return brief, shots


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
        if data.startswith(b"\x89PNG"):
            kind, size = "png", png_dimensions(data)
        else:
            # Blender ships a native image decoder even when its Python lacks Pillow.
            import_bpy = sys.modules.get("bpy")
            require(import_bpy is not None, "Use PNG or install Pillow for JPEG and WebP")
            images = import_bpy.data.images
            image = images.load(str(path), check_existing=False)
            try:
                kind = {"JPEG": "jpg", "WEBP": "webp"}[image.file_format]
                size = tuple(image.size)
            finally:
                images.remove(image)
    else:
        with Image.open(path, formats=["PNG", "JPEG", "WEBP"]) as im:
            kind, size = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}[im.format], im.size
            require(getattr(im, "n_frames", 1) == 1, "Use a single still")
            require(im.getexif().get(274, 1) == 1, "Bake EXIF orientation before recording this image")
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


def checked(folder, brief, shots):
    """Reconstruct the reviewed subset, checking the entire chain back to the source."""
    originals = {source_id(ref): ref for ref in brief["references"]}
    records, hashes = {}, set()
    for s in shots:
        key = s["id"]
        path = child(folder, f"records/{key}.json")
        if not path.exists():
            require(key not in originals, f"Missing imported reference: {key}")
            continue
        rec = read(path)
        require(isinstance(rec, dict) and rec.get("shot") == s, f"Shot changed since review: {key}")
        require(nonempty(rec.get("note")), f"Missing review for {key}")
        require((nonempty(rec.get("prompt")) and rec.get("source") is None)
                or (nonempty(rec.get("source")) and rec.get("prompt") is None),
                f"Specify the actual prompt or supplied source for {key}")
        require(("provenance" in rec) == (key in originals), f"Changed reference list for {key}")
        if key in originals:
            ref = originals[key]
            require(rec["provenance"] == provenance(ref)
                    and (rec.get("source"), rec.get("file"), rec["note"]) == (ref["credit"], ref["file"], ref["note"]),
                    f"Reference disagrees with review: {key}")
        require(not rec.get("source") or not s["references"], f"An original cannot have generated inputs: {key}")
        require(s["group"] != "Source" or rec.get("source"), f"Use an existing image for {key}")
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
    records = checked(folder, brief, shots)
    require(key not in records, f"{key} already reviewed. Start a revision in a fresh folder")
    missing = [r for r in shot["references"] if r not in records]
    require(not missing, f"Review these inputs first: {missing}")
    require(nonempty(args.note), "Add a specific review note")
    require(not args.provided or not shot["references"], "A provided original needs an empty references list")
    require(shot["group"] != "Source" or args.provided, "Use --provided for an extra source")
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
    save_record(folder, args.image, rec)
    print(f"Recorded {key} at {meta['width']} x {meta['height']}")


def save_record(folder, original, rec):
    key = rec["shot"]["id"]
    with original.open("rb") as src, child(folder, rec["file"]).open("xb") as dst:
        shutil.copyfileobj(src, dst)
    with child(folder, f"records/{key}.json").open("x", encoding="utf-8", newline="\n") as out:
        out.write(dump(rec))


def scale_note(brief):
    size = brief.get("dimensions_cm")
    if not size:
        return "Scale unknown. Work in relative proportions until a dimension is established."
    labels = [f"{k} {size[k]:g} cm" for k in ("width", "depth", "height") if k in size]
    return "At rest — " + " · ".join(labels) + " — " + brief["dimension_basis"]


def target_label(shot):
    target = shot.get("target")
    if not target:
        return ""
    return f"Az {target['azimuth_deg']:+g}° · El {target['elevation_deg']:+g}°"


def review_order(record):
    shot = record["shot"]
    t = shot.get("target")
    if not t:
        return (GROUPS.index(shot["group"]), 2, 0)
    az, el = t["azimuth_deg"] % 360, t["elevation_deg"]
    if el == 0:
        return (0, 0, az)
    return (0, 1, -el, az)


def angle(shot):
    t = shot["target"]
    return (t["azimuth_deg"] % 360, t["elevation_deg"])


def coverage(shots):
    aimed = sorted((s for s in shots if "target" in s), key=lambda s: review_order({"shot": s}))
    present = {angle(s) for s in aimed}
    return {"Form": dict(
        camera_frames=[s["id"] for s in aimed],
        level_ids=[s["id"] for s in aimed if not angle(s)[1]],
        missing_45deg=[az for az in RING if (az % 360, 0) not in present],
        missing_modeling=[s["id"] for s in shot_list("modeling") if angle(s) not in present],
    )}


def origin(rec, originals):
    ref = originals.get(rec["shot"]["id"])
    if ref:
        return {"photo": "Photo", "drawing": "Drawing", "other": "Source"}[ref["kind"]]
    return "Provided" if rec.get("source") else "Generated"


def gallery(brief, records, state, drawing):
    esc = html.escape
    originals = {source_id(ref): ref for ref in brief["references"]}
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
        label = origin(rec, originals)
        credit = ""
        if rec["source"]:
            info = originals.get(key, {})
            author = esc(rec["source"])
            if "url" in info:
                author = f'<a href="{esc(info["url"])}" rel="noreferrer">{author}</a>'
            rights = " · " + esc(info["rights"]) if info.get("rights") else ""
            credit = f'<div class="credit">{author}{rights}</div>'
        inputs = " ".join("view-" + ref for ref in rec["shot"]["references"])
        compare = f'<button class="inputs" hidden>Compare inputs ({len(rec["inputs"])})</button>' if inputs else ""
        tiles.append(f'''<article data-group="{group}" data-origin="{label}" data-inputs="{inputs}" id="view-{key}"{orbit}>
<a class="photo" href="{rec['file']}" aria-label="Inspect {title}">
<img src="{rec['file']}" alt="{title}" loading="lazy" width="{rec['width']}" height="{rec['height']}"><span>{label}</span></a>
<div class="caption"><span>{group} &nbsp; / &nbsp; {size}</span>
<h2>{title}</h2>{angle}<p>{esc(rec['note'])}</p>{credit}
<div class="actions"><button class="pin" hidden aria-pressed="false">Pin for comparison</button>{compare}</div></div></article>''')
    supplied = sum(bool(r["source"]) for r in records.values())
    values = dict(name=esc(brief["name"]), style=esc(brief["style"]["direction"]),
                  drawing='<a href="blueprint.svg">Blueprint</a>' if drawing else "",
                  front=esc(brief["front"]), contact=esc(brief["contact"]), rest=esc(brief["rest_state"]),
                  supplied=str(supplied), generated=str(len(records) - supplied),
                  description=esc(brief["description"]), count=str(len(records)),
                  scale=esc(scale_note(brief)), state=esc(state), tiles="\n".join(tiles),
                  issues="".join(f"<li>{esc(item)}</li>" for item in brief["limitations"]))
    template = (ASSETS / "gallery.html").read_text(encoding="utf-8")
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values[m[1]], template)


def handoff(brief, records, missing, drawing):
    # Keep user text literal in Markdown. Paths are built only from validated IDs.
    def literal(text):
        return re.sub(r"([\\*_#\[\]()~|!>+\x60])", r"\\\1", html.escape(text.replace("\n", " "), quote=False))

    originals = {source_id(ref): ref for ref in brief["references"]}
    lines = [f"# {literal(brief['name'])}", "", literal(brief["description"]), "",
             literal(brief["style"]["direction"]), "", literal(scale_note(brief)), ""]
    if missing:
        lines += ["**Partial study.** Still missing " + ", ".join(missing) + ".", ""]
    if drawing:
        lines += ["## Blueprint", "", "[Open the drawing](blueprint.svg) · [Dimensions and landmarks](blueprint.json)",
                  "", f"Drawing status — {drawing['status']}. Values use millimeters. The brief uses centimeters.",
                  "Use only documented or specified sizes as firm constraints. Check estimated features separately.",
                  "", "For Claude Code run `/create-3d-prop` with the path to this pack. Keep the original photos, "
                  "art direction and resting dimensions together through the Blender CLI build.", ""]
    lines += ["## Sources", ""]
    for key, rec in records.items():
        if not rec["source"]:
            continue
        ref = originals.get(key, {})
        credit = literal(rec["source"])
        if ref.get("url"):
            credit = f'[{credit}](<{ref["url"]}>)'
        role = f' · {ref["role"]} · {literal(ref["rights"])}' if ref else ""
        lines.append(f'- [{key}]({rec["file"]}) · {origin(rec, originals)}{role} · {credit}')
    if not any(r["source"] for r in records.values()):
        lines.append("This study began from the written design without source images.")
    lines += ["", f"Generator — {literal(brief['generator'])}", "", "## Orientation and function", ""]
    for key, title in (("front", "Front"), ("rest_state", "Rest"), ("contact", "Contact"),
                       ("alternate_state", "Alternate state")):
        if brief.get(key):
            lines.append(f"- {title} — {literal(brief[key])}")
    lines.append("")
    for key, title in (("identity", "Keep fixed"), ("assumptions", "Design choices"),
                       ("limitations", "Review before modeling")):
        if brief[key]:
            lines += ["## " + title, ""] + ["- " + literal(x) for x in brief[key]] + [""]
    lines += ["Use original evidence for observed features. Generated views offer interpretations of hidden "
              "geometry. Check fit, travel and clearances on the model.", "",
              "Open [the gallery](index.html) to compare views. The [manifest](manifest.json) records "
              "the prompts, ordered references and original file hashes.", ""]
    form = coverage([r["shot"] for r in records.values()])["Form"]
    if form["camera_frames"]:
        gaps = ", ".join(form["missing_modeling"])
        lines += ["## Camera targets", "", *CONVENTION.values(), "",
                  "Blender frame order — " + ", ".join(form["camera_frames"]) + ".", "",
                  f"Outside this set — {gaps}." if gaps else "All twelve modeling targets represented.", ""]
    ordered = sorted(records.values(), key=review_order)
    for group in GROUPS:
        items = [r for r in ordered if r["shot"]["group"] == group]
        if items:
            lines += [f"## {group}", ""]
            for r in items:
                target = target_label(r["shot"])
                label = " · " + target if target else ""
                lines.append(f'- [{r["shot"]["id"]}]({r["file"]}) · {origin(r, originals)}{label}'
                             f' · {r["width"]} × {r["height"]} · {literal(r["note"])}')
            lines.append("")
    return "\n".join(lines)


def outputs(folder, partial):
    brief, shots = plan(folder)
    records = checked(folder, brief, shots)
    missing = [s["id"] for s in shots if s["id"] not in records]
    require(records, "No reviewed images yet. Use plan for a text-only handoff")
    require(not missing or partial, f"Missing {missing}. Use --partial to label an unfinished pack")
    status = "partial" if missing else "complete"
    path = child(folder, "drawing.json")
    files, drawing = blueprint.generate(brief, records, read(path) if path.exists() else None)
    manifest = dict(schema=1, subject="prop", status=status, brief=brief, views=list(records.values()), missing=missing,
                    camera_convention=CONVENTION, coverage=coverage([r["shot"] for r in records.values()]))
    if drawing:
        manifest["blueprint"] = drawing
    state = f"Partial · {len(missing)} missing" if missing else "Complete"
    return {**files, "manifest.json": dump(manifest), "index.html": gallery(brief, records, state, drawing),
            "HANDOFF.md": handoff(brief, records, missing, drawing)}


def verify(folder, partial=False):
    files = outputs(folder, partial)
    for name, text in files.items():
        actual = child(folder, name).read_text(encoding="utf-8")
        require(actual == text, f"Stale or modified {name}. Review the inputs, then run build")
    return json.loads(files["manifest.json"])


def require_modeling(manifest):
    missing = manifest["coverage"]["Form"]["missing_modeling"]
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
            command.add_argument("--require-blueprint", action="store_true",
                                 help="Require dimensioned front, right and top drawings")
            command.add_argument("--require-modeling", action="store_true",
                                 help="Require all 12 neutral prop camera targets")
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
        if args.require_blueprint:
            blueprint.require_drawing(result)
            print("Verified dimensioned front, right and top drawings")
        if args.require_modeling:
            require_modeling(result)
            print('All 12 neutral prop modeling directions represented')
        print(f"Verified {len(result['views'])} views ({result['status']})")
    else:
        brief, shots = plan(folder)
        if args.cmd == "plan":
            records = checked(folder, brief, shots)
            items = []
            for s in shots:
                rec = records.get(s["id"])
                if rec:
                    items.append(dict(s, file=rec["file"], source=rec["source"], prompt=rec["prompt"]))
                else:
                    items.append(dict(s, prompt=make_prompt(brief, s) if s["group"] != "Source" else None))
            print(dump(dict(status="plan only", brief=brief, camera_convention=CONVENTION,
                            coverage=coverage(shots), shots=items)), end="")
            return
        shot = next((s for s in shots if s["id"] == args.id), None)
        require(shot, f"Unknown view: {args.id}")
        if args.cmd == "prompt":
            records = checked(folder, brief, shots)
            if args.id in records:
                require(records[args.id]["prompt"], f"{args.id} is an original. No prompt is needed")
                print(records[args.id]["prompt"])
            else:
                print(make_prompt(brief, shot))
        else:
            record(args, brief, shots, shot)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, OverflowError, SyntaxError) as exc:
        sys.exit(f"Reference pack: {exc}")
