"""Inspect evaluated geometry in Blender, including unapplied modifiers."""

from collections import Counter
import math
from pathlib import Path

import bpy
from mathutils import Vector

from prop_inputs import AXES, require

GEOMETRY = {"MESH", "CURVE", "SURFACE", "FONT", "META"}


def measure(scene, collection, frame, args):
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    cm = scene.unit_settings.scale_length * 100.0
    warnings, errors, parts = [], [], []
    low = [math.inf] * 3
    high = [-math.inf] * 3
    require(not collection.hide_render and not collection.hide_viewport, "Model collection is hidden")
    for original in sorted(collection.all_objects, key=lambda o: o.name):
        name = original.name
        if original.hide_render:
            continue
        if original.instance_type != "NONE":
            errors.append(f"{name} has instances. Realize them in a review copy")
        if original.type not in GEOMETRY:
            continue
        require(original.name in scene.objects and original.visible_get(),
                f"{name} is hidden in the active scene. Match viewport and render visibility")
        obj = original.evaluated_get(graph)
        world = obj.matrix_world
        if world.to_3x3().determinant() <= 0:
            warnings.append(f"{name} has a reflected or singular transform")
        if any(m.show_render != m.show_viewport or
               (m.type == "SUBSURF" and m.show_render and m.levels != m.render_levels) for m in original.modifiers):
            warnings.append(f"{name} uses different viewport and render modifiers. Counts use viewport evaluation")
        mesh = obj.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
        require(mesh is not None, f"No evaluated mesh for {name}")
        try:
            require(len(mesh.polygons), f"No faces in {name}")
            mesh.transform(world)
            for v in mesh.vertices:
                for i, value in enumerate(v.co):
                    require(math.isfinite(value), f"Non-finite vertex in {name}")
                    low[i], high[i] = min(low[i], value), max(high[i], value)
            mesh.calc_loop_triangles()
            triangles = len(mesh.loop_triangles)
            zero = sum(t.area <= 0.0 for t in mesh.loop_triangles)
            if zero:
                errors.append(f"{name} has {zero} collapsed triangles")
            edges = Counter(edge for p in mesh.polygons for edge in p.edge_keys)
            boundary = sum(count == 1 for count in edges.values())
            crowded = sum(count > 2 for count in edges.values())
            loose = len(mesh.edges) - len(edges)
            if boundary or crowded or loose:
                warnings.append(f"{name} has {boundary} boundary, {crowded} shared by over two faces and {loose} loose edges")
            has_uv = bool(mesh.uv_layers.active)
            if args.require_uv and not has_uv:
                errors.append(f"{name} is missing a UV layer")
            materials = [m.name if m else None for m in mesh.materials]
            if any(p.material_index >= len(materials) or not materials[p.material_index] for p in mesh.polygons):
                warnings.append(f"{name} has unassigned faces")
            parts.append(dict(name=name, triangles=triangles, materials=materials, uv=has_uv, boundary_edges=boundary,
                              crowded_edges=crowded, loose_edges=loose, collapsed=zero,
                              pivot_cm=[round(x * cm, 5) for x in world.translation]))
        finally:
            obj.to_mesh_clear()
    require(parts and all(a < b for a, b in zip(low, high)), "No three-dimensional model in the selected collection")
    bounds = [Vector(low), Vector(high)]
    actual = {k: (hi - lo) * cm for k, lo, hi in zip(AXES, low, high)}
    count = sum(p["triangles"] for p in parts)
    if args.max_triangles and count > args.max_triangles:
        errors.append(f"{count} triangles exceed the budget of {args.max_triangles}")
    result = dict(frame=frame, dimensions_cm={k: round(n, 5) for k, n in actual.items()},
                  minimum_z_cm=round(low[2] * cm, 5), triangles=count, parts=parts, warnings=warnings, errors=errors)
    return result, bounds


def compare_rest(report, source, args):
    rest = report["rest"]
    target = source["dimensions_cm"]
    report["dimension_delta_cm"] = {}
    for axis, expected in target.items():
        delta = rest["dimensions_cm"][axis] - expected
        report["dimension_delta_cm"][axis] = round(delta, 5)
        if source["blueprint"] and source["blueprint"]["evidence"][axis] == "estimated":
            rest["warnings"].append(f"{axis} is an estimate. Difference from the working size is {delta:+.4g} cm")
        elif abs(delta) > max(0.00001, expected * args.tolerance_percent / 100):
            rest["errors"].append(f"{axis} differs from {expected:g} cm by {delta:+.4g} cm")
    if args.floor and abs(rest["minimum_z_cm"]) > args.contact_mm / 10:
        rest["errors"].append(f"Foot is {rest['minimum_z_cm'] * 10:+.4g} mm from Z = 0")
    if not target:
        rest["warnings"].append("No reference dimension. Confirm physical scale before production")
    if source["coverage"] == "partial":
        rest["warnings"].append("Partial reference pack. Missing views: " + ", ".join(source["missing"]))
    if not any(v["kind"] in ("photo", "drawing") for v in source["views"].values()):
        rest["warnings"].append("No photographic or drawing evidence. Check inferred geometry")
    resources = set()
    for image in bpy.data.images:
        if image.source in ("GENERATED", "VIEWER") or image.packed_file or not image.users:
            continue
        filename = Path(bpy.path.abspath(image.filepath, library=image.library))
        if image.source in ("SEQUENCE", "TILED"):
            rest["warnings"].append(f"Check the complete sequence or tile set for {image.name}")
        elif not filename.is_file():
            rest["errors"].append(f"Missing image {image.name}")
        resources.add(filename.name)
    for lib in bpy.data.libraries:
        if not Path(bpy.path.abspath(lib.filepath)).is_file():
            rest["errors"].append(f"Missing Blender library {lib.name}")
        resources.add(lib.name)
    report["external_dependencies"] = sorted(resources)
