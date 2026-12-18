# R1 · deterministic review suggestions

Replay with `python -m evals.r1` from the repository root in the project environment.
The command runs the public controls and scores archived decisions against the
frozen E4 bis blind ballots, including their second pass. Only maintainers with
the ignored inputs can regenerate `r1.json` using `python -m evals.r1 --rebuild`.
This checks the frozen packet and E4 ter features first. The archive contains
only lists by history and arrival, each holding zero-based source, target and
proposal kind per pair. No text, timestamp or query is exported.

Each prefix contains bodies and dates only, in one shared scope, without prior
links. Use original day precision for E4 and UTC minutes for the other replays.
Compare the newest arrival with every earlier note. Never apply a proposal or
remove candidates. Several pairs may be suggested at once. For synthetic cases
require the exact incident edges including direction for replacements. Conflicts
are reported with the incoming ID first on these fixtures. A request for context
does not count as a conflict. For real histories count a newly obsolete note
only on the first arrival replacing it. Any suggestion on that pair prompts
review. Only a correctly directed likely replacement earns typed credit.
Count workload and errors across all pairs, including repeated replacements.

| Known controls | E4 ter TLS | R1 |
|---|---:|---:|
| E4 arrivals correct | 28/36 | 32/36 |
| E4 ter temporal and scope controls | 22/22 | 22/22 |
| E4 bis timely prompts | 5/6 | 5/6 |
| E4 bis timely correctly directed replacements | 2/6 | 4/6 |
| E4 bis compatible pairs flagged | 3/17 | 0/17 |
| E4 bis incorrect replacement suggestions | 0 | 0 |
| E4 bis total review pairs | 8 | 6 |

The [TLS reference](E4TER_RESULTS.md) selected at most one pair per arrival.
R1 suggests two pairs on one arrival, including an already obsolete predecessor.
The six suggestions comprise five likely replacements and one request for context.
One broad task closed by a progress report remains undetected. The four E4
misses are the English and French paraphrases in `trace` and `sync` with
insufficient lexical overlap.

These are development regressions. We inspected errors and adjusted requirement,
migration and overlap rules on these examples. The five edited histories have
24 pairs, seven replacement pairs and no conflicts. The two blind Codex reviews
are not human validation. Public CI checks the frozen real scores and executes
the synthetic detector. It cannot regenerate private predictions. These scores
do not establish generalization, review acceptance or any change to retrieval.
