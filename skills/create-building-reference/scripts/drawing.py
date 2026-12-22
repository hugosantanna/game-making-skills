"""Convert a corner study into a labeled metric drawing and 3D control points."""

from html import escape
from itertools import accumulate
import argparse
import hashlib
import json
import math
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, data):
    text = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")


def sheet(b):
    w, d, h = b["size"]
    r, levels = b["radius"], b["levels"]
    scale = min(320 / max(w, d), 315 / max(d, h))
    items = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1260 590">',
        '<rect width="1260" height="590" fill="#f9f6ed"/>',
        '<g font-family="Arial,sans-serif" fill="#163849">',
    ]

    def label(x, y, value, size=14, align="start", ink="#163849"):
        items.append(
            f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{align}" fill="{ink}">{escape(str(value))}</text>'
        )

    def path(data, fill="none", stroke="#163849", weight=1.3):
        items.append(f'<path d="{data}" stroke="{stroke}" stroke-width="{weight}" fill="{fill}"/>')

    label(42, 43, b["name"], 27)
    label(1218, 41, f"{b['year']}   /   ENVELOPE STUDY     •     METRES", 15, "end")
    path("M42 66H1218")
    for col, (face, length) in enumerate([("front", w), ("side", d), ("plan", w)]):
        x, y = 62 + 414 * col, 443
        width, depth, rad = length * scale, d * scale, r * scale
        label(x, 101, ["01   Avenue elevation", "02   Return elevation", "03   Plan · +Y up"][col], 18)
        if face == "plan":
            path(
                f"M{x + rad} {y}H{x + width}V{y - depth}H{x}V{y - rad}A{rad} {rad} 0 0 0 {x + rad} {y}Z",
                "#e2eae7",
            )
            label(x + width / 2, y - depth / 2, f"R {r:.2f} m", 15, "middle")
            label(x + width / 2, y - depth / 2 + 22, "rear extent assumed", 13, "middle")
            path(f"M{x - 6} {y}h12m-6 -6v12", stroke="#ae452d", weight=2)
        else:
            for z0, z1 in zip(levels, levels[1:]):
                a, height = y - z1 * scale, (z1 - z0) * scale
                path(f"M{x} {a}h{width}v{height}h{-width}Z", "#eee9da")
                for pos, span in zip([0] + b["runs"][face], [r] + b[face]):
                    left, bay = x + pos * scale, span * scale
                    inner = bay * (0.80 if z0 == 0 else 0.54)
                    path(f"M{left} {a}v{height}", stroke="#8d9b99")
                    path(
                        f"M{left + (bay - inner) / 2} {a + 0.19 * height}h{inner}v{0.69 * height}h{-inner}Z",
                        "#bacfcd",
                    )
                label(x - 6, a + 4, f"{z1:g}", 11, "end")
            for pos in b["runs"][face]:
                path(f"M{x + pos * scale} {y + 4}v8", stroke="#ae452d")
        path(f"M{x} 458v8m0 -4h{width}m0 -4v8", stroke="#ae452d")
        label(x + width / 2, 485, f"{length:.2f} m", 15, "middle", "#ae452d")
    path("M42 515H1218")
    label(42, 541, b["notes"], 14)
    label(
        42,
        564,
        "Windows are diagrammatic. Red cross marks the virtual street corner. See the JSON for bay widths and evidence.",
        13,
    )
    return "\n".join(items + ["</g></svg>"])


def run(args):
    b, site, evidence = map(read, (args.building, args.site, args.evidence))
    require(site["unit"] == "m" and b["year"] == evidence["year"], "Unit or date mismatch")
    require(
        set(b["claims"]) == {"plan", "corner", "sign", "heights", "road"},
        "Identify evidence for each feature",
    )
    b["basis"] = {k: evidence["claims"][v] for k, v in b["claims"].items()}
    require(site["source"] in b["basis"]["plan"]["sources"], "Plan and map use different sources")
    r = b["radius"]
    require(math.isfinite(r) and r >= 1, "Need a rounded corner of at least 1 m")
    for name in ("front", "side", "heights"):
        require(b[name] and all(math.isfinite(v) and v >= 1.8 for v in b[name]), f"Invalid {name}")
    require(type(b["sign_bays"]) is int and 0 < b["sign_bays"] <= len(b["front"]), "Invalid sign span")
    b["levels"] = list(accumulate(b["heights"], initial=0))
    runs = {face: list(accumulate(b[face], initial=r)) for face in ("front", "side")}
    b["size"] = [runs["front"][-1], runs["side"][-1], b["levels"][-1]]
    require(
        abs(b["size"][0] - site["span_m"]) <= b["span_tolerance_m"], "Check the frontage against the survey"
    )
    depth = max(point[1] for point in site["outline"])
    require(abs(b["size"][1] - depth) <= b["span_tolerance_m"], "Check the return against the survey")
    b.update(unit="m", runs=runs, site=site, evidence_sha256=digest(args.evidence))
    points = {}
    for level, z in enumerate(b["levels"]):
        mid = r * (1 - 2**-0.5)
        points[f"curve.{level}"] = [mid, mid, z]
        for face, chain in runs.items():
            for i, x in enumerate(chain):
                points[f"{face}.{i}.{level}"] = [x, 0, z] if face == "front" else [0, x, z]
    b["anchors"] = points
    svg = sheet(b)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "blueprint.svg").write_text(svg, encoding="utf-8")
    save(args.output / "blueprint.json", b)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("building", type=Path)
    parser.add_argument("site", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("output", type=Path)
    run(parser.parse_args())
