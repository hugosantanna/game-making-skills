"""Author Idle, Walk, SitDown, Wave, HeadTurn and FaceStudy on a clean workwear-v2 rig. Validate and export through Blender CLI.

Poses are solved in world space (metres, facing -Y) and baked to one key per frame.
Feet are placed first, then the pelvis, then the legs are solved to reach them.
"""
import argparse
import json
import math
from math import pi, sin, cos, radians, acos, degrees
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

FPS = 30
DURATION = {"Idle": 90, "Walk": 30, "SitDown": 54, "Wave": 72, "HeadTurn": 180, "FaceStudy": 288}
SIDES = ((".L", 1), (".R", -1))
FINGERS = ("Thumb", "Index", "Middle", "Ring", "Pinky")
RELAXED = {"Index": (1, 5, 4), "Middle": (3, 8, 5), "Ring": (6, 10, 6), "Pinky": (8, 12, 8), "Thumb": (0, 3, 8)}
SEAT_HEIGHT, SEAT_BEHIND = .395, .39
STANCE = .60
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))


def spin(axis, deg):
    return Quaternion(axis, radians(deg))


def ease(v):
    t = min(1, max(0, v))
    return t*t*(3-2*t)


def track(t, keys, loop=False):
    """Monotone cubic through (time, value) keys, so holds stay perfectly still."""
    if loop:
        keys = [(keys[-2][0]-1, keys[-2][1])]+list(keys)+[(keys[1][0]+1, keys[1][1])]
    x, y = [k[0] for k in keys], [k[1] for k in keys]
    if t <= x[0]:
        return y[0]
    if t >= x[-1]:
        return y[-1]
    slope = [(y[i+1]-y[i])/(x[i+1]-x[i]) for i in range(len(x)-1)]
    m = [0.]+[0. if a*b <= 0 else 2*a*b/(a+b) for a, b in zip(slope, slope[1:])]+[0.]
    i = max(k for k in range(len(x)-1) if x[k] <= t)
    h = x[i+1]-x[i]
    u = (t-x[i])/h
    return ((2*u**3-3*u**2+1)*y[i]+(u**3-2*u**2+u)*h*m[i]+(-2*u**3+3*u**2)*y[i+1]+(u**3-u**2)*h*m[i+1])


def glide(f, keys):
    """track() softened over a few frames, so turns start and stop without a jolt. Exact zero at both ends."""
    n = keys[-1][0]
    raw = lambda x: track(min(max(x, 0), n), keys)
    out = sum(raw(f+k)*w for k, w in ((-4, 1), (-2, 2), (0, 3), (2, 2), (4, 1)))/9
    return out*ease(f/3)*ease((n-f)/3)


def frame(a, b):
    """Rotation whose axes follow direction a and the part of b square to it."""
    a = a.normalized()
    b = (b-a*b.dot(a)).normalized()
    return Matrix((a, b, a.cross(b))).transposed().to_quaternion()


def carry(a0, b0, a1, b1):
    return frame(a1, b1) @ frame(a0, b0).inverted()


def twist_about(q, axis):
    """Signed angle of q around axis, in degrees."""
    a = 2*math.atan2(Vector((q.x, q.y, q.z)).dot(axis), q.w)
    return degrees((a+pi) % (2*pi)-pi)


