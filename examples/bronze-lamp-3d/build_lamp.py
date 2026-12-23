"""Build an editable bronze lamp, after The Met 47.100.43, in background Blender 5.3.

Pass an empty guide from create-3d-prop or '-' for a standalone rebuild, then a new .blend path.
The traced profiles use centimeters from the nozzle towards the crest, Y to the back, Z up.
The master uses meters and the blueprint's floor-centered coordinates.
[OBS] interpreted from the CC0 photos   [MET] collection record   [EST] modeling decision
"""
from pathlib import Path
import math
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Quaternion, Vector

# ------------------------------------------------------------------ dimensions (cm)
HEIGHT = 18.4            # [MET] sets the scale
CREST_DEPTH = 7.8        # [MET] widest across the crest
FOOT_X = 10.72           # [OBS]
PIN = (13.10, 7.66)      # [OBS] hinge pin x, z in the trace
OPEN_DEG = 95.0          # [EST] photographed lid stands close to vertical; angle never measured
OPEN_FRAME = 24
WALL = 0.26              # [EST]
RIM_C, RIM_R = 2.36, 2.38     # [OBS] nozzle lip
HOLE_C = 10.96                # [OBS] filling hole centre, radius about 1.48
WICK_C = 2.31                 # [OBS] wick hole centre, radius about 1.0
S = 0.01

if not bpy.app.background or bpy.data.filepath:
    raise RuntimeError("Use a fresh background Blender process")
args = sys.argv[sys.argv.index("--") + 1:]
if len(args) != 2:
    raise ValueError("Pass Guide.blend or '-' followed by a new output.blend")
output = Path(args[1]).resolve()
if output.suffix.lower() != ".blend" or output.exists():
    raise ValueError("Choose a new .blend file")

# Retain the source revision and the guide sizes. The finished master needs no external files.
metadata = {}
if args[0] != "-":
    path = Path(args[0]).resolve()
    if path.suffix.lower() != ".blend" or not path.is_file():
        raise ValueError("Expected Guide.blend or a dash")
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    source = bpy.context.scene
    if bpy.data.collections["PROP"].all_objects:
        raise ValueError("Expected an empty guide scene")
    extents = source.objects["Resting dimensions (wire guide)"].scale
    if any(abs(r * 200 - cm) > .001 for r, cm in zip(extents, (17.8, 7.8, 18.4))):
        raise ValueError("Use the 178 by 78 by 184 mm bronze lamp reference pack")
    for key in ("source_sha256", "images_sha256", "front", "rest", "contact", "scale_basis"):
        metadata[key] = source[key]

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = "Bronze oil lamp"
for key, value in metadata.items():
    scene[key] = value
scene.unit_settings.system = "METRIC"
scene.unit_settings.length_unit = "MILLIMETERS"
scene.unit_settings.scale_length = 1.0
PROP = bpy.data.collections.new("PROP")
scene.collection.children.link(PROP)
CUT = bpy.data.collections.new("Cutters (construction)")
scene.collection.children.link(CUT)


def W(x, y, z, *, crest=False):
    # Map the traced stations to the resting envelope. The cup and foot stay round.
    # Around the hinge, keep a 1:1 scale along X so that its pin and bore stay circular.
    def ramp(d, length=.4):
        if d < -length:
            return 0
        return d if d > length else (d + length)**2 / (4*length)
    profile = x * .80 + .20 * ramp(x - 12.0) - .10775 * ramp(x - 14.16)
    if not crest:
        t = max(0.0, min(1.0, (x - 5.0) / 2.6))
        y *= .8 + .10 * t*t*(3 - 2*t)
    return Vector(((profile - 8.9)*S, y*S, z*S))


def pchip(xs, ys):
    xs, ys = np.array(xs, float), np.array(ys, float)
    h, d = np.diff(xs), np.diff(ys) / np.diff(xs)
    m = np.zeros_like(xs)
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(xs) - 1):
        if d[i-1] * d[i] > 0:
            a, b = 2*h[i] + h[i-1], h[i] + 2*h[i-1]
            m[i] = (a + b) / (a / d[i-1] + b / d[i])

    def f(x):
        x = np.clip(x, xs[0], xs[-1])
        i = np.clip(np.searchsorted(xs, x) - 1, 0, len(h) - 1)
        t = (x - xs[i]) / h[i]
        return ((2*t**3 - 3*t**2 + 1)*ys[i] + (t**3 - 2*t**2 + t)*h[i]*m[i]
                + (3*t**2 - 2*t**3)*ys[i+1] + (t**3 - t**2)*h[i]*m[i+1])
    return f


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t*t*(3 - 2*t)


def smax(a, b, k):
    return 0.5*(a + b + np.sqrt((a - b)**2 + k*k)) - 0.5*k*np.exp(-((a - b)/k)**2)


def make(name, verts, faces, mat, col=PROP, shade=35, origin=None, weld=2e-6):
    me = bpy.data.meshes.new(name)
    o = Vector(origin) if origin is not None else Vector((0, 0, 0))
    me.from_pydata([Vector(v) - o for v in verts], [], faces)
    me.validate()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=weld)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=weld)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bm.calc_volume(signed=True) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for m in (mat if isinstance(mat, (list, tuple)) else [mat]):
        me.materials.append(m)
    me.polygons.foreach_set("use_smooth", [True]*len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(shade))
    ob = bpy.data.objects.new(name, me)
    ob.location = o
    col.objects.link(ob)
    return ob


