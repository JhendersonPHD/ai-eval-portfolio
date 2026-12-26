# OG:image per-asset declaration parity (W204)

Schema `l3-portfolio/og-image-asset-parity/v1` · read-only, stdlib, deterministic, strictly SFW. Per-asset grouping + declared-MIME truth; pixel floors, ratio bands, bytes and per-page hint-vs-reality stay with their owners (G1-G9, H1-H4, A1-A8/B1, W326 E1 — docstring carve-out).

## Summary

| metric | value |
|---|---|
| pages scanned | 142 |
| og:image instances | 142 |
| distinct local assets | 97 |
| assets reused by >=2 pages | 9 |
| instances external | 0 |
| instances missing locally | 0 |
| declared og:image:type total | 70 |
| declared w+h pairs total | 70 |
| assets with decoded dims | 97 |
| assets magic-sniffed | 70 |
| findings (errors) | 0 |
| advisories | 0 |

## Findings

None. Every declared og:image:type matches the asset's magic bytes; no shared asset carries disagreeing or split declarations.

## Reused assets (>=2 pages)

| asset | pages | pair declarations | type declarations |
|---|---|---|---|
| `media/reel-poster.webp` | 36 | -; none x36 | -; none x36 |
| `media/videos/adversarial-guardrail-rag-eval-30s.webp` | 2 | -; none x2 | -; none x2 |
| `media/videos/adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.webp` | 2 | -; none x2 | -; none x2 |
| `media/videos/eval-benchmark-reproducibility-30s.webp` | 2 | -; none x2 | -; none x2 |
| `media/videos/eval-monitor-studio-30s.webp` | 3 | -; none x3 | -; none x3 |
| `media/videos/jepa-world-model-latent-prediction-eval-30s.webp` | 2 | -; none x2 | -; none x2 |
| `media/videos/otel-genai-trace-silent-zombie-30s.webp` | 3 | -; none x3 | -; none x3 |
| `media/videos/rdna4-moe-speculative-inference-failover-30s.webp` | 2 | -; none x2 | -; none x2 |
| `media/videos/zero-flicker-viseme-motion-graph-avatar-30s.webp` | 2 | -; none x2 | -; none x2 |

Owner cross-refs: pixels-vs-FB-floors `check_og_image_dims.py` (W405 G1-G9); pixels-vs-1200x630 `open_graph_image_dims_cli.py` (H1-H4); bytes/format-vs-card-type `check_social_card_image_assets.py` (W249 A1-A8/B1); per-page hint-vs-reality `social_card_declaration_integrity_cli.py` (W326 E1); instance inventory `og_image_dimension_report_cli.py` (W185).
