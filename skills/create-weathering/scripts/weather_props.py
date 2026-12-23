"""Procedural close-up street debris for a wet medieval trading lane.

Usage, from any Blender 5.x script (no context or operators needed):

    from weather_props import make_detail
    obj = make_detail(
        {"id": "dung_01", "kind": "manure", "x": 3.2, "y": -0.4,
         "radius_m": 0.3, "yaw_deg": 20, "seed": 7, "scale": 0.6,
         "season": "autumn"},
        collection, height_at, wet_at)

See ``make_detail`` for the contract and limits, ``KINDS`` for valid kinds.
"""

import math
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

SEASONS = ("spring", "summer", "autumn", "winter")
FIT = 0.985          # share of radius_m that geometry may occupy
CELL = 0.008         # resolution of the stacking height field
TAU = math.tau

# name: (sRGB hex, dry roughness, metallic)
PALETTE = {
    "dung_a": ("514027", .93, 0), "dung_b": ("463722", .95, 0),
    "dung_fibre": ("6f5a34", .95, 0), "muck": ("30261a", .9, 0),
    "straw_a": ("b1934f", .74, 0), "straw_b": ("94773c", .8, 0),
    "straw_c": ("75603a", .86, 0), "straw_d": ("c4ab6c", .7, 0),
    "kernel": ("a87a3a", .6, 0), "husk": ("bca469", .78, 0),
    "wood_a": ("6b5a45", .86, 0), "wood_b": ("574736", .9, 0),
    "wood_raw": ("9a7d56", .88, 0), "bark": ("43362a", .95, 0),
    "cabbage": ("616b40", .56, 0), "cabbage_old": ("7d7348", .66, 0),
    "cabbage_rib": ("a3a27b", .55, 0),
    "rind": ("8a7031", .58, 0), "rind_green": ("586030", .56, 0),
    "rind_flesh": ("b99f6b", .68, 0),
    "turnip": ("bdb08c", .56, 0), "turnip_top": ("664353", .56, 0),
    "onion": ("7c5033", .45, 0), "eggshell": ("cdbda0", .62, 0),
    "rag": ("6d4a40", .97, 0), "rag_b": ("59412f", .97, 0),
    "grass": ("5d7234", .62, 0), "grass_b": ("475c2b", .66, 0),
    "grass_dry": ("9a8850", .78, 0), "grass_dead": ("6f5d3d", .88, 0),
    "herb": ("4c6631", .58, 0), "herb_rib": ("839058", .6, 0),
    "herb_dry": ("7c6a37", .76, 0), "moss": ("4a5426", .96, 0),
    "petal": ("b8973d", .7, 0), "petal_pale": ("d0c8ae", .7, 0),
    "seedhead": ("8c7549", .86, 0),
    "terra": ("8a5138", .84, 0), "terra_b": ("744230", .87, 0),
    "terra_soot": ("4c3a31", .9, 0), "terra_core": ("a07355", .94, 0),
    "glaze": ("67682f", .27, 0),
    "cinder": ("272523", .92, 0), "cinder_b": ("3d3733", .95, 0),
    "cinder_rust": ("4e372a", .95, 0), "scale": ("35383a", .86, 0),
    "ash": ("6a655e", .98, 0), "charcoal": ("1d1c1b", .72, 0),
    "leaf_ochre": ("94713a", .64, 0), "leaf_russet": ("70402a", .66, 0),
    "leaf_brown": ("5b432e", .72, 0), "leaf_dark": ("43322a", .76, 0),
    "leaf_green": ("646a3f", .6, 0), "leaf_vein": ("8c7449", .72, 0),
    "iron": ("35332f", .56, .7), "iron_worn": ("55524c", .4, .85),
    "rust": ("553a2a", .9, .1), "void": ("050504", .97, 0),
    "stone_a": ("77726a", .84, 0), "stone_b": ("5c5a55", .82, 0),
    "stone_c": ("8a7a62", .86, 0), "stone_d": ("6d5648", .86, 0),
    "stone_e": ("a39d8f", .74, 0), "grit": ("5d5345", .94, 0),
    "bone": ("c6b691", .6, 0), "bone_b": ("a89268", .7, 0),
    "marrow": ("5a2f24", .56, 0), "meat": ("5f3029", .42, 0),
    "fat": ("bda27e", .4, 0),
}
# suffix, colour multiplier, roughness multiplier
WET = (("dry", 1.0, 1.0), ("damp", .80, .76), ("wet", .62, .50))


def _material(name, tier):
    """Return the shared palette material, creating it on first use."""
    suffix, shade, rough = WET[tier]
    full = f"SW_{name}_{suffix}"
    mat = bpy.data.materials.get(full)
    if mat:
        return mat
    code, roughness, metallic = PALETTE[name]
    rgb = []
    for i in (0, 2, 4):
        c = int(code[i:i + 2], 16) / 255
        c = c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
        rgb.append(c * shade)
    if roughness > .8:          # porous matter soaks water up, stays duller
        rough = (1 + rough) / 2
    roughness = max(.16, roughness * rough)
    mat = bpy.data.materials.new(full)
    if mat.node_tree is None:
        mat.use_nodes = True
    bsdf = next((n for n in mat.node_tree.nodes
                 if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        bsdf = mat.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
        out = next((n for n in mat.node_tree.nodes
                    if n.type == "OUTPUT_MATERIAL"), None)
        if out is None:
            out = mat.node_tree.nodes.new("ShaderNodeOutputMaterial")
        mat.node_tree.links.new(bsdf.outputs[0], out.inputs[0])
    bsdf.inputs["Base Color"].default_value = (*rgb, 1)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if name == "void":
        bsdf.inputs["Specular IOR Level"].default_value = 0
    mat.diffuse_color = (*rgb, 1)
    mat.roughness = roughness
    mat.metallic = metallic
    return mat


_ICO = {}


def _ico(sub):
    if sub not in _ICO:
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1)
        bm.verts.index_update()
        _ICO[sub] = ([v.co.normalized() for v in bm.verts],
                     [tuple(v.index for v in f.verts) for f in bm.faces])
        bm.free()
    return _ICO[sub]


def _lerp(a, b, t):
    return a + (b - a) * t


def _unit(rng):
    z = rng.uniform(-1, 1)
    a = rng.uniform(0, TAU)
    r = math.sqrt(1 - z * z)
    return Vector((r * math.cos(a), r * math.sin(a), z))


def _offset(rng):
    return Vector([rng.uniform(-90, 90) for _ in range(3)])


class Piece:
    """Small mesh fragment. ``f`` are solid faces, ``s`` thin sheet faces
    that get real thickness only after they are laid on the ground."""

    def __init__(self):
        self.v, self.f, self.m = [], [], []
        self.s, self.sm, self.su = [], [], []
        self.thick = .0008
        self.rim = None         # broken edge material, default underside

    def face(self, ids, mat):
        self.f.append(tuple(ids))
        self.m.append(mat)

    def sheet(self, ids, mat, under=None):
        self.s.append(tuple(ids))
        self.sm.append(mat)
        self.su.append(under or mat)

    def loft(self, rings, mat, cap0=True, cap1=True, closed=False):
        """Skin rings ordered along +d with points CCW about d."""
        pick = mat if callable(mat) else lambda i, j: mat
        base, n = len(self.v), len(rings[0])
        for ring in rings:
            self.v.extend(Vector(p) for p in ring)
        count = len(rings)
        for i in range(count if closed else count - 1):
            a, b = base + i * n, base + (i + 1) % count * n
            for j in range(n):
                k = (j + 1) % n
                self.face((a + j, a + k, b + k, b + j), pick(i, j))
        if closed:
            return
        last = base + (count - 1) * n
        if cap0:
            self.face(range(base + n - 1, base - 1, -1),
                      cap0 if isinstance(cap0, str) else pick(0, 0))
        if cap1:
            self.face(range(last, last + n),
                      cap1 if isinstance(cap1, str) else pick(count - 2, 0))

    def tube(self, pts, radii, sides, mat, flat=1.0, cap=None):
        """Sweep an ellipse (side radius r, up radius r*flat) along pts."""
        pts = [Vector(p) for p in pts]
        if not hasattr(radii, "__len__"):
            radii = [radii] * len(pts)
        rings, side = [], None
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)])
            t = t.normalized() if t.length > 1e-9 else Vector((1, 0, 0))
            if side is None:
                side = Vector((0, 0, 1)).cross(t)
                if side.length < .05:
                    side = Vector((1, 0, 0)).cross(t)
            side = side - t * side.dot(t)
            side = side.normalized() if side.length > 1e-9 else t.orthogonal()
            up = t.cross(side)
            rings.append([p + side * (math.cos(TAU * j / sides) * radii[i])
                          + up * (math.sin(TAU * j / sides) * radii[i] * flat)
                          for j in range(sides)])
        self.loft(rings, mat, cap or True, cap or True)

    def lump(self, radii, sub, mat, disp=None, center=(0, 0, 0)):
        """Displaced ellipsoid. disp(unit) -> replacement unit-space vector."""
        verts, faces = _ico(sub)
        base, c = len(self.v), Vector(center)
        r = Vector(radii)
        unit = [disp(v.copy()) if disp else v for v in verts]
        self.v.extend(Vector((u.x * r.x, u.y * r.y, u.z * r.z)) + c
                      for u in unit)
        for f in faces:
            m = mat((unit[f[0]] + unit[f[1]] + unit[f[2]]) / 3) \
                if callable(mat) else mat
            self.face([base + i for i in f], m)

    def patch(self, outline, rings, fn, mat, under=None, solid=False):
        """Polar disc: outline is a CCW list of xy; fn(x, y, t) -> point.
        t runs 0 at the centre to 1 on the rim."""
        base, n = len(self.v), len(outline)
        self.v.append(Vector(fn(0, 0, 0)))
        for i in range(1, rings + 1):
            t = i / rings
            self.v.extend(Vector(fn(x * t, y * t, t)) for x, y in outline)
        pick = mat if callable(mat) else lambda i, j: mat
        for i in range(rings):
            for j in range(n):
                k = (j + 1) % n
                a, b = base + 1 + (i - 1) * n, base + 1 + i * n
                ids = (base, b + j, b + k) if i == 0 \
                    else (a + j, b + j, b + k, a + k)
                if solid:
                    self.face(ids, pick(i, j))
                else:
                    self.sheet(ids, pick(i, j), under)

    def grid(self, rows, mat, under=None):
        """Sheet from rows running +x whose points run +y."""
        base, n = len(self.v), len(rows[0])
        for row in rows:
            self.v.extend(Vector(p) for p in row)
        pick = mat if callable(mat) else lambda i, j: mat
        for i in range(len(rows) - 1):
            for j in range(n - 1):
                a, b = base + i * n + j, base + (i + 1) * n + j
                self.sheet((a, b, b + 1, a + 1), pick(i, j), under)

    def turn(self, matrix, move=(0, 0, 0)):
        move = Vector(move)
        self.v = [matrix @ v + move for v in self.v]
        return self


