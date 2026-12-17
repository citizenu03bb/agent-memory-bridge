# Incremental preindex pilot

All 64 archived decisions matched direct split verification. Each unchanged refresh extracted zero passages.

| Set | Build-calls | Questions | Hits | False | Pairs |
|---|---|---|---|---|---|
| single | 64 | 32 | 26 | 2 | 26 |
| multi | 16 | 8 | 2 | 0 | 2 |

| Set | Language | Questions | Hits | False | Pairs |
|---|---|---|---|---|---|
| single | en | 16 | 13 | 1 | 13 |
| single | fr | 16 | 13 | 1 | 13 |
| multi | en | 4 | 0 | 0 | 0 |
| multi | fr | 4 | 2 | 0 | 2 |

Multi-fact recovery: 12/32 expected tuples among 26 stored facts. Verified positives: 2/8. Capped calls: 0.

## Post-run diagnostics · multi-fact extraction

Numeric entities are counted among stored facts. Both expected entities are names.

| Language | Exact-questions/4 | Generated | Stored | Numeric-entities | Exact-facts/16 |
|---|---|---|---|---|---|
| en | 4 | 16 | 14 | 12 | 2 |
| fr | 4 | 16 | 12 | 0 | 10 |

## Lifecycle replay on archived passages

| Change | Visible | Misses-before-sync | Extra-extractions |
|---|---|---|---|
| cold | 60 | 60 | 60 |
| unchanged | 60 | 0 | 0 |
| insert | 61 | 1 | 1 |
| edit | 61 | 1 | 1 |
| delete | 60 | 0 | 0 |
| hide | 59 | 0 | 0 |
| restore | 60 | 1 | 1 |
| model | 60 | 60 | 60 |
| prompt | 60 | 60 | 60 |
| schema | 60 | 60 | 60 |
| superseded-build | 60 | 1 | 1 |
| rebuild | 60 | 60 | 60 |

## Projected totals including the initial build

| Set | Sweeps | Direct-calls | Indexed-calls | Direct-tokens | Indexed-tokens | Direct-sec | Indexed-sec |
|---|---|---|---|---|---|---|---|
| single | 1 | 96 | 96 | 15532 | 15532 | 419.13 | 419.13 |
| single | 2 | 192 | 128 | 31064 | 19671 | 838.27 | 532.72 |
| single | 10 | 960 | 384 | 155320 | 52783 | 4191.35 | 1441.36 |
| multi | 1 | 24 | 24 | 5491 | 5491 | 367.29 | 367.29 |
| multi | 2 | 48 | 32 | 10982 | 6581 | 734.58 | 417.47 |
| multi | 10 | 240 | 96 | 54910 | 15301 | 3672.92 | 818.91 |

Direct reuses each question across two candidates. Indexed reuses passages across sweeps. Seconds are summed model-call estimates from the original runs, excluding storage and scheduling.
