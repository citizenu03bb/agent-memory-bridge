# E5 bis · Codex CLI historical task replay

codex-cli 0.179.0 · A search/read · B brief · C brief plus local topic index

Cached tokens are included in input. Total is input plus output. Net excludes cached input and is not a billing estimate.

| Arm | Correct | Exact | Follow-ups | Input | Cached | Output | Total | Net | CLI-seconds |
|---|---|---|---|---|---|---|---|---|---|
| A | 4 | 4 | 0 | 59115 | 37888 | 80 | 59195 | 21307 | 20.9 |
| B | 4 | 4 | 0 | 59006 | 37888 | 80 | 59086 | 21198 | 17.29 |
| C | 4 | 4 | 0 | 58841 | 37888 | 80 | 58921 | 21033 | 17.03 |

## Paired exact successes

| Change | Gains | Losses | Shared | Before | After | Saved | Saving | Net-saved |
|---|---|---|---|---|---|---|---|---|
| A→B | 0 | 0 | 4 | 59195 | 59086 | 109 | 0.18% | 109 |
| B→C | 0 | 0 | 4 | 59086 | 58921 | 165 | 0.28% | 165 |
| A→C | 0 | 0 | 4 | 59195 | 58921 | 274 | 0.46% | 274 |

## Per-task agent costs

| Task | Exact | Missing-start | Missing-end | Input | Cached | Output | Total | Net | CLI-seconds |
|---|---|---|---|---|---|---|---|---|---|
| broker-en-A | yes | — | — | 14846 | 9472 | 20 | 14866 | 5394 | 5.08 |
| broker-en-B | yes | — | — | 14764 | 9472 | 20 | 14784 | 5312 | 4.6 |
| broker-en-C | yes | — | — | 14731 | 9472 | 20 | 14751 | 5279 | 4.33 |
| graph-en-A | yes | — | — | 14794 | 9472 | 20 | 14814 | 5342 | 4.41 |
| graph-en-B | yes | — | — | 14749 | 9472 | 20 | 14769 | 5297 | 4.13 |
| graph-en-C | yes | — | — | 14709 | 9472 | 20 | 14729 | 5257 | 4.57 |
| proof-fr-A | yes | — | — | 14758 | 9472 | 20 | 14778 | 5306 | 5.95 |
| proof-fr-B | yes | — | — | 14777 | 9472 | 20 | 14797 | 5325 | 3.99 |
| proof-fr-C | yes | — | — | 14739 | 9472 | 20 | 14759 | 5287 | 4.19 |
| time-fr-A | yes | — | — | 14717 | 9472 | 20 | 14737 | 5265 | 5.45 |
| time-fr-B | yes | — | — | 14716 | 9472 | 20 | 14736 | 5264 | 4.56 |
| time-fr-C | yes | — | — | 14662 | 9472 | 20 | 14682 | 5210 | 3.94 |

## Local topic classification only

| Phase | Calls | Local-tokens | Seconds |
|---|---|---|---|
| build | 15 | 1442 | 43.006 |
| insert | 1 | 86 | 2.207 |
| warm | 0 | 0 | 0.0 |
| query | 4 | 353 | 9.435 |

- 1 sweep(s) · 470.2 local tokens per task
- 10 sweep(s) · 126.5 local tokens per task

See [protocol and limitations](E5BIS.md).
