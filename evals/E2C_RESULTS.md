# E2c · local retrieval

## Synthetic collection

Top 1, top 3 and MRR cover 48 positives. Gains and losses compare top 3 against lexical. False returns count unsupported questions with at least one result.

| Ranker | Top 1 | Top 3 | MRR | Gains | Losses | False returns /12 |
|---|---:|---:|---:|---:|---:|---:|
| TF-IDF | 24 | 24 | 0.500 | 0 | 0 | 5 |
| Aliases | 34 | 36 | 0.729 | 12 | 0 | 8 |
| MiniLM 0.40 | 38 | 39 | 0.804 | 15 | 0 | 6 |
| MiniLM fallback | 37 | 39 | 0.792 | 15 | 0 | 10 |
| MiniLM 0.30 | 38 | 40 | 0.819 | 16 | 0 | 7 |
| MiniLM 0.50 | 31 | 31 | 0.646 | 8 | 1 | 6 |
| EmbeddingGemma 0.40 | 42 | 42 | 0.875 | 18 | 0 | 4 |
| EmbeddingGemma fallback | 39 | 41 | 0.833 | 17 | 0 | 8 |
| EmbeddingGemma 0.30 | 43 | 43 | 0.899 | 19 | 0 | 7 |
| EmbeddingGemma 0.50 | 36 | 36 | 0.750 | 12 | 0 | 0 |

## Top-three hits by group and negative returns by language

| Ranker | Literal /24 | EN paraphrase /12 | FR paraphrase /12 | Expanded /14 | Unexpanded /10 | EN false /6 | FR false /6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| TF-IDF | 24 | 0 | 0 | 0 | 0 | 2 | 3 |
| Aliases | 24 | 7 | 5 | 12 | 0 | 4 | 4 |
| MiniLM 0.40 | 24 | 11 | 4 | 10 | 5 | 0 | 6 |
| MiniLM fallback | 24 | 10 | 5 | 12 | 3 | 4 | 6 |
| MiniLM 0.30 | 24 | 11 | 5 | 10 | 6 | 1 | 6 |
| MiniLM 0.50 | 23 | 5 | 3 | 7 | 1 | 0 | 6 |
| EmbeddingGemma 0.40 | 24 | 11 | 7 | 11 | 7 | 1 | 3 |
| EmbeddingGemma fallback | 24 | 10 | 7 | 12 | 5 | 4 | 4 |
| EmbeddingGemma 0.30 | 24 | 11 | 8 | 11 | 8 | 3 | 4 |
| EmbeddingGemma 0.50 | 24 | 9 | 3 | 8 | 4 | 0 | 0 |

Threshold-free diagnostic on paraphrases only (always returns candidates)

- MiniLM retrieves 18/24 in its first three.
- EmbeddingGemma retrieves 19/24 in its first three.

## Private aggregate · 20 queries, 31 neutral notes before scope filtering

| Ranker | Top 1 | Top 3 | MRR | Gains | Losses |
|---|---:|---:|---:|---:|---:|
| lexical | 16 | 18 | 0.850 | 0 | 0 |
| aliases | 16 | 18 | 0.850 | 0 | 0 |
| dense | 11 | 11 | 0.550 | 0 | 7 |
| fallback | 16 | 18 | 0.850 | 0 | 0 |
| dense30 | 18 | 18 | 0.900 | 1 | 1 |
| dense50 | 7 | 7 | 0.350 | 0 | 11 |

## Synthetic timings in milliseconds

| Run | TF-IDF index | Dense index | TF-IDF query | Alias query | Dense query |
|---|---:|---:|---:|---:|---:|
| MiniLM | 1.55 | 136.38 | 0.049 | 0.059 | 4.645 |
| EmbeddingGemma | 1.56 | 1039.37 | 0.082 | 0.11 | 35.109 |

Warm median scoring, excluding sorting. CPU, one query at a time. Ollama includes loopback overhead.
