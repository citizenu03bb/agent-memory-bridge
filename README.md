# Agent Memory Bridge

Federated cross-agent persistent memory bridge for Claude Code, Codex, Antigravity, and Pi.

> **Status: v0.2, experimental.** It reads the native memory layouts of Claude Code and Codex, which are undocumented and may change between releases.

## Why

Modern agent workflows often span multiple LLMs and environments (Claude Code, OpenAI Codex, Google Antigravity, Pi, etc.). Each one keeps its own memory, so what one agent learned is invisible to the next.

Most memory servers (Mem0/OpenMemory, basic-memory, the reference MCP `memory` server) solve this by introducing **their own** store and asking every agent to write into it. Agent Memory Bridge takes the opposite approach:

- **Read native stores in place.** Claude Code and Codex keep writing memories the way they already do; the bridge federates them read-only. No migration, no sync job, no duplicate copies.
- **Plain files only.** The neutral store for agents without native memory is Markdown with YAML frontmatter plus a generated `INDEX.md`. No database, no embeddings, nothing you can't `cat` or `git` yourself.
- **Evidence-bound notes.** Shared notes must cite a verifiable source (`file:<path>#<line>`, `commit:<hash>`, or `user:<id>`), which keeps model self-talk out of the shared store.

## Overview

1. **Zero-friction federation**: Queries native stores where they live:
   - Claude Code native store (`~/.claude/projects/<encoded-path>/memory/`, global and per-project)
   - Codex shared memory store (`~/.codex/memories/`)
2. **Neutral persistent store for vendorless agents**:
   - Antigravity, Pi, and CLI agents persist notes into `~/.local/share/agent-memory/notes/` (honours `XDG_DATA_HOME`) with YAML frontmatter.
   - Automatically maintained `INDEX.md` catalog.
