"""Build and reopen an editable rounded corner, then project its mesh through the saved camera."""

import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector
import argparse
import hashlib
import json
import math
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, data):
    text = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")


def blocks():
    """Collect one editable mesh per kit type. +X runs along its facing, -Y is outside."""
    vertices, faces, slots = [], [], []

    def prism(points, bottom, top, finish):
        n, offset = len(points), len(vertices)
        vertices.extend((x, y, z) for z in (bottom, top) for x, y in points)
        faces.extend(
            [tuple(range(offset + n - 1, offset - 1, -1)), tuple(range(offset + n, offset + 2 * n))]
        )
        for i in range(n):
            a, b = offset + i, offset + (i + 1) % n
            faces.append((a, b, b + n, a + n))
        slots.extend([finish] * (n + 2))

    def box(x, y, z, w, d, h, finish, angle=0):
        c, s = math.cos(angle), math.sin(angle)
        pts = [
            (x + c * i - s * j, y + s * i + c * j)
            for i, j in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))
        ]
        prism(pts, z, z + h, finish)

    def finish(name, mats):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(vertices, [], faces)
        names = sorted(set(slots))
        for key in names:
            mesh.materials.append(mats[key])
        mesh.polygons.foreach_set("material_index", [names.index(key) for key in slots])
        require(not mesh.validate(), "Invalid mesh " + name)
        mesh.update()
        return mesh

    return box, prism, finish


def place(group, mesh, name, xyz=(0, 0, 0), angle=0):
    obj = bpy.data.objects.new(name, mesh)
    group.objects.link(obj)
    obj.location, obj.rotation_euler.z = xyz, angle
    return obj


def palette(spec):
    materials = {}
    for key, item in spec.items():
        m = bpy.data.materials.new(key)
        if not m.node_tree:
            m.use_nodes = True
        m.diffuse_color = (*item["linear"], 1)
        shader = m.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = m.diffuse_color
        shader.inputs["Roughness"].default_value = item["roughness"]
        shader.inputs["Metallic"].default_value = item["metallic"]
        nodes, links = m.node_tree.nodes, m.node_tree.links
        if key == "glass":
            # Linked modules still pick up subtly different reflections at each placement.
            info = nodes.new("ShaderNodeObjectInfo")
            tint = nodes.new("ShaderNodeValToRGB")
            for element, factor in zip(tint.color_ramp.elements, (0.4, 2.25)):
                element.color = (*[min(1, v * factor) for v in item["linear"]], 1)
            links.new(info.outputs["Random"], tint.inputs["Fac"])
            links.new(tint.outputs[0], shader.inputs["Base Color"])
            shader.inputs["Coat Weight"].default_value = 0.46
        if key in ("stone", "plaster", "pavement", "road"):
            noise = nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = 6
            noise.inputs["Detail"].default_value = 4
            links.new(nodes.new("ShaderNodeNewGeometry").outputs["Position"], noise.inputs["Vector"])
            bump = nodes.new("ShaderNodeBump")
            bump.inputs["Distance"].default_value = 0.014
            bump.inputs["Strength"].default_value = 0.24
            links.new(noise.outputs["Fac"], bump.inputs["Height"])
            links.new(bump.outputs["Normal"], shader.inputs["Normal"])
        m["evidence"] = item["basis"]["status"]
        materials[key] = m
    return materials


def sash(box, x, w, base, h, divisions, shop=False):
    frame = "paint" if shop else "stone"
    bar = min(0.08, w * 0.055)
    box(x, -0.055, base, w, 0.12, h, "shade")
    for k in range(divisions):
        cx = x + w * ((k + 0.5) / divisions - 0.5)
        pane = w / divisions
        box(cx, -0.122, base + 0.045, pane - 0.05, 0.032, h - 0.09, "glass")
        if shop:
            box(cx, -0.146, base + 0.07, pane - 0.09, 0.03, h * 0.085, "paint")
            box(cx, -0.17, base + h * 0.73, pane, 0.095, 0.08, "letter")
            box(cx, -0.17, base + h * 0.79, pane, 0.095, 0.028, "letter")
            for j in range(4):
                box(
                    cx + pane * (j - 1.5) * 0.16,
                    -0.17,
                    base + h * 0.11,
                    0.08,
                    0.04,
                    0.16 + 0.075 * (j % 3),
                    "linen",
                )
        else:
            box(cx, -0.144, base + h * 0.70, pane, 0.04, 0.05, frame)
            box(cx, -0.147, base + h * 0.13, 0.03, 0.04, h * 0.85, frame)
            box(cx, -0.147, base + h * 0.36, pane, 0.045, 0.034, frame)
    for j in range(divisions + 1):
        box(x + w * (j / divisions - 0.5), -0.164, base, bar, 0.11, h, frame)
    for z in (base - 0.085, base + h):
        box(x, -0.125, z, w + 0.22, 0.32, 0.095, frame)


