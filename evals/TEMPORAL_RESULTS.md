# Temporal questions · Qwen 4B

Prior questions are separate. New questions are broken down by wording and by property.

| Language | Group | N | Valid | Property | Unit | Both |
|---|---|---|---|---|---|---|
| en | prior | 6 | 6 | 3 | 6 | 3 |
| en | new | 36 | 36 | 24 | 36 | 24 |
| en | named | 12 | 12 | 12 | 12 | 12 |
| en | boundary | 12 | 12 | 3 | 12 | 3 |
| en | natural | 12 | 12 | 9 | 12 | 9 |
| en | duration | 9 | 9 | 9 | 9 | 9 |
| en | interval | 9 | 9 | 6 | 9 | 6 |
| en | delay | 9 | 9 | 6 | 9 | 6 |
| en | retention | 9 | 9 | 3 | 9 | 3 |
| fr | prior | 6 | 6 | 4 | 6 | 4 |
| fr | new | 36 | 36 | 15 | 36 | 15 |
| fr | named | 12 | 12 | 9 | 12 | 9 |
| fr | boundary | 12 | 12 | 3 | 12 | 3 |
| fr | natural | 12 | 12 | 3 | 12 | 3 |
| fr | duration | 9 | 9 | 9 | 9 | 9 |
| fr | interval | 9 | 9 | 3 | 9 | 3 |
| fr | delay | 9 | 9 | 3 | 9 | 3 |
| fr | retention | 9 | 9 | 0 | 9 | 0 |

## Matched triples per language (12 each)

| Language | All-correct | Same-wrong-property | Gate |
|---|---|---|---|
| en | 3 | 0 | FAIL |
| fr | 3 | 3 | FAIL |

Of 36 bilingual pairs, 27 agree on property and 15 are fully correct in both languages.

## Property errors on new questions

| Language | Wording | Expected | Predicted | Count |
|---|---|---|---|---|
| en | boundary | delay | duration | 3 |
| en | boundary | interval | duration | 3 |
| en | boundary | retention | duration | 3 |
| en | natural | retention | duration | 3 |
| fr | boundary | delay | duration | 3 |
| fr | boundary | interval | duration | 3 |
| fr | boundary | retention | duration | 3 |
| fr | named | retention | duration | 3 |
| fr | natural | delay | duration | 3 |
| fr | natural | interval | frequency | 3 |
| fr | natural | retention | duration | 3 |

## New inference totals

| Language | Calls | Capped | Input-tokens | Output-tokens | Seconds |
|---|---|---|---|---|---|
| en | 36 | 0 | 3096 | 619 | 117.39 |
| fr | 36 | 0 | 5096 | 770 | 158.45 |

Model qwen3:4b-instruct-2507-q4_K_M · Ollama 0.40.23 · Digest 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0
