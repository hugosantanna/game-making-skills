"""Edda Vale's body, garments and rig measurements. Plain NumPy, metres, facing -Y.

Rows and columns such as 541 or 1424 are pixels in the body-front and body-profile-right photographs.
"""
import json
from pathlib import Path
import numpy as np
from meshwork import Part, clip, edges, grid, normals, raster, smooth, subdivide, triangles

S = 1.2065e-3                      # metres per body-photo pixel for a 1.70 m figure
X0, Y0, Z0 = 536.5, 495, 1424        # photo columns and row of the world axes
FACE = json.loads(Path(__file__).with_name("face.json").read_text(encoding="utf8"))
HEAD = np.array(FACE["offset"])


def px(u):
    return (np.asarray(u, float)-X0)*S


def py(u):
    return (Y0-np.asarray(u, float))*S


def pz(v):
    return (Z0-np.asarray(v, float))*S


def rig_spec():
    """name: (head, tail, parent). Right is mirrored from left."""
    spec = {
        "Root": ((0, 0, 0), (0, 0, .18), None),
        "Hips": ((0, 0, .90), (0, -.008, 1.01), "Root"),
        "Spine": ((0, -.008, 1.01), (0, -.012, 1.17), "Hips"),
        "Chest": ((0, -.012, 1.17), (0, .006, 1.385), "Spine"),
        "Neck": ((0, .006, 1.385), (0, -.028, 1.475), "Chest"),
        "Head": ((0, -.028, 1.475), (0, -.028, 1.66), "Neck"),
    }
    side = {
        "Clavicle": ((.022, -.03, 1.345), (.150, .008, 1.325), "Chest"),
        "UpperArm": ((.163, .010, 1.305), (.241, .022, 1.045), "Clavicle"),
        "Forearm": ((.241, .022, 1.045), (.306, -.020, .810), "UpperArm"),
        "Hand": ((.306, -.020, .810), (.312, -.034, .73), "Forearm"),
        "Thigh": ((.094, 0, .89), (.111, -.004, .487), "Hips"),
        "Skirt": ((.094, 0, .89), (.106, 0, .79), "Hips"),
        "Shin": ((.111, -.004, .487), (.1185, .018, .098), "Thigh"),
        "Foot": ((.1185, .018, .098), (.131, -.088, .022), "Shin"),
        "Toe": ((.131, -.088, .022), (.137, -.155, .022), "Foot"),
    }
    for name, (a, b, parent) in side.items():
        for sign, tag in ((1, ".L"), (-1, ".R")):
            m = np.array([sign, 1, 1])
            up = parent if parent in ("Chest", "Hips") else parent+tag
            spec[name+tag] = (tuple(m*a), tuple(m*b), up)
    return spec


def between(a, b):
    """Smallest rotation from direction a to direction b."""
    a, b = a/np.linalg.norm(a), b/np.linalg.norm(b)
    v, c = np.cross(a, b), a @ b
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3)+k+k @ k/(1+c)


def remap(weights, source, target):
    out = np.zeros((len(weights), len(target)))
    for i, n in enumerate(source):
        if n in target:
            out[:, target.index(n)] += weights[:, i]
    return out/np.maximum(out.sum(1, keepdims=True), 1e-9)


