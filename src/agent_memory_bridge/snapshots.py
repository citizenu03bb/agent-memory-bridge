"""Versioned, deduplicated snapshots of every source the graph is built from.

The graph itself is never stored: it is rebuilt from the notes and journals on
each read. A version therefore records those sources, compressed and
content-addressed, plus a fingerprint of the graph they produce, so that a
restore can be checked rather than trusted.

    <neutral store>/snapshots/objects/ab/cdef….xz   one per distinct file content
    <neutral store>/snapshots/versions/<UTC time>-<digest>.json

Snapshots contain personal notes: they stay private (0700/0600) and local. The
neutral store is usually covered by an encrypted off-site backup; keep it that way.
Restoring never touches the live stores: it writes a separate tree and prints
the environment that points the bridge at it.
"""
import hashlib
import json
import lzma
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from . import config
from .graph import links
from .graph.core import state_dir

STORES = ("neutral", "claude", "codex", "state")
_ENV = {"neutral": "AMB_NEUTRAL_DIR", "claude": "AMB_CLAUDE_PROJECTS_DIR",
        "codex": "AMB_CODEX_DIR", "state": "MEMORY_GRAPH_STATE_DIR"}
_NEUTRAL_FILES = ("INDEX.md", "links.jsonl", "reviews.jsonl", "links.jsonl.torn", "reviews.jsonl.torn")


def root() -> Path:
    return config.get_neutral_memory_dir() / "snapshots"


def _private_dir(path: Path, base: Path | None = None) -> Path:
    """mkdir applies the umask and leaves parents at default mode: chmod up to base."""
    base = base or root()
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    for folder in (path, *path.parents):
        os.chmod(folder, 0o700)
        if folder == base or not folder.is_relative_to(base):
            break
    return path


def _roots() -> dict:
    return {"neutral": config.get_neutral_memory_dir(), "claude": config.get_claude_projects_dir(),
            "codex": config.get_codex_memory_dir(), "state": Path(state_dir())}


def _sources() -> dict:
    """{"store/relative/path": absolute Path} for every file the graph depends on."""
    from .core import discover_claude_projects
    roots, found = _roots(), {}

    def add(store, path):
        found[f"{store}/{path.relative_to(roots[store]).as_posix()}"] = path

    neutral = roots["neutral"]
    for sub in ("notes", "drafts"):
        for path in sorted((neutral / sub).glob("*.md")):
            add("neutral", path)
    for name in _NEUTRAL_FILES:
        if (neutral / name).is_file():
            add("neutral", neutral / name)
    for mem_dir in discover_claude_projects().values():
        if mem_dir.is_relative_to(roots["claude"]):
            for path in sorted(mem_dir.glob("*.md")):
                add("claude", path)
    codex = roots["codex"]
    if codex.is_dir():
        for path in sorted(codex.rglob("*.md")):
            if ".git" not in path.relative_to(codex).parts:
                add("codex", path)
    for path in sorted(roots["state"].glob("*.json")):
        add("state", path)
    return found


def fingerprint() -> dict:
    """What a reader sees: note contents, active links and non-active statuses."""
    from .graph.core import Graph
    graph = Graph(source="all")
    nodes = {key: hashlib.sha256(node["text"].encode()).hexdigest() for key, node in graph.nodes.items()}
    status = {}
    for key in graph.nodes:
        state = graph.critical.resolve(key)["status"]
        if state != "active":
            status[key] = state
    active = sorted([s, d, rec.get("relation", "related")] for (s, d), rec in links.active_links().items())
    return {"nodes": dict(sorted(nodes.items())), "links": active, "status": dict(sorted(status.items()))}


def _store(data: bytes) -> str:
    digest = hashlib.sha256(data).hexdigest()
    target = _private_dir(root() / "objects" / digest[:2]) / (digest[2:] + ".xz")
    if not target.exists():
        tmp = target.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as out:
            out.write(lzma.compress(data, preset=9))
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, target)
    return digest


def _load(digest: str) -> bytes:
    data = lzma.decompress((root() / "objects" / digest[:2] / (digest[2:] + ".xz")).read_bytes())
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Corrupt snapshot object {digest}")
    return data


def versions() -> list[dict]:
    folder = root() / "versions"
    out = []
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        meta = json.loads(path.read_text(encoding="utf-8"))
        out.append({"version": path.stem, "created": meta["created"], "agent": meta["agent"],
                    "reason": meta["reason"], "files": len(meta["files"]),
                    "nodes": len(meta["fingerprint"]["nodes"]), "links": len(meta["fingerprint"]["links"])})
    return out


