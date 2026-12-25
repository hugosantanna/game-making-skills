"""Blender CLI • judge hair without the face: plain grey views, flat outlines and the height of hair above the head.

Open the character first: blender -b CHARACTER.blend ... -P check_hair.py -- NEW_FOLDER --hair Hair --head Face
The opened file is changed only in memory and is never saved. Hair may be mesh, curves or particles on its own object.
"""
import argparse
import json
from math import cos, radians, sin
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np

# Degrees around the head. The character faces -Y, so +90 looks at its left side.
VIEWS = {"front": 0, "left": 90, "right": -90, "left-three-quarter": 40, "back": 180}
SIZE = 720


def bounds(objects):
    graph = bpy.context.evaluated_depsgraph_get()
    p = [o.evaluated_get(graph).matrix_world @ Vector(c) for o in objects for c in o.evaluated_get(graph).bound_box]
    p = np.array(p)
    return p.min(0), p.max(0)


def grey():
    mat = bpy.data.materials.new("Grey")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (.4, .4, .4, 1)
    bsdf.inputs["Roughness"].default_value = .75
    return mat


def studio(centre, span):
    scene = bpy.context.scene
    scene.render.engine, scene.cycles.device = "CYCLES", "CPU"
    scene.cycles.use_denoising = False
    scene.render.resolution_x = scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.use_compositing = scene.render.use_sequencer = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"
    scene.world = bpy.data.worlds.new("Hair")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.22, .22, .22, 1)
    rig = bpy.data.objects.new("Hair turntable", None)
    rig.location = centre
    lamp = bpy.data.objects.new("Hair key", bpy.data.lights.new("Hair key", "SUN"))
    lamp.data.energy, lamp.data.angle = 3, radians(4)
    lamp.rotation_euler = (radians(48), 0, radians(-38))        # turns with the camera, so every view is lit alike
    cam = bpy.data.objects.new("Hair camera", bpy.data.cameras.new("Hair camera"))
    cam.data.type, cam.data.ortho_scale, cam.data.clip_start = 'ORTHO', span, .001
    cam.location, cam.rotation_euler = (0, -3, 0), (radians(90), 0, 0)
    for item in (rig, lamp, cam):
        scene.collection.objects.link(item)
    lamp.parent = cam.parent = rig
    scene.camera = cam
    return rig


def shoot(path, samples):
    scene = bpy.context.scene
    scene.cycles.samples = samples
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(str(path))
    data = np.empty(SIZE*SIZE*4, np.float32)
    image.pixels.foreach_get(data)
    bpy.data.images.remove(image)
    return data.reshape(SIZE, SIZE, 4)[..., 3] > .5


def outline(mask, column, row):
    """Distance in pixels from a point inside the head to the outer edge, every 15 degrees over the top half."""
    out = {}
    for angle in range(0, 181, 15):
        x = column+np.arange(SIZE)*cos(radians(angle))
        y = row+np.arange(SIZE)*sin(radians(angle))
        ok = (x >= 0) & (x < SIZE) & (y >= 0) & (y < SIZE)
        inside = np.nonzero(mask[y[ok].astype(int), x[ok].astype(int)])[0]
        out[angle] = int(inside.max()) if len(inside) else 0
    return out


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path, help="New folder")
    cli.add_argument("--hair", nargs="+", required=True, help="Hair objects")
    cli.add_argument("--head", nargs="+", required=True, help="Objects that form the bare head")
    args = cli.parse_args(sys.argv[sys.argv.index("--")+1:])
    out = args.out.resolve()
    if out.exists():
        raise FileExistsError(f"Choose a new output folder, {out} exists")
    scene = bpy.context.scene
    missing = [n for n in args.hair+args.head if n not in scene.objects]
    if missing:
        raise ValueError(f"No object named {missing}")
    hair, head = ([scene.objects[n] for n in names] for names in (args.hair, args.head))
    for obj in scene.objects:
        obj.hide_render = obj not in hair and obj not in head
    low, high = bounds(hair)
    top = high[2]
    low[2] = max(low[2], top-.42)                    # keep long hair from shrinking the head in frame
    span = float((high-low).max()*1.25)
    centre = Vector(((low+high)/2).tolist())
    skull = float(bounds(head)[1][2])
    bpy.context.view_layer.material_override = grey()
    rig = studio(centre, span)
    out.mkdir(parents=True)
    pixel, report = span/SIZE*1000, dict(file=Path(bpy.data.filepath).name, hair=args.hair, head=args.head,
                                         mm_per_pixel=round(span/SIZE*1000, 3), lift_mm={})
    for name, angle in VIEWS.items():
        rig.rotation_euler = (0, 0, radians(angle))
        for obj in hair:
            obj.hide_render = True
        bare = shoot(out/f"{name}-head-outline.png", 1)
        for obj in hair:
            obj.hide_render = False
        full = shoot(out/f"{name}-grey.png", 24)
        # Measure from the middle of the skull, 11 cm below its top
        row = SIZE/2+(skull-.11-centre.z)*1000/pixel
        columns = np.nonzero(bare[int(np.clip(row, 0, SIZE-1))])[0]
        if not len(columns):
            raise ValueError("The head is outside the frame. Check the --head names")
        column = float(columns.mean())
        a, b = outline(bare, column, row), outline(full, column, row)
        report["lift_mm"][name] = {str(k): round((b[k]-a[k])*pixel, 1) for k in a}
        flat = bpy.data.images.new("Outline", SIZE, SIZE)
        flat.pixels.foreach_set(np.dstack([np.where(full, 0, 1)]*3+[np.ones_like(full)]).astype(np.float32).ravel())
        flat.file_format, flat.filepath_raw = "PNG", str(out/f"{name}-outline.png")
        flat.save()
    (out/"hair-report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print("HAIR_REPORT", json.dumps({n: v["90"] for n, v in report["lift_mm"].items()}), "mm above the crown")


if __name__ == "__main__":
    main()
