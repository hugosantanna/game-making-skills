"""The three silhouette families: stalker, brute and skitter.

Each function fills a Body and returns (bones, ik) in design units:
bones = [(name, head, tail, parent, deform)], ik = [(lower leg bone, foot bone)].
The seed varies proportions and ornaments but never the family silhouette.
"""
import math

from mathutils import Vector

from enemy_mesh import basis_from_normal, ellipsoid, mirror, tube

SIDES = ((1, "L"), (-1, "R"))
VOXEL = {"stalker": 0.0125, "brute": 0.014, "skitter": 0.0125}


def _chain(names, points, parent):
    """Consecutive bones through `points`, first one parented to `parent`."""
    out = []
    for i, name in enumerate(names):
        out.append((name, Vector(points[i]), Vector(points[i + 1]), parent, True))
        parent = name
    return out


def _claws(body, prefix, ball, bone, side, spread, length, radius, toes=3, yaw=0.0):
    """Toes with planted claws in front of the ball of a foot."""
    for i in range(toes):
        a = yaw + spread * (i - (toes - 1) / 2) / max(1, (toes - 1) / 2)
        d = Vector((math.sin(a) * side, -math.cos(a), 0))
        root = Vector((ball[0], ball[1], radius * .9)) + d * length * .9
        body.spike(f"{prefix}_Claw{i + 1}", root + Vector((0, 0, radius * .35)), root + d * length * .95 - Vector((0, 0, radius * .8)),
                   radius * .8, bone, bend=(0, 0, radius * .75))


def _toe_flesh(body, ball, bone, side, spread, length, radius, toes=3, yaw=0.0):
    for i in range(toes):
        a = yaw + spread * (i - (toes - 1) / 2) / max(1, (toes - 1) / 2)
        d = Vector((math.sin(a) * side, -math.cos(a), 0))
        base = Vector((ball[0], ball[1], radius * 1.0))
        body.limb([(base, radius * 1.05, radius * 1.1, bone), (base + d * length * .55 + Vector((0, 0, radius * .35)), radius, radius, bone),
                   (base + d * length, radius * .8, radius * .8, bone)], sides=10)


