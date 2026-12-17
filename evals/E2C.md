# E2c · local retrieval protocol

Measure candidate ranking separately from reasoning, formatting and action selection. Bridge baseline `2952e2e`. No generative calls. No changes to production retrieval. No access to the 12 reserved E2 scenarios.

## Frozen design

The new bilingual collection has 24 short synthetic notes in one pool and 60 queries. Each intent has a literal query and a reformulation sharing zero tokens with its target under the bridge tokenizer. Every note competes with the other 23, including near topics. Twelve additional queries have no supported answer, including topical traps. The target is a single note ID, or abstention. The three English and French data files are fixed before ranking. Authors of the aliases also designed the examples. Treat alias performance as in-domain, not blind generalization. Report covered and uncovered reformulations separately.

1. **Lexical** uses the existing bridge TF-IDF vectors and query-term sum with the 0.1 lexical floor. Positive scores only.
2. **Aliases** adds a single non-recursive pass of case-insensitive, whole-phrase dictionary expansion before scoring. Added terms weigh half as much as original ones. No test IDs or expected outputs in the dictionary.
3. **Dense** uses a local all-MiniLM-L6-v2 ONNX encoder, attention-mask mean pooling, unit normalization and cosine similarity. Windows of 256 tokens with 48-token overlap, maximum similarity per document. No network downloads. Fixed minimum cosine 0.40, chosen before scoring. Report sensitivity at 0.30 and 0.50 without choosing a winner post hoc.
4. **Fallback** calls dense retrieval only if aliases returned no positive match. This preserves existing lexical rankings but cannot rescue a misleading positive hit.

Report top-1 and top-3 hits, reciprocal rank across retained candidates, false returns on unsupported queries, paired gains and losses, and warm query and indexing costs. Correct negative means no candidate. Inspect false positives separately: a document about backups may not answer a retention question. The controlled ranking task excludes graph expansion, pins, scope bonuses, tags and output budgets. It does not evaluate safe advice.

Secondary private check: use the same 20 local historical questions against a common pool of neutral notes only, with project scope applied before ranking. Keep private text, IDs, embeddings and per-query results out of the repo. Compare within this pool only. E0 used a different, federated pipeline. Treat a recall gain that also increases false returns as insufficient for automatic injection.

## Exploratory replication

After seeing the MiniLM language gap, add the already installed EmbeddingGemma via local Ollama on the same 60 synthetic queries only. Use raw input strings with no task-specific prompts, the same lexical rankers, and the same three cosine thresholds. No private requests to Ollama. Absolute scores need not be calibrated equally across encoders. Add a threshold-free top-three diagnostic for positive reformulations to distinguish candidate ordering from threshold losses. It always returns candidates and is not an abstention policy. The languages cover different topics, so a language split does not establish a causal language effect.

## Reproduction

The [results](E2C_RESULTS.md) come from [MiniLM](e2c-minilm.json) and [EmbeddingGemma](e2c-gemma.json). Keep the 12 E2 holdouts sealed. The synthetic rows store only IDs, rankings, cosine scores, timings and query metadata. Historical metrics are aggregate only and cannot be reconstructed without the private manifest and local store. No vector index is saved.

From the checkout root with the development environment installed, replay both archives without models or network:

```sh
.venv/bin/python -m evals.e2c_report
```

To collect fresh data, use Python 3.13 with the bridge installed and the following optional dependencies available. The archive records NumPy 2.5.5, tokenizers 0.23.3, ONNX Runtime 1.28.0 and hashes of the local ONNX model and tokenizer. The second encoder uses NumPy and an existing local Ollama installation with embeddinggemma:latest. Run against an empty output path. No model is downloaded by the scripts.

```sh
python -m evals.e2c --model ~/.cache/chroma/onnx_models/all-MiniLM-L6-v2/onnx --output evals/runs/mini-new.json
python -m evals.e2c --ollama --output evals/runs/gemma-new.json
python -m evals.e2c_report --mini evals/runs/mini-new.json --gemma evals/runs/gemma-new.json
```

Append `--history /path/to/private-cases` to the MiniLM command only for the optional historical aggregate. Use the same input format as E0. Each project pool includes its own neutral notes and shared neutral notes. Rank title and body, excluding YAML. No ID or slug is appended to the query. Synthetic notes use the text column alone. A synthetic query is marked expanded if the dictionary adds at least one token, regardless of target. MRR assigns zero to missing targets. All negative queries are excluded from positive denominators.

The primary comparison uses a fixed cosine threshold of 0.40. Timing is descriptive, not a production benchmark. Both rankers calculate scores for the full eligible pool so the fallback can be replayed. A deployed fallback could skip embedding when alias search yields candidates. Data loading and initialization are outside warm timings. Lexical indexing builds a pool per query language. For synthetic data the two pools are identical. Cosines are archived to six decimal places. Ties break by ID. The original bridge tokenizer extracts ASCII word fragments of at least three characters. Accents can split French terms and two-letter terms like TV are dropped from the index. The alias matcher still recognizes TV as a query trigger. This limits the lexical comparison.

## Interpretation

- MiniLM retrieved 15/24 zero-overlap paraphrases at rank three. It returned at least one candidate for every unsupported French query. The two MiniLM runs produced identical synthetic rankings and recorded cosine scores.
- EmbeddingGemma recovered 18/24 paraphrases, including 7/10 with no dictionary expansion. Four of twelve unsupported queries still received suggestions. At 0.50, no false returns occurred in these twelve cases, but only 12/24 paraphrases were recovered. This threshold sweep is descriptive.
- The alias fallback kept weak lexical hits and increased false returns. MiniLM also lost seven historical targets at 0.40. Lowering its threshold to 0.30 traded one target for another. EmbeddingGemma was not evaluated on private data.
- Keep production retrieval unchanged. A useful next experiment is explicit semantic exploration with evidence IDs, on independently authored French queries and hard negatives. Require both a private paired evaluation and calibration on separate development examples before considering automatic inclusion. The synthetic corpus is small and manually constructed. No inference about user decisions, LLM performance or token savings follows from candidate rankings.
