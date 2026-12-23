"""Build one phase of a street staging file as an editable Blender scene.

blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P blender_street.py -- \
    staging.json NEW.blend [--phase market] [--render NEW.png] [--view angled|player]
                            [--samples 48] [--size 1280x720]

Outputs must not exist yet. The scene is saved under a temporary name, reopened, checked
and (if asked) rendered; only then do the requested files appear.
"""
import argparse
import hashlib
import json
import math
import os
import random
import re
import sys
import uuid
from pathlib import Path

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import street_mesh as sm  # noqa: E402

EPS = 1e-3
WALK = 1.3     # pavement between the curb face and the scenic backs
LEAD = 14.0    # setting continued past each end so views never show an edge
MAX_ITEMS = 1500


class StageError(Exception):
    pass


# ---------------------------------------------------------------- input


def arguments():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(prog="blender_street.py", description="Build a street staging scene.")
    parser.add_argument("staging", type=Path)
    parser.add_argument("blend", type=Path)
    parser.add_argument("--phase", default="market")
    parser.add_argument("--render", type=Path)
    parser.add_argument("--view", choices=("angled", "player"), default="angled")
    parser.add_argument("--samples", type=int, default=48)
    parser.add_argument("--size", default="1280x720")
    args = parser.parse_args(argv)
    match = re.fullmatch(r"(\d{2,4})x(\d{2,4})", args.size)
    if not match:
        raise StageError("--size must look like 1280x720")
    args.size = tuple(map(int, match.groups()))
    if not 1 <= args.samples <= 4096:
        raise StageError("--samples must be 1 to 4096")
    args.staging, args.blend = args.staging.resolve(), args.blend.resolve()
    fresh(args.blend, ".blend")
    if args.render:
        args.render = args.render.resolve()
        fresh(args.render, ".png")
    return args


def fresh(path, suffix):
    if path.suffix.lower() != suffix:
        raise StageError(f"output must end in {suffix}: {path}")
    if os.path.lexists(path):
        raise StageError(f"refusing to overwrite: {path}")
    if not path.parent.is_dir():
        raise StageError(f"output folder does not exist: {path.parent}")


def number(source, key, where, low, high, default=None):
    value = source.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise StageError(f"{where}: {key} must be a number from {low:g} to {high:g}, got {value!r}")
    return float(value)


