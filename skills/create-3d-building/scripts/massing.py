"""Build one plain volume from a registered perimeter, without a camera or facade assumptions."""

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.geometry import intersect_line_line_2d


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def run(args):
    if not bpy.app.background or bpy.data.filepath:
        raise ValueError("Start a fresh Blender CLI process")
    site, evidence = read(args.site), read(args.evidence)
    plan = evidence["claims"][args.plan_claim]
    height = evidence["claims"][args.height_claim]
    if site["unit"] != "m" or site["source"] not in plan["sources"]:
        raise ValueError("Check grid units and the plan claim")
    if not math.isfinite(args.height_m) or args.height_m <= 0:
        raise ValueError("Supply a positive height estimate")
    ring = [tuple(pair) for pair in site["outline"]]
    if ring[0] == ring[-1]:
        ring.pop()
    n = len(ring)
    if n < 3 or len(set(ring)) != n:
        raise ValueError("Use a single perimeter with distinct vertices")
    edges = list(zip(ring, ring[1:] + ring[:1]))
    area = sum(a * d - b * c for (a, b), (c, d) in edges) / 2
    if abs(area) < 0.001:
        raise ValueError("Degenerate perimeter")
    for i, edge in enumerate(edges):
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            if intersect_line_line_2d(*map(Vector, (*edge, *edges[j]))) is not None:
                raise ValueError("Crossing perimeter")
    if area < 0:
        ring.reverse()
    vertices = [(x, y, z) for z in (0, args.height_m) for x, y in ring]
    faces = [list(reversed(range(n))), list(range(n, n * 2))]
    for i in range(n):
        j = (i + 1) % n
        faces.append([i, j, j + n, i + n])

    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene["grid_origin"] = site["origin"]
    scene["crs"] = site["crs"]
    scene["axis_east_north"] = site["axes"][0]
    mesh = bpy.data.meshes.new("Registered footprint")
    mesh.from_pydata(vertices, [], faces)
    if mesh.validate():
        raise ValueError("Invalid shell")
    obj = bpy.data.objects.new("Massing", mesh)
    scene.collection.objects.link(obj)
    obj["site"] = evidence["site"]
    obj["year"] = evidence["year"]
    obj["plan_claim"] = json.dumps(plan, ensure_ascii=False)
    obj["height_claim"] = json.dumps(height, ensure_ascii=False)
    master = out / "Massing.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master), compress=True, copy=True)
    bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
    obj = bpy.context.scene.objects["Massing"]
    actual = [obj.matrix_world @ v.co for v in obj.data.vertices]
    if len(actual) != len(vertices) or any(
        (v - Vector(p)).length > 0.0001 for v, p in zip(actual, vertices)
    ):
        raise ValueError("Reopened vertices differ from the requested volume")
    report = dict(
        site=evidence["site"],
        year=evidence["year"],
        area_m2=abs(area),
        height_m=obj.dimensions.z,
        plan=plan,
        height=height,
        master_sha256=hashlib.sha256(master.read_bytes()).hexdigest(),
    )
    (out / "massing.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("plan_claim")
    parser.add_argument("height_claim")
    parser.add_argument("height_m", type=float)
    parser.add_argument("output", type=Path)
    run(parser.parse_args(sys.argv[sys.argv.index("--") + 1 :]))
