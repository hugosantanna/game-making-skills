"""Blender CLI • build an editable head from Google's GNM Head weights, in metres, facing -Y, with named expressions.

Download the weights yourself first, see references/face.md. This script reads arrays only and makes no network calls.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

# Google GNM v4.0, Apache 2.0, revision 8d61589a of huggingface.co/google/gnm-v4
KNOWN = {"92b12b276fa9612c529ff58ff68847691ba31ec3551f498f8f7e32a5dc544229": "GNM Head 4.0, OpenXR expressions"}
REGIONS = [("Skin", ["skin"]), ("Eye.L", ["left_eye", "eye_interiors"]), ("Cornea.L", ["left_eye", "eye_exteriors"]),
           ("Eye.R", ["right_eye", "eye_interiors"]), ("Cornea.R", ["right_eye", "eye_exteriors"]),
           ("Teeth", ["upper_teeth_and_gums"]), ("Teeth", ["lower_teeth_and_gums"]), ("Tongue", ["tongue"])]
SLOTS = ["Skin", "Eye.L", "Cornea.L", "Eye.R", "Cornea.R", "Teeth", "Tongue"]
COLOURS = dict(Skin=(.55, .36, .28), Teeth=(.72, .60, .50), Tongue=(.45, .16, .15))
CLEARANCE = .0005                    # metres kept between a closed lid and the eyeball
BONES = {"neck": "Neck", "head": "Head", "left_eye": "Eye.L", "right_eye": "Eye.R"}


def upright(p):
    """GNM is Y up and faces +Z. Turn it to Z up, facing -Y. The subject's left stays on +X."""
    return np.stack([p[..., 0], -p[..., 2], p[..., 1]], -1)


def coefficients(path, names):
    values = np.zeros(len(names))
    if path:
        given = json.loads(path.read_text(encoding="utf8"))
        unknown = set(given)-set(names)
        if unknown:
            raise ValueError(f"Unknown identity names {sorted(unknown)[:5]}")
        for name, value in given.items():
            values[names.index(name)] = value
        if not np.isfinite(values).all() or np.abs(values).max() > 3:
            raise ValueError("Keep identity values between -3 and 3")
    return values