def _manifest(version: str | None) -> tuple[str, dict]:
    known = [v["version"] for v in versions()]
    if not known:
        raise ValueError("No snapshot yet. Run `agent-memory-bridge graph snapshot` first.")
    version = version or known[-1]
    matches = [v for v in known if v == version or v.startswith(version)]
    if len(matches) != 1:
        raise ValueError(f"Unknown or ambiguous snapshot version '{version}'.")
    path = root() / "versions" / (matches[0] + ".json")
    return matches[0], json.loads(path.read_text(encoding="utf-8"))


def snapshot(agent: str = "cli", reason: str = "") -> dict:
    """Record a new version unless nothing changed since the latest one."""
    agent = (agent or "").strip().lower()
    if not agent:
        raise ValueError("Agent name cannot be empty.")
    # Hold the journal lock so links and reviews are read at one consistent point.
    with links._Locked():
        files = {name: _store(path.read_bytes()) for name, path in _sources().items()}
        print_ = fingerprint()
    files = dict(sorted(files.items()))
    known = versions()
    if known:
        _, latest = _manifest(known[-1]["version"])
        if latest["files"] == files:
            return {"version": known[-1]["version"], "unchanged": True, "files": len(files)}
    now = datetime.now(timezone.utc)
    meta = {"format": 1, "created": now.isoformat(timespec="microseconds"),
            "agent": agent, "reason": " ".join(reason.split()), "files": files, "fingerprint": print_}
    body = json.dumps(meta, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    digest = hashlib.sha256(body.encode()).hexdigest()[:12]
    # Microseconds keep names in creation order; the latest version is the last name.
    name = now.strftime("%Y%m%dT%H%M%S%fZ") + "-" + digest
    folder = _private_dir(root() / "versions")
    fd = os.open(folder / (name + ".json"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        out.write(body)
    return {"version": name, "unchanged": False, "files": len(files),
            "nodes": len(print_["nodes"]), "links": len(print_["links"])}


def _materialize(meta: dict, target: Path) -> dict:
    for name, digest in meta["files"].items():
        store, rel = name.split("/", 1)
        if store not in STORES or ".." in Path(rel).parts or Path(rel).is_absolute():
            raise ValueError(f"Unsafe path in snapshot: {name}")
        path = target / store / rel
        _private_dir(path.parent, target)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as out:
            out.write(_load(digest))
    for store in STORES:
        _private_dir(target / store, target)
    return {_ENV[store]: str(target / store) for store in STORES}


def _rebuilt(env_dirs: dict) -> dict:
    """Fingerprint the restored tree in a fresh process, isolated from live stores."""
    env = {k: v for k, v in os.environ.items()
           if k not in ("MEMORY_DIR", "CODEX_MEMORY_DIR", "NEUTRAL_MEMORY_DIR", "MEMORY_GRAPH_SOURCE")}
    env.update(env_dirs)
    code = "import json; from agent_memory_bridge.snapshots import fingerprint; print(json.dumps(fingerprint()))"
    done = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=False)
    if done.returncode:
        raise ValueError("Rebuilding the restored graph failed: " + done.stderr.strip()[-500:])
    return json.loads(done.stdout)


def _compare(expected: dict, actual: dict) -> dict:
    diff = {}
    a, b = expected["nodes"], actual["nodes"]
    if a != b:
        diff["nodes"] = {"missing": sorted(set(a) - set(b))[:20], "extra": sorted(set(b) - set(a))[:20],
                         "changed": sorted(k for k in set(a) & set(b) if a[k] != b[k])[:20]}
    for part in ("links", "status"):
        if expected[part] != actual[part]:
            diff[part] = {"expected": len(expected[part]), "actual": len(actual[part])}
    return diff


def verify(version: str | None = None) -> dict:
    """Restore into a temporary tree, rebuild the graph there and compare."""
    name, meta = _manifest(version)
    with tempfile.TemporaryDirectory(prefix="amb-verify-") as tmp:
        actual = _rebuilt(_materialize(meta, Path(tmp)))
    diff = _compare(meta["fingerprint"], actual)
    return {"version": name, "ok": not diff, "files": len(meta["files"]),
            "nodes": len(actual["nodes"]), "links": len(actual["links"]), **({"differences": diff} if diff else {})}


def restore(version: str, target: str) -> dict:
    """Write a version to an empty directory and verify it. Live stores are untouched."""
    name, meta = _manifest(version)
    path = Path(target).expanduser().resolve()
    if path.exists() and any(path.iterdir()):
        raise ValueError(f"Target {path} is not empty. Restore into a new directory.")
    if any(path.is_relative_to(r.resolve()) for r in _roots().values() if r.exists()):
        raise ValueError("Restore outside the live stores, then copy what you need.")
    env = _materialize(meta, _private_dir(path, path))
    diff = _compare(meta["fingerprint"], _rebuilt(env))
    return {"version": name, "ok": not diff, "target": str(path), "env": env,
            **({"differences": diff} if diff else {})}
