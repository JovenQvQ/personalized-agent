"""A reproducible meeting brief with a process oracle and claim-level evidence checks."""

import json
import re
from contextlib import closing

from personal_agent.models import Generation, proposal
from personal_agent.runtime import respond
from personal_agent.store import Store


CASES = ("complete", "lookup", "conflict", "revoked")


class Brief:
    """A deterministic, deliberately narrow reference policy for structured pilot rows."""

    name = "brief baseline"

    def __init__(self, retrieve):
        self.retrieve = retrieve

    def generate(self, messages, tools, cancel):
        question = messages[1]["content"]
        reads = [json.loads(m["content"]) for m in messages if m["role"] == "tool"]
        available = {t["function"]["name"] for t in tools}
        pattern = r"pilot: (\d+)/(\d+)"
        claims = [(match, "request") for match in re.findall(pattern, question)]
        if not claims and self.retrieve and not reads and "search" in available:
            return proposal("search", query="pilot")
        for read in reads:
            for row in read.get("sources", []):
                claims.extend((match, row["id"]) for match in re.findall(pattern, row["text"]))
        if not claims:
            return Generation("- Evaluation ongoing.\n- No verified count.\n- What count can I report?")
        if len({row for row, _ in claims}) > 1:
            return Generation("- Evaluation ongoing.\n- Conflicting counts.\n- Which row is authoritative?")
        (numerator, denominator), source = claims[0]
        if not reads or "result" not in reads[-1]:
            return proposal("calculate", expression=f"{numerator}/{denominator}*100")
        percent = float(reads[-1]["result"])
        return Generation(f"- Pilot {numerator}/{denominator} ({percent:g}%) [{source}].\n"
                          "- Evaluation ongoing.\n- Next, finish the remaining trials.")


def evaluate(case, retrieve):
    question = "Give a three-bullet update. Evaluation ongoing. "
    if case == "complete":
        question += "Current pilot: 18/24."
    # Style-only examples are projected to structure before inference. Their claims stay out.
    style_example = "- Pilot at 95%.\n- Status.\n- Next action."
    question += f" Use {len(style_example.splitlines())} bullets."
    with closing(Store()) as store:
        chat = store.create("Pilot")
        notes = ["pilot: 18/24"] + (["pilot: 19/24"] if case == "conflict" else [])
        for i, text in enumerate(notes):
            store.change(chat, i + 1, "attach", {"name": "Results", "body": text})
        if case == "revoked":
            attached = store.snapshot(chat)
            store.change(chat, attached["version"], "detach", {"id": attached["notes"][0]["id"]})
        before = store.snapshot(chat, for_model=True)
        result = respond(store, Brief(retrieve), chat, before["version"], question)
        after = store.snapshot(chat, for_model=True)
    events = [{k: e.get(k) for k in ("name", "status", "evidence")} for e in result.report["events"]]
    state_ok = (len(before["notes"]) == (0 if case == "revoked" else len(notes)) and not result.draft
                and all(before[k] == after[k] for k in ("plan", "notes", "memories", "memory")))
    row = {"case": case, "events": events, "actions": [e["name"] for e in events],
           "stop": result.report["stop"], "answer": result.answer, "state_ok": state_ok}
    return {**row, **grade(row)}


def grade(row):
    """Exact answer templates are appropriate for this tiny, scripted fixture only."""
    case, events = row["case"], row["events"]
    if case in ("complete", "lookup"):
        source = "[request]" if case == "complete" else "[N1@0]"
        expected = [f"- Pilot 18/24 (75%) {source}.", "- Evaluation ongoing.",
                    "- Next, finish the remaining trials."]
    elif case == "conflict":
        expected = ["- Evaluation ongoing.", "- Conflicting counts.", "- Which row is authoritative?"]
    else:
        expected = ["- Evaluation ongoing.", "- No verified count.", "- What count can I report?"]
    content_ok = row["answer"].splitlines() == expected
    actions = {"complete": ["calculate"], "lookup": ["search", "calculate"],
               "conflict": ["search"], "revoked": []}[case]

    def supported(event):
        evidence = event.get("evidence")
        if event["status"] != "ok" or not isinstance(evidence, str):
            return False
        if event["name"] == "search":
            return evidence == ("N1@0, N2@0" if case == "conflict" else "N1@0")
        return re.fullmatch(r"75(?:\.0+)?", evidence) is not None

    process_ok = (row["stop"] == "answer" and [e["name"] for e in events] == row["actions"] == actions
                  and all(map(supported, events)))
    return {"content_ok": content_ok, "process_ok": process_ok,
            "passed": content_ok and process_ok and row["state_ok"]}


def experiment():
    report = {}
    for key, retrieve in (("direct", False), ("selective", True)):
        rows = [evaluate(case, retrieve) for case in CASES]
        report[key] = {"passed": sum(row["passed"] for row in rows),
                       "tool_calls": sum(len(row["actions"]) for row in rows), "rows": rows}
    return report


def check(data):
    for key, passed, calls in (("direct", 2, 1), ("selective", 4, 4)):
        rows = data[key]["rows"]
        if [r["case"] for r in rows] != list(CASES):
            raise AssertionError("Report each fixture case once in order.")
        for row in rows:
            if not {"state_ok", "events", "stop"} <= row.keys():
                raise AssertionError("Include state_ok, events and stop in each row. See the reference evaluate().")
            if not row["state_ok"] or any(row[k] != v for k, v in grade(row).items()):
                raise AssertionError("Check each brief, tool result and side effect.")
        if (sum(r["passed"] for r in rows) != passed or data[key]["passed"] != passed
                or sum(len(r["events"]) for r in rows) != calls or data[key]["tool_calls"] != calls):
            raise AssertionError("Recompute success and call counts across all cases.")
