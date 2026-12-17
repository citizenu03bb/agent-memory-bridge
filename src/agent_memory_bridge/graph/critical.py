"""Resolve explicit claims only. Neither similarity nor age changes a note's status."""
from collections import defaultdict


class CriticalIndex:
    def __init__(self, nodes, records):
        self.nodes = nodes
        self.replacements = defaultdict(set)
        self.conflicts = defaultdict(set)
        self.missing = defaultdict(set)
        self.relations = defaultdict(list)
        for (src, dst), rec in records.items():
            relation = rec["relation"]
            edge = dict(src=src, dst=dst, relation=relation, reason=rec.get("reason", ""))
            for a, b in ((src, dst), (dst, src)):
                self.relations[a].append(edge)
                if relation == "contradicts" and b not in nodes:
                    self.missing[a].add(b)
            if relation == "supersedes":
                # Losing history does not invalidate its replacement.
                if src not in nodes:
                    self.missing[dst].add(src)
                self.replacements[dst].add(src)
            elif relation == "contradicts":
                self.conflicts[src].add(dst)
                self.conflicts[dst].add(src)

        # A successor may itself be retrieved without its predecessor. Keep
        # every competing lineage disputed until the fork is explicitly edited.
        self.competing = defaultdict(list)
        for parent, candidates in sorted(self.replacements.items()):
            if len(candidates) < 2:
                continue
            issue = {"predecessor": parent, "branch": sorted(candidates)}
            pending = list(candidates)
            visited = {parent}
            while pending:
                node = pending.pop()
                if node in visited:
                    continue
                visited.add(node)
                self.competing[node].append(issue)
                pending.extend(self.replacements.get(node, ()))

    def _trace(self, key):
        """Trace a unique path, stopping at the first uncertain decision."""
        path, seen, issues = [], set(), []
        current = key
        while True:
            path.append(current)
            if current in seen:
                issues.append({"cycle": current})
                break
            seen.add(current)
            if current in self.missing:
                issues.append({"missing": sorted(self.missing[current])})
            if current in self.competing:
                issues.extend(self.competing[current])
                break
            choices = self.replacements.get(current, ())
            if len(choices) > 1:
                issues.append({"branch": sorted(choices)})
                break
            if not choices:
                break
            successor = next(iter(choices))
            if successor not in self.nodes:
                break
            current = successor

        return path, issues

    def resolve(self, key):
        path, issues = self._trace(key)
        current = path[-1]
        conflicts = []
        # A conflict concerns the cited version, not its successor. A branch
        # or a cycle on the other side is not evidence that it is resolved.
        for other in sorted(self.conflicts.get(current, ())):
            other_path, other_issues = self._trace(other)
            if len(other_path) == 1 or other_issues:
                conflicts.append([current, other])
        if issues:
            status = "disputed"
            current = None
        elif len(path) > 1:
            status = "superseded"
        else:
            status = "disputed" if conflicts else "active"
        return dict(id=key, status=status, current=current, path=path,
                    conflicts=conflicts, issues=issues)