class Figure:
    """Rest measurements plus the pose being solved. turn[name] is a world rotation away from rest."""

    def __init__(self, rig):
        self.rig = rig
        self.order = [b.name for b in rig.data.bones if not b.parent]
        for name in self.order:
            self.order += [c.name for c in rig.data.bones[name].children]
        self.head = {b.name: b.head_local.copy() for b in rig.data.bones}
        self.tail = {b.name: b.tail_local.copy() for b in rig.data.bones}
        self.parent = {b.name: b.parent.name if b.parent else None for b in rig.data.bones}
        self.rest = {b.name: b.matrix_local.to_quaternion() for b in rig.data.bones}
        self.scale = rig["height_m"]/1.70
        self.palm, self.point, self.bend, self.flex0 = {}, {}, {}, {}
        for side, sign in SIDES:
            across = self.head["Index1"+side]-self.head["Pinky1"+side]
            self.point[side] = (self.head["Middle1"+side]-self.head["Hand"+side]).normalized()
            n = self.point[side].cross(across).normalized()
            self.palm[side] = n if n.x*sign < 0 else -n              # palms face the body at rest
            u, f = self.dir("UpperArm"+side), self.dir("Forearm"+side)
            self.bend[side] = u.cross(f).normalized()
            self.flex0[side] = degrees(u.angle(f))
        self.clear()

    def dir(self, name):
        return (self.tail[name]-self.head[name]).normalized()

    def length(self, a, b):
        return (self.head[b]-self.head[a]).length

    def clear(self):
        self.turn, self.shift, self.face = {}, Vector(), {}

    def rotation(self, name):
        """World turn of a bone, inherited when it was not set."""
        while name and name not in self.turn:
            name = self.parent[name]
        return self.turn[name] if name else Quaternion()

    def at(self, name):
        """World position of a bone's head in the current pose."""
        up = self.parent[name]
        if up is None:
            return self.head[name].copy()
        place = self.at(up)+self.rotation(up) @ (self.head[name]-self.head[up])
        return place+self.shift if name == "Hips" else place

    def leg(self, side, ankle, toe_out=0.):
        """Two-bone solve with the knee held over the foot."""
        hip = self.at("Thigh"+side)
        a, b = self.length("Thigh"+side, "Shin"+side), self.length("Shin"+side, "Foot"+side)
        line = ankle-hip
        d = line.length
        if d > (a+b)*.99995:
            raise ValueError(f"Step exceeds leg reach by {d-a-b:.4f} m")
        sign = 1 if side == ".L" else -1
        ahead = Vector((sign*(.06+toe_out), -1, 0))
        ahead = (ahead-line*ahead.dot(line)/d**2).normalized()
        c = (a*a+d*d-b*b)/(2*a*d)
        knee = hip+line.normalized()*a*c+ahead*a*math.sqrt(max(0, 1-c*c))
        hinge0, hinge = X, ahead.cross(line).normalized()
        if hinge.dot(X) < 0:
            hinge = -hinge
        t0, s0 = self.head["Shin"+side]-self.head["Thigh"+side], self.head["Foot"+side]-self.head["Shin"+side]
        self.turn["Thigh"+side] = carry(t0, hinge0, knee-hip, hinge)
        self.turn["Shin"+side] = carry(s0, hinge0, ankle-knee, hinge)
        # The coat hem yields to a raised thigh and mostly ignores a trailing one
        hips = self.rotation("Hips")
        flex = -twist_about(self.turn["Thigh"+side] @ hips.inverted(), X)
        share = .22+.30*ease((flex+5)/20)+.48*ease((flex-22)/45)
        self.turn["Skirt"+side] = hips.slerp(self.turn["Thigh"+side], share)

    def arm(self, side, upper, flex, twist=0., hand=None, share=.6):
        """upper is a world turn. flex is the full elbow angle, twist turns the palm around the forearm."""
        self.turn["UpperArm"+side] = upper
        base = spin(upper @ self.bend[side], flex-self.flex0[side]) @ upper
        along = base @ self.dir("Forearm"+side)
        if hand is None:
            self.turn["Forearm"+side] = spin(along, twist*share) @ base
            self.turn["Hand"+side] = spin(along, twist) @ base
        else:
            full = twist_about(hand @ base.inverted(), along)
            self.turn["Forearm"+side] = spin(along, full*share) @ base
            self.turn["Hand"+side] = hand

    def reach(self, side, wrist, elbow_way, hand):
        """Solve the arm to a wrist position."""
        s = self.at("UpperArm"+side)
        a, b = self.length("UpperArm"+side, "Forearm"+side), self.length("Forearm"+side, "Hand"+side)
        line = wrist-s
        d = min(line.length, (a+b)*.9995)
        way = (elbow_way-line*elbow_way.dot(line)/line.length_squared).normalized()
        c = (a*a+d*d-b*b)/(2*a*d)
        elbow = s+line.normalized()*a*c+way*a*math.sqrt(max(0, 1-c*c))
        u, f = (elbow-s).normalized(), (s+line.normalized()*d-elbow).normalized()
        upper = carry(self.dir("UpperArm"+side), self.bend[side], u, u.cross(f))
        self.arm(side, upper, degrees(u.angle(f)), hand=hand)

    def fingers(self, side, amount, spread=0.):
        """amount per finger: degrees of extra curl for each joint. spread fans them apart."""
        fan = {"Index": 1, "Middle": .25, "Ring": -.5, "Pinky": -1.4, "Thumb": 1.6}
        up = self.rotation("Hand"+side)
        for finger in FINGERS:
            q = up
            for k in range(3):
                name = f"{finger}{k+1}{side}"
                axis = self.dir(name).cross(self.palm[side]).normalized()
                local = spin(axis, amount[finger][k])
                if k == 0 and spread:
                    lean = self.palm[side].cross(self.point[side])
                    toward = 1 if lean.dot(self.head["Index1"+side]-self.head["Pinky1"+side]) > 0 else -1
                    local = spin(self.palm[side], toward*fan[finger]*spread) @ local
                q = q @ local
                self.turn[name] = q

    def look(self, yaw, pitch):
        """Aim both globes relative to the head. Lids follow a lowered gaze."""
        for side, _ in SIDES:
            if "Eye"+side in self.head:
                self.turn["Eye"+side] = self.rotation("Head") @ spin(Z, yaw) @ spin(X, pitch)
            self.close(side, max(0, pitch)*.026)

    def close(self, side, amount):
        self.face["Blink"+side] = min(1, self.face.get("Blink"+side, 0)+amount)

    def blink(self, f, start, depth=1.):
        """Fast down, slower up: about a quarter of a second."""
        x = track(f-start, [(0, 0), (2.6, 1), (3.6, 1), (8.5, 0)])*depth
        for side, sign in SIDES:
            self.close(side, x*(1-self.face.get("Blink"+side, 0)))

    def morphs(self):
        """Weights for every target, with the lid held on the globe half way down."""
        out = dict(self.face)
        for side, _ in SIDES:
            b = out.get("Blink"+side, 0)
            out["LidRound"+side] = 4*b*(1-b)
        return out

    def write(self):
        for name in self.order:
            b = self.rig.pose.bones[name]
            up = self.rotation(self.parent[name]) if self.parent[name] else Quaternion()
            b.rotation_mode = "QUATERNION"
            b.rotation_quaternion = self.rest[name].inverted() @ (up.inverted() @ self.rotation(name)) @ self.rest[name]
            b.location = self.rest[name].inverted() @ self.shift if name == "Hips" else (0, 0, 0)


