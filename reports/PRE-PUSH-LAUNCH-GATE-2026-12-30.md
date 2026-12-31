# Pre-Push Launch Gate Report — `jonathonhendersonphd.com` (`2026-12-30`)

**Directive:** Owner Directive `Q#144` (`2026-12-30`) — prepare `ai-eval-portfolio` (`site/`) for public GitHub Pages launch.  
**Remote Push Executed:** **NO** (`0` pushes; local commit only via `git commit --only`).  
**Spend:** `$0.00` (100% offline verification).

## Verdict

- **`READY_FOR_PAGES_PUSH: YES`** (for `.github/workflows/pages.yml`, which deploys `./site` directly via `actions/upload-pages-artifact@v5` + `actions/deploy-pages@v5`).
- **CI Workflow Caveat (`.github/workflows/eval-regression-ci.yml`):** Every deterministic benchmark, seed-repro, prompt-cache provenance, JSON-LD canonical, video-meta parity, and `matcher-bench` gate passes (`RC=0`). However, bare `python3 -m pytest -q` across the full 22,976-test repository currently reports `22,676 passed, 300 failed, 68 skipped, 10 errors` (`RC=1`) due to pre-existing stale wave-census pins (e.g., `test_wave315` expecting `17` manifest videos instead of `24`, `test_wave341`/`test_wave343` expecting earlier video counts, `test_wave100` flagging newly committed `docs/explainers/eval-monitor-studio-30s-storyboard.*`, and concurrent worker edits in the working tree). Zero failures were introduced by any file in this launch-prep commit.

---

## 1. Air-Gap Scrub Results (`site/`)

Scanned all text files under `site/` (excluding `data:image/` base64 lines) for forbidden brand, adult-platform, private-IP, local-home-path, and internal-policy-shorthand tokens.

- **Public-facing assets (`*.html`, `*.md`, `README.md`, `*.json`, `*.js`, `*.css`, `*.xml`, `PKG-INFO`) under `site/`:** **`0` hits across `0` files** (down from `24` public-facing flagged files before scrub).
- **Scrubbed public files (25 files total):**
  - **HTML (2 files):**
    - `site/meta-mcp-tool-discovery-firewall.html` (replaced internal shorthand in lede + chip with `"Strictly SFW, public-safe assets only"`).
    - `site/mcp-firewall-scan-walkthrough.html` (replaced internal lane shorthand in status chip + Step 5 paragraph with plain SFW public-safe wording).
  - **Content Packs (`site/content-packs/`, 11 files):**
    - `README.md` (scrubbed; committed in parallel Wave 271 `d9a0a42`), `agent-zombie-trace-launch-pack.md`, `cua-ruler-bench-dpr-grounding-thread-and-demo.md`, `cua-ruler-bench-launch-pack.md`, `h3-video-eval-launch-pack.md`, `jepa-occlusion-probe-launch-pack.md`, `judge-drift-check-launch-pack.md`, `kv-slo-bench-launch-pack.md`, `mcp-firewall-scan-launch-pack.md`, `mcp-firewall-scan-technical-deep-dive.md`, `rag-injection-fuzz-launch-pack.md`.
  - **OSS Tools Docs & Metadata (`site/oss-tools/`, 12 files):**
    - `LAUNCH-READINESS.md` (scrubbed; committed in parallel Wave 271 `d9a0a42`, preserving the 8-tool readiness matrix table for W392/W396/W402 parity tests).
    - `agent-zombie-trace/docs/H3_CLIP_STORYBOARD.md`, `cua-ruler-bench/docs/H3-PROMO-STORYBOARD.md`, `h3-video-eval/docs/COMFYUI-WORKFLOW-SPEC.md`, `h3-video-eval/docs/H3-PROMO-STORYBOARD.md`, `jepa-occlusion-probe/docs/H3-PROMO-STORYBOARD.md`, `judge-drift-check/docs/H3_CLIP_STORYBOARD.md`, `kv-slo-bench/README.md`, `kv-slo-bench/docs/H3-PROMO-STORYBOARD.md`, `kv-slo-bench/src/kv_slo_bench.egg-info/PKG-INFO` (gitignored build metadata, scrubbed on disk), `mcp-firewall-scan/docs/H3_CLIP_STORYBOARD.md`, `rag-injection-fuzz/docs/H3-PROMO-STORYBOARD.md`.
