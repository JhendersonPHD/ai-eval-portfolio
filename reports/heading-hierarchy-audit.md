# Heading Hierarchy Audit

- Sources: tools/check_heading_hierarchy_examples/clean.md, tools/check_heading_hierarchy_examples/messy.md
- Schema: l3-portfolio/heading-hierarchy/v1
- Census: docs_total=2, headings_total=11, h1_total=3, multiple_h1_docs=1, skipped_levels=1, empty_slugs=1, duplicate_slugs=1, findings=3, advisories=1

## Documents

- **tools/check_heading_hierarchy_examples/clean.md** — 4 heading(s), 1 H1(s), 0 finding(s)
- **tools/check_heading_hierarchy_examples/messy.md** — 7 heading(s), 2 H1(s), 3 finding(s)

## Findings (laws)

- M1 @ L3 (tools/check_heading_hierarchy_examples/messy.md) stat Second H1: document declares more than one H1 ("Second H1" is H1 #2)
- S1 @ L7 (tools/check_heading_hierarchy_examples/messy.md) stat H2->H4: heading level skips H2 -> H4 ("Deep skip")
- E1 @ L11 (tools/check_heading_hierarchy_examples/messy.md) stat !!!: heading slug is empty (text "!!!" anchors to nothing)

## Advisories

- A1 @ L5 (tools/check_heading_hierarchy_examples/messy.md) stat fine: slug "fine" occurs 2 times (anchor collision risk)

Verdict: 3 finding(s), 1 advisory(ies) - rc 1
