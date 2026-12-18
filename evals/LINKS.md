# Qwen 4B · subject and measurement sentence IDs

Freeze at 275fa8d. Test whether replacing copied evidence with two local sentence IDs improves supported retrieval without inventing links. Reuse the [entity pilot](ENTITIES.md) and its eight independent question responses and 16 reference copy responses. No question, gold names or links supplied to passage extraction.

[Fixtures and prompts](links.py) derive three conditions from the four bilingual topics. Reference retains adjacent It/Il subjects. Ordinal introduces both candidates first, then refers to the first and second in order for topics 01–02 and in reverse for 03–04. Within a topic the order stays fixed while properties swap. Ambiguous retains only the requested measurement attributed to one unspecified candidate. Any assignment there is unsupported. Each language has eight reference passages, eight ordinal passages and four ambiguous controls.

Compare the name-copying rule with contiguous quoted evidence against numbered sentences with integer subject_id and measurement_id replacing quote. For new copy controls allow intervening sentences. Both arms keep the same name rule, property vocabulary and generation settings. This compares the combined change in formatting, prompt and schema. Shuffle 64 new calls with seed 42. CPU Qwen 3 4B Instruct Q4_K_M, temperature zero, context 1024, generation cap 256. No retries or prompt tuning.

Require valid IDs in increasing source order, the entity in the subject sentence and number with unit in the measurement sentence. Reconstruct the inclusive span from source text and run the previous grounding and question checks. No ordinal or ambiguity logic in the verifier. Score exact supported links against annotated endpoints, entity, property, number and unit, independent of order. Count incorrect retained associations separately from false question accepts. For copied text infer endpoints from the cited entity and measurement within the copied span. Require a correct match and no wrong matches on the positive plus valid rejection on its negative. Ambiguous cases require a valid empty list for strict abstention. Report malformed responses, truncation and tokens. Target all complete pairs and strict abstentions, with no incorrect associations. Synthetic diagnostic only.

## Reproduction

From the repository root, reproduce the [report](LINKS_RESULTS.md) offline from the [archive](links.json) and pinned [previous archive](entities.json).

```sh
python -m evals.links_report | cmp - evals/LINKS_RESULTS.md
```

For fresh inference install the archived Ollama version and model digest locally. Repeat the first command to resume matching inputs. Collection needs a new archive path.

```sh
python -m evals.links --output evals/runs/links-new.jsonl
python -m evals.links_report --collect evals/runs/links-new.jsonl --archive evals/runs/links-new.json
```

The [scorer](links_report.py) rejects missing, duplicate or stale inputs. Raw counts schema-valid rows before grounding. Kept counts deduplicated facts after filtering. Wrong-link counts retained facts whose endpoint pair is unsupported, irrespective of property. Exact counts unique fully correct facts. Invalid covers malformed output or an unusable shared question. Empty requires a valid empty extraction before filtering. A false accept is a compatible match on a swapped or ambiguous passage. Report passage token totals separately from shared question costs.

Names and number/unit combinations are unique within each fixture. This allows unambiguous endpoint lookup after checking the quote. ID validation also checks endpoints individually so a long span cannot borrow a different sentence's evidence. The checks do not prove semantic attribution. IDs are local to one snapshot. The fixtures omit repeated measurements, free-form segmentation and long contexts. The same four topics recur across languages and conditions.

## Findings

Across the 64 supported fact slots the copy arm recovers 3 exact tuples and the ID arm recovers 8, all in French. Complete pairs move from 0/16 to 1/16 (French reference, topic 04). Neither arm completes any of the eight ordinal pairs. Total tokens including the eight shared questions increase from 14,461 to 15,091 (+4.4%).

The raw ID diagnostic counts predictions before filtering, including repeats. Gold-endpoints ignores the other fields and Either-name accepts either candidate name. On resolvable inputs 58/64 predictions contain a candidate name, yet 32/32 English and 22/32 French predictions use identical IDs. Only nine predict a supported ID pair. For example, on English ordinal topic 01 positive, Qwen supplies Zunel with IDs (3, 3) instead of (1, 3).

The 14 wrong links retained by the copy arm on ordinal inputs all use text other than a candidate name as the entity (Non-name), including “premier” and “second”. These are unusable associations, not 14 swaps between named subjects. The ID arm retains one wrong ordinal association and two unsupported assignments on one ambiguous French passage. In topic 04 it assigns 250 W to both Tavin and Kezal although only one unspecified device supplies it. This causes a false accept. Strict abstentions move from 0/8 to 1/8. No output is malformed or truncated.

Neither approach meets the target. Keep this out of production. A follow-up could enumerate distinct candidate pairs from source sentences, include an explicit no-link option and require abstention on unresolved competition. Excluding equal IDs alone would still allow the 250 W error.