class Builder:
    """Lays pieces on the street in item-local metres and joins them."""

    def __init__(self, item, height_at, wet_at):
        self.x, self.y = float(item["x"]), float(item["y"])
        self.R = float(item["radius_m"])
        self.fit = self.R * FIT
        self.yaw = math.radians(float(item.get("yaw_deg", 0)))
        self.d = min(1.0, max(0.0, float(item.get("scale", .5))))
        self.season = item.get("season", "autumn")
        self.rng = random.Random(f"{item['kind']}:{int(item['seed'])}")
        self.height_at, self.wet_at = height_at, wet_at
        self.h0 = float(height_at(self.x, self.y))
        if not math.isfinite(self.h0):
            raise ValueError(f"{item['id']}: height_at is not finite")
        self.pile = {}
        self.heap = HEAP.get(item["kind"], .2) * self.R
        self.v, self.f, self.m = [], [], []
        self.slots = {}

    def many(self, lo, hi):
        return max(1, round(_lerp(lo, hi, self.d)))

    def ground(self, x, y):
        return float(self.height_at(self.x + x, self.y + y)) - self.h0

    def support(self, x, y):
        """Ground, or whatever already lies there up to a domed limit.

        The limit keeps heaps from growing into towers; excess pieces nest.
        """
        g = self.ground(x, y)
        top = self.pile.get((round(x / CELL), round(y / CELL)), g)
        r2 = min(1, (x * x + y * y) / (self.R * self.R))
        return max(g, min(top, g + self.heap * (1 - .8 * r2)))

    def tier(self, x, y):
        w = float(self.wet_at(self.x + x, self.y + y))
        return 0 if w < .33 else 1 if w < .7 else 2

    def spot(self, sigma, aspect=1.0, reach=.92):
        """Clustered random spot; aspect > 1 stretches it along yaw."""
        a, b = self.rng.gauss(0, sigma), self.rng.gauss(0, sigma / aspect)
        r = math.hypot(a, b)
        if r > reach:
            k = reach * math.sqrt(self.rng.random()) / r
            a, b = a * k, b * k
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        return (a * c - b * s) * self.R, (a * s + b * c) * self.R

    def _inside(self, xy, px, py):
        """Slide, then if unavoidable shrink, a footprint into the circle."""
        size = max(math.hypot(a, b) for a, b in xy)
        k = min(1.0, self.fit * .97 / size) if size else 1.0
        for _ in range(40):
            if max(math.hypot(a * k + px, b * k + py)
                   for a, b in xy) <= self.fit:
                return px, py, k
            px, py = px * .86, py * .86
        return 0.0, 0.0, k

    def put(self, piece, px, py, yaw=0.0, tilt=(0, 0), sink=0.0,
            thin=False, stack=True, root=False, zfunc=None, hollow=False):
        """Place a piece and return its final vertices (item-local)."""
        rot = (Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(tilt[1], 3, "Y")
               @ Matrix.Rotation(tilt[0], 3, "X"))
        vs = [rot @ v for v in piece.v]
        px, py, k = self._inside([(v.x, v.y) for v in vs], px, py)
        vs = [Vector((v.x * k + px, v.y * k + py, v.z * k)) for v in vs]
        if zfunc:
            for v in vs:
                v.z += zfunc(v.x, v.y)
        elif root:
            z = self.ground(px, py) - sink
            for v in vs:
                v.z = max(v.z + z, self.ground(v.x, v.y) + .0015) \
                    if v.z > .002 else v.z + z
        else:
            step = max(1, len(vs) // 40)
            pick = vs[::step]
            hs = [self.support(v.x, v.y) for v in pick]
            a = np.array([(v.x - px, v.y - py, 1) for v in pick])
            sx, sy, c = np.linalg.lstsq(a, np.array(hs), rcond=None)[0]
            steep = math.hypot(sx, sy)
            if steep > .6 or not math.isfinite(steep):
                f = .6 / steep if math.isfinite(steep) else 0
                sx, sy = sx * f, sy * f
                c = float(np.mean(np.array(hs) - a[:, 0] * sx - a[:, 1] * sy))
            low = min(v.z for v in vs)
            lift = 0.0
            if thin:
                lift = .22 * max(h - (q[0] * sx + q[1] * sy + c)
                                for h, q in zip(hs, a))
            for v in vs:
                v.z += (v.x - px) * sx + (v.y - py) * sy + c - low \
                    - sink + lift
            if thin:
                # A leaf is a sheet with an optional closed stalk. Lift the stalk
                # as a solid first. Clamping its rings vertex by vertex flattens
                # the underside on a ridge and can invert a millimetre-wide tube.
                solid = {i for face in piece.f for i in face}
                floor = [self.ground(v.x, v.y) + .0015 for v in vs]
                raise_by = max(0., max((floor[i] - vs[i].z for i in solid), default=0.))
                for i, v in enumerate(vs):
                    v.z = max(v.z + raise_by, floor[i])
            if hollow:
                # Rest rigid shells on the high stones, not around them.
                deep = sorted(self.ground(v.x, v.y) - v.z for v in vs)
                up = max(0, deep[int(len(deep) * .97)] + .0008)
                for v in vs:
                    v.z += up
        self._commit(piece, vs, self.tier(px, py))
        if stack:
            for v in vs:
                key = (round(v.x / CELL), round(v.y / CELL))
                if v.z > self.pile.get(key, -1e9):
                    self.pile[key] = v.z
        return vs

    def _slot(self, name, tier):
        return self.slots.setdefault((name, tier), len(self.slots))

    def _commit(self, piece, vs, tier):
        if piece.f:
            base = len(self.v)
            used = sorted({i for f in piece.f for i in f})
            remap = {i: base + n for n, i in enumerate(used)}
            self.v.extend(vs[i] for i in used)
            for f, m in zip(piece.f, piece.m):
                self.f.append([remap[i] for i in f])
                self.m.append(self._slot(m, tier))
        if piece.s:
            normals, edges = {}, {}
            for f in piece.s:
                n = (vs[f[1]] - vs[f[0]]).cross(vs[f[2]] - vs[f[0]])
                if len(f) == 4:
                    n = n + (vs[f[2]] - vs[f[0]]).cross(vs[f[3]] - vs[f[0]])
                for i, a in enumerate(f):
                    normals[a] = normals.get(a, Vector()) + n
                    edges[(a, f[(i + 1) % len(f)])] = True
            used = sorted(normals)
            low, n = len(self.v), len(used)
            remap = {i: low + k for k, i in enumerate(used)}
            self.v.extend(vs[i] for i in used)
            for i in used:
                q = normals[i]
                q = q.normalized() if q.length > 1e-14 else Vector((0, 0, 1))
                p = vs[i] + q * piece.thick
                r = math.hypot(p.x, p.y)
                if r > self.fit:
                    p.x, p.y = p.x * self.fit / r, p.y * self.fit / r
                self.v.append(p)
            for f, top, under in zip(piece.s, piece.sm, piece.su):
                self.f.append([remap[i] + n for i in f])
                self.m.append(self._slot(top, tier))
                self.f.append([remap[i] for i in reversed(f)])
                self.m.append(self._slot(under, tier))
                for i, a in enumerate(f):
                    b = f[(i + 1) % len(f)]
                    if (b, a) not in edges:
                        self.f.append([remap[a] + n, remap[a],
                                       remap[b], remap[b] + n])
                        self.m.append(self._slot(piece.rim or under, tier))

    # -- shared small parts --------------------------------------------------

    def straw(self, px, py, yaw, length, r=None, mat=None, up=0.0,
              sides=5, stack=False):
        """A stalk bridging the high points below it, optionally propped."""
        rng = self.rng
        r = r or rng.uniform(.0007, .0015)
        mat = mat or rng.choices(("straw_a", "straw_b", "straw_c", "straw_d"),
                                 (4, 4, 2, 2))[0]
        n = max(4, min(12, int(length / .012)))
        bow = rng.uniform(-.09, .09) * length
        kink = rng.uniform(.3, .7) if rng.random() < .3 else None
        bend = rng.uniform(-.5, .5)
        pts = []
        for i in range(n + 1):
            t = i / n
            q = Vector(((t - .5) * length, bow * 4 * t * (1 - t), 0))
            if kink and t > kink:
                q.y += (t - kink) * length * bend
            q.rotate(Matrix.Rotation(yaw, 3, "Z"))
            pts.append((q.x, q.y))
        px, py, k = self._inside([(a * (1 + 3 * r / length),
                                   b * (1 + 3 * r / length))
                                  for a, b in pts], px, py)
        pts = [(a * k + px, b * k + py) for a, b in pts]
        hs = [self.support(a, b) for a, b in pts]
        rest = []
        for i in range(n + 1):
            top = hs[i]
            for a in range(i):
                for b in range(i + 1, n + 1):
                    top = max(top, hs[a] + (hs[b] - hs[a])
                              * (i - a) / (b - a))
            rest.append(.85 * top + .15 * hs[i])
        p = Piece()
        line = [Vector((a, b, max(h, g) + r * .8 + up * (i / n) ** 1.5))
                for i, ((a, b), h, g) in enumerate(zip(pts, rest, hs))]
        flat = rng.choice((1, 1, .8, .35))
        p.tube(line, [r * (1.22 if kink and abs(i / n - kink) < .5 / n
                           else 1) for i in range(n + 1)], sides, mat, flat)
        self._commit(p, p.v, self.tier(px, py))
        if stack:
            for v in line:
                self.pile[(round(v.x / CELL), round(v.y / CELL))] = v.z + r

    def mound(self, px, py, rx, ry, yaw, height, mats, rings=8, sectors=44,
              rough=.45):
        """Low ragged deposit whose rim dives under the street surface."""
        rng = self.rng
        if not isinstance(mats, str):
            # Overlapping one-colour deposits give organic colour borders.
            self.mound(px, py, rx, ry, yaw, height, mats[0], rings, sectors,
                       rough)
            for m in mats[1:]:
                a, q = rng.uniform(0, TAU), rng.uniform(.15, .6)
                x, y = math.cos(a) * rx * q, math.sin(a) * ry * q
                c, s = math.cos(yaw), math.sin(yaw)
                k = rng.uniform(.3, .55)
                self.mound(px + x * c - y * s, py + x * s + y * c, rx * k,
                           ry * k * 1.2, yaw + rng.uniform(-.6, .6),
                           height + .002, m, max(4, rings - 2),
                           max(16, sectors - 12), rough)
            return
        off = _offset(rng)
        out = []
        for j in range(sectors):
            a = TAU * j / sectors
            d = Vector((math.cos(a), math.sin(a), 0))
            k = .78 + .34 * noise.noise(d * 1.4 + off) \
                + .13 * noise.noise(d * 5 + off)
            out.append((d.x * rx * k, d.y * ry * k))
        p = Piece()
        p.patch(out, rings, lambda x, y, t: (x, y, t), mats, solid=True)
        c, s = math.cos(yaw), math.sin(yaw)
        vs = [Vector((v.x * c - v.y * s, v.x * s + v.y * c, v.z)) for v in p.v]
        px, py, k = self._inside([(v.x, v.y) for v in vs], px, py)
        for v in vs:
            t = v.z
            v.x, v.y = v.x * k + px, v.y * k + py
            q = Vector((v.x, v.y, 0))
            n = noise.noise(q * 45 + off) + .6 * noise.noise(q * 130 + off)
            v.z = self.ground(v.x, v.y) - .004 * t ** 4 \
                + height * (1 - t * t) * max(.15, 1 + rough * n)
        self._commit(p, vs, self.tier(px, py))
        for v in vs:
            key = (round(v.x / CELL), round(v.y / CELL))
            self.pile[key] = max(v.z, self.pile.get(key, -1e9))

    def crumbs(self, count, lo, hi, mats, sigma=.4, aspect=1.0):
        for _ in range(count):
            r = _lerp(lo, hi, self.rng.random() ** 2.2)
            p = _stone(self.rng, r, 1 if r < .004 else 2,
                       self.rng.choice(mats))
            self.put(p, *self.spot(sigma, aspect), self.rng.uniform(0, TAU),
                     sink=r * .35, stack=False)

    def twig(self, px, py, length, r, mat="bark"):
        rng = self.rng
        p, n = Piece(), 8
        off = _offset(rng)
        line = [Vector(((i / n - .5) * length,
                        noise.noise(off + Vector((i * .45, 0, 0)))
                        * length * .16, 0)) for i in range(n + 1)]
        p.tube(line, [r * (1 - .45 * i / n)
                      * (1 + .2 * noise.noise(off + Vector((i * 2, 1, 0))))
                      for i in range(n + 1)], 6, mat, cap="wood_raw")
        for i in rng.sample(range(2, n - 1), 2):
            a = rng.choice((-1, 1)) * rng.uniform(.5, 1)
            l = length * rng.uniform(.1, .24)
            q = line[i]
            tip = q + Vector((math.cos(a) * l, math.sin(a) * l, l * .15))
            p.tube([q, q.lerp(tip, .5) + Vector((0, l * .05, 0)), tip],
                   [r * .6, r * .5, r * .3], 5, mat, cap="wood_raw")
        self.put(p, px, py, rng.uniform(0, TAU), sink=r * .2)

    def finish(self, name, collection):
        verts = np.array([tuple(v) for v in self.v], dtype=np.float64)
        if not np.isfinite(verts).all():
            raise ValueError(f"{name}: non-finite geometry, check height_at")
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(verts.tolist(), [], self.f)
        for (mat, tier) in self.slots:
            mesh.materials.append(_material(mat, tier))
        mesh.polygons.foreach_set("material_index",
                                  np.array(self.m, dtype=np.int32))
        mesh.polygons.foreach_set("use_smooth",
                                  np.ones(len(self.f), dtype=bool))
        mesh.update()
        mesh.set_sharp_from_angle(angle=math.radians(48))
        # Metre-scaled box UVs, so tangents exist and tiling maps just work.
        nf, nl = len(mesh.polygons), len(mesh.loops)
        nor = np.empty(nf * 3, np.float32)
        mesh.polygons.foreach_get("normal", nor)
        tot = np.empty(nf, np.int32)
        mesh.polygons.foreach_get("loop_total", tot)
        vi = np.empty(nl, np.int32)
        mesh.loops.foreach_get("vertex_index", vi)
        axis = np.repeat(np.abs(nor.reshape(-1, 3)).argmax(1), tot)
        co = verts[vi]
        uv = np.where((axis == 0)[:, None], co[:, [1, 2]],
                      np.where((axis == 1)[:, None], co[:, [0, 2]],
                               co[:, [0, 1]]))
        mesh.uv_layers.new(name="UVMap").data.foreach_set(
            "uv", uv.astype(np.float32).ravel())
        obj = bpy.data.objects.new(name, mesh)
        obj.location = (self.x, self.y, self.h0)
        collection.objects.link(obj)
        return obj


# -- piece makers -------------------------------------------------------------

def _stone(rng, r, sub, mat, rounded=None, squash=None):
    """Broken or water-worn pebble: an ellipsoid cut by random planes."""
    rounded = rng.random() if rounded is None else rounded
    cuts = [(_unit(rng), rng.uniform(_lerp(.55, .84, rounded), .97))
            for _ in range(rng.randint(8, 13))]
    off = _offset(rng)
    amp = _lerp(.09, .045, rounded)

    def disp(v):
        for n, d in cuts:
            e = v.dot(n) - d
            if e > 0:
                v = v - n * e
        return v * (1 + amp * noise.noise(v * 2.3 + off)
                    + amp * .5 * noise.noise(v * 6 + off))
    p = Piece()
    p.lump((r * rng.uniform(1, 1.35), r * rng.uniform(.72, 1),
            r * (squash or rng.uniform(.5, .8))), sub, mat, disp)
    return p


def _arch(v, a0, bend, length):
    """Bend a sheet lying along +x: starts at pitch a0, loses `bend` rad."""
    u = v.x / length
    a = a0 - bend * u
    if abs(bend) < 1e-3:
        x, z = v.x * math.cos(a0), v.x * math.sin(a0)
    else:
        x = length / bend * (math.sin(a0) - math.sin(a))
        z = length / bend * (math.cos(a) - math.cos(a0))
    return Vector((x - v.z * math.sin(a), v.y, z + v.z * math.cos(a)))


def _width(shape, t):
    if shape == "oak":
        w = math.sin(math.pi * min(1, t ** .8)) ** .7
        return w * (.72 + .30 * math.cos(TAU * 3.6 * t + .4))
    if shape == "elm":
        return math.sin(math.pi * t ** .75) ** .85 \
            * (1 + .06 * math.cos(TAU * 8.5 * t))
    if shape == "willow":
        return math.sin(math.pi * t ** .8)
    if shape == "dock":
        return (.16 + .84 * math.sin(math.pi * max(0, (t - .12) / .88) ** .7)
                ** .9) if t > .12 else .16
    if shape == "dandelion":
        w = max(0, t - .08) / .92
        return .1 + w ** .8 * (.55 + .45 * abs(math.cos(math.pi * 4.5 * t))) \
            * (1 if t < .85 else (1 - t) / .15 * .9 + .1)
    # cabbage: broad, nearly round with a blunt torn tip
    return max(.24, math.sin(math.pi * (.08 + .84 * t)) ** .55)


def _leaf(rng, length, width, shape, blade, vein, under=None, pitch=0.0,
          bend=0.0, fold=.15, ruffle=.08, stem=0.0, thick=.0006, torn=0.0,
          rib=.026):
    """Leaf with a raised central vein; grows from the origin along +x."""
    n = {"oak": 22, "elm": 20, "dandelion": 18, "cabbage": 16}.get(shape, 12)
    if shape == "cabbage":
        cols = (-1, -.82, -.6, -.36, -rib, rib, .36, .6, .82, 1)
    else:
        cols = (-1, -.55, -rib, rib, .55, 1)
    mid = len(cols) // 2 - 1
    off = _offset(rng)
    skew = rng.uniform(-.12, .12)
    lag = .16 if shape in ("oak", "elm") else 0
    p = Piece()
    p.thick = thick
    rows = []
    for i in range(n + 1):
        t = i / n
        w = max(.02, _width(shape, t)) * width / 2
        row = []
        for c in cols:
            q = Vector((t * 3, c * 1.5, 0))
            edge = 1 + torn * noise.noise(q * 2.6 + off) if abs(c) == 1 else 1
            s = c * w * edge
            if abs(c) == rib:
                s = math.copysign(min(w * .9, rib * width * (1 - .7 * t)), c)
            z = fold * abs(s) + ruffle * width * abs(c) ** 1.5 \
                * noise.noise(q * 1.7 + off)
            if abs(c) == rib:
                z += thick * .7
            elif shape in ("cabbage", "dock", "elm"):
                z += .012 * width * math.cos(TAU * 5 * t + abs(c) * 2)
            x = t * length + lag * abs(s) * (1 - t)
            y = s + skew * length * t * t
            row.append(_arch(Vector((x, y, z)), pitch, bend, length))
        rows.append(row)
    p.grid(rows, lambda i, j: vein if j == mid and i < n - 1 else blade,
           under or blade)
    if stem:
        r = max(.0006, width * .016)
        a = pitch + .2
        p.tube([(-stem * math.cos(a), rng.uniform(-.2, .2) * stem,
                 -stem * math.sin(a) * .4),
                (-stem * .5, 0, 0), (length * .05, 0, thick)],
               [r * 1.4, r, r], 5, vein)
    return p


def _maple(rng, size, blade, vein, under, curl, thick=.0006):
    """Five-lobed palmate leaf."""
    lobes = [(0, 1), (.98, .88), (-.98, .88), (1.95, .56), (-1.95, .56)]
    sectors, out, near = 60, [], []
    phase = rng.uniform(.9, 1.1)
    for j in range(sectors):
        a = TAU * j / sectors
        best, dist = .24, 9
        for la, lr in lobes:
            d = abs((a - la + math.pi) % TAU - math.pi)
            tooth = 1 - .10 * (j % 2)
            best = max(best, lr * (.36 + .64 * max(0, 1 - d / .50 * phase)
                                   ** .85) * tooth if d < .52 else 0)
            dist = min(dist, d)
        if abs(a - math.pi) < .25:
            best = .12
        out.append((math.cos(a) * best * size, math.sin(a) * best * size))
        near.append(dist)
    off, p = _offset(rng), Piece()
    p.thick = thick
    lean = rng.uniform(0, TAU)

    def fn(x, y, t):
        r = math.hypot(x, y) / size
        a = math.atan2(y, x) % TAU
        d = near[round(a / TAU * sectors) % sectors]
        z = size * (min(d, .5) * .16 * r + curl * r * r
                    * (.6 + .8 * noise.noise(Vector((math.cos(a),
                                                     math.sin(a), r)) + off))
                    + curl * .5 * r * math.cos(a - lean))
        return x, y, z
    p.patch(out, 4, fn, lambda i, j: vein if i < 2 and
            min(near[j], near[(j + 1) % sectors]) < .02 else blade, under)
    r = size * .013
    p.tube([(-size * .75, size * .12, size * .06),
            (-size * .4, 0, size * .03), (-size * .02, 0, thick)],
           [r * 1.5, r, r], 5, vein)
    return p


def _polygon(rng, r, corners, per, jag, stretch=1.0):
    """Irregular broken polygon outline, CCW, with slightly rough edges."""
    angles = [TAU * (i + rng.uniform(-.28, .28)) / corners
              for i in range(corners)]
    pts = [(math.cos(a) * (k := r * rng.uniform(.72, 1)) * stretch,
            math.sin(a) * k) for a in angles]
    out = []
    for i, a in enumerate(pts):
        b = pts[(i + 1) % corners]
        bulge = rng.uniform(-.10, .07)
        for s in range(per):
            t = s / per
            e = (bulge * 4 * t * (1 - t)
                 + (rng.uniform(-jag, jag) if s else 0))
            x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            out.append((x + (b[1] - a[1]) * e, y - (b[0] - a[0]) * e))
    return out


def _sherd(rng, r, body, style):
    """Curved pot wall. Convex side up; thickness is added when laid."""
    p = Piece()
    p.thick = rng.uniform(.0048, .0068)
    r1, r2 = rng.uniform(.055, .085), rng.uniform(.10, .2)
    out = _polygon(rng, r, rng.randint(4, 6), 7, .035, rng.uniform(1, 1.35))

    def fn(x, y, t):
        a = max(-1.25, min(1.25, y / r1))
        z = r1 * (math.cos(a) - 1) - x * x / (2 * r2)
        return x, r1 * math.sin(a), z
    face = {"glaze": "glaze", "soot": "terra_soot"}.get(style, body)
    p.patch(out, 5, fn, face, body)
    p.rim = "terra_core"
    return p


def _pot_part(rng, base, body, radius, band=None):
    """Rim or foot fragment with a jagged broken wall."""
    p = Piece()
    p.thick = .0058
    span = rng.uniform(1.0, 1.7) if not base else rng.uniform(2.6, 4.0)
    p.rim = "terra_core"
    n, k = 40, 9
    off = _offset(rng)
    rows = []
    for i in range(n + 1):
        t = i / n
        a = (t - .5) * span
        q = noise.noise(Vector((t * 5, 0, 0)) + off) \
            + .3 * noise.noise(Vector((t * 13, 0, 0)) + off)
        top = radius * ((.42 if base else .62) + .3 * q)
        top *= min(1, .3 + 3.2 * min(t, 1 - t)) if not base else 1
        row = []
        for j in range(k + 1):
            s = j / k
            z = s * top
            if base:
                rr = radius * (.78 + .30 * (z / radius) ** .7)
            else:
                rr = radius * (1 - .16 * min(1, z / radius * 1.5))
                rr += .0065 * math.exp(-(z / .006) ** 2)    # rolled lip
            b = a + .10 * noise.noise(Vector((s * 3, t * 2, 3)) + off)
            row.append((rr * math.cos(b), rr * math.sin(b), z))
        rows.append(row)
    p.grid(rows, lambda i, j: "terra_soot" if base and j < 2
           else band if band and j < 5 else body, body)
    if base:
        out = [(radius * .80 * math.cos(TAU * j / 30)
                * (1 if abs((TAU * j / 30 + math.pi) % TAU - math.pi)
                   < span / 2 else .55 + .25 * rng.random()),
                radius * .80 * math.sin(TAU * j / 30)
                * (1 if abs((TAU * j / 30 + math.pi) % TAU - math.pi)
                   < span / 2 else .55 + .25 * rng.random()))
               for j in range(30)]
        p.patch(out, 4, lambda x, y, t: (x, y, .001 * (1 - t)), body,
                "terra_core")
    return p


def _slat(rng, length, width, thick, snapped=(True, True)):
    """Split board: grained faces and long splinters at broken ends."""
    k, n = 7, 14
    off = _offset(rng)
    ends = [[rng.uniform(0, 1) ** 1.7 * length * .2 * snapped[e]
             for _ in range(k + 1)] for e in (0, 1)]
    bow = rng.uniform(-.02, .02)
    rings = []
    for i in range(n + 1):
        t = i / n
        ring = []
        for side in (0, 1):
            for j in (range(k + 1) if side == 0 else range(k, -1, -1)):
                s = j / k
                fade0, fade1 = max(0, 1 - t * 3.2), max(0, 1 - (1 - t) * 3.2)
                x = (t - .5) * length + ends[0][j] * fade0 - ends[1][j] * fade1
                grain = noise.noise(Vector((t * 2.2, s * 9, side * 5)) + off)
                y = (s - .5) * width * (1 + .06 * noise.noise(
                    Vector((t * 4, 0, 7)) + off))
                edge = .72 if j in (0, k) else 1
                th = thick * edge * (1 + .28 * grain)
                th *= 1 - .45 * max(fade0 * snapped[0], fade1 * snapped[1])
                z = th / 2 * (1 if side else -1) + bow * length \
                    * (2 * t - 1) ** 2
                ring.append((x, y, z))
        rings.append(ring)
    p = Piece()
    tone = [rng.random() for _ in range(2 * k + 2)]
    p.loft(rings, lambda i, j: "wood_a" if tone[j] < .6 else "wood_b",
           False, False)
    m, last = 2 * k + 2, n * (2 * k + 2)
    for j in range(k):
        a, b = j, m - 1 - j
        p.face((a, b, b - 1, a + 1), "wood_raw")
        p.face((last + a, last + a + 1, last + b - 1, last + b), "wood_raw")
    return p


def _kernel(rng, mat="kernel"):
    p = Piece()
    r = rng.uniform(.0021, .0030)

    def disp(v):
        v.x = math.copysign(abs(v.x) ** 1.15, v.x)
        if v.z > 0:                                       # crease of the grain
            v.z -= .35 * math.exp(-(v.y / .22) ** 2) * v.z
        return v
    p.lump((r * 1.9, r, r * .85), 2, mat, disp)
    return p


# -- kinds --------------------------------------------------------------------

def _manure(b):
    rng, R = b.rng, b.R
    b.mound(*b.spot(.05), R * .74, R * .52, b.yaw, .012,
            ("dung_b", "dung_a", "muck"), rough=.8)
    size = min(.0275, R * .1)
    count = b.many(12, 26)
    for i in range(count):
        s = size * rng.uniform(.72, 1.12)
        sigma = .22 if i < count * .8 else .5
        px, py = b.spot(sigma, 1.45, .8)
        off, grain = _offset(rng), _unit(rng)
        cn, cd = _unit(rng), rng.uniform(-.2, .3)
        split = rng.random() < .3
        tone = rng.choice(("dung_a", "dung_b"))
        bn = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1),
                     rng.uniform(.1, .9))).normalized()
        bd = rng.uniform(.12, .5)

        def disp(v):
            q = v - grain * (v.dot(grain) * .8)
            fib = 1 - 2 * abs(noise.noise(q * 6.5 + off))
            fine = noise.noise(q * 15 + off)
            k = 1 + .16 * noise.noise(v * 1.5 + off) + .06 * fib + .05 * fine
            k -= .15 * math.exp(-((v.dot(cn) - cd) / .09) ** 2)
            w = v * k
            if split and w.dot(bn) > bd:
                w = w - bn * (w.dot(bn) - bd) * .92
                w += bn * (.10 * noise.noise(v * 9 + off))
            return w

        def mat(c):
            if split and c.dot(bn) > bd - .10 and c.length < .93:
                return "dung_fibre"
            return tone
        p = Piece()
        p.lump((s * rng.uniform(1.0, 1.28), s, s * rng.uniform(.74, .92)),
               4 if s > .012 else 3, mat, disp)
        vs = b.put(p, px, py, rng.uniform(0, TAU),
                   (rng.uniform(-.5, .5), rng.uniform(-.5, .5)), sink=s * .22)
        c = sum(vs, Vector()) / len(vs)
        for _ in range(rng.randint(5, 10)):               # chewed fibres
            v = rng.choice(vs)
            nrm = (v - c).normalized()
            if nrm.z < -.05:
                continue
            t = nrm.cross(_unit(rng)).normalized()
            l = rng.uniform(.006, .016)
            ends = [v - t * l - nrm * .002, v + nrm * .0008,
                    v + t * l + nrm * rng.uniform(-.001, .004)]
            if max(math.hypot(e.x, e.y) for e in ends) + .002 > b.fit:
                continue
            f = Piece()
            f.tube(ends, [.0005, .0008, .0004], 4,
                   rng.choice(("straw_b", "dung_fibre", "straw_c")))
            b._commit(f, f.v, b.tier(v.x, v.y))
    b.crumbs(b.many(12, 38), .002, .008, ("dung_a", "dung_b", "dung_fibre"),
             .42, 1.3)
    for _ in range(b.many(12, 36)):
        b.straw(*b.spot(.36, 1.2), rng.uniform(0, TAU),
                rng.uniform(.025, min(.12, R * .4)),
                up=rng.uniform(0, .018) if rng.random() < .35 else 0)


