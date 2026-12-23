"""Alternate FaceStudy for Edda: seven readable expressions in one 9.6 s loop. Blender CLI, run from the repository root.

blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P output/edda-expressions/expressions.py -- output/edda-v3/Character.blend
Writes Motion.blend, Motion.glb and motion.json beside this file. Refuses to overwrite them.
"""
from math import cos, pi
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/"skills/animate-model/scripts"))
import animate as A
import bpy
from mathutils import Vector

OFFSETS = dict(neutral=0, startled=32, irritated=78, skeptical=125, wink=169, warm=212, downcast=250, back=288)
HOLD = [(0, 14), (26, 40), (70, 88), (116, 135), (160, 178), (204, 224), (242, 260), (279, 288)]
# One value per hold. Head yaw, nod (+ down) and tilt in degrees, eyes relative to the head, then morph weights.
POSE = {
    "yaw":      (0, 1, -3, 6, -3, 0, -8, 0),
    "nod":      (0, -3, 3, -1.5, 1, -2, 7, 0),
    "tilt":     (0, 0, -1.5, -7, 5, 3, 2, 0),
    "eye_yaw":  (0, -1, 3, -6, 3, 0, -5, 0),
    "eye_down": (0, 2, -3, 1.5, -1, 1.5, 9, 0),
    "lids":     (0, 0, .14, .06, 0, 0, 0, 0),
    "Smile.L":  (0, 0, 0, .74, .82, .98, 0, 0),
    "Smile.R":  (0, 0, 0, 0, .32, .95, 0, 0),
    "Squint.L": (0, 0, .85, .12, .50, .72, .10, 0),
    "Squint.R": (0, 0, .85, .60, .15, .70, .10, 0),
    "BrowUp":   (0, 1, 0, .30, .35, .20, 0, 0),
    "BrowKnit": (0, 0, 1, .10, 0, 0, .75, 0),
    "LipPress": (0, 0, .95, .15, 0, 0, .30, 0),
}


def held(name, f):
    return A.glide(f, [(x, v) for (a, b), v in zip(HOLD, POSE[name]) for x in (a, b)])


def glance(name, f):
    """Eyes jump in three frames, just after the last hold and well ahead of the head."""
    keys = [(0, 0)]
    for (_, end), old, new in zip(HOLD, POSE[name], POSE[name][1:]):
        keys += [(end+2, old), (end+5, new)]
    return A.track(f, keys+[(288, 0)]) if keys[-1][0] < 288 else A.track(f, keys)


def expressions(g, t):
    f = t*288
    breath = (1-cos(6*pi*t))/2
    yaw, nod, tilt = (held(n, f) for n in ("yaw", "nod", "tilt"))
    g.shift = Vector((0, 0, -.006-.001*breath))*g.scale
    A.torso(g, (0, 0, .05*yaw), (.6-.4*breath, 0, .1*yaw), (-.8*breath, .1*tilt, .2*yaw),
            (.3+.4*nod, .45*tilt, .5*yaw), (.6+.5*breath+nod, tilt, yaw))
    g.look(glance("eye_yaw", f), glance("eye_down", f))
    for side, _ in A.SIDES:
        g.close(side, max(0, held("lids", f)))
    for start in (49, 104, 190, 231, 268):                     # shut three frames later
        g.blink(f, start)
    wink = A.track(f, [(156, 0), (161, 1), (175, 1), (182, 0)])
    g.close(".L", wink*(1-g.face[("Blink.L")]))
    for name in list(POSE)[6:]:
        g.face[name] = max(0, held(name, f))
    for side, _ in A.SIDES:                                      # shut lids must meet, not cross
        g.face["Squint"+side] *= 1-g.face["Blink"+side]
    for side, sign in A.SIDES:
        g.turn["Clavicle"+side] = A.spin(A.Y, -sign*.8*breath) @ g.rotation("Chest")
        g.arm(side, **A.hang(side, sign, forward=1+.4*breath, out=.5*breath, elbow=18+.8*breath))
        g.fingers(side, A.SOFT)
        g.leg(side, A.place_foot(g, side, Vector(), 0))


def inspect():
    """Reopen the master: weights at each offset, and lid skin that dips into a globe on any frame."""
    bpy.ops.wm.open_mainfile(filepath=str(HERE/"Motion.blend"), load_ui=False, use_scripts=False)
    face, rig, scene = bpy.data.objects["Face"], bpy.data.objects["Character"], bpy.context.scene
    A.activate(rig, bpy.data.actions["FaceStudy"])
    slot = face.data.materials.find("Skin")
    skin = sorted({v for p in face.data.polygons if p.material_index == slot for v in p.vertices})
    globe, watch, deepest = .0122*rig["height_m"]/1.69, {}, {}
    for side, _ in A.SIDES:
        c = rig.data.bones["Eye"+side].head_local
        watch[side] = [v for v in skin if (face.data.vertices[v].co-c).length < .02 and face.data.vertices[v].co.y < c.y-.004]
    named = {v: k for k, v in OFFSETS.items()}
    for f in range(289):
        scene.frame_set(f+1)
        mesh = face.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        for side, ids in watch.items():
            c = rig.pose.bones["Eye"+side].head
            depth = globe-min((mesh.vertices[v].co-c).length for v in ids)
            deepest[side] = max(deepest.get(side, (-1, 0)), (round(depth*1000, 2), f))
        if f in named or f == 52:
            print("POSE", f, named.get(f, "blink"), {k.name: round(k.value, 2) for k in face.data.shape_keys.key_blocks[1:] if k.value > .005})
    print("LID mm inside globe at worst (depth, offset)", deepest)


source = sys.argv[sys.argv.index("--")+1]
if any((HERE/n).exists() for n in ("Motion.blend", "Motion.glb", "motion.json")):
    raise FileExistsError("Motion files already exist here")
A.face_study = expressions
work = HERE/"_work"
sys.argv = [sys.argv[0], "--", source, str(work), "--clips", "FaceStudy"]
A.main()
for item in work.iterdir():
    item.rename(HERE/item.name)
work.rmdir()
inspect()