# Foot pitch through one cycle: heel strike, flat, heel off, toe off, swing
PITCH = [(0, -16), (.075, 0), (.34, 0), (.50, 17), (.60, 38), (.67, 44), (.80, 13), (.91, -12), (1, -16)]


def foot_path(p, stride):
    """Belt position, pitch and lift of one foot at phase p."""
    if p <= STANCE:
        return stride*(p-STANCE/2), track(p, PITCH, True), 0.
    u, h = (p-STANCE)/(1-STANCE), 1-STANCE
    a, b, v = stride*STANCE/2, -stride*STANCE/2, stride*h
    y = (2*u**3-3*u**2+1)*a+(u**3-2*u**2+u)*v+(-2*u**3+3*u**2)*b+(u**3-u**2)*v
    return y, track(p, PITCH, True), .040*sin(pi*u)**2


def place_foot(g, side, offset, pitch, lift=0., relax=0.):
    """Roll over the heel or the ball. The toes stay on the floor until relax lets them follow."""
    ankle, name = g.head["Foot"+side], "Foot"+side
    q = spin(X, pitch)
    pivot = g.head["Toe"+side] if pitch > 0 else Vector((ankle.x, .0736*g.scale, 0))
    g.turn[name] = q
    g.turn["Toe"+side] = spin(X, pitch*relax) if pitch > 0 else q
    return pivot+q @ (ankle-pivot)+offset+Vector((0, 0, lift))


def hang(side, sign, forward=0., out=0., elbow=17., twist=0.):
    """Arm hanging by the side. Positive forward swings it ahead."""
    return dict(upper=spin(X, -forward) @ spin(Y, sign*(6-out)), flex=elbow, twist=sign*twist)


def torso(g, hips, spine, chest, neck, head):
    for name, (x, y, z) in zip(("Hips", "Spine", "Chest", "Neck", "Head"), (hips, spine, chest, neck, head)):
        g.turn[name] = spin(Z, z) @ spin(Y, y) @ spin(X, x)


SOFT = {f: (3, 5, 3) for f in FINGERS}


def idle(g, t):
    a = 2*pi*t
    breath, sway = (1-cos(a))/2, sin(a)
    g.shift = Vector((.004*sway, 0, -.006-.0012*breath))*g.scale
    torso(g, (0, -.35*sway, .5*sway), (.6-.5*breath, -.1*sway, .4*sway), (-.9*breath, .2*sway, 0),
          (.3, .1*sway, -.8*sway), (.6+.6*breath, .2*sway, -1.6*sway))
    for side, sign in SIDES:
        g.turn["Clavicle"+side] = spin(Y, -sign*.9*breath) @ g.rotation("Chest")
        g.arm(side, **hang(side, sign, forward=1+.6*breath, out=.8*breath, elbow=18+1.0*breath))
        g.fingers(side, {f: tuple(v+1.5*breath for v in SOFT[f]) for f in FINGERS})
        g.leg(side, place_foot(g, side, Vector(), 0))
    g.blink(t*DURATION["Idle"], 52)


def walk(g, t, stride):
    a = 2*pi*t
    late = a-.30                                          # shoulders and arms trail the pelvis
    support = cos(2*pi*(t-STANCE/2))                      # +1 over the left foot, -1 over the right
    g.shift = Vector((.019*support, .004, -.021+.013*cos(4*pi*(t-STANCE/2))))*g.scale
    yaw, trunk = -6.*cos(a), 6.5*cos(late)
    torso(g, (2, 2.4*support, yaw), (3, .6*support, yaw*.35), (4, -1.2*support, trunk),
          (3, -.5*support, trunk*.45), (1+.5*cos(2*a), -.3*support, trunk*.12))
    for side, sign in SIDES:
        phase = (t+(sign < 0)*.5) % 1
        y, pitch, lift = foot_path(phase, stride)
        relax = ease((phase-STANCE)/.17)
        offset = Vector((-sign*.036*g.scale, y*g.scale, 0))
        ankle = place_foot(g, side, offset, pitch, lift*g.scale, relax)
        g.leg(side, ankle)
        swing = -sign*cos(late)                           # +1 when this arm is forward
        g.turn["Clavicle"+side] = spin(Z, sign*2*swing) @ g.rotation("Chest")
        g.arm(side, **hang(side, sign, forward=3+16*swing, out=1.5, elbow=25+11*swing, twist=8))
        g.fingers(side, {f: (9, 13, 8) for f in FINGERS})


