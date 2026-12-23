"""Edda Vale's head, eyes, lashes and hands from registered portrait landmarks. Plain NumPy."""
import numpy as np
from anatomy import FINGERS
from figure import FACE, HEAD, between, outward, remap, soft
from meshwork import Part, clip, edges, grid, normals, smooth, spline, subdivide, triangles

LEVEL = np.array([0, 0, FACE["eye_level"]])


def island(uv):
    """Which part of the MakeHuman layout a face belongs to."""
    u, v = uv.mean(0)
    if u > .64 and .145 < v < .83:
        return "head"
    if u > .74 and v <= .145:
        return "mouth"
    if u < .16 and .53 < v < .65:
        return "nostril"
    return "neck"


BOX = {"head": ((.640, .145, .996, .823), (.002, .002, .80, .998)), "mouth": ((.755, .005, .925, .14), (.83, .01, .97, .09)),
       "nostril": ((.008, .54, .155, .64), (.83, .11, .97, .19)), "neck": ((.20, .80, .56, .98), (.81, .22, .998, .998))}


def head(a, bones):
    w = remap(a.w, a.bones, bones)
    start = (a.p-FACE["base"])*FACE["scale"]+LEVEL
    faces, uv, kinds = [], [], []
    for f, c in zip(a.groups["body"], a.corners["body"]):
        q = start[f]
        if q[:, 2].min() > 1.335 and np.abs(q[:, 0]).max() < .125:
            t = a.vt[c]
            kind = island(t)
            (x0, y0, x1, y1), (u0, v0, u1, v1) = BOX[kind]
            r = (t-[x0, y0])/[x1-x0, y1-y0]
            if kind == "neck":
                r = r[:, ::-1]
            faces.append(f)
            uv.append(np.array([u0, v0])+np.clip(r, 0, 1)*[u1-u0, v1-v0])
            kinds.append(kind)
    ids = np.unique(np.concatenate(faces))
    ctrl, target = np.array(FACE["vertices"]), np.array(FACE["targets"])
    n = FACE["anatomical"]
    move = spline(start[ctrl[:n]], target[:n]-start[ctrl[:n]], start[ids], relax=.002)
    whole = spline(start[ctrl], target-start[ctrl], start[ids], relax=.004)
    lut = np.zeros(len(start), int)
    lut[ids] = np.arange(len(ids))
    part = Part(start[ids], [lut[f] for f in faces], uv, w[ids], "Skin")
    # Even out the scattered fit where no anatomical landmark asks for detail
    named = np.zeros(len(ids))
    named[lut[ctrl[:n]]] = 1
    part.v = part.v+smooth(move, part.f, 8, .5, keep=named*.8)+smooth(whole-move, part.f, 45, .5)+HEAD
    fine = subdivide(part)
    for c, r in eye_sites().values():          # lids and lashes wrap the globes
        d = fine.v-c
        far = np.linalg.norm(d, axis=1)
        near = (far < r*1.35) & (d[:, 1] < .002)
        lining = (normals(fine.v, triangles(fine.f)[0])*d).sum(1) < .15*far
        want = r+np.where(lining, .0002, .0011)+.0008*np.exp(-(np.hypot(d[:, 0], d[:, 2])/.006)**2)
        fine.v = np.where((near & (far < want))[:, None], c+d*(want/np.maximum(far, 1e-9))[:, None], fine.v)
    fine = clip(fine, fine.v[:, 2]-1.352)
    fine = clip(fine, np.maximum(fine.v[:, 2]-1.415, .080-np.hypot(fine.v[:, 0], fine.v[:, 1]+.030)))
    shade = np.zeros(len(fine.v), bool)
    for f, u in zip(fine.f, fine.uv):
        c = u.mean(0)
        if c[0] > .82 and c[1] < .20:
            shade[f] = True
    return fine, shade


def eye_sites():
    """Fit each globe to the lid margin so the eyelids wrap it."""
    out = {}
    radius = .0122
    for side, sign in (("R", -1), ("L", 1)):
        iris = np.array(FACE["iris"][side])+HEAD
        # lid landmarks are the first solved vertices, listed right then left
        rows = [i for i in range(16) if i % 2 == (0 if side == "R" else 1)]
        lid = np.array(FACE["targets"])[rows]+HEAD
        lid = lid[[k for k in range(len(lid)) if k not in (0, 1)]]
        c = np.array([iris[0], lid[:, 1].mean()+.0100, iris[2]])
        for _ in range(40):
            d = lid-c
            r = np.linalg.norm(d, axis=1)
            c[1] += (d[:, 1]*(r-radius)/r).mean()
        out[side] = (c+[0, .0004, 0], radius)
    return out


