# Bilingual temporal glossary · paired Qwen 4B pilot

## Design fixed before inference

Use the [temporal experiment](TEMPORAL.md) at 47cd3e7. Compare unchanged prompts against a short glossary inserted just before the question, in the question's language. Define four event pairs and prefer the most specific applicable label. Keep the existing unknown instruction in both arms. No examples, passages or gold labels in model inputs. This tests the glossary and precedence instruction together. It does not isolate additional prompt length.

Reuse the 72 frozen baseline responses. Run the glossary on those same questions. Separately run both arms on [new questions](glossary.tsv) in English and French, eight specific (two per meaning) and four underspecified per language. The latter provide an explicit unit and omit which temporal measure is wanted. Their target property is unknown. All 120 fresh requests are stateless, shuffled together with seed 42. Use the same local CPU model digest, Ollama version, schema, vocabulary, temperature zero, 1024 context and 128 generation limit. No retries for errors in model answers, cloud calls or prompt tuning.

Primary comparison is paired gains and losses on exact property plus unit by language and set. Also report field accuracy, valid responses, abstentions, matched triples, wrong duration labels, token use and time. Invalid output is an error and never earns abstention credit. Keep ambiguous items separate. Preserve the original gate per language (33/36 exact, 8/9 per property, 10/12 correct triples). For further consideration require that gate, at least 7/8 new specific questions correct and 3/4 exact abstentions per language. This is diagnostic only. The original items share templates and informed the intervention. Fresh questions are a small hand-authored transfer check.

## Reproduction

The [runner](glossary.py) inserts only the matching language block. Each new job is one question. The [archive](glossary.json) contains the 120 new responses, prompts, options, digests and usage counters. The [scorer](glossary_report.py) verifies the archived [baseline](temporal.json) and its inputs, checks the expected job set and settings and joins both arms by question ID. From the checkout root, replay the [report](GLOSSARY_RESULTS.md) without a model.

```sh
python -m evals.glossary_report | cmp - evals/GLOSSARY_RESULTS.md
```

For fresh inference with the same installed Ollama version and model, choose unused paths. A single writer can resume the first command with matching inputs. The second requires complete results and creates the archive exclusively.

```sh
python -m evals.glossary --output evals/runs/gloss-new.jsonl
python -m evals.glossary_report --from-run evals/runs/gloss-new.jsonl --archive evals/runs/gloss-new.json
```

A gain corrects an exact-answer error and a loss breaks a previously exact answer. Abstention means a valid unknown property regardless of unit. On ambiguous items an exact answer also needs the right unit. Wrong-duration counts predictions of duration for any other target. A correct triple requires both fields correct across all three original formulations of the same process and property.

## Findings

Exact answers on original questions rise from 39/72 to 64/72. The fresh specific set moves from 7/16 to 13/16. All 31 gains preserve every previously exact answer, but field accuracy can still regress. On English endpoint questions about retention for scan and backup, the property becomes correct while the unit changes from s or h to none. Both items remain incorrect overall.

Every remaining error on specific questions concerns retention. Fully correct triples improve from 3/12 to 9/12 in each language. Neither language passes the gate. Across eight ambiguous questions neither arm produces a single unknown property. The glossary helps discriminate between named meanings but offers no evidence of improved abstention. These small, paired synthetic samples do not establish end-to-end effects.

The glossary adds 48 English or 74 French input tokens per call. Timings on the original set span different runs and should not be read as a speedup. Keep this experimental. Next, test an explicit rule requiring enough evidence to identify both events, allowing implicit endpoints in natural phrasing. Compare abstention gains with lost specific answers on fresh matched questions, especially retention.
