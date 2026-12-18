# R5 · assisted review from record to retrieval

[Protocol](R5.md) · Python 3.13.2 · package SHA-256 b1e6bdfa25deb043d56f8b5ddbb5f225f1fcc513b09df23599d5cfcd963b7c81 . Each arm uses the same histories. Reviewed uses simulated, reference-informed decisions.

| Suite | Arm | Queries | Correct | Empty | Stale-any | Stale-first | Flagged-first | Signal | ID-shown |
|---|---|---|---|---|---|---|---|---|---|
| E4 | Off | 44 | 16 | 0 | 24 | 24 | 0 | 0 | 0 |
| E4 | Pending | 44 | 16 | 0 | 24 | 24 | 20 | 24 | 24 |
| E4 | Reviewed | 44 | 40 | 0 | 4 | 4 | 0 | 0 | 0 |
| E5ter | Off | 4 | — | 0 | 0 | 0 | 0 | 0 | 0 |
| E5ter | Pending | 4 | — | 0 | 0 | 0 | 0 | 0 | 0 |
| E5ter | Reviewed | 4 | — | 0 | 0 | 0 | 0 | 0 | 0 |
| E4bis | Off | 11 | — | 0 | 5 | 5 | 0 | 0 | 0 |
| E4bis | Pending | 11 | — | 0 | 5 | 5 | 5 | 5 | 5 |
| E4bis | Reviewed | 11 | — | 0 | 2 | 0 | 0 | 0 | 0 |

Correct uses the E4 first-choice or conflict rubric. Flagged-first counts stale first choices touching a pending pair. Signal and ID-shown count responses. Pending preserved all ranked entries, pin omissions and omission counts. No automatic links or duplicate proposals were observed.

## Review burden and incremental context

| Suite | Arm | Writes | Pairs | Peak | Accepted | Rejected | Overrides | Brief-B | Notice-B | Review-B | Total-B |
|---|---|---|---|---|---|---|---|---|---|---|---|
| E4 | Off | 68 | 0 | 0 | 0 | 0 | 0 | 17910 | 0 | 0 | 17910 |
| E4 | Pending | 68 | 24 | 2 | 0 | 0 | 0 | 20626 | 2160 | 0 | 22786 |
| E4 | Reviewed | 68 | 24 | 1 | 24 | 0 | 0 | 15754 | 2160 | 32238 | 50152 |
| E4ter | Off | 44 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| E4ter | Pending | 44 | 14 | 1 | 0 | 0 | 0 | 0 | 1246 | 0 | 1246 |
| E4ter | Reviewed | 44 | 14 | 1 | 14 | 0 | 0 | 0 | 1246 | 18700 | 19946 |
| E5ter | Off | 16 | 0 | 0 | 0 | 0 | 0 | 4995 | 0 | 0 | 4995 |
| E5ter | Pending | 16 | 0 | 0 | 0 | 0 | 0 | 4995 | 0 | 0 | 4995 |
| E5ter | Reviewed | 16 | 0 | 0 | 0 | 0 | 0 | 4995 | 0 | 0 | 4995 |
| E4bis | Off | 16 | 0 | 0 | 0 | 0 | 0 | 7067 | 0 | 0 | 7067 |
| E4bis | Pending | 16 | 6 | 4 | 0 | 0 | 0 | 7845 | 445 | 0 | 8290 |
| E4bis | Reviewed | 16 | 5 | 1 | 5 | 0 | 1 | 5906 | 445 | 7053 | 13404 |

Peak is per history. Total includes brief and incremental review outputs only. Review includes inspection, source reads and decision. No human time or agent tokens inferred.

## Local wall time in milliseconds

| Arm | Operation | Calls | Median | P95 |
|---|---|---|---|---|
| Off | record | 144 | 2.179 | 4.56 |
| Off | brief | 59 | 1.331 | 4.672 |
| Pending | record | 144 | 3.517 | 7.808 |
| Pending | brief | 59 | 1.404 | 4.677 |
| Reviewed | record | 144 | 3.748 | 7.827 |
| Reviewed | brief | 59 | 1.385 | 4.338 |
| Reviewed | review | 43 | 2.641 | 3.644 |

E4 ter exact final relationships (Off, Pending, Reviewed) were 8/22, 8/22, 22/22.

E5 ter critical excerpt slots per query (8 possible) and distinct requirements across both queries per task (4 possible) follow in arm order. 6/8 and 4/4, 6/8 and 4/4, 6/8 and 4/4.

Historical [E5 ter](E5TER_RESULTS.md) Codex totals including cached input were A 148780, B 151435, C 166368. These were different sessions and fixtures. No new agent runs. Bytes here cannot establish agent token savings.

## Interpretation

On the five edited histories, pending pairs flagged 5 of 5 stale first choices. After 5 simulated approvals (1 overrides), 0 stale choices ranked first and 2 responses quoted obsolete notes. Brief bytes saved against Off were 1161. Notices and review outputs cost 7498 bytes.

Tiny stores, known examples and blind model labels limit inference. Keep explicit decisions. Measure actual review effort and repeated reuse on unseen histories before claiming net savings.
