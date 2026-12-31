"""Keep the public quiz aligned with the course without executing any lessons."""

import json
from pathlib import Path
import re
import unittest

from labs.course import LESSONS, module_name


ROOT = Path(__file__).resolve().parents[1]


class SiteLessonsTest(unittest.TestCase):
    def test_public_catalog_matches_terminal_quizzes_and_guides(self):
        script = (ROOT / "site/lessons.js").read_text(encoding="utf-8")
        catalog = re.search(r"^const LESSONS = (\[.*\]);\s*\Z", script, re.M | re.S)
        self.assertIsNotNone(catalog, "Export a JSON array in the classic lessons.js script.")
        rows = json.loads(catalog[1])
        course = (ROOT / "docs/course.md").read_text(encoding="utf-8")
        guides = re.findall(r"^\| \[(\d+)\]\(([^)\n]+)\)", course, re.M)
        self.assertEqual(len(rows), len(LESSONS))
        self.assertEqual(len(guides), len(LESSONS))
        baselines = {1: "personal_agent/tools.py", 2: "labs/lab2/loop.py"}
        for i, (lesson, row, (number, guide)) in enumerate(zip(LESSONS, rows, guides), 1):
            with self.subTest(lesson=i):
                self.assertEqual(int(number), i)
                source = baselines.get(i) or module_name(i).replace(".", "/") + ".py"
                self.assertTrue((ROOT / source).is_file(), source)
                self.assertIs(type(row["id"]), int)
                self.assertIs(type(row["correct"]), int)
                self.assertIs(row["torch"], lesson.torch)
                self.assertEqual(row, {
                    "id": i, "title": lesson.title, "torch": lesson.torch,
                    "question": lesson.question, "choices": list(lesson.choices),
                    "correct": lesson.correct, "explanation": lesson.explanation,
                    "guide": f"docs/{guide}", "source": source,
                })
