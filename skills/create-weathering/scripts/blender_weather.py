"""Build an editable local comparison in a clean Blender background session."""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from weather import verify, need
from weather_props import make_detail
from weather_scene import add_context, lighting, replace_paving

VIEWS = ("player", "reverse", "low", "drain", "stable", "plan")


def lookup(field, length, width):
    """Bilinear samples on the package lattice with the positive Y edge first."""
    table = field.tolist()
    ny, nx = (v - 1 for v in field.shape)
    sx, sy = nx/length, ny/width
    half = width/2
    def at(x, y):
        u = min(nx, max(0., x*sx))
        v = min(ny, max(0., (half-y)*sy))
        i, j = min(int(u), nx-1), min(int(v), ny-1)
        a, b = u-i, v-j
        top, bot = table[j], table[j+1]
        return (top[i]*(1-a)+top[i+1]*a)*(1-b) + (bot[i]*(1-a)+bot[i+1]*a)*b
    return at


def road_shader(folder):
    mat = bpy.data.materials.new("SW_Street_" + folder.name)
    if mat.node_tree is None:
        mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.location = (180, 180)
    next(n for n in nodes if n.type == "OUTPUT_MATERIAL").location = (540, 170)
    def texture(name, y):
        tex = nodes.new("ShaderNodeTexImage")
        tex.location = (-610, y)
        tex.label, tex.extension = name, "EXTEND"
        image = bpy.data.images.load(str(folder / (name+".png")), check_existing=False)
        if name != "albedo":
            image.colorspace_settings.name = "Non-Color"
        image.pack()
        image.filepath = "//" + folder.name + "/" + name + ".png"
        tex.image = image
        return tex.outputs["Color"]
    links.new(texture("albedo", 410), bsdf.inputs["Base Color"])
    masks = nodes.new("ShaderNodeSeparateColor")
    masks.label = "R roughness   G damp   B pool"
    masks.location = (-215, 50)
    links.new(texture("physical", 80), masks.inputs[0])
    links.new(masks.outputs[0], bsdf.inputs["Roughness"])
    normal = nodes.new("ShaderNodeNormalMap")
    normal.location = (-210, -250)
    normal.inputs["Strength"].default_value = .95
    links.new(texture("normal", -260), normal.inputs["Color"])
    # Millimetre detail for close views, fading out under standing water.
    coordinates = nodes.new("ShaderNodeTexCoord")
    coordinates.location = (-1110,-630)
    noise = nodes.new("ShaderNodeTexNoise")
    noise.location = (-890,-630)
    noise.inputs["Scale"].default_value = 190.
    noise.inputs["Detail"].default_value = 2.5
    links.new(coordinates.outputs["Object"],noise.inputs[0])
    dry = nodes.new("ShaderNodeMath")
    dry.operation, dry.location = "SUBTRACT",(-450,-589)
    dry.inputs[0].default_value = 1.
    links.new(masks.outputs[2],dry.inputs[1])
    micro = nodes.new("ShaderNodeBump")
    micro.inputs["Distance"].default_value = .00072
    micro.location = (-16,-517)
    links.new(dry.outputs[0],micro.inputs["Strength"])
    links.new(noise.outputs["Fac"],micro.inputs["Height"])
    links.new(normal.outputs[0],micro.inputs["Normal"])
    links.new(micro.outputs[0],bsdf.inputs["Normal"])
    return mat