def soft(x, a, b):
    t = np.clip((np.asarray(x, float)-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def posed_body(a, spec):
    """Carry the MakeHuman helper suit into the photographed stance, bone by bone."""
    src = {}
    mh = dict(UpperArm=("upperarm", "lowerarm"), Forearm=("lowerarm", "hand"), Hand=("hand", "middle_01"),
              Thigh=("thigh", "calf"), Shin=("calf", "foot"))
    for n, (h, t) in mh.items():
        for s in "lr":
            src[n+"."+s.upper()] = (a.joint(h+"_"+s), a.joint(t+"_"+s))
    p, out = a.p, np.zeros_like(a.p)
    zk = np.interp(p[:, 2], [.0, .785, .857, 1.0, 1.323, 1.412, 1.67], [0, .775, .885, 1.02, 1.300, 1.392, 1.65])
    trunk = np.stack([p[:, 0], p[:, 1]+.012, zk], 1)
    for i, n in enumerate(a.bones):
        tag = n[-2:]
        if n in src:
            h, t = src[n]
            th, tt = map(np.array, spec[n][:2])
            r = between(t-h, tt-th)
            d = (t-h)/np.linalg.norm(t-h)
            q = p-h
            along = (q @ d)[:, None]*d
            x = th+((q-along)+along*np.linalg.norm(tt-th)/np.linalg.norm(t-h)) @ r.T
        elif n.startswith(("Foot", "Toe")):
            x = np.array(spec["Foot"+tag][0])+(p-a.joint("foot_"+n[-1].lower()))
        elif tag in (".L", ".R") and not n.startswith("Clavicle"):
            h, t = src["Hand"+tag]
            th, tt = map(np.array, spec["Hand"+tag][:2])
            x = th+(p-h) @ between(t-h, tt-th).T
        else:
            x = trunk
        out += a.w[:, i:i+1]*x
    return out


def suit(a, spec, bones):
    f = a.groups["helper-tights"]
    part = Part(posed_body(a, spec), f, [np.zeros((len(q), 2)) for q in f], remap(a.w, a.bones, bones), "suit").compact()
    part.v = smooth(part.v, part.f, 3, .5)
    return part


def extent(t, x, at, window):
    lo, hi = [], []
    for q in at:
        size = window
        m = np.abs(t-q) < size
        while m.sum() < 6:
            size *= 1.4
            m = np.abs(t-q) < size
        lo.append(x[m].min())
        hi.append(x[m].max())
    k = np.array([1, 2, 1])/4
    return [np.convolve(np.pad(v, 1, mode="edge"), k, "valid") for v in (lo, hi)]


# Jacket: photo row, half width, back and front columns in profile
COAT = np.array([(330, 162, 430, 596), (356, 160, 420, 607), (384, 152, 414, 617), (412, 145, 415, 629), (440, 137, 418, 637),
                 (468, 129, 422, 640), (496, 125, 425, 640), (524, 126, 429, 640), (552, 131, 427, 642), (580, 139.5, 421, 645),
                 (608, 149, 416, 648), (636, 153, 408, 648), (664, 157, 402, 649), (692, 161, 398, 652), (720, 164, 397, 655),
                 (748, 166, 398, 657), (800, 167, 398, 658)], float)
# Sleeve: height, axis x, axis y, radius across, radius fore-aft
SLEEVE = np.array([(1.330, .160, .010, .063, .068), (1.255, .176, .012, .060, .066), (1.180, .196, .016, .056, .062),
                   (1.118, .2145, .020, .053, .059), (1.053, .238, .021, .050, .057), (.985, .258, .012, .0485, .054),
                   (.917, .278, .000, .0435, .049), (.870, .289, -.009, .039, .045), (.835, .299, -.015, .0375, .043),
                   (.800, .307, -.022, .0385, .044)])
# Trouser leg: photo row, axis px, half width px, back, front columns
LEG = np.array([(640, 72, 82, 414, 610), (790, 80, 80, 421, 606), (860, 82, 72, 426, 588), (944, 87, 61, 430, 573),
                (1028, 92, 55, 427, 561), (1070, 94, 54, 424, 554), (1112, 96, 53, 421, 546), (1196, 98, 52.5, 420, 537),
                (1260, 98, 50, 421, 535), (1290, 98, 48.5, 423, 535), (1312, 98, 46.5, 424, 534)], float)


# Outline of both arms in the front photograph: row, half width in pixels
OUTLINE = np.array([(290, 126), (300, 140), (312, 158), (328, 168.5), (356, 178), (384, 185.5), (412, 193), (440, 200.5), (468, 207), (496, 214)], float)


def fit_shoulders(v):
    at = np.linspace(pz(498), pz(292), 18)
    _, hi = extent(v[:, 2], np.abs(v[:, 0]), at, .012)
    want = table(Z0-at/S, OUTLINE, 1)*S
    z, x = v[:, 2], np.abs(v[:, 0])
    shift = np.interp(z, at, want-hi)*soft(x, .115, .20)*soft(z, at[0]-.03, at[0]+.05)
    return np.stack([v[:, 0]+np.sign(v[:, 0])*shift, v[:, 1], z], 1)


def table(t, rows, col):
    order = np.argsort(rows[:, 0])
    return np.interp(t, rows[order, 0], rows[order, col])


def limb(w, bones, names):
    return w[:, [i for i, b in enumerate(bones) if b.startswith(names)]].sum(1)


def fit_trunk(v, w, bones, slack=0.):
    arm = limb(w, bones, ("UpperArm", "Forearm", "Hand"))
    core = arm < .35
    z = v[:, 2]
    at = np.linspace(.74, 1.40, 34)
    row = Z0-at/S
    hw = table(row, COAT, 1)*S-slack
    back, front = py(table(row, COAT, 2))-slack, py(table(row, COAT, 3))+slack
    out = v.copy()
    lo, hi = extent(z[core], v[core, 1], at, .018)
    centre, half = np.interp(z, at, (back+front)/2), np.interp(z, at, (back-front)/2)
    y = (v[:, 1]-np.interp(z, at, (lo+hi)/2))/np.interp(z, at, (hi-lo)/2)*half+centre
    out[:, 1] += (y-v[:, 1])*(1-soft(z, 1.27, 1.40))*(1-soft(arm, .2, .8))
    _, hi = extent(z[core], np.abs(v[core, 0]), at, .018)
    wide = np.interp(z, at, hw)
    x = v[:, 0]/np.interp(z, at, hi)*wide
    out[:, 0] += (x-v[:, 0])*(1-soft(z, 1.14, 1.27))*(1-soft(arm, .15, .6))
    # Cloth bridges hollows instead of following the body under it.
    n = 2.5
    r = (np.abs(out[:, 0]/wide)**n+np.abs((out[:, 1]-centre)/half)**n)**(1/n)
    m = 1+(1/np.maximum(r, .3)-1)*(.94-.5*soft(z, 1.08, 1.25))*(1-soft(z, 1.16, 1.32))*(1-soft(arm, .1, .5))
    out[:, 0] *= m
    out[:, 1] = centre+(out[:, 1]-centre)*m
    return out


def fit_sleeves(v, w, bones):
    out = v.copy()
    for tag, sign in ((".L", 1), (".R", -1)):
        arm = limb(w, bones, ("UpperArm"+tag, "Forearm"+tag, "Hand"+tag))
        q = v*[sign, 1, 1]
        axis = np.stack([table(q[:, 2], SLEEVE, 1), table(q[:, 2], SLEEVE, 2)], 1)
        d = q[:, :2]-axis
        r = np.sqrt((d[:, 0]/table(q[:, 2], SLEEVE, 3))**2+(d[:, 1]/table(q[:, 2], SLEEVE, 4))**2)
        k = soft(arm, .45, .95)*(1-soft(q[:, 2], 1.17, 1.31))
        q[:, :2] = axis+d*(1+(1/np.maximum(r, .25)-1)*k)[:, None]
        out = np.where((k > 0)[:, None], q*[sign, 1, 1], out)
    return out


def axis_uv(part, bones, kind):
    """Unwrap each face around its trunk, sleeve or leg axis. Faces that cross a seam run past it."""
    for n, f in enumerate(part.f):
        q = part.v[f]
        sign = 1 if q[:, 0].mean() >= 0 else -1
        m = q*[sign, 1, 1]
        tag = ".L" if sign > 0 else ".R"
        if kind == "legs":
            row = Z0-q[:, 2]/S
            mid = py((table(row, LEG, 3)+table(row, LEG, 4))/2)
            u = np.arctan2(m[:, 0]-table(row, LEG, 1)*S, -(m[:, 1]-mid))/(2*np.pi)+.5
            t = (q[:, 2]-.08)/.95
            box = (0, 0, .495, 1) if sign > 0 else (.505, 0, 1, 1)
        elif limb(part.w[f], bones, ("UpperArm"+tag, "Forearm"+tag, "Hand"+tag)).mean() > .62:
            u = np.arctan2(m[:, 1]-table(m[:, 2], SLEEVE, 2), table(m[:, 2], SLEEVE, 1)-m[:, 0])/(2*np.pi)+.5
            u = (u+.25) % 1               # seam under the arm
            t = (m[:, 2]-.77)/.62
            box = (.665, 0, 1, .495) if sign > 0 else (.665, .505, 1, 1)
        else:
            u = np.arctan2(q[:, 0], -(q[:, 1]+.03))/(2*np.pi)+.5
            t = (q[:, 2]-.79)/.66
            box = (0, 0, .655, 1)
        if np.ptp(u) > .5:
            u = np.where(u < .5, u+1, u)
        pad = .04
        u = pad/2+u*(1-pad)
        part.uv[n] = np.stack([box[0]+u*(box[2]-box[0]), box[1]+np.clip(t, .002, .998)*(box[3]-box[1])], 1)


def hang_free(part, bones):
    """Let the coat hem follow its own bones instead of the legs."""
    w = np.array(part.w)
    for tag in (".L", ".R"):
        for leg in ("Thigh", "Shin"):
            w[:, bones.index("Skirt"+tag)] += w[:, bones.index(leg+tag)]
            w[:, bones.index(leg+tag)] = 0
    part.w = w
    return part


def turn_under(part, where, inward, lift, steps=2):
    """Give a cut edge real thickness by folding it inside."""
    e, inv, count = edges(part.f)
    a = np.concatenate(part.f)
    b = np.concatenate([np.roll(f, -1) for f in part.f])
    uv = np.concatenate(part.uv)
    ahead = np.concatenate([np.roll(q, -1, axis=0) for q in part.uv])
    rows = [r for r in np.nonzero(count[inv] == 1)[0] if where(part.v[a[r]]) and where(part.v[b[r]])]
    if not rows:
        raise ValueError("No open edge to hem")
    v, w, made, faces, uvs = list(part.v), list(part.w), {}, [], []
    n = normals(part.v, triangles(part.f)[0])

    def at(i, k):
        if k == 0:
            return i
        if (i, k) not in made:
            made[i, k] = len(v)
            v.append(part.v[i]-n[i]*inward+np.asarray(lift(part.v[i]))*(k-.85)/steps)
            w.append(part.w[i])
        return made[i, k]
    for r in rows:
        for k in range(steps):
            faces.append([at(b[r], k), at(a[r], k), at(a[r], k+1), at(b[r], k+1)])
            uvs.append(np.array([ahead[r], uv[r], uv[r], ahead[r]]))
    return Part(v, part.f+faces, part.uv+uvs, w, part.material)


def jacket(base, bones):
    part = Part(base.v.copy(), base.f, base.uv, base.w, "Jacket")
    part.v += normals(part.v, triangles(part.f)[0])*(.010+.004*soft(part.v[:, 2], 1.2, 1.3))[:, None]
    part.v = fit_sleeves(fit_trunk(part.v, part.w, bones), part.w, bones)
    part.v = smooth(part.v, part.f, 4, .5, keep=np.where(part.v[:, 2] > 1.36, .5, .15))
    for _ in range(3):
        part.v = smooth(fit_shoulders(part.v), part.f, 1, .3)
    part.v = fit_shoulders(part.v)
    part = subdivide(clip(part, part.v[:, 2]-.74))
    part = clip(part, part.v[:, 2]-(.7955+.004*np.cos(np.arctan2(part.v[:, 0], -part.v[:, 1]))))
    side = np.abs(part.v[:, 0])
    part = clip(part, np.where(side > .23, (part.v[:, 2]-.808)-(side-.306)*.277, 1))
    # Open front down to the first snap, and a neck hole under the collar
    v = part.v
    part = clip(part, np.where(v[:, 1] < -.02, np.abs(v[:, 0])-np.clip(.86*(v[:, 2]-pz(361)), -.02, .064), .05))
    part = clip(part, 1.388-.048*soft(-part.v[:, 1], .035, .095)-part.v[:, 2])
    axis_uv(part, bones, "coat")
    part = turn_under(part, lambda p: p[2] < .815 and abs(p[0]) < .23, .004, lambda p: (0, 0, .03))
    return turn_under(part, lambda p: abs(p[0]) > .23, .004, lambda p: (-.012*np.sign(p[0]), 0, .045))


def trousers(base, bones):
    part = Part(base.v.copy(), base.f, base.uv, base.w, "Trousers")
    part.v += normals(part.v, triangles(part.f)[0])*.006
    v = part.v
    low = 1-soft(v[:, 2], .74, .84)
    for sign in (1, -1):
        m = (v[:, 0]*sign > 0) & (v[:, 2] < .93)
        at = np.linspace(.06, .80, 30)
        q = v[m]*[sign, 1, 1]
        z = q[:, 2]
        unit = []
        for axis in (0, 1):
            lo, hi = extent(z, q[:, axis], at, .02)
            unit.append((q[:, axis]-np.interp(z, at, (lo+hi)/2))/np.interp(z, at, (hi-lo)/2))
        r = Z0-z/S
        ya, yb = py(table(r, LEG, 3)), py(table(r, LEG, 4))
        n = 2.35
        far = np.maximum((np.abs(unit[0])**n+np.abs(unit[1])**n)**(1/n), .3)
        g = 1+(1/far-1)*.95*(1-soft(z, .70, .765))
        t = np.stack([sign*(table(r, LEG, 1)+unit[0]*g*table(r, LEG, 2))*S, (ya+yb)/2+unit[1]*g*(ya-yb)/2, z], 1)
        k = low[m][:, None]
        v[m] = v[m]*(1-k)+t*k
    # Above the crotch follow the coat, one coat thickness inside it.
    inner = fit_trunk(v, part.w, bones, .020)
    k = soft(v[:, 2], .775, .85)[:, None]
    part.v = smooth(v*(1-k)+inner*k, part.f, 3, .5, keep=np.full(len(v), .2))
    part = clip(part, np.minimum(.955-part.v[:, 2], .35-limb(part.w, bones, ("UpperArm", "Forearm", "Hand"))))
    part = subdivide(clip(part, part.v[:, 2]-.10))
    # Break over the boot and faint knee folds, following the photographed shading.
    z = part.v[:, 2]
    ang = np.arctan2(part.v[:, 1], np.abs(part.v[:, 0])-.115)
    fold = .0016*np.exp(-((z-.21)/.07)**2)*np.sin(z*84+2.2*np.sin(ang))
    fold += .0016*np.exp(-((z-.47)/.09)**2)*np.sin(z*70+2.6*np.cos(ang+.6))
    part.v += normals(part.v, triangles(part.f)[0])*fold[:, None]
    part = clip(part, part.v[:, 2]-(.134-.006*np.clip(part.v[:, 1]/.09, -1, 1)))
    axis_uv(part, bones, "legs")
    return turn_under(part, lambda p: p[2] < .16, .004, lambda p: (0, 0, .03))


def curve(points, t):
    """Smooth curve through control points at parameters 0..1."""
    p = np.asarray(points, float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1)**.7)]
    s /= s[-1]
    m = np.gradient(p, s, axis=0)
    i = np.clip(np.searchsorted(s, t, side="right")-1, 0, len(p)-2)
    h = s[i+1]-s[i]
    x, h = ((t-s[i])/h)[:, None], h[:, None]
    return (2*x**3-3*x**2+1)*p[i]+(x**3-2*x**2+x)*h*m[i]+(-2*x**3+3*x**2)*p[i+1]+(x**3-x**2)*h*m[i+1]


