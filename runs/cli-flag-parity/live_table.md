# CLI flag parity — `ops/qa/check_jsonld_fields.py --help vs README.md`

5 help flag(s); 11 readme flag(s); 15 finding(s).

Summary: readme_duplicate_flag x1, stale_flag x10, undocumented_flag x4

| Pri | Flag | Kind | Side | Found | Fix |
|-----|------|------|------|-------|-----|

| P1 | --help | undocumented_flag | help | -h, --help   show this help message and exit | document --help in the README usage table |
| P1 | --json | undocumented_flag | help | usage: check_jsonld_fields.py [-h] [--root ROOT] [--json] [--out OUT] | document --json in the README usage table |
| P1 | --kv-unified | stale_flag | readme | \| **CS 21** \| [Unified-KV Vulkan Inference & Swap-Wedge Auto-Recovery](site/case | remove --kv-unified from the README usage table (absent from --help) |
| P1 | --noEmit | stale_flag | readme | \| **Determinism & regression CI** (`run_all_benchmarks.py`) \| **14/14** offline  | remove --noEmit from the README usage table (absent from --help) |
| P1 | --public-safe | stale_flag | readme | \| **Determinism & regression CI** (`run_all_benchmarks.py`) \| **14/14** offline  | remove --public-safe from the README usage table (absent from --help) |
| P1 | --root | undocumented_flag | help | usage: check_jsonld_fields.py [-h] [--root ROOT] [--json] [--out OUT] | document --root in the README usage table |
| P1 | --stop-before-submit | stale_flag | readme | \| **CUA grounding & perceptual gates** (`CS 13`, `CS 16`) \| `0..1000` coordinate | remove --stop-before-submit from the README usage table (absent from --help) |
| P1 | --summary | stale_flag | readme | python3 run_all_benchmarks.py --summary | remove --summary from the README usage table (absent from --help) |
| P1 | --x-axis | stale_flag | readme | \| [`runs/csv-pareto-scatter-cost/`](runs/csv-pareto-scatter-cost/) \| cost-vs-acc | remove --x-axis from the README usage table (absent from --help) |
| P1 | -h | undocumented_flag | help | usage: check_jsonld_fields.py [-h] [--root ROOT] [--json] [--out OUT] | document -h in the README usage table |
| P1 | -masked | stale_flag | readme | \| **CS 19** \| [Silent HTTP 200 Gateway Quota-Rot & Synthetic Tool-Call Canary Fa | remove -masked from the README usage table (absent from --help) |
| P1 | -q | stale_flag | readme | \| **One-command repro** \| [`run_all_benchmarks.py`](run_all_benchmarks.py) · **6 | remove -q from the README usage table (absent from --help) |
| P1 | -server | stale_flag | readme | \| **9-pool quota routing &amp; MCP gateway** (`CS 10`, `CS 14`) \| Production pro | remove -server from the README usage table (absent from --help) |
| P1 | -tool | stale_flag | readme | \| **9-pool quota routing &amp; MCP gateway** (`CS 10`, `CS 14`) \| Production pro | remove -tool from the README usage table (absent from --help) |
| P2 | -q | readme_duplicate_flag | readme | 3 occurrences | document -q in exactly one README row |
