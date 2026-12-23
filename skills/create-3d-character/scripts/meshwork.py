"""NumPy triangle raster used for UV baking, depth tests and fitting previews."""
import numpy as np


def raster(xy, size, depth=None):
    """Return triangle index and barycentric weights for each pixel centre.

    xy is (triangles, 3, 2) in pixels. Larger depth wins, later triangles win without it.
    """
    w, h = size
    owner = np.full((h, w), -1, np.int32)
    bary = np.zeros((h, w, 3), np.float32)
    front = np.full((h, w), -np.inf, np.float32)
    lo = np.maximum(np.ceil(xy.min(1)-.5), 0).astype(int)
    hi = np.minimum(np.floor(xy.max(1)-.5), [w-1, h-1]).astype(int)
    a, b, c = xy[:, 0], xy[:, 1], xy[:, 2]
    area = (b[:, 0]-a[:, 0])*(c[:, 1]-a[:, 1])-(b[:, 1]-a[:, 1])*(c[:, 0]-a[:, 0])
    for t in np.nonzero((hi >= lo).all(1) & (np.abs(area) > 1e-9))[0]:
        x = np.arange(lo[t, 0], hi[t, 0]+1)+.5
        y = (np.arange(lo[t, 1], hi[t, 1]+1)+.5)[:, None]
        q = 1/area[t]
        u = ((c[t, 0]-b[t, 0])*(y-b[t, 1])-(c[t, 1]-b[t, 1])*(x-b[t, 0]))*q
        v = ((a[t, 0]-c[t, 0])*(y-c[t, 1])-(a[t, 1]-c[t, 1])*(x-c[t, 0]))*q
        s = 1-u-v
        hit = (u > -1e-6) & (v > -1e-6) & (s > -1e-6)
        box = np.s_[lo[t, 1]:hi[t, 1]+1, lo[t, 0]:hi[t, 0]+1]
        if depth is not None:
            z = u*depth[t, 0]+v*depth[t, 1]+s*depth[t, 2]
            hit &= z > front[box]
            front[box][hit] = np.broadcast_to(z, hit.shape)[hit]
        owner[box][hit] = t
        block = bary[box]
        block[hit] = np.stack(np.broadcast_arrays(u, v, s), -1)[hit]
    return owner, bary, front


def triangles(faces):
    """Fan triangulation with (source face, corner) bookkeeping."""
    tri, corner, source = [], [], []
    for n, f in enumerate(faces):
        for i in range(1, len(f)-1):
            tri.append((f[0], f[i], f[i+1]))
            corner.append((0, i, i+1))
            source.append(n)
    return np.array(tri), np.array(corner), np.array(source)


def normals(points, tri):
    n = np.cross(points[tri[:, 1]]-points[tri[:, 0]], points[tri[:, 2]]-points[tri[:, 0]])
    out = np.zeros_like(points)
    for k in range(3):
        np.add.at(out, tri[:, k], n)
    return out/np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)


class Part:
    """Polygon mesh with per-corner UVs and dense bone weights, still plain arrays."""
    def __init__(self, v, f, uv, w, material):
        self.v = np.asarray(v, float)
        self.f = [list(map(int, q)) for q in f]
        self.uv = [np.asarray(q, float) for q in uv]
        self.w = np.asarray(w, float)
        self.material = material

    def compact(self):
        used = np.unique(np.concatenate(self.f))
        lut = np.full(len(self.v), -1)
        lut[used] = np.arange(len(used))
        self.v, self.w = self.v[used], self.w[used]
        self.f = [list(lut[q]) for q in self.f]
        return self

    def triangles(self):
        tri, corner, source = triangles(self.f)
        return tri, np.array([self.uv[s][c] for s, c in zip(source, corner)])


def clip(part, value):
    """Keep value >= 0. Cut edges exactly and interpolate position, UV and weights."""
    v, w, val = list(part.v), list(part.w), np.asarray(value, float)
    val = np.where(np.abs(val) < 1e-6, 0, val)
    made, faces, uvs = {}, [], []
    for f, uv in zip(part.f, part.uv):
        s = val[f]
        if (s >= 0).all():
            faces.append(f)
            uvs.append(uv)
            continue
        if (s <= 0).all():
            continue
        nf, nu = [], []
        for i in range(len(f)):
            j = (i+1) % len(f)
            if s[i] >= 0:
                nf.append(f[i])
                nu.append(uv[i])
            if s[i]*s[j] < 0:
                t = s[i]/(s[i]-s[j])
                key = (min(f[i], f[j]), max(f[i], f[j]))
                if key not in made:
                    made[key] = len(v)
                    v.append(part.v[f[i]]*(1-t)+part.v[f[j]]*t)
                    w.append(part.w[f[i]]*(1-t)+part.w[f[j]]*t)
                nf.append(made[key])
                nu.append(uv[i]*(1-t)+uv[j]*t)
        if len(nf) > 2:
            faces.append(nf)
            uvs.append(np.array(nu))
    return Part(v, faces, uvs, w, part.material).compact()


def edges(faces):
    """Unique edges, the edge of every corner, and how many faces use each edge."""
    a = np.concatenate(faces)
    b = np.concatenate([np.roll(f, -1) for f in faces])
    e, inv, count = np.unique(np.sort(np.stack([a, b], 1), axis=1), axis=0, return_inverse=True, return_counts=True)
    return e, inv.ravel(), count


