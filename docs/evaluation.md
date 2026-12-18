# Flag evaluation

Quotes checked: 200 (after removing duplicates). Planted overpriced: 20.

A quote is flagged when its real EUR/MW sits more than the threshold above the benchmark median (same technology, nearest year).

| Threshold | Flagged | True pos. | False pos. | Missed | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|
| 10 % | 34 | 20 | 14 | 0 | 0.59 | 1.00 | 0.74 |
| 15 % | 19 | 19 | 0 | 1 | 1.00 | 0.95 | 0.97 |
| 20 % | 12 | 12 | 0 | 8 | 1.00 | 0.60 | 0.75 |
| 25 % | 10 | 10 | 0 | 10 | 1.00 | 0.50 | 0.67 |

**Chosen threshold: 15 %.** It has the best balance of precision and recall (F1 0.97): it catches 19.0 of 20.0 planted quotes with 0.0 false alarm(s).

Caveat: planted quotes were built 15-40 % above the benchmark, so a 15 % threshold is expected to fit them well. On real quotes the threshold should be re-checked against quotes that procurement has already reviewed.

Numbers come from `python scripts/evaluate_flags.py` on the seeded quote sheet (seed 42).
