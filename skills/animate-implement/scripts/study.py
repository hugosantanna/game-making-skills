"""Pack an existing, silent H.264 animation study into a standalone chapter player."""

import argparse
import base64
from fractions import Fraction
from html import escape
import json
from pathlib import Path
import re
import subprocess


def probe(movie, ffprobe):
    raw = subprocess.check_output(
        [
            ffprobe,
            "-v",
            "error",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(movie),
        ]
    )
    info = json.loads(raw)
    streams = info["streams"]
    if len(streams) != 1 or streams[0]["codec_name"] != "h264":
        raise ValueError("Expected a silent MP4 with a single H.264 video stream")
    video = streams[0]
    if (
        "mp4" not in info["format"]["format_name"].split(",")
        or video["pix_fmt"] != "yuv420p"
    ):
        raise ValueError("Use an MP4 container and yuv420p for browser playback")
    fps = Fraction(video["avg_frame_rate"])
    if fps != Fraction(video["r_frame_rate"]) or not 1 <= fps <= 120:
        raise ValueError("Use a constant frame rate between 1 and 120 fps")
    count = int(video["nb_frames"])
    if abs(Fraction(video["duration"]) * fps - count) > Fraction(1, 10):
        raise ValueError("Video duration and frame count do not agree")
    if float(video.get("start_time", 0)) != 0:
        raise ValueError("Start the video at time zero")
    return fps, count, int(video["width"]), int(video["height"])


def validate(chapters, count, poster):
    if not chapters or chapters[0][0] != 0:
        raise ValueError("The first chapter must start at frame zero")
    previous = -1
    for frame, label in chapters:
        if not previous < frame < count or not label.strip():
            raise ValueError(
                "Chapter frames must increase within the film and have labels"
            )
        previous = frame
    if not 0 <= poster < count:
        raise ValueError("Poster frame is outside the film")


def stamp(seconds):
    ticks = round(seconds * 10)
    minutes, seconds = divmod(ticks, 600)
    suffix = f".{seconds % 10}" if seconds % 10 else ""
    return f"{minutes}:{seconds // 10:02}{suffix}"


def data_url(kind, payload):
    return "data:" + kind + ";base64," + base64.b64encode(payload).decode("ascii")


def still(movie, ffmpeg, frame, fps, width):
    # Seek to a frame boundary. FFmpeg's accurate seek discards earlier keyframes.
    command = [
        ffmpeg,
        "-nostdin",
        "-v",
        "error",
        "-ss",
        f"{float(frame / fps):.8f}",
        "-threads",
        "3",
        "-i",
        str(movie),
        "-frames:v",
        "1",
        "-filter_threads",
        "2",
        "-vf",
        f"scale={width}:-2:flags=lanczos",
        "-f",
        "image2pipe",
        "-vcodec",
        "mjpeg",
        "-q:v",
        "2",
        "pipe:1",
    ]
    jpg = subprocess.check_output(command)
    if not jpg.startswith(b"\xff\xd8") or not jpg.endswith(b"\xff\xd9"):
        raise ValueError(f"Could not decode frame {frame}")
    return data_url("image/jpeg", jpg)


def build(
    movie, output, name, credit, chapters, poster=0, ffmpeg="ffmpeg", ffprobe="ffprobe"
):
    movie, output = Path(movie).resolve(), Path(output).resolve()
    if output.exists():
        raise FileExistsError(output)
    if output.suffix.lower() != ".html" or movie.suffix.lower() != ".mp4":
        raise ValueError("Provide an MP4 source and an unused HTML destination")
    if not name.strip() or not credit.strip():
        raise ValueError("Provide the subject and the verified production credit")
    fps, count, w, h = probe(movie, ffprobe)
    validate(chapters, count, poster)
    buttons = []
    for index, (frame, label) in enumerate(chapters):
        end = chapters[index + 1][0] if index + 1 < len(chapters) else count
        sample = frame + (end - frame) // 6
        thumb = still(movie, ffmpeg, sample, fps, min(120, w))
        buttons.append(
            f'<button type="button" data-frame="{frame}" aria-current="{str(index == 0).lower()}">'
            f'<img alt="" src="{thumb}"><span>{escape(label)}</span>'
            f"<time>{stamp(frame / fps)}</time></button>"
        )
    subs = {
        "NAME": escape(name),
        "CREDIT": escape(credit),
        "DOWNLOAD": escape(movie.name),
        "ASPECT": f"{w}/{h}",
        "LAST": str(count - 1),
        "POSTER": still(movie, ffmpeg, poster, fps, min(w, 960)),
        "RUNTIME": stamp(count / fps),
        "SECONDS": f"{float(count / fps):.4f}".rstrip("0").rstrip("."),
        "FPSRAW": str(float(fps)),
        "FPS": f"{float(fps):.3f}".rstrip("0").rstrip("."),
        "CHAPTERS": "\n".join(buttons),
        "VIDEO": data_url("video/mp4", movie.read_bytes()),
    }
    template = Path(__file__).with_name("study.html").read_text(encoding="utf8")
    page = re.sub(r"@([A-Z]+)@", lambda m: subs[m[1]], template)
    with output.open("x", encoding="utf8", newline="\n") as stream:
        stream.write(page)
    return {
        "frames": count,
        "fps": float(fps),
        "dimensions": [w, h],
        "bytes": output.stat().st_size,
        "output": str(output),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("movie", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--name", required=True)
    parser.add_argument(
        "--credit", required=True, help="Verified source and rendering engine"
    )
    parser.add_argument(
        "--chapter", action="append", nargs=2, metavar=("FRAME", "LABEL"), required=True
    )
    parser.add_argument("--poster", type=int, default=0)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--ffprobe", default="ffprobe")
    args = parser.parse_args()
    chapters = [(int(f), label) for f, label in args.chapter]
    print(
        json.dumps(
            build(
                args.movie,
                args.output,
                args.name,
                args.credit,
                chapters,
                args.poster,
                args.ffmpeg,
                args.ffprobe,
            )
        )
    )


if __name__ == "__main__":
    main()
