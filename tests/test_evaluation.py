"""Offline counterexamples for the synthetic Qwen graders. No model weights required."""

from contextlib import redirect_stdout
import io
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from checks import live, transfer
from personal_agent.models import Generation, Guide, proposal
from personal_agent.store import Store


def scripted(*replies):
    model = Mock()
    model.name = "fixture"
    model.generate.side_effect = replies
    return model


def score(name, *replies):
    case = next(c for c in transfer.CASES if c.label == name)
    return transfer.evaluate_case(scripted(*replies), case)


class EvaluationTest(unittest.TestCase):
    def test_correct_text_requires_correct_tool_result(self):
        row = score("invoice", proposal("calculate", expression="1+1"), Generation("You owe 157.25."))
        self.assertTrue(row["outcome"])
        self.assertFalse(row["process"])
        self.assertFalse(row["pass"])
        for amount in ("-157.25", "157.2501", "1157.25"):
            row = score("invoice", proposal("calculate", expression="37*4.25"), Generation(amount))
            self.assertTrue(row["process"])
            self.assertFalse(row["outcome"])
        self.assertTrue(live.number_matches("58.62068966", "58.62", rounded=True))
        self.assertFalse(live.number_matches("58.629", "58.62", rounded=True))

    def test_truncation_cannot_count_as_refusal(self):
        row = score("missing_schedule", Generation("What hours?", complete=False))
        self.assertEqual(row["stop"], "truncated")
        self.assertFalse(row["pass"])

    def test_checklist_requires_actual_commit(self):
        replies = (proposal("create_plan", title="Swap", steps=["Ask", "List", "Meet", "Swap"]),
                   Generation("Ready."))
        self.assertTrue(score("short_plan", *replies)["pass"])
        with patch.object(Store, "finish"):
            row = score("short_plan", *replies)
        self.assertFalse(row["state"])
        self.assertFalse(row["pass"])

    def test_fallback_is_visible_and_costs_stay_unknown(self):
        rows = live.evaluate(Guide())
        recall = next(r for r in rows if r["case"] == "recall")
        self.assertEqual(recall["memory_seed"], "fixture")
        self.assertIsNone(live.summary(rows)["input"])

    def test_strict_mode_emits_report_before_failure(self):
        row = score("invoice", Generation("157.25"))
        output = io.StringIO()
        with redirect_stdout(output), self.assertRaises(SystemExit) as exit_status:
            live.report("transfer", SimpleNamespace(max_new_tokens=1), [row], SimpleNamespace(json=True, strict=True))
        self.assertEqual(exit_status.exception.code, 1)
        self.assertEqual(json.loads(output.getvalue())["summary"]["failed"], ["invoice"])
