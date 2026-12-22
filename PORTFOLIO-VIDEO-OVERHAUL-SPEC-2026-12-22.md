# Portfolio Video & Deep-Dive Overhaul Spec — `jonathonhendersonphd.com`

**Date:** `2026-12-22` · **Owner Directive:** `2026-12-22T08:25Z` · **Assigned Lanes:** `mm4_ci_portfolio` (lead) + `ft5_l3_jobhunt_outreach_packs` (explainer batch + QA)
**Hard Boundary:** Strict L2/L3 air-gap — zero private/unrelated brand content anywhere inside `l3-portfolio/`. Local commits + offline verification only (`0` unapproved pushes during worker waves; follow existing standing portfolio checks).

---

## Objective

Upgrade **`jonathonhendersonphd.com`** so **every visitor gets immediate, visually compelling 30-second video explanations before opening any deep dive**, and fix the **90-second intro showcase video** so it leads with Jonathon on-camera only in the opening intro frames rather than talking-head footage throughout.

---

## Directive A — Refactor the 90-Second Intro Showcase Video

**Target Asset:** `site/media/PORTFOLIO-INTRO-VIDEO-2026-12-10.mp4` (`1920×1080`, H.264 `yuv420p`, `24fps`, `+faststart`, AAC audio, current duration `96.71s`)

### Required Changes
1. **Archive the untouched original** outside the web payload at `media/archive/PORTFOLIO-INTRO-VIDEO-2026-12-10.orig.mp4` (do not delete or overwrite the source master before verifying the rebuild; keep `site/media/` lean and web-optimized `<= 10 MB`).
2. **Keep Jonathon on-camera ONLY in the opening intro frames (`0.0s – ~6.5s`):**
   - Preserve the full synced voiceover narration track (`aac`) across the entire `~96.7s` runtime so audio continuity stays seamless.
   - Smooth crossfade (`~0.5s`) out of the opening presenter frames into **high-craft animated visual chapters (`~6.5s – 96.7s`)** with zero remaining full-screen talking-head loop.
3. **Visual Chapter Plan (`6.5s – 96.7s` — convincing, measurable proof):**
   - **Chapter 1 (`6.5s–22s`):** PhD rigor, federal/state grant compliance grounding, and the **36-study AI Evaluation ecosystem** overview (`0` client API keys, `14/14` reproducible harnesses).
   - **Chapter 2 (`22s–42s`):** Kinetic chart walkthrough built from real rendered artifacts in `site/media/charts/*` (JEPA vs LLM, adversarial guardrail precision/recall, MoE/KV SLO tradeoffs, coding RL verifiable rewards).
   - **Chapter 3 (`42s–64s`):** Hero production metrics with crisp animated bars & comparisons: **CS 16 Computer-Use Grounding (`44.2% → 98.3%`)**, **CS 24 Voice TTFA (`19.5×` faster)**, **Prompt-Injection Recall (`100%`)**, and **WCAG A11y (`184 → 0` defects)**.
   - **Chapter 4 (`64s–84s`):** Multi-theme `eval-monitor-studio.html` visual tour, real offline CLI/pytest harness receipts, and reproducible trace audit preview.
   - **Chapter 5 (`84s–96.7s`):** Clean closing CTA card — `Jonathon Henderson, Ph.D.` · `jonathonhendersonphd.com` · *"Open any project below for a 30s visual explainer & full deep dive."*
4. **Build Script & Tests:**
   - Implement deterministic builder `scripts/rebuild_intro_showcase_video.py` (Python + FFmpeg + Pillow/Playwright frame rendering — strictly clean futuristic obsidian/amber/emerald/cyan visual design matching `hero-project-overview-30s.mp4`).
   - Refresh `site/media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.webp` and `.jpg` with a crisp frame representing the upgraded intro.
   - Add pytest verification (`tests/` or `scripts/test_rebuild_intro_showcase_video.py`): checks duration (`>= 85s` and within `±2s` of source audio), `1920×1080`, `yuv420p`, `+faststart`, WebP poster exists, audio stream present, size `<= 12 MB`, and `site/index.html` / `VideoObject` JSON-LD match.

---

## Directive B — 30-Second Visual Explanations + Click-to-Open Deep Dive for ALL Projects & Case Studies