def eye_spec(sites):
    """One bone per globe, pointing forward from its centre."""
    return {"Eye."+side: (tuple(c), tuple(np.array(c)+[0, -.03, 0]), "Head") for side, (c, r) in sites.items()}


def eyes(sites, bones):
    parts = []
    for side, (c, r) in sites.items():
        a = np.linspace(0, 2*np.pi, 40, endpoint=False)
        rows, uv = [], []
        for th in np.radians(np.r_[.5, np.linspace(3, 30, 10), np.linspace(34, 100, 14)]):
            bulge = .00085*(1-soft(np.degrees(th), 12, 32))
            rr = r+bulge
            rows.append(np.stack([np.sin(a)*np.sin(th)*rr, -np.cos(th)*rr*np.ones_like(a), np.cos(a)*np.sin(th)*rr], 1)+c)
        lat = np.stack(rows)
        w = np.zeros((lat.shape[0]*40, len(bones)))
        w[:, bones.index("Eye."+side)] = 1
        p = grid(lat, w, "Eyes", closed=True)
        mid = c
        outward(p, lambda v: v-mid)
        u0 = 0 if side == "R" else .5
        p.uv = [np.stack([u0+.25+(p.v[f][:, 0]-c[0])/r*.235, .5+(p.v[f][:, 2]-c[2])/r*.47], 1) for f in p.f]
        parts.append(p)
        # Caruncle in the inner corner
        t = np.array(FACE["targets"])[2 if side == "R" else 3]+HEAD
        q = t+[(-1 if side == "R" else 1)*.0034, .0053, .0002]
        ph, th = np.meshgrid(np.linspace(0, 2*np.pi, 14), np.linspace(.01, np.pi-.01, 8))
        ball = np.stack([np.cos(ph)*np.sin(th)*.0032, np.sin(ph)*np.sin(th)*.0022, np.cos(th)*.0014], -1)+q
        w = np.zeros((ball.shape[0]*14, len(bones)))
        w[:, bones.index("Head")] = 1
        p = outward(grid(ball, w, "Eyes"), lambda v: v-q)
        p.uv = [np.full((len(f), 2), .012) for f in p.f]
        parts.append(p)
        # Shaded conjunctiva behind the outer corner, where the globe curves away
        q = np.array(FACE["targets"])[0 if side == "R" else 1]+HEAD+[(1 if side == "R" else -1)*.0034, .0040, 0]
        ball = np.stack([np.cos(ph)*np.sin(th)*.0046, np.sin(ph)*np.sin(th)*.0024, np.cos(th)*.0034], -1)+q
        p = outward(grid(ball, w, "Eyes"), lambda v: v-q)
        p.uv = [np.tile([.012, .988], (len(f), 1)) for f in p.f]
        parts.append(p)
    return parts


