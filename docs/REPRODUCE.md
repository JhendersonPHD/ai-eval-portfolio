# Reproduce — ai-eval-portfolio

Step-by-step rerun instructions. Everything below is offline: no API
key, no network, no GPU, no model download. Python 3.12 + pytest
8.3.3 (verified 2026-12-31). Run from the repo root
(`l3-portfolio/ai-eval-portfolio/`).

## 1. One command: every benchmark

```bash
python3 run_all_benchmarks.py --summary
```

Expected (verified 2026-12-31, ~1.5 s, exit 0):

```
SUMMARY: 5 not-reproducible · 14 reproduced
```

Each study prints its headline number next to whether it reproduced
the committed artifact byte-for-byte. The 5 not-reproducible studies
need a private corpus config or judge server — the committed golden
set and label validation are the artifact; no offline rebuild is
claimed for them.

## 2. Test suites

```bash
# Whole repo test suite
python3 -m pytest tests/ -q

# One flagship project (verified: 5 passed, 0.25 s)
python3 -m pytest matcher-bench/tests -q

# One project harness
python3 -m pytest projects/prompt-injection-arena/tests -q
```

## 3. Site hygiene checkers

See [LOCAL-VERIFY.md](LOCAL-VERIFY.md) for the full list. The
fastest site-wide proofs:

```bash
python3 tools/check_jsonld_schema_keys.py --root site   # 147 pages, 0 issues
python3 tools/check_relative_path_depth.py --root site  # depths {0:139, 1:7, 2:1}
python3 tools/asset_manifest.py --root site --out /tmp/manifest.json
python3 tools/asset_manifest.py --root site --check /tmp/manifest.json  # exit 0 = unchanged
```

## 4. Determinism law

- Same inputs → byte-identical outputs. `asset_manifest.py` and the
  benchmark harnesses carry no timestamps or absolute paths.
- Seeds are pinned in each case study (e.g. `seed=20261005`,
  `temperature=0` for matcher-bench). A rerun that changes a number
  means an input changed — diff the manifest first.
- If a checker flags a page you did not touch, it is pre-existing
  debt. Note it; do not fix it in the same wave.

## 5. What does not reproduce (honest list)

- 5 of 19 benchmarks (private corpus / judge server) — see §1.
- Live fleet numbers (GPU p50, node A/B) — measured on the owner's
  hardware, not recomputable from this repo alone.
- Poster/gallery renders — generated on ComfyUI hosts; the committed
  PNG/WebP are the artifact.
