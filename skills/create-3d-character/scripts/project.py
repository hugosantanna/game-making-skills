"""Bake several registered reference photographs into one UV layout. NumPy only."""
import numpy as np
from meshwork import raster, normals, spline


class Camera:
    """yaw, pitch, roll, pixels per metre, principal u, v and distance around a pivot."""
    def __init__(self, values, pivot, offset=(0, 0, 0)):
        self.values, self.pivot = np.asarray(values, float), np.asarray(pivot, float)+offset
        a, p, r = self.values[:3]
        right = np.array([np.cos(a), np.sin(a), 0])
        toward = np.array([np.sin(a), -np.cos(a), 0])
        up = np.array([0, 0, 1.])
        up2, toward = up*np.cos(p)-toward*np.sin(p), toward*np.cos(p)+up*np.sin(p)
        self.right = right*np.cos(r)-up2*np.sin(r)
        self.up = right*np.sin(r)+up2*np.cos(r)
        self.toward = toward
        self.warp = None

    def __call__(self, x):
        s, tu, tv, d = self.values[3:]
        q = x-self.pivot
        f = s*d/(d-q @ self.toward)
        return np.stack([tu+f*(q @ self.right), tv-f*(q @ self.up)], 1)

    def pixels(self, x):
        uv = self(x)
        if self.warp is not None:
            src, delta, reach = self.warp
            near = np.min(np.linalg.norm(uv[:, None]-src[None], axis=2), axis=1)
            fade = np.clip(1.6-near/reach, 0, 1)[:, None]
            uv = uv+fade*spline(src, delta, uv, relax=8)
        return uv

    def register(self, points, pixels, reach=170):
        """Residual photo warp so that known surface landmarks land on their pixels."""
        src = self(points)
        self.warp = (src, np.asarray(pixels, float)-src, reach)

    def facing(self, x, n):
        d = self.pivot+self.toward*self.values[6]-x
        return (n*d).sum(1)/np.linalg.norm(d, axis=1)


def blur(a, sigma):
    """Three box passes along both axes. Accepts (h, w) or (h, w, c)."""
    a = np.asarray(a, np.float32)
    r = max(1, int(round(sigma)))
    for axis in (0, 1):
        for _ in range(3):
            pad = [(0, 0)]*a.ndim
            pad[axis] = (r+1, r)
            c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis, dtype=np.float64)
            n = a.shape[axis]
            hi = np.take(c, np.arange(2*r+1, 2*r+1+n), axis=axis)
            lo = np.take(c, np.arange(0, n), axis=axis)
            a = ((hi-lo)/(2*r+1)).astype(np.float32)
    return a


def sample(image, uv):
    h, w = image.shape[:2]
    x, y = np.clip(uv[:, 0]-.5, 0, w-1.001), np.clip(uv[:, 1]-.5, 0, h-1.001)
    i, j = x.astype(int), y.astype(int)
    fx, fy = x-i, y-j
    if image.ndim == 3:
        fx, fy = fx[:, None], fy[:, None]
    return ((image[j, i]*(1-fx)+image[j, i+1]*fx)*(1-fy)
            + (image[j+1, i]*(1-fx)+image[j+1, i+1]*fx)*fy)


def fill(image, known):
    """Pull-push fill for texels that no photo covers and for gutters."""
    levels = [(image*known[..., None], known.astype(np.float32))]
    while min(levels[-1][1].shape) > 2:
        c, k = levels[-1]
        h, w = (k.shape[0]+1)//2*2, (k.shape[1]+1)//2*2
        c = np.pad(c, ((0, h-k.shape[0]), (0, w-k.shape[1]), (0, 0)))
        k = np.pad(k, ((0, h-k.shape[0]), (0, w-k.shape[1])))
        q = lambda a: a[::2, ::2]+a[1::2, ::2]+a[::2, 1::2]+a[1::2, 1::2]
        k2, c2 = q(k), q(c)
        levels.append((c2/np.maximum(k2, 1e-6)[..., None]*np.minimum(k2, 1)[..., None], np.minimum(k2, 1)))
    c, k = levels[-1]
    out = c/np.maximum(k, 1e-6)[..., None]
    for c, k in levels[-2::-1]:
        h, w = k.shape
        yy, xx = np.meshgrid((np.arange(h)+.5)/2, (np.arange(w)+.5)/2, indexing="ij")
        up = sample(np.pad(out, ((0, 1), (0, 1), (0, 0)), mode="edge"), np.stack([xx.ravel(), yy.ravel()], 1)).reshape(h, w, -1)
        out = c+(1-k[..., None])*up
    return out


