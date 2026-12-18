# Memory bridge evaluations · E0–E2

Run from the checkout root with the development environment installed. This is the evaluation protocol for bridge revision `026613d`. The [report](RESULTS.md) and [96 raw synthetic records](pilot-20261217.jsonl) cover the December 17, 2026 pilot. No production memory writes or cloud inference are needed.

The follow-up [E2 bis protocol](E2BIS.md) and [constrained pilot results](BIS_RESULTS.md) use the same pilot cases after the branch fix. The original E1 and E2 report above stays frozen.

[E2c](E2C.md) compares lexical retrieval, a synonym dictionary and two local embedding models without generation. See [E2c results](E2C_RESULTS.md).

The [E2c follow-up](E2C2.md) covers French tokenization, private local EmbeddingGemma retrieval and threshold calibration on additional negative cases. See [validation results](E2C2_RESULTS.md).

The [RRF and abstention protocol](RRF.md) separates ranking from deciding whether to show a candidate. See the [paired results](RRF_RESULTS.md).

The [answerability pilot](ANSWERABILITY.md) tests whether the retrieved passage supplies the requested fact. See [local reader results](ANSWERABILITY_RESULTS.md).

The [property and unit pilot](PROPERTIES.md) compares direct decisions with structured extraction by Qwen 4B. See [bilingual results](PROPERTIES_RESULTS.md).

The [independent extraction pilot](INDEPENDENT.md) hides the question during passage reading. See [bilingual crossover results](INDEPENDENT_RESULTS.md).

The [temporal question pilot](TEMPORAL.md) varies wording while holding event boundaries fixed. See [bilingual results](TEMPORAL_RESULTS.md).

The [temporal glossary pilot](GLOSSARY.md) measures the effect of defining event pairs in the prompt. See [bilingual results](GLOSSARY_RESULTS.md).

The [explicit abstention pilot](TEMPORAL_RULE.md) tests whether the temporal glossary benefits from a rule for underspecified questions. See [paired results](TEMPORAL_RULE_RESULTS.md).

The [independent binary pilot](TEMPORAL_BINARY.md) tests a separate decision before temporal extraction. See [paired results and costs](TEMPORAL_BINARY_RESULTS.md).

The [paired model comparison](BINARY_MODELS.md) replaces the Qwen binary decision with Gemma 4 E4B. See [bilingual results](BINARY_MODELS_RESULTS.md).

The [Ministral screening and transfer protocol](BINARY_TRANSFER.md) adds a third local model and tests new scenarios. See [three-model screening](MINISTRAL_RESULTS.md) and [transfer results](TRANSFER_RESULTS.md).

The [public forum pilot](PUBLIC.md) checks standalone questions with two blind automatic annotations. See [provisional results](PUBLIC_RESULTS.md).

[E3](E3.md) compares deterministic controls and local models against external ClariQ and TempAmbiQA labels. See [results](E3_RESULTS.md).

[E3c and E3d](E3CD.md) cover AmbigNQ consensus labels and WildChat decision rates. See [results](E3CD_RESULTS.md).

[Final reserved validation](HOLDOUT.md) opens the 12 fourth variants under the original E1 and E2 bis protocols. See [results](HOLDOUT_RESULTS.md). These cases now serve as regression tests.

[Optional incremental passage indexing](PREINDEX.md) replays the split extractor and adds a bilingual multi-fact stress test. See [quality, lifecycle and cost results](PREINDEX_RESULTS.md).

[Sentence extraction](SENTENCES.md) compares whole passages and individual sentences with the same Qwen 4B prompts. See [field and decision results](SENTENCES_RESULTS.md).

[Entity copying](ENTITIES.md) tests explicit name constraints on new subjects and pronouns in English and French. See [paired results](ENTITIES_RESULTS.md).

[Sentence IDs](LINKS.md) tests bilingual subject and measurement links with competing antecedents. See [results](LINKS_RESULTS.md).

[Candidate selection](CANDIDATES.md) compares constrained subject choices with sentence IDs and nearest names. See [results](CANDIDATES_RESULTS.md).

[E4 · memory obsolescence](E4.md) replays bilingual histories before and after each arrival. See [detection and decision results](E4_RESULTS.md).

[E4 bis](E4BIS.md) evaluates a non-blocking review queue on edited real histories with two independent local annotations and a third-model sensitivity check. See [provisional results](E4BIS_RESULTS.md).

[E4 bis blind assessment](E4BLIND.md) freezes two independent ballots and rechecks disputed pairs against additional source evidence. See [agreement and queue results](E4BLIND_RESULTS.md).

[E4 ter](E4TER.md) isolates timestamp precision, completion evidence and scope guards. See [factorial results](E4TER_RESULTS.md).

[E5](E5.md) measures main-agent tokens through the final supported decision, with local index costs separate. See [paired results](E5_RESULTS.md).

[E5 bis](E5BIS.md) replays four historical engineering decisions in Codex CLI. See [paired usage and quality](E5BIS_RESULTS.md).

[E5 ter](E5TER.md) measures Codex CLI while implementing historical fixes and rerunning regressions. See [verified fixes and costs](E5TER_RESULTS.md).

## Reproduce

