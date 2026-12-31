# Markdown citation link audit — 1 file(s)

_Schema: l3-portfolio/md-citation-links/v1_

## Census

| Metric | Count |
|--------|------:|
| lines | 50 |
| headings | 7 |
| footnote definitions | 2 |
| footnote references | 3 |
| reference definitions | 3 |
| anchors | 8 |

## Findings

| File | Line | Law | Kind | Detail |
|------|-----:|-----|------|--------|
| check_md_citation_links_example.md | 27 | F2 | footnote_undefined | [^orphan] has no footnote definition |
| check_md_citation_links_example.md | 28 | R2 | reference_undefined | [the missing note][nowhere] has no reference definition |
| check_md_citation_links_example.md | 29 | A1 | anchor_unresolved | #appendix-gone matches no heading anchor or explicit id/name in this document |
| check_md_citation_links_example.md | 40 | F1 | footnote_defined_twice | [^telemetry] already defined on line 39; this copy is dead text |
| check_md_citation_links_example.md | 44 | R1 | reference_defined_twice | [hybrid] already defined on line 43; CommonMark keeps the first definition, this copy is dead text |

## Advisories

| File | Line | Advisory | Kind | Detail |
|------|-----:|----------|------|--------|
| check_md_citation_links_example.md | 20 | A2 | duplicate_heading_anchor | heading slugs to #results; this one is #results-1 |
| check_md_citation_links_example.md | 41 | F3 | footnote_unreferenced | [^unused-note] is defined but never referenced |
| check_md_citation_links_example.md | 46 | U1 | reference_unused | [unused-ref] is defined but no link uses it |

_Total: 5 finding(s), 3 advisory(ies)._
