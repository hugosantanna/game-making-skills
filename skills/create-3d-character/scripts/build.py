"""Blender CLI • assemble a skinned adult character in metres, facing -Y, and export GLB."""
import argparse
import json
from math import sin, cos, radians
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from meshwork import join
from pack import read_pack

PROFILE = "workwear-v2"


def load(path):
    """An sRGB image as a top-down float array."""
    image = bpy.data.images.load(str(path))
    w, h = image.size
    raw = np.empty(w*h*image.channels, np.float32)
    image.pixels.foreach_get(raw)
    out = raw.reshape(h, w, image.channels)[::-1, :, :3].copy()
    bpy.data.images.remove(image)
    return out


def texture(name, array, folder, data=False, quality=92):
    h, w = array.shape[:2]
    image = bpy.data.images.new(name, w, h, alpha=array.shape[2] == 4, float_buffer=False)
    if data:
        image.colorspace_settings.name = "Non-Color"
    rgba = np.ones((h, w, 4), np.float32)
    cut = array.shape[2] == 4
    rgba[..., :array.shape[2]] = array[::-1]
    image.pixels.foreach_set(rgba.ravel())
    path = folder/(name+(".png" if cut else ".jpg"))
    image.file_format = "PNG" if cut else "JPEG"
    image.filepath_raw = str(path)
    image.save(quality=quality)
    bpy.data.images.remove(image)
    image = bpy.data.images.load(str(path))
    image.name = name
    if data:
        image.colorspace_settings.name = "Non-Color"
    image.pack()
    return image


def material(name, colour, bump, look, folder):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    bsdf = tree.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = look["rough"]
    bsdf.inputs["Specular IOR Level"].default_value = look.get("spec", .5)
    bsdf.inputs["Metallic"].default_value = look.get("metal", 0)
    if look.get("sss"):
        bsdf.inputs["Subsurface Weight"].default_value = look["sss"]
        bsdf.inputs["Subsurface Radius"].default_value = (.010, .004, .002)
        bsdf.inputs["Subsurface Scale"].default_value = 1
    if colour is None:
        bsdf.inputs["Base Color"].default_value = (*look["tint"], 1)
    else:
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = texture(name, colour, folder)
        node.location = (-420, 280)
        tree.links.new(node.outputs["Color"], bsdf.inputs["Base Color"])
        if colour.shape[2] == 4:             # hard cut-out, so nothing needs sorting
            step = tree.nodes.new("ShaderNodeMath")
            step.operation = "ROUND"
            step.location = (-180, 60)
            tree.links.new(node.outputs["Alpha"], step.inputs[0])
            tree.links.new(step.outputs[0], bsdf.inputs["Alpha"])
    if bump is not None:
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = texture(name+" relief", bump, folder, True, 90)
        node.location = (-620, -120)
        nm = tree.nodes.new("ShaderNodeNormalMap")
        nm.uv_map = "Fitted"
        nm.location = (-300, -120)
        tree.links.new(node.outputs["Color"], nm.inputs["Color"])
        tree.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    mat.use_backface_culling = name in ("Skin", "Hands")
    return mat


def make_rig(design, spec):
    rig = bpy.data.objects.new("Character", bpy.data.armatures.new("Biped"))
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    rig["profile"], rig["height_m"], rig["character"] = PROFILE, design["height_m"], design["name"]
    bpy.ops.object.mode_set(mode='EDIT')
    for name, (head, tail, parent) in spec.items():
        b = rig.data.edit_bones.new(name)
        b.head, b.tail = Vector(head), Vector(tail)
        if parent:
            b.parent = rig.data.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.show_in_front = True
    rig.data.display_type = 'STICK'
    return rig


def limited(weights, most=4):
    """Four strongest influences, normalised."""
    w = np.array(weights, float)
    w[w < .004] = 0
    if w.shape[1] > most:
        cut = np.partition(w, -most, axis=1)[:, -most][:, None]
        w = np.where(w >= np.maximum(cut, 1e-12), w, 0)
        over = (w > 0).sum(1) > most
        for i in np.nonzero(over)[0]:
            w[i, np.argsort(w[i])[:-most]] = 0
    total = w.sum(1, keepdims=True)
    if (total <= 0).any():
        raise ValueError("Unweighted vertices")
    return w/total


def make_mesh(name, v, faces, uvs, weights, bones, rig, mats, index, custom=None, smooth=True):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(np.asarray(v).tolist(), [], [list(map(int, f)) for f in faces])
    if len(mesh.polygons) != len(faces):
        raise ValueError("Invalid geometry in "+name)
    layer = mesh.uv_layers.new(name="Fitted")
    layer.data.foreach_set("uv", np.concatenate([np.asarray(q) for q in uvs]).astype(np.float32).ravel())
    for m in mats:
        mesh.materials.append(m)
    mesh.polygons.foreach_set("material_index", np.asarray(index, np.int32))
    mesh.polygons.foreach_set("use_smooth", np.full(len(faces), smooth))
    mesh.update()
    if custom is not None:
        mesh.normals_split_custom_set_from_vertices(np.asarray(custom).tolist())
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    w = limited(weights)
    for i, bone in enumerate(bones):
        group = obj.vertex_groups.new(name=bone)
        col = w[:, i]
        for value in np.unique(np.round(col[col > 0], 4)):
            ids = np.nonzero((np.round(col, 4) == value) & (col > 0))[0]
            group.add(ids.tolist(), float(value), 'REPLACE')
    obj.modifiers.new("Skin", "ARMATURE").object = rig
    obj.parent = rig
    return obj