def display(box, width, h, door=False):
    # Stone side posts frame a recessed glass door or a shallow merchandising case.
    mid, glass = width / 2, width - 0.34
    box(mid, -0.035, 0, width, 0.09, h - 0.19, "plaster")
    box(mid, -0.11, 0.025, glass, 0.10, h - 0.46, "shade")
    for x in (0.09, width - 0.09):
        box(x, -0.11, 0, 0.16, 0.22, h - 0.21, "stone")
        box(x, -0.13, 0.01, 0.19, 0.25, 0.54, "tile")
        box(x, -0.15, 0.52, 0.2, 0.24, 0.085, "plaster")
    if door:
        for side in (-1, 1):
            x = mid + side * glass * 0.25
            box(x, -0.18, 0.18, glass / 2 - 0.07, 0.04, h - 0.96, "glass")
            box(mid + side * 0.08, -0.242, 0.98, 0.035, 0.07, 0.51, "letter")
            box(x, -0.212, 0.15, glass / 2 - 0.03, 0.055, 0.23, "paint")
        box(mid, -0.14, 0, glass + 0.05, 0.54, 0.08, "stone")
        box(mid, -0.23, 0.08, 0.048, 0.055, h - 0.63, "paint")
    else:
        box(mid, -0.16, 0.1, glass, 0.14, 0.52, "stone")
        box(mid, -0.16, 0.66, glass, 0.044, h - 1.45, "glass")
        for j in (1, 2):
            box(0.17 + j * glass / 3, -0.23, 0.5, 0.04, 0.093, h - 0.98, "paint")
        for k in range(2):
            level = 0.67 + k * 0.48
            box(mid, -0.229, level - 0.065, glass, 0.19, 0.065, "linen")
            for j in range(9):
                x = 0.17 + glass * (j + 0.5) / 9
                height = 0.105 + 0.053 * ((j + 2 * k) % 4)
                box(x, -0.24, level, 0.097, 0.088, height, ["letter", "tile", "linen"][(j + k) % 3])
                box(x, -0.24, level + height, 0.047, 0.045, 0.052, "metal")
    for z in (h - 0.83, h - 0.56):
        box(mid, -0.205, z, glass, 0.12, 0.047, "letter")
    box(mid, -0.76, h - 0.20, width, 1.6, 0.16, "plaster")
    box(mid, -1.56, h - 0.19, width, 0.075, 0.1, "stone")


