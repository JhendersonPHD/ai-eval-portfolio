# check-heading-order.md

schema: l3-portfolio/check-heading-order/v1

files_scanned: 27
headings_total: 49
skipped_level: 7
duplicate_h1: 3
h1_total: 19
headings_in_comments: 3

## Findings

- `fixtures/accessibility/bad.html:13` **skipped-level**: h1 -> h3
- `ops/qa/heading_order_fixture/bad.html:9` **skipped-level**: h3 -> h5
- `ops/qa/heading_order_fixture/bad.html:11` **duplicate-h1**: occurrence #2 in file
- `ops/qa/heading_order_fixture/bad.html:12` **skipped-level**: h1 -> h3
- `ops/qa/heading_order_fixture/bad.html:13` **skipped-level**: h2 -> h6
- `ops/qa/heading_order_fixture/bad.html:15` **duplicate-h1**: occurrence #3 in file
- `ops/qa/heading_order_fixture/bad.html:16` **skipped-level**: h2 -> h4
- `ops/qa/html_heading_fixture/bad.html:6` **skipped-level**: h1 -> h3
- `ops/qa/html_heading_fixture/bad.html:7` **duplicate-h1**: occurrence #2 in file
- `ops/qa/html_heading_fixture/bad.html:8` **skipped-level**: h1 -> h4

## Per-file totals

- `fixtures/accessibility/bad.html`: headings=3 skipped=1 duplicate_h1=0
- `fixtures/accessibility/good.html`: headings=4 skipped=0 duplicate_h1=0
- `fixtures/dialog-focus-trap/clean.html`: headings=1 skipped=0 duplicate_h1=0
- `fixtures/og_parity/bad/bad.html`: headings=1 skipped=0 duplicate_h1=0
- `fixtures/og_parity/good/good.html`: headings=1 skipped=0 duplicate_h1=0
- `ops/qa/anchor_fixture/broken.html`: headings=1 skipped=0 duplicate_h1=0
- `ops/qa/anchor_fixture/good.html`: headings=2 skipped=0 duplicate_h1=0
- `ops/qa/example_site/about.html`: headings=1 skipped=0 duplicate_h1=0
- `ops/qa/example_site/index.html`: headings=1 skipped=0 duplicate_h1=0
- `ops/qa/heading_order_fixture/bad.html`: headings=12 skipped=4 duplicate_h1=2
- `ops/qa/heading_order_fixture/good.html`: headings=7 skipped=0 duplicate_h1=0
- `ops/qa/html_heading_fixture/bad.html`: headings=5 skipped=2 duplicate_h1=1
- `ops/qa/html_heading_fixture/good.html`: headings=4 skipped=0 duplicate_h1=0
- `ops/qa/jsonld_fixture/bad.html`: headings=1 skipped=0 duplicate_h1=0
- `ops/qa/jsonld_fixture/good.html`: headings=1 skipped=0 duplicate_h1=0
- `ops/qa/meta_og_fixture/bad.html`: headings=1 skipped=0 duplicate_h1=0
- `ops/qa/meta_og_fixture/dup.html`: headings=1 skipped=0 duplicate_h1=0
- `ops/qa/meta_og_fixture/good.html`: headings=1 skipped=0 duplicate_h1=0
- `ops/qa/meta_og_fixture/long.html`: headings=1 skipped=0 duplicate_h1=0