def chest_weights(points, bones, neck=0.):
    w = np.zeros((len(points), len(bones)))
    k = neck*soft(points[:, 2], 1.38, 1.45)
    w[:, bones.index("Neck")] = k
    w[:, bones.index("Chest")] = 1-k
    return w


def outward(part, direction):
    """Flip a sheet whose faces look the wrong way."""
    tri = triangles(part.f)[0]
    if (normals(part.v, tri)*direction(part.v)).sum(1).mean() < 0:
        part.f = [f[::-1] for f in part.f]
        part.uv = [c[::-1] for c in part.uv]
    return part


FOLD = [(0, .043, 1.436), (.036, .039, 1.439), (.066, .018, 1.443), (.0755, -.016, 1.428), (.0735, -.052, 1.396),
        (.0645, -.086, 1.363), (.0575, -.107, 1.346)]
EDGE = [(0, .064, 1.396), (.050, .060, 1.390), (.098, .036, 1.378), (.124, .000, 1.364), (.135, -.040, 1.347),
        (.1335, -.078, 1.331), (.1305, -.092, 1.3265)]


def collar(coat, bones):
    """Folded collar: hidden stand, rolled crease and a thick fall that rests on the shoulder."""
    t = np.linspace(0, 1, 37)
    f, e = curve(FOLD, t), curve(EDGE, t)
    base = f*[.93, 1, 1]-np.stack([0*t, .010-.012*t, .042-.022*t], 1)
    rows = [base*(1-s)+f*s for s in np.linspace(0, 1, 5)]
    out = f*[1, 1, 0]
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    out = out+[0, 0, .75]
    for s in np.linspace(0, 1, 14)[1:]:
        rows.append(f*(1-s)+e*s+out*(.0085*np.sin(np.pi*min(1, s*1.02))*(1-.35*s)+.004*(1-s)))
    under = e*[.965, 1, 1]-[0, 0, .0035]
    rows += [e-out*.0022, under, f*.45+under*.55-out*.002]
    half = np.stack(rows)
    whole = np.concatenate([half[:, :0:-1]*[-1, 1, 1], half], 1)
    # Lie on the coat rather than through it
    n = normals(coat.v, triangles(coat.f)[0])
    top = np.nonzero((coat.v[:, 2] > 1.25) & (np.abs(coat.v[:, 0]) < .2))[0]
    for i in range(8, len(rows)):
        for q in whole[i]:
            k = top[np.argmin(np.linalg.norm(coat.v[top]-q, axis=1))]
            gap, want = (q-coat.v[k]) @ n[k], .0055 if i < 18 else .0025
            if gap < want:
                q += n[k]*(want-gap)
    # The fall moves with the cloth it lies on, the crease a little with the neck
    flat = whole.reshape(-1, 3)
    near = [top[np.argsort(np.linalg.norm(coat.v[top]-q, axis=1))[:6]] for q in flat]
    cloth = np.array([coat.w[k].mean(0) for k in near])
    level = np.repeat(np.interp(np.arange(len(rows)), [0, 5, 18, len(rows)-2, len(rows)-1], [0, .15, 1, 1, .7]), whole.shape[1])[:, None]
    p = grid(whole, chest_weights(flat, bones, .25)*(1-level)+cloth*level, "Collar", uv=(.002, .002, .998, .60))
    fall = np.zeros(len(p.v), bool)
    fall[whole.shape[1]*7:whole.shape[1]*15] = True
    return outward(p, lambda v: (v*[1, 1, 0]+[0, 0, .06])*fall[:, None])