def build(design, made, folder):
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    rig = make_rig(design, made["spec"])
    folder.mkdir()
    mats = {n: material(n, *row, folder) for n, row in made["images"].items()}
    v, f, uv, w, names = join(made["parts"])
    used = list(dict.fromkeys(names))
    make_mesh("Body", v, f, uv, w, made["bones"], rig, [mats[n] for n in used], [used.index(n) for n in names])
    v, f, uv, w, names = join(made["face"])
    used = list(dict.fromkeys(names))
    face = make_mesh("Face", v, f, uv, w, made["bones"], rig, [mats[n] for n in used], [used.index(n) for n in names])
    face.shape_key_add(name="Basis", from_mix=False)
    for name, offset in made["morphs"].items():
        key = face.shape_key_add(name=name, from_mix=False)
        key.value = 0                        # new keys start fully applied
        key.data.foreach_set("co", (np.asarray(v)+offset).astype(np.float32).ravel())
    h = made["hair"]
    make_mesh("Hair", h["v"], h["f"], h["uv"], h["w"], made["bones"], rig, [mats[h["material"]]], [0]*len(h["f"]), custom=h["n"])
    return rig


def studio(samples=48):
    scene = bpy.context.scene
    for item in list(scene.objects):
        if item.type in {"CAMERA", "LIGHT"}:
            bpy.data.objects.remove(item, do_unlink=True)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.use_nodes = True
    back = scene.world.node_tree.nodes.get("Background")
    back.inputs[0].default_value = (.57, .61, .66, 1)
    back.inputs[1].default_value = .80
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "Khronos PBR Neutral"


def lamp(location, energy, size, aim):
    bpy.ops.object.light_add(type='AREA', location=location)
    item = bpy.context.object
    item.data.energy, item.data.shape, item.data.size = energy, 'DISK', size
    item.rotation_euler = (Vector(aim)-item.location).to_track_quat('-Z', 'Y').to_euler()


def render_views(out, stem, angles):
    """Full figure views: (label, camera degrees, frame)."""
    scene = bpy.context.scene
    h = bpy.data.objects["Character"]["height_m"]
    studio()
    scene.render.resolution_x, scene.render.resolution_y = 780, 1070
    for x, y, z, energy in [(-2, -3, 3.8, 135), (2.4, -1.6, 2.2, 55), (1, 1.6, 3.5, 120)]:
        lamp((x, y, z), energy, 2.4, (0, 0, h*.55))
    bpy.ops.object.camera_add()
    cam = scene.camera = bpy.context.object
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = h*1.12
    for label, a, frame in angles:
        scene.frame_set(frame)
        cam.location = (4*sin(radians(a)), -4*cos(radians(a)), h*.54)
        cam.rotation_euler = (Vector((0, 0, h*.5))-cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(out/(stem+"-"+label+".png"))
        bpy.ops.render.render(write_still=True)


def main(fit):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path)
    parser.add_argument("design", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--anatomy", type=Path, required=True)
    parser.add_argument("--render", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    design, report = read_pack(args.pack, args.design)
    out = args.out.resolve()
    if out.exists():
        raise FileExistsError(f"Choose a new output folder, {out} exists")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    made = fit(args.pack.resolve(), design, args.anatomy.resolve(), load)
    out.mkdir(parents=True)
    build(design, made, out/"textures")
    report["stage"] = "visual review"
    report["source"] = "MakeHuman Community MPFB2 and supplied character pack"
    path = str(out/"Character.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
    rig = bpy.data.objects["Character"]
    low, high, count, blended = [], [], 0, 0
    if any(k.value for k in bpy.data.objects["Face"].data.shape_keys.key_blocks[1:]):
        raise ValueError("Expressions must rest at zero")
    for name in ("Body", "Face", "Hair"):
        obj = bpy.data.objects[name]
        if obj.modifiers["Skin"].object != rig or any(
                not 1 <= len(v.groups) <= 4 or abs(sum(g.weight for g in v.groups)-1) > 1e-3 for v in obj.data.vertices):
            raise ValueError("Invalid skin weights")
        z = [v.co.z for v in obj.data.vertices]
        low.append(min(z))
        high.append(max(z))
        count += len(z)
        blended += sum(len(v.groups) > 1 for v in obj.data.vertices)
    if abs(min(low)) > .0001 or abs(max(high)-design["height_m"]) > .001:
        raise ValueError(f"Scale or sole height mismatch {min(low)} {max(high)}")
    report.update(morph_targets=list(made["morphs"]), vertices=count, bones=len(rig.data.bones), height_m=max(high), blended_vertices=blended, photo_coverage=made["coverage"])
    export(out/"Character.glb", export_animations=False)
    if args.render:
        render_views(out, "rest", [("front", 0, 1), ("three-quarter", -36, 1), ("profile", -90, 1), ("back", 180, 1)])
    (out/"rig.json").write_text(json.dumps(report, indent=2), encoding='utf8')


def export(path, **extra):
    bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', export_skins=True, export_image_format='AUTO',
                              export_normals=True, export_tangents=False, export_yup=True, **extra)


if __name__ == "__main__":
    raise SystemExit("Run your character-specific Blender builder calling build.main(fit). See SKILL.md.")
