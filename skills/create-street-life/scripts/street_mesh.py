"""Handmade low-poly props, figures and scenery for blender_street.py.

Conventions: metres, +Z up, ground at 0. An item is modelled around its own ground
centre with its front toward local -Y (the street centre for the left side). The caller
turns right-side objects by 180 degrees.
"""
import colorsys
import math
import random
import re
from collections import namedtuple

import bmesh
import bpy
from mathutils import Matrix, Vector

TAU = math.tau
Mat = namedtuple("Mat", "color rough metal glow", defaults=(0.8, 0.0, 0.0))

# ---------------------------------------------------------------- colour


def rgb(color):
    return tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))


def to_hex(values):
    return "#" + "".join(f"{round(max(0, min(1, v)) * 255):02X}" for v in values)


def mix(a, b, t):
    return to_hex(x + (y - x) * t for x, y in zip(rgb(a), rgb(b)))


def shade(color, amount):
    """amount > 0 lightens, < 0 darkens."""
    return mix(color, "#FFFFFF" if amount > 0 else "#000000", abs(amount))


def hue_shift(color, turn, sat=1.0):
    h, l, s = colorsys.rgb_to_hls(*rgb(color))
    return to_hex(colorsys.hls_to_rgb((h + turn) % 1, l, min(1, s * sat)))


def linear(color):
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb(color))


WOOD = Mat("#7A5637", 0.85)
WOOD_DARK = Mat("#4E3826", 0.85)
IRON = Mat("#3B3C3F", 0.45, 0.8)
LEATHER = Mat("#4A3021", 0.7)
CREAM = Mat("#E6DAC0", 0.9)


def material(spec):
    name = f"MAT_{spec.color[1:]}_{round(spec.rough * 100)}_{round(spec.metal * 100)}"
    if spec.glow:
        name += f"_glow{spec.glow:g}"
    found = bpy.data.materials.get(name)
    if found:
        return found
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    color = (*linear(spec.color), 1.0)
    mat.diffuse_color = color
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Roughness"].default_value = spec.rough
    shader.inputs["Metallic"].default_value = spec.metal
    if spec.glow:
        shader.inputs["Emission Color"].default_value = color
        shader.inputs["Emission Strength"].default_value = spec.glow
        # The glowing glass must not block the point light that sits inside it.
        output = next(n for n in nodes if n.type == "OUTPUT_MATERIAL")
        path = nodes.new("ShaderNodeLightPath")
        clear = nodes.new("ShaderNodeBsdfTransparent")
        blend = nodes.new("ShaderNodeMixShader")
        links.new(path.outputs["Is Shadow Ray"], blend.inputs[0])
        links.new(shader.outputs[0], blend.inputs[1])
        links.new(clear.outputs[0], blend.inputs[2])
        links.new(blend.outputs[0], output.inputs["Surface"])
    return mat


# ---------------------------------------------------------------- mesh builder


class Builder:
    def __init__(self):
        self.verts, self.faces, self.mats = [], [], []
        self.m = Matrix.Identity(4)

    def add(self, verts, faces, mat):
        base = len(self.verts)
        self.verts.extend(self.m @ Vector(v) for v in verts)
        self.faces.extend(tuple(base + i for i in f) for f in faces)
        self.mats.extend([mat] * len(faces))

    def at(self, x=0, y=0, z=0, turn=0, tilt=0, roll=0):
        """Context manager: nested local frame."""
        return _Frame(self, Matrix.Translation((x, y, z)) @ Matrix.Rotation(turn, 4, "Z")
                      @ Matrix.Rotation(tilt, 4, "X") @ Matrix.Rotation(roll, 4, "Y"))

    def box(self, x, y, z, sx, sy, sz, mat, taper=1.0):
        """Box centred on x, y standing on z; taper scales the top."""
        v = [(x + i * sx / 2 * t, y + j * sy / 2 * t, z + k)
             for k, t in ((0, 1), (sz, taper)) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        self.add(v, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat)

    def loft(self, rings, mat, n=10, caps=True, arc=None, phase=0.0):
        """Rings of (cx, cy, z, rx, ry). arc=(start, end) leaves an open shell."""
        start, end = arc or (0, TAU)
        count = n + 1 if arc else n
        verts = [(cx + math.cos(a) * rx, cy + math.sin(a) * ry, z)
                 for cx, cy, z, rx, ry in rings
                 for a in (start + phase + (end - start) * i / n for i in range(count))]
        faces = [(r * count + i, r * count + (i + 1) % count,
                  (r + 1) * count + (i + 1) % count, (r + 1) * count + i)
                 for r in range(len(rings) - 1) for i in range(n)]
        if caps and not arc:
            faces.append(tuple(reversed(range(count))))
            faces.append(tuple(range((len(rings) - 1) * count, len(rings) * count)))
        self.add(verts, faces, mat)

    def ellipsoid(self, x, y, z, rx, ry, rz, mat, n=8, k=5):
        rings = []
        for i in range(k + 1):
            a = math.pi * (0.06 + 0.88 * i / k)
            rings.append((x, y, z - math.cos(a) * rz / math.cos(math.pi * 0.06),
                          math.sin(a) * rx, math.sin(a) * ry))
        self.loft(rings, mat, n)

    def tube(self, p, q, r1, r2, mat, n=7):
        p, q = Vector(p), Vector(q)
        axis = q - p
        if axis.length < 1e-6:
            return
        old = self.m
        self.m = old @ Matrix.Translation(p) @ axis.to_track_quat("Z", "Y").to_matrix().to_4x4()
        self.loft([(0, 0, 0, r1, r1), (0, 0, axis.length, r2, r2)], mat, n)
        self.m = old

    def path(self, points, r, mat, n=6):
        for p, q in zip(points, points[1:]):
            self.tube(p, q, r, r, mat, n)

    def sheet(self, grid, mats, thick=0.012):
        """Two-sided cloth from rows of points; mats is one Mat or one per column strip."""
        cols = len(grid[0])
        flat = [Vector(p) for row in grid for p in row]
        lift = Vector((0, 0, 0))
        a, b, c = flat[0], flat[1], flat[cols]
        lift = (b - a).cross(c - a).normalized() * thick
        for i in range(cols - 1):
            strip, faces = [], []
            for row in range(len(grid)):
                p, q = Vector(grid[row][i]), Vector(grid[row][i + 1])
                strip += [p, q, p + lift, q + lift]
            for row in range(len(grid) - 1):
                o, u = row * 4, row * 4 + 4
                faces += [(o, o + 1, u + 1, u), (o + 2, u + 2, u + 3, o + 3),
                          (o, u, u + 2, o + 2), (o + 1, o + 3, u + 3, u + 1)]
            e = (len(grid) - 1) * 4
            faces += [(0, 2, 3, 1), (e, e + 1, e + 3, e + 2)]
            self.add(strip, faces, mats[i % len(mats)] if isinstance(mats, list) else mats)

    def bounds(self):
        return ([min(v[i] for v in self.verts) for i in range(3)],
                [max(v[i] for v in self.verts) for i in range(3)])

    def fit(self, w, d, h, stretch=True):
        """Exactly fill w x d x h (props), or scale by height and only squeeze sideways (people)."""
        lo, hi = self.bounds()
        size = [max(b - a, 1e-9) for a, b in zip(lo, hi)]
        if stretch:
            s = (w / size[0], d / size[1], h / size[2])
        else:
            k = h / size[2]
            s = (min(k, w / size[0]), min(k, d / size[1]), k)
        self.verts = [Vector(((v.x - (lo[0] + hi[0]) / 2) * s[0],
                              (v.y - (lo[1] + hi[1]) / 2) * s[1], (v.z - lo[2]) * s[2]))
                      for v in self.verts]
        return s

    def object(self, name, collection):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts, [], self.faces)
        order = list(dict.fromkeys(self.mats))
        slot = {m: i for i, m in enumerate(order)}
        for m in order:
            mesh.materials.append(material(m))
        mesh.polygons.foreach_set("material_index", [slot[m] for m in self.mats])
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        return obj


class _Frame:
    def __init__(self, builder, matrix):
        self.b, self.matrix = builder, matrix

    def __enter__(self):
        self.old = self.b.m
        self.b.m = self.old @ self.matrix
        return self.b

    def __exit__(self, *_):
        self.b.m = self.old


