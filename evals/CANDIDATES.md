# Qwen 4B · constrained association selection

Freeze at cf5fe6f. Reuse all [sentence ID fixtures](LINKS.md), eight independent question responses and 40 ID responses. Run 40 new local passage calls shuffled with seed 42. Keep the CPU model digest, seed, temperature zero, context 1024, generation cap 256 and property labels. No question hints, retries or tuning.

[Generator](candidates.py) reads only the fixture sentences and language. Detect named introductions and number/unit measurements using the bilingual fixture grammar. Each measurement gets a required slot. Offer every distinct previously introduced name alphabetically and NONE (no association). No pronoun, ordinal or ambiguity rules. Qwen chooses one subject or NONE plus a property per slot. Reconstruct both endpoints, number and unit from source, ignore properties for NONE and reuse the ID verifier. This tests a combined change in extraction and selection. It assumes segmented passages with unique names and single measurements, not general entity discovery.

Primary outcomes are correct and incorrect associations, strict NONE on ambiguous controls, verified pairs and false accepts. Compare link choices to a nearest-preceding-name heuristic without model calls. Compare full tuples, decisions and token costs to archived IDs. Require every pair, no wrong links and eight strict abstentions. Malformed responses cannot earn abstentions or pairs. Report English and French separately on the same four synthetic topics. These scores do not measure memory obsolescence.

## Reproduction

From the repository root, replay the [archive](candidates.json) and pinned [ID archive](links.json) offline with the [scorer](candidates_report.py).

```sh
python -m evals.candidates_report | cmp - evals/CANDIDATES_RESULTS.md
```

For fresh inference use the archived Ollama version and Qwen 3 4B Instruct Q4_K_M digest. Repeat the first command to resume identical inputs. Collection requires a fresh archive path.

```sh
python -m evals.candidates --output evals/runs/candidates-new.jsonl
python -m evals.candidates_report --collect evals/runs/candidates-new.jsonl --archive evals/runs/candidates-new.json
```

Each language has 16 reference slots, 16 ordinal slots and four ambiguous slots. The nearest rule always selects a name, including when neither is justified. Score subject endpoints independently of property. Exact facts additionally require the correct property, number, unit and entity. A complete pair needs a verified positive with no erroneous matches plus a valid rejection of the swapped negative. A false accept is a compatible match on a negative or ambiguous passage. Empty counts whole valid responses with no proposed associations. Shared questions count once per arm.

## Findings and decision

In the [results](CANDIDATES_RESULTS.md), exact facts rise from 8/64 to 42/64 and complete pairs from 1/16 to 8/16. Total tokens fall from 15,091 to 8,938 (40.8%). The new arm supplies names, values, units and slot structure, so the gain cannot be attributed to Qwen alone. Both arms have zero malformed or capped outputs.

On resolvable measurements both selection and nearest name get 48/64 subjects right. Selection loses two adjacent references (30 versus 32) and gains two ordinal links (18 versus 16). It makes 14 wrong ordinal links. NONE protects only 2/8 ambiguous cases (English 2/4, French 0/4). Six unsupported assignments survive, three of which answer the question. Together with three false accepts on swapped ordinal negatives this raises false accepts from 1/24 to 6/24. The 24 controls comprise 16 negatives and eight ambiguous passages.

Stop tuning this extractor for now. It does not meet the safety target for automated memory changes. No production behavior changes.

## Proposed next evaluation · stale memories

Replay dated sequences in an isolated store, querying immediately before and after each change. Withhold annotated replacement links from the detector. Compare current retrieval, proposed review flags and an explicit-link oracle on the same sequences. Include genuine replacements, scoped exceptions, complementary notes, unresolved contradictions, later reversals and late imports of older decisions. Split by history, keeping translations together.

Measure obsolete recommendations still presented as current, correct current guidance recovered, still-valid notes wrongly flagged, and unresolved conflicts surfaced. Score both the note ID and the decision made from it. Keep the original notes and record proposed links separately. This proposal has no measured results yet.
