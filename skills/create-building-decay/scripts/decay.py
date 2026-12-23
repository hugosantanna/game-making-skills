"""Generate persistent facade masks in a measured wall coordinate system."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

SAMPLE = dict(width_m=8, height_m=4, ppm=128, seed=1959, wear=0.48,
              paint="#e4bf84", substrate="#997860",
              openings=[[1, 1, 1.8, 1.9], [4.8, 0, 1.6, 3]],
              protected=[[2.9, 2.3, 1.7, .45]], repairs=[[.12, .22, .68, .41]],
              shelter=[[.15, 0, 3.1, 3.2]], leaks=[[3.45, 3.85, .29], [7.35, 3.47, .15]],
              cracks=[[[2.8, 1], [3.1, .78], [3.04, .54], [3.22, .37]]])


def number(v, lo, hi):
    if type(v) not in (int, float) or not lo <= v <= hi:
        raise ValueError(f"Expected {lo} through {hi}, got {v!r}")
    return v


def rgb(s):
    if not isinstance(s, str) or len(s) != 7 or not s.startswith("#"):
        raise ValueError("Use #rrggbb colors")
    return np.array(list(bytes.fromhex(s[1:])), dtype=np.float32) / 255


def build(d, out):
    if set(d) != set(SAMPLE):
        raise ValueError(f"Unexpected or missing fields {set(d) ^ set(SAMPLE)}")
    w, h = (number(d[k], .1, 500) for k in ("width_m", "height_m"))
    ppm = number(d["ppm"], 8, 1024)
    nx, ny = round(w * ppm), round(h * ppm)
    if min(nx, ny) < 2 or nx * ny > 4194304 or max(nx, ny) > 8192:
        raise ValueError("Adjust ppm for a 2 to 8192 pixel side and at most 4 megapixels")
    a = number(d["wear"], 0, 1)
    if type(d["seed"]) is not int or d["seed"] < 0:
        raise ValueError("Use a nonnegative integer seed")
    rng = np.random.default_rng(d["seed"])
    x = (np.arange(nx, dtype="f") + .5)[None, :] * w / nx
    y = h - (np.arange(ny, dtype="f") + .5)[:, None] * h / ny

    def rectangles(key):
        result = np.zeros((ny, nx), bool)
        for left, bottom, width, height in d[key]:
            number(left, 0, w)
            number(bottom, 0, h)
            number(width, 1e-6, w - left + 1e-8)
            number(height, 1e-6, h - bottom + 1e-8)
            result |= (x >= left) & (x < left + width) & (y >= bottom) & (y < bottom + height)
        return result

    def noise(scale):
        grid = rng.random((max(2, round(h / scale)), max(2, round(w / scale))), dtype="f")
        return np.asarray(Image.fromarray(grid).resize((nx, ny), Image.Resampling.BICUBIC))

    def clamp(v):
        return np.clip(v, 0, 1)

    openings = rectangles("openings")
    active = ~(openings | rectangles("protected"))
    repair = rectangles("repairs") & active
    exposure = active & ~rectangles("shelter")
    broad, grit, fine = noise(.21), noise(.037), noise(.009)
    wick = clamp(1 - y / (.24 + .48 * broad + .09 * grit))
    run = np.zeros_like(wick)
    for cx, top, radius in d["leaks"]:
        number(cx, 0, w)
        number(top, 0, h)
        number(radius, .01, w)
        below = top - y
        # A streak ends where the continuous wall ends.
        blocked = np.maximum.accumulate((below >= 0) & ~active, axis=0)
        dx = (x - cx) / radius + .38 * (broad - .5)
        fall = clamp(1 - below / (radius * 14))
        run = np.maximum(run, np.exp(-dx**2 * 1.8) * fall * (below >= 0) * ~blocked)
    line = Image.new("L", (nx, ny))
    pen = ImageDraw.Draw(line)
    for path in d["cracks"]:
        if len(path) < 2:
            raise ValueError("Cracks need two or more points")
        pen.line([(number(u, 0, w) * nx / w, (h - number(v, 0, h)) * ny / h)
                  for u, v in path], fill=255, width=max(1, round(ppm * .004)))
    intensity = a * active * np.where(repair, .14, 1).astype("f")
    fracture = np.asarray(line, dtype="f") / 255 * a * active * ~repair
    damage = np.maximum(wick, run) * intensity
    stain = clamp(damage * (.6 + .5 * grit + .4 * fine))
    chip = clamp((damage * 1.32 + .44 * grit + .36 * fine - .79) * 9) * active
    paint = rgb(d["paint"])
    base = paint * (1 - .33 * stain + .036 * (fine - .5) * intensity)[..., None]
    base = base * (1 - chip[..., None]) + rgb(d["substrate"]) * chip[..., None]
    base = base * (1 - .75 * fracture[..., None]) + .055 * repair[..., None]
    out.mkdir(parents=True, exist_ok=False)

    def save(name, channels):
        Image.fromarray(np.rint(clamp(channels) * 255).astype("uint8")).save(out / name)

    save("albedo.png", base)
    save("damage.png", np.stack([stain, chip, fracture], axis=-1))
    save("surface.png", np.stack([exposure, repair, active, ~openings], axis=-1))
    save("roughness.png", (.68 + .22 * chip + .1 * stain - .09 * repair) * active)
    (out / "wall.json").write_text(json.dumps(d, indent=2), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--brief", type=Path)
    args = parser.parse_args()
    build(json.loads(args.brief.read_text(encoding="utf8")) if args.brief else SAMPLE, args.output)
