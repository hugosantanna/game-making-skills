"""Short coiled hair as an undercoat plus locks of tapered ribbon strands. NumPy only.

The outer shell is a measured radius for each direction. The undercoat carries the photographed hair.
Locks add parallax, a broken outline and real highlights without alpha sorting.
"""
import numpy as np
from meshwork import Part, normals, smooth, triangles


class Shell:
    def __init__(self, data, offset):
        self.c = np.array(data["centre"])+offset
        self.lat, self.lon = np.radians(data["lat_deg"]), np.radians(data["lon_deg"])
        self.r = np.array(data["radius"])

    def angles(self, p):
        d = np.asarray(p)-self.c
        n = np.maximum(np.linalg.norm(d, axis=-1), 1e-9)
        return np.arctan2(d[..., 0], -d[..., 1]), np.arcsin(np.clip(d[..., 2]/n, -1, 1)), d/n[..., None], n

    def radius(self, lon, lat):
        i = np.clip((lat-self.lat[0])/(self.lat[1]-self.lat[0]), 0, len(self.lat)-1.001)
        j = (lon % (2*np.pi))/(self.lon[1]-self.lon[0])
        a, b = i.astype(int), j.astype(int)
        fi, fj, m = i-a, j-b, len(self.lon)
        b0, b1 = b % m, (b+1) % m
        return ((self.r[a, b0]*(1-fj)+self.r[a, b1]*fj)*(1-fi)
                + (self.r[a+1, b0]*(1-fj)+self.r[a+1, b1]*fj)*fi)


