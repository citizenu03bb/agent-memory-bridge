# Temporal question interpretation · Qwen 4B

## Design fixed before inference

At 72cee15, retain the independent question prompt, full property vocabulary, unit enum, model digest, Ollama version and CPU settings. One stateless call per new question. No passage, examples, expected class, variant ID, prior answer, cloud inference or retries for incorrect outputs. Reuse the six existing temporal questions per language from the independent archive as a separate diagnostic reference. Count each question once.

The new factorial probe crosses three processes (scan, export, backup), four meanings, three formulations and two languages. Within a process all meanings use the same explicit unit. Hold the event boundaries fixed across formulations.

| Property | From | To |
|---|---|---|
| duration | actual start | completion of the same run |
| interval | actual start | next actual start |
| delay | scheduled start | late actual start |
| retention | result saved | result deleted |

Named questions mention the target label. Boundary questions describe endpoints. Natural questions use ordinary wording. English and French are paired by meaning. The 72 questions share templates, so these are controlled contrasts, not independent samples of real usage. Process and unit vary together. Do not infer separate effects for these factors.

Primary outcome is exact property and unit per question. Report each field separately, confusion counts, correct triples across all formulations, consistent but wrong triples, cross-language agreement, validity, capped responses and model costs. Missing or invalid fields earn no credit. Predeclare a descriptive development gate per language of at least 33/36 exact answers, at least 8/9 per property and at least 10/12 fully correct triples. No promotion on the basis of this pilot. No passage decisions or arithmetic scored.

## Reproduction

The [runner](temporal.py) expands parallel templates in a fixed order before shuffling requests with seed 42. Each prompt contains only the previous question instructions, translated vocabulary and one question. Ollama sees the two-field question schema. The local job identifier encodes the labels for offline scoring and is excluded from the request. Temperature is zero, context 1024, generation limit 128. No calls are made for the archived reference.

Replay the [report](TEMPORAL_RESULTS.md) from the checkout root using the [archive](temporal.json) and the existing independent and properties archives. The [scorer](temporal_report.py) checks settings, fingerprints, prompts and complete unique IDs before scoring.

```sh
python -m evals.temporal_report | cmp - evals/TEMPORAL_RESULTS.md
```

For a new local run with the pinned model and Ollama version, use fresh paths and one writer. The first command resumes a matching partial run. The second requires a complete run and refuses to replace an archive.

```sh
python -m evals.temporal --output evals/runs/time-new.jsonl
python -m evals.temporal_report --from-run evals/runs/time-new.jsonl --archive evals/runs/time-new.json
```

A triple is one process and property in one language across all three formulations. All-correct requires both fields every time. Same-wrong-property requires the same incorrect property on three valid responses. Cross-language agreement compares canonical property labels even when both are wrong. The named variant gives a strong lexical cue. Units are explicit symbols, so this pilot does not test inference of missing units.

## Findings

Both languages miss the gate. Qwen extracts every explicit unit correctly. Of 33 property errors, 30 select duration and three select frequency for French interval questions. Every endpoint formulation receives the duration label in both languages. Only duration stays correct across all three formulations for each process.

In English, naming the property gives 12/12 correct. In French, even the phrase “période de conservation” receives the duration label in all three processes. The gap between languages applies to these particular templates. The three repetitions of each pattern are not independent linguistic evidence. Duration is a plausible broad description of many elapsed times. The prompt lists labels without defining when a more specific label takes precedence.

Keep this classifier experimental. A follow-up could compare the unchanged prompt with a short bilingual definition of each event pair and an explicit preference for the most specific applicable label. Test on unseen wordings, including questions that omit the relevant endpoints, and count abstentions separately.