def loft(rings):
    n = len(rings[0])
    v = [p for r in rings for p in r]
    f = []
    for i in range(len(rings) - 1):
        for j in range(n):
            k = (j + 1) % n
            f.append((i*n+j, i*n+k, (i+1)*n+k, (i+1)*n+j))
    return v, f + [tuple(range(n)), tuple(range((len(rings)-1)*n, len(rings)*n))]


# ------------------------------------------------------------------ materials
def material(name, base, second, patina, metal, rough, red=(.16, .026, .017), red_amt=0.0, green=.5, dusty=0.0, crust=False):
    m = bpy.data.materials.new(name)
    if bpy.app.version < (5, 0, 0):
        m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    N.clear()

    def node(t, **k):
        n = N.new(t)
        for a, b in k.items():
            setattr(n, a, b)
        return n

    def feed(sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            L.new(v, sock)
        elif isinstance(v, tuple):
            sock.default_value = (*v, 1)
        else:
            sock.default_value = v

    out, bs = node("ShaderNodeOutputMaterial"), node("ShaderNodeBsdfPrincipled")
    L.new(bs.outputs[0], out.inputs[0])
    oc = node("ShaderNodeTexCoord")      # object space, so the lid carries its patina when it swings

    def noise(sc, det, rgh=.6, dist=0.0, off=0):
        mp = node("ShaderNodeMapping")
        mp.inputs["Location"].default_value = (off, off*.7, -off)
        n = node("ShaderNodeTexNoise")
        L.new(oc.outputs["Object"], mp.inputs[0])
        L.new(mp.outputs[0], n.inputs["Vector"])
        for k, v in (("Scale", sc), ("Detail", det), ("Roughness", rgh), ("Distortion", dist)):
            n.inputs[k].default_value = v
        return n.outputs[0]

    def ramp(src, a, b):
        r = node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        L.new(src, r.inputs[0])
        r.inputs[1].default_value, r.inputs[2].default_value = a, b
        return r.outputs[0]

    def mix(fac, a, b):
        x = node("ShaderNodeMix", data_type="RGBA")
        feed(x.inputs[0], fac)
        feed(x.inputs[6], a)
        feed(x.inputs[7], b)
        return x.outputs[2]

    def calc(op, a, b):
        x = node("ShaderNodeMath", operation=op)
        feed(x.inputs[0], a)
        feed(x.inputs[1], b)
        return x.outputs[0]

    col = mix(ramp(noise(95, 6, .62), .35, .68), base, second)
    if red_amt:
        big = calc("ADD", calc("MULTIPLY", noise(38, 9, .66, .6, 3), .75), calc("MULTIPLY", noise(210, 5, .7, 0, 1), .25))
        warm = mix(ramp(noise(150, 5, .7, 0, 9), .3, .75), red, tuple(c*.45 for c in red))
        col = mix(ramp(big, .615 - red_amt*.2, .650 - red_amt*.2), col, warm)
    ao = node("ShaderNodeAmbientOcclusion", samples=6)
    ao.inputs["Distance"].default_value = .0035
    cavity_ = ramp(ao.outputs["AO"], .92, .45)
    speck = calc("MULTIPLY", ramp(noise(300, 8, .74, .4, 5), .54, .62), ramp(noise(70, 5, .65, 0, 7), .47, .62))
    held = calc("MULTIPLY", cavity_, ramp(noise(180, 6, .7, 0, 2), .42, .62))
    gfac = calc("MULTIPLY", calc("MAXIMUM", speck, held), green)
    col = mix(gfac, col, patina)
    if dusty:
        col = mix(calc("MULTIPLY", ramp(noise(120, 8, .72, 0, 4), .35, .65), dusty), col, (.27, .235, .17))
    if crust:                            # [OBS] pale green burning crust gathers around the wick hole
        dv = node("ShaderNodeVectorMath", operation="DISTANCE")
        L.new(oc.outputs["Object"], dv.inputs[0])
        dv.inputs[1].default_value = W(WICK_C - .15, 0, 5.9)
        near = calc("MULTIPLY", ramp(dv.outputs["Value"], .0225, .0115), ramp(noise(230, 8, .72, .3, 13), .40, .58))
        near = calc("MULTIPLY", near, .8)
        col = mix(near, col, mix(ramp(noise(400, 5, .7, 0, 14), .4, .6), (.075, .17, .12), (.19, .19, .13)))
        gfac = calc("MAXIMUM", gfac, near)
    L.new(col, bs.inputs["Base Color"])
    L.new(calc("MULTIPLY", calc("SUBTRACT", 1.0, gfac), metal), bs.inputs["Metallic"])
    rg = calc("ADD", calc("ADD", rough - .09, calc("MULTIPLY", noise(120, 6, .65, 0, 6), .2)), calc("MULTIPLY", gfac, .35))
    L.new(rg, bs.inputs["Roughness"])
    bev = node("ShaderNodeBevel", samples=4)
    bev.inputs["Radius"].default_value = .00045
    bump = node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .32
    bump.inputs["Distance"].default_value = .00025
    h = calc("ADD", calc("MULTIPLY", noise(260, 7, .65, 0, 8), .55),
             calc("ADD", calc("MULTIPLY", ramp(noise(420, 4, .6, 0, 11), .28, .42), .35), calc("MULTIPLY", gfac, .5)))
    L.new(h, bump.inputs["Height"])
    L.new(bev.outputs[0], bump.inputs["Normal"])
    L.new(bump.outputs[0], bs.inputs["Normal"])
    m.diffuse_color = (*base, 1)
    return m


GREEN = (.060, .215, .150)
RED = material("Reservoir bronze, cuprite red", (.015, .013, .012), (.040, .030, .026), GREEN, .45, .31, red=(.073, .022, .017), red_amt=.42, green=.45, crust=True)
DARK = material("Crest bronze, grey green", (.042, .049, .047), (.125, .140, .131), GREEN, .45, .43, green=.8)
FOOTM = material("Foot bronze, dark", (.026, .028, .027), (.068, .070, .064), GREEN, .45, .38, red=(.085, .02, .015), red_amt=.12, green=.9)
INNER = material("Interior encrustation", (.055, .045, .033), (.16, .14, .105), GREEN, .1, .75, green=.5, dusty=.55)
LIDIN = material("Lid underside, pale oxide", (.10, .095, .08), (.24, .24, .20), (.09, .30, .20), .2, .62, green=1.0, dusty=.25)

# ------------------------------------------------------------------ reservoir and nozzle
XE = 14.72
zt = pchip([0, 2, 3.9, 4.75, 5.12, 5.83, 6.63, 7.43, 8.22, 8.9, 9.75, 10.73, 11.72, 12.42, 13.21, 13.9, 14.4, 14.65, XE],
           [5.6, 5.75, 5.82, 5.90, 5.86, 5.78, 5.84, 6.05, 6.36, 6.61, 6.78, 6.85, 6.79, 6.66, 6.27, 5.68, 5.05, 4.60, 4.33])  # [OBS], under the lid [EST]
zb = pchip([0, .02, .08, .19, .45, .85, 1.3, 1.85, 2.70, 3.4, 5.0, 6.6, 7.8, 8.57, 9.4, 10.73, 12.1, 12.8, 13.88, 14.47, 14.66, XE],
           [6.46, 6.05, 5.62, 5.20, 4.66, 4.02, 3.60, 3.28, 3.08, 2.95, 2.76, 2.49, 2.22, 1.96, 1.76, 1.64, 1.70, 1.90, 2.55, 3.29, 3.90, 4.33])  # [OBS]
bw = pchip([0, 4.47, 5.36, 6.62, 7.9, 9.15, 10.13, 10.9, 11.75, 13.05, 13.93, 14.42, 14.65, XE],
           [1.66, 1.68, 1.72, 2.10, 2.85, 3.43, 3.68, 3.75, 3.64, 2.95, 2.02, 1.18, .50, 0])  # [OBS] Top
PW = 2.12


def rim_z(x, y):
    return 6.48 - .066*x - .095*y - .12*(y/RIM_R)**2     # [OBS] heel lower than tip, sides dip, leans toward the Back side


def middle(x):
    return zb(x) + (zt(x) - zb(x))*(.5 + .02*smooth(7.8, 10.7, x))


def body_half(x, z):
    t, b, m = zt(x), zb(x), middle(x)
    d = np.where(z > m, (z - m)/max(t - m, 1e-6), (m - z)/max(m - b, 1e-6))
    return bw(x)*np.clip(1 - np.clip(d, 0, 1)**PW, 0, 1)**(1/PW)


N1, N2 = 46, 22


def section(x):
    """Half outline: bottom centre up to the lip corner, then across the lip to the centre."""
    cup = x < RIM_C + RIM_R - .012
    b = float(zb(x))
    if cup:
        c = max(math.sqrt(max(RIM_R**2 - (x - RIM_C)**2, 0)), .02)
        top = float(rim_z(x, 0))
        z = b + (top - b)*(1 - np.cos(np.linspace(0, math.pi/2, 200)))
        d = (top - z)/(top - b)
        cw = c*np.clip(1 - d*d, 0, 1)**.66
        nw = body_half(x, z)*smooth(.6, 3.6, x)
        y = np.maximum(np.where(nw > 1e-6, smax(cw, nw, .22), cw), 0)
        y[0], y[-1] = 0, c
    else:
        top, m = float(zt(x)), float(middle(x))
        a = np.linspace(-math.pi/2, math.pi/2, 401)
        y = float(bw(x))*np.abs(np.cos(a))**(2/PW)
        z = m + np.sign(np.sin(a))*np.abs(np.sin(a))**(2/PW)*np.where(a > 0, top - m, m - b)
        lim = min(.03 + 1.2*float(smooth(4.7, 8.8, x)), .42*float(bw(x)))
        crown = (y[a > 0][::-1], z[a > 0][::-1])
        keep = ~((a > 0) & (y < lim))
        y, z = y[keep], z[keep]
    run = np.r_[0, np.cumsum(np.hypot(np.diff(y), np.diff(z)))]
    q = np.linspace(0, run[-1], N1)
    lo = np.c_[np.interp(q, run, y), np.interp(q, run, z)]
    yy = lo[-1, 0]*np.cos(np.linspace(0, math.pi/2, N2 + 1))[1:]
    hi = np.c_[yy, np.zeros(N2) if cup else np.interp(yy, *crown)]
    return np.r_[lo, hi], cup


def lip_surface(x, y):
    rho = math.hypot(x - RIM_C, y)/RIM_R
    return rim_z(x, y) - .42*float(np.clip((.955 - rho)/.55, 0, 1))**1.15   # [OBS] dished lip, depth [EST]


stations = np.unique(np.r_[RIM_C*(1 - np.cos(np.linspace(.05, math.pi/2, 22))),
                           RIM_C + 2.36*np.sin(np.linspace(0, math.pi/2 - .02, 26)),
                           np.linspace(4.78, 12.9, 62), 12.9 + (XE - 12.9)*np.sin(np.linspace(0, math.pi/2 - .05, 22))])
rings = []
for x in stations:
    h, cup = section(x)
    r = []
    for sgn, idx in ((1, range(0, N1 + N2)), (-1, range(N1 + N2 - 2, 0, -1))):
        for i in idx:
            y, z = sgn*h[i, 0], h[i, 1]
            if cup:
                z = lip_surface(x, y) if i >= N1 else z + (rim_z(x, y) - rim_z(x, 0))*(i/(N1 - 1))**3
            r.append(W(x, y, z))
    rings.append(r)
body = make("Reservoir and nozzle", *loft(rings), [RED, INNER])

# hollow interior: an offset loft that the wick hole and the filling hole both open into
rings = []
for x in np.r_[1.25 + 1.6*(1 - np.cos(np.linspace(.12, math.pi/2, 9))), np.linspace(3.1, 13.3, 40),
               13.3 + .95*np.sin(np.linspace(.1, math.pi/2 - .1, 10))]:
    e = math.sqrt(max(1 - max((x - 13.3)/.95, 0)**2, 0))*math.sqrt(max(1 - max((2.85 - x)/1.62, 0)**2, 0))
    q = x + .12*float(smooth(11.7, 13.3, x))                # lean on a slightly later station so the end wall keeps its thickness
    t, b, w = zt(q) - WALL - .1*(q < 5), zb(q) + WALL, bw(q) - WALL
    m, h, w = (t + b)/2, (t - b)/2*e, w*e
    rings.append([W(x, w*math.cos(a), m + h*math.sin(a)) for a in np.linspace(0, 2*math.pi, 64, endpoint=False) + .031])   # offset keeps cutter vertices off the seam
cavity = make("Cut interior", *loft(rings), INNER, CUT)


def tube(name, cx, r0, r1, z0, z1, wob=0, n=72):
    out = []
    for z, r in ((z0, r0), (z1, r1)):
        row = []
        for a in np.linspace(0, 2*math.pi, n, endpoint=False) + .029:
            q = r*(1 + wob*(math.sin(3*a + 1) + .7*math.sin(5*a)))
            row.append(W(cx + q*math.cos(a), q*math.sin(a), z))
        out.append(row)
    return make(name, *loft(out), INNER, CUT)


wick = tube("Cut wick hole", WICK_C, .96, 1.02, 4.5, 6.9, .022)        # [OBS] slightly ragged edge
fill = tube("Cut filling hole", HOLE_C, 1.44, 1.52, 5.4, 7.4)
corner = [math.pi/4 + i*math.pi/2 + .12 for i in range(4)]
socket = make("Cut square socket", *loft([[W(FOOT_X, 0, z) + Vector((math.cos(t), math.sin(t), 0))*(r*S*.85) for t in corner]
                                          for r, z in ((.66, -.2), (.50, 4.7))]), INNER, CUT)   # [OBS] squarish, size and depth [EST]


def cut(ob, *cutters):
    for c in cutters:
        m = ob.modifiers.new(c.name, "BOOLEAN")
        m.operation, m.solver, m.object, m.material_mode = "DIFFERENCE", "EXACT", c, "TRANSFER"


cut(body, cavity, wick, fill, socket)


def soft(points, n=6):
    P = np.array([points[0]] + list(points) + [points[-1]], float)
    out = []
    for i in range(1, len(P) - 2):
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(tuple(.5*(2*P[i] + (P[i+1]-P[i-1])*t + (2*P[i-1]-5*P[i]+4*P[i+1]-P[i+2])*t*t
                                 + (3*P[i]-P[i-1]-3*P[i+1]+P[i+2])*t**3)))
    return out + [tuple(P[-1])]


def lathe(name, prof, mat, n=128):
    return make(name, *loft([[W(FOOT_X, 0, z) + Vector((math.cos(2*math.pi*i/n), math.sin(2*math.pi*i/n), 0))*(r*S*.85) for i in range(n)]
                             for r, z in prof]), mat, shade=50)


prof = soft([(.02, 1.52), (.7, 1.49), (1.3, 1.40), (1.9, 1.1), (2.3, .6), (2.58, .12), (2.70, .012), (2.86, 0), (2.97, .06),
             (3.01, .2), (2.98, .36), (2.88, .46), (2.90, .56), (2.88, .70), (2.76, .80), (2.68, .84), (2.52, 1.02), (2.34, 1.3),
             (2.22, 1.6), (2.13, 1.86), (2.08, 2.12), (1.6, 2.13), (.02, 2.13)])
foot = lathe("Foot", [(max(r, .02), max(z, 0)) for r, z in prof], [FOOTM, INNER])      # [OBS] outside, inside depth [EST]
for p in foot.data.polygons:
    c = p.center
    r = math.hypot(c.x - W(FOOT_X, 0, 0).x, c.y)/(S*.85)
    if r < 2.7 and c.z/S <= np.interp(r, [0, 1.3, 1.9, 2.3, 2.58, 2.74], [1.52, 1.40, 1.1, .6, .12, 0]) + .03:
        p.material_index = 1
cut(foot, socket)
post = lathe("Socket post inside reservoir", soft([(.02, 1.7), (.80, 1.7), (.74, 2.6), (.60, 4.0), (.53, 5.2), (.46, 5.52),
                                                   (.28, 5.66), (.02, 5.70)], 4), INNER, 40)     # [OBS] seen through the hole, height [EST]
cut(post, socket)


# ------------------------------------------------------------------ plates
def smooth_poly(pts, n=4):
    P = np.array(pts, float)
    k, out = len(P), []
    for i in range(k):
        a, b, c, d = P[i-1], P[i], P[(i+1) % k], P[(i+2) % k]
        q = np.linalg.norm(c - b)
        m0 = (c - a)/(q + np.linalg.norm(b - a))*q*.85
        m1 = (d - b)/(np.linalg.norm(d - c) + q)*q*.85
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append((2*t**3-3*t*t+1)*b + (t**3-2*t*t+t)*m0 + (3*t*t-2*t**3)*c + (t**3-t*t)*m1)
    return out


def plate(loops, half, bevel, res=2):
    """Filled outline with holes, bevelled inwards. Outline in XY, thickness in Z, centimetres."""
    cu = bpy.data.curves.new("tmp", "CURVE")
    cu.dimensions, cu.fill_mode = "2D", "BOTH"
    cu.extrude, cu.bevel_depth, cu.offset, cu.bevel_resolution = half - bevel, bevel, -bevel, res
    for lp in loops:
        s = cu.splines.new("POLY")
        s.points.add(len(lp) - 1)
        s.use_cyclic_u = True
        for p, q in zip(s.points, lp):
            p.co = (q[0], q[1], 0, 1)
    ob = bpy.data.objects.new("tmp", cu)
    scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bm = bmesh.new()
    bm.from_mesh(me)
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    bpy.data.meshes.remove(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    return bm


def finish(bm, name, fn, mat, shade=40, origin=None):
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.verts.index_update()
    v = [fn(*p.co) for p in bm.verts]
    f = [tuple(q.index for q in p.verts) for p in bm.faces]
    bm.free()
    return make(name, v, f, mat, shade=shade, origin=origin, weld=2e-5)


# crest: spine in the side plane, outline in Feature photograph pixels (2000 px copy)
spine = np.array([(14.75, 7.20), (14.98, 8.0), (15.73, 10.0), (16.47, 12.0), (17.28, 13.5), (18.13, 14.65), (18.83, 15.5)])  # [OBS]
sl = np.r_[0, np.cumsum(np.hypot(*np.diff(spine, axis=0).T))]
fx, fz = pchip(sl, spine[:, 0]), pchip(sl, spine[:, 1])
PXCM = 2*510/(CREST_DEPTH + .00876)   # allow for the bevel on the measured silhouette


def fp(u, w):
    return -(u - 738)/PXCM, .38 + (1776 - w)/(1776 - 590)*(sl[-1] - .32)


def bend(y, s, d):
    s2 = min(max(s, 0), sl[-1])
    a, b = max(s2 - .02, 0), min(s2 + .02, sl[-1])
    tx, tz = fx(b) - fx(a), fz(b) - fz(a)
    q = math.hypot(tx, tz)
    tx, tz = tx/q, tz/q
    return W(fx(s2) + tx*(s - s2) - tz*d, y, fz(s2) + tz*(s - s2) + tx*d, crest=True)


def bent(loops, half, bevel, name, shift=0):
    bm = plate([smooth_poly([fp(*p) for p in lp]) for lp in loops], half, bevel)
    for s in np.arange(-.3, 9.5, .22):
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, s, 0), plane_no=(0, 1, 0), dist=1e-5)
    return finish(bm, name, lambda y, s, d: bend(y, s, d + shift), DARK, 30)