def road(folder, h, length, width, collection):
    rows, cols = h.shape
    # First corner is the near left. These faces point up. Texture V grows north.
    u, v = np.meshgrid(np.linspace(0, 1, cols), np.linspace(1, 0, rows))
    co = np.stack((u*length, (v-.5)*width, h), axis=-1).reshape(-1, 3).astype("f4")
    i = np.arange(h.size, dtype="i4").reshape(h.shape)[:-1, :-1].ravel()
    loops = np.stack((i, i+cols, i+cols+1, i+1), axis=1).ravel()
    uv = np.stack((u, v), axis=-1).reshape(-1, 2)[loops].astype("f4")
    mesh = bpy.data.meshes.new("SW_Relief")
    mesh.vertices.add(len(co))
    mesh.vertices.foreach_set("co", co.ravel())
    mesh.loops.add(len(loops))
    mesh.loops.foreach_set("vertex_index", loops)
    mesh.polygons.add(len(i))
    mesh.polygons.foreach_set("loop_start", np.arange(len(i), dtype="i4")*4)
    mesh.polygons.foreach_set("use_smooth", np.ones(len(i), dtype=bool))
    mesh.update(calc_edges=True)
    mesh.uv_layers.new(name="Street").data.foreach_set("uv", uv.ravel())
    mesh.materials.append(road_shader(folder))
    obj = bpy.data.objects.new("SW_Ground", mesh)
    collection.objects.link(obj)
    need(mesh.polygons[0].normal.z > 0, "Inverted street")
    return obj


def camera(p, height, name):
    d = p["street"]
    length, width = d["length_m"], d["width_m"]
    lens = 29.
    if name == "plan":
        at = (length/2, 0, max(length, width))
        target = (length/2, 0, 0)
    elif name in ("drain", "stable"):
        kind = "grate" if name == "drain" else "manure"
        prop = next((o for o in p["details"] if o["kind"] == kind), None)
        need(prop, "No "+kind+" on this street, choose another camera.")
        x, y = prop["x"], prop["y"]
        dx = -1 if x > length*.30 else 1
        at = (x+dx*.98, y-math.copysign(.77, y), .64)
        target = (x-dx*.09, y, .042)
        lens = 38.
    elif name == "low":
        at = (.12*length, -.13*width, .43)
        target = (min(.62*length, at[0]+1.94), -.12*width, .016)
        lens = 32.
    else:
        start = name == "player"
        at = (.035*length if start else .965*length, (-.16 if start else .13)*width, 1.62)
        target = (at[0] + (1 if start else -1)*min(5.4, length*.69), 0., .12)
        lens = 27.
    eye = Vector((at[0], at[1], at[2]+height(*at[:2])))
    aim = Vector((target[0], target[1], target[2]+height(*target[:2])))
    cam = bpy.data.cameras.new("SW_"+name)
    cam.lens, cam.sensor_width, cam.clip_end = lens, 36, 600
    if name == "plan":
        cam.type = "ORTHO"
        cam.ortho_scale = max(length*1.035, width*1.85)
    obj = bpy.data.objects.new(cam.name, cam)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = eye
    obj.rotation_euler = (aim-eye).to_track_quat("-Z", "Y").to_euler()
    obj["target_m"] = list(aim)
    return obj


