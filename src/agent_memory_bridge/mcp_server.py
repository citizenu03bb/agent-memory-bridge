"""MCP Server exposing memory tools via the Model Context Protocol."""

import json
from typing import List, Literal, Optional
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from . import reviews
from .brief import brief
from .core import (
    AmbiguousMemoryError,
    MemoryNotFoundError,
    list_memories as core_list,
    read_memory as core_read,
    record_memory as core_record,
    search_memories as core_search,
)

from .graph import links as graph_links
from .graph import tools as graph_tools
from .graph.check import report_text

SERVER_INSTRUCTIONS = (
    "Federated cross-agent memory bridge (Claude Code, Codex, and the shared neutral store). "
    "Start with `list_memories` (unless the index was already injected by a SessionStart hook) "
    "or `memory_brief` for compact project context. "
    "Before citing past work, preferences, or constraints, run `search_memories` and `read_memory` "
    "(plus `memory_status` for critical or disputed notes). "
    "Record durable, cross-agent facts with `record_memory` (or `record_attempt`) and verifiable "
    "`evidence` (`file:<path>#<line>`, `commit:<hash>`, or `user:<id>`). "
    "Use `list_reviews`/`get_review`/`decide_review` and graph tools (`memory_overview`, "
    "`memory_neighbors`, `link_memories`, `unlink_memories`) to maintain the shared graph."
)

app = MCPServer("agent-memory-bridge", instructions=SERVER_INSTRUCTIONS)


@app.tool(
    name="list_memories",
    description="List all persistent memory indices and summaries across Claude Code, Codex, and Neutral stores in real time.",
)
def list_memories() -> str:
    """List memory summaries."""
    return core_list()


@app.tool(name="memory_brief", description="Compact project context. Check missing pins, conflicts, pending and deferred reviews (get_review, list_reviews). "
          "Coverage is unknown: follow up with search_memories, read_memory and memory_neighbors.")
def memory_brief(project: str, task: str, budget: int = 1500, format: str = "text") -> str:
    try:
        return brief(project, task, budget, format)
    except ValueError as exc:
        raise ToolError(str(exc)) from exc


@app.tool(
    name="search_memories",
    description="Search across all memory stores (Claude Code, Codex, and Neutral) for a literal query or regex pattern. Output is bounded and qualified.",
)
def search_memories(query: str, case_sensitive: bool = False, regex: bool = False) -> str:
    """Search memory contents."""
    return core_search(query, case_sensitive=case_sensitive, regex=regex)


@app.tool(
    name="read_memory",
    description="Read the complete content of a memory file by slug or qualified ID (e.g. claude:global/foo, neutral:bar, codex:baz).",
)
def read_memory(slug: str) -> str:
    """Read full memory text."""
    try:
        return core_read(slug, warn=True)
    except (AmbiguousMemoryError, MemoryNotFoundError, ValueError) as e:
        raise ToolError(str(e))
    except Exception as e:
        raise ToolError(f"Unexpected error reading memory '{slug}': {e}")


@app.tool(
    name="record_memory",
    description=(
        "Record a neutral note and queue possible changes for review without linking. "
        "Strict Evidence-Bound contract: for scope='shared', a non-empty external verifiable 'evidence' "
        "('file:...', 'commit:...', 'user:...') is strictly required. "
        "Model-specific behavioral rules or self-discipline notes must NOT be recorded here; "
        "put them in your local harness file (e.g. GEMINI.md, CLAUDE.md, OPENCODE.md, ~/.pi/agent/AGENTS.md)."
    ),
)
def record_memory(
    title: str,
    content: str,
    agent: str = "antigravity",
    tags: Optional[List[str]] = None,
    scope: str = "shared",
    kind: str = "fact",
    evidence: Optional[str] = None,
    links: Optional[List[str]] = None,
    context: Optional[str] = None,
    hypothesis: Optional[str] = None,
    limits: Optional[str] = None,
    swap_test: str = "unsure",
    project_dir: Optional[str] = None,
) -> str:
    """Record a memory note with structured frontmatter."""
    try:
        res = core_record(
            title=title,
            content=content,
            agent=agent,
            tags=tags,
            scope=scope,
            kind=kind,
            evidence=evidence,
            links=links, context=context, hypothesis=hypothesis, limits=limits, swap_test=swap_test,
            project_dir=project_dir,
        )
        if res["status"] == "draft" or res.get("maturity"):
            return _json({k: res[k] for k in ("status", "file", "filename", "maturity", "warnings",
                                               "evidence", "graph") if k in res})
        return (
            f"Successfully recorded memory note.\n"
            f"File: {res['file']}\n"
            f"Slug: {res['filename']}\n"
            f"Scope: {res['scope']}\n"
            f"Kind: {res['kind']}\n"
            f"Evidence: {res['evidence']}\n"
            f"Agent: {res['agent']}\n"
            f"Date: {res['date']}"
            + (("\n" + notice) if (notice := reviews.record_notice(res, mcp=True)) else "")
            + (("\n\n" + graph_note) if (graph_note := report_text(res.get("graph"))) else "")
        )
    except (ValueError, FileExistsError) as e:
        raise ToolError(str(e))
    except Exception as e:
        raise ToolError(f"Unexpected error recording memory: {e}")


