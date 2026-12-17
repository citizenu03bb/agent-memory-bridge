# E2 bis · independent decisions and citations

Run after the competing-replacement fix at `7cea3f1`. Freeze the E2 pilot's 12 development scenarios, choices, four CLI retrieval arms, answer key and exact gold source sets. Keep the 12 holdouts closed. No private data enters inference. The 4B model is an additional reference, with no E2 baseline. No retries, voting or LLM judge.

Per model, run 48 cases × arms with two independent requests per pair. Require an object with exactly one field. Decision uses a string enum containing the two choices and unknown. Citation uses an array drawn from all IDs visible in the payload, including an empty array when none are visible. No decision or gold IDs are fed back into citation. This tests matching two outputs to the same target, not a causal explanation of the decision.

Same CPU, seed, temperature and context settings as E2. Increase the generation allowance from 80 to 192 tokens **per request**. Measure exact decision, exact source set, both, schema adherence, unsupported concrete choices, abstentions, length stops, tokens and latency summed across both calls. Wrong or malformed answers receive no credit. Report paired gains and losses. C and D differ only in four attempt scenarios. Do not treat repetitions or model comparisons as independent trials.

A valid schema is a prerequisite, not evidence of correctness. Separate missing retrieval markers from decision failures on available evidence. E2 and E2 bis also differ in prompt, constrained decoding, output budget and number of calls. No attribution to a single change or quota savings. Keep E3 gated on review.

## Replication

From the repository root with its Python development environment, use the commands below. The first is fully offline and reads the two committed archives. The second runs inference and needs local Ollama with the exact installed model names in the results. The third validates a complete run and creates a new archive without overwriting an existing file.

```sh
.venv/bin/python -m evals.bis_report
.venv/bin/python -m evals.bis --output evals/runs/new-bis.jsonl
.venv/bin/python -m evals.bis_report --from-run evals/runs/new-bis.jsonl --archive evals/runs/new-bis.json
```

For identical inputs use the bridge source tree of commit `7cea3f1`. The bridge tree hash in settings is the committed Git tree. Run on a clean checkout. In a newer checkout, extract that tree to a temporary directory and put the extracted `src` first on PYTHONPATH to check a prior log against the original CLI. Use the same CLI for run and compaction. The report's offline mode uses the saved jobs, signatures and gold scenario definitions without rerunning retrieval.

The single-process runner writes an fsynced line per response. Resume by rerunning the same command with the same models, options, bridge tree and inputs. It rejects duplicate or mixed records. The compact [archive](bis-20261217.json) stores each of the 96 unique prompts and schemas once. Join each response by case, arm and part. Exact model digests are recorded in settings. Prompts are in English. No model sees the private historical benchmark. Question and citation schemas use the visible options and IDs, never the expected result.

## Scoring and scope

- Schema counts pairs in which both responses satisfy their separate contracts. A malformed field receives no credit for that field. Sources are compared as sets. No extraneous object keys are allowed.
- Decision includes correct abstentions. Wrong counts unsupported concrete choices even when abstention was required. Abstain includes both correct and incorrect abstentions. Both requires the correct answer and the complete exact source set.
- The E1 marker proxy checks for all required IDs and a fact marker in the payload. It can miss semantically equivalent context or count text that a model misinterprets. The absence of that marker can also be deliberate in A, where no critical links are provided.
- Input and output counts are reported by Ollama. Two requests duplicate context. Latency includes local loading, caching and host activity. The per-model sample contains 12 paired tasks, not 48 independent observations. A/B and C/D sometimes have identical payloads. No statistical superiority or performance on autonomous agent tasks is inferred.

## Provenance check

The runner materialized all 96 unique jobs before its first inference, on `7cea3f1` (source tree `17fb997dec054bf0e6ca5824af8db617ee952a4b`). A concurrent change `209a69a` (source tree `39dbfb178970d298cfdda4491a822c2e7c483504`) modified Codex scope handling, missing predecessors and evidence checks during inference. Regenerating the jobs on both trees produced the same SHA-256 using `evals.run.signature(list(tasks()), {})`:

```text
616cc85ae413333809991e9518f50ec74637fc209ac0b62fc9f4499b712dab32
```

All serialized jobs include prompt, schema, arm, case, track, part and retrieval proxy. Both also matched the original run signature when paired with its saved settings. The results belong to the initial run. No model was rerun for the second tree.

The separate private history check (20 queries, same local tokenizer, budget 512) still retrieved 18 expected IDs on each revision, missing rows 4 and 20. Median JSON brief length changed from 428 to 460 tokens. Search plus oracle read remained at 2214.5 tokens. This is a retrieval snapshot on a live store. No causal attribution, answer evaluation or Codex quota estimate follows from those sizes.

## Findings

See [paired results](BIS_RESULTS.md). All 144 pairs matched their schema. None of the 288 calls reached the generation cap. On the two original models the combined correct-decision and exact-citation count went from 0/96 to 32/96. Constrained output, split prompts and longer allowance changed together. The constrained choices also make chance success easier.

| Model | A decisions | D decisions | A exact pairs | C exact pairs | D exact pairs |
|---|---:|---:|---:|---:|---:|
| Gemma 270M | 5 | 5 | 2 | 3 | 3 |
| Qwen 0.6B | 7 | 10 | 5 | 6 | 5 |
| Qwen 4B Instruct | 8 | 10 | 8 | 10 | 9 |

Each cell is out of 12. Qwen 0.6B gained three decisions without losing any from A to D. Exact source sets fell from seven to five. Qwen 4B gained two decisions and lost none. Its two remaining D errors were abstentions. In the chain case it cited the correct final ID but gave no answer. In the paraphrase case no relevant entry was retrieved and all three models missed the target in all arms. On the invalidation case Qwen 4B in D correctly abstained but returned both IDs instead of just the refutation. This is a strict citation mismatch, not fabricated evidence.

C and D were identical on eight of twelve tasks. Four attempts are too few to establish an advantage. Gemma abstained on ten of twelve D tasks. Better formatting did not improve its decision total from A to D. The schema and separate evidence request make responses easy to inspect but duplicate input. D used more median input than A for all three models. Before expanding, isolate synonym retrieval, test explicit successor wording, and separate over-citation from missing or invented sources on new development cases. Do not tune on the reserved set.
