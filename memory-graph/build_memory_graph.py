#!/usr/bin/env python3
"""Build a self-contained interactive knowledge-graph app from the auto-memory.

Reads every memory file, resolves [[wikilinks]] into edges, inlines node text,
and emits a single dependency-free HTML file (canvas force-graph + note panel).
Open the output directly in a browser — no server, no network, no npm.
"""
import os, re, json, glob

def find_memory_dir():
    """Locate THIS project's auto-memory dir without hardcoding the cwd-encoding.

    Claude Code names each project dir under <config>/projects/ by the project
    root's absolute path with '/' replaced by '-' (e.g. /home/me -> -home-me).
    Sessions run with cwd = the project root, so we encode that (and $HOME as a
    fallback, since these sessions always start from ~/). If the guess misses
    (different encoding rules, etc.), fall back to discovering it by glob.
    """
    config = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    projects = os.path.join(config, "projects")
    for root in (os.getcwd(), os.path.expanduser("~")):
        cand = os.path.join(projects, os.path.abspath(root).replace("/", "-"), "memory")
        if os.path.isdir(cand):
            return cand
    found = [d for d in glob.glob(os.path.join(projects, "*", "memory")) if os.path.isdir(d)]
    if found:                       # ambiguous: prefer the most-populated memory dir
        return max(found, key=lambda d: len(glob.glob(os.path.join(d, "*.md"))))
    raise SystemExit("No Claude Code project memory directory found under " + projects)

MEM = find_memory_dir()
OUT = os.path.expanduser("~/memory_graph.html")

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import memgraph_core as core

# Source: "all" = the consolidated store (agent-memory-bridge: every Claude Code
# project memory + Codex session summaries + neutral shared notes), "claude" = MEM only.
SOURCE = os.environ.get("MEMORY_GRAPH_SOURCE", "all")
try:
    nodes, raw_links = core.load_notes(MEM, SOURCE)
except RuntimeError as exc:            # bridge missing/broken: still draw the Claude memory
    print(f"source 'all' unavailable ({exc}); falling back to the Claude memory only")
    SOURCE = "claude"
    nodes, raw_links = core.load_notes(MEM, SOURCE)

# edge_set: undirected — degree, community detection, force springs
# dir_set: directed — (src references dst), for arrowed rendering
edge_set, dir_set = core.link_edges(nodes, raw_links)

deg = {k: 0 for k in nodes}
indeg = {k: 0 for k in nodes}
outdeg = {k: 0 for k in nodes}
for a, b in edge_set:
    deg[a] += 1; deg[b] += 1
for s, t in dir_set:
    outdeg[s] += 1; indeg[t] += 1
for k in nodes:
    nodes[k]["deg"] = deg[k]; nodes[k]["indeg"] = indeg[k]; nodes[k]["outdeg"] = outdeg[k]

def _edge_records(undirected, directed):
    recs = []
    for a, b in sorted(undirected):
        ab, ba = (a, b) in directed, (b, a) in directed
        if ab and ba: recs.append({"s": a, "t": b, "bi": True})
        elif ba:      recs.append({"s": b, "t": a, "bi": False})   # b references a
        else:         recs.append({"s": a, "t": b, "bi": False})   # a references b
    return recs

# ---------- structural analysis + exploratory cross-cluster spark ----------
# All graph analysis lives in memgraph_core (shared with the MCP server and the
# write-time hook). We feed it the graph WE already parsed, so the stats describe
# exactly the rendered graph — no double-parse drift. The spark is a PROVOCATION,
# never an asserted link: displayed only, never written to a memory file/edge set.
import random

_adj = {k: set() for k in nodes}
for _a, _b in edge_set:
    _adj[_a].add(_b); _adj[_b].add(_a)

_vecs   = core.tfidf({k: nodes[k]["text"] for k in nodes})
# layout-only links for notes without any [[link]] (other stores never link):
# drawn dashed, never part of health / bridges / gaps / communities
_sim    = core.similar_edges(_vecs, edge_set)
_comms  = core.detect_communities(list(nodes), list(edge_set))
_bw     = core.betweenness(_adj)                              # bridge nodes (Brandes)
_health = core.health(_comms, edge_set, deg)                 # focused/diversified/dispersed/biased
_gaps   = core.gaps(_comms, _vecs, edge_set, deg, top=5)     # ranked structural holes

# The spark targets a TOP-RANKED gap (substantial + distant + sparsely linked) —
# a better target than the old "most-distant pair", which ignored size balance.
# Light variety among the top few so reruns explore different holes.
_sel  = random.Random().choice(_gaps[:3]) if _gaps else None
if _sel:                                                     # carry members for the LLM context
    _sel = dict(_sel)
# Build-time spark: Codex by default (small local models tend to invent
# keyword bridges). MEMORY_GRAPH_MODEL overrides; if Codex fails, fall back to local.
SPARK_MODEL = os.environ.get("MEMORY_GRAPH_MODEL", "cloud:codex")
SPARK_FALLBACK = "gemma4:latest"
spark = core.suggest_bridge(nodes, _sel, model=SPARK_MODEL)
if spark and spark.get("error") and SPARK_MODEL != SPARK_FALLBACK:
    print(f"spark: {SPARK_MODEL} failed ({spark['error']}); falling back to {SPARK_FALLBACK}")
    spark = core.suggest_bridge(nodes, _sel, model=SPARK_FALLBACK)
try:   # memgraph_server.py builds /api/reflect prompts from this same memory dir
    _st = core.STATE_DIR
    os.makedirs(_st, exist_ok=True)
    with open(os.path.join(_st, "last_build.json"), "w", encoding="utf-8") as _f:
        json.dump({"memdir": MEM, "source": SOURCE}, _f)
except OSError:
    pass

data = {
    "nodes": list(nodes.values()),
    "edges": _edge_records(edge_set, dir_set) + [{"s": a, "t": b, "bi": True, "sim": True} for a, b in sorted(_sim)],
    "spark": spark,
    "bridges": {k: round(_bw[k], 4) for k in nodes},         # betweenness per node id
    "gaps": [{"a": g["a"], "b": g["b"], "dist": g["dist"], "inter": g["inter"],
              "sizes": g["sizes"], "score": g["score"]} for g in _gaps],
    "health": _health,
    "source": SOURCE,
}
payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")

