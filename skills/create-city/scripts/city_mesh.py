"""Massing geometry in plain Python lists. Metres, Z up. No Blender import.

Solids are closed islands in local space: X along the frontage, -Y toward the street,
Z zero at the plot base level.
"""
import math

GROUND_STOREY = 3.4
UPPER_STOREY = 2.9
MAX_ROOF_RISE = 7.0


class Mesh:
    """Vertices, faces and a material name per face."""

    def __init__(self):
        self.verts, self.faces, self.mats = [], [], []

    def add(self, verts, faces, mats):
        n = len(self.verts)
        self.verts += [tuple(v) for v in verts]
        self.faces += [tuple(n + i for i in f) for f in faces]
        self.mats += [mats] * len(faces) if isinstance(mats, str) else mats

    def box(self, x0, x1, y0, y1, z0, z1, mat):
        self.add([(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))],
                 [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat)

    def lathe(self, profile, mat, sides=10):
        """Closed solid of revolution. The profile lists radius, z from bottom to top."""
        ring = [(math.cos(2*math.pi*i/sides), math.sin(2*math.pi*i/sides)) for i in range(sides)]
        verts = [(r*c, r*s, z) for r, z in profile for c, s in ring]
        faces = [(k*sides+i, k*sides+(i+1) % sides, (k+1)*sides+(i+1) % sides, (k+1)*sides+i)
                 for k in range(len(profile)-1) for i in range(sides)]
        top = (len(profile)-1)*sides
        self.add(verts, faces + [tuple(reversed(range(sides))), tuple(range(top, top+sides))], mat)


def roof_rise(kind, w, d):
    pitch = {"gable": 42, "hip": 34}[kind]
    return min(min(w, d)/2*math.tan(math.radians(pitch)), MAX_ROOF_RISE)


def roofed_solid(m, w, d, z0, eave, kind, rise, wall, roof):
    """One closed mass on a w by d footprint. Pitched ridges follow the longer side."""
    x, y = w/2, d/2
    base = [(-x, -y, z0), (x, -y, z0), (x, y, z0), (-x, y, z0)]
    top = [(a, b, eave) for a, b, _ in base]
    sides = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    if kind == "flat":
        t = min(.28, w*.1, d*.1)
        rim = [(math.copysign(x-t, a), math.copysign(y-t, b), eave) for a, b, _ in base]
        deck = [(a, b, eave-rise) for a, b, _ in rim]
        faces = [(3, 2, 1, 0)] + sides
        faces += [(4+i, 4+(i+1) % 4, 8+(i+1) % 4, 8+i) for i in range(4)]
        faces += [(8+i, 8+(i+1) % 4, 12+(i+1) % 4, 12+i) for i in range(4)] + [(12, 13, 14, 15)]
        m.add(base+top+rim+deck, faces, [wall]*13 + [roof])
        return
    peak = eave+rise
    along_y = d > w
    half = abs(d-w)/2 if kind == "hip" else max(w, d)/2
    if half < .02:
        m.add(base+top+[(0, 0, peak)], [(3, 2, 1, 0)]+sides+[(4, 5, 8), (5, 6, 8), (6, 7, 8), (7, 4, 8)],
              [wall]*5+[roof]*4)
        return
    end = wall if kind == "gable" else roof
    if along_y:
        ridge = [(0, -half, peak), (0, half, peak)]
        roofs, ends = [(5, 6, 9, 8), (7, 4, 8, 9)], [(4, 5, 8), (6, 7, 9)]
    else:
        ridge = [(-half, 0, peak), (half, 0, peak)]
        roofs, ends = [(4, 5, 9, 8), (6, 7, 8, 9)], [(5, 6, 9), (7, 4, 8)]
    m.add(base+top+ridge, [(3, 2, 1, 0)]+sides+roofs+ends, [wall]*5+[roof]*2+[end]*2)


def plot_heights(plot, w, d):
    eave = GROUND_STOREY + UPPER_STOREY*(plot["floors"]-1)
    if plot["roof"] == "flat":
        parapet = .75
        return eave+parapet, parapet, eave+parapet
    rise = roof_rise(plot["roof"], w, d)
    return eave, rise, eave+rise


def plot_body(plot, w, d, below, wall):
    m = Mesh()
    eave, rise, _ = plot_heights(plot, w, d)
    roofed_solid(m, w, d, -below, eave, plot["roof"], rise, wall, "roof_"+plot["roof"])
    return m


