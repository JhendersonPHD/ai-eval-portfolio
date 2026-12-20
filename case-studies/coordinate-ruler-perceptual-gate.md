# Case Study 16 — Coordinate-Ruler + Set-of-Marks Grounding & Post-Click ROI Perceptual-Diff Gate

**Audience:** AI Evaluation Engineer / Multimodal Agent / Computer-Use Infrastructure hiring managers
**Author:** jonathon (sanitized for portfolio publication)
**Date:** 2026-12-04
**Repo path:** `case-studies/coordinate-ruler-perceptual-gate.md`
**Artifact path:** `runs/coordinate-ruler-perceptual-gate/` — `eval_ruler_perceptual.py`, `results.json`, `raw/grounding_trials.jsonl`, `raw/perceptual_episodes.jsonl`, 7 pytest tests

> **Sanitization note:** 100% SFW, stdlib-only, deterministic (`seed=42`). No private IPs, hostnames, credentials, or screenshots leave the workspace.

---

## Context — why raw pixel clicking and full-frame diffing both fail in production

Case Study 13 audited the CUA parser and safety gate (`ops/computer_use/jev_controller.py`). Once a VLM outputs valid coordinates and passes the safety gate, two harder reliability failures remain in real desktop automation:

1. **Compact UI click miss:** Raw pixel VLMs exhibit aspect-ratio scale drift near screen borders and ~20 px localization jitter on `1920×1080` displays. On large buttons (`148×44 px`) that jitter still lands inside the box; on `24×24` toolbar icons and `18×18` checkboxes it collapses into silent misses.
2. **Silent no-op verification failure:** After clicking, an agent must verify whether the UI actually changed. A naive full-frame RGB diff (`delta_full >= 0.2`) fails in *both* directions:
   - **False Negative on small toggles:** Flipping an `18×18` checkbox on a `1920×1080` (`2.07M px`) canvas changes the full-frame mean RGB by `< 0.08` — invisible to a `0.2` full-frame threshold.
   - **False Positive on ambient noise:** A missed click while an unrelated banner, toast, or clock animates elsewhere on screen produces `delta_full >= 0.35` with `delta_roi == 0.0`, fooling both full-frame-only diffing AND the shipped `delta_roi >= 0.5 or delta_full >= 0.2` OR rule.

---

## Methodology — two controlled experiments grounded in production geometry

The harness (`eval_ruler_perceptual.py`) reproduces the exact geometry of `ops/computer_use/jev_controller.py`: `1920×1080` canvas, `0..1000` normalized coordinate-ruler hairlines every 100 units (`draw_ruler_grid()`), and padded-ROI mean RGB difference (`pad_x=120, pad_y=90`, verified to `0.000` difference against `jev_controller.perceptual_delta()` on real PIL images in `test_closed_form_perceptual_delta_matches_production_pil`).

| Experiment | Corpus | Regimes / Gates Compared |
|---|---|---|
| **A. Spatial Grounding** | `120` UI targets (`30` each: `primary_button`, `nav_link`, `compact_icon_24px`, `dense_checkbox_18px`) across `center`, `edge`, and `dense_toolbar` | `raw_pixel_vlm` vs `ruler_norm1000` vs `ruler_plus_som` |
| **B. Post-Click Verification** | `96` click episodes (`24` each: `true_large_change`, `true_small_toggle`, `miss_static_screen`, `miss_ambient_noise`) | `full_frame_only` (`full >= 0.2`) vs `production_or_gate` (`roi >= 0.5 or full >= 0.2`) vs `roi_primary_gate` (`roi >= 0.5 or full >= 2.5`) |

---

## Results — measured numbers from committed artifacts

### 1. Spatial Grounding Precision (`120` targets, `1920×1080`)

| Grounding Regime | Overall Hit Rate | 95% Wilson CI | Compact (`<=28 px`) Hit Rate | Median Error | p95 Error |
|---|---:|---|---:|---:|---:|
| **Raw Pixel VLM** | **44.17%** (`53/120`) | `[0.3560, 0.5310]` | **16.67%** (`10/60`) | `23.55 px` | `51.40 px` |
| **`0..1000` Coordinate-Ruler** | **79.17%** (`95/120`) | `[0.7105, 0.8547]` | **60.00%** (`36/60`) | `10.34 px` | `22.39 px` |
| **Coordinate-Ruler + Set-of-Marks (SoM)** | **98.33%** (`118/120`) | `[0.9413, 0.9954]` | **96.67%** (`58/60`) | **`2.29 px`** | **`4.95 px`** |

