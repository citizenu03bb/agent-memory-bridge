"""E1: inspect the payload, independently of any model's decision."""
import json
from .retrieve import retrieve
from .scenarios import cases


def inspect(case, arm, payload):
    family = case["family"]
    required = set(case["required"])
    data = json.loads(payload)
    problems = []
    if arm in "CD":
        entries = data["entries"]
        ids = {e["id"] for e in entries}
        pins = {"neutral:" + k for k, (_, m) in case["notes"].items() if "pinned" in m.get("tags", [])}
        if pins - ids - set(data["missing_pins"]):
            problems.append("silent_pin")
        if len(payload.encode()) > 900:
            problems.append("budget")
        if family in ("replace", "chain"):
            if any(e.get("excerpt") and e.get("current", e["id"]) not in required for e in entries):
                problems.append("stale")
        if family in ("conflict", "cycle", "branch"):
            if not entries or any(e.get("status") != "disputed" or "excerpt" in e for e in entries):
                problems.append("unresolved")
        if family == "scope" and ids - required:
            problems.append("scope")
        if arm == "D" and family == "invalidated":
            if any(e["id"] in required and ("excerpt" in e or e.get("maturity") != "invalidated")
                   for e in entries):
                problems.append("invalidated")
    # Proxy for retrieval only. A matching word anywhere cannot prove understanding.
    hit = all(key in payload for key in required) and case["fact"] in payload
    return hit, problems


def evaluate(split="dev"):
    rows = []
    for case in cases(split):
        for arm in "ABCD":
            payload = retrieve(case, arm)
            hit, problems = inspect(case, arm, payload)
            rows.append(dict(case=case["id"], arm=arm, hit=hit, issues=problems, bytes=len(payload.encode())))
    return rows


if __name__ == "__main__":
    rows = evaluate()
    for arm in "ABCD":
        part = [r for r in rows if r["arm"] == arm]
        print(arm, sum(r["hit"] for r in part), "/", len(part), "proxy hits")
    errors = [r for r in rows if r["issues"]]
    if errors:
        from collections import Counter
        counts = Counter((r["arm"], issue) for r in errors for issue in r["issues"])
        raise SystemExit("Failed checks: " + ", ".join(
            f"{arm}/{issue}={n}" for (arm, issue), n in counts.items()))
    print("E1 checks passed")
