# E3c · AmbigNQ development consensus

Positive means multiple interpretations. Invalid outputs count against recall.

| Method | Pos | Neg | TP | TN | FP | FN | Invalid | Sensitivity-% | Specificity-% | Balanced-% |
|---|---|---|---|---|---|---|---|---|---|---|
| rule | 50 | 50 | 1 | 50 | 0 | 49 | 0 | 2.0 | 100.0 | 51.0 |
| Qwen | 50 | 50 | 50 | 0 | 50 | 0 | 0 | 100.0 | 0.0 | 50.0 |
| Gemma | 50 | 50 | 50 | 1 | 49 | 0 | 0 | 100.0 | 2.0 | 51.0 |

| Both-correct | Qwen-only | Gemma-only | Neither | Exact-p |
|---|---|---|---|---|
| 50 | 0 | 1 | 49 | 1 |

## E3d · WildChat requests without reference labels

Positive means strong clarification need. These are decision rates, not accuracy.

| Lang | Method | N | Positive | Negative | Invalid | Positive-% |
|---|---|---|---|---|---|---|
| en | rule | 50 | 3 | 47 | 0 | 6.0 |
| en | Qwen | 50 | 27 | 23 | 0 | 54.0 |
| en | Gemma | 50 | 31 | 19 | 0 | 62.0 |
| fr | rule | 50 | 1 | 49 | 0 | 2.0 |
| fr | Qwen | 50 | 37 | 13 | 0 | 74.0 |
| fr | Gemma | 50 | 31 | 19 | 0 | 62.0 |

| Lang | Both-positive | Qwen-only-positive | Gemma-only-positive | Both-negative | Invalid-pairs |
|---|---|---|---|---|---|
| en | 23 | 4 | 8 | 15 | 0 |
| fr | 29 | 8 | 2 | 11 | 0 |

## Resources

| Task | Model | Lang | N | Capped | Input | Output | Seconds |
|---|---|---|---|---|---|---|---|
| ambig | Qwen | en | 100 | 0 | 7445 | 700 | 165.35 |
| ambig | Gemma | en | 100 | 0 | 7621 | 603 | 271.14 |
| wild | Qwen | fr | 50 | 0 | 4789 | 350 | 95.84 |
| wild | Qwen | en | 50 | 0 | 3716 | 424 | 96.35 |
| wild | Gemma | fr | 50 | 0 | 4497 | 300 | 159.37 |
| wild | Gemma | en | 50 | 0 | 3757 | 300 | 129.69 |

Separate blocks include server overhead. Model tokenizers differ.