TEMPLATE = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__ — constellation</title>
<style>
  :root{ --bg:#080a16; --fg:#e7eafa; --dim:#8a92ad; --panel:#0e1224ee; --line:#1d2540; }
  *{ box-sizing:border-box; }
  html,body{ margin:0; height:100%; background:var(--bg); color:var(--fg);
    font:14px/1.5 -apple-system,Segoe UI,Roboto,"DejaVu Sans",sans-serif; overflow:hidden; }
  #cv{ position:fixed; inset:0; display:block; cursor:grab; }
  #cv.grabbing{ cursor:grabbing; }
  .hud{ position:fixed; z-index:5; }
  #title{ top:18px; left:22px; pointer-events:none; }
  #title h1{ margin:0; font-size:21px; font-weight:700; letter-spacing:.2px; }
  #title .sub{ color:var(--dim); font-size:12.5px; margin-top:3px; }
  #controls{ top:16px; right:18px; display:flex; flex-direction:column; gap:9px; align-items:flex-end; }
  #controls input[type=search]{ width:210px; padding:7px 10px; border-radius:8px; border:1px solid var(--line);
    background:#0c1020; color:var(--fg); outline:none; }
  #controls input[type=search]:focus{ border-color:#3a78ff; }
  .row{ display:flex; gap:6px; flex-wrap:wrap; justify-content:flex-end; }
  .chip{ font-size:12px; padding:4px 9px; border-radius:999px; border:1px solid var(--line);
    background:#0c1020; color:var(--fg); cursor:pointer; user-select:none; display:flex; align-items:center; gap:6px; }
  .chip.off{ opacity:.32; }
  .chip .dot{ width:9px; height:9px; border-radius:50%; display:inline-block; }
  .seg{ display:flex; border:1px solid var(--line); border-radius:8px; overflow:hidden; }
  .seg button{ background:#0c1020; color:var(--dim); border:0; padding:5px 10px; cursor:pointer; font-size:12px; }
  .seg button.on{ background:#1b2342; color:var(--fg); }
  #hint{ bottom:14px; left:22px; color:var(--dim); font-size:12px; pointer-events:none; }
  #panel{ position:fixed; top:0; right:0; height:100%; width:min(440px,90vw); z-index:10;
    background:var(--panel); backdrop-filter:blur(9px); border-left:1px solid var(--line);
    transform:translateX(100%); transition:transform .22s ease; overflow:auto; padding:22px 24px 40px; }
  #panel.open{ transform:none; }
  #panel .close{ position:absolute; top:12px; right:14px; cursor:pointer; color:var(--dim); font-size:20px; border:0; background:none; }
  #panel .close:hover{ color:var(--fg); }
  #panel h2{ margin:2px 0 2px; font-size:18px; padding-right:24px; }
  #panel .meta{ display:flex; gap:8px; align-items:center; color:var(--dim); font-size:12px; margin-bottom:12px; }
  #panel .tag{ padding:2px 8px; border-radius:999px; font-weight:600; }
  #panel .note h3{ font-size:15px; margin:16px 0 4px; }
  #panel .note h4{ font-size:13.5px; margin:13px 0 3px; color:#cdd3ea; }
  #panel .note p{ margin:8px 0; }
  #panel .note ul{ margin:6px 0; padding-left:20px; }
  #panel .note code{ background:#1a2038; padding:1px 5px; border-radius:4px; font-family:"DejaVu Sans Mono",monospace; font-size:12.5px; }
  #panel .note a{ color:#7fb0ff; text-decoration:none; }
  #panel .note a:hover{ text-decoration:underline; }
  #panel .note a.wl{ color:#9ad; border-bottom:1px dotted #567; cursor:pointer; }
  #panel .note table.md{ border-collapse:collapse; margin:9px 0; font-size:12px; display:block; overflow-x:auto; }
  #panel .note table.md th,#panel .note table.md td{ border:1px solid var(--line); padding:3px 8px; text-align:left; white-space:nowrap; }
  #panel .note table.md th{ color:#cdd3ea; background:#141a30; }
  #panel .nbr{ margin-top:18px; border-top:1px solid var(--line); padding-top:12px; }
  #panel .nbr b{ color:var(--dim); font-weight:600; font-size:12px; text-transform:uppercase; letter-spacing:.5px; }
  #panel .nbr a{ display:inline-block; margin:4px 6px 0 0; padding:3px 9px; border:1px solid var(--line);
    border-radius:999px; color:var(--fg); cursor:pointer; font-size:12px; }
  #panel .nbr a:hover{ border-color:#3a78ff; }
</style>
</head>
<body>
<canvas id="cv"></canvas>
<div id="title" class="hud"><h1>__TITLE__</h1><div class="sub" id="sub"></div></div>
<div id="controls" class="hud">
  <input type="search" id="search" placeholder="search the stars…" autocomplete="off">
  <div class="seg" id="labelseg" title="label density">
    <button data-m="hubs" class="on">hubs</button><button data-m="all">all</button><button data-m="none">none</button>
  </div>
  <div class="row">
    <button id="gaps-btn" class="chip" style="cursor:pointer" title="structural gaps — the holes worth bridging">⌗ gaps</button>
    <button id="saved-btn" class="chip" style="cursor:pointer" title="saved sparks — watch later">★ 0</button>
  </div>
  <div class="row"><select id="model-sel" class="chip" title="model for shift-click reflection and ↻ deepen" style="cursor:pointer;max-width:290px;background:#0c1020;color:var(--fg)"><option>models…</option></select></div>
  <div class="row" id="filters"></div>
</div>
<div id="hint" class="hud">drag to pan · scroll to zoom · click a star to read · <span style="color:#ff9cf0">shift-click two stars to bridge them</span> · 💡 = speculative bridge · <span style="color:#a6e36a">┄ = similar content (inferred)</span> · <span style="color:#bcd">◌ ring = bridge node</span></div>
<aside id="panel">
  <button class="close" title="close">&times;</button>
  <h2 id="p-name"></h2>
  <div class="meta"><span class="tag" id="p-tag"></span><span id="p-deg"></span></div>
  <div class="note" id="p-body"></div>
  <div class="nbr" id="p-nbr"></div>
</aside>

<script id="data" type="application/json">__DATA__</script>
<script>
"use strict";
const DATA = JSON.parse(document.getElementById('data').textContent);
const COL = { user:'#ffe28a', project:'#54e0dc', feedback:'#ff965c', reference:'#ba8eff', codex:'#6e9bff', shared:'#a6e36a' };
const cv = document.getElementById('cv'), ctx = cv.getContext('2d');
let DPR = Math.min(window.devicePixelRatio||1, 2), W=0, H=0;

// ---- model ----
const nodes = DATA.nodes.map(n => ({...n, x:0, y:0, vx:0, vy:0, fx:null, fy:null}));
const byId = new Map(nodes.map(n => [n.id, n]));
const edges = DATA.edges.map(e => ({s:byId.get(e.s), t:byId.get(e.t), bi:e.bi, sim:!!e.sim}));
const adj = new Map(nodes.map(n => [n.id, new Set()]));
const outAdj = new Map(nodes.map(n => [n.id, new Set()]));
const inAdj = new Map(nodes.map(n => [n.id, new Set()]));
const simAdj = new Map(nodes.map(n => [n.id, new Set()]));   // inferred, layout-only links
edges.forEach(e => { adj.get(e.s.id).add(e.t.id); adj.get(e.t.id).add(e.s.id);
  if(e.sim){ simAdj.get(e.s.id).add(e.t.id); simAdj.get(e.t.id).add(e.s.id); }
  else if(e.bi){ outAdj.get(e.s.id).add(e.t.id); inAdj.get(e.s.id).add(e.t.id); outAdj.get(e.t.id).add(e.s.id); inAdj.get(e.t.id).add(e.s.id); }
  else { outAdj.get(e.s.id).add(e.t.id); inAdj.get(e.t.id).add(e.s.id); } });

// ---- structural analysis (from memgraph_core) ----
// betweenness per node → the bridge nodes (structural keystones) get a ring;
// gaps = the ranked structural holes, reflectable live from the ⌗ panel.
const BW = DATA.bridges || {};
nodes.forEach(n => n.bw = BW[n.id] || 0);
const bridgeSet = new Set([...nodes].filter(n=>n.bw>0).sort((a,b)=>b.bw-a.bw).slice(0,5).map(n=>n.id));
const GAPS = (DATA.gaps||[]).filter(g => byId.get(g.a) && byId.get(g.b));
const HEALTH = DATA.health || {};

// exploratory spark — a PROVOCATION between two distant clusters, never a real edge
let SPARK = (DATA.spark && (DATA.spark.title || DATA.spark.none) && byId.get(DATA.spark.a) && byId.get(DATA.spark.b)) ? {
  a: byId.get(DATA.spark.a), b: byId.get(DATA.spark.b),
  title: DATA.spark.none ? 'no real bridge' : DATA.spark.title, none: !!DATA.spark.none, reason: DATA.spark.reason,
  idea: DATA.spark.idea, rating: DATA.spark.rating,
  why: DATA.spark.why, trace: DATA.spark.trace,
  model: DATA.spark.model, dist: DATA.spark.dist, sx: 0, sy: 0
} : null;

// client-side wikilink resolver (mirror of builder)
const norm = s => s.trim().toLowerCase().replace(/[_\s]+/g,'-');
const alias = new Map();
nodes.forEach(n => { alias.set(norm(n.id), n.id); if(!alias.has(norm(n.name))) alias.set(norm(n.name), n.id); });
function resolve(tgt){
  const n = norm(tgt);
  if(alias.has(n)) return alias.get(n);
  let best=null;
  for(const k of byId.keys()){ const nk=norm(k); if(n.startsWith(nk)||nk.startsWith(n)){ if(!best||nk.length>norm(best).length) best=k; } }
  return best;
}

// initial positions: ring
nodes.forEach((n,i)=>{ const a=i/nodes.length*Math.PI*2, r=240+Math.random()*60; n.x=Math.cos(a)*r; n.y=Math.sin(a)*r; });
const R = n => 5 + 3.1*Math.sqrt(n.deg);

// ---- force simulation ----
let alpha = 1;
function tick(){
  const k = 0.0006;                         // gravity
  // repulsion (Coulomb) + collision
  for(let i=0;i<nodes.length;i++){
    const a=nodes[i];
    for(let j=i+1;j<nodes.length;j++){
      const b=nodes[j];
      let dx=a.x-b.x, dy=a.y-b.y, d2=dx*dx+dy*dy;
      if(d2<0.01){ dx=Math.random()-0.5; dy=Math.random()-0.5; d2=dx*dx+dy*dy; }
      const d=Math.sqrt(d2);
      let f = 3400/d2;                        // repulse
      const mind = R(a)+R(b)+14;
      if(d<mind) f += (mind-d)*0.18/d;        // collision soft-push
      const ux=dx/d, uy=dy/d;
      a.vx+=ux*f*alpha; a.vy+=uy*f*alpha; b.vx-=ux*f*alpha; b.vy-=uy*f*alpha;
    }
  }
  // springs
  for(const e of edges){
    let dx=e.t.x-e.s.x, dy=e.t.y-e.s.y, d=Math.hypot(dx,dy)||1e-6;
    const f=(e.sim?(d-150)*0.007:(d-115)*0.016)*alpha; const ux=dx/d, uy=dy/d;
    e.s.vx+=ux*f; e.s.vy+=uy*f; e.t.vx-=ux*f; e.t.vy-=uy*f;
  }
  // gravity + integrate
  for(const n of nodes){
    n.vx += -n.x*k*alpha*60; n.vy += -n.y*k*alpha*60;
    if(n.fx!=null){ n.x=n.fx; n.y=n.fy; n.vx=0; n.vy=0; continue; }
    n.vx*=0.82; n.vy*=0.82;
    n.x+=n.vx; n.y+=n.vy;
  }
  alpha *= 0.98; if(alpha<0.0008) alpha=0;
}
for(let i=0;i<400;i++) tick();   // warm up
alpha = 0.08;                    // gentle settle, then rest

// ---- camera ----
let scale=1, tx=0, ty=0;
function fit(){
  let minx=1e9,miny=1e9,maxx=-1e9,maxy=-1e9;
  for(const n of nodes){ minx=Math.min(minx,n.x); miny=Math.min(miny,n.y); maxx=Math.max(maxx,n.x); maxy=Math.max(maxy,n.y); }
  const pad=80, gw=maxx-minx+pad*2, gh=maxy-miny+pad*2;
  scale=Math.min(W/gw, H/gh, 1.6);
  tx = W/2 - (minx+maxx)/2*scale;
  ty = H/2 - (miny+maxy)/2*scale;
}
const toScreen = n => [n.x*scale+tx, n.y*scale+ty];
const toWorld = (sx,sy) => [(sx-tx)/scale, (sy-ty)/scale];

// ---- state ----
let hover=null, selected=null, query='', labelMode='hubs';
const typeOn = { user:true, project:true, feedback:true, reference:true, codex:true, shared:true };
const visible = n => typeOn[n.type];
const matches = n => query && (n.id.includes(query)||n.name.toLowerCase().includes(query)||(n.desc||'').toLowerCase().includes(query));

// ---- render ----
function arrowAt(x1,y1,x2,y2,tn){
  const a=Math.atan2(y2-y1,x2-x1), tr=R(tn)*Math.min(scale,1.3)+3, s=6.5;
  const ex=x2-Math.cos(a)*tr, ey=y2-Math.sin(a)*tr;
  ctx.fillStyle='rgba(175,200,255,0.85)';
  ctx.beginPath(); ctx.moveTo(ex,ey);
  ctx.lineTo(ex-Math.cos(a-0.42)*s, ey-Math.sin(a-0.42)*s);
  ctx.lineTo(ex-Math.cos(a+0.42)*s, ey-Math.sin(a+0.42)*s);
  ctx.closePath(); ctx.fill();
}
function draw(){
  ctx.setTransform(DPR,0,0,DPR,0,0);
  ctx.clearRect(0,0,W,H);
  // starfield
  ctx.fillStyle='#080a16'; ctx.fillRect(0,0,W,H);
  const hi = hover||selected;
  const near = hi ? (hi===SPARK ? new Set([SPARK.a.id, SPARK.b.id]) : adj.get(hi.id)) : null;
  // edges — directed: bright at the source, fading toward the referenced node (sink); arrows on the focused node
  for(const e of edges){
    if(!visible(e.s)||!visible(e.t)) continue;
    const on = hi && (e.s===hi||e.t===hi);
    const [x1,y1]=toScreen(e.s), [x2,y2]=toScreen(e.t);
    if(e.sim){   // inferred from similar content: dashed, faint, never an arrow
      ctx.save(); ctx.setLineDash([3,5]);
      ctx.strokeStyle = on?'rgba(166,227,106,0.5)':(hi?'rgba(140,170,140,0.04)':'rgba(140,170,140,0.13)');
      ctx.lineWidth = on?1.4:1;
      ctx.beginPath(); ctx.moveTo(x1,y1); ctx.lineTo(x2,y2); ctx.stroke(); ctx.restore();
    } else if(e.bi){
      ctx.strokeStyle = on?'rgba(150,180,255,0.5)':(hi?'rgba(120,150,210,0.05)':'rgba(120,150,210,0.14)');
      ctx.lineWidth = on?1.6:1;
      ctx.beginPath(); ctx.moveTo(x1,y1); ctx.lineTo(x2,y2); ctx.stroke();
    } else {
      const g=ctx.createLinearGradient(x1,y1,x2,y2);
      if(on){ g.addColorStop(0,'rgba(150,180,255,0.7)'); g.addColorStop(1,'rgba(150,180,255,0.1)'); }
      else if(hi){ g.addColorStop(0,'rgba(120,150,210,0.06)'); g.addColorStop(1,'rgba(120,150,210,0)'); }
      else { g.addColorStop(0,'rgba(135,170,230,0.3)'); g.addColorStop(1,'rgba(135,170,230,0.03)'); }
      ctx.strokeStyle=g; ctx.lineWidth=on?1.7:1;
      ctx.beginPath(); ctx.moveTo(x1,y1); ctx.lineTo(x2,y2); ctx.stroke();
      if(on) arrowAt(x1,y1,x2,y2,e.t);
    }
  }
  // nodes
  const labels=[];
  for(const n of nodes){
    if(!visible(n)) continue;
    const [x,y]=toScreen(n); const r=R(n)*Math.min(scale,1.3);
    const c=COL[n.type]||'#bbb';
    let dim = (hi && n!==hi && !(near&&near.has(n.id))) || (query && !matches(n));
    const emph = matches(n) || n===hi;
    ctx.globalAlpha = dim?0.18:1;
    ctx.shadowColor=c; ctx.shadowBlur=(emph?26:14)*Math.min(scale,1.2);
    ctx.fillStyle=c; ctx.beginPath(); ctx.arc(x,y,r,0,7); ctx.fill();
    ctx.shadowBlur=0;
    if(bridgeSet.has(n.id)){ ctx.globalAlpha=dim?0.12:0.6; ctx.strokeStyle='rgba(190,205,255,0.9)'; ctx.lineWidth=1.3;
      ctx.beginPath(); ctx.arc(x,y,r+4.5,0,7); ctx.stroke(); ctx.globalAlpha = dim?0.18:1; }
    if(n===selected){ ctx.globalAlpha=1; ctx.strokeStyle='#fff'; ctx.lineWidth=2; ctx.beginPath(); ctx.arc(x,y,r+3,0,7); ctx.stroke(); }
    ctx.globalAlpha=1;
    // decide label
    let show=false;
    if(labelMode==='all') show=true;
    else if(labelMode==='hubs') show = n.deg>=4 || n.type==='user';
    if(matches(n)) show=true;
    if(hi && (n===hi || (near&&near.has(n.id)))) show=true;
    if(hi && dim) show=false;
    if(show) labels.push([n,x,y,r,dim]);
  }
  // labels on top — greedy collision-skip so they never overlap at rest
  ctx.font='12px "DejaVu Sans",sans-serif'; ctx.textAlign='center'; ctx.textBaseline='top';
  const prio = n => n===selected?4 : n===hi?3 : matches(n)?2 : 0;
  labels.sort((A,B)=> (prio(B[0])-prio(A[0])) || (B[0].deg-A[0].deg));
  const placed=[];
  for(const [n,x,y,r,dim] of labels){
    const t=n.label.length>26?n.label.slice(0,24)+'…':n.label;
    const w=ctx.measureText(t).width;
    const rect=[x-w/2-4, y+r+3, w+8, 16];
    const forced = (n===hi||n===selected||matches(n));
    let clash=false;
    for(const p of placed){ if(rect[0]<p[0]+p[2] && rect[0]+rect[2]>p[0] && rect[1]<p[1]+p[3] && rect[1]+rect[3]>p[1]){ clash=true; break; } }
    if(clash && !forced) continue;
    placed.push(rect);
    ctx.globalAlpha=dim?0.25:0.92;
    ctx.fillStyle='rgba(6,8,18,0.72)'; ctx.fillRect(rect[0],rect[1],rect[2],rect[3]);
    ctx.fillStyle = (n===hi||matches(n)||n===selected)?'#fff':'#c2c9e0';
    ctx.fillText(t,x,y+r+4);
  }
  ctx.globalAlpha=1;
  // exploratory spark: magenta ghost node + dashed tendrils (speculative, not a real edge)
  if(SPARK){
    const [ax,ay]=toScreen(SPARK.a), [bx,by]=toScreen(SPARK.b);
    let mx=(ax+bx)/2, my=(ay+by)/2; const dx=bx-ax, dy=by-ay, L=Math.hypot(dx,dy)||1, off=44;
    mx += -dy/L*off; my += dx/L*off; SPARK.sx=mx; SPARK.sy=my;
    const SC=SPARK.none?'#8a92ad':'#ff5cf0', act=(hover===SPARK||selected===SPARK);
    ctx.save();
    ctx.setLineDash([5,6]); ctx.lineWidth=1.4; ctx.strokeStyle=SPARK.none?'rgba(138,146,173,0.45)':'rgba(255,92,240,0.5)';
    ctx.beginPath(); ctx.moveTo(ax,ay); ctx.lineTo(mx,my); ctx.lineTo(bx,by); ctx.stroke();
    ctx.shadowColor=SC; ctx.shadowBlur=act?30:18; ctx.setLineDash([]);
    ctx.fillStyle=SPARK.none?'rgba(138,146,173,0.15)':'rgba(255,92,240,0.15)'; ctx.beginPath(); ctx.arc(mx,my,13,0,7); ctx.fill();
    ctx.shadowBlur=0; ctx.setLineDash([3,3]); ctx.lineWidth=1.6; ctx.strokeStyle=SC;
    ctx.beginPath(); ctx.arc(mx,my,11,0,7); ctx.stroke(); ctx.setLineDash([]);
    ctx.font='13px "DejaVu Sans",sans-serif'; ctx.textAlign='center'; ctx.textBaseline='middle';
    if(SPARK.none){ ctx.fillStyle=SC; ctx.fillText('∅', mx, my+0.5); } else ctx.fillText('💡', mx, my+0.5);
    ctx.font='italic 12px "DejaVu Sans",sans-serif'; ctx.textBaseline='top';
    const _ti=SPARK.title||'spark', tt=(SPARK.none?'∅ ':'✦ ')+(_ti.length>30?_ti.slice(0,28)+'…':_ti), tw=ctx.measureText(tt).width;
    ctx.fillStyle='rgba(40,6,36,0.8)'; ctx.fillRect(mx-tw/2-5,my+15,tw+10,17);
    ctx.fillStyle='#ffb3f3'; ctx.fillText(tt, mx, my+17);
    ctx.restore();
  }
  if(pendingA){ const [px,py]=toScreen(pendingA), pr=R(pendingA)*Math.min(scale,1.3); ctx.save();
    ctx.setLineDash([4,4]); ctx.strokeStyle='#ff5cf0'; ctx.lineWidth=2;
    ctx.beginPath(); ctx.arc(px,py,pr+7,0,7); ctx.stroke(); ctx.setLineDash([]);
    ctx.font='italic 11px "DejaVu Sans",sans-serif'; ctx.textAlign='center'; ctx.textBaseline='bottom'; ctx.fillStyle='#ff9cf0';
    ctx.fillText('shift-click a 2nd star to bridge', px, py-pr-9); ctx.restore(); }
}
let running=false, idle=0;
function frame(){
  tick();
  idle = (alpha>0.002 || dragNode || panStart) ? 0 : idle+1;
  draw();
  if(idle>45){ running=false; return; }   // settle, then sleep ~0.75s after last activity
  requestAnimationFrame(frame);
}
function wake(reheat){ if(reheat) alpha=Math.max(alpha,reheat); idle=0; if(!running){ running=true; requestAnimationFrame(frame); } }

// ---- markdown (minimal) ----
function esc(s){ return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
function inline(s){
  s = esc(s);
  s = s.replace(/\[\[([a-z0-9_-]+)\]\]/g, (m,id)=>{ const r=resolve(id); return r?`<a class="wl" data-id="${r}">${id}</a>`:`[[${id}]]`; });
  s = s.replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
  s = s.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
  s = s.replace(/`([^`]+)`/g, '<code>$1</code>');
  return s;
}
function renderNote(txt){
  let body = txt.replace(/^---[\s\S]*?---\s*/, '');
  const lines = body.split('\n'); let html='', inUl=false, i=0;
  const closeUl=()=>{ if(inUl){ html+='</ul>'; inUl=false; } };
  const isRow = s => /^\s*\|.*\|\s*$/.test(s);
  const cells = s => s.trim().replace(/^\||\|$/g,'').split('|').map(c=>c.trim());
  while(i<lines.length){
    const line=lines[i].trimEnd();
    // github-style table: header row + |---|---| separator + body rows
    if(isRow(line) && i+1<lines.length && /-/.test(lines[i+1]) && /^\s*\|?[\s:|-]+\|?\s*$/.test(lines[i+1])){
      closeUl();
      const head=cells(line); i+=2; const rows=[];
      while(i<lines.length && isRow(lines[i].trimEnd())){ rows.push(cells(lines[i].trimEnd())); i++; }
      html+='<table class="md"><thead><tr>'+head.map(c=>'<th>'+inline(c)+'</th>').join('')+'</tr></thead><tbody>'
        +rows.map(r=>'<tr>'+r.map(c=>'<td>'+inline(c)+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
      continue;
    }
    if(/^###\s+/.test(line)){ closeUl(); html+='<h4>'+inline(line.replace(/^###\s+/,''))+'</h4>'; }
    else if(/^##\s+/.test(line)){ closeUl(); html+='<h3>'+inline(line.replace(/^##\s+/,''))+'</h3>'; }
    else if(/^#\s+/.test(line)){ closeUl(); html+='<h3>'+inline(line.replace(/^#\s+/,''))+'</h3>'; }
    else if(/^\s*[-*]\s+/.test(line)){ if(!inUl){ html+='<ul>'; inUl=true; } html+='<li>'+inline(line.replace(/^\s*[-*]\s+/,''))+'</li>'; }
    else if(line===''){ closeUl(); }
    else { closeUl(); html+='<p>'+inline(line)+'</p>'; }
    i++;
  }
  closeUl(); return html;
}
function openPanel(n){
  selected=n; wake(0.35);
  document.getElementById('p-name').textContent=n.name;
  const tag=document.getElementById('p-tag');
  tag.textContent=n.type; tag.style.background=COL[n.type]; tag.style.color='#0a0c16';
  const from = n.store==='codex' ? 'Codex session summary' : n.store==='shared' ? 'shared agent memory'
    : (n.scope && n.scope!=='home' ? 'Claude · '+n.scope.replace(/^Projects-/,'') : '');
  document.getElementById('p-deg').textContent=n.deg+(n.deg===1?' link':' links')+((n.outdeg||n.indeg)?` · ${n.outdeg}→ ${n.indeg}←`:'')+(from?' · '+from:'');
  document.getElementById('p-body').innerHTML=renderNote(n.text);
  const nb=document.getElementById('p-nbr'); const ns=[...adj.get(n.id)].filter(id=>!simAdj.get(n.id).has(id)), sims=[...simAdj.get(n.id)];
  nb.innerHTML = (ns.length ? '<b>connected to</b><br>'+ns.map(id=>{ const o=outAdj.get(n.id).has(id), i=inAdj.get(n.id).has(id), ar=o&&i?'↔':o?'→':'←'; return `<a data-id="${id}"><span style="color:#7fb0ff">${ar}</span> ${esc(byId.get(id).label)}</a>`; }).join('') : '<b>no links yet</b>')
    + (sims.length ? '<br><br><b>similar content</b> <span style="color:#8a92ad;font-size:12px">(inferred, not a link)</span><br>'+sims.map(id=>`<a data-id="${id}"><span style="color:#a6e36a">≈</span> ${esc(byId.get(id).label)}</a>`).join('') : '');
  panel.scrollTop=0;
  panel.classList.add('open');
  panel.querySelectorAll('a[data-id]').forEach(a=>a.onclick=()=>jumpTo(a.dataset.id));
}
function jumpTo(id){ const n=byId.get(id); if(!n) return; openPanel(n);
  // ease camera toward node
  const [tx2,ty2]=[W/2-n.x*scale, H/2-n.y*scale]; animateCam(tx2,ty2); }
let camAnim=null;
function animateCam(nx,ny){ if(camAnim) cancelAnimationFrame(camAnim);
  const sx=tx,sy=ty,t0=performance.now(); wake();
  (function step(t){ const k=Math.min(1,(t-t0)/350), e=1-Math.pow(1-k,3);
    tx=sx+(nx-sx)*e; ty=sy+(ny-sy)*e; wake(); if(k<1) camAnim=requestAnimationFrame(step); else camAnim=null; })(t0);
}
function closePanel(){ selected=null; document.getElementById('panel').classList.remove('open'); wake(); }
function openSpark(){
  if(!SPARK) return;
  selected=SPARK; wake(0.2);
  document.getElementById('p-name').textContent=(SPARK.none?'∅ ':'💡 ')+(SPARK.title||'spark');
  const tag=document.getElementById('p-tag'); tag.textContent='spark'; tag.style.background='#ff5cf0'; tag.style.color='#1a0617';
  document.getElementById('p-deg').textContent = SPARK.pending?'…' : (SPARK.rating&&SPARK.rating!=='?'?('insight '+SPARK.rating+'/5'):(SPARK.live?'live':'unrated'));
  let body=SPARK.none?'':'<p style="color:#ffb3f3;border:1px solid #5a2150;background:#2a0626;border-radius:8px;padding:8px 11px;font-size:12.5px">✦ Speculative bridge — a provocation, <b>not</b> a saved link. It never touches your real graph unless you choose to write it.</p>';
  if(SPARK.pending){
    body+='<p style="color:#ffb3f3">⋯ '+esc(modelLabel(SPARK.model))+' is reflecting on this bridge — '+(String(SPARK.model).startsWith('cloud:')?'up to 2 minutes':'20–60s')+'.</p>';
  } else if(SPARK.none){
    body+='<p>'+esc(modelLabel(SPARK.model))+' found <b>no real bridge</b> between these two. That is a useful answer: they don\'t genuinely meet.</p>'
      +(SPARK.reason?'<p style="color:#cdd3ea;font-size:13px;border-left:2px solid #8a92ad;padding-left:9px;margin:10px 0"><b style="color:#a9b0c8">why not</b><br>'+esc(SPARK.reason)+'</p>':'')
      +(SPARK.trace?'<details style="margin:8px 0"><summary style="cursor:pointer;color:#a9b0c8;font-size:12px">full reasoning trace</summary><div style="color:#9aa2bd;font-size:11.5px;border-left:2px solid #3a4055;padding-left:9px;margin-top:6px">'+esc(SPARK.trace)+'</div></details>':'')
      +'<p><button id="deepen-btn" style="background:#3a1036;color:#ffb3f3;border:1px solid #5a2150;border-radius:7px;padding:6px 12px;cursor:pointer;font-size:12px">↻ ask again with the selected model</button></p>';
  } else if(SPARK.error){
    body+='<p style="color:#ff9b9b">'+esc(SPARK.idea||'Reflection failed.')+'</p>';
  } else {
    body+='<p>'+inline(SPARK.idea||'')+'</p>'
      +(SPARK.why?'<p style="color:#cdd3ea;font-size:13px;border-left:2px solid #ff5cf0;padding-left:9px;margin:10px 0"><b style="color:#c98fc0">why it bridges</b><br>'+esc(SPARK.why)+'</p>':'')
      +(SPARK.trace?'<details style="margin:8px 0"><summary style="cursor:pointer;color:#c98fc0;font-size:12px">full reasoning trace — may hide other bridges</summary><div style="color:#9aa2bd;font-size:11.5px;border-left:2px solid #5a2150;padding-left:9px;margin-top:6px">'+esc(SPARK.trace)+'</div></details>':'')
      +'<p style="color:#8a92ad;font-size:12px">'+(SPARK.dist&&SPARK.dist!=='—'?'distance '+SPARK.dist+' · ':'')+(SPARK.live?'reflected live':'synthesized')+' by '+esc(modelLabel(SPARK.model))+'</p>'
      +'<p><button id="deepen-btn" style="background:#3a1036;color:#ffb3f3;border:1px solid #5a2150;border-radius:7px;padding:6px 12px;cursor:pointer;font-size:12px">↻ deepen this bridge</button> <button id="save-btn" style="background:#2a0626;color:#ffb3f3;border:1px solid #5a2150;border-radius:7px;padding:6px 12px;cursor:pointer;font-size:12px">☆ save</button> <button id="quorum-btn" style="background:#08161f;color:#7fd1ff;border:1px solid #244a6e;border-radius:7px;padding:6px 12px;cursor:pointer;font-size:12px">⚖ send to quorum</button></p>';
  }
  if(SPARK.a&&SPARK.b&&!SPARK.pending&&!SPARK.none&&!SPARK.error) body+=verdictBlock(sparkSig(SPARK));
  document.getElementById('p-body').innerHTML=body;
  const ns=(SPARK.a&&SPARK.b)?[SPARK.a,SPARK.b]:[];
  document.getElementById('p-nbr').innerHTML=ns.length?'<b>bridges</b><br>'+ns.map(n=>`<a data-id="${n.id}">${n.label}</a>`).join(''):'';
  panel.scrollTop=0; panel.classList.add('open');
  panel.querySelectorAll('a[data-id]').forEach(a=>a.onclick=()=>jumpTo(a.dataset.id));
  const db=document.getElementById('deepen-btn'); if(db) db.onclick=()=>reflectBridge(SPARK.a, SPARK.b, true);
  const sv=document.getElementById('save-btn'); if(sv){ sv.textContent=isSaved(SPARK)?'★ saved · watch later':'☆ save to watch later'; sv.onclick=()=>toggleSave(SPARK); }
  const qb=document.getElementById('quorum-btn'); if(qb){ const sig=sparkSig(SPARK); qb.textContent=VERDICTS[sig]?'⚖ re-send to quorum':(QUEUED.has(sig)?'⚖ queued for quorum':'⚖ send to quorum'); qb.onclick=()=>sendToQuorum(SPARK, openSpark); }
}

// ---- "watch later" shelf: saved sparks persist in localStorage (per origin, survives rebuilds) ----
const SK='memgraph_sparks_v1';
function loadSaved(){ try{ return JSON.parse(localStorage.getItem(SK)||'[]'); }catch(e){ return []; } }
function persistSaved(a){ try{ localStorage.setItem(SK, JSON.stringify(a)); }catch(e){} const b=document.getElementById('saved-btn'); if(b) b.textContent='★ '+loadSaved().length;
  try{ fetch('/api/shelf',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(a)}).catch(()=>{}); }catch(e){} }   // mirror to disk (memgraph_server) for the quorum pipeline; harmless under file://

// ---- shelf → quorum: enqueue sparks, render the in-session synthesized verdicts ----
let VERDICTS={}, QUEUED=new Set();
(function loadVerdicts(){ try{ fetch('/api/verdicts').then(r=>r.json()).then(v=>{ VERDICTS=v||{}; if(selected===SPARK&&SPARK) openSpark(); }).catch(()=>{}); }catch(e){} })();
function sendToQuorum(s, after){
  if(!s||!s.a||!s.b) return;
  const sig=sparkSig(s);
  const done=()=>{ QUEUED.add(sig); if(after) after(); };
  try{ fetch('/api/queue',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({sig, title:s.title, idea:s.idea, a:(s.a.id||s.a), b:(s.b.id||s.b)})}).then(done, done); }
  catch(e){ done(); }
}
function verdictBlock(sig){
  const v=VERDICTS[sig]; if(!v) return '';
  return '<div style="margin-top:14px;border:1px solid #244a6e;background:#08161f;border-radius:8px;padding:10px 12px">'
    +'<div style="color:#7fd1ff;font-weight:600;font-size:13px">⚖ Quorum verdict</div>'
    +'<div style="color:#8a92ad;font-size:11px;margin:2px 0 6px">'+esc(v.models||'frontier quorum')+(v.ts?' · '+new Date(v.ts).toLocaleDateString():'')+'</div>'
    +'<div class="note" style="font-size:12.5px">'+renderNote('\n'+(v.synthesis||''))+'</div></div>';
}
function sparkSig(s){ const ai=(s.a&&s.a.id)||s.a, bi=(s.b&&s.b.id)||s.b; return [ai,bi].sort().join('|')+'|'+(s.title||''); }
function isSaved(s){ const sig=sparkSig(s); return loadSaved().some(x=>x.sig===sig); }
function toggleSave(s){
  if(!s||s.pending||s.none||s.error||!s.a||!s.b) return;
  const sig=sparkSig(s), a=loadSaved(), i=a.findIndex(x=>x.sig===sig);
  if(i>=0) a.splice(i,1);
  else a.unshift({sig, title:s.title, idea:s.idea, why:s.why, trace:s.trace, rating:s.rating, model:s.model, a:s.a.id, b:s.b.id, ts:Date.now()});
  persistSaved(a); openSpark();
}
function viewSaved(item){
  const a=byId.get(item.a), b=byId.get(item.b); if(!a||!b) return;
  SPARK={a,b,title:item.title,idea:item.idea,why:item.why,trace:item.trace,rating:item.rating,model:item.model,dist:'—',saved:true,sx:0,sy:0};
  openSpark(); animateCam(W/2-(a.x+b.x)/2*scale, H/2-(a.y+b.y)/2*scale); wake();
}
function openSavedList(){
  selected=null; const arr=loadSaved();
  document.getElementById('p-name').textContent='★ Saved sparks';
  const tag=document.getElementById('p-tag'); tag.textContent='watch later'; tag.style.background='#ff5cf0'; tag.style.color='#1a0617';
  document.getElementById('p-deg').textContent=arr.length+' saved';
  document.getElementById('p-body').innerHTML = arr.length ? arr.map((it,ix)=>{
    const ok=byId.get(it.a)&&byId.get(it.b);
    const q = VERDICTS[it.sig] ? '<span style="color:#7fd1ff;font-size:12px">⚖ verdict ready</span>'
            : (QUEUED.has(it.sig) ? '<span style="color:#8a92ad;font-size:12px">⚖ queued</span>'
            : '<a data-quorum="'+ix+'" style="color:#7fd1ff;cursor:pointer;font-size:12px">⚖ to quorum</a>');
    return '<div style="border-bottom:1px solid #1d2540;padding:8px 0"><div style="color:#ffb3f3">💡 '+esc(it.title||'')+(it.rating&&it.rating!=='?'?' <span style="color:#8a92ad">'+it.rating+'/5</span>':'')+'</div>'
      +'<div style="font-size:12px;color:#c2c9e0;margin:3px 0">'+esc(it.idea||'')+'</div>'
      +(ok?'<a data-view="'+ix+'" style="color:#7fb0ff;cursor:pointer;font-size:12px">view ↗</a>':'<span style="color:#8a92ad;font-size:12px">(a bridged memory is gone)</span>')
      +' · '+q
      +' · <a data-unsave="'+ix+'" style="color:#ff9b9b;cursor:pointer;font-size:12px">remove ✕</a></div>';
  }).join('') : '<p style="color:#8a92ad">No saved sparks yet. Open a spark and hit “☆ save to watch later”.</p>';
  document.getElementById('p-nbr').innerHTML='';
  panel.scrollTop=0; panel.classList.add('open');
  panel.querySelectorAll('a[data-view]').forEach(el=>el.onclick=()=>viewSaved(loadSaved()[+el.dataset.view]));
  panel.querySelectorAll('a[data-quorum]').forEach(el=>el.onclick=()=>sendToQuorum(loadSaved()[+el.dataset.quorum], openSavedList));
  panel.querySelectorAll('a[data-unsave]').forEach(el=>el.onclick=()=>{ const arr2=loadSaved(); arr2.splice(+el.dataset.unsave,1); persistSaved(arr2); openSavedList(); });
}

// ---- structural gaps: the holes worth bridging (static analysis; reflecting needs Ollama) ----
function openGapsList(){
  selected=null;
  document.getElementById('p-name').textContent='⌗ Structural gaps';
  const tag=document.getElementById('p-tag'); tag.textContent='analysis'; tag.style.background='#54e0dc'; tag.style.color='#06201f';
  document.getElementById('p-deg').textContent = HEALTH.state ? (HEALTH.state+' · Q='+HEALTH.Q) : '';
  let body='<p style="color:#9fe;border:1px solid #1f4a48;background:#08201f;border-radius:8px;padding:8px 11px;font-size:12.5px">'
    +'The biggest holes in your graph — distant, comparably-sized clusters with few links between them (Burt’s structural holes). '
    +'Reflecting on one is a <b>provocation</b>, never a saved link.</p>';
  body += GAPS.length ? GAPS.map((g,ix)=>{
    const a=byId.get(g.a), b=byId.get(g.b);
    return '<div style="border-bottom:1px solid #1d2540;padding:9px 0">'
      +'<div style="font-size:12.5px;color:#c2c9e0"><b style="color:#9fe">'+esc(a.label)+'</b> &nbsp;⇄&nbsp; <b style="color:#9fe">'+esc(b.label)+'</b></div>'
      +'<div style="color:#8a92ad;font-size:11.5px;margin:3px 0">distance '+g.dist+' · '+g.inter+' links between · clusters '+g.sizes[0]+'/'+g.sizes[1]+' · score '+g.score+'</div>'
      +'<a data-gap="'+ix+'" style="color:#7fb0ff;cursor:pointer;font-size:12px">reflect on this bridge ↗</a></div>';
  }).join('') : '<p style="color:#8a92ad">No sizeable gaps — the graph is well-connected.</p>';
  document.getElementById('p-body').innerHTML=body;
  document.getElementById('p-nbr').innerHTML='';
  panel.scrollTop=0; panel.classList.add('open');
  panel.querySelectorAll('a[data-gap]').forEach(el=>el.onclick=()=>{
    const g=GAPS[+el.dataset.gap], a=byId.get(g.a), b=byId.get(g.b);
    if(a&&b){ animateCam(W/2-(a.x+b.x)/2*scale, H/2-(a.y+b.y)/2*scale); reflectBridge(a,b,false); }
  });
}

// ---- live reflection: the server builds the prompt from the two note ids and asks the chosen model
// (local Ollama, or a frontier CLI: Codex / DeepSeek). Needs the http origin from /memory-graph.
const MODEL_KEY='memgraph_model_v1';
const _bm=(DATA.spark&&DATA.spark.model)||'gemma4:latest';
let MODELS=[], MODEL=localStorage.getItem(MODEL_KEY) || (/^(cloud|ollama):/.test(_bm)?_bm:'ollama:'+_bm);
function modelLabel(id){
  if(!id) return 'the model';
  const m=MODELS.find(x=>x.id===id) || MODELS.find(x=>x.id==='ollama:'+id);
  if(m) return m.label.replace(/^☁ /,'');
  return String(id).replace(/^ollama:/,'');
}
(function loadModels(){
  const sel=document.getElementById('model-sel');
  fetch('/api/models').then(r=>r.ok?r.json():Promise.reject(r.status)).then(list=>{
    MODELS=list||[];
    if(!MODELS.some(m=>m.id===MODEL) && MODELS.length) MODEL=(MODELS.find(m=>m.id==='ollama:gemma4:latest')||MODELS[0]).id;
    const opt=m=>'<option value="'+esc(m.id)+'" title="'+esc(m.note||'')+'"'+(m.id===MODEL?' selected':'')+'>'+esc(m.label)+'</option>';
    sel.innerHTML='<optgroup label="local (Ollama)">'+MODELS.filter(m=>m.local).map(opt).join('')+'</optgroup>'
      +'<optgroup label="frontier (cloud)">'+MODELS.filter(m=>!m.local).map(opt).join('')+'</optgroup>';
    const warn=()=>{ const m=MODELS.find(x=>x.id===MODEL); sel.title=m&&m.note?('⚠ '+m.note):'model for shift-click reflection and ↻ deepen';
      sel.style.borderColor=m&&!m.local?'#7fd1ff':''; };
    sel.onchange=()=>{ MODEL=sel.value; localStorage.setItem(MODEL_KEY, MODEL); warn(); }; warn();
  }).catch(()=>{ sel.innerHTML='<option>open via /memory-graph to pick a model</option>'; sel.disabled=true; });
})();
let pendingA=null, reflecting=false;
function bridgeSelect(n){
  if(pendingA && pendingA!==n){ const a=pendingA; pendingA=null; reflectBridge(a, n, false); }
  else { pendingA=n; wake(); }
}
async function reflectBridge(a,b,deepen){
  if(reflecting||!a||!b) return;
  reflecting=true; pendingA=null;
  const model=MODEL;
  SPARK={a,b,title:deepen?'deepening…':'reflecting…',pending:true,live:true,model,dist:'—',sx:0,sy:0};
  openSpark(); wake();
  try{
    const res=await fetch('/api/reflect',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({a:a.id,b:b.id,model,deepen:!!deepen})});
    const j=await res.json();
    if(!res.ok || j.error) throw new Error(j.error||('HTTP '+res.status));
    SPARK=j.none
      ? {a,b,none:true,title:'no real bridge',reason:j.reason,trace:j.trace,live:true,model,dist:'—',sx:0,sy:0}
      : {a,b,live:true,model,dist:'—',sx:0,sy:0,title:j.title,idea:j.idea,why:j.why,rating:j.rating,trace:j.trace};
  }catch(err){
    SPARK={a,b,error:true,live:true,model,dist:'—',sx:0,sy:0,title:'reflection failed',
      idea:'Could not get an answer from '+modelLabel(model)+' ('+String(err.message||err).slice(0,140)+'). Is the page open via /memory-graph (http, not file://), and is the model reachable?'};
  }
  reflecting=false;
  openSpark(); wake();
}

// ---- interaction ----
const panel=document.getElementById('panel');
function pick(sx,sy){ const [wx,wy]=toWorld(sx,sy); let hit=null,hd=1e9;
  for(const n of nodes){ if(!visible(n)) continue; const dx=n.x-wx,dy=n.y-wy,d=Math.hypot(dx,dy);
    if(d< (R(n)+6)/scale && d<hd){ hd=d; hit=n; } } return hit; }
function pickSpark(sx,sy){ return SPARK && Math.hypot(sx-SPARK.sx, sy-SPARK.sy) < 16; }
let dragNode=null, dragging=false, panStart=null, moved=false, sparkDown=false;
cv.addEventListener('mousedown', e=>{ const n=pick(e.clientX,e.clientY); moved=false; sparkDown=false;
  if(n){ dragNode=n; n.fx=n.x; n.fy=n.y; alpha=Math.max(alpha,0.5); }
  else if(pickSpark(e.clientX,e.clientY)){ sparkDown=true; }
  else { panStart=[e.clientX-tx, e.clientY-ty]; cv.classList.add('grabbing'); } wake(); });
window.addEventListener('mousemove', e=>{
  if(dragNode){ const [wx,wy]=toWorld(e.clientX,e.clientY); dragNode.fx=wx; dragNode.fy=wy; moved=true; wake(0.4); return; }
  if(panStart){ tx=e.clientX-panStart[0]; ty=e.clientY-panStart[1]; moved=true; wake(); return; }
  let n=pick(e.clientX,e.clientY); if(!n && pickSpark(e.clientX,e.clientY)) n=SPARK; if(n!==hover){ hover=n; cv.style.cursor=n?'pointer':'grab'; wake(); }
});
window.addEventListener('mouseup', e=>{
  if(dragNode){ dragNode.fx=null; dragNode.fy=null; if(!moved){ e.shiftKey ? bridgeSelect(dragNode) : openPanel(dragNode); } dragNode=null; wake(0.2); }
  else if(sparkDown){ if(!moved) openSpark(); sparkDown=false; }
  else if(panStart){ if(!moved){ closePanel(); } panStart=null; cv.classList.remove('grabbing'); }
});
cv.addEventListener('wheel', e=>{ e.preventDefault();
  const f=Math.exp(-e.deltaY*0.0014); const [wx,wy]=toWorld(e.clientX,e.clientY);
  scale=Math.max(0.15,Math.min(6,scale*f)); tx=e.clientX-wx*scale; ty=e.clientY-wy*scale; wake();
}, {passive:false});
panel.querySelector('.close').onclick=closePanel;

document.getElementById('search').addEventListener('input', e=>{ query=e.target.value.trim().toLowerCase(); wake(); });
document.getElementById('labelseg').addEventListener('click', e=>{ if(e.target.dataset.m){
  labelMode=e.target.dataset.m; [...e.currentTarget.children].forEach(b=>b.classList.toggle('on', b.dataset.m===labelMode)); wake(); } });

// type filters
const fbox=document.getElementById('filters');
const counts={}; nodes.forEach(n=>counts[n.type]=(counts[n.type]||0)+1);
for(const t of ['project','feedback','reference','user','codex','shared']){
  if(!counts[t]) continue;
  const c=document.createElement('div'); c.className='chip'; c.dataset.t=t;
  c.innerHTML=`<span class="dot" style="background:${COL[t]}"></span>${t} ${counts[t]}`;
  c.onclick=()=>{ typeOn[t]=!typeOn[t]; c.classList.toggle('off',!typeOn[t]); wake(); };
  fbox.appendChild(c);
}
const _real = edges.filter(e=>!e.sim).length, _inf = edges.length-_real;
document.getElementById('sub').textContent = `${nodes.length} memories · ${_real} links`
  + (_inf ? ` + ${_inf} inferred` : '')
  + (DATA.source==='all' ? ' · Claude Code + Codex + shared' : ' · Claude Code')
  + (HEALTH.state ? ` · ${HEALTH.state} (Q=${HEALTH.Q})` : '') + ` · force-directed by cross-reference`;
document.getElementById('saved-btn').onclick=openSavedList; document.getElementById('saved-btn').textContent='★ '+loadSaved().length;
document.getElementById('gaps-btn').onclick=openGapsList;

// ---- resize / boot ----
function resize(){ W=window.innerWidth; H=window.innerHeight; DPR=Math.min(window.devicePixelRatio||1,2);
  cv.width=W*DPR; cv.height=H*DPR; cv.style.width=W+'px'; cv.style.height=H+'px'; }
window.addEventListener('resize', ()=>{ resize(); wake(); });
resize(); fit(); wake();
window.addEventListener('keydown', e=>{ if(e.key==='Escape') closePanel(); if(e.key==='f'||e.key==='F'){ fit(); wake(); } });
</script>
</body>
</html>'''

import html as _html
# MEMORY_GRAPH_TITLE names the graph, e.g. "Ada's Memory".
_title = _html.escape(os.environ.get("MEMORY_GRAPH_TITLE", "Agent memory"))
html = TEMPLATE.replace("__TITLE__", _title).replace("__DATA__", payload)
open(OUT, "w", encoding="utf-8").write(html)
# Orphans that matter: Claude notes without [[links]] (other stores never link).
orphans = sorted(n["id"] for n in data["nodes"] if n["deg"] == 0 and n["store"] == "claude")
_placed = {x for e in _sim for x in e}
_adrift = sorted(n["id"] for n in data["nodes"] if n["deg"] == 0 and n["id"] not in _placed)
hubs = sorted(data["nodes"], key=lambda n: n["deg"], reverse=True)[:3]
print("WROTE", OUT)
_stores = {}
for _n in nodes.values():
    _stores[_n["store"]] = _stores.get(_n["store"], 0) + 1
print("source", SOURCE, "·", " · ".join(f"{k} {v}" for k, v in sorted(_stores.items())))
print("nodes", len(data["nodes"]), "· links", len(edge_set), "· inferred", len(_sim),
      "· communities", _health.get("communities", len(_comms)), "(linked notes only)")
print("hubs", [(h["id"], h["deg"]) for h in hubs])
print("orphans", len(orphans), ("→ " + ", ".join(orphans)) if orphans else "(none — graph fully connected)")
if _adrift:
    print("adrift", len(_adrift), "(no link and no similar note) →", ", ".join(_adrift[:6]) + (" …" if len(_adrift) > 6 else ""))
print(f'health: {_health["state"]} (Q={_health["Q"]}, {_health["sizeable"]}/{_health["communities"]} sizeable clusters, '
      f'largest {int(_health["largest_frac"]*100)}%)')
_topbw = sorted(_bw, key=_bw.get, reverse=True)[:3]
print("bridge nodes:", ", ".join(f"{k} ({_bw[k]:.2f})" for k in _topbw))
if _gaps:
    g0 = _gaps[0]
    print(f'top gap: {nodes[g0["a"]]["name"]}  ⇄  {nodes[g0["b"]]["name"]}  '
          f'(dist {g0["dist"]}, {g0["inter"]} edges between, sizes {g0["sizes"]}, score {g0["score"]})')
if spark and spark.get("title"):
    print(f'spark ✦ [{spark["rating"]}/5] "{spark["title"]}" — {spark["idea"]}')
    if spark.get("why"): print(f'      why: {spark["why"]}')
    print(f'      bridges  {nodes[spark["a"]]["name"]}  ⇢  {nodes[spark["b"]]["name"]}  (dist {spark["dist"]}, {spark["model"]})')
elif spark and spark.get("none"):
    print(f'spark ∅ no real bridge between {nodes[spark["a"]]["name"]} and {nodes[spark["b"]]["name"]} ({spark["model"]})'
          + (f' — {spark["reason"]}' if spark.get("reason") else ""))
elif spark and spark.get("error"):
    print("spark skipped —", spark["error"])
else:
    print("spark skipped (Ollama unreachable, or MEMORY_GRAPH_NO_SPARK set)")
