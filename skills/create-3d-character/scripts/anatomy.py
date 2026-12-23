"""Read MPFB2 CC0 body data as numbers. No MPFB program code is used."""
import gzip
import json
import numpy as np

# MakeHuman game_engine bones to the workwear-v2 rig
BONES = {"pelvis": "Hips", "spine_01": "Spine", "spine_02": "Spine", "spine_03": "Chest", "neck_01": "Neck",
         "head": "Head", "clavicle": "Clavicle", "upperarm": "UpperArm", "lowerarm": "Forearm", "hand": "Hand",
         "thigh": "Thigh", "calf": "Shin", "foot": "Foot", "ball": "Toe"}
FINGERS = ("thumb", "index", "middle", "ring", "pinky")


def rig_name(name):
    stem, side = (name[:-2], "."+name[-1].upper()) if name[-2:] in ("_l", "_r") else (name, "")
    if stem in BONES:
        return BONES[stem]+side
    for finger in FINGERS:
        if stem.startswith(finger):
            return finger.capitalize()+stem[-1]+side
    return None


class Anatomy:
    def __init__(self, folder, mature=.5, shape=.6):
        groups, corners, v, vt = {}, {}, [], []
        for line in (folder/"base.obj").read_text(encoding="utf8").splitlines():
            if line.startswith("v "):
                v.append(line.split()[1:4])
            elif line.startswith("vt "):
                vt.append(line.split()[1:3])
            elif line.startswith("g "):
                name = line.split()[1]
                group, corner = groups.setdefault(name, []), corners.setdefault(name, [])
            elif line.startswith("f "):
                pair = [x.split("/") for x in line.split()[1:]]
                group.append([int(x[0])-1 for x in pair])
                corner.append([int(x[1])-1 for x in pair])
        p = np.array(v, dtype=float)
        for age, fraction in [("old", mature), ("young", 1-mature)]:
            for label, weight in [("african-female-"+age, shape), ("caucasian-female-"+age, 1-shape),
                                  ("universal-female-"+age+"-averagemuscle-averageweight", 1)]:
                delta = np.array(gzip.decompress((folder/(label+".target.gz")).read_bytes()).split(), float).reshape(-1, 4)
                p[delta[:, 0].astype(int)] += fraction*weight*delta[:, 1:]
        body = np.unique(np.concatenate(groups["body"]))
        p = p[:, [0, 2, 1]]*[1, -1, 1]
        p[:, 2] -= p[body, 2].min()
        p *= 1.67/p[body, 2].max()
        self.p, self.groups, self.corners, self.vt = p, groups, corners, np.array(vt, float)
        self.rig = json.loads((folder/"rig.game_engine.json").read_bytes())
        raw = json.loads((folder/"weights.game_engine.json").read_bytes())["weights"]
        self.bones = []
        columns = {}
        for bone, pairs in raw.items():
            name = rig_name(bone)
            if name is None or not pairs:
                continue
            col = columns.setdefault(name, np.zeros(len(p)))
            pairs = np.array(pairs)
            np.add.at(col, pairs[:, 0].astype(int), pairs[:, 1])
        self.bones = list(columns)
        self.w = np.stack([columns[n] for n in self.bones], 1)
        self.w /= np.maximum(self.w.sum(1, keepdims=True), 1e-9)

    def joint(self, name, end="head"):
        spec = self.rig[name][end]
        ids = np.unique(np.concatenate(self.groups[spec["cube_name"]])) if spec["strategy"] == "CUBE" else spec["vertex_indices"]
        return self.p[ids].mean(axis=0)
