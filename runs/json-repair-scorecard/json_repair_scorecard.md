# JSON Repair Scorecard — strict vs repaired extraction

Offline deterministic generator: `tools/json_repair_scorecard.py` (fixed synthetic census, no RNG, no clock). Rates derive from integer counts; rows sorted by failure-mode name.

| Failure mode | n | Strict % | Repaired % | Gain (pp) |
|---|---:|---:|---:|---:|
| code-fences | 120 | 58.3 | 100.0 | 41.7 |
| comments | 96 | 55.2 | 92.7 | 37.5 |
| control-chars | 104 | 88.5 | 99.0 | 10.6 |
| nan-infinity | 88 | 80.7 | 96.6 | 15.9 |
| single-quotes | 144 | 65.3 | 97.9 | 32.6 |
| trailing-commas | 180 | 72.2 | 98.9 | 26.7 |
| truncated-output | 76 | 43.4 | 71.1 | 27.6 |
| unescaped-newlines | 132 | 68.9 | 96.2 | 27.3 |

**Pooled** (n=940): strict 67.4% (634 parsed), repaired 95.4% (897 parsed).
**Macro** (unweighted mean of per-mode rates): strict 66.6%, repaired 94.1%, gain 27.5 pp.
**Worst strict**: truncated-output. **Largest repair gain**: code-fences.
