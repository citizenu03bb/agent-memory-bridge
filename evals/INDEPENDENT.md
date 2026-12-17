# Independent passage extraction · bilingual Qwen 4B pilot

## Design frozen before inference

Use the [previous pilot](PROPERTIES.md) at fcbcf14 as a paired diagnostic. Reuse its 96 direct and joint calls, including errors. Run one question-only extraction per topic and language and one passage-only extraction per alternative, in separate stateless requests. Neither request includes the other text, topic ID, side, expected labels or examples. Keep vocabulary, language, unit symbols, local model digest, options, output field order within each half and verifier fixed. Join by ID offline. The split also changes prompt wording, schema size and generation order, so this is not a pure causal test of priming.

Score the original 12 pairs per language separately from [four new same-unit contrasts](independent.tsv) per language. The latter reuse vocabulary, reverse several contrasts and include duration versus delay. They are a small challenge set selected after the first pilot. Run direct and joint controls on these too. Total new calls = 32 questions + 64 passages + 32 controls. Fixed shuffle, no retries on bad answers, no cloud or private store.

Primary comparison by language is paired successes versus joint, with false returns and verified hits as safeguards. Retain the previous development gate on the original topics. On new topics require all four pairs correct with complete positive evidence in each language before recommending adoption. Track the four prior false returns and new errors. Measure exact observed extraction independently of final decisions. Cross old and new fields offline on the same passages to distinguish changes in reading the passage from changes in parsing the question. Invalid halves fail closed and cannot earn paired success. Report actual aggregate tokens and wall time, plus cold cost per decision and amortization across two alternatives sharing a question. No tuning on outcomes.

## Reproduction

From the checkout root, replay the [report](INDEPENDENT_RESULTS.md) using the [new archive](independent.json) and the [previous archive](properties.json). No inference or store access is required.

```sh
python -m evals.independent_report | cmp - evals/INDEPENDENT_RESULTS.md
```

For fresh local inference, use the same Ollama version and installed model digest recorded in the archive. Run a single writer. Resuming the first command skips completed IDs with a matching fingerprint. The second command validates the full set and creates a new archive exclusively.

```sh
python -m evals.independent --output evals/runs/split-new.jsonl
python -m evals.independent_report --from-run evals/runs/split-new.jsonl --archive evals/runs/split-new.json
```

## Interpretation

- **Base** asks directly for a boolean and a quote. **Joint** extracts all four fields and a quote in one call. **Split** combines the question-only and passage-only calls.
- **Passage-only** replaces just the observed property, unit and quote in the joint response. **Question-only** replaces just the requested fields. These two offline combinations diagnose errors and are not cheaper standalone systems.
- A hit requires acceptance. A verified hit also requires the reference span in the copied quote. A pair requires a hit and a valid rejection. The original gate requires 11/12 hits, 11/12 pairs, at most one false return and no incomplete hits per language.
- Cold estimates count both calls for each individual decision, without assuming model reload. Measured totals reuse each question once across two passages. Timing depends on CPU load and prompt caching. Prior controls were timed in a different run. No persistent passage cache was benchmarked.

## Findings

On original topics, replacing only the passage fields removes all four joint false returns. Replacing only the question fields removes none. This supports the hypothesis that reading the passage separately helps here. English observed-property accuracy rises from 21 to 24 out of 24, French from 18 to 21. However, the French split loses two supported answers (02, 09). On 02 it correctly identifies retention in the passage but labels the question as duration. On 09 it reads a reporting interval as frequency. Both languages finish at 10/12 pairs.

On the new contrasts, joint and split both score 3/4 pairs per language. Split reverses both decisions on 14 in both languages. It reads the requested gap between backup starts as duration, accepts the backup runtime and rejects the actual gap. English passage labels are all correct on the new set. French also labels the positive passage as frequency. Sharing a misread question propagates the same error to both alternatives.

On the original set, total input plus output tokens rise from 10,895 joint to 11,671 split even with question reuse. Measured time falls from 407 to 317 seconds across both languages, subject to the separate-run caveat. The split misses both gates. Keep it experimental. A useful next test would vary temporal wording while holding event boundaries fixed, scoring question labels separately before combining them with passage labels.
