"""Blender CLI • prove that closed eyelids hide the eyeball on the final surface, after subdivision and skinning.

Open the character first: blender -b CHARACTER.blend ... -P check_blink.py -- blink.json NEW_FOLDER
The opened file is changed only in memory and is never saved.
"""
import argparse
import json
from math import cos, radians, sin
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

VIEWS = {"front": (0, 0), "left": (35, 0), "right": (-35, 0), "above": (0, 25), "below": (0, -25)}
ROW, COLUMN = .00005, .00025          # metres between rays, finer up and down because lids part vertically
LID = 6                               # rows of lid, 0.3 mm, that separate two patches of eyeball
SMOOTHING = {"SUBSURF", "MULTIRES", "CORRECTIVE_SMOOTH", "SMOOTH", "LAPLACIANSMOOTH"}


def pose(closed, amount, rest):
    """Blend from the file's own pose to the closed pose. amount may pass 1 to overclose."""
    for name, keys in closed.get("keys", {}).items():
        blocks = bpy.data.objects[name].data.shape_keys.key_blocks
        for key, value in keys.items():
            start = rest.setdefault((name, key), blocks[key].value)
            target = start+(value-start)*amount
            blocks[key].slider_max = max(blocks[key].slider_max, target)
            blocks[key].slider_min = min(blocks[key].slider_min, target)
            blocks[key].value = target
    for name, bones in closed.get("bones", {}).items():
        for bone, degrees in bones.items():
            item = bpy.data.objects[name].pose.bones[bone]
            start = rest.setdefault((name, bone), item.matrix_basis.copy())
            turn = Matrix.Identity(4)
            for axis, angle in zip("XYZ", degrees):
                turn = Matrix.Rotation(radians(angle)*amount, 4, axis) @ turn
            item.matrix_basis = start @ turn
    bpy.context.view_layer.update()


def surface(spec):
    """World-space triangles of everything that can cover the eye, with the eyeball marked."""
    eyeball, ignore = spec["eyeball"], spec.get("ignore", {})
    graph = bpy.context.evaluated_depsgraph_get()
    points, tris, marks, base = [], [], [], 0
    for obj in bpy.context.view_layer.objects:
        if obj.type != "MESH" or obj.hide_render or obj.name in ignore.get("objects", []):
            continue
        final = obj.evaluated_get(graph)
        mesh = final.to_mesh()
        mesh.calc_loop_triangles()
        n = len(mesh.loop_triangles)
        if n:
            co = np.empty(len(mesh.vertices)*3, np.float32)
            mesh.vertices.foreach_get("co", co)
            tri, slot = np.empty(n*3, np.int32), np.empty(n, np.int32)
            mesh.loop_triangles.foreach_get("vertices", tri)
            mesh.loop_triangles.foreach_get("material_index", slot)
            world = np.array(final.matrix_world)
            names = [s.material.name if s.material else "" for s in final.material_slots] or [""]
            slot = np.minimum(slot, len(names)-1)
            keep = ~np.isin(slot, [i for i, m in enumerate(names) if m in ignore.get("materials", [])])
            mark = np.isin(slot, [i for i, m in enumerate(names) if m in eyeball.get("materials", [])])
            mark |= obj.name in eyeball.get("objects", [])
            points.append(co.reshape(-1, 3) @ world[:3, :3].T+world[:3, 3])
            tris.append(tri.reshape(-1, 3)[keep]+base)
            marks.append(mark[keep])
            base += len(mesh.vertices)
        final.to_mesh_clear()
    points, tris, marks = np.concatenate(points), np.concatenate(tris), np.concatenate(marks)
    if not marks.any():
        raise ValueError("No eyeball found. Check the material or object names in the blink file")
    return points, tris, marks


