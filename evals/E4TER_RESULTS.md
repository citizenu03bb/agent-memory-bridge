# E4 ter · chronology, completion and scope

T = minutes, L = lifecycle, S = scope and property guards. Each arm replays the same five histories and 11 arrivals.

Of 6 newly obsolete notes, prompted counts timely review suggestions and typed counts correct replacement directions. Brief remains unchanged. It quotes stale guidance in 5 queries, including 5 at rank one. Covered counts those first results flagged in time.

| Arm | Reviews | Skipped | Prompted | Typed | Wrong-replacements | Compatible-flags | Covered |
|---|---|---|---|---|---|---|---|
| base | 9 | 2 | 5 | 0 | 0 | 4 | 5 |
| T | 9 | 2 | 5 | 0 | 0 | 4 | 5 |
| L | 9 | 2 | 5 | 0 | 0 | 4 | 5 |
| S | 8 | 3 | 5 | 0 | 0 | 3 | 5 |
| TL | 9 | 2 | 5 | 2 | 0 | 4 | 5 |
| TS | 8 | 3 | 5 | 0 | 0 | 3 | 5 |
| LS | 8 | 3 | 5 | 0 | 0 | 3 | 5 |
| TLS | 8 | 3 | 5 | 2 | 0 | 3 | 5 |

## Synthetic controls · 11 per language

EN and FR count correct decisions. Wrong replacements, missed replacements and unnecessary reviews on compatible pairs can overlap.

| Arm | EN | FR | Wrong-replacements | Missed-replacements | Compatible-flags |
|---|---|---|---|---|---|
| base | 4 | 4 | 6 | 6 | 8 |
| T | 6 | 6 | 6 | 2 | 8 |
| L | 7 | 7 | 4 | 4 | 4 |
| S | 6 | 6 | 2 | 6 | 4 |
| TL | 9 | 9 | 4 | 0 | 4 |
| TS | 8 | 8 | 2 | 2 | 4 |
| LS | 9 | 9 | 0 | 4 | 0 |
| TLS | 11 | 11 | 0 | 0 | 0 |

| Arm | Errors-and-predictions |
|---|---|
| base | same-day/en=dispute, same-day/fr=dispute, late-import/en=dispute, late-import/fr=dispute, task/en=dispute, task/fr=dispute, obligation/en=forward, obligation/fr=forward, partial/en=dispute, partial/fr=dispute, exception/en=forward, exception/fr=forward, complement/en=forward, complement/fr=forward |
| T | task/en=dispute, task/fr=dispute, obligation/en=forward, obligation/fr=forward, partial/en=dispute, partial/fr=dispute, exception/en=forward, exception/fr=forward, complement/en=forward, complement/fr=forward |
| L | same-day/en=dispute, same-day/fr=dispute, late-import/en=dispute, late-import/fr=dispute, exception/en=forward, exception/fr=forward, complement/en=forward, complement/fr=forward |
| S | same-day/en=dispute, same-day/fr=dispute, late-import/en=dispute, late-import/fr=dispute, task/en=dispute, task/fr=dispute, obligation/en=forward, obligation/fr=forward, partial/en=dispute, partial/fr=dispute |
| TL | exception/en=forward, exception/fr=forward, complement/en=forward, complement/fr=forward |
| TS | task/en=dispute, task/fr=dispute, obligation/en=forward, obligation/fr=forward, partial/en=dispute, partial/fr=dispute |
| LS | same-day/en=dispute, same-day/fr=dispute, late-import/en=dispute, late-import/fr=dispute |
| TLS | — |

## Additional regression check · original E4 arrivals at day resolution

| Arm | Correct | Total | Wrong-replacements | Missed-families |
|---|---|---|---|---|
| base | 22 | 36 | 4 | complement, implicit, paraphrase, scope |
| TLS | 28 | 36 | 0 | implicit, paraphrase |

See [protocol and limitations](E4TER.md).