def plot_facade(plot, w, d, door_w, turn, free):
    """Applied openings, plus one small roof element.

    free holds the open sides besides the street: "rear", "left" (-X) and "right" (+X).
    """
    m = Mesh()
    floors = plot["floors"]
    for side in ("street", *free):
        across = side in ("street", "rear")
        length, depth = (w, d) if across else (d, w)
        face = -1 if side in ("street", "left") else 1
        near, far = sorted((face*(depth/2-.02), face*(depth/2+.035)))
        count = max(1, round((length-.8)/(2.3 if across else 3)))
        pitch = (length-.8)/count

        def pane(a, b, z0, z1):
            m.box(*((a, b, near, far) if across else (near, far, a, b)), z0, z1, "opening")
        for f in range(floors):
            z = 0 if f == 0 else GROUND_STOREY+(f-1)*UPPER_STOREY
            shop = f == 0 and side == "street"
            lo, hi = (z+.75, z+2.55) if shop else (z+.95, z+2.3)
            if floors > 8 and f:
                pane(-length/2+.4, length/2-.4, lo, hi)
                continue
            for i in range(count):
                x = -length/2+.4+pitch*(i+.5)
                half = min(pitch*.36, 1.0 if shop else .48)
                spans = [(x-half, x+half)]
                if shop:  # keep clear wall on both jambs of the door
                    clear = door_w/2+.35
                    spans = [(a, b) for a, b in ((x-half, min(x+half, -clear)), (max(x-half, clear), x+half))
                             if b-a > .4]
                for a, b in spans:
                    pane(a, b, lo, hi)
    eave, rise, top = plot_heights(plot, w, d)
    side = 1 if turn % 2 else -1
    if plot["roof"] == "flat":
        if min(w, d) > 4:
            x, y = side*w*.2, d*.18
            m.box(x-1.1, x+1.1, y-1.3, y+1.3, eave-rise-.05, eave-rise+2.3, "wall_trim")
    elif min(w, d) > 3.5 and turn % 3:
        # Follow the ridge, a little off its centre, so the stack always leaves the roof.
        x, y = (0, side*d*.2) if d > w else (side*w*.2, 0)
        if plot["roof"] == "hip":
            limit = abs(d-w)/2
            x, y = max(-limit, min(limit, x)), max(-limit, min(limit, y))
        m.box(x-.32, x+.32, y-.32, y+.32, top-1.1, top+.75, "wall_trim")
    return m


def entrance(door_w, head=2.15, surround=0):
    """Origin on the threshold at street grade. -Y faces the street.

    surround is the depth of a masonry portal behind the door plane.
    """
    m = Mesh()
    leaves = [(-door_w/2, -.025), (.025, door_w/2)] if door_w > 1.4 else [(-door_w/2, door_w/2)]
    for a, b in leaves:
        m.box(a, b, -.06, .03, 0, head, "door")
    if surround:
        m.box(-door_w/2-.45, door_w/2+.45, -.03, surround, -.3, head+.5, "landmark_trim")
    m.box(-door_w/2-.2, door_w/2+.2, -.27, .03, head+.08, head+.2, "wall_trim")
    m.box(-door_w/2-.15, door_w/2+.15, -.27, .03, -.35, .06, "kerb")
    return m


def landmark(w, d, h, below):
    """Civic hall on the full footprint with a centred lantern. Its finial is exactly h."""
    m = Mesh()
    small = min(w, d)
    inset = min(.45, small*.05)
    plinth, eave, shoulder, belfry = min(.9, h*.08), h*.52, h*.68, h*.87
    m.box(-w/2, w/2, -d/2, d/2, -below, plinth, "landmark_trim")
    m.box(-w/2+inset, w/2-inset, -d/2+inset, d/2-inset, plinth*.5, eave*.97, "landmark")
    for length, depth, across in ((w, d, True), (d, w, False)):
        bays = max(1, min(60, round(length/2.9)))
        pier = min(.5, length/bays*.22)
        pitch = (length-pier)/bays
        for face in (-1, 1):
            def slab(a, b, near, far, z0, z1, mat):
                n, f = sorted((face*near, face*far))
                m.box(*((a, b, n, f) if across else (n, f, a, b)), z0, z1, mat)
            wall = depth/2-inset
            for i in range(bays+1):
                corner = i in (0, bays)
                s = -length/2+pier/2+pitch*i
                if across or not corner:  # one shared pier on each corner, just behind the plinth line
                    grip = .02 if across and corner else 0
                    a, b = s-pier/2+grip*(i == 0), s+pier/2-grip*(i == bays)
                    slab(a, b, wall-(pier-inset if corner else 0)-.03, depth/2-.02, plinth*.8, eave*.95, "landmark")
                if i < bays and eave > 3.5:
                    slab(s+pier/2+pitch*.14, s+pitch-pier/2-pitch*.14, wall-.02, wall+.05,
                         plinth+eave*.09, eave*.84, "opening")
    m.box(-w/2, w/2, -d/2, d/2, eave*.93, eave, "landmark_trim")
    roofed_solid(m, w*.985, d*.985, eave*.98, eave, "hip", shoulder-eave, "landmark_trim", "landmark_roof")
    t = small*.38
    m.box(-t/2, t/2, -t/2, t/2, eave, belfry, "landmark")
    mid, top = shoulder+(belfry-shoulder)*.2, shoulder+(belfry-shoulder)*.85
    for sign in (-1, 1):
        for k in (-.2, .2):
            a, b = sorted((sign*(t/2-.02), sign*(t/2+.03)))
            m.box(k*t-t*.11, k*t+t*.11, a, b, mid, top, "opening")
            m.box(a, b, k*t-t*.11, k*t+t*.11, mid, top, "opening")
    cap = t*1.16
    roofed_solid(m, cap, cap, belfry, belfry+(h-belfry)*.12, "hip", (h-belfry)*.88, "landmark_trim", "landmark_roof")
    return m


