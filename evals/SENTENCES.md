# Sentence versus passage extraction · frozen Qwen 4B comparison

At 1662b41 reuse the [multi-fact pilot](PREINDEX.md) verbatim for the original 16 whole passages and eight independent questions. Add two [new topics](sentences.tsv) with unseen names, including a pair with equal numbers. Score them separately. Freeze prompts, enum, schema, model digest, CPU generation options and verifier. One passage call versus two independent calls on its sentences, in source order at merge time. Split only these fixtures on period plus space, keeping punctuation. No overlap, deduplication across requests, retries or question hints. Use the same question extraction for both arms. Shuffle the 60 fresh calls with seed 42. No private data.

Each sentence describes one fact. For field diagnostics align raw outputs by source order (first two in the passage or first per sentence). Missing slots fail all fields. Report exact entity, property, number, unit and full sentence citation independently. Also compare order-independent exact tuples among grounded facts using the prior verifier, accounting for extras. Primary outcomes are verified hits, false accepts and complete pairs using all grounded facts. Correct pairs require a supported positive with only correct matches and rejection of its negative. An invalid extraction cannot earn paired success. Retain the previous all-pairs target. Report input, output and elapsed totals including one shared question per pair and the cost of refreshing one changed sentence. This is a controlled diagnostic, not general sentence segmentation or a test of cross-sentence references.

## Reproduction

The [runner](sentences.py) uses the [original archive](multifact.json) for the controls and builds inputs from the same prompt prefixes. Qwen 3 4B Instruct Q4_K_M runs on CPU, seed 42, temperature zero, 1024 context and 256 generation tokens. The [new archive](sentences.json) records settings, shuffled prompts, schema, prior archive hash and responses. The [scorer](sentences_report.py) checks for input changes and duplicate or missing results before scoring. Replay the [report](SENTENCES_RESULTS.md) offline from the checkout root.

```sh
python -m evals.sentences_report | cmp - evals/SENTENCES_RESULTS.md
```

For fresh inference use the pinned local Ollama version and model, one writer and fresh paths. Repeat the first command to resume matching inputs. The second requires a complete run and creates an archive exclusively.

```sh
python -m evals.sentences --output evals/runs/sentences-new.jsonl
python -m evals.sentences_report --collect evals/runs/sentences-new.jsonl --archive evals/runs/sentences-new.json
```

Each topic contributes a positive and a negative passage. They share one question parsed outside the index. The negative assigns the requested property to the wrong entity. The original source order defines raw field slots even when responses are reordered. An exact grounded tuple requires a copied span containing the entity and number with its unit, plus the correct entity, property, numeric string and unit. This metric is invariant to output order. Exact citation separately requires copying the complete sentence including punctuation. A valid empty list counts as a rejection. Per-arm costs include the question once. Refresh estimates use the observed first-sentence cost for the split arm and the whole passage cost otherwise, holding lengths fixed and excluding questions. No live edits or production stores are involved.

## Findings

Across 48 expected facts, exact citations rise from 43 to 48 and grounded tuples from 21 to 25. Raw entity accuracy stays at 32/48 (English 8/24, French 24/24). Property accuracy goes from 43 to 44. Both numeric strings and units go from 46 to 45. Correctly copying a sentence does not prove that the model attached the value to the right entity.

Both gains on complete pairs are topic 02. The passage response truncated the English width quote and corrupted the French one. Sentence calls copy both correctly. On the new names, both arms succeed on the equal-number image example and fail on the recurrence example in both languages. Neither arm accepts a negative, but sentence extraction misses half the positives. Neither meets the target. These are six synthetic topics in two languages, not twelve independent replications.

Including question extraction once per arm, token counts rise from 8,233 to 11,749 (+42.7%). Replacing just the first sentence in every passage would cost an estimated 5,044 versus 6,583 tokens (23.4% less) if sentence identities remain stable. These projections exclude change detection and do not establish savings in real workloads. Total model time is 519.94 versus 498.21 seconds across different runs. Keep the prototype isolated. Before considering deployment, test an explicit entity span constraint against unseen names and subjects that require context from a preceding sentence.
