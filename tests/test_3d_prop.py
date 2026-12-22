"""The Blender handoff also runs on clean Python, before starting a 3D process."""

import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SKILL = "create-3d-prop"
READER = ROOT / "skills" / SKILL / "scripts" / "prop_inputs.py"
LAMP = Path(os.environ.get("PROP_REFERENCE_PACK", ROOT / "examples/bronze-lamp")).resolve()
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


class LampExample(unittest.TestCase):
    def test_lamp_master_and_interaction_are_the_same_revision(self):
        folder = ROOT / "examples" / "bronze-lamp-3d"
        record = json.loads((folder / "hinge.json").read_text(encoding="utf-8"))
        self.assertEqual(record["master"], "Lamp.blend")
        self.assertEqual(record["master_sha256"], sha((folder / "Lamp.blend").read_bytes()))
        self.assertEqual(record["html_sha256"], sha((folder / "hinge.html").read_bytes()))
        self.assertEqual(set(record["moving"]), {"Shell lid", "Lid stop under hinge", "Lid knuckle"})
        self.assertIn("Hinge pin", record["fixed"])
        self.assertEqual(len(record["fixed"]), 13)
        self.assertEqual(record["axis"], [0, 1, 0])
        self.assertAlmostEqual(record["angle_deg"], 95, places=3)
        self.assertEqual(record["frames_deg"][0], [1, 0])
        self.assertEqual(record["frames_deg"][-1], [24, 95])
        self.assertEqual(len(record["surface_samples"]), 13)
        self.assertFalse(any(sample["intersections"] for sample in record["surface_samples"]))


