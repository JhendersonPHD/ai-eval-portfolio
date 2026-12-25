# W178 — og:image dimension report (SFW)

Scope: every `*.html` page under `ai-eval-portfolio/site` (126 files; `page.html`
is a stylesheet-only scratch page, so **125 card pages**). Read-only, offline,
strictly SFW. Check: `test_wave178_og_image_dimensions.py` (64 passed, 66
skipped-as-documented).

Spec basis (live-cited 2026-12-26): Meta sharing docs — declare
`og:image:width`/`og:image:height` so the crawler renders the card without
downloading it first
(https://developers.facebook.com/documentation/sharing/webmasters/images/);
1200x630 / 1.91:1 is the recommended card size
(https://og-image.org/learn/og-image-size).

## Summary

| Metric | Value |
|---|---|
| Card pages | 125 |
| Pages with `og:image` | 125 (E1: 0 missing) |
| Distinct card assets | 82 |
| og:image files missing under `site/` | 0 |
| On-spec 1200x630 PNG pages | 59 |
| Off-spec 16:9 WEBP pages (1280x720 / 1280x704) | 66 |
| Declared dimensions ≠ real pixels (E2) | 0 |
| Declared type ≠ real format (E3) | 0 |
| Pages missing `og:image:width`/`:height` (E4 class) | 66 (all WEBP posters) |
| Pages with `og:image:alt` | 65 / 125 |

## Findings

1. **E1–E3 clean.** Every card page declares an `og:image` that resolves to a
   real local file, and every declared width/height/type matches the file
   (59 pages declare 1200/630/`image/png`, 0 mismatches).
2. **E4 on the 66 WEBP poster pages.** `media/reel-poster.webp`, the
   `media/videos/*-30s.webp` posters and two hook cards are 1280x720 (one
   1280x704) with no `og:image:width`/`:height`/`:type`. Crawlers must fetch
   them to lay out the card; adding the three tags is a one-line edit per page
   but touches `site/` — gated as an owner/next-wave item, not done here.
3. **A2 off-spec aspect.** Those same assets are 16:9 (1.778) and one 1.818,
   versus the 1.91:1 card spec; feeds crop them. Not a test failure: the
   advisory test skips them and documents the census.
4. **A1 alt coverage.** All 59 on-spec cards carry `og:image:alt`; 6 of the 66
   WEBP pages do. 60 pages (all WEBP posters) have no alt.

## Per-asset listing

| Asset (under `site/`) | Real size | Format | Bytes | Declared w x h | Declared type | Pages | Pages with alt |
|---|---|---|---|---|---|---|---|
| `media/hooks/cua-ruler-bench-hook-12s.webp` | 1280x720 | WEBP | 35 KB | — | — | 1 | 1/1 |
| `media/hooks/h3-video-eval-hook-12s.webp` | 1280x720 | WEBP | 45 KB | — | — | 1 | 1/1 |
| `media/reel-poster.webp` | 1280x720 | WEBP | 31 KB | — | — | 36 | 0/36 |
| `media/social/agent_zombie_trace_looping_corridor_hook.webp` | 1280x704 | WEBP | 10 KB | — | — | 1 | 0/1 |
| `media/social/og/a11y-landmark-motion-lab.png` | 1200x630 | PNG | 72 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/agent-safety-lab.png` | 1200x630 | PNG | 122 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/agent-trajectory-lab.png` | 1200x630 | PNG | 55 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/architecture-map.png` | 1200x630 | PNG | 91 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/asset-budget-citation-lab.png` | 1200x630 | PNG | 86 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/benchmark-playgrounds.png` | 1200x630 | PNG | 79 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/benchmark-promptdiff-telemetry-lab.png` | 1200x630 | PNG | 74 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/benchmark-repro-oss-lab.png` | 1200x630 | PNG | 59 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/calibration-pareto-lab.png` | 1200x630 | PNG | 63 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/calibration-pareto-safety-eval-lab.png` | 1200x630 | PNG | 67 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/canonical-csp-keyboard-lab.png` | 1200x630 | PNG | 66 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/case-study-readability-lab.png` | 1200x630 | PNG | 66 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/case-study-taxonomy-lab.png` | 1200x630 | PNG | 117 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/casestudy-jsonld-atom-syndication-lab.png` | 1200x630 | PNG | 68 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/cli-mobile-telemetry-lab.png` | 1200x630 | PNG | 68 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/client-kit.png` | 1200x630 | PNG | 94 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/crawl-canonical-jsonld-lab.png` | 1200x630 | PNG | 87 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/cua-dpr-sticky-explorer.png` | 1200x630 | PNG | 90 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/cua-grounding-lab.png` | 1200x630 | PNG | 89 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/cwv-csp-print-hygiene-lab.png` | 1200x630 | PNG | 67 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/eval-reliability-lab.png` | 1200x630 | PNG | 77 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/eval-schema-transcript-lab.png` | 1200x630 | PNG | 66 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/grounding-overlay-lab.png` | 1200x630 | PNG | 78 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/h3-seam-lipsync-explorer.png` | 1200x630 | PNG | 87 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/hallucination-frontier-lab.png` | 1200x630 | PNG | 52 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/index.png` | 1200x630 | PNG | 87 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/inference-economics-lab.png` | 1200x630 | PNG | 66 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/jepa-collapse-curve-demo.png` | 1200x630 | PNG | 85 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/jsonld-sitemap-readability-lab.png` | 1200x630 | PNG | 53 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/jsonld-social-schema-lab.png` | 1200x630 | PNG | 98 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/judge-drift-lab.png` | 1200x630 | PNG | 70 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/judge-drift-rubric-tiebreak-explorer.png` | 1200x630 | PNG | 84 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/kappa-calculator.png` | 1200x630 | PNG | 85 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/kv-slo-cliff-explorer.png` | 1200x630 | PNG | 80 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/kv-slo-envelope-demo.png` | 1200x630 | PNG | 79 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/mcp-firewall-scan-walkthrough.png` | 1200x630 | PNG | 322 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/media-font-budget-lab.png` | 1200x630 | PNG | 70 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/media-video-qa-lab.png` | 1200x630 | PNG | 68 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/mobile-cls-weight-a11y-lab.png` | 1200x630 | PNG | 75 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/og-cue-sheet-js-budget-lab.png` | 1200x630 | PNG | 70 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/oss-tools-hub.png` | 1200x630 | PNG | 324 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/print-checklist.png` | 1200x630 | PNG | 83 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/print-viewport-iframe-nav-a11y-lab.png` | 1200x630 | PNG | 73 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/rag-fuzz-multiturn-demo.png` | 1200x630 | PNG | 88 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/rag-fuzz-payload-matrix-explorer.png` | 1200x630 | PNG | 82 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/rag-grounding-lab.png` | 1200x630 | PNG | 172 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/release-gate-sim.png` | 1200x630 | PNG | 82 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/responsive-srcset-fieldset-lab.png` | 1200x630 | PNG | 63 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/security-redaction-lab.png` | 1200x630 | PNG | 85 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/semantic-html-csp-lab.png` | 1200x630 | PNG | 74 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/seo-route-budget-observatory.png` | 1200x630 | PNG | 81 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/static-site-observatory.png` | 1200x630 | PNG | 70 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/svg-css-print-a11y-lab.png` | 1200x630 | PNG | 69 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/svg-picture-zindex-a11y-lab.png` | 1200x630 | PNG | 70 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/video-og-link-aspect-lab.png` | 1200x630 | PNG | 57 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/videos.png` | 1200x630 | PNG | 95 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/visual-qa-viewport-lab.png` | 1200x630 | PNG | 58 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/web-governance-eval-lab.png` | 1200x630 | PNG | 58 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/social/og/ztb-flame.png` | 1200x630 | PNG | 84 KB | 1200x630 | image/png | 1 | 1/1 |
| `media/videos/adversarial-guardrail-rag-eval-30s.webp` | 1280x720 | WEBP | 42 KB | — | — | 2 | 0/2 |
| `media/videos/adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.webp` | 1280x720 | WEBP | 36 KB | — | — | 2 | 0/2 |
| `media/videos/coding-rl-verifiable-rewards-eval-30s.webp` | 1280x720 | WEBP | 42 KB | — | — | 1 | 0/1 |
| `media/videos/cs16-cua-grounding-30s.webp` | 1280x720 | WEBP | 34 KB | — | — | 1 | 0/1 |
| `media/videos/eval-benchmark-reproducibility-30s.webp` | 1280x720 | WEBP | 32 KB | — | — | 2 | 0/2 |
| `media/videos/eval-monitor-studio-30s.webp` | 1280x720 | WEBP | 40 KB | — | — | 3 | 2/3 |
| `media/videos/eval-pipeline-production-30s.webp` | 1280x720 | WEBP | 34 KB | — | — | 1 | 0/1 |
| `media/videos/hero-project-overview-30s.webp` | 1280x720 | WEBP | 30 KB | — | — | 1 | 0/1 |
| `media/videos/jepa-vs-llm-eval-translation-matrix-30s.webp` | 1280x720 | WEBP | 42 KB | — | — | 1 | 0/1 |
| `media/videos/jepa-world-model-latent-prediction-eval-30s.webp` | 1280x720 | WEBP | 35 KB | — | — | 2 | 1/2 |
| `media/videos/lora-eval-on-domain-corpus-30s.webp` | 1280x720 | WEBP | 32 KB | — | — | 1 | 0/1 |
| `media/videos/meta-mcp-tool-discovery-firewall-30s.webp` | 1280x720 | WEBP | 50 KB | — | — | 1 | 0/1 |
| `media/videos/multi-agent-falsification-gates-30s.webp` | 1280x720 | WEBP | 50 KB | — | — | 1 | 0/1 |
| `media/videos/otel-genai-trace-silent-zombie-30s.webp` | 1280x720 | WEBP | 45 KB | — | — | 3 | 1/3 |
| `media/videos/rdna4-moe-speculative-inference-failover-30s.webp` | 1280x720 | WEBP | 34 KB | — | — | 1 | 0/1 |
| `media/videos/safety-eval-pipeline-30s.webp` | 1280x720 | WEBP | 42 KB | — | — | 1 | 0/1 |
| `media/videos/test-time-compute-memory-eval-30s.webp` | 1280x720 | WEBP | 31 KB | — | — | 1 | 0/1 |
| `media/videos/test-time-compute-verifier-eval-30s.webp` | 1280x720 | WEBP | 32 KB | — | — | 1 | 0/1 |
| `media/videos/zero-flicker-viseme-motion-graph-avatar-30s.webp` | 1280x720 | WEBP | 24 KB | — | — | 1 | 0/1 |

## Reproduce

```
cd l3-portfolio/ai-eval-portfolio
python3 -m pytest test_wave178_og_image_dimensions.py -q
```
