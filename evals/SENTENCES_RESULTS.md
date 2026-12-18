# Qwen 4B · whole passage versus sentence extraction

## Decisions on the original passage after merging facts

| Set | Lang | Arm | Questions | Hits | Verified | False | Complete-pairs | Invalid-passages |
|---|---|---|---|---|---|---|---|---|
| original | en | passage | 4 | 0 | 0 | 0 | 0 | 0 |
| original | en | sentence | 4 | 1 | 1 | 0 | 1 | 0 |
| original | fr | passage | 4 | 2 | 2 | 0 | 2 | 0 |
| original | fr | sentence | 4 | 3 | 3 | 0 | 3 | 0 |
| new | en | passage | 2 | 1 | 1 | 0 | 1 | 0 |
| new | en | sentence | 2 | 1 | 1 | 0 | 1 | 0 |
| new | fr | passage | 2 | 1 | 1 | 0 | 1 | 0 |
| new | fr | sentence | 2 | 1 | 1 | 0 | 1 | 0 |

## Exact raw fields in source order and order-independent grounded tuples

| Set | Lang | Arm | Slots | Entity | Property | Value | Unit | Citation | Extras | Stored | Exact-tuples |
|---|---|---|---|---|---|---|---|---|---|---|---|
| original | en | passage | 16 | 4 | 15 | 16 | 16 | 14 | 0 | 14 | 2 |
| original | en | sentence | 16 | 4 | 16 | 16 | 15 | 16 | 0 | 15 | 4 |
| original | fr | passage | 16 | 16 | 14 | 14 | 14 | 14 | 0 | 12 | 10 |
| original | fr | sentence | 16 | 16 | 14 | 13 | 14 | 16 | 0 | 13 | 11 |
| new | en | passage | 8 | 4 | 8 | 8 | 8 | 8 | 0 | 8 | 4 |
| new | en | sentence | 8 | 4 | 8 | 8 | 8 | 8 | 0 | 8 | 4 |
| new | fr | passage | 8 | 8 | 6 | 8 | 8 | 7 | 0 | 7 | 5 |
| new | fr | sentence | 8 | 8 | 6 | 8 | 8 | 8 | 0 | 8 | 6 |

## Cost per arm, including shared question extraction

Refresh is projected total tokens to replace the first sentence in each passage once. Questions are shared across arms. Whole-passage timings on original cases come from the earlier run.

| Set | Lang | Arm | Calls | Capped | Input | Output | Seconds | Refresh |
|---|---|---|---|---|---|---|---|---|
| original | en | passage | 12 | 0 | 1263 | 1044 | 166.73 | 1879 |
| original | en | sentence | 20 | 0 | 2055 | 1186 | 157.74 | 1405 |
| original | fr | passage | 12 | 0 | 2029 | 1155 | 200.56 | 2522 |
| original | fr | sentence | 20 | 0 | 3333 | 1263 | 177.86 | 1970 |
| new | en | passage | 6 | 0 | 628 | 526 | 77.1 | 936 |
| new | en | sentence | 10 | 0 | 1024 | 600 | 77.24 | 700 |
| new | fr | passage | 6 | 0 | 1003 | 585 | 75.54 | 1246 |
| new | fr | sentence | 10 | 0 | 1655 | 633 | 85.37 | 969 |

Model qwen3:4b-instruct-2507-q4_K_M · Digest 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0
