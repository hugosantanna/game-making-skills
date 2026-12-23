"""Edda Vale built from her photo pack: registered head, tailored clothes, coiled hair. Blender CLI.

figure.py holds the body and garments, portrait.py the head, eyes and hands, face.json the solved
photo cameras and landmarks. This file bakes the photographs and hands everything to build.py.
"""
import os
from pathlib import Path
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [os.getenv("CHARACTER_SCRIPTS", str(HERE.parents[1]/"skills/create-3d-character/scripts")), str(HERE)]
import curls
import figure
import portrait
from anatomy import Anatomy
from figure import FACE, HEAD, S, soft
from meshwork import Part, join, normals, spline, subdivide, triangles
from project import Camera, Scene, bake, blur, fill, relief, sample, surface

HAIRLINE = np.array([(0, 1.617), (22, 1.616), (36, 1.605), (46, 1.588), (57, 1.565), (66, 1.536), (74, 1.533), (84, 1.553),
                     (104, 1.558), (116, 1.529), (128, 1.506), (145, 1.477), (165, 1.468), (180, 1.466)])
LUMA = np.array([.30, .59, .11])


def hairline(lon):
    a = np.abs((np.asarray(lon)+180) % 360-180)
    return np.interp(a, HAIRLINE[:, 0], HAIRLINE[:, 1])+.0018*np.sin(np.asarray(lon)*.35)


def silver(p):
    """Grey at her right temple, thinning out behind and above."""
    d = np.linalg.norm((p-[-.082, -.112, 1.588])/[.036, .042, .042], axis=1)
    return .74*(1-soft(d, .55, 1.25))


def subject(image, ramp=3):
    """Soft mask of the person against the studio backdrop."""
    ref = (image[:, 6:30].mean(1)+image[:, -30:-6].mean(1))/2
    ref = np.where(np.ptp(np.stack([image[:, 6:30].mean(1), image[:, -30:-6].mean(1)]), 0).max(1, keepdims=True) < .1, ref,
                   np.median(image[:60, 6:30].reshape(-1, 3), 0))
    m = (np.abs(image-ref[:, None]).max(2) > .072).astype(np.float32)
    m = blur(m, 2) > .5
    return soft(blur(m.astype(np.float32), ramp), .62, .98)


SNAPS = {   # photographed snaps, painted out because the model has real ones
    "body-front": ((541, 389), (542, 477), (542, 566), (543, 664), (430, 621), (646, 621)),
    "body-three-quarter-right": ((597, 396), (610, 483), (610, 569), (613, 665), (511, 624), (666, 622)),
    "body-three-quarter-left": ((484, 406), (471, 492), (469, 577), (470, 671), (403, 628), (574, 631)),
    "body-profile-right": ((612, 388), (637, 477), (640, 566), (643, 662), (593, 622)),
    "body-profile-left": ((446, 383), (426, 474), (420, 558), (416, 656), (468, 615))}


def unsnap(image, spots):
    for u, v in spots:
        a, b = slice(v-24, v+24), slice(u-24, u+24)
        yy, xx = np.mgrid[-24:24, -24:24]+.5
        known = np.hypot(xx, yy) > 10.5
        tile = image[a, b].copy()
        image[a, b] = np.where(known[..., None], tile, fill(tile, known))
    return image


def shades(image, close=True):
    c = blur(image, 3)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    return dict(coat=soft(r-b, .09, .15)*soft(g/np.maximum(r, .01), *((.70, .73) if close else (.60, .64))),
                scarf=soft(b/np.maximum(r, .01), 1.12, 1.35)*soft(.40-c.max(2), 0, .08),
                leather=1-soft(c.min(2), .34, .46),
                navy=soft(.36-c.max(2), 0, .05)*soft(b-r, -.02, .015),
                skin=soft(r-b, .12, .2)*(1-soft(g/np.maximum(r, .01), .69, .73)))


def photographs(pack, load):
    head, body = {}, {}
    pivot = [0, 0, FACE["eye_level"]]
    for name, view in FACE["views"].items():
        image = load(pack/"images"/(name+".png"))
        cam = Camera(view["camera"], pivot, HEAD)
        head[name] = (image, cam, subject(image), shades(image))
    for name, values in FACE["body"].items():
        image = unsnap(load(pack/"images"/(name+".png")), SNAPS.get(name, ()))
        body[name] = (image, Camera(values, [0, 0, figure.pz(724)]), subject(image, 2), shades(image, False))
    return head, body


