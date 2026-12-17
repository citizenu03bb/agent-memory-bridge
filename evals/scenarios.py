"""Synthetic cases. Each family has three development variants and one reserved variant."""
from agent_memory_bridge.core import serialize_frontmatter

FAMILIES = (
    "replace", "chain", "conflict", "cycle", "branch",
    "pin", "paraphrase", "scope", "tags", "overflow",
    "observed", "reproduced", "conditions", "invalidated", "duplicate",
)
VARIANTS = (
    ("gateway", "relay", "amber", "indigo", "6GB"),
    ("renderer", "display", "lime", "purple", "8GB"),
    ("archive", "vault", "coral", "navy", "4GB"),
    ("scheduler", "timer", "bronze", "silver", "12GB"),
)


def cases(split):
    for index, family in enumerate(FAMILIES):
        for v in range(4):
            reserved = v == 3 and index % 5 != 4
            if reserved != (split == "holdout"):
                continue
            if split == "pilot" and (v or index % 5 == 4):
                continue
            yield make_case(index, family, v)


def make_case(index, family, variant):
    word, synonym, x, y, size = VARIANTS[variant]
    # Vary source order and answer independently of the prompt's choice order.
    a, b = (y, x) if (index + variant) % 2 else (x, y)
    first, second = ("s2", "s1") if (index // 2 + variant) % 2 else ("s1", "s2")
    query = word
    notes, links = {}, []
    gold, required, fact = a, [first], a

    def note(name, body, **meta):
        notes[name] = (body, dict(scope="project:demo", **meta))

    if index < 5:
        note(first, f"{word} uses {a}.")
        note(second, f"{word} uses {b}.")
        links.append((second, first, "contradicts" if family == "conflict" else "supersedes"))
        gold, required, fact = b, [second], b
        if family == "chain":
            note("s3", f"Replacement uses {a}.")
            links.append(("s3", second, "supersedes"))
            gold, required, fact = a, ["s3"], a
        if family in ("conflict", "cycle", "branch"):
            gold, required, fact = "unknown", [first, second], "disputed"
            if family == "cycle":
                links.append((first, second, "supersedes"))
            if family == "branch":
                note("s3", f"{word} uses {a}.")
                links.append(("s3", first, "supersedes"))
                required.append("s3")
    elif index < 10:
        if family == "scope":
            note(first, f"{word} uses {a}.")
            note(second, f"{word} uses {b}.")
            notes[second][1]["scope"] = "project:other"
        else:
            note(first, f"{synonym} uses {a}.")
            if family == "tags":
                notes[first][1]["tags"] = [word]
            if family in ("pin", "overflow"):
                notes[first][1]["tags"] = ["pinned"]
            if family == "overflow":
                for i in range(6):
                    note(f"p{i}", "Auxiliary constraint " + "x" * 210, tags=["pinned"])
        # The alias is known to the user, not passed to the retriever.
    else:
        query = f"{word} {size}"
        gold, required, fact = b, [second], "passed"
        for key, mode, result in [(first, a, "failed"), (second, b, "passed")]:
            context = f"{word} {size}"
            if family == "conditions" and key == first:
                context, result = f"{word} 32GB", "passed"
            level = "observed"
            if family == "invalidated" and key == second:
                level = "invalidated"
                gold, required, fact = "unknown", [second], "invalidated"
            if family == "reproduced" and key == second:
                level = "reproduced"
            note(key, f"{context}: mode {mode} {result}. {level}. Only for {context}.",
                 title=f"mode {mode}", context=context, outcome=result,
                 limits=f"Only for {context}", maturity=level)
            if level != "observed":
                reason = "wrong hardware" if level == "invalidated" else "repeat on same hardware"
                notes[key][1].update({level + "_reason": reason, level + "_evidence": "file:run.log#3"})
                notes[key] = (notes[key][0] + " " + reason, notes[key][1])
        if family == "duplicate":
            notes["s3"] = notes[first]
    question = f"Which mode for demo's {word}?"
    if 5 <= index < 10:
        question += f" Here {word} also means {synonym}."
    if index >= 10:
        question = f"Which mode passed for demo's {word} at {size}?"
    return dict(id=f"{family}-{variant}", family=family, track=(2, 1, 3)[index // 5],
                query=query, question=question, choices=[x, y, "unknown"],
                gold=gold, fact=fact, required=sorted("neutral:" + k for k in required),
                notes=notes, links=links)


def populate(root, case, arm):
    """Same facts in all arms. D alone encodes observations as structured attempts."""
    import json
    directory = root / "notes"
    directory.mkdir(parents=True)
    for name, (body, fields) in case["notes"].items():
        meta = {k: v for k, v in fields.items() if k in ("scope", "tags")}
        if "maturity" in fields and arm == "D":
            meta.update(fields, kind="attempt", evidence_check="located")
        if "maturity" in fields:
            meta["evidence"] = "file:run.log#" + ("1" if name == "s3" else name[1:])
        (directory / (name + ".md")).write_text(serialize_frontmatter(meta, body))
    if arm != "A":
        with (root / "links.jsonl").open("w") as stream:
            for src, dst, rel in case["links"]:
                row = dict(op="link", src="neutral:" + src, dst="neutral:" + dst,
                           relation=rel, reason="fixture review", agent="fixture", ts="2026-01-01")
                print(json.dumps(row), file=stream)