# ---------------------------------------------------------------- goods by trade

TRADES = (
    ("bread", ("bak", "bread", "pastr", "mill")),
    ("fish", ("fish", "oyster", "sea")),
    ("meat", ("butch", "meat", "poult")),
    ("cheese", ("chees", "dairy", "milk")),
    ("flowers", ("flower", "florist", "garden", "herb", "apothec")),
    ("spice", ("spice", "salt", "grain", "seed", "corn")),
    ("pots", ("pott", "ceram", "clay", "jar", "oil", "wine", "brew", "tavern", "cook", "inn", "stew", "soup")),
    ("cloth", ("cloth", "textil", "tailor", "weav", "dye", "draper", "wool", "silk", "laund")),
    ("metal", (r"\w*smith", "metal", "iron", "tool", "forge", "farrier", "tinker")),
    ("books", ("book", "scrib", "paper", "print")),
    ("fruit", ("fruit", "veg", "grocer", "produce", "farm", "green", "orchard", "food")),
)
FRUIT = ("#C4452F", "#D98A2B", "#7E9A3C", "#D8B53A", "#8A3B52", "#5E7D3A")


def mentions(text, *keys):
    """True if any word in text starts with one of the keys."""
    return any(re.search(r"\b" + key, text.lower()) for key in keys)


def trade_goods(trade, role=""):
    """The trade decides the wares; the role only helps when the trade says nothing."""
    for text in (trade, role):
        for name, keys in TRADES:
            if mentions(text, *keys):
                return name
    return "mixed"


def goods(b, trade, x0, x1, y0, y1, z, top, rng, color):
    """Fill a rectangle with merchandise, no taller than top above z."""
    w, d = x1 - x0, y1 - y0
    if min(w, d, top) < 0.03:
        return
    natural = {"fruit": 0.11, "spice": 0.26, "bread": 0.24, "fish": 0.24, "meat": 0.26, "cheese": 0.27,
               "flowers": 0.2, "pots": 0.2, "cloth": 0.34, "metal": 0.26, "books": 0.24}.get(trade, 0.25)
    cell = max(natural, math.sqrt(w * d / 160))
    nx, ny = max(1, int(w / cell)), max(1, int(d / cell))
    cx, cy = w / nx, d / ny
    r = min(cx, cy) / 2
    patch = rng.randrange(len(FRUIT))
    for i in range(nx):
        for j in range(ny):
            x, y = x0 + (i + 0.5) * cx, y0 + (j + 0.5) * cy
            u = rng.random()
            t = min(top, r * 2) * (0.8 + 0.2 * u)
            turn = rng.uniform(-0.25, 0.25)
            if trade == "fruit":
                kind = Mat(FRUIT[(patch + int(i * cell / 0.36)) % len(FRUIT)], 0.5)
                crown = 1 - max(abs(2 * (i + .5) / nx - 1), abs(2 * (j + .5) / ny - 1))
                lift = max(0, min(top - 2 * r, r * 1.6 * crown))
                b.ellipsoid(x, y, z + lift + min(r, top / 2), r * .98, r * .98, min(r, top / 2), kind, 7, 4)
                if lift > r * .5:
                    b.box(x, y, z, cx, cy, lift + r * .4, kind)
            elif trade == "spice":
                tint = Mat(("#C8742B", "#B23A24", "#D9B54A", "#7C6A35", "#E3D3AE")[(i + j) % 5], 0.95)
                b.loft([(x, y, z, r * .8, r * .8), (x, y, z + t * .45, r * .95, r * .95)], CREAM, 9)
                b.loft([(x, y, z + t * .45, r * .85, r * .85), (x, y, z + t, r * .08, r * .08)], tint, 9)
            elif trade == "bread":
                crust = Mat(("#B9793A", "#A5652C", "#CB9450")[int(u * 3)], 0.8)
                with b.at(x, y, z, turn):
                    if (i + patch) % 3:
                        b.ellipsoid(0, 0, t * .35, r * .72, r * .95, t * .35, crust)
                        for s in (-.4, 0, .4):
                            b.box(0, s * r, t * .62, r * .7, r * .1, t * .08, CREAM)
                    else:
                        b.ellipsoid(0, 0, t * .4, r * .9, r * .9, t * .4, crust)
            elif trade == "fish":
                scale = Mat(("#8FA3AD", "#A9B4B5", "#C08A78")[int(u * 3)], 0.3, 0.2)
                with b.at(x, y, z, turn):
                    b.ellipsoid(0, -.1 * r, t * .25, r * .42, r * .75, t * .25, scale)
                    b.add([(0, r * .5, t * .2), (-r * .4, r * .95, t * .3), (r * .4, r * .95, t * .3),
                           (0, r * .5, t * .3)], [(0, 1, 2), (3, 2, 1), (0, 3, 1), (0, 2, 3)], scale)
            elif trade == "meat":
                with b.at(x, y, z, turn):
                    b.ellipsoid(0, -.15 * r, t * .35, r * .65, r * .7, t * .35, Mat("#A44A3F", 0.5))
                    b.tube((0, .3 * r, t * .35), (0, r * .95, t * .35), r * .13, r * .1, CREAM, 6)
            elif trade == "cheese":
                b.loft([(x, y, z, r * .92, r * .92), (x, y, z + t * .55, r * .92, r * .92)],
                       Mat(("#E0B84C", "#EBD48D", "#C98F3A")[int(u * 3)], 0.6), 10)
            elif trade == "flowers":
                petal = Mat(("#D9667B", "#E8C84A", "#9A78C2", "#E9E3D3", "#D2603A")[(i + patch) % 5], 0.8)
                b.loft([(x, y, z, r * .5, r * .5), (x, y, z + top * .4, r * .7, r * .7)], Mat("#9A6A48"), 8)
                b.ellipsoid(x, y, z + top * .55, r * .85, r * .85, top * .2, Mat("#5C7A42"), 7, 3)
                for k in range(5):
                    a = k * TAU / 5 + u
                    b.ellipsoid(x + math.cos(a) * r * .55, y + math.sin(a) * r * .55, z + top * (.72 + .05 * (k % 2)),
                                r * .3, r * .3, top * .12, petal, 6, 3)
            elif trade == "pots":
                small_jar(b, x, y, z, r * .92, min(top, r * 2.6) * (.75 + .25 * u),
                          Mat(mix(("#B5673D", "#8C5A3C", "#5D7F86", "#D3C4A3")[int(u * 4)], color, .2), 0.55))
            elif trade == "cloth":
                height = 0
                layers = 2 + int(u * 3)
                for k in range(layers):
                    step = min(top / 5, 0.07)
                    dye = Mat(hue_shift(color, (0, .06, -.07, .5, .13)[(i + j + k) % 5], .85), 0.95)
                    b.box(x + rng.uniform(-.01, .01), y, z + height, cx * .84, cy * .86, step * .92, dye)
                    height += step
            elif trade == "metal":
                steel = Mat("#8D9195", 0.35, 0.85)
                with b.at(x, y, z, turn):
                    q = min(top / 2, r * .13)
                    b.tube((0, r * .9, q), (0, -r * .5, q), q, q, WOOD, 6)
                    if (i + j) % 2:
                        b.box(0, -r * .62, 0, r * 1.1, r * .34, q * 2.4, steel)
                    else:
                        b.box(0, -r * .6, q * .5, r * .5, r * .6, q, steel, .5)
            elif trade == "books":
                height = 0
                for k in range(1 + int(u * 3)):
                    step = min(top / 3.2, .06)
                    with b.at(x, y, z + height, turn * (k + 1)):
                        b.box(0, 0, 0, cx * .62, cy * .8, step * .9,
                              Mat(("#6B2F2B", "#2F4A5A", "#5C5B33", "#7A5637")[(i + k + patch) % 4], 0.7))
                    height += step
            elif (i + j) % 3 == 0:
                small_jar(b, x, y, z, r * .8, min(top, r * 2.2), Mat("#A8683F", 0.6))
            else:
                with b.at(x, y, z, turn):
                    b.box(0, 0, 0, cx * .72, cy * .72, t * .75, Mat(mix("#B99B6E", color, .25 * u), 0.9))
                    b.box(0, 0, 0, cx * .1, cy * .74, t * .77, LEATHER)


