"""Build the interactive memory constellation: one self-contained HTML file.

Reads the federated store, resolves [[wikilinks]] into edges, runs the
structural analysis (communities, bridges, gaps, health) and, if a model is
configured, asks it for one exploratory bridge (the "spark"). The page is a
dependency-free canvas force-graph with a note panel; it inlines every note's
text, so it is for local viewing only.
"""
import html as _html
import json
import os
import random
from importlib import resources

from . import core
from .critical import CriticalIndex
from .links import active_links


def _edge_records(undirected, directed, reasons=None):
    reasons = reasons or {}
    recs = []
    for a, b in sorted(undirected):
        ab, ba = (a, b) in directed, (b, a) in directed
        if ab and ba:
            rec = {"s": a, "t": b, "bi": True}
        elif ba:
            rec = {"s": b, "t": a, "bi": False}   # b references a
        else:
            rec = {"s": a, "t": b, "bi": False}   # a references b
        why = reasons.get((a, b)) or reasons.get((b, a))
        if why:
            rec["via"] = "links"
            rec["reason"] = why
        recs.append(rec)
    return recs


def _spark(nodes, sel, no_spark):
    """Build-time spark: the configured models in order, falling back on error."""
    if no_spark or not sel:
        return None
    spark = None
    for model in core.spark_models():
        spark = core.suggest_bridge(nodes, sel, model=model)
        if not (spark and spark.get("error")):
            return spark
        print(f"spark: {model} failed ({spark['error']})")
    return spark


def build(out=None, no_spark=False, quiet=False):
    """Write the page and return a stats dict."""
    out = out or core.out_html()
    source = os.environ.get("MEMORY_GRAPH_SOURCE", "all")
    nodes, raw_links = core.load_notes(source)

    # edge_set: undirected (degree, communities, springs); dir_set: (src references dst)
    edge_set, dir_set = core.link_edges(nodes, raw_links)
    records = active_links()
    index = CriticalIndex(nodes, records)
    for key, node in nodes.items():
        node["critical"] = index.resolve(key)
        node["relations"] = index.relations.get(key, [])
    reasons = core.file_links(nodes, edge_set, dir_set, records=records)

    deg = {k: 0 for k in nodes}
    indeg = {k: 0 for k in nodes}
    outdeg = {k: 0 for k in nodes}
    for a, b in edge_set:
        deg[a] += 1
        deg[b] += 1
    for s, t in dir_set:
        outdeg[s] += 1
        indeg[t] += 1
    for k in nodes:
        nodes[k]["deg"] = deg[k]
        nodes[k]["indeg"] = indeg[k]
        nodes[k]["outdeg"] = outdeg[k]

    adj = {k: set() for k in nodes}
    for a, b in edge_set:
        adj[a].add(b)
        adj[b].add(a)

    vecs = core.tfidf({k: nodes[k]["text"] for k in nodes})
    # layout-only links for notes without any link: drawn dashed, never part of
    # health / bridges / gaps / communities
    sim = core.similar_edges(vecs, edge_set)
    comms = core.detect_communities(list(nodes), list(edge_set))
    bw = core.betweenness(adj)
    health = core.health(comms, edge_set, deg)
    gaps = core.gaps(comms, vecs, edge_set, deg, top=5)

    # The spark targets one of the top-ranked gaps, with light variety between runs.
    sel = dict(random.Random().choice(gaps[:3])) if gaps else None
    spark = _spark(nodes, sel, no_spark)

    try:   # the server builds /api/reflect prompts from this same set of notes
        os.makedirs(core.state_dir(), exist_ok=True)
        with open(os.path.join(core.state_dir(), "last_build.json"), "w", encoding="utf-8") as f:
            json.dump({"source": source, "out": out}, f)
    except OSError:
        pass

    data = {
        "nodes": list(nodes.values()),
        "edges": _edge_records(edge_set, dir_set, reasons)
                 + [{"s": a, "t": b, "bi": True, "sim": True} for a, b in sorted(sim)],
        "spark": spark,
        "bridges": {k: round(bw[k], 4) for k in nodes},
        "gaps": [{"a": g["a"], "b": g["b"], "dist": g["dist"], "inter": g["inter"],
                  "sizes": g["sizes"], "score": g["score"]} for g in gaps],
        "health": health,
        "source": source,
        "legacy_ids": {k.split("/", 1)[1]: k for k in nodes if k.startswith("claude:global/")},
        "prompt": core.BRIDGE_PROMPT,
        "default_model": (core.reflect_models() or [None])[0],
    }
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    template = resources.files(__package__).joinpath("template.html").read_text(encoding="utf-8")
    title = _html.escape(core.graph_title())
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(template.replace("__TITLE__", title).replace("__DATA__", payload))

    orphans = sorted(n["id"] for n in data["nodes"] if n["deg"] == 0 and core.linkable(n))
    placed = {x for e in sim for x in e}
    adrift = sorted(n["id"] for n in data["nodes"] if n["deg"] == 0 and n["id"] not in placed)
    hubs = sorted(data["nodes"], key=lambda n: n["deg"], reverse=True)[:3]
    stores = {}
    for n in nodes.values():
        stores[n["store"]] = stores.get(n["store"], 0) + 1
    stats = {"out": out, "source": source, "stores": stores, "nodes": len(nodes),
             "links": len(edge_set), "inferred": len(sim), "health": health,
             "hubs": [(h["id"], h["deg"]) for h in hubs], "orphans": orphans,
             "adrift": adrift, "bridges": sorted(bw, key=bw.get, reverse=True)[:3],
             "gap": gaps[0] if gaps else None, "spark": spark}
    if not quiet:
        _report(stats, nodes, bw)
    return stats