def _refuse(b):
    rng, R = b.rng, b.R
    k = min(1.15, R / .42)
    old = b.season in ("autumn", "winter")
    b.mound(*b.spot(.08), R * .66, R * .46, b.yaw, .010,
            ("muck", "grit", "dung_b"), rough=.8)
    for i in range(b.many(3, 6)):
        p = _slat(rng, rng.uniform(.15, .33) * k, rng.uniform(.024, .05) * k,
                  rng.uniform(.006, .011), (True, rng.random() < .65))
        if rng.random() < .55:
            x = rng.uniform(-.03, .03) * k
            p.lump((.0042, .0042, .002), 2, "rust", center=(x, 0, .0065))
        b.put(p, *b.spot(.30, 1.3), b.yaw + rng.gauss(0, .9),
              (rng.uniform(-.12, .12), rng.uniform(-.14, .14)), sink=.002)
    for _ in range(b.many(3, 8)):
        l = rng.uniform(.075, .145) * k
        blade = "cabbage_old" if rng.random() < (.65 if old else .3) \
            else "cabbage"
        p = _leaf(rng, l, l * rng.uniform(.7, .95), "cabbage", blade,
                  "cabbage_rib", pitch=rng.uniform(-.1, .5),
                  bend=rng.uniform(-.9, 1.0), fold=rng.uniform(.05, .4),
                  ruffle=rng.uniform(.18, .34), thick=.0011, torn=.34,
                  rib=.034)
        b.put(p, *b.spot(.34, 1.2), rng.uniform(0, TAU),
              (rng.uniform(-.3, .3), 0), thin=True)
    for _ in range(b.many(2, 6)):                         # melon/gourd rind
        rad, half = rng.uniform(.032, .055) * k, rng.uniform(.28, .5)
        span, off = rng.uniform(.8, 1.35), _offset(rng)
        rows = []
        for i in range(15):
            t = i / 14 * 2 - 1
            lat = t * span
            w = half * max(.10, (1 - t * t) ** .6) \
                * (1 + .2 * noise.noise(Vector((t * 4, 0, 0)) + off))
            rows.append([(rad * math.sin(lat),
                          rad * math.cos(lat) * math.sin(w * c),
                          rad * math.cos(lat) * math.cos(w * c))
                         for c in (-1, -.6, -.2, .2, .6, 1)])
        p = Piece()
        p.thick = .0032
        skin = rng.choice(("rind", "rind_green"))
        p.grid(rows, skin, "rind_flesh")
        b.put(p, *b.spot(.36), rng.uniform(0, TAU),
              (rng.choice((0, math.pi, 1.3, -1.4)) + rng.uniform(-.3, .3), 0),
              sink=.001)
    for _ in range(b.many(1, 3)):                         # turnip ends
        r, off = rng.uniform(.016, .025) * k, _offset(rng)
        cut, rings = rng.uniform(.25, .75), []
        for i in range(15):
            x = _lerp(-1, cut, i / 14)
            ring = []
            for j in range(18):
                d = Vector((x, math.cos(TAU * j / 18), math.sin(TAU * j / 18)))
                q = max(.05, 1 - x * x) ** .5 \
                    * (1 + .10 * noise.noise(d * 1.4 + off))
                ring.append((r * (x + (.07 * noise.noise(d * 2 + off)
                                       if i > 1 else 0)),
                             r * 1.1 * q * d.y, r * q * d.z))
            rings.append(ring)
        p = Piece()
        p.loft(rings, lambda i, j: "turnip_top" if i > 8 else "turnip",
               "turnip", "rind_flesh")
        p.tube([(-r * .85, 0, 0), (-r * 1.5, r * .1, 0),
                (-r * 2.3, r * .45, -r * .1)],
               [r * .3, r * .12, r * .03], 6, "turnip")
        b.put(p, *b.spot(.36), rng.uniform(0, TAU),
              (rng.uniform(0, TAU), rng.uniform(-.4, .2)), sink=.002)
    for _ in range(b.many(3, 9)):                         # onion skin, shell
        shell = rng.random() < .25
        r = rng.uniform(.013, .024)
        out = _polygon(rng, r * 1.15, rng.randint(6, 9), 4, .14)

        def bowl(x, y, t):
            d = min(1.35, math.hypot(x, y) / r)
            q = r * math.sin(d) / max(1e-6, math.hypot(x, y))
            return x * q, y * q, r * math.cos(d)
        p = Piece()
        p.thick = .0005
        p.patch(out, 4, bowl, "eggshell" if shell else "onion")
        b.put(p, *b.spot(.4), rng.uniform(0, TAU),
              (rng.choice((0, math.pi, 1.0)), 0), thin=True, stack=False)
    if rng.random() < .35 + .5 * b.d:                     # torn rag
        w, h, off = rng.uniform(.08, .13) * k, rng.uniform(.05, .08) * k, \
            _offset(rng)
        rows = []
        for i in range(23):
            row = []
            for j in range(15):
                u, v = i / 22 - .5, j / 14 - .5
                q = Vector((u * 3, v * 3, 0))
                fold = abs(noise.noise(Vector((u * 5 + v * 2, v * .9, 0))
                                       + off))
                fray = .05 * noise.noise(Vector((u * 14, v * 14, 2)) + off)
                row.append((u * w * (1 + fray) + .02 * noise.noise(q + off),
                            v * h * (1 + fray * 2)
                            + .02 * noise.noise(q - off), .034 * fold))
            rows.append(row)
        p = Piece()
        p.thick = .0014
        p.grid(rows, rng.choice(("rag", "rag_b")))
        b.put(p, *b.spot(.36), rng.uniform(0, TAU), thin=True)
    b.crumbs(b.many(14, 45), .002, .009,
             ("grit", "muck", "wood_b", "rind", "cabbage_old"), .42)
    for _ in range(b.many(22, 70)):
        b.straw(*b.spot(.42, 1.2), rng.uniform(0, TAU),
                rng.uniform(.03, .15),
                up=rng.uniform(0, .02) if rng.random() < .25 else 0)


