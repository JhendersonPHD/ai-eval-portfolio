# check-md-anchors.md

schema: l3-portfolio/check-md-anchors/v1

files_scanned: 59
headings_total: 627
internal_links_total: 15
broken_anchors: 2
duplicate_headings: 1

## Findings

- `ops/qa/md_anchor_fixture/bad.md:10` **duplicate-heading**: heading slug 'overview' repeats (2th occurrence; resolves to 'overview-1')
- `ops/qa/md_anchor_fixture/bad.md:14` **broken-anchor**: link -> #ghost has no heading slug or raw id target
- `ops/qa/md_anchor_fixture/bad.md:16` **broken-anchor**: link -> #Overview has no heading slug or raw id target

## Per-file totals

- `docs/INDEX.md`: headings=5 links=1 broken=0 dup=0
- `docs/onsite-enterprise-ai-eval-practice.md`: headings=31 links=1 broken=0 dup=0
- `ops/qa/md_anchor_fixture/bad.md`: headings=4 links=4 broken=2 dup=1
- `ops/qa/md_anchor_fixture/good.md`: headings=4 links=4 broken=0 dup=0
- `README.md`: headings=24 links=5 broken=0 dup=0

## Verdict

BROKEN — 3 finding(s): 2 broken anchor(s), 1 duplicate heading(s).
