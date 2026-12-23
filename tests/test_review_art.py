"""End-to-end tests for Review Art. Standard library only."""

import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib


SKILL = Path(__file__).resolve().parents[1] / "skills" / "review-art"
SCRIPTS = SKILL / "scripts"


def png(path, shade):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(bytes([0, shade, 90, 40]))) + chunk(b"IEND", b""))
    return path


class ArtReview(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.job = self.root / "job"
        self.count = 0

    def view(self):
        self.count += 1
        return png(self.root / f"view{self.count}.png", self.count)

    def run_tool(self, name, *args, code=0, text=""):
        done = subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPTS / name), *map(str, args)],
                              capture_output=True, text=True, encoding="utf-8")
        output = done.stdout + done.stderr
        self.assertEqual(done.returncode, code, output)
        self.assertIn(text, output)
        return output

    def review(self, *args, **expected):
        return self.run_tool(SKILL.parents[1]/"tools/art-records/review.py", self.job, *args, **expected)

    def critique(self, name, stage, maker, reviewer, serious=False):
        folder = self.job / "critique" / name
        self.run_tool("critique.py", "new", folder, "--asset", "Gate", "--stage", stage,
                      "--maker", maker, "--reviewer", reviewer, "--views", self.view())
        path = folder / "critique.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data.update(summary="Seen.", keep=["The arch"], performance="5 ms")
        data["views"][0].update(camera="0 0 1", light="noon")
        for score in data["scores"].values():
            score.update(score=8, why="Visible.")
        if serious:
            data["defects"] = [{"id": "D1", "severity": "high", "category": "wear", "view": "V1",
                                "box": [0, 0, 1, 1], "see": "<b>chip</b>", "fix": "Vary it.",
                                "retest": "Same view.", "owner": "model"}]
        path.write_text(json.dumps(data), encoding="utf-8")
        self.run_tool("critique.py", "check", folder, text="RETURN" if serious else "READY FOR USER")
        return folder

    def test_full_run(self):
        artist = ["--agent", "director", "--artist-provider", "codex"]
        plan = self.root / "plan.svg"
        plan.write_text("<svg/>", encoding="utf-8")
        master = self.root / "master.blend"
        master.write_bytes(b"blend")
        self.review("init", "Gate")
        self.review("submit", "sketches", *artist, "--views", self.view(), self.view(), "--check", "ok")
        self.review("choose", "sketches-1", "A", "--decision", "reply 1")
        drawings = self.critique("drawings-1", "drawings", "Director", "Claude")
        self.review("submit", "drawings", *artist, "--views", self.view(), "--sources", plan,
                    "--critique", drawings, "--check", "ok")
        self.review("approve", "drawings-2", "--decision", "reply 2")
        model = ["submit", "model", "--agent", "modeler", "--views", self.view(), self.view(),
                 "--sources", master, "--check", "ok"]
        self.review(*model, "--critique", self.critique("model-1", "model", "Claude", "Director", True),
                    code=2, text="D1")
        self.review(*model, "--critique", drawings, code=2, text="covers drawings")
        accepted = self.critique("model-2", "model", "Claude", "Director")
        self.review(*model, "--critique", accepted)
        self.review("approve", "model-3", "--decision", "reply 3")
        self.review("submit", "import", "--views", self.view(), self.view(), "--check", "ok",
                    text="NOTE no art review attached")
        self.review("submit", "world", "--agent", "environment", "--views", self.view(), self.view(),
                    "--sources", plan, "--check", "wrong owner", code=2, text="Codex owns")
        self.review("submit", "world", "--views", self.view(), self.view(),
                    "--sources", plan, "--critique", self.critique("world-1", "world", "Director", "Claude"),
                    "--check", "ok")
        page = self.root / "board.html"
        self.run_tool("board.py", self.job, "--out", page, "--title", "Old <Town>", "--verify", text="Done")
        self.assertIn("Old &lt;Town&gt;", page.read_text(encoding="utf-8"))

        # An attached review is evidence. Any later edit must be noticed.
        with (accepted / "critique.json").open("a", encoding="utf-8") as file:
            file.write(" ")
        self.review("status", code=2, text="changed")
        self.run_tool("board.py", self.job, "--out", page, "--verify", text="changed critique.json")

    def test_maker_cannot_review_own_work(self):
        self.run_tool("critique.py", "new", self.root / "x", "--asset", "Gate", "--stage", "model",
                      "--maker", "Claude", "--reviewer", "claude", "--views", self.view(),
                      code=2, text="cannot review their own work")

    def test_page_escapes_text(self):
        folder = self.critique("model-1", "model", "Claude", "Director", True)
        self.assertNotIn("<b>chip</b>", (folder / "index.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
