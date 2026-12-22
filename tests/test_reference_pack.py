"""End-to-end CLI tests, including a clean Python without site packages."""

import base64
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
NAME = "create-character-reference"
TOOL = ROOT / "skills" / NAME / "scripts" / "reference_pack.py"
# Valid one-pixel PNG for byte-preservation tests only.
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, obj):
    path.write_text(json.dumps(obj), encoding="utf-8")


class PackTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "Río study"
        self.source = self.root / "reference.png"
        self.source.write_bytes(PNG)
        self.brief = self.root / "brief.json"
        self.design = dict(name="Río & Co.", description="An adult courier.",
                           style=dict(kind="artistic", direction="Cut paper in dark green and orange"),
                           identity=["One orange satchel"], generator="Fixture",
                           assumptions=[], limitations=[])
        write(self.brief, self.design)

    def command(self, *args, tool=TOOL, ok=True):
        result = subprocess.run([sys.executable, "-B", "-S", "-X", "utf8", str(tool), *map(str, args)],
                                cwd=self.root, encoding="utf-8", capture_output=True)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Traceback", result.stderr)
        return result.stderr

    def init(self, scope="study", **kwargs):
        return self.command("init", self.folder, "--brief", self.brief, "--set", scope, **kwargs)

    def front(self):
        self.command("record", self.folder, "head-front", self.source, "--note", "A <script> mark",
                     "--provided", "Original supplied by the artist")

    def test_unresolved_style_creates_no_pack(self):
        for style in [None, {}, {"kind": "artistic", "direction": "stylized"},
                      {"kind": "artistic", "direction": "  "}, {"kind": "cinematic", "direction": "HD"}]:
            write(self.brief, {**self.design, "style": style})
            self.init(ok=False)
            self.assertFalse(self.folder.exists())

    def test_full_plan_and_existing_folder(self):
        self.init("full")
        self.init("full", ok=False)
        plan = json.loads(self.command("plan", self.folder))
        self.assertEqual(plan["status"], "plan only")
        self.assertEqual(len(plan["shots"]), 38)
        self.assertFalse((self.folder / "manifest.json").exists())
        self.assertEqual({x["group"] for x in plan["shots"]}, {"Head", "Body", "Detail", "Motion", "Expression"})
        for shot in plan["shots"]:
            self.assertIn(self.design["style"]["direction"], shot["prompt"])

    def test_modeling_camera_directions_and_frame_order(self):
        self.init("modeling")
        plan = json.loads(self.command("plan", self.folder))
        self.assertEqual(len(plan["shots"]), 22)
        shots = {s["id"]: s for s in plan["shots"]}
        for group in ("Head", "Body"):
            coverage = plan["coverage"][group]
            ids = coverage["camera_frames"]
            self.assertEqual(coverage["missing_45deg"], [])
            self.assertEqual(len(ids), 11)
            self.assertEqual([shots[key]["target"]["azimuth_deg"] for key in ids[:8]],
                             [0, 45, 90, 135, 180, -135, -90, -45])
            elevations = {shots[key]["target"]["elevation_deg"] for key in ids[8:]}
            self.assertTrue(min(elevations) < 0 < max(elevations))
            self.assertEqual(set(ids), {k for k in shots if shots[k]["group"] == group})
        self.assertEqual(shots["head-crown"]["target"]["elevation_deg"], 90)

    def test_camera_gaps_are_detected_independently_of_image_count(self):
        self.init("modeling")
        path = self.folder / "shots.json"
        shots = read(path)
        target = next(s["target"] for s in shots if s["id"] == "body-rear-left")
        target["azimuth_deg"] = 135
        write(path, shots)
        report = json.loads(self.command("plan", self.folder))["coverage"]
        self.assertEqual(report["Body"]["missing_45deg"], [-135])
        self.assertEqual(report["Head"]["missing_45deg"], [])
        target["elevation_deg"] = 91
        write(path, shots)
        self.command("plan", self.folder, ok=False)

    def test_nonhuman_plan_supports_collage_and_explicit_framing(self):
        plan = json.loads(self.command("plan", ROOT / "examples" / "rill"))
        self.assertEqual(len(plan["shots"]), 3)
        for shot in plan["shots"]:
            self.assertIn("watercolor paper collage", shot["prompt"])
            self.assertIn(shot["framing"], shot["prompt"])
            self.assertNotIn("waist", shot["prompt"])
            self.assertNotIn("or collage", shot["prompt"])

    def test_incomplete_and_wrong_input_order(self):
        self.init("portrait")
        self.command("build", self.folder, "--partial", ok=False)
        self.command("record", self.folder, "head-profile-right", self.source, "--suggested",
                     "--note", "A very small ear", ok=False)
        self.front()
        self.command("build", self.folder, ok=False)
        self.command("build", self.folder, "--partial")
        self.command("verify", self.folder, ok=False)
        self.command("verify", self.folder, "--partial")
        self.assertIn("Missing neutral modeling directions", self.command(
            "verify", self.folder, "--partial", "--require-modeling", ok=False))
        m = read(self.folder / "manifest.json")
        self.assertEqual((m["status"], len(m["missing"])), ("partial", 4))
        self.assertEqual(m["views"][0]["source"], "Original supplied by the artist")

    def test_unique_review_and_immutable_original(self):
        self.init()
        self.front()
        for key in ["head-front", "body-front"]:
            self.command("record", self.folder, key, self.source, "--note", "duplicate", "--suggested", ok=False)
        original = self.folder / "images/head-front.png"
        self.assertEqual(original.read_bytes(), PNG)
        original.write_bytes(PNG[:-6])
        self.command("build", self.folder, "--partial", ok=False)

    def test_unsafe_id_and_reference_cycle(self):
        self.init()
        path = self.folder / "shots.json"
        shot = read(path)[0]
        for broken in ([dict(shot, id="../other")], [dict(shot, id="con")], [shot, shot],
                       [dict(shot, references=[shot["id"]])], [dict(shot, references=["absent"])]):
            write(path, broken)
            self.command("plan", self.folder, ok=False)
        self.assertFalse((self.root / "other.png").exists())

    def test_original_prompt_and_static_gallery(self):
        self.init()
        path = self.folder / "shots.json"
        write(path, read(path)[:1])
        exact = "A revised portrait. Keep the orange satchel."
        prompt = self.root / "prompt.txt"
        prompt.write_text(exact, encoding="utf-8")
        self.command("record", self.folder, "head-front", self.source, "--note", "A <script> mark", "--prompt-file", prompt)
        self.command("build", self.folder)
        self.command("verify", self.folder)
        m = read(self.folder / "manifest.json")
        view = m["views"][0]
        self.assertEqual(view["prompt"], exact)
        self.assertEqual(view["sha256"], sha256(PNG).hexdigest())
        self.assertEqual((view["width"], view["height"]), (1, 1))
        self.assertNotIn(str(self.root), str(m))
        page = (self.folder / "index.html").read_text(encoding="utf-8")
        self.assertIn("Río &amp; Co.", page)
        self.assertIn("A &lt;script&gt; mark", page)
        self.assertNotIn("A <script> mark", page)
        self.assertFalse("{{" in page)
        (self.folder / "HANDOFF.md").write_text("Stale", encoding="utf-8")
        self.command("verify", self.folder, ok=False)

    def test_supplied_height_needs_basis(self):
        write(self.brief, dict(self.design, height_cm=170))
        self.init(ok=False)
        write(self.brief, dict(self.design, height_cm=170, height_basis="Character brief"))
        self.init()
        self.assertEqual(read(self.folder / "brief.json")["height_cm"], 170)

    def test_install_one_skill_without_overwriting(self):
        dest = self.root / "skills"
        install = ROOT / "install.py"
        self.command("../other", "--dest", dest, tool=install, ok=False)
        self.command(NAME, "--dest", dest, tool=install)
        self.assertEqual((dest / NAME / "LICENSE").read_bytes(), (ROOT / "LICENSE").read_bytes())
        self.assertFalse((dest / NAME / "examples").exists())
        self.command(NAME, "--dest", dest, tool=install, ok=False)
        self.command("init", self.folder, "--brief", self.brief, tool=dest / NAME / "scripts" / TOOL.name)


if __name__ == "__main__":
    unittest.main()
