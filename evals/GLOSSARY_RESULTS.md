# Temporal glossary · Qwen 4B

## Exact property and unit by question

Gains and losses are paired against base. Ambiguous questions require unknown plus the given unit.

| Lang | Set | N | Base | Gloss | Gains | Losses |
|---|---|---|---|---|---|---|
| en | original | 36 | 24 | 33 | 9 | 0 |
| en | specific | 8 | 5 | 7 | 2 | 0 |
| en | ambiguous | 4 | 0 | 0 | 0 | 0 |
| fr | original | 36 | 15 | 31 | 16 | 0 |
| fr | specific | 8 | 2 | 6 | 4 | 0 |
| fr | ambiguous | 4 | 0 | 0 | 0 | 0 |

## Original questions by property and wording

| Lang | Group | N | Base | Gloss | Gains | Losses |
|---|---|---|---|---|---|---|
| en | duration | 9 | 9 | 9 | 0 | 0 |
| en | interval | 9 | 6 | 9 | 3 | 0 |
| en | delay | 9 | 6 | 9 | 3 | 0 |
| en | retention | 9 | 3 | 6 | 3 | 0 |
| en | named | 12 | 12 | 12 | 0 | 0 |
| en | boundary | 12 | 3 | 9 | 6 | 0 |
| en | natural | 12 | 9 | 12 | 3 | 0 |
| fr | duration | 9 | 9 | 9 | 0 | 0 |
| fr | interval | 9 | 3 | 9 | 6 | 0 |
| fr | delay | 9 | 3 | 9 | 6 | 0 |
| fr | retention | 9 | 0 | 4 | 4 | 0 |
| fr | named | 12 | 9 | 12 | 3 | 0 |
| fr | boundary | 12 | 3 | 10 | 7 | 0 |
| fr | natural | 12 | 3 | 9 | 6 | 0 |

## Triple stability and development gates

| Lang | Arm | Correct/12 | Same-wrong/12 | Original | Overall |
|---|---|---|---|---|---|
| en | base | 3 | 0 | FAIL | FAIL |
| en | gloss | 9 | 0 | FAIL | FAIL |
| fr | base | 3 | 3 | FAIL | FAIL |
| fr | gloss | 9 | 0 | FAIL | FAIL |

## Fields and abstentions

| Lang | Set | Arm | N | Valid | Property | Unit | Abstentions | Wrong-duration |
|---|---|---|---|---|---|---|---|---|
| en | original | base | 36 | 36 | 24 | 36 | 0 | 12 |
| en | specific | base | 8 | 8 | 5 | 8 | 0 | 3 |
| en | ambiguous | base | 4 | 4 | 0 | 4 | 0 | 4 |
| en | original | gloss | 36 | 36 | 35 | 34 | 0 | 1 |
| en | specific | gloss | 8 | 8 | 7 | 8 | 0 | 1 |
| en | ambiguous | gloss | 4 | 4 | 0 | 4 | 0 | 3 |
| fr | original | base | 36 | 36 | 15 | 36 | 0 | 18 |
| fr | specific | base | 8 | 8 | 2 | 8 | 0 | 5 |
| fr | ambiguous | base | 4 | 4 | 0 | 4 | 0 | 4 |
| fr | original | gloss | 36 | 36 | 31 | 36 | 0 | 5 |
| fr | specific | gloss | 8 | 8 | 6 | 8 | 0 | 2 |
| fr | ambiguous | gloss | 4 | 4 | 0 | 4 | 0 | 4 |

## New questions with errors in either arm

| ID | Target-property | Base-property | Gloss-property |
|---|---|---|---|
| new-04-en | interval | duration | interval |
| new-07-en | retention | duration | retention |
| new-08-en | retention | duration | duration |
| new-09-en | unknown | duration | delay |
| new-10-en | unknown | duration | duration |
| new-11-en | unknown | duration | duration |
| new-12-en | unknown | duration | duration |
| new-03-fr | interval | distance | interval |
| new-04-fr | interval | duration | interval |
| new-05-fr | delay | duration | delay |
| new-06-fr | delay | duration | delay |
| new-07-fr | retention | duration | duration |
| new-08-fr | retention | duration | duration |
| new-09-fr | unknown | duration | duration |
| new-10-fr | unknown | duration | duration |
| new-11-fr | unknown | duration | duration |
| new-12-fr | unknown | duration | duration |

## Inference totals by set

Original baseline timings come from the earlier run. Fresh controls and treatments were interleaved.

| Lang | Set | Arm | Capped | Input-tokens | Output-tokens | Seconds |
|---|---|---|---|---|---|---|
| en | original | base | 0 | 3096 | 619 | 117.39 |
| en | specific | base | 0 | 700 | 136 | 25.04 |
| en | ambiguous | base | 0 | 334 | 68 | 10.3 |
| en | original | gloss | 0 | 4824 | 620 | 105.11 |
| en | specific | gloss | 0 | 1084 | 137 | 22.3 |
| en | ambiguous | gloss | 0 | 526 | 68 | 12.18 |
| fr | original | base | 0 | 5096 | 770 | 158.45 |
| fr | specific | base | 0 | 1147 | 165 | 28.26 |
| fr | ambiguous | base | 0 | 547 | 88 | 13.16 |
| fr | original | gloss | 0 | 7760 | 750 | 135.97 |
| fr | specific | gloss | 0 | 1739 | 162 | 27.27 |
| fr | ambiguous | gloss | 0 | 843 | 81 | 11.82 |

Model qwen3:4b-instruct-2507-q4_K_M · Ollama 0.40.23 · Digest 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0