def person():
    m = Mesh()
    m.lathe([(.11, 0), (.15, .5), (.14, 1.0), (.2, 1.36), (.07, 1.47)], "figure")
    m.lathe([(.04, 1.45), (.11, 1.51), (.12, 1.6), (.08, 1.69), (.02, 1.72)], "figure")
    return m


def lamp():
    m = Mesh()
    m.lathe([(.11, -.1), (.11, .35), (.045, .45), (.035, 3.5)], "metal", 8)
    m.lathe([(.05, 3.45), (.19, 3.62), (.19, 3.86), (.03, 4.0)], "metal", 8)
    return m


def bench():
    m = Mesh()
    m.box(-.9, .9, -.22, .22, .38, .46, "timber")
    for x in (-.65, .65):
        m.box(x-.06, x+.06, -.18, .18, -.1, .39, "metal")
    return m


# Plan regions. All polygons are convex and counterclockwise.

def ccw(ring):
    area = sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(ring, ring[1:]+ring[:1]))
    return [tuple(p) for p in (ring if area > 0 else reversed(ring))]


def strip(p, q, width):
    d = math.dist(p, q)
    n = (-(q[1]-p[1])/d*width/2, (q[0]-p[0])/d*width/2)
    return [(p[0]-n[0], p[1]-n[1]), (q[0]-n[0], q[1]-n[1]), (q[0]+n[0], q[1]+n[1]), (p[0]+n[0], p[1]+n[1])]


def grow(ring, amount):
    """Offset an axis or freely rotated rectangle about its centre."""
    c = [sum(p[k] for p in ring)/4 for k in (0, 1)]
    a, b = math.dist(ring[0], ring[1]), math.dist(ring[1], ring[2])
    u = [(ring[1][k]-ring[0][k])/a for k in (0, 1)]
    v = [(ring[2][k]-ring[1][k])/b for k in (0, 1)]
    a, b = a/2+amount, b/2+amount
    return [tuple(c[k]+i*a*u[k]+j*b*v[k] for k in (0, 1)) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def inside(p, ring, margin=0):
    """Point in a convex counterclockwise ring grown by margin."""
    return all(((b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]))/math.dist(a, b) >= -margin
               for a, b in zip(ring, ring[1:]+ring[:1]))


def overlap(a, b, eps=1e-5):
    for ring in (a, b):
        for p, q in zip(ring, ring[1:]+ring[:1]):
            n = (p[1]-q[1], q[0]-p[0])
            s = math.hypot(*n) or 1
            aa = [(r[0]*n[0]+r[1]*n[1])/s for r in a]
            bb = [(r[0]*n[0]+r[1]*n[1])/s for r in b]
            if max(aa) <= min(bb)+eps or max(bb) <= min(aa)+eps:
                return False
    return True


def outer_joint(node, arms, blocked):
    """Rounded infill for the open outside angle of a bend, or None.

    arms holds (far point, half width). At most one angular gap can exceed 180 degrees.
    Falls back to a bevel if the rounded piece would touch a building or reservation.
    """
    if len(arms) < 2:
        return None
    arms = sorted((math.atan2(f[1]-node[1], f[0]-node[0]), h) for f, h in arms)
    for (a, ra), (b, rb) in zip(arms, arms[1:]+[(arms[0][0]+2*math.pi, arms[0][1])]):
        sweep = b-a-math.pi
        if sweep <= 1e-5:
            continue
        for steps in (max(2, math.ceil(math.degrees(sweep)/8)), 1):
            ring = [tuple(node)]
            for i in range(steps+1):
                t = i/steps
                r, angle = ra+(rb-ra)*t, a+math.pi/2+sweep*t
                ring.append((node[0]+r*math.cos(angle), node[1]+r*math.sin(angle)))
            hull = convex_hull(ring)
            if len(hull) > 2 and not any(overlap(hull, other) for other in blocked):
                return hull
    return None


def convex_hull(points):
    points = sorted(set(points))

    def half(pts):
        out = []
        for p in pts:
            while len(out) > 1 and ((out[-1][0]-out[-2][0])*(p[1]-out[-2][1]) -
                                    (out[-1][1]-out[-2][1])*(p[0]-out[-2][0])) <= 1e-9:
                out.pop()
            out.append(p)
        return out[:-1]
    return half(points)+half(points[::-1])
