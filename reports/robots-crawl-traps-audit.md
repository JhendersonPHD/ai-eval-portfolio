# robots.txt crawl-trap & sitemap audit — 3 file(s)

_Schema: l3-portfolio/robots-crawl-traps/v1_

## Documents

| File | Groups | Rules | Sitemaps | Site-wide block |
|------|-------:|------:|---------:|:---------------:|
| clean.txt | 2 | 3 | 1 | no |
| missing_sitemap.txt | 1 | 1 | 0 | no |
| trap.txt | 1 | 3 | 4 | yes |

## Findings

| File | Line | Law | Kind | Detail |
|------|-----:|-----|------|--------|
| missing_sitemap.txt | 0 | T5 | sitemap_missing | no Sitemap: directive: crawlers must guess or read the sitemap from elsewhere |
| trap.txt | 9 | T1 | site_wide_disallow | Disallow: / for User-agent: * blocks the whole site; blocked URLs can still be indexed without being crawled, so snippets break too |
| trap.txt | 15 | T2 | sitemap_blocked | Sitemap: https://example.com/private/sitemap.xml is declared while path '/private/sitemap.xml' is disallowed for User-agent: *: the file forbids the fetch it advertises |
| trap.txt | 17 | T3 | sitemap_not_absolute | Sitemap: /relative/sitemap.xml is not a fully qualified URL; the spec requires protocol and host |
| trap.txt | 19 | T4 | sitemap_not_https | Sitemap: http://example.com/sitemap.xml uses scheme 'http', not https |
| trap.txt | 21 | T4 | sitemap_not_https | Sitemap: http://example.com/sitemap.xml uses scheme 'http', not https |
| trap.txt | 21 | T6 | sitemap_duplicate | Sitemap: http://example.com/sitemap.xml already declared on line 19 |
| trap.txt | 5 | T7 | rule_outside_group | disallow: /orphan/ appears before any User-agent line, so it is in no group and is silently ignored |

## Advisories

_None._

_Total: 8 finding(s), 0 advisory(ies)._