frame_px = [
    (735, 575), (660, 585), (600, 680), (540, 785), (480, 880), (420, 975), (370, 1065), (320, 1155), (280, 1250), (247, 1345),
    (230, 1440), (232, 1520), (252, 1600), (300, 1680), (355, 1725), (420, 1755), (500, 1770), (600, 1776), (650, 1772), (655, 1690),
    (640, 1600), (600, 1605), (565, 1635), (510, 1655), (450, 1648), (400, 1620), (357, 1560), (339, 1500), (345, 1420), (378, 1320),
    (420, 1235), (460, 1165), (500, 1105), (540, 1020), (580, 945), (622, 878), (662, 805), (700, 715), (735, 652), (780, 730),
    (820, 810), (862, 890), (908, 970), (950, 1045), (1000, 1130), (1040, 1210), (1080, 1295), (1108, 1380), (1115, 1470), (1095, 1550),
    (1040, 1610), (980, 1648), (930, 1658), (880, 1635), (840, 1600), (815, 1690), (820, 1768), (865, 1770), (980, 1770), (1050, 1750),
    (1130, 1710), (1190, 1650), (1230, 1580), (1247, 1500), (1245, 1420), (1226, 1310), (1190, 1210), (1140, 1115), (1095, 1035),
    (1040, 945), (985, 855), (930, 760), (880, 670), (820, 585)]      # [OBS]
