"""Encode the two UE studio takes, verify them, and make viewing copies."""

import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys


def run(ffmpeg, *args):
    subprocess.run(
        [ffmpeg, "-v", "error", "-nostdin", "-xerror", "-n", *map(str, args)],
        check=True,
    )


def verify_frames(src, name, count):
    rows = list(
        csv.DictReader((src / (name + ".csv")).read_text(encoding="utf8").splitlines())
    )
    frames = sorted((src / name).glob("*.png"))
    if len(rows) != count or [p.name for p in frames] != [
        f"{n:04}.png" for n in range(count)
    ]:
        raise ValueError(f"Missing or extra frames in {name}")
    if [int(i["frame"]) for i in rows] != list(range(count)):
        raise ValueError(f"Unexpected evaluation order in {name}")
    if name == "Study":
        for start, end, label in [
            (0, 288, "Facial motion"),
            (288, 480, "Whole character"),
            (480, 672, "Portrait rotation"),
        ]:
            if not all(f["chapter"].startswith(label) for f in rows[start:end]):
                raise ValueError(f"Camera assignment changed in {label}")
        if (
            not max(float(f["blink"]) for f in rows[:288]) > 0.9
            or not max(float(f["smile"]) for f in rows[:288]) > 0.55
        ):
            raise ValueError("Facial curves did not survive import")
    else:
        yaw = [float(f["yaw"]) for f in rows]
        if not min(yaw) < -45 or not max(yaw) > 45 or abs(yaw[-1] - yaw[0]) > 0.3:
            raise ValueError("Invalid head-turn range or loop seam")


def encode(ffmpeg, src, dest, count, width, crf, web=False):
    height = width * 4 // 3
    run(
        ffmpeg,
        "-threads",
        4,
        "-framerate",
        30,
        "-start_number",
        0,
        "-i",
        src / "%04d.png",
        "-frames:v",
        count,
        "-an",
        "-filter_threads",
        4,
        "-vf",
        f"scale={width}:{height}:flags=lanczos+accurate_rnd:in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-colorspace",
        "bt709",
        "-color_range",
        "tv",
        "-c:v",
        "libx264",
        "-preset",
        "medium" if web else "slow",
        "-threads",
        8,
        "-crf",
        crf,
        "-g",
        24 if web else 45,
        "-force_key_frames",
        "0,9.6,16" if count == 672 else "0",
        "-metadata",
        "title=Edda Vale · " + ("Head turn" if count == 180 else "Animation study"),
        "-metadata",
        "comment=Blender motion, rendered in Unreal Engine 5.9",
        "-movflags",
        "+faststart",
        dest,
    )


def gif(ffmpeg, src, dest, start, count, w, ref=None, font=None):
    # Take every other original frame. Both rotations omit the duplicate endpoint.
    h = w * 4 // 3
    inputs = [
        "-threads",
        4,
        "-framerate",
        30,
        "-start_number",
        start,
        "-i",
        src / "%04d.png",
    ]
    chain = f"[0:v]trim=end_frame={count},select='not(mod(n,2))',setpts=N/15/TB,scale={w}:{h}:flags=lanczos"
    if ref:
        inputs += ["-i", ref]
        footer = 36
        if font is None or not font.is_file():
            raise ValueError("Supply a TrueType font for the comparison captions")
        face = font.resolve().as_posix().replace(":", r"\:")
        text = f"drawtext=fontfile='{face}':fontsize=15:fontcolor=0xede9dd:y={h + 9}"
        chain += (
            f"[left];[1:v]scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=0xb6b9ba[right];"
            f"[left][right]hstack=inputs=2,pad=iw:ih+{footer}:0:0:color=0x252622,"
            f"{text}:text='3D  /  Unreal Engine':x=({w}-text_w)/2,"
            f"{text}:text='2D  /  Reference':x={w}+({w}-text_w)/2"
        )
    chain += (
        ",split[a][b];[b]palettegen=reserve_transparent=0:stats_mode=full[p];"
        "[a][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle[g]"
    )
    run(
        ffmpeg,
        *inputs,
        "-filter_complex_threads",
        4,
        "-filter_complex",
        chain,
        "-map",
        "[g]",
        "-r",
        "15",
        "-frames:v",
        count // 2,
        "-loop",
        0,
        "-final_delay",
        7,
        dest,
    )


def export(args):
    src = args.film.resolve()
    info = json.loads((src / "capture.json").read_text(encoding="utf8"))
    if not info["full"] or "CAPTURE COMPLETE" not in (src / "capture.log").read_text(
        encoding="utf8"
    ):
        raise ValueError(
            "Use a completed full-quality capture, not a proof or a partial take"
        )
    for name, count in [("Study", 672), ("HeadTurn", 180)]:
        verify_frames(src, name, count)
    root = args.repo.resolve()
    sys.path.insert(0, str(root / "skills/animate-implement/scripts"))
    from study import build, probe

    dest = args.output.resolve()
    dest.mkdir(parents=True, exist_ok=False)
    movie = dest / "Edda-Vale.mp4"
    web = dest / "Edda-Vale-Web.mp4"
    turn = dest / "Head-Turn.mp4"
    for source, filename, frames, width, crf in [
        ("Study", web, 672, 648, 21),
        ("Study", movie, 672, 1080, 16),
        ("HeadTurn", turn, 180, 1080, 16),
    ]:
        encode(args.ffmpeg, src / source, filename, frames, width, crf, filename == web)
        actual = probe(filename, args.ffprobe)
        if actual != (30, frames, width, width * 4 // 3):
            raise ValueError(actual)
        if filename == web:
            film = build(
                web,
                dest / "Edda-Vale.html",
                "Edda Vale",
                "Blender → Unreal Engine 5.9",
                [
                    (0, "Facial motion"),
                    (288, "Whole character"),
                    (480, "Portrait rotation"),
                ],
                143,
                args.ffmpeg,
                args.ffprobe,
            )
            print(film, flush=True)
        print(filename.name, filename.stat().st_size, flush=True)
    for source, filename, start, n, w, ref in [
        ("Study", "Portrait-360.gif", 480, 192, 420, None),
        ("HeadTurn", "Head-Turn.gif", 0, 180, 420, None),
        (
            "Study",
            "Portrait-Comparison.gif",
            480,
            192,
            360,
            root / "examples/edda-vale/images/head-front.png",
        ),
    ]:
        gif(args.ffmpeg, src / source, dest / filename, start, n, w, ref, args.font)
        data = json.loads(
            subprocess.check_output(
                [
                    args.ffprobe,
                    "-v",
                    "error",
                    "-show_streams",
                    "-of",
                    "json",
                    str(dest / filename),
                ]
            )
        )["streams"][0]
        if (
            int(data["nb_frames"]) != n // 2
            or abs(float(data["duration"]) - n / 30) > 0.02
        ):
            raise ValueError(f"{filename} has the wrong frame count or duration")
        print(filename, (dest / filename).stat().st_size, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("film", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument(
        "--font", type=Path, default=Path("C:/Windows/Fonts/segoeui.ttf")
    )
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--ffprobe", default="ffprobe")
    export(parser.parse_args())