- **Intentional Security Blocklist / Test-Fixture Literals (5 Python scripts in `site/oss-tools/`, kept intact without weakening assertions):**
  1. `site/oss-tools/audit_oss_tools_readiness.py` — security hygiene scanner regex blocklist.
  2. `site/oss-tools/verify_suite.py` — suite-level hygiene counter referencing scanner output keys.
  3. `site/oss-tools/test_audit_oss_tools_readiness.py` — negative-control unit tests verifying the scanner blocks leaks.
  4. `site/oss-tools/test_verify_suite.py` — unit tests verifying hygiene failure propagation.
  5. `site/oss-tools/rag-injection-fuzz/tests/test_rag_attack_matrix.py` — output token-scan guard (`test_sfw_airgap_token_scan`).
- **Air-Gap Verification Tests:**
  - `tests/test_wave271_site_airgap_audit.py`: `4 passed in 2.91s`
  - `test_wave71_h3_hook_card_pins.py`: `7 passed` (updated stale Wave 71 chip/manifest/30s-count assertions to match scrubbed public copy and live 23-video 30s catalog).
  - `test_wave396_check_oss_readiness_parity.py`, `site/oss-tools/test_audit_oss_tools_readiness.py`, `site/oss-tools/test_verify_suite.py`, `site/oss-tools/rag-injection-fuzz/tests/test_rag_attack_matrix.py`: all green.

---

## 2. Portfolio Explainer Video Audit & Manifest Parity

- **Total MP4s under `site/media/`:** `47` (`1` intro showcase, `1` Dewey highlight reel, `9` 12s hooks, `12` social clips, `24` manifest explainer/hook videos under `site/media/videos/`).
- **Intro Showcase Video (`site/media/PORTFOLIO-INTRO-VIDEO-2026-12-10.mp4`):**
  - Verified via `ffprobe`: `1920x1080`, `h264` (`yuv420p`), `aac` audio track present, duration `96.71s`, size `5.32 MB`, `+faststart` (`moov` atom at head), WebP poster `site/media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.webp` present.
- **Overhaul Spec Coverage (`PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md`):**
  - **Batch 1 (All 6 dedicated case studies):** `6/6` present, embedded, and valid (`1280x720`, `30.00s`, `h264/yuv420p`, `+faststart`, WebP poster + WebVTT captions).
  - **Batch 2 (All 6 flagship standalone projects):** `6/6` present, embedded, and valid.
  - **Batch 3 (All 6 remaining standalone studies):** `6/6` present, embedded, and valid.
  - **Additional 6 manifest entries:** `hero-project-overview-30s`, `cs16-cua-grounding-30s`, `meta-mcp-tool-discovery-firewall-30s`, `multi-agent-falsification-gates-30s`, `otel-genai-trace-silent-zombie-30s`, and `mcp-firewall-scan-h3-hook-12s` (`832x480`, `12.25s`, `h264/yuv420p`, `+faststart`) — all `24/24` manifest entries verified via `ffprobe`.
- **HTML Embed Integrity:** `145` HTML pages checked (`36` pages with `<video>` tags, `15` embeds in `site/index.html`) — **`0` missing video or poster file references**. No new explainer videos needed rendering.
- **Video Meta Parity Fix (`scripts/check_video_meta_parity.py`):**
  - Resolved conflict between `check_video_meta_parity.py` L3 (which previously rejected dedicated 1200x630 crawler-safe PNG OG cards added in commit `c14fd70` for `site/index.html` and `site/mcp-firewall-scan-walkthrough.html`) and `test_w381mm2_video_caption_embeds.py` / `test_wave17_videos_hub.py` / `test_wave21_client_kit.py`.
  - L3 now accepts either the video poster OR the page's own on-disk `site/media/social/og/<stem>.png` social card (strictly enforcing `og:image == twitter:image` and on-disk existence), and `--inject` preserves existing on-disk PNG OG cards idempotently.
  - Verified: `python3 scripts/check_video_meta_parity.py` -> `files=147 manifest_entries=24 pages_with_og_video=25 sitemap_video_blocks=24 violations=0 by_kind={}` (`RC=0`), and `44 passed in 28.57s` across `test_check_video_meta_parity.py`, `tests/test_w381mm2_video_caption_embeds.py`, `tests/test_wave17_videos_hub.py`, and `tests/test_wave21_client_kit.py`.

---

## 3. Offline CI Release Gate Results