def patch(coat, bones, outline, cells, lift, uv, camber=0.):
    """A stitched-on panel. outline(s, t) gives degrees around the trunk (0 in front) and photo row.

    The rim turns down onto the coat, so the panel has a real edge.
    """
    r, c = cells
    s, t = np.meshgrid(np.r_[0, np.linspace(0, 1, c), 1], np.r_[0, np.linspace(0, 1, r), 1])
    q = np.array([outline(a, b) for a, b in zip(s.ravel(), t.ravel())])
    tri = triangles(coat.f)[0]
    n = normals(coat.v, tri)
    trunk = limb(coat.w, bones, ("UpperArm", "Forearm", "Hand")) < .5
    ang = np.degrees(np.arctan2(coat.v[:, 0], -(coat.v[:, 1]+.03)))
    tri = tri[trunk[tri].all(1) & (np.abs(ang[tri]) < 125).all(1)]
    r2 = np.hypot(coat.v[:, 0], coat.v[:, 1]+.03)
    k, wide, high = 1500, 1000, 1080                  # raster: 4 px per degree, 1.5 px per mm
    flat = np.stack([(ang+125)*4, (1.42-coat.v[:, 2])*k], 1)
    owner, bary, _ = raster(flat[tri], (wide, high), r2[tri])
    i = np.clip(((q[:, 0]+125)*4).astype(int), 0, wide-1)
    j = np.clip(((1.42-pz(q[:, 1]))*k).astype(int), 0, high-1)
    o = owner[j, i]
    if (o < 0).any():
        raise ValueError("Panel leaves the coat")
    b = bary[j, i][:, :, None]
    pos, nor = (coat.v[tri[o]]*b).sum(1), (n[tri[o]]*b).sum(1)
    nor /= np.linalg.norm(nor, axis=1, keepdims=True)
    rim = np.zeros(s.shape, bool)
    rim[0] = rim[-1] = rim[:, 0] = rim[:, -1] = True
    up = np.where(rim.ravel(), -.0015, lift+camber*np.sin(np.pi*s.ravel())*np.sin(np.pi*t.ravel()))
    pos = pos+nor*up[:, None]
    part = grid(pos.reshape(*s.shape, 3), (coat.w[tri[o]]*b).sum(1), "Collar", uv=uv)
    return outward(part, lambda v: v*[1, 1, 0]+[0, .03, 0])


