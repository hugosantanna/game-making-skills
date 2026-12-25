"""Optional Blender test of the head builder, blink check and hair check. Needs the GNM weights named in references/face.md."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

FACE = Path(__file__).resolve().parents[1]/"skills/create-3d-character/scripts/face"
# A head and a hair shell with a known 15 mm between them
SPHERES = """import bpy, sys
bpy.ops.wm.read_factory_settings(use_empty=True)
for name, radius in (("Head", .11), ("Hair", .125)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=64, radius=radius, location=(0, 0, 1.6))
    bpy.context.object.name = name
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
"""

# The same head with its eyeballs too far forward, so they come through the lids
BULGE = """import bpy, sys
face = bpy.data.objects["Face"]
eyes = {v for p in face.data.polygons if 1 <= p.material_index <= 4 for v in p.vertices}
for key in face.data.shape_keys.key_blocks:
    for i in eyes:
        key.data[i].co.y -= .0025
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
"""


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("blender")
    cli.add_argument("weights", type=Path)
    cli.add_argument("output", type=Path, help="New folder")
    args = cli.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True)

    def blender(script, *values, file=None, code=0):
        cmd = [args.blender, "-b", "--factory-startup", "--disable-autoexec", "--offline-mode", "-t", "4", *([str(file)] if file else []),
               "--python-exit-code", "1", "-P", str(script), "--", *map(str, values)]
        done = subprocess.run(cmd, capture_output=True, encoding="utf8", errors="replace",
                              env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        if done.returncode != code:
            raise SystemExit(f"{script.name} returned {done.returncode}, expected {code}\n{done.stdout[-3000:]}\n{done.stderr[-3000:]}")
        return done.stdout+done.stderr

    def blink(label, value, code, model="head/Head.blend"):
        spec = json.loads((out/"head/blink.json").read_text(encoding="utf8"))
        spec["closed"]["keys"]["Face"] = dict.fromkeys(("eyes_closed_l", "eyes_closed_r"), value)
        (out/f"{label}.json").write_text(json.dumps(spec), encoding="utf8")
        blender(FACE/"check_blink.py", out/f"{label}.json", out/label, "--no-pictures", file=out/model, code=code)
        return json.loads((out/label/"blink-report.json").read_text(encoding="utf8"))

    def area(result):
        return sum(v["area_mm2"] for eye in result.values() for v in eye.values())

    (out/"person.json").write_text('{"head_000": 1.5, "head_003": -1.0}', encoding="utf8")
    (out/"wrong.json").write_text('{"nose": 1}', encoding="utf8")
    with tempfile.TemporaryDirectory() as raw:
        bad = Path(raw)/"bad.npz"
        bad.write_bytes(args.weights.read_bytes()[:-1]+b"x")
        assert "Unexpected weights" in blender(FACE/"gnm_head.py", bad, out/"refused", code=1)
        assert "Unknown identity" in blender(FACE/"gnm_head.py", args.weights, out/"refused", "--identity", out/"wrong.json", code=1)
        assert not (out/"refused").exists()
        spheres = Path(raw)/"spheres.py"
        spheres.write_text(SPHERES, encoding="utf8")
        blender(spheres, out/"spheres.blend")
        blender(FACE/"gnm_head.py", args.weights, out/"head", "--identity", out/"person.json")
        bulge = Path(raw)/"bulge.py"
        bulge.write_text(BULGE, encoding="utf8")
        blender(bulge, out/"bulge.blend", file=out/"head/Head.blend")
    head = json.loads((out/"head/head.json").read_text(encoding="utf8"))
    assert (head["vertices"], head["faces"], len(head["expressions"]), len(head["identity"])) == (17821, 17662, 68, 2), head
    assert .3 < head["height_m"] < .4
    assert max(head["closed_lid_lift_mm"].values()) > 0, "This face shape needs its lids lifted"
    master = hashlib.sha256((out/"head/Head.blend").read_bytes()).digest()
    shut = blink("shut", 1, 0)
    assert shut["passed"] and area(shut["stages"]["open"]) > 100 and area(shut["stages"]["closed"]) == 0
    ajar = blink("ajar", .7, 1)
    assert not ajar["passed"] and ajar["closes_at"] and ajar["closes_at"] > 1
    before, after = area(ajar["closed_before_smoothing"]), area(ajar["stages"]["closed"])
    assert after > before > 0, (before, after)
    still = blink("still", 0, 1)
    assert "does not cover more" in " ".join(still["problems"])
    bulging = blink("bulging", 1, 1, "bulge.blend")
    assert any("through a lid" in p for p in bulging["problems"]), bulging["problems"]
    assert hashlib.sha256((out/"head/Head.blend").read_bytes()).digest() == master, "A check changed the master"
    blender(FACE/"check_hair.py", out/"hair", "--hair", "Hair", "--head", "Head", file=out/"spheres.blend")
    hair = json.loads((out/"hair/hair-report.json").read_text(encoding="utf8"))
    lift = [v for view in hair["lift_mm"].values() for v in view.values()]
    assert len(lift) == 65 and all(abs(v-15) <= 1.5*hair["mm_per_pixel"] for v in lift), hair
    assert len(list((out/"hair").glob("*-grey.png"))) == 5
    print(f"Head built, blink passed when shut and failed when ajar ({before:.1f} mm2 before smoothing, {after:.1f} after), "
          f"hair height within {max(abs(v-15) for v in lift):.1f} mm of 15 mm")


if __name__ == "__main__":
    main()
