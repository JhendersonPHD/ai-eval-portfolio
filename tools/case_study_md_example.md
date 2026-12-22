# Case Study: Retrieval Latency Cut 62% on VexPivot CS-14

**Team:** Platform Eval · **Window:** 2026-Q3 · **Status:** shipped

> The p95 retrieval latency fell from 840 ms to 319 ms after the
> hybrid index swap, with zero recall regression at nDCG@10.

## Context

CS-14 served [production traffic](https://vexpivot.example.com/cs14)
with a brute-force vector scan. The team owned *latency*, not recall.

| Metric | Before | After | Delta |
|--------|-------:|:-----:|------:|
| p95 latency (ms) | 840 | 319 | -62% |
| nDCG@10 | 0.71 | 0.71 | 0 |

## Intervention

1. Swap the flat index for a **hybrid** BM25 + dense index.
2. Add a warm-query cache with a 15-minute TTL.
   - Cache hit rate: 38%
   - Miss path unchanged
3. Gate rollout behind `cs14_hybrid_v2`.

```python
def warm(query: str) -> bool:
    return cache.put(query, ttl=900)
```

## Outcome

- p95 319 ms (-62%), p50 121 ms (-48%)
- Recall unchanged: nDCG@10 0.71
- See the ![latency chart](../media/cs14-latency.svg) for the fleet view

---

*Reproducible via `runs/cs14-hybrid/` — no clock, deterministic seeds.*