def quad(a, b, c, d):
    """Corners top left, top right, bottom right, bottom left."""
    a, b, c, d = (np.array(q, float) for q in (a, b, c, d))
    return lambda s, t: (a*(1-s)+b*s)*(1-t)+(d*(1-s)+c*s)*t


def pocket_flap(s, t):
    low = np.interp(s, [0, .5, 1], [625, 637, 625])
    return -86+72*s-1.5*t*(1-s)+1.5*t*s, 576+(low-576)*t


def mirrored(outline):
    return lambda s, t: (-outline(1-s, t)[0], outline(1-s, t)[1])


def placket(s, t):
    row = 372+388*t
    x = (-.0155+.0375*s)-.003
    depth = py(table(np.array([row]), COAT, 3))[0]
    return np.degrees(np.arctan2(x, -(depth+.03))), row


def panels(coat, bones):
    out = []
    for sign, u in ((-1, .02), (1, .36)):
        side = (lambda f: f) if sign < 0 else mirrored
        out.append(patch(coat, bones, side(quad((-85, 617), (-15.5, 617), (-15.5, 731), (-85, 731))), (16, 22), .0042,
                         (u, .80, u+.32, .62), .004))
        out.append(patch(coat, bones, side(pocket_flap), (10, 22), .0092, (u, .99, u+.32, .82), .002))
        out.append(lapel(coat, sign))
    out.append(patch(coat, bones, placket, (46, 6), .0030, (.70, .99, .78, .62)))
    return out


