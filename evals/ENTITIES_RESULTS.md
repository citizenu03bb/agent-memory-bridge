# Qwen 4B · explicit entity copying

Per row, 16 fact slots, four positives, four negatives and four pairs. Invalid counts passages with a malformed extraction or unusable question.

| Mode | Lang | Arm | Entity | Citation | Grounded-exact | Hits | Verified | False | Pairs | Invalid | Empty | Extras |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| direct | en | base | 4 | 15 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| direct | en | copy | 14 | 14 | 13 | 3 | 3 | 0 | 3 | 0 | 1 | 0 |
| direct | fr | base | 15 | 14 | 11 | 2 | 2 | 0 | 2 | 0 | 0 | 0 |
| direct | fr | copy | 15 | 14 | 11 | 2 | 2 | 0 | 2 | 0 | 0 | 0 |
| reference | en | base | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 |
| reference | en | copy | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 | 0 |
| reference | fr | base | 9 | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| reference | fr | copy | 14 | 4 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Paired changes from base to copy

| Mode | Lang | Entity-gains | Entity-losses | Pair-gains | Pair-losses |
|---|---|---|---|---|---|
| direct | en | 10 | 0 | 3 | 0 |
| direct | fr | 0 | 0 | 0 | 0 |
| reference | en | 8 | 1 | 0 | 0 |
| reference | fr | 6 | 1 | 0 | 0 |

## Cost including four shared questions per row

| Mode | Lang | Arm | Input | Output | Seconds | Capped |
|---|---|---|---|---|---|---|
| direct | en | base | 1286 | 1068 | 157.4 | 0 |
| direct | en | copy | 1574 | 901 | 135.66 | 0 |
| direct | fr | base | 2050 | 1211 | 177.76 | 0 |
| direct | fr | copy | 2418 | 1152 | 185.65 | 0 |
| reference | en | base | 1518 | 1167 | 181.4 | 0 |
| reference | en | copy | 1806 | 581 | 96.37 | 0 |
| reference | fr | base | 2338 | 1268 | 208.31 | 0 |
| reference | fr | copy | 2706 | 1199 | 202.12 | 0 |

Total tokens across both modes, counting each question once per arm.

- base 10785
- copy 11216

Model qwen3:4b-instruct-2507-q4_K_M · Digest 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0