def load(path, phase):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError) as error:
        raise StageError(f"cannot read staging file: {error}") from None
    if not isinstance(data, dict) or isinstance(data.get("version"), bool) or data.get("version") != 1:
        raise StageError("staging must be a JSON object with version 1")
    if not isinstance(data.get("name"), str) or not data["name"].strip():
        raise StageError("name must be a non-empty string")
    length = number(data, "length_m", "street", 3, 2000, 70)
    width = number(data, "width_m", "street", 2, 100, 10)
    clear = number(data, "clear_m", "street", 0, 100, 4)
    if clear >= width:
        raise StageError("clear_m must be smaller than width_m")
    phases = data.get("phases")
    if not isinstance(phases, dict) or phase not in phases:
        known = ", ".join(phases) if isinstance(phases, dict) else "none"
        raise StageError(f"phase {phase!r} not found; available: {known}")
    raw = phases[phase]
    if not isinstance(raw, list) or len(raw) > MAX_ITEMS:
        raise StageError(f"phase {phase!r} must be a list of at most {MAX_ITEMS} items")
    items, seen = [], set()
    for index, entry in enumerate(raw):
        if not isinstance(entry, dict):
            raise StageError(f"{phase}[{index}] must be an object")
        ident = entry.get("id")
        if not isinstance(ident, str) or not ident.strip() or not ident.isprintable() or len(ident.encode("utf-8")) > 200:
            raise StageError(f"{phase}[{index}]: id must be printable text of 1 to 200 bytes")
        if ident in seen:
            raise StageError(f"duplicate id in {phase}: {ident}")
        seen.add(ident)
        where = f"{phase}/{ident}"
        item = {"id": ident, "kind": entry.get("kind"), "side": entry.get("side"), "color": entry.get("color")}
        if item["kind"] not in sm.KINDS:
            raise StageError(f"{where}: kind must be one of {', '.join(sm.KINDS)}")
        if item["side"] not in ("left", "right"):
            raise StageError(f"{where}: side must be left or right")
        if not isinstance(item["color"], str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", item["color"]):
            raise StageError(f"{where}: color must be #RRGGBB")
        for key in ("role", "trade"):
            item[key] = entry.get(key) or ""
            if not isinstance(item[key], str):
                raise StageError(f"{where}: {key} must be text")
        item["x"] = number(entry, "x", where, 0, length)
        item["y"] = number(entry, "y", where, -width / 2, width / 2)
        for key, high in (("width_m", length), ("depth_m", width), ("height_m", 12)):
            item[key] = number(entry, key, where, .05, high)
        x, y, w, d = (item[k] for k in ("x", "y", "width_m", "depth_m"))
        if x - w / 2 < -EPS or x + w / 2 > length + EPS or abs(y) + d / 2 > width / 2 + EPS:
            raise StageError(f"{where}: footprint leaves the street")
        if abs(y) - d / 2 < clear / 2 - EPS:
            raise StageError(f"{where}: footprint enters the {clear:g} m clear route")
        if (y > 0) != (item["side"] == "left"):
            raise StageError(f"{where}: side {item['side']} does not match y={y:g} (left is positive)")
        items.append(item)
    passages = [interval(p, f"crossings[{n}]", length) for n, p in enumerate(listed(data, "crossings"))]
    merged = []
    for a, z in sorted(passages):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(z, merged[-1][1]))
        else:
            merged.append((a, z))
    return {"name": data["name"], "length": length, "width": width, "clear": clear, "phase": phase, "items": items,
            "passages": merged, "shops": load_shops(data, length, merged)}


def listed(data, key):
    value = data.get(key)
    if value is None:
        return []
    if not isinstance(value, list) or len(value) > 500:
        raise StageError(f"{key} must be a list of at most 500 entries")
    return value


def interval(value, where, length):
    if not isinstance(value, list) or len(value) != 2:
        raise StageError(f"{where} must be [start, end]")
    pair = {"start": value[0], "end": value[1]}
    a, z = number(pair, "start", where, 0, length), number(pair, "end", where, 0, length)
    if a >= z:
        raise StageError(f"{where}: start must be before end")
    return a, z


def load_shops(data, length, passages):
    """Optional shop frontages. Missing details fall back; contradictory ones are errors."""
    raw, shops, seen = listed(data, "frontages"), [], set()
    if not raw:
        return shops
    door_w = number(data, "door_width_m", "street", .6, 12, 1.8)
    for n, entry in enumerate(raw):
        where = f"frontages[{n}]"
        if not isinstance(entry, dict) or entry.get("side") not in ("left", "right"):
            raise StageError(f"{where} must be an object with side left or right")
        ident = entry.get("id") or f"shop-{n + 1:02d}"
        if not isinstance(ident, str) or not ident.isprintable() or len(ident.encode("utf-8")) > 200 or ident in seen:
            raise StageError(f"{where}: id must be unique printable text")
        seen.add(ident)
        where = f"frontage {ident}"
        a, z = interval(entry.get("span"), where + " span", length)
        door = number(entry, "door", where, a, z, (a + z) / 2)
        color, night, trade = entry.get("color") or "#7B6A55", entry.get("night") or "lamp", entry.get("trade") or ""
        if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            raise StageError(f"{where}: color must be #RRGGBB")
        if night not in ("shut", "lamp", "open") or not isinstance(trade, str):
            raise StageError(f"{where}: night must be shut, lamp or open and trade must be text")
        if door - door_w / 2 < a - EPS or door + door_w / 2 > z + EPS:
            raise StageError(f"{where}: the {door_w:g} m door does not fit its span")
        if any(s["side"] == entry["side"] and a < s["span"][1] - EPS and z > s["span"][0] + EPS for s in shops):
            raise StageError(f"{where}: span overlaps another frontage")
        # A passage always stays open; the shop keeps the part of its span that holds the door.
        part = next((p for p in sm.open_spans(a, z, passages)
                     if p[0] - EPS <= door - door_w / 2 and door + door_w / 2 <= p[1] + EPS), None)
        if part is None:
            raise StageError(f"{where}: door stands in a crossing")
        shops.append({"id": ident, "side": entry["side"], "span": part, "door": door, "door_w": door_w,
                      "color": color, "night": night, "trade": trade})
    return shops