def eyes(points, tris, marks):
    """Centre and radius of each eyeball. The character faces -Y, so its left eye is on +X."""
    p = points[np.unique(tris[marks])]
    middle = (p[:, 0].min()+p[:, 0].max())/2
    out = {}
    for name, side in (("left", p[p[:, 0] > middle]), ("right", p[p[:, 0] <= middle])):
        low, high = side.min(0), side.max(0)
        out[name] = ((low+high)/2, float((high-low).max()/2))
        if not .004 < out[name][1] < .03:
            raise ValueError(f"Eyeball radius {out[name][1]:.4f} m is outside the human range. Check scale and names")
    return out


def look(yaw, pitch):
    """Direction from the viewer towards the face, with its right and up axes."""
    a, b = radians(yaw), radians(pitch)
    d = Vector((-sin(a)*cos(b), cos(a)*cos(b), -sin(b)))
    right = d.cross(Vector((0, 0, 1))).normalized()
    return d, right, right.cross(d)


def exposed(scene, views=VIEWS):
    """Eyeball seen past the lids for every eye and view, as area, tallest opening and width broken through a lid.

    Reading down a column, eyeball then lid then eyeball again means it has come through the lid."""
    points, tris, marks = scene
    tree = BVHTree.FromPolygons(points.tolist(), tris.tolist(), all_triangles=True)
    cast, out = tree.ray_cast, {}
    for eye, (centre, radius) in eyes(*scene).items():
        out[eye] = {}
        reach = radius*1.1
        for name in views:
            d, right, up = look(*VIEWS[name])
            start = Vector(centre)-d*.12
            tallest = seen = broken = 0
            for x in np.arange(-reach, reach, COLUMN):
                column, run, lid, patches = start+right*float(x), 0, LID, 0
                for y in np.arange(-reach, reach, ROW).tolist():
                    hit = cast(column+up*y, d, .2)[2]
                    if hit is not None and marks[hit]:
                        run += 1
                        patches += run == 1 and lid >= LID
                        lid = 0
                        seen += 1
                        tallest = max(tallest, run)
                    else:
                        run = 0
                        lid += 1
                broken += patches > 1
            out[eye][name] = dict(area_mm2=round(seen*ROW*COLUMN*1e6, 3), opening_mm=round(tallest*ROW*1e3, 2),
                                  through_lid_mm=round(broken*COLUMN*1e3, 2))
    return out


def total(result):
    return sum(v["area_mm2"] for eye in result.values() for v in eye.values())


def pictures(out, stage, centres):
    """Plain clay close-ups, so paint and lashes cannot hide a gap."""
    scene = bpy.context.scene
    cam = scene.camera
    for eye, (centre, _) in centres.items():
        d, _, _ = look(0, -12)
        cam.location = Vector(centre)-d*.3
        cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(out/f"{stage}-{eye}.png")
        bpy.ops.render.render(write_still=True)


