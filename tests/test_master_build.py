"""The master skill plans only with the user's choices, keeps the order and draws every step."""
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT/"skills/master-build"
spec = importlib.util.spec_from_file_location("master_plan", SKILL/"scripts/plan.py")
plan_tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plan_tool)


def step(name, *needs, **more):
    return dict(id=name, does=f"Do <{name}> & check", skill="review-art", agent="Codex", model="m-1", effort="high",
                needs=list(needs), gives="A picture", **more)


def job(*steps):
    return dict(title='The "Bar" & street', goal="Walk in <now>", choices="User: Codex, high", steps=list(steps))


class MasterBuild(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Master build ")
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)

    def run_tool(self, *args):
        return subprocess.run([sys.executable, "-B", str(SKILL/"scripts/plan.py"), *map(str, args)],
                              capture_output=True, text=True, encoding="utf8")

    def test_every_choice_must_come_from_the_user(self):
        good = job(step("a"), step("b", "a"))
        self.assertEqual(plan_tool.problems(good), [])
        for key in ("agent", "model", "effort"):
            bad = json.loads(json.dumps(good))
            bad["steps"][1][key] = " "
            self.assertIn(f"b: the user has not chosen the {key}. Ask.", plan_tool.problems(bad))
        self.assertTrue(plan_tool.problems({**good, "choices": ""}))

    def test_bad_plans(self):
        for bad, words in ((job(step("a", "b"), step("b", "a")), "wait for each other"), (job(step("a", "x")), "not in the plan"),
                           (job(step("a"), step("a")), "Two steps"), (job(step("a", stop="")), "stop must"), ([], "list of steps")):
            with self.subTest(words):
                self.assertIn(words, " ".join(plan_tool.problems(bad)))

    def test_progress_keeps_the_order_and_the_users_answers(self):
        proof = self.tmp/"cup.png"
        proof.write_bytes(b"x")
        plan = job(step("a", stop="Which one?"), step("b", "a"), step("c", "b"))
        go = lambda *args, **more: plan_tool.mark(plan, *args, **more)
        for call in (lambda: go("b", "working"), lambda: go("a", "done", [proof]), lambda: go("a", "done", reply="Yes"),
                     lambda: go("a", "done", [self.tmp/"none.png"], reply="Yes"), lambda: go("c", "skipped"), lambda: go("z", "done")):
            with self.assertRaises(ValueError):
                call()
        self.assertEqual(plan_tool.ready(plan), ["a"])
        go("a", "done", [proof], reply="The first")
        self.assertEqual(plan_tool.ready(plan), ["b"])
        go("b", "done", note="Opened it")
        go("c", "working")
        go("a", "waiting", note="Wider")
        self.assertEqual([s["status"] for s in plan["steps"]], ["waiting"]*3)

    def test_drawing(self):
        plan = job(step("a", stop="Which <one>?"), step("b"), step("c", "a"), step("d", "c", "b", "a"), step("e", "a"))
        root = ET.fromstring(plan_tool.svg(plan))
        ns = "{http://www.w3.org/2000/svg}"
        words = " ".join(t.text for t in root.iter(ns+"text"))
        for name in "abcde":
            self.assertIn(f"Do <{name}> & check", words)
        self.assertIn("Which <one>?", words)
        self.assertEqual(words.count("Codex · high effort"), 5)
        wide, tall = float(root.get("width")), float(root.get("height"))
        boxes = [[float(r.get(k)) for k in ("x", "y", "width", "height")] for r in root.iter(ns+"rect") if r.get("class")]
        self.assertEqual(len(boxes), 8)
        for i, (x, y, w, h) in enumerate(boxes):
            self.assertTrue(x >= 0 and y >= 0 and x+w <= wide and y+h <= tall)
            for x2, y2, w2, h2 in boxes[i+1:]:
                self.assertFalse(x < x2+w2 and x2 < x+w and y < y2+h2 and y2 < y+h, "boxes overlap")
        nodes, edges = plan_tool.graph(plan)
        self.assertNotIn(("g:a", "s:d"), edges)      # already joined through c
        self.assertIn(("g:a", "s:c"), edges)
        text = plan_tool.mermaid(plan)
        self.assertEqual(text.count("-->"), len(edges))
        self.assertNotIn('The "Bar"', text)

    def test_command_line(self):
        file = self.tmp/"plan.json"
        file.write_text(json.dumps(job(step("a"), step("b", "a"))), encoding="utf8")
        self.assertEqual(self.run_tool("check", file).returncode, 0)
        done = self.run_tool("mark", file, "a", "done", "--note", "Opened it")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Can start now: b", done.stdout)
        self.assertIn("✓ Done", (self.tmp/"flow.html").read_text(encoding="utf8"))
        before = file.read_bytes()
        self.assertEqual(self.run_tool("mark", file, "b", "done").returncode, 1)
        self.assertEqual(file.read_bytes(), before)

    def test_scan_reads_and_leaves_the_project_alone(self):
        (self.tmp/"Bar.uproject").write_text("{}")
        (self.tmp/"AGENTS.md").write_text("Rules")
        (self.tmp/"cup").mkdir()
        (self.tmp/"cup/manifest.json").write_text("{}")
        (self.tmp/"archive-2020").mkdir()
        (self.tmp/"archive-2020/manifest.json").write_text("{}")
        own = self.tmp/".claude/skills/pour"
        own.mkdir(parents=True)
        (own/"SKILL.md").write_text("---\nname: pour\ndescription: >\n  Pour a\n  drink\n---\n")
        before = sorted(self.tmp.rglob("*"))
        result = self.run_tool("scan", self.tmp)
        data = json.loads(result.stdout)
        self.assertEqual(before, sorted(self.tmp.rglob("*")))
        self.assertIn("Bar.uproject", data["engines"][0])
        self.assertEqual((data["instructions"], data["newest_packs"]), (["AGENTS.md"], ["cup/manifest.json"]))
        self.assertEqual(next(s for s in data["skills"] if s["name"] == "pour")["description"], "Pour a drink")
        file = self.tmp/"plan.json"
        file.write_text(json.dumps({**job(step("a")), "project": str(self.tmp/"none")}), encoding="utf8")
        self.assertIn("is not a folder", self.run_tool("check", file).stdout)
        for project, missing in ((str(self.tmp), False), (str(self.tmp/"cup"), True)):
            file.write_text(json.dumps({**job({**step("a"), "skill": "pour"}), "project": project}), encoding="utf8")
            self.assertEqual("pour is not installed" in self.run_tool("check", file).stdout, missing)

    def test_guides_name_real_skills_and_the_example_is_valid(self):
        real = {p.parent.name for p in (ROOT/"skills").glob("*/SKILL.md")} | {"find-right-tool"}
        routes = (SKILL/"references/routes.md").read_text(encoding="utf8")
        named = set(re.findall(r"`([a-z0-9]+(?:-[a-z0-9]+)+)`", routes))
        self.assertEqual(named - real, set())
        self.assertEqual(real - named - {"master-build", "find-right-tool"}, set())
        example = (SKILL/"references/plan.md").read_text(encoding="utf8").split("```json")[1].split("```")[0]
        self.assertEqual(plan_tool.problems(json.loads(example)), [])
        content = (SKILL/"SKILL.md").read_text(encoding="utf8")
        self.assertIn("**What do you want to build today?**", content)
        self.assertLess(content.index("Who?"), content.index("What effort?"))


if __name__ == "__main__":
    unittest.main()