def overlaps(items):
    found, order = [], sorted(items, key=lambda i: i["x"] - i["width_m"] / 2)
    for n, a in enumerate(order):
        for b in order[n + 1:]:
            if b["x"] - b["width_m"] / 2 >= a["x"] + a["width_m"] / 2 - EPS:
                break
            if abs(a["y"] - b["y"]) < (a["depth_m"] + b["depth_m"]) / 2 - EPS:
                found.append((a["id"], b["id"]))
    return found


def seeded(*parts):
    return random.Random(int.from_bytes(hashlib.sha256("\0".join(parts).encode()).digest()[:8], "big"))


def mood_of(phase):
    words = phase.lower()
    if any(k in words for k in ("night", "midnight", "late")):
        return "night"
    if any(k in words for k in ("evening", "dusk", "sunset", "supper")):
        return "dusk"
    if any(k in words for k in ("delivery", "dawn", "morning", "early", "sunrise", "opening")):
        return "morning"
    return "day"


# ---------------------------------------------------------------- scene

MOODS = {  # sun colour, strength, elevation, azimuth, softness, sky low, sky high, sky strength, exposure
    "morning": ("#FFD9AE", 3.6, 33, 214, 2.5, "#F2DCC0", "#93B4D0", .8, .25),
    "day": ("#FFF0D8", 4.2, 54, 222, 1.5, "#E3E6E2", "#7FA8D2", .85, .15),
    "dusk": ("#FF9A62", 1.3, 13, 205, 5, "#D98E6C", "#3D4A78", .34, .45),
    "night": ("#9DB4E8", .22, 48, 222, 4, "#2B3554", "#0E1430", .5, .9),
}


def collection(name, parent=None):
    found = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(found)
    return found


