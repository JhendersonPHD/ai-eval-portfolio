# visual asset suite

Schema `l3-portfolio/visual-asset-suite/v1` · v1.0.0 · members: `srcset-width`, `anchor-rel`, `icon-manifest` · combined rc **0** (PASS)
- errors: **0** | advisories: **282** | findings: 282

| member | rc | verdict | errors | advisories | census |
|---|---:|---|---:|---:|---|
| srcset-width | 0 | PASS | 0 | 43 | `img_no_srcset`×43 |
| anchor-rel | 0 | PASS | 0 | 214 | `referrer_exposed`×214 |
| icon-manifest | 0 | PASS | 0 | 25 | `icon_set_mismatch`×23 `no_apple_touch_icon`×1 `no_manifest_link`×1 |

- **srcset-width**: 43 findings (0 error, 43 advisory) over candidates=0 html_files=89 srcset_tags=0
- **anchor-rel**: 214 findings (0 error, 214 advisory) over blank_links=214 pages=89 safe_blank_links=214
- **icon-manifest**: 25 findings (0 error, 25 advisory) over apple_pages=0 favicons=0 icon_manifest_pairs=[] manifest_pages=0 pages=89 root_favicon_ico=False

member-output fingerprint: `c8fdeaccea97d217`
