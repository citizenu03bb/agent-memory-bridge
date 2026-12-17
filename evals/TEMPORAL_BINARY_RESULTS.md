# Independent temporal decision · Qwen 4B

## Binary decision

| Lang | Pass/48 | Reject/8 | Invalid | Balanced-% | Matched/4 | Gate |
|---|---|---|---|---|---|---|
| en | 47 | 8 | 0 | 98.96 | 3 | FAIL |
| fr | 47 | 0 | 0 | 48.96 | 0 | FAIL |

Prior and fresh refer to the two cohorts from the preceding study. All questions are reused.

| Lang | Set | Specific-pass | Specific-reject | Specific-invalid | Ambig-pass | Ambig-reject | Ambig-invalid |
|---|---|---|---|---|---|---|---|
| en | prior | 44 | 0 | 0 | 0 | 4 | 0 |
| en | fresh | 3 | 1 | 0 | 0 | 4 | 0 |
| fr | prior | 43 | 1 | 0 | 4 | 0 | 0 |
| fr | fresh | 4 | 0 | 0 | 4 | 0 | 0 |

## Conditional extraction

Exact, lost and prevented counts concern specific questions. Unknown and guess counts concern ambiguous questions. Direct unknowns count even if the unit was wrong.

| Lang | Arm | Direct-exact | Gated-exact | Lost | Wrong-prevented | Direct-unknown | Direct-guesses | Gated-guesses |
|---|---|---|---|---|---|---|---|---|
| en | rule | 44 | 43 | 1 | 0 | 1 | 7 | 0 |
| en | gloss | 44 | 43 | 1 | 0 | 0 | 8 | 0 |
| fr | rule | 44 | 43 | 1 | 0 | 0 | 8 | 8 |
| fr | gloss | 40 | 40 | 0 | 1 | 0 | 8 | 8 |

## Estimated sequential costs

Direct is extraction alone. Gate is the gross decision cost, shared across both simulations. Total includes only passed extractions. Delta is total minus direct.

| Lang | Arm | Gates | Kept | In-direct | In-gate | In-total | In-delta | Out-direct | Out-gate | Out-total | Out-delta | Sec-direct | Sec-gate | Sec-total | Sec-delta |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| en | rule | 56 | 47 | 10257 | 6225 | 14843 | 4586 | 960 | 448 | 1255 | 295 | 189.87 | 106.5 | 259.5 | 69.63 |
| en | gloss | 56 | 47 | 7513 | 6225 | 12540 | 5027 | 962 | 448 | 1257 | 295 | 164.67 | 106.5 | 243.28 | 78.6 |
| fr | rule | 56 | 55 | 16653 | 9317 | 25671 | 9018 | 1132 | 448 | 1560 | 428 | 251.49 | 129.17 | 376.67 | 125.18 |
| fr | gloss | 56 | 55 | 12061 | 9317 | 21161 | 9100 | 1159 | 448 | 1588 | 429 | 207.33 | 129.17 | 333.24 | 125.91 |

## Binary errors

| ID | Target | Decision | Archived-rule-property |
|---|---|---|---|
| fresh-03-en-clear | delay | False | delay |
| backup-retention-boundary-fr | retention | False | retention |
| new-09-fr | unknown | True | duration |
| new-10-fr | unknown | True | duration |
| new-11-fr | unknown | True | duration |
| new-12-fr | unknown | True | duration |
| fresh-01-fr-unclear | unknown | True | duration |
| fresh-02-fr-unclear | unknown | True | duration |
| fresh-03-fr-unclear | unknown | True | duration |
| fresh-04-fr-unclear | unknown | True | duration |

Capped gate calls 0

Model qwen3:4b-instruct-2507-q4_K_M · Ollama 0.40.23 · Digest 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0