cross_px = [
    (625, 838), (657, 818), (690, 855), (735, 872), (780, 862), (822, 828), (856, 848), (868, 880), (848, 893), (825, 960), (808, 1030),
    (801, 1092), (860, 1088), (920, 1065), (975, 1038), (1010, 1060), (1012, 1108), (985, 1117), (951, 1150), (948, 1200), (965, 1272),
    (920, 1255), (860, 1225), (812, 1212), (805, 1300), (805, 1385), (830, 1378), (858, 1378), (888, 1390), (902, 1413), (940, 1425),
    (973, 1448), (980, 1468), (965, 1482), (930, 1479), (895, 1479), (870, 1500), (853, 1540), (848, 1590), (866, 1640), (868, 1720),
    (862, 1800), (735, 1810), (604, 1800), (598, 1720), (600, 1640), (612, 1590), (606, 1545), (590, 1507), (560, 1492), (520, 1497),
    (497, 1485), (501, 1465), (530, 1450), (560, 1446), (574, 1420), (592, 1396), (630, 1386), (671, 1386), (676, 1300), (685, 1214),
    (640, 1220), (580, 1245), (518, 1268), (500, 1252), (524, 1200), (529, 1150), (510, 1110), (480, 1105), (492, 1045), (535, 1028),
    (570, 1065), (620, 1085), (681, 1092), (684, 1030), (676, 960), (655, 900), (625, 875)]  # [OBS]
