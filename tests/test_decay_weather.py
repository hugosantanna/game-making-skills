"""Behavior checks for the facade baker and weather compiler."""
from pathlib import Path
import importlib.util
import itertools
import tempfile
import unittest

import numpy as np
from PIL import Image


def script(skill, name):
    path = Path(__file__).resolve().parents[1] / "skills" / skill / "scripts" / (name + ".py")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


decay = script("create-building-decay", "decay")
weather = script("create-dynamic-weather", "weather")


class Studies(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def bake(self, name, **values):
        dest = self.root / name
        decay.build(dict(decay.SAMPLE, ppm=48) | values, dest)
        return {p.stem: np.asarray(Image.open(p)) for p in dest.glob("*.png")}

    def test_protection(self):
        m = self.bake("wall")
        surface = m["surface"]
        active = surface[:, :, 2] > 0
        self.assertFalse(m["damage"][~active].any())
        self.assertTrue(m["damage"][active].any())
        self.assertEqual(list(surface[96, 96]), [0, 0, 0, 0])  # opening
        self.assertEqual(list(surface[72, 160]), [0, 0, 0, 255])  # protected
        self.assertEqual(list(surface[170, 24]), [0, 255, 255, 255])  # sheltered repair
        self.assertEqual(list(surface[38, 310]), [255, 0, 255, 255])

    def test_clean_and_repeat(self):
        self.assertFalse(self.bake("clean", wear=0)["damage"].any())
        a, b = self.bake("a"), self.bake("b")
        for k in a:
            np.testing.assert_array_equal(a[k], b[k])
        self.assertFalse(np.array_equal(a["damage"], self.bake("c", seed=7)["damage"]))

    def test_no_streak_below_opening(self):
        img = self.bake("stop", leaks=[[2, 3.97, .5]], wear=1)["damage"]
        self.assertGreater(img[15, 96, 0], 0)
        self.assertEqual(img[149, 96, 0], 0)

    def test_invalid_extents_and_no_overwrite(self):
        with self.assertRaises(ValueError):
            self.bake("bad", openings=[[7, 1, 2, 1]])
        self.bake("saved")
        with self.assertRaises(FileExistsError):
            self.bake("saved")

    def test_response(self):
        frames = list(weather.timeline(weather.SAMPLE))
        self.assertEqual(len(frames), 721)
        self.assertTrue(all(0 <= f[k] <= 1 for f,k in itertools.product(frames, ("ground","wall","pool"))))
        self.assertGreater(frames[50]["ground"], frames[50]["pool"])
        self.assertGreater(frames[160]["pool"], 0)
        self.assertEqual(frames[230]["rain"], 0)
        for key in ("wall","ground","pool"):
            self.assertGreater(frames[230][key], frames[350][key])
            self.assertLess(frames[-1][key], .02)

    def test_invalid_cues(self):
        for row in [[0,0,0,0],[2,1.2,0,0],[1,0,0,float("nan")],[.01,0,1,2]]:
            with self.assertRaises(ValueError):
                list(weather.timeline([[0,0,0,0],row]))

    def test_packed_preview(self):
        self.bake("wall")
        out = self.root / "weather"
        weather.build(weather.SAMPLE, out, self.root / "wall")
        self.assertEqual((out / "index.html").read_text(encoding="utf8").count("data:image/png;base64,"), 2)
        self.assertEqual(len((out / "weather.csv").read_text().splitlines()), 722)
        with self.assertRaises(FileExistsError):
            weather.build(weather.SAMPLE, out)


if __name__ == "__main__":
    unittest.main()
