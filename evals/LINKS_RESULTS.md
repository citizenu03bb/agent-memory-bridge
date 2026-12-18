# Qwen 4B · sentence IDs versus copied spans

Each reference or ordinal row covers 16 facts in four positive/negative pairs. Ambiguous rows have four passages and no supported facts. Tokens exclude shared questions.

| Mode | Lang | Arm | Raw | Kept | Wrong-link | Non-name | Exact | Empty | Invalid | Capped | Tokens |
|---|---|---|---|---|---|---|---|---|---|---|---|
| reference | en | copy | 8 | 0 | 0 | 0 | 0 | 4 | 0 | 0 | 1945 |
| reference | en | ids | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2504 |
| reference | fr | copy | 16 | 3 | 0 | 0 | 3 | 0 | 0 | 0 | 3226 |
| reference | fr | ids | 16 | 4 | 0 | 0 | 4 | 0 | 0 | 0 | 3238 |
| ordinal | en | copy | 16 | 6 | 6 | 6 | 0 | 0 | 0 | 0 | 2395 |
| ordinal | en | ids | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2515 |
| ordinal | fr | copy | 16 | 8 | 8 | 8 | 0 | 0 | 0 | 0 | 3063 |
| ordinal | fr | ids | 16 | 5 | 1 | 0 | 4 | 0 | 0 | 0 | 3253 |
| ambiguous | en | copy | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1189 |
| ambiguous | en | ids | 4 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 998 |
| ambiguous | fr | copy | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1522 |
| ambiguous | fr | ids | 6 | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 1462 |

## Raw ID predictions before filtering

| Mode | Lang | Raw | Same-ID | Gold-endpoints | Either-name |
|---|---|---|---|---|---|
| reference | en | 16 | 16 | 0 | 16 |
| reference | fr | 16 | 12 | 4 | 16 |
| ordinal | en | 16 | 16 | 0 | 12 |
| ordinal | fr | 16 | 10 | 5 | 14 |
| ambiguous | en | 4 | 4 | 0 | 4 |
| ambiguous | fr | 6 | 2 | 0 | 4 |

## Decisions

| Mode | Lang | Arm | Verified | False | Pairs | Successful-topics |
|---|---|---|---|---|---|---|
| reference | en | copy | 0 | 0 | 0 | — |
| reference | en | ids | 0 | 0 | 0 | — |
| reference | fr | copy | 0 | 0 | 0 | — |
| reference | fr | ids | 1 | 0 | 1 | 04 |
| ordinal | en | copy | 0 | 0 | 0 | — |
| ordinal | en | ids | 0 | 0 | 0 | — |
| ordinal | fr | copy | 0 | 0 | 0 | — |
| ordinal | fr | ids | 0 | 0 | 0 | — |

## Ambiguous passages

| Lang | Arm | Strict-abstentions | Any-retained | False-accepts |
|---|---|---|---|---|
| en | copy | 0 | 0 | 0 |
| en | ids | 1 | 0 | 0 |
| fr | copy | 0 | 0 | 0 |
| fr | ids | 0 | 1 | 1 |

## Tokens including eight shared questions per arm

| Arm | Passage | Question | Total |
|---|---|---|---|
| copy | 13340 | 1121 | 14461 |
| ids | 13970 | 1121 | 15091 |


Model qwen3:4b-instruct-2507-q4_K_M · Digest 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0
