"""E4 ter: extract anonymous pair features and replay the pending queue."""
import csv
import json
import re

from . import e4, e4blind

ARCHIVE = e4.ROOT / "e4ter.json"
DATA = e4.ROOT / "e4ter.tsv"
ARMS = ("base", "T", "L", "S", "TL", "TS", "LS", "TLS")
SCOPE = (r"guest|invité", r"admin|administrateur", r"staging|préproduction", r"production")
PROPERTIES = (r"address|adresse", r"port", r"format", r"destination", r"name|nom|renommé",
              r"timeout|délai", r"progress|avancement", r"plugin|module", r"startup|démarrage")
ADDITIVE = r"adds|also|in addition|ajoute|également|en complément"
DURABLE = r"must|always|every|daily|doit|toujours|chaque"
DONE = r"completed|finished|done|terminées?|terminés?|achevées?|achevés?"
TASK = r"pending|to do|install|implement|export|à faire|installer|implémenter|exporter|étendre"
PROGRESS = r"progress|milestone|phases?|avancement|étapes?"


def has(pattern, text):
    return bool(re.search(r"\b(?:" + pattern + r")\b", text, re.I))


def matches(patterns, text):
    return {i for i, pattern in enumerate(patterns) if has(pattern, text)}


def lifecycle(old, new):
    if not has(DONE, new):
        return "neutral"
    if has(PROGRESS, new) and has(PROGRESS, old):
        return "advance"
    if has(DURABLE, old) or has(r"and|et", old) and not has(r"and|et", new):
        return "protect"
    if has(TASK, old) and not has(PROGRESS, new):
        return "advance"
    return "neutral"


def features(first, second):
    # Both temporal resolutions use the same source order, or abstain on ties.
    old, new = first, second
    if first[1] > second[1]:
        old, new = second, first
    a, b = old[0], new[0]
    ea, eb = e4.ENV.search(a), e4.ENV.search(b)
    overlap = len(set(e4._tokens(a)).intersection(e4._tokens(b)))
    if (ea and eb and ea[1].casefold() != eb[1].casefold()) or e4.action(a) == e4.action(b):
        overlap = 0
    pa, pb = matches(PROPERTIES, a), matches(PROPERTIES, b)
    guard = (matches(SCOPE, a) != matches(SCOPE, b) or bool(pa and pb and not pa & pb)
             or has(ADDITIVE, b))
    return dict(overlap=overlap, guard=guard, life=lifecycle(a, b), change=bool(e4.CHANGE.search(b)))


def encode(notes):
    result = {}
    for unit in ("day", "minute"):
        times = [n[1 if unit == "minute" else 2] for n in notes]
        result[unit] = [sorted(set(times)).index(t) for t in times]
    result["pairs"] = [[features(old, new) for old in notes[:j]] for j, new in enumerate(notes)]
    return result


def detect(history, arm):
    """Emit a single suggestion or abstain at each arrival, with no gold input."""
    times = history["minute" if "T" in arm else "day"]
    active = set()
    events = []
    for j, row in enumerate(history["pairs"]):
        candidates = []
        for i in active:
            f = row[i]
            if f["overlap"] < 2 or ("L" in arm and f["life"] == "protect") or ("S" in arm and f["guard"]):
                continue
            candidates.append((f["overlap"], times[i], i))
        active.add(j)
        if not j:
            continue
        pending = []
        if candidates:
            _, _, i = max(candidates)
            f = row[i]
            a, b = (j, i) if times[j] >= times[i] else (i, j)
            if times[a] > times[b] and (f["change"] or ("L" in arm and f["life"] == "advance")):
                pending.append([a, b, "supersedes"])
                active.remove(b)
            else:
                pending.append([j, i, "contradicts"])
        events.append(pending)
    return events


def controls():
    with DATA.open(encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            for lang in ("en", "fr"):
                notes = [(row[lang+"_"+side], row[t], row[t][:2])
                         for side, t in (("before", "earlier"), ("after", "later"))]
                yield row["case"], lang, row["gold"], encode(notes)


def collect():
    folder = e4blind.e4bis.PRIVATE
    histories = json.loads((folder/"input.json").read_text())
    minutes = json.loads((folder/"minutes.json").read_text())
    packet = folder / "blind" / "packet.json"
    manifest = json.loads((e4blind.PUBLIC/"freeze.json").read_text())
    if e4blind.digest(packet) != manifest["packet"]:
        raise ValueError("Unexpected packet")
    pairs = json.loads(packet.read_text())["pairs"]
    for k, (h, i, j) in e4blind.order(histories).items():
        notes = histories[h]["notes"]
        if pairs[k] != dict(earlier=notes[i][1], later=notes[j][1]):
            raise ValueError("Input no longer matches the blind packet")
    return [encode([(text, minute, day) for (day, text, _), minute in zip(h["notes"], times, strict=True)])
            for h, times in zip(histories, minutes, strict=True)]


if __name__ == "__main__":
    print(json.dumps(collect(), indent=2))
