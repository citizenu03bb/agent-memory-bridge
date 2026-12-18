# E5 ter · resuming development with Codex

Frozen before agent runs at fc40281. Two historical bug fixes in this repository. Use Git blobs of the affected Python package and existing focused tests from the parents of 7cea3f1 (English competing replacements) and 209a69a (French Codex scope only). No checkout of the fixes or regression tests in the agent workspace. Verify the untouched parent fails and the historical fix passes before evaluation. No live project edits, private memories or original user conversations. The handoff notes reconstruct requirements from historical behavior. They contain no implementation patch. This is a retrospective, not a held-out prospective trial.

## Fixed design

One ephemeral workspace-write Codex CLI session per task and route, at most six. Use the same CLI default selection, low reasoning effort, no user config, no Git metadata, randomized order (seed 42). Reuse identical visible inputs if routes coincide. Stop on infrastructure failure. No performance rerolls. Isolate in temporary directories. Agents must retrieve both handoff and validation constraints, inspect code, implement a fix and run the existing focused suite. They can batch consultations, reopen notes or repeat tests. First retrieval is not injected. The agent chooses tool commands. Record every usage counter through the final response, including command outputs and retries. No subscription-cost conversion.

A serves real CLI literal search plus full reads of matching notes. B serves a 1500-byte brief. C applies the E5 bis Qwen topic selector to B, protecting the top two entries and warnings and retaining other IDs. Use per-task stores with identical source availability in each route. All routes have read files and search results available. Two critical decisions per task, each with a required note. Reuse matching local classifications. Distinguish tokens for build, incremental insertion and queries from Codex totals.

Primary outcome is a verified fix. Apply only changed package files to a fresh copy. Require the original focused suite and the relevant historical regression tests to pass, changes confined to the allowed modules, both consultations, and a passing test run by the agent. Report critical evidence exposure and citations separately. Report gross input, cached input, output, total, noncached total, CLI elapsed time, commands and test retries. Compare pairwise savings on common verified successes. Do not equate fewer tokens from a failed or incomplete run with savings. Archive patches and de-identified measurements only. No detector changes.

## Infrastructure amendment before the first completed turn

The initial scope A process stalled in the asynchronous MCP test. A separate timeout probe reproduced the hang in test_mcp_matches_cli on the unmodified snapshot inside the sandbox. The interrupted process emitted no turn.completed usage. Its unknown usage is excluded from all measured totals. Before any completed session, narrow ./check uniformly to the existing focused tests except that test (36 graph and 39 scope tests, verified on both parents). Run the omitted MCP test in the independent verification outside the nested sandbox for all patches. No other change to tasks, retrieval or scoring.

## Replay

The [runner](e5ter_agent.py) uses the [two historical snapshots](e5ter.py), four existing shared notes, four additional [task notes](e5ter.tsv) per snapshot, and two queries per task. The first consultation establishes the decision to resume, the second the conditions for accepting it. Both documents can be read in one shell command. A uses a predefined keyword for each topical search as defined in TASKS, B uses its full query, and C selects by inferred topic while preserving the first two entries. The common source cache is reused. Eight additions and four questions are classified using the same local Qwen prompt and settings as E5 bis. This is inference accounting for additions, not timing a live indexing service.

From the development environment, reproduce the [report](E5TER_RESULTS.md) from [measurements](e5ter.json), [local classifications](e5ter_index.json) and [patches](e5ter_patches.json) without executing generated code or calling a model.

```sh
python -m evals.e5ter_report | cmp - evals/E5TER_RESULTS.md
```

With full Git history the [workspace builder](e5ter_workspace.py) runs unmodified and historical controls on archived Python files. The [verifier](e5ter_verify.py) applies each reviewed patch to a separate disposable copy, checks the paths, and executes the original tests including MCP with the three graph regressions from 7cea3f1 or the single scope regression from 209a69a. No test from the fix revision is shown to the agent. Review the patches before executing them. Ordinary CI checks hashes and scores only.

```sh
python -m evals.e5ter_workspace
python -m evals.e5ter_verify
```

A fresh generation run consumes authenticated Codex usage. In a disposable checkout with full history use an empty ignored runs/e5ter directory. Reuse the tracked topic index. If regenerating local classifications, use python -m evals.e5ter with a fresh INDEX destination. The historical test wrapper uses the interpreter running the experiment, with development extras installed. Raw session logs are private. Do not publish them.

```sh
mkdir -p evals/runs/e5ter
python -m evals.e5ter_workspace > evals/runs/e5ter/controls.json
python -m evals.e5ter_agent
```

After reviewing each new runs/e5ter/KEY.patch, run the following to package and verify the patches and collect the measurements in the ignored run directory. Both archive writers require fresh destinations.

```sh
python -m evals.e5ter_verify --reviewed-run > evals/runs/e5ter/verification.json
python -m evals.e5ter_report --collect
```

CLI event usage is authoritative for completed turns. No backend revision is attested by these events.

## Interpretation

All six runs produced passing fixes, exposed and cited both critical sources and completed one local check without a retry. The two regression sets change the parent results from three failures and one failure to 40/40 graph tests and 41/41 scope tests respectively. Checks cover selected behaviors only. The generated patches are evaluation artifacts and do not replace the historical fixes.

A uses 148,780 tokens across both tasks. B uses 151,435 (+1.78%) and C uses 166,368 (+11.82% versus A). Excluding cached input gives 17,926, 18,846 and 18,163 respectively. C saves 683 noncached tokens relative to B but still costs 237 more than A. The local component additionally consumed 772 tokens for new notes and 260 for the queries. These are not interchangeable with hosted tokens.

All six sessions batched the two required documents. B and C both reopened the two decisive source notes on each task. A already supplied full reads and no additional note reads occurred. Docs counts full consultation documents in shell output, Rereads counts standalone full note bodies in subsequent command outputs, and Memory-bytes sums those files without shell framing. This metric is descriptive and never added to token usage. Scope C used four shell commands instead of three, so an extra turn of context may dominate the modest difference in memory bytes. Prompt caching, sampling variability and only two tasks preclude attributing the difference to routing alone.

There is no demonstrated token saving over search/read on these resumes. The baseline uses good predefined anchors, and both handoffs bundle relevant material. This does not measure discovery in a large noisy store, real subscription charges or the effect of stale guidance. Keep the optional classifier experimental and return to assessing how revision of obsolete memories changes actual decisions.