@app.tool(name="record_attempt", description="Record an observed attempt. Default is an unindexed draft. "
          "Set swap_test=yes only if useful and true for another agent. Use no for trivial incidents. "
          "Pass an absolute project_dir for relative files and commits outside the server directory.")
def record_attempt(tried: str, context: str, outcome: str, evidence: str,
                   hypothesis: Optional[str] = None, limits: Optional[str] = None,
                   swap_test: str = "unsure", agent: str = "antigravity",
                   scope: str = "shared", tags: Optional[List[str]] = None,
                   project_dir: Optional[str] = None) -> str:
    return record_memory(tried, outcome, agent=agent, scope=scope, tags=tags, kind="attempt",
                         context=context, hypothesis=hypothesis, limits=limits,
                         evidence=evidence, swap_test=swap_test, project_dir=project_dir)


def _review_json(operation, *args, **kwargs) -> str:
    try:
        return json.dumps(operation(*args, **kwargs), ensure_ascii=False, separators=(",", ":"))
    except (ValueError, OSError) as exc:
        raise ToolError(str(exc)) from exc


@app.tool(name="enqueue_reviews", description="Scan one qualified memory ID and persist new suggestions. "
          "No links are created. Returns up to 10 new items. Use list_reviews for the full queue.")
def enqueue_reviews(node: str, agent: str) -> str:
    return _review_json(reviews.scan, node, agent)


@app.tool(name="list_reviews", description="Page through review summaries in proposal order. "
          "Filter by qualified memory ID. Limit 1..100. Use next_offset until null.")
def list_reviews(status: Literal["pending", "deferred", "rejected", "accepted", "stale", "all"] = "pending",
                 node: Optional[str] = None, limit: int = 10, offset: int = 0) -> str:
    return _review_json(reviews.page, status, node, limit, offset)


@app.tool(name="get_review", description="Inspect a review ID and its decision history. "
          "Use read_memory on src and dst before deciding.")
def get_review(review_id: str) -> str:
    return _review_json(reviews.get_review, review_id)


@app.tool(name="decide_review", description="Any agent may decide with evidence: read both sources, check the claim against "
          "its source of truth (config, git, service) and pass that check as evidence (file:<path>#<line>, "
          "commit:<hash>, 'cmd:<command> -> <result>' or user:<instruction>); required to accept or reject, "
          "otherwise defer. "
          "Accept supersedes only if the old note holds no fact that is still true: briefs then quote the successor. "
          "Only accept creates a link. Defaults to supersedes (src replaces dst) for likely_supersedes "
          "or contradicts for possible_conflict. For needs_context specify relation. For supersedes "
          "supply the replacement canonical ID unless likely_supersedes.")
def decide_review(review_id: str, decision: Literal["accept", "reject", "defer"], reason: str, agent: str,
                  evidence: Optional[str] = None,
                  relation: Optional[Literal["supersedes", "contradicts"]] = None,
                  replacement: Optional[str] = None) -> str:
    return _review_json(reviews.decide_review, review_id, decision, reason, agent, evidence=evidence,
                        relation=relation, replacement=replacement)


