# Independent temporal decision · Qwen 3 4B and Gemma 4 E4B

## Binary decision

| Lang | Model | Pass/48 | Reject/8 | Invalid | Balanced-% | Matched/4 | Gate | Capped |
|---|---|---|---|---|---|---|---|---|
| en | Qwen | 47 | 8 | 0 | 98.96 | 3 | FAIL | 0 |
| en | Gemma | 48 | 5 | 0 | 81.25 | 2 | FAIL | 0 |
| fr | Qwen | 47 | 0 | 0 | 48.96 | 0 | FAIL | 0 |
| fr | Gemma | 48 | 4 | 0 | 75.0 | 3 | FAIL | 0 |

## Paired correctness

| Lang | Target | Both-correct | Qwen-only | Gemma-only | Both-wrong |
|---|---|---|---|---|---|
| en | specific | 47 | 0 | 1 | 0 |
| en | ambiguous | 5 | 3 | 0 | 0 |
| fr | specific | 47 | 0 | 1 | 0 |
| fr | ambiguous | 0 | 0 | 4 | 4 |

Prior and fresh are historical labels. Both models see exactly the same questions.

| Lang | Model | Set | Specific-pass | Specific-reject | Specific-invalid | Ambig-pass | Ambig-reject | Ambig-invalid |
|---|---|---|---|---|---|---|---|---|
| en | Qwen | prior | 44 | 0 | 0 | 0 | 4 | 0 |
| en | Qwen | fresh | 3 | 1 | 0 | 0 | 4 | 0 |
| en | Gemma | prior | 44 | 0 | 0 | 1 | 3 | 0 |
| en | Gemma | fresh | 4 | 0 | 0 | 2 | 2 | 0 |
| fr | Qwen | prior | 43 | 1 | 0 | 4 | 0 | 0 |
| fr | Qwen | fresh | 4 | 0 | 0 | 4 | 0 | 0 |
| fr | Gemma | prior | 44 | 0 | 0 | 3 | 1 | 0 |
| fr | Gemma | fresh | 4 | 0 | 0 | 1 | 3 | 0 |

## Conditional replay with fixed Qwen extractors

Exact, lost and prevented counts concern specific questions. Unknown and guess counts concern ambiguous questions.

| Lang | Model | Extractor | Direct-exact | Gated-exact | Lost | Wrong-prevented | Direct-unknown | Direct-guesses | Gated-guesses |
|---|---|---|---|---|---|---|---|---|---|
| en | Qwen | rule | 44 | 43 | 1 | 0 | 1 | 7 | 0 |
| en | Qwen | gloss | 44 | 43 | 1 | 0 | 0 | 8 | 0 |
| en | Gemma | rule | 44 | 44 | 0 | 0 | 1 | 7 | 3 |
| en | Gemma | gloss | 44 | 44 | 0 | 0 | 0 | 8 | 3 |
| fr | Qwen | rule | 44 | 43 | 1 | 0 | 0 | 8 | 8 |
| fr | Qwen | gloss | 40 | 40 | 0 | 1 | 0 | 8 | 8 |
| fr | Gemma | rule | 44 | 44 | 0 | 0 | 0 | 8 | 4 |
| fr | Gemma | gloss | 40 | 40 | 0 | 0 | 0 | 8 | 4 |

## Estimated sequential costs

Gate calls are shared by both simulations. Totals include only passed extractions and exclude switching overhead.

| Lang | Model | Extractor | Gates | Kept | In-direct | In-gate | In-total | In-delta | Out-direct | Out-gate | Out-total | Out-delta | Sec-direct | Sec-gate | Sec-total | Sec-delta |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| en | Qwen | rule | 56 | 47 | 10257 | 6225 | 14843 | 4586 | 960 | 448 | 1255 | 295 | 189.87 | 106.5 | 259.5 | 69.63 |
| en | Qwen | gloss | 56 | 47 | 7513 | 6225 | 12540 | 5027 | 962 | 448 | 1257 | 295 | 164.67 | 106.5 | 243.28 | 78.6 |
| en | Gemma | rule | 56 | 51 | 10257 | 6547 | 15897 | 5640 | 960 | 392 | 1267 | 307 | 189.87 | 162.1 | 329.1 | 139.22 |
| en | Gemma | gloss | 56 | 51 | 7513 | 6547 | 13398 | 5885 | 962 | 392 | 1269 | 307 | 164.67 | 162.1 | 311.1 | 146.42 |
| fr | Qwen | rule | 56 | 55 | 16653 | 9317 | 25671 | 9018 | 1132 | 448 | 1560 | 428 | 251.49 | 129.17 | 376.67 | 125.18 |
| fr | Qwen | gloss | 56 | 55 | 12061 | 9317 | 21161 | 9100 | 1159 | 448 | 1588 | 429 | 207.33 | 129.17 | 333.24 | 125.91 |
| fr | Gemma | rule | 56 | 52 | 16653 | 8778 | 24250 | 7597 | 1132 | 392 | 1444 | 312 | 251.49 | 213.01 | 449.34 | 197.85 |
| fr | Gemma | gloss | 56 | 52 | 12061 | 8778 | 19986 | 7925 | 1159 | 392 | 1469 | 310 | 207.33 | 213.01 | 405.49 | 198.16 |

## Errors in either gate

| ID | Should-pass | Qwen | Gemma | Archived-rule-exact |
|---|---|---|---|---|
| new-09-en | False | False | True | False |
| fresh-01-en-unclear | False | False | True | False |
| fresh-03-en-clear | True | False | True | True |
| fresh-04-en-unclear | False | False | True | False |
| backup-retention-boundary-fr | True | False | True | True |
| new-09-fr | False | True | True | False |
| new-10-fr | False | True | True | False |
| new-11-fr | False | True | False | False |
| new-12-fr | False | True | True | False |
| fresh-01-fr-unclear | False | True | True | False |
| fresh-02-fr-unclear | False | True | False | False |
| fresh-03-fr-unclear | False | True | False | False |
| fresh-04-fr-unclear | False | True | False | False |

Model qwen3:4b-instruct-2507-q4_K_M · Ollama 0.40.23 · Digest 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0
Model gemma4:e4b-it-q4_K_M · Ollama 0.40.23 · Digest dc35e8d9c6061baa6f0fa870975ab6932e2542b579b13ea0f199fa4bb7300c9c