def stalker(body, weak):
    rng = body.rng
    lean = rng.uniform(.93, 1.07)          # torso girth
    tail_len = rng.uniform(.92, 1.12)
    horn_out, horn_up, horn_len = rng.uniform(.85, 1.25), rng.uniform(.9, 1.15), rng.uniform(.9, 1.15)

    # A descending wedge: high haunches, heavy low forequarters, head carried below the back.
    pelvis = Vector((0, .55, .80))
    neck, head, snout = Vector((0, -.60, .86)), Vector((0, -.89, .97)), Vector((0, -1.29, .84))
    tail = [Vector((0, .70, .80))] + [Vector((0, .70 + y * tail_len, z)) for y, z in
                                      ((.27, .72), (.56, .62), (.85, .56), (1.13, .59), (1.40, .73))]
    body.limb([((0, .74, .80), .10, .11, "pelvis"), ((0, .52, .80), .17 * lean, .17, "pelvis"),
               ((0, .16, .81), .125 * lean, .13, ("pelvis", "spine")), ((0, -.10, .76), .18 * lean, .20, "spine"),
               ((0, -.36, .73), .225 * lean, .265, "chest"), ((0, -.55, .78), .175 * lean, .19, "chest")], sides=20)
    body.limb([((0, -.40, .82), .16, .18, "chest"), ((0, -.62, .87), .135, .145, ("chest", "neck")),
               ((0, -.77, .93), .115, .120, "neck"), ((0, -.93, .97), .115, .105, ("neck", "head"))], sides=16)
    body.limb([((0, -.87, .985), .115, .100, "head"), ((0, -.99, .98), .145, .100, "head"),
               ((0, -1.12, .935), .106, .070, "head"), ((0, -1.27, .885), .066, .050, "head")], sides=16)
    body.limb([((0, .62, .81), .13, .13, "pelvis")] +
              [(p, r, r * 1.1, b) for p, r, b in zip(tail, (.112, .086, .064, .048, .034, .019), (
                  ("pelvis", "tail_1"), ("tail_1", "tail_2"), ("tail_2", "tail_3"), ("tail_3", "tail_4"),
                  ("tail_4", "tail_5"), "tail_5"))], sides=12)
    # Jaw is a separate hide part so it can open.
    hinge, chin = Vector((0, -.97, .925)), Vector((0, -1.24, .805))
    body.part("Jaw", tube([(hinge, .104, .040, "jaw"), (hinge.lerp(chin, .5) + Vector((0, 0, -.012)), .088, .038, "jaw"),
                           (chin, .054, .028, "jaw")], sides=16), "jaw", "hide")

    bones = [("root", Vector((0, 0, 0)), Vector((0, .35, 0)), None, False),
             ("body", Vector((0, .35, .82)), Vector((0, .10, .82)), "root", False),
             ("pelvis", Vector((0, .30, .82)), pelvis + Vector((0, .12, 0)), "body", True)]
    bones += _chain(["spine", "chest"], [Vector((0, .30, .82)), Vector((0, -.12, .79)), neck - Vector((0, -.12, .03))], "body")
    bones += _chain(["neck", "head"], [neck - Vector((0, -.12, .03)), head, snout], "chest")
    bones += [("jaw", hinge, chin, "head", True)]
    bones += _chain([f"tail_{i}" for i in range(1, 6)], tail, "pelvis")
    ik = []
    for s, tag in SIDES:
        # Digitigrade legs: the "foot" bone runs from the raised heel to the toes.
        sh, el, wr, ball = (mirror(p, s) for p in ((.185, -.38, .72), (.265, -.18, .46), (.260, -.37, .20), (.260, -.45, .05)))
        up, lo, ft = f"leg_front_upper.{tag}", f"leg_front_lower.{tag}", f"foot_front.{tag}"
        body.limb([(sh + Vector((-.02 * s, .02, .06)), .095, .15, ("chest", up)), (sh.lerp(el, .45), .092, .12, up), (el, .062, .070, (up, lo)),
                   (el.lerp(wr, .45), .058, .062, lo), (wr, .042, .046, (lo, ft)), (ball + Vector((0, .01, .01)), .046, .046, ft)], up=(0, 1, 0))
        _toe_flesh(body, ball, ft, s, .5, .12, .032)
        _claws(body, f"PawFront.{tag}", ball, ft, s, .5, .12, .032)
        bones += _chain([up, lo], [sh, el, wr], "chest")
        bones += [(ft, wr, ball, "root", True)]
        ik.append((lo, ft))
        hip, kn, hk, ball = (mirror(p, s) for p in ((.13, .52, .78), (.215, .30, .50), (.205, .66, .29), (.215, .56, .05)))
        up, lo, ft = f"leg_rear_upper.{tag}", f"leg_rear_lower.{tag}", f"foot_rear.{tag}"
        body.limb([(hip + Vector((0, .02, .03)), .085, .17, ("pelvis", up)), (hip.lerp(kn, .5) + Vector((0, .03, 0)), .092, .145, up), (kn, .058, .070, (up, lo)),
                   (kn.lerp(hk, .5), .050, .062, lo), (hk, .034, .042, (lo, ft)), (hk.lerp(ball, .5), .033, .038, ft),
                   (ball + Vector((0, .01, .01)), .046, .046, ft)], up=(0, 1, 0))
        _toe_flesh(body, ball, ft, s, .5, .12, .032)
        _claws(body, f"PawRear.{tag}", ball, ft, s, .5, .12, .032)
        bones += _chain([up, lo], [hip, kn, hk], "pelvis")
        bones += [(ft, hk, ball, "root", True)]
        ik.append((lo, ft))

    body.fuse(VOXEL["stalker"])
    spot = {"throat": ((0, -.52, .72), (0, -1, -.15), .098, "chest", .60),
            "back": ((0, -.16, .77), (0, 0, 1), .088, "spine", .35),
            "chest": ((0, -.46, .72), (0, -1, -.28), .098, "chest", .10)}[weak]
    core, out = body.weak_point(*spot)
    if weak == "throat":
        # The sac hangs from the chest, so it still faces forward when the neck reaches
        # out. Its collar is splayed open and low, which keeps it readable from the side.
        for part in body.rigid:
            if part["name"].startswith("WeakPoint_Collar"):
                for v in part["verts"]:
                    rise = (v - core).dot(out)
                    flat = v - core - out * rise
                    v[:] = core + flat * (1.06 + .22 * max(0, rise) / spot[2]) + out * (rise * (.45 if rise > 0 else 1))
        # Side lobes wrap the sac round the throat: visible past a lowered head.
        for s, tag in SIDES:
            p, n = body.surface((0, -.50, .72), (s, -.55, -.10))
            turn = basis_from_normal(n)
            body.part(f"WeakPoint_LobeBed.{tag}", ellipsoid(p, (.098, .082, .030), "chest", turn), "chest", "dark")
            body.part(f"WeakPoint_Lobe.{tag}", ellipsoid(p + n * .018, (.076, .060, .052), "chest", turn), "chest", "tell")

    # Short, broad blade horns swept back over the shoulders; they carry the full height.
    for s, tag in SIDES:
        pts = [(.075, -.90, 1.01), (.075 + .075 * horn_out, -.90 + .13 * horn_len, 1.09 + .03 * horn_up),
               (.075 + .125 * horn_out, -.90 + .30 * horn_len, 1.13 + .10 * horn_up),
               (.075 + .130 * horn_out, -.90 + .50 * horn_len, 1.17 + .23 * horn_up)]
        body.part(f"Horn.{tag}", tube([(mirror(p, s), w, h, "head") for p, w, h in
                                       zip(pts, (.056, .050, .034, .003), (.078, .076, .054, .004))],
                                      sides=8, sub=7, ridges=.025), "head", "claw")
        body.spike(f"HornBrow.{tag}", mirror((.105, -.94, 1.02), s), mirror((.13 + .12 * horn_out, -.68, 1.19), s), .036, "head",
                   bend=mirror((.025, 0, -.005), s), flat=1.35, sides=8)
        body.spike(f"JawSpur.{tag}", mirror((.110, -.95, .97), s), mirror((.200, -.82, 1.03), s), .028, "head", "plate", sides=7)
        body.eye(f"Eye.{tag}", (0, -1.02, .955), (s, -.38, .42), .034, "head", along=(0, -1, -.35), slim=.38)
        body.eye(f"EyeLow.{tag}", (0, -1.09, .935), (s, -.35, .12), .017, "head", along=(0, -1, -.3))
        for i in range(3):
            p = Vector((.076 - .013 * i, -1.12 - .055 * i, .880 - .012 * i))
            body.spike(f"Fang{i + 1}.{tag}", mirror(p, s), mirror(p + Vector((.004, -.012, -.056 - .014 * (i == 2))), s), .013, "head", sides=7)
    body.plate("SkullMask", (0, -1.22, .895), (0, -.88, .98), "head", spread=.86, lift=(.002, .024), thick=.018,
               ridge=.026, sweep=.35, taper=(.8, .62, .95))
    # Dorsal shingles from withers to tail root, then blades along the tail.
    # Each plate starts tight to the hide beneath the raised, pointed end of the one before.
    spots = [(-.68, -.40, .89, .82, "chest"), (-.48, -.18, .84, .78, "chest"), (-.26, .04, .77, .77, "spine"),
             (-.04, .26, .78, .80, "spine"), (.18, .48, .81, .80, "pelvis"), (.40, .72, .80, .80, "pelvis")]
    for i, (y0, y1, z0, z1, bone) in enumerate(spots):
        body.plate(f"BackPlate.{i + 1:02d}", (0, y0, z0), (0, y1, z1), bone, spread=1.12 - .07 * abs(i - 1.5),
                   lift=(0, .040), thick=.016, ridge=.030, sweep=.45, taper=(.80, 1, .42))
        height = rng.uniform(.085, .12) * (1.25 - .15 * abs(i - 1))
        top, _ = body.surface((0, y0 * .4 + y1 * .6, z1), (0, 0, 1))
        # Blades are thin across and long along the spine, rooted through the plate.
        body.spike(f"BackFin.{i + 1:02d}", top + Vector((0, -.02, .02)), top + Vector((0, .12, .05 + height)), .019, bone, "plate",
                   bend=(0, -.01, .012), flat=2.7, clear_weak=True, sides=8)
    for i in range(1, 5):
        a, b = tail[i - 1], tail[i]
        mid = a.lerp(b, .5)
        body.plate(f"TailPlate.{i:02d}", a.lerp(b, -.10), a.lerp(b, 1.02), f"tail_{i}", spread=1.2, lift=(0, .024),
                   thick=.014, ridge=.02, sweep=.45, taper=(.85, 1, .4))
        body.spike(f"TailFin.{i:02d}", mid + Vector((0, .02, .05)), mid + Vector((0, .15, .15 - .012 * i)), .022, f"tail_{i}", "plate")
    # Scythe at the tail tip.
    tip = tail[-1]
    body.part("TailScythe", tube([(tip + Vector((0, -.06, -.03)), .020, .024, "tail_5"), (tip + Vector((0, .07, .07)), .014, .060, "tail_5"),
                                  (tip + Vector((0, .13, .20)), .009, .045, "tail_5"), (tip + Vector((0, .09, .34)), .002, .004, "tail_5")],
                                 sides=10, sub=6), "tail_5", "claw")
    for s, tag in SIDES:
        # Faceted shards stacked down shoulder and haunch, the upper ones over the lower.
        top, low = mirror((.12, -.40, .90), s), mirror((.235, -.20, .48), s)
        for i, (t0, t1, spread) in enumerate(((-.10, .52, 1.10), (.26, .80, .95), (.56, 1.06, .80))):
            body.plate(f"ShoulderGuard{i + 1}.{tag}", top.lerp(low, t0), top.lerp(low, t1), f"leg_front_upper.{tag}",
                       up=(s, -.15, .15), spread=spread, lift=(.006 if i else .012, .050 - .008 * i), thick=.024, ridge=.046,
                       sweep=.55, taper=(.72, 1, .16), limit=.32)
        top, low = mirror((.10, .54, .90), s), mirror((.19, .34, .54), s)
        for i, (t0, t1, spread) in enumerate(((-.05, .66, .95), (.40, 1.04, .80))):
            body.plate(f"HaunchGuard{i + 1}.{tag}", top.lerp(low, t0), top.lerp(low, t1), f"leg_rear_upper.{tag}",
                       up=(s, 0, 0), spread=spread, lift=(.006 if i else .012, .042 - .006 * i), thick=.022, ridge=.038,
                       sweep=.5, taper=(.75, 1, .18), limit=.3)
        body.plate(f"Greave.{tag}", mirror((.263, -.225, .40), s), mirror((.260, -.35, .23), s), f"leg_front_lower.{tag}",
                   up=(0, -1, -.2), spread=1.0, lift=(.004, .012), thick=.014, ridge=.014, limit=.15)
        body.spike(f"HeelSpur.{tag}", mirror((.205, .67, .29), s), mirror((.215, .79, .37), s), .022, f"foot_rear.{tag}")
    return bones, ik