def sit(g, t):
    f = t*DURATION["SitDown"]
    back = track(f, [(0, 0), (4, .015), (13, .36), (30, .93), (42, 1), (54, 1)])
    drop = track(f, [(0, 0), (4, .02), (13, .21), (30, .83), (43, 1), (54, 1)])
    lean = track(f, [(0, 0), (3, -1), (13, 27), (26, 41), (36, 33), (46, 12), (54, 6)])
    tilt = track(f, [(0, 0), (13, 15), (26, 24), (38, 10), (47, -7), (54, -9)])
    settle = track(f, [(0, 0), (40, 0), (45, 1), (50, -.25), (54, 0)])
    g.shift = Vector((0, SEAT_BEHIND*back, -.006-.381*drop-.004*settle))*g.scale
    torso(g, (tilt, 0, 0), (lean*.72+tilt*.28+settle, 0, 0), (lean+1.5*settle, 0, 0), (lean*.62, 0, 0), (lean*.20-2*settle, 0, 0))
    rest = ease((f-14)/28)                                # hands travel to the thighs
    lead = track(f, [(0, 0), (13, .7), (24, 1), (54, 1)])
    for side, sign in SIDES:
        g.leg(side, place_foot(g, side, Vector(), 0), toe_out=.05*back)
        g.turn["Clavicle"+side] = g.rotation("Chest")
        # Free arms swing forward as a counterweight
        g.arm(side, **hang(side, sign, forward=1+15*lead, out=1, elbow=18+17*lead, twist=14*lead))
        if rest > 0:
            loose = {n: g.turn[n+side].copy() for n in ("UpperArm", "Forearm", "Hand")}
            wrist0 = g.at("Hand"+side)
            hip, knee = g.at("Thigh"+side), g.at("Shin"+side)
            along = (knee-hip).normalized()
            up = (Z-along*along.z).normalized()
            wrist = hip+along*.262*g.scale+up*.104*g.scale+X*sign*.012*g.scale
            ahead = (along-X*sign*.20-up*.16).normalized()
            hand = carry(g.point[side], g.palm[side], ahead, -up-X*sign*.10)
            wrist = wrist0.lerp(wrist, rest)+up*.05*g.scale*sin(pi*rest)
            g.reach(side, wrist, Vector((sign*.75, .8, -.35)), loose["Hand"].slerp(hand, ease(rest*1.15)))
        flat = {n: tuple(SOFT[n][k]*(1-rest)+rest*(w-r) for k, (w, r) in enumerate(zip((9, 13, 5) if n != "Thumb" else (2, 2, 4), RELAXED[n])))
                for n in FINGERS}
        g.fingers(side, flat, spread=2.5*rest)


def wave(g, t):
    f = t*DURATION["Wave"]
    raised = track(f, [(0, 0), (3, 0), (17, .97), (22, 1), (47, 1), (55, .55), (68, .02), (72, 0)])
    elbow = track(f, [(0, 0), (2, 0), (14, .93), (20, 1), (49, 1), (58, .50), (69, .02), (72, 0)])
    palm = track(f, [(0, 0), (6, 0), (18, 1), (50, 1), (61, .25), (69, 0), (72, 0)])
    sweep = track(f, [(0, 0), (15, 0), (22, -.75), (29, 1), (36, -.8), (42, .75), (49, 0), (72, 0)])
    drag = track(f-1.5, [(0, 0), (15, 0), (22, -.75), (29, 1), (36, -.8), (42, .75), (49, 0), (70, 0)])
    look = track(f, [(0, 0), (8, 1), (50, 1), (66, 0), (72, 0)])
    g.shift = Vector((.010*raised, 0, -.006-.001*raised))*g.scale
    torso(g, (0, -.6*raised, -1*raised), (.6, -.4*raised, -1.5*raised), (-1.0*raised, 1.4*raised, -2.5*raised),
          (.3, 1.5*look, -2.2*look), (.6-1.2*look+1.2*sin(pi*ease((f-20)/12)), 4*look+.6*sweep, -3.5*look))
    for side, sign in SIDES:
        g.leg(side, place_foot(g, side, Vector(), 0))
    side, sign = ".L", 1
    g.turn["Clavicle"+side] = g.rotation("Chest").copy()
    g.arm(side, **hang(side, sign, forward=1, elbow=18))
    g.fingers(side, SOFT)
    side = ".R"
    g.turn["Clavicle"+side] = spin(Y, 7*raised) @ g.rotation("Chest")
    base = hang(side, -1, forward=1, elbow=18)
    u, d = Vector((-.150, -.105, -.195)).normalized(), Vector((.035+.052*sweep, -.070, .22)).normalized()
    target = carry(g.dir("UpperArm"+side), g.bend[side], u, u.cross(d))
    upper = base["upper"].slerp(target, raised)
    flex = base["flex"]+(degrees(u.angle(d))-base["flex"])*elbow
    g.arm(side, upper, flex)
    follow = g.turn["Hand"+side].copy()
    show = carry(g.point[side], g.palm[side], Vector((-.09+.36*drag, -.05, 1)), Vector((.06, -1, -.03)))
    g.arm(side, upper, flex, hand=follow.slerp(show, palm), share=.62)
    openness = {n: tuple(SOFT[n][k]*(1-palm)+palm*(w-RELAXED[n][k]) for k, w in enumerate((3, 5, 3) if n != "Thumb" else (-4, -2, 2)))
                for n in FINGERS}
    g.fingers(side, openness, spread=5.5*palm)


