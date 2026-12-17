# Answerability · local pilot

## Frozen protocol

At bridge revision `bfb792b`, test whether the first retrieved passage contains the requested fact. The task is passage sufficiency, independent of world knowledge. No answer generation beyond copying a supporting span. No private inputs, online judge, new embeddings, model downloads, production changes or access to the reserved E2 set.

- Reuse the RRF evaluation's 36 synthetic queries with their archived top-ranked passages. RRF and dense have the same first candidate on the 12 supported and 12 missing-detail cases. Preserve the RRF selection on unrelated questions for direct comparison to the former guarded policy. Report supported hits out of 12, false returns on 12 topical negatives and 12 unrelated negatives. Keep the existing operating target of at least 11 supported returns and at most one false return out of 24.
- For each of the 12 topics, write a second passage that answers the missing-detail question instead of the original question. Hold both question texts fixed, yielding 24 additional decisions. These are controlled interventions on the reader, without retrieval. A matched pair succeeds only if the supported passage is accepted and the unsupported passage is rejected. This counters always-yes, always-no and question-only shortcuts. A topic succeeds when both pairs do. Six topics are English and six French.
- Use Gemma 3 270M, Qwen 3 0.6B and Qwen 3 4B Instruct on CPU via loopback Ollama. Same prompt and JSON schema for each. One isolated call per item, deterministic shuffled order, temperature 0, seed 42, context 1024, generation cap 128, Qwen 0.6B thinking off. No retry or voting. Do not send labels, candidate ranks, other passages or reference spans. 60 calls per model.
- Measure three quantities separately. First, the raw boolean in a schema-valid response. Second, a strict gate requiring yes plus a nonempty contiguous quote from the passage (Unicode NFC, whitespace and case normalized). Third, count how many accepted positives quote the annotated distinguishing substring. The last measure is an offline audit only. Literal copying does not establish that the quoted fact answers the question. Invalid outputs fail closed, are counted separately and cannot earn paired success. A no with a nonempty quote is an instruction violation. Record length stops, tokens, elapsed time and errors by language.
- Prefer the quote gate for the primary acceptance check. Require the previous operating target, at least 22/24 successful matched pairs, and no accepted positive missing its reference substring before considering a larger trial. These are pilot criteria, not permission to deploy.

## Reproduction

[Results](ANSWERABILITY_RESULTS.md) · [compact archive](answerability.json) · [paired passages and reference spans](answerability.tsv)

Run from the checkout root with the development environment installed. Recompute the report without inference:

```sh
.venv/bin/python -m evals.answerability_report
```

For a new pilot, install the three model names from the report on local Ollama. The script does not download weights. Choose fresh paths for both files:

```sh
.venv/bin/python -m evals.answerability --output evals/runs/sufficiency.jsonl
.venv/bin/python -m evals.answerability_report --from-run evals/runs/sufficiency.jsonl --archive evals/runs/sufficiency.json
```

The runner uses the repository's existing loopback client. Run a single writer. Each completed call is appended and synced. To resume, repeat with the same output path and unchanged model digests, prompts, schema and settings. After inspecting an interrupted write, remove an incomplete last line before resuming. Compaction checks each prompt, signature, model/case combination and row count. The archive stores prompts once and joins raw output by model and case ID. The input fingerprint covers model settings, source data hashes and all prompts.

## Interpretation guide

- On the 36 original tasks, compare with the earlier guarded margin. No new retrieval calibration is performed. A false return is an unsupported passage the policy accepted. It is not necessarily a hallucinated generated answer.
- The complete set has 24 positives, 24 topical negatives and 12 unrelated negatives. Each language contributes half of each category. The two questions on each topic exchange positive and negative roles when the passage changes. A pair scores only when the reader accepts the right passage and rejects the other one for the same question. The 12 topics, rather than 60 independent trials, are the appropriate unit for assessing breadth.
- The raw and copied policies use the same call. The comparison measures postprocessing, not the effect of asking for a quote. A copied yes on a negative is a false return even if the quote is genuine. A supported yes without a valid quote is a miss under the copied policy. The span check is purposely narrow. It can penalize a shorter sufficient quote, and copying the entire passage can satisfy it. The model never sees the expected substring as a separate field.
- Case suffix a denotes the original, b the alternate. For topic 01, size refers to file size in MB and width to pixels. The wording “size” can be ambiguous. This is a small manual corpus of single sentences with a shared English instruction, even on French examples. It does not measure long-note extraction, changes of scope or validity, private task accuracy, or agent-level decisions. No automatic use is authorized by passing a pilot gate.

## Findings

All 180 outputs were schema-valid with zero length stops. On the original 36 tasks, Qwen 4B Instruct kept 11/12 supported passages and reduced false returns from 8/24 for the earlier guarded margin to 1/24. It met that subset's operating point. Gemma 270M accepted every unsupported passage before quote verification. Qwen 0.6B retained only 4/12 supported passages on that subset.

Across all 60 examples, Qwen 4B Instruct accepted 23/24 supported passages and 4/36 unsupported passages. All four false returns copied real text. The model gave a refresh interval for elapsed rebuild time, radio frequency for transmission interval, browser name for an administrator credential, and image width for file size. The last case has ambiguous wording. Even treating that case as correct would give only 20/24 matched pairs, below the required 22. It also quoted the number 28 without the unit for topic 11. Keep the preset span criterion unchanged.

Qwen 0.6B accepted one unsupported passage but missed 13/24 supported ones. It kept 2/12 French positives and 9/12 English positives with an English instruction. Language and topic differ together. Gemma 270M benefited from checking copied text, yet 18/36 unsupported passages survived. The quote check changed neither Qwen model's decisions. No model met the full gate.

Use these findings as evidence for further development, not as permission for automatic injection. A useful next test would require explicit identification of the requested property and the property that a cited value describes, with units where applicable. Use new examples and separate English and French prompts. Preserve the current labels and avoid tuning on these 12 topics.
