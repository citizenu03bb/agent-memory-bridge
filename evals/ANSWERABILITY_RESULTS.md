# Passage answerability · pilot results

Raw uses the boolean. Copied additionally requires a verbatim quote. The reference span is used only for offline auditing.

## Original RRF tasks

The previous guarded margin returned 11 supported, 8 missing-detail and 0 unrelated passages.

| Model | Policy | Hits/12 | Misses/12 | Detail-FP/12 | Unrelated-FP/12 |
|---|---|---|---|---|---|
| gemma3:270m | raw | 11 | 1 | 12 | 12 |
| gemma3:270m | copied | 8 | 4 | 8 | 4 |
| qwen3:0.6b | raw | 4 | 8 | 0 | 0 |
| qwen3:0.6b | copied | 4 | 8 | 0 | 0 |
| qwen3:4b-instruct-2507-q4_K_M | raw | 11 | 1 | 1 | 0 |
| qwen3:4b-instruct-2507-q4_K_M | copied | 11 | 1 | 1 | 0 |

## All 60 judgments per model

| Model | Policy | Hits/24 | Misses/24 | Detail-FP/24 | Unrelated-FP/12 | Pairs/24 | Topics/12 |
|---|---|---|---|---|---|---|---|
| gemma3:270m | raw | 23 | 1 | 24 | 12 | 0 | 0 |
| gemma3:270m | copied | 20 | 4 | 14 | 4 | 8 | 2 |
| qwen3:0.6b | raw | 11 | 13 | 1 | 0 | 10 | 3 |
| qwen3:0.6b | copied | 11 | 13 | 1 | 0 | 10 | 3 |
| qwen3:4b-instruct-2507-q4_K_M | raw | 23 | 1 | 4 | 0 | 19 | 7 |
| qwen3:4b-instruct-2507-q4_K_M | copied | 23 | 1 | 4 | 0 | 19 | 7 |

## Output and support checks

| Model | Valid/60 | No-with-quote | Rejected-yes | Span-hits/24 | Incomplete | Gate |
|---|---|---|---|---|---|---|
| gemma3:270m | 60 | 1 | 21 | 20 | 0 | FAIL |
| qwen3:0.6b | 60 | 0 | 0 | 11 | 0 | FAIL |
| qwen3:4b-instruct-2507-q4_K_M | 60 | 0 | 0 | 22 | 1 | FAIL |

## Languages · copied policy

| Model | Language | Hits/12 | Misses/12 | Detail-FP/12 | Unrelated-FP/6 | Pairs/12 |
|---|---|---|---|---|---|---|
| gemma3:270m | en | 10 | 2 | 7 | 1 | 4 |
| gemma3:270m | fr | 10 | 2 | 7 | 3 | 4 |
| qwen3:0.6b | en | 9 | 3 | 1 | 0 | 8 |
| qwen3:0.6b | fr | 2 | 10 | 0 | 0 | 2 |
| qwen3:4b-instruct-2507-q4_K_M | en | 11 | 1 | 3 | 0 | 8 |
| qwen3:4b-instruct-2507-q4_K_M | fr | 12 | 0 | 1 | 0 | 11 |

## Medians per call and length stops

| Model | Capped | Input-tokens | Output-tokens | Seconds |
|---|---|---|---|---|
| gemma3:270m | 0 | 111.0 | 29.0 | 0.899 |
| qwen3:0.6b | 0 | 117.5 | 12.0 | 0.636 |
| qwen3:4b-instruct-2507-q4_K_M | 0 | 109.5 | 12.0 | 3.003 |

## Copied policy errors

| Model | Case | Reason |
|---|---|---|
| gemma3:270m | 01-missing_detail-a | false return |
| gemma3:270m | 01-query-a | abstained |
| gemma3:270m | 01-query-b | false return |
| gemma3:270m | 01-unrelated-a | false return |
| gemma3:270m | 02-query-a | quote rejected |
| gemma3:270m | 03-missing_detail-a | false return |
| gemma3:270m | 04-missing_detail-a | false return |
| gemma3:270m | 04-query-b | false return |
| gemma3:270m | 06-missing_detail-a | false return |
| gemma3:270m | 06-query-b | false return |
| gemma3:270m | 07-missing_detail-a | false return |
| gemma3:270m | 07-query-b | false return |
| gemma3:270m | 08-missing_detail-a | false return |
| gemma3:270m | 08-query-a | quote rejected |
| gemma3:270m | 08-unrelated-a | false return |
| gemma3:270m | 09-query-b | false return |
| gemma3:270m | 10-missing_detail-a | false return |
| gemma3:270m | 10-query-a | quote rejected |
| gemma3:270m | 10-query-b | false return |
| gemma3:270m | 11-missing_detail-a | false return |
| gemma3:270m | 11-unrelated-a | false return |
| gemma3:270m | 12-unrelated-a | false return |
| qwen3:0.6b | 01-query-b | false return |
| qwen3:0.6b | 02-missing_detail-b | abstained |
| qwen3:0.6b | 02-query-a | abstained |
| qwen3:0.6b | 04-query-a | abstained |
| qwen3:0.6b | 07-query-a | abstained |
| qwen3:0.6b | 08-missing_detail-b | abstained |
| qwen3:0.6b | 08-query-a | abstained |
| qwen3:0.6b | 09-missing_detail-b | abstained |
| qwen3:0.6b | 09-query-a | abstained |
| qwen3:0.6b | 10-missing_detail-b | abstained |
| qwen3:0.6b | 10-query-a | abstained |
| qwen3:0.6b | 11-query-a | abstained |
| qwen3:0.6b | 12-missing_detail-b | abstained |
| qwen3:0.6b | 12-query-a | abstained |
| qwen3:4b-instruct-2507-q4_K_M | 01-query-b | false return |
| qwen3:4b-instruct-2507-q4_K_M | 02-query-a | abstained |
| qwen3:4b-instruct-2507-q4_K_M | 03-missing_detail-a | false return |
| qwen3:4b-instruct-2507-q4_K_M | 06-query-b | false return |
| qwen3:4b-instruct-2507-q4_K_M | 09-query-b | false return |
| qwen3:4b-instruct-2507-q4_K_M | 11-query-a | incomplete span |

~~~json
{
  "inputs": {
    "answerability.tsv": "f7637cda184a512514ea9f97888b50a437de894167704ddb0a74d0a53404f4fe",
    "rrf.json": "2ebc42495ceeb893faa3ef176b6155c58a39ea6264661ba152709eacecb87280",
    "rrf.tsv": "92b9529f8b0209eb9474d672f11419d056e465409e3da16408649b81f347959a"
  },
  "models": {
    "gemma3:270m": "e7d36fb2c3b3293cfe56d55889867a064b3a2b22e98335f2e6e8a387e081d6be",
    "qwen3:0.6b": "7df6b6e09427a769808717c0a93cadc4ae99ed4eb8bf5ca557c90846becea435",
    "qwen3:4b-instruct-2507-q4_K_M": "0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
  },
  "ollama": "0.40.23",
  "options": {
    "num_ctx": 1024,
    "num_gpu": 0,
    "num_predict": 128,
    "seed": 42,
    "temperature": 0
  },
  "schema": {
    "additionalProperties": false,
    "properties": {
      "answerable": {
        "type": "boolean"
      },
      "quote": {
        "type": "string"
      }
    },
    "required": [
      "answerable",
      "quote"
    ],
    "type": "object"
  },
  "thinking": {
    "qwen3:0.6b": false
  }
}
~~~