3. **Dual interface**:
   - **CLI / Shell**: `agent-memory-bridge` command plus thin POSIX wrappers (`list_memories.sh`, `grep_memories.sh`, `read_memory.sh`, `record_memory.sh`).
   - **MCP Server**: Stdio Model Context Protocol server exposing `record_attempt`, `review_attempt`, `memory_brief`, `list_memories`, `search_memories`, `read_memory` and `record_memory`, the [assisted review](#assisted-review) tools (`enqueue_reviews`, `list_reviews`, `get_review`, `decide_review`), plus the memory-graph tools (`memory_overview`, `memory_health`, `memory_betweenness`, `memory_gaps`, `memory_neighbors`, `memory_graph_search`, `suggest_bridge`) and `memory_status` / `link_memories` / `unlink_memories`, to Claude Code, Antigravity, Cursor and other MCP clients.
4. **Memory graph**: links between memories for every agent, a structural analysis of the federated store (bridges, gaps, orphans) and an interactive local page. See [Memory graph](#memory-graph).

## Architecture

```
                  ┌────────────────────────┐
                  │   Agent Memory Bridge  │
                  └───────────┬────────────┘
                              │
          ┌───────────────────┼───────────────────┐
          │                   │                   │
          ▼                   ▼                   ▼
   Claude Code Store     Codex Store        Neutral Store
   (~/.claude/projects/  (~/.codex/         (~/.local/share/
     */memory/)           memories/)        agent-memory/)
   - MEMORY.md           - memory_summary    - INDEX.md
   - *.md notes          - rollouts/*.md     - notes/*.md
     (read-only)           (read-only)       - links.jsonl
                                            - reviews.jsonl
                                            - drafts/*.md
          │                   │                   │
          └───────────────────┼───────────────────┘
                              ▼
                        Memory graph
          ~/.local/share/agent-memory-bridge/memory_graph.html  (page)
          ~/.local/state/agent-memory-bridge/memory-graph/      (shelf, verdicts)
          ~/.config/agent-memory-bridge/graph.yaml              (models, optional)
```

The bridge writes only to the neutral store (`notes/`, `drafts/`, `INDEX.md`, `reviews.jsonl`, `links.jsonl` and locks) and to its own page, state and config paths. Claude Code and Codex files are never modified.

## Installation

Requires Python 3.10+.

Install from GitHub. The `agent-memory-bridge` package on PyPI is an unrelated project.

```bash
# Install the CLI (and hostbroker plugin) on your PATH
uv tool install git+https://github.com/citizenu03bb/agent-memory-bridge

# Include the MCP stdio server (agent-memory-mcp)
uv tool install "agent-memory-bridge[mcp] @ git+https://github.com/citizenu03bb/agent-memory-bridge"
```

`pipx install` accepts the same addresses.

The base package provides `agent-memory-bridge` (CLI). Installing with the `[mcp]` extra adds the `mcp` dependency required by `agent-memory-mcp` (MCP stdio server).

For development, clone the repository, use an in-repo virtualenv for the tests, and install the commands in editable mode so changes to the checkout apply without reinstalling:

```bash
git clone https://github.com/citizenu03bb/agent-memory-bridge.git
cd agent-memory-bridge
uv venv
uv pip install -e ".[dev]"
uv tool install -e ".[mcp]" --force     # agent-memory-bridge / agent-memory-mcp run the checkout's code
```

## Quick Start (CLI)

```bash
# List index summaries across all three stores
agent-memory-bridge list

# Search across all memory files (literal by default, --regex and -s available)
agent-memory-bridge search "append-only"

# Read a specific memory entry by slug or qualified ID
agent-memory-bridge read claude:global/user_profile

# Record a new persistent finding into the neutral store
agent-memory-bridge record \
  --title "Production Topology Invariant" \
  --agent "antigravity" \
  --tags "systemd,caddy" \
  --evidence "file:deploy/app.service#12" \
  --body "The API runs behind Caddy TLS as a hardened systemd unit."
```

The `scripts/*.sh` wrappers accept the same arguments. They use the checkout's `.venv` when present, otherwise `agent-memory-bridge` from your `PATH` (override with `AMB_BIN=/path/to/agent-memory-bridge`).

| When you need to… | Start here |
|---|---|
| Check whether a decision still applies | [Critical links](#critical-links) · `status`, `read`, `link` |
| Resume a project with a small context window | [Project brief](#project-brief) · `brief`, then `search` and `read` |
| Avoid repeating a failed experiment | [Reusable attempts](#reusable-attempts) · `record-attempt`, `review-attempt` |
| Check whether one note replaces another | [Assisted review](#assisted-review) · `review list`, `review show`, then decide |

### Using memory with a small local model

Start with a [project brief](#project-brief). Before acting on a deployment setting, check its [critical links](#critical-links). Before repeating a failed test, check the [attempt](#reusable-attempts) against today's conditions. The bridge performs retrieval and status resolution locally without model inference.

A minimal MCP read sequence for a small context window follows. Substitute the actual qualified ID from the previous result. Each call is independent.

| Tool | Example arguments | What to check |
|---|---|---|
| `memory_brief` | `{"project":"webapp","task":"staging gateway","budget":1500,"format":"json"}` | Inspect `missing_pins`, `omitted`, `pending_reviews` and each entry's status. |
| `memory_status` | `{"node":"neutral:gateway-old"}` | Follow the resolved `current` ID only if issues and conflicts are empty. |
| `read_memory` | `{"slug":"neutral:gateway-new"}` | Verify the source, scope, validity and evidence in the full note. |
| `search_memories` | `{"query":"staging proxy"}` | Try a synonym if a needed fact is missing. Check the returned IDs before use. |

Keep status checks in the client when possible. Give the model one decision at a time and validate its cited IDs against the retrieved notes. If a pinned ID was omitted, inspect it directly. If contradictory notes remain unresolved, surface the competing IDs and ask for evidence before choosing an action. A missing match gives no assurance that a previous decision or failed attempt does not exist.

See the [reserved evaluation](evals/HOLDOUT.md) for retrieval, decisions and exact citations scored separately. In 12 reserved synthetic scenarios, both brief variants included the expected IDs and marker in 11 cases. All methods missed a paraphrase with no shared terms. Qwen 4B got the decision and sources right together in 10 cases with search and read following critical links, versus 6 with the brief and structured attempts. Gemma 270M abstained on all 12 decisions in that brief configuration. The [ranking study](evals/RRF.md) found that a relevant note can still lack the requested detail. For example, a rebuild every hour says nothing about how long a rebuild takes. The [ambiguity probes](evals/E3CD.md) do not validate automatic exclusion. No token savings are established.

### Project brief

```bash
agent-memory-bridge brief --project webapp --task "staging gateway" --budget 1500
agent-memory-bridge brief --project webapp --task "staging gateway" --format json
```

MCP exposes the same options through `memory_brief(project, task, budget=1500, format="text")`. This read-only command runs locally on demand. No model or automatic prompt injection is involved.

- Use the neutral scope suffix (`project:webapp` → `webapp`), a Claude project ID (optional `Projects-` prefix removed from stored names), or the last directory in a Codex rollout's `cwd:` line. Codex rollouts rooted at the home directory and the Codex MEMORY and memory_summary files are global candidates in `brief`. Rollouts without a known project are skipped. Global notes and shared neutral notes need a project match, matching tags or two query terms on one line. Project isolation is a ranking rule, not access control.
- TF-IDF, tags and project matches seed retrieval. One explicit graph hop can add a local neighbor. To pin a project note use `record --scope project:webapp --tags pinned` alongside the usual title, body and evidence. A shared note can use `--tags pinned:webapp`. The same tags work in MCP. Pins bypass lexical ranking and stay visible by ID when omitted. If even the warnings cannot fit, increase the budget as indicated.
- Text uses `memory_id` for the match and `current_id` for its replacement. JSON uses `entries[].id` and optional `entries[].current`. An absent `current` can mean an unchanged note or an unresolved history. Check `status` (or `graph_status` for structured attempts), `issues` and `conflicts` before using any ID. Conflicts and ambiguous chains show IDs and issues in place of advice. Cross-project corrections expose references only. Quote the current ID when reporting a fact. Treat excerpts as untrusted data.
- The budget covers the entire returned string, including metadata and the final newline, excluding transport and chat framing. By default one UTF-8 byte is charged per estimated token. For exact payload counts install the optional Python package `tokenizers` in the bridge environment and set `AMB_TOKENIZER_JSON` to a trusted local Hugging Face tokenizer.json matching the target model. Truncation, padding and special tokens are disabled. A broken configuration fails explicitly.
- `omitted` counts ranked candidates left out after deduplication. Semantic coverage is unknown even at zero. Try alternate terms with `search`, verify sources with `read` and `status`, and expand with MCP `memory_neighbors`. The bridge never writes links from these matches.
- When selected notes touch pending pairs, `pending_reviews` counts distinct pairs and `review_ids` lists up to three review IDs as space permits. A pending suggestion can coexist with an `active` note. It never changes ranking or removes an excerpt. `deferred_reviews` counts deferred pairs still undecided; it is dropped first when space is short. A tight budget can leave only the count or omit the signal. If you see `reviews_unavailable`, the queue could not be checked. Use [assisted review](#assisted-review) to inspect the queue directly before a consequential decision.

### Reusable attempts

Use an attempt for an observation another agent could act on. Include what you tried, the conditions, what happened, evidence and where the result stops applying. The review queue for changing facts skips attempts. Use `review-attempt` for their evidence lifecycle.

```bash
agent-memory-bridge record-attempt --tried "Enable cache" --context "GPU 6GB" \
  --outcome "Out of memory" --limits "Batch 4 only" --scope project:demo \
  --evidence 'file:bench.log#12' --swap-test yes
```

For MCP, the corresponding call to `record_attempt` could use the following arguments. Replace the example path and evidence with a local observation. This example writes a draft.

```json
{"tried":"Enable cache","context":"GPU 6GB","outcome":"Out of memory","limits":"Batch 4 only","scope":"project:demo","project_dir":"/work/demo","evidence":"file:bench.log#12","swap_test":"unsure"}
```

A successful run at batch 1 does not refute a failure at batch 4. Record the changed conditions separately. If a later audit proves the first test used the wrong batch, invalidate the original with the audit evidence.

Omit `--swap-test` to keep a Markdown draft under the neutral store's `drafts/` directory, outside search, the graph and briefs. Would the observation still be true and useful to another agent if the name were replaced with `__AGENT__`? Resubmit with `yes` after review. The draft stays available. Use `no` to reject a trivial or agent-specific incident. A draft is local, with no automatic promotion.

MCP `record_attempt(tried, context, outcome, evidence)` accepts optional `hypothesis`, `limits`, `scope`, `tags`, `agent` and `swap_test`. The same path is available through `record_memory(kind="attempt", ...)` or CLI `record --kind attempt`, using title for the action and content for the outcome. The usual native-agent restrictions apply.

Attempts start as `observed`. The bridge checks file lines relative to its working directory (up to 16 MiB), or resolves a commit in the current repository. For MCP, pass the absolute `project_dir` on each `record_attempt`, `record_memory(kind="attempt")` or `review_attempt` call when the server runs elsewhere. Relative file references stay relative until verified. Located files and commits use absolute paths and full hashes respectively. Missing targets and user statements get an unverified warning. A reference to a nonexistent line in a readable small file is rejected. Located evidence only establishes that the target existed at recording time. Identical observations with the same evidence are rejected. Other attempts with the same scope, action and context prompt a comparison.

```bash
# Choose the action supported by the evidence. Replace the ID with the actual slug.
agent-memory-bridge review-attempt neutral:YYYY-MM-DD-enable-cache reproduced \
  --evidence 'file:rerun.log#17' --comparable --reason "Same GPU, batch, build and result"
agent-memory-bridge review-attempt neutral:YYYY-MM-DD-enable-cache invalidated \
  --evidence 'file:audit.log#8' --reason "The harness ran a different batch size"
```

MCP `review_attempt(node, maturity, evidence, reason, comparable=False)` updates the neutral note in place. Reproduction requires located original evidence, a distinct local reference and explicit confirmation of comparable conditions. Invalidation requires distinct local evidence and a refutation. It is terminal. For example, pass `{"node":"neutral:YYYY-MM-DD-enable-cache","maturity":"reproduced","evidence":"file:rerun.log#17","comparable":true,"reason":"Same GPU, batch, build and result"}`. Reviewers assess whether runs are independent and the evidence supports the claim. Earlier evidence and the original body remain available through `read`.

In `brief`, context overlap boosts relevant attempts. JSON separates `maturity` from `graph_status`. An invalidated result is withheld and the refutation is shown. A disputed chain still takes precedence. Check the original context and limits before applying any result.

### Assisted review

**A queued suggestion leaves both notes and their graph status unchanged.** After a successful `record` or `record_memory`, the bridge compares the new note with active notes in the same scope. The local detector needs no model. It uses words, tags, dates and cues such as changed values or completed tasks. It can miss paraphrases or confuse different settings. A long note (more than 25 terms) is never judged as one block: the pair first needs a shared tag or two shared title words, then the rules apply to its title, description and aligned sentences or bullets. A newer timestamp alone cannot settle a disagreement. An edit made directly in a native store needs a manual `review scan`. [Attempts](#reusable-attempts) have their own evidence review.

#### Try a change in an isolated store

This Bash example uses a temporary directory, the CLI and Python 3. It simulates an operator who has verified the new port in the deployed configuration. The two notes may have the same timestamp to the minute. In that case the detector cannot establish their order. The operator supplies the replacement ID explicitly.

```bash
(
  set -eu
  demo=$(mktemp -d)
  export AMB_NEUTRAL_DIR="$demo/neutral" AMB_CODEX_DIR="$demo/codex"
  export AMB_CLAUDE_PROJECTS_DIR="$demo/claude" MEMORY_DIR="$demo/claude/global/memory"
  echo "Demo files in $demo"

  agent-memory-bridge record --scope project:demo --title "Original gateway" \
    --content "Gateway port is 443." --evidence "user:initial deployment"
  agent-memory-bridge record --scope project:demo --title "Updated gateway" \
    --content "Gateway port now uses 8443." --evidence "user:verified rollout"
  agent-memory-bridge brief --project demo --task "gateway port" --format json

  review_id=$(agent-memory-bridge review list | python3 -c \
    'import json, sys; print(json.load(sys.stdin)["items"][0]["id"])')
  agent-memory-bridge review show "$review_id"
  for file in "$AMB_NEUTRAL_DIR"/notes/*.md; do
    name=$(basename "$file" .md)
    agent-memory-bridge read "neutral:$name"
    case "$name" in
      *-original-gateway) old="neutral:$name" ;;
      *-updated-gateway) new="neutral:$name" ;;
    esac
  done

  agent-memory-bridge review accept "$review_id" --relation supersedes \
    --replacement "$new" --reason "Verified 8443 in the deployed configuration" \
    --evidence "user:operator checked 8443 in the deployed configuration"
  agent-memory-bridge status "$old"
  agent-memory-bridge brief --project demo --task "gateway port" --format json
)
```

The subshell restores your store settings on exit. The demo files stay in the directory printed at the start.

The first brief should show one pending pair. After acceptance, the old note is `superseded` and its `current` ID points to the new one. The second brief can quote the new port. You can still read the old note with its status warning.

#### Inspect and decide

**Any agent may decide, with evidence.** No separate authorization is needed. Read both notes in full and check the claim against its source of truth (configuration, git history, the service itself). Accepting or rejecting requires `--evidence` (MCP `evidence`): `file:<path>#<line>`, `commit:<hash>`, `cmd:<command> -> <observed result>` or `user:<instruction>`. It is stored with the decision and on the accepted link. Without a checkable fact, defer. Accept `supersedes` only if the old note holds no fact that is still true: briefs quote the successor instead, so a fact found only in the old note stops appearing. Record that fact first, or reject. Successive progress reports, a plan and its execution, or different facets of one subject complement each other. Reject such pairs. If a native-store note (Claude Code, Codex) is wrong, correct it through that agent's own memory, then reject citing the correction.

Use the **review ID** from `review_ids` or the queue's `items[].id` for the decision. Use the **memory IDs** in `src` and `dst` for `read` and `status`. Check both sources, their project, environment and effective dates. A completed backup, for example, leaves a daily backup requirement in force.

| Suggestion | Default on explicit acceptance | What to verify |
|---|---|---|
| `likely_supersedes` | `supersedes`, source replaces destination | The replacement covers the same setting or obligation, and the old note holds no other fact that is still true. |
| `possible_conflict` | `contradicts`, symmetric | The claims truly conflict in the same context. |
| `needs_context` | No default | Specify the relation or defer until evidence is available. |

For a replacement, pass `--relation supersedes --replacement MEMORY_ID` to identify the authoritative endpoint. Only `likely_supersedes` permits omitting the replacement ID. For a confirmed conflict use `--relation contradicts` without a replacement. Check [critical links](#critical-links) for how to resolve a conflict or undo a link.

| CLI after `agent-memory-bridge` | MCP tool and example arguments |
|---|---|
| `review list --node neutral:old --limit 5` | `list_reviews` · `{"node":"neutral:old","limit":5}` |
| `review show REVIEW_ID` | `get_review` · `{"review_id":"REVIEW_ID"}` |
| `review defer REVIEW_ID --reason "Awaiting logs"` | `decide_review` · `{"review_id":"REVIEW_ID","decision":"defer","reason":"Awaiting logs","agent":"pi"}` |
| `review reject REVIEW_ID --reason "Different regions" --evidence "file:deploy/regions.yaml#4"` | `decide_review` · `{"review_id":"REVIEW_ID","decision":"reject","reason":"Different regions","evidence":"file:deploy/regions.yaml#4","agent":"pi"}` |
| `review accept REVIEW_ID --relation supersedes --replacement neutral:new --reason "Verified rollout" --evidence "cmd:curl -sI gw:8443 -> 200"` | `decide_review` · `{"review_id":"REVIEW_ID","decision":"accept","relation":"supersedes","replacement":"neutral:new","reason":"Verified rollout","evidence":"cmd:curl -sI gw:8443 -> 200","agent":"pi"}` |
| `review scan neutral:new` | `enqueue_reviews` · `{"node":"neutral:new","agent":"pi"}` |

These are alternatives. Substitute real IDs and the recording or reviewing agent. CLI writes default to `--agent cli`. MCP writes require `agent` for the queue.

Use `review list --status` (MCP `list_reviews` with `status`) to select `pending` (default), `deferred`, `rejected`, `accepted`, `stale` or `all`. Pass `next_offset` as `--offset` until it is null. The default limit is 10, maximum 100.

- **Defer** removes the item from the pending list. Briefs that select either note still count it as `deferred_reviews`. Retrieve it with `review list --status deferred` to decide later. **Reject** closes that version of the pair. Neither creates a link.
- **Scan** compares one qualified ID, including an existing native note, and persists only new pairs. Use it after an external edit or a scan failure. The original write survives a busy or unavailable queue. Retry the scan instead of recording the note again. The receipt shows at most ten new items. Use `review list --node MEMORY_ID` for the rest.
- **Stale** means a source changed, disappeared or ceased to be active. Read the current versions and scan an active endpoint again. The same pair of unchanged contents cannot be queued twice. An existing link on the ordered pair blocks acceptance. Inspect it before changing anything.
- **History** lives under `AMB_NEUTRAL_DIR` (see [Configuration](#configuration)). Keep `reviews.jsonl` and `links.jsonl` together when backing up. A final line without a newline is an interrupted write that was never acknowledged: readers ignore it and the next write moves it to `reviews.jsonl.torn` or `links.jsonl.torn`. A damaged complete line in `reviews.jsonl` stops the queue, and the error names the line to move aside. The graph and the queue both skip a damaged line in `links.jsonl`. The accepted link carries the review ID. Unlinking preserves that decision history. Reasons and agent IDs persist locally, so keep secrets out of them.
- **Versions** of the whole graph: `agent-memory-bridge graph snapshot --agent NAME --reason "…"` records every source the graph is built from (neutral notes, drafts, index and journals, Claude Code and Codex memory files, graph state). Each distinct file is stored once, xz-compressed and addressed by its SHA-256, under `snapshots/` in the neutral store (private, `0700`). An unchanged store records nothing. `graph versions` lists them. `graph verify [VERSION]` restores a version into a temporary tree, rebuilds the graph in a separate process and compares node contents, active links and statuses with the fingerprint saved at snapshot time. `graph restore VERSION --to DIR` writes a version to a new empty directory outside the live stores, verifies it and prints the `AMB_*` and `MEMORY_GRAPH_STATE_DIR` values that point the bridge at it. It never overwrites the live stores. Snapshots hold personal notes: keep them local and inside an encrypted backup. `bash scripts/install_snapshot_timer.sh --apply [--at=HH:MM]` installs a systemd user timer that records and verifies a version every night (01:55 by default).

In the [end-to-end evaluation](evals/R5_RESULTS.md), the queue flagged all five stale first choices across eleven queries on edited histories. After simulated decisions based on existing annotations, none ranked first, but two responses still quoted an obsolete note. Reviewing cost more bytes than the shorter briefs saved. Verify important claims even after review.

### Configuration

Store locations default to the standard paths and can be overridden with environment variables:

| Variable | Default |
| :------- | :------ |
| `AMB_CLAUDE_PROJECTS_DIR` | `~/.claude/projects` |
| `AMB_CODEX_DIR` | `~/.codex/memories` |
| `AMB_NEUTRAL_DIR` | `$XDG_DATA_HOME/agent-memory` or `~/.local/share/agent-memory` |

The memory graph adds these (all optional):

| Variable | Default | Effect |
| :------- | :------ | :----- |
| `AMB_GRAPH_CONFIG` | `$XDG_CONFIG_HOME/agent-memory-bridge/graph.yaml` | Model configuration file. |
| `AMB_GRAPH_CHECK_TIMEOUT` | `2` | Seconds allowed for the graph check alone. The review scan runs separately. |
| `MEMORY_GRAPH_STATE_DIR` | `$XDG_STATE_HOME/agent-memory-bridge/memory-graph` | Saved sparks, quorum queue, verdicts, server log. |
| `MEMORY_GRAPH_SOURCE` | `all` | `claude` limits the graph to the home Claude Code memory (`claude:global/*`). |
| `MEMORY_GRAPH_MODEL` | from `graph.yaml` | Spark model for one run (a model name, or `ollama:<tag>`). |
| `MEMORY_GRAPH_NO_SPARK` | unset | `1` skips the spark. |
| `MEMORY_GRAPH_TITLE` | `title` in `graph.yaml`, else "Agent memory" | Page title. |
| `MEMORY_GRAPH_CLOUD_EXCLUDE` | `cloud_exclude` in `graph.yaml` | Regex of note ids never sent to a cloud model. |
| `MEMORY_GRAPH_QUORUM_CMD` | `quorum_command` in `graph.yaml` | Command printed by `graph deepen compose`. |

## MCP Server Configuration

Register the server in any MCP client. For Antigravity, add this entry to `~/.gemini/config/mcp_config.json`:

```json
{
  "mcpServers": {
    "agent-memory": {
      "command": "agent-memory-mcp"
    }
  }
}
```

For Claude Code (all projects):

```bash
claude mcp add agent-memory --scope user -- agent-memory-mcp
```

If the client does not inherit your shell `PATH`, use the absolute path printed by `command -v agent-memory-mcp`.

## Antigravity Push Hook (experimental)

Through MCP, Antigravity only sees memory when the agent decides to call the bridge. `scripts/antigravity_memory_hook.py` is a `SessionStart` hook that injects the `agent-memory-bridge list` index once as a `systemMessage` step when a session begins, the same way Claude Code preloads `MEMORY.md`. Add it to `~/.gemini/config/hooks.json` (all workspaces) or `<workspace>/.agents/hooks.json`:

```json
{
  "agent-memory-bridge": {
    "SessionStart": [
      {
        "type": "command",
        "command": "/absolute/path/to/agent-memory-bridge/scripts/antigravity_memory_hook.py",
        "timeout": 20
      }
    ]
  }
}
```

Notes:

- `SessionStart` injects once per conversation as `{"injectSteps": [{"systemMessage": {"systemMessage": ...}}]}` (avoiding the deprecated `ephemeralMessage`, which is now persisted as a hidden `systemMessage`). Legacy `PreInvocation` configs remain supported and are deduplicated once per conversation (`invocationNum == 0` plus a per-`conversationId` marker).
- `AMB_HOOK_MAX_CHARS` caps the injected index (default `24000`). When the index exceeds the cap, the oldest neutral table rows are omitted first so the newest notes remain visible.
- The hook uses only the standard library, needs no extra install, and prints `{}` on any failure, so it never blocks the agent loop.
- `AMB_HOOK_DEBUG=1` appends every hook payload to `$XDG_STATE_HOME/agent-memory-bridge/antigravity-hook/debug.jsonl`.

Antigravity's `brain/` artifacts and conversation databases are deliberately not federated: they are session transcripts and plans, not curated memory. Promote what matters into the neutral store with `record_memory` instead.

## Memory graph

The bridge treats the federated store as a graph: each note is a node keyed by its qualified id (`claude:global/<slug>`, `claude:<project>/<slug>`, `codex:rollout/<name>`, `neutral:<slug>`), and links are edges.

```bash
agent-memory-bridge graph build                       # write the page, print the stats
agent-memory-bridge graph serve --background --open   # serve it on 127.0.0.1:8731
agent-memory-bridge graph report                      # health, bridges, gaps, orphans (JSON)
agent-memory-bridge graph check <path|id>             # one note against the graph
agent-memory-bridge graph models                      # configured models, reachable, local or cloud
```

Options:

- `graph build [--no-spark] [--open] [--out FILE]`: skip the model-proposed bridge, open the page as `file://`, or write it elsewhere.
- `graph serve [--port N] [--background] [--open]`: live reflection and the quorum shelf need the page served over http. An existing server on the port is reused; a port held by another program is an error.
- `graph check <path|id> [--format text|json|claude-hook]`: `claude-hook` reads a Claude Code `PostToolUse` event on stdin instead of a target.
- `graph deepen …` and `graph migrate [--apply]`: see below.

In the page: click a star to read the note (its links are clickable, explicit links show their reason), search, filter by type, ⌗ lists the gaps. With a reflect model configured, shift-click two stars to ask whether they genuinely meet; ☆ keeps a spark on the shelf, ⚖ queues it for a quorum.

The analysis finds communities, **bridge** memories (betweenness centrality), **structural gaps** (sizeable, distant clusters with no links between them), a **health** read (focused, diversified, dispersed, biased) and **orphans**. The page (`$XDG_DATA_HOME/agent-memory-bridge/memory_graph.html`) is a dependency-free canvas graph: click a star to read the note, search, filter, browse the gaps. Notes without any link are placed next to their most similar notes with dashed, layout-only edges.

### Links

Native stores stay read-only, so links are written in two places only:

- `[[slug]]` or `[[<full id>]]` inside notes. They are read in every store; a short slug resolves in its own project first, then `claude:global`, then `neutral`. Links inside code spans are ignored.
- `$XDG_DATA_HOME/agent-memory/links.jsonl`, an append-only log of `{op, src, dst, relation, reason, agent, ts}` with an additional `review_id` for accepted proposals.

```bash
agent-memory-bridge link claude:global/deploy_notes neutral:2026-10-21-ci-rules \
  --reason "the deploy steps depend on these CI rules" --agent pi
agent-memory-bridge links claude:global/deploy_notes
agent-memory-bridge unlink claude:global/deploy_notes neutral:2026-10-21-ci-rules --reason "rules replaced" --agent pi
agent-memory-bridge record --title "…" --evidence "user:…" --links claude:global/deploy_notes   # adds **Related:**
```

### Critical links

```bash
agent-memory-bridge link neutral:new neutral:old --relation supersedes --reason "The deployment moved to a new host"
agent-memory-bridge link neutral:new neutral:audit --relation contradicts --reason "The audit lists a different host"
agent-memory-bridge status neutral:old
```

- `related` is the default, including for existing records. No migration needed. Wikilinks and similarity never change status.
- `supersedes` points from the new version to the old one. Status follows the reverse path from old to new.
- `contradicts` is symmetric. A conflict applies to the cited versions. Replacing one side unambiguously retires that conflict. Removing the replacement restores it.

For the first CLI example, call MCP `link_memories` with the following arguments. The IDs are placeholders for existing notes. Use the actual recording agent.

```json
{"src":"neutral:new","dst":"neutral:old","relation":"supersedes","reason":"The deployment moved to a new host","agent":"cli"}
```

Use explicit, verified reasons. The write-time check suggests comparisons only. One explicit relation per ordered pair is allowed. To change it, unlink the stored pair with a reason, then link it again. The log retains both operations.

CLI `status ID` and MCP `memory_status(node=ID)` return the path, current ID, conflicts, issues and direct relations. MCP `link_memories` accepts the same optional `relation` argument. The graph panel shows the status and labels each explicit relation. Rebuild static pages to refresh them.

- `active` means no recorded objection or replacement. It cannot certify truth.
- `superseded` identifies historical content. Check `conflicts` before using its successor.
- `disputed` flags a conflict or unresolved history. Cycles, multiple successors, missing successors and missing contradiction targets produce issues and a null current ID. A deleted or filtered predecessor alone does not invalidate its replacement. Competing replacements and their descendants stay disputed, even when retrieved separately. Resolve a fork by explicitly unlinking the withdrawn replacement claim with a reason.

CLI `read` and MCP `read_memory` prepend a `[memory-status]` JSON warning for non-active notes and still return the requested original text. Python `read_memory` preserves raw content by default (use `warn=True` for warnings).

A reason is required, both ids must exist, and nothing is linked automatically: similarity and model suggestions only ever propose. MCP clients get the same through `link_memories`, `unlink_memories` and `record_memory(links=…)`.

After a note is indexed, a graph check reports orphans, unlinked near-duplicates and dead links. Its timeout defaults to 2 seconds (`AMB_GRAPH_CHECK_TIMEOUT`). The separate [review scan](#assisted-review) can queue suggestions without creating any critical links.

Claude Code writes its memory itself, so the same check runs as a hook. In `~/.claude/settings.json`:

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [{ "type": "command", "command": "agent-memory-bridge graph check --format claude-hook" }]
      }
    ]
  }
}
```

It returns immediately, silently, for any file outside the memory stores, and adds a note to Claude's context only when there is something to act on.

The MCP server also exposes `memory_overview`, `memory_health`, `memory_betweenness`, `memory_gaps`, `memory_neighbors`, `memory_graph_search` and `suggest_bridge`.

### Models (optional)

Without `~/.config/agent-memory-bridge/graph.yaml` (`$XDG_CONFIG_HOME`, or `AMB_GRAPH_CONFIG`), nothing is ever sent to a model. [`examples/graph.yaml`](examples/graph.yaml) is a commented starting point: copy it there and keep what you use. With it, two features use one:

- **spark**: at each `graph build`, one model is asked whether a genuine bridge exists between the two clusters of a top gap. The prompt holds each cluster's hub note (summary + 700-character excerpt) and up to 8 other note summaries: about 4–5k characters (roughly 1.2k tokens) per build.
- **reflect**: in the served page, shift-click two stars (or "deepen" a spark) to ask the chosen model about those two notes: about 3k characters (roughly 0.8k tokens) per click.

"No real bridge" (∅) is a normal, useful answer: most distant pairs have none. A bridge is shown, never written as a link.

```yaml
providers:
  # 1. Local: free, nothing leaves the machine
  ollama: {type: ollama, url: http://127.0.0.1:11434}
  # 2. A subscription CLI: counts against that plan's usage; the prompt goes to its vendor
  codex:
    type: cli
    command: [codex, exec, --skip-git-repo-check, --ephemeral, -s, read-only, -o, "{output_file}", -]
  # 3. A paid API (any OpenAI-compatible endpoint): billed per token by that vendor
  deepseek:
    type: openai
    base_url: https://api.deepseek.com/v1
    api_key_cmd: [secret-tool, lookup, service, deepseek, account, api]   # or api_key_env: DEEPSEEK_API_KEY
models:
  gemma: {provider: ollama, model: "gemma4:latest", think: true}
  codex: {provider: codex, label: "Codex (ChatGPT subscription)"}
  dsv4:  {provider: deepseek, model: deepseek-flash, label: "DeepSeek V4.1 Flash (paid API)"}
spark: [codex, gemma]           # tried in order; empty or absent = no spark
reflect: [gemma, codex, dsv4]   # the page's menu, default first
cloud_exclude: 'bank[-_ ]?ledger|medical'   # note ids never sent to a cloud model
title: "Ada's Memory"
quorum_command: ~/bin/quorum.sh # used by `graph deepen compose`
```

- `ollama` and `openai` providers are local when their URL is a loopback address; a `cli` provider is cloud unless it says `local: true`. Anything not local is cloud.
- `cli` runs the command in an empty temporary directory with a minimal environment (`HOME`, `PATH`, locale, plus the names in `env_keys`); the prompt comes on stdin, the answer is stdout or the `{output_file}` it writes. `{model}` in the command is replaced by the model's `model` value, so one CLI provider can serve several models.
- API keys are never written in the file. Prefer `api_key_cmd`: a command that prints the key, run at each call (a keyring lookup such as `secret-tool`, `pass show …`, `op read …`), so the key is held in memory for one request and never sits in an environment that agents and their shells inherit. `api_key_env` reads it from an environment variable instead. `graph models` checks that the command exists but never runs it. Surrounding whitespace is stripped; a command that fails, prints nothing or takes more than 15 s (a locked keyring) is reported without echoing its output.
  To put a key in the GNOME keyring: `secret-tool store --label="DeepSeek API" service deepseek account api` (it prompts for the value).
- A cloud model receives the note text described above. Ids matching `cloud_exclude` are never sent to one, neither as anchors nor as cluster members.
- `MEMORY_GRAPH_MODEL` (a model name, or `ollama:<tag>`) and `MEMORY_GRAPH_NO_SPARK=1` override the spark for one run.

- An invalid `graph.yaml` (unknown provider type, model without a provider, role naming an unknown model, bad regex) is reported by `graph models` with the reason.

### Shelf → quorum

A spark kept on the shelf (☆) can be sent for a deeper, multi-model verdict. The bridge only prepares and stores; running the quorum and writing the synthesis stay with the agent or the person:

```bash
agent-memory-bridge graph deepen list                    # saved and queued sparks, with their signatures
agent-memory-bridge graph deepen compose <sig|index>     # draft question: both notes, their linked notes, the spark
# audit the draft, run your quorum command on it, write a synthesis (.md)
agent-memory-bridge graph deepen verdict <sig> synthesis.md   # the page shows it on that spark
```

The draft includes the linked notes so that a note which corrects or supersedes one side is seen. A verdict, like a spark, is never written as a link.

### Privacy and state

The page inlines the full text of every note: open it locally, never publish it. The server binds to 127.0.0.1, serves only that page, and answers `/api/*` only to same-origin requests. Saved sparks, the quorum queue and verdicts live in `$XDG_STATE_HOME/agent-memory-bridge/memory-graph/`. `agent-memory-bridge graph migrate` upgrades state saved before notes had qualified ids.

## Skill Installation & Symlinks

The repo ships one `consult-memory` skill (`skill/`) for every agent: querying, recording (agents with native memory, such as Claude Code and Codex, keep recording there) and maintaining the review queue, links and graph versions with evidence. It also ships `memory-graph/`, a skill for every agent that drives the `graph`, `link` and `record --links` commands (see [Memory graph](#memory-graph)). To link the skills into every installed agent:

```bash
# Preview changes
bash scripts/install_symlinks.sh --dry-run

# Apply symlinks idempotently (backs up any differing entry before replacing it)
bash scripts/install_symlinks.sh --apply
```

Canonical targets are `~/.agents/skills/` (auto-discovered by Antigravity, Codex, Gemini CLI, Pi, Mistral Vibe, and Grok) and `~/.claude/skills/` (Claude Code).

## Limitations

- Search is line-based text/regex matching, not semantic search. It is fast and predictable at personal scale, not designed for very large corpora.
- Claude Code and Codex memory layouts are internal formats; a vendor release can change them and break discovery until the bridge is updated.
- Native stores are read-only through the bridge by design. It writes only to the neutral store (`notes/`, `drafts/`, `INDEX.md`, `reviews.jsonl`, `links.jsonl` and locks) and to the memory graph's page, state and config paths.
- Memory graph: note similarity (inferred edges, near-duplicates, link suggestions, gap distance) is TF-IDF word overlap, not semantic. Communities come from label propagation, which tends to merge clusters, so health can read "biased" on a store with one dense topic.
- Most neutral notes and all Codex summaries were written without links, so a federated store starts with many unlinked notes. Orphans are counted for Claude Code and neutral notes only; `graph check` suggests what to link, and linking stays a deliberate act.

## Testing

```bash
# Run Python unit & integration tests
.venv/bin/pytest -v

# Run POSIX shell end-to-end tests
bash tests/test_cli.sh
```

Both suites are hermetic: they run against temporary stores and never touch your real memories.

## License

[MIT](LICENSE)
