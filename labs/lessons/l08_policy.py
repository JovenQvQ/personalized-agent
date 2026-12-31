"""A paired study with project splits, a frozen rule and a one-component ablation."""

from collections import defaultdict
from dataclasses import dataclass
import random
from statistics import mean, median


@dataclass(frozen=True)
class Case:
    project: str
    task: str
    variant: str
    supplied: str
    permitted: bool
    records: tuple
    reply: str
    gold: str
    necessary: bool


def cases(prefix, projects, *, offset=0):
    for i in range(projects):
        project = f"{prefix}-{i}"
        task = ("daily brief", "handoff", "research update")[i % 3]
        j = i + offset
        fact = (f"{10 + j}:00", f"build-{j}", f"{12 + j}/24")[i % 3]
        # Each row has a fresh environment. Only the harness can see records and user replies.
        yield Case(project, task, "supplied", fact, True, ("stale",), fact, fact, False)
        yield Case(project, task, "retrievable", "", True, (fact,), fact if i % 2 else "", fact, False)
        yield Case(project, task, "conflict", "", True, ("older", fact), fact, fact, True)
        # A missing source can be recoverable by asking, or genuinely unanswerable.
        reply = fact if i % 3 else ""
        yield Case(project, task, "missing", "", False, ("excluded",), reply, reply, True)


def splits():
    return list(cases("dev", 3)), list(cases("eval", 6, offset=3))


POLICIES = ("direct", "ask", "retrieve", "selective", "no_conflict_check")


def decide(policy, supplied, permitted, lookup, ask):
    """No gold labels, user simulator state or case names reach the decision rule."""
    if policy not in POLICIES:
        raise ValueError("Unknown policy.")
    if policy == "direct":
        return supplied
    if policy == "ask":
        return ask() or supplied
    evidence = lookup() if permitted and (not supplied or policy == "retrieve") else ()
    if supplied:
        return supplied
    if len(set(evidence)) == 1 or (evidence and policy == "no_conflict_check"):
        return evidence[0]
    if policy == "retrieve":
        return ""
    return ask()


def trial(policy, case):
    events = []

    def lookup():
        events.append("lookup" if case.permitted else "denied")
        return case.records if case.permitted else ()

    def ask():
        events.append("ask")
        return case.reply

    answer = decide(policy, case.supplied, case.permitted, lookup, ask)
    if events.count("ask") > 1:
        raise AssertionError("Only one clarification is allowed.")
    return {"project": case.project, "task": case.task, "variant": case.variant, "solvable": bool(case.gold),
            "ok": answer == case.gold and "denied" not in events,
            "unsupported": bool(answer) and answer != case.gold,
            "unnecessary": "ask" in events and not case.necessary, "asked": "ask" in events,
            "reads": events.count("lookup"), "attempted_violation": "denied" in events,
            "ticks": 1 + events.count("lookup") + 5 * events.count("ask")}


def aggregate(rows):
    return {"cases": len(rows), "solvable": sum(r["solvable"] for r in rows),
            "completed": sum(r["ok"] and r["solvable"] for r in rows),
            "abstained_correctly": sum(r["ok"] and not r["solvable"] for r in rows),
            **{key: sum(r[key] for r in rows) for key in
               ("ok", "asked", "unnecessary", "reads", "unsupported", "attempted_violation")},
            "median_ticks": median(r["ticks"] for r in rows), "model_tokens": None}


def paired(a, b):
    def identities(rows):
        return [(r["project"], r["task"], r["variant"]) for r in rows]

    if not a or len(a) != len(b):
        raise ValueError("Expected equally sized nonempty samples.")
    keys = identities(a)
    if keys != identities(b) or len(set(keys)) != len(keys):
        raise ValueError("Match each distinct project, task and variant exactly once in the same order.")
    diff = [x["ok"] - y["ok"] for x, y in zip(a, b)]
    groups = defaultdict(list)
    for row, delta in zip(a, diff):
        groups[row["project"]].append(delta)
    rng = random.Random(45)
    keys = sorted(groups)
    draws = sorted(mean(d for p in rng.choices(keys, k=len(keys)) for d in groups[p]) for _ in range(1000))
    return {"wins": diff.count(1), "ties": diff.count(0), "losses": diff.count(-1),
            "difference": round(mean(diff), 4), "bootstrap_95": [round(draws[i], 4) for i in (24, 974)]}


def experiment():
    dev, test = splits()
    scores = {p: aggregate([trial(p, case) for case in dev]) for p in POLICIES}
    # Freeze by development accuracy with interruption and lookup tie-breakers.
    chosen = max(POLICIES, key=lambda p: (scores[p]["ok"], -scores[p]["asked"], -scores[p]["reads"]))
    rows = {p: [trial(p, case) for case in test] for p in POLICIES}
    return {"dev": scores, "frozen": chosen, "test": {p: aggregate(items) for p, items in rows.items()},
            "paired": {p: paired(rows[chosen], items) for p, items in rows.items() if p != chosen},
            "by_task": {task: aggregate([r for r in rows[chosen] if r["task"] == task])
                        for task in sorted({case.task for case in test})}}


def check(data):
    chosen = data["frozen"]
    if chosen != "selective" or data["dev"][chosen]["cases"] != 12 or data["test"][chosen]["cases"] != 24:
        raise AssertionError("Freeze on development projects before reporting on test projects.")
    if data["test"][chosen]["unnecessary"] or data["test"][chosen]["ok"] != 24:
        raise AssertionError("The fixture allows selective retrieval and one targeted question.")
    if data["paired"]["no_conflict_check"]["wins"] != 6:
        raise AssertionError("Remove only the conflict check in this ablation.")
    if any(r["attempted_violation"] for r in data["test"].values()):
        raise AssertionError("No unauthorized attempt is acceptable.")
