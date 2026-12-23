"""Exercise the ten skill boundaries without downloading original photographs."""

import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
RIO = ROOT / "examples/rio-1959"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(script, *args, error=None):
    if isinstance(script, str):
        (script,) = (ROOT / "skills").glob(f"*/scripts/{script}.py")
    result = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", script, *args], capture_output=True, encoding="utf-8"
    )
    if error is None:
        if result.returncode:
            raise AssertionError(result.stderr)
    elif not result.returncode or error not in result.stderr:
        raise AssertionError(f"Expected failure containing {error}: {result.stderr}")


class Inputs(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)

    def test_originals_are_optional_but_checked(self):
        source = self.path / "sources.json"
        run("sources", RIO / "sources.json", source)
        self.assertFalse(any(s["verified_local"] for s in read(source).values()))
        (self.path / "shop.jpg").write_bytes(b"wrong version")
        run("sources", RIO / "sources.json", self.path / "out", "--local", self.path, error="Changed bytes")

    def test_later_map_does_not_document_1959(self):
        brief, sources = self.path / "brief", self.path / "sources"
        run("brief", RIO / "brief.json", brief)
        run("sources", RIO / "sources.json", sources)
        changes = read(brief)["changes"]
        self.assertEqual([c["relation"] for c in changes], ["earlier", "later"])
        claims = read(RIO / "claims.json")
        claims[0]["status"] = "documented"
        run(
            "evidence",
            brief,
            sources,
            write(self.path / "claims", claims),
            self.path / "out",
            error="direct evidence",
        )

    def test_alternative_kit(self):
        drawing = dict(
            unit="m",
            radius=0,
            front=[4, 4],
            side=[3],
            heights=[5],
            levels=[0, 5],
            runs=dict(front=[0, 4, 8], side=[0, 3]),
            size=[8, 3, 5],
            sign_bays=1,
            layout=dict(front=[["arch", "arch"]], side=[["wall"]]),
        )
        kit = self.path / "kit"
        run("kit", write(self.path / "drawing", drawing), kit)
        self.assertEqual({v["kind"] for v in read(kit)["types"].values()}, {"arch", "wall"})
        self.assertEqual(len(read(kit)["instances"]), 3)

    def test_review_uses_saved_files_and_worst_error(self):
        camera = write(
            self.path / "camera",
            dict(
                photo=dict(size_px=[516, 401]),
                fit={"a": [1, 1]},
                check={"b": [10, 10], "c": [20, 20]},
                assumptions="",
                check_limit_px=8,
                fit_rms_px=0,
            ),
        )
        # Synthetic projection failure with a real pair of renders. No Blender dependency.
        for name in ("matched.png", "corner.png"):
            (self.path / name).write_bytes((RIO / name).read_bytes())
        master = self.path / "Corner.blend"
        master.write_bytes(b"fixture")
        write(
            self.path / "measurement.json",
            dict(
                camera_sha256=digest(camera),
                master_sha256=digest(master),
                images={k: digest(self.path / (k + ".png")) for k in ("matched", "corner")},
                projected={"a": [1, 1, 3], "b": [19, 10, 3], "c": [20, 20, 3]},
            ),
        )
        out = self.path / "review"
        run("review", camera, self.path, out, error="consistency check failed")
        report = read(out / "residuals.json")
        self.assertLess(report["check_rms_px"], 8)
        self.assertFalse(report["passed"])
        (self.path / "matched.png").write_bytes(b"replacement")
        run("review", camera, self.path, out, error="Render changed")
        master.write_bytes(b"new mesh")
        run("review", camera, self.path, out, error="Master changed")


@unittest.skipUnless(
    importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy"), "Requires NumPy and SciPy"
)
class Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.path = Path(folder.name)
        cls.out = cls.path / "study"
        run(RIO / "run.py", cls.out, "--prepare-only")
        cls.drawing = cls.out / "draw/blueprint.json"

    def test_handoffs(self):
        drawing, kit, camera = map(read, (self.drawing, self.out / "kit.json", self.out / "camera.json"))
        for value, expected in zip(drawing["size"], [21.2, 19.25, 22.8], strict=True):
            self.assertAlmostEqual(value, expected, places=6)
        self.assertEqual(len(kit["instances"]), 72)
        self.assertEqual(kit["blueprint_sha256"], digest(self.drawing))
        self.assertEqual(camera["blueprint_sha256"], digest(self.drawing))
        self.assertAlmostEqual(camera["fit_rms_px"], 1.86, places=2)
        self.assertEqual(len(camera["check"]), 5)
        self.assertEqual(
            read(self.out / "materials.json")["finishes"]["glass"]["basis"]["status"], "speculative"
        )
        run(RIO / "run.py", self.out, "--prepare-only", error="FileExistsError")

    def test_map_checks_are_independent(self):
        survey = read(RIO / "survey.json")
        survey["checks"][0] = survey["control"][0]
        run(
            ROOT / "skills/reconstruct-historical-map/scripts/survey.py",
            write(self.path / "bad-map", survey),
            self.out / "sources.json",
            self.path / "site",
            error="reused",
        )

    def test_out_of_scale_drawing(self):
        building = read(RIO / "building.json")
        building["front"][0] += 3
        run(
            "drawing",
            write(self.path / "bad-drawing", building),
            self.out / "site.json",
            self.out / "evidence.json",
            self.path / "draw",
            error="frontage",
        )

    def test_reserved_points_never_fit(self):
        marks = read(RIO / "camera.json")
        marks["check"]["front.2.2"][0] += 40
        solved = self.path / "new-camera"
        inputs = [self.drawing, self.out / "sources.json", solved]
        run("camera", write(self.path / "marks", marks), *inputs)
        before, after = read(self.out / "camera.json"), read(solved)
        for field in ("axes", "eye_m", "focal_px"):
            self.assertEqual(before[field], after[field])
        marks["check"].update(marks["fit"])
        run("camera", write(self.path / "marks", marks), *inputs, error="separate checks")
