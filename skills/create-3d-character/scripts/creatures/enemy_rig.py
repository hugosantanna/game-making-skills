"""Armature, attack motion and timeline for blender_enemy.py."""
import math

import bpy
from mathutils import Quaternion, Vector

AXES = {"x": Vector((1, 0, 0)), "y": Vector((0, 1, 0)), "z": Vector((0, 0, 1))}


def build_armature(name, bones, ik, collection):
    """bones: [(name, head, tail, parent or None, deform)], already in metres.

    ik: [(lower_bone, foot_bone)]. A foot hangs from the root, not the shin, so
    it stays planted while the body moves and doubles as the leg's control.
    """
    data = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name, data)
    collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for bone, head, tail, parent, deform in bones:
        eb = data.edit_bones.new(bone)
        eb.head, eb.tail, eb.use_deform = head, tail, deform
        eb.align_roll(Vector((0, 0, 1)) if abs((tail - head).normalized().z) < .8 else Vector((0, -1, 0)))
        if parent:
            eb.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    groups = {n: data.collections.new(n) for n in ("Controls", "Body", "Limbs", "Feet")}
    feet = {foot for _, foot in ik}
    for bone in data.bones:
        if not bone.use_deform:
            group, color = "Controls", "THEME09"
        elif bone.name in feet:
            group, color = "Feet", "THEME03"
        elif bone.name.endswith((".L", ".R")):
            group, color = "Limbs", "THEME04"
        else:
            group, color = "Body", "THEME01"
        groups[group].assign(bone)
        bone.color.palette = color
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    for lower, foot in ik:
        con = rig.pose.bones[lower].constraints.new("IK")
        con.name, con.target, con.subtarget, con.chain_count = "Plant foot", rig, foot, 2
        con.use_stretch = False
    root = rig.pose.bones["root"]
    root["tell"] = 0.0
    root.id_properties_ui("tell").update(min=0.0, max=1.0, description="Attack tell: drives eye and weak-point glow")
    rig.show_in_front = True
    return rig


# ---------------------------------------------------------------------------
# Motion library. A pose maps bone -> (rotations, offset): rotations are
# (axis, degrees) about creature axes, offsets are design units.
# +x pitches the nose down / swings a hanging limb back. The enemy faces -Y.
# `strikers` are the bones whose geometry delivers the hit.
# ---------------------------------------------------------------------------
def _both(name, rots, loc=(0, 0, 0)):
    """The same pose on both sides; x offsets and y/z rotations are mirrored."""
    flip = [(a, d if a == "x" else -d) for a, d in rots]
    return {name + ".L": (rots, loc), name + ".R": (flip, (-loc[0], loc[1], loc[2]))}


def _tail(yaw, pitch, n=5):
    return {f"tail_{i + 1}": ([("x", pitch), ("z", yaw)], (0, 0, 0)) for i in range(n)}