def build(stage):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Street stage"
    scene.unit_settings.system = "METRIC"
    scene["street_name"], scene["street_phase"] = stage["name"], stage["phase"]
    scene["street_clear_m"] = stage["clear"]
    mood = mood_of(stage["phase"])
    lit = mood in ("dusk", "night")
    length, width, clear = stage["length"], stage["width"], stage["clear"]

    # Items first, so their datablock names are exactly their IDs.
    life = collection("LIFE")
    sides = {s: collection(f"LIFE_{s}", life) for s in ("left", "right")}
    lamps = []
    for item in stage["items"]:
        item["_glow"] = 9.0 if lit else .25
        obj = sm.build_item(item, seeded(stage["name"], item["id"], item["kind"])).object(item["id"], sides[item["side"]])
        if obj.name != item["id"]:
            raise StageError(f"Blender cannot use this id as a name: {item['id']}")
        obj.location = item["x"], item["y"], 0
        obj.rotation_euler.z = 0 if item["side"] == "left" else math.pi
        obj["street_id"] = item["id"]
        for key in ("kind", "role", "trade", "side", "color"):
            obj[key] = item[key]
        if "_pose" in item:
            obj["pose"] = item["_pose"]
        if item["kind"] == "lamp":
            lamps.append((obj, item))

    lights = collection("LIGHTS")
    for obj, item in lamps:
        data = bpy.data.lights.new(f"{item['id']}.light", "POINT")
        data.color = sm.linear("#FFC47D")
        data.energy = (80 + 60 * min(item["height_m"], 4)) if lit else 0
        data.shadow_soft_size = .05
        light = bpy.data.objects.new(data.name, data)
        lights.objects.link(light)
        light.parent = obj
        light.location.z = item["_light_z"]

    # Setting
    setting = collection("SETTING")
    backs = collection("BACKS", setting)
    sm.paving(length, width, clear, LEAD, stage["passages"], seeded(stage["name"], "paving")).object("SET_paving", setting)
    sm.curbs(length, width, WALK, LEAD, stage["passages"], seeded(stage["name"], "curbs")).object("SET_curbs", setting)
    for side, sign in (("left", 1), ("right", -1)):
        rng, n = seeded(stage["name"], "backs", side), 0
        front, turn = sign * (width / 2 + WALK), 0 if sign > 0 else math.pi
        shops = [s for s in stage["shops"] if s["side"] == side]
        for shop in shops:
            a, z = shop["span"]
            style = seeded(stage["name"], "shop", shop["id"])
            local = dict(shop, door=(shop["door"] - (a + z) / 2) * sign)
            back = sm.facade(z - a, style.uniform(6.4, 7.8), style, lit, local).object(f"SHOP_{shop['id']}", backs)
            back.location, back.rotation_euler.z = ((a + z) / 2, front, 0), turn
            door = sm.entrance(shop["door_w"], shop["color"].upper(), shop["night"], lit).object(f"DOOR_{shop['id']}", backs)
            door.location, door.rotation_euler.z = (shop["door"], front, 0), turn
            for obj in (back, door):
                obj["frontage_id"], obj["trade"], obj["night"] = shop["id"], shop["trade"], shop["night"]
            back["part"], door["part"] = "building", "door"
        for x, end in sm.open_spans(-LEAD, length + LEAD, stage["passages"] + [s["span"] for s in shops]):
            while x < end - .01:
                w = rng.uniform(5.2, 8.6)
                if end - x - w < 4:
                    w = end - x
                back = sm.facade(w, rng.uniform(5.6, 8.4), rng, lit).object(f"BACK_{side}_{n:02d}", backs)
                back.location, back.rotation_euler.z = (x + w / 2, front, 0), turn
                x, n = x + w, n + 1
        for k, (a, z) in enumerate(stage["passages"]):
            style, spread = seeded(stage["name"], "passage", side, str(k)), (z - a) * 1.8 + 3
            floor = sm.passage_floor(z - a, WALK + 9, style).object(f"SET_passage_{side}_{k:02d}", setting)
            floor.location, floor.rotation_euler.z = ((a + z) / 2, sign * width / 2, 0), turn
            close = sm.facade((z - a) + spread, 6.8, style, lit).object(f"END_passage_{side}_{k:02d}", backs)
            close.location, close.rotation_euler.z = ((a + z) / 2, front + sign * 9, 0), turn
    for name, x, turn in (("BACK_end", length + LEAD, -math.pi / 2), ("BACK_start", -LEAD, math.pi / 2)):
        end = sm.facade(width + 2 * WALK, 6.6, seeded(stage["name"], name), lit).object(name, backs)
        end.location, end.rotation_euler.z = (x, 0, 0), turn
    guide = sm.Builder()
    guide.verts = [Vector((x, y, .01)) for x, y in ((0, -clear / 2), (length, -clear / 2), (length, clear / 2), (0, clear / 2))]
    guide.faces, guide.mats = [(0, 1, 2, 3)], [sm.Mat("#4FA3D1")]
    route = guide.object("GUIDE_clear_route", setting)
    route.display_type, route.hide_render = "WIRE", True

    # Light and sky
    color, power, elevation, azimuth, soft, low, high, sky, exposure = MOODS[mood]
    sun = bpy.data.lights.new("SUN" if mood != "night" else "MOON", "SUN")
    sun.color, sun.energy, sun.angle = sm.linear(color), power, math.radians(soft)
    sun_obj = bpy.data.objects.new(sun.name, sun)
    lights.objects.link(sun_obj)
    e, a = math.radians(elevation), math.radians(azimuth)
    toward = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))
    sun_obj.rotation_euler = toward.to_track_quat("Z", "Y").to_euler()
    sun_obj.location = Vector((length / 2, 0, 0)) + toward * 30
    world = bpy.data.worlds.new("SKY")
    scene.world = world
    if world.node_tree is None:  # always present from Blender 5 on
        world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    nodes.clear()
    coords, split = nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeSeparateXYZ")
    ramp, back = nodes.new("ShaderNodeValToRGB"), nodes.new("ShaderNodeBackground")
    out = nodes.new("ShaderNodeOutputWorld")
    ramp.color_ramp.elements[0].color = (*sm.linear(low), 1)
    ramp.color_ramp.elements[1].color = (*sm.linear(high), 1)
    ramp.color_ramp.elements[1].position = .55
    back.inputs["Strength"].default_value = sky
    links.new(coords.outputs["Generated"], split.inputs[0])
    links.new(split.outputs["Z"], ramp.inputs[0])
    links.new(ramp.outputs[0], back.inputs["Color"])
    links.new(back.outputs[0], out.inputs["Surface"])

    # Cameras frame the busiest stretch
    cams = collection("CAMERAS")
    span = min(14, length)
    starts = [min(max(i["x"] - i["width_m"] / 2, 0), length - span) for i in stage["items"]] or [0]
    start = max(sorted(set(starts)), key=lambda s: sum(
        1 - (i["x"] - s) / span / 2 for i in stage["items"] if s <= i["x"] <= s + span))
    reach = width / 10
    views = {
        "player": ((start - 4.5, -clear * .16, 1.65), (start + 9, clear * .06, 1.2), 26),
        "angled": ((max(start - 8, -LEAD + 1.5), -width * .24, 3.4 + reach), (start + 6, width * .02, .5), 29),
    }
    for name, (spot, target, lens) in views.items():
        data = bpy.data.cameras.new(f"CAM_{name}")
        data.lens, data.clip_end = lens, 1000
        cam = bpy.data.objects.new(data.name, data)
        cams.objects.link(cam)
        cam.location = spot
        cam.rotation_euler = (Vector(target) - Vector(spot)).to_track_quat("-Z", "Y").to_euler()
    scene.view_settings.exposure = exposure
    return mood