def module(mats, key, spec):
    box, _, finish = blocks()
    w, h, kind = spec["width"], spec["height"], spec["kind"]
    require(kind in {"display", "door", "balcony", "sash"}, "Supply geometry for " + kind)
    shop, balcony = kind in ("display", "door"), kind == "balcony"
    if shop:
        display(box, w, h, kind == "door")
    else:
        win = min(w * 0.56, 1.93)
        z0 = 0.2 if balcony else 0.78
        sash(box, w / 2, win, z0, h - z0 - 0.49, 3)
        for x in (w / 2 - win / 2 - 0.105, w / 2 + win / 2 + 0.105):
            box(x, -0.103, z0, 0.12, 0.19, h - z0 - 0.35, "plaster")
        box(w / 2, -0.17, h - 0.43, win + 0.5, 0.35, 0.095, "stone")
        box(w / 2, -0.14, h - 0.335, win + 0.36, 0.29, 0.07, "plaster")
        box(0.03, -0.05, 0, 0.16, 0.16, h, "stone")
        if balcony:
            for j in range(1, 8):
                box(0.04, -0.105, j * h / 8, 0.26, 0.19, h / 8 - 0.028, "plaster")
            span = min(w - 0.22, win + 0.69)
            box(w / 2, -0.42, 0, span, 0.94, 0.15, "stone")
            box(w / 2, -0.45, 0.12, span + 0.06, 0.99, 0.065, "plaster")
            for z in (0.25, 0.46, 1, 1.12):
                box(w / 2, -0.88, z, span, 0.044, 0.036, "metal")
                for sign in (-1, 1):
                    box((w + sign * span) / 2, -0.45, z, 0.035, 0.89, 0.036, "metal")
            for j in range(17):
                x = w / 2 + span * (j / 16 - 0.5)
                box(x, -0.88, 0.18, 0.025, 0.027, 0.95, "metal")
                if j % 2:
                    box(x, -0.88, 0.65, 0.06, 0.06, 0.09, "letter")
            for x in ((w - span) / 2, (w + span) / 2):
                for j in range(1, 6):
                    box(x, -0.135 * j, 0.18, 0.025, 0.027, 0.95, "metal")
        else:
            for j in range(3):
                box(w / 2, -0.075, 0.29 + 0.108 * j, win * 0.82, 0.13, 0.064, "stone")
    return finish(key, mats)


def construct(b, kit, mats, group):
    r = b["radius"]
    w, d, h = b["size"]
    levels = b["levels"]
    angles = [math.pi * (i / 24 - 1) / 2 for i in range(25)]

    # From the side tangent (angle -90) to the front tangent (0).
    def arc(radius, a):
        return (r + radius * math.sin(a), r - radius * math.cos(a))

    perimeter = (
        [arc(r, a) for a in angles]
        + [(x, 0) for x in b["runs"]["front"][1:]]
        + [(w, d)]
        + [(0, y) for y in b["runs"]["side"][:0:-1]]
    )
    _, prism, finish = blocks()
    for lo, hi in zip(levels, levels[1:]):
        prism(perimeter, lo, hi, "plaster")
    wall = place(group, finish("Masonry", mats), "Survey envelope")
    types = {key: module(mats, key, v) for key, v in kit["types"].items()}
    for rec in kit["instances"]:
        side = rec["face"] == "side"
        s, z = rec["start"], rec["z"]
        if side:
            s += kit["types"][rec["type"]]["width"]
        place(
            group,
            types[rec["type"]],
            rec["type"],
            (0, s, z) if side else (s, 0, z),
            -math.pi / 2 if side else 0,
        )
    box, prism, finish = blocks()

    def sweep(z, bottom, top, height, material):
        outline = [arc(r + top, a) for a in angles] + [arc(r + bottom, a) for a in reversed(angles)]
        prism(outline, z, z + height, material)

    for i, (z, high) in enumerate(zip(levels, levels[1:])):
        rise = high - z
        for j in range(5):
            theta = (j + 0.5) * math.pi / 10 - math.pi / 2
            x, y = arc(r - 0.02, theta)

            def turn(u, v, level, width, dep, thick, mat):
                box(
                    x + u * math.cos(theta) - v * math.sin(theta),
                    y + u * math.sin(theta) + v * math.cos(theta),
                    z + level,
                    width,
                    dep,
                    thick,
                    mat,
                    theta,
                )

            sash(turn, 0, 2 * r * math.tan(math.pi / 20) - 0.06, 0.28, rise - 0.78, 1, i == 0)
        if i in (1, 3):
            sweep(z, -0.04, 0.94, 0.18, "stone")
            for extra in (0.24, 0.45, 1.04, 1.13):
                sweep(z + extra, 0.85, 0.90, 0.036, "metal")
            for a in angles:
                box(*arc(r + 0.88, a), z + 0.17, 0.025, 0.035, 0.99, "metal", a)
        if i == 0:
            sweep(high - 0.20, -0.04, 1.58, 0.16, "stone")
            sweep(high - 0.19, 1.52, 1.59, 0.12, "paint")
        for dz, width, thick, paint in [(-0.21, 0.19, 0.14, "stone"), (-0.07, 0.28, 0.10, "plaster")]:
            sweep(high + dz, -0.02, width, thick, paint)
            box((w + r) / 2, -width / 2, high + dz, w - r, width, thick, paint)
            box(-width / 2, (d + r) / 2, high + dz, width, d - r, thick, paint)
    for j in range(3):
        a = 0.16 + j * 0.12
        sweep(h + j * 0.15, -0.1, a, 0.15, "stone")
        box((w + r) / 2, 0, h + j * 0.15, w - r, 2 * a, 0.15, "stone")
        box(0, (d + r) / 2, h + j * 0.15, 2 * a, d - r, 0.15, "stone")
    box(w / 2 + r / 2, d / 2, h, w - r, d, 0.07, "stone")
    place(group, finish("Curved bays and string courses", mats), "Curved bays and string courses")
    end = b["runs"]["front"][b["sign_bays"]]
    box, _, finish = blocks()
    box((r + end) / 2, -1.46, levels[1] - 0.07, end - r + 0.16, 0.155, 0.87, "paint")
    for dz in (-0.028, 0.717):
        box((r + end) / 2, -1.55, levels[1] + dz, end - r + 0.08, 0.02, 0.028, "letter")
    place(group, finish("Sign backing", mats), "Sign backing")
    font = bpy.data.curves.new("Shop letters", "FONT")
    font.body, font.align_x, font.extrude = b["sign"], "CENTER", 0.028
    font.materials.append(mats["linen"])
    obj = place(group, font, "Shop sign", ((r + end) / 2, -1.565, levels[1] + 0.103))
    obj.rotation_euler.x = math.pi / 2
    bpy.context.view_layer.update()
    obj.scale = (min((end - r - 0.36) / max(0.1, obj.dimensions.x), 0.78),) * 3
    return wall


