# Case-study TOC depth & duplicate-title audit — 3 file(s)

_Schema: l3-portfolio/toc-depth/v1 · max depth 3 · max title 70_

## Documents

| File | Headings | Deepest |
|------|---------:|--------:|
| clean.md | 6 | h3 |
| defective.md | 14 | h5 |
| no_h1.md | 2 | h3 |

## Findings

| File | Line | Law | Kind | Detail |
|------|-----:|-----|------|--------|
| defective.md | 12 | D1 | heading_level_skipped | h2 -> h4 at 'Skipped straight from h2 to h4': screen-reader users navigate by level, so a skipped level reads as a missing section |
| defective.md | 22 | D2 | duplicate_title | 'Results' already appears at line 20 (h2); identical titles collide as section anchors, so the second copy is unreachable from the TOC |
| defective.md | 35 | D2 | duplicate_title | 'results' already appears at line 20 (h2); identical titles collide as section anchors, so the second copy is unreachable from the TOC |
| defective.md | 8 | D4 | h1_multiple | 3 level-1 headings (lines 6, 8, 28): a TOC has no single root |
| defective.md | 24 | D5 | empty_heading | level-2 heading has no title text: it occupies a TOC row and an anchor with nothing in it |
| defective.md | 12 | D6 | toc_depth_exceeded | h4 at 'Skipped straight from h2 to h4' is deeper than --max-depth 3: a generated TOC never links it |
| defective.md | 16 | D6 | toc_depth_exceeded | h4 at 'Deep detail' is deeper than --max-depth 3: a generated TOC never links it |
| defective.md | 18 | D6 | toc_depth_exceeded | h5 at 'Deeper still' is deeper than --max-depth 3: a generated TOC never links it |
| no_h1.md | 0 | D3 | h1_missing | no level-1 heading: the outline root is unresolvable, so the skip law cannot judge the document |

## Advisories

| File | Line | Advisory | Kind | Detail |
|------|-----:|----------|------|--------|
| defective.md | 33 | A1 | title_too_long | 106 chars exceeds --max-title 70: unreadable in a TOC rail |
| defective.md | 26 | A2 | trailing_punctuation | 'Method:' ends in ':', which reads as an unfinished label in a TOC |
| defective.md | 0 | A3 | inconsistent_case | 6 of 13 titles are title case and the rest are not: a TOC mixing both looks unedited |

_Total: 9 finding(s), 3 advisory(ies)._
