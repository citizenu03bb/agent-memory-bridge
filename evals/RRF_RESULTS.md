# RRF and abstention · results

Frozen minimum gaps: margin=0.24, guarded=0.24

## Ranking before abstention

Only positives contribute. Gains and losses compare top-three hits with dense alone.

| Set | Positives | Method | Top 1 | Top 3 | MRR | Gains | Losses |
|---|---:|---|---:|---:|---:|---:|---:|
| Fresh | 12 | lexical | 11 | 11 | 0.917 | 0 | 1 |
| Fresh | 12 | dense | 12 | 12 | 1.000 | 0 | 0 |
| Fresh | 12 | rrf60 | 12 | 12 | 1.000 | 0 | 0 |
| Fresh | 12 | rrf10 | 12 | 12 | 1.000 | 0 | 0 |
| Fresh | 12 | rrf1 | 12 | 12 | 1.000 | 0 | 0 |
| Prior validation | 12 | lexical | 6 | 7 | 0.542 | 0 | 5 |
| Prior validation | 12 | dense | 12 | 12 | 1.000 | 0 | 0 |
| Prior validation | 12 | rrf60 | 11 | 12 | 0.958 | 0 | 0 |
| Prior validation | 12 | rrf10 | 11 | 12 | 0.958 | 0 | 0 |
| Prior validation | 12 | rrf1 | 11 | 12 | 0.958 | 0 | 0 |
| Calibration | 12 | lexical | 7 | 7 | 0.583 | 0 | 5 |
| Calibration | 12 | dense | 11 | 12 | 0.944 | 0 | 0 |
| Calibration | 12 | rrf60 | 10 | 12 | 0.917 | 0 | 0 |
| Calibration | 12 | rrf10 | 10 | 12 | 0.917 | 0 | 0 |
| Calibration | 12 | rrf1 | 10 | 12 | 0.917 | 0 | 0 |
| Paraphrase | 24 | lexical | 0 | 0 | 0.000 | 0 | 19 |
| Paraphrase | 24 | dense | 19 | 19 | 0.823 | 0 | 0 |
| Paraphrase | 24 | rrf60 | 16 | 19 | 0.750 | 0 | 0 |
| Paraphrase | 24 | rrf10 | 16 | 19 | 0.750 | 0 | 0 |
| Paraphrase | 24 | rrf1 | 16 | 19 | 0.750 | 0 | 0 |
| Private | 20 | lexical | 17 | 18 | 0.875 | 0 | 2 |
| Private | 20 | dense | 20 | 20 | 1.000 | 0 | 0 |
| Private | 20 | rrf60 | 19 | 20 | 0.975 | 0 | 0 |
| Private | 20 | rrf10 | 19 | 20 | 0.975 | 0 | 0 |
| Private | 20 | rrf1 | 19 | 20 | 0.975 | 0 | 0 |

## Returning at most one RRF-60 candidate

Correct, wrong and abstained partition positives. Detail and unrelated are negative returns.

| Set | Policy | Correct | Wrong | Abstained | Detail | Unrelated | False returns | Fresh gate |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Fresh | always | 12 | 0 | 0 | 12 | 12 | 24/24 | FAIL |
| Fresh | absolute | 12 | 0 | 0 | 8 | 0 | 8/24 | FAIL |
| Fresh | margin | 12 | 0 | 0 | 8 | 0 | 8/24 | FAIL |
| Fresh | guarded | 11 | 0 | 1 | 8 | 0 | 8/24 | FAIL |
| Prior validation | always | 11 | 1 | 0 | 12 | 12 | 24/24 | — |
| Prior validation | absolute | 8 | 0 | 4 | 5 | 0 | 5/24 | — |
| Prior validation | margin | 8 | 0 | 4 | 6 | 0 | 6/24 | — |
| Prior validation | guarded | 5 | 0 | 7 | 3 | 0 | 3/24 | — |
| Calibration | always | 10 | 2 | 0 | 12 | 12 | 24/24 | — |
| Calibration | absolute | 7 | 0 | 5 | 1 | 0 | 1/24 | — |
| Calibration | margin | 3 | 0 | 9 | 1 | 0 | 1/24 | — |
| Calibration | guarded | 3 | 0 | 9 | 0 | 0 | 0/24 | — |
| Paraphrase | always | 16 | 8 | 0 | — | — | — | — |
| Paraphrase | absolute | 4 | 0 | 20 | — | — | — | — |
| Paraphrase | margin | 2 | 0 | 22 | — | — | — | — |
| Paraphrase | guarded | 0 | 0 | 24 | — | — | — | — |
| Private | always | 19 | 1 | 0 | — | — | — | — |
| Private | absolute | 0 | 0 | 20 | — | — | — | — |
| Private | margin | 0 | 0 | 20 | — | — | — | — |
| Private | guarded | 0 | 0 | 20 | — | — | — | — |

## Fresh set · first candidates by intent

IDs follow rrf.tsv. A dash denotes no candidate. The last three columns use the guarded policy.

| Target | Lexical | Dense | RRF | Supported | Missing detail | Unrelated |
|---|---|---|---|---|---|---|
| 01 | 01 | 01 | 01 | 01 | 01 | — |
| 02 | 02 | 02 | 02 | 02 | — | — |
| 03 | 03 | 03 | 03 | 03 | 03 | — |
| 04 | 04 | 04 | 04 | 04 | 04 | — |
| 05 | 05 | 05 | 05 | 05 | — | — |
| 06 | 06 | 06 | 06 | 06 | 06 | — |
| 07 | 07 | 07 | 07 | 07 | — | — |
| 08 | 08 | 08 | 08 | 08 | 08 | — |
| 09 | 09 | 09 | 09 | 09 | 09 | — |
| 10 | 10 | 10 | 10 | 10 | 10 | — |
| 11 | 11 | 11 | 11 | 11 | 11 | — |
| 12 | — | 12 | 12 | — | — | — |
