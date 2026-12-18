"""Blind packet preparation and independent ballot freezing."""
import argparse
import hashlib
import json
import random

from . import e4bis

ROOT = e4bis.e4.ROOT
PRIVATE = e4bis.PRIVATE / "blind"
PUBLIC = ROOT / "blind"


def order(histories):
    keys = list(e4bis.pairs(histories))
    random.Random(417).shuffle(keys)
    return {f"P{i:02}": key for i, key in enumerate(keys, 1)}


def prepare():
    histories = json.loads((e4bis.PRIVATE / "input.json").read_text())
    packet = {}
    for key, (h, i, j) in order(histories).items():
        notes = histories[h]["notes"]
        packet[key] = dict(earlier=notes[i][1], later=notes[j][1])
    rubric = (ROOT / "E4BLIND.md").read_text().split("## Rubric")[1].split("## Analysis")[0].strip()
    PRIVATE.mkdir(exist_ok=True, mode=0o700)
    with (PRIVATE / "packet.json").open("x") as f:
        json.dump(dict(rubric=rubric, pairs=packet), f, ensure_ascii=False, indent=2)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(rows, keys):
    if not isinstance(rows, dict) or set(rows) != set(keys):
        raise ValueError("Missing or unexpected pair")
    for label, reason in rows.values():
        if label not in e4bis.LABELS or not isinstance(reason, str) or not reason.strip():
            raise ValueError("Invalid annotation")


def freeze(second=False):
    paths = [PRIVATE / f"{name}.json" for name in (("sources", "A2", "B2") if second else ("packet", "A", "B"))]
    hashes = {p.stem: digest(p) for p in paths}
    with (PRIVATE / ("freeze2.json" if second else "freeze.json")).open("x") as f:
        json.dump(hashes, f, indent=2)
    for p in paths[1:]:
        p.chmod(0o400)
    print(hashes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["prepare", "freeze", "freeze2"])
    {"prepare": prepare, "freeze": freeze, "freeze2": lambda: freeze(True)}[parser.parse_args().command]()
