"""Stage boundaries and offline animation checks. These tests do not run Blender."""
import copy
import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"


def load_module(skill, name):
    source = SKILLS / skill / "scripts" / (name + ".py")
    spec = importlib.util.spec_from_file_location(name, source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


board = load_module("animate-reference", "storyboard")
viewer = load_module("animate-implement", "viewer")
PLAN = SKILLS / "animate-reference/references/performance.json"


def fake_glb(name="Walk", duration=1, image=None):
    # Only the timing metadata read by the viewer's preflight.
    data = {
        "skins": [{}], "accessors": [{"min": [0], "max": [duration]}],
        "animations": [{"name": name, "samplers": [{"input": 0}]}],
        "images": [{"uri": image}] if image else [],
    }
    body = json.dumps(data).encode()
    body += b" " * (-len(body) % 4)
    return struct.pack("<4sIII4s", b"glTF", 2, len(body)+20, len(body), b"JSON") + body


class AnimationWorkflow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.plan = json.loads(PLAN.read_text(encoding="utf8"))

    def test_three_standalone_roles(self):
        for skill, lead, path in [
            ("animate-reference", "The user decides who does each step", "storyboard.py"),
            ("animate-model", "The user decides who does each step", "animate.py"),
            ("animate-implement", "The user decides who does each step", "viewer.py"),
        ]:
            root = SKILLS / skill
            self.assertIn(lead, (root/"SKILL.md").read_text(encoding="utf8"))
            self.assertIn("$"+skill, (root/"agents/openai.yaml").read_text(encoding="utf8"))
            self.assertTrue((root / "scripts" / path).is_file())
            if skill != "animate-model":
                self.assertFalse(any("import bpy" in f.read_text(encoding="utf8")
                                     for f in (root / "scripts").glob("*.py")))

    def test_storyboard(self):
        board.build(PLAN, ROOT/"examples", self.tmp/"board")
        data = json.loads((self.tmp/"board/report.json").read_text(encoding="utf8"))
        self.assertEqual(data["missing_art"], [])
        self.assertEqual(len(data["art_sha256"]), 3)
        html = (self.tmp/"board/index.html").read_text(encoding="utf8")
        self.assertEqual(html.count("<article>"), 4)
        self.assertIn("Seat top 39.5 cm", html)
        with self.assertRaises(FileExistsError):
            board.build(PLAN, ROOT/"examples", self.tmp/"board")

    def test_unillustrated_plan_is_explicit(self):
        self.plan["character"] = "<name>"
        page, report = board.render(self.plan, self.tmp)
        self.assertIn("Draft", page)
        self.assertIn("&lt;name&gt;", page)
        self.assertEqual(list(self.plan["clips"]), report["missing_art"])

    def test_invalid_beat_maps(self):
        for field, bad in [("duration_s", -1), ("duration_s", 1.222),
                           ("loop", 1), ("travel_m", float("nan")),
                           ("beats", [[1, "late"], [30, "end"]]),
                           ("beats", [[0, "start"], [3, "one"], [3, "two"], [30, "end"]])]:
            with self.subTest(field=field):
                plan = copy.deepcopy(self.plan)
                plan["clips"]["Walk"][field] = bad
                with self.assertRaises(ValueError):
                    board.validate(plan)

    def test_image_paths(self):
        self.plan["clips"]["Idle"]["art"] = "../other.png"
        with self.assertRaisesRegex(ValueError, "inside"):
            board.render(self.plan, self.tmp)

    def report(self, **edits):
        data = {"fps": 30, "mode": "in-place", "seat_height_m": .395, "clips": {
            "Walk": {"loop": True, "duration_s": 1.0, "travel_m": .8},
        }}
        data.update(edits)
        path = self.tmp / "motion.json"
        path.write_text(json.dumps(data), encoding="utf8")
        return path

    def test_report_controls(self):
        data = viewer.playback(fake_glb(), self.report())
        self.assertEqual(data["clips"]["Walk"], {"duration": 1.0, "loop": True, "travel": .8})
        self.assertEqual(data["seat_height_m"], .395)
        data = viewer.playback(fake_glb(), self.report(mode="root-motion"))
        self.assertEqual(data["clips"]["Walk"]["travel"], 0)

    def test_mismatched_export_rejected(self):
        for glb in [fake_glb("Idle"), fake_glb(duration=1.2), b"not a glb", fake_glb()[:-1],
                    fake_glb(image="external.png")]:
            with self.assertRaises(ValueError):
                viewer.playback(glb, self.report())
        with self.assertRaises(ValueError):
            viewer.playback(fake_glb(), self.report(fps=0))


if __name__ == "__main__":
    unittest.main()
