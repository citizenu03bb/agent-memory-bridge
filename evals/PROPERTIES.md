# Property and unit verification · frozen pilot design

At `d55dbc0`, compare Qwen 3 4B Instruct on 12 new hand-authored topics in matched English and French. Each has one question and two alternative single-sentence passages. Keep the question fixed. Exactly one supports the answer. Negative passages change only the requested property (four), only unit compatibility (four), or both (four). Six positives need standard unit conversion, five use identical numeric units, one is categorical. Conversion means deciding whether conversion is possible, without performing arithmetic. Page sizes, map scales and battery capacities are unknown. Treat size and throughput as broad property names. Different units can make these otherwise matching properties unanswerable.

Two independent calls per language and passage (96 in total). Baseline: translated prior answerability prompt, boolean plus verbatim supporting quote. Structured: extract requested and observed properties separately from a shared closed vocabulary and both unit symbols, plus a literal value-and-unit quote even on mismatches. Property vocabulary is translated, unit symbols and machine keys are invariant. The prompt does not reveal the topic ID, reference span, condition, correct property pair or verdict. Use only synthetic text. No private data, retrieval, generation of final answers, model judge, retries or training. Fixed seed 42, CPU, context 1024, generation cap 128, temperature zero, Ollama structured outputs, independent requests in deterministic shuffled order.

A baseline acceptance needs true and a nonempty contiguous quote. A structured acceptance needs matching known properties, compatible known units in a fixed dimension table, a contiguous quote and the reported unit attached to a number in it. For categorical facts require two unitless fields. Unknowns fail closed. Exact property and unit extraction are scored separately against labels. Verbatim containment uses Unicode NFC and collapsed whitespace, preserving case including units. The offline evidence check requires the reference value with its original unit (or distinguishing categorical substring). It never feeds the decision.

Report false positives by trap type, supported hits, verified hits including the reference, paired successes (right on both passages), English/French differences, schema compliance, decoding stops, time and tokens. Also isolate property-only and unit-only checks on the same structured output. An invalid response cannot earn paired success. A development pass requires at least 11/12 supported hits, at most 1/12 false returns, at least 11/12 complete pairs and no missing supporting value among accepted positives **in each language**. Compare to the matched local baseline, not a prior nonparallel sample. Do not tune on the resulting errors.

## Reproduction

The [dataset](properties.tsv) stores both passages, the question, expected spans and labels. The [archive](properties.json) includes the exact prompts, schemas, model digest, runtime settings, input fingerprint and raw responses. Replay the [report](PROPERTIES_RESULTS.md) from the checkout root without Ollama or a memory store.

```sh
python -m evals.properties_report | cmp - evals/PROPERTIES_RESULTS.md
```

For a new local run with the pinned Ollama model installed, use one writer and fresh paths. Repeat the first command to resume an interrupted run with matching inputs. The second command requires a complete run and refuses to overwrite an existing archive.

```sh
python -m evals.properties --output evals/runs/prop-new.jsonl
python -m evals.properties_report --from-run evals/runs/prop-new.jsonl --archive evals/runs/prop-new.json
```

## Reading the results

Both single checks require a copied quote. The property check compares the two model labels. The unit check compares their dimensions and looks for the observed symbol on a number in the quote. The combined check also restricts unitless answers to credential and browser properties. A paired success requires accepting the positive and rejecting the negative for the same question. Verified hits additionally require the entire reference span. Gains and losses compare correctness on individual passages. Timings are local wall time including server overhead.

The vocabulary and dimension table are tailored to these topics. The verifier trusts the model to identify the requested unit and the meaning of each property. A copied value does not prove that the extraction is correct. The two languages share topics, so they are paired observations. This pilot measures passage sufficiency on short synthetic inputs. It cannot establish retrieval quality, arithmetic accuracy, or performance on real tasks.

## Pilot interpretation

Neither arm clears the gate. Structured verification improves English pairs from 6 to 8 and leaves French at 9. In French it recovers both missed positives at the cost of two additional false returns. Neither primary arm accepts any of the eight unit-only or eight mixed traps across languages. This leaves no measured advantage on those negatives. In particular, rejecting a candidate does not imply correct extraction of all four fields.

All four structured false returns repeat the requested property as the observed one. Both languages confuse recurrence with duration (01). In French, Qwen labels height as width (03) and Firefox as a credential (04), even while copying the contradictory evidence verbatim. The English false rejections involve duration versus retention (02), reading MB/s as s (06), and delay versus interval (09). Median time per call more than doubles in both languages. Keep this experimental.

A next test could hide the question during passage extraction and reuse those fields across queries. Compare against both arms on fresh same-unit property contrasts and include the cost of extracting the question separately. This would test whether seeing the requested property biases the reading of the passage.
