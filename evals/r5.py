"""Offline R5 workflow benchmark. See R5.md. No live stores or model calls."""
import argparse
from collections import Counter
import csv
import hashlib
from datetime import datetime, timezone
import json
import os
from math import ceil
from pathlib import Path
import platform
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from unittest.mock import patch

from agent_memory_bridge import core, reviews
from agent_memory_bridge.brief import brief
from agent_memory_bridge.graph import links
from . import e4, e4ter, e4ter_report, e5ter, r1
from .properties_report import table

ARCHIVE = e4.ROOT / "r5.json"
ARMS = ("Off", "Pending", "Reviewed")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def histories(private=False):
    group = []
    for s in e4.histories():
        if s["step"] == 1 and group:
            yield "E4", group
            group = []
        key = list(s["notes"])[-1]
        day, body = s["notes"][key].split(" ", 1)
        group.append((key, day+"T12:00", body, s["gold"], s["queries"] if group else []))
    yield "E4", group
    with e4ter.DATA.open(encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            gold = {"forward": [("b", "a", "supersedes")], "reverse": [("a", "b", "supersedes")],
                    "dispute": [("b", "a", "contradicts")], "skip": []}[row["gold"]]
            for lang in ("en", "fr"):
                yield "E4ter", [("a", "2026-01-"+row["earlier"], row[lang+"_before"], [], []),
                                ("b", "2026-01-"+row["later"], row[lang+"_after"], gold, [])]
    for task, cfg in e5ter.TASKS.items():
        notes = e5ter.notes(task)
        queries = [(q, cfg["gold"]) for _, q in cfg["queries"]]
        yield "E5ter", [(k, f"2026-02-{i:02}T12:00", text, [], queries if i == len(notes) else [])
                        for i, (k, text) in enumerate(notes.items(), 1)]
    if not private:
        return
    check(r1.private() == json.loads(r1.ARCHIVE.read_text()), "Private R1 replay changed")
    root = e4ter.e4blind.e4bis.PRIVATE
    for h, times, ref in zip(json.loads((root/"input.json").read_text()),
                             json.loads((root/"minutes.json").read_text()), e4ter_report.reference(), strict=True):
        group, gold = [], []
        for j, ((_, body, query), t) in enumerate(zip(h["notes"], times, strict=True)):
            if j:
                for i, labels in enumerate(ref["events"][j-1]["labels"]):
                    check(labels in (["replace"]*2, ["compatible"]*2), "Unresolved label")
                    if labels[0] == "replace":
                        gold.append((str(j), str(i), "supersedes"))
            stamp = datetime.fromtimestamp(t*60, timezone.utc).isoformat()
            group.append((str(j), stamp, body, gold.copy(), [(query, None)] if j else []))
        yield "E4bis", group


def size(value):
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return len(value.encode())


def decide(row, gold, ids, counts):
    key = row["id"]
    payload = size(reviews.get_review(key))
    for node in (row["src"], row["dst"]):
        payload += size(core.read_memory(node, warn=True))
    args = {}
    decision = "reject"
    for src, dst, rel in gold:
        if {ids[src], ids[dst]} == {row["src"], row["dst"]}:
            decision = "accept"
            args["relation"] = rel
            if rel == "supersedes":
                args["replacement"] = ids[src]
                counts["override"] += row["kind"] != r1.REPLACE or row["src"] != ids[src]
            else:
                counts["override"] += row["kind"] != r1.CONFLICT
            break
    event = reviews.decide_review(key, decision, "Fixture reference", "reviewer",
                                  evidence="user:fixture reference annotation", **args)
    counts[decision] += 1
    counts["review_bytes"] += payload + size(event)


def observe(suite, query, expected, gold, ids, notes, counts, pending, times):
    start = perf_counter_ns()
    text = brief("demo", query, 1500, "json")
    times["brief"].append(perf_counter_ns()-start)
    data = json.loads(text)
    entries = data["entries"]
    visible = {e.get("current", e["id"]) for e in entries}
    relevant = {r["id"] for r in pending if {r["src"], r["dst"]} & visible}
    hints = data.get("review_ids", [])
    check(size(text) <= 1500 and "reviews_unavailable" not in data, "Invalid brief")
    check(data.get("pending_reviews", 0) == len(relevant) and set(hints) <= relevant, "Wrong signal")
    counts["signals"] += bool(relevant)
    counts["ids"] += bool(hints)
    counts["brief_bytes"] += size(text)
    quoted = [e.get("current", e["id"]) for e in entries if "excerpt" in e]
    stale = {ids[b] for a, b, rel in gold if rel == "supersedes"}
    counts["empty"] += not entries
    counts["exposed"] += bool(stale.intersection(quoted))
    counts["first"] += bool(quoted and quoted[0] in stale)
    if quoted and quoted[0] in stale:
        counts["warned_first"] += any(quoted[0] in (r["src"], r["dst"]) for r in pending)
    if suite == "E4":
        # Adapt production slugs to the original E4 scoring convention.
        short = lambda node: node.removeprefix("neutral:")
        result = e4.score(entries, {short(ids[k]): v for k, v in notes.items()},
                          [(short(ids[a]), short(ids[b]), rel) for a, b, rel in gold],
                          short(ids[expected]) if expected else None)
        counts["correct"] += result["correct"]
    if suite == "E5ter":
        counts["critical"] += sum(ids[k] in quoted for k in expected)
    return entries, data["omitted"], data["missing_pins"]


def replay(suite, group, arm, stats):
    counts, times = stats
    ids, notes, snapshots = {}, {}, []
    for key, stamp, body, gold, queries in group:
        instant = datetime.fromisoformat(stamp)
        if instant.tzinfo is None:
            instant = instant.replace(tzinfo=timezone.utc)

        class Clock(datetime):
            @classmethod
            def now(cls):
                return instant

        with patch.object(core, "datetime", Clock):
            start = perf_counter_ns()
            result = core.record_memory("note-"+key, body, agent="pi", scope="project:demo",
                                        evidence="user:fixture")
            times["record"].append(perf_counter_ns()-start)
        check("skipped" not in result["reviews"] and not result["graph"].get("skipped"), "Scan failed")
        node = ids[key] = "neutral:" + Path(result["file"]).stem
        notes[key] = body
        counts["notice_bytes"] += size(reviews.record_notice(result))
        created = result["reviews"]["created"]
        counts["proposals"] += created
        pending = reviews.list_reviews()
        counts["peak"] = max(counts["peak"], len(pending))
        if arm != "Off":
            check(not reviews.enqueue_reviews(node, "repeat"), "Repeated proposal")
        if arm == "Reviewed":
            check(len(pending) == created, "Unexpected backlog")
            for row in pending:
                start = perf_counter_ns()
                decide(row, gold, ids, counts)
                times["review"].append(perf_counter_ns()-start)
            pending = reviews.list_reviews()
            check(not pending, "Open decision")
        active = {(a, b, r["relation"]) for (a, b), r in links.active_links().items()}
        target = {(ids[a], ids[b], rel) for a, b, rel in gold}
        check(active <= target and (arm == "Reviewed" or not active), "Unexpected link")
        if suite == "E4ter" and len(ids) == 2:
            counts["exact"] += active == target
        for query, expected in queries:
            snapshots.append(observe(suite, query, expected, gold, ids, notes, counts, pending, times))
    if suite == "E5ter":
        seen = {e.get("current", e["id"]) for entries, _, _ in snapshots for e in entries if "excerpt" in e}
        counts["covered"] += sum(ids[k] in seen for k in queries[0][1])
    return snapshots


def fingerprint():
    root = Path(core.__file__).parent
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*.py")):
        digest.update(path.relative_to(root).as_posix().encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()


def collect(private=False):
    output = {}
    for i, (suite, group) in enumerate(histories(private)):
        if suite not in output:
            output[suite] = {arm: (Counter(), dict(record=[], brief=[], review=[])) for arm in ARMS}
        snapshots = {}
        for arm in ARMS[i%3:] + ARMS[:i%3]:
            with TemporaryDirectory() as tmp, patch.dict(os.environ, {"HOME": tmp,
                    "AMB_NEUTRAL_DIR": tmp+"/neutral", "AMB_CODEX_DIR": tmp+"/codex",
                    "AMB_CLAUDE_PROJECTS_DIR": tmp+"/claude"}, clear=True):
                if arm == "Off":
                    with patch.object(reviews, "after_record", lambda *_: {"created": 0}):
                        snapshots[arm] = replay(suite, group, arm, output[suite][arm])
                else:
                    snapshots[arm] = replay(suite, group, arm, output[suite][arm])
        check(snapshots["Off"] == snapshots["Pending"], "Pending changed retrieval")
    return dict(python=platform.python_version(), source=fingerprint(), suites=output)


def validate(data, private):
    counts = {"E4": (68, 44), "E4ter": (44, 0), "E5ter": (16, 4)}
    if private:
        counts["E4bis"] = (16, 11)
    check(data["suites"].keys() == counts.keys(), "Incomplete suites")
    for suite, arms in data["suites"].items():
        check(set(arms) == set(ARMS), "Incomplete arms")
        for arm, (values, times) in arms.items():
            c = Counter(values)
            check((len(times["record"]), len(times["brief"])) == counts[suite], "Incomplete timings")
            check(all(ns > 0 for series in times.values() for ns in series), "Invalid duration")
            check(len(times["review"]) == c["accept"] + c["reject"]
                  == (c["proposals"] if arm == "Reviewed" else 0), "Decision count mismatch")
            check(c["first"] <= c["exposed"] <= len(times["brief"]), "Invalid exposure")
            check(c["warned_first"] <= min(c["signals"], c["first"]), "Invalid warning")
            check(arm != "Off" or not c["proposals"], "Off created proposals")
        for field in ("correct", "first", "exposed", "empty", "critical", "covered"):
            check(arms["Off"][0].get(field) == arms["Pending"][0].get(field), "Pending changed scores")


def report(data):
    print("# R5 · assisted review from record to retrieval\n")
    print("[Protocol](R5.md) · Python", data["python"], "· package SHA-256", data["source"], ". "
          "Each arm uses the same histories. Reviewed uses simulated, reference-informed decisions.\n")
    rows, burden = [], []
    for suite, arms in data["suites"].items():
        for arm, (values, times) in arms.items():
            c = Counter(values)
            if times["brief"]:
                rows.append([suite, arm, len(times["brief"]), c["correct"] if suite == "E4" else "—",
                             c["empty"], c["exposed"], c["first"], c["warned_first"], c["signals"], c["ids"]])
            total = c["brief_bytes"] + c["review_bytes"] + c["notice_bytes"]
            burden.append([suite, arm, len(times["record"]), c["proposals"], c["peak"], c["accept"],
                           c["reject"], c["override"], c["brief_bytes"], c["notice_bytes"], c["review_bytes"], total])
    table("Suite Arm Queries Correct Empty Stale-any Stale-first Flagged-first Signal ID-shown", rows)
    print("Correct uses the E4 first-choice or conflict rubric. Flagged-first counts stale first choices "
          "touching a pending pair. Signal and ID-shown count responses. Pending preserved all ranked entries, "
          "pin omissions and omission counts. No automatic links or duplicate proposals were observed.\n")
    print("## Review burden and incremental context\n")
    table("Suite Arm Writes Pairs Peak Accepted Rejected Overrides Brief-B Notice-B Review-B Total-B", burden)
    print("Peak is per history. Total includes brief and incremental review outputs only. "
          "Review includes inspection, source reads and decision. No human time or agent tokens inferred.\n")
    print("## Local wall time in milliseconds\n")
    latency = []
    for arm in ARMS:
        for op in ("record", "brief", "review"):
            ts = sorted(x for arms in data["suites"].values() for x in arms[arm][1][op])
            if ts:
                latency.append([arm, op, len(ts), round(median(ts)/1e6, 3),
                                round(ts[ceil(.95*len(ts))-1]/1e6, 3)])
    table("Arm Operation Calls Median P95", latency)
    controls = data["suites"]["E4ter"]
    print("E4 ter exact final relationships (Off, Pending, Reviewed) were",
          ", ".join(str(controls[a][0]["exact"])+"/22" for a in ARMS)+".\n")
    e5 = data["suites"]["E5ter"]
    print("E5 ter critical excerpt slots per query (8 possible) and distinct requirements across "
          "both queries per task (4 possible) follow in arm order.",
          ", ".join(f"{e5[a][0]['critical']}/8 and {e5[a][0]['covered']}/4" for a in ARMS)+".\n")
    usage = Counter()
    for row in json.loads(e5ter.ARCHIVE.read_text())["rows"]:
        u = row["usage"]
        usage[row["key"][-1]] += u["input_tokens"] + u["output_tokens"]
    print("Historical [E5 ter](E5TER_RESULTS.md) Codex totals including cached input were",
          ", ".join(f"{a} {usage[a]}" for a in "ABC")+". These were different sessions and fixtures. "
          "No new agent runs. Bytes here cannot establish agent token savings.\n")
    if "E4bis" in data["suites"]:
        print("## Interpretation\n")
        off, pending, reviewed = (Counter(data["suites"]["E4bis"][a][0]) for a in ARMS)
        print(f"On the five edited histories, pending pairs flagged {pending['warned_first']} "
              f"of {off['first']} stale first choices. After {reviewed['accept']} simulated approvals "
              f"({reviewed['override']} overrides), {reviewed['first']} stale choices ranked first "
              f"and {reviewed['exposed']} responses quoted obsolete notes. "
              f"Brief bytes saved against Off were {off['brief_bytes'] - reviewed['brief_bytes']}. "
              f"Notices and review outputs cost {reviewed['notice_bytes'] + reviewed['review_bytes']} bytes.\n")
        print("Tiny stores, known examples and blind model labels limit inference. Keep explicit decisions. "
              "Measure actual review effort and repeated reuse on unseen histories before claiming net savings.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--private", action="store_true")
    args = parser.parse_args()
    if args.private and not args.run:
        parser.error("--private requires --run")
    data = collect(args.private) if args.run else json.loads(ARCHIVE.read_text())
    validate(data, args.private or not args.run)
    if args.private:
        ARCHIVE.write_text(json.dumps(data, indent=1)+"\n")
    report(data)
