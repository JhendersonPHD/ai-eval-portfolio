# Sitemap audit

Source: l3-portfolio/ai-eval-portfolio/tools/check_sitemap_example.xml
Schema: l3-portfolio/sitemap-audit/v1

Entries: 6 | Locs: 6 | Lastmods: 5 | hreflang links: 1

## Findings (laws)

- duplicate_url @ L18: duplicate <loc> (first seen line 14): https://jonathonhendersonphd.com/
- lastmod_stale_format @ L27: <lastmod> not W3C Datetime: '2026-12-23 04:00:00'
- non_https_loc @ L22: <loc> not https: http://jonathonhendersonphd.com/about/

## Advisories (rc-neutral)

- entry_without_lastmod @ L29: <url> entry without <lastmod>
- hreflang_alternate_non_https @ L35: alternate href not https: http://jonathonhendersonphd.com/evals/

Verdict: 3 finding(s), 2 advisory(ies) - rc 1