def _blade(b, px, py, az, height, reach, width, mat, droop):
    """Grass blade with a closed V section, rooted in a joint."""
    ca, sa = math.cos(az), math.sin(az)
    # Distance from root to the allowed circle along the lean direction.
    dot = px * ca + py * sa
    room = -dot + math.sqrt(max(0, dot * dot + b.fit ** 2
                                - px * px - py * py)) - width
    reach = max(0, min(reach, room))
    z0 = b.ground(px, py) - .004
    n, rings = 8, []
    for i in range(n + 1):
        t = i / n
        x = reach * t ** 1.6
        z = height * (t - droop * t ** 3)
        w = width / 2 * max(.06, (1 - t ** 2.2) * (.6 + .4 * min(1, t * 4)))
        c = Vector((px + ca * x, py + sa * x, z0 + z))
        if t > .3:
            c.z = max(c.z, b.ground(c.x, c.y) + .002)
        s = Vector((-sa, ca, 0))
        slope = Vector((ca, sa, 0))
        d = (slope * (reach * 1.6 * max(t, .02) ** .6)
             + Vector((0, 0, height * (1 - 3 * droop * t * t))))
        up = d.normalized().cross(s)
        rings.append([c + s * w, c + up * w * .10, c - s * w,
                      c - up * w * .42])
    p = Piece()
    p.loft(rings, mat)
    for v in p.v:
        r = math.hypot(v.x, v.y)
        if r > b.fit:
            v.x, v.y = v.x * b.fit / r, v.y * b.fit / r
    b._commit(p, p.v, b.tier(px, py))
    return rings[-1][0]


