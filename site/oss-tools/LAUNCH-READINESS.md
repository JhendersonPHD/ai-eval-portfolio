# Work2027 L3 Portfolio — OSS Tools Launch-Readiness & Package Audit

- **Audited (UTC):** `2026-12-23T22:16:39Z` · **Scope:** `l3-portfolio/oss-tools/*` (`9` packages) · **Boundary Hygiene:** `0` L2/NSFW refs · `0` secrets · `1` private paths
- **Readiness Snapshot:** `7` launch ready · `0` code ready (docs/H3 gap) · `0` scaffold in progress · `2` blocked · **Real Pytest Total:** `638` passed / `0` failed across `8/9` packages

## Launch-Readiness Matrix

| Package | Version | Verdict | PEP 621 `pyproject.toml` | MIT `LICENSE` | `README.md` | `TUTORIAL` | H3 Storyboard | Real `pytest` Output | L2 / NSFW & Secrets |
|---|---|---|---|---|---|---|---|---|---|
| [`agent-zombie-trace`](agent-zombie-trace/pyproject.toml) | `0.1.0` | `✓ LAUNCH READY` | ✓ PEP 621 | ✓ MIT | ✓ (5,423 B) | ✓ `docs/TUTORIAL.md` | ✓ `docs/H3_CLIP_STORYBOARD.md` | ✓ `93 passed` (7.14s) | ✓ 0 hard (2 copy note) |
| [`cua-ruler-bench`](cua-ruler-bench/pyproject.toml) | `0.1.0` | `✓ LAUNCH READY` | ✓ PEP 621 | ✓ MIT | ✓ (6,639 B) | ✓ `TUTORIAL.md` | ✓ `docs/H3-PROMO-STORYBOARD.md` | ✓ `51 passed` (4.08s) | ✓ 0 hard (3 copy note) |
| [`h3-video-eval`](h3-video-eval/pyproject.toml) | `0.1.0` | `✓ LAUNCH READY` | ✓ PEP 621 | ✓ MIT | ✓ (2,616 B) | ✓ `TUTORIAL.md` | ✓ `docs/H3-PROMO-STORYBOARD.md` | ✓ `85 passed` (5.54s) | ✓ 0 hard (4 copy note) |
| [`jepa-occlusion-probe`](jepa-occlusion-probe/pyproject.toml) | `0.1.0` | `✓ LAUNCH READY` | ✓ PEP 621 | ✓ MIT | ✓ (4,526 B) | ✓ `TUTORIAL.md` | ✓ `docs/H3-PROMO-STORYBOARD.md` | ✓ `79 passed` (4.30s) | ✓ 0 hard (3 copy note) |
| [`judge-drift-check`](judge-drift-check/pyproject.toml) | `0.4.0` | `✓ LAUNCH READY` | ✓ PEP 621 | ✓ MIT | ✓ (11,804 B) | ✓ `TUTORIAL.md` | ✓ `docs/H3_CLIP_STORYBOARD.md` | ✓ `91 passed` (4.50s) | ✓ 0 hard (2 copy note) |
| [`kv-slo-bench`](kv-slo-bench/pyproject.toml) | `0.1.0` | `✓ LAUNCH READY` | ✓ PEP 621 | ✓ MIT | ✓ (2,295 B) | ✓ `TUTORIAL.md` | ✓ `docs/H3-PROMO-STORYBOARD.md` | ✓ `75 passed` (4.32s) | ✓ 0 hard (3 copy note) |
| [`rag-injection-fuzz`](rag-injection-fuzz/pyproject.toml) | `0.1.0` | `✓ LAUNCH READY` | ✓ PEP 621 | ✓ MIT | ✓ (6,485 B) | ✓ `TUTORIAL.md` | ✓ `docs/H3-PROMO-STORYBOARD.md` | ✓ `98 passed` (4.07s) | ✓ 0 hard (4 copy note) |
| [`mcp-firewall-scan`](mcp-firewall-scan/pyproject.toml) | `0.1.0` | `✖ BLOCKED — HYGIENE` | ✓ PEP 621 | ✓ MIT | ✓ (11,604 B) | ✓ `docs/TUTORIAL.md` | ✓ `docs/H3_CLIP_STORYBOARD.md` | ✓ `66 passed` (4.38s) | ✖ finding |
| [`runs`](runs/pyproject.toml) | `—` | `✖ BLOCKED — HYGIENE` | ✖ pyproject.toml | ✖ Missing | ✓ (22,038 B) | ▲ Missing | ▲ Missing | ◆ No tests/test_*.py files found | ✓ 0 hits |

## Real `pytest` Execution Receipts

- **`agent-zombie-trace`** (`✓ LAUNCH READY`): `93 passed in 0.45s` (rc=`0`, files=`4`, cmd=`PYTHONPATH=src pytest -q tests`)
- **`cua-ruler-bench`** (`✓ LAUNCH READY`): `51 passed in 0.06s` (rc=`0`, files=`1`, cmd=`PYTHONPATH=src pytest -q tests`)
- **`h3-video-eval`** (`✓ LAUNCH READY`): `85 passed in 1.38s` (rc=`0`, files=`5`, cmd=`PYTHONPATH=src pytest -q tests`)
- **`jepa-occlusion-probe`** (`✓ LAUNCH READY`): `79 passed in 0.09s` (rc=`0`, files=`2`, cmd=`PYTHONPATH=src pytest -q tests`)
- **`judge-drift-check`** (`✓ LAUNCH READY`): `91 passed in 0.26s` (rc=`0`, files=`3`, cmd=`PYTHONPATH=src pytest -q tests`)
- **`kv-slo-bench`** (`✓ LAUNCH READY`): `75 passed in 0.24s` (rc=`0`, files=`5`, cmd=`PYTHONPATH=src pytest -q tests`)
- **`rag-injection-fuzz`** (`✓ LAUNCH READY`): `98 passed in 0.13s` (rc=`0`, files=`5`, cmd=`PYTHONPATH=src pytest -q tests`)
- **`mcp-firewall-scan`** (`✖ BLOCKED — HYGIENE`): `66 passed in 0.26s` (rc=`0`, files=`2`, cmd=`PYTHONPATH=src pytest -q tests`)
- **`runs`** (`✖ BLOCKED — HYGIENE`): `No tests/test_*.py files found` (rc=`None`, files=`0`, cmd=`PYTHONPATH=src pytest -q tests`)

