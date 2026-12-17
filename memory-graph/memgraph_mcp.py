#!/usr/bin/env python3
"""Zero-dep stdio MCP server exposing the memory graph's STRUCTURE as tools.

This turns the analysis in memgraph_core into a queryable organ: any MCP client
(this Claude Code session after a reload, or other agents — Pi, Codex, a quorum
of LLMs — once they register it) can ask the memory graph about its bridge nodes,
structural gaps, a note's neighbourhood, or get a live cross-cluster bridge.

Pure Python, no `mcp` pip package — implements the MCP stdio transport directly
(newline-delimited JSON-RPC 2.0 on stdin/stdout; logs go to stderr only).

Register (user scope, available in every session):
    claude mcp add memgraph --scope user -- python3 <this file>
Then reload the session. Remove with:  claude mcp remove memgraph
"""
import sys, os, json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import memgraph_core as core


def log(*a):
    print("[memgraph-mcp]", *a, file=sys.stderr, flush=True)


# ── graph cache (rebuild only when a memory file changes) ────────────────────
_CACHE = {"sig": None, "g": None}


def get_graph():
    memdir = core.find_memory_dir()
    files = [f for f in os.listdir(memdir) if f.endswith(".md")]
    sig = (len(files), max((os.path.getmtime(os.path.join(memdir, f)) for f in files), default=0))
    if _CACHE["sig"] != sig:
        _CACHE["g"] = core.Graph(memdir)
        _CACHE["sig"] = sig
        log("rebuilt graph:", len(_CACHE["g"].nodes), "nodes")
    return _CACHE["g"]


def resolve_node(g, ref):
    """Match a tool's node arg against ids or names (lenient, best-match)."""
    if ref in g.nodes:
        return ref
    n = core.norm(ref)
    for k, d in g.nodes.items():            # exact id or name
        if core.norm(k) == n or core.norm(d["name"]) == n:
            return k
    starts = [k for k in g.nodes             # prefer id/name STARTING with the query
              if core.norm(k).startswith(n) or core.norm(g.nodes[k]["name"]).startswith(n)]
    if starts:
        return min(starts, key=lambda k: len(core.norm(k)))
    subs = [k for k in g.nodes               # else shortest id/name CONTAINING it
            if n in core.norm(k) or n in core.norm(g.nodes[k]["name"])]
    if subs:
        return min(subs, key=lambda k: len(core.norm(k)))
    return None


# ── tools ────────────────────────────────────────────────────────────────────
TOOLS = [
    {"name": "memory_overview",
     "description": "Full structural snapshot of the consolidated agent memory: counts, discourse-health state, bridge nodes, the top structural gaps, and unlinked near-duplicates. Start here to understand the shape of the memory.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "memory_health",
     "description": "Discourse-structure read of the memory graph: state (focused/diversified/dispersed/biased), modularity Q, and cluster counts.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "memory_betweenness",
     "description": "Rank the BRIDGE nodes (highest betweenness centrality) — the memories that structurally hold the graph together; removing them fragments it.",
     "inputSchema": {"type": "object", "properties": {"top": {"type": "integer", "description": "how many to return (default 8)"}}}},
    {"name": "memory_gaps",
     "description": "Rank the STRUCTURAL GAPS — pairs of sizeable, semantically-distant clusters with few/no links between them (Burt's structural holes). The fertile places to look for a non-obvious connection.",
     "inputSchema": {"type": "object", "properties": {"top": {"type": "integer", "description": "how many gaps to return (default 5)"}}}},
    {"name": "memory_neighbors",
     "description": "The k-hop neighbourhood of a memory (its associative context in the graph). Useful before researching a topic: what does the memory say sits near it?",
     "inputSchema": {"type": "object", "properties": {
         "node": {"type": "string", "description": "memory id or name"},
         "hops": {"type": "integer", "description": "hop radius (default 2)"}},
         "required": ["node"]}},
    {"name": "memory_search",
     "description": "Find the memories most relevant to a free-text query, ranked by TF-IDF overlap. Returns id, name, description and score.",
     "inputSchema": {"type": "object", "properties": {
         "query": {"type": "string"},
         "k": {"type": "integer", "description": "how many to return (default 6)"}},
         "required": ["query"]}},
    {"name": "memory_get",
     "description": "Return a memory's full markdown text (frontmatter + body) by id or name.",
     "inputSchema": {"type": "object", "properties": {
         "node": {"type": "string", "description": "memory id or name"}},
         "required": ["node"]}},
    {"name": "suggest_bridge",
     "description": "Ask the local LLM (Ollama) for ONE genuine, non-obvious conceptual bridge between two memories or their clusters. A provocation to think with, never a stored link. Requires Ollama running; may take 20-40s.",
     "inputSchema": {"type": "object", "properties": {
         "a": {"type": "string", "description": "memory id or name (side A)"},
         "b": {"type": "string", "description": "memory id or name (side B)"},
         "model": {"type": "string", "description": "override model (default gemma4:latest)"}},
         "required": ["a", "b"]}},
]