O = (0, 0, 0)
MOTIONS = {
    "stalker": {
        "gore": dict(
            words=("gore", "horn", "charge", "rush", "dash", "ram", "lunge", "pounce", "bite", "butt", "leap"),
            strikers=("head", "jaw"),
            windup={"body": ([("x", 5)], (0, .15, -.10)), "neck": ([("x", -22)], O),
                    "head": ([("x", 38)], O), **_tail(0, 9)},
            strike={"body": ([("x", 2)], (0, -.24, -.03)), "neck": ([("x", 24)], O),
                    "head": ([("x", -30)], O), "jaw": ([("x", 16)], O), **_tail(0, -4)}),
        "swipe": dict(
            words=("swipe", "claw", "slash", "rake", "paw", "swat", "scratch"),
            strikers=("foot_front.R",),
            windup={"body": ([("x", -7), ("z", 7)], (.03, .08, -.02)),
                    "foot_front.R": ([("x", 35)], (-.10, .02, .34)),
                    "neck": ([("z", 10)], O), "head": ([("x", 8)], O), **_tail(-8, 3)},
            strike={"body": ([("x", 6), ("z", -7)], (0, -.15, -.05)),
                    "foot_front.R": ([("x", -28), ("z", 18)], (.20, -.40, .10)),
                    "neck": ([("z", -8)], O), "jaw": ([("x", 14)], O), **_tail(9, 0)}),
        "tail": dict(
            words=("tail", "whip", "sweep", "lash", "spin"),
            strikers=("tail_3", "tail_4", "tail_5"),
            windup={"body": ([("z", -6)], (0, -.04, -.05)), "neck": ([("z", -14)], O),
                    "head": ([("z", -16)], O), **_tail(-20, 2)},
            strike={"body": ([("z", 9)], (0, .06, -.06)), "neck": ([("z", 14)], O),
                    "head": ([("z", 14)], O), **_tail(27, -2)}),
    },
    "brute": {
        "slam": dict(
            words=("slam", "smash", "pound", "crush", "hammer", "overhead", "quake", "stomp"),
            strikers=("hand.L", "hand.R"), plant="upperarm",
            windup={"body": ([("x", -5)], (0, .05, -.04)), "spine": ([("x", -8)], O), "chest": ([("x", -12)], O),
                    **_both("upperarm", [("x", -128), ("y", 10)]), **_both("forearm", [("x", -28)]),
                    "head": ([("x", 16)], O)},
            strike={"body": ([("x", 8)], (0, -.12, -.10)), "spine": ([("x", 12)], O), "chest": ([("x", 14)], O),
                    **_both("upperarm", [("x", -60), ("y", 6)]), **_both("forearm", [("x", 12)]),
                    "head": ([("x", -22)], O), "jaw": ([("x", 18)], O)},
            # Elbows fold first on the way up, so the fists clear the ground.
            recover={"body": ([("x", 4)], (0, -.06, -.04)), "spine": ([("x", 6)], O), "chest": ([("x", 6)], O),
                     **_both("upperarm", [("x", -44), ("y", 5)]), **_both("forearm", [("x", -46)]), "head": ([("x", -10)], O)}),
        "sweep": dict(
            words=("sweep", "swing", "backhand", "swipe", "claw", "hook", "punch", "slash", "grab"),
            strikers=("hand.R",),
            windup={"body": ([("z", -10)], (-.03, .05, -.04)), "spine": ([("z", -14)], O), "chest": ([("z", -18)], O),
                    "upperarm.R": ([("x", 18), ("y", 52)], O), "forearm.R": ([("x", -30)], O),
                    "upperarm.L": ([("x", -26)], O), "head": ([("z", 26)], O)},
            strike={"body": ([("z", 8), ("x", 5)], (.03, -.10, -.06)), "spine": ([("z", 14), ("x", 6)], O),
                    "chest": ([("z", 18), ("x", 6)], O), "upperarm.R": ([("x", -62), ("z", 12)], O),
                    "forearm.R": ([("x", -8)], O), "upperarm.L": ([("x", 24)], O),
                    "head": ([("z", -20)], O), "jaw": ([("x", 14)], O)}),
        "butt": dict(
            words=("butt", "charge", "ram", "gore", "tusk", "bite", "roar", "lunge", "tackle"),
            strikers=("head", "jaw"),
            windup={"body": ([("x", -6)], (0, .10, -.05)), "spine": ([("x", -10)], O), "chest": ([("x", -10)], O),
                    "head": ([("x", 24)], O), **_both("upperarm", [("x", 22), ("y", -8)])},
            strike={"body": ([("x", 9)], (0, -.18, -.08)), "spine": ([("x", 13)], O), "chest": ([("x", 13)], O),
                    "head": ([("x", -34)], O), "jaw": ([("x", 20)], O),
                    **_both("upperarm", [("x", 6), ("y", -10)])}),
    },
    "skitter": {
        "snap": dict(
            words=("snap", "pinc", "grab", "crush", "clamp", "bite", "claw", "snip"),
            strikers=("claw.L", "claw.R", "finger.L", "finger.R"),
            windup={"body": ([("x", -6)], (0, .12, -.03)), **_both("arm_upper", [("z", 16), ("x", -8)]),
                    **_both("claw", [("z", 14)]), **_both("finger", [("z", -34)])},
            strike={"body": ([("x", 4)], (0, -.18, 0)), **_both("arm_upper", [("z", -14)]),
                    **_both("arm_lower", [("z", 6)]), **_both("claw", [("z", -8)]), **_both("finger", [("z", 9)])}),
        "stab": dict(
            words=("stab", "slam", "impale", "hammer", "strike", "smash", "overhead", "pound"),
            strikers=("claw.L", "claw.R", "finger.L", "finger.R"),
            windup={"body": ([("x", -13)], (0, .08, .02)), **_both("arm_upper", [("x", -34)]),
                    **_both("arm_lower", [("x", -30)]), **_both("claw", [("x", 24)])},
            strike={"body": ([("x", 5)], (0, -.16, 0)), **_both("arm_upper", [("x", 4)]),
                    **_both("claw", [("x", 5)])}),
        "rush": dict(
            words=("rush", "charge", "ram", "lunge", "leap", "scuttle", "tackle", "pounce"),
            strikers=("head", "claw.L", "claw.R", "finger.L", "finger.R"),
            windup={"body": ([("x", 5)], (0, .16, -.05)), **_both("arm_upper", [("z", -12)]), "head": ([("x", 8)], O)},
            strike={"body": ([("x", -5)], (0, -.22, .04)), **_both("arm_upper", [("z", 14)]),
                    **_both("finger", [("z", -20)]), "head": ([("x", -10)], O)}),
    },
}
IDLE = {
    "stalker": {"chest": ([("x", -1.6)], O), "neck": ([("x", 2.5)], O), **_tail(4, 1.5)},
    "brute": {"chest": ([("x", -2.2)], O), "head": ([("x", 3)], O), **_both("upperarm", [("y", -2.5)])},
    "skitter": {"body": ([], (0, 0, .018)), **_both("arm_upper", [("z", 3)]), **_both("finger", [("z", -7)])},
}


