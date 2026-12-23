"""Read a Regia F12 pair without executing the sidecar or changing a frame."""
import hashlib
import json
import math
import re
import struct
from pathlib import Path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def stamp(path):
    return sha(Path(path).read_bytes())


def save(path, data):
    with Path(path).open("x", encoding="utf-8", newline="\n") as out:
        json.dump(data, out, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        out.write("\n")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def finite(x):
    v = float(x)
    check(math.isfinite(v), "Nonfinite capture value")
    return v


def read_photo(path):
    path = Path(path)
    check(path.suffix.lower() in (".png", ".txt"), "Use the .png or .txt from one F12 pair")
    png, txt = path.with_suffix(".png"), path.with_suffix(".txt")
    raw, meta = png.read_bytes(), txt.read_bytes()
    check(raw[:8] == b"\x89PNG\r\n\x1a\n" and raw[12:16] == b"IHDR", "Expected F12 PNG")
    size = struct.unpack(">II", raw[16:24])
    lines = meta.decode("utf-8-sig").splitlines()
    check(lines and re.fullmatch(r"Regia v\d+.*", lines[0]), "Expected Regia sidecar")
    fields = {}
    for row in lines[1:]:
        if not row.strip():
            continue
        k, sep, value = row.partition("=")
        check(sep and k not in fields, "Missing or repeated photo field")
        fields[k] = value.strip()
    view = tuple(int(v) for v in fields["viewport"].lower().split("x"))
    check(view == size and min(view) > 0, "F12 image size differs from sidecar")
    loc = [finite(x) for x in fields["metres"].split(",")]
    check(len(loc) == 3, "Need eye XYZ in metres")
    lens = {k: finite(fields[k]) for k in ("pitch", "yaw", "roll", "fov")}
    check(0 < lens["fov"] < 180, "Invalid horizontal field of view")
    return dict(stem=png.stem, png_sha256=sha(raw), txt_sha256=sha(meta),
                build=lines[0], viewport=list(size), eye_m=loc, **lens,
                context={k: v for k, v in fields.items() if k not in
                         ("viewport", "metres", "pitch", "yaw", "roll", "fov")})


def axes(photo):
    # +X forward, +Y right, +Z up. Unreal pitch increases upwards.
    p, a, r = (math.radians(photo[k]) for k in ("pitch", "yaw", "roll"))
    s, c = math.sin, math.cos
    forward = (c(p)*c(a), c(p)*s(a), s(p))
    right = (s(r)*s(p)*c(a) - c(r)*s(a), s(r)*s(p)*s(a) + c(r)*c(a), -s(r)*c(p))
    up = (-(c(r)*s(p)*c(a) + s(r)*s(a)), s(r)*c(a) - c(r)*s(p)*s(a), c(r)*c(p))
    return forward, right, up


def project(photo, point):
    d = [a-b for a, b in zip(point, photo["eye_m"])]
    z, x, y = (sum(a*b for a, b in zip(axis, d)) for axis in axes(photo))
    if z <= .001:
        return None
    w, h = photo["viewport"]
    f = w / (2 * math.tan(math.radians(photo["fov"])/2))
    return (w/2 + x*f/z, h/2 - y*f/z, z)


def manifest(photos):
    poses = [read_photo(p) for p in photos]
    check(len({p["png_sha256"] for p in poses}) == len(poses), "Duplicate F12 frame")
    return poses