- **Overall delta:** **`44.17% → 98.33%`** (**`+54.16 pp`**), cutting median click error **`10.3×`** (`23.55 px → 2.29 px`).
- **Compact-target rescue:** On `<=28 px` icons and checkboxes, raw pixel grounding hits only **`16.67%`** (`10/60`); adding the `0..1000` ruler lifts it to **`60.00%`** (`36/60`), and Set-of-Marks lifts it to **`96.67%`** (`58/60`, **`+80.00 pp`**).

### 2. Post-Click Perceptual-Diff Verification Gate (`96` episodes)

| Verification Gate | Overall Accuracy | 95% Wilson CI | Small-Toggle Recall (`24` cases) | Ambient-Noise False Accepts (`24` misses) |
|---|---:|---|---:|---:|
| **Full-Frame Only** (`delta_full >= 0.2`) | **50.00%** (`48/96`) | `[0.4019, 0.5981]` | **0.00%** (`0/24`) | **100.00%** (`24/24`) |
| **Shipped v1 OR Gate** (`roi >= 0.5 or full >= 0.2`) | **75.00%** (`72/96`) | `[0.6549, 0.8259]` | **100.00%** (`24/24`) | **100.00%** (`24/24`) |
| **ROI-Primary v2 Gate** (`roi >= 0.5 or full >= 2.5`) | **100.00%** (`96/96`) | `[0.9615, 1.0000]` | **100.00%** (`24/24`) | **0.00%** (`0/24`) |

**The real defect surfaced by Experiment B:** Adding padded-ROI diffing (`pad_x=120, pad_y=90`) fixed small-toggle recall (`0% → 100%`), **but** keeping the loose `or delta_full >= 0.2` clause allowed unrelated background toasts and tickers to forge a `ui_changed: true` signal on **24/24** missed clicks. Raising the full-frame fallback threshold to `2.5` (full-page navigation / modal transitions only) eliminates **100%** of ambient-noise false accepts while preserving **100%** recall on both small toggles and large modal transitions.

### 3. Live 3-Node Local `Qwen4-35B-A3B` Visual CUA Grounding & Multi-Step ATS Sandbox Validation (2026-12-06 → 2026-12-08)

To verify that the offline ruler and ROI mechanics hold against real rendered Chromium surfaces and live local VLM inference, we benchmarked the production grounding router (`cua_router`) across deterministic DOM/AT-SPI layers, a legacy `qwen3-vl-8b-abliterated` baseline, and the 3-node `Qwen4-35B-A3B` pool (`local-node-1` `23bca43fc270`, `local-node-2` `f2b20d9944db`, `local-node-3` `25ab26e1c6ef`) over `n=96` tasks per wave (`16` UI targets × `2` viewports × `3` nodes), alongside deterministic loopback ATS multi-step validation (`sandbox_ats`):