def choose_motions(body, attacks):
    """Match the attack id to a motion by keyword, otherwise rotate through the unused ones."""
    library, spare, picks = MOTIONS[body], list(MOTIONS[body]), []
    for attack in attacks:
        ident = attack["id"].lower()
        hit = next((k for k, m in library.items() if any(w in ident for w in m["words"])), None)
        if hit in spare:
            spare.remove(hit)
        picks.append(hit)
    for i, hit in enumerate(picks):
        if hit is None:
            spare = spare or list(library)
            picks[i] = spare.pop(0)
    return picks


def _scaled(pose, f):
    return {b: ([(a, d * f) for a, d in rots], tuple(c * f for c in loc)) for b, (rots, loc) in pose.items()}


def _apply(rig, pose, unit, used):
    for name in used:
        pb = rig.pose.bones[name]
        rots, loc = pose.get(name, ([], O))
        rest = pb.bone.matrix_local.to_3x3()
        q = Quaternion()
        for axis, deg in rots:
            q = Quaternion(AXES[axis], math.radians(deg)) @ q
        pb.rotation_quaternion = (rest.inverted() @ q.to_matrix() @ rest).to_quaternion()
        pb.location = rest.inverted() @ (Vector(loc) * unit)


def _curves(action):
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                yield from bag.fcurves


def bake_action(rig, name, keys, unit):
    """keys: {frame: (pose, tell, interpolation, easing)}; local frames start at 0."""
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    rig.animation_data_create()
    rig.animation_data.action = action
    used = sorted({b for pose, *_ in keys.values() for b in pose})
    root = rig.pose.bones["root"]
    for frame, (pose, tell, _, _) in sorted(keys.items()):
        _apply(rig, pose, unit, used)
        for bone in used:
            pb = rig.pose.bones[bone]
            pb.keyframe_insert("rotation_quaternion", frame=frame, group=bone)
            pb.keyframe_insert("location", frame=frame, group=bone)
        root["tell"] = float(tell)
        root.keyframe_insert('["tell"]', frame=frame, group="root")
    for curve in _curves(action):
        for key in curve.keyframe_points:
            _, _, key.interpolation, key.easing = keys[round(key.co.x)]
    slot = rig.animation_data.action_slot
    action.use_frame_range = True
    action.frame_start, action.frame_end = 0, max(keys)
    rig.animation_data.action = None
    _apply(rig, {}, unit, used)
    root["tell"] = 0.0
    return action, slot


