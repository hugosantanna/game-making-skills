"""Dimension a prop in three projections. All labels come from structured data."""

import hashlib
import html
import json
import math
import re
import textwrap

AXES = ("width", "depth", "height")
VIEWS = {"front": (0, 0), "right": (90, 0), "top": (0, 90)}
KINDS = ("documented", "specified", "estimated", "unknown")
ORIGIN = "Center of the resting bounding box in X and Y, bottom in Z. Front is −Y, right +X, up +Z."
PATH = re.compile(r"[MmLlHhVvCcSsQqTtAaZz0-9., +\-\n]+")
esc = html.escape


def need(ok, message):
    if not ok:
        raise ValueError(f"Blueprint: {message}")


def number(n):
    return type(n) in (int, float) and math.isfinite(n)


def string(s):
    return isinstance(s, str) and bool(s.strip())


def matched(records, direction):
    az, el = VIEWS[direction]
    for key, rec in records.items():
        target = rec["shot"].get("target")
        if target and target["azimuth_deg"] == az and target["elevation_deg"] == el:
            return key
    return None


def describe(brief, records, drawing):
    """Convert centimeters once. A missing axis never inherits an invented physical size."""
    need(isinstance(drawing, dict), "drawing.json must be an object")
    dims = {k: round(v * 10, 6) for k, v in (brief.get("dimensions_cm") or {}).items()}
    status = drawing.get("evidence", {})
    need(isinstance(status, dict) and set(status) <= set(dims), "only classify dimensions present in the brief")
    evidence = {k: status.get(k, "specified") if k in dims else "unknown" for k in AXES}
    need(all(evidence[k] in KINDS[:-1] for k in dims), "use documented, specified or estimated for a known size")
    plans = drawing.get("views", {})
    need(isinstance(plans, dict) and set(plans) <= set(VIEWS), "use front, right and top projections")
    if plans:
        need(len(dims) == 3 and drawing.get("bounds_mm") == dims,
             "drawing bounds_mm must match all three resting dimensions in the brief")
    views = {}
    for direction in VIEWS:
        spec = plans.get(direction, {})
        need(isinstance(spec, dict), f"invalid drawing for {direction}")
        key = matched(records, direction)
        source = records.get(key)
        outlines, details = spec.get("outline", []), spec.get("details", [])
        for paths in (outlines, details):
            need(isinstance(paths, list) and all(string(p) and p.strip().startswith(("M", "m"))
                 and PATH.fullmatch(p) for p in paths), f"expected numeric SVG paths in {direction}")
        need(not details or outlines, f"draw an outline before detailing {direction}")
        need(all(p.strip().lower().endswith("z") and len(re.findall(r"[0-9]+(?:\.[0-9]+)?", p)) >= 4
                 for p in outlines), f"close each {direction} outline with Z and describe its perimeter")
        if spec:
            need(outlines and string(spec.get("basis")), f"record how the {direction} outline was drawn")
        views[direction] = dict(id=key, file=source["file"] if source else None,
                                sha256=source["sha256"] if source else None,
                                origin="provided" if source and source["source"] else "generated" if source else None,
                                outline=outlines, details=details, basis=spec.get("basis"))
    features = drawing.get("features", [])
    need(isinstance(features, list) and len(features) <= 6, "give up to six critical construction notes")
    for f in features:
        need(isinstance(f, dict) and string(f.get("label")) and string(f.get("basis"))
             and f.get("status") in KINDS, "require a label, status and basis for each feature")
        point, value = f.get("point_mm"), f.get("value_mm")
        if f["status"] == "unknown":
            need(value is None and point is None, "unknown features cannot carry guessed measurements")
        elif point is not None:
            need(len(dims) == 3 and isinstance(point, list) and len(point) == 3 and all(number(n) for n in point)
                 and abs(point[0]) <= dims["width"]/2 and abs(point[1]) <= dims["depth"]/2
                 and 0 <= point[2] <= dims["height"], "place each XYZ landmark inside the resting bounds")
            need(value is None, "use a separate entry for a length")
        else:
            need(number(value) and value > 0, "give a positive measurement or mark it unknown")
    outlines_ready = all(view["outline"] for view in views.values())
    return dict(schema=1, name=brief["name"], unit="mm", origin=ORIGIN, rest_state=brief["rest_state"],
                front=brief["front"], contact=brief["contact"], dimensions_mm=dims, evidence=evidence,
                dimension_basis=brief.get("dimension_basis", "No physical dimensions supplied."),
                status="dimensioned" if outlines_ready else "reference layout", views=views, features=features,
                caution="Outlines are interpretations. Check joints, clearances and hidden surfaces before fabrication.")


def require_drawing(manifest):
    bp = manifest.get("blueprint")
    need(bp and bp["status"] == "dimensioned", "finish all three outlines and resting dimensions")


