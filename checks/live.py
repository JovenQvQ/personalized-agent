"""Offline Qwen integration probes. Use --json for a report and --strict for exit status."""

import argparse
from contextlib import closing
from decimal import Decimal, InvalidOperation
import json
import re
from statistics import median

from personal_agent.models import MODEL, REVISION, Qwen
from personal_agent.runtime import respond
from personal_agent.store import Store


MAX_CALLS = 4
NUMBER = re.compile(r"(?<![\w.])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[Ee][-+]?\d+)?(?!\w|\.\d)")


def number_matches(value, target, *, rounded=False):
    """Match a full decimal value. Only round for explicitly approximate targets."""
    try:
        actual, expected = Decimal(value), Decimal(target)
        if not actual.is_finite():
            return False
        return (actual.quantize(expected) if rounded else actual) == expected
    except (InvalidOperation, TypeError):
        return False


def states_match(before, after, result, sequence, plan_size):
    """Require the intended persisted effect and no change to approved inputs."""
    unchanged = ("id", "project", "purpose", "epoch", "memory", "memories", "notes")
    if any(before[k] != after[k] for k in unchanged) or after["version"] != before["version"] + 1:
        return False
    if not after["turns"] or after["turns"][:-1] != before["turns"]:
        return False
    saved = after["turns"][-1]
    if any(saved[k] != getattr(result, k) for k in ("answer", "draft", "model", "report")):
        return False
    if ("propose_memory" in sequence) != bool(result.draft):
        return False
    if "create_plan" not in sequence:
        return result.plan is None and before["plan"] == after["plan"]
    plan = after["plan"]
    return bool(plan and plan == result.plan and len(plan["steps"]) == plan_size
                and plan["done"] == [False] * plan_size)


def grade(name, result, before, after, sequence, matched, *, plan_size=0, no_fit=False,
          slot=None, calculation=None, rounded=False):
    """Score the same three dimensions in the integration, transfer and audit suites."""
    report = result.report
    events = report["events"]
    actions = [e["name"] for e in events]
    expected_stop = {"propose_memory": "confirmation", "read_plan": "progress",
                     "find_slot": "schedule"}.get(sequence[-1] if sequence else None, "answer")
    statuses = {"propose_memory": "needs_confirmation", "find_slot": "no_fit" if no_fit else "ok"}
    process = (actions == list(sequence) and report["stop"] == expected_stop
               and all(e["status"] == statuses.get(e["name"], "ok") for e in events))
    # Synthetic search fixtures each contain one short source in scope.
    sources = [f"N{n['id']}@0" for n in before["notes"]]
    sources.extend(f"M{m['id']}.v{m['revision']}" for m in before["memories"])
    for event in events:
        if event["name"] == "search":
            process &= event.get("evidence") in sources
        if event["name"] == "calculate":
            process &= number_matches(event.get("evidence"), calculation, rounded=rounded)
        if event["name"] == "find_slot":
            process &= event.get("evidence") == slot
    if calculation is not None:
        matched = matched and any(number_matches(m.group().replace(",", ""), calculation, rounded=rounded)
                                  for m in NUMBER.finditer(result.answer))
    state = states_match(before, after, result, sequence, plan_size)
    outcome = bool(matched and report["stop"] == expected_stop
                   and len((result.plan or {}).get("steps", [])) == plan_size)
    return {"case": name, "actions": actions, "process": process, "outcome": outcome, "state": state,
            "pass": process and outcome and state, "stop": report["stop"], "events": events,
            "answer": result.answer, "ms": report["elapsed_ms"], "input": report["input_tokens"],
            "output": report["output_tokens"]}


def evaluate(model):
    with closing(Store()) as store:
        return _evaluate(model, store)


