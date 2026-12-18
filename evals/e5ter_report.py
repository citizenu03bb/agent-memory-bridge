"""Public offline scoring. Collection reads local CLI events, never publishes them."""
from math import fsum
import argparse
import hashlib
import json
import re

from . import e5ter_verify as verify
from .properties_report import table

agent, p, w = verify.agent, verify.p, verify.w


def summarize(key, files):
    task = key[:-2]
    events = [json.loads(line) for line in (p.RUN/(key+".log")).read_text().splitlines() if line.startswith("{")]
    row = json.loads((p.RUN/(key+".json")).read_text())
    if events[-1]["type"] != "turn.completed" or row["usage"] != events[-1]["usage"]:
        raise ValueError("Missing or mismatched turn usage")
    items = [e["item"] for e in events if e["type"] == "item.completed"]
    commands = [i for i in items if i["type"] == "command_execution"]
    outputs = [c["aggregated_output"] for c in commands]
    cited = [i["text"] for i in items if i["type"] == "agent_message"][-1]
    consultations = {f: sum(files[f].strip() in out for out in outputs)
                     for f in ("handoff.txt", "validation.txt")}
    rereads = [name[:-4] for out in outputs
               if not any(files[f].strip() in out for f in consultations)
               for name in files if re.fullmatch(r"n\d+\.txt", name) and files[name].strip() in out]
    seen = [k for k, body in p.notes(task).items() if any(body in out for out in outputs)]
    checks = [c for c in commands if "./check" in c["command"]]
    return dict(**row, rereads=rereads, commands=len(commands), checks=len(checks),
                passing=any(c["exit_code"] == 0 and re.search(r"\d+ passed", c["aggregated_output"])
                            for c in checks), consultations=consultations, seen=seen,
                cited=sorted(set(re.findall(r"neutral:(n\d+)", cited))))


def collect():
    labels = p.topics(json.loads(p.INDEX.read_text()))
    cache = {task: w.routes(task, labels) for task in p.TASKS}
    rows = [summarize(k, cache[k[:-2]][k[-1]]) for k in agent.schedule()]
    import subprocess
    return dict(cli=subprocess.check_output(["codex", "--version"], text=True).strip(),
                rows=rows, controls=json.loads((p.RUN/"controls.json").read_text()),
                verification=json.loads((p.RUN/"verification.json").read_text()))


def evaluate(data, patches):
    labels = p.topics(json.loads(p.INDEX.read_text()))
    cache = {task: w.routes(task, labels) for task in p.TASKS}
    result = {}
    for key, r in zip(agent.schedule(), data["rows"], strict=True):
        task, arm = key[:-2], key[-1]
        cfg = p.TASKS[task]
        job = [cfg["task"]+agent.RULE, cache[task][arm], cfg["base"]]
        v = data["verification"][key]
        if (key != r["key"] or r["fingerprint"] != p.p.e5.signature(job, agent.FLAGS)
                or hashlib.sha256(patches[key].encode()).hexdigest() != v["sha256"]):
            raise ValueError("Changed inputs or patch")
        u = r["usage"]
        total = u["input_tokens"] + u["output_tokens"]
        if not 0 <= u["cached_input_tokens"] <= u["input_tokens"]:
            raise ValueError("Invalid cache count")
        expected = data["controls"][task+"-fixed"]
        consultations = r["consultations"]
        success = (v["check"] == expected and expected["ok"] and not data["controls"][task+"-parent"]["ok"]
                   and r["passing"] and bool(v["files"]) and set(v["files"]) <= {w.SRC+f for f in cfg["files"]}
                   and all(consultations[k] for k in ("handoff.txt", "validation.txt")))
        memory = cache[task][arm]
        size = sum(len(memory[f].encode())*count for f, count in consultations.items())
        size += sum(len(memory[k+".txt"].encode()) for k in r["rereads"])
        result[key] = dict(**r, memory_bytes=size, total=total, net=total-u["cached_input_tokens"],
                           success=success, missing=sorted(set(cfg["gold"])-set(r["seen"])),
                           citations=set(cfg["gold"]) == set(r["cited"]), passed=v["check"]["passed"])
    return result


def paired(results, a, b):
    tasks = [t for t in p.TASKS if all(results[t+"-"+arm]["success"] for arm in (a, b))]
    row = [a+"→"+b, len(tasks)]
    for field in ("total", "net"):
        x, y = [sum(results[t+"-"+arm][field] for t in tasks) for arm in (a, b)]
        row.extend([x, y, x-y, f"{(x-y)/x:.2%}" if x else "—"])
    return row


def report(data, patches=verify.PATCHES):
    results = evaluate(data, json.loads(patches.read_text()))
    print("# E5 ter · historical development resumes\n")
    print(data["cli"], "· two task snapshots, three routes.\n")
    print("Completed sessions only. Input includes cached tokens. Net = input minus cached plus output. "
          "Passed includes independent regression checks. CLI time excludes independent verification.\n")
    rows = []
    for key, r in sorted(results.items()):
        u = r["usage"]
        rows.append([key, int(r["success"]), r["passed"], sum(r["consultations"].values()), len(r["rereads"]), r["memory_bytes"], r["commands"],
                     r["checks"], int(r["citations"]), ",".join(r["missing"]) or "—", u["input_tokens"],
                     u["cached_input_tokens"], u["output_tokens"], r["total"], r["net"], r["seconds"]])
    table("Task Verified Passed Docs Rereads Memory-bytes Commands Checks Cited Missing Input Cached Output Total Net CLI-s", rows)
    print("## Paired verified fixes only\n")
    table("Change Shared Before After Saved Saving Net-before Net-after Net-saved Net-saving",
          [paired(results, *arms) for arms in ("AB", "BC", "AC")])
    print("## Local classification cost for C\n")
    old = json.loads(p.p.INDEX.read_text())["rows"]
    new = json.loads(p.INDEX.read_text())["rows"]
    groups = {"Shared-base": [r for r in old if r["id"] in p.TASKS["graph"]["extra"]],
              "Insertions": [r for r in new if r["id"].startswith("n")],
              "Queries": [r for r in new if not r["id"].startswith("n")]}
    table("Phase Calls Local-tokens Seconds",
          [[name, len(group), sum(r["input_tokens"]+r["output_tokens"] for r in group),
            round(fsum(r["seconds"] for r in group), 3)] for name, group in groups.items()])
    print("The shared base was reused. One interrupted infrastructure attempt has no final usage. "
          "See [protocol and limitations](E5TER.md).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--collect", action="store_true")
    args = parser.parse_args()
    data = collect() if args.collect else json.loads(p.ARCHIVE.read_text())
    report(data, p.RUN / verify.PATCHES.name if args.collect else verify.PATCHES)
    if args.collect:
        with (p.RUN / p.ARCHIVE.name).open("x") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
