# Responsive srcset breakpoint audit (W355)

- schema: `l3-portfolio/srcset-audit/v1`
- file: `l3-portfolio/ai-eval-portfolio/tools/check_srcset_example.html`
- images seen: 6 · srcset images: 5
- **findings: 3** (S1 x1, S2 x1, S3 x1)
- A1 dead-sizes advisories (rc-neutral): 1

Laws: strictly ascending srcset width descriptors (S1; cloudfour.com/thinks/responsive-images-101-part-4-srcset-width-descriptors/) · sizes source-size-list grammar with parenthesized media queries and unit lengths (S2; polytraffic.com/articles/responsive-images-srcset-sizes-guide) · srcset requires sizes or only the first candidate can load (S3; kdwebhostingdesign.com/html5/tutorials/images/responsive-images.html).

## Findings

| line | law | kind | detail |
|---|---|---|---|
| 16 | S1 | `srcset_widths_not_ascending` | srcset widths [1280, 640] not strictly ascending |
| 17 | S2 | `sizes_invalid` | sizes: media condition '(min-width 60em)' is not a parenthesized (feature: value) query |
| 18 | S3 | `srcset_without_sizes` | srcset with 2 candidate(s) and no sizes — browser can only use the first candidate |

## Advisories (rc-neutral)

- [A1] line 19: sizes="100vw" declared with no srcset — dead declaration