def small_jar(b, x, y, z, r, h, mat, n=10):
    profile = ((0, .55), (.12, .72), (.42, 1), (.66, .86), (.82, .46), (.93, .44), (1, .6))
    b.loft([(x, y, z + h * k, r * s, r * s) for k, s in profile], mat, n)
    b.loft([(x, y, z + h * 1.0005, r * .45, r * .45), (x, y, z + h * 1.001, r * .45, r * .45)],
           Mat(shade(mat.color, -.65)), n)


def cluster(extent, natural, limit=6):
    return max(1, min(limit, round(extent / max(natural, 1e-6))))


# ---------------------------------------------------------------- props: (b, w, d, h, main, trade, rng, item)


def long_axis(b, w, d, build):
    """Run build(length, breadth) along whichever footprint axis is longer."""
    if w >= d:
        build(w, d)
    else:
        with b.at(turn=math.pi / 2):
            build(d, w)


def cart(b, w, d, h, main, trade, rng, item):
    plank, dark = main, Mat(shade(main.color, -.3), .85)

    def build(L, W):
        covered = h > 1.75
        bed_z = min(h * .42, .72)
        radius = min(bed_z * .92, L * .28)
        bed_l, bed_w = L * .68, W * .74
        bx = -L * .16 + (0 if rng.random() < .5 else .001)
        for side in (-1, 1):
            wheel(b, bx, side * W * .455, radius, W * .07, WOOD_DARK)
        b.tube((bx, -W * .45, radius), (bx, W * .45, radius), .035, .035, IRON)
        b.box(bx, 0, bed_z, bed_l, bed_w, .05, plank)
        b.box(bx, 0, radius, .1, bed_w * .8, bed_z - radius, dark)
        rail = min(.3, h * .22)
        for k in range(2):
            for side in (-1, 1):
                b.box(bx, side * bed_w / 2, bed_z + .06 + k * rail / 2, bed_l, .03, rail * .38, plank)
            for end in (-1, 1):
                b.box(bx + end * bed_l / 2, 0, bed_z + .06 + k * rail / 2, .03, bed_w, rail * .38, plank)
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.box(bx + sx * bed_l / 2, sy * bed_w / 2, bed_z, .055, .055, rail + .05, dark)
        for side in (-1, 1):
            b.path([(bx + bed_l * .4, side * bed_w * .4, bed_z + .02), (L * .36, side * bed_w * .4, bed_z + .04),
                    (L * .495, side * bed_w * .38, bed_z + .14)], .026, dark)
            b.box(bx + bed_l * .46, side * bed_w * .38, 0, .05, .05, bed_z, dark)
        base = bed_z + .05
        room = (h if not covered else min(h * .72, base + .7)) - base
        if trade in ("mixed", "spice", "metal"):
            count = cluster(bed_l, .42, 4)
            for i in range(count):
                x = bx - bed_l / 2 + (i + .5) * bed_l / count
                if i % 2:
                    sack(b, x, 0, base, bed_l / count * .46, bed_w * .4, room * rng.uniform(.8, 1), CREAM)
                else:
                    crate_shell(b, x, 0, base, bed_l / count * .84, bed_w * .8, room * .62, WOOD)
                    goods(b, trade, x - bed_l / count * .36, x + bed_l / count * .36, -bed_w * .34, bed_w * .34,
                          base + room * .5, room * .4, rng, main.color)
        else:
            half = bed_l / 2 - .05
            b.box(bx, 0, base, half * 2, bed_w * .9, room * .5, WOOD_DARK)
            goods(b, trade, bx - half, bx + half, -bed_w * .43, bed_w * .43, base + room * .5, room * .5, rng, main.color)
        if covered:
            for sx in (-1, 1):
                for sy in (-1, 1):
                    b.tube((bx + sx * bed_l * .48, sy * bed_w * .48, bed_z),
                           (bx + sx * bed_l * .48, sy * bed_w * .48, h * .84), .025, .025, dark)
            arch = [[(bx - bed_l * .55 + bed_l * 1.1 * i / 6, -W / 2 * math.cos(math.pi * k / 6),
                      h * .82 + h * .17 * math.sin(math.pi * k / 6)) for i in range(7)] for k in range(7)]
            b.sheet(arch, [main, CREAM])

    long_axis(b, w, d, build)


def wheel(b, x, y, r, t, mat, n=14):
    verts, faces = [], []
    for i in range(n):
        a = i * TAU / n
        for rr in (r, r * .82):
            for yy in (-t / 2, t / 2):
                verts.append((x + math.cos(a) * rr, y + yy, r + math.sin(a) * rr))
    for i in range(n):
        o, u = i * 4, (i + 1) % n * 4
        faces += [(o, u, u + 1, o + 1), (o + 2, o + 3, u + 3, u + 2), (o, o + 2, u + 2, u), (o + 1, u + 1, u + 3, o + 3)]
    b.add(verts, faces, mat)
    for i in range(7):
        a = i * TAU / 7
        b.tube((x, y, r), (x + math.cos(a) * r * .86, y, r + math.sin(a) * r * .86), r * .055, r * .045, mat, 5)
    b.tube((x, y - t * .6, r), (x, y + t * .6, r), r * .16, r * .16, IRON, 8)


def table(b, w, d, h, main, trade, rng, item):
    stall = h >= 1.7
    if stall:
        top = min(.86, h * .42)
        room = min(.38, h * .2)
    else:
        room = min(.3, h * .26)
        top = h - room
    tw, td = (w * .92, d * .66) if stall else (w, d)
    ty = d * .1 if stall else 0
    with b.at(0, ty, 0):
        b.box(0, 0, top - .05, tw, td, .05, WOOD)
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.box(sx * (tw / 2 - .07), sy * (td / 2 - .07), 0, .07, .07, top - .05, WOOD_DARK)
            b.box(sx * (tw / 2 - .07), 0, top * .3, .045, td - .14, .05, WOOD_DARK)
        # Hanging front cloth, gently rippled, in the item's own colour.
        steps = max(8, min(40, int(tw / .11)))
        fall = top * rng.uniform(.5, .8)
        cloth_grid = [[(-tw * .49 + tw * .98 * i / steps, -td / 2 + .012 + .012 * math.sin(i * 1.9) * k, top + .006 - fall * k)
                       for i in range(steps + 1)] for k in (0, .5, 1)]
        b.sheet(cloth_grid, main)
        b.box(0, 0, top, tw * .98, td * .98, .008, main)
        # Stepped display: a low row in front, a raised crate row behind.
        step = min(room * .4, .13)
        b.box(0, td * .24, top, tw * .92, td * .44, step, WOOD)
        bays = cluster(tw, .75, 6)
        for i in range(bays):
            a = -tw * .46 + tw * .92 * i / bays
            z = -tw * .46 + tw * .92 * (i + 1) / bays
            tint = hue_shift(main.color, .09 * (i % 3), .9)
            goods(b, trade, a + .025, z - .025, -td * .45, 0, top + .008, room * .62, rng, tint)
            goods(b, trade, a + .025, z - .025, td * .04, td * .44, top + step, room - step, rng, tint)
            if i:
                b.box(a, td * .24, top + step, .02, td * .42, room * .22, WOOD_DARK)
    if stall:
        drop = min(.34, h * .13)
        for sx in (-1, 1):
            b.box(sx * (w / 2 - .06), d / 2 - .06, 0, .06, .06, h - .03, WOOD_DARK)
            b.box(sx * (w / 2 - .06), -d / 2 + .07, 0, .06, .06, h - drop - .03, WOOD_DARK)
        stripes = max(4, min(24, int(w / .28)))
        stripes += (stripes + 1) % 2
        rows = []
        for k in range(5):
            t = k / 4
            rows.append([(-w / 2 + w * i / stripes, d / 2 - d * t, h - .012 - drop * t - .05 * math.sin(math.pi * t))
                         for i in range(stripes + 1)])
        b.sheet(rows, [main, CREAM])
        for i in range(stripes):
            x = -w / 2 + w * (i + .5) / stripes
            q = w / stripes / 2
            z = h - drop
            face = [(x - q, z), (x + q, z), (x + q, z - .11), (x + q * .5, z - .16), (x - q * .5, z - .16), (x - q, z - .11)]
            pts = [(px, -d / 2 + y, pz) for y in (0, .012) for px, pz in face]
            b.add(pts, [tuple(range(6)), tuple(range(11, 5, -1))]
                  + [(k, (k + 1) % 6, 6 + (k + 1) % 6, 6 + k) for k in range(6)], CREAM if i % 2 else main)