def land(rig, pose, bone, unit, lowest):
    """Swing `bone` (both sides) until the strike just touches the ground."""
    def swung(degrees):
        out = dict(pose)
        for name in (bone + ".L", bone + ".R"):
            rots, loc = pose[name]
            out[name] = ([(a, degrees if a == "x" else d) for a, d in rots], loc)
        return out
    high, low = -115.0, -30.0        # high: arms forward; low: arms hanging
    for _ in range(14):
        mid = (high + low) / 2
        _apply(rig, swung(mid), unit, sorted(pose))
        bpy.context.view_layer.update()
        if lowest() < 0:
            low = mid
        else:
            high = mid
    _apply(rig, {}, unit, sorted(pose))
    bpy.context.view_layer.update()
    return swung(high)


def phase_frames(attack, fps):
    """Frame counts from rounded elapsed time, so rounding never accumulates; each phase gets at least one."""
    ends, elapsed, last = [], 0, 0
    for key in ("windup_s", "active_s", "recovery_s"):
        elapsed += attack[key]
        last = max(last + 1, round(elapsed * fps))
        ends.append(last)
    return ends[0], ends[1] - ends[0], ends[2] - ends[1]


def rush_keys(w, a, r, hit, fps):
    """Rear drive, lead-foot step and delayed tail. Keep the gameplay clock unchanged."""
    total = w + a + r
    push = max(1, w - max(1, round(.17 * fps)))
    peak = max(1, hit)
    recoil = min(total, max(peak+1, w+a))
    plant = min(peak+1, recoil)
    back = min(total, recoil + max(1, round(.42*r)))
    def ease(f, start, end):
        x = min(1.0, max(0.0, (f-start)/max(1, end-start)))
        return x*x*(3-2*x)

    samples = {0, push, w, peak, plant, recoil, back, total}
    for start,end,count in ((0,push,7),(push,peak,12),(peak,recoil,7),(recoil,back,7),(back,total,6)):
        samples.update(round(start + i*(end-start)/count) for i in range(count))
    keys = {}
    for f in sorted(samples):
        load = ease(f, 0, push)
        drive = ease(f, push, peak)
        brace = ease(f, peak, recoil)
        reset = ease(f, recoil, total)
        weight = load*(1-drive)
        extension = drive*(1-.12*brace)*(1-reset)
        lead = ease(f, push, plant) - ease(f, recoil, back)
        lift = math.sin(math.pi*lead)
        pose = {"body": ([("x",5*weight+2*extension)], (0, .15*weight-.24*extension,-.10*weight-.03*extension)),
                "neck": ([("x",-22*weight+24*extension)], O),
                "head": ([("x",38*weight-30*extension)], O),
                "jaw": ([("x",18*extension)], O),
                "foot_front.L": ([("x",10*lift)], (.012*lead,-.245*lead,.145*lift))}
        for i in range(5):
            lag = (.012 + .023*i)*fps
            sweep = ease(f, push+lag, min(recoil,peak+lag))
            pitch = (8*load*(1-sweep)-3.8*sweep)*(1-ease(f,recoil+lag*.5,total))
            pose[f"tail_{i+1}"] = ([("x",pitch),("z",2.3*math.sin(math.pi*sweep))],O)
        tell = load*(1-.42*drive)*(1-.58*brace)*(1-reset)
        keys[f]=(pose,tell,"LINEAR","AUTO")
    keys[0]=({},0,"LINEAR","AUTO")
    keys[total]=({},0,"LINEAR","AUTO")
    return keys


