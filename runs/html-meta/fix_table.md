# HTML meta & OpenGraph audit — `ops/qa/meta_og_fixture`

4 page(s); 20 slot check(s); 14 finding(s).

Summary: canonical_blank x1, canonical_duplicate x1, canonical_missing x1, meta_description_duplicate x1, meta_description_too_long x1, og_description_duplicate x1, og_description_missing x1, og_description_too_long x1, og_title_duplicate x1, og_title_missing x1, og_title_too_long x1, title_blank x1, title_duplicate x1, title_too_long x1

| Pri | Page | Line | Kind | Found | Fix |
|-----|------|------|------|-------|-----|
| P1 | bad.html | 0 | og_description_missing | og_description=- | <meta property="og:description" content="..."> |
| P1 | bad.html | 0 | og_title_missing | og_title=- | <meta property="og:title" content="..."> |
| P1 | bad.html | 5 | title_blank | title=(blank) | give <title> non-blank text |
| P1 | bad.html | 7 | canonical_blank | canonical=(blank) | give the canonical link a non-blank href |
| P1 | long.html | 0 | canonical_missing | canonical=- | <link rel="canonical" href="..."> the page URL |
| P2 | long.html | 5 | title_too_long | title=88 chars: This title is deliberately longer than the sixty character limit so the length law fires | shorten <title> to <= 60 characters |
| P2 | long.html | 6 | meta_description_too_long | meta_description=172 chars: This meta description is deliberately longer than the one-hundred-sixty character limit so the le... | shorten the meta description to <= 160 characters |
| P2 | long.html | 7 | og_title_too_long | og_title=71 chars: This og title is deliberately longer than the sixty character limit law | shorten og:title to <= 60 characters |
| P2 | long.html | 8 | og_description_too_long | og_description=190 chars: This og description is deliberately longer than the one-hundred-sixty character limit so the law ... | shorten og:description to <= 160 characters |
| P3 | dup.html | 6 | title_duplicate | title x2 lines 5,6 | keep ONE <title> per page (first occurrence wins) |
| P3 | dup.html | 8 | meta_description_duplicate | meta_description x2 lines 7,8 | keep ONE description meta per page |
| P3 | dup.html | 10 | canonical_duplicate | canonical x2 lines 9,10 | keep ONE rel=canonical link per page |
| P3 | dup.html | 12 | og_title_duplicate | og_title x2 lines 11,12 | keep ONE og:title meta per page |
| P3 | dup.html | 14 | og_description_duplicate | og_description x2 lines 13,14 | keep ONE og:description meta per page |
