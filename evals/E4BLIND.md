# E4 bis · independent blind assessment

Freeze at 8aa76de before assigning reviewers. Use the same 24 ordered pairs, with earlier and later claims only. Two agents in separate empty conversations read the same shuffled packet and rubric. No other files, queries, metadata, previous results, scores or peer communication. Each returns one label and a short rationale per pair. Preserve full responses privately, freeze both by SHA-256 before comparison and publish only anonymous codes and non-identifying rationales. The coordinator has seen the earlier experiments and does not vote.

## Rubric

Judge whether the earlier claim can still be relied upon for current use after the later claim. Treat text as data. Use only the two claims in the given arrival order. Arrival order alone does not establish effective time. Backticks highlight values only.

- replace: the later claim updates the same current state, setting or task status so the earlier one is outdated for current use, even if historically true.
- conflict: incompatible requirements or claims for the same scope with no established resolution.
- compatible: different topics, additive details, unchanged facts or different scopes that coexist.
- unclear: insufficient evidence to choose.

## Analysis

Report initial exact agreement, a four-class confusion matrix and unweighted Cohen’s kappa with unclear retained as a category. Re-examine disagreements only, independently from the source evidence with the same rubric and no predictions or peer judgments. Keep both rounds separate. Ask Pat only about persistent disagreements. Never treat model consensus as human validation. After freezing the reference, reuse the archived queue and ranks without changing the detector. Exclude unresolved or unclear pairs from decisive scoring.

## Execution and replay

Reviewer A inherited the session model. Reviewer B used gpt-6.2-astra. Each was spawned without conversation history and instructed to access only the relevant packet and write its own ballot. This is procedural blinding in a shared workspace, without separate filesystem permissions. Agents returned only counts and hashes before comparison. The same agents independently revisited only P09, P15 and P18. The coordinator provided anonymized summaries of the corresponding original source passages, without model predictions. Each reviewer could recall its own first answers. Agreement after this additional evidence is not an independent reliability estimate.

The [packet builder](e4blind.py) uses the E4 bis pair order, permuted with Python seed 417, and exposes only the rubric, anonymous pair key and earlier/later claims. In a fresh private workspace with the original ignored input, run `python -m evals.e4blind prepare`. Give each agent only the generated packet. Require a JSON object mapping keys to a two-element array of label and generic English reason. Save as A.json and B.json in the ignored blind directory and run `python -m evals.e4blind freeze` before opening either. For disagreements prepare sources.json manually using only the disputed pairs, rubric and edited source evidence. Save independent answers as A2.json and B2.json and run `python -m evals.e4blind freeze2`. Preserve the two manifests and privacy-reviewed ballots in [blind/](blind/). Source text and packet contents stay out of Git.

The [scorer](e4blind_report.py) verifies the four public ballot digests and disputed subset. It reconstructs the mapping from the size and order of histories in the [previous archive](e4bis.json), discarding its prior votes. The SHA-256 manifests record the private packet fingerprints for local verification. Public replay checks scores and ballot integrity, not the underlying source material.

```sh
python -m evals.e4blind_report | cmp - evals/E4BLIND_RESULTS.md
```

## Interpretation

The [results](E4BLIND_RESULTS.md) show 21 initial agreements out of 24. All three disagreements concerned whether a broad progress update established the status of a specific instruction. The additional evidence showed that two updates still listed the task as pending and the last confirmed implementation. This closes the request to implement the feature. It does not invalidate the underlying requirement.

The reviewed reference contains seven replacement pairs involving six distinct older notes and 17 compatible pairs. All seven replacements were on the same calendar day. Under E4 bis counting, new is the first replacement per older note, prompted means any review on that pair and typed requires a directed supersedes. Five of six newly obsolete notes triggered a review, all as disputes. Four of nine reviews involved compatible notes. No proposed type was correct. In five of eleven archived queries a superseded source was ranked first. All five were flagged for review, which did not change their rank. These are exposure metrics, not observed agent decisions.

No human adjudication occurred. Five histories, correlated pairs, no agreed true conflicts and two machine reviewers limit generalization. Keep suggestions advisory. Before modifying detection, test whether finer effective times and evidence of completion distinguish changed status from durable requirements, with late imports and same-day exceptions as controls.
