"""Exercise the installed Claude skill in fresh Blender processes. Pass a Blender executable."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
LAMP = Path(os.environ.get("PROP_REFERENCE_PACK", ROOT / "examples/bronze-lamp")).resolve() / "manifest.json"
SKILL = "create-3d-prop"

# A hollow box with a hinged lid. Rest bounds are 20 x 12 x 10 centimeters.
FIXTURE = """
import bpy, sys, math
from pathlib import Path
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
group = bpy.data.collections.new("PROP")
scene.collection.children.link(group)
bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection.children["PROP"]
oak = bpy.data.materials.new("Oak")
oak.diffuse_color = (.31, .14, .056, 1)

def part(name, dims, pos, pivot=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=pos)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if pivot:
        for v in obj.data.vertices:
            v.co += Vector(pos) - Vector(pivot)
        obj.location = pivot
    obj.data.materials.append(oak)
    bevel = obj.modifiers.new("Softened corners", "BEVEL")
    bevel.width, bevel.segments = .0006, 2
    return obj

part("Base", (.20,.12,.01), (0,0,.005))
for sign in (-1,1):
    part("End", (.01,.12,.08), (sign * .095,0,.05))
    part("Side", (.18,.01,.08), (0,sign * .055,.05))
lid = part("Lid", (.20,.12,.01), (0,0,.095), (0,.06,.09))
lid.keyframe_insert(data_path="rotation_euler", frame=1)
lid.rotation_euler.x = -math.radians(85)
lid.keyframe_insert(data_path="rotation_euler", frame=24)
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(Path(sys.argv[-1]).resolve()))
"""


def run(*cmd, ok=True):
    done = subprocess.run(list(map(str, cmd)), capture_output=True, text=True, encoding="utf-8", errors="replace")
    if (done.returncode == 0) != ok:
        raise RuntimeError((done.stdout + "\n" + done.stderr)[-2400:])
    return done.stdout + done.stderr


def check(blender, work):
    def py(*args, **kwargs):
        return run(sys.executable, "-B", "-X", "utf8", *args, **kwargs)

    py(ROOT / "install.py", SKILL, "--claude", "--dest", work / "skills")
    scripts = work / "skills" / SKILL / "scripts"
    tool, reader = scripts / "blender_prop.py", scripts / "prop_inputs.py"

    def batch(script, *args, **kwargs):
        return run(blender, "-b", "--factory-startup", "--disable-autoexec", "--offline-mode",
                   "--python-exit-code", "1", "-P", script, "--", *args, **kwargs)

    rig = work / "lamp setup.blend"
    if LAMP.exists():
        batch(tool, "setup", LAMP, rig, "--pack-references")
        batch(tool, "setup", LAMP, rig, ok=False)
        batch(tool, "review", LAMP, rig, work / "empty", ok=False)
        print("Lamp camera guides reopened. An empty setup cannot pass as a model.")
    source = work / "box.json"
    spec = dict(name="Hinged box", references=[], front="Latch face", rest_state="Shut",
                contact="Base on bench", dimensions_cm=dict(width=20, depth=12, height=10),
                dimension_basis="Test design at rest")
    source.write_text(json.dumps(spec), encoding="utf-8")
    build = work / "build.py"
    build.write_text(FIXTURE, encoding="utf-8")
    model, out = work / "master.blend", work / "review"
    batch(build, model)
    old = hashlib.sha256(model.read_bytes()).hexdigest()
    quick = ("--size", 192, "--samples", 2, "--views", "front", "hero", "--floor", "--require-uv")
    batch(tool, "review", source, model, out, *quick, "--state", "open", 24, "hero")
    py(reader, source, "--verify", model, out)
    r = json.loads((out / "review.json").read_text(encoding="utf-8"))
    assert not r["errors"] and len(r["warnings"]) == 1 and "No photographic" in r["warnings"][0], r
    assert r["rest"]["dimensions_cm"] == spec["dimensions_cm"]
    assert r["states"]["open"]["dimensions_cm"]["height"] > 20
    assert len(r["rest"]["parts"]) == 6 and r["rest"]["triangles"] > 6 * 12
    assert [x["id"] for x in r["renders"]] == ["front", "hero", "open"]
    assert len(set(x["sha256"] for x in r["renders"])) == 3
    assert old == r["master_sha256"] == hashlib.sha256(model.read_bytes()).hexdigest()
    player = work / "hinge.html"
    batch(scripts / "hinge_test.py", model, player, "--open", 24)
    proof = json.loads(player.with_suffix(".json").read_text(encoding="utf-8"))
    assert abs(proof["angle_deg"] - 85) < .001 and proof["moving"] == ["Lid"]
    assert len(proof["fixed"]) == 5 and len(proof["frames_deg"]) == 9
    assert len(proof["surface_samples"]) == 13
    assert all(not s["intersections"] for s in proof["surface_samples"][1:])
    assert max(abs(a - b) for a, b in zip(proof["pivot_m"], [0,.06,.09])) < .00001
    assert proof["html_sha256"] == hashlib.sha256(player.read_bytes()).hexdigest()
    batch(scripts / "hinge_test.py", model, work / "invalid.html", "--open", 1, ok=False)
    batch(tool, "review", source, model, out, *quick, ok=False)
    (out / "open.png").write_bytes(b"stale")
    assert "Changed render" in py(reader, source, "--verify", model, out, ok=False)
    spec["dimensions_cm"]["width"] = 21
    source.write_text(json.dumps(spec), encoding="utf-8")
    bad = work / "bad"
    batch(tool, "review", source, model, bad, "--max-triangles", 10, "--views", "front", "--size", 128,
          "--samples", 1, "--clay", ok=False)
    mistakes = json.loads((bad / "review.json").read_text(encoding="utf-8"))["errors"]
    assert len(mistakes) == 2 and any("width" in t for t in mistakes) and any("budget" in t for t in mistakes)
    py(reader, source, "--verify", model, bad, ok=False)
    print("Metric size, opened hinge, evaluated bevels, UVs, renders, immutable master and negative cases passed.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="3d prop ") as tmp:
        check(sys.argv[1], Path(tmp))
