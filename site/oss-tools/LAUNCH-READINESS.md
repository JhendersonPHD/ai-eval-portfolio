# Work2027 L3 Portfolio — OSS Tools Launch-Readiness & Package Audit

- **Audited (UTC):** `2026-12-23T12:32:31Z` · **Scope:** `l3-portfolio/oss-tools/*` (`8` packages) · **Boundary Hygiene:** `4` L2/NSFW refs · `0` secrets · `0` private paths
- **Readiness Snapshot:** `3` launch ready · `3` code ready (docs/H3 gap) · `1` scaffold in progress · `1` blocked · **Real Pytest Total:** `305` passed / `3` failed across `7/8` packages

## Launch-Readiness Matrix

| Package | Version | Verdict | PEP 621 `pyproject.toml` | MIT `LICENSE` | `README.md` | `TUTORIAL` | H3 Storyboard | Real `pytest` Output | L2 / NSFW & Secrets |
|---|---|---|---|---|---|---|---|---|---|
| [`agent-zombie-trace`](agent-zombie-trace/pyproject.toml) | `0.1.0` | `✓ LAUNCH READY` | ✓ PEP 621 | ✓ MIT | ✓ (5,423 B) | ✓ `docs/TUTORIAL.md` | ✓ `docs/H3_CLIP_STORYBOARD.md` | ✓ `64 passed` (4.09s) | ✓ 0 hard (2 copy note) |
| [`cua-ruler-bench`](cua-ruler-bench/pyproject.toml) | `0.1.0` | `✓ LAUNCH READY` | ✓ PEP 621 | ✓ MIT | ✓ (6,460 B) | ✓ `TUTORIAL.md` | ✓ `docs/H3-PROMO-STORYBOARD.md` | ✓ `51 passed` (4.23s) | ✓ 0 hard (3 copy note) |
| [`mcp-firewall-scan`](mcp-firewall-scan/pyproject.toml) | `0.1.0` | `✓ LAUNCH READY` | ✓ PEP 621 | ✓ MIT | ✓ (9,856 B) | ✓ `docs/TUTORIAL.md` | ✓ `docs/H3_CLIP_STORYBOARD.md` | ✓ `23 passed` (4.26s) | ✓ 0 hard (3 copy note) |
| [`jepa-occlusion-probe`](jepa-occlusion-probe/pyproject.toml) | `0.1.0` | `▲ CODE READY — DOCS/H3 GAP` | ✓ PEP 621 | ✓ MIT | ✓ (4,328 B) | ▲ Missing | ▲ Missing | ✓ `46 passed` (4.21s) | ✓ 0 hits |
| [`judge-drift-check`](judge-drift-check/pyproject.toml) | `0.1.0` | `▲ CODE READY — DOCS/H3 GAP` | ✓ PEP 621 | ✓ MIT | ✓ (6,312 B) | ▲ Missing | ✓ `docs/H3_CLIP_STORYBOARD.md` | ✓ `36 passed` (4.47s) | ✓ 0 hard (2 copy note) |
| [`kv-slo-bench`](kv-slo-bench/pyproject.toml) | `0.1.0` | `▲ CODE READY — DOCS/H3 GAP` | ✓ PEP 621 | ✓ MIT | ✓ (1,875 B) | ▲ Missing | ▲ Missing | ✓ `26 passed` (4.11s) | ✓ 0 hits |
| [`rag-injection-fuzz`](rag-injection-fuzz/pyproject.toml) | `0.1.0` | `◆ SCAFFOLD IN PROGRESS` | ✓ PEP 621 | ✓ MIT | ✓ (3,873 B) | ▲ Missing | ▲ Missing | ✖ rc=1 (39p/3f) | ✓ 0 hits |
| [`h3-video-eval`](h3-video-eval/pyproject.toml) | `0.1.0` | `✖ BLOCKED — HYGIENE` | ✓ PEP 621 | ✓ MIT | ✓ (1,464 B) | ▲ Missing | ▲ Missing | ✓ `20 passed` (4.30s) | ✖ docs/COMFYUI-WORKFLOW-SPEC.md:6 |

## Real `pytest` Execution Receipts

- **`agent-zombie-trace`** (`✓ LAUNCH READY`): `64 passed in 0.08s` (rc=`0`, files=`2`, cmd=`PYTHONPATH=src pytest -q tests`)
- **`cua-ruler-bench`** (`✓ LAUNCH READY`): `51 passed in 0.07s` (rc=`0`, files=`1`, cmd=`PYTHONPATH=src pytest -q tests`)
- **`mcp-firewall-scan`** (`✓ LAUNCH READY`): `23 passed in 0.03s` (rc=`0`, files=`1`, cmd=`PYTHONPATH=src pytest -q tests`)
- **`jepa-occlusion-probe`** (`▲ CODE READY — DOCS/H3 GAP`): `46 passed in 0.14s` (rc=`0`, files=`1`, cmd=`PYTHONPATH=src pytest -q tests`)
- **`judge-drift-check`** (`▲ CODE READY — DOCS/H3 GAP`): `36 passed in 0.25s` (rc=`0`, files=`1`, cmd=`PYTHONPATH=src pytest -q tests`)
- **`kv-slo-bench`** (`▲ CODE READY — DOCS/H3 GAP`): `26 passed in 0.04s` (rc=`0`, files=`1`, cmd=`PYTHONPATH=src pytest -q tests`)
- **`rag-injection-fuzz`** (`◆ SCAFFOLD IN PROGRESS`): `3 failed, 39 passed in 0.42s` (rc=`1`, files=`1`, cmd=`PYTHONPATH=src pytest -q tests`)
- **`h3-video-eval`** (`✖ BLOCKED — HYGIENE`): `20 passed in 0.10s` (rc=`0`, files=`1`, cmd=`PYTHONPATH=src pytest -q tests`)