def brute(body, weak):
    rng = body.rng
    bulk, arm = rng.uniform(.94, 1.08), rng.uniform(.96, 1.05)
    lean = rng.uniform(-.02, .02)

    # Barrel torso leaning forward under a high hump.
    body.limb([((0, .08, .66), .22 * bulk, .17, "pelvis"), ((0, .05, .82), .235 * bulk, .19, ("pelvis", "spine")),
               ((0, 0, 1.00), .29 * bulk, .235, "spine"), ((0, -.05, 1.22), .39 * bulk, .30, "chest"),
               ((0, -.05, 1.42), .33 * bulk, .27, "chest")], sides=22, up=(0, 1, 0))
    body.mass((0, .06, 1.42), (.33 * bulk, .25, .20), "chest")                      # hump
    for s, _ in SIDES:
        body.mass((.17 * s, -.25, 1.22), (.18, .12, .14), "chest")                   # pectorals
        body.mass((.10 * s, -.19, .95), (.085, .07, .10), "spine")                   # gut slabs
    body.limb([((0, -.14, 1.36), .17, .16, "chest"), ((0, -.33, 1.33), .135, .13, ("chest", "head")),
               ((0, -.45, 1.32), .13, .125, "head"), ((0, -.58, 1.285), .105, .080, "head")], sides=18)
    hinge, chin = Vector((0, -.40, 1.235)), Vector((0, -.635, 1.165))
    body.part("Jaw", tube([(hinge, .125, .055, "jaw"), (hinge.lerp(chin, .55) + Vector((0, 0, -.022)), .130, .058, "jaw"),
                           (chin, .088, .046, "jaw")], sides=18), "jaw", "hide")

    bones = [("root", Vector((0, 0, 0)), Vector((0, .35, 0)), None, False),
             ("body", Vector((0, .05, .76)), Vector((0, .30, .76)), "root", False),
             ("pelvis", Vector((0, .05, .80)), Vector((0, .07, .62)), "body", True)]
    bones += _chain(["spine", "chest"], [Vector((0, .05, .80)), Vector((0, 0, 1.06)), Vector((0, 0, 1.46))], "body")
    bones += [("head", Vector((0, -.30, 1.34)), Vector((0, -.62, 1.28)), "chest", True), ("jaw", hinge, chin, "head", True)]
    ik = []
    for s, tag in SIDES:
        hip, kn, an, ball = (mirror(p, s) for p in ((.17, .07, .70), (.265, -.09, .40), (.265, .09, .135), (.275, -.07, .045)))
        up, lo, ft = f"leg_upper.{tag}", f"leg_lower.{tag}", f"foot.{tag}"
        body.limb([(hip + Vector((0, 0, .03)), .14, .15, ("pelvis", up)), (hip.lerp(kn, .5), .135, .150, up), (kn, .098, .105, (up, lo)),
                   (kn.lerp(an, .45) + Vector((0, .02, 0)), .095, .112, lo), (an, .078, .088, (lo, ft))], up=(0, 1, 0), sides=16)
        body.limb([(an + Vector((0, .05, -.05)), .080, .080, ft), (ball + Vector((0, .04, .035)), .100, .075, ft), (ball + Vector((0, -.05, 0)), .098, .055, ft)], sides=14)
        _toe_flesh(body, ball, ft, s, .5, .15, .048, yaw=.12)
        _claws(body, f"Foot.{tag}", ball, ft, s, .5, .15, .046, yaw=.12)
        bones += _chain([up, lo], [hip, kn, an], "pelvis")
        bones += [(ft, an, ball, "root", True)]
        ik.append((lo, ft))

        sh, el = mirror((.43 * bulk, -.06, 1.33), s), mirror((.62 * bulk, .04, .90 + lean), s)
        wr = mirror((.62 * bulk, -.17, 1.33 - .83 * arm), s)
        fist = wr + Vector((0, -.06, -.15))
        up, lo, ha = f"upperarm.{tag}", f"forearm.{tag}", f"hand.{tag}"
        body.limb([(sh + Vector((-.10 * s, 0, .02)), .15, .16, ("chest", up)), (sh + Vector((.03 * s, 0, -.03)), .155, .165, up),
                   (sh.lerp(el, .6), .112, .125, up), (el, .095, .100, (up, lo)), (el.lerp(wr, .45), .130, .140, lo),
                   (wr, .092, .096, (lo, ha)), (fist, .115, .125, ha)], up=(0, 1, 0), sides=16)
        for i in range(3):                                                            # knuckled fingers, half curled
            x = (i - 1) * .072
            root = fist + Vector((x, -.055, -.03))
            mid, end = root + Vector((x * .2, -.075, -.055)), root + Vector((x * .2, -.045, -.125))
            body.limb([(root, .045, .045, ha), (mid, .042, .042, ha), (end, .033, .033, ha)], sides=10)
            body.spike(f"Hand.{tag}_Claw{i + 1}", end + Vector((0, 0, .012)), end + Vector((0, .055, -.095)), .030, ha, bend=(0, -.022, 0))
        thumb = fist + Vector((-.085 * s, -.03, .02))
        body.limb([(thumb, .042, .042, ha), (thumb + Vector((-.045 * s, -.07, -.045)), .034, .034, ha)], sides=10)
        body.spike(f"Hand.{tag}_Thumb", thumb + Vector((-.045 * s, -.07, -.04)), thumb + Vector((-.03 * s, -.10, -.13)), .027, ha)
        bones += _chain([up, lo], [sh, el, wr], "chest")
        bones += [(ha, wr, fist + Vector((0, -.03, -.08)), lo, True)]

    body.fuse(VOXEL["brute"], rough=.016)
    spot = {"throat": ((0, -.24, 1.22), (0, -1, -.75), .095, "chest", .10),
            "back": ((0, .06, 1.42), (0, .42, 1), .125, "chest", .55),
            "chest": ((0, -.08, 1.03), (0, -1, -.05), .125, "chest", .15)}[weak]
    body.weak_point(*spot)

    # Hunched ridge: slabs down the back with leaning crag spines.
    rows = [((0, -.16, 1.36), (0, .06, 1.44), .85), ((0, .02, 1.36), (0, .04, 1.18), .80),
            ((0, .02, 1.20), (0, .04, 1.00), .72), ((0, .03, 1.02), (0, .06, .80), .66)]
    for i, (a, b, spread) in enumerate(rows):
        body.plate(f"BackSlab.{i + 1:02d}", a, b, "chest" if i < 2 else "spine", up=(0, .35, 1) if i == 0 else (0, 1, 0),
                   spread=spread, lift=(.006, .040), thick=.034, ridge=.035)
    for i, (x, y, z, size) in enumerate([(.0, .04, 1.42, 1.0), (.17, .02, 1.42, .82), (-.17, .02, 1.42, .82), (.09, .12, 1.36, .75),
                                         (-.09, .12, 1.36, .75), (.0, .16, 1.24, .7), (.0, .14, 1.05, .5)]):
        d = Vector((x * 1.3, .15 + y * 3.2, 1.0 if i < 5 else .25)).normalized()
        p, _ = body.surface((x * .6, y * .3, z - .08), d)
        size *= rng.uniform(.88, 1.15)
        body.spike(f"BackCrag.{i + 1:02d}", p - d * .03, p + d * .25 * size + Vector((0, .06, 0)), .068 * size, "chest" if i < 6 else "spine",
                   "plate", bend=(0, -.012, .018), clear_weak=True, sides=7)

    broken = rng.choice((None, "L", "R"))
    for s, tag in SIDES:
        up, lo = f"upperarm.{tag}", f"forearm.{tag}"
        sh, el = mirror((.43 * bulk, -.06, 1.33), s), mirror((.62 * bulk, .04, .90 + lean), s)
        wr = mirror((.62 * bulk, -.17, 1.33 - .83 * arm), s)
        axis = (el - sh).normalized()
        for i, (t0, t1, spread) in enumerate(((-.36, .22, 1.25), (.02, .50, 1.1), (.30, .76, .95))):
            body.plate(f"Pauldron{i + 1}.{tag}", sh.lerp(el, t0), sh.lerp(el, t1), up, up=(s, 0, .35), spread=spread,
                       lift=(.012, .046), thick=.032, ridge=.034, limit=.4, taper=(.7, 1, .55))
        for i, (t, size) in enumerate(((-.10, 1.0), (.16, .8))):
            d = Vector((s * .75, .1, .75 - .35 * i)).normalized()
            p, _ = body.surface(sh.lerp(el, t), d, .4)
            body.spike(f"ShoulderSpike{i + 1}.{tag}", p, p + d * .20 * size + Vector((0, .02, .05)), .052 * size, up, "claw", sides=8)
        body.plate(f"Gauntlet.{tag}", el.lerp(wr, .08), el.lerp(wr, .98), lo, up=(s, -.7, 0), spread=1.25, lift=(.010, .030),
                   thick=.028, ridge=.036, limit=.3, taper=(.7, 1, .8))
        body.spike(f"ElbowSpur.{tag}", el + Vector((.01 * s, .06, 0)), el + Vector((.05 * s, .25, .09)), .046, lo, sides=8)
        body.plate(f"KneeGuard.{tag}", mirror((.235, -.045, .50), s), mirror((.265, -.02, .24), s), f"leg_lower.{tag}", up=(.15 * s, -1, 0),
                   spread=.95, lift=(.010, .022), thick=.026, ridge=.034, limit=.25)
        body.plate(f"HipGuard.{tag}", mirror((.10, .06, .86), s), mirror((.20, .02, .56), s), f"leg_upper.{tag}", up=(s, 0, 0),
                   spread=.8, lift=(.016, .040), thick=.026, limit=.35)
        # Forward-curving horns and upthrust tusks; a seed may snap one horn.
        base, bend, tip = (.105, -.42, 1.40), (.25, -.46, 1.45), (.27, -.68, 1.53)
        pts = [(base, .050), (bend, .040), (tip, .003)]
        if tag == broken:
            pts = [(base, .050), ((.18, -.43, 1.435), .045), ((.222, -.45, 1.45), .038)]
        body.part(f"Horn.{tag}", tube([(mirror(p, s), r, r, "head") for p, r in pts], sides=10, sub=6, ridges=.04), "head", "claw")
        body.part(f"Tusk.{tag}", tube([(mirror(p, s), r, r, "jaw") for p, r in
                                       (((.088, -.585, 1.19), .028), ((.120, -.66, 1.23), .023), ((.110, -.675, 1.33), .003))], sides=9, sub=5), "jaw", "claw")
        body.eye(f"Eye.{tag}", (0, -.47, 1.33), (.62 * s, -1, .30), .030, "head", along=(s, .35, .35), slim=.5)
        for i in range(3):
            x = .024 + .030 * i
            body.spike(f"LowerTooth{i + 1}.{tag}", mirror((x, -.665 + .02 * i, 1.18), s), mirror((x, -.675 + .02 * i, 1.235), s), .013, "jaw", sides=6)
    body.plate("BrowSlab", (0, -.62, 1.30), (0, -.28, 1.34), "head", spread=.72, lift=(.010, .026), thick=.030, ridge=.026,
               sweep=-.2, taper=(1.0, .95, .9))
    return bones, ik


