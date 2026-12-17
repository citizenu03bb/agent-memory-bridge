# Ministral baseline and bilingual transfer

## Frozen screening design

At e0799f3, run stock Ministral 3 3B Q4_K_M on all 112 archived prompts from [the previous comparison](BINARY_MODELS.md). Keep the Ollama version, CPU options, binary schema, order and bilingual instructions. Use the existing Qwen and Gemma archives. Use native non-reasoning defaults for Ministral and Qwen, thinking disabled for Gemma. Reuse the published decision criteria and fixed Qwen downstream replay. No cloud, retries on model errors or prompt tuning.

Before observing Ministral, define comparable for inclusion in the extension as at least 95% valid decisions overall and an unweighted mean of English and French balanced accuracies no more than five percentage points below the lower reference mean. Better scores qualify. Use unrounded values. This pragmatic screening rule is separate from the stricter development gate. The earlier reference means are 73.96% for Qwen and 78.125% for Gemma. No language-specific selection.

## Transfer design fixed before new inference

Use 24 new [synthetic situations](binary_transfer.tsv) in each language, paired by meaning. Each situation has one question identifying a measure and one requiring clarification. Six specific questions per property, half of each set with missing context and half with competing interpretations in the ambiguous member. The alternative column records another plausible reading. Missing context includes informal references to unlabeled fields. Competing questions mention multiple candidates or events, including cases where the user asks which metric a field represents. The reader lacks access to that field. The positive member may also contain distractors. Units are not required. Recurrence questions asking how often count as interval. The event definitions are the same as before.

These are hand-authored help desk, scheduling, operations and consumer scenarios. They are not real user logs, independently annotated items or 48 independent situations. The ambiguity labels express a conservative need for clarification. Some questions have a plausible default reading. Inspect disagreements rather than treating all labels as indisputable.

Reuse the exact instruction prefixes, JSON schema and inference settings from the pilot. Replace only the question. One deterministic shuffle shared by all included models, run sequentially in model blocks. No new extraction calls. Evaluate the standalone binary task only. Report valid specific passes, ambiguous rejections, invalid outputs, balanced accuracy, fully correct situation pairs, breakdown by ambiguity type, paired wins/losses, errors and gross inference costs. Invalid outputs receive no credit. Report paired outcomes by language, never pool with the earlier pilot. A descriptive target per language is at least 23/24 specific passes, 9/12 rejections in each ambiguity type and 18/24 complete pairs. These scale the previous binary thresholds to the new sample. The downstream no-loss check applies only to the 112 original questions. Compare against always passing (50% balanced accuracy). No model selection or production change on these data.

## Reproduction

The [screen runner](binary_transfer.py) uses the frozen Qwen requests. The [screen scorer](ministral_report.py) verifies all archived inputs and replays the two Qwen extractors as in the original comparison. The [transfer runner](transfer.py) derives model inclusion from that screening and substitutes only the questions. Its [scorer](transfer_report.py) verifies the included models, fingerprints, prompts, settings and unique IDs. The [screen archive](ministral.json) and [transfer archive](transfer.json) contain raw responses, usage and prompts. Replay both reports from the checkout root without model access.

```sh
python -m evals.ministral_report | cmp - evals/MINISTRAL_RESULTS.md
python -m evals.transfer_report | cmp - evals/TRANSFER_RESULTS.md
```

For separate local replications, use the same installed model digests and Ollama version, fresh paths and one writer. Repeat a runner command to resume matching inputs. Each scorer creates an archive exclusively. The transfer runner deliberately uses the committed screen for inclusion so a replication cannot silently change the comparison.

```sh
python -m evals.binary_transfer --output evals/runs/recheck-mini.jsonl
python -m evals.ministral_report --from-run evals/runs/recheck-mini.jsonl --archive evals/runs/recheck-mini.json
python -m evals.transfer --runs evals/runs/recheck
python -m evals.transfer_report --from-runs evals/runs/recheck --archive evals/runs/recheck.json
```

## Screening findings

[Ministral](MINISTRAL_RESULTS.md) returns 112 valid booleans but passes just 5/48 English and 16/48 French specific questions. With the fixed rule extractor this blocks 67 previously exact answers. The mean balanced accuracy of 35.94% is below the inclusion floor of 68.96%. This result concerns the stock model with the unchanged prompts. Ollama reports 652–697 input tokens per call for Ministral, within the 1024 context even with the 128 output allowance. Different native templates and tokenization limit cross-model cost comparisons. No response reached the generation cap.

## Transfer findings

On the [new situations](TRANSFER_RESULTS.md), neither model reaches the target in either language. Qwen accepts 46/48 specific questions across languages, Gemma 38/48. Gemma rejects 32/48 ambiguous questions, Qwen 19/48. In French Gemma catches 12 ambiguities missed by Qwen at the cost of five additional false rejections. English balanced accuracy favors Qwen by two decisions out of 48.

Gemma's equal totals by language hide different decisions on 12 of 48 translations. It catches 11/12 competing interpretations in each language but also rejects 5/12 specific controls in that stratum. For example, it rejects both clear compressor questions (04), where recurrence is background and run time is the target. On missing context Qwen catches 11/12 English cases and only 2/12 French cases. These results depend on the wording and ambiguity mix. They do not justify automatic suppression of potentially useful questions or a language-based routing rule.

Observed aggregate gate time was 177.58 seconds for Qwen and 340.04 seconds for Gemma on CPU, including server overhead. The model blocks were not interleaved. No invalid or truncated decisions occurred. Before changing the bridge, check these ambiguity definitions against anonymized user questions with independent human labels.
