# RRF and abstention · protocol

Bridge revision `22f46bb`. Evaluation only. No generator, production behavior change or access to the reserved E2 scenarios.

## Frozen design

**Ranking.** Compare current TF-IDF, unfiltered local EmbeddingGemma and reciprocal rank fusion. Use the same scoped documents in all arms. TF-IDF returns positive matches only. Use one-based ranks, depth 10 per list and equal weights. Sum 1/(60 + rank) over lists containing the document. Break ties by dense rank then ID. As sensitivity checks only, vary the constant to 1 and 10 at the same depth. Measure top-one hits, top-three hits and mean reciprocal rank on positives before abstention. Report paired top-three gains and losses against unfiltered dense retrieval. RRF cannot retrieve beyond its input lists.

**Abstention.** Decide whether to surface the first candidate only, without modifying its rank. Compare always returning RRF's first result, the previous 0.60 absolute cutoff applied to that result, a calibrated relative margin and a guarded margin. The margin is the candidate cosine minus the best competing cosine. A negative margin indicates disagreement with the dense winner. Reject ties, empty rankings and pools with fewer than two documents for margin policies. The guarded policy additionally requires lexical and dense rank-one agreement and checks whether questions asking for a quantity have a numeric expression in the candidate. Recognize digits and English/French number words one to twelve. This is a coarse evidence check, not an entailment model. No labels or expected IDs enter either decision.

**Calibration.** Use only archived E2c2 calibration (12 positives, 24 negatives), independently for each margin policy. Try minimum positive margins 0.00 to 2.00 in steps of 0.01, inclusive. Keep thresholds with at most one negative accepted. Maximize correct top-one returns, then minimize wrong positive returns, then prefer the smallest threshold. Do not select on any later set. Reject all if no eligible threshold exists.

**Validation.** Replay E2c2 validation (already seen) and the original E2c paraphrases. Primary check on new bilingual near-topic pairs in `rrf.tsv`: 12 new notes, 12 supported questions, 12 missing-detail traps and 12 unrelated requests. Each question competes against all 12 new notes. Some positives ask for numbers. The target is at most one false return out of 24, no incorrect positive returns, and at least as many correct positive returns as lexical top one. No retuning. Count false returns by type, positive abstentions and correct positive returns. The additional 20 private historical questions are positive-only. They can test retention but cannot establish safe abstention. Report aggregate metrics only.

**Execution.** Reuse the archived cosine matrices for E2c and E2c2. Collect new and historical embeddings through the existing loopback-only encoder, same installed model digest, window settings, and scoped neutral pool. Do not save private vectors, text or IDs. Only the aggregate historical block requires the private manifest. All measurements concern candidates, not verified answers.

## Reproduction

[Results](RRF_RESULTS.md) · [new topics](rrf.tsv) · [archived inputs and private aggregate](rrf.json)

From the repository root, recompute the full synthetic report offline. No model or personal store is needed.

```sh
.venv/bin/python -m evals.rrf_report
```

To collect fresh synthetic embeddings with the installed E2c2 EmbeddingGemma digest on local Ollama, choose a new output file:

```sh
.venv/bin/python -m evals.rrf --output evals/runs/rrf-new.json
.venv/bin/python -m evals.rrf_report --input evals/runs/rrf-new.json
```

For the optional private check, append `--history /path/to/manifest` to collection only with permission to process private notes locally. Use the E0 manifest format. This sends queries and eligible neutral note titles and bodies to the local Ollama service on 127.0.0.1:11434. Windows, scope filtering, digest validation and privacy constraints follow [E2c2](E2C2.md). The collector saves no private text, IDs, embeddings or individual scores. Private comparison requires the same live notes and manifest. The offline report displays the saved aggregate.

The report checks input hashes, verifies the encoder digest and recalculates both calibration choices. The two margin policies each selected 0.24. Rank sensitivity uses the same inputs and does not change the policies. Negative returns are suggestions on unsupported requests, not generated hallucinations. The lexical and quantity checks are intentionally simple. For example, the presence of a number does not show that it answers the question. A French article can be read as a number. The new questions are manually authored and often reuse the vocabulary of their note.

## Findings and decision

- On the new 12 positive tasks, dense and RRF both ranked 12/12 first. On 20 historical tasks, dense ranked 20/20 first versus 19/20 for RRF and 17/20 for lexical. RRF and dense both retained all 20 in the top three. On the 24 E2c paraphrases, RRF lost three first positions versus dense. None of the three fusion constants improved the top-one count over dense on any of the evaluation sets.
- The absolute and margin policies each accepted all 12 supported requests and 8/24 unsupported ones on the new set. The guard dropped one correct suggestion without removing any of those eight false returns. Every false return concerned a missing detail. In topic 03, the note says how often the index is rebuilt, but the question asks how long rebuilding takes. A strong topic match and an explicit time expression still fail to establish duration.
- All three selective policies withheld every historical result. No historical negative queries were available. A perfect positive-only ranking cannot establish safe automatic inclusion. Do not deploy the proposed fusion or gates. Keep current lexical behavior. For explicitly requested exploration, dense ranking alone is the simpler candidate. Future testing should distinguish the requested attribute from the attribute supported by an exact passage. Do not calibrate against this new validation set.
