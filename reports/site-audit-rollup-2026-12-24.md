# site audit rollup

Schema `l3-portfolio/site-audit-rollup/v1` · v1.0 · members: `internal-links`, `heading-skip`, `xml-feeds`, `feed-parity`, `robots-sitemap`, `word-budget` · combined rc **1** (FAIL)
- failed items: **41** | advisories: 11

| member | verdict | failed | advisories | census |
|---|---|---:|---:|---|
| internal-links | PASS | 0 | 0 | `broken`×0 |
| heading-skip | FAIL | 40 | 0 | `H1`×3 `H2`×2 `H3`×2 `S1`×33 |
| xml-feeds | PASS | 0 | 0 | — |
| feed-parity | PASS | 0 | 2 | `A1_external_host`×2 |
| robots-sitemap | PASS | 0 | 3 | — |
| word-budget | FAIL | 1 | 6 | `A2_no_reading_time_claim`×6 `B2_over_word_budget`×1 |

- **internal-links**: 0 failed, 0 advisories over pages=89 refs_checked=1837 refs_total=2365
- **heading-skip**: 40 failed, 0 advisories over pages=81 scanned=80
- **xml-feeds**: 0 failed, 0 advisories over entries={'sitemap.xml': 81, 'feed.xml': 45} files=2
- **feed-parity**: 0 failed, 2 advisories over documents=2 pages_covered=75 pages_on_disk=81
- **robots-sitemap**: 0 failed, 3 advisories over declared_sitemaps=1 documents=1
- **word-budget**: 1 failed, 6 advisories over pages=6 prose_words=9919

member-output fingerprint: `b8f6522ea563b8eb`