def studio(spec):
    scene = bpy.context.scene
    ignored = spec.get("ignore", {})
    for obj in scene.objects:
        if obj.type in {"LIGHT", "CAMERA"} or obj.name in ignored.get("objects", []):
            obj.hide_render = True
    clay, eye = (bpy.data.materials.new(n) for n in ("Clay", "Clay eyeball"))
    for mat, colour in ((clay, (.42, .42, .42, 1)), (eye, (.9, .05, .02, 1))):
        mat.use_nodes = True
        mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = colour
        mat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .8
    clear = bpy.data.materials.new("Clear")
    clear.use_nodes = True
    clear.node_tree.nodes.clear()
    node = clear.node_tree.nodes.new("ShaderNodeBsdfTransparent")
    clear.node_tree.links.new(node.outputs[0], clear.node_tree.nodes.new("ShaderNodeOutputMaterial").inputs[0])
    for obj in scene.objects:
        if obj.type == "MESH":
            whole = obj.name in spec["eyeball"].get("objects", [])
            if not obj.material_slots:
                obj.data.materials.append(clay)
            for slot in obj.material_slots:
                name = slot.material.name if slot.material else ""
                slot.link = 'OBJECT'
                slot.material = (clear if name in ignored.get("materials", []) else
                                 eye if whole or name in spec["eyeball"].get("materials", []) else clay)
    scene.render.engine, scene.cycles.device, scene.cycles.samples = "CYCLES", "CPU", 12
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 640, 420, 100
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "PNG"
    scene.world = bpy.data.worlds.new("Blink")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.35, .35, .35, 1)
    lamp = bpy.data.objects.new("Blink key", bpy.data.lights.new("Blink key", "SUN"))
    lamp.data.energy, lamp.rotation_euler = 2, (radians(50), 0, radians(-30))
    cam = bpy.data.objects.new("Blink camera", bpy.data.cameras.new("Blink camera"))
    cam.data.type, cam.data.ortho_scale, cam.data.clip_start = 'ORTHO', .05, .001
    for item in (lamp, cam):
        scene.collection.objects.link(item)
    scene.camera = cam


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("spec", type=Path, help="Eyeball names and closed pose, see references/face.md")
    cli.add_argument("out", type=Path, help="New folder")
    cli.add_argument("--no-pictures", action="store_true")
    args = cli.parse_args(sys.argv[sys.argv.index("--")+1:])
    spec, out = json.loads(args.spec.read_text(encoding="utf8")), args.out.resolve()
    if out.exists():
        raise FileExistsError(f"Choose a new output folder, {out} exists")
    smoothing = []
    for obj in bpy.data.objects:
        for owner in (obj, getattr(obj.data, "shape_keys", None)):
            if owner and owner.animation_data:
                owner.animation_data.action = None          # drivers stay
                owner.animation_data.use_nla = False
        for mod in obj.modifiers:
            if mod.type == "SUBSURF":
                mod.levels = mod.render_levels              # Blender measures viewport levels unless told otherwise
            elif mod.type == "MULTIRES":
                mod.levels = mod.render_levels
            if mod.type in SMOOTHING and mod.show_render:
                mod.show_viewport = True
                smoothing.append((obj.name, mod.name))
    rest, report = {}, dict(file=Path(bpy.data.filepath).name, spec=spec, smoothing=smoothing, stages={})
    for stage, amount in (("open", 0), ("half", .5), ("closed", 1)):
        pose(spec["closed"], amount, rest)
        report["stages"][stage] = exposed(surface(spec))
    if smoothing:
        for obj, mod in smoothing:
            bpy.data.objects[obj].modifiers[mod].show_viewport = False
        bpy.context.view_layer.update()
        report["closed_before_smoothing"] = exposed(surface(spec))
        for obj, mod in smoothing:
            bpy.data.objects[obj].modifiers[mod].show_viewport = True
    opened, half, closed = (total(report["stages"][s]) for s in ("open", "half", "closed"))
    problems = []
    if opened <= 0:
        problems.append("The eyes are not visible when open, so this check proves nothing")
    if not half < opened:
        problems.append("The half blink does not cover more than the open eye")
    for stage in ("open", "half"):
        if any(v["through_lid_mm"] >= .5 for eye in report["stages"][stage].values() for v in eye.values()):
            problems.append(f"The eyeball comes through a lid at the {stage} stage")
    if closed > 0:
        problems.append("The eyeball still shows through the closed lids")
        report["closes_at"] = None
        for step in range(1, 9):
            pose(spec["closed"], 1+step*.05, rest)
            if total(exposed(surface(spec))) == 0:
                report["closes_at"] = round(1+step*.05, 2)
                break
    report.update(passed=not problems, problems=problems)
    out.mkdir(parents=True)
    (out/"blink-report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    if not args.no_pictures:
        centres = eyes(*surface(spec))
        studio(spec)
        for stage, amount in (("open", 0), ("half", .5), ("closed", 1)):
            pose(spec["closed"], amount, rest)
            pictures(out, stage, centres)
    print("BLINK_REPORT", json.dumps(dict(passed=not problems, open_mm2=round(opened, 2), half_mm2=round(half, 2),
          closed_mm2=round(closed, 3), closes_at=report.get("closes_at"), problems=problems)))
    if problems:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
