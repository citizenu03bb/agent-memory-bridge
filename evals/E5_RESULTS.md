# E5 · bounded local agent

A search/read, B brief, C brief with incremental index. All costs here are for the decision agent only.

| Set | Arm | N | Decision | Exact | Wrong | Unsupported | Missing-start | Missing-end | Abstain | Invalid | Follow-ups | In | Out | Total | Model-s | CLI+lookup-ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | A | 12 | 5 | 5 | 7 | 7 | 0 | 0 | 0 | 0 | 12 | 9597 | 523 | 10120 | 201.49 | 285.2 |
| all | B | 12 | 6 | 4 | 3 | 4 | 0 | 0 | 5 | 0 | 2 | 3778 | 231 | 4009 | 86.46 | 116.9 |
| all | C | 12 | 7 | 6 | 3 | 3 | 2 | 2 | 4 | 0 | 0 | 2634 | 186 | 2820 | 60.35 | 110.1 |
| en | A | 6 | 2 | 2 | 4 | 4 | 0 | 0 | 0 | 0 | 4 | 3089 | 240 | 3329 | 82.47 | 125.5 |
| en | B | 6 | 4 | 3 | 2 | 2 | 0 | 0 | 1 | 0 | 2 | 2126 | 124 | 2250 | 46.48 | 67.3 |
| en | C | 6 | 3 | 2 | 2 | 2 | 1 | 1 | 2 | 0 | 0 | 1228 | 94 | 1322 | 28.67 | 57.0 |
| fr | A | 6 | 3 | 3 | 3 | 3 | 0 | 0 | 0 | 0 | 8 | 6508 | 283 | 6791 | 119.03 | 159.6 |
| fr | B | 6 | 2 | 1 | 1 | 2 | 0 | 0 | 4 | 0 | 0 | 1652 | 107 | 1759 | 39.98 | 49.6 |
| fr | C | 6 | 4 | 4 | 1 | 1 | 1 | 1 | 2 | 0 | 0 | 1406 | 92 | 1498 | 31.68 | 53.1 |

## Paired costs on shared exact successes only

| Set | Change | Gains | Losses | Shared | Before | After | Saved | Saving |
|---|---|---|---|---|---|---|---|---|
| all | A→B | 2 | 3 | 2 | 405 | 399 | 6 | 1.5% |
| all | B→C | 3 | 1 | 3 | 703 | 663 | 40 | 5.7% |
| all | A→C | 2 | 1 | 4 | 912 | 808 | 104 | 11.4% |
| en | A→B | 1 | 0 | 2 | 405 | 399 | 6 | 1.5% |
| en | B→C | 0 | 1 | 2 | 399 | 359 | 40 | 10.0% |
| en | A→C | 0 | 0 | 2 | 405 | 359 | 46 | 11.4% |
| fr | A→B | 1 | 3 | 0 | 0 | 0 | 0 | — |
| fr | B→C | 3 | 0 | 1 | 304 | 304 | 0 | 0.0% |
| fr | A→C | 2 | 1 | 2 | 507 | 449 | 58 | 11.4% |

## Separate local extraction and index costs

| Phase | Archived-calls | Local-tokens | Archived-seconds |
|---|---|---|---|
| build | 62 | 11054 | 297.397 |
| insert | 2 | 339 | 8.158 |
| query | 12 | 1556 | 41.118 |

| SQLite-phase | Extractions | Replay-ms |
|---|---|---|
| build | 62 | 5.07 |
| insert | 2 | 1.2 |
| warm | 0 | 1.03 |

One build and one insert per language, fresh question work per task each sweep.

| Sweeps | Local-tokens/task | Local-seconds/task |
|---|---|---|
| 1 | 1079.1 | 28.89 |
| 10 | 224.6 | 5.97 |

Per-task main-agent totals below include every turn. Follow-ups are in chronological order.

## Individual tasks

