# E4 ter · chronology, completion and scope

Freeze at 70c634b before running. Keep the detector in evals only. Reuse the [reviewed agent labels](E4BLIND.md), private E4 bis claim packet and [archived queue](E4BIS.md). Five histories, 16 notes, 24 ordered pairs, 11 arrivals after initial notes. The reference was known during design. This is diagnostic development evidence, not independent validation. No further model calls or production changes.

## Factorial design

Compare the E4 baseline and all seven non-empty combinations of three switches. Use the same candidate floor, maximum of one proposal per arrival, earlier active pool and directional handling as E4. Mask gold labels, queries and source IDs during scoring. Verify baseline proposals exactly against the archive. Keep proposals outside retrieval. A proposed replacement prunes the candidate pool as in E4 but never removes text from brief.

- **T** compares minute-resolution timestamps instead of dates, including for candidate tie breaks. Use source frontmatter timestamps normalized to UTC minutes, not file modification times. On real notes they are recording times, not proof of effective dates. Do not infer a replacement on a tie. Public fixtures with an explicit effective time use that time regardless of arrival order.
- **L** distinguishes completion evidence from lasting requirements. Recognize progress updates and completion of an actionable request. Require a later timestamp for replacement. Protect an ongoing obligation from a completion report. Do not infer that a general milestone completes a specific task without shared task evidence. Retain the original change cues.
- **S** skips pairs with different recognized scopes, different properties or explicit additive details. Use bounded English/French lexical rules before candidate selection. Treat absent scope as the default. Keep the baseline environment guard in every arm.

Primary measures are first replacement per obsolete predecessor, candidate review coverage, correct directional typing, compatible pairs flagged, and incorrect replacements. Show all counts including abstentions. Retain E4 bis top-rank exposure as a fixed baseline. Do not count a suggestion as an improved decision. Report separate bilingual synthetic controls for timing, lifecycle, scope, complementary facts and positive regressions. Count compatible controls correct only when no proposal is emitted. A conflict requires a dispute. Require no false replacements and complete coverage before considering automatic use. No post-score tuning.

## Reproduction and privacy

Replay [the report](E4TER_RESULTS.md) from the root using the development environment. The [public feature archive](e4ter.json) includes only within-history time ranks, lexical overlap counts, cue booleans and lifecycle categories. Replaying all arms needs no private text or model calls.

```sh
python -m evals.e4ter_report | cmp - evals/E4TER_RESULTS.md
```

[Feature extraction](e4ter.py) for real notes is private. For this run the 16 original notes were matched to the edited E4 bis claims and their frontmatter days checked against the prior input. Convert each timezone-aware source timestamp to floor(Unix seconds / 60) in the same nested order as the histories and notes in the private input. Keep the resulting arrays in ignored evals/runs/e4bis/minutes.json alongside input.json and the original blind packet. The command below checks correspondence with the frozen packet. No identifiers, texts or exact times should be committed.

```sh
python -m evals.e4ter | cmp - evals/e4ter.json
```

The [scorer](e4ter_report.py) verifies both ballot rounds and replays the E4 bis baseline proposals before using the reviewed agent labels. Time ranks preserve ties and order. The detector sees only preceding candidates, compares ranks without using their magnitude, and emits at most one suggestion. Tests check prefix invariance. Changes to time precision do not add lexical cues. The separate [controls](e4ter.tsv) supply effective times in a single month and cover the same situations in both languages. After scoring, the original 36 synthetic E4 arrivals were added as a regression check without changing the rules or fabricating clock times. This checks exact edges at arrival rather than decisions over the whole brief.

## Findings and limits

Minute precision on its own changes no real proposal. Completion rules alone cannot get past the same-day gate. Together they correctly type two successive progress updates. Scope and property guards independently remove one unnecessary review. The combined arm flags five of six newly obsolete predecessors on time, with two correct replacements and three more flagged as disputes. Three of eight proposed reviews concern compatible claims. None of the proposed replacements is wrong on this sample.

The missed predecessor is a specific implementation request later covered by a general completion report. The blind reviewers had additional evidence linking those claims. The detector only sees the edited text and can suggest just one predecessor for that arrival. The three other replacements lack a recognized change cue. No true conflicts were present in the reviewed reference. Source rank remained unchanged, including five stale first results in eleven queries. No improvement in agent decisions has been demonstrated.

All 22 purpose-built controls pass with TLS, versus eight at baseline. These examples exercise the rules directly. They are not independent generalization evidence. On the original E4 cases the combined arm avoids four incorrect replacements while missing eight implicit or paraphrased changes. The small edited corpus, known labels, same-day clustering and limited vocabulary argue against automatic status changes. Keep suggestions advisory. Next measure decisions and main-agent cost on unseen tasks before investing further in lexical rules.
