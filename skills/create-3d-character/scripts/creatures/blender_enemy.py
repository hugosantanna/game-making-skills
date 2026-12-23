"""Build an original, rigged monster prototype from a JSON enemy spec.

    blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
        -P blender_enemy.py -- SPEC.json NEW.blend [--render NEW.png]

Existing outputs are never replaced. The blend is reopened and checked before it
is delivered. Exit codes: 0 delivered, 1 internal failure, 2 bad input or output.
"""
import argparse
import json
import math
import os
import random
import re
import shutil
import sys
import tempfile
import unicodedata

sys.dont_write_bytecode = True      # leave no __pycache__ in the skill folder
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

BODIES = ("stalker", "brute", "skitter")
WEAK_POINTS = ("throat", "back", "chest")
MAX_SPEC_BYTES = 1_000_000
MAX_ATTACKS = 16


class InputError(Exception):
    """A problem the caller can fix."""


# --------------------------------------------------------------------------- input
def _number(value, label, low, high, exclusive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InputError(f"{label} must be a number")
    if not (low < value <= high if exclusive else low <= value <= high):      # also rejects NaN
        raise InputError(f"{label} must be {'greater than' if exclusive else 'at least'} {low} and at most {high}")
    return float(value)


def _text(value, label, limit):
    if not isinstance(value, str) or not value.strip():
        raise InputError(f"{label} must be a non-empty string")
    value = value.strip()
    if len(value) > limit or any(unicodedata.category(c) in ("Cc", "Cs") for c in value):
        raise InputError(f"{label} must be at most {limit} printable characters")
    return value


def _choice(value, label, options):
    if not isinstance(value, str) or value not in options:
        raise InputError(f"{label} must be one of: {', '.join(options)}")
    return value


def load_spec(path):
    try:
        with open(path, "rb") as handle:
            raw = handle.read(MAX_SPEC_BYTES + 1)
    except OSError as error:
        raise InputError(f"cannot read the spec: {error.strerror or error}") from None
    if len(raw) > MAX_SPEC_BYTES:
        raise InputError("the spec is larger than 1 MB")

    def unique(pairs):
        out = dict(pairs)
        if len(out) != len(pairs):
            raise InputError("the spec repeats a key within one object")
        return out
    try:
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
    except (ValueError, RecursionError) as error:
        raise InputError(f"the spec is not valid UTF-8 JSON: {error}") from None
    if not isinstance(data, dict):
        raise InputError("the spec must be a JSON object")
    required = ("version", "name", "seed", "body", "height_m", "palette", "weak_point", "attacks")
    missing = [key for key in required if key not in data]
    if missing:
        raise InputError(f"the spec is missing: {', '.join(missing)}")
    if type(data["version"]) is not int or data["version"] != 1:
        raise InputError("version must be 1")
    if type(data["seed"]) is not int or abs(data["seed"]) > 2 ** 63:
        raise InputError("seed must be a 64-bit integer")
    rate = data.get("frame_rate", 60)
    if type(rate) is not int or not 12 <= rate <= 240:
        raise InputError("frame_rate must be an integer from 12 to 240")
    palette = data["palette"]
    if (not isinstance(palette, list) or len(palette) != 3
            or not all(isinstance(c, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", c) for c in palette)):
        raise InputError("palette must be exactly three #RRGGBB strings: hide, plate, tell")
    attacks = data["attacks"]
    if not isinstance(attacks, list) or not 1 <= len(attacks) <= MAX_ATTACKS:
        raise InputError(f"attacks must be a list of 1 to {MAX_ATTACKS} objects")
    clean, seen = [], set()
    for i, attack in enumerate(attacks):
        label = f"attacks[{i}]"
        if not isinstance(attack, dict):
            raise InputError(f"{label} must be an object")
        gone = [k for k in ("id", "windup_s", "active_s", "recovery_s", "reach_m") if k not in attack]
        if gone:
            raise InputError(f"{label} is missing: {', '.join(gone)}")
        ident = _text(attack["id"], f"{label}.id", 64)
        if ident in seen:
            raise InputError(f"{label}.id repeats {ident!r}")
        seen.add(ident)
        clean.append(dict(id=ident, arc_deg=_number(attack.get("arc_deg",80), f"{label}.arc_deg", 1, 360),
                          reach_m=_number(attack["reach_m"], f"{label}.reach_m", 0, 1000, True),
                          **{k: _number(attack[k], f"{label}.{k}", 0, 30, True) for k in ("windup_s", "active_s", "recovery_s")}))
    return dict(version=1, name=_text(data["name"], "name", 80), seed=data["seed"], frame_rate=rate, body=_choice(data["body"], "body", BODIES),
                height_m=_number(data["height_m"], "height_m", .1, 50), palette=[c.upper() for c in palette],
                weak_point=_choice(data["weak_point"], "weak_point", WEAK_POINTS), attacks=clean)


def check_output(path, suffix):
    path = os.path.abspath(path)
    if not path.lower().endswith(suffix):
        raise InputError(f"output must end in {suffix}: {path}")
    if os.path.lexists(path):
        raise InputError(f"refusing to replace an existing file: {path}")
    if not os.path.isdir(os.path.dirname(path)):
        raise InputError(f"output folder does not exist: {os.path.dirname(path)}")
    return path


def deliver(pairs):
    """Copy finished files to new paths; roll back if any of them cannot be created."""
    made = []
    try:
        for source, target in pairs:
            try:
                out = open(target, "xb")
            except FileExistsError:
                raise InputError(f"refusing to replace an existing file: {target}") from None
            made.append(target)
            with out, open(source, "rb") as src:
                shutil.copyfileobj(src, out)
    except BaseException:
        for target in made:
            os.unlink(target)
        raise


def slugify(name):
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return "".join(w[0].upper() + w[1:] for w in re.findall(r"[A-Za-z0-9]+", plain))[:32] or "Enemy"


# --------------------------------------------------------------------------- scene
def linear(hex_color):
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in channels]


def make_materials(slug, palette, height, rig):
    import bpy
    hide, plate, tell = (linear(c) for c in palette)

    def blend(a, b, f):
        return [x * (1 - f) + y * f for x, y in zip(a, b)]
    recipes = {   # base colour, roughness, mottling, bump, noise scale per creature height
        "hide": (hide, .62, .42, .30, 26), "plate": (plate, .50, .30, .16, 15),
        "claw": (blend(plate, [.012, .010, .010], .72), .28, .35, .10, 18),
        "dark": (blend(hide, [.004, .003, .004], .92), .55, 0, 0, 1)}
    out = {}
    for key, (color, rough, mottle, bump, scale) in recipes.items():
        mat = out[key] = bpy.data.materials.new(f"{slug}_{key.capitalize()}")
        mat.diffuse_color = (*color, 1)
        tree = mat.node_tree
        shader = tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = (*color, 1)
        shader.inputs["Roughness"].default_value = rough
        if not mottle:
            continue
        coords = tree.nodes.new("ShaderNodeTexCoord")
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = scale / height
        noise.inputs["Detail"].default_value = 5
        ramp = tree.nodes.new("ShaderNodeMapRange")
        ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = .32, .68
        ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = 1 - mottle * .8, 1 + mottle * .7
        tone = tree.nodes.new("ShaderNodeVertexColor")
        tone.layer_name = "Tone"
        shade = tree.nodes.new("ShaderNodeVectorMath")
        shade.operation = "SCALE"
        tint = tree.nodes.new("ShaderNodeVectorMath")
        tint.operation = "MULTIPLY"
        tint.inputs[1].default_value = color
        bumps = tree.nodes.new("ShaderNodeBump")
        bumps.inputs["Strength"].default_value = bump
        bumps.inputs["Distance"].default_value = height * .012
        link = tree.links.new
        link(coords.outputs["Object"], noise.inputs["Vector"])
        link(noise.outputs[0], ramp.inputs["Value"])
        link(tone.outputs["Color"], tint.inputs[0])
        link(tint.outputs[0], shade.inputs[0])
        link(ramp.outputs[0], shade.inputs["Scale"])
        link(shade.outputs[0], shader.inputs["Base Color"])
        link(noise.outputs[0], bumps.inputs["Height"])
        link(bumps.outputs[0], shader.inputs["Normal"])
        for i, node in enumerate((coords, noise, ramp, tone, tint, shade, bumps)):
            node.location = (-1300 + 180 * i, 0 if i % 2 else -260)

    mat = out["tell"] = bpy.data.materials.new(f"{slug}_Tell")
    mat.diffuse_color = (*tell, 1)
    tree = mat.node_tree
    shader = tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*tell, 1)
    shader.inputs["Roughness"].default_value = .25
    shader.inputs["Emission Color"].default_value = (*tell, 1)
    value = tree.nodes.new("ShaderNodeValue")
    value.name = value.label = "Tell"
    glow = tree.nodes.new("ShaderNodeMath")
    glow.operation, glow.label = "MULTIPLY_ADD", "Glow"
    glow.inputs[1].default_value, glow.inputs[2].default_value = 6.0, 1.0
    # Bright centre, deeper rim: the core reads as a lit volume, not a flat disc.
    facing = tree.nodes.new("ShaderNodeLayerWeight")
    facing.inputs["Blend"].default_value = .35
    core = tree.nodes.new("ShaderNodeMapRange")
    core.inputs["To Min"].default_value, core.inputs["To Max"].default_value = 1.0, .12
    power = tree.nodes.new("ShaderNodeMath")
    power.operation = "MULTIPLY"
    tree.links.new(value.outputs[0], glow.inputs[0])
    tree.links.new(facing.outputs["Facing"], core.inputs["Value"])
    tree.links.new(glow.outputs[0], power.inputs[0])
    tree.links.new(core.outputs[0], power.inputs[1])
    tree.links.new(power.outputs[0], shader.inputs["Emission Strength"])
    for node, x, y in ((value, -700, -300), (glow, -500, -300), (facing, -700, -520), (core, -500, -520), (power, -250, -380)):
        node.location = (x, y)
    # A plain property driver: needs no Python, so it works with auto-run disabled.
    driver = value.outputs[0].driver_add("default_value").driver
    driver.type = "AVERAGE"
    var = driver.variables.new()
    var.targets[0].id = rig
    var.targets[0].data_path = 'pose.bones["root"]["tell"]'
    return out


def make_mesh(name, verts, faces, material, tones=None, sharp=None):
    import bmesh
    import bpy
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for face in bm.faces:
        face.smooth = True
    if sharp:
        for edge in bm.edges:
            edge.smooth = edge.calc_face_angle(0) < sharp
    bm.to_mesh(mesh)
    bm.free()
    layer = mesh.color_attributes.new("Tone", "FLOAT_COLOR", "POINT")
    if tones is None:
        layer.data.foreach_set("color", [1.0] * (4 * len(mesh.vertices)))
    else:
        layer.data.foreach_set("color", tones)
    mesh.materials.append(material)
    if mesh.validate():
        raise RuntimeError(f"{name} has invalid geometry")
    return mesh


def build(spec):
    import bpy
    import numpy as np
    from mathutils import Vector, noise

    import enemy_rig
    from enemy_mesh import Body
    from enemy_mesh_families import FAMILIES

    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    bpy.data.batch_remove([*bpy.data.collections, *bpy.data.meshes, *bpy.data.materials, *bpy.data.cameras, *bpy.data.lights])
    scene = bpy.context.scene
    scene.unit_settings.system, scene.unit_settings.scale_length = "METRIC", 1.0
    slug, height = slugify(spec["name"]), spec["height_m"]
    scene.name = slug
    tops = {}
    main = bpy.data.collections.new(slug)
    scene.collection.children.link(main)
    for key in ("Anatomy", "Rig", "Guides"):
        tops[key] = bpy.data.collections.new(f"{slug}_{key}")
        main.children.link(tops[key])

    # Blender seeds vector noise from the clock independently of Python's RNG.
    # A zero seed also requests the clock, so always use a nonzero 31-bit value.
    noise.seed_set(spec["seed"] % 2147483647 or 1)
    body = Body(random.Random(f"{spec['body']}:{spec['seed']}"))
    bones, ik = FAMILIES[spec["body"]](body, spec["weak_point"])

    # Every foot touches down at z = 0, so one uniform scale gives the exact height.
    body.settle([foot for _, foot in ik])
    skin, faces, table, names = body.skin
    top = max(skin[:, 2].max(), max(v.z for p in body.rigid for v in p["verts"]))
    unit = height / float(top)
    bones = [(n, h * unit, t * unit, parent, deform) for n, h, t, parent, deform in bones]
    rig = enemy_rig.build_armature(f"{slug}_Rig", bones, ik, tops["Rig"])
    rig["enemy_name"], rig["enemy_body"], rig["enemy_seed"] = spec["name"], spec["body"], str(spec["seed"])
    rig["enemy_height_m"], rig["enemy_weak_point"] = height, spec["weak_point"]
    mats = make_materials(slug, spec["palette"], height, rig)

    def attach(ob):
        tops["Anatomy"].objects.link(ob)
        ob.parent = rig
        ob.modifiers.new("Rig", "ARMATURE").object = rig

    # Skin: darker along the back, lighter below, seeded banding on the upper side.
    mesh = make_mesh(f"{slug}_Skin", (skin * unit).tolist(), faces, mats["hide"])
    normals = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("normal", normals)
    nz = normals.reshape(-1, 3)[:, 2]
    phase = body.rng.uniform(0, 6.28)
    band = np.sin(skin[:, 1] * 21 + np.sin(skin[:, 2] * 9 + phase) * 1.3 + phase)
    tone = 1.02 - .30 * np.clip(nz, 0, 1) + .32 * np.clip(-nz, 0, 1) - .26 * np.clip(band - .25, 0, 1) * np.clip(nz + .55, 0, 1)
    tone *= .70 + .30 * np.clip(skin[:, 2] / (.45 * top), 0, 1)           # feet fall off darker
    mesh.color_attributes["Tone"].data.foreach_set("color", np.column_stack([tone, tone, tone, np.ones_like(tone)]).astype(np.float32).ravel())
    ob = bpy.data.objects.new(mesh.name, mesh)
    for column, bone in enumerate(names):
        group = ob.vertex_groups.new(name=bone)
        weights = table[:, column]
        for index in np.nonzero(weights)[0]:
            group.add([int(index)], float(weights[index]), "REPLACE")
    attach(ob)
    ob["enemy_part"] = "skin"

    for part in body.rigid:
        pivot = sum(part["verts"], Vector()) / len(part["verts"])
        name = f"{slug}_{part['name']}"
        mesh = make_mesh(name, [(v - pivot) * unit for v in part["verts"]], part["faces"], mats[part["mat"]],
                         sharp=math.radians(38) if part["mat"] == "plate" else None)
        ob = bpy.data.objects.new(name, mesh)
        ob.location = pivot * unit
        ob.vertex_groups.new(name=part["bone"]).add(range(len(mesh.vertices)), 1.0, "REPLACE")
        attach(ob)
        ob["enemy_part"], ob["enemy_bone"] = part["name"], part["bone"]

    # Weak-point socket: +Z points out of the body, scale-free, follows its bone.
    weak = body.weak
    socket = bpy.data.objects.new(f"{slug}_WeakPoint_Socket", None)
    tops["Rig"].objects.link(socket)
    socket.empty_display_type, socket.empty_display_size = "SPHERE", weak["radius"] * unit * 1.25
    socket.parent, socket.parent_type, socket.parent_bone = rig, "BONE", weak["bone"]
    bpy.context.view_layer.update()
    place = weak["normal"].to_track_quat("Z", "Y").to_matrix().to_4x4()
    place.translation = weak["point"] * unit
    socket.matrix_world = place
    socket["radius_m"] = weak["radius"] * unit

    info = enemy_rig.animate(rig, slug, spec["body"], spec["attacks"], unit, spec["frame_rate"],
                             lambda on: min(p[:, 2].min() for p in posed_points(slug, on).values()))

    # Ground arcs show the specified reach, measured from the enemy origin.
    for attack, move in zip(info, spec["attacks"]):
        arc = move["arc_deg"]
        radius = attack["reach_m"]
        n = max(8, math.ceil(arc/4))
        points = [Vector((math.sin(a)*radius, -math.cos(a)*radius, 0))
                  for a in (math.radians(arc*(i/n-.5)) for i in range(n+1))]
        mesh = bpy.data.meshes.new(f"{slug}_Reach_{attack['id']}")
        if arc == 360:
            mesh.from_pydata(points[:-1], [(i, (i+1)%n) for i in range(n)], [])
        else:
            mesh.from_pydata([Vector()] + points, [(i, i + 1) for i in range(n+1)] + [(n+1, 0)], [])
        guide = bpy.data.objects.new(mesh.name, mesh)
        tops["Guides"].objects.link(guide)
        guide.hide_render = True
        guide["reach_m"] = radius
        guide["arc_deg"] = arc
        guide["attack_id"] = attack["id"]
    return dict(slug=slug, rig=rig.name, unit=unit, ik=ik, attacks=info,
                weak=dict(location=spec["weak_point"], bone=weak["bone"], radius_m=round(weak["radius"] * unit, 4),
                          normal=[round(c, 3) for c in weak["normal"]]))


# --------------------------------------------------------------------------- checks
def posed_points(slug, bones=None):
    """World-space vertices of every anatomy object, or only the rigid parts on `bones`, as posed now."""
    import bpy
    import numpy as np
    graph = bpy.context.evaluated_depsgraph_get()
    out = {}
    for ob in bpy.data.collections[f"{slug}_Anatomy"].objects:
        if bones and ob.get("enemy_bone") not in bones:
            continue
        mesh = ob.evaluated_get(graph).to_mesh()
        co = np.empty(len(mesh.vertices) * 3, np.float32)
        mesh.vertices.foreach_get("co", co)
        world = np.array(ob.evaluated_get(graph).matrix_world)
        out[ob.name] = co.reshape(-1, 3).astype(float) @ world[:3, :3].T + world[:3, 3]
        ob.evaluated_get(graph).to_mesh_clear()
    return out


def inspect(spec, built):
    """Measure the open file and raise when a promise is broken."""
    import bpy
    import numpy as np
    scene, slug, height = bpy.context.scene, built["slug"], spec["height_m"]
    rig = bpy.data.objects[built["rig"]]
    problems = []
    scene.frame_set(1)
    parts = posed_points(slug)
    cloud = np.vstack(list(parts.values()))
    low, high = cloud.min(0), cloud.max(0)
    if abs(high[2] - low[2] - height) > height * 1e-4 or abs(low[2]) > height * 1e-4:
        problems.append(f"height {high[2] - low[2]:.5f} from {low[2]:.5f}, wanted {height}")
    feet = {}
    for _, foot in built["ik"]:
        touching = sum(int((parts[ob.name][:, 2] < height * 1e-4).sum()) for ob in bpy.data.collections[f"{slug}_Anatomy"].objects
                       if ob.get("enemy_bone") == foot)
        feet[foot] = touching
        if not touching:
            problems.append(f"{foot} does not touch the ground")

    skin = bpy.data.objects[f"{slug}_Skin"]
    index = {g.index: g.name for g in skin.vertex_groups}
    owner = [index[max(v.groups, key=lambda g: g.weight).group] for v in skin.data.vertices]
    attacks = []
    for attack in built["attacks"]:
        start, f = attack["start"], attack["frames"]
        lowest, gap = 0.0, 0.0
        total = f["windup"] + f["active"] + f["recovery"]
        moments = {0, f["windup"], attack["hit"], f["windup"] + f["active"], total} | {round(total * i / 12) for i in range(13)}
        for local in sorted(moments):
            scene.frame_set(start + local)
            posed = posed_points(slug)
            here = min(p[:, 2].min() for p in posed.values())
            if here < lowest:
                lowest, sunk = here, local
            for lower, foot in built["ik"]:
                gap = max(gap, (rig.pose.bones[lower].tail - rig.pose.bones[foot].head).length)
            if local == attack["hit"]:
                chosen = [p for n, p in posed.items() if bpy.data.objects[n].get("enemy_bone") in attack["strikers"]]
                chosen.append(posed[skin.name][[o in attack["strikers"] for o in owner]])
                reach = float(np.linalg.norm(np.vstack(chosen)[:, :2], axis=1).max())
        if lowest < -.02 * height:
            problems.append(f"{attack['id']} sinks {-lowest:.3f} m into the ground at frame {sunk} of the attack")
        if gap > .02 * height:
            problems.append(f"{attack['id']} pulls a foot {gap:.3f} m off its leg")
        attacks.append(dict(id=attack["id"], action=attack["action"], motion=attack["motion"], start_frame=start, frames=f,
                            strike_frame=start + attack["hit"], specified_reach_m=attack["reach_m"], posed_reach_m=round(reach, 3),
                            travel_needed_m=round(max(0, attack["reach_m"] - reach), 3),
                            lowest_point_m=round(float(lowest), 4), worst_foot_gap_m=round(gap, 5)))
    scene.frame_set(1)
    if problems:
        raise RuntimeError("the generated enemy failed its checks: " + "; ".join(problems))
    objects = bpy.data.collections[f"{slug}_Anatomy"].objects
    return dict(name=spec["name"], body=spec["body"], seed=spec["seed"], collection=slug, rig=built["rig"],
                height_m=round(float(high[2] - low[2]), 5), size_m=[round(float(c), 4) for c in high - low],
                ground_contact_vertices=feet, weak_point=built["weak"], fps=scene.render.fps, attacks=attacks,
                parts=len(objects), bones=len(rig.data.bones), triangles=sum(len(p.vertices) - 2 for ob in objects for p in ob.data.polygons))


# --------------------------------------------------------------------------- showcase
def showcase(spec, built, png):
    """Three-quarter camera, lights and seamless floor, kept in their own collection."""
    import bpy
    import numpy as np
    from mathutils import Matrix, Vector
    scene, slug = bpy.context.scene, built["slug"]
    stage = bpy.data.collections.new("Showcase")
    scene.collection.children.link(stage)
    cloud = np.vstack(list(posed_points(slug).values()))
    span = float((cloud.max(0) - cloud.min(0)).max())
    backdrop = (.115, .125, .145)

    # Turn towards the side the weak point faces so that it can be read.
    turn, rise = {"stalker": (48, 11), "brute": (33, 7), "skitter": (33, 24)}[spec["body"]]
    if spec["weak_point"] == "back":
        turn, rise = {"stalker": (52, 26), "brute": (142, 24), "skitter": (36, 34)}[spec["body"]]
    elif spec["body"] == "skitter":
        turn, rise = 24, 7
    a, e = math.radians(turn), math.radians(rise)
    view = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    spin = view.to_track_quat("Z", "Y").to_matrix()
    camera = bpy.data.cameras.new("Showcase_Camera")
    camera.lens, camera.sensor_width = 70, 36
    width, tall = 1400, 1120
    # Fit one fixed lens to the moving silhouette. Each pose contributes only the
    # vertices that can constrain the four sides of the perspective frustum.
    half = camera.sensor_width / 2 / camera.lens
    side = half*tall/width
    limits = np.array([(1/half,0,1),(-1/half,0,1),(0,1/side,1),(0,-1/side,1),
                       (1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)]).T
    rotation = np.array(spin)
    def extrema(points):
        local = points @ rotation
        return local[np.argmax(local @ limits,axis=0)]
    envelopes = [extrema(cloud)]
    poses = {1 + scene.render.fps}
    for attack in built["attacks"]:
        window = attack["frames"]
        strike = window["windup"]
        recoil = strike + window["active"]
        for f in {attack["launch"], round(strike*.75), strike, attack["hit"], recoil, recoil+round(window["recovery"]*.4)}:
            poses.add(attack["start"]+f)
    for frame in sorted(poses):
        scene.frame_set(frame)
        envelopes.append(extrema(np.vstack(list(posed_points(slug).values()))))
    scene.frame_set(1)
    local = np.vstack(envelopes)
    mid = (local.max(0) + local.min(0)) / 2
    dist = 0.0
    for _ in range(4):               # centre and fit under perspective
        flat = local - mid
        dist = float(max((abs(flat[:, 0]) / half + flat[:, 2]).max(), (abs(flat[:, 1]) / (half * tall / width) + flat[:, 2]).max()))
        seen = flat[:, :2] / (dist - flat[:, 2:3])
        mid[:2] += (seen.max(0) + seen.min(0)) / 2 * dist
    dist *= 1.15
    cam = bpy.data.objects.new("Showcase_Camera", camera)
    cam.matrix_world = Matrix.Translation(spin @ Vector((*mid[:2], mid[2] + dist))) @ spin.to_4x4()
    camera.clip_start, camera.clip_end = dist * .01, dist * 100
    stage.objects.link(cam)
    scene.camera = cam

    # Suns are independent of creature size.
    for name, direction, power, color, angle in (
            ("Key", (-.7, .75, 1.0), 4.0, (1, .94, .87), 9), ("Fill", (1.0, .25, .35), .9, (.75, .85, 1), 60),
            ("Rim", (.6, -1.0, .8), 1.7, (.72, .85, 1), 25)):
        # Directions are (right, towards the back is negative, up) relative to the view.
        flat = Vector((view.x, view.y, 0)).normalized()
        side = Vector((-flat.y, flat.x, 0))
        light = bpy.data.lights.new(f"Showcase_{name}", "SUN")
        light.energy, light.color, light.angle = power, color, math.radians(angle)
        lamp = bpy.data.objects.new(light.name, light)
        source = side * direction[0] + flat * direction[1] + Vector((0, 0, direction[2]))
        lamp.rotation_euler = source.to_track_quat("Z", "Y").to_euler()
        lamp.location = source.normalized() * span * 2
        stage.objects.link(lamp)

    # Floor fades into the backdrop, so no horizon line crosses the creature.
    size = dist * 40
    mesh = bpy.data.meshes.new("Showcase_Floor")
    mesh.from_pydata([(-size, -size, 0), (size, -size, 0), (size, size, 0), (-size, size, 0)], [], [(0, 1, 2, 3)])
    floor = bpy.data.objects.new(mesh.name, mesh)
    stage.objects.link(floor)
    mat = bpy.data.materials.new("Showcase_Floor")
    mesh.materials.append(mat)
    tree = mat.node_tree
    shader = tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (.085, .090, .100, 1)
    shader.inputs["Roughness"].default_value = .85
    coords, length = tree.nodes.new("ShaderNodeTexCoord"), tree.nodes.new("ShaderNodeVectorMath")
    length.operation = "LENGTH"
    fade = tree.nodes.new("ShaderNodeMapRange")
    fade.interpolation_type = "SMOOTHSTEP"
    fade.inputs["From Min"].default_value, fade.inputs["From Max"].default_value = span * .7, span * 2.6
    glow, mix = tree.nodes.new("ShaderNodeEmission"), tree.nodes.new("ShaderNodeMixShader")
    glow.inputs["Color"].default_value = (*backdrop, 1)
    link = tree.links.new
    link(coords.outputs["Object"], length.inputs[0])
    link(length.outputs["Value"], fade.inputs["Value"])
    link(fade.outputs[0], mix.inputs[0])
    link(shader.outputs[0], mix.inputs[1])
    link(glow.outputs[0], mix.inputs[2])
    link(mix.outputs[0], tree.nodes["Material Output"].inputs["Surface"])
    world = scene.world or bpy.data.worlds.new("Showcase_World")
    scene.world = world
    world.name = "Showcase_World"
    background = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    background.inputs[0].default_value, background.inputs[1].default_value = (*backdrop, 1), 1.0

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples, scene.cycles.seed = 96, 0
    scene.cycles.use_denoising, scene.cycles.denoiser, scene.cycles.denoising_use_gpu = True, "OPENIMAGEDENOISE", False
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = width, tall, 100
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.render.image_settings.file_format = "PNG"
    if png:
        scene.render.filepath = png
        bpy.ops.render.render(write_still=True)
    scene.render.filepath = "//"


# --------------------------------------------------------------------------- main
def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(prog="blender_enemy.py", description="Build a rigged monster prototype from a JSON spec.")
    parser.add_argument("spec", metavar="SPEC.json")
    parser.add_argument("blend", metavar="NEW.blend")
    parser.add_argument("--render", metavar="NEW.png", help="also render a three-quarter showcase (CPU Cycles)")
    args = parser.parse_args(argv)
    blend = check_output(args.blend, ".blend")
    png = check_output(args.render, ".png") if args.render else None
    spec = load_spec(args.spec)
    try:
        import bpy
    except ImportError:
        raise InputError("run this script with Blender, as shown at the top of the file") from None
    if not bpy.app.background:
        raise InputError("run Blender with -b: this script replaces the open scene")

    work = tempfile.mkdtemp(prefix="blender_enemy_")
    try:
        built = build(spec)
        shot = os.path.join(work, "showcase.png") if png else None
        showcase(spec, built, shot)
        bpy.data.texts.new("enemy_spec.json").write(json.dumps(spec, indent=2, ensure_ascii=False))
        for ob in bpy.context.view_layer.objects:
            ob.select_set(False)
        draft = os.path.join(work, "enemy.blend")
        bpy.ops.wm.save_as_mainfile(filepath=draft, compress=True, check_existing=False)
        bpy.ops.wm.open_mainfile(filepath=draft, use_scripts=False)
        report = inspect(spec, built)
        deliver([(draft, blend)] + ([(shot, png)] if png else []))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("ENEMY_REPORT " + json.dumps(dict(report, blend=blend, render=png)), flush=True)


if __name__ == "__main__":
    try:
        main()
    except InputError as problem:
        print(f"blender_enemy: {problem}", file=sys.stderr, flush=True)
        sys.exit(2)
