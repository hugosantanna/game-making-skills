"""Prepare a metric guide scene or independently reopen and render a prop master."""

import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Quaternion, Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from prop_inputs import AXES, camera, check_id, digest, load_source, picture, require, source_file
from measure import compare_rest, measure
from comparison import write_gallery


def orientation(az, el):
    # At either pole the roll keeps front-view right on screen right.
    return Quaternion((0, 0, 1), math.radians(az)) @ Quaternion((1, 0, 0), math.radians(90 - el))


def new_camera(group, name, angles, center, size):
    data = bpy.data.cameras.new(name)
    data.type = "ORTHO"
    data.ortho_scale = size
    data.clip_start, data.clip_end = max(0.00001, size / 1000), max(10.0, size * 12)
    obj = bpy.data.objects.new(name, data)
    group.objects.link(obj)
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = orientation(*angles)
    obj.location = center + obj.rotation_quaternion @ Vector((0, 0, 3 * size))
    return obj


def setup(args, source):
    output = args.output
    require(output.suffix.lower() == ".blend" and not output.exists(), "Choose a new .blend file")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = source["name"]
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = "CENTIMETERS"
    scene.render.resolution_percentage = 100
    scene.render.resolution_x = scene.render.resolution_y = 1024
    scene["source_sha256"] = source["source_sha256"]
    scene["images_sha256"] = source["images_sha256"]
    scene["front"] = source["front"]
    scene["rest"] = source["rest_state"]
    scene["contact"] = source["contact"]
    scene["scale_basis"] = source.get("dimension_basis", "Unmeasured")
    for name in ("PROP", "Reference guides"):
        scene.collection.children.link(bpy.data.collections.new(name))
    guides = bpy.data.collections["Reference guides"]
    dims = source["dimensions_cm"]
    size = max(dims.values(), default=100.0) * 0.014
    center = Vector((0, 0, dims.get("height", 0.0) / 200.0))
    if len(dims) == 3:
        guide = bpy.data.objects.new("Resting dimensions (wire guide)", None)
        guide.empty_display_type = "CUBE"
        guide.empty_display_size = 1
        guide.scale = tuple(dims[k] / 200 for k in AXES)
        guide.location = center
        guide.hide_render = True
        guides.objects.link(guide)
    if source["blueprint"]:
        for i, feature in enumerate(source["blueprint"]["features"]):
            if not feature.get("point_mm"):
                continue
            status = feature["status"]
            obj = bpy.data.objects.new(f"{chr(65+i)} · {feature['label']} ({status})", None)
            obj.location = Vector(feature["point_mm"]) / 1000
            obj.empty_display_type = "PLAIN_AXES"
            obj.empty_display_size = size * .05
            obj.hide_render = True
            obj.show_name = True
            obj["evidence"] = status
            obj["basis"] = feature["basis"]
            guides.objects.link(obj)
    cameras = []
    for key in args.views:
        obj = new_camera(guides, "Guide " + key, camera(source, key), center, size)
        view = source["views"].get(key)
        if view:
            image = bpy.data.images.load(str(picture(args.source.parent, view["file"])), check_existing=False)
            if args.pack_references:
                image.pack()
                image.filepath_raw = "//references/" + image.name
            obj.data.show_background_images = True
            bg = obj.data.background_images.new()
            bg.image = image
            bg.alpha, bg.frame_method = 0.65, "FIT"
            obj["kind"], obj["note"] = view["kind"], view["note"]
        obj["view_id"] = key
        cameras.append(obj)
    scene.camera = cameras[0]
    layer = bpy.context.view_layer
    layer.active_layer_collection = layer.layer_collection.children["PROP"]
    for area in bpy.context.screen.areas if bpy.context.screen else ():
        if area.type == "VIEW_3D":
            region = area.spaces.active.region_3d
            region.view_location, region.view_distance = center, size * 1.35
            region.view_rotation = orientation(-45, 30)
            region.view_perspective = "ORTHO"
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True, relative_remap=False)
    bpy.ops.wm.open_mainfile(filepath=str(output), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    require(scene["source_sha256"] == source["source_sha256"] and not scene.collection.children["PROP"].all_objects,
            "Guide scene did not reopen as expected")
    for key in args.views:
        obj = scene.objects["Guide " + key]
        if key in source["views"]:
            im = obj.data.background_images[0].image
            require(min(im.size) > 0 and (not args.pack_references or im.packed_file), f"Missing guide for {key}")
    print(f"Reopened {len(args.views)} guide cameras in {output}. The PROP collection is empty.")


def studio(scene, collection, center, size, args):
    # Only the in-memory copy is changed. Exclude an existing set, compositor and cameras.
    for marker in list(scene.timeline_markers):
        if marker.camera:
            scene.timeline_markers.remove(marker)
    keep = {o for o in collection.all_objects if o.type in ("MESH", "CURVE", "SURFACE", "FONT", "META", "ARMATURE")}
    for obj in list(scene.objects):
        if obj not in keep:
            obj.hide_render = True
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.render.use_sequencer = scene.render.use_compositing = False
    scene.render.use_border = False
    scene.render.use_multiview = False
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = args.size
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.use_file_extension = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    scene.world = bpy.data.worlds.new("Review world")
    scene.world.color = (0.28, 0.31, 0.36)
    for name, offset, power, width, color in (
        ("Key", (-1.65, -2.15, 2.4), 135, 1.75, (1, .91, .79)),
        ("Fill", (1.8, -.8, .95), 52, 1.65, (.78, .88, 1)),
        ("Edge", (.35, 1.6, 1.8), 105, 1.25, (1, .95, .84)),
    ):
        light = bpy.data.lights.new(name, "AREA")
        light.energy, light.size, light.color = power * size ** 2, width * size, color
        obj = bpy.data.objects.new(name, light)
        scene.collection.objects.link(obj)
        obj.location = center + Vector(offset) * size
        obj.rotation_euler = (center - obj.location).to_track_quat("-Z", "Y").to_euler()
    for layer in scene.view_layers:
        layer.material_override = None
    if args.clay:
        mat = bpy.data.materials.new("Review clay")
        mat.diffuse_color = (.5, .49, .46, 1)
        for layer in scene.view_layers:
            layer.material_override = mat


def render(scene, output, source, item, center, scale):
    scene.frame_set(item["frame"])
    obj = new_camera(scene.collection, "Review " + item["id"], camera(source, item["angle"]), center, scale)
    scene.camera = obj
    filename = output / (item["id"] + ".png")
    scene.render.filepath = str(filename)
    bpy.ops.render.render(write_still=True, use_viewport=False)
    # Read the file back. Empty transparency can indicate hidden geometry or a bad camera.
    img = bpy.data.images.load(str(filename), check_existing=False)
    try:
        require(tuple(img.size) == (scene.render.resolution_x, scene.render.resolution_y), "Wrong render size")
        from array import array
        pixels = array("f", [0.0]) * len(img.pixels)
        img.pixels.foreach_get(pixels)
        w, h = img.size
        alpha = pixels[3::4]
        require(max(alpha) > 0.01, f"Empty render {item['id']}")
        require(max(max(alpha[:w]), max(alpha[-w:]), max(alpha[::w]), max(alpha[w-1::w])) < 0.01,
                f"Clipped silhouette in {item['id']}")
    finally:
        bpy.data.images.remove(img)
    item.update(file=filename.name, sha256=digest(filename), camera_degrees=camera(source, item["angle"]))
    ref = source["views"].get(item["id"])
    if ref:
        item["reference"] = {k: ref[k] for k in ("kind", "file", "sha256", "note")}


def review(args, source):
    output, master = args.output, args.master.resolve()
    require(not output.exists(), "Choose a new review folder")
    require(master.is_file() and master.suffix.lower() == ".blend", "Expected the editable Blender master")
    require(128 <= args.size <= 4096 and 1 <= args.samples <= 1024, "Use 128–4096 pixels and 1–1024 samples")
    require(0 <= args.tolerance_percent <= 100 and 0 <= args.contact_mm <= 100 and
            (args.max_triangles is None or args.max_triangles > 0), "Check the tolerances and triangle budget")
    report = dict(name=source["name"], source_sha256=source["source_sha256"], master_sha256=digest(master),
                  images_sha256=source["images_sha256"],
                  blueprint=source["blueprint"],
                  master=master.name, collection=args.collection, blender=bpy.app.version_string,
                  rest_target_cm=source["dimensions_cm"], tolerance_percent=args.tolerance_percent,
                  floor_mm=args.contact_mm if args.floor else None, max_triangles=args.max_triangles,
                  require_uv=args.require_uv, clay=args.clay, states={}, renders=[])
    jobs = [dict(id=k, angle=k, frame=args.frame) for k in args.views]
    for key, frame, angle in args.state:
        check_id(key)
        camera(source, angle)
        require(key not in {j["id"] for j in jobs} and int(frame) != args.frame, "Use distinct state IDs and frames")
        jobs.append(dict(id=key, angle=angle, frame=int(frame)))
    bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    collection = bpy.data.collections.get(args.collection)
    require(collection is not None and collection in list(scene.collection.children_recursive),
            f"Choose a model collection in the active scene with --collection {args.collection!r}")
    if "source_sha256" in scene:
        require(scene["source_sha256"] == report["source_sha256"], "Model guide and source revisions differ")
    if "images_sha256" in scene:
        require(scene["images_sha256"] == report["images_sha256"], "The guide's reference images changed")
    rest, limits = measure(scene, collection, args.frame, args)
    report["rest"] = rest
    compare_rest(report, source, args)
    all_bounds = list(limits)
    for item in jobs[len(args.views):]:
        state, bounds = measure(scene, collection, item["frame"], args)
        report["states"][item["id"]] = state
        all_bounds.extend(bounds)
    low = Vector([min(v[i] for v in all_bounds) for i in range(3)])
    high = Vector([max(v[i] for v in all_bounds) for i in range(3)])
    center, scale = (low + high) / 2, (high - low).length * 1.08
    report["errors"], report["warnings"] = [], []
    for tag, status in [("rest", rest), *report["states"].items()]:
        for field in ("errors", "warnings"):
            report[field].extend(f"{tag} · {msg}" for msg in status[field])
    report["warnings"] = list(dict.fromkeys(report["warnings"]))
    report["status"] = "needs fixes" if report["errors"] else "measured"
    output.mkdir(parents=True, exist_ok=False)
    scene.frame_set(args.frame)
    studio(scene, collection, center, scale, args)
    for item in jobs:
        render(scene, output, source, item, center, scale)
        report["renders"].append(item)
    require(digest(master) == report["master_sha256"], "Model changed during review")
    write_gallery(output, source, report, args.source.parent)
    report["gallery_sha256"] = digest(output / "index.html")
    (output / "review.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                                         encoding="utf-8", newline="\n")
    print(f"Reopened {master.name} · {rest['triangles']} triangles · {rest['dimensions_cm']} cm")
    print(f"Review at {output / 'index.html'} · {len(report['warnings'])} warnings")
    require(not report["errors"], "Review failed: " + " / ".join(report["errors"]))


def main(argv):
    require(bpy.app.background and not bpy.data.filepath, "Start a fresh background Blender process")
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="mode", required=True)
    setup_parser = sub.add_parser("setup")
    check = sub.add_parser("review")
    for cmd in (setup_parser, check):
        cmd.add_argument("source", type=Path)
        if cmd == check:
            cmd.add_argument("master", type=Path)
        cmd.add_argument("output", type=Path)
        cmd.add_argument("--views", nargs="+", default=["front", "right", "back", "top", "hero"])
    setup_parser.add_argument("--pack-references", action="store_true")
    check.add_argument("--collection", default="PROP")
    check.add_argument("--frame", type=int, default=1)
    check.add_argument("--state", action="append", nargs=3, metavar=("ID", "FRAME", "ANGLE"), default=[])
    check.add_argument("--floor", action="store_true")
    check.add_argument("--contact-mm", type=float, default=0.5)
    check.add_argument("--tolerance-percent", type=float, default=1.0)
    check.add_argument("--max-triangles", type=int)
    check.add_argument("--require-uv", action="store_true")
    check.add_argument("--clay", action="store_true")
    check.add_argument("--size", type=int, default=768)
    check.add_argument("--samples", type=int, default=12)
    args = p.parse_args(argv)
    args.source = source_file(args.source)
    args.output = args.output.absolute()
    source = load_source(args.source)
    require(len(set(args.views)) == len(args.views), "Use each view once")
    for key in args.views:
        camera(source, key)
    if args.mode == "setup":
        setup(args, source)
    else:
        review(args, source)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