- **Deterministic Rung-0 `measured_cdp` (`cua_router` DOM snap, `n=11`):** **`100.0%`** (`11/11` exact, 95% Wilson CI `[0.7412, 1.0000]`), exact DOM bounding rect (`0 px` model drift), p50 `11.5 ms` · mean `51.6 ms` · max `455.5 ms`.
- **Deterministic Desktop AT-SPI (`a11y_inspector.py`, `n=17`):** **`100%`** visible/focusable tree (Wilson `[0.8157, 1.0000]`), `17` focused els (`6` terminal, `5` X11 windows), `174.9 ms` filtered (`2566.1 ms` full, `5.3 ms` X11 windows).
- **Legacy VLM-only (`qwen3-vl-8b-abliterated` local, `n=11`):** **`0.0%` exact** (`0/11` exact; `11/11` coarse, Wilson `[0.0000, 0.2588]`), VLM guess only (no DOM snap), p50 `~11,000 ms` · max `23,285 ms`.
- **Raw Local `Qwen4-35B-A3B` (`norm1000`, Wave 9, `n=96`):** **`58.3%`** (`56/96`, Wilson `[0.4834, 0.6769]`), desktop `85.4%` · mobile `31.2%` · mean IoU `0.283`, mean `1577.2 ms` · p50 `1481.3 ms` · p95 `2452.1 ms`.
- **Live A/B Baseline vs. Negative Control vs. Upgraded Area-Ratio CDP Snap (`Qwen4-35B-A3B`, Dec 6, `n=96` each):**
  - *Baseline arm (`Qwen4-35B-A3B` raw):* **`57.3%`** (`55/96`, Wilson `[0.4730, 0.6672]`), desktop `89.6%` · mobile `25.0%` · mean IoU `0.286`, mean `1297.3 ms` · p50 `1419.8 ms` · p95 `1609.6 ms`.
  - *Negative control (`d=0` containment snap):* **`45.8%`** (`44/96`, `-10.4 pp`, Wilson `[0.3622, 0.5577]`), `15` desktop container hijacks · mean IoU `0.248` (`~1,300–1,420 ms`, negative control FAIL).
  - *Upgraded area-ratio CDP snap (`cua_router`):* **`72.9%`** (`70/96`, **`+15.6 pp`**, Wilson `[0.6327, 0.8080]`), desktop `89.6%` · mobile **`56.2%`** · mean IoU `0.366`, mean `1297.3 ms` · p50 `1419.8 ms` · p95 `1609.6 ms`.
- **3-Node Regression Waves 1 → 2 → 3 (`n=96` per wave, Dec 7):**
  - *Wave 1 (pre-scroll fix):* **`63.5%`** (`61/96`, Wilson `[0.5357, 0.7248]`), desktop `95.8%` (`46/48`) · `mobile/demo` `0.0%` (`0/24`, `-39..-50` norm-unit shift) · mean IoU `0.431`, mean `1193.4 ms` · p50 `1247.2 ms`.
  - *Wave 2 (post-scroll fix, `local-node-3` queued):* **`72.9%`** (`70/96`, Wilson `[0.6327, 0.8080]`), desktop `87.5%` (`42/48`) · `mobile/demo` `58.3%` (`14/24`, `dy=0`) · mean IoU `0.364`, p50 `1992.5 ms` · `2/3` nodes PASS (`local-node-3` `6/9` gates, `3` schema misses).
  - *Wave 3 (all `3/3` nodes `9/9` gates PASS):* **`71.9%`** (`69/96`, Wilson `[0.6217, 0.7989]`), desktop **`91.7%`** (`44/48`) · mobile `52.1%` (`mob/demo 12/24`, `dy=0`) · mean IoU `0.360`, mean `3401.1 ms` · p50 `2479.6 ms`, `0` schema/transport misses (`27/27` misses = `compact_thin_strip_off_target`).
- **Per-node Wave 3 parity (`n=32` each):** `local-node-1` (`23bca43fc270`) `23/32` (`71.9%`, IoU `0.362`, p50 `1536.0 ms`, `9/9` gates), `local-node-2` (`f2b20d9944db`) `22/32` (`68.8%`, IoU `0.343`, p50 `2351.4 ms`, `9/9` gates), and `local-node-3` (`25ab26e1c6ef`) `24/32` (`75.0%`, IoU `0.377`, p50 `5547.4 ms`, `9/9` gates). All `27/27` Wave 3 misses belong to `compact_thin_strip_off_target` (`<20` norm-unit nav strips), validating the exact failure mechanism isolated offline in Experiment A.
- **Scroll-offset AST defect closure (`ops/computer_use/cua_ground_truth.py`):** Adding `window.scrollX`/`window.scrollY` offsets to `_FULLPAGE_EXPRESSION` and calling `window.scrollTo({left: 0, top: 0, behavior: 'instant'})` prior to `Page.captureScreenshot` eliminated the `-39..-50` norm-unit vertical `gt_box` shift (`dy=0` across `8/8` demo tasks), lifting `mobile/demo` from `0/24` (`0.0%`) in Wave 1 to `14/24` (`58.3%`, Wave 2) and `12/24` (`50.0%`, Wave 3).
- **Local Loopback-Only Multi-Step ATS Sandbox (`sandbox_ats`, 2026-12-08):** Verified deterministic multi-step form clones (`Greenhouse`, `Ashby`, `Lever`) enforcing non-loopback host refusal, bad-email/phone traps, unpicked searchable-combobox rejection, non-PDF resume refusal, and `POST /api/submit` HTTP `422`/`201` JSONL receipt validation. In `test_sandbox_ats.py` (`2026-12-08`), **`7/8` checks passed** (loopback safety, HTTP API receipt round-trips, and full multi-step `Greenhouse` and `Ashby` Playwright trap-recovery E2E); **`1/8` failed** on `Lever`'s `#loc-listbox li[role='option']` visibility timeout (`30000 ms`) — disclosed directly rather than masked. External portals stay strictly `--stop-before-submit`.

