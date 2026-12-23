"""Geometry toolkit for blender_enemy.py: lofted tubes, a fused skin, conforming armour.

Everything here works in "design units" (the creature is scaled to its real
height afterwards). Axes: the enemy faces -Y, +X is its left side, +Z is up.
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree


def mirror(point, side):
    """Point authored for the left side (+X), moved to `side` (+1 / -1)."""
    return Vector((point[0] * side, point[1], point[2]))


def bone_weights(spec):
    """'chest' -> {'chest': 1}; ('chest', 'neck') -> an even blend at a joint."""
    names = (spec,) if isinstance(spec, str) else spec
    return {name: 1.0 / len(names) for name in names}


def _spline(rows, sub):
    rows = np.asarray(rows, float)
    if len(rows) < 3:
        ts = np.linspace(0, 1, sub + 1)[:, None]
        return rows[0] * (1 - ts) + rows[-1] * ts
    ext = np.vstack([2 * rows[0] - rows[1], rows, 2 * rows[-1] - rows[-2]])
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1:i + 3]
        for t in np.arange(sub) / sub:
            out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    out.append(ext[-2])
    return np.array(out)


def tube(ctrl, sides=14, sub=4, up=(0, 0, 1), ridges=0.0, cap=3):
    """Closed loft through ctrl = [(position, half_width, half_height, bone_spec), ...].

    `ridges` modulates the radius on alternate rings (horn growth rings).
    Returns (vertices, faces, per-vertex weight dicts).
    """
    data = _spline([[*c[0], c[1], c[2]] for c in ctrl], sub)
    count = len(data)
    # Bone weights blend linearly between neighbouring control points.
    ring_w = []
    for i in range(count):
        t = i / (count - 1) * (len(ctrl) - 1)
        k = min(int(t), len(ctrl) - 2)
        f = t - k
        mix = {}
        for spec, share in ((ctrl[k][3], 1 - f), (ctrl[k + 1][3], f)):
            for name, w in bone_weights(spec).items():
                mix[name] = mix.get(name, 0.0) + w * share
        ring_w.append(mix)

    centers = [Vector(row[:3]) for row in data]
    tangents = [(centers[min(i + 1, count - 1)] - centers[max(i - 1, 0)]).normalized()
                for i in range(count)]
    right = tangents[0].cross(Vector(up))
    if right.length < 1e-3:
        right = tangents[0].orthogonal()
    right.normalize()
    rings = []
    for i in range(count):
        t = tangents[i]
        right = (right - t * right.dot(t)).normalized()
        lift = right.cross(t).normalized()
        scale = 1 + (ridges if i % 2 else -ridges)
        rw = max(data[i][3], 1e-4) * scale
        rh = max(data[i][4], 1e-4) * scale
        here = (centers[i], right.copy(), lift, rw, rh, ring_w[i])

        def cap_ring(c, sign):
            a = c / (cap + 1) * math.pi / 2
            return (here[0] + t * (sign * min(rw, rh) * math.sin(a)), here[1], lift,
                    rw * math.cos(a), rh * math.cos(a), here[5])

        if i == 0:
            rings += [cap_ring(c, -1) for c in range(cap, 0, -1)]
        rings.append(here)
        if i == count - 1:
            rings += [cap_ring(c, 1) for c in range(1, cap + 1)]
    verts, weights, faces = [], [], []
    for center, r, l, rw, rh, w in rings:
        for s in range(sides):
            a = 2 * math.pi * s / sides
            verts.append(center + r * math.cos(a) * rw + l * math.sin(a) * rh)
            weights.append(w)
    for i in range(len(rings) - 1):
        for s in range(sides):
            n = (s + 1) % sides
            faces.append((i * sides + s, i * sides + n, (i + 1) * sides + n, (i + 1) * sides + s))
    verts += [rings[0][0], rings[-1][0]]
    weights += [rings[0][5], rings[-1][5]]
    a, b, top = len(verts) - 2, len(verts) - 1, (len(rings) - 1) * sides
    for s in range(sides):
        n = (s + 1) % sides
        faces.append((a, n, s))
        faces.append((b, top + s, top + n))
    return verts, faces, weights


def ellipsoid(center, radii, bone, basis=None, seg=16, rings=10):
    basis = basis or Matrix.Identity(3)
    c = Vector(center)
    verts = [c + basis @ Vector((0, 0, -radii[2]))]
    for i in range(1, rings):
        a = -math.pi / 2 + math.pi * i / rings
        for s in range(seg):
            b = 2 * math.pi * s / seg
            verts.append(c + basis @ Vector((radii[0] * math.cos(a) * math.cos(b),
                                             radii[1] * math.cos(a) * math.sin(b),
                                             radii[2] * math.sin(a))))
    verts.append(c + basis @ Vector((0, 0, radii[2])))
    faces = [(0, 1 + (s + 1) % seg, 1 + s) for s in range(seg)]
    for i in range(rings - 2):
        for s in range(seg):
            n = (s + 1) % seg
            faces.append((1 + i * seg + s, 1 + i * seg + n, 1 + (i + 1) * seg + n, 1 + (i + 1) * seg + s))
    top, last = len(verts) - 1, 1 + (rings - 2) * seg
    faces += [(top, last + s, last + (s + 1) % seg) for s in range(seg)]
    return verts, faces, [bone_weights(bone)] * len(verts)


def basis_from_normal(normal, along=(0, -1, 0)):
    """3x3 matrix whose Z is `normal` and whose X follows `along`."""
    z = Vector(normal).normalized()
    x = Vector(along) - z * Vector(along).dot(z)
    if x.length < 1e-3:
        x = z.orthogonal()
    x.normalize()
    return Matrix((x, z.cross(x), z)).transposed()


class Body:
    """Collects flesh volumes (fused into one skin) and rigid named parts."""

    def __init__(self, rng):
        self.rng = rng
        self.flesh = []
        self.rigid = []          # dicts: name, verts, faces, bone, mat
        self.skin = None         # (Nx3 array, faces, weight matrix, bone names)
        self.bvh = None
        self.weak = None         # dict: point, normal, radius, bone

    # -- flesh -------------------------------------------------------------
    def limb(self, ctrl, **kw):
        self.flesh.append(tube(ctrl, **kw))

    def mass(self, center, radii, bone, basis=None):
        self.flesh.append(ellipsoid(center, radii, bone, basis))

    def fuse(self, voxel, smooth=5, rough=0.012):
        """Union every flesh volume into one watertight, weighted skin."""
        verts, faces, weights = [], [], []
        for v, f, w in self.flesh:
            base = len(verts)
            verts += v
            faces += [tuple(i + base for i in face) for face in f]
            weights += w
        src = bpy.data.meshes.new("_flesh_src")
        src.from_pydata(verts, [], faces)
        bm = bmesh.new()
        bm.from_mesh(src)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(src)
        bm.free()
        ob = bpy.data.objects.new("_flesh_src", src)
        bpy.context.scene.collection.objects.link(ob)
        mod = ob.modifiers.new("Voxel", "REMESH")
        mod.mode, mod.voxel_size, mod.adaptivity = "VOXEL", voxel, 0.0
        graph = bpy.context.evaluated_depsgraph_get()
        out = bpy.data.meshes.new_from_object(ob.evaluated_get(graph), depsgraph=graph)
        co = np.empty(len(out.vertices) * 3)
        out.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        faces = [tuple(p.vertices) for p in out.polygons]
        edges = np.empty(len(out.edges) * 2, int)
        out.edges.foreach_get("vertices", edges)
        edges = edges.reshape(-1, 2)
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(src)
        bpy.data.meshes.remove(out)
        if not len(co):
            raise RuntimeError("the fused skin came out empty")

        # Keep the main shell only: loose islands would float beside the body.
        parent = np.arange(len(co))
        while True:
            before = parent.copy()
            low = np.minimum(parent[edges[:, 0]], parent[edges[:, 1]])
            np.minimum.at(parent, edges[:, 0], low)
            np.minimum.at(parent, edges[:, 1], low)
            parent = parent[parent]
            if (parent == before).all():
                break
        labels, sizes = np.unique(parent, return_counts=True)
        keep = parent == labels[sizes.argmax()]
        remap = np.cumsum(keep) - 1
        co = co[keep]
        faces = [tuple(int(remap[i]) for i in f) for f in faces if keep[f[0]]]
        edges = remap[edges[keep[edges[:, 0]]]]
        degree = np.bincount(edges.ravel(), minlength=len(co)).astype(float)[:, None]

        def average(values):
            total = np.zeros_like(values)
            np.add.at(total, edges[:, 0], values[edges[:, 1]])
            np.add.at(total, edges[:, 1], values[edges[:, 0]])
            return total / degree

        for _ in range(smooth):      # Taubin: removes voxel steps, keeps volume
            co = co + 0.6 * (average(co) - co)
            co = co - 0.55 * (average(co) - co)

        names = sorted({n for w in weights for n in w})
        column = {n: i for i, n in enumerate(names)}
        tree = KDTree(len(verts))
        for i, v in enumerate(verts):
            tree.insert(v, i)
        tree.balance()
        table = np.zeros((len(co), len(names)))
        for i, p in enumerate(co):
            for _, j, dist in tree.find_n(Vector(p), 4):
                for name, w in weights[j].items():
                    table[i, column[name]] += w / (dist + 1e-3)
        table /= table.sum(1, keepdims=True)
        for _ in range(8):
            table = 0.5 * table + 0.5 * average(table)
        # Four influences per vertex, the usual engine limit.
        if len(names) > 4:
            order = np.argsort(-table, axis=1, kind="stable")[:, 4:]
            np.put_along_axis(table, order, 0.0, axis=1)
        table[table < 0.01] = 0
        table /= table.sum(1, keepdims=True)

        # Slight organic unevenness, seeded and mirrored left/right.
        off = Vector([self.rng.uniform(-50, 50) for _ in range(3)])
        for i, p in enumerate(co):
            n = noise.noise_vector(Vector((abs(p[0]), p[1], p[2])) * 7 + off) * rough
            co[i] += (n.x * max(-1, min(1, p[0] / .05)), n.y, n.z)
        co[:, 2] = np.maximum(co[:, 2], 0)     # soles press flat onto the ground
        self.skin = (co, faces, table, names)
        self.bvh = BVHTree.FromPolygons([Vector(p) for p in co], faces)

    def settle(self, feet, press=.004, zone=.12):
        """Press every sole, toe and claw of each foot flat onto z = 0.

        Lofting, smoothing and noise leave them a few millimetres high. The shift
        fades out over `zone`, so ankles and heel spurs keep their shape.
        """
        co, _, table, names = self.skin

        def lowered(z, low):
            return max(0.0, z - (low + press) * max(0.0, 1 - max(z, 0.0) / zone))
        for foot in feet:
            share = table[:, names.index(foot)]
            low = co[share > .5, 2].min()
            for i in np.nonzero(share)[0]:
                co[i, 2] += (lowered(co[i, 2], low) - co[i, 2]) * min(1.0, share[i] * 2)
            for part in self.rigid:
                low = min(v.z for v in part["verts"])
                if part["bone"] == foot and low < zone * .3:
                    for v in part["verts"]:
                        v.z = lowered(v.z, low)

    # -- surface queries ---------------------------------------------------
    def surface(self, origin, direction, limit=1.0):
        """Skin point and outward normal seen from a point inside the body."""
        d = Vector(direction).normalized()
        hit, normal, _, _ = self.bvh.ray_cast(Vector(origin), d, limit)
        if hit is None:
            hit, normal, _, _ = self.bvh.find_nearest(Vector(origin) + d * limit * 0.5)
        if normal.dot(d) < 0:
            normal = -normal
        return hit, normal

    # -- rigid parts -------------------------------------------------------
    def part(self, name, geo, bone, mat, clear_weak=False):
        """Register one rigid object. With clear_weak it yields to the weak point."""
        verts, faces = geo[0], geo[1]
        if clear_weak and self.weak:
            w = self.weak
            if min((v - w["point"]).length for v in verts) < w["radius"] * 1.55:
                return False
        self.rigid.append(dict(name=name, bone=bone, mat=mat, faces=faces,
                               verts=[Vector((v.x, v.y, max(v.z, 0.0))) for v in verts]))
        return True

    def spike(self, name, base, tip, radius, bone, mat="claw", bend=(0, 0, 0), flat=1.0,
              ridges=0.0, clear_weak=False, sides=10):
        base, tip = Vector(base), Vector(tip)
        mid = base.lerp(tip, 0.5) + Vector(bend)
        geo = tube([(base, radius, radius * flat, bone), (mid, radius * 0.66, radius * 0.66 * flat, bone),
                    (tip, radius * 0.05, radius * 0.05, bone)], sides=sides, sub=5, ridges=ridges, cap=2)
        return self.part(name, geo, bone, mat, clear_weak)

    def plate(self, name, a, b, bone, theta=0.0, spread=0.9, up=(0, 0, 1), lift=(0.004, 0.03),
              thick=0.022, ridge=0.02, sweep=0.35, taper=(0.75, 1.0, 0.45), limit=0.6, mat="plate"):
        """Armour that follows the skin around the axis a->b.

        theta: centre angle about the axis (0 = `up`); spread: half angle.
        lift: gap at the front and rear edge, so successive plates overlap.
        taper: relative half angle at the front, middle and rear.
        """
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        u0 = Vector(up) - axis * Vector(up).dot(axis)
        u0.normalize()
        r0 = axis.cross(u0)
        us = [0, .05, .2, .4, .6, .8, .95, 1]
        vs = [-1, -.9, -.62, -.32, 0, .32, .62, .9, 1]
        outer, inner = [], []
        for u in us:
            t = u * 2
            half = spread * (taper[0] + (taper[1] - taper[0]) * t if t < 1
                             else taper[1] + (taper[2] - taper[1]) * (t - 1))
            row = []
            for v in vs:
                ang = theta + v * half
                d = u0 * math.cos(ang) + r0 * math.sin(ang)
                o = a.lerp(b, u - sweep * abs(v) ** 1.6 * 0.5)
                hit, _, _, dist = self.bvh.ray_cast(o, d, limit)
                row.append((o, d, dist if hit else None))
            known = sorted(r[2] for r in row if r[2] is not None)
            if not known:
                return False
            mid = known[len(known) // 2]
            for (o, d, dist), v in zip(row, vs):
                # Rays that slip into a neighbouring limb are pulled back to the plate.
                dist = min(dist if dist is not None else mid, mid * 1.45)
                edge = 0.35 if (abs(v) == 1 or u in (0, 1)) else 1.0
                gap = lift[0] + (lift[1] - lift[0]) * u
                outer.append(o + d * (dist + gap + thick * edge + ridge * max(0, 1 - abs(v) * 2.2) * edge))
                inner.append(o + d * (dist + gap * 0.5 - 0.006))
        nv, nu = len(vs), len(us)
        k = len(outer)
        faces = []
        for i in range(nu - 1):
            for j in range(nv - 1):
                q = (i * nv + j, i * nv + j + 1, (i + 1) * nv + j + 1, (i + 1) * nv + j)
                faces += [q, tuple(x + k for x in reversed(q))]
        rim = (list(range(nv)) + [i * nv + nv - 1 for i in range(1, nu)]
               + [(nu - 1) * nv + j for j in range(nv - 2, -1, -1)] + [i * nv for i in range(nu - 2, 0, -1)])
        for i, p in enumerate(rim):
            q = rim[(i + 1) % len(rim)]
            faces.append((p, p + k, q + k, q))
        if self.part(name, (outer + inner, faces), bone, mat, clear_weak=True):
            return True
        if spread < .6:
            return False
        # The weak point is in the way: flank it with two narrower plates instead.
        return any([self.plate(f"{name}_{tag}", a, b, bone, theta + turn * spread * .72, spread * .36, up, lift,
                               thick, ridge * .6, sweep, taper, limit, mat) for turn, tag in ((-1, "A"), (1, "B"))])

    def eye(self, name, origin, direction, size, bone, along=(0, -1, 0), slim=0.45):
        p, n = self.surface(origin, direction)
        b = basis_from_normal(n, along)
        self.part(name + "_Socket", ellipsoid(p - n * size * .12, (size * 1.5, size * (slim + .42), size * .42), bone, b),
                  bone, "dark")
        self.part(name, ellipsoid(p + n * size * .12, (size, size * slim, size * .5), bone, b), bone, "tell")

    def weak_point(self, origin, direction, radius, bone, raised=0.0):
        """Glowing core in a broken collar. Call before adding plates: they avoid it."""
        p, n = self.surface(origin, direction)
        self.weak = dict(point=p, normal=n, radius=radius, bone=bone)
        b = basis_from_normal(n)
        self.part("WeakPoint_Bed", ellipsoid(p, (radius * 1.22, radius * 1.22, radius * .4), bone, b, seg=20),
                  bone, "dark")
        self.part("WeakPoint_Core", ellipsoid(p + n * radius * (.2 + raised * .4),
                                              (radius * .86, radius * .86, radius * (.62 + raised)), bone, b, seg=20),
                  bone, "tell")
        teeth = 7
        for i in range(teeth):
            a = 2 * math.pi * (i + .5) / teeth
            d = b @ Vector((math.cos(a), math.sin(a), 0))
            foot = p + d * radius * 1.18 - n * radius * .35
            self.spike(f"WeakPoint_Collar.{i + 1:02d}", foot,
                       foot + n * radius * self.rng.uniform(.95, 1.35) - d * radius * .12,
                       radius * self.rng.uniform(.3, .42), bone, "plate", bend=d * radius * .22, sides=7)
        return p, n
