"""Every skill leaves the choice of agent to the user."""
from pathlib import Path
import unittest


class ProductionRoles(unittest.TestCase):
    def test_every_independent_skill(self):
        skills = sorted((Path(__file__).resolve().parents[1]/"skills").glob("*/SKILL.md"))
        self.assertTrue(skills)
        roles = set()
        for file in skills:
            with self.subTest(skill=file.parent.name):
                content=file.read_text(encoding="utf8")
                if file.parent.name == "review-art":
                    self.assertIn("The agent the user asked does the review", content)
                    self.assertIn("Do not delegate", content)
                    self.assertNotIn("delegate_task", content)
                    self.assertFalse((file.parent/"scripts/review.py").exists())
                    continue
                self.assertEqual(content.count("## Production roles"),1)
                block = content.split("## Production roles",1)[1].strip().split("\n\n")[:2]
                rule="\n".join(block)
                for term in ("The user decides who does each step", "Follow the user's choice", "Never refuse", "Blender CLI",
                             "delegate_task", "Never substitute another agent without asking"):
                    self.assertIn(term,rule)
                roles.add(rule)
        self.assertEqual(len(roles),1)


if __name__ == "__main__":
    unittest.main()