def lapel(coat, sign):
    """Small facing turned out along the open neck. Depth comes from the coat edge beside it."""
    a = np.linspace(0, 1, 15)
    knots = np.linspace(0, 1, 4)
    inner = np.stack([np.interp(a, knots, k) for k in ((493, 505, 520, 540), (306, 322, 340, 361))], 1)
    outer = np.stack([np.interp(a, knots, k) for k in ((483, 497, 516, 538), (323, 334, 344, 363))], 1)
    s = np.linspace(0, 1, 6)
    q = inner[:, None]*(1-s[None, :, None])+outer[:, None]*s[None, :, None]
    if sign > 0:
        q[..., 0] = 2*X0-q[..., 0]
    front = np.nonzero((coat.v[:, 1] < -.06) & (coat.v[:, 2] > 1.2) & (np.abs(coat.v[:, 0]) < .12))[0]
    pos, w = [], []
    for (u, v), b in zip(q.reshape(-1, 2), np.tile(s, 15)):
        d = np.hypot(coat.v[front, 0]-px(u), coat.v[front, 2]-pz(v))
        k = np.argsort(d)[:4]
        g = 1/(d[k]+.002)
        g /= g.sum()
        pos.append((px(u), (coat.v[front[k], 1]*g).sum()-.0045-.003*np.sin(np.pi*b), pz(v)))
        w.append((coat.w[front[k]]*g[:, None]).sum(0))
    part = grid(np.array(pos).reshape(15, 6, 3), np.array(w), "Collar", uv=(.80, .80, .88, .62) if sign < 0 else (.90, .80, .98, .62))
    return outward(part, lambda v: np.array([0, -1, 0]))


# Scarf control rings. Angle from the front, then x, y, z of the skin line, outer roll, belly and tuck.
# The skin line comes from the portrait and the lower line from the open collar.
SCARF = np.array([
    (-180, 0, .026, 1.441, 0, .038, 1.443, 0, .041, 1.418, 0, .034, 1.39),
    (-140, -.036, .017, 1.441, -.043, .027, 1.443, -.049, .029, 1.418, -.046, .02, 1.39),
    (-105, -.054, -.010, 1.443, -.064, -.007, 1.444, -.069, -.008, 1.418, -.064, -.01, 1.38),
    (-75, -.053, -.043, 1.436, -.065, -.043, 1.437, -.072, -.049, 1.405, -.066, -.05, 1.35),
    (-48, -.041, -.069, 1.418, -.054, -.075, 1.419, -.060, -.088, 1.385, -.052, -.084, 1.32),
    (-24, -.022, -.084, 1.397, -.031, -.096, 1.396, -.036, -.116, 1.358, -.026, -.112, 1.29),
    (0, .006, -.090, 1.381, .004, -.105, 1.379, .000, -.127, 1.338, .000, -.128, 1.268),
    (24, .029, -.082, 1.386, .036, -.095, 1.386, .037, -.114, 1.352, .026, -.112, 1.29),
    (48, .044, -.064, 1.402, .056, -.071, 1.404, .060, -.084, 1.376, .052, -.082, 1.32),
    (75, .052, -.040, 1.420, .065, -.041, 1.423, .071, -.046, 1.397, .066, -.05, 1.35),
    (105, .053, -.010, 1.434, .064, -.007, 1.437, .069, -.008, 1.414, .064, -.01, 1.38),
    (140, .036, .017, 1.439, .043, .027, 1.441, .049, .029, 1.417, .046, .02, 1.39),
    (180, 0, .026, 1.441, 0, .038, 1.443, 0, .041, 1.418, 0, .034, 1.39)])