def call_tool(name, args):
    g = get_graph()

    if name == "memory_overview":
        return core.analyze(g.memdir)

    if name == "memory_health":
        return g.health()

    if name == "memory_betweenness":
        bw = g.betweenness(); top = int(args.get("top", 8))
        order = sorted(bw, key=bw.get, reverse=True)[:top]
        return [{"id": k, "name": g.label(k), "betweenness": round(bw[k], 4), "degree": g.deg[k]} for k in order]

    if name == "memory_gaps":
        return [{"a": gp["a"], "a_name": g.label(gp["a"]), "b": gp["b"], "b_name": g.label(gp["b"]),
                 "distance": gp["dist"], "links_between": gp["inter"], "cluster_sizes": gp["sizes"],
                 "score": gp["score"]} for gp in g.gaps(top=int(args.get("top", 5)))]

    if name == "memory_neighbors":
        node = resolve_node(g, args["node"])
        if not node:
            return {"error": "no memory matches " + repr(args["node"])}
        nb = g.neighbors(node, hops=int(args.get("hops", 2)))
        out = sorted(nb.items(), key=lambda kv: (kv[1], -g.deg[kv[0]]))
        return {"node": node, "name": g.label(node),
                "neighbors": [{"id": k, "name": g.label(k), "hops": h, "degree": g.deg[k]} for k, h in out]}

    if name == "memory_search":
        q = args["query"]; k = int(args.get("k", 6))
        qtok = set(core._tokens(q))
        scored = []
        for key, vec in g.vecs.items():
            s = sum(w for t, w in vec.items() if t in qtok)
            if s > 0:
                scored.append((s, key))
        scored.sort(reverse=True)
        return [{"id": key, "name": g.label(key), "type": g.nodes[key]["type"],
                 "description": g.nodes[key]["desc"], "score": round(s, 3)} for s, key in scored[:k]]

    if name == "memory_get":
        node = resolve_node(g, args["node"])
        if not node:
            return {"error": "no memory matches " + repr(args["node"])}
        return {"id": node, "name": g.label(node), "text": g.nodes[node]["text"]}

    if name == "suggest_bridge":
        a = resolve_node(g, args["a"]); b = resolve_node(g, args["b"])
        if not a or not b:
            return {"error": "could not resolve both nodes (%r, %r)" % (args.get("a"), args.get("b"))}
        comm_of = {}
        for c in g.comms:
            for m in c:
                comm_of[m] = c
        sel = {"a": a, "b": b, "am": comm_of.get(a, [a])[:8], "bm": comm_of.get(b, [b])[:8],
               "dist": round(1.0 - core.cos(g.vecs[a], g.vecs[b]), 3)}
        res = core.suggest_bridge(g.nodes, sel, model=args.get("model"))
        if res is None:
            return {"error": "spark disabled (MEMORY_GRAPH_NO_SPARK set)"}
        return res

    raise ValueError("unknown tool: " + str(name))


# ── JSON-RPC stdio loop ──────────────────────────────────────────────────────
def send(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main():
    log("server up; tools:", ", ".join(t["name"] for t in TOOLS))
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception:
            continue
        mid = msg.get("id")
        method = msg.get("method")
        params = msg.get("params") or {}

        if method == "initialize":
            send({"jsonrpc": "2.0", "id": mid, "result": {
                "protocolVersion": params.get("protocolVersion", "2025-06-18"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "memgraph", "version": "0.1.0"}}})
        elif method == "tools/list":
            send({"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}})
        elif method == "tools/call":
            nm = params.get("name"); args = params.get("arguments") or {}
            try:
                payload = call_tool(nm, args)
                send({"jsonrpc": "2.0", "id": mid, "result": {
                    "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}]}})
            except Exception as e:
                log("tool error:", nm, e)
                send({"jsonrpc": "2.0", "id": mid, "result": {
                    "content": [{"type": "text", "text": "error: " + str(e)}], "isError": True}})
        elif method == "ping":
            send({"jsonrpc": "2.0", "id": mid, "result": {}})
        elif method in ("resources/list", "prompts/list"):
            send({"jsonrpc": "2.0", "id": mid, "result": {method.split("/")[0]: []}})
        elif method and method.startswith("notifications/"):
            pass  # notifications get no response
        elif mid is not None:
            send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "method not found: " + str(method)}})


if __name__ == "__main__":
    try:
        main()
    except (BrokenPipeError, KeyboardInterrupt):
        pass
