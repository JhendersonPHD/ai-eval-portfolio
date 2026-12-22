# CSS contrast audit — `ops/qa/css_contrast_fixture`

2 page(s), 12 token(s), 10 finding(s) — WCAG 2.1 AA/AAA, full-precision thresholds, ratios shown rounded to 2 decimals.

Summary by kind: contrast_aa_fail=2, contrast_aa_large_fail=1, contrast_aaa_fail=2, contrast_aaa_large_fail=1, contrast_large_text_only=1, exempt_still_passing=1, token_unreadable=2

| Pri | Page | Line | Kind | Token | Found | Fix |
|-----|------|------|------|-------|-------|-----|
| 1 | bad.json | 1 | contrast_aa_fail | body-text | fg=#777777 bg=#ffffff ratio=4.48:1 large=no exempt=no | darken/lighten fg or bg until AA passes [needs >= 4.50:1, delta 0.02] |
| 1 | bad.json | 1 | contrast_aaa_fail | body-text | fg=#777777 bg=#ffffff ratio=4.48:1 large=no exempt=no | darken/lighten fg or bg until AAA passes [needs >= 7.00:1, delta 2.52] |
| 1 | bad.json | 2 | contrast_aa_fail | muted | fg=#999999 bg=#ffffff ratio=2.85:1 large=no exempt=no | darken/lighten fg or bg until AA passes [needs >= 4.50:1, delta 1.65] |
| 1 | bad.json | 2 | contrast_aaa_fail | muted | fg=#999999 bg=#ffffff ratio=2.85:1 large=no exempt=no | darken/lighten fg or bg until AAA passes [needs >= 7.00:1, delta 4.15] |
| 1 | bad.json | 5 | token_unreadable | faded | fg='#zzzzzz' bg='#ffffff' | fix the hex: #rgb or #rrggbb required [bad hex] |
| 1 | bad.json | 7 | token_unreadable | no-bg | fg='#123456' bg=None | fix the hex: #rgb or #rrggbb required [bad hex] |
| 1 | bad.json | 8 | contrast_aa_large_fail | big-label | fg=#aaaaaa bg=#ffffff ratio=2.32:1 large=yes exempt=no | darken/lighten fg or bg until AA-large passes [needs >= 3.00:1, delta 0.68] |
| 1 | bad.json | 8 | contrast_aaa_large_fail | big-label | fg=#aaaaaa bg=#ffffff ratio=2.32:1 large=yes exempt=no | darken/lighten fg or bg until AAA-large passes [needs >= 4.50:1, delta 2.18] |
| 2 | bad.json | 1 | contrast_large_text_only | body-text | fg=#777777 bg=#ffffff ratio=4.48:1 large=no exempt=no | large-text escape: passes >= 3.00:1 as large text only |
| 3 | bad.json | 6 | exempt_still_passing | ghost | fg=#000000 bg=#ffffff ratio=21.00:1 large=no exempt=yes | exempt yet passes normal AA+AAA - reconsider exemption [passes 21.00:1] |