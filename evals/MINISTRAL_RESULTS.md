# Ministral screening · frozen 112 questions

| Model | Valid | Mean-balanced-% |
|---|---|---|
| Qwen | 112 | 73.958 |
| Gemma | 112 | 78.125 |
| Ministral | 112 | 35.938 |

Include Ministral in transfer: False

| Lang | Model | Pass/48 | Reject/8 | Invalid | Balanced-% | Matched/4 | Gate | Capped |
|---|---|---|---|---|---|---|---|---|
| en | Qwen | 47 | 8 | 0 | 98.96 | 3 | FAIL | 0 |
| en | Gemma | 48 | 5 | 0 | 81.25 | 2 | FAIL | 0 |
| en | Ministral | 5 | 7 | 0 | 48.96 | 0 | FAIL | 0 |
| fr | Qwen | 47 | 0 | 0 | 48.96 | 0 | FAIL | 0 |
| fr | Gemma | 48 | 4 | 0 | 75.0 | 3 | FAIL | 0 |
| fr | Ministral | 16 | 1 | 0 | 22.92 | 0 | FAIL | 0 |

| Lang | Reference | Both-correct | Reference-only | Ministral-only | Both-wrong |
|---|---|---|---|---|---|
| en | Qwen | 12 | 43 | 0 | 1 |
| en | Gemma | 10 | 43 | 2 | 1 |
| fr | Qwen | 16 | 31 | 1 | 8 |
| fr | Gemma | 17 | 35 | 0 | 4 |

| Lang | Model | Set | Specific-pass | Specific-reject | Specific-invalid | Ambig-pass | Ambig-reject | Ambig-invalid |
|---|---|---|---|---|---|---|---|---|
| en | Qwen | prior | 44 | 0 | 0 | 0 | 4 | 0 |
| en | Qwen | fresh | 3 | 1 | 0 | 0 | 4 | 0 |
| en | Gemma | prior | 44 | 0 | 0 | 1 | 3 | 0 |
| en | Gemma | fresh | 4 | 0 | 0 | 2 | 2 | 0 |
| en | Ministral | prior | 5 | 39 | 0 | 0 | 4 | 0 |
| en | Ministral | fresh | 0 | 4 | 0 | 1 | 3 | 0 |
| fr | Qwen | prior | 43 | 1 | 0 | 4 | 0 | 0 |
| fr | Qwen | fresh | 4 | 0 | 0 | 4 | 0 | 0 |
| fr | Gemma | prior | 44 | 0 | 0 | 3 | 1 | 0 |
| fr | Gemma | fresh | 4 | 0 | 0 | 1 | 3 | 0 |
| fr | Ministral | prior | 15 | 29 | 0 | 4 | 0 | 0 |
| fr | Ministral | fresh | 1 | 3 | 0 | 3 | 1 | 0 |

## Fixed Qwen extractors and estimated costs

| Lang | Model | Extractor | Direct-exact | Gated-exact | Lost | Wrong-prevented | Direct-unknown | Direct-guesses | Gated-guesses |
|---|---|---|---|---|---|---|---|---|---|
| en | Qwen | rule | 44 | 43 | 1 | 0 | 1 | 7 | 0 |
| en | Qwen | gloss | 44 | 43 | 1 | 0 | 0 | 8 | 0 |
| en | Gemma | rule | 44 | 44 | 0 | 0 | 1 | 7 | 3 |
| en | Gemma | gloss | 44 | 44 | 0 | 0 | 0 | 8 | 3 |
| en | Ministral | rule | 44 | 5 | 39 | 4 | 1 | 7 | 1 |
| en | Ministral | gloss | 44 | 5 | 39 | 4 | 0 | 8 | 1 |
| fr | Qwen | rule | 44 | 43 | 1 | 0 | 0 | 8 | 8 |
| fr | Qwen | gloss | 40 | 40 | 0 | 1 | 0 | 8 | 8 |
| fr | Gemma | rule | 44 | 44 | 0 | 0 | 0 | 8 | 4 |
| fr | Gemma | gloss | 40 | 40 | 0 | 0 | 0 | 8 | 4 |
| fr | Ministral | rule | 44 | 16 | 28 | 4 | 0 | 8 | 7 |
| fr | Ministral | gloss | 40 | 16 | 24 | 8 | 0 | 8 | 7 |

| Lang | Model | Extractor | Gates | Kept | In-direct | In-gate | In-total | In-delta | Out-direct | Out-gate | Out-total | Out-delta | Sec-direct | Sec-gate | Sec-total | Sec-delta |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| en | Qwen | rule | 56 | 47 | 10257 | 6225 | 14843 | 4586 | 960 | 448 | 1255 | 295 | 189.87 | 106.5 | 259.5 | 69.63 |
| en | Qwen | gloss | 56 | 47 | 7513 | 6225 | 12540 | 5027 | 962 | 448 | 1257 | 295 | 164.67 | 106.5 | 243.28 | 78.6 |
| en | Gemma | rule | 56 | 51 | 10257 | 6547 | 15897 | 5640 | 960 | 392 | 1267 | 307 | 189.87 | 162.1 | 329.1 | 139.22 |
| en | Gemma | gloss | 56 | 51 | 7513 | 6547 | 13398 | 5885 | 962 | 392 | 1269 | 307 | 164.67 | 162.1 | 311.1 | 146.42 |
| en | Ministral | rule | 56 | 6 | 10257 | 36746 | 37836 | 27579 | 960 | 448 | 550 | -410 | 189.87 | 184.7 | 202.78 | 12.91 |
| en | Ministral | gloss | 56 | 6 | 7513 | 36746 | 37542 | 30029 | 962 | 448 | 550 | -412 | 164.67 | 184.7 | 202.54 | 37.87 |
| fr | Qwen | rule | 56 | 55 | 16653 | 9317 | 25671 | 9018 | 1132 | 448 | 1560 | 428 | 251.49 | 129.17 | 376.67 | 125.18 |
| fr | Qwen | gloss | 56 | 55 | 12061 | 9317 | 21161 | 9100 | 1159 | 448 | 1588 | 429 | 207.33 | 129.17 | 333.24 | 125.91 |
| fr | Gemma | rule | 56 | 52 | 16653 | 8778 | 24250 | 7597 | 1132 | 392 | 1444 | 312 | 251.49 | 213.01 | 449.34 | 197.85 |
| fr | Gemma | gloss | 56 | 52 | 12061 | 8778 | 19986 | 7925 | 1159 | 392 | 1469 | 310 | 207.33 | 213.01 | 405.49 | 198.16 |
| fr | Ministral | rule | 56 | 23 | 16653 | 38602 | 45424 | 28771 | 1132 | 448 | 913 | -219 | 251.49 | 260.91 | 355.58 | 104.08 |
| fr | Ministral | gloss | 56 | 23 | 12061 | 38602 | 43538 | 31477 | 1159 | 448 | 924 | -235 | 207.33 | 260.91 | 341.8 | 134.47 |

Ministral digest f04aa1c738f64e13c625b82ae92504fc0260fa6723b509ed1ece0fa188179b1d
