---
name: memory-graph
description: Regenerate and open the interactive memory constellation — a force-directed graph of the consolidated agent memory (Claude Code projects + Codex summaries + shared notes, via agent-memory-bridge) where each star is a memory, edges are [[wikilinks]], and clicking a star reads the note. Use when the user runs /memory-graph, or asks to see / refresh / visualize their memory graph or knowledge constellation.
---

# Memory constellation

Builds a self-contained interactive HTML app from the **consolidated memory store** and opens it. It ships inside agent-memory-bridge (`memory-graph/` in the repo; installed as `~/.claude/skills/memory-graph` by `scripts/install_symlinks.sh`) and reads the bridge's federated view (`core.build_catalog()`, run in the checkout's `.venv`, the `uv tool` install, or `MEMORY_GRAPH_BRIDGE_PYTHON`): the home Claude Code memory (bare ids, as before), every other Claude Code project memory (`claude:<project>/<slug>`), Codex session summaries (`codex:rollout/<slug>`, blue) and the neutral shared notes (`neutral:<slug>`, green). Codex's aggregate files (`MEMORY.md`, `memory_summary.md`, `raw_memories.md`) are skipped because the session summaries already hold that content. Notes from other stores have no `[[links]]`, so each unlinked note gets up to 2 **inferred** links to its most similar notes (TF-IDF ≥ 0.08). These are drawn dashed, listed as "similar content" in the panel, and only shape the layout: health, bridges and gaps use real links alone. `MEMORY_GRAPH_SOURCE=claude` restores the old Claude-only graph. If the bridge is missing, the build falls back to it automatically. The MCP tools and the write hook see the same consolidated graph. Personal-finance notes (ids matching `MEMORY_GRAPH_CLOUD_EXCLUDE`, default: bank ledger / statements), in any store, are never sent to a cloud model. `MEMORY_GRAPH_TITLE` names the page (default "Agent memory"). The app is dependency-free and runs offline: canvas force-graph that settles to rest and idle-pauses, hover/select neighbour highlighting, greedy label collision-skip, click-a-star → side panel rendering the note's markdown (incl. tables) with clickable `[[wikilinks]]` for star-to-star navigation, **directed edges** (source→sink gradient, arrowheads on the focused node, in/out counts in the panel), search, and type filters.

