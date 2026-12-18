---
name: memory-graph
description: Build, open and query the memory graph of the federated agent memory (Claude Code projects, Codex session summaries, the neutral shared store, via agent-memory-bridge) — an interactive constellation where each star is a memory and edges are links — and link memories together. Use when the user asks to see, refresh or visualize their memory graph or knowledge constellation, asks what is orphaned, central or disconnected in their memory, or asks to link two memories.
---

# Memory graph

`agent-memory-bridge graph …` turns the federated store into a graph: every note is a node with its qualified id (`claude:global/<slug>`, `claude:<project>/<slug>`, `codex:rollout/<name>`, `neutral:<slug>`), and edges are links. It computes communities, **bridge** memories (betweenness), **structural gaps** (distant clusters with no links between them), a **health** read (focused / diversified / dispersed / biased) and **orphans**, and renders a self-contained HTML page. Any agent that can run a shell command can use it.

## Show the graph

1. Rebuild (always: it reflects the memory as it is now):
   ```bash
   agent-memory-bridge graph build
   ```
   It writes `~/.local/share/agent-memory-bridge/memory_graph.html` and prints notes, links, communities, top hubs, orphans, health, bridge memories, the top gap and the spark (or `spark off`).
2. Serve and open it (live reflection and the quorum shelf need http):
   ```bash
   agent-memory-bridge graph serve --background --open
   ```
   It reuses a server already running on the port. If no browser opens, give the user the printed URL.
3. Report the stats in a few lines. **If there are orphans**, name them and offer to link them (below). Never link on similarity alone.

The page: click a star to read the note (links are clickable), search, filter by type, ⌗ lists the gaps. Dashed edges are inferred by text similarity and only place unlinked notes; they never count as links. With a model configured, shift-click two stars to ask whether a genuine bridge exists (∅, "no real bridge", is a normal answer); a bridge is a provocation, never written anywhere.

## Query without the page

- `agent-memory-bridge graph report`: JSON with health, bridges, gaps, orphans, unlinked near-duplicates.
- `agent-memory-bridge graph check <path|id>`: one note against the graph (orphan + notes to link, near-duplicates, bridge, dead links). `--format json` for tools.
- MCP (`agent-memory-mcp`): `memory_overview`, `memory_health`, `memory_betweenness`, `memory_gaps`, `memory_neighbors`, `memory_graph_search`, `suggest_bridge`, `link_memories`, `unlink_memories`.

## Link memories

Native stores (Claude Code, Codex) are never written by the bridge. Links go two ways:

- While recording a neutral note: `agent-memory-bridge record … --links claude:global/<slug> neutral:<slug>` (MCP: `record_memory(links=[…])`) adds a validated `**Related:**` line.
- Between existing notes: `agent-memory-bridge link <src-id> <dst-id> --reason "why they belong together" --agent <your name>` (MCP: `link_memories`). `unlink` removes one, also with a reason; `agent-memory-bridge links [id]` lists them.

- Check `agent-memory-bridge status <id>` (MCP `memory_status`) before relying on an old note. Inspect conflicts and issues even when a successor exists. Briefs quote a superseding note instead of the one it replaces, so a fact only the old note holds stops appearing. Use `--relation supersedes` only when the source replaces the destination, or `--relation contradicts` for verified conflicting claims. MCP uses `relation`. The default is `related`.

Rules: link only what you verified belongs together, always with a concrete reason; never link just because the check or the spark suggested it. Both ids must exist (`agent-memory-bridge list`). Agents with native memory may also write `[[slug]]` or `[[<full id>]]` in their own notes.

After indexing, the graph check reports orphans and near-duplicates. Its default timeout is 2 seconds. A separate local scan can queue changes for review. Inspect `agent-memory-bridge review list --node <id>` and `review show <review-id>` (MCP `list_reviews`, `get_review`). Any agent may decide with evidence: read both sources, check the claim against its source of truth, and cite that check in the reason. The `consult-memory` skill lists the maintenance rules. A pending suggestion has no effect on graph status. Only an explicit acceptance creates a critical link. Attempts have a separate evidence review via `review-attempt`.

## Models (optional)

Nothing is sent to any model unless `~/.config/agent-memory-bridge/graph.yaml` exists. It declares providers (Ollama, an OpenAI-compatible API, or a CLI), named models, `spark` (build-time bridge, tried in order) and `reflect` (the page's menu). `agent-memory-bridge graph models` shows what is configured, reachable, local or cloud. A cloud model receives note text; ids matching `cloud_exclude` are never sent to one. Format and examples: the "Memory graph" section of the agent-memory-bridge README.

## Shelf → quorum (when a quorum command is configured)

Saved sparks (☆ in the page) can be sent to a frontier quorum for a deeper verdict:
1. In the page, ⚖ queues a spark.
2. `agent-memory-bridge graph deepen list`, then `graph deepen compose <sig|idx>` writes a draft question (both notes, their linked context, the spark, a reframe clause).
3. Audit the draft against the real notes, run the configured quorum command on it, write your own synthesis (convergences, divergences, draft, verbatim; no vote) to a `.md`.
4. `graph deepen verdict <sig> <file.md>` stores it; the page shows it on that spark.
This spends the user's frontier budget: confirm before running the quorum. A verdict is still never written as a link.

## Hooks by agent

- Claude Code: a `PostToolUse` hook on `Write|Edit` running `agent-memory-bridge graph check --format claude-hook` reports on memory notes Claude writes.
- Agents writing through `record_memory` (Pi, Antigravity, CLI): the check runs on every write; nothing to install.

## Privacy

The HTML page contains the full text of every note: keep it local, never upload or share it. State (saved sparks, queue, verdicts) lives in `~/.local/state/agent-memory-bridge/memory-graph/`.