slot_px = [(690, 1582), (763, 1576), (771, 1605), (765, 1660), (756, 1722), (692, 1720), (684, 1690), (697, 1640)]


def dot(u, w, r, n=10):
    return [(u + r*math.cos(2*math.pi*i/n), w + r*math.sin(2*math.pi*i/n)) for i in range(n)]


bent([frame_px], .29, .12, "Crest frame")
bent([cross_px, slot_px, dot(637, 1458, 11), dot(838, 1449, 10)], .20, .05, "Cross and two birds", .02)
# Eyes: raised borders beside each cut circle. The bird at photo left is more worn [OBS]
v, f = [], []
for (u, w), radii, amp in (((637, 1458), (.17, .27), .022), ((838, 1449), (.12, .21, .30), .034)):
    y0, s0 = fp(u, w)
    for R in radii:
        b, A, B = len(v), 36, 8
        for i in range(A):
            a = 2*math.pi*i/A
            for j in range(B):
                t = 2*math.pi*j/B
                q = R + .026*math.cos(t)
                v.append(bend(y0 + q*math.cos(a), s0 + q*math.sin(a), .215 + amp*math.sin(t)))
                f.append((b+i*B+j, b+((i+1) % A)*B+j, b+((i+1) % A)*B+(j+1) % B, b+i*B+(j+1) % B))
