# E3c and E3d · ambiguity and natural requests

Frozen before inference at da9abe3. Use E3's two model digests, CPU options, strict boolean schema and sequential model blocks. No tuning or retries on wrong decisions. No examples, answers, conversation history or gold labels in model inputs. No bridge or product changes.

## E3c · AmbigQA

Source: Min et al., [AmbigQA](https://ambigqa.github.io/), [AmbigNQ light](https://nlp.cs.washington.edu/ambigqa/data/ambignq_light.zip), development data, CC BY-SA 3.0 per archive. Derived selection and label mapping under the [same license](https://creativecommons.org/licenses/by-sa/3.0/). Require two or more annotations, unanimous on type. Use multipleQAs as positive, singleAnswer as negative. Deduplicate normalized text and exclude conflicting types. Sample 50 per class by seeded SHA-256 rank and shuffle with seed 42. A single answer can have multiple aliases. Consensus type measures annotated ambiguity, not universal absence of other interpretations. Compare Qwen, Gemma and the unchanged E3a heuristic. Report both recalls, balanced accuracy, failures and descriptive paired correctness. Check normalized overlap with E3b before selection. No claim about training exposure.

## E3d · WildChat

Source: Zhao et al., [WildChat-1M](https://huggingface.co/datasets/allenai/WildChat-1M), [ODC-By](https://huggingface.co/datasets/allenai/WildChat-1M/blob/main/LICENSE.md). Select 50 distinct short standalone user questions per language from filtered French and English conversations. First turn only, no assistant output. Exclude flagged toxic or redacted records, URLs, contact details, code blocks and identifiers. Screen candidates locally for privacy before inference. Exclude private or sensitive material. Use the same search clarification instruction as E3a and a French translation, with localized deterministic cues. This is a convenience sample of general requests, not parallel translations or an exhaustive scan. Dataset viewer filters may cover only part of the corpus.

No independent clarification labels. Report positive rates, invalid decisions, paired disagreements and costs, never accuracy or a winner. Do not equate language differences to a language effect. Archive only anonymous decisions and aggregate usage for WildChat. Keep source data, text, hashes linking to users and prompt logs outside version control.

## Reproduction

The [runner](e3cd.py) and [reporter](e3cd_report.py) use the pinned E3 environment. Replay the [report](E3CD_RESULTS.md) from [the archive](e3cd.json) without the source questions or models.

```sh
python -m evals.e3cd_report | cmp - evals/E3CD_RESULTS.md
```

For collection in the ignored evals/runs/e3 directory, use E3's source helper to download its reference files and download the light AmbigNQ ZIP from the link above as ambig.zip. The runner checks the raw file hashes. The WildChat [candidate selector](wild_sample.py) uses the dataset viewer's filtered train rows, first 70 distinct candidates per language in viewer order. It reads no later turns into the candidate files. The viewer marked filtered results partial. The repository head observed on collection was f12f35c1a0a6084770f68fa40a6167d36b1984e1, but the live viewer is not revision-pinned.

For a new WildChat sample, screen locally for private details, sensitive content, near duplicates, wrong language and greetings. Keep the first 50 accepted questions in each language, one per line in wild-en.txt and wild-fr.txt. Use fresh paths for new inputs. The published results are rescorable, not an exact reconstruction of private files. The original source logs and reviewed input files remain ignored. No source text is needed for routine tests.

```sh
python -m evals.e3cd ambig
python -m evals.wild_sample
# Review candidates locally before the next command.
python -m evals.e3cd wild
python -m evals.e3cd_report --collect evals/runs/e3 --archive evals/runs/e3/new.json
python -m evals.e3cd_report --verify evals/runs/e3
```

Collection checks the exact request fingerprints in both private runs. Verification against local source files checks the AmbigNQ fingerprint and both manifests. WildChat fingerprints are deliberately omitted from the released archive. The viewer sample favors short questions ending in a question mark. No inclusion probability or language-wide prevalence is inferred.

## Findings

On AmbigNQ the models flag 100/100 and 99/100 questions. The ClariQ heuristic flags one. Their near-constant decisions explain the 50–51% balanced accuracy. A broad invitation to imagine missing qualifiers may encourage overprediction. This run cannot separate the effects of wording, annotation conventions and model capacity.

On WildChat, Qwen and Gemma flag 64 and 62 questions respectively but disagree on 22 (12 English and 10 French). Rates alone cannot validate a filter. The models were asked about search clarification on general user questions, which include requests that may not require a search. These results do not evaluate larger models or measure the cost of hiding a useful memory. A direct downstream comparison would keep the same candidate memories and measure task success and critical omissions with and without filtering.
