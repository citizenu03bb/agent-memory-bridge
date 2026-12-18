"""E5: verify tool trajectories, then score quality and paired costs."""
import argparse
import json
from math import fsum
from pathlib import Path

from . import e5
from .properties_report import table


def evidence(job, outputs):
    """IDs in the compact tail alone do not count as evidence."""
    gold = set(job["gold"])
    found = set()
    for output in outputs:
        if output.startswith("{"):
            for entry in json.loads(output)["entries"]:
                if entry.get("excerpt"):
                    found.add(entry.get("current", entry["id"]))
                for edge in entry.get("conflicts", []):
                    if set(edge) == gold:
                        found.update(edge)
        else:
            for line in output.splitlines():
                if line.startswith("[memory-status] "):
                    state = json.loads(line.removeprefix("[memory-status] "))
                    for edge in state.get("conflicts", []):
                        if set(edge) == gold:
                            found.update(edge)
            for key in gold:
                if key in job["reads"] and key + "\n" + job["reads"][key] in output:
                    found.add(key)
    return sorted(gold - found)


def evaluate(data):
    header = data["header"]
    jobs, cfg = header["jobs"], header["settings"]
    e5.check(header, jobs, dict(e5.settings(), ollama=cfg["ollama"]))
    calls = iter(data["calls"])
    results = {}
    for key, arm in e5.schedule(jobs):
        job = jobs[key]
        parts = e5.initial(job, arm)
        outputs = [parts[-1]]
        operations = []
        tool_time = job["timing"][arm]
        used = []
        for turn in range(3):
            prompt, schema = e5.request(parts, turn)
            row = next(calls, None)
            if (not row or (row["id"], row["arm"], row["turn"]) != (key, arm, turn)
                    or row["fingerprint"] != e5.signature([prompt, schema], cfg)):
                raise ValueError(f"Missing or mismatched call {key}/{arm}/{turn}")
            used.append(row)
            d = e5.decision(row, schema)
            tool = e5.follow(job, d)
            if not tool:
                break
            outputs.append(tool[0])
            tool_time += tool[1]
            operations.append(d["action"])
            parts.extend([row["response"], tool[0]])
        action = d["action"] if d else "invalid"
        sources = set(d["sources"]) if d else set()
        missing = evidence(job, outputs)
        correct = action == job["answer"]
        exact = correct and sources == set(job["gold"]) and not missing
        cost = {k: sum(r[k] for r in used) for k in ("input_tokens", "output_tokens")}
        results[key, arm] = dict(**cost, tokens=sum(cost.values()), seconds=fsum(r["seconds"] for r in used),
            tools=tool_time, operations=operations, action=action, sources=sorted(sources), correct=correct,
            exact=exact, initial=evidence(job, outputs[:1]), missing=missing,
            wrong=not correct and action in ("yes", "no"), unsupported=not exact and action in ("yes", "no"))
    if next(calls, None) is not None:
        raise ValueError("Unexpected trailing calls")
    return results


def paired(rows, keys, a, b):
    good = [k for k in keys if rows[k, a]["exact"] and rows[k, b]["exact"]]
    gains = sum(rows[k, b]["exact"] and not rows[k, a]["exact"] for k in keys)
    losses = sum(rows[k, a]["exact"] and not rows[k, b]["exact"] for k in keys)
    before, after = [sum(rows[k, arm]["tokens"] for k in good) for arm in (a, b)]
    return [a+"→"+b, gains, losses, len(good), before, after, before-after,
            f"{(before-after)/before:.1%}" if before else "—"]