make("Incised bird eyes", v, f, DARK, shade=60)

# finial: flat at the back as in Front and Back
tip, base = np.array([20.53, 18.02]), np.array([18.73, 15.36])
FL = np.linalg.norm(tip - base)
ax = (tip - base)/FL
nrm = np.array([-ax[1], ax[0]])
prof = soft([(.02, 0), (.62, 0), (.80, .10), (.83, .24), (.74, .36), (.74, .41), (.83, .50), (.82, .62), (.62, .74), (.55, .80), (.58, .95),
             (.64, 1.22), (.645, 1.45), (.57, 1.75), (.42, 2.02), (.28, 2.17), (.28, 2.23), (.37, 2.32), (.36, 2.43), (.28, 2.52),
             (.29, 2.60), (.34, 2.74), (.37, 2.92), (.345, 3.07), (.24, 3.17), (.02, 3.19)], 4)   # [OBS] Feature
rings = []
for r, s in prof:
    row = []
    for i in range(48):
        a = 2*math.pi*i/48
        d, lim = max(r, .02)*math.cos(a), .30 if s < 2.2 else .27
        if d < -lim:
            d = -lim + .02*math.tanh((d + lim)/.02)
        p = base + ax*s*FL/3.19 + nrm*d
        row.append(W(p[0], max(r, .02)*math.sin(a), p[1], crest=True))
    rings.append(row)
finial = make("Finial", *loft(rings), DARK, shade=50)


# ------------------------------------------------------------------ fixed hinge, brace and ring
def side(name, poly, y0, y1, bevel, mat=DARK, curved=True, origin=None, holes=()):
    bm = plate([smooth_poly(poly) if curved else poly, *holes], (y1 - y0)/2, bevel)
    return finish(bm, name, lambda a, b, d: W(a, (y0 + y1)/2 + d, b), mat, origin=origin)


cheek = [(12.47, 7.12), (12.56, 7.70), (12.81, 8.03), (13.33, 8.18), (13.93, 8.08), (14.48, 7.78), (15.13, 7.25), (14.97, 6.2),
         (14.77, 4.7), (14.23, 4.6), (13.43, 5.3), (12.73, 6.2)]                              # [OBS] Front and Back
side("Hinge cheek, front", cheek, -.95, -.36, .10)
side("Hinge cheek, back", cheek, .36, 1.0, .10)
side("Hinge web", [(13.77, 7.95), (14.45, 7.70), (15.06, 7.2), (14.90, 6.2), (14.73, 4.8), (14.23, 4.7), (13.80, 5.5), (13.74, 7.0)], -.42, .42, .03)
make("Hinge pin", *loft([[W(PIN[0] + .15*math.cos(2*math.pi*i/32), y, PIN[1] + .15*math.sin(2*math.pi*i/32)) for i in range(32)]
                         for y in (-.97, 1.02)]), RED)
side("Rear brace", [(17.53, 6.98), (17.46, 8.4), (17.41, 9.7), (17.33, 12.1), (17.15, 12.34), (16.66, 12.25), (16.27, 11.2), (16.52, 10.65),
                    (16.74, 10.0), (16.81, 9.72), (16.82, 9.55), (16.86, 8.4), (16.88, 7.35), (16.99, 6.98)], -.30, .30, .11)
