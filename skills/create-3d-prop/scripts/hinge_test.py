"""Export a rigid single-hinge Blender study to a standalone WebGL interaction test."""

import argparse
import base64
from collections import Counter
import json
import math
from pathlib import Path
import struct
import sys
import zlib

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from prop_inputs import digest, require

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "hinge.html"


def parts(scene, group):
    geometries = {"MESH", "CURVE", "FONT", "SURFACE"}
    result = sorted((o for o in group.all_objects if o.type in geometries and not o.hide_render), key=lambda o: o.name)
    require(len(result) > 1 and all(o.visible_get() and o.name in scene.objects for o in result),
            "Use visible fixed and moving parts in a single model collection")
    return result


def pose(scene, objects, frame):
    scene.frame_set(frame)
    graph = bpy.context.evaluated_depsgraph_get()
    return {o.name: o.evaluated_get(graph).matrix_world.copy() for o in objects}


def distance(a, b):
    return max(abs(x - y) for row_a, row_b in zip(a, b) for x, y in zip(row_a, row_b))


def solve(scene, objects, start, end):
    closed = pose(scene, objects, start)
    opened = pose(scene, objects, end)
    transforms = {key: opened[key] @ mat.inverted() for key, mat in closed.items()}
    moving = {k: m for k, m in transforms.items() if distance(m, Matrix.Identity(4)) > 0.0001}
    require(moving and len(moving) < len(objects), "Expected one moving assembly and a fixed body")
    change = next(iter(moving.values()))
    q = change.to_quaternion().normalized()
    if q.w < 0:
        q.negate()
    axis, angle = q.to_axis_angle()
    require(math.radians(1) < angle <= math.pi + 1e-5, "Use two poses separated by 1 to 180 degrees")
    delta = change.translation
    pivot = (delta + axis.cross(delta) / math.tan(angle / 2)) / 2
    def transform(value):
        return Matrix.Translation(pivot) @ Matrix.Rotation(value, 4, axis) @ Matrix.Translation(-pivot)
    require(all(distance(transform(angle), m) < .0001 for m in moving.values()),
            "The moving pieces must share one rigid hinge without translation or scale changes")
    frames = sorted({round(start + (end - start) * i / 8) for i in range(9)}, reverse=end < start)
    samples = []
    for frame in frames:
        poses = pose(scene, objects, frame)
        rotation = (poses[next(iter(moving))] @ closed[next(iter(moving))].inverted()).to_quaternion()
        if rotation.w < 0:
            rotation.negate()
        arc = 2 * math.atan2(Vector((rotation.x, rotation.y, rotation.z)).dot(axis), rotation.w)
        require(-.001 <= arc <= angle + .001, f"Hinge overshoots its limits on frame {frame}")
        expected = transform(arc)
        for name, mat in poses.items():
            wanted = expected @ closed[name] if name in moving else closed[name]
            require(distance(wanted, mat) < .00015, f"Non-rigid movement on frame {frame} in {name}")
        samples.append([frame, round(math.degrees(arc), 3)])
    scene.frame_set(start)
    return set(moving), pivot, axis, angle, samples


def material_color(mat):
    value = mat.diffuse_color[:3] if mat else (.36, .34, .30)
    if mat and mat.node_tree:
        shader = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if shader and not shader.inputs["Base Color"].is_linked:
            value = shader.inputs["Base Color"].default_value[:3]
    return tuple(round(255 * max(0, min(1, v)) ** (1 / 2.2)) for v in value)


def extract(objects, moving):
    graph = bpy.context.evaluated_depsgraph_get()
    chunks = [[], []]
    limits = [[], []]
    owners = [[], []]
    for original in objects:
        obj = original.evaluated_get(graph)
        mesh = obj.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
        require(mesh is not None, f"Cannot evaluate {original.name}")
        try:
            mesh.transform(obj.matrix_world)
            mesh.calc_loop_triangles()
            colors = [material_color(m) for m in mesh.materials] or [material_color(None)]
            idx = int(original.name in moving)
            points = [v.co.copy() for v in mesh.vertices]
            normals = [v.vector.copy() for v in mesh.corner_normals]
            limits[idx].extend(points)
            for tri in mesh.loop_triangles:
                if tri.area <= 0:
                    continue
                owners[idx].append(original.name)
                color = colors[min(tri.material_index, len(colors) - 1)]
                for loop, vertex in zip(tri.loops, tri.vertices):
                    chunks[idx].append((points[vertex], normals[loop], color))
        finally:
            obj.to_mesh_clear()
    require(all(chunks), "Both assemblies need renderable triangles")
    return chunks, limits, owners


def contact_samples(chunks, owners, pivot, axis, angle):
    """Find intersecting surface triangles. Contact can be intentional at the joint."""
    def tree(points):
        triangles = [(i, i+1, i+2) for i in range(0, len(points), 3)]
        return BVHTree.FromPolygons(points, triangles, all_triangles=True)

    fixed = tree([v for v, _, _ in chunks[0]])
    offsets = [v - pivot for v, _, _ in chunks[1]]
    checks = []
    for i in range(13):
        theta = angle * i/12
        rot = Matrix.Rotation(theta, 3, axis)
        moved = tree([pivot + rot @ v for v in offsets])
        counts = Counter((owners[0][a], owners[1][b]) for a, b in fixed.overlap(moved))
        checks.append(dict(degrees=round(math.degrees(theta), 3), intersections=[
            dict(body=b, moving=m, triangle_pairs=n) for (b, m), n in sorted(counts.items())]))
    return checks


def bounds(points):
    return (Vector([min(p[i] for p in points) for i in range(3)]),
            Vector([max(p[i] for p in points) for i in range(3)]))


def mean(points):
    return sum(points, Vector()) / len(points)