def crate_shell(b, x, y, z, w, d, h, mat):
    dark = Mat(shade(mat.color, -.35), .85)
    b.box(x, y, z, w * .96, d * .96, h * .06, dark)
    slats = max(2, min(5, round(h / .13)))
    for k in range(slats):
        zz, hh = z + h * k / slats + h * .02, h / slats * .8
        for s in (-1, 1):
            b.box(x, y + s * (d / 2 - .011), zz, w, .022, hh, mat)
            b.box(x + s * (w / 2 - .011), y, zz, .022, d, hh, mat)
    post = min(.05, w * .12, d * .12)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box(x + sx * (w / 2 - post * .8), y + sy * (d / 2 - post * .8), z, post, post, h, dark)


def crate(b, w, d, h, main, trade, rng, item):
    stacked = h > max(w, d) * 1.15
    count = cluster(w, max(.65, h * 1.1), 5)
    cell = w / count
    for i in range(count):
        x = -w / 2 + (i + .5) * cell
        cw, z = cell * (.97 if count > 1 else 1), 0
        layers = min(4, max(2, round(h / max(.32, min(cell, d) * .75)))) if stacked else 1
        lh = h / layers
        for k in range(layers):
            last = k == layers - 1
            with b.at(x, 0, z, 0 if not k else rng.uniform(-.06, .06)):
                s = 1 if not k else .93
                height = lh * (.8 if last else .97)
                crate_shell(b, 0, 0, 0, cw * s, d * s, height, Mat(shade(main.color, rng.uniform(-.1, .1)), .85))
                if last:
                    b.box(0, 0, height * .5, cw * .88, d * .88, height * .12, WOOD_DARK)
                    goods(b, trade, -cw * .43, cw * .43, -d * .43, d * .43, height * .62, lh - height * .62, rng, main.color)
            z += lh