def animate(rig, slug, body, attacks, unit, fps, lowest):
    """One action per attack plus an idle, laid out on one NLA track with markers.

    lowest(bones) measures the lowest posed vertex of the rigid parts on those bones.
    """
    scene = bpy.context.scene
    scene.render.fps, scene.render.fps_base = fps, 1.0
    ease = ("SINE", "EASE_IN_OUT")
    idle, slot = bake_action(rig, f"{slug}_Idle",
                             {0: ({}, 0, *ease), fps: (IDLE[body], .12, *ease), 2 * fps: ({}, 0, *ease)}, unit)
    clips = [("idle", idle, slot, [(0, "idle")], 2 * fps)]
    info = []
    for attack, motion in zip(attacks, choose_motions(body, attacks)):
        lib = MOTIONS[body][motion]
        strike, follow = lib["strike"], _scaled(lib["strike"], .96)
        if "plant" in lib:
            strike = follow = land(rig, strike, lib["plant"], unit, lambda: lowest(lib["strikers"]))
        w, a, r = phase_frames(attack, fps)
        hit = w + min(a-1, max(1, round(a * .4)))
        keys = {0: ({}, 0, "SINE", "EASE_OUT")}
        # Start the downswing during anticipation. Anchoring a full windup at
        # the first active frame forced long limbs to cross metres in two frames.
        seconds = {"slam": .54, "sweep": .46, "butt": .34, "tail": .44,
                   "swipe": .24, "snap": .19, "stab": .24, "rush": .27, "gore": .23}[motion]
        launch = min(w, max(1, round(.45*w), hit - round(seconds*fps)))
        if a == 1 and w > 1:
            launch = min(launch, w-1)
        if launch < hit:
            settle = round(launch * .8)
            if 0 < settle < launch:
                keys[settle] = (_scaled(lib["windup"], .94), .8, *ease)
            fall = ("SINE", "EASE_IN") if "plant" in lib else ease
            keys[launch] = (lib["windup"], 1, *fall)
        keys[w + a] = (follow, .3, *ease)
        keys[hit] = (strike, .55, "SINE", "EASE_IN_OUT")
        if "recover" in lib and r > 2:
            keys[w + a + max(1, round(r * .4))] = (lib["recover"], .1, *ease)
        keys[w + a + r] = ({}, 0, *ease)
        if body == "stalker" and motion == "gore" and w >= 4 and a >= 2 and r >= 3:
            launch = max(1, w - max(1, round(.17 * fps)))
            keys = rush_keys(w, a, r, hit, fps)
        action, slot = bake_action(rig, f"{slug}_Attack_{attack['id']}", keys, unit)
        marks = [(0, "windup"), (w, "strike"), (w + a, "recovery"), (w + a + r, "end")]
        for frame, label in marks:
            action.pose_markers.new(label).frame = frame
        for key in ("windup_s", "active_s", "recovery_s", "reach_m", "arc_deg"):
            action[key] = float(attack[key])
        action["motion"] = motion
        clips.append((attack["id"], action, slot, marks, w + a + r))
        info.append(dict(id=attack["id"], action=action.name, motion=motion, strikers=list(lib["strikers"]),
                         frames=dict(windup=w, active=a, recovery=r), launch=launch, hit=hit, reach_m=attack["reach_m"]))
    track = rig.animation_data.nla_tracks.new()
    track.name = "Showcase"
    cursor = 1
    for index, (label, action, slot, marks, length) in enumerate(clips):
        strip = track.strips.new(label, cursor, action)
        strip.action_slot = slot
        strip.extrapolation = "NOTHING"
        for frame, mark in marks:
            scene.timeline_markers.new("idle" if not index else f"{label}:{mark}", frame=cursor + frame)
        if index:
            info[index - 1]["start"] = cursor
        cursor += length + fps // 3
    scene.frame_start, scene.frame_end = 1, cursor - fps // 3
    scene.frame_set(1)
    return info
