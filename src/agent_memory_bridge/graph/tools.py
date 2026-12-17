"""Graph queries behind the MCP tools (plain dicts, cached until a note changes)."""
import os

from . import core

_CACHE = {"sig": None, "g": None}


def _signature():
    from .links import links_path
    paths = [p for _, p in core.federated_catalog()]
    lp = str(links_path())
    mt = []
    for p in paths:
        try:
            mt.append(os.path.getmtime(p))
        except OSError:
            pass
    try:
        st = os.stat(lp)
        log = (st.st_mtime_ns, st.st_size, st.st_ino)
    except OSError:
        log = None
    return (len(paths), max(mt, default=0), log)


def get_graph():
    sig = _signature()
    if _CACHE["sig"] != sig:
        _CACHE["g"] = core.Graph()
        _CACHE["sig"] = sig
    return _CACHE["g"]


def resolve_node(g, ref):
    """Match a node argument against ids or names (exact, then prefix, then substring)."""
    if ref in g.nodes:
        return ref
    n = core.norm(ref)
    for k, d in g.nodes.items():
        if core.norm(k) == n or core.norm(d["name"]) == n or core.norm(k.rsplit("/", 1)[-1]) == n:
            return k
    starts = [k for k in g.nodes
              if core.norm(k.rsplit("/", 1)[-1]).startswith(n) or core.norm(g.nodes[k]["name"]).startswith(n)]
    if starts:
        return min(starts, key=lambda k: len(core.norm(k)))
    subs = [k for k in g.nodes if n in core.norm(k) or n in core.norm(g.nodes[k]["name"])]
    if subs:
        return min(subs, key=lambda k: len(core.norm(k)))
    return None


def overview():
    return core.analyze()


def health():
    return get_graph().health()


def betweenness(top=8):
    g = get_graph()
    bw = g.betweenness()
    order = sorted(bw, key=bw.get, reverse=True)[:top]
    return [{"id": k, "name": g.label(k), "betweenness": round(bw[k], 4), "degree": g.deg[k]} for k in order]


def gaps(top=5):
    g = get_graph()
    return [{"a": gp["a"], "a_name": g.label(gp["a"]), "b": gp["b"], "b_name": g.label(gp["b"]),
             "distance": gp["dist"], "links_between": gp["inter"], "cluster_sizes": gp["sizes"],
             "score": gp["score"]} for gp in g.gaps(top=top)]


def neighbors(node, hops=2):
    g = get_graph()
    key = resolve_node(g, node)
    if not key:
        return {"error": "no memory matches " + repr(node)}
    nb = g.neighbors(key, hops=hops)
    out = sorted(nb.items(), key=lambda kv: (kv[1], -g.deg[kv[0]]))
    return {"node": key, "name": g.label(key),
            "critical": g.critical.resolve(key), "relations": g.critical.relations.get(key, []),
            "neighbors": [{"id": k, "name": g.label(k), "hops": h, "degree": g.deg[k],
                           **({"reason": g.link_reasons.get((key, k)) or g.link_reasons.get((k, key))}
                              if (key, k) in g.link_reasons or (k, key) in g.link_reasons else {})}
                          for k, h in out]}


def graph_search(query, k=6):
    """Notes most related to a free-text query by TF-IDF overlap (complements the
    line-based search_memories tool)."""
    g = get_graph()
    qtok = set(core._tokens(query))
    scored = []
    for key, vec in g.vecs.items():
        s = sum(w for t, w in vec.items() if t in qtok)
        if s > 0:
            scored.append((s, key))
    scored.sort(reverse=True)
    return [{"id": key, "name": g.label(key), "store": g.nodes[key]["store"],
             "critical": g.critical.resolve(key), "description": g.nodes[key]["desc"], "score": round(s, 3)} for s, key in scored[:k]]


def suggest_bridge(a, b, model=None):
    g = get_graph()
    ka, kb = resolve_node(g, a), resolve_node(g, b)
    if not ka or not kb:
        return {"error": "could not resolve both memories (%r, %r)" % (a, b)}
    model = model or next(iter(core.reflect_models() + core.spark_models()), None)
    if not model:
        return {"error": "no model configured: add one to ~/.config/agent-memory-bridge/graph.yaml "
                         "(see `agent-memory-bridge graph models`)"}
    comm_of = {m: c for c in g.comms for m in c}
    sel = {"a": ka, "b": kb, "am": comm_of.get(ka, [ka])[:8], "bm": comm_of.get(kb, [kb])[:8],
           "dist": round(1.0 - core.cos(g.vecs[ka], g.vecs[kb]), 3)}
    res = core.suggest_bridge(g.nodes, sel, model=model, force=True)
    return res or {"error": "no answer"}
