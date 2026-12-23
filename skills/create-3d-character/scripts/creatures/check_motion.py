"""Inspect a generated rig in Blender without changing the saved scene.

    blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
        -P check_motion.py -- ENEMY.blend NEW.json [--frames FIRST LAST]

A failed framing or floor check still writes a diagnostic report and exits nonzero.
"""
import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_enemy import InputError, check_output, posed_points


def inspect(scene, first, last):
    import bpy
    import numpy as np

    rigs = [o for o in scene.objects if o.type == "ARMATURE" and o.get("enemy_body")]
    if len(rigs) != 1 or not scene.camera:
        raise InputError("expected one generated enemy and a showcase camera")
    rig = rigs[0]
    slug = scene.name
    if bpy.data.collections.get(slug + "_Anatomy") is None:
        raise InputError("the anatomy collection is missing or renamed")
    if not scene.frame_start <= first <= last <= scene.frame_end:
        raise InputError(f"choose frames between {scene.frame_start} and {scene.frame_end}")
    height = float(rig["enemy_height_m"])
    tolerance = height * .0001
    fps = scene.render.fps / scene.render.fps_base
    stats = dict(body=rig["enemy_body"], fps=fps, first_frame=first, last_frame=last,
                 frames_checked=last-first+1, min_screen_margin=1., lowest_z_m=height,
                 ground_tolerance_m=tolerance, clipped_frames=[], sunk_frames=[], peaks={})
    previous = {}
    for f in range(first, last + 1):
        scene.frame_set(f)
        graph = bpy.context.evaluated_depsgraph_get()
        cam = scene.camera.evaluated_get(graph)
        if cam.data.type not in {"PERSP", "ORTHO"} or scene.render.use_border:
            raise InputError("use a full-frame perspective or orthographic camera")
        lens = cam.calc_matrix_camera(graph, x=scene.render.resolution_x, y=scene.render.resolution_y,
                                      scale_x=scene.render.pixel_aspect_x, scale_y=scene.render.pixel_aspect_y)
        matrix = np.asarray(lens @ cam.matrix_world.normalized().inverted(), dtype=float)
        points = np.concatenate(list(posed_points(slug).values()))
        clip = points @ matrix[:, :3].T + matrix[:, 3]
        if not np.isfinite(clip).all():
            raise InputError(f"non-finite projected geometry on frame {f}")
        w = clip[:, 3]
        distance = float(points[:, 2].min())
        behind = bool(np.any(w <= 0))
        margin = -1. if behind else float((1 - np.max(np.abs(clip[:, :2]) / w[:, None])) / 2)
        if behind or margin < 0 or np.any(abs(clip[:, 2]) > w):
            stats["clipped_frames"].append(f)
        if distance < -tolerance:
            stats["sunk_frames"].append(f)
        if margin < stats["min_screen_margin"]:
            stats.update(min_screen_margin=margin, tightest_frame=f)
        if distance < stats["lowest_z_m"]:
            stats.update(lowest_z_m=distance, lowest_frame=f)
        for bone in rig.pose.bones:
            tip = rig.matrix_world @ bone.tail
            if bone.name in previous:
                speed = (tip - previous[bone.name]).length * fps
                if speed > stats["peaks"].get(bone.name, {}).get("mps", -1):
                    stats["peaks"][bone.name] = dict(frame=f, mps=speed)
            previous[bone.name] = tip.copy()
    for peak in stats["peaks"].values():
        peak["mps"] = round(peak["mps"], 5)
    stats["min_screen_margin"] = round(stats["min_screen_margin"], 6)
    stats["lowest_z_m"] = round(stats["lowest_z_m"], 7)
    stats["passed"] = not (stats["clipped_frames"] or stats["sunk_frames"])
    return stats


def main():
    parser = argparse.ArgumentParser(description="Check a monster’s framing and floor clearance.")
    parser.add_argument("blend", type=Path)
    parser.add_argument("report")
    parser.add_argument("--frames", type=int, nargs=2, metavar=("FIRST", "LAST"))
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    output = check_output(args.report, ".json")
    if args.blend.suffix.lower() != ".blend" or not args.blend.is_file():
        raise InputError("supply an existing .blend file")
    try:
        import bpy
    except ImportError:
        raise InputError("run this script through Blender in background mode") from None
    if not bpy.app.background:
        raise InputError("use blender -b to avoid replacing an open scene")
    bpy.ops.wm.open_mainfile(filepath=str(args.blend.resolve()), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    stats = inspect(scene, *(args.frames or [scene.frame_start, scene.frame_end]))
    payload = json.dumps(stats, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    with open(output, "x", encoding="utf8") as handle:
        handle.write(payload)
    print("MOTION_REPORT " + json.dumps({k:v for k,v in stats.items() if k != "peaks"}), flush=True)
    if not stats["passed"]:
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except (InputError, OSError) as error:
        print(f"check_motion: {error}", file=sys.stderr, flush=True)
        sys.exit(2)
