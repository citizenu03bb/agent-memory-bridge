# Temporal abstention rule · Qwen 4B

## Exact property and unit

Ambiguous items require unknown plus the given unit. Gains and losses compare the same questions.

| Lang | Set | Target | N | Gloss | Rule | Gains | Losses |
|---|---|---|---|---|---|---|---|
| en | prior | specific | 44 | 40 | 40 | 0 | 0 |
| en | prior | ambiguous | 4 | 0 | 0 | 0 | 0 |
| en | fresh | specific | 4 | 4 | 4 | 0 | 0 |
| en | fresh | ambiguous | 4 | 0 | 0 | 0 | 0 |
| fr | prior | specific | 44 | 37 | 40 | 3 | 0 |
| fr | prior | ambiguous | 4 | 0 | 0 | 0 | 0 |
| fr | fresh | specific | 4 | 3 | 4 | 1 | 0 |
| fr | fresh | ambiguous | 4 | 0 | 0 | 0 | 0 |

## Fresh pairs and incremental gate

Pairs require both members correct. Specific losses include both sets.

| Lang | Gloss-pairs/4 | Rule-pairs/4 | Specific-losses | Gate |
|---|---|---|---|---|
| en | 0 | 0 | 0 | FAIL |
| fr | 0 | 0 | 0 | FAIL |

## Response diagnostics

Abstentions count valid unknown properties. Wrong guesses count valid incorrect non-unknown properties.

| Lang | Set | Target | Arm | N | Valid | Unit | Abstentions | Wrong-guesses |
|---|---|---|---|---|---|---|---|---|
| en | prior | specific | gloss | 44 | 44 | 42 | 0 | 2 |
| en | prior | specific | rule | 44 | 44 | 44 | 0 | 4 |
| en | prior | ambiguous | gloss | 4 | 4 | 4 | 0 | 4 |
| en | prior | ambiguous | rule | 4 | 4 | 3 | 1 | 3 |
| en | fresh | specific | gloss | 4 | 4 | 4 | 0 | 0 |
| en | fresh | specific | rule | 4 | 4 | 4 | 0 | 0 |
| en | fresh | ambiguous | gloss | 4 | 4 | 4 | 0 | 4 |
| en | fresh | ambiguous | rule | 4 | 4 | 4 | 0 | 4 |
| fr | prior | specific | gloss | 44 | 44 | 44 | 0 | 7 |
| fr | prior | specific | rule | 44 | 44 | 44 | 0 | 4 |
| fr | prior | ambiguous | gloss | 4 | 4 | 4 | 0 | 4 |
| fr | prior | ambiguous | rule | 4 | 4 | 4 | 0 | 4 |
| fr | fresh | specific | gloss | 4 | 4 | 4 | 0 | 1 |
| fr | fresh | specific | rule | 4 | 4 | 4 | 0 | 0 |
| fr | fresh | ambiguous | gloss | 4 | 4 | 4 | 0 | 4 |
| fr | fresh | ambiguous | rule | 4 | 4 | 4 | 0 | 4 |

## Changes in exact correctness

| Question | Target | Gloss | Rule | Gloss-unit-ok | Rule-unit-ok |
|---|---|---|---|---|---|
| scan-retention-boundary-fr | retention | duration | retention | True | True |
| backup-retention-boundary-fr | retention | duration | retention | True | True |
| backup-retention-natural-fr | retention | duration | retention | True | True |
| fresh-04-fr-clear | retention | duration | retention | True | True |

## Resource totals

Prior glossary controls were timed in a previous run. Fresh controls were interleaved with treatments.

| Lang | Set | Arm | Calls | Capped | Input-tokens | Output-tokens | Seconds |
|---|---|---|---|---|---|---|---|
| en | prior | gloss | 48 | 0 | 6434 | 825 | 139.59 |
| en | prior | rule | 48 | 0 | 8786 | 823 | 157.94 |
| en | fresh | gloss | 8 | 0 | 1079 | 137 | 25.09 |
| en | fresh | rule | 8 | 0 | 1471 | 137 | 31.93 |
| fr | prior | gloss | 48 | 0 | 10342 | 993 | 175.06 |
| fr | prior | rule | 48 | 0 | 14278 | 971 | 220.56 |
| fr | fresh | gloss | 8 | 0 | 1719 | 166 | 32.27 |
| fr | fresh | rule | 8 | 0 | 2375 | 161 | 30.93 |

Model qwen3:4b-instruct-2507-q4_K_M · Ollama 0.40.23 · Digest 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0