def face_study(g, t):
    """A quiet close-up: notice, look away, recognise, a restrained smile, back to rest."""
    f = t*DURATION["FaceStudy"]
    keys = lambda *k: glide(f, [(0, 0)]+list(k)+[(DURATION["FaceStudy"], 0)])
    a = 2*pi*t
    breath = (1-cos(3*a))/2
    yaw = keys((36, 0), (56, -5.5), (78, -5), (100, 1.5), (150, 2.2), (196, 1.2), (226, 3.2), (262, 0))
    nod = keys((44, 0), (70, -.8), (98, .5), (112, -1.6), (128, .6), (180, -.4), (226, 2.6), (258, .2))
    tilt = keys((60, .6), (110, 0), (146, 3.0), (188, 2.6), (232, .4), (262, 0))
    smile = keys((100, 0), (136, .78), (160, .92), (186, .80), (222, .16), (258, .0))
    chest = keys((60, -1), (110, .4), (150, .8), (226, .5))
    g.shift = Vector((.0015*chest, 0, -.006-.0010*breath))*g.scale
    torso(g, (0, 0, .2*chest), (.6-.4*breath, 0, .5*chest), (-.8*breath, .3*tilt*.3, 1.2*chest),
          (.3+.35*nod, .4*tilt, 1.2*chest+.4*yaw), (.6+.5*breath+nod, tilt, 1.2*chest+yaw))
    # Gaze jumps in two or three frames, then the head catches up
    s = track(f, [(0, 0), (33, 0), (36, -9), (54, -9), (57, -6.5), (74, -6), (77, -7), (86, -6), (89, 4), (100, 0), (118, -1.2), (121, -1.8),
                  (150, -2.2), (164, -2.2), (167, -.8), (196, -1.2), (206, -1.2), (209, 5), (228, 3), (240, 2.6), (243, -2.2), (262, 0), (288, 0)])
    v = track(f, [(0, 0), (33, 0), (36, 1.5), (74, .8), (86, .8), (89, -.4), (112, 1.2), (128, -.5), (164, 0), (206, .4), (209, 6.5), (232, 5.5), (240, 5),
                  (243, -.4), (262, 0), (288, 0)])
    g.look(s, v)
    for start, depth in ((22, 1), (85, 1), (152, .92), (204, .55), (239, 1), (247, .30)):
        g.blink(f, start, depth)
    lift = keys((92, 0), (106, .75), (124, .30), (170, .22), (214, 0))
    g.face.update({"Smile.R": .92*smile, "Smile.L": smile, "Squint.R": .62*smile, "Squint.L": .68*smile, "BrowUp": lift,
                   "BrowKnit": keys((40, 0), (60, .45), (84, .30), (100, 0), (214, 0), (230, .22), (256, 0)),
                   "LipPress": keys((56, 0), (72, .35), (92, 0), (206, 0), (224, .55), (244, .10), (262, 0))})
    for side, sign in SIDES:
        g.turn["Clavicle"+side] = spin(Y, -sign*.8*breath) @ g.rotation("Chest")
        g.arm(side, **hang(side, sign, forward=1+.4*breath, out=.5*breath, elbow=18+.8*breath))
        g.fingers(side, SOFT)
        g.leg(side, place_foot(g, side, Vector(), 0))


def head_turn(g, t):
    """Look over one side, through the camera and over the other. Eyes lead, neck and head share the turn."""
    f = t*DURATION["HeadTurn"]
    # The neck starts later and arrives later than the head. Each look lingers with a small drift.
    keys = [(0, 0), (4, 0), (42, 1), (50, 1.015), (58, .985), (90, 0), (132, -1), (140, -1.015), (148, -.985), (171, 0), (180, 0)]
    head = glide(f, keys)
    neck = glide(f-2.5, keys)
    chest = glide(f-5, keys)
    gaze = glide(f+5*ease(f/8)*ease((180-f)/8), keys)
    level, breath = head*head, (1-cos(4*pi*t))/2
    g.shift = Vector((.003*chest, 0, -.006-.0010*breath))*g.scale
    torso(g, (0, 0, .8*chest), (.6-.4*breath, 0, 2.2*chest), (-.7*breath, .4*chest, 6*chest),
          (.4+.8*level, 1.0*neck, 6*chest+19*neck), (.6+.5*breath+.9*level, 2.6*head, 6*chest+19*neck+30*head))
    g.look(max(-11., min(11., 34*(gaze-head))), 0)
    for start in (9, 66, 152):
        g.blink(f, start)
    for side, sign in SIDES:
        g.turn["Clavicle"+side] = spin(Y, -sign*.7*breath) @ g.rotation("Chest")
        g.arm(side, **hang(side, sign, forward=1+.4*breath, out=.5*breath, elbow=18+.8*breath))
        g.fingers(side, SOFT)
        g.leg(side, place_foot(g, side, Vector(), 0))


def pose(g, clip, t, stride):
    g.clear()
    if clip == "Idle":
        idle(g, t)
    elif clip == "Walk":
        walk(g, t, stride)
    elif clip == "SitDown":
        sit(g, t)
    elif clip == "FaceStudy":
        face_study(g, t)
    elif clip == "HeadTurn":
        head_turn(g, t)
    else:
        wave(g, t)
    g.write()


def face_keys():
    face = bpy.data.objects.get("Face")
    return face.data.shape_keys if face else None


