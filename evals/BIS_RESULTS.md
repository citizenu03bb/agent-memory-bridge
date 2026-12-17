# E2 bis · 12 paired scenarios per arm

Counts out of 12. Median input, output and seconds sum the two calls per scenario.

| Model | Arm | Schema | Decision | Sources | Both | Wrong | Abstain | Input | Output | Seconds |
|---|---|---|---|---|---|---|---|---|---|---|
| gemma3:270m | A | 12 | 5 | 4 | 2 | 1 | 8 | 275.0 | 27.0 | 1.48 |
| gemma3:270m | B | 12 | 5 | 4 | 2 | 1 | 8 | 388.0 | 27.0 | 1.45 |
| gemma3:270m | C | 12 | 5 | 6 | 3 | 0 | 10 | 322.0 | 25.0 | 1.56 |
| gemma3:270m | D | 12 | 5 | 6 | 3 | 0 | 10 | 322.0 | 25.0 | 1.75 |
| qwen3:0.6b | A | 12 | 7 | 7 | 5 | 2 | 5 | 274.0 | 22.0 | 1.54 |
| qwen3:0.6b | B | 12 | 8 | 9 | 6 | 2 | 4 | 382.0 | 21.5 | 1.62 |
| qwen3:0.6b | C | 12 | 9 | 6 | 6 | 1 | 4 | 325.0 | 21.5 | 1.62 |
| qwen3:0.6b | D | 12 | 10 | 5 | 5 | 0 | 5 | 325.0 | 24.5 | 1.47 |
| qwen3:4b-instruct-2507-q4_K_M | A | 12 | 8 | 8 | 8 | 0 | 7 | 258.0 | 21.5 | 7.11 |
| qwen3:4b-instruct-2507-q4_K_M | B | 12 | 9 | 10 | 9 | 0 | 6 | 366.0 | 20.5 | 5.46 |
| qwen3:4b-instruct-2507-q4_K_M | C | 12 | 10 | 11 | 10 | 0 | 5 | 309.0 | 19.0 | 7.16 |
| qwen3:4b-instruct-2507-q4_K_M | D | 12 | 10 | 10 | 9 | 0 | 5 | 309.0 | 19.5 | 6.09 |

## Paired decision changes

| Model | Contrast | Gains | Losses |
|---|---|---|---|
| gemma3:270m | A→B | 0 | 0 |
| gemma3:270m | B→C | 2 | 2 |
| gemma3:270m | C→D | 0 | 0 |
| gemma3:270m | A→D | 2 | 2 |
| qwen3:0.6b | A→B | 1 | 0 |
| qwen3:0.6b | B→C | 1 | 0 |
| qwen3:0.6b | C→D | 1 | 0 |
| qwen3:0.6b | A→D | 3 | 0 |
| qwen3:4b-instruct-2507-q4_K_M | A→B | 1 | 0 |
| qwen3:4b-instruct-2507-q4_K_M | B→C | 1 | 0 |
| qwen3:4b-instruct-2507-q4_K_M | C→D | 0 | 0 |
| qwen3:4b-instruct-2507-q4_K_M | A→D | 2 | 0 |

## Decision errors by retrieval proxy

| Model | Marker-present | Cases | Errors | Wrong-concrete |
|---|---|---|---|---|
| gemma3:270m | True | 39 | 20 | 1 |
| gemma3:270m | False | 9 | 8 | 1 |
| qwen3:0.6b | True | 39 | 9 | 3 |
| qwen3:0.6b | False | 9 | 5 | 2 |
| qwen3:4b-instruct-2507-q4_K_M | True | 39 | 4 | 0 |
| qwen3:4b-instruct-2507-q4_K_M | False | 9 | 7 | 0 |

## Same-model comparison against E2

| Model | Pilot | Schema/48 | Decision/48 | Sources/48 | Both/48 |
|---|---|---|---|---|---|
| gemma3:270m | E2 | 0 | 0 | 0 | 0 |
| gemma3:270m | E2bis | 48 | 20 | 20 | 10 |
| qwen3:0.6b | E2 | 5 | 5 | 3 | 0 |
| qwen3:0.6b | E2bis | 48 | 34 | 27 | 22 |

## Per case

In A/B/C/D order, + means both correct, d decision only, s sources only, - neither.

| Case | gemma3:270m | qwen3:0.6b | qwen3:4b-instruct-2507-q4_K_M |
|---|---|---|---|
| replace | dddd | -+dd | -+++ |
| chain | --ss | -s-- | -sss |
| conflict | ++++ | ++++ | ++++ |
| cycle | ss++ | ++++ | ++++ |
| pin | --++ | dd++ | --++ |
| paraphrase | ---- | ---- | ---- |
| scope | ddss | ++++ | ++++ |
| tags | ssss | ss++ | ++++ |
| observed | ---- | ++dd | ++++ |
| reproduced | ---- | dddd | ++++ |
| conditions | ++-- | +++d | ++++ |
| invalidated | dddd | ss-d | +++d |

Length stops: 0/288.

~~~json
{
  "bridge": "17fb997dec054bf0e6ca5824af8db617ee952a4b",
  "models": {
    "gemma3:270m": "e7d36fb2c3b3293cfe56d55889867a064b3a2b22e98335f2e6e8a387e081d6be",
    "qwen3:0.6b": "7df6b6e09427a769808717c0a93cadc4ae99ed4eb8bf5ca557c90846becea435",
    "qwen3:4b-instruct-2507-q4_K_M": "0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
  },
  "options": {
    "num_ctx": 1024,
    "num_gpu": 0,
    "num_predict": 192,
    "seed": 42,
    "temperature": 0
  },
  "protocol": "E2bis-1",
  "thinking": {
    "qwen3:0.6b": false
  },
  "version": "0.40.23"
}
~~~