def configure_render(args):
    scene = bpy.context.scene
    scene.camera = bpy.data.objects[f"CAM_{args.view}"]
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 5
    scene.render.resolution_x, scene.render.resolution_y = args.size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"


# ---------------------------------------------------------------- checks and output


def verify(stage, view):
    """Check the reopened file against the staging data; raise on any mismatch."""
    bpy.context.view_layer.update()
    faults = []
    for item in stage["items"]:
        obj = bpy.data.objects.get(item["id"])
        if obj is None or obj.type != "MESH" or obj.get("street_id") != item["id"]:
            faults.append(f"{item['id']}: missing")
            continue
        points = [obj.matrix_world @ v.co for v in obj.data.vertices]
        lo = [min(p[k] for p in points) for k in range(3)]
        hi = [max(p[k] for p in points) for k in range(3)]
        want = [(item["x"] - item["width_m"] / 2, item["x"] + item["width_m"] / 2),
                (item["y"] - item["depth_m"] / 2, item["y"] + item["depth_m"] / 2), (0, item["height_m"])]
        if any(lo[k] < want[k][0] - EPS or hi[k] > want[k][1] + EPS for k in range(3)):
            faults.append(f"{item['id']}: geometry leaves its footprint")
        exact = (2,) if item["kind"] == "person" else (0, 1, 2)
        if any(abs(lo[k] - want[k][0]) > EPS or abs(hi[k] - want[k][1]) > EPS for k in exact):
            faults.append(f"{item['id']}: size differs from the staging data")
        if min(abs(lo[1]), abs(hi[1])) < stage["clear"] / 2 - 2 * EPS:
            faults.append(f"{item['id']}: enters the clear route")
        front = obj.matrix_world.to_3x3() @ Vector((0, -1, 0))
        if front.y * item["y"] >= 0:
            faults.append(f"{item['id']}: does not face the street centre")
        if item["kind"] == "lamp" and not any(c.type == "LIGHT" for c in obj.children):
            faults.append(f"{item['id']}: lamp has no light")
    half = stage["width"] / 2
    for obj in bpy.data.collections["BACKS"].objects:
        if obj.name in ("BACK_end", "BACK_start"):
            continue
        if min(abs((obj.matrix_world @ v.co).y) for v in obj.data.vertices) < half:
            faults.append(f"{obj.name}: scenic back stands in the street")
        if not obj.name.startswith("END_passage"):
            xs = [(obj.matrix_world @ v.co).x for v in obj.data.vertices]
            if any(min(xs) < z - EPS and max(xs) > a + EPS for a, z in stage["passages"]):
                faults.append(f"{obj.name}: blocks a crossing")
    doors = {o["frontage_id"]: o for o in bpy.data.collections["BACKS"].objects if o.get("part") == "door"}
    for shop in stage["shops"]:
        door = doors.get(shop["id"])
        xs = [(door.matrix_world @ v.co).x for v in door.data.vertices] if door else [math.inf]
        if abs((min(xs) + max(xs)) / 2 - shop["door"]) > EPS or max(xs) - min(xs) > shop["door_w"] + .05:
            faults.append(f"{shop['id']}: door is not where the brief puts it")
    count = sum(len(bpy.data.collections[f"LIFE_{s}"].objects) for s in ("left", "right"))
    if count != len(stage["items"]):
        faults.append(f"expected {len(stage['items'])} items, found {count}")
    if bpy.context.scene.camera is None or bpy.context.scene.camera.name != f"CAM_{view}":
        faults.append("camera missing")
    if faults:
        raise StageError("saved scene failed checks:\n  " + "\n  ".join(faults[:20]))