def _weeds(b):
    rng, R = b.rng, b.R
    grass, vigour, herb, rib = {
        "spring": (("grass", "grass", "grass_b"), .8, "herb", "herb_rib"),
        "summer": (("grass", "grass_b", "grass_dry"), 1.0, "herb",
                   "herb_rib"),
        "autumn": (("grass_dry", "grass_b", "grass_dead"), .9, "herb_dry",
                   "herb_rib"),
        "winter": (("grass_dead", "grass_dead", "grass_dry", "grass_b"),
                   .55, "herb_dry", "grass_dead")}[b.season]
    tall = min(.17, R * .85) * vigour
    ca, sa = math.cos(b.yaw), math.sin(b.yaw)
    n = b.many(3, 7)
    flowers = {"spring": .7, "summer": .85, "autumn": .55, "winter": .2}
    for i in range(n):
        # Spread along the joint; the second row suggests a crossing joint.
        a = ((i + .5) / n * 2 - 1) * R * .66 + rng.uniform(-.08, .08) * R
        o = rng.uniform(-.05, .05) * R
        if rng.random() < .25:
            a, o = rng.uniform(-.15, .15) * R, rng.uniform(-.5, .5) * R
        px, py = a * ca - o * sa, a * sa + o * ca
        big = 1 - .5 * abs(a) / R
        b.mound(px, py, R * .15 * big + .008, R * .07 + .006, b.yaw, .005,
                ("muck", "moss", "grit"), 6, 28)
        size = tall * big * rng.uniform(.6, 1.1)
        leafy = i == n // 2 or rng.random() < .35
        if leafy:
            shape = rng.choice(("dock", "dandelion"))
            m, a0 = rng.randint(6, 10), rng.uniform(0, TAU)
            for j in range(m):
                l = min(R * .62, size * rng.uniform(.6, 1.0))
                p = _leaf(rng, l, l * (.36 if shape == "dock" else .27),
                          shape, herb if rng.random() < .85 else grass[0],
                          rib, pitch=rng.uniform(.35, 1.15),
                          bend=rng.uniform(.6, 1.5), fold=.3, ruffle=.14,
                          thick=.0005)
                az = a0 + TAU * j / m + rng.uniform(-.25, .25)
                rot = Matrix.Rotation(az, 3, "Z")
                p.turn(rot)
                q = max(math.hypot(v.x + px, v.y + py) for v in p.v)
                if q > b.fit:                             # keep it rooted
                    f = max(.3, 1 - (q - b.fit) / l)
                    p.v = [v * f for v in p.v]
                b.put(p, px, py, sink=.002, root=True, stack=False)
        for _ in range(rng.randint(6, 10) if leafy else rng.randint(13, 24)):
            h = size * rng.uniform(.45, 1.15)
            q = (px + rng.gauss(0, .005), py + rng.gauss(0, .004))
            _blade(b, *q, rng.uniform(0, TAU), h, h * rng.uniform(.15, .75),
                   rng.uniform(.0022, .0042), rng.choice(grass),
                   rng.uniform(.05, .5) + (.2 if b.season == "winter" else 0))
        if rng.random() < flowers[b.season]:
            _flower(b, px, py, size * rng.uniform(1.0, 1.3))
    b.crumbs(b.many(4, 14), .0015, .005, ("grit", "muck"), .34, 2)


def _flower(b, px, py, h):
    rng = b.rng
    az, lean = rng.uniform(0, TAU), h * rng.uniform(.05, .22)
    room = b.fit - math.hypot(px, py) - .012
    if room <= 0:
        return
    lean = min(lean, room)
    d = Vector((math.cos(az), math.sin(az), 0))
    root = Vector((px, py, b.ground(px, py) - .003))
    pts = [root + d * lean * (i / 6) ** 2 + Vector((0, 0, h * i / 6))
           for i in range(7)]
    p = Piece()
    dry = b.season in ("autumn", "winter")
    stalk = "grass_dry" if dry else "grass_b"
    p.tube(pts, [.0011 - .0001 * i for i in range(7)], 5, stalk)
    if dry or (b.season == "summer" and rng.random() < .6):
        for i in range(16):                               # seed spike
            t = i / 15
            c = pts[4].lerp(pts[6], t)
            a = i * 2.4
            o = Vector((math.cos(a), math.sin(a), .8)) * .0026 * (1.2 - .5 * t)
            p.lump((.0016, .0016, .0036), 1, "seedhead", center=c + o)
    else:
        petal = "petal" if b.season == "spring" or rng.random() < .4 \
            else "petal_pale"
        r = min(.010, room * .8 + .003)
        top = pts[-1]
        p.lump((.0030, .0030, .0034), 2, stalk, center=top)
        p.lump((.0036, .0036, .0026), 2, "petal",
               center=top + Vector((0, 0, r * .30 + .001)))
        p.thick = .0004
        for ring, m in ((1, 13), (.68, 10)):
            if petal == "petal_pale" and ring < 1:
                continue
            for j in range(m):
                a = TAU * (j + ring) / m + rng.uniform(-.1, .1)
                e, s = Vector((math.cos(a), math.sin(a), 0)), \
                    Vector((-math.sin(a), math.cos(a), 0))
                rows = []
                for t, w in ((.15, .4), (.6, 1), (1, .55)):
                    c = top + e * r * ring * t + Vector(
                        (0, 0, .002 + (1 - ring) * .008 + .003 * t * t))
                    rows.append([c - s * r * .17 * w, c + s * r * .17 * w])
                p.grid(rows, petal)
    b._commit(p, p.v, b.tier(px, py))


