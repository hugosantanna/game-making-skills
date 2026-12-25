"""A prepared project works for Claude and Codex, keeps what was there and stays current."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT/"skills/master-build"


class ProjectFolder(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Project folder ")
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name).resolve()/"Beach Bar"

    def tool(self, *args, script=SKILL/"scripts/prepare.py", code=0):
        done = subprocess.run([sys.executable, "-B", str(script), *map(str, args)], capture_output=True, text=True, encoding="utf8")
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def prepare(self, *more, code=0):
        return self.tool("folder", self.dir, "--name", "Beach Bar", "--goal", "A bar to walk into", "--skills", "review-art", *more, code=code)

    def files(self):
        return {p.relative_to(self.dir).as_posix(): p.read_bytes() for p in self.dir.rglob("*") if p.is_file()}

    def hook(self, agent, data, where=None):
        """Run the registered command as the app does: through a shell, in the session's folder."""
        path, key = {"Claude": (".claude/settings.json", "command"), "Codex": (".codex/hooks.json", "commandWindows" if sys.platform == "win32" else "command")}[agent]
        event = json.loads((self.dir/path).read_text(encoding="utf8"))["hooks"][data["hook_event_name"]][-1]
        return subprocess.run(event["hooks"][0][key], shell=True, cwd=where or self.dir, input=json.dumps(data),
                              capture_output=True, text=True, encoding="utf8")

    def test_preview_then_new_folder_then_nothing_left(self):
        self.assertIn("Nothing was written", self.prepare())
        self.assertFalse(self.dir.exists())
        self.prepare("--write")
        made = self.files()
        for name in ("AGENTS.md", "PROJECT-SCOPE.md", ".agents/hooks/project_hook.py", ".agents/skills/master-build/scripts/plan.py"):
            self.assertIn(name, made)
        self.assertEqual(made["CLAUDE.md"].strip(), b"@AGENTS.md")
        for skill in ("master-build", "review-art"):
            both = [{n.split("/skills/")[1]: b for n, b in made.items() if n.startswith(f"{home}/skills/{skill}/")} for home in (".agents", ".claude")]
            self.assertTrue(both[0])
            self.assertEqual(*both)
        self.assertIn("A bar to walk into", made["PROJECT-SCOPE.md"].decode())
        self.assertNotIn(str(Path.home()).encode(), b"".join(made.values()))
        self.assertIn("already in place", self.prepare("--write"))
        self.assertEqual(self.files(), made)

    def test_existing_rules_and_hooks_stay(self):
        (self.dir/".claude").mkdir(parents=True)
        own = {"model": "opus", "hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "echo mine"}]}]}}
        (self.dir/".claude/settings.json").write_text(json.dumps(own), encoding="utf8")
        (self.dir/"AGENTS.md").write_bytes(b"# Mine\r\nUse metres.\r\n")
        (self.dir/"CLAUDE.md").write_bytes(b"Be kind.\n")
        self.prepare("--write")
        self.assertTrue((self.dir/"AGENTS.md").read_bytes().startswith(b"# Mine\r\nUse metres.\r\n\r\n<!--"))
        self.assertEqual((self.dir/"CLAUDE.md").read_bytes(), b"Be kind.\n\n@AGENTS.md\n")
        now = json.loads((self.dir/".claude/settings.json").read_text(encoding="utf8"))
        self.assertEqual((now["model"], now["hooks"]["SessionStart"][0], len(now["hooks"]["SessionStart"])), ("opus", own["hooks"]["SessionStart"][0], 2))

    def test_a_fault_changes_nothing(self):
        (self.dir/".codex").mkdir(parents=True)
        (self.dir/".codex/hooks.json").write_text("{broken", encoding="utf8")
        before = self.files()
        self.assertIn("not valid JSON", self.prepare("--write", code=1))
        self.assertEqual(self.files(), before)
        (self.dir/".codex/hooks.json").unlink()
        self.assertIn("No installed skill", self.prepare("no-such-skill", "--write", code=1))
        self.assertEqual(self.files(), {})

    def test_the_same_hook_serves_both_agents(self):
        self.prepare("--write")
        scope = self.dir/"PROJECT-SCOPE.md"
        text = scope.read_text(encoding="utf8").replace("_Nothing yet.", "- `art/tom` approved face\n* `*.lock` generated\n\n_").replace("A bar to", "Café: a bar to")
        scope.write_text(text, encoding="utf8")
        deep = self.dir/"art/tom/deep"
        deep.mkdir(parents=True)
        before = self.files()
        for agent in ("Claude", "Codex"):
            with self.subTest(agent):
                seen = self.hook(agent, {"hook_event_name": "SessionStart", "source": "startup", "cwd": str(deep)}, deep)
                self.assertEqual(seen.returncode, 0, seen.stderr)
                self.assertIn("Café: a bar to walk into", seen.stdout)

                def edit(path):
                    tool = ({"tool_name": "Edit", "tool_input": {"file_path": str(self.dir/path)}} if agent == "Claude" else
                            {"tool_name": "apply_patch", "tool_input": {"command": f"*** Begin Patch\n*** Update File: {path}\n@@\n-a\n+b\n*** End Patch"}})
                    return self.hook(agent, {"hook_event_name": "PreToolUse", "cwd": str(self.dir), **tool})
                for path in ("art/tom/head.blend", "art/tom", "a/b.lock"):
                    stopped = edit(path)
                    self.assertEqual(stopped.returncode, 2, path)
                    self.assertIn("Do not change", stopped.stderr)
                for path in ("art/tommy.png", "art/cup.png", "PROJECT-SCOPE.md"):
                    self.assertEqual(edit(path).returncode, 0, path)
        self.assertEqual(self.files(), before)

    def test_plan_progress_reaches_the_scope(self):
        self.prepare("--write")
        scope = self.dir/"PROJECT-SCOPE.md"
        scope.write_bytes(scope.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        start = scope.read_bytes()
        tool = self.dir/".agents/skills/master-build/scripts/plan.py"
        step = dict(id="a", does="Draw | the <bar>", skill="review-art", agent="Codex", model="m", effort="low", gives="x", stop="Good?")
        for name in ("one", "two"):
            (self.dir/"jobs"/name).mkdir(parents=True)
            (self.dir/"jobs"/name/"plan.json").write_text(json.dumps(dict(title=name, goal="g", choices="c", project=str(self.dir), steps=[step])), encoding="utf8")
            self.tool("draw", self.dir/"jobs"/name/"plan.json", script=tool)
        one = self.dir/"jobs/one/plan.json"
        self.tool("mark", one, "a", "needs-you", script=tool)
        text = scope.read_text(encoding="utf8")
        self.assertEqual((text.count("Waiting for the user: Good?"), text.count("Draw / the ‹bar›"), text.count("<!-- job ")), (1, 2, 2))
        self.tool("mark", one, "a", "done", "--note", "seen", "--reply", "Yes", script=tool)
        text = scope.read_text(encoding="utf8")
        self.assertIn("**one** is finished. Plan: `jobs/one/plan.json`", text)
        self.assertEqual(text.count("<!-- job "), 2)
        self.assertNotIn(str(self.dir), text)
        raw = scope.read_bytes()
        self.assertEqual(raw.count(b"\n"), raw.count(b"\r\n"))
        mark = b"<!-- master-build:work -->"
        self.assertEqual(raw.split(mark)[0], start.split(mark)[0])
        self.assertEqual(raw.split(b"<!-- /master-build:work -->")[1], start.split(b"<!-- /master-build:work -->")[1])

    def test_sync_keeps_edits(self):
        self.prepare("--write")
        shared, copy = (self.dir/home/"skills/review-art/SKILL.md" for home in (".agents", ".claude"))
        shared.write_text(shared.read_text(encoding="utf8") + "\nNew rule\n", encoding="utf8")
        self.assertIn("UPDATED review-art", self.tool("sync", self.dir))
        self.assertEqual(shared.read_bytes(), copy.read_bytes())
        copy.write_text("Edited for Claude", encoding="utf8")
        self.assertIn("DIFFERENT review-art", self.tool("sync", self.dir, code=1))
        self.assertEqual(copy.read_text(encoding="utf8"), "Edited for Claude")


if __name__ == "__main__":
    unittest.main()
