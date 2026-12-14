"""Offline structural checks for unreviewed M1 draft data."""

import json
import string
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = {"en", "hi", "hinglish"}
CATEGORIES = {"structured_information_extraction", "classification", "document_qa"}


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class DraftValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.benchmark = read_json("data/benchmark/cases.v1.json")
        cls.prompts = read_json("data/prompts/templates.v1.json")

    def test_benchmark_schema_and_counts(self):
        self.assertEqual(self.benchmark["schema_version"], "1.0-draft")
        cases = self.benchmark["cases"]
        self.assertEqual(len(cases), 12)
        self.assertEqual(len({case["id"] for case in cases}), 12)
        self.assertEqual(Counter(case["category"] for case in cases),
                         {category: 4 for category in CATEGORIES})
        for case in cases:
            with self.subTest(case=case.get("id")):
                for key in ("id", "version", "review_status", "category", "source", "expected_answer", "scoring"):
                    self.assertIsInstance(case[key], str)
                    self.assertTrue(case[key].strip())
                self.assertEqual(case["version"], "1.0-draft")
                self.assertEqual(case["review_status"], "needs_human_review")
                self.assertEqual(case["scoring"], "json_answer_exact_v1")
                self.assertEqual(set(case["task"]), LANGUAGES)
                for task in case["task"].values():
                    self.assertIsInstance(task, str)
                    self.assertTrue(task.strip())
        qa = [case["expected_answer"] for case in cases if case["category"] == "document_qa"]
        self.assertIn("NOT_FOUND", qa)
        self.assertTrue(any(answer != "NOT_FOUND" for answer in qa))

    def test_template_schema_and_coverage(self):
        self.assertEqual(self.prompts["schema_version"], "1.0-draft")
        templates = self.prompts["templates"]
        self.assertEqual(len(templates), 6)
        self.assertEqual(len({item["id"] for item in templates}), 6)
        self.assertEqual({(item["language"], item["strategy"]) for item in templates},
                         {(language, strategy) for language in LANGUAGES
                          for strategy in ("direct", "structured")})
        for item in templates:
            with self.subTest(template=item.get("id")):
                for key in ("id", "version", "review_status", "language", "strategy", "template"):
                    self.assertIsInstance(item[key], str)
                    self.assertTrue(item[key].strip())
                self.assertEqual(item["version"], "1.0-draft")
                self.assertEqual(item["review_status"], "needs_human_review")
                fields = [name for _, name, _, _ in string.Formatter().parse(item["template"])
                          if name is not None]
                self.assertCountEqual(fields, ["task", "source"])
                self.assertIn("NOT_FOUND", item["template"])
                self.assertIn('"answer"', item["template"])


if __name__ == "__main__":
    unittest.main()
