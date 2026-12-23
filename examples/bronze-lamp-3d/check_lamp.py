"""Check the saved lamp in a fresh Blender CLI process. Leaves the master untouched."""

import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def evaluated(obj):
    result = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = result.to_mesh()
    try:
        points = [result.matrix_world @ v.co for v in mesh.vertices]
        mesh.calc_loop_triangles()
        faces = [tuple(t.vertices) for t in mesh.loop_triangles]
        return BVHTree.FromPolygons(points, faces, all_triangles=True), points
    finally:
        result.to_mesh_clear()


def check(master):
    assert bpy.app.background and not bpy.data.filepath
    bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    scene.frame_set(1)
    control = scene.objects["LID_CONTROL"]
    pivot = control.matrix_world.translation.copy()
    moving = set(control.children)
    assert {o.name for o in moving} == {"Shell lid", "Lid knuckle", "Lid stop under hinge"}
    fixed = {o for o in bpy.data.collections["PROP"].all_objects if o.type == "MESH"} - moving
    assert {"Hinge pin", "Foot", "Reservoir and nozzle"} <= {o.name for o in fixed}
    assert scene.unit_settings.scale_length == 1.0
    assert not bpy.data.libraries and not any(im.source == "FILE" and not im.packed_file for im in bpy.data.images)
    matrices = {o: o.matrix_world.copy() for o in fixed}
    bodies = {}
    vertices = []
    for obj in fixed | moving:
        tree, points = evaluated(obj)
        vertices.extend(points)
        if obj in fixed:
            bodies[obj.name] = tree
    for other in ("Finger ring", "Cross and two birds"):
        assert bodies["Rear brace"].overlap(bodies[other]), f"Brace detached from {other}"

    low = Vector([min(v[i] for v in vertices) for i in range(3)])
    high = Vector([max(v[i] for v in vertices) for i in range(3)])
    print("Resting size XYZ in mm", tuple(round(x * 1000, 3) for x in high - low))
    print("Hinge in mm", tuple(round(x * 1000, 3) for x in pivot))
    assert abs(low.z) < .0001
    assert max(abs(value * 1000 - target) for value, target in zip(high - low, (178, 78, 184))) < .5
    assert max(abs((high[i] + low[i]) / 2) for i in (0, 1)) < .0005

    def inspect(target):
        angle = math.degrees(control.matrix_world.to_euler().y)
        assert abs(angle - target) < .001, (angle, target)
        assert (control.matrix_world.translation - pivot).length < 1e-6
        assert all((o.matrix_world.translation - pivot).length < 1e-6 for o in moving)
        assert all(o.matrix_world == before for o, before in matrices.items())

    for frame in [1, 12, 24, 9, 1]:
        scene.frame_set(frame)
        inspect(95 * (frame - 1) / 23)

    # In memory only, release the keys to test the limit constraint and manual reversal.
    control.animation_data.action = None
    for requested in [-30, 120, 44, 73, 32]:
        control.rotation_euler.y = math.radians(requested)
        bpy.context.view_layer.update()
        inspect(max(0, min(95, requested)))
    for requested in range(96):
        control.rotation_euler.y = math.radians(requested)
        bpy.context.view_layer.update()
        inspect(requested)
        for obj in moving:
            moving_tree, _ = evaluated(obj)
            for name, body in bodies.items():
                assert not body.overlap(moving_tree), (requested, obj.name, name)
        if requested in (0, 95):
            # The ray ends inside the reservoir, above the center post.
            probe = Vector((pivot.x - .021, pivot.y, .13))
            hit, _, _, _, part, _ = scene.ray_cast(
                bpy.context.evaluated_depsgraph_get(), probe, (0, 0, -1), distance=.070)
            if requested == 0:
                assert hit and part.name == "Shell lid", "Shell does not cover the filling hole"
            else:
                assert not hit, "Filling hole is blocked with the lid raised"
    # The stops must follow the whole prop when an artist moves it to a new orientation.
    root = scene.objects["LAMP_ROOT"]
    root.rotation_euler = (.28, .36, -.23)
    root.location = (.72, -.12, .35)
    for value, expected in ((-15, 0), (55, 55), (130, 95)):
        control.rotation_euler.y = math.radians(value)
        bpy.context.view_layer.update()
        relative = root.matrix_world.inverted() @ control.matrix_world
        assert abs(math.degrees(relative.to_euler().y) - expected) < .001
        assert (relative.translation - pivot).length < 1e-6
        for obj, before in matrices.items():
            local = root.matrix_world.inverted() @ obj.matrix_world
            assert max(abs(a-b) for row, ref in zip(local, before) for a, b in zip(row, ref)) < 1e-6
    print(f"{len(fixed)} fixed pieces, {len(moving)} moving pieces. Keys, stops, opening, root and 96 angles passed.")


if __name__ == "__main__":
    check(Path(sys.argv[sys.argv.index("--") + 1]).resolve())
