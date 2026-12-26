# Picture source fallback-order report

- schema: `l3-portfolio/picture-source-fallback/v1` v1.0.0
- root: `site` · 137 HTML files
- <picture>: **0** · <source>: **0** · fallback <img>: **0**
- ordered <picture> rate: **100.0%**
- verdict: CLEAN (strict: 0 advisories)

## Format ladder (rank = served-first preference)

| rank | subtype |
|---|---|
| 0 | `avif` |
| 1 | `jxl` |
| 2 | `webp` |
| 3 | `heic` |
| 〃 | `heif` |
| 9 | `apng` |
| 〃 | `bmp` |
| 〃 | `gif` |
| 〃 | `jpeg` |
| 〃 | `jpg` |
| 〃 | `png` |
| 〃 | `svg+xml` |
| 〃 | `tiff` |

## Laws

- **A1** `img_missing_alt` — 0
- **A2** `source_type_unranked` — 0
- **O1** `modern_source_ladder_inverted` — 0
- **O2** `generic_source_precedes_modern` — 0
- **O3** `img_fallback_not_last` — 0
- **O4** `img_missing_explicit_dimensions` — 0
- **O5** `source_without_resource` — 0

No findings: every <picture> orders its formats modern-first with a fully-declared fallback <img>.

