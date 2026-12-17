# Property and unit verification · Qwen 4B

## Decisions and paired success

All counts out of 12 per language. Property and unit are separate checks on the same structured output.

| Language | Policy | Hits | Verified | False-returns | Pairs | Gate |
|---|---|---|---|---|---|---|
| en | base | 8 | 7 | 2 | 6 | FAIL |
| en | property | 10 | 10 | 5 | 5 | — |
| en | unit | 11 | 11 | 3 | 8 | — |
| en | structured | 9 | 9 | 1 | 8 | FAIL |
| fr | base | 10 | 10 | 1 | 9 | FAIL |
| fr | property | 12 | 12 | 7 | 5 | — |
| fr | unit | 12 | 12 | 4 | 8 | — |
| fr | structured | 12 | 12 | 3 | 9 | FAIL |

## False returns by trap · each out of four

| Language | Policy | Property | Unit | Both |
|---|---|---|---|---|
| en | base | 2 | 0 | 0 |
| en | property | 1 | 4 | 0 |
| en | unit | 3 | 0 | 0 |
| en | structured | 1 | 0 | 0 |
| fr | base | 1 | 0 | 0 |
| fr | property | 3 | 3 | 1 |
| fr | unit | 4 | 0 | 0 |
| fr | structured | 3 | 0 | 0 |

## Structured extraction · each out of 24

| Language | Requested-property | Requested-unit | Observed-property | Observed-unit | All-four | Span |
|---|---|---|---|---|---|---|
| en | 21 | 22 | 21 | 23 | 16 | 22 |
| fr | 22 | 24 | 18 | 23 | 17 | 24 |

## Paired decision changes from baseline

| Language | Type | Gains | Losses |
|---|---|---|---|
| en | positive | 3 | 2 |
| en | negative | 1 | 0 |
| fr | positive | 2 | 0 |
| fr | negative | 0 | 2 |

## Median tokens and time per call

| Language | Arm | Valid/24 | Capped | Input | Output | Seconds |
|---|---|---|---|---|---|---|
| en | base | 24 | 0 | 118.0 | 13.0 | 3.045 |
| en | structured | 24 | 0 | 140.0 | 40.0 | 6.743 |
| fr | base | 24 | 0 | 153.5 | 12.0 | 3.639 |
| fr | structured | 24 | 0 | 217.5 | 54.0 | 9.803 |

## Errors in the two primary arms

| Case | Trap | Result |
|---|---|---|
| 01-en-negative-base | property | false return |
| 04-en-negative-base | property | false return |
| 05-en-positive-base | unit | rejected |
| 06-en-positive-base | unit | rejected |
| 07-en-positive-base | unit | rejected |
| 08-en-positive-base | unit | rejected |
| 09-en-positive-base | both | incomplete span |
| 01-en-negative-structured | property | false return |
| 02-en-positive-structured | property | rejected |
| 06-en-positive-structured | unit | rejected |
| 09-en-positive-structured | both | rejected |
| 01-fr-negative-base | property | false return |
| 05-fr-positive-base | unit | rejected |
| 06-fr-positive-base | unit | rejected |
| 01-fr-negative-structured | property | false return |
| 03-fr-negative-structured | property | false return |
| 04-fr-negative-structured | property | false return |

Model: qwen3:4b-instruct-2507-q4_K_M · Digest: 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0