def generate(brief, records, drawing):
    if drawing is None and not all(matched(records, d) for d in VIEWS):
        return {}, None
    spec = describe(brief, records, drawing if drawing is not None else {})
    files = {"blueprint.json": json.dumps(spec, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
             "blueprint.svg": render(spec)}
    meta = dict(status=spec["status"], unit="mm", drawing="blueprint.svg", data="blueprint.json",
                sha256={k: hashlib.sha256(v.encode("utf-8")).hexdigest() for k, v in files.items()})
    return files, meta


def render(bp):
    dims = bp["dimensions_mm"]
    scaled = len(dims) == 3
    w, d, h = [dims[k] if scaled else 100 for k in AXES]
    k = min(811 / (w + d), 684 / (h + d))
    gap_x, gap_y = 99, 106
    x = 106 + (811 - k * (w + d)) / 2
    y = 184 + (684 - k * (h + d)) / 2
    rx, ty = x + k*w + gap_x, y + k*h + gap_y
    dark, light, accent, warm = "#0c363e", "#6b9697", "#006c75", "#ad552c"
    doc = ['<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
           'viewBox="0 0 1500 1060" width="1500" height="1060" role="img">',
           f'<title>{esc(bp["name"])} · Resting dimensions</title>',
           '<defs><pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse">'
           '<path d="M24 0H0V24" stroke="#d8e4e0" stroke-width=".8" fill="none"/></pattern>'
           '<marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
           'orient="auto-start-reverse"><path d="M0 1L10 5L0 9Z" fill="#006c75"/></marker></defs>',
           '<rect width="1500" height="1060" fill="#f6f7f0"/>',
           '<rect x="22" y="22" width="1456" height="1016" fill="none" stroke="#0c363e" stroke-width="1.4"/>',
           '<path d="M22 110H1478M1060 110V1038" stroke="#0c363e" fill="none"/>',
           '<rect x="23" y="111" width="1036" height="926" fill="url(#grid)"/>']
    add = doc.append

    def label(ax, ay, caption, size=16, color=dark, anchor="start", bold=False, mono=False, extra=""):
        font = "Consolas,monospace" if mono else "Arial,sans-serif"
        add(f'<text x="{ax:.3f}" y="{ay:.3f}" fill="{color}" font-family="{font}" font-size="{size}" '
            f'text-anchor="{anchor}" font-weight="{600 if bold else 400}" {extra}>{esc(str(caption))}</text>')

    def lines(ay, caption, limit=41, height=20, size=16, color=dark, ax=1090):
        for line in textwrap.wrap(caption, limit):
            label(ax, ay, line, size, color)
            ay += height
        return ay

    def line(x1, y1, x2, y2, color=light, extra=""):
        add(f'<path d="M{x1:.3f} {y1:.3f} L{x2:.3f} {y2:.3f}" stroke="{color}" fill="none" {extra}/>')

    def measure(a, b, at, key, vertical=False):
        extent = dims.get(key)
        shade = warm if bp["evidence"][key] == "estimated" else accent
        length = b - a
        angle = -90 if vertical else 0
        dx, dy = (at, b) if vertical else (a, at)
        add(f'<g transform="translate({dx:.3f} {dy:.3f}) rotate({angle})">')
        if scaled and length > 34:
            for xx in (0, length):
                line(xx, -7, xx, 29, shade)
            line(0, 0, length, 0, shade, 'marker-start="url(#a)" marker-end="url(#a)" stroke-width="1.6"')
        value = ("~" if shade == warm else "") + f"{extent:g} mm" if extent else key + " unknown"
        label(length/2, -8, value, 19, shade, "middle", True, True)
        add("</g>")

    label(53, 82, bp["name"], min(41, 1310 / max(1, len(bp["name"]))), bold=True)
    label(1444, 60, "PROP   /   " + bp["status"].upper(), 18, accent, "end", True, True)
    label(1444, 87, "Resting state  ·  millimeters" if scaled else "Scale unresolved  ·  schematic only",
          18, dark, "end")
    if scaled:
        for xx in (x, x + w*k):
            line(xx, y, xx, ty + d*k, light, 'stroke-dasharray="6 5"')
        for yy in (y, y + h*k):
            line(x, yy, rx + d*k, yy, light, 'stroke-dasharray="6 5"')
    measure(x, x+w*k, y-28, "width")
    measure(rx, rx+d*k, y-28, "depth")
    measure(y, y+h*k, x-28, "height", True)

    def view(key, ox, oy, width, height, number):
        v = bp["views"][key]
        width_px, height_px = width*k, height*k
        add(f'<rect x="{ox}" y="{oy}" width="{width_px}" height="{height_px}" stroke="#789998" '
            'stroke-dasharray="5 6" fill="none"/>')
        if v["outline"]:
            add(f'<g transform="translate({ox:.3f} {oy:.3f}) scale({k:.6g})" fill-rule="evenodd" '
                f'stroke="{dark}" stroke-linejoin="round" stroke-linecap="round">')
            for path in v["outline"]:
                add(f'<path d="{path}" fill="#edf1e8" stroke-width="{2.5/k:.4g}"/>')
            for path in v["details"]:
                add(f'<path d="{path}" stroke-width="{1.3/k:.4g}" fill="none"/>')
            add('</g>')
        elif v["file"]:
            add(f'<image x="{ox}" y="{oy}" width="{width_px}" height="{height_px}" '
                f'preserveAspectRatio="xMidYMid meet" xlink:href="{esc(v["file"])}"/>')
        else:
            label(ox+width_px/2, oy+height_px/2, "View missing", 15, warm, "middle")
        label(ox, oy+height_px+24, f"0{number}  /  {key.upper()}", 16, accent, bold=True, mono=True)
        if not v["outline"] and v["file"]:
            label(ox, oy+height_px+44, v["origin"].capitalize() + " · uncalibrated", 14, warm)
        for n, f in enumerate(bp["features"]):
            if not f.get("point_mm"):
                continue
            xx, yy, zz = f["point_mm"]
            vx, vy = {"front": (w/2+xx, h-zz), "right": (d/2+yy, h-zz), "top": (w/2+xx, d/2-yy)}[key]
            px, py = ox+vx*k, oy+vy*k
            color = warm if f["status"] == "estimated" else accent
            add(f'<circle cx="{px}" cy="{py}" r="5" fill="#f6f7f0" stroke="{color}" stroke-width="2"/>')
            dx = -22 if vx > width*.7 else 22
            dy = 23 if vy < height*.3 else -23
            line(px, py, px+dx, py+dy, color)
            add(f'<circle cx="{px+dx}" cy="{py+dy}" r="11" fill="{color}"/>')
            label(px+dx, py+dy+5, chr(65+n), 14, "white", "middle", True)

    view("front", x, y, w, h, 1)
    view("right", rx, y, d, h, 2)
    view("top", x, ty, w, d, 3)
    label(1090, 153, "RESTING SIZE", 17, accent, bold=True, mono=True)
    for i, axis in enumerate(AXES):
        yy = 193 + i*36
        label(1090, yy, axis.capitalize(), 19)
        label(1320, yy, f"{dims[axis]:g} mm" if axis in dims else "—", 20, dark, "end", True, True)
        label(1446, yy, bp["evidence"][axis], 15, accent if bp["evidence"][axis] in KINDS[:2] else warm, "end")
    yy = lines(299, bp["dimension_basis"], 43)
    line(1090, yy+3, 1446, yy+3)
    label(1090, yy+39, "ORIENTATION", 17, accent, bold=True, mono=True)
    yy = lines(yy+70, bp["front"] + " " + bp["rest_state"], 44)
    yy = lines(yy+7, bp["contact"], 44)
    line(1090, yy+3, 1446, yy+3)
    label(1090, yy+39, "CONSTRUCTION", 17, accent, bold=True, mono=True)
    yy += 73
    for j, f in enumerate(bp["features"]):
        shade = warm if f["status"] in ("estimated", "unknown") else accent
        label(1090, yy, f"{chr(65+j)}   {f['label']}", 17, bold=True)
        label(1446, yy, f["status"], 15, shade, "end")
        yy += 22
        if f.get("point_mm"):
            label(1090, yy, "XYZ  " + " / ".join(f"{v:g}" for v in f["point_mm"]) + " mm", 15, shade, mono=True)
            yy += 20
        if f.get("value_mm"):
            label(1090, yy, f"{f['value_mm']:g} mm", 15, shade, mono=True)
            yy += 20
        yy = lines(yy, f["basis"], 48, 18, 15) + 13
    if not bp["features"]:
        yy = lines(yy, "No joint measurements supplied. Confirm wall thickness and clearance separately.", 43)
    note = "XYZ from the bottom center of the bounds. +X right, +Y back, +Z up." if scaled else "Do not scale from these views."
    yy = lines(max(yy+6, 902), note, 45, 19, 15, accent)
    yy = lines(yy+7, bp["caution"] if bp["status"] == "dimensioned" else
               "Reference layout only. Source images keep their original crops. Draw the projections before modeling.",
               46, 19, 15, warm)
    if yy > 1033:
        height = yy+32
        doc[0] = doc[0].replace('1500 1060', f'1500 {height}').replace('height="1060"', f'height="{height}"')
        doc[3] = doc[3].replace('1060', str(height))
        doc[4] = doc[4].replace('1016', str(height-44))
        doc[5] = doc[5].replace('1038', str(height-22))
    add("</svg>")
    return "\n".join(doc) + "\n"