def _report(st, nodes, bw):
    health = st["health"]
    print("WROTE", st["out"])
    print("source", st["source"], "·", " · ".join(f"{k} {v}" for k, v in sorted(st["stores"].items())))
    print("nodes", st["nodes"], "· links", st["links"], "· inferred", st["inferred"],
          "· communities", health.get("communities"), "(linked notes only)")
    print("hubs", st["hubs"])
    orphans = st["orphans"]
    print("orphans", len(orphans), ("→ " + ", ".join(orphans)) if orphans else "(none)")
    if st["adrift"]:
        a = st["adrift"]
        print("adrift", len(a), "(no link and no similar note) →", ", ".join(a[:6]) + (" …" if len(a) > 6 else ""))
    print(f'health: {health["state"]} (Q={health["Q"]}, {health["sizeable"]}/{health["communities"]} '
          f'sizeable clusters, largest {int(health["largest_frac"] * 100)}%)')
    print("bridge nodes:", ", ".join(f"{k} ({bw[k]:.2f})" for k in st["bridges"]))
    g0 = st["gap"]
    if g0:
        print(f'top gap: {nodes[g0["a"]]["name"]}  ⇄  {nodes[g0["b"]]["name"]}  '
              f'(dist {g0["dist"]}, {g0["inter"]} edges between, sizes {g0["sizes"]}, score {g0["score"]})')
    spark = st["spark"]
    if spark and spark.get("title"):
        print(f'spark ✦ [{spark["rating"]}/5] "{spark["title"]}" — {spark["idea"]}')
        if spark.get("why"):
            print(f'      why: {spark["why"]}')
        print(f'      bridges  {nodes[spark["a"]]["name"]}  ⇢  {nodes[spark["b"]]["name"]}  '
              f'(dist {spark["dist"]}, {spark["model"]})')
    elif spark and spark.get("none"):
        print(f'spark ∅ no real bridge between {nodes[spark["a"]]["name"]} and '
              f'{nodes[spark["b"]]["name"]} ({spark["model"]})'
              + (f' — {spark["reason"]}' if spark.get("reason") else ""))
    elif spark and spark.get("error"):
        print("spark skipped —", spark["error"])
    else:
        print("spark off (no spark model configured, or --no-spark / MEMORY_GRAPH_NO_SPARK)")