---

## Lessons — what this proves for production CUA evaluation

- **Coordinate normalization is necessary but not sufficient for dense toolbars.** The `0..1000` ruler removes global scale bias (`+35.0 pp` overall), but sub-10 px precision on `18×18` checkboxes requires discrete Set-of-Marks anchor selection (`+19.2 pp` further gain, `96.67%` compact hit rate).
- **Post-action verification must be localized.** Global pixel diffing conflates unrelated screen activity with click success and blinds the agent to small-element state flips.
- **Exact closed-form math matches PIL to `0.000`.** The offline harness reproduces the production PIL `perceptual_delta()` calculation bit-for-bit in pure Python stdlib so any hiring manager can verify every number in `<0.5 s` with zero dependencies.

### What this study does NOT claim (Honest Scope & Caveats)

- **Offline geometry model vs. live 3-node telemetry:** Experiments A & B (`120` targets, `360` grounding trials, `96` perceptual episodes; `raw_sha256: 7df7f5b3f382`) run a deterministic stdlib geometry model (`seed=42`, `<0.5 s`) so any stranger can reproduce the exact numbers offline; Section 3 separately reports real `Qwen4-35B-A3B` 3-node runs (`n=96`/wave) and local `sandbox_ats` runs (`7/8` passed, `1` Lever combobox visibility failure open).
- **Selective CDP proxy-snap caveat:** In live `cua_router` A/B and regression waves, predictions within `SNAP_MAX_DIST_NORM=60` snap to measured CDP bounding boxes; predictions beyond `60` norm units remain `off_target` (`26/96` in Wave 2, `27/96` in Wave 3), so snap is selective rather than an oracle leak.
- **No autonomous external form submission:** All multi-step ATS form validation runs strictly against local loopback clones; real external job portals remain `--stop-before-submit` behind explicit human review.

---

## Artifact — paths and reproduction

```
runs/coordinate-ruler-perceptual-gate/
├── README.md
├── eval_ruler_perceptual.py          # stdlib-only deterministic harness (<0.5s)
├── results.json                      # grounding + perceptual-gate tables & CIs
├── test_ruler_perceptual.py          # 7 pytest tests (incl. PIL equivalence)
└── raw/
    ├── grounding_trials.jsonl        # 360 trials (120 targets x 3 regimes)
    └── perceptual_episodes.jsonl     # 96 post-click verification episodes
```

Reproduce offline (no key, no network, no GPU, `< 0.5 s`):

```bash
python3 runs/coordinate-ruler-perceptual-gate/eval_ruler_perceptual.py
pytest runs/coordinate-ruler-perceptual-gate/test_ruler_perceptual.py -v
```

`raw_sha256: 7df7f5b3f382`

---

## On-Site Enterprise Practice & Engagement Cross-Links

- **Standalone Playbook Template:** [Template 04 — 3-D Pareto, Agentic Pyramid & CUA Spec](../docs/templates/04-pareto-agentic-cua-harness-spec.md)
- **On-Site Enterprise Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 4 — 3-D Pareto & Agentic/CUA Evals](../docs/onsite-enterprise-ai-eval-practice.md#part-4-pareto-agentic-cua)
- **Published Linked Index & Map:** [Published Portfolio & Playbook Linked Index (`CS 01`–`CS 26`)](../docs/INDEX.md#case-study-matrix) · [Traceability Map](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Engagement Templates:** [5-Day Remote AI Eval Audit Overview](../site/audit.html) · [1-Page Mutual SOW Configurator](../site/audit-sow.html) · [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html) · [2-Week On-Site SOW Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
