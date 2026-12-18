# E4 bis · non-blocking review on real histories

Freeze before annotation at dab5c3a. Five manually selected histories from 16 distinct neutral notes, one claim per note in the original language, four English histories and one French. Select related arrivals covering changing state and coexisting facts. Paraphrase, remove personal identifiers, system names and paths, and mark the salient value with backticks as in E4. Keep arrival order and date precision at day resolution. Each arrival has a manually supplied topical retrieval query. These are real events in edited form, not a random sample or user query logs.

## Independent machine reference

Two separate local models (Qwen 3 4B Instruct and Gemma 4 E4B) label every earlier/later pair within a history, in independent stateless calls. Show the two anonymized claims in arrival order only. Hide queries, date, other pairs, peer labels, detector proposals and source metadata. Use the same fixed definitions, constrained JSON and randomized order. No tuning or adjudication. A replacement makes the older claim unsafe as *current* guidance. Conflict means mutually incompatible claims without an established resolution. Compatible covers coexistence or independent subjects. Unclear, invalid and disagreements stay unscored. Report agreement and sensitivity to each model. These labels are independent of the evaluated detector, not human ground truth.

## Queue and endpoints

Only after annotation, replay each prefix with the E4 detector and unlinked brief. Emit each proposed edge once as a sidecar for review. Do not write links or filter, reorder or annotate brief entries. Verify equality against a fresh unlinked CLI run. Compare typed replacement detection with candidate coverage (either proposed type can prompt review). Count all proposed reviews, unscored reviews, exact types and compatible false alarms. Score older-to-newer replacement needs once per arriving note and affected predecessor, excluding already replaced predecessors from the incremental denominator. Report stale top-ranked sources and whether the queue identifies them. No claims about actual user decisions. Do not infer safety from unchanged retrieval. Withhold all private text, source IDs, per-note dates, prompts, response logs and reversible mappings from Git.

## Reproduction and privacy

Replay [the report](E4BIS_RESULTS.md) from the [de-identified decisions](e4bis.json) without the private sources or Ollama.

```sh
python -m evals.e4bis_report | cmp - evals/E4BIS_RESULTS.md
```

The archive contains only model configuration, language, same-day indicators, anonymous within-history positions, label triples, visible ranks and proposals. The sequence lengths and languages may still be recognizable to someone with the originals. Do not publish the private directory. The archive supports rescoring, not independent checking of the original claims or regenerating the private calls.

For an authorized local replay the [runner](e4bis.py) reads ignored evals/runs/e4bis/input.json as a list of objects with lang and notes. Each note is a triple of ISO day, edited claim and query. Prepare it manually in arrival order. Only edited claim text is passed to the loopback Ollama server, with temperature zero, seed 42, CPU, context 1024, generation cap 32 and Gemma thinking disabled. Use one writer, pinned model digests and server version. The first command resumes matching logs. The second requires complete labels for all three models, independently replays the brief and emits only the reduced archive.

```sh
umask 077
python -m evals.e4bis annotate
python -m evals.e4bis export > evals/runs/e4bis/replay.json
python -m evals.e4bis_report evals/runs/e4bis/replay.json
```

## Reading the metrics

Each query follows an arrival after the first. Each history has its own disposable project. The queue retains the frozen E4 proposal heuristic including its internal candidate pruning and strict later-day test. Only the new edge enters the queue. No pending edge enters the retrieval graph. Compare all returned entries and omission counts with the baseline. This tests isolation by construction, not a human response to a warning.

- **Reviews** counts proposals, including unscored ones. Exact requires a correct type and direction. Compatible flags are unnecessary reviews according to the given reference.
- **New** counts the first decisive replacement per older note. Prompted counts those pairs flagged at that arrival regardless of type. Typed requires a correctly directed supersedes. A disagreement never supplies a replacement label. An earlier unscored pair may therefore delay detection in the reference.
- **Exposed** counts queries quoting at least one source already labeled replaced. First counts such sources at rank one, covered counts how often that first source had a timely review prompt, and unknown counts first sources with unresolved labels and no established replacement. These are source exposure proxies. Rank one need not be the instruction a user would act on.

## Exploratory sensitivity extension

The primary two-model run yielded 18 agreements, all compatible. After seeing this result, freeze a separate sensitivity analysis before calling Ministral 3B. Label all 24 pairs with the identical prompt and no peer responses, detector output or selection by disagreement. Preserve the original two-model reference without adjudication. Also show strict majority (at least two matching decisive labels) and Ministral alone. This is post hoc model sensitivity, not an independent replication or a human reference.

## Findings

The [results](E4BIS_RESULTS.md) contain 72 valid independent local calls. Qwen assigns compatible to every pair. Gemma assigns replace to six and compatible to 18. Ministral assigns conflict to 23 and compatible to one. All six primary disagreements have three different labels. Neither the primary agreement set nor the exploratory majority contains any agreed replacement. **Replacement recall is undefined.** Zero observed stale exposures under agreement cannot be read as zero risk.

Nine proposals across 11 arrivals are all disputes. Four involve agreed compatible claims, five lack a decisive reference. All 11 brief responses match the baseline in returned entries and omission count. This preserves access but does not demonstrate any improvement in decisions. Under Gemma alone, six replacement pairs correspond to five distinct predecessors and all five get review prompts at the first qualifying arrival. None gets the right relation type. This is a sensitivity result only.

An exploratory date audit found 21/24 pairs share a calendar day, including all six Gemma replacements. E4 requires strictly different ISO days and an explicit change cue for supersedes. More precise timestamps alone would not satisfy the cue requirement. Arrival order also cannot prove effective order for late imports. No rule was changed after annotation.

The data are small and clustered. One six-note French history contributes 15/24 pairs. Edited claims and authored queries may simplify retrieval and omit qualifications. Without a trusted reference, keep the queue experimental. Next use independent human review of all 24 blinded pairs with evidence of effective time, scope and whether both claims remain usable. Include agreed negatives to check common errors. Freeze labels before changing the detector or measuring downstream decisions.
