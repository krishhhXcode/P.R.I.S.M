"""Checks for the documented, implementation-free repository foundation."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class FoundationTests(unittest.TestCase):
    def test_required_foundation_files_exist(self):
        required = (
            "README.md", "PROJECT_CONTEXT.md", "PROJECT_STATE.md", "ROADMAP.md",
            "EXPERIMENT_PROTOCOL.md", "DECISIONS.md", "CHANGELOG.md", "AGENTS.md",
            "requirements.txt", ".env.example", ".gitignore",
        )
        for name in required:
            with self.subTest(name=name):
                self.assertTrue((ROOT / name).is_file(), f"Missing {name}")

    def test_readme_describes_current_scope(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("No benchmark, model integration", readme)
        self.assertIn("unittest discover -s tests -v", readme)


if __name__ == "__main__":
    unittest.main()