def publish(temporary, final):
    """Move into place without ever replacing an existing file."""
    if os.name == "nt":
        os.rename(temporary, final)  # fails if final exists
    else:
        os.link(temporary, final)
        os.unlink(temporary)


def main():
    args = arguments()
    stage = load(args.staging, args.phase)
    clashes = overlaps(stage["items"])
    for a, b in clashes[:20]:
        print(f"WARNING: footprints overlap: {a} / {b}")
    token = uuid.uuid4().hex[:10]
    draft = args.blend.with_name(f".street-{token}.blend")
    image = args.render.with_name(f".street-{token}.png") if args.render else None
    try:
        mood = build(stage)
        configure_render(args)
        bpy.ops.wm.save_as_mainfile(filepath=str(draft), compress=True, check_existing=False)
        bpy.ops.wm.open_mainfile(filepath=str(draft), load_ui=False, use_scripts=False)
        verify(stage, args.view)
        faces = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
        if image:
            bpy.context.scene.render.filepath = str(image)
            bpy.ops.render.render(write_still=True)
            if not image.is_file() or not image.stat().st_size:
                raise StageError("render produced no image")
        publish(draft, args.blend)
        if image:
            publish(image, args.render)
    finally:
        for leftover in (draft, image):
            if leftover and leftover.exists():
                leftover.unlink()
    print("STREET_OK " + json.dumps({
        "blend": str(args.blend), "render": str(args.render) if args.render else None, "phase": stage["phase"],
        "mood": mood, "items": len(stage["items"]), "frontages": len(stage["shops"]),
        "passages": len(stage["passages"]), "faces": faces, "overlaps": len(clashes)}))


if __name__ == "__main__":
    try:
        main()
    except (StageError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
