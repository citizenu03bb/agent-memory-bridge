# Public temporal questions · provisional external check

## Protocol fixed before calls

At b69a163, compare the frozen Qwen 3 4B and Gemma 4 E4B binary decisions on 16 short user-authored forum questions. Eight French excerpts from Communauté Orange and eight English excerpts from Spotify Community, Apple Community and Super User. Search terms targeted retention, recurrence, time taken and underspecified timing requests. This is a convenience sample, not a random sample or parallel translations. Isolate a question or interrogative clause, remove names, handles and extraneous details, occasionally simplify brand references, spelling or punctuation. Some questions refer to context available only in the thread. Evaluate the standalone excerpt, not the author's original intent. Do not publish source URLs, excerpts, prompts containing them, or author metadata.

Before either evaluated model runs, two other local checkpoints (Ministral 3B and Gemma 3 1B) independently assign a temporal category or unknown, without thread, IDs, peer answers or predictions. Convert each known category to a positive binary label. Score only binary agreement by default, display all disagreements and score against each annotator separately. Keep category disagreements distinct from binary disagreement. No post-hoc adjudication, retries on model errors or tuning. Unknown means the measure cannot be determined among the four choices, including out-of-scope requests. This is a provisional machine reference, not independent human ground truth. Shared Gemma lineage and prior Ministral weaknesses are possible biases.

Count valid passes of positive references and rejections of negative ones per language. Invalid decisions never earn credit. Balanced accuracy is the mean of both recalls and is undefined when either class is absent. No paired-topic metric or deployment threshold on this small unpaired sample. Time and tokens concern the binary decision only.

## Reproduction and privacy

Replay [the report](PUBLIC_RESULTS.md) from [de-identified decisions](public_decisions.json) without the question text or Ollama. The local study directory under ignored evals/runs/public16 contains the edited questions, a separate source ledger and the request logs. These are linkable to public posts and must stay private. The released artifact permits rescoring, not independent recovery of the questions. This sample covers support and community posts, not private bridge history.

```sh
python -m evals.public_report | cmp - evals/PUBLIC_RESULTS.md
```

For a new sample, prepare an ignored directory containing a file named questions with eight distinct French then eight English excerpts, one per line. Keep any source ledger separate. The [collector](public_questions.py) reads only the questions. Use fresh paths and one writer. Resume with identical inputs. The evaluated models use the pinned transfer settings. The local annotator tags and actual digests are recorded in the archive. Check digests before comparing replications.

```sh
python -m evals.public_questions --folder evals/runs/new16 --output evals/runs/new16/results.json
python -m evals.public_report --archive evals/runs/new16/results.json
```

For a human audit give two people only the de-identified questions in separate shuffled orders. Before revealing any predictions, ask whether one of duration, recurrence interval, lateness versus a schedule or data retention is uniquely identifiable. Missing units and numerical values are acceptable. Record true for yes, false for no, null for uncertain. Store a private JSON object with first and second keys, each mapping fr01 through fr08 and en01 through en08 to those votes in original order. The [scorer](public_report.py) adds the human consensus subset separately. No annotator names are needed.

```sh
python -m evals.public_report --human evals/runs/public16/votes.json
```

## Exploratory audit after observing the collapsed first reference

Both original annotators assigned a known category to all questions. Freeze those results. Run a separate blind audit with two additional local checkpoints, Qwen 3.5 4B and Gemma 4 12B text. These are different models from the evaluated gates but come from the same model families. They receive no predictions or prior votes. Require an explicit context check and identification of a measure, with a rejection if either is missing. This audit was designed after observing first-pass results and cannot confirm the methods independently. Report all disagreements and score the binary consensus only, without selecting an annotator based on agreement with a tested gate. No further changes to the task or evaluated outputs.

[Audit script](public_audit.py), [binary votes](public_audit.json) and [audit report](PUBLIC_AUDIT.md). Replay locally with the following command.

```sh
python -m evals.public_audit | cmp - evals/PUBLIC_AUDIT.md
```

The optional collection mode uses the original private directory, a fixed English audit instruction for both languages, the installed checkpoints and an exclusive output path. Use only in a clean replica with the original input order. Treat its English-only rubric as a possible source of language bias.

## Findings

The initial pair agrees on a positive label for all 16 items, despite five category disagreements. The audit agrees on a negative label for 15 and disagrees on one. Neither consensus contains both classes. No reliable balanced accuracy or ranking is available. Model and rubric changed together, so the cause cannot be attributed to either in isolation. Across these excerpts Qwen passes 7/8 French and 2/8 English questions, Gemma 5/8 in each language. These are decision rates, not accuracy.

Two private shuffled TSV sheets can also be scored directly with the following command after separate blind reviews. Each needs a header and three columns (ID, question, true/false/?). Do not share the reports with reviewers before collecting both votes.

```sh
python -m evals.public_report --sheets evals/runs/public16/blind-1.tsv evals/runs/public16/blind-2.tsv
```
