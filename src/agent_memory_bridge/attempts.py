"""Bounded observations in neutral notes. Evidence checks establish reachability only."""
import os
import stat
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

from .config import get_neutral_memory_dir, get_neutral_notes_dir
from .core import (parse_frontmatter, patch_frontmatter, record_memory,
                   serialize_frontmatter, validate_evidence)


def _field(name, value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Provide a non-empty {name}.")
    return " ".join(value.split())


def _proof(evidence, project_dir=None):
    """Return canonical citation and local identity, never the cited contents."""
    ref = validate_evidence(evidence)
    if "\x00" in ref or "\n" in ref or "\r" in ref:
        raise ValueError("Provide a single-line evidence reference.")
    root = Path.cwd() if project_dir is None else Path(project_dir)
    if not root.is_absolute() or not root.is_dir():
        raise ValueError("project_dir must be an existing absolute directory.")
    if ref.startswith("file:"):
        name, line = ref[5:].rsplit("#", 1)
        try:
            path = (root / Path(name).expanduser()).resolve()
            info = path.stat()
            if not stat.S_ISREG(info.st_mode):
                return ref, None
            # Bound work on large or virtual files. Never read a whole long line.
            remaining = int(line)
            with path.open("rb") as stream:
                for _ in range(256):
                    chunk = stream.read(65536)
                    if not chunk:
                        raise ValueError(f"Evidence line does not exist: {ref}")
                    if remaining <= 1 + chunk[:-1].count(b"\n"):
                        return f"file:{path}#{line}", f"file:{info.st_dev}:{info.st_ino}:{line}"
                    remaining -= chunk.count(b"\n")
        except (OSError, RuntimeError):
            pass
    elif ref.startswith("commit:"):
        try:
            env = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"}
            if project_dir is not None:
                for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY",
                            "GIT_ALTERNATE_OBJECT_DIRECTORIES"):
                    env.pop(key, None)
            result = subprocess.run(
                ["git", "-C", str(root), "rev-parse", "--verify", ref[7:] + "^{commit}"],
                capture_output=True, text=True, timeout=3, env=env)
            if result.returncode == 0:
                ref = "commit:" + result.stdout.strip()
                return ref, ref
        except (OSError, subprocess.TimeoutExpired):
            pass
    return ref, None


def prepare(meta, outcome, context, hypothesis, limits, swap_test, project_dir=None):
    tried = _field("tried", meta["title"])
    context = _field("context", context)
    outcome = _field("outcome", outcome)
    if swap_test not in ("yes", "no", "unsure"):
        raise ValueError("swap_test must be yes, no or unsure.")
    if swap_test == "no":
        raise ValueError("Not reusable by another agent. Skip trivial or agent-specific incidents.")
    ref, identity = _proof(meta["evidence"], project_dir)
    meta.update(title=tried, context=context, outcome=outcome, maturity="observed",
                limits=_field("limits", limits) if limits else "Only in the recorded context",
                evidence=ref, evidence_check="located" if identity else "unverified",
                swap_test=swap_test)
    if identity:
        meta["evidence_id"] = identity
    if hypothesis:
        meta["hypothesis"] = _field("hypothesis", hypothesis)
    body = "\n".join(f"{label}: {meta[k]}" for k, label in (
        ("hypothesis", "Hypothesis"), ("title", "Tried"), ("context", "Context"),
        ("outcome", "Outcome"), ("limits", "Limits")) if k in meta)
    warnings = [] if identity else ["Unverified evidence target: " + ref]
    for path in sorted(get_neutral_notes_dir().glob("*.md")):
        prior, _ = parse_frontmatter(path.read_text(encoding="utf-8"))
        if prior.get("kind") != "attempt" or prior.get("scope") != meta["scope"]:
            continue
        if all(str(prior.get(k, "")).casefold() == meta[k].casefold() for k in ("title", "context")):
            same_proof = prior.get("evidence") == ref or (identity and prior.get("evidence_id") == identity)
            if prior.get("outcome") == outcome and same_proof:
                raise ValueError(f"Duplicate attempt: neutral:{path.stem}. Review the existing attempt.")
            warnings.append(f"Possible duplicate: neutral:{path.stem}. Compare the two attempts.")
    return body, warnings


def draft(meta, body, warnings):
    directory = get_neutral_memory_dir() / "drafts"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory,
                                     suffix=".md", prefix="attempt-", delete=False) as f:
        f.write(serialize_frontmatter(meta, body))
    question = ("Would this still be true and useful to another agent if the agent name "
                "were replaced by __AGENT__? Review, then resubmit with swap_test=yes or discard.")
    return dict(status="draft", file=f.name, warnings=[question, *warnings])


def record_attempt(tried, context, outcome, evidence, **options):
    return record_memory(title=tried, context=context, content=outcome,
                         evidence=evidence, kind="attempt", **options)


def review_attempt(node, maturity, evidence, reason, comparable=False, *, project_dir=None):
    """Change only the review metadata on a neutral attempt, preserving the original."""
    from .graph.links import _Locked
    if maturity not in ("reproduced", "invalidated"):
        raise ValueError("Use reproduced or invalidated.")
    if maturity == "reproduced" and comparable is not True:
        raise ValueError("Confirm comparable conditions explicitly.")
    reason = _field("refutation" if maturity == "invalidated" else "comparison", reason)
    if not node.startswith("neutral:") or "/" in node or not node[8:]:
        raise ValueError("Provide a neutral:<slug> attempt ID.")
    path = get_neutral_notes_dir() / (node[8:] + ".md")
    with _Locked():
        if path.is_symlink() or not path.is_file():
            raise ValueError("Unknown neutral attempt.")
        raw = path.read_text(encoding="utf-8")
        meta, _ = parse_frontmatter(raw)
        if meta.get("kind") != "attempt" or meta.get("maturity") not in ("observed", "reproduced"):
            raise ValueError("Expected an observed or reproduced attempt.")
        if maturity == meta["maturity"]:
            raise ValueError("Already reproduced.")
        ref, identity = _proof(evidence, project_dir)
        if not identity:
            raise ValueError("Provide a locally verifiable file line or commit for review.")
        if maturity == "reproduced" and not meta.get("evidence_id"):
            raise ValueError("The original evidence must also be located to establish reproduction.")
        for prefix in ("", "reproduced_"):
            if ref == meta.get(prefix + "evidence") or identity == meta.get(prefix + "evidence_id"):
                raise ValueError("Review requires distinct evidence.")
        changes = {"maturity": maturity, maturity + "_evidence": ref,
                   maturity + "_evidence_id": identity, maturity + "_reason": reason,
                   maturity + "_at": datetime.now().astimezone().isoformat(timespec="seconds")}
        patched = patch_frontmatter(raw, changes)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
            tmp = Path(f.name)
            try:
                f.write(patched)
                f.flush()
                os.fsync(f.fileno())
                os.fchmod(f.fileno(), stat.S_IMODE(path.stat().st_mode))
                os.replace(tmp, path)
            finally:
                tmp.unlink(missing_ok=True)
    return dict(id=node, maturity=maturity, evidence=ref, reason=reason)
