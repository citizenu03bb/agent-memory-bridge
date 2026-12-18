# E5 bis · Codex CLI on historical engineering decisions

Freeze at a29da68. Four operational questions reconstructed from public Git changes in this repository, two French and two English. Curated notes summarize source revisions in the [fixture](e5bis.tsv). They are not original user prompts or private memory logs. Each task requires two distinct sources. Freeze the answer keys and route rules before inference. No changes to the bridge. No private notes or credentials in prompts or published data.

## Design

Use 12 independent ephemeral Codex CLI sessions, same CLI, default model selection, low reasoning effort, identical prompt template, read-only temporary working directory and no loaded user config. No prior conversation, peer responses or answer key. Seed 42 for route order. One run per cell, no voting, no retries after a completed decision. Stop on infrastructure errors and retain only complete runs. Do not mix models knowingly. The fixed first retrieval is injected. Codex can request additional evidence by reading local files containing exact CLI outputs for search and individual reads. Record all tool rounds until the final decision. Compare actual turn usage including instructions, tool results and reasoning. Separate cached input, never add it twice. Report usage, not monetary cost or subscription quota units.

- A uses a fixed topical search and full reads for all matching notes, including status headers.
- B uses a 1500-byte brief. All sources remain accessible by ID.
- C uses B with a local Qwen 4B topic index and a separate query classification. Retain all matching entries, critical warnings, pins and the first two ranked entries. Keep remaining IDs accessible for reads. Fall back to B if no match. Build from the first 15 notes, insert one, then verify zero unchanged extractions. Charge build, insertion and recurring question work separately. The agent and local classifier never see gold IDs.

Score option, exact source set and presence of critical evidence. Report every omission before and after tool use. A mere ID in the shortlist is insufficient. Report per-task and aggregate input/output tokens, wall time, tools and errors. Primary comparisons are B vs A and C vs B, restricted to tasks with exact supported decisions in both arms. Also report paired gains/losses. The historical questions are new to this harness. E5 model responses are incompatible.

## Reproduction and scope

The [task file](e5bis_tasks.tsv) covers evidence verification from a different working directory, competing replacement lineages, optional dependencies after a CI change and a decision about automatic obsolescence. Each source row names a Git revision for the underlying fact. The two packaging snapshots are linked as n03 superseding n12. The corpus contains public summaries, not exact contemporaneous store snapshots. All decisions use the same end-state corpus. These short multiple-choice decisions are narrower than implementing fixes, debugging or resuming long conversations.

Reproduce the [report](E5BIS_RESULTS.md) from the [Codex usage archive](e5bis.json) and [local classifications](e5bis_index.json) offline. Use the repository development environment.

```sh
python -m evals.e5bis_report | cmp - evals/E5BIS_RESULTS.md
```

[Agent runner](e5bis_agent.py) reconstructs the exact user prompt and file inventory, and [scorer](e5bis_report.py) verifies their hashes with the CLI flags and shuffled order. Only instructions, task, options and the initial payload are injected. Additional files are materialized from real CLI calls in an isolated temporary store. No task labels or Git worktree are present in the session directory. The opt-in commands below consume local compute and authenticated Codex usage. Use an empty ignored runs/e5bis directory for a fresh run. The decision runner reuses the tracked classifications by default. To regenerate the index use the three commands below. To reuse the tracked classifications, omit the first command and both --index arguments.

```sh
python -m evals.e5bis
python -m evals.e5bis_agent --index evals/runs/e5bis/new-index.json
python -m evals.e5bis_report --index evals/runs/e5bis/new-index.json --collect evals/runs/e5bis/agent.jsonl --archive evals/runs/e5bis/replay.json
```

The runner invokes codex exec with JSON events and uses the turn.completed counters. Codex CLI 0.179.0 used default model selection throughout. These events do not attest the backend model revision. No session issued a follow-up command, so no additional tool payloads or retries occurred. CLI elapsed times include startup and network activity, and exclude fixture creation, initial retrieval and local classification. Output includes any reported reasoning. Raw logs remain ignored. No charge or exact quota conversion is inferred from cached input counts.

For C the [local classifier](e5bis.py) assigns one of five topics per note or task. Its job differs from Qwen's property extraction in E5. There are no matching archived prompts from E5. The 16 source calls were generated once in source order. The incremental cache simulation replays the first 15, one insertion and a warm refresh. This is classification cost accounting, not a live background service. Question classification recurs each sweep. ID-only tails never count as visible evidence.

## Findings

All 12 final responses contain the expected option and exactly the required two IDs. No critical excerpt was missing. The common CLI context dominates these short tasks. Compared with A, B saves 109 total tokens (0.18%) across four tasks and costs 19 extra tokens on the French evidence task. C saves another 165 (0.28%) against B, or 0.78% excluding cached input. The identical 9,472 cached tokens per run leave absolute differences unchanged. With no rereads, this experiment cannot estimate how much a brief might save by avoiding an additional tool turn.

The extra index costs 1,528 local tokens for the populated snapshot. The four query classifications add 353 tokens and 9.435 seconds on the local setup. The incremental gain is about 41 Codex tokens per task. The local and hosted units are not interchangeable. The classifier even labels the E4 question as installation. Keeping the highest ranked entries rescues the relevant progress result. No causal claim about topic accuracy is justified. Retain deterministic brief by default. Prioritize a future test where an agent must discover evidence across several tools before making a change, rather than enlarging this short-answer pilot.
