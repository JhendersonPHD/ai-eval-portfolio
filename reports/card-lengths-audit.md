# Social card lengths & URL schemes — 3 page(s)

_Schema: l3-portfolio/og-card-lengths/v1 · caps: og:title 60, twitter:title 70, og:description 160, twitter:description 200, twitter:image:alt 420 · length = decoded code points_

## Length matrix

| page | surface | line | length | cap | verdict |
|---|---|---:|---:|---:|---|
| `tools/card_length_examples/clean.html` | meta_description | 5 | 69 | — | unjudged |
| `tools/card_length_examples/clean.html` | og:description | 7 | 69 | 160 | fits |
| `tools/card_length_examples/clean.html` | og:title | 6 | 43 | 60 | fits |
| `tools/card_length_examples/clean.html` | title | 4 | 43 | — | unjudged |
| `tools/card_length_examples/clean.html` | twitter:image:alt | 14 | 33 | 420 | fits |
| `tools/card_length_examples/defective.html` | og:description | 5 | 44 | 160 | fits |
| `tools/card_length_examples/defective.html` | og:title | 4 | 14 | 60 | fits |
| `tools/card_length_examples/defective.html` | title | 3 | 14 | — | unjudged |
| `tools/card_length_examples/oversized.html` | meta_description | 4 | 74 | — | unjudged |
| `tools/card_length_examples/oversized.html` | og:description | 6 | 178 | 160 | truncated_by_18 |
| `tools/card_length_examples/oversized.html` | og:title | 5 | 119 | 60 | truncated_by_59 |
| `tools/card_length_examples/oversized.html` | title | 3 | 59 | — | unjudged |
| `tools/card_length_examples/oversized.html` | twitter:description | 9 | 185 | 200 | fits |
| `tools/card_length_examples/oversized.html` | twitter:image:alt | 10 | 191 | 420 | fits |
| `tools/card_length_examples/oversized.html` | twitter:title | 8 | 98 | 70 | truncated_by_28 |

## Findings

| page | law | kind | line | value | limit | detail |
|---|---|---|---:|---:|---:|---|
| `tools/card_length_examples/defective.html` | C1 | card_type_invalid | 9 | hero |  | twitter:card: 'hero' is not one of summary, summary_large_image, app, player |
| `tools/card_length_examples/defective.html` | U1 | url_scheme_not_https | 6 | http://jonathonhendersonphd.com/case-studies/defective/ | https | og:url: http://jonathonhendersonphd.com/case-studies/defective/ is http:// — the card image and the share URL should both be https |
| `tools/card_length_examples/defective.html` | U1 | url_scheme_not_https | 8 | http://jonathonhendersonphd.com/og/defective.png | https | og:image:secure_url: http://jonathonhendersonphd.com/og/defective.png is http:// — the card image and the share URL should both be https |
| `tools/card_length_examples/defective.html` | U1 | url_scheme_not_https | 11 | http://jonathonhendersonphd.com/embed/defective | https | twitter:player: http://jonathonhendersonphd.com/embed/defective is http:// — the card image and the share URL should both be https |
| `tools/card_length_examples/defective.html` | U2 | url_not_absolute | 7 | /og/defective.png |  | og:image: /og/defective.png is page-relative; a share crawler needs an absolute URL with a scheme |
| `tools/card_length_examples/oversized.html` | L1 | title_oversized | 5 | 119 | 60 | og:title: 119 characters exceeds the 60-character cap by 59; the platform truncates at Case study: a retrieval-grounded evaluation harness that cut… |
| `tools/card_length_examples/oversized.html` | L1 | title_oversized | 8 | 98 | 70 | twitter:title: 98 characters exceeds the 70-character cap by 28; the platform truncates at Case study: a retrieval-grounded evaluation harness that cut hallucina… |
| `tools/card_length_examples/oversized.html` | L2 | description_oversized | 6 | 178 | 160 | og:description: 178 characters exceeds the 160-character cap by 18; the platform truncates at How a forty page evaluation harness, written over one winter, cut hallucination…… |

## Advisories

| page | law | kind | line | detail |
|---|---|---|---:|---|
| `tools/card_length_examples/clean.html` | A3 | surface_unjudged_no_cap | 4 | title: 43 characters, but no published cap exists for this surface, so this tool neither passes nor fails it |
| `tools/card_length_examples/clean.html` | A3 | surface_unjudged_no_cap | 5 | meta_description: 69 characters, but no published cap exists for this surface, so this tool neither passes nor fails it |
| `tools/card_length_examples/defective.html` | A3 | surface_unjudged_no_cap | 3 | title: 14 characters, but no published cap exists for this surface, so this tool neither passes nor fails it |
| `tools/card_length_examples/defective.html` | A4 | url_protocol_relative | 10 | twitter:image: //jonathonhendersonphd.com/og/defective.png is scheme-relative — legal, and it resolves to the page's own scheme, but crawlers prefer an absolute https URL |
| `tools/card_length_examples/oversized.html` | A2 | description_within_platform_band | 6 | og:description: 178 characters is over the strict 160 but inside the 155-200 band most platforms tolerate |
| `tools/card_length_examples/oversized.html` | A3 | surface_unjudged_no_cap | 3 | title: 59 characters, but no published cap exists for this surface, so this tool neither passes nor fails it |
| `tools/card_length_examples/oversized.html` | A3 | surface_unjudged_no_cap | 4 | meta_description: 74 characters, but no published cap exists for this surface, so this tool neither passes nor fails it |

_Total: 8 finding(s), 7 advisory(ies)._