def visibility_sampler(chunk, radius):
    """Bake nearby occlusion within a rigid assembly, so the lid casts no permanent shadow on the body."""
    points = [p for p, _, _ in chunk]
    faces = [(i, i + 1, i + 2) for i in range(0, len(points), 3)]
    bvh = BVHTree.FromPolygons(points, faces, all_triangles=True)
    directions = []
    for i in range(32):
        z = (2 * i + 1) / 32 - 1
        width = math.sqrt(1 - z * z)
        az = i * math.pi * (3 - math.sqrt(5))
        directions.append(Vector((width * math.cos(az), width * math.sin(az), z)))

    def visibility(p, n):
        start = p + n * (radius * .00045)
        total = blocked = 0
        for ray in directions:
            cosine = n.dot(ray)
            if cosine <= 0:
                continue
            total += cosine
            distance = bvh.ray_cast(start, ray, radius)[3]
            if distance is not None:
                blocked += cosine * (1 - (distance / radius) ** 2)
        return round(255 * (1 - blocked / max(total, .0001)))

    return visibility


def encode(chunks, norm, radius):
    # Signed positions, split normals and sRGB colors. Shared corners use a 32-bit index.
    vertices, indices, table = bytearray(), bytearray(), {}
    fmt = struct.Struct("<hhhbbbBBB")
    for chunk in chunks:
        table.clear()
        visibility = visibility_sampler(chunk, radius) if radius else None
        for point, normal, color in chunk:
            entry = fmt.pack(*(round(v * 32767) for v in norm(point)), *(round(127 * v) for v in normal), *color)
            index = table.get(entry)
            if index is None:
                index = table[entry] = len(vertices) // 14
                vertices.extend(entry)
                # The extra padding byte keeps the next signed short aligned.
                vertices.extend((visibility(point, normal) if visibility else 255, 0))
            indices.extend(struct.pack("<I", index))
    raw = zlib.compress(vertices + indices, 7)
    return len(vertices), base64.b64encode(raw).decode("ascii")


def build(args):
    require(bpy.app.background and not bpy.data.filepath, "Use a fresh background Blender")
    master, out = args.master.resolve(), args.output.absolute()
    require(master.suffix.lower() == ".blend" and master.is_file(), "Provide a saved Blender master")
    require(out.suffix.lower() == ".html" and not out.exists() and not out.with_suffix(".json").exists(),
            "Choose new .html and .json output names")
    before = digest(master)
    bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    group = bpy.data.collections.get(args.collection)
    require(group is not None, "Choose the correct model collection")
    objects = parts(scene, group)
    moving, pivot, axis, angle, samples = solve(scene, objects, args.closed, args.open)
    chunks, (body, lid), owners = extract(objects, moving)
    middle = mean(lid)
    pivot += axis * (middle - pivot).dot(axis)
    outward = middle - pivot
    require(outward.length > .000001, "No lever arm. Select a hinged lid with an offset grip")
    direction = outward.normalized()
    far = max((v - pivot).dot(direction) for v in lid)
    grip = mean([v for v in lid if (v - pivot).dot(direction) > .85 * far])
    low, high = bounds(body + lid)
    center, size = (low + high) / 2, max(high - low) * .52
    foot = [v for v in body if v.z < low.z + size * .04]
    anchor = mean(foot) if foot else Vector((center.x, center.y, low.z))
    anchor.z = low.z
    def norm(point):
        return (point - center) / size
    count, payload = encode(chunks, norm, size if args.occlusion else 0)
    meta = dict(name=args.name or master.stem, finish=args.finish, axis=list(axis), pivot=list(norm(pivot)),
                grip=list(norm(grip)), middle=list(norm(middle)), base=list(norm(anchor)), limit=angle,
                radius=max((v - pivot).length for v in lid) / size, verticesBytes=count,
                fixed=len(chunks[0]), moving=len(chunks[1]))
    checks = dict(master=master.name, master_sha256=before, blender=bpy.app.version_string, angle_deg=math.degrees(angle),
                  axis=list(axis), pivot_m=list(pivot * scene.unit_settings.scale_length),
                  moving=sorted(moving), fixed=sorted(o.name for o in objects if o.name not in moving),
                  frames_deg=samples, triangles=(meta["fixed"] + meta["moving"]) // 3, finish=args.finish,
                  occlusion=args.occlusion)
    checks["surface_samples"] = contact_samples(chunks, owners, pivot, axis, angle)
    contacts = sum(bool(c["intersections"]) for c in checks["surface_samples"])
    print(f"Surface intersections at {contacts}/13 positions. Inspect these pairs for unintended contact.")
    data = json.dumps(meta, ensure_ascii=True).replace("<", r"\u003c")
    html = TEMPLATE.read_text(encoding="utf-8").replace("/*MODEL*/null", data).replace("/*BINARY*/''", "'" + payload + "'")
    require(digest(master) == before, "Master changed during export")
    out.parent.mkdir(exist_ok=True, parents=True)
    with out.open("x", encoding="utf-8", newline="\n") as dest:
        dest.write(html)
    checks["html_sha256"] = digest(out)
    with out.with_suffix(".json").open("x", encoding="utf-8", newline="\n") as dest:
        json.dump(checks, dest, ensure_ascii=False, indent=2)
        dest.write("\n")
    print(f"Checked {len(samples)} poses · moving components {len(moving)} · {checks['angle_deg']:.2f} degrees · {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--collection", default="PROP")
    parser.add_argument("--closed", type=int, default=1)
    parser.add_argument("--open", type=int, required=True)
    parser.add_argument("--finish", choices=("materials", "bronze"), default="materials")
    parser.add_argument("--occlusion", action="store_true", help="Bake local shading on each rigid assembly")
    parser.add_argument("--name")
    build(parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []))
