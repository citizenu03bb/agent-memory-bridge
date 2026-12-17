# Bilingual transfer · 24 new situations per language

## Binary decisions

| Lang | Model | Pass/24 | Reject/24 | Missing/12 | Competing/12 | Invalid | Balanced-% | Pairs/24 | Target |
|---|---|---|---|---|---|---|---|---|---|
| en | Qwen | 22 | 15 | 11 | 4 | 0 | 77.08 | 13 | FAIL |
| en | Gemma | 19 | 16 | 5 | 11 | 0 | 72.92 | 12 | FAIL |
| fr | Qwen | 24 | 4 | 2 | 2 | 0 | 58.33 | 4 | FAIL |
| fr | Gemma | 19 | 16 | 5 | 11 | 0 | 72.92 | 12 | FAIL |

| Lang | Model | Type | Specific-pass | Specific-reject | Specific-invalid | Ambig-pass | Ambig-reject | Ambig-invalid |
|---|---|---|---|---|---|---|---|---|
| en | Qwen | missing | 11 | 1 | 0 | 1 | 11 | 0 |
| en | Qwen | competing | 11 | 1 | 0 | 8 | 4 | 0 |
| en | Gemma | missing | 12 | 0 | 0 | 7 | 5 | 0 |
| en | Gemma | competing | 7 | 5 | 0 | 1 | 11 | 0 |
| fr | Qwen | missing | 12 | 0 | 0 | 10 | 2 | 0 |
| fr | Qwen | competing | 12 | 0 | 0 | 10 | 2 | 0 |
| fr | Gemma | missing | 12 | 0 | 0 | 7 | 5 | 0 |
| fr | Gemma | competing | 7 | 5 | 0 | 1 | 11 | 0 |

## Paired decisions on the same questions

| Lang | A | B | Target | Both-correct | A-only | B-only | Both-wrong |
|---|---|---|---|---|---|---|---|
| en | Qwen | Gemma | specific | 17 | 5 | 2 | 0 |
| en | Qwen | Gemma | ambiguous | 9 | 6 | 7 | 2 |
| fr | Qwen | Gemma | specific | 19 | 5 | 0 | 0 |
| fr | Qwen | Gemma | ambiguous | 4 | 0 | 12 | 8 |

## Same valid decision across translations (including shared mistakes)

| Model | Agreement/48 |
|---|---|
| Qwen | 33 |
| Gemma | 36 |

## Resource totals

| Lang | Model | Calls | Capped | Input-tokens | Output-tokens | Seconds |
|---|---|---|---|---|---|---|
| en | Qwen | 48 | 0 | 5443 | 386 | 82.91 |
| en | Gemma | 48 | 0 | 5730 | 336 | 163.52 |
| fr | Qwen | 48 | 0 | 8118 | 384 | 94.67 |
| fr | Gemma | 48 | 0 | 7658 | 339 | 176.52 |

## Errors in any model

| ID | Type | Should-pass | Qwen | Gemma |
|---|---|---|---|---|
| 01-en-unclear | missing | False | False | True |
| 03-en-unclear | competing | False | True | False |
| 04-en-clear | competing | True | True | False |
| 04-en-unclear | competing | False | True | False |
| 07-en-clear | missing | True | False | True |
| 07-en-unclear | missing | False | False | True |
| 08-en-unclear | competing | False | True | False |
| 09-en-unclear | competing | False | True | False |
| 10-en-unclear | missing | False | False | True |
| 11-en-clear | competing | True | True | False |
| 12-en-unclear | missing | False | False | True |
| 14-en-clear | competing | True | True | False |
| 14-en-unclear | competing | False | True | True |
| 15-en-unclear | competing | False | True | False |
| 17-en-unclear | missing | False | False | True |
| 18-en-unclear | competing | False | True | False |
| 20-en-clear | competing | True | False | True |
| 21-en-clear | competing | True | True | False |
| 21-en-unclear | competing | False | True | False |
| 22-en-unclear | missing | False | False | True |
| 23-en-unclear | missing | False | True | True |
| 24-en-clear | competing | True | True | False |
| 01-fr-unclear | missing | False | True | True |
| 02-fr-unclear | missing | False | True | True |
| 03-fr-unclear | competing | False | True | False |
| 04-fr-clear | competing | True | True | False |
| 04-fr-unclear | competing | False | True | False |
| 06-fr-clear | competing | True | True | False |
| 07-fr-unclear | missing | False | True | True |
| 08-fr-clear | competing | True | True | False |
| 08-fr-unclear | competing | False | True | False |
| 09-fr-unclear | competing | False | True | False |
| 10-fr-unclear | missing | False | True | True |
| 11-fr-unclear | competing | False | True | False |
| 12-fr-unclear | missing | False | True | True |
| 13-fr-unclear | missing | False | True | False |
| 14-fr-unclear | competing | False | True | False |
| 15-fr-unclear | competing | False | True | False |
| 16-fr-unclear | missing | False | True | True |
| 17-fr-unclear | missing | False | True | False |
| 18-fr-unclear | competing | False | True | False |
| 19-fr-unclear | missing | False | True | False |
| 20-fr-clear | competing | True | True | False |
| 20-fr-unclear | competing | False | True | False |
| 21-fr-clear | competing | True | True | False |
| 21-fr-unclear | competing | False | True | True |
| 22-fr-unclear | missing | False | True | True |

Model qwen3:4b-instruct-2507-q4_K_M · Ollama 0.40.23 · Digest 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0
Model gemma4:e4b-it-q4_K_M · Ollama 0.40.23 · Digest dc35e8d9c6061baa6f0fa870975ab6932e2542b579b13ea0f199fa4bb7300c9c
