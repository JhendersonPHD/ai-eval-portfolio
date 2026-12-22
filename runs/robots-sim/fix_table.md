# Robots.txt crawlability simulation

robots: 4 file(s) | user-agent: * | URLs: 16 per file

## ops/qa/robots_fixture/open.txt

group(s): 1 | sitemap(s): 1 | URLs: 16 (allowed 16 / blocked 0 / fallback 0)

| Verdict | URL | Matched rule | Group | Rule line |
|---|---|---|---|---|
| ALLOWED | / | Allow: / | * | 3 |
| ALLOWED | /admin | Allow: / | * | 3 |
| ALLOWED | /admin/x | Allow: / | * | 3 |
| ALLOWED | /admin/public | Allow: / | * | 3 |
| ALLOWED | /admin/public/x | Allow: / | * | 3 |
| ALLOWED | /admin/public?draft=1 | Allow: / | * | 3 |
| ALLOWED | /admin/other#frag | Allow: / | * | 3 |
| ALLOWED | /private | Allow: / | * | 3 |
| ALLOWED | /private/x | Allow: / | * | 3 |
| ALLOWED | /x | Allow: / | * | 3 |
| ALLOWED | /a | Allow: / | * | 3 |
| ALLOWED | /a/b | Allow: / | * | 3 |
| ALLOWED | /a/b/c | Allow: / | * | 3 |
| ALLOWED | /tie | Allow: / | * | 3 |
| ALLOWED | /deep/one | Allow: / | * | 3 |
| ALLOWED | /deep/two/x | Allow: / | * | 3 |

### Sitemaps declared

- https://example.com/sitemap.xml (line 4)

## ops/qa/robots_fixture/blocked.txt

group(s): 2 | sitemap(s): 2 | URLs: 16 (allowed 12 / blocked 4 / fallback 0)

| Verdict | URL | Matched rule | Group | Rule line |
|---|---|---|---|---|
| ALLOWED | / | (no matching rule) | * | 0 |
| BLOCKED | /admin | Disallow: /admin | * | 2 |
| BLOCKED | /admin/x | Disallow: /admin | * | 2 |
| ALLOWED | /admin/public | Allow: /admin/public | * | 4 |
| ALLOWED | /admin/public/x | Allow: /admin/public | * | 4 |
| ALLOWED | /admin/public?draft=1 | Allow: /admin/public | * | 4 |
| BLOCKED | /admin/other#frag | Disallow: /admin | * | 2 |
| BLOCKED | /private | Disallow: /private$ | * | 3 |
| ALLOWED | /private/x | (no matching rule) | * | 0 |
| ALLOWED | /x | (no matching rule) | * | 0 |
| ALLOWED | /a | (no matching rule) | * | 0 |
| ALLOWED | /a/b | (no matching rule) | * | 0 |
| ALLOWED | /a/b/c | (no matching rule) | * | 0 |
| ALLOWED | /tie | (no matching rule) | * | 0 |
| ALLOWED | /deep/one | (no matching rule) | * | 0 |
| ALLOWED | /deep/two/x | (no matching rule) | * | 0 |

### Sitemaps declared

- https://example.com/sitemap.xml (line 7)
- https://example.com/sitemap.xml (line 8)

## ops/qa/robots_fixture/mixed.txt

group(s): 4 | sitemap(s): 0 | URLs: 16 (allowed 15 / blocked 1 / fallback 0)

| Verdict | URL | Matched rule | Group | Rule line |
|---|---|---|---|---|
| ALLOWED | / | (no matching rule) | * | 0 |
| ALLOWED | /admin | (no matching rule) | * | 0 |
| ALLOWED | /admin/x | (no matching rule) | * | 0 |
| ALLOWED | /admin/public | (no matching rule) | * | 0 |
| ALLOWED | /admin/public/x | (no matching rule) | * | 0 |
| ALLOWED | /admin/public?draft=1 | (no matching rule) | * | 0 |
| ALLOWED | /admin/other#frag | (no matching rule) | * | 0 |
| ALLOWED | /private | (no matching rule) | * | 0 |
| ALLOWED | /private/x | (no matching rule) | * | 0 |
| BLOCKED | /x | Disallow: /x | * | 12 |
| ALLOWED | /a | (no matching rule) | * | 0 |
| ALLOWED | /a/b | (no matching rule) | * | 0 |
| ALLOWED | /a/b/c | (no matching rule) | * | 0 |
| ALLOWED | /tie | (no matching rule) | * | 0 |
| ALLOWED | /deep/one | (no matching rule) | * | 0 |
| ALLOWED | /deep/two/x | (no matching rule) | * | 0 |

## ops/qa/robots_fixture/malformed.txt

group(s): 1 | sitemap(s): 0 | URLs: 16 (allowed 16 / blocked 0 / fallback 0)

| Verdict | URL | Matched rule | Group | Rule line |
|---|---|---|---|---|
| ALLOWED | / | (no matching rule) | * | 0 |
| ALLOWED | /admin | (no matching rule) | * | 0 |
| ALLOWED | /admin/x | (no matching rule) | * | 0 |
| ALLOWED | /admin/public | (no matching rule) | * | 0 |
| ALLOWED | /admin/public/x | (no matching rule) | * | 0 |
| ALLOWED | /admin/public?draft=1 | (no matching rule) | * | 0 |
| ALLOWED | /admin/other#frag | (no matching rule) | * | 0 |
| ALLOWED | /private | (no matching rule) | * | 0 |
| ALLOWED | /private/x | (no matching rule) | * | 0 |
| ALLOWED | /x | (no matching rule) | * | 0 |
| ALLOWED | /a | (no matching rule) | * | 0 |
| ALLOWED | /a/b | (no matching rule) | * | 0 |
| ALLOWED | /a/b/c | (no matching rule) | * | 0 |
| ALLOWED | /tie | (no matching rule) | * | 0 |
| ALLOWED | /deep/one | (no matching rule) | * | 0 |
| ALLOWED | /deep/two/x | (no matching rule) | * | 0 |

## Findings (4)

| Priority | Kind | File | Line | Found |
|---|---|---|---|---|
| P1 | malformed_line | ops/qa/robots_fixture/malformed.txt | 2 | This is not a field line |
| P1 | malformed_line | ops/qa/robots_fixture/malformed.txt | 8 | Disallow |
| P2 | duplicate_sitemap | ops/qa/robots_fixture/blocked.txt | 8 | https://example.com/sitemap.xml |
| P2 | unknown_field | ops/qa/robots_fixture/malformed.txt | 7 | bogus-field |

robots: 4 file(s); URL evaluations: 64; allowed: 59; blocked: 5; fallback: 0; findings: 4 (P1 2 / P2 2).