class Scene:
    """Everything that can hide a surface in the photographs."""
    def __init__(self, points, tri):
        self.p, self.t, self.cache, self.soft = points, tri, {}, {}

    def depth(self, name, cam, size):
        if name not in self.cache:
            uv = cam(self.p)/2
            _, _, z = raster(uv[self.t], (size[0]//2, size[1]//2), (self.p @ cam.toward)[self.t])
            self.cache[name] = z
        return self.cache[name]


def surface(part, size):
    """Texel positions and normals in the part's 0-1 UV square."""
    tri, uv = part.triangles()
    owner, bary, _ = raster(np.stack([uv[..., 0]*size[0], (1-uv[..., 1])*size[1]], 2), size)
    hit = owner >= 0
    t, b = tri[owner[hit]], bary[hit][..., None]
    n = normals(part.v, tri)
    pos = (part.v[t]*b).sum(1)
    nor = (n[t]*b).sum(1)
    return hit, pos, nor/np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)


def bake(part, size, views, scene, bias=.006, sharp=7, soft=2.0, base=(.3, .2, .15), report=None):
    """Blend colour softly across views but take fine detail from the best one.

    views holds (name, image, camera, weight, mask). weight is a number or f(position, normal).
    """
    hit, pos, nor = surface(part, size)
    n = len(pos)
    low, high = np.zeros((n, 3)), np.zeros((n, 3))
    wl, wh = np.full(n, 1e-9), np.full(n, 1e-9)
    for name, image, cam, weight, mask in views:
        face = np.clip(cam.facing(pos, nor), 0, 1)
        good = face > .08
        if not good.any():
            continue
        idx = np.nonzero(good)[0]
        x = pos[idx]
        px = cam(x)
        h, w = image.shape[:2]
        z = scene.depth(name, cam, (w, h))
        i, j = np.floor(px[:, 0]/2).astype(int), np.floor(px[:, 1]/2).astype(int)
        inside = (px[:, 0] > 2) & (px[:, 1] > 2) & (px[:, 0] < w-3) & (px[:, 1] < h-3)
        i, j = np.clip(i, 0, z.shape[1]-1), np.clip(j, 0, z.shape[0]-1)
        clear = z[j, i]-x @ cam.toward < bias
        keep = inside & clear
        idx, x = idx[keep], x[keep]
        if not len(idx):
            continue
        px = cam.pixels(x)
        k = weight(x, nor[idx]) if callable(weight) else np.full(len(idx), float(weight))
        if mask is not None:
            level = np.clip((sample(mask, px)-.3)/.6, 0, 1)   # half-certain pixels are neighbours bleeding in
            k = k*level*level*(3-2*level)
        edge = np.minimum(np.minimum(px[:, 0], w-px[:, 0]), np.minimum(px[:, 1], h-px[:, 1]))
        k = k*np.clip(edge/45, 0, 1)
        if name not in scene.soft:
            scene.soft[name] = blur(image, 9)
        smooth = scene.soft[name]
        a, b = sample(image, px), sample(smooth, px)
        f = face[idx]
        kl, kh = k*f**soft, (k*f)**sharp
        low[idx] += kl[:, None]*b
        wl[idx] += kl
        high[idx] += kh[:, None]*(a-b)
        wh[idx] += kh
    known = wl > .008
    colour = np.where(known[:, None], low/wl[:, None]+high/wh[:, None]*(wh > 2e-9)[:, None], 0)
    out = np.zeros((size[1], size[0], 3), np.float32)
    ok = np.zeros((size[1], size[0]), bool)
    out[hit] = colour
    ok[hit] = known
    if report is not None:
        report[part.material] = float(known.mean())
    return np.clip(fill(out, ok) if ok.any() else out+np.array(base), 0, 1), hit


def relief(part, size, height, amount):
    """Tangent-space normal map from a height image in metres, using real texel sizes."""
    hit, pos, _ = surface(part, size)
    p = np.zeros((size[1], size[0], 3), np.float32)
    p[hit] = pos
    p = fill(p, hit)
    out = []
    for axis in (1, 0):
        span = np.linalg.norm(np.roll(p, -1, axis)-np.roll(p, 1, axis), axis=2)
        span = np.maximum(blur(span, 6), 5e-5)
        out.append((np.roll(height, -1, axis)-np.roll(height, 1, axis))/span*amount)
    n = np.stack([-out[0], out[1], np.ones(size[::-1], np.float32)], 2)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    n[~hit] = (0, 0, 1)
    return n*.5+.5