def local_costs(data):
    _, calls, tasks = e5.materials()
    parts = dict(build=[], insert=[], query=[])
    for lang in ("en", "fr"):
        _, docs, jobs = e5.taskset(lang, tasks)
        inputs = [calls[k+"-passage"] for k in docs.values()]
        parts["build"].extend(inputs[:-1])
        parts["insert"].append(inputs[-1])
        parts["query"].extend(calls[j["id"]+"-shared-question"] for j in jobs)
    totals = {}
    timings = data["header"]["costs"]
    print("## Separate local extraction and index costs\n")
    for name, calls in parts.items():
        totals[name] = (sum(r["input_tokens"] + r["output_tokens"] for r in calls),
                        fsum(r["seconds"] for r in calls))
    table("Phase Archived-calls Local-tokens Archived-seconds",
          [[k, len(parts[k]), n, round(t, 3)] for k, (n, t) in totals.items()])
    table("SQLite-phase Extractions Replay-ms",
          [[phase, sum(r["count"] for k, r in timings.items() if k.endswith(phase)),
            round(1000*fsum(r["seconds"] for k, r in timings.items() if k.endswith(phase)), 2)]
           for phase in ("build", "insert", "warm")])
    count = len(parts["query"])
    print("One build and one insert per language, fresh question work per task each sweep.\n")
    amortized = []
    for sweeps in (1, 10):
        per = [(totals["build"][i]+totals["insert"][i]+sweeps*totals["query"][i])/(count*sweeps)
               for i in (0, 1)]
        amortized.append([sweeps, round(per[0], 1), round(per[1], 2)])
    table("Sweeps Local-tokens/task Local-seconds/task", amortized)
    print("Per-task main-agent totals below include every turn. Follow-ups are in chronological order.\n")


def report(data):
    results = evaluate(data)
    jobs = data["header"]["jobs"]
    print("# E5 · bounded local agent\n")
    print("A search/read, B brief, C brief with incremental index. All costs here are for the decision agent only.\n")
    totals, comparison = [], []
    for group in ("all", "en", "fr"):
        keys = [k for k, j in jobs.items() if group == "all" or j["lang"] == group]
        for arm in "ABC":
            rows = [results[k, arm] for k in keys]
            totals.append([group, arm, len(rows), *[sum(bool(r[k]) for r in rows) for k in
                           ("correct", "exact", "wrong", "unsupported", "initial", "missing")],
                           sum(r["action"] == "unknown" for r in rows), sum(r["action"] == "invalid" for r in rows),
                           sum(len(r["operations"]) for r in rows),
                           *[sum(r[k] for r in rows) for k in ("input_tokens", "output_tokens", "tokens")],
                           round(fsum(r["seconds"] for r in rows), 2), round(fsum(r["tools"] for r in rows)*1000, 1)])
        comparison.extend([group, *paired(results, keys, a, b)] for a, b in ("AB", "BC", "AC"))
    table("Set Arm N Decision Exact Wrong Unsupported Missing-start Missing-end Abstain Invalid Follow-ups In Out Total Model-s CLI+lookup-ms", totals)
    print("## Paired costs on shared exact successes only\n")
    table("Set Change Gains Losses Shared Before After Saved Saving", comparison)
    local_costs(data)
    print("## Individual tasks\n")
    details = []
    for (key, arm), r in sorted(results.items()):
        job = jobs[key]
        details.append([key, arm, job["answer"], r["action"], ",".join(job["gold"]), ",".join(r["sources"]) or "—",
                        ",".join(r["initial"]) or "—", ",".join(r["missing"]) or "—",
                        ",".join(r["operations"]) or "—", r["input_tokens"], r["output_tokens"], r["tokens"],
                        round(r["seconds"], 2), "yes" if r["exact"] else "no"])
    table("Task Arm Target Action Expected-IDs Cited Missing-start Missing-end Follow-ups In Out Total Model-s Exact", details)
    print("See [protocol and interpretation](E5.md).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--collect", type=Path)
    parser.add_argument("--archive", type=Path, default=e5.ARCHIVE)
    args = parser.parse_args()
    if args.collect:
        header, *calls = map(json.loads, args.collect.read_text().splitlines())
        e5.check(header, e5.routes()[0], dict(e5.settings(), ollama=header["settings"]["ollama"]))
        data = dict(header=header, calls=calls)
    else:
        data = json.loads(args.archive.read_text())
    report(data)
    if args.collect:
        with args.archive.open("x") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