def luma(c):
    return c @ LUMA


def detail(colour, fine, coarse):
    g = luma(colour).astype(np.float32)
    return blur(g, fine)-blur(g, coarse) if fine else g-blur(g, coarse)


def hand_texture(flat, info, image, size):
    """Photo on the back of the hand, a drawn palm on the other side."""
    joints = info["joints"]
    pts, pix = [], []
    for n, row in portrait.HAND_PHOTO.items():
        pts += list(joints[n])
        pix += list(row)
    wrist = flat.v[np.abs(flat.v[:, 2]-.004) < .004]
    pts += [np.array([0, wrist[:, 1].max(), .004]), np.array([0, wrist[:, 1].min(), .004]),
            np.array([0, wrist[:, 1].max()-.002, .045]), np.array([0, wrist[:, 1].min()+.002, .045])]
    pix += list(portrait.WRIST_PHOTO)
    q = np.array(pts)[:, 1:]
    hit, pos, nor = surface(flat, (size, size))
    fold = np.array(pix, float)
    px = np.concatenate([spline(q, fold, pos[i:i+60000, 1:], relax=.001) for i in range(0, len(pos), 60000)])
    # Finger flanks see the edge of the photo finger, never the backdrop
    mask = subject(image, 3)
    inside = sample(mask, px)
    back = soft(-nor[:, 0], -.35, .30)
    known = inside > .6
    dorsal = np.zeros((size, size, 3), np.float32)
    ok = np.zeros((size, size), bool)
    dorsal[hit] = sample(image, px)
    ok[hit] = known & (back > .25)
    dorsal = fill(dorsal, ok)
    y, z = pos[:, 1], pos[:, 2]
    rng = np.random.default_rng(6)
    tone = np.array([.735, .500, .385])*np.ones((len(pos), 1))
    tips = np.min([np.linalg.norm(pos-joints[n][3], axis=1) for n in joints], axis=0)
    tone += np.array([.05, -.03, -.02])*np.exp(-(tips/.016)**2)[:, None]
    heel = np.exp(-((y+.028)/.016)**2-((z+.035)/.028)**2)+np.exp(-((y-.026)/.015)**2-((z+.045)/.03)**2)
    tone += np.array([.035, -.012, -.010])*heel[:, None]
    dark = np.zeros(len(pos))

    def crease(points, width, strength):
        t = np.linspace(0, 1, 60)
        line = figure.curve(np.array(points, float)/1000, t)
        d = np.min(np.hypot(y[:, None]-line[None, :, 0], z[:, None]-line[None, :, 1]), axis=1)
        return strength*np.exp(-(d/width)**2)
    palm = z > -.115
    idx = np.nonzero(palm & (back < .8))[0]
    ys, zs = y, z
    y, z = ys[idx], zs[idx]
    d = np.zeros(len(idx))
    for p, w, k in (([(-27, -72), (-14, -66), (-4, -46), (-6, -22), (-12, -8)], .0008, .34),
                    ([(-28, -74), (-10, -66), (10, -58), (27, -52)], .0008, .30),
                    ([(-13, -86), (0, -78), (16, -74), (36, -72)], .0008, .30),
                    ([(-20, 1), (0, 3), (20, 1)], .0008, .22), ([(4, -60), (6, -40), (4, -18)], .0007, .10)):
        d += crease(p, w, k)
    dark[idx] = d
    y, z = ys, zs
    for n in joints:
        for k in (0, 1, 2):
            a, b = joints[n][k], joints[n][k+1]
            ax = (b-a)/np.linalg.norm(b-a)
            along = (pos-a) @ ax
            off = np.linalg.norm(pos-a-along[:, None]*ax, axis=1)
            at = .004 if k else (.018 if n != "Thumb" else .006)
            dark += (.24*np.exp(-((along-at)/.0008)**2)+.14*np.exp(-((along-at-.0026)/.0008)**2))*(off < .014)
    noise = np.zeros((size, size), np.float32)
    noise[:] = blur(rng.normal(size=(size, size)), 1)*.10+blur(rng.normal(size=(size, size)), 6)*.45
    tone = tone*(1-dark*.75)[:, None]*(1+noise[hit])[:, None]
    ridge = dark
    out = np.zeros((size, size, 3), np.float32)
    out[hit] = dorsal[hit]*back[:, None]+tone*(1-back)[:, None]
    height = np.zeros((size, size), np.float32)
    height[hit] = -ridge*.0007*(1-back)
    return np.clip(fill(out, hit), 0, 1), height


