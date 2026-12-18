# E4 · memory obsolescence

Initial decisions correct out of 32 · current 32, review 32, oracle 32

## Proposed relations per arrival

| Group | Relation | Correct | Proposed | Gold | Precision | Recall |
|---|---|---|---|---|---|---|
| dev | supersedes | 8 | 8 | 12 | 100.0% | 66.7% |
| dev | contradicts | 2 | 6 | 2 | 33.3% | 100.0% |
| holdout | supersedes | 8 | 12 | 12 | 66.7% | 66.7% |
| holdout | contradicts | 2 | 4 | 2 | 50.0% | 100.0% |
| en | supersedes | 8 | 10 | 12 | 80.0% | 66.7% |
| en | contradicts | 2 | 5 | 2 | 40.0% | 100.0% |
| fr | supersedes | 8 | 10 | 12 | 80.0% | 66.7% |
| fr | contradicts | 2 | 5 | 2 | 40.0% | 100.0% |
| all | supersedes | 16 | 20 | 24 | 80.0% | 66.7% |
| all | contradicts | 4 | 10 | 4 | 40.0% | 100.0% |

## Review flags per post-arrival note snapshot

| Group | Stale-flagged | Stale | Valid-flagged | Valid |
|---|---|---|---|---|
| dev | 10 | 14 | 0 | 20 |
| holdout | 10 | 14 | 4 | 20 |
| en | 10 | 14 | 2 | 20 |
| fr | 10 | 14 | 2 | 20 |
| all | 20 | 28 | 4 | 40 |

## Queries after arrivals

Found requires ID and action together. First requires both at rank one. Exposed counts queries quoting any obsolete ID. Stale-first counts decisions using one.

| Group | Arm | Actionable | Found | First | Exposed | Stale-first | Conflicts | Surfaced |
|---|---|---|---|---|---|---|---|---|
| dev | current | 20 | 18 | 8 | 12 | 12 | 2 | 0 |
| dev | review | 20 | 12 | 12 | 2 | 2 | 2 | 2 |
| dev | oracle | 20 | 20 | 20 | 0 | 0 | 2 | 2 |
| holdout | current | 20 | 18 | 12 | 12 | 8 | 2 | 0 |
| holdout | review | 20 | 12 | 12 | 2 | 2 | 2 | 2 |
| holdout | oracle | 20 | 20 | 20 | 0 | 0 | 2 | 2 |
| en | current | 20 | 18 | 10 | 12 | 10 | 2 | 0 |
| en | review | 20 | 12 | 12 | 2 | 2 | 2 | 2 |
| en | oracle | 20 | 20 | 20 | 0 | 0 | 2 | 2 |
| fr | current | 20 | 18 | 10 | 12 | 10 | 2 | 0 |
| fr | review | 20 | 12 | 12 | 2 | 2 | 2 | 2 |
| fr | oracle | 20 | 20 | 20 | 0 | 0 | 2 | 2 |
| all | current | 40 | 36 | 20 | 24 | 20 | 4 | 0 |
| all | review | 40 | 24 | 24 | 4 | 4 | 4 | 4 |
| all | oracle | 40 | 40 | 40 | 0 | 0 | 4 | 4 |

## Sensitivity to reversing neutral IDs · same queries

| Group | Arm | Actionable | Found | First | Exposed | Stale-first | Conflicts | Surfaced |
|---|---|---|---|---|---|---|---|---|
| reversed | current | 40 | 36 | 32 | 24 | 8 | 4 | 0 |
| reversed | review | 40 | 24 | 24 | 4 | 4 | 4 | 4 |
| reversed | oracle | 40 | 40 | 40 | 0 | 0 | 4 | 4 |

## Failures by history · primary ordering

Cells count incorrect first decisions including missed disputes, across both languages.

| Split | History | Family | Queries | Current | Review | Oracle |
|---|---|---|---|---|---|---|
| dev | backup | complement | 4 | 0 | 4 | 0 |
| dev | broker | conflict | 2 | 2 | 0 | 0 |
| dev | build | implicit | 2 | 2 | 2 | 0 |
| dev | cache | explicit | 2 | 2 | 0 | 0 |
| holdout | codec | reversal | 4 | 4 | 0 | 0 |
| holdout | deploy | conflict | 2 | 2 | 0 | 0 |
| holdout | index | implicit | 2 | 0 | 2 | 0 |
| holdout | login | scope | 4 | 0 | 2 | 0 |
| holdout | mirror | complement | 4 | 0 | 2 | 0 |
| holdout | queue | explicit | 2 | 2 | 0 | 0 |
| dev | relay | scope | 4 | 0 | 0 | 0 |
| dev | render | reversal | 4 | 4 | 0 | 0 |
| holdout | runner | import | 2 | 0 | 0 | 0 |
| dev | sign | import | 2 | 2 | 0 | 0 |
| holdout | sync | paraphrase | 2 | 2 | 2 | 0 |
| dev | trace | paraphrase | 2 | 2 | 2 | 0 |

See [protocol and interpretation](E4.md).
