# OSS Tools Suite-Verification Matrix

- **Generated (UTC):** `2026-12-23T15:19:27Z` · **Run label:** `et6_l7_repo_hygiene_and_tests-r1319z-2` · **Scope:** `oss-tools` · **Packages:** 8
- **Pytest totals:** `459 passed` / `0 failed` · packages green `8/8` · per-package timeout `120s`
- **Presence:** PEP 621 `8/8` · MIT LICENSE `8/8` · README `8/8` · TUTORIAL `8/8` · H3 storyboard `8/8`
- **Hygiene (L3 SFW air-gap):** `0` SFW hard refs · `0` secret hits · `0` private paths · `7` non-public IPs

## Verification Matrix

| Package | Version | Verdict | pytest passed | pytest failed | rc | Δ passed | pyproject | LICENSE | README | TUTORIAL | H3 storyboard | SFW hard | Secrets | Priv paths | Non-pub IPs |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| agent-zombie-trace | 0.1.0 | ✓ LAUNCH READY | 93 | 0 | 0 | +12 | ✓ PEP 621 | ✓ MIT | ✓ | ✓ `docs/TUTORIAL.md` | ✓ `docs/H3_CLIP_STORYBOARD.md` | 0 | 0 | 0 | 0 |
| cua-ruler-bench | 0.1.0 | ✓ LAUNCH READY | 51 | 0 | 0 | +0 | ✓ PEP 621 | ✓ MIT | ✓ | ✓ `TUTORIAL.md` | ✓ `docs/H3-PROMO-STORYBOARD.md` | 0 | 0 | 0 | 0 |
| h3-video-eval | 0.1.0 | ✓ LAUNCH READY | 72 | 0 | 0 | +40 | ✓ PEP 621 | ✓ MIT | ✓ | ✓ `TUTORIAL.md` | ✓ `docs/H3-PROMO-STORYBOARD.md` | 0 | 0 | 0 | 0 |
| jepa-occlusion-probe | 0.1.0 | ✓ LAUNCH READY | 79 | 0 | 0 | +33 | ✓ PEP 621 | ✓ MIT | ✓ | ✓ `TUTORIAL.md` | ✓ `docs/H3-PROMO-STORYBOARD.md` | 0 | 0 | 0 | 0 |
| judge-drift-check | 0.3.0 | ✓ LAUNCH READY | 63 | 0 | 0 | +21 | ✓ PEP 621 | ✓ MIT | ✓ | ✓ `TUTORIAL.md` | ✓ `docs/H3_CLIP_STORYBOARD.md` | 0 | 0 | 0 | 0 |
| kv-slo-bench | 0.1.0 | ✓ LAUNCH READY | 51 | 0 | 0 | +10 | ✓ PEP 621 | ✓ MIT | ✓ | ✓ `TUTORIAL.md` | ✓ `docs/H3-PROMO-STORYBOARD.md` | 0 | 0 | 0 | 7 |
| mcp-firewall-scan | 0.1.0 | ✓ LAUNCH READY | 23 | 0 | 0 | +0 | ✓ PEP 621 | ✓ MIT | ✓ | ✓ `docs/TUTORIAL.md` | ✓ `docs/H3_CLIP_STORYBOARD.md` | 0 | 0 | 0 | 0 |
| rag-injection-fuzz | 0.1.0 | ✓ LAUNCH READY | 60 | 0 | 0 | +0 | ✓ PEP 621 | ✓ MIT | ✓ | ✓ `TUTORIAL.md` | ✓ `docs/H3-PROMO-STORYBOARD.md` | 0 | 0 | 0 | 0 |

## Pytest Receipts