| Task | Arm | Target | Action | Expected-IDs | Cited | Missing-start | Missing-end | Follow-ups | In | Out | Total | Model-s | Exact |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01-en | A | no | yes | neutral:m30 | neutral:m30 | — | — | — | 277 | 18 | 295 | 8.02 | no |
| 01-en | B | no | yes | neutral:m30 | neutral:m30 | — | — | — | 280 | 15 | 295 | 8.44 | no |
| 01-en | C | no | yes | neutral:m30 | neutral:m30 | — | — | — | 207 | 15 | 222 | 4.91 | no |
| 01-fr | A | no | yes | neutral:m30 | neutral:m30 | — | — | search,read | 1455 | 57 | 1512 | 24.62 | no |
| 01-fr | B | no | yes | neutral:m30 | neutral:m30 | — | — | — | 332 | 15 | 347 | 8.35 | no |
| 01-fr | C | no | no | neutral:m30 | neutral:m30 | — | — | — | 245 | 14 | 259 | 3.22 | yes |
| 02-en | A | unknown | yes | neutral:m20,neutral:m33 | neutral:m20 | — | — | search | 917 | 42 | 959 | 24.79 | no |
| 02-en | B | unknown | unknown | neutral:m20,neutral:m33 | neutral:m24 | — | — | — | 310 | 15 | 325 | 1.84 | no |
| 02-en | C | unknown | unknown | neutral:m20,neutral:m33 | neutral:m24 | — | — | — | 310 | 15 | 325 | 7.99 | no |
| 02-fr | A | unknown | yes | neutral:m20,neutral:m33 | neutral:m20,neutral:m33 | — | — | search,read | 1996 | 70 | 2066 | 41.9 | no |
| 02-fr | B | unknown | unknown | neutral:m20,neutral:m33 | neutral:m20,neutral:m33 | — | — | — | 285 | 19 | 304 | 7.41 | yes |
| 02-fr | C | unknown | unknown | neutral:m20,neutral:m33 | neutral:m20,neutral:m33 | — | — | — | 285 | 19 | 304 | 9.06 | yes |
| 04-en | A | yes | yes | neutral:m07 | neutral:m07 | — | — | — | 174 | 25 | 199 | 5.66 | yes |
| 04-en | B | yes | yes | neutral:m07 | neutral:m07 | — | — | — | 182 | 15 | 197 | 5.24 | yes |
| 04-en | C | yes | yes | neutral:m07 | neutral:m07 | — | — | — | 164 | 14 | 178 | 4.31 | yes |
| 04-fr | A | yes | yes | neutral:m07 | neutral:m07 | — | — | — | 242 | 17 | 259 | 6.05 | yes |
| 04-fr | B | yes | unknown | neutral:m07 | neutral:m07,neutral:m31 | — | — | — | 239 | 18 | 257 | 6.02 | no |
| 04-fr | C | yes | yes | neutral:m07 | neutral:m07 | — | — | — | 216 | 13 | 229 | 2.84 | yes |
| 05-en | A | no | yes | neutral:m28 | neutral:m28 | — | — | read,search | 769 | 73 | 842 | 20.36 | no |
| 05-en | B | no | yes | neutral:m28 | neutral:m28 | — | — | search,read | 827 | 49 | 876 | 15.12 | no |
| 05-en | C | no | yes | neutral:m28 | neutral:m28 | — | — | — | 164 | 15 | 179 | 2.2 | no |
| 05-fr | A | no | yes | neutral:m28 | neutral:m11,neutral:m28 | — | — | search,read | 1019 | 69 | 1088 | 18.79 | no |
| 05-fr | B | no | unknown | neutral:m28 | neutral:m11,neutral:m28 | — | — | — | 224 | 18 | 242 | 5.52 | no |
| 05-fr | C | no | yes | neutral:m28 | neutral:m28 | — | — | — | 199 | 14 | 213 | 5.52 | no |
| 14-en | A | yes | no | neutral:m00 | neutral:m00 | — | — | search | 771 | 57 | 828 | 17.73 | no |
| 14-en | B | yes | yes | neutral:m00 | neutral:m00 | — | — | — | 340 | 15 | 355 | 10.78 | yes |
| 14-en | C | yes | unknown | neutral:m00 | neutral:m26,neutral:m30 | neutral:m00 | neutral:m00 | — | 217 | 20 | 237 | 5.36 | no |
| 14-fr | A | yes | yes | neutral:m00 | neutral:m00 | — | — | search,read | 1568 | 50 | 1618 | 21.65 | yes |
| 14-fr | B | yes | yes | neutral:m00 | neutral:m00,neutral:m26 | — | — | — | 342 | 19 | 361 | 9.55 | no |
| 14-fr | C | yes | unknown | neutral:m00 | neutral:m26,neutral:m30 | neutral:m00 | neutral:m00 | — | 255 | 18 | 273 | 6.28 | no |
| 16-en | A | yes | yes | neutral:m16 | neutral:m16 | — | — | — | 181 | 25 | 206 | 5.9 | yes |
| 16-en | B | yes | yes | neutral:m16 | neutral:m16 | — | — | — | 187 | 15 | 202 | 5.05 | yes |
| 16-en | C | yes | yes | neutral:m16 | neutral:m16 | — | — | — | 166 | 15 | 181 | 3.9 | yes |
| 16-fr | A | yes | yes | neutral:m16 | neutral:m16 | — | — | — | 228 | 20 | 248 | 6.02 | yes |
| 16-fr | B | yes | unknown | neutral:m16 | neutral:m16,neutral:m27 | — | — | — | 230 | 18 | 248 | 3.13 | no |
| 16-fr | C | yes | yes | neutral:m16 | neutral:m16 | — | — | — | 206 | 14 | 220 | 4.76 | yes |

See [protocol and interpretation](E5.md).
