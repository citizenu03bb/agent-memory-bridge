# Standalone public questions · provisional machine references

A is Ministral 3B and B is Gemma 3 1B. Only matching binary labels enter agreement. A dash means one class is absent.

| Lang | Category-agreement/8 | Binary-agreement/8 |
|---|---|---|
| fr | 6 | 8 |
| en | 5 | 8 |

| Lang | Reference | Model | N | Specific | Pass | Ambiguous | Reject | Correct | Balanced-% |
|---|---|---|---|---|---|---|---|---|---|
| fr | agreement | Qwen | 8 | 8 | 7 | 0 | 0 | 7 | — |
| fr | agreement | Gemma | 8 | 8 | 5 | 0 | 0 | 5 | — |
| fr | A | Qwen | 8 | 8 | 7 | 0 | 0 | 7 | — |
| fr | A | Gemma | 8 | 8 | 5 | 0 | 0 | 5 | — |
| fr | B | Qwen | 8 | 8 | 7 | 0 | 0 | 7 | — |
| fr | B | Gemma | 8 | 8 | 5 | 0 | 0 | 5 | — |
| en | agreement | Qwen | 8 | 8 | 2 | 0 | 0 | 2 | — |
| en | agreement | Gemma | 8 | 8 | 5 | 0 | 0 | 5 | — |
| en | A | Qwen | 8 | 8 | 2 | 0 | 0 | 2 | — |
| en | A | Gemma | 8 | 8 | 5 | 0 | 0 | 5 | — |
| en | B | Qwen | 8 | 8 | 2 | 0 | 0 | 2 | — |
| en | B | Gemma | 8 | 8 | 5 | 0 | 0 | 5 | — |

| ID | A | B | Agreement | Qwen | Gemma |
|---|---|---|---|---|---|
| fr01 | duration | retention | True | True | True |
| fr02 | duration | interval | True | True | True |
| fr03 | duration | duration | True | True | True |
| fr04 | duration | duration | True | True | True |
| fr05 | duration | duration | True | True | False |
| fr06 | duration | duration | True | False | False |
| fr07 | duration | duration | True | True | True |
| fr08 | duration | duration | True | True | False |
| en01 | retention | retention | True | False | True |
| en02 | duration | duration | True | False | True |
| en03 | duration | duration | True | True | False |
| en04 | interval | retention | True | False | True |
| en05 | duration | duration | True | False | False |
| en06 | retention | delay | True | True | True |
| en07 | retention | duration | True | False | False |
| en08 | retention | retention | True | False | True |

## All binary calls

| Lang | Model | Invalid | In | Out | Seconds |
|---|---|---|---|---|---|
| fr | Qwen | 0 | 1299 | 64 | 30.59 |
| fr | Gemma | 0 | 1224 | 56 | 51.54 |
| en | Qwen | 0 | 878 | 64 | 19.25 |
| en | Gemma | 0 | 926 | 56 | 29.53 |

No model ranking is warranted on this sample.
