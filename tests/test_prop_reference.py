"""End-to-end prop skill tests. Exercise the CLI and the independently installed copy."""

import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zlib


ROOT = Path(__file__).resolve().parents[1]
NAME = "create-prop-reference"
TOOL = ROOT / "skills" / NAME / "scripts" / "reference_pack.py"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


def tiny_png(value):
    """Distinct one-pixel test fixtures, never part of the examples."""
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(bytes([0, value, 30, 60]))) + chunk(b"IEND", b""))


class PropTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.pack = self.root / "Ferry & Pier"
        self.path = self.root / "brief.json"
        self.photo = self.root / "private-name.png"
        self.photo.write_bytes(tiny_png(1))
        self.source = dict(id="bench", file=self.photo.name, kind="photo", role="form",
                           credit="User photograph", rights="Private", note="The pin is on the right.")
        self.brief = dict(references=[], name="Río & Co.", description="One ferry box.",
                          style=dict(kind="artistic", direction="Blue watercolor on chalk paper."),
                          front="The face with the offset latch.", rest_state="Lid shut.",
                          contact="Two runners touch the ground.", identity=["One pin on the right"],
                          assumptions=[], limitations=[], generator="Fixture")

    def cli(self, *args, tool=TOOL, ok=True, clean=True):
        proc = subprocess.run([sys.executable, "-B", *(["-S"] if clean else []), "-X", "utf8",
                               str(tool), *map(str, args)], cwd=self.root, capture_output=True, encoding="utf-8")
        if ok:
            self.assertEqual(proc.returncode, 0, proc.stderr)
            return proc.stdout
        self.assertNotEqual(proc.returncode, 0, proc.stdout)
        self.assertNotIn("Traceback", proc.stderr)
        return proc.stderr

    def init(self, scope="study", **kwargs):
        write(self.path, self.brief)
        return self.cli("init", self.pack, "--brief", self.path, "--set", scope, **kwargs)

    def record(self, key, color, *options, **kwargs):
        path = self.root / f"input-{color}.png"
        path.write_bytes(tiny_png(color))
        return self.cli("record", self.pack, key, path, "--note", f"Review of {key}",
                        *(options or ("--suggested",)), **kwargs)

    def test_first_choice_and_visual_style(self):
        del self.brief["references"]
        self.brief["style"] = None
        self.assertIn("reference", self.init(ok=False))
        self.brief["references"] = []
        for style in (None, {}, dict(kind="artistic", direction="stylized"), dict(kind="photo", direction="")):
            self.brief["style"] = style
            self.assertIn("style", self.init(ok=False))
        self.assertFalse(self.pack.exists())

    def test_declined_reference_and_preset_sizes(self):
        for scope, count in (("concept", 1), ("study", 5), ("modeling", 12), ("full", 17)):
            self.pack = self.root / scope
            self.init(scope)
            plan = json.loads(self.cli("plan", self.pack))
            self.assertEqual((plan["status"], len(plan["shots"])), ("plan only", count))
            self.assertEqual(plan["shots"][0]["references"], [])
            for shot in plan["shots"]:
                self.assertIn(self.brief["style"]["direction"], shot["prompt"])
            self.assertNotIn("State", [s["group"] for s in plan["shots"]])
            self.assertFalse((self.pack / "manifest.json").exists())
            self.init(scope, ok=False)

    def test_mobile_part_and_size_basis(self):
        self.brief.update(alternate_state="Lid open.", dimensions_cm=dict(height=8))
        self.init("full", ok=False)
        self.brief["dimension_basis"] = "Closed height from user."
        for invalid in ({"width": 0}, {"length": 12}, {"depth": True}, {"height": float("nan")}):
            self.brief["dimensions_cm"] = invalid
            self.init("full", ok=False)
        self.brief["dimensions_cm"] = {"height": 8}
        self.init("full")
        plan = json.loads(self.cli("plan", self.pack))
        self.assertEqual(len(plan["shots"]), 18)
        state = next(s for s in plan["shots"] if s["group"] == "State")
        self.assertIn("Lid open.", state["prompt"])
        self.assertNotIn("Lid shut.", state["prompt"])
        self.assertIn("Dimensions in the resting state only — height 8 cm", state["prompt"])
        self.assertIn(self.brief["contact"], state["prompt"])
        self.assertNotIn("target", state)
        self.assertIn("hero", state["references"])
        shots = read(self.pack / "shots.json")
        next(s for s in shots if s["id"] == "in-use")["state"] = "Lid lifted halfway."
        write(self.pack / "shots.json", shots)
        prompt = self.cli("prompt", self.pack, "in-use")
        self.assertIn("Lid lifted halfway.", prompt)
        self.assertNotIn("Lid shut.", prompt)

    def test_source_only_and_matched_views(self):
        style_image = self.root / "paper.png"
        style_image.write_bytes(tiny_png(2))
        source = dict(self.source, view="front")
        del source["id"]
        self.brief["references"] = [source, dict(self.source, id="paint", file="paper.png", kind="drawing",
                                                role="style", credit="Artist", note="Broad strokes.")]
        self.init()
        self.photo.unlink()
        plan = json.loads(self.cli("plan", self.pack))
        self.assertEqual(len(plan["shots"]), 6)
        shots = {s["id"]: s for s in plan["shots"]}
        self.assertEqual(shots["front"]["group"], "Form")
        self.assertEqual(shots["front"]["guide"], source["note"])
        self.assertEqual(shots["paint"]["group"], "Source")
        self.assertIsNone(shots["front"]["prompt"])
        self.assertEqual(shots["hero"]["references"], ["front", "paint"])
        self.assertIn("Image 2 = paint (style)", shots["hero"]["prompt"])
        self.assertNotIn(self.photo.name, json.dumps(plan))
        self.cli("prompt", self.pack, "front", ok=False)
        self.record("hero", 3)
        self.cli("build", self.pack, "--partial")
        self.cli("verify", self.pack, "--partial")
        self.cli("verify", self.pack, ok=False)
        self.cli("verify", self.pack, "--partial", "--require-modeling", ok=False)
        manifest = read(self.pack / "manifest.json")
        self.assertEqual(manifest["status"], "partial")
        self.assertEqual(manifest["coverage"]["Form"]["camera_frames"], ["front", "hero"])
        self.assertEqual(manifest["views"][2]["inputs"], {
            "front": hashlib.sha256(tiny_png(1)).hexdigest(), "paint": hashlib.sha256(tiny_png(2)).hexdigest()})
        self.assertEqual((self.pack / "images/front.png").read_bytes(), tiny_png(1))
        self.assertNotIn(str(self.root), json.dumps(manifest, ensure_ascii=False))
        self.assertNotIn(self.photo.name, (self.pack / "index.html").read_text(encoding="utf-8"))
        brief = read(self.pack / "brief.json")
        for updates in (dict(kind="other"), dict(rights="CC0"), dict(role="scale"), dict(url="https://example.org")):
            write(self.pack / "brief.json", dict(brief, references=[dict(brief["references"][0], **updates),
                                                                     brief["references"][1]]))
            self.assertIn("disagrees", self.cli("build", self.pack, "--partial", ok=False))
        write(self.pack / "brief.json", brief)
        (self.pack / "images/front.png").write_bytes(tiny_png(9))
        self.cli("build", self.pack, "--partial", ok=False)

    def test_unusable_reference_creates_no_pack(self):
        exact = {k: v for k, v in self.source.items() if k != "id"}
        for item in (dict(self.source, id="../host"), dict(self.source, id="hero"),
                     dict(self.source, url="javascript:alert(0)"), dict(self.source, rights=""),
                     dict(self.source, file="missing.png"), dict(self.source, view="front"),
                     dict(exact, view="hero", role="style"), dict(exact, view="absent")):
            self.brief["references"] = [item]
            self.init(ok=False)
            self.assertFalse(self.pack.exists())
        self.brief["references"] = [self.source, dict(self.source, id="again")]
        self.init(ok=False)
        self.assertFalse(self.pack.exists())

    def test_edited_plan_coverage_and_dependencies(self):
        self.init("modeling")
        path = self.pack / "shots.json"
        shots = read(path)
        first = shots[0]
        for invalid in ([dict(first, id="con")], [dict(first, id="../unsafe")],
                        [dict(first, references=["future"])], [first, first], [dict(first, group="Use")],
                        [dict(first, state="Open.")], [dict(first, target={"azimuth_deg": 0, "elevation_deg": -91})]):
            write(path, invalid)
            self.cli("plan", self.pack, ok=False)
        next(s for s in shots if s["id"] == "front-left")["target"]["azimuth_deg"] = 45
        next(s for s in shots if s["id"] == "bottom")["target"]["elevation_deg"] = 90
        write(path, shots)
        info = json.loads(self.cli("plan", self.pack))["coverage"]["Form"]
        self.assertEqual(info["missing_45deg"], [-45])
        self.assertEqual(set(info["missing_modeling"]), {"front-left", "bottom"})

    def test_full_neutral_turn_works_without_site_packages(self):
        self.init("modeling")
        self.record("front", 2, ok=False)
        for i, s in enumerate(read(self.pack / "shots.json")):
            self.record(s["id"], i + 1)
        self.cli("build", self.pack)
        self.cli("verify", self.pack, "--require-modeling")
        manifest = read(self.pack / "manifest.json")
        order = manifest["coverage"]["Form"]["camera_frames"]
        self.assertEqual(order, ["front", "front-right", "right", "rear-right", "back", "rear-left", "left",
                                 "front-left", "top", "hero", "low", "bottom"])
        self.assertEqual(manifest["coverage"]["Form"]["missing_modeling"], [])
        (self.pack / "HANDOFF.md").write_text("stale", encoding="utf-8")
        self.cli("verify", self.pack, ok=False)

    def test_blueprint_distinguishes_reference_layout_from_drawing(self):
        self.brief.update(dimensions_cm={"width": 20, "height": 10, "depth": 12},
                          dimension_basis="Design at rest.")
        self.init("concept")
        self.record("hero", 1)
        draft = self.pack / "drawing.json"
        write(draft, {})
        self.cli("build", self.pack)
        self.assertEqual(read(self.pack / "blueprint.json")["status"], "reference layout")
        self.cli("verify", self.pack, "--require-blueprint", ok=False)
        drawing = dict(bounds_mm=dict(width=200, height=100, depth=120),
                       evidence=dict(width="documented", depth="estimated"),
                       views={k: dict(outline=[f"M0 0 H{w} V{h} H0 Z"], basis="Design")
                              for k, w, h in (("front", 200, 100), ("right", 120, 100), ("top", 200, 120))},
                       features=[dict(label="Hinge", status="estimated", basis="Sketch", point_mm=[0, 60, 90]),
                                 dict(label="Pin", status="unknown", basis="Hidden")])
        write(draft, drawing)
        self.cli("build", self.pack)
        self.cli("verify", self.pack, "--require-blueprint")
        page = self.pack / "blueprint.svg"
        data = read(self.pack / "blueprint.json")
        self.assertEqual(data["dimensions_mm"], drawing["bounds_mm"])
        self.assertEqual(data["evidence"], dict(width="documented", height="specified", depth="estimated"))
        shapes = ET.parse(page).getroot()
        self.assertIn("200 mm", list(shapes.itertext()))
        self.assertIn("~120 mm", list(shapes.itertext()))
        self.assertEqual(sum(t.tag.endswith("circle") for t in shapes.iter()), 6)
        for filename, digest in read(self.pack / "manifest.json")["blueprint"]["sha256"].items():
            self.assertEqual(hashlib.sha256((self.pack / filename).read_bytes()).hexdigest(), digest)
        page.write_text("changed")
        self.cli("verify", self.pack, ok=False)
        for invalid in (dict(bounds_mm=dict(width=201, depth=120, height=100)),
                        dict(features=[dict(drawing["features"][0], point_mm=[112, 0, 0])]),
                        dict(features=[dict(drawing["features"][1], value_mm=3)]),
                        dict(views=dict(front=dict(basis="Test", outline=['M0 0 H2 V3 Z" onload="x'])))):
            write(draft, dict(drawing, **invalid))
            self.cli("build", self.pack, ok=False)

    def test_drawing_without_measurements_keeps_unknowns(self):
        self.init("concept")
        self.record("hero", 1)
        write(self.pack / "drawing.json", {})
        self.cli("build", self.pack)
        data = read(self.pack / "blueprint.json")
        self.assertEqual(data["dimensions_mm"], {})
        self.assertEqual(set(data["evidence"].values()), {"unknown"})
        self.cli("verify", self.pack, "--require-blueprint", ok=False)

    def test_review_integrity_and_exact_prompt(self):
        self.brief["references"] = [dict(self.source, note="A <script> mark.")]
        self.init("concept")
        prompt = self.root / "prompt.txt"
        exact = "Upper face visible.\nPreserve the pin."
        prompt.write_text(exact, encoding="utf-8")
        self.record("hero", 1, ok=False)
        self.record("hero", 2, "--prompt-file", prompt)
        self.record("hero", 3, ok=False)
        self.cli("build", self.pack)
        self.cli("verify", self.pack)
        self.assertEqual(read(self.pack / "manifest.json")["views"][1]["prompt"], exact)
        page = (self.pack / "index.html").read_text(encoding="utf-8")
        self.assertIn("Río &amp; Co.", page)
        self.assertIn("A &lt;script&gt; mark.", page)
        self.assertNotIn("{{", page)
        self.assertNotIn("A <script> mark.", page)
        path = self.pack / "records/hero.json"
        review = read(path)
        write(path, dict(review, inputs={}))
        self.cli("build", self.pack, ok=False)
        write(path, dict(review, note=""))
        self.cli("verify", self.pack, ok=False)
        write(path, review)
        (self.pack / "images/hero.png").write_bytes(tiny_png(2)[:-5])
        self.cli("build", self.pack, ok=False)

    def test_standalone_install_and_custom_example(self):
        dest = self.root / "skills"
        installer = ROOT / "install.py"
        self.cli(NAME, "--dest", dest, tool=installer)
        self.cli(NAME, "--dest", dest, tool=installer, ok=False)
        copy = dest / NAME
        self.assertEqual((copy / "LICENSE").read_bytes(), (ROOT / "LICENSE").read_bytes())
        tool = copy / "scripts" / TOOL.name
        plan = json.loads(self.cli("plan", ROOT / "examples/tide-bell", tool=tool))
        self.assertEqual(len(plan["shots"]), 3)
        self.assertIn(plan["shots"][-1]["framing"], plan["shots"][-1]["prompt"])
        self.init("concept", tool=tool)
        self.record("hero", 1, "--provided", "Reference from artist", tool=tool)
        self.cli("build", self.pack, tool=tool)
        self.cli("verify", self.pack, tool=tool)

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "The museum JPEGs require Pillow")
    def test_mixed_photographic_example(self):
        lamp = ROOT / "examples/bronze-lamp"
        self.cli("verify", lamp, "--require-modeling", "--require-blueprint", clean=False)
        manifest = read(lamp / "manifest.json")
        self.assertEqual(len(manifest["views"]), 18)
        photos = {r["view"] for r in manifest["brief"]["references"] if r["kind"] == "photo"}
        self.assertEqual(len(photos), 12)
        for r in manifest["views"]:
            if r["shot"]["id"] in photos:
                self.assertIsNone(r["prompt"])
            else:
                self.assertTrue(r["prompt"] and r["inputs"])
                self.assertTrue(set(r["inputs"]) <= photos)


if __name__ == "__main__":
    unittest.main()
