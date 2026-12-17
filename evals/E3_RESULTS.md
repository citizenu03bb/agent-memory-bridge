# E3 · external English references

ClariQ high (3–4) and temp are primary. Extremes uses only levels 1 and 4. Any uses levels 2–4 as positive. Invalid decisions count against recall and are listed separately.

| Target | Method | Pos | Neg | TP | TN | FP | FN | Invalid | Sensitivity-% | Specificity-% | Balanced-% |
|---|---|---|---|---|---|---|---|---|---|---|---|
| high | rule | 50 | 50 | 24 | 37 | 13 | 26 | 0 | 48.0 | 74.0 | 61.0 |
| high | Qwen | 50 | 50 | 29 | 27 | 23 | 21 | 0 | 58.0 | 54.0 | 56.0 |
| high | Gemma | 50 | 50 | 41 | 22 | 28 | 9 | 0 | 82.0 | 44.0 | 63.0 |
| extremes | rule | 25 | 25 | 17 | 22 | 3 | 8 | 0 | 68.0 | 88.0 | 78.0 |
| extremes | Qwen | 25 | 25 | 18 | 14 | 11 | 7 | 0 | 72.0 | 56.0 | 64.0 |
| extremes | Gemma | 25 | 25 | 24 | 16 | 9 | 1 | 0 | 96.0 | 64.0 | 80.0 |
| any | rule | 75 | 25 | 34 | 22 | 3 | 41 | 0 | 45.33 | 88.0 | 66.67 |
| any | Qwen | 75 | 25 | 41 | 14 | 11 | 34 | 0 | 54.67 | 56.0 | 55.33 |
| any | Gemma | 75 | 25 | 60 | 16 | 9 | 15 | 0 | 80.0 | 64.0 | 72.0 |
| temp | rule | 50 | 50 | 22 | 29 | 21 | 28 | 0 | 44.0 | 58.0 | 51.0 |
| temp | Qwen | 50 | 50 | 23 | 36 | 14 | 27 | 0 | 46.0 | 72.0 | 59.0 |
| temp | Gemma | 50 | 50 | 32 | 34 | 16 | 18 | 0 | 64.0 | 68.0 | 66.0 |

## ClariQ positive decisions by level, out of 25

| Method | L1 | L2 | L3 | L4 |
|---|---|---|---|---|
| rule | 3 | 10 | 7 | 17 |
| Qwen | 11 | 12 | 11 | 18 |
| Gemma | 9 | 19 | 17 | 24 |

## Paired correctness and two-sided exact sign test

| Target | Both | Qwen-only | Gemma-only | Neither | p |
|---|---|---|---|---|---|
| high | 45 | 11 | 18 | 26 | 0.2649 |
| extremes | 29 | 3 | 11 | 7 | 0.05737 |
| any | 51 | 4 | 25 | 20 | 0.0001037 |
| temp | 51 | 8 | 15 | 26 | 0.21 |

## Resource totals for 100 calls per row

| Task | Model | Capped | Input | Output | Seconds |
|---|---|---|---|---|---|
| clariq | Qwen | 0 | 6620 | 847 | 165.05 |
| clariq | Gemma | 0 | 6710 | 600 | 244.79 |
| temp | Qwen | 0 | 7012 | 700 | 164.16 |
| temp | Gemma | 0 | 7093 | 600 | 273.15 |

Timing includes Ollama overhead. Tokenizers differ between models.
