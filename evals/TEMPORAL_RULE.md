# Explicit temporal abstention · paired Qwen 4B pilot

## Design fixed before inference

At 38575eb, compare the [glossary](GLOSSARY.md) against the identical prompt with one decision rule before the question. Require identifiable events, allow implicit endpoints, and return the localized unknown property when the measure is indeterminate. Preserve an explicit unit. The control already mentions unknown. This tests the incremental instruction as a whole, including the unit reminder.

Reuse all 96 glossary controls, including failures. Score the 44 specific and four ambiguous questions per language separately. Also interleave both arms on [four fresh pairs per language](temporal_rule.tsv). Each pair shares topic and unit. Only the specific member identifies a unique measure. Each language includes all four properties. Total 128 new stateless CPU calls, fixed shuffle, identical local model digest, Ollama version, two-field schema and decoding options. No examples, passages, retries on model errors, cloud or tuning.

Primary outcomes per language are exact abstentions on ambiguous questions and paired losses of previously correct specific answers. A valid unknown property is an abstention. Exact credit also requires preserving the unit. Invalid responses count as errors and never earn abstention credit. Report specific-question abstentions, wrong guesses, field validity, paired gains and losses, exact fresh pairs, time and token totals. Preserve old and fresh strata. For a useful incremental rule require at least 3/4 exact abstentions on each ambiguity set, no loss of any previously exact specific answer and at least 3/4 fresh pairs entirely correct in each language. This is a small synthetic diagnostic, not a deployment gate.

## Reproduction

The [runner](temporal_rule.py) appends the language-specific rule to the glossary immediately before the question. The [archive](temporal_rule.json) stores fresh requests and raw responses, settings, model digest and input fingerprint. The [scorer](temporal_rule_report.py) verifies the archived glossary and its inputs, expected prompts, settings and unique IDs. Replay the [report](TEMPORAL_RULE_RESULTS.md) from the checkout root without model access.

```sh
python -m evals.temporal_rule_report | cmp - evals/TEMPORAL_RULE_RESULTS.md
```

For new local inference with the same Ollama version and installed model digest, use a single writer and fresh paths. Repeat the first command to resume matching inputs. The second requires a complete run and creates the archive exclusively.

```sh
python -m evals.temporal_rule --output evals/runs/rule-new.jsonl
python -m evals.temporal_rule_report --from-run evals/runs/rule-new.jsonl --archive evals/runs/rule-new.json
```

The previous set pools the 36 original and eight additional specific questions in each language. Incorrect non-unknown properties are wrong guesses even if their units are correct. Losses of exact answers can also come from unit errors. All questions have explicit units. Timing varies with server load and caching.

## Findings

The explicit rule produces one valid unknown property on 16 ambiguous questions, compared with zero for the glossary alone. On that English item (new-11, photos), Qwen replaces the explicit h with none. Neither arm earns any exact abstentions. In particular all eight fresh ambiguous questions receive a specific guess. Both languages fail the incremental gate.

On specific questions, English remains at 44/48. Two earlier retention errors exchange an incorrect unit for an incorrect property (scan and backup endpoint questions). French improves from 40/48 to 44/48. All four gains concern retention, including the fresh voice-message question. No previously exact answer is lost. The rule adds 49 input tokens in English and 82 in French per question.

Do not rely on this instruction for abstention. A next experiment could separate the binary decision “Is one measure identifiable?” from property extraction. Score that decision independently of unit preservation and measure incorrect rejections and the additional inference cost on matched clear and ambiguous questions.
