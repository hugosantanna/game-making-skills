"""Fast checks for the offline packaging contract. No Unreal installation is necessary."""

import base64
from fractions import Fraction
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


def module():
    path = (
        Path(__file__).resolve().parents[1]
        / "skills/animate-implement/scripts/study.py"
    )
    spec = importlib.util.spec_from_file_location("study", path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


study = module()


class FilmTests(unittest.TestCase):
    def test_times(self):
        self.assertEqual(study.stamp(Fraction(288, 30)), "0:09.6")
        self.assertEqual(study.stamp(Fraction(480, 30)), "0:16")
        self.assertEqual(study.stamp(Fraction(672, 30)), "0:22.4")
        self.assertEqual(study.stamp(60), "1:00")

    def test_boundaries(self):
        study.validate([(0, "first"), (2, "last")], 3, 2)
        for chapters in [
            [],
            [(1, "late")],
            [(0, "")],
            [(0, "a"), (0, "b")],
            [(0, "a"), (3, "b")],
            [(0, "a"), (2, "b"), (1, "c")],
        ]:
            with self.subTest(chapters=chapters), self.assertRaises(ValueError):
                study.validate(chapters, 3, 0)
        with self.assertRaises(ValueError):
            study.validate([(0, "start")], 3, 3)

    def test_video_format(self):
        valid = dict(
            codec_name="h264",
            width=540,
            height=720,
            pix_fmt="yuv420p",
            avg_frame_rate="30/1",
            r_frame_rate="30/1",
            duration="22.4",
            nb_frames="672",
        )

        def probe(*streams):
            packet = json.dumps(
                dict(format=dict(format_name="mov,mp4"), streams=streams)
            )
            with patch.object(study.subprocess, "check_output", return_value=packet):
                return study.probe("sample.mp4", "ffprobe")

        self.assertEqual(probe(valid), (30, 672, 540, 720))
        for changed in [
            dict(codec_name="hevc"),
            dict(pix_fmt="yuv444p"),
            dict(start_time=".1"),
            dict(nb_frames="12"),
            dict(r_frame_rate="25/1"),
        ]:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                probe(valid | changed)
        with self.assertRaises(ValueError):
            probe(valid, dict(codec_name="aac"))

    def test_self_contained_and_escaped(self):
        with tempfile.TemporaryDirectory() as job:
            src = Path(job) / "source.mp4"
            dest = Path(job) / "study.html"
            src.write_bytes(b"sample content")
            with (
                patch.object(study, "probe", return_value=(Fraction(30), 10, 360, 480)),
                patch.object(
                    study, "still", return_value="data:image/jpeg;base64,AA=="
                ),
            ):
                args = (
                    src,
                    dest,
                    '<name> & "Q"',
                    "Blender > UE",
                    [(0, "<start>"), (5, "End")],
                )
                study.build(*args)
                with self.assertRaises(FileExistsError):
                    study.build(*args)
            page = dest.read_text("utf8")
            self.assertIn("&lt;name&gt; &amp; &quot;Q&quot;", page)
            self.assertIn("&lt;start&gt;", page)
            self.assertIn("Blender &gt; UE", page)
            self.assertNotIn("https://", page)
            self.assertEqual(
                page.count(
                    "data:video/mp4;base64,"
                    + base64.b64encode(src.read_bytes()).decode()
                ),
                1,
            )
            self.assertEqual(page.count('data-frame="'), 2)


if __name__ == "__main__":
    unittest.main()
