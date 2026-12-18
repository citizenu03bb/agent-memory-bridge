# Entity copying with Qwen 4B

Freeze at 681032c before inference. Reuse the four [multi-fact templates](multifact.tsv), their property swaps, numbers, order, schema, verifier and CPU settings. Replace all names using [eight synthetic names](entities.tsv) absent from the earlier fixtures. Novelty concerns the benchmark only. No private data. Each language has four questions and eight passages per condition. In direct passages each sentence names the subject. In reference passages each subject is introduced immediately before an It/Il measurement. Keep the whole passage so antecedents remain available. No gold names supplied separately.

Compare the previous extraction prompt against the same prompt plus [one explicit proper-name copying and ambiguity rule](entities.py). For references both arms request a contiguous two-sentence quotation to satisfy the unchanged grounding check. Compare arms within each condition. Comparing conditions also changes quote length and instructions. Parse each new question once independently, without the rule. Shuffle 64 passage and eight question calls with seed 42. One local run, temperature zero, no retries or tuning.

Primary extraction outcome is exact entity in source order (first two slots, missing counts wrong). Also report exact full citations, order-independent grounded tuples, extras, invalid outputs, truncation and tokens. Use the [prior decision criteria](SENTENCES.md) for positive matches, false accepts and complete pairs. Report paired gains and losses. Target all pairs with zero false accepts in both languages and both conditions. This diagnostic cannot establish generalization to ambiguous antecedents or production traffic.

## Reproduction

Run from the repository root. Replay the [archive](entities.json) offline with the [scorer](entities_report.py).

```sh
python -m evals.entities_report | cmp - evals/ENTITIES_RESULTS.md
```

For a new local run use the archived Ollama version and Qwen 3 4B Instruct Q4_K_M digest, CPU, context 1024, generation cap 256. Resume by repeating the first command with the same output path. Collection rejects incomplete or mixed inputs and requires an unused destination.

```sh
python -m evals.entities --output evals/runs/entities-new.jsonl
python -m evals.entities_report --collect evals/runs/entities-new.jsonl --archive evals/runs/entities-new.json
```

Use [the prior parser](sentences_report.py) and [grounding checks](preindex.py) unchanged. Exact citation requires the full sentence for direct subjects and the introduction plus measurement for pronouns. A grounded tuple counts the exact name, property, number and unit after checking that the quoted source contains the name and measurement. This does not independently verify pronoun resolution. A complete pair requires a correct supported positive without wrong matches and a rejected negative, both valid. Valid empty lists reject. Entity changes compare identical source slots, pair changes compare identical topics. Shared question costs count once per row. Timings are descriptive.

## Findings

The [results](ENTITIES_RESULTS.md) show 29/64 to 51/64 exact names, with 24 gains and two losses. Grounded exact tuples rise from 16 to 27. Direct English pairs improve from 0/4 to 3/4 (duration, width, power). Direct French stays at 2/4 (duration and power). In the English duration control the model copies the numbers 12 and 30 into the entity field. The constraint corrects both.

For references, correct names increase from 10/32 to 22/32, yet both arms miss all eight positive decisions. Only 4/32 full citations survive exact comparison in the copy arm. For example, the French retention output names Nerul but quotes only “Il conserve les journaux 24 h.” This omits the antecedent and fails grounding. Four of eight English reference passages return empty lists with the rule. Zero false accepts in either arm therefore gives little assurance on its own.

Counting the eight shared questions once per arm gives 10,785 versus 11,216 tokens (+4.0%). These repeated variants of four templates provide limited evidence. Neither arm meets the target. Keep the experiment isolated. Next test separate sentence identifiers for the subject and measurement, reconstruct evidence from source text and include competing antecedents as negative controls before trusting any link.
