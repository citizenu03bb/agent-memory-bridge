# E2c follow-up · candidate retrieval

Frozen cosine threshold: 0.6. Gains and losses compare top-three hits with French-aware TF-IDF.

## Calibration · 12 positives, 24 negatives

| Ranker | Top 1 | Top 3 | MRR | False returns | Gains | Losses |
|---|---:|---:|---:|---:|---:|---:|
| ASCII | 7 | 7 | 0.583 | 13 | 0 | 0 |
| French-aware | 7 | 7 | 0.583 | 13 | 0 | 0 |
| Gemma 0.40 | 11 | 11 | 0.917 | 12 | 5 | 1 |
| Gemma calibrated | 7 | 7 | 0.583 | 1 | 1 | 1 |

## Validation · 12 positives, 24 negatives

| Ranker | Top 1 | Top 3 | MRR | False returns | Gains | Losses |
|---|---:|---:|---:|---:|---:|---:|
| ASCII | 5 | 6 | 0.458 | 12 | 0 | 1 |
| French-aware | 6 | 7 | 0.542 | 12 | 0 | 0 |
| Gemma 0.40 | 12 | 12 | 1.000 | 13 | 5 | 0 |
| Gemma calibrated | 8 | 8 | 0.667 | 5 | 3 | 2 |

Validation gate: FAIL

- missing_detail: 5/12 false returns.
- unrelated: 0/12 false returns.

## Original E2c questions · 48 positives, 12 negatives

| Ranker | Top 1 | Top 3 | MRR | False returns | Gains | Losses |
|---|---:|---:|---:|---:|---:|---:|
| ASCII | 24 | 24 | 0.500 | 5 | 0 | 0 |
| French-aware | 24 | 24 | 0.500 | 5 | 0 | 0 |
| Gemma 0.40 | 42 | 42 | 0.875 | 4 | 18 | 0 |
| Gemma calibrated | 29 | 29 | 0.604 | 0 | 5 | 0 |

## Private aggregate · 31 neutral notes · 20 positives, 0 negatives

| Ranker | Top 1 | Top 3 | MRR | False returns | Gains | Losses |
|---|---:|---:|---:|---:|---:|---:|
| ASCII | 16 | 18 | 0.850 | — | 0 | 0 |
| French-aware | 17 | 18 | 0.875 | — | 0 | 0 |
| Gemma 0.40 | 15 | 15 | 0.750 | — | 1 | 4 |
| Gemma calibrated | 0 | 0 | 0.000 | — | 0 | 18 |

Exploratory historical check with no cutoff

- Top one: 20/20.
- Top three: 20/20.
- Highest target similarity: 0.593547.
- Nonempty results at the calibrated threshold: 0/20.