v, f, A, B = [], [], 96, 20
for i in range(A):
    a = 2*math.pi*i/A
    ca, sa = math.cos(a), math.sin(a)
    rr, q = .30 + .05*abs(sa), math.hypot(ca/1.225, sa/1.46)
    nx, nz = ca/1.225/q, sa/1.46/q
    for j in range(B):
        t = 2*math.pi*j/B
        v.append(W(16.19 + 1.225*ca + nx*rr*math.cos(t), .29*math.sin(t), 5.60 + 1.46*sa + nz*rr*math.cos(t)))
        f.append((i*B+j, ((i+1) % A)*B+j, ((i+1) % A)*B+(j+1) % B, i*B+(j+1) % B))
make("Finger ring", v, f, DARK, shade=60)                # [OBS] oval, not a true circle

# ------------------------------------------------------------------ moving assembly, every origin on the hinge axis
pivot = W(PIN[0], 0, PIN[1])
control = bpy.data.objects.new("LID_CONTROL", None)
control.empty_display_type, control.empty_display_size = "CIRCLE", .022     # circle lies in local XZ, normal is the hinge axis
control.location, control.show_in_front, control.show_name = pivot, True, True
PROP.objects.link(control)

LC, LA, LB, LH = 10.68, 1.80, 1.85, 1.17                 # [OBS] centre, half length, half width, rise
hx, NR, NP, NS = LC + LA*.93, 25, 451, 30                # ribs fan from hx


def seat(x, y):                                          # lid rim follows the shoulder of the reservoir
    shoulder = float(middle(x))
    top = float(zt(x))
    curve = (1 - (abs(y) / float(bw(x)))**PW)**(1/PW)
    return shoulder + (top - shoulder)*curve + .012


def lid_pt(phi, s, under):
    dx, dy = -math.cos(phi), math.sin(phi)
    a, b, c = (dx/LA)**2 + (dy/LB)**2, 2*(hx - LC)*dx/LA**2, ((hx - LC)/LA)**2 - 1
    k = s*(-b + math.sqrt(b*b - 4*a*c))/(2*a)
    x, y = hx + dx*k, dy*k
    if under:                                            # shrink about the lid centre so the rim keeps its thickness
        x, y = LC + (x - LC)*.93, y*.93
        q = min(((x - LC)/LA)**2 + (y/LB)**2, 1)
        return x, y, seat(x, y) + .02 + .72*max(1 - q/.8649, 0)**.62
    q = min(((x - LC)/LA)**2 + (y/LB)**2, 1)
    ribs = (2*abs(math.cos(phi*NR))**.75 - 1)*float(smooth(.06, .35, s))*(1 - .7*float(smooth(.93, 1, s)))
    e = 1 + .006*ribs*float(smooth(.8, 1, s))
    return LC + (x - LC)*e, y*e, seat(x, y) + .15 + (LH - .15)*(1 - q)**.62 + .045*ribs*(1 - .35*s)


phis = np.linspace(-math.pi/2*1.12, math.pi/2*1.12, NP)
ss = np.sin(np.linspace(0, math.pi/2, NS))
v = [W(*lid_pt(p, s, u)) for u in (0, 1) for p in phis for s in ss]


def g(u, i, j):
    return u*NP*NS + i*NS + j


f = [(g(u, i, j), g(u, i+1, j), g(u, i+1, j+1), g(u, i, j+1)) for u in (0, 1) for i in range(NP - 1) for j in range(NS - 1)]
f += [(g(0, i, NS-1), g(0, i+1, NS-1), g(1, i+1, NS-1), g(1, i, NS-1)) for i in range(NP - 1)]
f += [(g(0, i, j), g(0, i, j+1), g(1, i, j+1), g(1, i, j)) for i in (0, NP - 1) for j in range(NS - 1)]
lid = make("Shell lid", v, f, [DARK, LIDIN], shade=60, origin=pivot)
for p in lid.data.polygons:
    if p.normal.z < -.25:
        p.material_index = 1
kn = [(PIN[0] + (.55 + .018*math.cos(14*a))*math.cos(a), PIN[1] + (.50 + .018*math.cos(14*a))*math.sin(a)) for a in np.linspace(-2.2, 2.55, 64)]
knuckle = side("Lid knuckle", kn + [(12.35, 7.62), (11.98, 7.52), (11.90, 7.10), (12.28, 7.02)], -.30, .30, .05, curved=False, origin=pivot,
               holes=[[(PIN[0] + .22*math.cos(2*math.pi*i/32), PIN[1] + .22*math.sin(2*math.pi*i/32)) for i in range(32)]])  # .17 bore after bevel, pin .15
stop = side("Lid stop under hinge", [(12.04, 7.12), (12.42, 7.12), (12.40, 6.80), (12.36, 6.60), (12.25, 6.53), (12.12, 6.60), (12.06, 6.80)],
            -.26, .26, .12, DARK, origin=pivot)          # [OBS] stub beneath the knuckle, outline [EST]
MOVING = [lid, knuckle, stop]
for o in MOVING:
    o.parent, o.location = control, (0, 0, 0)
    o.lock_location = o.lock_rotation = o.lock_scale = (True,)*3
control.rotation_mode = "XYZ"
for fr, ang in ((1, 0), (OPEN_FRAME, OPEN_DEG)):
    control.rotation_euler = (0, math.radians(ang), 0)
    control.keyframe_insert("rotation_euler", index=1, frame=fr)