@app.tool(name="review_attempt", description="Review a neutral attempt with distinct local evidence. "
          "Use reproduced with comparable=true, or invalidated with an explicit refutation. "
          "Pass an absolute project_dir for evidence outside the server directory.")
def review_attempt(node: str, maturity: str, evidence: str, reason: str, comparable: bool = False,
                   project_dir: Optional[str] = None) -> str:
    from .attempts import review_attempt as review
    try:
        return _json(review(node, maturity, evidence, reason, comparable, project_dir=project_dir))
    except (ValueError, OSError) as exc:
        raise ToolError(str(exc)) from exc


# ── memory graph: structure of the federated store, and explicit links ─────
def _json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2)


@app.tool(
    name="memory_overview",
    description="Structural snapshot of the federated memory graph: counts, discourse health, bridge "
                "memories, the top structural gaps, orphans and unlinked near-duplicates. Start here.",
)
def memory_overview() -> str:
    return _json(graph_tools.overview())


@app.tool(
    name="memory_health",
    description="Discourse-structure read of the memory graph: state (focused/diversified/dispersed/"
                "biased), modularity Q and cluster counts.",
)
def memory_health() -> str:
    return _json(graph_tools.health())


@app.tool(
    name="memory_betweenness",
    description="The bridge memories (highest betweenness centrality): those that hold the graph "
                "together; removing them fragments it.",
)
def memory_betweenness(top: int = 8) -> str:
    return _json(graph_tools.betweenness(top))


@app.tool(
    name="memory_gaps",
    description="Structural gaps: pairs of sizeable, distant clusters with few or no links between "
                "them. The places to look for a non-obvious connection.",
)
def memory_gaps(top: int = 5) -> str:
    return _json(graph_tools.gaps(top))


@app.tool(
    name="memory_neighbors",
    description="The k-hop neighbourhood of a memory (id or name) in the graph, with the reason of "
                "each explicit link. Useful before researching a topic.",
)
def memory_neighbors(node: str, hops: int = 2) -> str:
    return _json(graph_tools.neighbors(node, hops))


@app.tool(
    name="memory_graph_search",
    description="Memories most related to a free-text query by TF-IDF overlap (topic-level; "
                "search_memories is the line-level text search).",
)
def memory_graph_search(query: str, k: int = 6) -> str:
    return _json(graph_tools.graph_search(query, k))


@app.tool(
    name="suggest_bridge",
    description="Ask the configured model whether a genuine bridge exists between two memories or "
                "their clusters. A provocation to think with, never a stored link; 'no real bridge' is "
                "a normal answer. Needs a model in ~/.config/agent-memory-bridge/graph.yaml; may "
                "take 10-60 s, and a cloud model receives both notes' summaries.",
)
def suggest_bridge(a: str, b: str, model: Optional[str] = None) -> str:
    return _json(graph_tools.suggest_bridge(a, b, model))


@app.tool(name="memory_status", description="Resolve a qualified id to its current version, issues and explicit relations.")
def memory_status(node: str) -> str:
    try:
        return _json(graph_links.memory_status(node))
    except ValueError as e:
        raise ToolError(str(e))


@app.tool(
    name="link_memories",
    description="Link two memories by qualified id (e.g. claude:global/<slug>, neutral:<slug>). A "
                "reason is required. Only link what you have verified belongs together; never link "
                "on similarity alone. relation: related (default), supersedes (src replaces dst), or contradicts (symmetric).",
)
def link_memories(src: str, dst: str, reason: str, agent: str, relation: str = "related") -> str:
    try:
        rec = graph_links.link(src, dst, reason=reason, agent=agent, relation=relation)
    except ValueError as e:
        raise ToolError(str(e))
    return f"Linked [{relation}] {rec['src']} -> {rec['dst']} ({rec['reason']})"


@app.tool(
    name="unlink_memories",
    description="Remove a link made with link_memories. A reason is required.",
)
def unlink_memories(src: str, dst: str, reason: str, agent: str) -> str:
    try:
        rec = graph_links.unlink(src, dst, reason=reason, agent=agent)
    except ValueError as e:
        raise ToolError(str(e))
    return f"Unlinked {rec['src']} -> {rec['dst']} ({rec['reason']})"


def main():
    app.run(transport="stdio")


if __name__ == "__main__":
    main()