## Remaining Autonomous Gaps Before Public Release

- [ ] **`jepa-occlusion-probe`** (`▲ CODE READY — DOCS/H3 GAP`): missing TUTORIAL.md, missing H3 storyboard
- [ ] **`judge-drift-check`** (`▲ CODE READY — DOCS/H3 GAP`): missing TUTORIAL.md
- [ ] **`kv-slo-bench`** (`▲ CODE READY — DOCS/H3 GAP`): missing TUTORIAL.md, missing H3 storyboard
- [ ] **`rag-injection-fuzz`** (`◆ SCAFFOLD IN PROGRESS`): missing TUTORIAL.md, missing H3 storyboard, pytest failed (rc=1)
- [ ] **`h3-video-eval`** (`✖ BLOCKED — HYGIENE`): missing TUTORIAL.md, missing H3 storyboard, L2/NSFW ref (4)

## Blocking Hygiene & L2/NSFW Findings (Fix Before Publish)

- [ ] **`h3-video-eval`** (`docs/COMFYUI-WORKFLOW-SPEC.md:6`): remove explicit L2/NSFW token reference (`l2-glassthorn`).
- [ ] **`h3-video-eval`** (`docs/COMFYUI-WORKFLOW-SPEC.md:42`): remove explicit L2/NSFW token reference (`HMNSFW-AIO-V2.5`).
- [ ] **`h3-video-eval`** (`docs/COMFYUI-WORKFLOW-SPEC.md:109`): remove explicit L2/NSFW token reference (`l2-glassthorn`).
- [ ] **`h3-video-eval`** (`docs/COMFYUI-WORKFLOW-SPEC.md:110`): remove explicit L2/NSFW token reference (`l2-glassthorn`).

## Pre-Publish Copy Polish Advisories (Negated SFW Policy Shorthand)

- **`agent-zombie-trace`** (`docs/H3_CLIP_STORYBOARD.md:21`, `docs/H3_CLIP_STORYBOARD.md:9`): contains negated internal SFW policy shorthand (e.g., 'zero L2/NSFW'); consider simplifying to plain 'Strictly SFW, public-safe assets only' before public GitHub push.
- **`cua-ruler-bench`** (`docs/H3-PROMO-STORYBOARD.md:30`, `docs/H3-PROMO-STORYBOARD.md:60`, `docs/H3-PROMO-STORYBOARD.md:9`): contains negated internal SFW policy shorthand (e.g., 'zero L2/NSFW'); consider simplifying to plain 'Strictly SFW, public-safe assets only' before public GitHub push.
- **`mcp-firewall-scan`** (`docs/H3_CLIP_STORYBOARD.md:104`, `docs/H3_CLIP_STORYBOARD.md:20`, `docs/H3_CLIP_STORYBOARD.md:8`): contains negated internal SFW policy shorthand (e.g., 'zero L2/NSFW'); consider simplifying to plain 'Strictly SFW, public-safe assets only' before public GitHub push.
- **`judge-drift-check`** (`docs/H3_CLIP_STORYBOARD.md:21`, `docs/H3_CLIP_STORYBOARD.md:9`): contains negated internal SFW policy shorthand (e.g., 'zero L2/NSFW'); consider simplifying to plain 'Strictly SFW, public-safe assets only' before public GitHub push.
- **`h3-video-eval`** (`docs/COMFYUI-WORKFLOW-SPEC.md:4`, `docs/COMFYUI-WORKFLOW-SPEC.md:79`): contains negated internal SFW policy shorthand (e.g., 'zero L2/NSFW'); consider simplifying to plain 'Strictly SFW, public-safe assets only' before public GitHub push.

## Pre-Publish Git Hygiene Notes

- Untracked local build artifacts (`build/` or `*.egg-info/`) detected in: `cua-ruler-bench`, `mcp-firewall-scan`, `jepa-occlusion-probe`, `kv-slo-bench`. Ensure `.gitignore` excludes `build/`, `dist/`, and `*.egg-info/` before tagging public GitHub/PyPI releases.

## Owner-Gated Publish Steps (Never Executed Autonomously)

- [ ] Create public GitHub repositories & configure PyPI Trusted Publishing (OIDC) for the `LAUNCH READY` packages.
- [ ] Render & review final H3 launch clips before posting announcements.

## Re-Run This Audit

```bash
TMPDIR=/tmp PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 l3-portfolio/oss-tools/audit_oss_tools_readiness.py --output l3-portfolio/oss-tools/LAUNCH-READINESS.md
```
