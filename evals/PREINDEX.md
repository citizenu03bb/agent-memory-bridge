# Optional incremental passage index · isolated evaluation

Design frozen at d266800 before inference. No changes to bridge code, real stores or model defaults. Use a disposable SQLite database, a single asynchronous writer and a separate reader. The authoritative caller supplies current visible passages in lexical order. The index can annotate candidates only. Deleting the database loses no source data.

1. Replay [independent extraction](INDEPENDENT.md) with its frozen prompt and schema. Validate the archive. Reuse 64 passage and 32 question calls. Each question has two alternative candidates. Require identical positive and negative decisions versus the previous split verifier. Compare on-demand (one question and both passages per request) with offline build plus one question per request, for 1, 2 and 10 full sweeps with unchanged sources. Sum archived tokens and seconds, excluding storage overhead. No new model timings inferred for cache operations.
2. Run a fresh multi-fact stress test on Qwen 3 4B. Four synthetic topics in both languages, one question and two passages per topic. Each passage contains two facts. The distractor has the requested property for another entity and a different property for the requested entity. No question during indexing. Extract property, unit, entity, number and literal evidence. Store only grounded spans. Require matching entity and property, compatible units and a grounded value. Measure exact fact recovery, verified hits (including correct value), false accepts, complete pairs and conditional cost. Require all eight pairs correct with complete positive evidence for further consideration. No tuning on this set.
3. Exercise insertion, unchanged sync, single edit, removal, visibility loss, model/prompt/schema changes, cold and partial reads, failed builds, bounded fallback and full rebuild. Reject any stale or hidden evidence, lost lexical candidate, extra unchanged extraction or change in bridge CLI behavior. A cache miss or unavailable model must leave the lexical candidate available. No filtering or production deployment follows from this pilot.

## Implementation boundary

The [prototype](preindex.py) takes an immutable copy of a complete, already authorized snapshot per refresh. Passage IDs are stable caller keys. The reader intersects incoming ranked IDs with the current visibility map before reading anything. Each row has an independent content digest, exact model digest, prompt hash including generation options, and schema hash. Language is encoded in the prompt and schema. Full reconciliation scans the snapshot but runs extraction only on misses. The single worker drops deleted or invalid rows before extraction and commits each replacement separately. Reads check all four components even during rebuild. On failure a later refresh can resume. Logical deletion is not secure erasure. Restrict storage to the same trust boundary as the sources.

An annotation is a list of compatible facts, empty for no match, or unavailable on a miss. A number and literal unit, or a categorical span on the historical set, accompany the source context. The caller retains ordered IDs even for empty annotations. A bounded fallback allows at most N attempted passage extractions and defaults to zero. The bridge never consults this database. There is no watcher, background service, automatic injection, or integration with actual permissions. Visibility and critical status must be resolved by the caller before any use. Do not mix snapshots from separate access domains.

The [lifecycle replay](preindex_lifecycle.py) uses a temporary file and archived calls as a deterministic extraction function. The cold set takes the first 60 synthetic passages. Four others supply the insertion, edit and two overlapping edits. The partial-read check pauses extraction, verifies that an unchanged row remains readable, withholds the edited one and hides a deleted ID. A second edit during the pause must make the first result unusable. The final rebuild starts without a database. [Tests](../tests/test_preindex.py) also block the worker during the original four CLI arms and exercise failed refresh and fallback budgets.

## Reproduction

The [report](PREINDEX_RESULTS.md) uses [previous independent responses](independent.json) and the [new response archive](multifact.json). It recomputes all passage keys locally, without a model or private store.

```sh
python -m evals.preindex_report | cmp - evals/PREINDEX_RESULTS.md
python -m pytest -q tests/test_preindex.py
```

For fresh multi-fact inference with the pinned Ollama and model versions, run a single writer, using unused paths. Repeat the first command to resume matching inputs. The second requires a complete run and creates an archive exclusively.

```sh
python -m evals.multifact --output evals/runs/multi-new.jsonl
python -m evals.preindex_report --collect evals/runs/multi-new.jsonl --archive evals/runs/multi-new.json
```

The [multi-fact runner](multifact.py) uses the [fixture table](multifact.tsv), local CPU, temperature 0, seed 42, 1024 context and a 256-token generation cap for up to four facts. One question per pair and one extraction per passage, 24 calls total. Entity names are exact strings, values are positive numbers and each fact has a single sentence. The [scorer](preindex_report.py) constructs expected tuples from the annotated target property, alternate property, entity order in each sentence and literal number plus unit. The online verifier never reads expected tuples. This small vocabulary and fixed sentence structure cannot establish open-domain recall. Repeated sweeps assume identical candidate reuse. A large cold corpus may cost more than extracting only passages that actually get retrieved.

## Findings and decision

The lifecycle checks pass. On the prior single-fact sample every decision is preserved, including the two false accepts and six missed positives. The cache reproduces extraction mistakes. In the repeated two-candidate workload the first full sweep costs the same as direct extraction. Two sweeps cost 19,671 versus 31,064 tokens (36.7% less). Ten cost 52,783 versus 155,320 (66.0% less). These are projections for one fixed corpus and complete reuse, not measured savings for real agents. Repeated questions are charged again, no query cache is assumed.

The new stress test fails its quality target. Both languages parse all four questions correctly, yet only 12 of 32 expected facts are recovered and six of eight positive passages are missed. No false accepts on eight negatives is weak evidence given how often the verifier returns nothing. Post-run diagnostics in the report leave the decision rules unchanged. Twelve of 14 stored English facts use digits as the entity. On 01-en the model calls Atlas “12” even though it copied the entire sentence. In 02-en it truncates the citation before the complete 720 px value. In 03-fr the number field includes the unit and the reported unit is unknown. A copied substring does not establish correct attribution.

Keep the index isolated. Never drop a lexical candidate on these annotations. A next diagnostic could compare one fact per clause against whole-passage extraction with the same question fields, scoring entity attribution, value and citation separately on new entities. Before any integration measure actual passage reuse, edit frequency, storage cost and critical omissions on representative tasks.