def scarf(bones, columns=112):
    ang = np.linspace(-180, 180, columns, endpoint=False)
    k = np.r_[SCARF[-4:-1, 0]-360, SCARF[:-1, 0], SCARF[:4, 0]+360]
    val = np.r_[SCARF[-4:-1, 1:], SCARF[:-1, 1:], SCARF[:4, 1:]]
    i = np.clip(np.searchsorted(k, ang, side="right")-1, 1, len(k)-3)
    h = (k[i+1]-k[i])[:, None]
    x = (ang-k[i])[:, None]/h
    m0 = (val[i+1]-val[i-1])/(k[i+1]-k[i-1])[:, None]*h
    m1 = (val[i+2]-val[i])/(k[i+2]-k[i])[:, None]*h
    c = (2*x**3-3*x**2+1)*val[i]+(x**3-2*x**2+x)*m0+(-2*x**3+3*x**2)*val[i+1]+(x**3-x**2)*m1
    top, roll, belly, tuck = c.reshape(-1, 4, 3).transpose(1, 0, 2)
    rows = [top*[.90, .92, 1]-[0, 0, .022], top-[0, 0, .008], top, (top+roll)/2+[0, 0, .0035], roll]
    a = np.radians(ang)
    out = np.stack([np.sin(a), -np.cos(a), 0*a], 1)
    front = np.exp(-(ang/62)**2)
    sway = .22*np.sin(a*2+.8)+.10*np.sin(a*5)-.75*front
    for s in np.linspace(0, 1, 15)[1:]:
        # Diagonal cowl folds: they sag at the front and climb toward the ears
        ridge = np.abs(np.sin(np.pi*(s*3+sway)))**.7*(.0062+.0035*front)-.004
        rows.append(roll*(1-s)+belly*s+out*(ridge*np.sin(np.pi*min(s*1.25, 1)*.92+.12)+.004*np.sin(np.pi*s))[:, None])
    for s in np.linspace(0, 1, 7)[1:]:
        ridge = np.abs(np.sin(np.pi*(3+s*1.6+sway)))**.7*.004-.002
        rows.append(belly*(1-s)+tuck*s+out*(ridge*(1-s))[:, None])
    lattice = np.stack(rows)
    p = grid(lattice, chest_weights(lattice.reshape(-1, 3), bones, .55), "Scarf", closed=True, uv=(0, 1, 1, 0))
    outer = np.zeros(len(p.v), bool)
    outer[columns*6:columns*16] = True
    outward(p, lambda v: (v*[1, 1, 0]+[0, .03, 0])*outer[:, None])
    p.v = smooth(p.v, p.f, 1, .35)
    return subdivide(p)


# Boot rings: back/bottom and front/top points in body-profile-right, half width in pixels
BOOT = np.array([(442, 1300, 524, 1298, 33), (441, 1316, 527, 1312, 33), (440, 1332, 533, 1326, 33), (437, 1350, 541, 1341, 33.5),
                 (436, 1368, 550, 1353, 34), (436, 1382, 558, 1360, 34), (438, 1394, 566, 1365, 33.5), (456, 1397, 573, 1368, 33),
                 (478, 1399, 580, 1370, 33), (502, 1403, 588, 1372, 35), (528, 1408, 596, 1374, 38), (556, 1411, 604, 1376, 39.5),
                 (580, 1410, 611, 1379, 39), (598, 1407, 617, 1383, 36), (611, 1403, 621.5, 1388, 29), (619, 1400, 624, 1392.5, 18)], float)
SOLE = np.array([(434, 5), (436, 15), (441, 24), (450, 30), (463, 33), (478, 33), (492, 32), (494, 32), (505, 31), (518, 32), (528, 35),
                 (531, 36), (545, 39), (560, 41.5), (574, 41.8), (588, 39.6), (600, 35.5), (611, 29.5), (620, 22), (627, 13), (630.5, 4)], float)


def boot_place(u, x, v, sign):
    """Photo column, sideways metres and row to world, with a small toe-out."""
    y = py(u)
    return np.stack([sign*(np.interp(y, [-.155, .07], [.1385, .1165])+x), y, (1421-np.asarray(v, float))*S], -1)