def subdivide(part):
    """One Catmull-Clark step with smooth open borders. UVs stay linear."""
    n, m = len(part.v), len(part.f)
    size = np.array([len(f) for f in part.f])
    a = np.concatenate(part.f)
    owner = np.repeat(np.arange(m), size)
    e, inv, count = edges(part.f)

    def average(x):
        c = np.zeros((m, x.shape[1]))
        np.add.at(c, owner, x[a])
        return c/size[:, None]
    fv, fw = average(part.v), average(part.w)
    mid = part.v[e].mean(1)
    side = np.zeros_like(mid)
    np.add.at(side, inv, fv[owner])
    border = count != 2
    ev = np.where(border[:, None], mid, (part.v[e].sum(1)+side)/4)
    val = np.zeros(n)
    np.add.at(val, a, 1)
    q, r = np.zeros_like(part.v), np.zeros_like(part.v)
    np.add.at(q, a, fv[owner])
    deg = np.zeros(n)
    for k in (0, 1):
        np.add.at(r, e[:, k], mid)
        np.add.at(deg, e[:, k], 1)
    val, deg = np.maximum(val, 1), np.maximum(deg, 1)
    nv = (q/val[:, None]+2*r/deg[:, None]+(val-3)[:, None]*part.v)/val[:, None]
    be = e[border]
    bs, bn = np.zeros_like(part.v), np.zeros(n)
    for k in (0, 1):
        np.add.at(bs, be[:, k], mid[border])
        np.add.at(bn, be[:, k], 1)
    on = bn > 0
    nv[on] = np.where((bn[on] == 2)[:, None], part.v[on]/2+bs[on]/4, part.v[on])
    v = np.concatenate([nv, ev, fv])
    w = np.concatenate([part.w, part.w[e].mean(1), fw])
    faces, uvs, at = [], [], 0
    for k, (f, uv) in enumerate(zip(part.f, part.uv)):
        l = len(f)
        c = uv.mean(0)
        for i in range(l):
            j = i-1 if i else l-1
            faces.append([f[i], n+inv[at+i], n+len(e)+k, n+inv[at+j]])
            uvs.append(np.array([uv[i], (uv[i]+uv[(i+1) % l])/2, c, (uv[i]+uv[j])/2]))
        at += l
    return Part(v, faces, uvs, w, part.material)


def smooth(points, faces, steps=1, amount=.5, keep=None):
    """Umbrella smoothing. keep is a per-vertex 0-1 lock."""
    e, _, count = edges(faces)
    n = len(points)
    border = np.zeros(n, bool)
    border[e[count == 1].ravel()] = True
    use = e[(count == 1) | ~border[e].all(1)]
    # Border points only follow the border.
    pull = [(i, j) for i, j in ((use[:, 0], use[:, 1]), (use[:, 1], use[:, 0]))]
    single = np.zeros(len(use), bool)
    single[:] = np.isin(use[:, 0]*n+use[:, 1], e[count == 1][:, 0]*n+e[count == 1][:, 1])
    out = np.array(points, float)
    lock = np.zeros(n) if keep is None else np.asarray(keep, float)
    for _ in range(steps):
        s, c = np.zeros_like(out), np.zeros(n)
        for i, j in pull:
            ok = ~border[i] | single
            np.add.at(s, i[ok], out[j[ok]])
            np.add.at(c, i[ok], 1)
        c = np.maximum(c, 1)
        out += (s/c[:, None]-out)*(amount*(1-lock))[:, None]
    return out


def spline(source, target, query, relax=0.):
    """Biharmonic scattered displacement with an affine part."""
    n, d = source.shape
    a = np.linalg.norm(source[:, None]-source[None], axis=2)-relax*np.eye(n)
    p = np.c_[np.ones(n), source]
    k = np.linalg.solve(np.block([[a, p], [p.T, np.zeros((d+1, d+1))]]),
                        np.r_[target, np.zeros((d+1, target.shape[1]))])
    return np.linalg.norm(query[:, None]-source[None], axis=2) @ k[:n]+np.c_[np.ones(len(query)), query] @ k[n:]


def grid(points, weights, material, closed=False, uv=(0, 0, 1, 1), flip=False):
    """Loft a (rows, columns, 3) lattice. closed joins the last column to the first."""
    r, c = points.shape[:2]
    n = c if closed else c-1
    faces, uvs = [], []
    for i in range(r-1):
        for j in range(n):
            k = (j+1) % c
            ids = [i*c+j, i*c+k, (i+1)*c+k, (i+1)*c+j]
            co = [(j/n, i/(r-1)), ((j+1)/n, i/(r-1)), ((j+1)/n, (i+1)/(r-1)), (j/n, (i+1)/(r-1))]
            co = [(uv[0]+a*(uv[2]-uv[0]), uv[1]+b*(uv[3]-uv[1])) for a, b in co]
            if flip:
                ids, co = ids[::-1], co[::-1]
            faces.append(ids)
            uvs.append(np.array(co))
    return Part(points.reshape(-1, 3), faces, uvs, weights, material)


def join(parts):
    v, f, uv, w, mats, base = [], [], [], [], [], 0
    for p in parts:
        v.append(p.v)
        w.append(p.w)
        f += [[i+base for i in q] for q in p.f]
        uv += p.uv
        mats += [p.material]*len(p.f)
        base += len(p.v)
    return np.concatenate(v), f, uv, np.concatenate(w), mats
