# E5 ter · historical development resumes

codex-cli 0.179.0 · two task snapshots, three routes.

Completed sessions only. Input includes cached tokens. Net = input minus cached plus output. Passed includes independent regression checks. CLI time excludes independent verification.

| Task | Verified | Passed | Docs | Rereads | Memory-bytes | Commands | Checks | Cited | Missing | Input | Cached | Output | Total | Net | CLI-s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| graph-A | 1 | 40 | 2 | 0 | 2618 | 4 | 1 | 1 | — | 80750 | 72912 | 573 | 81323 | 8411 | 24.496 |
| graph-B | 1 | 40 | 2 | 2 | 3396 | 4 | 1 | 1 | — | 81854 | 73642 | 604 | 82458 | 8816 | 23.399 |
| graph-C | 1 | 40 | 2 | 2 | 2494 | 4 | 1 | 1 | — | 81007 | 73003 | 602 | 81609 | 8606 | 24.279 |
| scope-A | 1 | 41 | 2 | 0 | 1838 | 3 | 1 | 1 | — | 66825 | 57942 | 632 | 67457 | 9515 | 24.444 |
| scope-B | 1 | 41 | 2 | 2 | 2819 | 3 | 1 | 1 | — | 68354 | 58947 | 623 | 68977 | 10030 | 23.464 |
| scope-C | 1 | 41 | 2 | 2 | 2129 | 4 | 1 | 1 | — | 83998 | 75202 | 761 | 84759 | 9557 | 29.02 |

## Paired verified fixes only

| Change | Shared | Before | After | Saved | Saving | Net-before | Net-after | Net-saved | Net-saving |
|---|---|---|---|---|---|---|---|---|---|
| A→B | 2 | 148780 | 151435 | -2655 | -1.78% | 17926 | 18846 | -920 | -5.13% |
| B→C | 2 | 151435 | 166368 | -14933 | -9.86% | 18846 | 18163 | 683 | 3.62% |
| A→C | 2 | 148780 | 166368 | -17588 | -11.82% | 17926 | 18163 | -237 | -1.32% |

## Local classification cost for C

| Phase | Calls | Local-tokens | Seconds |
|---|---|---|---|
| Shared-base | 4 | 368 | 9.793 |
| Insertions | 8 | 772 | 25.296 |
| Queries | 4 | 260 | 7.258 |

The shared base was reused. One interrupted infrastructure attempt has no final usage. See [protocol and limitations](E5TER.md).