def eye_image(photo, size=1024):
    """Two irises rebuilt from the visible lower arcs in the portrait, on softly shaded sclera."""
    out = np.zeros((size//2, size, 3), np.float32)
    rng = np.random.default_rng(4)
    r_iris = .0060/.0122*.47*size/2*1.0
    for k, (cu, cv, pr) in enumerate(((402, 613.5, 26.5), (700.5, 609.5, 26.5))):
        yy, xx = np.mgrid[0:size//2, 0:size//2]+.5
        dx, dy = xx-size/4, yy-size/4
        r = np.hypot(dx, dy)
        ang = np.arctan2(dy, dx)
        eye = r/(.47*size/2)
        q = r/r_iris
        # Reflect the hidden upper arc onto the lit lower one
        low = np.where(dy < -.12*r, -ang, ang)
        low = np.clip(low, np.radians(8), np.radians(172))
        rr = np.clip(q, 0, .93)*pr
        from project import sample, blur
        iris = sample(photo, np.stack([(cu+rr*np.cos(low)).ravel(), (cv+rr*np.sin(low)).ravel()], 1)).reshape(*r.shape, 3)
        fibre = np.zeros(1024)
        for f in range(20, 130, 5):
            fibre += rng.normal()*np.sin(np.arange(1024)/1024*2*np.pi*f+rng.uniform(0, 7))/18
        streak = np.interp(ang+.04*np.sin(9*q), np.linspace(-np.pi, np.pi, 1024), fibre)
        iris = blur(iris, 2)*(1+.42*streak*soft(q, .3, .5)*(1-soft(q, .75, 1)))[..., None]*1.10
        iris *= (1-.62*soft(q, .80, 1.0))[..., None]
        iris = iris*soft(q, .27, .33)[..., None]+.012*(1-soft(q, .27, .33))[..., None]
        white = np.array([.66, .615, .585])*(1-.30*soft(eye, .45, 1.0))[..., None]
        white *= (1-.30*soft(-dy/(size/4), .18, .62))[..., None]      # lid shadow
        inner = soft((dx if k == 0 else -dx)/(size/4), .60, .84)
        white = white*(1-inner[..., None])+np.array([.56, .36, .31])*inner[..., None]
        veins = np.zeros_like(r)
        for _ in range(16):
            a0 = rng.choice([0, np.pi])+rng.normal()*.35
            path = a0+.10*np.sin(eye*rng.uniform(14, 28)+rng.uniform(0, 6))*eye
            veins += np.exp(-(np.angle(np.exp(1j*(ang-path)))*eye*70)**2)*soft(eye, .62, .92)*rng.uniform(.05, .16)
        white *= 1-veins[..., None]*np.array([.15, .8, .8])
        m = soft(q, .94, 1.06)[..., None]
        out[:, k*size//2:(k+1)*size//2] = iris*(1-m)+white*m
    out[-24:, :24] = (.48, .31, .26)
    out[:24, :24] = (.50, .43, .40)
    return np.clip(out, 0, 1)


def lashes(sites, bones):
    """Tapered lashes rooted on the fitted lid margins."""
    names = ["eye_out", "eye_in", "eye_up", "eye_lo", "eye_up_o", "eye_up_i", "eye_lo_o", "eye_lo_i"]
    t = np.array(FACE["targets"])+HEAD
    pts, faces, uv, roots, uppers = [], [], [], [], []
    rng = np.random.default_rng(9)
    for k, sign in ((0, -1), (1, 1)):
        q = {n: t[2*i+k] for i, n in enumerate(names)}
        for upper, order in ((True, ("eye_in", "eye_up_i", "eye_up", "eye_up_o", "eye_out")),
                             (False, ("eye_in", "eye_lo_i", "eye_lo", "eye_lo_o", "eye_out"))):
            line = np.array([q[n] for n in order])
            from figure import curve
            count = 62 if upper else 34
            s = np.sort(np.clip(np.linspace(.16, .985, count)+rng.normal(0, .006, count), .12, .99))
            root = curve(line, s)
            c, r = sites["R" if sign < 0 else "L"]
            n = root-c
            n /= np.linalg.norm(n, axis=1, keepdims=True)
            root = c+n*(r+.0011)+[0, 0, -.0009 if upper else .0003]
            for x, m, u in zip(root, n, s):
                length = ((.0026+.0024*np.sin(np.pi*min(1, u*.72+.05))) if upper else .0018)*rng.uniform(.75, 1.12)
                side = np.array([sign*(u-.42)*1.25+rng.normal(0, .10), 0, 0])
                fwd = np.array([0, -1, 0])*.85+side+m*.3
                lift = np.array([0, 0, .62 if upper else -.75])
                width = .000105 if upper else .000075
                strip = []
                for j in range(6):
                    v = j/5
                    p = x+length*(fwd*(v-.28*v*v)+lift*((-.10*v+.95*v*v) if upper else (.25*v+.45*v*v)))
                    strip.append(p)
                strip = np.array(strip)
                across = np.cross(np.gradient(strip, axis=0), [0, -1, .2])
                across /= np.maximum(np.linalg.norm(across, axis=1, keepdims=True), 1e-9)
                wide = width*(1-np.linspace(0, .92, 6)**1.5)[:, None]
                b = len(pts)
                pts += list(np.stack([strip-across*wide, strip+across*wide], 1).reshape(-1, 3))
                roots += [x]*12
                uppers += [upper]*12
                for j in range(5):
                    faces.append([b+2*j, b+2*j+1, b+2*j+3, b+2*j+2])
                    uv.append(np.full((4, 2), (.30, 14.5/16)))
    w = np.zeros((len(pts), len(bones)))
    w[:, bones.index("Head")] = 1
    part = Part(pts, faces, uv, w, "Hair")
    part.root, part.upper = np.array(roots), np.array(uppers)
    return part


def expressions(skin, lash, sites):
    """Morph offsets for the skin and the lashes, sculpted from the solved landmarks."""
    t = np.array(FACE["targets"])+HEAD
    p = skin.v
    out, hairs = {}, {}
    order = {"up": (2, 10, 4, 8, 0), "lo": (2, 14, 6, 12, 0)}             # inner corner to outer corner
    nor = normals(p, triangles(skin.f)[0])

    for side, k in (("R", 0), ("L", 1)):
        c, r = sites[side]
        line = {}
        for lid, ids in order.items():
            q = t[[i+k for i in ids]]-c
            o = np.argsort(q[:, 0])
            line[lid] = (q[o, 0], q[o, 2])
        # Read the real lid margins off the mesh, since five landmarks only sketch them
        d = p-c
        close = (np.linalg.norm(d, axis=1) < r*1.45) & (d[:, 1] < .001)
        pair = edges(skin.f)[0]
        pair = pair[close[pair].all(1)]
        q0, q1 = d[pair[:, 0]], d[pair[:, 1]]
        x0, x1 = line["up"][0][0]-.0009, line["up"][0][-1]+.0009
        xs = np.linspace(x0, x1, 61)
        edge = {"up": [], "lo": []}
        for x in xs:
            on = (q0[:, 0]-x)*(q1[:, 0]-x) < 0
            f = (x-q0[on, 0])/(q1[on, 0]-q0[on, 0])
            z = np.sort(q0[on, 2]+f*(q1[on, 2]-q0[on, 2]))
            i = np.argmax(np.diff(z)) if len(z) > 1 else 0        # the opening is the widest empty stretch
            edge["lo"].append(z[i] if len(z) > 1 else np.nan)
            edge["up"].append(z[i+1] if len(z) > 1 else np.nan)
        for lid, v in edge.items():
            v, ends = np.array(v), (line["up"][1][[0, -1]]+line["lo"][1][[0, -1]])/2
            v[0], v[-1] = ends
            good = np.isfinite(v)
            v = np.interp(xs, xs[good], v[good])
            for _ in range(4):
                v[1:-1] = (v[:-2]+2*v[1:-1]+v[2:])/4
            line[lid] = (xs, v)

        def opening(x):
            hi, lo = np.interp(x, *line["up"]), np.interp(x, *line["lo"])
            return hi, lo, np.maximum(hi-lo, 0)

        def depth(x, z):
            """Front of a slightly larger globe, flattened beyond its rim."""
            return -np.sqrt(np.maximum((r+.0013)**2-x**2-z**2, 0)+.0025**2)

        def slide(d, shut, low, top, w):
            """Move points down or up along the globe instead of through it."""
            gap = opening(d[:, 0])[2]
            z = d[:, 2]+np.where(top, -shut*gap, low*gap)*w
            return np.stack([d[:, 0], d[:, 1]+depth(d[:, 0], z)-depth(d[:, 0], d[:, 2]), z], 1)
        d = p-c
        hi, lo, gap = opening(d[:, 0])
        top = d[:, 2] > (hi+lo)/2
        far = np.linalg.norm(d, axis=1)
        w = np.where(top, 1-soft(d[:, 2]-hi, .0010, .0130), 1-soft(lo-d[:, 2], .0005, .008))
        w = w*(1-soft(far, r*1.5, r*2.0))*soft(-d[:, 1], -.004, -.001)
        lining = (nor*d).sum(1) < .15*far

        def clear(q):
            dome = .0008*np.exp(-(np.hypot(q[:, 0], q[:, 2])/.006)**2)
            size = np.linalg.norm(q, axis=1)
            want = np.where((w > .02) & (q[:, 1] < -.002), r+np.where(lining, .0004, .0013)+dome, 0)
            return q*(np.maximum(size, want)/np.maximum(size, 1e-9))[:, None]
        whole, half = clear(slide(d, 1.0, .08, top, w)), clear(slide(d, .50, .04, top, w))
        out["Blink."+side] = whole-d
        out["LidRound."+side] = half-(whole+d)/2                          # keeps the lid on the globe half way down
        out["Squint."+side] = clear(slide(d, .10, .24, top, w))-d
        # Lashes ride their lid and tip with it
        root, stem = lash.root-c, lash.v-lash.root
        mine = (np.abs(root[:, 0]) < .02)[:, None]

        def ride(shut, low):
            q = slide(root, shut, low, lash.upper, np.ones(len(root)))
            a = (q[:, 2]-root[:, 2])/r
            cos, sin = np.cos(a), np.sin(a)
            tipped = np.stack([stem[:, 0], stem[:, 1]*cos+stem[:, 2]*sin, -stem[:, 1]*sin+stem[:, 2]*cos], 1)
            return (q-root+tipped-stem)*mine
        hairs["Blink."+side], hairs["Squint."+side] = ride(1.0, .08), ride(.10, .24)
        hairs["LidRound."+side] = ride(.50, .04)-hairs["Blink."+side]/2

    def near(q, centre, size):
        return np.exp(-(((q-np.asarray(centre))/size)**2).sum(1))

    lid_top = max(t[4][2], t[5][2])

    def smile(q, k, s):
        corner = t[30+k]
        a = near(q, corner, (.017, .022, .013))[:, None]*[s*.0040, .0024, .0046]
        a += near(q, [s*.043, corner[1]+.012, 1.505], (.017, .024, .014))[:, None]*[s*.0010, -.0022, .0030]
        a += near(q, [s*.031, corner[1]-.008, 1.489], (.006, .02, .010))[:, None]*[0, .0010, .0008]
        a += near(q, [s*.012, corner[1]-.020, corner[2]], (.012, .02, .010))[:, None]*[s*.0010, .0006, .0006]
        return a

    def brows(q):
        keep = soft(q[:, 2], lid_top+.003, lid_top+.011)*(q[:, 1] < -.05)
        rest = np.ones(len(q))
        for i in range(18, 24):
            rest *= 1-near(q, t[i], (.016, .03, .013))
        return ((1-rest)*keep)[:, None]*[0, -.0004, .0040]

    def knit(q):
        a = np.zeros((len(q), 3))
        for k, s in ((0, -1), (1, 1)):
            a += (near(q, t[18+k], (.011, .02, .010))*soft(q[:, 2], lid_top-.004, lid_top+.004))[:, None]*[-s*.0022, -.0006, -.0016]
        return a

    def press(q):
        seam = t[30:32, 2].mean()
        w = near(q, [0, t[70][1], seam], (.024, .022, .012))
        return np.stack([0*w, .0011*w, -(q[:, 2]-seam)*.16*w], 1)
    fields = {"Smile.R": lambda q: smile(q, 0, -1), "Smile.L": lambda q: smile(q, 1, 1), "BrowUp": brows, "BrowKnit": knit, "LipPress": press}
    for name, field in fields.items():
        out[name] = field(p)
    for name in out:
        hairs.setdefault(name, np.zeros_like(lash.v))
    return out, hairs


# Photo pixels in hand-back.png for joints of the right hand: base, middle, last joint, tip
HAND_PHOTO = {"Pinky": ((312, 728), (270, 905), (254, 1022), (257, 1157)), "Ring": ((412, 748), (396, 1000), (386, 1160), (387, 1305)),
              "Middle": ((527, 745), (530, 1042), (527, 1232), (521, 1385)), "Index": ((640, 750), (674, 1005), (669, 1155), (664, 1298)),
              "Thumb": ((757, 590), (800, 690), (838, 775), (884, 946))}
WRIST_PHOTO = ((330, 440), (690, 440), (322, 330), (657, 330))
CURL = {"Index": (1, 5, 4), "Middle": (3, 8, 5), "Ring": (6, 10, 6), "Pinky": (8, 12, 8), "Thumb": (0, 3, 8)}
CLOSE = {"Index": -5, "Middle": 0, "Ring": 7, "Pinky": 15, "Thumb": -15}


def turn(axis, angle):
    k = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    return np.eye(3)+np.sin(angle)*k+(1-np.cos(angle))*k @ k


def hand(a, spec):
    """The right hand twice: flat for the photo bake, relaxed for the figure. Also finger bones."""
    wrist = a.joint("hand_r")
    z = wrist-a.joint("middle_01_r")
    z /= np.linalg.norm(z)
    y = a.joint("pinky_01_r")-a.joint("index_01_r")
    x = np.cross(y, z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    frame = np.column_stack([x, y, z])
    flat = (a.p-wrist) @ frame
    size = .985
    flat *= size
    j = {}
    for finger in FINGERS:
        n = finger.capitalize()
        chain = [(a.joint(f"{finger}_0{k}_r")-wrist) @ frame*size for k in (1, 2, 3)]
        w3 = a.w[:, a.bones.index(n+"3.R")]
        d = chain[2]-chain[1]
        d /= np.linalg.norm(d)
        m = np.nonzero(w3 > .5)[0]
        tip = flat[m][np.argmax(flat[m] @ d)]
        j[n] = chain+[chain[2]+d*((tip-chain[2]) @ d)]
    faces, uv, keep = [], [], []
    hand_w = a.w[:, [i for i, b in enumerate(a.bones) if b.endswith(".R") and b.startswith(("Hand",)+tuple(f.capitalize() for f in FINGERS))]].sum(1)
    for f, c in zip(a.groups["body"], a.corners["body"]):
        if flat[f][:, 2].max() < .062 and a.p[f][:, 0].max() < -.36 and (hand_w[f].min() > .02 or flat[f][:, 2].min() > -.02):
            faces.append(f)
            uv.append(a.vt[c])
    # Relaxed curl about the knuckle line, toward the palm (+x here)
    out = np.zeros_like(flat)
    total = np.zeros(len(flat))
    fingers = {}
    for n in j:
        p = [np.array(q) for q in j[n]]
        rot, base = turn(np.array([1., 0, 0]), np.radians(-CLOSE[n])), p[0].copy()
        if n == "Thumb":                         # rest the thumb beside the index finger
            rot = turn(np.array([0, 0, 1.]), np.radians(-30)) @ rot
        axis = np.array([0, 1., 0]) if n != "Thumb" else np.array([.25, .35, .9])/np.linalg.norm([.25, .35, .9])
        posed = [base]
        for k in range(3):
            rot = rot @ turn(axis, -np.radians(CURL[n][k])*(1 if n != "Thumb" else -1))
            col = a.w[:, a.bones.index(f"{n}{k+1}.R")][:, None]
            out += col*((flat-p[k]) @ rot.T+posed[k])
            total += col[:, 0]
            posed.append(posed[k]+(p[k+1]-p[k]) @ rot.T)
        fingers[n] = posed
    out += np.maximum(0, 1-total)[:, None]*flat
    # Into the figure: along the forearm, palm turned a little to the back
    h, t = map(np.array, spec["Hand.R"][:2])
    aim = between(np.array([0, 0, -1.]), (t-h)) @ turn(np.array([0, 0, 1.]), np.radians(14))
    place = lambda q: np.asarray(q) @ aim.T+h
    used = np.unique(np.concatenate(faces))
    lut = np.zeros(len(flat), int)
    lut[used] = np.arange(len(used))
    faces = [lut[f] for f in faces]
    # Hand island large, forearm stub in a corner strip
    left = np.array([q[:, 0].mean() for q in uv])
    stub = left < left.min()+.3*np.ptp(left)
    for group, low, size in ((~stub, (.004, .004), (.992, .90)), (stub, (.004, .915), (.25, .08))):
        if group.any():
            t2 = np.concatenate([uv[i] for i in np.nonzero(group)[0]])
            lo, hi = t2.min(0), t2.max(0)
            for i in np.nonzero(group)[0]:
                uv[i] = np.array(low)+np.array(size)*(uv[i]-lo)/(hi-lo)
    return dict(flat=flat[used], posed=place(out[used]), faces=faces, uv=uv, used=used, joints=j,
                bones={n: [place(q) for q in v] for n, v in fingers.items()}, aim=aim)


def finger_spec(info):
    spec = {}
    for n, p in info["bones"].items():
        for sign, tag in ((-1, ".R"), (1, ".L")):
            m = np.array([-sign, 1, 1])
            for k in range(3):
                spec[f"{n}{k+1}{tag}"] = (tuple(m*p[k]), tuple(m*p[k+1]), f"{n}{k}{tag}" if k else "Hand"+tag)
    return spec


def hands(a, info, bones):
    w = remap(a.w[info["used"]], a.bones, bones)
    flat = subdivide(Part(info["flat"], info["faces"], info["uv"], w, "Hands"))
    right = subdivide(Part(info["posed"], info["faces"], info["uv"], w, "Hands"))
    swap = [bones.index(b[:-1]+("L" if b[-1] == "R" else "R")) if b[-2:] in (".L", ".R") else i for i, b in enumerate(bones)]
    left = Part(right.v*[-1, 1, 1], [f[::-1] for f in right.f], [u[::-1] for u in right.uv], right.w[:, swap], "Hands")
    return flat, right, left
