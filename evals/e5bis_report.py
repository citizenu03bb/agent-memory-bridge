"""Reconstruct the initial prompts and score recorded Codex usage offline."""
import argparse
import json
from math import fsum
from pathlib import Path
import re

from . import e5bis_agent as pilot
from .properties_report import table

p = pilot.p


def evidence(job):
    payload = job["payload"]
    if payload.startswith("{"):
        return {e.get("current", e["id"]) for e in json.loads(payload)["entries"] if e.get("excerpt")}
    return set(re.findall(r"^read (neutral:n\d+)$", payload, re.M))


def score(row, job, task):
    needed = {"neutral:"+k for k in task["sources"].split(",")}
    initial = evidence(job)
    found = set(initial)
    for command in row["commands"]:
        for name in re.findall(r"\b(n\d+)\.txt\b", command):
            if name+".txt" in job["files"]:
                found.add("neutral:"+name)
    try:
        answer = json.loads(row["response"])
    except ValueError:
        answer = None
    valid = (isinstance(answer, dict) and set(answer) == {"answer", "sources"}
             and answer["answer"] in ("A", "B", "C", "unknown")
             and isinstance(answer["sources"], list) and all(isinstance(s, str) for s in answer["sources"]))
    correct = valid and answer["answer"] == task["answer"]
    exact = correct and set(answer["sources"]) == needed and needed <= found
    u = row["usage"]
    if not 0 <= u["cached_input_tokens"] <= u["input_tokens"] or u["output_tokens"] < 0:
        raise ValueError("Invalid token counts")
    total = u["input_tokens"] + u["output_tokens"]
    return dict(correct=correct, exact=exact, initial=sorted(needed-initial), missing=sorted(needed-found),
                total=total, uncached=total-u["cached_input_tokens"], **u,
                seconds=row["seconds"], tools=len(row["commands"]))


def evaluate(rows, index):
    tasks = p.load("_tasks")
    jobs = pilot.routes(index)
    results = {}
    if len({r["version"] for r in rows}) != 1:
        raise ValueError("Mixed or missing CLI versions")
    for row, key in zip(rows, pilot.schedule(jobs), strict=True):
        if row["key"] != key or row["fingerprint"] != p.e5.signature([jobs[key]], pilot.FLAGS):
            raise ValueError("Unexpected trajectory or input")
        results[key] = score(row, jobs[key], tasks[key[:-2]])
    return results


def paired(results, first, second):
    keys = list(p.load("_tasks"))
    old, new = [{k for k in keys if results[k+"-"+a]["exact"]} for a in (first, second)]
    both = old & new
    def sums(field):
        return [sum(results[k+"-"+a][field] for k in both) for a in (first, second)]
    a, b = sums("total")
    x, y = sums("uncached")
    return [first+"→"+second, len(new-old), len(old-new), len(both), a, b, a-b,
            f"{(a-b)/a:.2%}" if a else "—", x-y]


def report(rows, index):
    results = evaluate(rows, index)
    print("# E5 bis · Codex CLI historical task replay\n")
    print(rows[0]["version"], "· A search/read · B brief · C brief plus local topic index\n")
    print("Cached tokens are included in input. Total is input plus output. "
          "Net excludes cached input and is not a billing estimate.\n")
    totals = []
    for arm in "ABC":
        group = [v for k, v in results.items() if k.endswith("-"+arm)]
        totals.append([arm, *[sum(r[k] for r in group) for k in ("correct", "exact", "tools", "input_tokens",
                       "cached_input_tokens", "output_tokens", "total", "uncached")],
                       round(fsum(r["seconds"] for r in group), 2)])
    table("Arm Correct Exact Follow-ups Input Cached Output Total Net CLI-seconds", totals)
    print("## Paired exact successes\n")
    table("Change Gains Losses Shared Before After Saved Saving Net-saved", [paired(results, *ab) for ab in ("AB", "BC", "AC")])
    print("## Per-task agent costs\n")
    table("Task Exact Missing-start Missing-end Input Cached Output Total Net CLI-seconds",
          [[key, "yes" if r["exact"] else "no", ",".join(r["initial"]) or "—", ",".join(r["missing"]) or "—",
            r["input_tokens"], r["cached_input_tokens"], r["output_tokens"], r["total"], r["uncached"],
            round(r["seconds"], 2)] for key, r in sorted(results.items())])
    print("## Local topic classification only\n")
    calls = index["rows"]
    local = []
    for phase, group in [("build", calls[:15]), ("insert", calls[15:16]), ("warm", []), ("query", calls[16:])]:
        local.append([phase, len(group), sum(r["input_tokens"]+r["output_tokens"] for r in group),
                      round(fsum(r["seconds"] for r in group), 3)])
    table("Phase Calls Local-tokens Seconds", local)
    for n in (1, 10):
        per = ((local[0][2]+local[1][2])/n+local[3][2])/4
        print(f"- {n} sweep(s) · {per:.1f} local tokens per task")
    print("\nSee [protocol and limitations](E5BIS.md).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--collect", type=Path)
    parser.add_argument("--archive", type=Path, default=p.ARCHIVE)
    parser.add_argument("--index", type=Path, default=p.INDEX)
    args = parser.parse_args()
    rows = (list(map(json.loads, args.collect.read_text().splitlines())) if args.collect
            else json.loads(args.archive.read_text()))
    report(rows, json.loads(args.index.read_text()))
    if args.collect:
        with args.archive.open("x") as f:
            json.dump(rows, f, ensure_ascii=False, indent=2)
            f.write("\n")
