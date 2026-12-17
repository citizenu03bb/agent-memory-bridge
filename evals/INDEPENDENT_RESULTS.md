# Independent extraction · Qwen 4B

Only split is tested against the pilot gates. Each topic has one positive and one negative.

| Set | Lang | Arm | Topics | Hits | Verified | False | Pairs | Invalid | Gate |
|---|---|---|---|---|---|---|---|---|---|
| original | en | base | 12 | 8 | 7 | 2 | 6 | 0 | — |
| original | en | joint | 12 | 9 | 9 | 1 | 8 | 0 | — |
| original | en | passage-only | 12 | 9 | 9 | 0 | 9 | 0 | — |
| original | en | question-only | 12 | 10 | 10 | 1 | 9 | 0 | — |
| original | en | split | 12 | 10 | 10 | 0 | 10 | 0 | FAIL |
| original | fr | base | 12 | 10 | 10 | 1 | 9 | 0 | — |
| original | fr | joint | 12 | 12 | 12 | 3 | 9 | 0 | — |
| original | fr | passage-only | 12 | 10 | 10 | 0 | 10 | 0 | — |
| original | fr | question-only | 12 | 12 | 12 | 3 | 9 | 0 | — |
| original | fr | split | 12 | 10 | 10 | 0 | 10 | 0 | FAIL |
| new | en | base | 4 | 4 | 3 | 0 | 4 | 0 | — |
| new | en | joint | 4 | 4 | 4 | 1 | 3 | 0 | — |
| new | en | passage-only | 4 | 3 | 3 | 0 | 3 | 0 | — |
| new | en | question-only | 4 | 3 | 3 | 2 | 2 | 0 | — |
| new | en | split | 4 | 3 | 3 | 1 | 3 | 0 | FAIL |
| new | fr | base | 4 | 4 | 4 | 1 | 3 | 0 | — |
| new | fr | joint | 4 | 4 | 4 | 1 | 3 | 0 | — |
| new | fr | passage-only | 4 | 3 | 3 | 1 | 3 | 0 | — |
| new | fr | question-only | 4 | 3 | 3 | 1 | 3 | 0 | — |
| new | fr | split | 4 | 3 | 3 | 1 | 3 | 0 | FAIL |

## Exact fields per passage decision

A shared question is counted on both alternatives. Span includes negative passages.

| Set | Lang | Arm | N | Asked-property | Asked-unit | Observed-property | Observed-unit | Span |
|---|---|---|---|---|---|---|---|---|
| original | en | joint | 24 | 21 | 22 | 21 | 23 | 22 |
| original | en | split | 24 | 20 | 24 | 24 | 23 | 24 |
| original | fr | joint | 24 | 22 | 24 | 18 | 23 | 24 |
| original | fr | split | 24 | 22 | 24 | 21 | 22 | 24 |
| new | en | joint | 8 | 6 | 8 | 6 | 8 | 8 |
| new | en | split | 8 | 6 | 8 | 8 | 8 | 8 |
| new | fr | joint | 8 | 6 | 8 | 7 | 8 | 8 |
| new | fr | split | 8 | 6 | 8 | 7 | 8 | 8 |

## Cases with at least one error in a structured arm

Partial means accepted without the full reference span. Only the indicated half changes from joint in each crossover.

| Topic | Lang | Side | Base | Joint | Passage-only | Question-only | Split |
|---|---|---|---|---|---|---|---|
| 01 | en | negative | accept | accept | reject | accept | reject |
| 02 | en | positive | accept | reject | reject | reject | reject |
| 06 | en | positive | reject | reject | reject | accept | accept |
| 09 | en | positive | partial | reject | reject | reject | reject |
| 01 | fr | negative | accept | accept | reject | accept | reject |
| 02 | fr | positive | accept | accept | reject | accept | reject |
| 03 | fr | negative | reject | accept | reject | accept | reject |
| 04 | fr | negative | reject | accept | reject | accept | reject |
| 09 | fr | positive | accept | accept | reject | accept | reject |
| 14 | en | positive | partial | accept | reject | reject | reject |
| 14 | en | negative | reject | reject | reject | accept | accept |
| 15 | en | negative | reject | accept | reject | accept | reject |
| 14 | fr | positive | accept | accept | reject | reject | reject |
| 14 | fr | negative | accept | accept | accept | accept | accept |

## Resource use

Totals are measured. Per-decision means share one question across two passages. Cold estimates charge a full question per passage. Crossovers add no calls.

| Set | Lang | Arm | Calls | Capped | In | In/decision | In/cold | Out | Out/decision | Out/cold | Sec | Sec/decision | Sec/cold |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| original | en | base | 24 | 0 | 2847 | 118.62 | 118.62 | 317 | 13.21 | 13.21 | 75.44 | 3.14 | 3.14 |
| original | en | joint | 24 | 0 | 3375 | 140.62 | 140.62 | 960 | 40.0 | 40.0 | 166.49 | 6.94 | 6.94 |
| original | en | split | 36 | 0 | 3780 | 157.5 | 198.62 | 838 | 34.92 | 43.54 | 142.51 | 5.94 | 7.44 |
| original | fr | base | 24 | 0 | 3720 | 155.0 | 155.0 | 391 | 16.29 | 16.29 | 97.3 | 4.05 | 4.05 |
| original | fr | joint | 24 | 0 | 5256 | 219.0 | 219.0 | 1304 | 54.33 | 54.33 | 240.55 | 10.02 | 10.02 |
| original | fr | split | 36 | 0 | 6025 | 251.04 | 319.0 | 1028 | 42.83 | 54.38 | 174.62 | 7.28 | 9.34 |
| new | en | base | 8 | 0 | 947 | 118.38 | 118.38 | 99 | 12.38 | 12.38 | 22.47 | 2.81 | 2.81 |
| new | en | joint | 8 | 0 | 1123 | 140.38 | 140.38 | 312 | 39.0 | 39.0 | 54.43 | 6.8 | 6.8 |
| new | en | split | 12 | 0 | 1256 | 157.0 | 198.38 | 273 | 34.12 | 42.88 | 45.1 | 5.64 | 7.15 |
| new | fr | base | 8 | 0 | 1232 | 154.0 | 154.0 | 130 | 16.25 | 16.25 | 34.26 | 4.28 | 4.28 |
| new | fr | joint | 8 | 0 | 1744 | 218.0 | 218.0 | 414 | 51.75 | 51.75 | 74.51 | 9.31 | 9.31 |
| new | fr | split | 12 | 0 | 1998 | 249.75 | 318.0 | 334 | 41.75 | 53.0 | 56.9 | 7.11 | 9.1 |

Model qwen3:4b-instruct-2507-q4_K_M · Ollama 0.40.23 · Digest 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0