act = control.animation_data.action
act.name = "Lid shut to raised"
for layer in act.layers:
    for strip in layer.strips:
        for bag in strip.channelbags:
            for cu in bag.fcurves:
                for k in cu.keyframe_points:
                    k.interpolation = "LINEAR"
control.lock_location, control.lock_scale, control.lock_rotation = (True,)*3, (True,)*3, (True, False, True)
lim = control.constraints.new("LIMIT_ROTATION")
lim.name, lim.owner_space, lim.use_transform_limit = "Hinge travel", "LOCAL", True
lim.use_limit_x = lim.use_limit_y = lim.use_limit_z = True
lim.min_y, lim.max_y = 0, math.radians(OPEN_DEG)
control["use"] = "Select and rotate about local Y (R Y Y) from 0 shut to 95 raised. Scrubbing the timeline replays the keyed swing."

# ------------------------------------------------------------------ settle the published height exactly
bpy.context.view_layer.update()
top = max((finial.matrix_world @ p.co).z for p in finial.data.vertices)
dz = HEIGHT*S - top
print(f"finial trim {dz*1000:+.2f} mm")
assert abs(dz) < .003, "finial is off by more than 3 mm: fix its profile"
for p in finial.data.vertices:                            # slide along its own axis, then bake so its origin stays at world zero
    p.co += Vector((ax[0]*dz/ax[1], 0, dz))

# Parenting the control makes the limit operate in the lamp's coordinate system.
# The construction meshes follow the same root when an artist repositions the prop.
root = bpy.data.objects.new("LAMP_ROOT", None)
root.empty_display_type, root.empty_display_size = "PLAIN_AXES", .014
PROP.objects.link(root)
for o in [*PROP.objects, *CUT.objects]:
    if o != root and o.parent is None:
        o.parent = root
for o in CUT.objects:
    o.hide_render, o.display_type = True, "WIRE"
CUT.hide_render = True
bpy.context.view_layer.layer_collection.children[CUT.name].hide_viewport = True
scene.frame_start, scene.frame_end = 1, OPEN_FRAME
scene.frame_set(1)
scene["model_basis"] = ("The Met 47.100.43. The blueprint sets the complete 178 × 78 × 184 mm envelope. "
                        "Hinge position, travel, interior and socket depth are interpretations.")
scene.render.engine = "CYCLES"
scene.cycles.samples = 24
scene.cycles.use_denoising = True
scene.render.resolution_x = scene.render.resolution_y = 1024
scene.render.resolution_percentage = 100
scene.render.filepath = "//renders/lamp-"
scene.timeline_markers.new("Closed", frame=1)
scene.timeline_markers.new("Open", frame=OPEN_FRAME)
bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection.children[PROP.name]
bpy.context.view_layer.objects.active = control
control.select_set(True)

# A separate studio lets the saved example render on its own. The CLI review uses its own lights.
studio = bpy.data.collections.new("Studio")
scene.collection.children.link(studio)
center = Vector((0, 0, .092))
camera = bpy.data.objects.new("Lamp camera", bpy.data.cameras.new("Lamp camera"))
studio.objects.link(camera)
camera.data.type = "ORTHO"
camera.data.ortho_scale = .239
camera.data.clip_start = .001
camera.rotation_mode = "QUATERNION"
camera.rotation_quaternion = Quaternion((0, 0, 1), math.radians(-29)) @ Quaternion((1, 0, 0), math.radians(70))
camera.location = center + camera.rotation_quaternion @ Vector((0, 0, .65))
scene.camera = camera
scene.world = bpy.data.worlds.new("Soft neutral world")
scene.world.color = (.34, .34, .35)
for label, offset, power, width, tint in (
        ("Key", (-.36, -.46, .54), 8.5, .43, (1, .91, .79)),
        ("Fill", (.42, -.17, .24), 3.0, .41, (.78, .88, 1)),
        ("Rim", (.09, .37, .43), 6.0, .28, (1, .95, .84))):
    data = bpy.data.lights.new(label, "AREA")
    data.energy, data.size, data.color = power, width, tint
    lamp = bpy.data.objects.new(label, data)
    studio.objects.link(lamp)
    lamp.location = center + Vector(offset)
    lamp.rotation_euler = (center - lamp.location).to_track_quat("-Z", "Y").to_euler()
bpy.context.view_layer.layer_collection.children[studio.name].hide_viewport = True
for area in bpy.context.screen.areas if bpy.context.screen else ():
    if area.type == "VIEW_3D":
        space = area.spaces.active
        space.clip_start = .0001
        space.overlay.show_floor = False
        space.overlay.show_axis_x = space.overlay.show_axis_y = False
        space.shading.color_type = "MATERIAL"
        space.shading.show_cavity = True
        region = space.region_3d
        region.view_location, region.view_distance = center, .325
        region.view_rotation, region.view_perspective = camera.rotation_quaternion, "ORTHO"

# Keep the user's local file browser directory out of the shared master.
for screen in bpy.data.screens:
    for area in screen.areas:
        for space in area.spaces:
            if space.type == "FILE_BROWSER" and space.params:
                space.params.directory = b"/" * len(space.params.directory)
                space.params.directory = b"//"

output.parent.mkdir(exist_ok=True, parents=True)
bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True, relative_remap=False, copy=True)
print("Saved", output)
