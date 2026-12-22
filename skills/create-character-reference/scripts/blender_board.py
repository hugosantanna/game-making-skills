"""Create an offline Blender reference board. Run in a new background process."""

import hashlib
import math
from pathlib import Path
import sys

import bpy
from mathutils import Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_pack import review_order, verify
from views import GROUPS


def check_packed(records):
    images = {obj.name: obj.data for obj in bpy.context.scene.objects if obj.type == "EMPTY"}
    if set(images) != {r["shot"]["id"] for r in records}:
        raise ValueError("Reference board is missing views")
    for rec in records:
        image = images[rec["shot"]["id"]]
        if list(image.size) != [rec["width"], rec["height"]]:
            raise ValueError("Unexpected image size for " + image.name)
        if not image.packed_file or hashlib.sha256(image.packed_file.data).hexdigest() != rec["sha256"]:
            raise ValueError("Original bytes missing for " + image.name)


def targets(records):
    for group in ("Head", "Body"):
        shots = [r for r in records if r["shot"]["group"] == group and "target" in r["shot"]]
        if shots:
            yield group, sorted(shots, key=review_order)


def make_cameras(records):
    """Set up two independent fitting spaces. Every frame selects one intended view."""
    for group, shots in targets(records):
        scene = bpy.data.scenes.new(group + " angles")
        scene["purpose"] = "Nominal angles only. Fit scale and translation before reading depth."
        scene["axes"] = "Actor faces -Y. Up is +Z. Right side is -X."
        scene["instructions"] = "Use camera view and step frames. Put a candidate mesh around the origin."
        scene.frame_start, scene.frame_end = 1, len(shots)
        scene.render.resolution_percentage = 100
        scene.render.resolution_x = shots[0]["width"]
        scene.render.resolution_y = shots[0]["height"]
        for frame, record in enumerate(shots, 1):
            s = record["shot"]
            key = s["id"]
            t = s["target"]
            az, el = t["azimuth_deg"], t["elevation_deg"]
            data = bpy.data.cameras.new(key)
            data.type = "ORTHO"
            data.ortho_scale = 2.0
            data.show_background_images = True
            bg = data.background_images.new()
            bg.image = bpy.data.images[key]
            bg.alpha = 0.75
            bg.display_depth = "BACK"
            bg.frame_method = "FIT"
            camera = bpy.data.objects.new("Camera " + key, data)
            scene.collection.objects.link(camera)
            # Rotate the front camera about local X for elevation and about world Z for azimuth.
            rotation = (Quaternion((0, 0, 1), -math.radians(az)) @
                        Quaternion((1, 0, 0), math.radians(90 - el)))
            camera.rotation_mode = "QUATERNION"
            camera.rotation_quaternion = rotation
            camera.location = rotation @ Vector((0, 0, 5))
            camera["reference_id"] = key
            camera["review"] = record["note"]
            camera["target_azimuth_deg"] = az
            camera["target_elevation_deg"] = el
            marker = scene.timeline_markers.new(key, frame=frame)
            marker.camera = camera
            if frame == 1:
                scene.camera = camera
        scene.frame_set(1)


def check_cameras(records):
    count = 0
    for group, shots in targets(records):
        scene = bpy.data.scenes[group + " angles"]
        for frame, record in enumerate(shots, 1):
            key = record["shot"]["id"]
            marker = scene.timeline_markers[key]
            scene.frame_set(frame)
            cam = marker.camera
            if (marker.frame != frame or scene.camera != cam or cam["reference_id"] != key or cam.data.type != "ORTHO"
                    or cam.data.background_images[0].image != bpy.data.images[key]):
                raise ValueError("Mismatched camera for " + key)
            t = record["shot"]["target"]
            az, el = map(math.radians, (t["azimuth_deg"], t["elevation_deg"]))
            expected = Vector((-math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
            forward = cam.rotation_quaternion @ Vector((0, 0, -1))
            if (cam.location.normalized() - expected).length > 1e-5 or (forward + expected).length > 1e-5:
                raise ValueError("Incorrect camera axis for " + key)
            count += 1
        scene.frame_set(1)
    return count


def build(path, output):
    if not bpy.app.background or bpy.data.filepath:
        raise ValueError("Start a fresh background Blender without a .blend input")
    if path.name != "manifest.json" or output.suffix.lower() != ".blend" or output.exists():
        raise ValueError("Provide a pack manifest.json and a new .blend output")
    pack = verify(path.parent)
    records = sorted(pack["views"], key=review_order)
    if any(r["format"] != "png" for r in records):
        raise ValueError("The Blender board currently supports all-PNG packs")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Character references"
    scene["character"] = pack["brief"]["name"]
    scene["purpose"] = "Visual reference only. Image sizes and spacing are not world measurements."
    groups = {}
    rows = []
    for group in GROUPS:
        batch = [r for r in records if r["shot"]["group"] == group]
        if not batch:
            continue
        groups[group] = bpy.data.collections.new(group)
        scene.collection.children.link(groups[group])
        for i in range(0, len(batch), 4):
            rows.append(batch[i:i + 4])
    pitch = 2.42
    for row_index, row in enumerate(rows):
        for col, rec in enumerate(row):
            key = rec["shot"]["id"]
            image = bpy.data.images.load(str(path.parent / rec["file"]), check_existing=False)
            image.name = key
            image.pack()
            image.filepath_raw = "//" + rec["file"]
            obj = bpy.data.objects.new(key, None)
            obj.empty_display_type = "IMAGE"
            obj.data = image
            obj.empty_display_size = 2.0
            obj.empty_image_offset = (-0.5, -0.5)
            obj.location = (pitch * (col - (len(row) - 1) / 2), 0, pitch * ((len(rows) - 1) / 2 - row_index))
            obj.rotation_euler = (math.pi / 2, 0, 0)
            obj.hide_render = True
            obj.show_name = True
            obj["review"] = rec["note"]
            obj["use"] = rec["shot"]["guide"]
            obj["sha256"] = rec["sha256"]
            groups[rec["shot"]["group"]].objects.link(obj)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                region = space.region_3d
                region.view_rotation = Quaternion((1, 0, 0), math.pi / 2)
                region.view_perspective = "ORTHO"
                region.view_location = (0, 0, 0)
                region.view_distance = pitch * max(len(rows) * 1.18, max(map(len, rows)) * 0.78)
                space.overlay.show_floor = False
                space.overlay.show_ortho_grid = False
                space.overlay.show_cursor = False
                space.overlay.show_axis_x = space.overlay.show_axis_y = space.overlay.show_axis_z = False
    make_cameras(records)
    check_packed(records)
    check_cameras(records)
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), relative_remap=False, check_existing=True, compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(output), load_ui=False, use_scripts=False)
    check_packed(records)
    count = check_cameras(records)
    print(f"Verified {len(records)} packed originals and {count} cameras after reopening {output}")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if len(args) != 2:
        raise ValueError("Expected -- PACK/manifest.json NEW.blend")
    build(*[Path(arg).resolve() for arg in args])
