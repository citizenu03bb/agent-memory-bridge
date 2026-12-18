# Qwen 4B · candidate selection

## Subject choices by measurement, independent of property

| Mode | Lang | Slots | Nearest-correct | Select-correct | Select-wrong | NONE |
|---|---|---|---|---|---|---|
| reference | en | 16 | 16 | 14 | 0 | 2 |
| reference | fr | 16 | 16 | 16 | 0 | 0 |
| ordinal | en | 16 | 8 | 8 | 8 | 0 |
| ordinal | fr | 16 | 8 | 10 | 6 | 0 |
| ambiguous | en | 4 | 0 | 0 | 2 | 2 |
| ambiguous | fr | 4 | 0 | 0 | 4 | 0 |

## Grounded facts and retrieval

Four positive/negative pairs per resolvable row. Four ambiguous controls per language. Empty means a valid response with no proposed associations. Tokens exclude shared questions.

| Mode | Lang | Arm | Kept | Wrong-link | Exact | Verified | False | Pairs | Empty | Invalid | Capped | Tokens |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| reference | en | ids | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2504 |
| reference | en | select | 14 | 0 | 12 | 3 | 0 | 3 | 0 | 0 | 0 | 1432 |
| reference | fr | ids | 4 | 0 | 4 | 1 | 0 | 1 | 0 | 0 | 0 | 3238 |
| reference | fr | select | 16 | 0 | 14 | 3 | 0 | 3 | 0 | 0 | 0 | 1782 |
| ordinal | en | ids | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2515 |
| ordinal | en | select | 16 | 8 | 7 | 2 | 2 | 1 | 0 | 0 | 0 | 1483 |
| ordinal | fr | ids | 5 | 1 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 3253 |
| ordinal | fr | select | 16 | 6 | 9 | 2 | 1 | 1 | 0 | 0 | 0 | 1818 |
| ambiguous | en | ids | 0 | 0 | 0 | 0 | 0 | — | 1 | 0 | 0 | 998 |
| ambiguous | en | select | 2 | 2 | 0 | 0 | 1 | — | 2 | 0 | 0 | 574 |
| ambiguous | fr | ids | 2 | 2 | 0 | 0 | 1 | — | 0 | 0 | 0 | 1462 |
| ambiguous | fr | select | 4 | 4 | 0 | 0 | 2 | — | 0 | 0 | 0 | 728 |

## Tokens including eight shared questions

| Arm | Passage | Question | Total |
|---|---|---|---|
| ids | 13970 | 1121 | 15091 |
| select | 7817 | 1121 | 8938 |

Model qwen3:4b-instruct-2507-q4_K_M · Digest 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0
