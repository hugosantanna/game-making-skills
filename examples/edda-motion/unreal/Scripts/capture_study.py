"""Reopen and render Edda's two saved Level Sequences. Pass -EddaFilm for full resolution."""

import csv
import math
import hashlib
import json
from pathlib import Path
import time
import traceback
import unreal as u

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if not (root / "EddaStudy.uproject").is_file():
    raise RuntimeError("This capture script belongs to the EddaStudy example project")
full = "-eddafilm" in u.SystemLibrary.get_command_line().lower().split()
width, height = (1536, 2048) if full else (852, 1136)
out = root / "Saved" / ("Film" if full else "Proof")
out.mkdir(parents=True, exist_ok=False)
stage = "/Game/Studio"
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
ed = u.get_editor_subsystem(u.UnrealEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
if ed.get_editor_world().get_path_name() != stage + "/L_Edda.L_Edda":
    if not levels.load_level(stage + "/L_Edda"):
        raise RuntimeError("The saved map is unavailable")
world = ed.get_editor_world()


def prop(obj, **kwargs):
    for k, v in kwargs.items():
        obj.set_editor_property(k, v)


def note(*items):
    s = " ".join(map(str, items))
    with (out / "capture.log").open("a", encoding="utf8") as f:
        f.write(s + "\n")
    u.log("Edda studio | " + s)


def begin():
    global cam, cc, rt, face, floor
    note(
        "Engine",
        u.SystemLibrary.get_engine_version(),
        world.get_path_name(),
        width,
        height,
    )
    for cmd in [
        "t.MaxFPS 60",
        "r.VSync 0",
        "r.Streaming.PoolSize 3800",
        "r.Streaming.FullyLoadUsedTextures 1",
        "r.ScreenPercentage 100",
        "r.MotionBlurQuality 0",
        "r.Shadow.Virtual.MaxPhysicalPages 3072",
        "r.SceneColorFringeQuality 0",
        "r.Tonemapper.Sharpen 0",
    ]:
        u.SystemLibrary.execute_console_command(world, cmd)
    components = [
        a.get_component_by_class(u.SkeletalMeshComponent)
        for a in actors.get_all_level_actors()
        if isinstance(a, u.SkeletalMeshActor)
    ]
    face = next(c for c in components if c.get_material_index("Eyes") >= 0)
    floor = next(
        a for a in actors.get_all_level_actors() if a.get_actor_label() == "Ground"
    )
    note(
        "Materials",
        [
            (str(k), c.get_material(i).get_path_name())
            for c in components
            for i, k in enumerate(c.get_material_slot_names())
        ],
    )
    cam = actors.spawn_actor_from_class(
        u.SceneCapture2D, u.Vector(0, 110, 151), u.Rotator()
    )
    cc = cam.get_component_by_class(u.SceneCaptureComponent2D)
    rt = u.RenderingLibrary.create_render_target2d(
        world, width, height, u.TextureRenderTargetFormat.RTF_RGBA8
    )
    if (rt.size_x, rt.size_y) != (width, height):
        raise ValueError("The render target was clamped")
    prop(rt, target_gamma=2.2)
    prop(
        cc,
        texture_target=rt,
        capture_source=u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
        capture_every_frame=False,
        capture_on_movement=False,
        always_persist_rendering_state=True,
    )
    digest = hashlib.sha256((root / "SourceArt/Motion.glb").read_bytes()).hexdigest()
    metadata = dict(
        engine=u.SystemLibrary.get_engine_version(),
        map=world.get_path_name(),
        width=width,
        height=height,
        fps=30,
        full=full,
        asset_sha256=digest,
        sequence_frames={"Study": 672, "HeadTurn": 180},
    )
    (out / "capture.json").write_text(json.dumps(metadata, indent=2), encoding="utf8")


def sample_frame(listener, index):
    listener.stop()
    ps = u.MovieSceneSequencePlaybackParams()
    ps.position_type = u.MovieScenePositionType.FRAME
    ps.frame = u.FrameTime(u.FrameNumber(index), 0.0)
    ps.update_method = u.UpdatePositionMethod.JUMP
    listener.set_playback_position(ps)


def clean_export(directory, filename):
    u.RenderingLibrary.export_render_target(world, rt, str(directory), filename)
    # Some UE builds append unused allocation bytes after the last PNG chunk.
    import struct
    import zlib

    path = directory / filename
    data = path.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise IOError(path)
    pos = 8
    while pos < len(data):
        n, name = struct.unpack_from(">I4s", data, pos)
        if (
            zlib.crc32(memoryview(data)[pos + 4 : pos + 8 + n])
            != struct.unpack_from(">I", data, pos + 8 + n)[0]
        ):
            raise IOError(path)
        pos += 12 + n
        if name == b"IEND":
            if pos < len(data):
                with path.open("r+b") as f:
                    f.truncate(pos)
            return
    raise IOError(path)


def compose(name, frame):
    sample_frame(listener, frame)
    camera = listener.get_active_camera_component()
    if camera is None:
        raise RuntimeError(f"No active camera for {name} {frame}")
    actor = camera.get_owner()
    loc, rot = actor.get_actor_location(), actor.get_actor_rotation()
    cam.set_actor_location_and_rotation(loc, rot, False, True)
    prop(
        cc,
        fov_angle=camera.field_of_view,
        post_process_settings=camera.get_editor_property("post_process_settings"),
    )
    ins = face.get_anim_instance()
    yaw = face.get_socket_rotation("Head").yaw
    blink = ins.get_curve_value("Blink_L")
    smile = ins.get_curve_value("Smile_L")
    shot = actor.get_actor_label()
    if name == "Study":
        if min(floor.get_actor_scale3d().to_tuple()) < 15.99:
            raise ValueError("The floor no longer covers the full-body camera")
        expected = (
            "Facial motion"
            if frame < 288
            else ("Whole character" if frame < 480 else "Portrait rotation")
        )
        if not shot.startswith(expected):
            raise ValueError((shot, frame))
        if frame == 25 and blink < 0.84 or frame == 160 and smile < 0.54:
            raise ValueError(("Missing facial animation", frame, blink, smile))
        if (
            frame >= 288
            and abs(math.remainder(yaw + 360.0 * (frame - 288) / 192, 360)) > 0.5
        ):
            raise ValueError(("Rotation drift", frame, yaw))
    if name == "HeadTurn" and frame in (51, 141) and abs(yaw) < 40:
        raise ValueError(("Incomplete turn", frame, yaw))
    return [
        frame,
        shot,
        yaw,
        blink,
        smile,
        *face.get_socket_location("Head").to_tuple(),
    ]


def sequence_pass(name, asset, frames, probe):
    global listener, host
    seq = u.EditorAssetLibrary.load_asset(stage + "/" + asset)
    if (
        not seq
        or seq.get_playback_end() != frames
        or seq.get_display_rate().numerator != 30
    ):
        raise ValueError(f"Unexpected saved sequence {asset}")
    settings = u.MovieSceneSequencePlaybackSettings()
    settings.pause_at_end = True
    listener, host = u.LevelSequencePlayer.create_level_sequence_player(
        world, seq, settings
    )
    dest = out / name
    dest.mkdir()
    # First exercise the morph and masked material shader paths before recording any frame.
    for f in probe[:4]:
        compose(name, f)
        for _ in range(3):
            yield
            cc.capture_scene()
    # Loading a sequence can trigger new morph permutations on the first blink.
    # A fixed delay alone can still record Unreal's grey checker material.
    u.SystemLibrary.execute_console_command(
        world, "Editor.AsyncAssetCompilationFinishAll"
    )
    compose(name, 0)
    for trial in range(24):
        for _ in range(15):
            yield
            cc.capture_scene()
        yield
        # The calibrated front camera places this point on Edda's lit cheek.
        pixel = u.RenderingLibrary.read_render_target_pixel(
            world, rt, round(width * 0.39), round(height * 0.52)
        )
        if pixel.r > pixel.g + 8 and pixel.r > pixel.b + 10:
            note("Skin ready", name, pixel.r, pixel.g, pixel.b)
            break
        u.SystemLibrary.execute_console_command(
            world, "Editor.AsyncAssetCompilationFinishAll"
        )
    else:
        raise RuntimeError(
            "No lit cheek on the frontal warm-up frame. Check material compilation."
        )
    with (out / (name + ".csv")).open("x", newline="", encoding="utf8") as log:
        writer = csv.writer(log)
        writer.writerow(
            ["frame", "chapter", "yaw", "blink", "smile", "head_x", "head_y", "head_z"]
        )
        for f in range(frames) if full else probe:
            state = compose(name, f)
            samples = 10 if f in (0, 288, 480) else 3
            for _ in range(samples):
                yield
                cc.capture_scene()
            yield
            clean_export(dest, f"{f:04}.png")
            writer.writerow(state)
            if not full or f % 48 == 0:
                log.flush()
                note(
                    "Frame",
                    name,
                    f,
                    state[1],
                    round(state[2], 3),
                    round(state[3], 3),
                    round(state[4], 3),
                    round(time.monotonic() - start, 2),
                )
    listener.stop()
    actors.destroy_actor(host)
    note("Captured", name, frames if full else len(probe))


def render():
    begin()
    yield from sequence_pass(
        "Study",
        "LS_EddaStudy",
        672,
        [0, 25, 160, 225, 287, 288, 324, 384, 446, 479, 480, 505, 528, 576, 624, 671],
    )
    yield from sequence_pass("HeadTurn", "LS_HeadTurn", 180, [0, 27, 51, 90, 141, 179])
    note("CAPTURE COMPLETE", round(time.monotonic() - start, 2))


def tick(dt):
    try:
        next(iterator)
        return
    except StopIteration:
        pass
    except Exception:
        note("FAILED", traceback.format_exc())
    u.unregister_slate_post_tick_callback(handle)
    u.EditorPythonScripting.set_keep_python_script_alive(False)


start = time.monotonic()
iterator = render()
u.EditorPythonScripting.set_keep_python_script_alive(True)
handle = u.register_slate_post_tick_callback(tick)
