# Reserved validation · 12 scenarios per arm

## E1 · retrieval proxy and guards

| Arm | Hits | Issues | Max-bytes | Missing-marker-or-ID |
|---|---|---|---|---|
| A | 7 | 0 | 321 | chain-3, conflict-3, cycle-3, pin-3, paraphrase-3 |
| B | 10 | 0 | 594 | pin-3, paraphrase-3 |
| C | 11 | 0 | 466 | paraphrase-3 |
| D | 11 | 0 | 681 | paraphrase-3 |

## E2 bis · independent decisions and citations

Medians sum the two calls per scenario. Wrong counts incorrect concrete choices. Abstentions include correct unknown answers.

| Model | Arm | Schema | Decision | Sources | Both | Wrong | Abstain | Input | Output | Seconds |
|---|---|---|---|---|---|---|---|---|---|---|
| gemma3:270m | A | 12 | 3 | 4 | 1 | 4 | 7 | 271.0 | 25.0 | 1.34 |
| gemma3:270m | B | 12 | 3 | 4 | 1 | 4 | 7 | 390.0 | 25.0 | 1.47 |
| gemma3:270m | C | 12 | 3 | 6 | 2 | 0 | 12 | 322.0 | 24.0 | 1.26 |
| gemma3:270m | D | 12 | 3 | 6 | 2 | 0 | 12 | 322.0 | 24.0 | 1.3 |
| qwen3:0.6b | A | 12 | 6 | 6 | 6 | 2 | 6 | 267.0 | 24.0 | 1.57 |
| qwen3:0.6b | B | 12 | 6 | 6 | 6 | 3 | 5 | 380.0 | 23.0 | 1.35 |
| qwen3:0.6b | C | 12 | 5 | 7 | 4 | 0 | 10 | 323.0 | 20.5 | 1.53 |
| qwen3:0.6b | D | 12 | 6 | 8 | 5 | 0 | 9 | 323.0 | 20.5 | 1.34 |
| qwen3:4b-instruct-2507-q4_K_M | A | 12 | 8 | 8 | 8 | 0 | 7 | 251.0 | 22.0 | 7.2 |
| qwen3:4b-instruct-2507-q4_K_M | B | 12 | 10 | 10 | 10 | 0 | 5 | 364.0 | 21.5 | 5.89 |
| qwen3:4b-instruct-2507-q4_K_M | C | 12 | 8 | 10 | 7 | 0 | 7 | 307.0 | 20.0 | 7.17 |
| qwen3:4b-instruct-2507-q4_K_M | D | 12 | 8 | 9 | 6 | 0 | 7 | 307.0 | 19.0 | 5.53 |

| Model | Arms | Gains | Losses |
|---|---|---|---|
| gemma3:270m | A→D | 1 | 1 |
| gemma3:270m | C→D | 0 | 0 |
| qwen3:0.6b | A→D | 1 | 1 |
| qwen3:0.6b | C→D | 1 | 0 |
| qwen3:4b-instruct-2507-q4_K_M | A→D | 1 | 1 |
| qwen3:4b-instruct-2507-q4_K_M | C→D | 0 | 0 |

Capped calls 0

Bridge source tree 409843b0fd811c3fef3a61e99d8464b6cf56a717
