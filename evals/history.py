"""Reproduce the original private ID-presence test. Never sends notes to an LLM."""
import argparse
import json
from pathlib import Path
from statistics import median
from unittest.mock import patch

from agent_memory_bridge import brief
from agent_memory_bridge.core import build_catalog, read_memory, search_memories


def measure(path, budget):
    catalog = build_catalog()
    mode, count = brief._counter()
    misses, search_misses, sizes, reference = [], [], [], []
    with patch.object(brief, "_counter", return_value=(mode, count)):
        for i, line in enumerate(path.read_text().splitlines(), 1):
            project, task, fragment = line.split("|")
            keys = [k for k in catalog if k.startswith("neutral:") and fragment in k]
            if len(keys) != 1:
                raise ValueError(f"Expected one target for row {i}, found {len(keys)}")
            key = keys[0]
            text = brief.brief(project, task, budget, "json")
            sizes.append(count(text))
            if sizes[-1] > budget:
                raise ValueError(f"Budget overrun at row {i}")
            if key not in [e["id"] for e in json.loads(text)["entries"]]:
                misses.append(i)
            search = search_memories(task)
            # Oracle read retained only to reproduce the historical reference size.
            if key in search:
                search += read_memory(key)
            else:
                search_misses.append(i)
            reference.append(count(search))
    return dict(counting=mode, n=len(sizes), brief_misses=misses, search_misses=search_misses,
                median_brief=median(sizes), median_search_oracle=median(reference))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("cases", type=Path)
    parser.add_argument("--budget", type=int, default=512)
    args = parser.parse_args()
    print(json.dumps(measure(args.cases, args.budget)))