It also runs **InfraNodus-grade structural analysis** (all in `memgraph_core.py`, see Architecture below): a **discourse-health** read in the subtitle (focused / diversified / dispersed / biased + modularity Q), **bridge nodes** ringed by betweenness centrality (the keystones whose removal fragments the graph), and a **⌗ gaps panel** listing the ranked structural holes — the most distant, comparably-sized, sparsely-linked cluster pairs (Burt's structural holes). The build-time spark now targets the top-ranked gap (not just the most-distant pair), and each gap in the panel has a "reflect on this bridge ↗" link that fires the live LLM reflection on that exact hole.

It also draws one **exploratory spark** — a 💡 magenta ghost node bridging the two most *distant* clusters, synthesized by the local LLM. The panel shows the idea, the one-line synthesis ("why it bridges"), and a collapsible full reasoning trace. It is a *provocation to think with*, never a stored link: never written to a memory file or the real edge set.

The user can also **shift-click any two stars** to make the model reflect *live* on that specific bridge (and "↻ deepen" any spark for a sharper take). The **model dropdown** picks who answers: any installed Ollama model (≥2B, tagged slow / very slow) or a **frontier model** (☁ Codex via the ChatGPT subscription, ☁ DeepSeek V4 Pro, paid). The choice persists in the browser. Live reflection goes through `memgraph_server.py` (`POST /api/reflect`), which builds the prompt from the two note ids itself.

**"No real bridge" is a first-class answer** (`VERDICT: NONE` + one-line reason, drawn as a grey ∅). Small local models (gemma4:latest) still tend to invent keyword bridges; Codex reliably says NONE for unrelated pairs and finds specific bridges for related ones. One prompt (`BRIDGE_PROMPT` in `memgraph_core.py`) serves the build-time spark and live reflection.

## Steps

1. **Regenerate** (always rebuild so it reflects the latest memory):
   ```bash
   python3 ~/.claude/skills/memory-graph/build_memory_graph.py
   ```
   It writes `~/memory_graph.html` and prints `nodes · edges · communities`, the top 3 `hubs`, the `orphans` count, and the `spark ✦` line (or why it was skipped). The spark (Codex by default) takes ~10–20 s; the local fallback ~30–50 s.

2. **Serve & open.** The live shift-click reflection (and the shelf→quorum sync) need an http origin, so serve via `memgraph_server.py` and open *that* URL. The `/api/verdicts` probe detects *this* server specifically (a plain `http.server` won't answer it), so a stale plain server gets replaced:
   ```bash
   curl -s -o /dev/null -m 2 http://127.0.0.1:8731/api/verdicts || {
     PID=$(ss -ltnp 2>/dev/null | grep ':8731' | grep -oP 'pid=\K[0-9]+' | head -1); [ -n "$PID" ] && kill "$PID" && sleep 1
     nohup python3 ~/.claude/skills/memory-graph/memgraph_server.py 8731 >/tmp/memgraph_server.log 2>&1 &
   }
   sleep 1; xdg-open http://127.0.0.1:8731/memory_graph.html
   ```
   If there's no display / `xdg-open` fails, tell the user the URL. The graph + build-time spark also work by opening `~/memory_graph.html` directly via `file://`, but the *live* reflection and the shelf→quorum sync only work over the http server.

3. **Report** the builder's one-line stats: node/edge count, top hubs, and the spark (its title + rating, if one was generated). **If `orphans > 0`, flag it** — those memories have no `[[wikilinks]]` and are invisible to the graph's structure. Offer to stitch honest `**Related:**` links and re-run.

## Architecture — one core, three consumers
`memgraph_core.py` is the shared analysis foundation (parse + graph + TF-IDF/communities + betweenness/gaps/health/neighbors/near-duplicates + the Ollama `suggest_bridge`). Three consumers sit on it:
- **`build_memory_graph.py`** — the viz. Feeds its OWN parsed graph to core's pure fns (no double-parse drift). Run it as a CLI for a one-shot report: `python3 memgraph_core.py` prints health, bridges, ranked gaps, near-dups as JSON.
- **`memgraph_mcp.py`** — a zero-dep stdio MCP server (no `mcp` pip pkg; newline-delimited JSON-RPC). Tools: `memory_overview / memory_health / memory_betweenness / memory_gaps / memory_neighbors / memory_search / memory_get / suggest_bridge`. Registered at user scope as `memgraph` (`claude mcp add memgraph --scope user -- python3 …/memgraph_mcp.py`), so Claude Code sessions and other agents (Pi, Codex, a quorum) can query the memory's structure as tools. Remove with `claude mcp remove memgraph`.
- **`memgraph_server.py`** — the local server (replaces `python -m http.server`): serves the HTML over http AND backs the shelf→quorum pipeline with `POST /api/shelf` (persist the watch-later shelf to the state dir), `POST /api/queue` (the viz's "⚖ send to quorum" button enqueues a spark), and `GET /api/verdicts` (serve synthesized verdicts back to the viz).
- **`memgraph_hook.py`** — a `PostToolUse` hook (matcher `Write|Edit`) wired in `~/.claude/settings.json`. After any write, if the file is an auto-memory note it flags (to the agent, via `additionalContext`) an **orphan** (with nearest-by-content link suggestions), a **near-duplicate** that isn't linked, or a positive **bridge**. Fast-bails (~40ms, no heavy import) on every non-memory edit; silent on a healthy write. Disable by removing the `PostToolUse` block from settings.json.

## Shelf → quorum pipeline (deepen a local spark with frontier models)
The local gemma spark is breadth (free, every build); a **frontier quorum** (Gemini · Codex/GPT · DeepSeek, via the `quorum` skill) is the on-demand depth escalation, fed from the watch-later shelf. It is **agent-mediated by design** — the quorum skill forbids voting, requires the synthesizer (Claude) to write the synthesis, and mandates a question-audit before firing — so the browser is only the input hopper + verdict display:
1. In the viz, a saved spark's **⚖ send to quorum** button POSTs it to `/api/queue` (or `⚖ to quorum` in the ★ saved list).
2. When the user asks to deepen, drive `memgraph_deepen.py`:
   - `list` — saved + queued sparks (index, sig, title, A ⇄ B, whether a verdict exists).
   - `compose <sig|idx>` — assembles both anchors' **authoritative** context PLUS every note they `[[link]]` to (1-hop), each with a summary + an excerpt that surfaces **revision/supersession signals from anywhere in the body** (so a linked note that *corrects* an anchor shows up in the audit, not just the two anchor notes). Plus the local spark, into a **draft** quorum question with the mandatory reframe clause, written to the temp dir.
   - **AUDIT** the draft per the quorum pre-launch checklist (verify cluster terms against the real notes; keep the reframe clause), then run the quorum command (`MEMORY_GRAPH_QUORUM_CMD`, default `~/.claude/skills/quorum/quorum.sh`) on the draft.
   - Read the 3 outputs, write the **4-layer synthesis** (convergences / divergences / draft / verbatim) to a `.md` — NO vote.
   - `verdict <sig> <md>` — stores it into `verdicts.json` in the state dir (pops the queue); the viz then renders a **⚖ Quorum verdict** block on that spark.
- This spends the user's frontier API budget (3 calls/spark) — confirm before firing. The verdict is still a provocation: never auto-written as a `[[Related:]]` link.

## Notes
- **State** (saved sparks, quorum queue + verdicts, last build) lives in `~/.local/state/agent-memory-bridge/memory-graph/` (`$XDG_STATE_HOME`, or `MEMORY_GRAPH_STATE_DIR`), never in the checkout.
- The builder is the single source of truth for the viz; the analysis is the single source of truth in `memgraph_core.py` (the viz, MCP server, and hook all import it — edit the math once, there).
- Community detection is label-propagation: it tends to under-segment (lumps the quorum/LARQL/nerve-band mass into one big community → health reads "biased"). Gaps still work via min-cluster-size + TF-IDF centroids. If finer clusters are wanted, swap in Louvain.
- **Frontier models** run text-only: `codex exec -s read-only --ephemeral` / `pi --no-tools …` in an empty temp dir, with a minimal env. They receive both notes' text (live) or both clusters' summaries (build-time), so they are never the default for live reflection. `CLOUD_EXCLUDE` in the core (`MEMORY_GRAPH_CLOUD_EXCLUDE`) is never sent to a cloud model. Local-only build: `MEMORY_GRAPH_MODEL=gemma4:latest python3 build_memory_graph.py`.
- **Server hardening:** only `memory_graph.html` is served (not the rest of `~`), and `/api/*` answers only same-origin requests (Host + Origin = 127.0.0.1/localhost:port, POST must be JSON), so another web page cannot read notes or spend cloud calls through it.
- The **build-time spark** uses **Codex by default** (~10 s, a little ChatGPT quota, sends the two gap clusters' summaries to OpenAI). If Codex fails it falls back to local `gemma4:latest` (needs Ollama). Override with `MEMORY_GRAPH_MODEL` (`gemma4:latest`, `cloud:deepseek`, …); `MEMORY_GRAPH_NO_SPARK=1` skips it. The MCP server's `suggest_bridge` keeps the local default. It uses `think:true` — disabling thinking returns an empty response, and reasoning is what makes the bridge good. `MEMORY_GRAPH_NO_SPARK=1` skips it; if Ollama is down it's skipped gracefully and the graph still builds offline. The spark is a provocation — never auto-write it as a `[[Related:]]` link; promote it only if the user judges it real.
- **Live reflection** (shift-click two stars / ↻ deepen) calls Ollama from the browser; it needs the page served over http (step 2) and Ollama up. It degrades gracefully with an in-panel message otherwise. Like the build-time spark, a live bridge is display-only — never auto-written as a `[[Related:]]` link.
- **Saved sparks ("watch later")**: the ☆ button on any spark stores it in browser `localStorage` (per origin) — survives reloads and rebuilds; the ★ button top-right opens the shelf to re-view or remove. Still display-only; promoting a saved spark to a real link stays a manual act.
- Don't pipe the HTML anywhere external — it inlines the full note text and is for local viewing only.