def material(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    bsdf = tree.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = .45
    if name.startswith("Eye"):
        bsdf.inputs["Roughness"].default_value = .2
        node = tree.nodes.new("ShaderNodeVertexColor")
        node.layer_name = "Eye paint"
        tree.links.new(node.outputs["Color"], bsdf.inputs["Base Color"])
    elif name.startswith("Cornea"):
        bsdf.inputs["Roughness"].default_value = .02
        bsdf.inputs["Transmission Weight"].default_value = 1
        bsdf.inputs["IOR"].default_value = 1.376
    else:
        bsdf.inputs["Base Color"].default_value = (*COLOURS[name], 1)
    return mat


def clear_lids(p, offset, eyeball, quads, skin):
    """Lift a closed lid that a changed face shape has pushed into the eyeball. Returns the offset and the largest lift."""
    ids = np.nonzero(eyeball)[0]
    centre = (p[ids].min(0)+p[ids].max(0))/2
    ball = BVHTree.FromPolygons(p.tolist(), quads[eyeball[quads].all(1)].tolist())
    lids = BVHTree.FromPolygons((p+offset).tolist(), quads[skin[quads].all(1)].tolist())
    near = np.nonzero(skin & (np.linalg.norm(p+offset-centre, axis=1) < .0175) & (np.linalg.norm(offset, axis=1) > 1e-5))[0]
    ray = p[near]+offset[near]-centre
    ray /= np.linalg.norm(ray, axis=1)[:, None]
    need = np.zeros(len(near))
    for i in np.nonzero(ray[:, 1] < -.3)[0]:                    # the front of the eye, which faces -Y
        way = Vector(ray[i])
        start = Vector(centre)+way*.0175                        # from outside, so the cornea and outer skin count
        if lids.ray_cast(start, way, .03)[0] is not None:
            continue                                            # started under the brow, nose or cheek
        eye, lid = (tree.ray_cast(start, -way, .0175)[3] for tree in (ball, lids))
        if eye is not None and lid is not None and lid-eye < .002:      # farther in is the socket, not the lid
            need[i] = max(0, lid-eye+CLEARANCE)
    # Spread each lift over about 3 mm so both sides of the lid move together
    gap = np.linalg.norm(ray[:, None]-ray[None], axis=2)*.0125
    lift = (need[None]*np.clip(1.5-gap/.003, 0, 1)).max(1)
    out = offset.copy()
    out[near] += ray*lift[:, None]
    return out, float(lift.max(initial=0))


def build(data, identity, levels):
    groups = {str(n): data["vertex_groups"][i] > .5 for i, n in enumerate(data["vertex_group_names"])}
    v = data["template_vertex_positions"]+np.tensordot(identity, data["vertex_identity_basis"], 1)
    joints = data["template_joint_positions"]+np.tensordot(identity, data["joint_identity_basis"], 1)
    quads = data["quads"]
    slot = np.full(len(quads), -1)
    for name, parts in REGIONS:
        slot[np.logical_and.reduce([groups[p] for p in parts])[quads].all(1)] = SLOTS.index(name)
    if (slot < 0).any():
        raise ValueError(f"{(slot < 0).sum()} faces belong to no region")
    p = upright(v)
    mesh = bpy.data.meshes.new("Face")
    mesh.from_pydata(p.tolist(), [], quads.tolist())
    if len(mesh.polygons) != len(quads):
        raise ValueError("Invalid geometry")
    uv = data["quad_uvs"].astype(np.float32).copy()
    uv[..., 0] += slot[:, None]                 # one UDIM tile per slot, 1001 to 1007, as GNM numbers them
    mesh.uv_layers.new(name="UDIM").data.foreach_set("uv", uv.ravel())
    for name in SLOTS:
        mesh.materials.append(material(name))
    mesh.polygons.foreach_set("material_index", slot.astype(np.int32))
    mesh.polygons.foreach_set("use_smooth", np.ones(len(quads), bool))
    paint = np.tile(np.array([.80, .77, .73, 1], np.float32), (len(p), 1))
    paint[groups["irises"]] = (.10, .13, .09, 1)
    paint[groups["pupils"]] = (.004, .004, .004, 1)
    mesh.color_attributes.new("Eye paint", "FLOAT_COLOR", "POINT").data.foreach_set("color", paint.ravel())
    mesh.update()
    face = bpy.data.objects.new("Face", mesh)
    bpy.context.scene.collection.objects.link(face)
    face.shape_key_add(name="Basis", from_mix=False)
    lifts = {}
    for name, offset in zip(map(str, data["expression_names"]), upright(data["expression_basis"])):
        if name in ("eyes_closed_l", "eyes_closed_r"):
            eye = groups["left_eye" if name.endswith("l") else "right_eye"]
            offset, lift = clear_lids(p, offset, eye, quads, groups["skin"])
            lifts[name] = round(lift*1000, 2)
        key = face.shape_key_add(name=name, from_mix=False)
        key.value = 0
        key.data.foreach_set("co", (p+offset).astype(np.float32).ravel())
    rig = make_rig(data, upright(joints), face)
    sub = face.modifiers.new("Smooth", "SUBSURF")
    sub.levels = sub.render_levels = levels
    return lifts


def make_rig(data, joints, face):
    rig = bpy.data.objects.new("Head rig", bpy.data.armatures.new("Head rig"))
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    names = [BONES[str(n)] for n in data["joint_names"]]
    for i, name in enumerate(names):
        bone = rig.data.edit_bones.new(name)
        bone.head = joints[i]
        bone.tail = joints[1] if name == "Neck" else joints[i]+((0, 0, .12) if name == "Head" else (0, -.03, 0))
        parent = int(data["joint_parent_indices"][i])
        if parent >= 0:
            bone.parent = rig.data.edit_bones[names[parent]]
    bpy.ops.object.mode_set(mode='OBJECT')
    for name, weights in zip(names, data["skinning_weights"]):
        group = face.vertex_groups.new(name=name)
        for i in np.nonzero(weights > 1e-4)[0]:
            group.add([int(i)], float(weights[i]), 'REPLACE')
    face.modifiers.new("Skin", "ARMATURE").object = rig
    face.parent = rig
    return rig


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("weights", type=Path, help="gnm_openxr_head.npz")
    cli.add_argument("out", type=Path, help="New folder")
    cli.add_argument("--identity", type=Path, help='JSON such as {"head_000": 0.8}')
    cli.add_argument("--levels", type=int, default=2, choices=range(4), help="Subdivision levels")
    args = cli.parse_args(sys.argv[sys.argv.index("--")+1:])
    out = args.out.resolve()
    if out.exists():
        raise FileExistsError(f"Choose a new output folder, {out} exists")
    digest = hashlib.sha256(args.weights.read_bytes()).hexdigest()
    if digest not in KNOWN:
        raise ValueError(f"Unexpected weights {digest}. This script was checked with {list(KNOWN.values())}")
    with np.load(args.weights, allow_pickle=False) as file:
        data = {k: file[k] for k in file.files}
    names = [str(n) for n in data["identity_names"]]
    identity = coefficients(args.identity, names)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    lifts = build(data, identity, args.levels)
    out.mkdir(parents=True)
    path = str(out/"Head.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
    face = bpy.data.objects["Face"]
    z = [v.co.z for v in face.data.vertices]
    report = dict(source=KNOWN[digest], sha256=digest, licence="Apache-2.0", credit="Google GNM, github.com/google/GNM",
                  vertices=len(z), faces=len(face.data.polygons), height_m=round(max(z)-min(z), 4),
                  expressions=[k.name for k in face.data.shape_keys.key_blocks[1:]],
                  bones=[b.name for b in bpy.data.objects["Head rig"].data.bones],
                  identity={n: float(x) for n, x in zip(names, identity) if x}, subdivision=args.levels,
                  closed_lid_lift_mm=lifts, omitted=["pose correctives"])
    (out/"head.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    blink = {"eyeball": {"materials": ["Eye.L", "Cornea.L", "Eye.R", "Cornea.R"]}, "ignore": {"materials": []},
             "closed": {"keys": {"Face": {"eyes_closed_l": 1, "eyes_closed_r": 1}}}}
    (out/"blink.json").write_text(json.dumps(blink, indent=2), encoding="utf8")
    print("HEAD_REPORT", json.dumps({k: report[k] for k in ("vertices", "faces", "height_m", "subdivision", "closed_lid_lift_mm")}))


if __name__ == "__main__":
    main()