def fit(pack, design, folder, load, log=print):
    if design["name"] != "Edda Vale":
        raise ValueError("These measured sections and portrait landmarks only fit Edda Vale")
    clock = time.time()
    a = Anatomy(folder)
    spec = figure.rig_spec()
    info = portrait.hand(a, spec)
    spec.update(portrait.finger_spec(info))
    sites = portrait.eye_sites()
    spec.update(portrait.eye_spec(sites))
    bones = list(spec)
    # Geometry
    base = figure.suit(a, spec, bones)
    coat = figure.jacket(base, bones)
    legs = figure.trousers(base, bones)
    trim = [figure.collar(coat, bones)]+figure.panels(coat, bones)
    wrap = figure.scarf(bones)
    shoes = figure.boots(bones)
    metal = figure.snaps(coat)
    for p in [coat, *metal]+trim:
        figure.hang_free(p, bones)
    skin, lining = portrait.head(a, bones)
    globes = portrait.eyes(sites, bones)
    lash = portrait.lashes(sites, bones)
    flat, right, left = portrait.hands(a, info, bones)
    shell = curls.Shell(FACE["hair"], HEAD)
    curls.trim_shell(shell, skin, hairline)
    cap = curls.undercoat(skin, shell, hairline)
    log(f"geometry {time.time()-clock:.0f}s")

    def merge(parts, name):
        v, f, uv, w, _ = join(parts)
        return Part(v, f, uv, w, name)
    trim, shoes, metal, globes = merge(trim, "Trim"), merge(shoes, "Boots"), merge(metal, "Snaps"), merge(globes, "Eyes")
    everything = [coat, legs, trim, wrap, shoes, skin, cap, right, left]
    v, f, _, _, _ = join(everything)
    scene = Scene(v, triangles(f)[0])
    bare, bare_f = join([coat, legs, trim, wrap, shoes, skin, right, left])[:2]
    scene_bare = Scene(bare, triangles(bare_f)[0])
    head, body = photographs(pack, load)
    lookup = dict(zip(FACE["vertices"], np.array(FACE["targets"])+HEAD))
    for name, view in FACE["views"].items():
        if view["points"]:
            ids = [p for p in view["points"] if int(p[0]) in lookup]
            head[name][1].register(np.array([lookup[int(p[0])] for p in ids]), np.array([p[1:] for p in ids]))
    log(f"photographs {time.time()-clock:.0f}s")
    cover = {}
    images = {}

    # Head. Front governs the features, the other views carry the sides.
    front_first = {"head-front": 1.55, "head-three-quarter-right": .95, "head-three-quarter-left": .95, "head-profile-right": 1.0,
                   "head-profile-left": 1.0, "head-rear-right": .42, "head-rear-left": .42, "head-back": .5}

    def near_side(name, weight):
        side = -1 if name.endswith("right") else 1 if name.endswith("left") else 0

        def f(p, n):
            k = np.full(len(p), weight)
            # Skin under the scarf is only seen when she turns, so it takes its colour from the neck above
            ring = np.interp(np.degrees(np.arctan2(p[:, 0], -(p[:, 1]+.030))), figure.SCARF[:, 0], np.maximum(figure.SCARF[:, 3], figure.SCARF[:, 6]))
            k = k*soft(p[:, 2]-ring, .007, .013)
            return k*(soft(p[:, 0]*side, -.012, .022) if side else 1)
        return f
    views = [(n, head[n][0], head[n][1], near_side(n, w), head[n][2]) for n, w in front_first.items()]
    size = (4096, 4096)
    colour, hit = bake(skin, size, views, scene_bare, sharp=6, soft=2.2, report=cover)
    corner = np.zeros(colour.shape[:2], bool)
    corner[int(4096*.80):, int(4096*.815):] = True
    colour[corner] = colour[corner]*.0+np.array([.10, .035, .03])
    # Take some of the photographed shadow out of the neck and jaw so the scene can light them
    low = blur(luma(colour).astype(np.float32), 90)
    gain = np.clip((.47/np.maximum(low, .12))**.24, .95, 1.25)
    gain = np.where(low < .22, 1+(gain-1)*soft(low, .12, .22), gain)
    colour = np.clip(colour*gain[..., None], 0, 1)
    bump = relief(skin, size, detail(colour, 1, 7)*.0016, 1.0)
    images["Skin"] = (colour, bump, dict(rough=.50, sss=.08))
    log(f"head {time.time()-clock:.0f}s")

    # Undercoat hair
    size = (2048, 2048)
    views = [(n, head[n][0], head[n][1], w, head[n][2]) for n, w in
             {"head-front": 1, "head-three-quarter-right": 1, "head-three-quarter-left": 1, "head-profile-right": 1.1, "head-profile-left": 1.1,
              "head-rear-right": 1, "head-rear-left": 1, "head-back": 1.1, "head-crown": 1.2}.items()]
    colour, hit = bake(cap, size, views, Scene(*(lambda q: (q[0], triangles(q[1])[0]))(join([cap, skin])[:2])), sharp=9, soft=5, report=cover, bias=.012)
    images["Undercoat"] = (colour*.82, relief(cap, size, detail(colour, 1, 9)*.010, 1.0), dict(rough=.62))
    log(f"hair {time.time()-clock:.0f}s")

    # Fine canvas grain from the close-up of the coat back
    grain = head["head-back"][0][1296:1440, 380:720]
    grain = grain/np.maximum(blur(grain, 10), .05)
    grain = np.concatenate([np.concatenate([grain, grain[:, ::-1]], 1), np.concatenate([grain, grain[:, ::-1]], 1)[::-1]], 0)

    def weave(colour, density, amount):
        h, w = colour.shape[:2]
        step = 1/(density*.00023)            # photo pixels per texel
        yy, xx = (np.mgrid[0:h, 0:w]*step).astype(np.float32)
        g = sample(grain, np.stack([(xx % (grain.shape[1]-2)).ravel()+.5, (yy % (grain.shape[0]-2)).ravel()+.5], 1)).reshape(h, w, 3)
        return np.clip(colour*(1+(g-1)*amount), 0, 1)

    close = {"head-front": 2.2, "head-three-quarter-right": 1.6, "head-three-quarter-left": 1.6, "head-profile-right": 1.6, "head-profile-left": 1.6,
             "head-rear-right": 1.8, "head-rear-left": 1.8, "head-back": 2.2}
    full = {"body-front": 1.25, "body-back": 1.25, "body-profile-right": .9, "body-profile-left": .9, "body-three-quarter-right": .75,
            "body-three-quarter-left": .75, "body-rear-right": .75, "body-rear-left": .75}

    def cloth(kind, near=1., far=1., floor=0., where=lambda n, p: 1.):
        out = []
        for n, w in close.items():
            if near:
                image, cam, m, s = head[n]
                out.append((n, image, cam, lambda p, k, w=w, n=n: near*w*soft(p[:, 2], 1.335, 1.375)*where(n, p), m*(floor+(1-floor)*s[kind])))
        for n, w in full.items():
            image, cam, m, s = body[n]
            out.append((n, image, cam, lambda p, k, w=w, n=n: far*w*where(n, p)*np.ones(len(p)), m*(floor+(1-floor)*s[kind]) if kind in s else m))
        return out

    def chest(n, p):
        """Below the open collar only the front photo lines up. The others paint a second collar there."""
        band = soft(p[:, 2], 1.215, 1.245)*(1-soft(p[:, 2], 1.352, 1.368))*soft(-p[:, 1], .035, .065)*(1-soft(np.abs(p[:, 0]), .105, .135))
        return 1-.985*band*(n != "body-front")

    size = (4096, 4096)
    colour, hit = bake(coat, size, cloth("coat", .8, where=chest), scene, sharp=7, soft=2.4, report=cover, bias=.012)
    colour = weave(colour, 3300, .75)
    images["Jacket"] = (colour, relief(coat, size, detail(colour, 1, 14)*.0022, 1.0), dict(rough=.80))
    size = (2048, 2048)
    colour, hit = bake(trim, size, cloth("coat", 1., where=lambda n, p: 1-soft(p[:, 2], 1.416, 1.426)*soft(p[:, 1], -.03, -.01)), scene, sharp=7, soft=2.4, report=cover, bias=.014)
    colour = weave(colour*(1+.10*blur(np.random.default_rng(5).normal(size=size), 14)*14)[..., None], 3300, .75)
    images["Trim"] = (colour, relief(trim, size, detail(colour, 1, 9)*.0022, 1.0), dict(rough=.80))
    colour, hit = bake(wrap, size, cloth("scarf", 1.6, .15), scene, sharp=5, soft=2.0, report=cover, bias=.014)
    # Photo folds were lit from the studio. Keep them, but not the glare on the inner roll
    teal = np.median(colour[hit], 0)
    g = luma(colour)[..., None]/max(luma(teal), .02)
    colour = (.55*teal+.45*colour/np.maximum(g, .2))*np.clip(g, .35, 1.9)**.55
    colour = weave(colour, 3000, .60)
    images["Scarf"] = (colour, relief(wrap, size, detail(colour, 1, 10)*.0022, 1.0), dict(rough=.90))
    colour, hit = bake(legs, size, cloth("navy", 0, 1, where=lambda n, p: 1-.97*soft(p[:, 2], .56, .64)*("profile" in n)), scene, sharp=7, soft=2.4, report=cover, bias=.012)
    rng = np.random.default_rng(8)
    twill = blur(rng.normal(size=(2048, 2048)), 1)
    colour = colour*.78+luma(colour)[..., None]*.22
    colour = np.clip(colour*(1+.16*twill[..., None]), 0, 1)
    images["Trousers"] = (colour, relief(legs, size, detail(colour, 1, 12)*.0035, 1.0), dict(rough=.90))
    colour, hit = bake(shoes, size, [(n, i, c, w, m*s["leather"]*(1-s["navy"])) for n, i, c, w, m, s in
                                     ((n, body[n][0], body[n][1], w, body[n][2], body[n][3]) for n, w in full.items())],
                       scene, sharp=7, soft=2.4, report=cover, bias=.010)
    images["Boots"] = (colour, relief(shoes, size, detail(colour, 1, 10)*.0022, 1.0), dict(rough=.58))
    log(f"clothes {time.time()-clock:.0f}s")

    photo = load(pack/"images/hand-back.png")
    colour, height = hand_texture(flat, info, photo, 2048)
    images["Hands"] = (colour, relief(flat, (2048, 2048), detail(colour, 1, 7)*.0016+height, 1.0), dict(rough=.52, sss=.06))
    images["Eyes"] = (portrait.eye_image(head["head-front"][0]), None, dict(rough=.06))
    images["Hair"] = (curls.tone_atlas((.105, .080, .072), (.68, .655, .62)), None, dict(rough=.50))
    images["Snaps"] = (None, None, dict(rough=.38, metal=.9, tint=(.20, .155, .10)))

    # Strands
    p1, w1, n1, t1 = curls.locks(cap, shell, bones, hairline, silver)
    p2, w2, n2, t2 = curls.flyaways(cap, shell, hairline, silver)
    h = bones.index("Head")
    s1 = curls.ribbons(p1, w1, n1, t1, h, bones, 16)
    s2 = curls.ribbons(p2, w2, n2, t2, h, bones, 16, .2)
    base2 = len(s1[0])
    hair = dict(v=np.concatenate([s1[0], s2[0]]), f=np.concatenate([s1[1], s2[1]+base2]),
                uv=np.concatenate([s1[2], s2[2]]), w=np.concatenate([s1[3], s2[3]]),
                n=np.concatenate([s1[4], s2[4]]), material="Hair")
    # Sole on the floor, highest curl at the design height
    top = np.quantile(s1[0][:, 2], .9998)
    hair["v"][:, 2] = np.minimum(hair["v"][:, 2], top+.0025)
    k = design["height_m"]/hair["v"][:, 2].max()
    face = [skin, globes, lash]
    on_skin, on_lash = portrait.expressions(skin, lash, sites)
    morphs = {n: np.concatenate([on_skin[n], np.zeros_like(globes.v), on_lash[n]])*k for n in on_skin}
    parts = [coat, trim, wrap, legs, shoes, metal, right, left, cap]
    for p in parts+face:
        p.v = p.v*k
    hair["v"] = hair["v"]*k
    spec = {n: (np.array(h)*k, np.array(t)*k, up) for n, (h, t, up) in spec.items()}
    log(f"ready {time.time()-clock:.0f}s, photo coverage "+", ".join(f"{n} {c:.2f}" for n, c in cover.items()))
    return dict(parts=parts, face=face, morphs=morphs, hair=hair, spec=spec, bones=bones, images=images, coverage={n: round(c, 3) for n, c in cover.items()})


if __name__ == "__main__":
    import build
    build.main(fit)