def skitter(body, weak):
    rng = body.rng
    wide, arch = rng.uniform(.95, 1.10), rng.uniform(.94, 1.06)

    # Flat hull: small head, broad thorax, raised abdomen.
    body.limb([((0, -.62, .33), .10, .07, "head"), ((0, -.50, .36), .15, .10, ("head", "thorax")), ((0, -.28, .39), .27 * wide, .135, "thorax"),
               ((0, 0, .41), .30 * wide, .15, "thorax"), ((0, .22, .42), .21, .125, ("thorax", "abdomen")),
               ((0, .46, .46), .31 * wide, .17, "abdomen"), ((0, .74, .49), .23 * wide, .13, "abdomen"), ((0, .92, .52), .09, .06, "abdomen")],
              sides=24)
    bones = [("root", Vector((0, 0, 0)), Vector((0, .35, 0)), None, False),
             ("body", Vector((0, 0, .40)), Vector((0, .25, .40)), "root", False),
             ("thorax", Vector((0, .20, .41)), Vector((0, -.45, .37)), "body", True),
             ("head", Vector((0, -.45, .37)), Vector((0, -.72, .33)), "thorax", True),
             ("abdomen", Vector((0, .20, .42)), Vector((0, .92, .52)), "thorax", True)]
    ik = []
    legs = (("front", -.26, -.50, 1.00), ("mid", .00, .06, 1.12), ("rear", .20, .66, 1.02))
    paths = {}
    for s, tag in SIDES:
        for part, y, out, reach in legs:
            x = reach * wide
            hip, kn = mirror((.22 * wide, y, .40), s), mirror((x * .60, y + (out - y) * .50, .70 * arch), s)
            an, tip = mirror((x * .93, y + (out - y) * .90, .20), s), mirror((x, out, .01), s)
            up, lo, ft = f"leg_{part}_upper.{tag}", f"leg_{part}_lower.{tag}", f"foot_{part}.{tag}"
            paths[part, tag] = (hip, kn, an, tip)
            body.limb([(hip, .085, .085, ("thorax", up)), (hip.lerp(kn, .5), .058, .064, up), (kn, .050, .050, (up, lo)),
                       (kn.lerp(an, .5), .043, .048, lo), (an, .034, .036, (lo, ft)), (tip + Vector((0, 0, .05)), .030, .030, ft)], sides=12)
            body.spike(f"Talon_{part}.{tag}", an.lerp(tip, .45), Vector((tip.x, tip.y, -.012)), .034, ft, bend=mirror((.02, 0, .01), s), sides=8)
            for i, a in enumerate((-.7, .7)):                                         # braced toes show where weight lands
                d = Vector((s * math.cos(a), math.sin(a), 0))
                base = Vector((tip.x, tip.y, .045))
                body.spike(f"Toe_{part}{i + 1}.{tag}", base, base + d * .10 - Vector((0, 0, .055)), .022, ft, bend=(0, 0, .018), sides=7)
            bones += _chain([up, lo], [hip, kn, an], "thorax")
            bones += [(ft, an, Vector((tip.x, tip.y, .02)), "root", True)]
            ik.append((lo, ft))
        sh, el, wr = (mirror(p, s) for p in ((.17, -.38, .37), (.46, -.66, .47), (.40, -.93, .37)))
        up, lo, cl, fi = f"arm_upper.{tag}", f"arm_lower.{tag}", f"claw.{tag}", f"finger.{tag}"
        palm = mirror((.36, -1.10, .355), s)
        body.limb([(sh, .080, .080, ("thorax", up)), (sh.lerp(el, .5), .060, .062, up), (el, .064, .064, (up, lo)),
                   (el.lerp(wr, .5), .062, .062, lo), (wr, .056, .058, (lo, cl)), (palm, .115, .090, cl), (palm + Vector((-.01 * s, -.09, 0)), .070, .060, cl)], sides=14)
        bones += _chain([up, lo], [sh, el, wr], "thorax")
        bones += [(cl, wr, palm + Vector((0, -.08, 0)), lo, True),
                  (fi, palm + Vector((-.055 * s, -.03, 0)), palm + Vector((-.13 * s, -.34, 0)), cl, True)]
        paths["arm", tag] = (sh, el, wr, palm)

    body.fuse(VOXEL["skitter"], rough=.008)
    spot = {"throat": ((0, -.50, .36), (0, -1, -.95), .072, "head", .15),
            "back": ((0, .22, .42), (0, 0, 1), .125, "thorax", .45),
            "chest": ((0, -.30, .38), (0, -.75, -1), .110, "thorax", .15)}[weak]
    body.weak_point(*spot)

    # Overlapping carapace, front to back.
    shell = [((0, -.62, .34), (0, -.36, .37), "head", .95), ((0, -.44, .37), (0, -.14, .39), "thorax", 1.18),
             ((0, -.20, .39), (0, .10, .40), "thorax", 1.22), ((0, .04, .40), (0, .30, .42), "thorax", 1.12),
             ((0, .24, .42), (0, .50, .45), "abdomen", 1.18), ((0, .44, .45), (0, .70, .48), "abdomen", 1.18),
             ((0, .64, .48), (0, .92, .51), "abdomen", 1.05)]
    for i, (a, b, bone, spread) in enumerate(shell):
        body.plate(f"Carapace.{i + 1:02d}", a, b, bone, spread=spread, lift=(.006, .042), thick=.026, ridge=.030, sweep=.25,
                   taper=(.92, 1, .82))
        for j, x in enumerate((0, .55, -.55) if 0 < i < 6 else (0,)):
            d = Vector((x, .18, 1)).normalized()
            p, _ = body.surface(Vector(a).lerp(Vector(b), .72), d)
            size = rng.uniform(.8, 1.15) * (1.0 if x == 0 else .7) * (.6 + .12 * i)
            body.spike(f"ShellSpine.{i + 1:02d}{'abc'[j]}", p + d * .02, p + d * (.06 + .17 * size) + Vector((0, .07, 0)), .034 * size, bone,
                       "plate", bend=(0, -.012, .01), clear_weak=True, sides=8)
    for s, tag in SIDES:
        for part, *_ in legs:
            hip, kn, an, tip = paths[part, tag]
            body.plate(f"LegPlate_{part}.{tag}", hip.lerp(kn, .28), hip.lerp(kn, .96), f"leg_{part}_upper.{tag}", spread=1.15, lift=(.004, .022),
                       thick=.018, ridge=.022, limit=.2, taper=(.8, 1, .7))
            out = Vector((kn.x, (kn.y - hip.y), 0)).normalized()
            body.plate(f"ShinPlate_{part}.{tag}", kn.lerp(an, .06), kn.lerp(an, .80), f"leg_{part}_lower.{tag}", up=out, spread=1.0, lift=(.004, .014),
                       thick=.016, ridge=.018, limit=.2, taper=(.9, 1, .5))
            body.spike(f"KneeSpike_{part}.{tag}", kn + Vector((0, 0, .02)), kn + out * .06 + Vector((0, 0, .15)), .030, f"leg_{part}_upper.{tag}", sides=8)
        sh, el, wr, palm = paths["arm", tag]
        cl, fi = f"claw.{tag}", f"finger.{tag}"
        body.plate(f"ArmPlate.{tag}", sh.lerp(el, .2), sh.lerp(el, .98), f"arm_upper.{tag}", spread=1.1, lift=(.004, .024), thick=.018, limit=.2)
        body.plate(f"ClawShell.{tag}", wr.lerp(palm, .1), palm + Vector((-.01 * s, -.13, 0)), cl, spread=1.35, lift=(.006, .018), thick=.022, ridge=.03,
                   limit=.25, taper=(.7, 1, .7))

        def blade(name, pts, bone):
            body.part(name, tube([(palm + Vector((x * s, y, z)), w, h, bone) for x, y, z, w, h in pts], sides=12, sub=6), bone, "claw")
        # Outer blade is fixed, inner blade is the hinged finger.
        blade(f"PincerOuter.{tag}", ((.055, -.02, 0, .052, .060), (.115, -.17, 0, .046, .052), (.070, -.33, -.01, .030, .034), (-.055, -.44, -.02, .003, .003)), cl)
        blade(f"PincerInner.{tag}", ((-.055, -.03, 0, .040, .048), (-.125, -.14, 0, .034, .040), (-.145, -.26, -.01, .022, .026), (-.080, -.37, -.02, .003, .003)), fi)
        for i, (x, y) in enumerate(((.094, -.15), (.084, -.24), (.050, -.31))):
            p = palm + Vector((x * s, y, 0))
            body.spike(f"PincerTooth{i + 1}.{tag}", p, p + Vector((-.045 * s, .004, 0)), .016, cl, "plate", sides=7)
        # Cluster of eyes plus short mandibles.
        for i, (d, size) in enumerate((((.60, -1, .60), .027), ((1, -.35, .55), .019), ((.22, -1, .12), .015))):
            body.eye(f"Eye{i + 1}.{tag}", (0, -.60, .335), (d[0] * s, d[1], d[2]), size, "head", along=(s, 0, .2), slim=.8)
        body.spike(f"Mandible.{tag}", mirror((.065, -.64, .31), s), mirror((.022, -.80, .265), s), .024, "head", bend=mirror((.035, -.01, 0), s))
    return bones, ik


FAMILIES = {"stalker": stalker, "brute": brute, "skitter": skitter}
