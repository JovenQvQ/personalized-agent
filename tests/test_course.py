from contextlib import redirect_stdout
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from labs.__main__ import predict
from labs.course import LESSONS, execute, module_name
from labs.lessons.l03_sampling import coverage, pass_at_k
from labs.lessons.l04_authority import retry
from labs.lessons.l06_retrieval import chunks, fuse, pack, supports
from labs.lessons.l07_planning import critical_path
from labs.lessons.l08_policy import paired, splits, trial
from labs.lessons.l10_tokens import encode, nucleus, softmax, train_bpe
from labs.lessons import l18_teams as teams, l21_capstone as capstone
from labs.plots import render


ROOT = Path(__file__).resolve().parents[1]


class CourseTest(unittest.TestCase):
    def test_catalog_and_all_standard_library_references(self):
        self.assertEqual(len(LESSONS), 21)
        for index, lesson in enumerate(LESSONS, 1):
            with self.subTest(index=index):
                self.assertIn(lesson.correct, range(1, len(lesson.choices) + 1))
                if index > 2:
                    self.assertTrue((ROOT / (module_name(index).replace(".", "/") + ".py")).is_file())
                if not lesson.torch:
                    self.assertTrue(execute(index))

    def test_prediction_can_pause_without_writing(self):
        with patch("builtins.input", return_value="q"), redirect_stdout(io.StringIO()):
            self.assertFalse(predict(LESSONS[2]))
        buffer = io.StringIO()
        with patch("builtins.input", return_value="1"), redirect_stdout(buffer):
            self.assertTrue(predict(LESSONS[2]))
        self.assertIn("Answer 3", buffer.getvalue())

    def test_private_copy_and_public_checker(self):
        with TemporaryDirectory() as root:
            def cli(*args):
                return subprocess.run(
                    [sys.executable, "-B", "-m", "labs", *args], capture_output=True, text=True,
                    cwd=root, env={**os.environ, "PYTHONPATH": str(ROOT)}, timeout=15)

            self.assertEqual(cli("3", "--work").returncode, 2)
            self.assertEqual(cli("3", "--init").returncode, 0)
            path = Path(root) / "local/labs/l03_sampling.py"
            with path.open("a") as f:
                f.write("\n# saved work\n")
            self.assertIn("Kept", cli("3", "--init").stdout)
            self.assertIn("saved work", path.read_text())
            self.assertTrue(json.loads(cli("3", "--work", "--json").stdout)["3"]["selected"]["checked"])
            with path.open("a") as f:
                f.write("\ndef experiment(): return {'coverage': [{'iid': 0}]}\n")
            broken = cli("3", "--work")
            self.assertNotEqual(broken.returncode, 0)
            self.assertIn("Distinguish iid", broken.stderr)
            self.assertEqual(cli("3").returncode, 0)
            self.assertEqual(cli("99").returncode, 2)
            self.assertEqual(cli("1", "--all").returncode, 2)

    def test_pass_at_k_all_or_none_and_retry_limit(self):
        for k in (1, 2, 5):
            self.assertEqual(pass_at_k(5, 0, k), 0)
            self.assertEqual(pass_at_k(5, 5, k), 1)
            self.assertEqual(coverage(1, k), 1)
        with self.assertRaises(ValueError):
            pass_at_k(2, 1, 3)
        self.assertEqual(pass_at_k(10**20, 1, 1), 1e-20)
        self.assertEqual(coverage(1e-20, 1), 1e-20)
        with self.assertRaises(ValueError):
            coverage(0.5, 0)
        calls = []

        def fail():
            calls.append(1)
            raise TimeoutError()

        with self.assertRaises(TimeoutError):
            retry(fail, attempts=3)
        self.assertEqual(len(calls), 3)

    def test_budget_and_dependency(self):
        self.assertEqual(pack(chunks("section"), 0), [])
        with self.assertRaises(ValueError):
            critical_path({"A": (1, ["B"]), "B": (1, ["A"])})

    def test_citation_requires_one_complete_row_and_matching_revision(self):
        row = next(d for d in chunks("section") if d["id"] == "C")
        old = {**row, "revision": 2}
        self.assertTrue(supports(row))
        self.assertFalse(supports(old))
        self.assertFalse(supports({**row, "page": 4}))
        self.assertFalse(supports({**row, "text": row["text"].replace("11 of 16", "16 of 11")}))
        self.assertEqual(fuse([row], [old]), [row, old])

    def test_project_isolation_and_within_project_pairing(self):
        dev, test = splits()
        self.assertFalse({c.project for c in dev} & {c.project for c in test})
        self.assertFalse({c.gold for c in dev if c.gold} & {c.gold for c in test if c.gold})
        rows = [trial("selective", c) for c in dev[:4]]
        for left, right in ((rows, []), (rows, rows[::-1]), (rows * 2, rows * 2), ([], [])):
            with self.assertRaises(ValueError):
                paired(left, right)

    def test_token_edges(self):
        self.assertAlmostEqual(sum(softmax([1000, 999])), 1)
        self.assertAlmostEqual(softmax([1000, 999])[0], 1 / (1 + math.exp(-1)))
        with self.assertRaises(ValueError):
            softmax([1], 0)
        with self.assertRaises(ValueError):
            softmax([1, math.nan])
        self.assertEqual(nucleus([0.3, 0.6, 0.1], 0.9), [1, 0])
        self.assertEqual(nucleus([0, 0.2, 0.8], 1), [2, 1])
        with self.assertRaises(ValueError):
            nucleus([0.6, 0.3], 0.5)
        merges = train_bpe(["aaaaa", "aabb"], 8)
        for value in ("", "a", "aaaab", "abc", "🌳你好"):
            self.assertEqual(b"".join(encode(value, merges)).decode("utf-8"), value)

    @unittest.skipUnless(importlib.util.find_spec("torch"), "requires optional PyTorch")
    def test_decoder_cache_requires_consistent_prefixes(self):
        import torch
        from labs.tiny import Decoder

        for invalid in ({"heads": 0}, {"kv_heads": 0}, {"depth": 0}):
            with self.subTest(config=invalid), self.assertRaises(ValueError):
                Decoder(**invalid)
        with torch.inference_mode():
            model = Decoder(rope=True).eval()
            ids = torch.tensor([[1, 2, 3, 4]])
            _, cache = model(ids[:, :2])
            tail, _ = model(ids[:, 2:], cache)
            torch.testing.assert_close(tail, model(ids)[0][:, 2:])
            k, v = cache[1]
            short = (k[:, :, :1], v[:, :, :1])
            for invalid in ([], [cache[0]], [cache[0], short], [cache[0], (k, short[1])],
                            [cache[0], (k[:, :1], v[:, :1])]):
                with self.assertRaises(ValueError):
                    model(ids[:, 2:], invalid)

    @unittest.skipUnless(importlib.util.find_spec("torch"), "requires optional PyTorch")
    def test_tiled_attention_and_single_sequence_verification(self):
        import torch
        from labs.lessons.l17_serving import tiled, verify_draft

        q, k, v = torch.eye(2), torch.ones(3, 2), torch.tensor([[1.], [3.], [5.]])
        torch.testing.assert_close(tiled(q, k, v, block=2), torch.full((2, 1), 3.))
        with self.assertRaises(ValueError):
            tiled(q, k, v[:2])
        with self.assertRaises(ValueError):
            verify_draft(None, torch.ones(2, 3), torch.ones(2, 1))

    def test_worker_sources_cannot_grant_themselves_access(self):
        with patch.object(teams, "TABLES") as tables:
            for mode in ("serial", "parallel", "workers"):
                denied = teams.compare(mode, ("A", "C"))
                self.assertEqual(denied, {"status": "outside scope", "calls": 0})
            self.assertFalse(tables.mock_calls)
        self.assertEqual(teams.compare("workers", ("B", "A"))["status"], "-8.33 percentage points")
        self.assertEqual(teams.verify([teams.worker(teams.TABLES["A"])], {"A"}), "invalid handoff")

    def test_capstone_rejects_misleading_text_and_failed_actions(self):
        row = capstone.evaluate("lookup", True)
        self.assertTrue(row["passed"])
        for answer in (row["answer"].replace("75%", "175%"), row["answer"] + " Pilot finished."):
            self.assertFalse(capstone.grade({**row, "answer": answer})["content_ok"])
        for change in ({"status": "denied"}, {"evidence": "N2@0"}):
            events = [{**row["events"][0], **change}, row["events"][1]]
            self.assertFalse(capstone.grade({**row, "events": events})["process_ok"])
        self.assertFalse(capstone.grade({**row, "state_ok": False})["passed"])

    def test_chart_escapes_labels_and_draws_each_point(self):
        svg = render("A & B", [{"x": 1, "<value>": 2}, {"x": 2, "<value>": 7}])
        doc = ElementTree.fromstring(svg)
        self.assertEqual(len(doc.findall(".//{*}circle")), 3)
        self.assertIn("&lt;value&gt;", svg)