def _sherds(b):
    rng, R = b.rng, b.R
    body = "terra" if rng.random() < .7 else "terra_b"
    style = rng.choice(("glaze", "glaze", "soot"))
    b.mound(0, 0, R * .5, R * .3, b.yaw, .004, ("grit", "muck"), 6, 30)
    if R > .17:
        pr = min(.06, R * .27)
        b.put(_pot_part(rng, True, body, pr), *b.spot(.14),
              rng.uniform(0, TAU), (rng.uniform(-.2, .2),
                                    rng.uniform(-.2, .2)), hollow=True)
    p = _pot_part(rng, False, body, min(.075, R * .32),
                  "glaze" if style == "glaze" else None)
    b.put(p, *b.spot(.3), rng.uniform(0, TAU),
          (rng.uniform(-.3, .3), rng.uniform(1.0, 1.6)), hollow=True)
    if rng.random() < .75:                                # strap handle
        q, s = Piece(), min(.034, R * .16)
        a0, a1 = -.9 + rng.uniform(-.2, .2), 1.5 + rng.uniform(-.2, .4)
        pts = [(s * math.cos(_lerp(a0, a1, i / 13)),
                s * 1.25 * math.sin(_lerp(a0, a1, i / 13)), 0)
               for i in range(14)]
        q.tube(pts, [.0078 * (1.35 if i in (0, 13) else 1
                              + .04 * math.cos(i * 2)) for i in range(14)],
               10, body, .62, "terra_core")
        b.put(q, *b.spot(.36), rng.uniform(0, TAU),
              (rng.uniform(-.3, .3), 0), sink=.002)
    n = b.many(6, 15)
    for i in range(n):
        r = min(.046, R * .19) * _lerp(1, .38, (i / n) ** .7) \
            * rng.uniform(.85, 1.1)
        flip = math.pi if rng.random() < .3 else 0
        b.put(_sherd(rng, r, body if rng.random() < .8 else "terra_b",
                     style if rng.random() < .4 else ""),
              *b.spot(.34, 1.25), rng.uniform(0, TAU),
              (flip + rng.uniform(-.35, .35), rng.uniform(-.35, .35)),
              hollow=True)
    for _ in range(b.many(12, 36)):                       # chips
        r = _lerp(.0025, .010, rng.random() ** 2)
        p = _stone(rng, r, 2 if r > .005 else 1,
                   rng.choice((body, "terra_b", "terra_core")), 0, .45)
        b.put(p, *b.spot(.42, 1.2), rng.uniform(0, TAU), sink=r * .12,
              stack=False)


def _ear(b, px, py, yaw):
    """Threshed wheat ear with awns."""
    rng, p = b.rng, Piece()
    n = 9
    p.tube([(-.055, .004, 0), (-.02, 0, 0), (.03, 0, 0)],
           [.0012, .001, .0008], 5, "straw_a")
    for i in range(n):
        for s in (-1, 1):
            if rng.random() < .12:
                continue
            c = Vector((-.018 + i * .0052 + .0012 * s, s * .0031,
                        rng.uniform(-.0006, .0012)))
            m, base = rng.choice(("husk", "straw_d", "straw_a")), len(p.v)
            p.lump((.0046, .0018, .0019), 2, m)
            rot = Matrix.Rotation(s * .38, 3, "Z")
            p.v[base:] = [rot @ v + c for v in p.v[base:]]
            d = Vector((1, s * rng.uniform(.16, .4), rng.uniform(.02, .2)))
            l = rng.uniform(.014, .03)
            p.tube([c + d * .003, c + d * l * .6, c + d * l],
                   [.0004, .0003, .00012], 3, "straw_d")
    b.put(p, px, py, yaw, stack=False)


def _chaff(b):
    rng, R = b.rng, b.R
    # Two overlapping drifts instead of an even disc.
    drift = [b.spot(.22, 2.2, .5) for _ in range(3)]

    def near(sig):
        c = rng.choice(drift)
        q = b.spot(sig, 1.9)
        x, y = c[0] + q[0], c[1] + q[1]
        k = min(1, R * .93 / max(1e-6, math.hypot(x, y)))
        return x * k, y * k
    b.mound(0, 0, R * .62, R * .34, b.yaw, .005,
            ("straw_c", "straw_b", "muck", "dung_fibre"), 8, 40, .9)
    for i in range(b.many(55, 150)):
        long = rng.random() < .22
        b.straw(*near(.27), b.yaw + rng.gauss(0, .85),
                rng.uniform(.07, min(.17, R * .8)) if long
                else rng.uniform(.012, .06),
                up=rng.uniform(.002, .02) if rng.random() < .22 else 0,
                stack=i % 2 == 0)
    for _ in range(b.many(25, 85)):                       # husks
        l, w = rng.uniform(.006, .011), rng.uniform(.0016, .0028)
        rows = []
        for t, k in ((0, .15), (.25, .8), (.55, 1), (.82, .6), (1, .1)):
            rows.append([((t - .5) * l, w * k * s,
                          w * k * (abs(s) ** 2) * .9 + l * .12
                          * (2 * t - 1) ** 2) for s in (-1, -.4, .4, 1)])
        p = Piece()
        p.thick = .00035
        p.grid(rows, rng.choice(("husk", "straw_d", "straw_a")))
        b.put(p, *near(.33), rng.uniform(0, TAU),
              (rng.choice((0, math.pi)) + rng.uniform(-.6, .6), 0),
              stack=False)
    for _ in range(b.many(18, 60)):
        b.put(_kernel(rng), *near(.3), rng.uniform(0, TAU),
              (rng.uniform(-1, 1), 0), sink=.0004, stack=False)
    for _ in range(b.many(1, 4)):
        _ear(b, *near(.25), rng.uniform(0, TAU))


def _clinker(rng, r):
    """Fused, blistered furnace waste with deep gas pits."""
    off = _offset(rng)
    freq = rng.uniform(1.5, 2.3)
    cuts = [(_unit(rng), rng.uniform(.5, .85)) for _ in range(5)]
    tone = rng.choices(("cinder", "cinder_b", "cinder_rust"), (6, 3, 1.3))[0]

    def disp(v):
        for n, d in cuts:
            e = v.dot(n) - d
            if e > 0:
                v = v - n * e * .8
        k = 1 + .30 * noise.noise(v * 1.4 + off) \
            + .12 * noise.noise(v * 4.5 + off)
        near = noise.voronoi(v * freq + off)[0][0]
        k -= .34 * max(0, 1 - near / .42) ** .7
        return v * k
    p = Piece()
    p.lump((r * rng.uniform(1, 1.35), r * rng.uniform(.75, 1.05),
            r * rng.uniform(.65, .95)),
           4 if r > .017 else 3 if r > .008 else 2, tone, disp)
    return p


def _cinders(b):
    rng, R = b.rng, b.R
    b.mound(*b.spot(.06), R * .78, R * .58, b.yaw, .008,
            ("cinder_b", "cinder", "ash"), rough=.9)
    n, top = b.many(20, 52), min(.036, R * .15)
    for i in range(n):
        r = top * _lerp(1, .17, (i / n) ** .5) * rng.uniform(.8, 1.15)
        b.put(_clinker(rng, r), *b.spot(.25 + .15 * i / n, 1.2),
              rng.uniform(0, TAU), (rng.uniform(-1, 1), rng.uniform(-1, 1)),
              sink=r * .25)
    for _ in range(b.many(2, 6)):                         # charred billets
        l, r = rng.uniform(.03, .07), rng.uniform(.006, .011)
        off, rings = _offset(rng), []
        for i in range(10):
            t = i / 9
            gap = .84 if i in (3, 6) else 1               # shrinkage checks
            ring = []
            for j in range(9):
                a = TAU * j / 9
                q = 1 + .32 * noise.noise(Vector((t * 1.1, math.cos(a) * 2,
                                                  math.sin(a) * 2)) + off)
                e = l * .16 * noise.noise(Vector((i, math.cos(a) * 3,
                                                  math.sin(a) * 3)) + off) \
                    if i in (0, 9) else 0
                ring.append(((t - .5) * l + e, r * q * gap * math.cos(a),
                             r * q * gap * .8 * math.sin(a)))
            rings.append(ring)
        p = Piece()
        p.loft(rings, "charcoal", "cinder_b", "cinder_b")
        b.put(p, *b.spot(.35), rng.uniform(0, TAU),
              (rng.uniform(0, 3), rng.uniform(-.25, .25)), sink=.002)
    for _ in range(b.many(16, 46)):                       # hammer scale
        r = rng.uniform(.003, .013)
        p, c = Piece(), rng.uniform(-9, 9)
        p.thick = rng.uniform(.0006, .0014)
        p.patch(_polygon(rng, r, rng.randint(4, 7), 2, .06), 2,
                lambda x, y, t: (x, y, c * x * x), "scale")
        b.put(p, *b.spot(.42), rng.uniform(0, TAU),
              (rng.uniform(-.35, .35), rng.uniform(-.35, .35)), thin=True,
              stack=False)
    b.crumbs(b.many(28, 80), .0014, .005, ("cinder", "cinder_b", "ash",
                                           "charcoal"), .42)


def _leaves(b):
    rng, R = b.rng, b.R
    mats = {
        "spring": (("leaf_brown", "leaf_dark", "leaf_green"), (3, 3, 2)),
        "summer": (("leaf_green", "leaf_brown", "leaf_ochre"), (4, 2, 1)),
        "autumn": (("leaf_ochre", "leaf_russet", "leaf_brown", "leaf_green"),
                   (5, 4, 3, 1)),
        "winter": (("leaf_dark", "leaf_brown", "leaf_russet"), (5, 4, 1)),
    }[b.season]
    area = (R / .28) ** 1.6
    n = max(5, round(b.many(16, 56) * area))
    n = min(n, 80)
    c, s = math.cos(b.yaw), math.sin(b.yaw)
    for i in range(b.many(1, 4)):
        b.twig(*b.spot(.3, 1.6), rng.uniform(.3, .85) * R,
               rng.uniform(.0016, .003))
    if b.d > .3:
        b.mound(0, -0, R * .6, R * .3, b.yaw, .003, ("muck", "leaf_dark"),
                6, 30)
    kinds = rng.sample(("maple", "oak", "elm", "willow"), 3)
    for i in range(n):
        # Crescent drift along yaw: packed on one edge, trailing off it.
        a = rng.gauss(0, .40)
        o = abs(rng.gauss(0, .34)) - .22 + .28 * a * a
        r = math.hypot(a, o)
        if r > .9:
            a, o = a * .8 / r, o * .8 / r
        px, py = (a * c - o * s) * R, (a * s + o * c) * R
        wet = float(b.wet_at(b.x + px, b.y + py))
        curl = rng.uniform(.03, .34) * (1 - .72 * wet)
        blade = rng.choices(*mats)[0]
        under = {"leaf_ochre": "straw_b", "leaf_russet": "leaf_brown",
                 "leaf_green": "herb_rib"}.get(blade, blade)
        vein = "leaf_vein" if blade != "leaf_dark" else "leaf_brown"
        size = min(rng.uniform(.038, .074), R * .30)
        kind = rng.choices(kinds, (4, 3, 2))[0]
        if kind == "maple":
            p = _maple(rng, size * .60, blade, vein, under, curl)
        else:
            w = {"oak": .56, "elm": .58, "willow": .24}[kind]
            p = _leaf(rng, size * 1.15, size * 1.15 * w, kind, blade, vein,
                      under, pitch=0, bend=-curl * rng.uniform(1, 5)
                      * rng.choice((1, 1, -.6)), fold=curl * 1.3,
                      ruffle=.10 + curl * .35, stem=size * .28)
        flip = math.pi if rng.random() < .28 else 0
        tilt = .42 * (1 - .6 * wet)
        b.put(p, px, py, rng.uniform(0, TAU),
              (flip + rng.uniform(-tilt, tilt), rng.uniform(-tilt, tilt)),
              thin=True, stack=i % 3 == 0)
    b.crumbs(b.many(6, 20), .0015, .005, ("leaf_dark", "leaf_brown", "grit"))
    for _ in range(b.many(3, 12)):
        b.straw(*b.spot(.4, 1.5), rng.uniform(0, TAU), rng.uniform(.03, .1))


