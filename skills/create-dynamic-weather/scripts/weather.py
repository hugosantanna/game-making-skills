"""Compile editable weather cues into an offline preview and portable curves."""
import argparse
import base64
import csv
import json
import math
import shutil
from pathlib import Path

HERE = Path(__file__).parent
SAMPLE = [
    # seconds, rain, clouds, horizontal wind (m/s)
    [0, 0, .14, .6], [4, 0, .64, 2], [10, .95, .98, 5],
    [19, .8, .9, 3], [23, 0, .74, 1.5], [35, 0, .15, -.5], [72, 0, .14, .6]
]


def timeline(keys):
    if not isinstance(keys, list) or len(keys) < 2:
        raise ValueError("Supply at least two cues")
    last = -1
    for row in keys:
        if len(row) != 4 or not all(type(n) in (float, int) and math.isfinite(n) for n in row):
            raise ValueError("Use four finite numbers per cue")
        t, rain, cloud, wind = row
        if (last == -1 and t != 0) or not last < t <= 3600 or round(t * 10) != t * 10:
            raise ValueError("Start at zero and increase in tenths of a second up to one hour")
        if not (0 <= rain <= 1 and 0 <= cloud <= 1 and abs(wind) <= 50):
            raise ValueError("Rain and cloud must be in [0,1], wind in [-50,50]")
        last = t
    ground = wall = pool = 0
    j = 1
    for tick in range(round(last * 10) + 1):
        t = tick / 10
        while keys[j][0] < t:
            j += 1
        a, b = keys[j-1], keys[j]
        f = (t - a[0]) / (b[0] - a[0])
        rain, cloud, wind = (u + (v - u) * f for u, v in zip(a[1:], b[1:]))
        # Integrate a fixed step once. Frame rate and scrubbing cannot change a puddle.
        if tick:
            dry = .22 + .78 * (1 - cloud) + .035 * abs(wind)
            ground += .1 * (rain * .68 * (1-ground) - dry * .15 * ground)
            wall += .1 * (rain * (.17 + .024 * abs(wind)) * (1-wall) - dry * .1 * wall)
            pool += .1 * (rain * max(0, ground - .5) * .65 * (1-pool) - dry * .21 * pool)
        yield dict(time=t, rain=rain, cloud=cloud, wind=wind, ground=ground, wall=wall, pool=pool)


def png(path):
    raw = path.read_bytes()
    if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError(f"Expected PNG at {path}")
    return "data:image/png;base64," + base64.b64encode(raw).decode()


def build(keys, out, facade=None, street=None):
    frames = [{k: round(v, 6) for k, v in frame.items()} for frame in timeline(keys)]
    assets = {}
    if facade:
        assets.update(wall=png(facade / "albedo.png"), surface=png(facade / "surface.png"))
    if street:
        assets.update(road=png(street / "dry/albedo.png"), physical=png(street / "rain/physical.png"),
                      access=png(street / "access.png"))
    data = json.dumps(frames, separators=(",", ":"))
    page = (HERE / "preview.html").read_text(encoding="utf8")
    page = page.replace("@FRAMES@", data).replace("@MAPS@", json.dumps(assets))
    page = page.replace("@JS@", (HERE / "sample.js").read_text(encoding="utf8"))
    out.mkdir(parents=True, exist_ok=False)
    (out / "cues.json").write_text(json.dumps(keys, indent=2), encoding="utf8")
    (out / "weather.json").write_text(data, encoding="utf8")
    (out / "index.html").write_text(page, encoding="utf8")
    shutil.copyfile(HERE / "sample.js", out / "sample.js")
    shutil.copyfile(HERE / "three-weather.js", out / "three-weather.js")
    with (out / "weather.csv").open("w", encoding="utf8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(frames[0]))
        writer.writeheader()
        writer.writerows(frames)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    for arg in ("cues", "facade", "street"):
        parser.add_argument("--" + arg, type=Path)
    args = parser.parse_args()
    build(json.loads(args.cues.read_text(encoding="utf8")) if args.cues else SAMPLE,
          args.output, args.facade, args.street)
