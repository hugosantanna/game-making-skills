"""Prepare game or Blender stills for an art review. Local files only.

study.py sheet IMAGE OUT      full frame, greyscale, three values, squint, plus nine native crops
study.py pair BEFORE AFTER OUT   matched views side by side with a difference map

The numbers printed here describe the picture. They do not judge it.
"""
import argparse
import colorsys
import json
import sys
from pathlib import Path

try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
except ImportError:
    sys.exit("Needs Pillow and NumPy: python -m pip install pillow numpy")

PANEL = (1280, 720)


def load(path):
    with Image.open(path) as im:
        return im.convert("RGB")


def fit(im, size=PANEL):
    im = im.copy()
    im.thumbnail(size, Image.LANCZOS)
    return im


def luma(rgb):
    return rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


def numbers(im):
    a = np.asarray(fit(im), dtype=np.float32) / 255
    y = luma(a)
    out = {
        "pixels": list(im.size),
        "near_black_percent": round(float((y < 0.02).mean() * 100), 2),
        "near_white_percent": round(float((y > 0.98).mean() * 100), 2),
        "value_p5_p50_p95": [round(float(v), 3) for v in np.percentile(y, [5, 50, 95])],
    }
    # Shade and light are compared because flat or over-blue shade is a common fault.
    low, high = np.percentile(y, [35, 80])
    for name, mask in (("shade", (y <= low) & (y > 0.02)), ("light", (y >= high) & (y < 0.98))):
        if mask.any():
            r, g, b = (float(v) for v in a[mask].mean(axis=0))
            h, s, v = colorsys.rgb_to_hsv(r, g, b)
            out[name] = {"mean_rgb": [round(c, 3) for c in (r, g, b)],
                         "hue_degrees": round(h * 360), "saturation": round(s, 3)}
    return out


def label(im, text):
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 12 + 7 * len(text), 22), fill=(0, 0, 0))
    d.text((6, 5), text, fill=(255, 255, 255))
    return im


def grid(panels, columns=2):
    w = max(p.width for p in panels)
    h = max(p.height for p in panels)
    rows = -(-len(panels) // columns)
    sheet = Image.new("RGB", (w * columns, h * rows))
    for i, p in enumerate(panels):
        sheet.paste(p, ((i % columns) * w, (i // columns) * h))
    return sheet


def sheet(args):
    im = load(args.image)
    args.out.mkdir(parents=True, exist_ok=True)
    small = fit(im)
    grey = small.convert("L")
    soft = np.asarray(grey.filter(ImageFilter.GaussianBlur(4)))
    cuts = np.percentile(soft, [33, 67])
    values = Image.fromarray(np.choose(np.digitize(soft, cuts), [30, 128, 225]).astype(np.uint8))
    squint = small.resize((64, max(1, round(64 * small.height / small.width))), Image.BOX)
    squint = squint.resize(small.size, Image.BICUBIC)
    grid([label(small.copy(), "FULL"), label(grey.convert("RGB"), "GREY"),
          label(values.convert("RGB"), "THREE VALUES"), label(squint, "SQUINT")]
         ).save(args.out / "sheet.jpg", quality=90)
    # Native pixels. Problems that vanish when a 4K frame is shrunk show here.
    w, h = im.size
    for row in range(3):
        for col in range(3):
            box = (w * col // 3, h * row // 3, w * (col + 1) // 3, h * (row + 1) // 3)
            im.crop(box).save(args.out / f"crop-{'ABC'[row]}{col + 1}.jpg", quality=92)
    result = numbers(im)
    (args.out / "numbers.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


def pair(args):
    a, b = load(args.before), load(args.after)
    if a.size != b.size:
        sys.exit(f"Views do not match: {a.size} and {b.size}. Capture the same camera and size.")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    fa, fb = fit(a), fit(b)
    diff = np.abs(luma(np.asarray(fa, np.float32)) - luma(np.asarray(fb, np.float32)))
    heat = Image.fromarray(np.clip(diff * 3, 0, 255).astype(np.uint8)).convert("RGB")
    grid([label(fa, "BEFORE"), label(fb, "AFTER"), label(heat, "DIFFERENCE X3")]).save(args.out, quality=90)
    print(json.dumps({"changed_percent": round(float((diff > 8).mean() * 100), 1),
                      "before": numbers(a), "after": numbers(b)}, indent=2))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    c = p.add_subparsers(dest="command", required=True)
    s = c.add_parser("sheet")
    s.add_argument("image", type=Path)
    s.add_argument("out", type=Path)
    s.set_defaults(run=sheet)
    s = c.add_parser("pair")
    s.add_argument("before", type=Path)
    s.add_argument("after", type=Path)
    s.add_argument("out", type=Path, help="Output JPG")
    s.set_defaults(run=pair)
    args = p.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