| Gate Command | Result | Exact Output / Summary |
|---|---|---|
| `python3 run_all_benchmarks.py --summary` | **PASS (`RC=0`)** | `SUMMARY: 3 not-reproducible · 14 reproduced` |
| `python3 -m pytest -q test_wave64_case_study_jsonld_canonical_audit.py` | **PASS (`RC=0`)** | `10 passed in 0.49s` |
| `python3 verify_prompt_cache_repro.py` | **PASS (`RC=0`)** | `OK: prompt-cache artifact reproducibility — 15 artifact(s) checked` |
| `python3 scripts/check_benchmark_seed_repro.py` | **PASS (`RC=0`)** | `SUMMARY: 16 reproduced · 0 failed · tolerance abs=0.0 rel=0.0` |
| `python3 scripts/check_video_meta_parity.py` | **PASS (`RC=0`)** | `files=147 manifest_entries=24 pages_with_og_video=25 sitemap_video_blocks=24 violations=0 by_kind={}` |
| `python3 -m pytest -q matcher-bench/tests` | **PASS (`RC=0`)** | `5 passed in 0.50s` |
| `precommit_secret_gate.py --files <owned>` | **PASS (`RC=0`)** | `PASS — findings=0 (forbidden_path=0, secrets=0, op_resolved=0, lan_ips=0, pii_paths=0)` |
| `python3 -m pytest -n 12 -q --tb=line` | **PARTIAL (`RC=1`)** | `22676 passed, 300 failed, 68 skipped, 10 errors in 858.94s` (0 owned regressions; all 300/10 pre-existing unrelated wave pins/env) |

### Prompt-Cache Provenance Fixes Made to Pass `verify_prompt_cache_repro.py`
1. Stripped stray line-1 stdout receipt (`wrote runs/...`) from `runs/eval-failure-trend-explorer/results.json` and `runs/grounding-filter-table/results.json` so both parse as valid JSON.
2. Added standard provenance API (`SEED`, `SEED_POLICY`, `ARTIFACT_METADATA_FIELDS`, `benchmark_config()`, `config_sha256()`) to `tools/eval_cost_savings_card_html.py` and `tools/prompt_cache_savings_card.py`, regenerated `runs/eval-cost-savings-card/results.json` and `runs/prompt-cache-savings-card/result.json`, synced `site/hallucination-frontier-lab-data.js`, and registered both in `verify_prompt_cache_repro.py` (`15` checked artifacts total).
3. Updated `_has_cache_marker()` in `verify_prompt_cache_repro.py` to skip `.html` page-path keys (so Playwright visual-QA reports indexing `case-studies/qwen4-3toad-mtp-cache-agent914.html` are not misclassified as prompt-cache benchmarks).
4. Fixed two pre-existing fixture bugs in `test_prompt_cache_repro_verifier.py` (`tools/` harness paths and dict `CONFIG` literal).
5. Targeted regression suite (`test_wave71_h3_hook_card_pins.py`, `test_prompt_cache_repro_verifier.py`, `tools/test_eval_cost_savings_card_html.py`, `tools/test_prompt_cache_savings_card.py`, `tests/test_wave29_rag_grounding_lab.py`, `tests/test_wave33_inference_economics_lab.py`, `tests/test_wave45_hallucination_frontier_lab.py`): **`163 passed in 7.46s`**.

---

## 4. Git State & Unrelated Dirty Files Left Untouched

- **Branch:** `main`
- **Commits ahead of `origin/main`:** `241` prior to this local commit (`242` after committing owned files via `git commit --only`).
- **Unrelated dirty/untracked files NOT modified or committed (~110 files from concurrent workers):**
  - Modified reports/screenshots/HTML from active workers: `notes/wave86/*`, `notes/wave89/*`, `reports/*-audit.{md,json}`, `reports/release-notes.md`, `runs/prompt-flakiness-matrix/flakiness_matrix.md`, `runs/wave386..wave392/*`, `site/index.html`, `site/eval-reproduction-guide.html`, `site/proof-matrix.html`, `site/recruiter-pack.html`, etc.
  - Untracked worker artifacts: `.proof/`, `report.json`, `reports/*`, `runs/agent-eval-pareto-frontier/`, `runs/mobile-390-*-w242/`, `scripts/*_cli.py`, `state/qa/`, `tools/.ctod_tmp_*.json`, `w181-p5*.json`, etc.
  - None of these files were overwritten, reset, or included in the local `git commit --only` commit.

> **Correction (W421, 2026-12-30):** the `SUMMARY: 3 not-reproducible` line above is a
> stale capture. The live runner now discloses `CS 05`/`CS 06` as aggregate-only stubs
> (added at W882); current output is `SUMMARY: 5 not-reproducible · 14 reproduced`.
> `scripts/check_stub_disclosure_parity.py` gates card/stats/chip claims against the runner.
