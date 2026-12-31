# W518 — MM4 case thumbnail spec audit

Schema `l3-portfolio/case-thumb-spec/v1`. Files audited 9 (skipped: 169), card entries 59. Target ratio 16:9, tolerance 1%, same-dir on.

**Errors 12 | advisories 3**.

| law | name | sev | file | entry | detail |
|---|---|---|---|---|---|
| A1 | dims_never_declared | advisory | fixtures/posters/manifest.json | -1 | no entry declares a pixel pair: aspect parity cannot be graded for this file (site-wide convention, not per-entry) |
| K5 | caption_missing | error | fixtures/posters/manifest.json | 0 | card 'ok-card' carries no caption/alt/title key at all: the showcase paints a bare image |
| K5 | caption_missing | error | fixtures/posters/manifest.json | 1 | card 'over-card' carries no caption/alt/title key at all: the showcase paints a bare image |
| K5 | caption_missing | error | fixtures/posters/manifest.json | 2 | card 'aspect-card' carries no caption/alt/title key at all: the showcase paints a bare image |
| K5 | caption_missing | error | fixtures/posters/manifest.json | 3 | card 'stale-card' carries no caption/alt/title key at all: the showcase paints a bare image |
| K5 | caption_missing | error | fixtures/posters/manifest.json | 4 | card 'gone-card' carries no caption/alt/title key at all: the showcase paints a bare image |
| K5 | caption_missing | error | fixtures/posters/manifest.json | 5 | card 'vp8-card' carries no caption/alt/title key at all: the showcase paints a bare image |
| A1 | dims_never_declared | advisory | fixtures/sitemap/manifest.json | -1 | no entry declares a pixel pair: aspect parity cannot be graded for this file (site-wide convention, not per-entry) |
| K5 | caption_missing | error | fixtures/sitemap/manifest.json | 0 | card 'a-clean' carries no caption/alt/title key at all: the showcase paints a bare image |
| K5 | caption_missing | error | fixtures/sitemap/manifest.json | 1 | card 'b-dur' carries no caption/alt/title key at all: the showcase paints a bare image |
| K5 | caption_missing | error | fixtures/sitemap/manifest.json | 2 | card 'c-gone' carries no caption/alt/title key at all: the showcase paints a bare image |
| K5 | caption_missing | error | fixtures/sitemap/manifest.json | 3 | card 'd-empty' carries no caption/alt/title key at all: the showcase paints a bare image |
| K5 | caption_missing | error | fixtures/sitemap/manifest.json | 4 | card 'e-bad' carries no caption/alt/title key at all: the showcase paints a bare image |
| A1 | dims_never_declared | advisory | site/media/videos/manifest.json | -1 | no entry declares a pixel pair: aspect parity cannot be graded for this file (site-wide convention, not per-entry) |
| K1 | aspect_off_target | error | tools/case_study_og_card_example.json | 0 | declared 1200x630 = 1.9048 deviates 7.14% from target ratio 16:9 (tol 1%) — the slot letterboxes or crops |

## Files

| file | entries |
|---|---|
| fixtures/keyframe-bitrate-budget/advisories.json | 2 |
| fixtures/keyframe-bitrate-budget/clean.json | 2 |
| fixtures/keyframe-bitrate-budget/resolution.json | 5 |
| fixtures/posters/manifest.json | 6 |
| fixtures/sitemap/manifest.json | 5 |
| site/media/hooks/hooks.json | 8 |
| site/media/videos/manifest.json | 24 |
| tools/case_study_og_card_example.json | 1 |
| tools/keyframe_bitrate_budget_example.json | 6 |

## Notes

- fixtures/chapter-cue-sheet/clean.json: not card-shaped
- fixtures/chapter-cue-sheet/defects.json: not card-shaped
- fixtures/citation_cov/bad/target.json: not card-shaped
- fixtures/citation_cov/good/target-results.json: not card-shaped
- fixtures/codec-profile/advisories.json: not card-shaped
- fixtures/codec-profile/broken.json: not card-shaped
- fixtures/codec-profile/clean.json: not card-shaped
- fixtures/codec-profile/defects.json: not card-shaped
- fixtures/codec-profile/flat-single-stream.json: not card-shaped
- fixtures/codec-profile/policy.json: not card-shaped
- fixtures/codec-profile/raw-ffprobe.json: not card-shaped
- fixtures/cua_dpr_matrix_session.json: not card-shaped
- fixtures/cua_scroll_sticky_session.json: not card-shaped
- fixtures/dark-contrast-remediation/landing-w74-parity-pairs.json: not card-shaped
- fixtures/design-token-contrast-pairs/landing-pairs.json: not card-shaped
- fixtures/design-token-contrast-pairs/style-pairs.json: not card-shaped
- fixtures/fixture-schema/doc-a-violators.json: not card-shaped
- fixtures/fixture-schema/doc-b-clean.json: not card-shaped
- fixtures/fixture-schema/doc-c-edges.json: not card-shaped
- fixtures/fixture-schema/doc-d-badparse.json: not JSON
- (+149 more skipped)

## Law index

- **K1** `aspect_off_target` — error
- **K2** `dims_unusable` — error
- **K3** `filename_unsafe` — error
- **K4** `path_escape` — error
- **K5** `caption_missing` — error
- **A1** `dims_never_declared` — advisory
- **A2** `filename_uppercase` — advisory
- **A3** `caption_identical_to_slug` — advisory

## Incumbency (delegated, not re-graded)

- hooks.json hard registry/duration/basename law: W230 H1; caption .vtt files: W179 C1-C3; videos-manifest declared aspect V1-V4: W179; poster BYTES: W512; on-disk filename hygiene: et6 check_asset_filenames.

## Grounding

- YouTube thumbnails: 16:9, 1280x720, min width 640: https://www.kapwing.com/resources/youtube-thumbnail-sizes-2025-aspect-ratios-resolution-and-font/
- 16:9 required aspect; other ratios crop/letterbox: https://www.thumbnailcreator.com/specs
- OG card safe size 1200x630 = 1.91:1: https://omegapix.app/blog/og-image-size-guide
- AI-search card spec: 1.91:1 or 16:9, >=1200x630, descriptive alt text: https://geodocs.dev/technical/ai-card-thumbnail-image-spec
- URL unreserved set A-Za-z0-9-._~ never needs encoding: https://datatracker.ietf.org/doc/html/rfc3986#section-2.3
