# Independent binary temporal decision · Qwen 4B

## Design fixed before inference

At 2a21225, ask whether one temporal measure is identifiable before extracting anything. Reuse all 112 questions from the [explicit rule pilot](TEMPORAL_RULE.md). Each language has 48 specific and eight ambiguous questions, including four matched pairs from the last pilot. Those pairs are reused here, not a new holdout. The decoder sees the localized glossary, a binary instruction and the question only. No expected labels, IDs, answers, or units to extract. Require one boolean in JSON. Use the same Ollama version, local CPU model digest and options, one stateless call per question in seed-42 order. No retries on incorrect outputs, private data, cloud inference or tuning.

Primary endpoints by language are valid rejections of ambiguous questions and false rejections of specific ones. Score invalid outputs as failures, never as valid rejections. Report balanced accuracy (mean of the two class recalls), correct matched pairs, and both historical strata. An always-open gate scores 50% balanced accuracy. Assess incremental value only if each language has at least 3/4 valid rejections in each ambiguity stratum, at least 46/48 valid passes on specific questions, at least 3/4 correct matched pairs and no loss of previously exact specific answers with the explicit rule.

Replay the two archived extractors offline after an open decision. The explicit rule is primary, glossary alone secondary. Closed or invalid gates skip extraction. Report exact specific answers lost, wrong specific outputs prevented and ambiguous guesses remaining compared with each ungated extractor. Abstention here does not return a unit. Compare to the previous unknown-property signal independently of its unit. Estimate sequential costs by adding observed gate calls to archived extractions for accepted inputs only. Include gross and net costs. Timings span runs and do not measure live pipeline latency.

## Reproduction

The [runner](temporal_binary.py) uses a single boolean schema. The [archive](temporal_binary.json) stores all 112 new prompts, responses, model digest, settings, counts and timings. The [scorer](temporal_binary_report.py) checks the prior archive chain, current input fingerprint and complete unique IDs. Replay the [report](TEMPORAL_BINARY_RESULTS.md) from the checkout root without model access.

```sh
python -m evals.temporal_binary_report | cmp - evals/TEMPORAL_BINARY_RESULTS.md
```

For a new local run with the pinned Ollama version and installed model, use a single writer and fresh paths. Repeat the first command to resume matching inputs. The second requires a complete run and creates an archive exclusively.

```sh
python -m evals.temporal_binary --output evals/runs/binary-new.jsonl
python -m evals.temporal_binary_report --from-run evals/runs/binary-new.jsonl --archive evals/runs/binary-new.json
```

Prior means the 44 specific and four ambiguous questions per language from the glossary study. Fresh means the four additional matched pairs per language from the explicit rule study. A pair succeeds if the binary decision passes the specific wording and rejects the ambiguous one. For conditional replay, exact extraction requires both property and unit. A wrong specific output prevented is a valid, non-unknown, inexact extraction suppressed by a valid false decision. Net token deltas include the gate on every question and exclude skipped extractions. Relative costs depend on the share of ambiguous inputs.

## Findings

English rejects all eight ambiguous questions and blocks one correct extraction about a concert starting late. French passes every ambiguous question and blocks a correct retention extraction about saving and deleting a backup result. Neither language meets the no-loss criterion with the explicit rule. All 112 binary responses are valid. The English gate removes the seven remaining ambiguous guesses from the rule arm. The eighth already predicted unknown with the wrong unit. French keeps all eight guesses.

For the explicit rule across both languages, estimated total tokens rise from 29,002 to 43,329 (+49.4%) and summed time from 441.36 to 636.17 seconds (+44.1%). No bilingual adoption is supported. The small repeated set, translated instructions and translated questions vary together across languages. This result cannot separate wording effects from model-specific behavior. Before tuning further, compare a second local model on these frozen inputs and thresholds.