## Remaining Autonomous Gaps Before Public Release

- [ ] **`mcp-firewall-scan`** (`✖ BLOCKED — HYGIENE`): private path (1)
- [ ] **`runs`** (`✖ BLOCKED — HYGIENE`): pyproject missing: pyproject.toml, missing MIT LICENSE, missing TUTORIAL.md, missing H3 storyboard, missing tests/test_*.py

## Blocking Hygiene & L2/NSFW Findings (Fix Before Publish)

- [ ] **`mcp-firewall-scan`** (`tests/test_nested_args_sarif_w259.py`): remove private filesystem path.

## Pre-Publish Copy Polish Advisories (Negated SFW Policy Shorthand)

- **`agent-zombie-trace`** (`docs/H3_CLIP_STORYBOARD.md:21`, `docs/H3_CLIP_STORYBOARD.md:9`): contains negated internal SFW policy shorthand (e.g., 'zero L2/NSFW'); consider simplifying to plain 'Strictly SFW, public-safe assets only' before public GitHub push.
- **`cua-ruler-bench`** (`docs/H3-PROMO-STORYBOARD.md:30`, `docs/H3-PROMO-STORYBOARD.md:60`, `docs/H3-PROMO-STORYBOARD.md:9`): contains negated internal SFW policy shorthand (e.g., 'zero L2/NSFW'); consider simplifying to plain 'Strictly SFW, public-safe assets only' before public GitHub push.
- **`h3-video-eval`** (`docs/COMFYUI-WORKFLOW-SPEC.md:4`, `docs/COMFYUI-WORKFLOW-SPEC.md:79`, `docs/H3-PROMO-STORYBOARD.md:30`, `docs/H3-PROMO-STORYBOARD.md:4`): contains negated internal SFW policy shorthand (e.g., 'zero L2/NSFW'); consider simplifying to plain 'Strictly SFW, public-safe assets only' before public GitHub push.
- **`jepa-occlusion-probe`** (`docs/H3-PROMO-STORYBOARD.md:12`, `docs/H3-PROMO-STORYBOARD.md:131`, `docs/H3-PROMO-STORYBOARD.md:27`): contains negated internal SFW policy shorthand (e.g., 'zero L2/NSFW'); consider simplifying to plain 'Strictly SFW, public-safe assets only' before public GitHub push.
- **`judge-drift-check`** (`docs/H3_CLIP_STORYBOARD.md:21`, `docs/H3_CLIP_STORYBOARD.md:9`): contains negated internal SFW policy shorthand (e.g., 'zero L2/NSFW'); consider simplifying to plain 'Strictly SFW, public-safe assets only' before public GitHub push.
- **`kv-slo-bench`** (`README.md:19`, `docs/H3-PROMO-STORYBOARD.md:51`, `docs/H3-PROMO-STORYBOARD.md:7`): contains negated internal SFW policy shorthand (e.g., 'zero L2/NSFW'); consider simplifying to plain 'Strictly SFW, public-safe assets only' before public GitHub push.
- **`rag-injection-fuzz`** (`docs/H3-PROMO-STORYBOARD.md:55`, `docs/H3-PROMO-STORYBOARD.md:60`, `docs/H3-PROMO-STORYBOARD.md:7`, `tests/test_rag_attack_matrix.py:153`): contains negated internal SFW policy shorthand (e.g., 'zero L2/NSFW'); consider simplifying to plain 'Strictly SFW, public-safe assets only' before public GitHub push.
- **`mcp-firewall-scan`** (`docs/H3_CLIP_STORYBOARD.md:104`, `docs/H3_CLIP_STORYBOARD.md:20`, `docs/H3_CLIP_STORYBOARD.md:8`): contains negated internal SFW policy shorthand (e.g., 'zero L2/NSFW'); consider simplifying to plain 'Strictly SFW, public-safe assets only' before public GitHub push.

## Pre-Publish Git Hygiene Notes

- Untracked local build artifacts (`build/` or `*.egg-info/`) detected in: `agent-zombie-trace`, `cua-ruler-bench`, `h3-video-eval`, `jepa-occlusion-probe`, `judge-drift-check`, `kv-slo-bench`, `rag-injection-fuzz`, `mcp-firewall-scan`. Ensure `.gitignore` excludes `build/`, `dist/`, and `*.egg-info/` before tagging public GitHub/PyPI releases.

## Owner-Gated Publish Steps (Never Executed Autonomously)

- [ ] Create public GitHub repositories & configure PyPI Trusted Publishing (OIDC) for the `LAUNCH READY` packages.
- [ ] Render & review final H3 launch clips before posting announcements.

## Re-Run This Audit

```bash
TMPDIR=/tmp PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 l3-portfolio/oss-tools/audit_oss_tools_readiness.py --output l3-portfolio/oss-tools/LAUNCH-READINESS.md
```