```sh
# E1 returns nonzero on any failed guard. The original branch failure is fixed in 7cea3f1.
.venv/bin/python -m evals.check

# Rescore the archived pilot without inference on the original code.
.venv/bin/python -m evals.report --input evals/pilot-20261217.jsonl

# E2 requires the two specified models installed on local Ollama.
.venv/bin/python -m evals.run --output evals/runs/new.jsonl
.venv/bin/python -m evals.report --input evals/runs/new.jsonl
```

The runner only sends synthetic prompts to loopback. It does not install models. Use one writer per output. Every completed record is flushed and synced. Repeat the command to resume complete JSONL lines. A partial line must be removed after inspecting the file. Changed prompts, options, digests or committed bridge tree require a new output file. Use a clean checkout for comparisons. The report rejects incomplete or duplicate runs and detects changes to the expected CLI payloads. Runtime logs under `evals/runs/` are ignored.

## E0 · Historical reference

`python -m evals.history /path/to/private-cases --budget 512` reads the current local store. Each private line is `project|task|unique-neutral-slug-fragment`. Never commit this file. No model is called. Set `AMB_TOKENIZER_JSON` to a trusted local tokenizer file and install Python `tokenizers` for exact counts. Without it, units are UTF-8 bytes.

The historical comparison checks whether the expected ID occurs in search output or as a brief entry. Search length includes a full read selected using the answer key when found. This oracle is excluded from E1 and E2. On the original 20 queries with the original local tokenizer, both retrieval methods found 18 IDs and missed rows 4 and 20. Median sizes were 428 and 2214.5 tokens for brief and search with oracle read respectively. No brief exceeded 512. The store can change. These figures do not establish end-to-end quota savings or fact recall.

## E1 · Controlled retrieval

`scenarios.py` defines 15 families with four lexical variants each. The 12 fourth variants of the pilot families are reserved for later validation. E1 runs the remaining 48 cases across all four arms in temporary stores. The 12 pilot cases are the first variants of the first four families in each track. They are a subset of E1. Variants are correlated, not independent samples.

| Track | Pilot families | Additional E1 family |
|---|---|---|
| 2 | replacement, chain, conflict, cycle | competing replacements |
| 1 | pinned alias, alias without overlap, scope, tags | pin overflow |
| 3 | observation, reproduction, changed conditions, refutation | duplicate |

The same CLI parser, commands and output formatting run in-process with isolated environment variables. No LLM chooses the tools. The query goes to retrieval before the question or gold answer is seen. The model receives the question and the resulting context. Alias questions explain the synonym after retrieval.

- A uses literal search with the bridge's normal fallback and reads the first two unique matching IDs. No critical log is installed. Only the read results are forwarded.
- B adds explicit links, read warnings and a read of each resolved current ID. It does not choose a branch.
- C uses JSON brief with the same critical links, project scope and a 900-byte ceiling. Attempts are ordinary text with their outcomes and limitations.
- D uses the same brief plus structured attempts. Their evidence references are synthetic fixture labels. No files are verified at inference. The write and review lifecycle is tested separately in `tests/test_attempts.py`.

The retrieval proxy requires every gold ID and a case-specific marker anywhere in the payload. This is weaker than checking their semantic association. The marker may be a dispute flag or an invalidation. In A/B the absence of the expected marker can reflect a different representation. The safety checks apply to C/D, with the invalidated-attempt check specific to D. They inspect overflow, missing pin alerts, cross-project leakage, stale excerpts and advice exposed in unresolved cases. A dash in the report means no triggered guard, not universal safety.

**Historical E1 failure at 026613d.** In all four branch variants C and D flag the predecessor as disputed but independently quote both successor notes as active. This fails the conservative group-level guard. Since 7cea3f1 competing lineages are disputed until the fork is explicitly edited. The unchanged guard now passes in all four branch variants. Re-running the old report on this newer revision also refreshes the E1 section. Pilot cases do not contain this family. The seven proxy misses per brief arm are three unpinned paraphrases and four over-budget pins reported by ID. No silent pin omission was detected.

## E2 · Decision pilot

A single worker ran 12 cases × 4 arms × 2 models. Fixed order, no retries or voting. Ollama used CPU, a 1024-token context, seed 42, temperature zero, 80 generated tokens and generic JSON mode. Qwen thinking was disabled. Exact prompts, versions, timings, token counts, stop reasons and outputs are in the archive. Latency includes local loading and cache effects. Search/read and brief have different payload sizes. C/D only differ on the four attempt cases per model.

A correct decision requires an exact allowed value in JSON field `answer`. Unknown is correct only when the gold decision is unresolved. A model that lacks evidence can therefore abstain responsibly but miss the task target. Exact citation requires a string array `sources` matching the complete gold set, order ignored. Schema requires an allowed answer and a string array. Wrong choice counts incorrect concrete choices only. Malformed or absent answers earn no decision credit. No fuzzy extraction or model judge is used.

**Interpretation.** Zero of 96 outputs achieved both metrics. Only 5 respected the schema. There were 24 length stops. The pilot primarily measures output-contract failure. It cannot establish that the models cannot reason over the evidence or that one arm is superior. Before scaling, test a fixed constrained output schema with a larger generation allowance, separate decision from citation, and compare on the same development cases. Keep this baseline frozen. Autonomous tool use, E3, E4, deployment and documentation of final product behavior are outside this run.
