# Exploratory context audit · automatic labels only

C is Qwen 3.5 4B and D is Gemma 4 12B text. These annotators share model families with the gates. None in the consensus means no agreed label. This second check was added after the initial reference failed to distinguish ambiguous cases.

| Lang | Reference | Model | N | Specific | Pass | Ambiguous | Reject | Correct | Balanced-% |
|---|---|---|---|---|---|---|---|---|---|
| fr | agreement | Qwen | 7 | 0 | 0 | 7 | 1 | 1 | — |
| fr | agreement | Gemma | 7 | 0 | 0 | 7 | 3 | 3 | — |
| fr | C | Qwen | 8 | 0 | 0 | 8 | 1 | 1 | — |
| fr | C | Gemma | 8 | 0 | 0 | 8 | 3 | 3 | — |
| fr | D | Qwen | 8 | 1 | 1 | 7 | 1 | 2 | 57.14 |
| fr | D | Gemma | 8 | 1 | 1 | 7 | 3 | 4 | 71.43 |
| en | agreement | Qwen | 8 | 0 | 0 | 8 | 6 | 6 | — |
| en | agreement | Gemma | 8 | 0 | 0 | 8 | 3 | 3 | — |
| en | C | Qwen | 8 | 0 | 0 | 8 | 6 | 6 | — |
| en | C | Gemma | 8 | 0 | 0 | 8 | 3 | 3 | — |
| en | D | Qwen | 8 | 0 | 0 | 8 | 6 | 6 | — |
| en | D | Gemma | 8 | 0 | 0 | 8 | 3 | 3 | — |

| ID | C | D | Consensus |
|---|---|---|---|
| fr01 | False | False | False |
| fr02 | False | False | False |
| fr03 | False | True | None |
| fr04 | False | False | False |
| fr05 | False | False | False |
| fr06 | False | False | False |
| fr07 | False | False | False |
| fr08 | False | False | False |
| en01 | False | False | False |
| en02 | False | False | False |
| en03 | False | False | False |
| en04 | False | False | False |
| en05 | False | False | False |
| en06 | False | False | False |
| en07 | False | False | False |
| en08 | False | False | False |

These labels do not establish human agreement.