- `agent-zombie-trace` — `93 passed` (rc=0) · test files=4 · cmd=`pytest -q -p no:cacheprovider tests/` (cwd=package, `PYTHONPATH=<pkg>/src`)
- `cua-ruler-bench` — `51 passed` (rc=0) · test files=1 · cmd=`pytest -q -p no:cacheprovider tests/` (cwd=package, `PYTHONPATH=<pkg>/src`)
- `h3-video-eval` — `72 passed` (rc=0) · test files=3 · cmd=`pytest -q -p no:cacheprovider tests/` (cwd=package, `PYTHONPATH=<pkg>/src`)
- `jepa-occlusion-probe` — `79 passed` (rc=0) · test files=2 · cmd=`pytest -q -p no:cacheprovider tests/` (cwd=package, `PYTHONPATH=<pkg>/src`)
- `judge-drift-check` — `63 passed` (rc=0) · test files=2 · cmd=`pytest -q -p no:cacheprovider tests/` (cwd=package, `PYTHONPATH=<pkg>/src`)
- `kv-slo-bench` — `51 passed` (rc=0) · test files=3 · cmd=`pytest -q -p no:cacheprovider tests/` (cwd=package, `PYTHONPATH=<pkg>/src`)
- `mcp-firewall-scan` — `23 passed` (rc=0) · test files=1 · cmd=`pytest -q -p no:cacheprovider tests/` (cwd=package, `PYTHONPATH=<pkg>/src`)
- `rag-injection-fuzz` — `60 passed` (rc=0) · test files=3 · cmd=`pytest -q -p no:cacheprovider tests/` (cwd=package, `PYTHONPATH=<pkg>/src`)

## Cross-Check vs Prior Matrix

Prior matrix parsed from `SUITE-VERIFICATION-MATRIX.md` (header-driven; Δ = now − prior):

- `agent-zombie-trace`: prior 81p → now 93p (Δ+12)
- `cua-ruler-bench`: prior 51p → now 51p (Δ+0)
- `h3-video-eval`: prior 32p → now 72p (Δ+40)
- `jepa-occlusion-probe`: prior 46p → now 46p (Δ+0)
- `judge-drift-check`: prior 42p → now 63p (Δ+21)
- `kv-slo-bench`: prior 41p → now 51p (Δ+10)
- `mcp-firewall-scan`: prior 23p → now 23p (Δ+0)
- `rag-injection-fuzz`: prior 60p → now 60p (Δ+0)

## Hygiene Findings (file:line)

- `kv-slo-bench` non-public IP at `tests/test_kv_slo_bench.py:287` (raw value stays in source — leak gate keeps RFC1918 out of outputs)
- `kv-slo-bench` non-public IP at `tests/test_kv_slo_bench.py:287` (raw value stays in source — leak gate keeps RFC1918 out of outputs)
- `kv-slo-bench` non-public IP at `tests/test_kv_slo_bench.py:287` (raw value stays in source — leak gate keeps RFC1918 out of outputs)
- `kv-slo-bench` non-public IP at `tests/test_kv_slo_bench.py:287` (raw value stays in source — leak gate keeps RFC1918 out of outputs)
- `kv-slo-bench` non-public IP at `tests/test_kv_slo_bench.py:291` (raw value stays in source — leak gate keeps RFC1918 out of outputs)
- `kv-slo-bench` non-public IP at `tests/test_kv_slo_bench.py:294` (raw value stays in source — leak gate keeps RFC1918 out of outputs)
- `kv-slo-bench` non-public IP at `tests/test_kv_slo_bench.py:302` (raw value stays in source — leak gate keeps RFC1918 out of outputs)

## Remaining Gaps

- none — all packages gap-free.

## Method & Determinism

- Runner: `verify_suite.py` — reuses `audit_oss_tools_readiness.py` for package discovery, PEP 621 / MIT / README / TUTORIAL / H3 storyboard checks, bounded per-package `pytest` (subprocess timeout) and the fail-closed leak gate + atomic writes. Adds prior-matrix delta parsing, the per-package non-public IP scan, and the MD/HTML renderers.
- Non-public IP findings cite `file:line` only; the raw value is intentionally not rendered (the fail-closed leak gate forbids raw RFC1918 literals in outputs).
- Prior-matrix cross-check is header-driven: columns are located by the `pytest passed` / `pytest failed` header names, so both the hand-written wave-582 matrix and this runner's own output parse back deterministically.
- Determinism protocol: same root + same prior matrix + same `--generated-at` and `--run-label` produce byte-identical `--md-out` / `--html-out`. Pytest durations are measured but excluded from rendering; summary lines are normalized.
- Cite: https://docs.pytest.org/en/stable/explanation/pythonpath.html (pytest import modes / sys.path; live cite carried from wave 582).

---
`2026-12-23T15:19:27Z` | `et6_l7_repo_hygiene_and_tests-r1319z-2` | verify_suite.py schema 1 | 8/8 packages green