def activate(rig, action):
    rig.animation_data.action = action
    slots = {s.target_id_type: s for s in action.slots} if action else {}
    if "OBJECT" in slots:
        rig.animation_data.action_slot = slots["OBJECT"]
    keys = face_keys()
    if keys:
        data = keys.animation_data_create() if not keys.animation_data else keys.animation_data
        data.action = action
        if "KEY" in slots:
            data.action_slot = slots["KEY"]


def author(rig, clip, stride):
    action = bpy.data.actions.new(clip)
    action.use_fake_user = True
    activate(rig, action)
    g, last, keys = Figure(rig), {}, face_keys()
    for i in range(DURATION[clip]+1):
        pose(g, clip, i/DURATION[clip], stride)
        for b in rig.pose.bones:
            q = b.rotation_quaternion.copy()
            if b.name in last and q.dot(last[b.name]) < 0:
                q.negate()
                b.rotation_quaternion = q
            last[b.name] = q
            b.keyframe_insert(data_path="rotation_quaternion", frame=i+1, group=b.name)
            if b.name == "Hips":
                b.keyframe_insert(data_path="location", frame=i+1, group=b.name)
        values = g.morphs()
        for block in keys.key_blocks[1:] if keys else ():
            block.value = min(1, max(0, values.get(block.name, 0)))
            block.keyframe_insert(data_path="value", frame=i+1)
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    for key in curve.keyframe_points:
                        key.interpolation = 'LINEAR'
    return action


def soles(obj):
    """Heel, middle and toe floor vertices for each boot."""
    names = {g.index: g.name for g in obj.vertex_groups}
    out = {}
    for side, sign in SIDES:
        found = {"heel": [], "flat": [], "toe": []}
        for v in obj.data.vertices:
            if v.co.z < .0004 and v.co.x*sign > 0:
                w = {names[k.group]: k.weight for k in v.groups}
                if w.get("Toe"+side, 0) > .999:
                    found["toe"].append(v.index)
                    found["flat"].append(v.index)
                elif w.get("Foot"+side, 0) > .999:
                    found["flat"].append(v.index)
                    if v.co.y > .066:
                        found["heel"].append(v.index)
        if not all(found.values()):
            raise ValueError("Missing sole weights")
        out[side] = found
    return out