def boot_weights(points, bones, tag):
    w = np.zeros((len(points), len(bones)))
    toe = soft(-points[:, 1], .072, .104)*soft(.115-points[:, 2], 0, .02)
    shin = .55*soft(points[:, 2], .10, .15)
    w[:, bones.index("Toe"+tag)] = toe
    w[:, bones.index("Shin"+tag)] = shin*(1-toe)
    w[:, bones.index("Foot"+tag)] = (1-shin)*(1-toe)
    return w


def boots(bones):
    parts, n = [], 44
    t = np.linspace(0, 1, 46)
    c = [np.interp(t, np.linspace(0, 1, len(BOOT)), BOOT[:, k]) for k in range(5)]
    c = [np.convolve(np.pad(q, 2, mode="reflect", reflect_type="odd"), np.array([1, 2, 3, 2, 1])/9, "valid") for q in c]
    a = np.linspace(0, 2*np.pi, n, endpoint=False)
    h, side = -np.cos(a), np.sin(a)                  # h is -1 at the back/bottom and 1 at the front/top
    for sign, tag, u0 in ((1, ".L", 0.), (-1, ".R", .5)):
        rows = []
        for bu, bv, tu, tv, w in zip(*c):
            foot = float(soft(bv, 1385, 1405))
            sq = np.sign(side)*np.abs(side)**(.86-.16*foot)
            hh = np.sign(h)*np.abs(h)**.92
            taper = 1-foot*.30*((h+1)/2)**2.2
            rows.append(boot_place((bu+tu)/2+hh*(tu-bu)/2, sq*w*taper*S, (bv+tv)/2+hh*(tv-bv)/2, sign))
        lat = np.stack(rows)
        tip = lat[-1].mean(0)+[0, -.0028, 0]
        lat = np.concatenate([lat, (lat[-1]*.45+tip*.55)[None], np.repeat(tip[None], n, 0)[None]])
        up = grid(lat, boot_weights(lat.reshape(-1, 3), bones, tag), "Boots", closed=True, uv=(u0+.004, .996, u0+.496, .34))
        mid = np.repeat(lat.mean(1), n, 0)
        parts.append(subdivide(outward(up, lambda v: v-mid)))
        # Sole with a separate heel block and toe spring
        u, w = SOLE.T
        top = np.interp(u, [434, 495, 560, 600, 632], [1391, 1398, 1407, 1405, 1397])
        low = np.interp(u, [434, 492, 494, 505, 526, 531, 604, 620, 632], [1421, 1421, 1408, 1407, 1410, 1421, 1421, 1419.6, 1416])
        loop, x = np.r_[u, u[::-1]], np.r_[w, -w[::-1]]
        top, low = np.r_[top, top[::-1]], np.r_[low, low[::-1]]
        rr = []
        for scale, level, grow in ((.45, top-1.5, 0), (.90, top-1.5, 0), (1, top-1, 1.2), (1, top+3.2, 1.6), (1, top+5, .2),
                                   (1, low-1.6, .4), (.93, low, 0), (.4, low, 0), (.02, low, 0)):
            rr.append(boot_place(535+(loop-535)*(.5+.5*scale), (x*scale+np.sign(x)*grow)*S, level, sign))
        lat = np.stack(rr)
        lat[..., 2] = np.maximum(lat[..., 2], 0)
        so = grid(lat, boot_weights(lat.reshape(-1, 3), bones, tag), "Boots", closed=True, uv=(u0+.004, .33, u0+.496, .004))
        mid = lat.mean((0, 1))
        parts.append(outward(so, lambda v: v-mid))
    return parts


def snaps(coat):
    parts = []
    tri = triangles(coat.f)[0]
    n = normals(coat.v, tri)
    front = np.nonzero(n[:, 1] < -.2)[0]
    a = np.linspace(0, 2*np.pi, 20, endpoint=False)[:, None]
    dome = [(.0088, -.001), (.0088, .0012), (.0080, .0022), (.0068, .0023), (.0058, .0034), (.0030, .0046), (.0002, .0049)]
    for i, (u, v) in enumerate([(541, 389), (542, 477), (542, 566), (543, 664), (430, 621), (646, 621)]):
        q = np.array([px(u), pz(v)])
        k = front[np.argsort(np.linalg.norm(coat.v[front][:, [0, 2]]-q, axis=1))[:5]]
        no = n[k].mean(0)
        no /= np.linalg.norm(no)
        c = np.array([q[0], coat.v[k, 1].mean(), q[1]])+no*(.0032 if i < 4 else .0112)
        x = np.cross([0, 0, 1], no)
        x /= np.linalg.norm(x)
        y = np.cross(no, x)
        lat = np.stack([c+no*h+(np.cos(a)*x+np.sin(a)*y)*r for r, h in dome])
        parts.append(outward(grid(lat, np.repeat(coat.w[k].mean(0)[None], lat.shape[0]*20, 0), "Metal", closed=True), lambda p: no))
    return parts
