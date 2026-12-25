"""The face guide, its links and the helper scripts agree. The Blender run is check_face_tools.py."""
import ast
import json
from pathlib import Path
import re
import unittest

SKILL = Path(__file__).resolve().parents[1]/"skills/create-3d-character"


class FaceTools(unittest.TestCase):
    def setUp(self):
        self.guide = (SKILL/"references/face.md").read_text(encoding="utf8")

    def test_guide_is_linked_and_names_real_scripts(self):
        self.assertIn("(references/face.md)", (SKILL/"SKILL.md").read_text(encoding="utf8"))
        named = set(re.findall(r"scripts/face/\w+\.py", self.guide))
        self.assertEqual(named, {p.relative_to(SKILL).as_posix() for p in (SKILL/"scripts/face").glob("*.py")})

    def test_blink_example_has_the_expected_fields(self):
        example = json.loads(re.search(r"```json\n(.*?)```", self.guide, re.S)[1])
        self.assertEqual(set(example), {"eyeball", "ignore", "closed"})
        self.assertEqual(set(example["closed"]), {"keys", "bones"})

    def test_scripts_stay_offline_and_checks_never_save(self):
        for path in (SKILL/"scripts/face").glob("*.py"):
            source = path.read_text(encoding="utf8")
            modules = {(n.module or "") if isinstance(n, ast.ImportFrom) else n.names[0].name
                       for n in ast.walk(ast.parse(source)) if isinstance(n, (ast.Import, ast.ImportFrom))}
            self.assertFalse({m.split(".")[0] for m in modules} & {"urllib", "requests", "http", "socket", "subprocess"}, path)
            if path.name.startswith("check_"):
                self.assertNotIn("save_as_mainfile", source)
                self.assertNotIn("save_mainfile", source)


if __name__ == "__main__":
    unittest.main()