**Pattern (match the existing front-page explainers `hero-project-overview-30s.mp4` and `cs16-cua-grounding-30s.mp4`):**
- Pipeline: extend **`scripts/generate_project_overview_videos.py`** (`1280×720`, `30.0s`, H.264 `yuv420p`, `+faststart`, WebP poster, target `< 1.2 MB` each under `site/media/videos/<slug>-30s.mp4` + `.webp`).
- Update `site/media/videos/manifest.json` with every rendered slug, title, duration, file size, poster path, and linked deep-dive route.
- **UX rule on `site/index.html`:** Every **project card** and every **case-study card** gets:
  1. Embedded 30-second visual explanation `<video poster="media/videos/<slug>-30s.webp" preload="none" controls playsinline width="1280" height="720">` (zero auto-load bandwidth tax via `preload="none"` + WebP poster!).
  2. Clear **"Open Deep Dive →"** link/button going directly to the full technical page / interactive demo.
- **UX rule on every individual page (`site/case-studies/*.html` & standalone project pages):** Embed its matching 30-second visual explanation video near the top above the deep-dive technical sections (using `../media/videos/<slug>-30s.mp4` for `case-studies/*.html`).

### Complete Coverage Inventory

#### Batch 1 — All 6 Dedicated Case Studies (`mm4_ci_portfolio`)
1. `qwen4-3toad-mtp-cache-agent914` → `site/case-studies/qwen4-3toad-mtp-cache-agent914.html`
2. `rdna4-moe-speculative-inference-failover` → `site/case-studies/rdna4-moe-speculative-inference-failover.html`
3. `realtime-multimodal-agent-chat-and-fleet-orchestration` → `site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html`
4. `streaming-voice-vision-taint-a11y-verification` → `site/case-studies/streaming-voice-vision-taint-a11y-verification.html`
5. `unified-kv-vulkan-inference-recovery` → `site/case-studies/unified-kv-vulkan-inference-recovery.html`
6. `zero-flicker-viseme-motion-graph-avatar` → `site/case-studies/zero-flicker-viseme-motion-graph-avatar.html`

#### Batch 2 — Flagship Standalone Projects (`mm4_ci_portfolio`)
7. `eval-monitor-studio` → `site/eval-monitor-studio.html`
8. `jepa-world-model-latent-prediction-eval` → `site/jepa-world-model-latent-prediction-eval.html`
9. `jepa-vs-llm-eval-translation-matrix` → `site/jepa-vs-llm-eval-translation-matrix.html`
10. `adversarial-guardrail-rag-eval` → `site/adversarial-guardrail-rag-eval.html`
11. `coding-rl-verifiable-rewards-eval` → `site/coding-rl-verifiable-rewards-eval.html`
12. `safety-eval-pipeline` → `site/safety-eval-pipeline.html`

#### Batch 3 — Remaining Standalone Studies & Projects (`ft5_l3_jobhunt_outreach_packs`)
13. `eval-benchmark-reproducibility` → `site/eval-benchmark-reproducibility.html`
14. `eval-pipeline-production` → `site/eval-pipeline-production.html`
15. `lora-eval-on-domain-corpus` → `site/lora-eval-on-domain-corpus.html`
16. `test-time-compute-memory-eval` → `site/test-time-compute-memory-eval.html`
17. `test-time-compute-verifier-eval` → `site/test-time-compute-verifier-eval.html`
18. `adversarial-prompt-multimodal-injection-guardrail-precision-recall` → `site/adversarial-prompt-multimodal-injection-guardrail-precision-recall.html` *(plus any remaining project/study card discovered in `site/index.html` without a 30s explainer video!)*

---

## Acceptance & Verification Gates (Required Per Wave)
- **Media quality:** Every video verified via `ffprobe` (`h264`, `yuv420p`, `faststart` moov atom, expected resolution & duration). Visually spot-check extracted frames with PIL/contact sheet or Playwright screenshot.
- **No broken assets:** `site/media/videos/manifest.json` matches every `<video>` and `poster` on disk; zero 404s.
- **Playwright desktop (`1280×720`) + mobile (`375×812`) audit:** `0` console errors, `0` failed requests, `0` horizontal overflow, clean grid rhythm, cards align cleanly.
- **Existing tests stay green:** Run relevant `pytest` suites under `l3-portfolio/` and `ai-eval-portfolio/` (zero weakened or deleted assertions; update `VideoObject` JSON-LD / video-count pins honestly when new explainers land).
- **L2/L3 air-gap & secret gate:** Run `precommit_secret_gate.py --files <changed>` before committing locally.