def basket(b, w, d, h, main, trade, rng, item):
    count = cluster(w, d * 1.05, 5)
    cell = w / count
    for i in range(count):
        x = -w / 2 + (i + .5) * cell
        rx, ry = cell / 2, d / 2
        handle = h > min(cell, d) * .85
        body = h * (.55 if handle else .82) * (1 if i % 2 == 0 else .88)
        rings, bands = [], max(4, min(9, int(body / .04)))
        for k in range(bands + 1):
            t = k / bands
            s = .72 + .24 * math.sin(t * math.pi * .55)
            for off, bump in ((0, 0), (.5, .035)):
                if t < 1 or not off:
                    rings.append((x, 0, body * min(1, t + off / bands), rx * (s + bump), ry * (s + bump)))
        for k, (lo, hi) in enumerate(zip(rings, rings[1:])):
            b.loft([lo, hi], main if k // 2 % 2 else Mat(shade(main.color, -.22), .9), 12, caps=k == 0)
        b.loft([(x, 0, body * .97, rx, ry), (x, 0, body * 1.04, rx, ry), (x, 0, body * 1.04, rx * .86, ry * .86),
                (x, 0, body * .8, rx * .84, ry * .84)], Mat(shade(main.color, .12), .9), 12, caps=False)
        b.loft([(x, 0, body * .8, rx * .85, ry * .85), (x, 0, body * .86, rx * .85, ry * .85)],
               Mat(shade(main.color, -.55), .95), 12)
        goods(b, trade, x - rx * .58, x + rx * .58, -ry * .58, ry * .58, body * .86,
              (h - body * .86) * (.45 if handle else 1), rng, main.color)
        if handle:
            pts = [(x + math.cos(a) * rx * .93, 0, body + math.sin(a) * (h - body - .02))
                   for a in (math.pi * k / 8 for k in range(9))]
            b.path(pts, .017, main)


def jar(b, w, d, h, main, trade, rng, item):
    nx, ny = cluster(w, max(h * .62, .16), 6), cluster(d, max(h * .7, .16), 3)
    for i in range(nx):
        for j in range(ny):
            r = min(w / nx, d / ny) / 2
            height = h if not i and not j else h * rng.uniform(.68, 1)
            x, y = -w / 2 + (i + .5) * w / nx, -d / 2 + (j + .5) * d / ny
            tone = Mat(shade(main.color, rng.uniform(-.14, .14)), .45)
            small_jar(b, x, y, 0, r, height, tone, 12)
            band = Mat(shade(main.color, .35 if (i + j) % 2 else -.35), .5)
            b.loft([(x, y, height * .40, r * 1.0, r * 1.0), (x, y, height * .47, r * .99, r * .99)], band, 12)
            if height > .35:
                for s in (-1, 1):
                    b.path([(x + s * r * .45, y, height * .9), (x + s * r * .8, y, height * .86),
                            (x + s * r * .88, y, height * .66)], r * .07, tone, 5)


def cloth(b, w, d, h, main, trade, rng, item):
    dyes = [Mat(hue_shift(main.color, t, s), .95) for t, s in ((0, 1), (.07, .8), (-.08, .9), (.45, .6))]
    if h >= 1.2:  # drying / display rack
        def build(L, W):
            for s in (-1, 1):
                b.box(s * (L / 2 - .04), 0, 0, .06, .06, h, WOOD_DARK)
                b.box(s * (L / 2 - .04), 0, 0, .08, W, .06, WOOD_DARK)
            b.tube((-L / 2, 0, h * .97), (L / 2, 0, h * .97), .025, .025, WOOD)
            panels = cluster(L - .16, .75, 6)
            span = (L - .16) / panels
            for p in range(panels):
                x0 = -L / 2 + .08 + p * span
                low = h * rng.uniform(.14, .34)
                fold = min(W * .3, .07)
                grid = [[(x0 + span * (.03 + .94 * i / 10), fold * math.sin(i * 1.45 + p) * (.25 + .75 * k / 4),
                          h * .985 - (h * .985 - low) * k / 4 + (.012 * math.sin(i * .9) if k == 4 else 0))
                         for i in range(11)] for k in range(5)]
                b.sheet(grid, dyes[p % 4])
        long_axis(b, w, d, build)
    elif h >= .3:  # folded lengths and rolled bolts on a pallet
        b.box(0, 0, 0, w, d, h * .1, WOOD)
        stacks = cluster(w, .45, 6)
        for i in range(stacks):
            x, cell = -w / 2 + (i + .5) * w / stacks, w / stacks
            if i % 3 == 2:
                r = min(cell * .23, h * .22)
                for k, (dx, z) in enumerate(((-r, r), (r, r), (0, r * 2.7))):
                    b.tube((x + dx, -d * .46, h * .1 + z), (x + dx, d * .46, h * .1 + z), r * .97, r * .97, dyes[(i + k) % 4], 10)
            else:
                layers = max(3, min(9, int(h / .08)))
                step = h * (.9 if i == 0 else rng.uniform(.55, .9)) / layers
                for k in range(layers):
                    b.box(x + rng.uniform(-.012, .012), rng.uniform(-.01, .01), h * .1 + k * step,
                          cell * .84, d * .88, step * .93, dyes[(i + k) % 4])
    else:  # spread blanket with wares
        b.box(0, 0, 0, w, d, min(.02, h * .3), main)
        for s in (-1, 1):
            b.box(s * w * .44, 0, 0, w * .04, d * .98, min(.024, h * .34), CREAM)
        goods(b, trade if trade != "mixed" else "cloth", -w * .38, w * .38, -d * .4, d * .4,
              min(.02, h * .3), h - min(.02, h * .3), rng, main.color)


def bench(b, w, d, h, main, trade, rng, item):
    backed = h > .6

    def build(L, W):
        seat = min(.46, h * .55) if backed else h
        depth = W * (.82 if backed else 1)
        y0 = -W / 2 + depth / 2
        for k in range(3):
            b.box(0, y0 + (k - 1) * depth / 3, seat - .05, L, depth / 3 * .88, .05, main)
        for s in (-1, 1):
            x = s * (L / 2 - min(.18, L * .14))
            b.box(x, y0, 0, .07, depth * .86, seat - .05, WOOD_DARK, .92)
            if backed:
                with b.at(x, W / 2 - .04, 0):
                    b.box(0, 0, 0, .06, .06, h, WOOD_DARK)
        b.box(0, y0, seat * .35, L * .72, .05, .06, WOOD_DARK)
        if backed:
            for z in (.62, .84):
                b.box(0, W / 2 - .09, h * z, L, .035, h * .13, main)

    if w >= d:
        build(w, d)
    else:
        with b.at(turn=math.pi / 2):
            build(d, w)


def lamp(b, w, d, h, main, trade, rng, item):
    metal = Mat(main.color, .5, .5)
    glass = Mat("#FFC873", .3, 0, item["_glow"])
    head = min(.62, h * .24) if h > 1.1 else h * .72
    r = min(w, d) / 2
    lr = min(r, head * .42)
    foot = h - head
    n = 8
    if h > 1.1:
        rings = [(0, r), (.05, r), (.09, r * .62), (.3, r * .5), (.36, r * .3)]
        b.loft([(0, 0, z, q, q) for z, q in rings], metal, n)
        b.loft([(0, 0, .34, .045, .045), (0, 0, foot * .62, .036, .036), (0, 0, foot, .03, .03)], metal, n)
        for z in (foot * .55, foot * .9):
            b.loft([(0, 0, z, .055, .055), (0, 0, z + .05, .055, .055)], metal, n)
        b.tube((-lr * 1.4, 0, foot * .93), (lr * 1.4, 0, foot * .93), .016, .016, metal, 6)
    else:
        b.loft([(0, 0, 0, r, r), (0, 0, foot * .4, r, r), (0, 0, foot, r * .6, r * .6)], metal, n)
    b.loft([(0, 0, foot, lr * .5, lr * .5), (0, 0, foot + head * .1, lr * .72, lr * .72)], metal, 6)
    b.loft([(0, 0, foot + head * .11, lr * .62, lr * .62), (0, 0, foot + head * .62, lr * .84, lr * .84)], glass, 6)
    for k in range(6):
        a = k * TAU / 6
        c, s = math.cos(a), math.sin(a)
        b.tube((c * lr * .66, s * lr * .66, foot + head * .1), (c * lr * .9, s * lr * .9, foot + head * .64), lr * .05, lr * .05, metal, 4)
    b.loft([(0, 0, foot + head * .63, lr, lr), (0, 0, foot + head * .68, lr, lr), (0, 0, foot + head * .88, lr * .3, lr * .3),
            (0, 0, foot + head * .93, lr * .16, lr * .16), (0, 0, h, lr * .05, lr * .05)], metal, 6)
    item["_light_z"] = foot + head * .38


def sack(b, x, y, z, rx, ry, h, mat, open_grain=None, n=10):
    profile = ((0, .8), (.06, .95), (.3, 1), (.58, .88), (.76, .6))
    if open_grain:
        b.loft([(x, y, z + h * k / .82, rx * s, ry * s) for k, s in ((0, .8), (.05, .96), (.35, 1), (.7, .86))], mat, n)
        b.loft([(x, y, z + h * .8, rx * .95, ry * .95), (x, y, z + h * .92, rx * .97, ry * .97),
                (x, y, z + h * .92, rx * .8, ry * .8), (x, y, z + h * .84, rx * .78, ry * .78)],
               Mat(shade(mat.color, .15), .95), n)
        b.loft([(x, y, z + h * .84, rx * .8, ry * .8), (x, y, z + h, rx * .1, ry * .1)], open_grain, n)
        return
    b.loft([(x, y, z + h * k, rx * s, ry * s) for k, s in profile] + [(x, y, z + h * .85, rx * .2, ry * .2)], mat, n)
    b.loft([(x, y, z + h * .83, rx * .24, ry * .24), (x, y, z + h * .88, rx * .24, ry * .24)], LEATHER, 8)
    b.loft([(x, y, z + h * .86, rx * .18, ry * .18), (x, y, z + h, rx * .42, ry * .36)], mat, 8)


def sacks(b, w, d, h, main, trade, rng, item):
    nx, ny = cluster(w, .5, 6), cluster(d, .5, 3)
    piled = h > .95 and nx * ny > 1
    low = max(h * .62, h - .36) if piled else h
    grain = Mat({"fruit": "#8A6B3E", "spice": "#C8742B"}.get(trade, "#D9B872"), .95)
    for i in range(nx):
        for j in range(ny):
            x, y = -w / 2 + (i + .5) * w / nx, -d / 2 + (j + .5) * d / ny
            tone = Mat(shade(main.color, rng.uniform(-.14, .1)), .95)
            sack(b, x, y, 0, w / nx * .5, d / ny * .5, low * (1 if not i and not j else rng.uniform(.8, 1)), tone,
                 grain if j == 0 and i % 2 == 1 and not piled else None)
    if piled:
        for i in range(max(1, nx - 1)):
            x = (i - (max(1, nx - 1) - 1) / 2) * w / nx
            r = (h - low * .8) / 2
            with b.at(x, 0, low * .8 + r, rng.uniform(-.15, .15)):
                b.ellipsoid(0, 0, 0, w / nx * .49, d * .46, r, Mat(shade(main.color, rng.uniform(-.1, .12)), .95), 10)


def barrel(b, w, d, h, main, trade, rng, item):
    nx, ny = cluster(w, h * .74, 6), cluster(d, h * .74, 3)
    for i in range(nx):
        for j in range(ny):
            x, y = -w / 2 + (i + .5) * w / nx, -d / 2 + (j + .5) * d / ny
            rx, ry = w / nx / 2, d / ny / 2
            height = h if not i and not j else h * rng.uniform(.86, 1)
            wood = Mat(shade(main.color, rng.uniform(-.12, .12)), .7)
            swell = lambda t: .8 + .185 * math.sin(math.pi * t)
            rings = [(x, y, height * t, rx * swell(t), ry * swell(t)) for t in (0, .15, .32, .5, .68, .85, 1)]
            rings += [(x, y, height, rx * .7, ry * .7), (x, y, height * .95, rx * .7, ry * .7)]
            b.loft(rings, wood, 14)
            b.loft([(x, y, height * .94, rx * .71, ry * .71), (x, y, height * .955, rx * .71, ry * .71)],
                   Mat(shade(main.color, -.3), .8), 14)
            for t in (.1, .3, .7, .9):
                s = swell(t) + .015
                b.loft([(x, y, height * (t - .022), rx * s, ry * s), (x, y, height * (t + .022), rx * s, ry * s)], IRON, 14)


def anvil(b, w, d, h, main, trade, rng, item):
    steel = Mat(main.color, .35, .85)

    def build(L, W):
        block = h * .55
        r = min(L * .34, W / 2)
        b.loft([(0, 0, 0, r, W / 2), (0, 0, block, r * .92, W * .46)], WOOD, 10)
        for t in (.2, .8):
            b.loft([(0, 0, block * t, r * 1.02, W * .5), (0, 0, block * (t + .08), r * 1.01, W * .5)], IRON, 10)
        rise = h - block
        b.box(0, 0, block, L * .46, W * .62, rise * .2, steel, .8)
        b.box(0, 0, block + rise * .2, L * .28, W * .32, rise * .32, steel)
        b.box(-L * .06, 0, block + rise * .52, L * .6, W * .42, rise * .48, steel)
        b.box(-L * .42, 0, block + rise * .72, L * .16, W * .36, rise * .28, steel)
        with b.at(L * .22, 0, block + rise * .8, turn=-math.pi / 2, tilt=-math.pi / 2):
            b.loft([(0, 0, 0, W * .2, rise * .2), (0, 0, L * .16, W * .14, rise * .15), (0, 0, L * .28, W * .03, rise * .04)], steel, 8)

    long_axis(b, w, d, build)


# ---------------------------------------------------------------- people

SKIN = ("#F0C9A4", "#DDAA7F", "#C08A5E", "#96643F", "#6B452C", "#E6B992")
HAIR = ("#2B211C", "#4A3223", "#7A5230", "#A98449", "#8E8A84", "#5C2E1E")
LINEN = ("#D8CDB4", "#A89A80", "#6F6A5C", "#5A6470", "#7B5B45", "#8A8F7A")
TALL = 1.72


def is_buyer(text):
    return mentions(text, "customer", "shopper", "buy", "brows", "patron", "walk", "pass", "neighb", "guard", "child", "stroll")


def choose_poses(text, rng):
    """Best poses for a role first, then compact fallbacks for tight footprints."""
    has = lambda *keys: mentions(text, *keys)
    # Customers first: "customer waiting for the smith" must not swing a hammer.
    if has("customer", "shop", "buy", "brows", "patron"):
        return [rng.choice(("basket", "point", "folded")), "folded", "idle"]
    if has("sit", "seated", "resting"):
        return ["seated", "idle"]
    if has("carry", "carri", "porter", "deliver", "load", "unload", "haul"):
        return ["carry", "bundle", "idle"]
    if has(r"\w*smith", "hammer", "forge", "mason", "carpent"):
        return ["hammer", "forward", "idle"]
    if has("sweep", "clean"):
        return ["broom", "forward", "idle"]
    if has("guard", "watch", "lamplight", "shepherd"):
        return ["staff", "folded", "idle"]
    if has("sell", "vend", "merchant", "keeper", "seller", "trader", "hawk"):
        return [rng.choice(("offer", "hips", "forward")), "forward", "idle"]
    if has("talk", "chat", "gossip", "neighb"):
        return [rng.choice(("offer", "hips", "folded")), "folded", "idle"]
    if has("walk", "pass", "stroll", "travel"):
        return [rng.choice(("walk", "basket")), "idle"]
    return [rng.choice(("idle", "forward", "hips", "folded", "basket", "offer")), "folded", "idle"]


def person(w, d, h, main, trade, rng, item):
    text = f"{item['role']} {item['trade']}".lower()
    seed = rng.random()
    best = None
    for pose in choose_poses(text, rng):
        b = Builder()
        figure(b, pose, h, main, trade, random.Random(seed), text, item["trade"].strip())
        lo, hi = b.bounds()
        k = h / (hi[2] - lo[2])
        squeeze = min(1, w / ((hi[0] - lo[0]) * k), d / ((hi[1] - lo[1]) * k))
        if best is None or squeeze > best[0]:
            best = (squeeze, b, pose)
        if squeeze >= .88:
            break
    item["_pose"] = best[2]
    return best[1]


def figure(b, pose, h, main, trade, rng, text, trade_text):
    skin = Mat(rng.choice(SKIN), .6)
    hair = Mat(rng.choice(HAIR), .85)
    under = Mat(rng.choice(LINEN), .9)
    trim = Mat(shade(main.color, -.35), .9)
    shirt = main
    child = h < 1.35 and pose != "seated"
    outfit = rng.choice(("tunic", "dress", "coat", "shirt"))
    if pose in ("seated", "hammer", "walk", "carry") and outfit == "dress":
        outfit = "tunic"
    broad = rng.uniform(.92, 1.12)
    sway = rng.choice((-1, 1)) * rng.uniform(.01, .03)
    worker = bool(trade_text) and not is_buyer(text) and pose != "bundle"
    b.m = Matrix.Rotation(rng.uniform(-.2, .2), 4, "Z")
    drop = -.42 if pose == "seated" else 0

    # Legs and shoes
    for s in (-1, 1):
        hip = (s * .085 + sway, 0, .9 + drop)
        if pose == "seated":
            knee, ankle = (s * .12, -.36, .5), (s * .12, -.34, .09)
        elif pose in ("walk", "carry"):
            knee, ankle = (s * .09, -.05 - s * .1, .49), (s * .09, -s * .19 + .04, .1)
        else:
            knee, ankle = (s * .1 + sway * .5, -.02, .49), (s * .115, .015 - s * .02, .09)
        if outfit != "dress":
            b.tube(hip, knee, .088 * broad, .062, under, 8)
            b.tube(knee, ankle, .062, .046, under, 8)
        b.tube((ankle[0], ankle[1], ankle[2] + .11), ankle, .056, .05, LEATHER, 8)
        b.box(ankle[0], ankle[1] - .045, 0, .095, .25, .085, LEATHER, .78)
    if pose == "seated":
        b.box(0, .02, .38, .38, .32, .05, WOOD)
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.tube((sx * .17, .02 + sy * .13, 0), (sx * .13, .02 + sy * .1, .39), .02, .02, WOOD_DARK, 5)

    # Torso and garment
    with b.at(0, 0, drop):
        body = [(sway, 0, .9, .172 * broad, .12 * broad), (sway * .6, 0, 1.05, .15 * broad, .108 * broad),
                (0, -.01, 1.26, .182 * broad, .125 * broad), (0, 0, 1.385, .178 * broad, .098), (0, .005, 1.45, .082, .07)]
        if outfit == "dress":
            b.loft([(0, 0, .05, .27, .235), (0, 0, .1, .27, .235)], trim, 12)
            b.loft([(0, 0, .09, .265, .23), (sway * .5, 0, .5, .222, .185)] + body[:2], main, 12)
        elif outfit == "coat" and pose != "seated":
            b.loft([(0, .01, .44, .225, .175)] + body[:2], main, 12)
            b.box(0, -.128 * broad, .5, .018, .06, .7, trim)
        else:
            hem = .74 if outfit == "tunic" and pose != "seated" else .84
            b.loft([(sway, 0, hem, .2 * broad, .148 * broad)] + body[:2], main, 12)
        b.loft(body, shirt, 12)
        b.loft([(sway * .7, 0, 1.0, .163 * broad, .119 * broad), (sway * .6, 0, 1.05, .16 * broad, .117 * broad)], LEATHER, 12)
        b.loft([(0, .003, 1.425, .105, .088), (0, .003, 1.465, .088, .076)], trim, 10)
        if worker and pose != "seated":
            apron = Mat("#5B4030", .75) if "smith" in text else Mat(shade(CREAM.color, -.05), .9)
            wide = 1.12 if outfit in ("tunic", "shirt") else 1.2
            arc = (math.pi * 1.17, math.pi * 1.83)
            b.loft([(sway * .5, -.012, .56, .235 * wide, .19 * wide), (sway, -.012, .9, .19 * broad, .14 * broad),
                    (sway * .6, -.012, 1.05, .168 * broad, .124 * broad), (0, -.02, 1.27, .185 * broad, .125 * broad)],
                   apron, 7, arc=arc)

        # Arms: shoulder, elbow, hand for each side
        rest = lambda s: ((s * .255, .03, 1.115), (s * .25, -.045, .885))
        poses = {
            "forward": lambda s: ((s * .245, -.03, 1.12), (s * .15, -.255, 1.06)),
            "hips": lambda s: ((s * .345, .06, 1.15), (s * .18, -.03, 1.0)),
            "folded": lambda s: ((s * .25, -.055, 1.14), (-s * .09, -.17 - .03 * (s > 0), 1.19 + .02 * s)),
            "carry": lambda s: ((s * .25, .0, 1.12), (s * .19, -.25, 1.06)),
            "bundle": lambda s: ((s * .25, -.07, 1.42), (s * .15, -.02, 1.6)) if s > 0 else rest(s),
            "offer": lambda s: ((s * .27, -.06, 1.13), (s * .27, -.25, 1.24)) if s > 0 else poses["hips"](s),
            "point": lambda s: ((s * .24, -.15, 1.24), (s * .17, -.33, 1.28)) if s > 0 else rest(s),
            "hammer": lambda s: ((s * .3, -.06, 1.24), (s * .24, -.22, 1.43)) if s > 0 else ((s * .25, -.06, 1.11), (s * .13, -.27, 1.02)),
            "broom": lambda s: ((s * .27, -.05, 1.13), (.03, -.2, 1.2 if s > 0 else 1.0)),
            "staff": lambda s: ((s * .28, -.03, 1.14), (s * .29, -.2, 1.16)) if s > 0 else rest(s),
            "basket": lambda s: ((s * .27, .02, 1.12), (s * .22, -.18, 1.08)) if s > 0 else rest(s),
            "seated": lambda s: ((s * .25, -.05, 1.11), (s * .11, -.24, 1.02)),
            "walk": lambda s: ((s * .25, .04 + s * .06, 1.12), (s * .24, s * .14 - .04, .9)),
        }
        rolled = worker or rng.random() < .3
        for s in (-1, 1):
            elbow, hand = poses.get(pose, rest)(s)
            b.ellipsoid(s * .188 * broad, 0, 1.365, .064, .064, .066, shirt, 8, 4)
            b.tube((s * .195 * broad, 0, 1.365), elbow, .06, .046, shirt, 8)
            b.ellipsoid(*elbow, .047, .047, .047, shirt, 8, 4)
            b.tube(elbow, hand, .041 if rolled else .046, .031 if rolled else .042, skin if rolled else shirt, 8)
            b.ellipsoid(*hand, .04, .046, .047, skin, 7, 4)

        # Neck, head, face, hair, headwear
        size = 1.18 if child else 1
        with b.at(0, -.008, 1.6, rng.uniform(-.3, .3), rng.uniform(-.06, .12)):
            b.tube((0, .015, -.18), (0, .006, -.05), .05, .048, skin, 8)
            k = size
            b.loft([(0, -.012, -.108 * k, .032 * k, .036 * k), (0, -.006, -.082 * k, .056 * k, .066 * k),
                    (0, 0, -.03 * k, .077 * k, .09 * k), (0, .004, .03 * k, .084 * k, .1 * k),
                    (0, .008, .08 * k, .066 * k, .08 * k), (0, .01, .112 * k, .026 * k, .034 * k)], skin, 10)
            b.add([(-.014 * k, -.085 * k, .012 * k), (.014 * k, -.085 * k, .012 * k), (.017 * k, -.082 * k, -.03 * k),
                   (-.017 * k, -.082 * k, -.03 * k), (0, -.114 * k, -.026 * k)],
                  [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (0, 3, 2, 1)], skin)
            for s in (-1, 1):
                b.box(s * .033 * k, -.0885 * k, -.002 * k, .013 * k, .012 * k, .016 * k, Mat("#2A2320", .4))
                b.ellipsoid(s * .083 * k, .008, -.01 * k, .012 * k, .02 * k, .026 * k, skin, 6, 3)
            wear = rng.choice(("hair", "hair", "bun", "brim", "cap", "scarf"))
            if pose == "bundle":
                wear = "hair"
            if wear == "scarf":
                wrap = Mat(hue_shift(main.color, .45, .55), .95)
                b.loft([(0, .035 * k, -.13 * k, .085 * k, .075 * k), (0, .03 * k, -.04 * k, .095 * k, .092 * k),
                        (0, .022 * k, .045 * k, .096 * k, .106 * k), (0, .018 * k, .1 * k, .07 * k, .082 * k),
                        (0, .02 * k, .125 * k, .02 * k, .025 * k)], wrap, 10)
            else:
                b.loft([(0, .042 * k, -.075 * k, .058 * k, .05 * k), (0, .032 * k, -.02 * k, .086 * k, .078 * k),
                        (0, .016 * k, .042 * k, .091 * k, .103 * k), (0, .012 * k, .092 * k, .07 * k, .085 * k),
                        (0, .014 * k, .122 * k, .028 * k, .034 * k)], hair, 10)
                if wear == "bun":
                    b.ellipsoid(0, .125 * k, .04 * k, .045 * k, .04 * k, .045 * k, hair, 7, 4)
                if outfit != "dress" and wear != "bun" and not child and rng.random() < .35:
                    b.ellipsoid(0, -.055 * k, -.085 * k, .05 * k, .038 * k, .045 * k, hair, 7, 4)
            if wear == "brim":
                straw = Mat(rng.choice(("#C9AC6B", "#5A4636", "#8B7B5E")), .9)
                b.loft([(0, .008, .06 * k, .155 * k, .16 * k), (0, .008, .072 * k, .155 * k, .16 * k)], straw, 12)
                b.loft([(0, .008, .07 * k, .1 * k, .112 * k), (0, .008, .095 * k, .099 * k, .11 * k)], trim, 12)
                b.loft([(0, .008, .09 * k, .098 * k, .109 * k), (0, .008, .155 * k, .078 * k, .086 * k)], straw, 12)
            elif wear == "cap":
                felt = Mat(shade(under.color, -.25), .95)
                b.loft([(0, .01, .05 * k, .097 * k, .11 * k), (0, .012, .085 * k, .112 * k, .122 * k),
                        (0, .02, .13 * k, .06 * k, .07 * k)], felt, 10)

        # Handled objects
        if pose == "carry":
            crate_shell(b, 0, -.27, .98, .34, .22, .2, WOOD)
            goods(b, trade, -.14, .14, -.355, -.185, 1.12, .12, rng, main.color)
        elif pose == "bundle":
            with b.at(.04, .02, 1.79):
                b.ellipsoid(0, 0, 0, .2, .15, .1, CREAM, 9)
        elif pose == "hammer":
            b.tube((.24, -.13, 1.41), (.24, -.36, 1.47), .014, .014, WOOD, 6)
            b.box(.24, -.36, 1.42, .06, .055, .13, IRON)
        elif pose == "broom":
            b.tube((.03, -.13, 1.42), (.03, -.3, .2), .014, .014, WOOD, 6)
            b.loft([(.03, -.31, .0, .13, .05), (.03, -.295, .24, .03, .025)], Mat("#B8964F"), 8)
        elif pose == "staff":
            b.tube((.29, -.2, 0), (.29, -.2, 1.68), .017, .015, WOOD, 6)
        elif pose == "basket":
            b.path([(.25, -.18, .87), (.25, -.15, 1.08), (.25, -.02, 1.08), (.25, .01, .87)], .011, WOOD_DARK, 5)
            b.loft([(.25, -.085, .73, .075, .1), (.25, -.085, .88, .1, .135)], Mat("#A67C45", .9), 10)
            goods(b, trade if trade != "mixed" else "fruit", .18, .32, -.18, .01, .875, .08, rng, main.color)
    b.m = Matrix.Identity(4)


PROPS = {"cart": cart, "table": table, "crate": crate, "basket": basket, "jar": jar, "cloth": cloth,
         "bench": bench, "lamp": lamp, "sacks": sacks, "barrel": barrel, "anvil": anvil}
KINDS = ("person", *PROPS)
# Planners often give every prop its shop's colour. Timber, wicker, sacking and iron take it
# as a stain so they still read as material; cloth, pottery and clothing take it in full.
STAIN = {"cart": ("#83593A", .3), "crate": ("#A27A4C", .28), "basket": ("#B08A50", .22), "bench": ("#7C5B3E", .35),
         "sacks": ("#C4AF88", .2), "barrel": ("#8A5E3B", .3), "lamp": ("#303437", .3), "anvil": ("#4C5054", .25)}


def build_item(item, rng):
    """Return a Builder filled within the item's footprint, centred on its ground point."""
    natural, tint = STAIN.get(item["kind"], ("#000000", 1))
    main = Mat(mix(natural, item["color"], tint), .85)
    size = item["width_m"], item["depth_m"], item["height_m"]
    trade = trade_goods(item["trade"], item["role"])
    if item["kind"] == "person":
        b = person(*size, main, trade, rng, item)
        b.fit(*size, stretch=False)
    else:
        b = Builder()
        PROPS[item["kind"]](b, *size, main, trade, rng, item)
        low = b.bounds()[0][2]
        scale = b.fit(*size)
        if "_light_z" in item:
            item["_light_z"] = (item["_light_z"] - low) * scale[2]
    return b


# ---------------------------------------------------------------- setting


def paving(length, width, clear, lead, passages, rng):
    """Setts at the sides, larger pale flags in the clear route. Tops never rise above 0."""
    b = Builder()
    x0, x1 = -lead, length + lead
    grow = max(1, math.sqrt((x1 - x0) * width / 1100))
    joint = Mat("#5C564D", .95)
    b.box((x0 + x1) / 2, 0, -.2, x1 - x0, width, .165, joint)
    setts = [Mat(c, .9) for c in ("#857C6E", "#7A7266", "#91887A", "#80796F")]
    flags = [Mat(c, .85) for c in ("#B5AA96", "#ADA18D", "#BDB3A1", "#A89E8C")]
    edge = Mat("#6A655D", .85)

    def strip(ya, yb, run, course, mats):
        rows = max(1, round((yb - ya) / (course * grow)))
        dy = (yb - ya) / rows
        for r in range(rows):
            x = x0 - rng.random() * run * grow * .5
            while x < x1:
                step = run * grow * rng.uniform(.75, 1.3)
                a, z = max(x, x0), min(x + step, x1)
                if z - a > .06:
                    sink = rng.random() * .01
                    crossing = mats is setts and any(p <= (a + z) / 2 <= q for p, q in passages)
                    b.box((a + z) / 2, ya + (r + .5) * dy, -.06, z - a - .02, dy - .02, .06 - sink,
                          rng.choice(flags if crossing else mats), .965)
                x += step

    half, core, band = width / 2, clear / 2, .16
    strip(-core + band, core - band, .95, .62, flags) if core > .5 else strip(-core, core, .5, .3, flags)
    if core > .5:
        for s in (-1, 1):
            strip(min(s * core, s * (core - band)), max(s * core, s * (core - band)), .6, band * 1.01 / grow, [edge])
    if half - core > .1:
        strip(core, half, .34, .24, setts)
        strip(-half, -core, .34, .24, setts)
    return b


def open_spans(start, end, gaps):
    """Parts of start..end left over once the gaps are taken out."""
    spans, x = [], start
    for a, z in sorted(gaps):
        if a > x:
            spans.append((x, min(a, end)))
        x = max(x, z)
    if x < end:
        spans.append((x, end))
    return [(a, z) for a, z in spans if z - a > .02]


def curbs(length, width, walk, lead, passages, rng):
    b = Builder()
    stone, slab = [Mat(c, .85) for c in ("#A39B8D", "#989083", "#ACA496")], Mat("#8E8679", .9)
    for s in (-1, 1):
        for x, end in open_spans(-lead, length + lead, passages):
            b.box((x + end) / 2, s * (width / 2 + .26 + (walk - .26) / 2), -.2, end - x, walk - .26, .31, slab)
            while x < end - .01:
                step = min(1.4, end - x)
                b.box(x + step / 2, s * (width / 2 + .13), -.2, max(step - .02, .01), .26, .32, rng.choice(stone))
                x += step
    return b


def passage_floor(width, depth, rng):
    """Level paving leading away from the street; y runs 0..depth, tops just below 0."""
    b = Builder()
    b.box(0, depth / 2, -.2, width, depth, .165, Mat("#5C564D", .95))
    flags = [Mat(c, .85) for c in ("#A59B88", "#9D927F", "#ABA18F")]
    rows, cols = max(1, round(depth / .6)), max(1, min(40, round(width / .9)))
    for r in range(rows):
        for c in range(cols):
            b.box((c + .5) * width / cols - width / 2, (r + .5) * depth / rows, -.06, width / cols - .02,
                  depth / rows - .02, .06 - rng.random() * .01, rng.choice(flags), .97)
    return b


def window(b, x, z, w, trim, pane):
    b.box(x, -.02, z + 1.0, w, .08, 1.45, trim)
    b.box(x, -.04, z + 1.08, w - .2, .08, 1.28, pane)
    b.box(x, -.06, z + 1.08, .05, .08, 1.28, trim)
    b.box(x, -.06, z + 1.7, w - .2, .08, .05, trim)
    b.box(x, -.08, z + .93, w + .15, .18, .08, trim)


def facade(width, height, rng, lit, shop=None):
    """One plain scenic back. Front plane is local y=0, facing -Y, body behind it.

    shop: dict(door=local x, door_w, color, night) leaves the doorway free for entrance()
    and adds a band in the shop colour. Other buildings get an ordinary random door.
    """
    b = Builder()
    wall = Mat(rng.choice(("#CDBFA6", "#BFB19A", "#C9B8A3", "#B8AE9E", "#D3C8B4", "#C2AD94")), .95)
    trim = Mat(shade(wall.color, -.2), .9)
    dark = Mat("#4C4A48", .6)
    wood = Mat(rng.choice(("#66594A", "#5B6460", "#6E5F50")), .85)
    warm = Mat("#FFB866", .5, 0, 2.2)
    depth = 5
    b.box(0, depth / 2, 0, width, depth, height, wall)
    b.box(0, depth / 2 - .04, 0, width - .01, depth, .55, trim)
    b.box(0, depth / 2 - .1, height - .22, width - .02, depth, .23, trim)
    rise = rng.uniform(1.1, 1.9)
    roof = Mat(rng.choice(("#87604B", "#7B5A49", "#6D6058")), .9)
    y0, y1 = -.35, depth + .35
    b.add([(-width / 2, y0, height), (width / 2, y0, height), (width / 2, y1, height), (-width / 2, y1, height),
           (-width / 2, depth / 2, height + rise), (width / 2, depth / 2, height + rise)],
          [(0, 1, 2, 3), (0, 4, 5, 1), (2, 5, 4, 3), (0, 3, 4), (1, 5, 2)], roof)
    if width < 1.5:
        return b  # sliver between neighbours: blank wall
    floors = max(1, int((height - .4) / 2.9))
    bays = max(1, int(width / 1.9))
    door = rng.randrange(bays) if width >= 3.4 and not shop else None
    ground = []
    if shop:
        band = Mat(mix(shop["color"], wall.color, .12), .85)
        b.box(0, -.03, 2.78, width - .04, .1, .2, band)
        near = shop["door_w"] / 2 + .15
        for a, z in open_spans(-width / 2 + .15, width / 2 - .15, [(shop["door"] - near, shop["door"] + near)]):
            count = int((z - a) / 1.7)
            ground += [a + (i + .5) * (z - a) / count for i in range(count)]
    chance = {"open": 1, "lamp": .5, "shut": 0}[shop["night"]] if shop else .38
    for floor in range(floors):
        for bay, x in enumerate(ground if shop and not floor else
                                [-width / 2 + (i + .5) * width / bays for i in range(bays)]):
            if floor == 0 and bay == door:
                b.box(x, -.03, 0, 1.25, .1, 2.35, trim)
                b.box(x, -.06, 0, 1.0, .1, 2.2, wood)
                b.box(x, -.14, 0, 1.3, .3, .1, trim)
                continue
            glow = warm if lit and rng.random() < (.3 if floor and shop else chance) else dark
            window(b, x, floor * 2.9, 1.15 if shop and not floor else 1.0, trim, glow)
            if floor and rng.random() < .75:
                for s in (-1, 1):
                    b.box(x + s * .72, -.05, floor * 2.9 + 1.02, .4, .06, 1.4, wood)
    return b


def entrance(width, color, night, lit):
    """A shop doorway exactly width wide, centred on x=0: surround, leaves, step and awning."""
    b = Builder()
    paint, frame = Mat(mix(color, "#5A4634", .15), .7), Mat(mix(color, "#E6DAC0", .55), .85)
    is_open = lit and night == "open"
    post = min(.12, width * .1)
    inner = width - 2 * post
    b.box(0, -.04, 0, width, .12, 2.45, frame)
    b.box(0, -.07, 0, inner, .12, 2.3, Mat("#FFB866", .5, 0, 2.2) if is_open else WOOD_DARK)
    leaves = max(1, min(8, math.ceil(inner / 1.1)))
    if not is_open:
        for i in range(leaves):
            x, w = (i + .5) * inner / leaves - inner / 2, inner / leaves
            b.box(x, -.09, .02, w * .95, .12, 2.24, paint)
            for z, h in ((.2, .75), (1.12, .95)):
                b.box(x, -.1, z, w * .62, .12, h, Mat(shade(paint.color, -.22), .75))
    b.box(0, -.2, 0, width, .4, .12, Mat("#A39B8D", .9))
    stripes = max(3, min(41, round(width / .3)))
    stripes += 1 - stripes % 2
    main = Mat(color, .9)
    rows = [[(-width / 2 + width * i / stripes, -.9 * k / 3, 3.12 - .5 * k / 3 - .05 * math.sin(math.pi * k / 3))
             for i in range(stripes + 1)] for k in range(4)]
    b.sheet(rows, [main, CREAM])
    for i in range(stripes):
        b.box(-width / 2 + (i + .5) * width / stripes, -.9, 2.46, width / stripes, .015, .17, CREAM if i % 2 else main)
    for s in (-1, 1):
        x = s * (width / 2 - .02)
        b.tube((x, -.02, 2.3), (x, -.88, 2.6), .015, .015, IRON, 5)
    return b