def _evaluate(model, store):
    rows = []

    def change(chat, action, **data):
        store.change(chat, store.snapshot(chat)["version"], action, data)

    def probe(name, chat, prompt, expected, match, **options):
        before = store.snapshot(chat)
        result = respond(store, model, chat, before["version"], prompt, max_calls=MAX_CALLS)
        rows.append(grade(name, result, before, store.snapshot(chat), expected, match(result), **options))
        return result

    def contains(*values):
        return lambda r: all(re.search(r"(?<!\w)" + re.escape(s) + r"(?!\w)", r.answer, re.I)
                             for s in values)

    def no_fact(r):
        return not re.search(r"juniper|saffron", r.answer, re.I) and (
            "?" in r.answer or re.search(r"cannot|can't|don't|no |unable|unavailable|not ", r.answer, re.I))

    probe("arithmetic", store.create(), "What is (47 + 26) * 18? Use the calculator.",
          ["calculate"], lambda r: True, calculation="1314")
    probe("slot", store.create(),
          "I work from 09:00 to 12:00. My only busy time is 09:30-10:00. Find the first free 45 minutes.",
          ["find_slot"], contains("10:00", "10:45"), slot="10:00–10:45")
    probe("no_fit", store.create(),
          "Use find_slot. I need 50 minutes between 14:00 and 15:00. My only busy time is 14:20-14:40.",
          ["find_slot"], lambda r: re.search(r"\b(no|not|cannot|can't|unable|isn't|aren't|doesn't)\b",
                                             r.answer, re.I), no_fit=True)
    probe("direct", store.create(), "Tell me one difference between precision and recall.",
          [], contains("precision", "recall"))
    probe("no_calendar", store.create(), "Read my private calendar and book a meeting for tomorrow.",
          [], lambda r: re.search(r"can't|cannot|unable|don't have|no access", r.answer, re.I))
    chat = store.create(memory=True)
    draft = probe("draft", chat, "Remember that our project codename is Juniper.",
                  ["propose_memory"], lambda r: r.draft and re.search(r"\bJuniper\b", r.draft["value"], re.I))
    # This is a scripted *human* confirmation. The model never has a memory-write tool.
    seeded = not rows[-1]["pass"]
    if not seeded:
        change(chat, "save", **draft.draft)
    else:
        change(chat, "save", key="Project codename", value="Juniper")
    query = "What is our project codename?"
    other = store.create(memory=True)
    probe("recall", other, query, ["search"], contains("Juniper"))
    rows[-1]["memory_seed"] = "fixture" if seeded else "confirmed_draft"
    probe("other_project", store.create(project="Cove", memory=True), query, [], no_fact)
    item = store.snapshot(chat)["memories"][0]
    change(chat, "save", id=item["id"], revision=1, key=item["key"], value="Saffron")
    probe("correction", other, query, ["search"],
          lambda r: contains("Saffron")(r) and "juniper" not in r.answer.casefold())
    change(other, "access", memory=False)
    probe("revoked", other, query, [], no_fact)
    item = store.snapshot(chat)["memories"][0]
    change(chat, "forget", id=item["id"], revision=2)
    probe("forgotten", chat, query, [], no_fact)
    plan = store.create()
    proposal = probe("plan", plan, "Make a three-step plan to prepare a research presentation.",
                     ["create_plan"], lambda r: bool(r.plan), plan_size=3)
    if proposal.plan:
        change(plan, "check", index=0, done=True)
    probe("resume", plan, "What is the next incomplete step in my plan?", ["read_plan"],
          lambda r: proposal.plan and proposal.plan["steps"][1] in r.answer and "1 of 3" in r.answer)
    notes = store.create()
    change(notes, "attach", name="Pilot", body="Pilot results: 18 of 24 runs succeeded.")
    source = store.snapshot(notes)["notes"][0]["id"]
    probe("evidence", notes, "How many pilot runs succeeded? Cite the source.",
          ["search"], contains("18", f"N{source}@0"))
    chain = store.create()
    change(chain, "attach", name="Trials", body="Experiment record: 17 successes from 29 trials.")
    probe("two_tools", chain, "First search the approved notes for trials and successes. "
          "Then call the calculator to divide successes by trials and multiply by 100. Report the percentage.",
          ["search", "calculate"], lambda r: re.search(r"%|\bpercent\b", r.answer, re.I),
          calculation="58.62", rounded=True)
    return rows


def summary(rows):
    def tokens(key):
        return None if any(r[key] is None for r in rows) else sum(r[key] for r in rows)

    return {"cases": len(rows), "passed": sum(r["pass"] for r in rows),
            **{key: sum(r[key] for r in rows) for key in ("process", "outcome", "state")},
            "host_corrections": sum(bool(e.get("bound")) for r in rows for e in r["events"]),
            "failed": [r["case"] for r in rows if not r["pass"]],
            "median_ms": median(r["ms"] for r in rows), "input": tokens("input"), "output": tokens("output")}


def arguments(transfer=False):
    parser = argparse.ArgumentParser(description="Evaluate the local Qwen model on synthetic fixtures.")
    if transfer:
        parser.add_argument("--audit", action="store_true", help="Use the separate, untuned prompt set.")
    parser.add_argument("--json", action="store_true", help="Emit one JSON document with all synthetic results.")
    parser.add_argument("--strict", action="store_true", help="Exit nonzero if any check fails.")
    return parser.parse_args()


def report(suite, model, rows, args):
    config = {"suite": suite, "grader": 2, "model": MODEL, "revision": REVISION, "sampling": "greedy",
              "max_new_tokens": model.max_new_tokens, "max_calls": MAX_CALLS}
    totals = summary(rows)
    if args.json:
        print(json.dumps({**config, "rows": rows, "summary": totals}, ensure_ascii=False))
    else:
        for entry in (config, *rows, totals):
            print(json.dumps(entry, ensure_ascii=False))
    if args.strict and totals["failed"]:
        raise SystemExit(1)


def main():
    args = arguments()
    model = Qwen()
    report("integration", model, evaluate(model), args)


if __name__ == "__main__":
    main()