class PropInputs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="Blender and Claude ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "Río & Harbor"
        self.folder.mkdir()
        self.source = self.folder / "brief.json"
        self.image = self.folder / "workbench.png"
        self.image.write_bytes(PNG)
        self.ref = dict(view="front", file=self.image.name, kind="photo", role="form", note="One latch at right.",
                        credit="Fixture", rights="Private")
        self.brief = dict(name="Box", front="Lock plate.", rest_state="Shut.", contact="Two runners.",
                          dimensions_cm=dict(width=25), dimension_basis="Drawing.", references=[self.ref])
        write(self.source, self.brief)

    def run_cli(self, *options, ok=True, script=READER):
        proc = subprocess.run([sys.executable, "-B", "-S", "-X", "utf8", str(script), *map(str, options)],
                              cwd=self.root, capture_output=True, encoding="utf-8",
                              env=dict(os.environ, CLAUDE_CONFIG_DIR=str(self.root / "personal"),
                                       CODEX_HOME=str(self.root / "codex")))
        if ok:
            self.assertEqual(proc.returncode, 0, proc.stderr)
            return proc.stdout
        self.assertNotEqual(proc.returncode, 0, proc.stdout)
        self.assertNotIn("Traceback", proc.stderr)
        return proc.stderr

    def test_personal_claude_install_is_independent(self):
        out = self.run_cli(SKILL, "--claude", script=ROOT / "install.py")
        self.assertIn("/" + SKILL, out)
        copy = self.root / "personal/skills" / SKILL
        self.assertEqual((copy / "LICENSE").read_bytes(), (ROOT / "LICENSE").read_bytes())
        self.assertFalse((self.root / "codex").exists())
        self.run_cli(SKILL, "--claude", script=ROOT / "install.py", ok=False)
        self.assertEqual(self.run_cli(self.source, script=copy / "scripts/prop_inputs.py"),
                         self.run_cli(self.source))

    def test_loose_photo_preserves_measurements_and_origin(self):
        data = json.loads(self.run_cli(self.source))
        self.assertEqual(data["dimensions_cm"], {"width": 25})
        front = data["views"]["front"]
        self.assertEqual((front["kind"], front["angle"], front["sha256"]), ("photo", [0, 0], sha(PNG)))
        self.assertEqual(front["file"], "workbench.png")
        self.assertNotIn(str(self.root), str(data))
        write(self.source, {**self.brief, "references": []})
        self.assertFalse(json.loads(self.run_cli(self.source))["views"])

    def test_unsettled_unsafe_and_unsupported_inputs(self):
        b = self.brief
        (self.root / "outside.png").write_bytes(PNG)
        (self.folder / "bad.jpg").write_text("placeholder")
        for item in ({k: v for k, v in b.items() if k != "references"}, dict(b, dimension_basis=""),
                     dict(b, dimensions_cm={"depth": -5}), dict(b, dimensions_cm={"width": True}),
                     dict(b, dimensions_cm={"height": float("nan")}), dict(b, status="plan only"),
                     dict(b, references=[self.ref, self.ref])):
            write(self.source, item)
            self.run_cli(self.source, ok=False)
        for update in (dict(view="nul"), dict(view="bad/id"), dict(file="../outside.png"), dict(file="bad.jpg"),
                       dict(file="missing.png"), dict(target=dict(azimuth_deg=12, elevation_deg=91))):
            write(self.source, dict(b, references=[dict(self.ref, **update)]))
            self.run_cli(self.source, ok=False)

    def test_reject_swapped_pack_evidence(self):
        record = dict(shot=dict(id="front", group="Form", references=[], target=dict(azimuth_deg=0, elevation_deg=0)),
                      file=self.image.name, sha256=sha(PNG), inputs={}, source=self.ref["credit"], prompt=None,
                      note=self.ref["note"], provenance=dict(role="form", kind="photo", rights="Private"))
        pack = dict(subject="prop", schema=1, status="partial", missing=["back"], brief=self.brief, views=[record])
        write(self.source, pack)
        self.assertEqual(json.loads(self.run_cli(self.source))["missing"], ["back"])
        for update in (dict(sha256="0"*64), dict(inputs={"front": sha(PNG)}), dict(note="Edited"),
                       dict(provenance=dict(role="form", kind="photo", rights="Public"))):
            write(self.source, dict(pack, views=[dict(record, **update)]))
            self.run_cli(self.source, ok=False)

    def test_verify_binds_loose_images_and_model(self):
        summary = json.loads(self.run_cli(self.source))
        master = self.root / "fixture.blend"
        master.write_bytes(b"test file for fingerprint comparison")
        review = self.root / "review"
        review.mkdir()
        (review / "front.png").write_bytes(PNG)
        (review / "index.html").write_bytes(b"gallery")
        write(review / "review.json", dict(source_sha256=summary["source_sha256"], master_sha256=sha(master.read_bytes()),
                                          images_sha256=summary["images_sha256"], gallery_sha256=sha(b"gallery"),
                                          renders=[dict(id="front", file="front.png", sha256=sha(PNG))], errors=[]))
        args = [self.source, "--verify", master, review]
        self.run_cli(*args)
        self.image.write_bytes(PNG + b"swapped")
        self.assertIn("Reference images changed", self.run_cli(*args, ok=False))
        self.image.write_bytes(PNG)
        master.write_bytes(b"Different master")
        self.assertIn("master changed", self.run_cli(*args, ok=False))

    def test_blueprint_cross_checks_the_pack_and_its_images(self):
        record = dict(shot=dict(id="front", group="Form", references=[], target=dict(azimuth_deg=0, elevation_deg=0)),
                      file=self.image.name, sha256=sha(PNG), inputs={}, source=self.ref["credit"], prompt=None,
                      note=self.ref["note"])
        index = self.folder / "manifest.json"
        drawing, spec = self.folder / "blueprint.svg", self.folder / "blueprint.json"
        drawing.write_bytes(b'<svg xmlns="http://www.w3.org/2000/svg"/>')
        sheet = dict(unit="mm", schema=1, status="reference layout", dimensions_mm=dict(width=250),
                     origin="Floor", evidence=dict(width="specified"), features=[], caution="Unknown height",
                     views={"front": dict(id="front", sha256=sha(PNG)), "right": dict(id=None), "top": dict(id=None)})

        def save():
            write(spec, sheet)
            meta = dict(unit="mm", drawing=drawing.name, data=spec.name, status=sheet["status"],
                        sha256={p.name: sha(p.read_bytes()) for p in [spec, drawing]})
            write(index, dict(subject="prop", schema=1, status="complete", brief=self.brief, views=[record],
                              blueprint=meta))

        save()
        self.assertEqual(self.run_cli(index), self.run_cli(self.folder))
        self.assertEqual(json.loads(self.run_cli(index))["blueprint"]["dimensions_mm"], {"width": 250})
        drawing.write_bytes(b"swapped")
        self.assertIn("blueprint.svg", self.run_cli(index, ok=False))
        sheet["dimensions_mm"]["width"] = 25
        save()
        self.assertIn("millimeters disagree", self.run_cli(index, ok=False))
        sheet["dimensions_mm"]["width"] = 250
        sheet["views"]["front"]["sha256"] = "0"*64
        save()
        self.assertIn("Changed source", self.run_cli(index, ok=False))

    @unittest.skipUnless((LAMP / "manifest.json").is_file(), "Optional reference example")
    def test_full_lamp_handoff(self):
        data = json.loads(self.run_cli(LAMP))
        self.assertEqual(data["dimensions_cm"], dict(width=17.8, depth=7.8, height=18.4))
        if data["blueprint"]:
            self.assertEqual(data["blueprint"]["dimensions_mm"], dict(width=178, depth=78, height=184))
            self.assertEqual(data["blueprint"]["features"][0]["status"], "estimated")
        views = data["views"]
        self.assertEqual(sum(r["kind"] == "photo" for r in views.values()), 12)
        self.assertEqual(sum(r["kind"] == "generated" for r in views.values()), 6)
        self.assertEqual(views["hero"]["angle"], [-45, 30])
        self.assertIsNone(views["alternate"]["angle"])


if __name__ == "__main__":
    unittest.main()