def check(rig, clip, stride):
    """Measure the exported performance on the evaluated skin rather than on the controls."""
    scene = bpy.context.scene
    activate(rig, bpy.data.actions[clip])
    scale, obj = rig["height_m"]/1.70, bpy.data.objects["Body"]
    ground = soles(obj)
    seat = [v.index for v in obj.data.vertices if v.co.z < .98*scale and v.co.y > -.02 and abs(v.co.x) < .2 and v.co.z > .5]
    worst = sink = 0
    start = last = None
    peak = {}
    jump, yaws, rest = 0, [], rig.data.bones["Head"].matrix_local.to_quaternion()
    for i in range(DURATION[clip]+1):
        scene.frame_set(i+1)
        t = i/DURATION[clip]
        current = {p.name: p.matrix.copy() for p in rig.pose.bones}
        start = start or current
        for block in face_keys().key_blocks[1:] if face_keys() else ():
            peak[block.name] = max(peak.get(block.name, 0), round(block.value, 3))
        yaws.append(twist_about(current["Head"].to_quaternion() @ rest.inverted(), Z))
        if last:
            jump = max(jump, max((current[n].translation-last[n].translation).length for n in current))
        last = current
        points = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices
        for side, sign in SIDES:
            y, part, p = 0., "flat", 0
            if clip == "Walk":
                p = (t+(sign < 0)*.5) % 1
                y, pitch, _ = foot_path(p, stride)
                part = "flat" if abs(pitch) < .2 else "heel" if pitch < 0 else "toe"
            if p <= STANCE:
                shift = Vector((-sign*.036*scale if clip == "Walk" else 0, y*scale, 0))
                for k in ground[side][part]:
                    worst = max(worst, (points[k].co-obj.data.vertices[k].co-shift).length)
            sink = max(sink, max(-points[k].co.z for k in ground[side]["flat"]))
        if not math.isfinite(worst+jump):
            raise ValueError("Non-finite pose")
    if clip == "HeadTurn":
        reached = [max(range(len(yaws)), key=yaws.__getitem__), min(range(len(yaws)), key=yaws.__getitem__)]
        turned, centre = [yaws[k] for k in reached], yaws[len(yaws)//2]
    if worst > .003 or sink > .004:
        raise ValueError(f"{clip} contact slides {worst:.4f} m, sinks {sink:.4f} m")
    if clip != "SitDown" and any(abs(start[n][a][b]-current[n][a][b]) > 1e-4 for n in start for a in range(4) for b in range(4)):
        raise ValueError("Mismatched endpoints for "+clip)
    report = dict(duration_s=DURATION[clip]/FPS, loop=clip in ("Idle", "Walk", "HeadTurn", "FaceStudy"), travel_m=stride*scale if clip == "Walk" else 0,
                  foot_error_m=round(worst, 5), sole_sink_m=round(sink, 5), fastest_bone_m_per_frame=round(jump, 4))
    report["morph_peaks"] = {k: v for k, v in peak.items() if v > .001}
    if clip == "FaceStudy" and not (peak["Blink.R"] > .98 and .5 < peak["Smile.L"] < 1):
        raise ValueError("Expression keys were lost")
    if clip == "HeadTurn":
        report.update(turn_deg=[round(v, 1) for v in turned], turned_at_s=[round(k/FPS, 2) for k in reached])
        if not all(48 <= abs(v) <= 62 for v in turned) or turned[0]*turned[1] > 0 or abs(centre) > 8:
            raise ValueError(f"Head turn out of range {turned}, {centre:.1f} at the middle")
    if clip == "SitDown":
        under = [points[k].co.z for k in seat if abs(points[k].co.y-SEAT_BEHIND*scale) < .15*scale and abs(points[k].co.x) < .17*scale]
        report["seat_overlap_m"] = round(SEAT_HEIGHT*scale-min(under), 4)
    return report


VIEWS = dict(Idle=[(-35, (1, 46))], Walk=[(-90, (1, 6, 11, 16, 21, 26)), (0, (1, 9))],
             SitDown=[(-90, (1, 14, 22, 31, 45, 55)), (-38, (31, 55))], Wave=[(0, (10, 18, 23, 30, 37, 60)), (-50, (30,))],
             HeadTurn=[(0, (1, 24, 43, 57, 75, 91, 112, 133, 160))],
             FaceStudy=[(0, (1, 26, 48, 70, 107, 140, 161, 156, 218, 230)), (-35, (140,))])
HERO = dict(Idle=(-35, 19), Walk=(-70, 1), SitDown=(-90, 55), Wave=(0, 30), HeadTurn=(0, 43), FaceStudy=(0, 161))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--clips", choices=list(DURATION), nargs="+", default=list(DURATION))
    parser.add_argument("--stride-m", type=float)
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--fbx", action="store_true", help="also write centimetre FBX files for Unreal Engine")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    if len(set(args.clips)) != len(args.clips):
        raise ValueError("Duplicate clip")
    out = args.output.resolve()
    if out.exists():
        raise FileExistsError(f"Choose a new output folder, {out} exists")
    bpy.ops.wm.open_mainfile(filepath=str(args.source.resolve()), load_ui=False, use_scripts=False)
    rig = bpy.data.objects.get("Character")
    if not rig or rig.type != 'ARMATURE' or rig.get("profile") != "workwear-v2" or bpy.data.actions:
        raise ValueError("Expected a clean workwear-v2 master. Use a separate retargeting pass for other rigs.")
    scale = rig["height_m"]/1.70
    stride = .8 if args.stride_m is None else args.stride_m/scale
    if not .35 <= stride <= .92:
        raise ValueError("Choose a stride between 0.35 and 0.92 times the character height divided by 1.70")
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start, scene.frame_end = 1, max(DURATION[k] for k in args.clips)+1
    rig.animation_data_create()
    for name in args.clips:
        author(rig, name, stride)
    activate(rig, bpy.data.actions[args.clips[0]])
    scene.frame_set(1)
    out.mkdir(parents=True)
    path = str(out/"Motion.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
    rig, scene = bpy.data.objects["Character"], bpy.context.scene
    clips = {name: check(rig, name, stride) for name in args.clips}
    rig_bones = {b.name for b in rig.data.bones}
    if args.render:
        for name in args.clips:
            render_views(rig, out, name)
    # One track per clip on the skeleton and on the face, matched by name, so each GLB clip has both
    activate(rig, None)
    for block in face_keys().key_blocks[1:]:
        block.value = 0
    for owner, kind in ((rig, "OBJECT"), (face_keys(), "KEY")):
        for name in args.clips:
            action = bpy.data.actions[name]
            track_ = owner.animation_data.nla_tracks.new()
            track_.name = name
            strip = track_.strips.new(name, 1, action)
            strip.action_slot = next(s for s in action.slots if s.target_id_type == kind)
            strip.name = name
    scene.frame_set(1)
    bpy.ops.export_scene.gltf(filepath=str(out/"Motion.glb"), export_format='GLB', export_skins=True, export_animations=True,
                              export_animation_mode='NLA_TRACKS', export_force_sampling=True, export_frame_range=False,
                              export_anim_slide_to_zero=True, export_tangents=False)
    channels(out/"Motion.glb", args.clips)
    if args.fbx:
        export_fbx(out, path, args.clips)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = FPS
    bpy.ops.import_scene.gltf(filepath=str(out/"Motion.glb"))
    skins = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.find_armature()]
    if len(skins) < 2 or rig_bones-{b.name for b in skins[0].find_armature().data.bones}:
        raise ValueError("Missing reimported skin or bones")
    morphs = {k.name for o in skins if o.data.shape_keys for k in o.data.shape_keys.key_blocks[1:]}
    if "Blink.R" not in morphs or not any("key_blocks" in c.data_path for a in bpy.data.actions for l in a.layers
                                          for s in l.strips for b in s.channelbags for c in b.fcurves):
        raise ValueError("Missing reimported expressions")
    for name in args.clips:
        found = [a for a in bpy.data.actions if a.name.split("_")[0].split(".")[0] == name]
        if not found or abs((found[0].frame_range[1]-found[0].frame_range[0])/FPS-clips[name]["duration_s"]) > .01:
            raise ValueError("Reimported clip differs: "+name)
    report = dict(fps=FPS, clips=clips, axis="Blender -Y, glTF +Z", mode="in-place", rig="workwear-v2",
                  seat_height_m=SEAT_HEIGHT*scale, seat_center_behind_start_m=SEAT_BEHIND*scale)
    (out/"motion.json").write_text(json.dumps(report, indent=2), encoding="utf8")


def channels(path, clips):
    """Read the GLB itself: every clip must move both the skeleton and the expressions."""
    data = path.read_bytes()
    tree = json.loads(data[20:20+int.from_bytes(data[12:16], "little")])
    found = {a["name"]: {c["target"]["path"] for c in a["channels"]} for a in tree["animations"]}
    if sorted(found) != sorted(clips) or any("rotation" not in v for v in found.values()):
        raise ValueError(f"Unexpected GLB clips {found}")
    if any("weights" not in v for v in found.values()):
        raise ValueError(f"GLB clip without expression weights {found}")


def export_fbx(out, path, clips):
    """One bind-pose skeletal mesh and one file per clip. A copy in centimetres keeps every node scale at 1."""
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
    scene, rig = bpy.context.scene, bpy.data.objects["Character"]
    folder = out/"fbx"
    folder.mkdir()
    big = Matrix.Scale(100, 4)
    rig.data.transform(big)
    for o in scene.objects:
        if o.type == 'MESH':
            o.data.transform(big, shape_keys=True)
    for action in bpy.data.actions:
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for curve in bag.fcurves:
                        if curve.data_path.endswith("location"):
                            for key in curve.keyframe_points:
                                key.co.y *= 100
                                key.handle_left.y *= 100
                                key.handle_right.y *= 100
    scene.unit_settings.scale_length = .01
    rig.name = "Armature"                                    # Unreal drops this node, so Root stays the only root

    def save(name, meshes, animated):
        for o in scene.objects:
            o.select_set(o == rig or o.name in meshes)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.export_scene.fbx(filepath=str(folder/(name+".fbx")), use_selection=True, object_types={'ARMATURE', 'MESH'},
                                 add_leaf_bones=False, use_armature_deform_only=False, mesh_smooth_type='FACE', path_mode='STRIP',
                                 bake_anim=animated, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
                                 bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0)
    rig.data.pose_position = 'REST'
    for block in face_keys().key_blocks[1:]:
        block.value = 0
    activate(rig, None)
    save("SK_Edda", ("Body", "Face", "Hair"), False)
    rig.data.pose_position = 'POSE'
    for clip in clips:
        activate(rig, bpy.data.actions[clip])
        scene.frame_start, scene.frame_end = 1, DURATION[clip]+1
        scene.frame_set(1)
        save("AN_Edda_"+clip, ("Face",), True)


def render_views(rig, out, clip):
    """One hero pose plus the matched review frames. A plain block stands in for the stool."""
    scene, h = bpy.context.scene, rig["height_m"]
    activate(rig, bpy.data.actions[clip])
    for item in list(scene.objects):
        if item.type in {"CAMERA", "LIGHT"} or item.name.startswith("Seat"):
            bpy.data.objects.remove(item, do_unlink=True)
    scene.render.engine = "CYCLES"
    scene.cycles.samples, scene.cycles.use_denoising = 20, True
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.use_nodes = True
    back = scene.world.node_tree.nodes.get("Background")
    back.inputs[0].default_value, back.inputs[1].default_value = (.57, .61, .66, 1), .80
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 640, 880, 100
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    for x, y, z, energy in [(-2, -3, 3.8, 135), (2.4, -1.6, 2.2, 55), (1, 1.6, 3.5, 120)]:
        bpy.ops.object.light_add(type='AREA', location=(x, y, z))
        lamp = bpy.context.object
        lamp.data.energy, lamp.data.shape, lamp.data.size = energy, 'DISK', 2.4
        lamp.rotation_euler = (Vector((0, 0, h*.55))-lamp.location).to_track_quat('-Z', 'Y').to_euler()
    if clip == "SitDown":
        k = h/1.70
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, SEAT_BEHIND*k, (SEAT_HEIGHT-.02)*k), scale=(.40*k, .34*k, .04*k))
        bpy.context.object.name = "Seat"
    bpy.ops.object.camera_add()
    cam = scene.camera = bpy.context.object
    cam.data.type, cam.data.ortho_scale = 'ORTHO', h*1.12
    aim = .18 if clip == "SitDown" else 0
    middle, away = Vector((0, aim, h*.5)), h*.54
    if clip in ("HeadTurn", "FaceStudy"):                    # portrait framing
        middle, away, cam.data.ortho_scale = Vector((0, 0, h*.895)), h*.90, h*.30
    for label, a, frame_no in [("pose", *HERO[clip])]+[(f"{'side' if a == -90 else 'front' if a == 0 else 'angle'}-{n:02d}", a, n)
                                                         for a, frames in VIEWS[clip] for n in frames]:
        scene.frame_set(frame_no)
        cam.location = (4*sin(radians(a)), aim-4*cos(radians(a)), away)
        cam.rotation_euler = (middle-cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(out/(clip+"-"+label+".png"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