def build(folder, state, backdrop, street, view):
    p = verify(folder, quick=True)
    need(state in p["states"], "The package does not include "+state)
    d = p["street"]
    length, width = d["length_m"], d["width_m"]
    shape = (p["geometry"]["rows"], p["geometry"]["cols"])
    z = np.fromfile(folder/"elevation.f32", "<f4").reshape(shape)
    pool = np.fromfile(folder/state/"depth.f32", "<f4").reshape(shape)
    wet = np.fromfile(folder/state/"wetness.u8", "u1").reshape(shape).astype("f4")/255
    need(np.isfinite(z).all() and np.isfinite(pool).all() and (pool >= 0).all(), "Invalid ground samples")
    height_at = lookup(z, length, width)
    wet_at = lookup(wet, length, width)
    if street:
        need(street.is_file() and street.suffix.lower() == ".blend", "Expected a street .blend")
        bpy.ops.wm.open_mainfile(filepath=str(street), load_ui=False, use_scripts=False)
        replace_paving(d)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Street weather study"
    scene.unit_settings.system = "METRIC"
    scene["weather_state"], scene["weather_name"] = state, d["name"]
    scene["weather_seed"] = str(d["seed"])
    scene["weather_origin_m"], scene["weather_heading_deg"] = d["origin_m"], d["heading_deg"]
    scene["weather_length_m"], scene["weather_width_m"] = length, width
    for name in ("weather.json", "manifest.json", "HANDOFF.md"):
        bpy.data.texts.new("SW_"+name).write((folder/name).read_text(encoding="utf8"))
    def group(name):
        col = bpy.data.collections.new(name)
        scene.collection.children.link(col)
        return col
    ground = road(folder/state, z+pool, length, width, group("SW_Surface"))
    ground["solid_samples"] = "elevation.f32"
    ground["visual_relief"] = "elevation.f32 plus "+state+"/depth.f32"
    props = group("SW_Details")
    counts = {}
    for item in p["details"]:
        obj = make_detail(item, props, height_at, wet_at)
        obj["weather_kind"], obj["source_id"] = item["kind"], item["source"]
        obj["radius_m"] = item["radius_m"]
        obj["placement_seed"] = str(item["seed"])
        counts[item["kind"]] = counts.get(item["kind"], 0) + 1
    if not street:
        if backdrop:
            add_context(d, height_at, group("SW_Study_set"))
        lighting(scene, group("SW_Light"))
    views = ["player","reverse","low","plan"]
    for cam,kind in (("drain","grate"), ("stable","manure")):
        if any(o["kind"]==kind for o in p["details"]):
            views.append(cam)
    eyes = {name:camera(p, height_at, name) for name in dict.fromkeys(views+[view])}
    scene.camera = eyes[view]
    bpy.context.view_layer.update()
    print("WEATHER_BUILT", state, ground.name, len(ground.data.vertices), counts, flush=True)
    return scene


def render(scene, file, width, samples):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.resolution_percentage = 100
    scene.render.resolution_x, scene.render.resolution_y = width, round(width*9/16)
    scene.render.filepath = str(file)
    scene.render.use_file_extension = True
    scene.render.use_overwrite = False
    scene.render.film_transparent = False


def main(args):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("package", type=Path)
    ap.add_argument("output", type=Path, help="New .blend")
    ap.add_argument("--state", choices=("dry","rain","drying"), default="rain")
    ap.add_argument("--view", choices=VIEWS, default="player")
    ap.add_argument("--render", type=Path, help="New .png")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--samples", type=int, default=16)
    bg = ap.add_mutually_exclusive_group()
    bg.add_argument("--bare", action="store_true", help="No mock buildings")
    bg.add_argument("--street", type=Path, help="Combine with matching create-street-life stage in a fresh file")
    a = ap.parse_args(args)
    need(bpy.app.background, "Use a fresh Blender background process.")
    need(320 <= a.width <= 7680 and 1 <= a.samples <= 2048, "Invalid render budget.")
    for path, ext in ((a.output, ".blend"), (a.render, ".png")):
        if path is not None:
            need(path.suffix.lower() == ext and not path.exists() and not path.is_symlink(),
                 "Expected a fresh "+ext+" path: "+str(path))
            path.resolve().parent.mkdir(parents=True, exist_ok=True)
    scene = build(a.package.resolve(), a.state, not a.bare,
                  a.street.resolve() if a.street else None, a.view)
    if a.render:
        render(scene, a.render.resolve(), a.width, a.samples)
    scene.render.filepath = "//" + a.output.stem + ".png"
    # Never replace an earlier master. Scripts embedded in inputs remain disabled.
    need(not a.output.exists(), "Output appeared during generation.")
    result = bpy.ops.wm.save_as_mainfile(filepath=str(a.output.resolve()), compress=True, check_existing=True)
    need("FINISHED" in result and a.output.is_file(), "Could not save Blender scene.")
    if a.render:
        scene.render.filepath = str(a.render.resolve())
        bpy.ops.render.render(write_still=True)
        need(a.render.is_file(), "No frame was written.")
    print("WEATHER_SAVED", a.output, flush=True)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--")+1:])
