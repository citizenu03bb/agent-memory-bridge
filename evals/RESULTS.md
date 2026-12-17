# E1 and E2 synthetic results

## E1 · 48 development cases per arm

| Arm | ID + marker present | Cases flagged |
|---|---:|---|
| A | 25/48 | — |
| B | 38/48 | — |
| C | 41/48 | branch-0, branch-1, branch-2, branch-3 |
| D | 41/48 | branch-0, branch-1, branch-2, branch-3 |

## E2 · 12 paired cases per row

| Model | Arm | Decision | Sources | Both | Schema | Wrong choice | Median input | Median output | Median seconds |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| gemma3:270m | A | 0 | 0 | 0 | 0 | 0 | 127.0 | 56.0 | 1.18 |
| gemma3:270m | B | 0 | 0 | 0 | 0 | 0 | 183.5 | 55.0 | 1.01 |
| gemma3:270m | C | 0 | 0 | 0 | 0 | 0 | 150.5 | 7.0 | 0.44 |
| gemma3:270m | D | 0 | 0 | 0 | 0 | 0 | 150.5 | 7.0 | 0.21 |
| qwen3:0.6b | A | 1 | 0 | 0 | 0 | 5 | 127.0 | 51.5 | 1.85 |
| qwen3:0.6b | B | 1 | 0 | 0 | 0 | 2 | 181.0 | 51.0 | 1.67 |
| qwen3:0.6b | C | 1 | 2 | 0 | 2 | 1 | 152.5 | 45.5 | 1.83 |
| qwen3:0.6b | D | 2 | 1 | 0 | 3 | 1 | 152.5 | 50.0 | 2.06 |

## Output diagnostics

- gemma3:270m had 0/48 readable decisions and 16/48 length stops.
- qwen3:0.6b had 14/48 readable decisions and 8/48 length stops.

## Paired decisions

| Model | Change | Gains | Losses |
|---|---|---:|---:|
| gemma3:270m | A → B | 0 | 0 |
| gemma3:270m | B → C | 0 | 0 |
| gemma3:270m | C → D | 0 | 0 |
| gemma3:270m | A → D | 0 | 0 |
| qwen3:0.6b | A → B | 0 | 0 |
| qwen3:0.6b | B → C | 1 | 1 |
| qwen3:0.6b | C → D | 1 | 0 |
| qwen3:0.6b | A → D | 2 | 1 |

## Per-case decisions

Each string follows A/B/C/D. Y = correct, N = wrong, ? = missing or invalid answer.

| Case | gemma3:270m | qwen3:0.6b |
|---|---|---|
| replace-0 | ???? | N??? |
| chain-0 | ???? | N??? |
| conflict-0 | ???? | N??? |
| cycle-0 | ???? | ???? |
| pin-0 | ???? | ???? |
| paraphrase-0 | ???? | ???? |
| scope-0 | ???? | YY?? |
| tags-0 | ???? | ???? |
| observed-0 | ???? | NNYY |
| reproduced-0 | ???? | ???Y |
| conditions-0 | ???? | ???? |
| invalidated-0 | ???? | NNNN |

Settings and model digests

```json
{
  "bridge": "659642936c147aba550a4db889277386838285ed",
  "models": {
    "gemma3:270m": "e7d36fb2c3b3293cfe56d55889867a064b3a2b22e98335f2e6e8a387e081d6be",
    "qwen3:0.6b": "7df6b6e09427a769808717c0a93cadc4ae99ed4eb8bf5ca557c90846becea435"
  },
  "options": {
    "num_ctx": 1024,
    "num_gpu": 0,
    "num_predict": 80,
    "seed": 42,
    "temperature": 0
  },
  "version": "0.40.23"
}
```
