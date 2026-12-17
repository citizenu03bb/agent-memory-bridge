# Gemma 4 E4B versus Qwen 3 4B · independent temporal decision

## Design fixed before inference

At 7133d1d, replay the [binary decision pilot](TEMPORAL_BINARY.md) with Gemma 4 E4B IT Q4_K_M. Freeze the archived 112 Qwen prompts, order, schema, Ollama version, CPU options, scoring, language strata and thresholds. Use the same non-reasoning task with thinking explicitly disabled for Gemma. Qwen's instruct variant ran with its default. Native chat templates and tokenizers are model-specific. Pin the installed Gemma digest. No tuning, added items, retries on bad answers, cloud or Qwen calls.

Change only the binary classifier. Keep both archived Qwen extractors fixed for offline conditional replay. This controls for extraction quality. Gemma extraction, live model switching and model residency are outside this comparison. Historical costs are estimates from separate runs. Token counts across tokenizers measure usage, not equal amounts of text.

Primary comparison by language is balanced accuracy, valid specific passes and valid ambiguous rejections. Compare per-question wins and losses and report paired errors. Invalid decisions count as incorrect and skip extraction. Keep the original gate per language (at least 3/4 valid rejections in each ambiguity stratum, 46/48 specific passes, 3/4 matched pairs and no loss of exact specific answers from the explicit-rule extractor). Reuse both conditional simulations, including wrong guesses, lost answers, gross and net costs. The four matched pairs per language were called fresh in the previous study. No items are unseen by the study designer.

## Reproduction

The [runner](binary_models.py) reads prompts directly from the [Qwen archive](temporal_binary.json). The [Gemma archive](binary_models.json) contains the actual requests, settings, responses and usage. The [scorer](binary_models_report.py) verifies the archived input chain, settings, complete unique IDs and matching prompts. Join by ID and replace only the gate call and decision. The [original metrics](temporal_binary_report.py) run unchanged. Replay the [report](BINARY_MODELS_RESULTS.md) from the checkout root without model access.

```sh
python -m evals.binary_models_report | cmp - evals/BINARY_MODELS_RESULTS.md
```

For new inference use one writer, fresh paths and the pinned Ollama version and Gemma digest. No Qwen installation is needed. Repeat the first command to resume matching inputs. The second requires a complete run and creates the archive exclusively.

```sh
python -m evals.binary_models --output evals/runs/gemma-new.jsonl
python -m evals.binary_models_report --from-run evals/runs/gemma-new.jsonl --archive evals/runs/gemma-new.json
```

Balanced accuracy averages the specific pass rate and ambiguous rejection rate. Matched success requires passing the specific question and rejecting the ambiguous question on the same topic. Model-only wins are correct decisions where the other model erred. Estimated total cost adds gate usage to archived extraction usage on accepted questions. Delta subtracts direct extraction cost. Do not sum gate usage across the two alternative downstream simulations.

## Findings

Gemma accepts all 96 specific questions and therefore preserves all 88 exact answers of the fixed rule extractor. Qwen blocks two. Gemma rejects four French ambiguities missed by Qwen, but misses three English ambiguities rejected by Qwen. Both fail the original criteria in each language. Gemma fails the per-stratum rejection requirement in both languages and scores only two matched pairs in English.

The isolated gate took 375.11 seconds for Gemma versus 235.67 seconds in the archived Qwen run. These figures include server and loading overhead. Conditional replay with the explicit rule estimates 778.44 seconds for Gemma gating versus 636.17 for Qwen gating, excluding any cost of switching between models.

The large French deficit observed for Qwen is smaller for Gemma on the same inputs. Eight ambiguous questions per language are too few to select a language-specific model or attribute the gap to language alone. Both models miss the same four ambiguous French cases. Keep gating experimental and test additional independently authored ambiguity pairs before adopting either approach.
