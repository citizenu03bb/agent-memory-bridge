# Final reserved validation

At 8ce8910, use the existing holdout selector in scenarios.py. Freeze the [E1 arms and checks](README.md) and [E2 bis protocol](E2BIS.md). Only parameterize the split in the existing harness. Evaluate all 12 reserved fourth variants across A–D. Fail on any existing guard violation. Use the same three local models and two independent constrained calls per arm (288 total). No retries for wrong answers, tuning, new gold labels or product changes. Report all retrieval misses, decision and exact citation results separately. These lexical variants share families with development. They cannot establish generalization to real projects. Once opened, treat them as regression cases.

## Replication

The [report](HOLDOUT_RESULTS.md) is backed by a [synthetic archive](holdout.json) of retrieval checks, prompts, model digests, raw responses and costs. Replay also regenerates all CLI inputs and checks them against the archive. Run at this revision from the repository root without Ollama.

```sh
python -m evals.holdout | cmp - evals/HOLDOUT_RESULTS.md
```

For a new local replication, use a single writer and the same model digests and Ollama version. Use fresh paths. Repeating the first command resumes a matching incomplete run. The second requires a complete run and creates an archive exclusively.

```sh
python -m evals.holdout --run evals/runs/reserved-new.jsonl
python -m evals.holdout --collect evals/runs/reserved-new.jsonl --archive evals/runs/reserved-new.json
```

## Findings

A is search and read, B adds critical links and follows resolved replacements, C uses the brief with plain observations, D adds structured attempts. All 48 payloads passed applicable checks. The proxy rose from 7/12 in A to 10/12 in B and 11/12 in C and D. All missed the zero-overlap paraphrase. The proxy checks presence of IDs and a marker, not whether the model connects them.

All 288 calls met the field contracts. A and D tie on decision counts for every model, with one gain and one loss each. Gemma abstains on every D decision. The smaller Qwen abstains on nine. A lack of concrete errors can therefore coexist with poor task completion. D costs more median input than A for all three models. C versus D changes one decision for Qwen 0.6B, with only four attempt scenarios available.

On Qwen 4B, B achieves 10/12 exact decision-and-source pairs, D achieves 6/12. D cites the correct IDs but abstains on the chain, pin and tag tasks. It returns correct decisions with inexact sources on conflict and invalidation. B misses the pin and paraphrase. Prefer checking the current note and supporting evidence directly before relying on an excerpt. This small, correlated sample does not establish a general winner or quota savings.
