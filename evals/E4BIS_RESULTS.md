# E4 bis · non-blocking review

5 histories, 24 ordered pairs (21 same-day). Matching valid labels including unclear: 18. Both requires agreement on a decisive label.

Both uses Qwen and Gemma only. Ministral and majority are exploratory additions.

| Qwen | Gemma | Ministral | Pairs |
|---|---|---|---|
| compatible | compatible | compatible | 1 |
| compatible | compatible | conflict | 17 |
| compatible | replace | conflict | 6 |

## Pair reference

| Reference | scored | replace | same_day_replace | conflict | compatible |
|---|---|---|---|---|---|
| both | 18 | 0 | 0 | 0 | 18 |
| qwen | 24 | 0 | 0 | 0 | 24 |
| gemma | 24 | 6 | 6 | 0 | 18 |
| ministral | 24 | 0 | 0 | 23 | 1 |
| majority | 18 | 0 | 0 | 0 | 18 |
| en | 7 | 0 | 0 | 0 | 7 |
| fr | 11 | 0 | 0 | 0 | 11 |

## Review burden and incremental replacements

| Reference | reviews | supersedes | unscored | exact | compatible_flags | new | prompted | typed |
|---|---|---|---|---|---|---|---|---|
| both | 9 | 0 | 5 | 0 | 4 | 0 | 0 | 0 |
| qwen | 9 | 0 | 0 | 0 | 9 | 0 | 0 | 0 |
| gemma | 9 | 0 | 0 | 0 | 4 | 5 | 5 | 0 |
| ministral | 9 | 0 | 0 | 8 | 1 | 0 | 0 | 0 |
| majority | 9 | 0 | 5 | 0 | 4 | 0 | 0 | 0 |
| en | 5 | 0 | 2 | 0 | 3 | 0 | 0 | 0 |
| fr | 4 | 0 | 3 | 0 | 1 | 0 | 0 | 0 |

## Unchanged brief with pending suggestions

| Reference | queries | exposed | first | covered | unknown | empty |
|---|---|---|---|---|---|---|
| both | 11 | 0 | 0 | 0 | 5 | 0 |
| qwen | 11 | 0 | 0 | 0 | 0 | 0 |
| gemma | 11 | 5 | 5 | 5 | 0 | 0 |
| ministral | 11 | 0 | 0 | 0 | 0 | 0 |
| majority | 11 | 0 | 0 | 0 | 5 | 0 |
| en | 6 | 0 | 0 | 0 | 2 | 0 |
| fr | 5 | 0 | 0 | 0 | 3 | 0 |

See [protocol and limitations](E4BIS.md).