def surroundings(b, mats, group):
    box, prism, finish = blocks()
    x, _, _ = b["size"]
    box(30, 0, -0.41, 220, 160, 0.24, "road")
    box(47, 23.5, -0.16, 99, 53, 0.155, "pavement")
    for i in range(-2, 83):
        box(i + 0.5, -2.98, -0.16, 0.981, 0.22, 0.175, "stone")
        box(i, -1.42, -0.005, 0.012, 2.86, 0.004, "road")
    for y in (-8, -9.44):
        box(34, y, -0.17, 156, 0.16, 0.014, "metal")
        box(34, y - 0.015, -0.16, 156, 0.06, 0.012, "stone")
    for i in range(-4, 52):
        box(-2.46, i + 0.5, -0.16, 0.22, 0.98, 0.165, "stone")
    for pos in (1.95, 31, 55):
        for z, w, height in [
            (0, 0.33, 0.16),
            (0.16, 0.24, 0.76),
            (0.92, 0.2, 0.15),
            (1.07, 0.11, 4.9),
            (5.97, 0.22, 0.18),
        ]:
            box(pos, -2.55, z, w, w, height, "metal")
        box(pos, -3.18, 5.79, 0.065, 1.38, 0.07, "metal")
        box(pos, -3.85, 5.59, 0.38, 0.4, 0.24, "linen")
        box(pos, -3.85, 5.79, 0.55, 0.55, 0.08, "metal")
    place(group, finish("Public way", mats), "Public way")
    for k, block in enumerate(b.get("context", [])):
        box, _, finish = blocks()
        size, n = block["width"], block["stories"]
        require(size > 5 and 1 <= n <= 60, "Invalid context block")
        center = x + size / 2
        back = 0.5 + (k % 2) * 0.38
        cladding = "plaster" if k % 2 else "stone"
        box(center, 9 + back, 0, size, 18, 4 + n * 3, cladding)
        box(center, -0.53, 3.72, size, 2.6, 0.22, "linen")
        for j in range(5):
            mid = x + (j + 0.5) * size / 5
            box(mid, 0.22, 0.02, size / 5 - 0.32, 1.1, 3.7, "shade" if j % 2 else "glass")
            box(mid - size / 10, 0.05, 0, 0.25, 1.24, 3.7, "stone")
        for i in range(n):
            z = 4 + 3 * i
            for sign in (-1, 1):
                mid = center + sign * size * 0.36
                box(mid, back - 0.1, z + 0.76, size * 0.205, 0.33, 1.65, "glass")
                box(mid, back - 0.32, z + 0.64, size * 0.215, 0.56, 0.13, "linen")
                for j in (-1, 0, 1):
                    box(mid + j * size * 0.05, back - 0.3, z + 0.75, 0.053, 0.12, 1.64, "stone")
            for j in range(7):
                a = (j - 3) * 0.158 if k % 2 == 0 else 0
                mid = center + (j - 3) * size * 0.061
                y = back - 0.82 - (0.55 * math.cos((j - 3) * 0.51) if k % 2 == 0 else 0)
                width = size * 0.064
                box(mid, y + 0.53, z, width, 1.71, 3, "plaster", a)
                box(mid, y - 0.37, z + 0.78, width, 0.14, 1.86, "glass", a)
                box(mid, y - 0.475, z + 0.77, 0.052, 0.066, 1.88, "linen", a)
                box(mid, y - 0.47, z + 2.02, width, 0.062, 0.049, "linen", a)
                box(mid, y - 0.35, z + 0.62, width, 0.48, 0.14, "linen", a)
            for sign in (-1, 1):
                box(center + sign * size * 0.224, back - 0.23, z, 0.21, 0.82, 3, "linen")
            if k % 2:
                box(center, back - 1.14, z, size * 0.56, 1.8, 0.21, "linen")
                box(center, back - 1.99, z + 0.2, size * 0.56, 0.16, 0.7, "plaster")
        place(group, finish(f"Context {k}", mats), f"Context {k} • speculative")
        x += size
    if b.get("context"):
        box, _, finish = blocks()
        for i in range(10):
            box(x + 8 + i * 16, 12, 0, 16, 22, 22 + (i * 11) % 15, "plaster")
        # Secondary street behind the return. These simple masses stay in the context collection.
        for i in range(6):
            y = b["size"][1] + 6 + i * 12
            height = 13 + (i * 7) % 14
            box(10, y, 0, 19.8, 12, height, "stone" if i % 2 else "plaster")
            for j in range(int(height // 3) - 1):
                for shift in (-4, -1.35, 1.35, 4):
                    box(0.036, y + shift, 0.97 + 3 * j, 0.15, 1.55, 1.74, "glass")
                    box(0, y + shift, 0.9 + 3 * j, 0.32, 1.72, 0.12, "plaster")
        place(group, finish("Distant masses", mats), "Distant masses • speculative")


def setup(scene, c):
    width, height = c["photo"]["size_px"]
    cx, cy = c["principal_px"]
    cam = bpy.data.cameras.new("Photo")
    cam.type, cam.sensor_fit, cam.sensor_width = "PERSP", "HORIZONTAL", 36
    cam.lens = 36 * c["focal_px"] / width
    cam.shift_x, cam.shift_y = (0.5 - cx / width), (cy - height / 2) / width
    obj = place(scene.collection, cam, "Photo", c["eye_m"])
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = Matrix(c["axes"]).to_quaternion()
    scene.camera = obj
    scene.render.resolution_x, scene.render.resolution_y = width, height
    hero = bpy.data.cameras.new("Corner")
    hero.lens = 40
    view = place(scene.collection, hero, "Corner", (-28, -34, 6.8))
    view.rotation_euler = (Vector((7.6, 5, 10.1)) - view.location).to_track_quat("-Z", "Y").to_euler()
    for i, (name, power, v) in enumerate(
        [("Sun", 5.2, (0.67, 0.55, -1.05)), ("Bounce", 1.0, (-0.6, -0.2, -0.5))]
    ):
        light = bpy.data.lights.new(name, "SUN")
        light.energy, light.angle = power, 0.075 if i == 0 else 0.6
        light.color = (1, 0.87, 0.68) if i == 0 else (0.58, 0.71, 1)
        lamp = place(scene.collection, light, name)
        lamp.rotation_euler = Vector(v).to_track_quat("-Z", "Y").to_euler()
    scene.world = bpy.data.worlds.new("Maritime daylight")
    if not scene.world.node_tree:
        scene.world.use_nodes = True
    world = scene.world.node_tree
    bg = world.nodes.get("Background")
    bg.inputs[0].default_value = (0.57, 0.76, 1, 1)
    bg.inputs[1].default_value = 0.88
    sky = world.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "HOSEK_WILKIE"
    sky.sun_direction = (0.35, -0.6, 0.68)
    sky.turbidity = 3.6
    # Keep the physical sky visible to camera rays while using a soft studio fill.
    mix = world.nodes.new("ShaderNodeMixRGB")
    mix.inputs[1].default_value = (0.50, 0.68, 0.88, 1)
    world.links.new(world.nodes.new("ShaderNodeLightPath").outputs["Is Camera Ray"], mix.inputs[0])
    world.links.new(sky.outputs["Color"], mix.inputs[2])
    world.links.new(mix.outputs["Color"], bg.inputs[0])
    scene.render.engine = "CYCLES"
    scene.cycles.samples, scene.cycles.use_denoising = 12, True
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    # Keep the local project path out of published PNG metadata.
    scene.render.use_stamp_filename = False
    scene.render.filepath = "//view-"
    for area in bpy.context.screen.areas if bpy.context.screen else ():
        if area.type == "VIEW_3D":
            area.spaces.active.region_3d.view_perspective = "CAMERA"
            area.spaces.active.shading.color_type = "MATERIAL"


def run(args):
    require(bpy.app.background and not bpy.data.filepath, "Start a fresh Blender CLI process")
    b, kit, finishes, c = map(read, (args.blueprint, args.kit, args.materials, args.camera))
    require(digest(args.blueprint) == kit["blueprint_sha256"] == c["blueprint_sha256"], "Stale drawing")
    require(finishes["evidence_sha256"] == b["evidence_sha256"], "Stale finish schedule")
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1
    scene["grid_origin"] = b["site"]["origin"]
    scene["crs"] = b["site"]["crs"]
    scene["axis_east_north"] = b["site"]["axes"][0]
    for name in ("Corner study", "Street and conjectural context"):
        scene.collection.children.link(bpy.data.collections.new(name))
    mats = palette(finishes["finishes"])
    wall = construct(b, kit, mats, bpy.data.collections["Corner study"])
    surroundings(b, mats, bpy.data.collections["Street and conjectural context"])
    setup(scene, c)
    # Record the actual mesh indices once. Reopening must recover the same landmarks.
    anchors = {}
    for key, p in b["anchors"].items():
        v = min(wall.data.vertices, key=lambda v: (v.co - Vector(p)).length)
        require((v.co - Vector(p)).length < 0.0001, "Missing wall joint " + key)
        anchors[key] = v.index
    master = out / "Corner.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master), compress=True, copy=True)
    bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    wall = scene.objects["Survey envelope"]
    width, height = c["photo"]["size_px"]
    require([scene.render.resolution_x, scene.render.resolution_y] == [width, height], "Changed frame")
    projected = {}
    for key, i in anchors.items():
        p = wall.matrix_world @ wall.data.vertices[i].co
        require((p - Vector(b["anchors"][key])).length < 0.0001, "Geometry drift " + key)
        uv = world_to_camera_view(scene, scene.camera, p)
        projected[key] = [uv.x * width, (1 - uv.y) * height, uv.z]
    images = {}
    for name, camera, x, y in (("matched", "Photo", width, height), ("corner", "Corner", 1200, 920)):
        scene.camera = scene.objects[camera]
        scene.render.resolution_x, scene.render.resolution_y = x, y
        path = out / (name + ".png")
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        image = bpy.data.images.load(str(path), check_existing=False)
        require(tuple(image.size) == (x, y), "Wrong render size")
        images[name] = digest(path)
    save(
        out / "measurement.json",
        dict(
            blender=bpy.app.version_string,
            master_sha256=digest(master),
            camera_sha256=digest(args.camera),
            kit_sha256=digest(args.kit),
            materials_sha256=digest(args.materials),
            images=images,
            projected=projected,
            modules=len(kit["types"]),
            instances=len(kit["instances"]),
            wall_size_m=list(wall.dimensions),
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blueprint", type=Path)
    parser.add_argument("kit", type=Path)
    parser.add_argument("materials", type=Path)
    parser.add_argument("camera", type=Path)
    parser.add_argument("output", type=Path)
    run(parser.parse_args(sys.argv[sys.argv.index("--") + 1 :]))