def _ring_sweep(path, section):
    """Rings for a closed loft around a CCW horizontal path."""
    rings, n = [], len(path)
    for i, p in enumerate(path):
        d = (Vector(path[(i + 1) % n]) - Vector(path[i - 1])).normalized()
        d0 = (Vector(p) - Vector(path[i - 1])).normalized()
        inward = Vector((-d.y, d.x))
        miter = 1 / max(.6, d.dot(d0))
        rings.append([(p[0] + inward.x * a * miter,
                       p[1] + inward.y * a * miter, z)
                      for a, z in section(i)])
    return rings


def _grate(b):
    """Cast iron drain cover; its long side follows yaw (0 = along +X)."""
    rng, R = b.rng, b.R
    hx, hy = R * .89, R * .37
    c, s = math.cos(b.yaw), math.sin(b.yaw)
    samples = []
    for i in range(25):
        for j in range(13):
            u, v = (i / 12 - 1) * hx, (j / 6 - 1) * hy
            x, y = u * c - v * s, u * s + v * c
            samples.append((x, y, b.ground(x, y)))
    a = np.array(samples)
    fit = np.linalg.lstsq(np.c_[a[:, :2], np.ones(len(a))], a[:, 2],
                          rcond=None)[0]
    res = a[:, 2] - np.c_[a[:, :2], np.ones(len(a))] @ fit
    lift = float(res.max()) + .009

    def top(x, y):
        return fit[0] * x + fit[1] * y + fit[2] + lift
    deep = float(res.max() - res.min()) + .022
    off = _offset(rng)
    fw = max(.013, R * .075)

    # Dark well, following the ground just above it so it can never z-fight.
    p = Piece()
    nx, ny = max(24, int(hx / .005)), max(10, int(hy / .005))
    ix, iy = hx - fw * .5, hy - fw * .5
    for i in range(nx + 1):
        for j in range(ny + 1):
            p.v.append(Vector(((2 * i / nx - 1) * ix, (2 * j / ny - 1) * iy,
                               0)))
    for i in range(nx):
        for j in range(ny):
            k = i * (ny + 1) + j
            p.face((k, k + ny + 1, k + ny + 2, k + 1), "void")
    b.put(p, 0, 0, b.yaw, zfunc=lambda x, y: min(b.ground(x, y) + .0025,
                                                 top(x, y) - .0055))

    def worn(pt, amp=.0011):
        q = Vector(pt)
        n = noise.noise(q * 38 + off) + .5 * noise.noise(q * 110 + off)
        return q + Vector((amp * .5 * n, amp * .5 * n, amp * n))

    def iron(crown):
        """Polished where feet and wheels rub, rusted down the sides."""
        return lambda i, j: crown.get(j, "rust")

    p = Piece()
    rc, path = R * .045, []
    for cx, cy, a0 in ((hx, hy, 0), (-hx, hy, 1), (-hx, -hy, 2), (hx, -hy, 3)):
        for k in range(4):
            ang = (a0 + k / 3) * math.pi / 2
            path.append((cx - math.copysign(rc, cx) + rc * math.cos(ang),
                         cy - math.copysign(rc, cy) + rc * math.sin(ang)))
        nxt = {0: (-hx + rc, hy), 1: (-hx, -hy + rc), 2: (hx - rc, -hy),
               3: (hx, hy - rc)}[a0]
        last = path[-1]
        m = 30 if a0 in (0, 2) else 12
        path += [(_lerp(last[0], nxt[0], k / m), _lerp(last[1], nxt[1], k / m))
                 for k in range(1, m)]
    bev = min(.0028, fw * .2)
    rings = _ring_sweep(path, lambda i: (
        (0, -bev), (0, -deep), (fw, -deep), (fw, -bev), (fw - bev, 0),
        (fw * .5, .0009), (bev, 0)))
    # Section must run CCW about travel: (inward, up) is right-handed.
    p.loft([[worn(q) for q in r] for r in rings],
           iron({3: "iron", 4: "iron_worn", 5: "iron", 6: "iron"}),
           closed=True)

    slots = max(6, min(12, round(2 * hx / .042)))
    pitch = 2 * (hx - fw) / slots
    bw = pitch * .20
    span = hy - fw * .55
    broken = rng.randrange(1, slots - 1) if rng.random() < .3 else -1
    for i in range(1, slots):
        x0 = -hx + fw + pitch * i + rng.uniform(-.03, .03) * pitch
        w = bw * rng.uniform(.88, 1.12)
        skew, sag = rng.uniform(-.0016, .0016), rng.uniform(.0003, .0014)
        n, rings = 16, []
        # A snapped bar stops short with a ragged end.
        end = rng.uniform(.1, .5) if i == broken else 1
        for k in range(n + 1):
            t = _lerp(-1, end, k / n)
            z = -.0012 - sag * (1 - t * t)
            x = x0 + skew * t
            jag = [rng.uniform(-.004, .004) if k == n and end < 1 else 0
                   for _ in range(7)]
            # travel +y: side = up x d = -x, so CCW runs (-x, up)
            sec = ((w, -.003), (w * .7, 0), (0, .0007), (-w * .7, 0),
                   (-w, -.003), (-w * .7, -deep), (w * .7, -deep))
            rings.append([worn((x + a_, t * span + jag[q], z + h))
                          for q, (a_, h) in enumerate(reversed(sec))])
        p.loft(rings, iron({2: "iron", 3: "iron_worn", 4: "iron",
                             5: "iron"}))
    rail = []                                             # tie bar below
    for k in range(41):
        x = _lerp(-1, 1, k / 40) * (hx - fw * .55)
        rail.append([worn((x, y, z), .0007) for y, z in (
            (-bw * .8, -deep), (bw * .8, -deep), (bw * .8, -.0062),
            (0, -.0052), (-bw * .8, -.0062))])
    p.loft(rail, iron({2: "iron", 3: "iron"}))
    for sx in (-1, 1):                                    # corner rivets
        for sy in (-1, 1):
            p.lump((fw * .27, fw * .27, fw * .2), 2, "iron_worn",
                   center=(sx * (hx - fw * .62), sy * (hy - fw * .62), .0006))
    b.put(p, 0, 0, b.yaw, zfunc=top)
    for _ in range(b.many(10, 22)):                       # rust scabs
        q = Piece()
        r = rng.uniform(.002, fw * .3)
        so = _offset(rng)
        q.patch([(r * 1.6 * g * math.cos(TAU * j / 12),
                  r * g * math.sin(TAU * j / 12)) for j in range(12)
                 for g in (.8 + .4 * noise.noise(so + Vector((j, 0, 0))),)],
                3, lambda x, y, t: (x, y, .0011 * (1 - t * t) - .0006),
                "rust", solid=True)
        side = rng.choice((-1, 1))
        u, v = rng.uniform(-.95, .95) * hx, side * (hy - fw * .5)
        if rng.random() < .25:
            u, v = side * (hx - fw * .5), rng.uniform(-.8, .8) * hy
        b.put(q, u * c - v * s, u * s + v * c, b.yaw,
              zfunc=lambda x, y: top(x, y) + .0009, stack=False)
    for side in (-1, 1):                                  # banked silt
        q, m, so = Piece(), 64, _offset(rng)
        for i in range(m + 1):
            t = i / m
            n = noise.noise(so + Vector((t * 7, 0, 0))) \
                + .5 * noise.noise(so + Vector((t * 23, 0, 0)))
            taper = min(1, 7 * min(t, 1 - t))
            wide = R * .13 * (.75 + .5 * n) * taper
            for j in range(7):
                k = j / 6
                u, v = (2 * t - 1) * hx * .93, side * (hy - .004 + wide * k)
                x, y = u * c - v * s, u * s + v * c
                g = b.ground(x, y)
                rise = max(0, top(x, y) - .003 - g) * (.62 + .3 * n) * taper
                q.v.append(Vector((x, y, g - .002 * k + rise
                                   * (1 - k) ** 1.6 + .0016 * (1 - k) * k * 4
                                   * noise.noise(so + Vector((t * 60, k * 4,
                                                              0))))))
        for i in range(m):
            for j in range(6):
                k = i * 7 + j
                f = (k, k + 7, k + 8, k + 1)
                q.face(f if side > 0 else f[::-1], "grit")
        b._commit(q, q.v, b.tier(0, 0))
    # Silt and litter caught against the ironwork.
    for _ in range(b.many(16, 50)):
        t, side = rng.uniform(-1, 1), rng.choice((-1, 1))
        u, v = t * (hx - fw * 1.3), side * (hy - fw * rng.uniform(1.05, 1.6))
        r = rng.uniform(.0015, .0042)
        b.put(_stone(rng, r, 1, rng.choice(("grit", "muck", "stone_b"))),
              u * c - v * s, u * s + v * c, rng.uniform(0, TAU),
              zfunc=lambda x, y, r=r: b.ground(x, y) + .003 + r * .3,
              stack=False)
    for _ in range(b.many(5, 16)):
        u, v = rng.uniform(-.8, .8) * hx, rng.gauss(0, .5) * hy
        b.straw(u * c - v * s, u * s + v * c, b.yaw + rng.gauss(0, .6),
                rng.uniform(.03, .11))
    if b.season in ("autumn", "winter") or rng.random() < .3:
        for _ in range(b.many(1, 3)):
            u, v = rng.uniform(-.7, .7) * hx, rng.uniform(-.7, .7) * hy
            blade = rng.choice(("leaf_brown", "leaf_russet", "leaf_ochre"))
            p = _leaf(rng, .042, .024, rng.choice(("oak", "elm")), blade,
                      "leaf_vein", bend=.2, fold=.1, stem=.011)
            b.put(p, u * c - v * s, u * s + v * c, rng.uniform(0, TAU),
                  zfunc=lambda x, y: top(x, y) + .0022, stack=False)


