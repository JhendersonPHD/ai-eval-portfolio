# Sitemap freshness & duplicate-URL check

corpus: 4 file(s), 17 loc entries
canonical prefix: https://example.com (derived)
as-of: 2026-12-15 (derived-max-lastmod)
stale threshold: 90 days (strictly greater)
findings: 9 (P1 7 / P2 2)

| priority | file | line | kind | found | fix |
|---|---|---|---|---|---|
| 1 | bad_dates.xml | 4 | malformed_lastmod | https://example.com/a \| lastmod=not-a-date | rewrite lastmod as W3C YYYY-MM-DD or dateTime |
| 1 | bad_dates.xml | 8 | malformed_lastmod | https://example.com/b \| lastmod=2026-13-01 | rewrite lastmod as W3C YYYY-MM-DD or dateTime |
| 1 | bad_dates.xml | 12 | malformed_lastmod | https://example.com/c \| lastmod= | rewrite lastmod as W3C YYYY-MM-DD or dateTime |
| 1 | bad_prefix.xml | 12 | off_canonical_prefix | http://example.com/b | rewrite the loc under the canonical prefix |
| 1 | bad_prefix.xml | 16 | off_canonical_prefix | https://www.example.com/c | rewrite the loc under the canonical prefix |
| 1 | dup.xml | 12 | duplicate_loc | https://example.com/ (x2, lines 4,12) | remove the repeated entry (keep the first) |
| 1 | dup.xml | 16 | duplicate_loc | https://example.com/about (x2, lines 8,16) | remove the repeated entry (keep the first) |
| 2 | bad_dates.xml | 16 | missing_lastmod | https://example.com/d | add a <lastmod> child (freshness signal) |
| 2 | bad_dates.xml | 19 | stale_lastmod | https://example.com/e lastmod 2026-01-05 (344d old) | refresh the content and bump <lastmod> |