def soft(x, a, b):
    t = np.clip((x-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def undercoat(scalp, shell, hairline, rise=.022, fullness=.84, seed=3):
    """Lift the scalp toward the shell. hairline(longitude in degrees) is the lowest hair height."""
    lon, lat, d, far = shell.angles(scalp.v)
    above = scalp.v[:, 2]-hairline(np.degrees(lon))
    keep = [n for n, f in enumerate(scalp.f) if above[f].min() > -.004 and far[f].min() > .05]
    part = Part(scalp.v, [scalp.f[n] for n in keep], [scalp.uv[n] for n in keep], scalp.w, "Undercoat").compact()
    lon, lat, d, far = shell.angles(part.v)
    above = part.v[:, 2]-hairline(np.degrees(lon))
    goal = shell.radius(lon, lat)*fullness
    lift = np.maximum(goal-far, .004)*soft(above, -.002, rise)
    rng = np.random.default_rng(seed)
    knots = rng.normal(size=(420, 3))
    knots /= np.linalg.norm(knots, axis=1, keepdims=True)
    clump = np.zeros(len(d))
    for at in range(0, len(d), 4000):
        near = np.sort(-(d[at:at+4000] @ knots.T), axis=1)[:, :2]
        clump[at:at+4000] = np.clip((np.arccos(-near[:, 1])-np.arccos(-near[:, 0]))*9, 0, 1)
    lift += (clump-.6)*.0055*soft(above, .004, .02)
    part.v = part.v+d*(lift+.0006)[:, None]
    part.v = smooth(part.v, part.f, 2, .35)
    # Azimuthal layout from the crown, one island and no seam
    lon, lat, d, far = shell.angles(part.v)
    rad = (np.pi/2-lat)/np.radians(172)
    q = np.stack([.5+.495*rad*np.sin(lon), .5-.495*rad*np.cos(lon)], 1)
    part.uv = [q[f] for f in part.f]
    return part


def ribbons(paths, widths, normal, tones, head_index, bones, rows, across_uv=.44):
    """Turn (strands, points, 3) centre lines into flat ribbons sharing one tone atlas."""
    n, m = paths.shape[:2]
    tangent = np.gradient(paths, axis=1)
    across = np.cross(tangent, normal)
    across /= np.maximum(np.linalg.norm(across, axis=2, keepdims=True), 1e-9)
    side = across*widths[..., None]
    v = np.stack([paths-side, paths+side], 2).reshape(-1, 3)
    # Rounded shading: blend the ribbon normal with the direction away from the head
    face = np.cross(across, tangent)
    face /= np.maximum(np.linalg.norm(face, axis=2, keepdims=True), 1e-9)
    face *= np.sign((face*normal).sum(2, keepdims=True)+1e-9)
    shade = face*.75+normal*.55
    left, right = shade-across*.55, shade+across*.55
    nor = np.stack([left, right], 2).reshape(-1, 3)
    nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)
    base = (np.arange(n)[:, None]*m+np.arange(m-1)[None]).ravel()*2
    faces = np.stack([base, base+1, base+3, base+2], 1)
    along = np.linspace(.04, .96, m)
    u = np.repeat((tones+.5)/rows, m*2)+np.tile([-across_uv/rows, across_uv/rows], n*m)
    t = np.tile(np.repeat(along, 2), n)
    uv = np.stack([t, u], 1)[faces]
    w = np.zeros((len(v), len(bones)))
    w[:, head_index] = 1
    return v, faces, uv, w, nor


def locks(cap, shell, bones, hairline, silver, count=1350, strands=8, points=15, seed=11):
    """Coiled locks of strand cards rooted on the undercoat. silver(points) is the chance of grey."""
    rng = np.random.default_rng(seed)
    tri = triangles(cap.f)[0]
    a, b, c = cap.v[tri[:, 0]], cap.v[tri[:, 1]], cap.v[tri[:, 2]]
    area = np.linalg.norm(np.cross(b-a, c-a), axis=1)
    lon, lat, d, far = shell.angles((a+b+c)/3)
    height = ((a+b+c)/3)[:, 2]-hairline(np.degrees(lon))
    area = area*(1+.55*np.exp(-(height/.02)**2))*(height > .002)
    # Blue-noise roots by best candidate
    pool = rng.choice(len(tri), 14000, p=area/area.sum())
    r1, r2 = np.sqrt(rng.random((2, 14000)))
    r2 = r2**2
    spots = a[pool]*(1-r1)[:, None]+b[pool]*(r1*(1-r2))[:, None]+c[pool]*(r1*r2)[:, None]
    chosen, left = [0], np.linalg.norm(spots-spots[0], axis=1)
    for _ in range(count-1):
        k = int(np.argmax(left*rng.uniform(.75, 1, len(left))))
        chosen.append(k)
        left = np.minimum(left, np.linalg.norm(spots-spots[k], axis=1))
    root = spots[chosen]
    lon, lat, out, far = shell.angles(root)
    room = np.clip(shell.radius(lon, lat)-far, .002, .03)
    height = root[:, 2]-hairline(np.degrees(lon))
    edge = 1-soft(height, .004, .030)              # small tight curls at the hairline
    n = len(root)
    # Tangent frame. Locks sweep loosely away from a crown whorl, then scatter.
    down = np.cross(np.cross(out, np.array([.1, .35, 1.])), out)
    down = -down/np.maximum(np.linalg.norm(down, axis=1, keepdims=True), 1e-6)
    spin = rng.normal(0, 1, n)*(.95-.35*edge)
    lean = down*np.cos(spin)[:, None]+np.cross(out, down)*np.sin(spin)[:, None]
    third = np.cross(out, lean)
    size = rng.uniform(.0055, .0100, n)*(1-.35*edge)
    turns = rng.uniform(.62, 1.15, n)*rng.choice([-1, 1], n)
    drift = rng.uniform(-.002, .007, n)
    # Most coils face outward and show their arcs, some stand up and break the outline
    stand = rng.random(n) < .22
    tilt = np.where(stand, rng.uniform(.1, .5, n), rng.uniform(.85, 1.45, n))*rng.choice([-1, 1], n)
    phase = rng.uniform(0, 2*np.pi, n)
    t = np.linspace(0, 1, points)[None, None]
    s = np.arange(strands)[None, :, None]/(strands-1)-.5
    jitter = lambda scale: rng.normal(0, scale, (n, strands, 1))
    ang = phase[:, None, None]+2*np.pi*turns[:, None, None]*(t+jitter(.06))+s*.35
    rad = size[:, None, None]*(1+s*.95+jitter(.13))*(1-.42*t**1.5)
    coil_a, coil_b = np.cos(ang)*rad, np.sin(ang)*rad
    e = lambda q: q[:, None, None, :]
    axis = third*np.cos(tilt)[:, None]+out*np.sin(tilt)[:, None]
    axis *= np.where(np.sin(tilt) < 0, -1, 1)[:, None]
    other = np.cross(axis, lean)
    top = np.clip(room-size*np.abs(np.cos(tilt))*.8, .0015, None)[:, None, None]
    lift = top*(.25+.75*np.sin(np.pi*np.clip(t*.9+.08, 0, 1)))+.0022*np.cos(np.pi*s)+jitter(.0016)
    lift = lift*(1-.25*edge)[:, None, None]
    spoke = e(lean)*np.cos(ang)[..., None]+e(other)*np.sin(ang)[..., None]
    p = e(root)+e(lean)*(coil_a+drift[:, None, None]*t)[..., None]+e(other)*coil_b[..., None]+e(out)*lift[..., None]
    # Keep every point between scalp side and outer shell
    q = p.reshape(-1, 3)
    lo, la, di, fa = shell.angles(q)
    limit = shell.radius(lo, la)-.001+.004*np.clip(np.sin(la), 0, 1)**2
    floor = np.repeat(np.linalg.norm(root-shell.c, axis=1), strands*points)-.003
    fa = np.clip(np.where(fa > limit, limit+(fa-limit)*.7, fa), floor, None)
    low = q[:, 2]-hairline(np.degrees(lo))
    q = shell.c+di*fa[:, None]
    q[:, 2] += np.clip(-low-.010, 0, None)*.8
    p = q.reshape(n*strands, points, 3)
    normal = e(out)+spoke*(s*1.5)[..., None]        # each lock shades like a rounded coil
    normal = (normal/np.linalg.norm(normal, axis=-1, keepdims=True)).reshape(n*strands, points, 3)
    grey = silver(root)
    is_grey = rng.random((n, strands)) < grey[:, None]
    tone = np.where(is_grey, rng.integers(9, 14, (n, strands)), np.clip(rng.normal(3.6, 2.2, (n, strands)), 0, 8).astype(int))
    width = np.repeat(rng.uniform(.0009, .0013, n), strands)[:, None]*(1-.45*np.linspace(0, 1, points)[None]**2.2)
    width = width*(.55+.45*np.minimum(1, np.linspace(0, 1, points)[None]*7))
    return p, width, normal, tone.ravel()


def flyaways(cap, shell, hairline, silver, count=1500, points=11, seed=23):
    """Single thin hairs that loop just outside the mass."""
    rng = np.random.default_rng(seed)
    lon, lat, out, far = shell.angles(cap.v)
    ok = np.nonzero(cap.v[:, 2]-hairline(np.degrees(lon)) > .004)[0]
    k = rng.choice(ok, count)
    out = out[k]+rng.normal(0, .12, (count, 3))
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    root = shell.c+out*(shell.radius(lon[k], lat[k])*.95)[:, None]
    side = np.cross(out, rng.normal(size=(count, 3)))
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    t = np.linspace(0, 1, points)[None, :, None]
    size = rng.uniform(.004, .0105, count)[:, None, None]
    turn = rng.uniform(2.4, 5.6, count)[:, None, None]
    p = root[:, None]+side[:, None]*np.sin(turn*t)*size+out[:, None]*((1-np.cos(turn*t))*size*.62+.003*t)+np.cross(out, side)[:, None]*t*.004*rng.normal(size=(count, 1, 1))
    grey = rng.random(count) < silver(root)
    tone = np.where(grey, 15, 14)
    width = np.full((count, points), .00010)*(1-.7*t[..., 0]**2)
    return p, width, np.repeat(out[:, None], points, 1), tone


def trim_shell(shell, scalp, hairline, slope=.55, base=.0095):
    """Close the sides and nape, where outlines of the photographs also contain ears and neck."""
    lon, lat = np.meshgrid(shell.lon, shell.lat)
    d = np.stack([np.sin(lon)*np.cos(lat), -np.cos(lon)*np.cos(lat), np.sin(lat)], -1).reshape(-1, 3)
    _, _, sd, far = shell.angles(scalp.v)
    skull = np.array([np.percentile(far[near], 22) if near.sum() > 6 else np.nan for near in (sd @ q > np.cos(np.radians(8)) for q in d)])
    r = shell.r.ravel().copy()
    height = (shell.c+d*r[:, None])[:, 2]-hairline(np.degrees(lon.ravel()))
    side = soft(np.abs((np.degrees(lon.ravel())+180) % 360-180), 42, 68)
    close = skull+base+slope*np.clip(height, 0, None)
    want = np.where(np.isfinite(close), np.minimum(r, close), r)
    r = r*(1-side)+want*side
    r = r.reshape(shell.r.shape)
    for _ in range(3):
        r = (np.roll(r, 1, 1)+2*r+np.roll(r, -1, 1))/4
        r[1:-1] = (r[:-2]+2*r[1:-1]+r[2:])/4
    shell.r = r*(1-.035*(np.cos(shell.lat)**2)[:, None]*np.abs(np.sin(shell.lon))[None])+.008*np.clip(np.sin(shell.lat), 0, 1)[:, None]**3
    return shell


def tone_atlas(dark, grey, rows=16, height=1024, width=1024, seed=2):
    """RGBA strand cards, root to tip along U. Rows 0-8 dark, 9-13 grey, 14 and 15 solid single hairs."""
    rng = np.random.default_rng(seed)
    out = np.zeros((height, width, 4), np.float32)
    h = height//rows
    t = np.linspace(0, 1, width)
    y = np.arange(h)[:, None]+.5
    for r in range(rows):
        solid = r > 13
        base = np.array(dark)*(.55+.17*r) if r < 9 else np.array(grey)*(.64+.09*(r-9)) if r < 14 else np.array(dark if r == 14 else grey)
        ramp = base*(.50+.50*soft(t, 0, .25))[:, None]*(1+.12*t[:, None])
        rgb, alpha = np.repeat(ramp[None], h, 0), np.full((h, width), float(solid))
        if not solid:
            depth = np.full((h, width), -9.)
            count = 5
            for k in range(count):
                mid = (k+.5)/count*h+rng.normal(0, 1.5)+rng.uniform(1.5, 5)*np.sin(t*rng.uniform(3, 9)+rng.uniform(0, 6))
                mid = np.clip(mid, 4, h-4)
                end = rng.uniform(.80, 1.02)
                wide = rng.uniform(1.9, 3.6)*(1-.45*soft(t, end-.45, end))*(t < end)
                off = np.abs(y-mid[None])/np.maximum(wide, .01)[None]
                level = rng.uniform(0, 1)
                here = (off < 1.25) & (level > depth) & (wide[None] > 0)
                shade = rng.uniform(.6, 1.7)*(1.12-.42*np.clip(off, 0, 1)**2)
                rgb = np.where(here[..., None], ramp[None]*shade[..., None], rgb)
                depth = np.where(here, level, depth)
                alpha = np.maximum(alpha, np.clip(.5+(1-off)*wide[None]*.5, 0, 1)*(wide[None] > 0))
        out[height-(r+1)*h:height-r*h] = np.concatenate([rgb, alpha[..., None]], 2)[::-1]
    return np.clip(out, 0, 1)