def _gravel(b):
    rng, R = b.rng, b.R
    b.mound(*b.spot(.05), R * .8, R * .55, b.yaw, .006,
            ("grit", "muck"), rough=.8)
    n, top = b.many(34, 95), min(.034, R * .125)
    names = ("stone_a", "stone_b", "stone_c", "stone_d", "stone_e")
    weights = (5, 5, 3, 2, 1)
    for i in range(n):
        r = max(.0035, top * _lerp(1, .15, (i / n) ** .42)
                * rng.uniform(.8, 1.2))
        p = _stone(rng, r, 4 if r > .02 else 3 if r > .009 else 2,
                   rng.choices(names, weights)[0], rng.random() ** 1.3)
        b.put(p, *b.spot(.27 + .17 * i / n, 1.35), rng.uniform(0, TAU),
              (rng.uniform(-.4, .4), rng.uniform(-.4, .4)),
              sink=r * rng.uniform(.12, .38))
    b.crumbs(b.many(35, 110), .0014, .0042,
             ("stone_a", "stone_b", "stone_c", "grit"), .42, 1.2)


def _long_bone(rng, length, r, knuckle=True):
    """Shank with a double-condyle joint at one end, chopped at the other."""
    n, m, off = 26, 18, _offset(rng)
    rings, chop = [], rng.uniform(-.7, .7)
    for i in range(n + 1):
        t = i / n
        g = max(0, 1 - t / .30) ** 1.6 if knuckle else 0
        end = math.sqrt(max(.02, 1 - (1 - min(1, t / .09)) ** 2)) \
            if knuckle else 1
        ring = []
        for j in range(m):
            a = TAU * j / m
            ca, sa = math.cos(a), math.sin(a)
            q = r * (1 + .26 * (2 * t - .9) ** 2
                     + .05 * noise.noise(Vector((t * 5, ca, sa)) + off))
            # Two condyles: broad in y with a groove down the middle.
            ry = q * (1 + 1.05 * g) * end
            rz = q * (1 + .55 * g) * end * (1 - .30 * g * (1 - abs(ca)))
            x = t * length - .42 * r * g * abs(ca)
            if i == n:
                x += r * (.5 * ca * chop + .22 * noise.noise(
                    Vector((ca * 3, sa * 3, 0)) + off))
            ring.append((x, ca * ry, sa * rz + .035 * length * t * t))
        rings.append(ring)
    lip = rings[-1]
    c = sum((Vector(q) for q in lip), Vector()) / m
    rings.append([c.lerp(Vector(q), .60) for q in lip])
    rings.append([c.lerp(Vector(q), .52) - Vector((r * .55, 0, 0))
                  for q in lip])

    def mat(i, j):
        if i > n:
            return "marrow"
        return "bone_b" if i == n or i < 4 else "bone"
    p = Piece()
    p.loft(rings, mat, True, "marrow")
    return p


def _bones(b):
    rng, R = b.rng, b.R
    k = min(1.0, R / .22)
    b.mound(0, 0, R * .5, R * .34, b.yaw, .004, ("muck", "grit", "marrow"),
            6, 30)
    for i in range(b.many(1, 3)):
        p = _long_bone(rng, rng.uniform(.085, .14) * k,
                       rng.uniform(.0075, .0105) * k)
        b.put(p, *b.spot(.24, 1.4), b.yaw + rng.gauss(0, 1.0),
              (rng.uniform(-.5, .5), 0), sink=.0015)
    for _ in range(b.many(2, 5)):                         # chopped ribs
        l, r = rng.uniform(.07, .15) * k, rng.uniform(.0042, .0058) * k
        arc, off = rng.uniform(.5, 1.2), _offset(rng)
        pts = [_arch(Vector((l * i / 15, 0, 0)), arc / 2, arc, l)
               for i in range(16)]
        p = Piece()
        tone = [noise.noise(Vector((i * .35, 0, 0)) + off) for i in range(16)]
        shade = rng.choice(("bone", "bone", "bone_b"))
        p.tube(pts, [r * (1 + .25 * abs(i / 15 - .5)
                          + .1 * tone[i]) for i in range(16)], 10,
               shade, .5, "marrow")
        # Ribs lie on their side, so turn the arc into the ground plane.
        p.turn(Matrix.Rotation(math.pi / 2 + rng.uniform(-.35, .35), 3, "X"))
        b.put(p, *b.spot(.3, 1.3), rng.uniform(0, TAU), sink=.001)
    for _ in range(b.many(1, 2)):                         # vertebra
        s, p, off = rng.uniform(.0105, .0135) * k, Piece(), _offset(rng)
        rings = []
        for i, (x, q) in enumerate(((-.9, .72), (-.95, .92), (-.7, 1.05),
                                    (-.25, .85), (.25, .85), (.7, 1.05),
                                    (.95, .92), (.9, .72))):
            rings.append([(x * s * .72, q * s * math.cos(TAU * j / 16),
                           q * s * .86 * math.sin(TAU * j / 16))
                          for j in range(16)])
        p.loft(rings, lambda i, j: "bone_b" if i in (0, 6) else "bone",
               "bone_b", "bone_b")
        p.tube([(0, .72 * s * math.cos(a), s * (.45 + 1.15 * math.sin(a)))
                for a in [math.pi * i / 10 for i in range(11)]],
               s * .30, 8, "bone")
        p.tube([(0, 0, 1.45 * s), (-.25 * s, 0, 2.2 * s), (-.6 * s, 0, 2.9 * s),
                (-.75 * s, 0, 3.1 * s)],
               [s * .20, s * .22, s * .24, s * .12], 10, "bone", 1.8)
        for q in (-1, 1):
            p.tube([(0, q * .5 * s, .9 * s), (-.1 * s, q * 1.4 * s, s),
                    (-.3 * s, q * 2.0 * s, 1.15 * s),
                    (-.35 * s, q * 2.2 * s, 1.2 * s)],
                   [s * .36, s * .27, s * .30, s * .14], 8, "bone", .6)
        b.put(p, *b.spot(.28), rng.uniform(0, TAU),
              (rng.choice((1.35, -1.35, 2.2)), rng.uniform(-.3, .3)),
              sink=.001)
    for _ in range(b.many(3, 8)):                         # fat and gristle
        r, off = rng.uniform(.006, .0125) * k, _offset(rng)

        def disp(v):
            f = noise.noise(v * 1.3 + off)
            g = 1 - abs(noise.noise(v * 3.2 + off)) * 1.6
            v = v * (1 + .45 * f + .20 * g)
            v.z = v.z * .8 + .3 * noise.noise(Vector((v.x, v.y, 0)) * 2 + off)
            return v
        p, long = Piece(), rng.uniform(1.2, 2.1)
        if rng.random() < .75:
            p.lump((r * long, r, r * .45), 4, "meat", disp)
        p.lump((r * long * .95, r * .55, r * .5), 4, "fat", disp,
               (r * .1, r * .75, r * .05))
        b.put(p, *b.spot(.33), rng.uniform(0, TAU), sink=.0015)
    for _ in range(b.many(5, 16)):                        # splinters
        r = rng.uniform(.002, .0062)
        b.put(_stone(rng, r, 2, rng.choice(("bone", "bone_b", "bone_b")), 0,
                     .5), *b.spot(.42), rng.uniform(0, TAU), sink=r * .15,
              stack=False)
    for _ in range(b.many(4, 14)):
        b.straw(*b.spot(.4), rng.uniform(0, TAU), rng.uniform(.03, .09))


# Highest the stacking field may rise at the centre, as a share of the radius.
HEAP = {"manure": .17, "cinders": .15, "gravel": .09, "refuse": .10,
        "leaves": .12, "sherds": .16, "bones": .12, "chaff": .12}

KINDS = {
    "manure": _manure, "refuse": _refuse, "weeds": _weeds,
    "sherds": _sherds, "chaff": _chaff, "cinders": _cinders,
    "leaves": _leaves, "grate": _grate, "gravel": _gravel, "bones": _bones,
}


def make_detail(item, collection, height_at, wet_at):
    """Build one weathering prop and return it as a single joined mesh object.

    item: dict with ``id`` (unique ASCII, <= 40), ``kind`` (see ``KINDS``),
        ``x``/``y`` in metres, ``radius_m``, ``yaw_deg`` (CCW from +X),
        integer ``seed``, ``scale`` 0..1 (scatter density, not size) and
        ``season`` ('spring', 'summer', 'autumn', 'winter').
    collection: bpy collection that receives the object.
    height_at(x, y): street elevation in metres. wet_at(x, y): 0..1.

    The origin sits at (x, y, height_at(x, y)) with no rotation or scale; yaw
    is baked into the mesh and orients drifts, joints and the grate. All
    vertices stay within radius_m horizontally; plants are the only tall kind.
    The same item on the same street always gives the same mesh.

    Practical limits:
    * Pieces are embedded a few millimetres, and deposits taper below the
      street at the rim, so geometry under the surface is intentional.
    * height_at is called thousands of times per item, anywhere within
      radius_m of the centre, so it must be cheap and defined there.
    * wet_at picks a shared dry/damp/wet palette material per piece. Pass
      ``lambda x, y: 0`` if a later shader applies wetness itself.
    * The grate is a surface cover: the street needs no hole, and the frame
      rises about 9 mm above the highest ground beneath it.
    * Meshes are dense, roughly 3k-60k triangles depending on kind, radius and
      scale; use LODs or Nanite downstream. Heaps, leaves and gravel at
      scale 1 are the heaviest.
    * UVs are metre-scaled box projections, for tiling maps and not baking.
    """
    name, kind = item["id"], item["kind"]
    if not (isinstance(name, str) and name.isascii() and 0 < len(name) <= 40):
        raise ValueError(f"id must be 1-40 ASCII characters: {name!r}")
    if bpy.data.objects.get(name):
        raise ValueError(f"an object named {name!r} already exists")
    if kind not in KINDS:
        raise ValueError(f"{name}: unknown kind {kind!r}")
    if item.get("season", "autumn") not in SEASONS:
        raise ValueError(f"{name}: unknown season {item['season']!r}")
    radius = float(item["radius_m"])
    if not (math.isfinite(radius) and radius > 0):
        raise ValueError(f"{name}: radius_m must be positive")
    builder = Builder(item, height_at, wet_at)
    KINDS[kind](builder)
    return builder.finish(name, collection)
