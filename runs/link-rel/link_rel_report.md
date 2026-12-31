# check-link-rel.md

schema: l3-portfolio/check-link-rel/v1

files_scanned: 27
links_total: 41
target_blank_total: 13
missing_rel: 3
missing_noopener: 1
missing_referrer: 3
links_in_comments: 3

## Findings

- `ops/qa/link_rel_fixture/bad.html:5` **missing-rel**: target=_blank with no rel (href=https://no-rel.example)
- `ops/qa/link_rel_fixture/bad.html:6` **missing-referrer**: rel lacks noreferrer (href=https://only-noopener.example, rel="noopener")
- `ops/qa/link_rel_fixture/bad.html:7` **missing-noopener**: rel lacks noopener (href=https://only-noreferrer.example, rel="noreferrer")
- `ops/qa/link_rel_fixture/bad.html:10` **missing-rel**: target=_blank with no rel (href=https://upper.example)
- `ops/qa/link_rel_fixture/bad.html:11` **missing-referrer**: rel lacks noreferrer (href=https://single.example, rel="NOOPENER external")
- `ops/qa/link_rel_fixture/bad.html:12` **missing-referrer**: rel lacks noreferrer (href=https://three.example, rel="noopener")
- `ops/qa/link_rel_fixture/bad.html:12` **missing-rel**: target=_blank with no rel (href=https://two.example)

## Per-file totals

- `ops/qa/link_rel_fixture/bad.html`: links=9 blank=8 missing_rel=3 missing_noopener=1 missing_referrer=3
- `ops/qa/link_rel_fixture/good.html`: links=7 blank=5 missing_rel=0 missing_noopener=0 missing_referrer=0
