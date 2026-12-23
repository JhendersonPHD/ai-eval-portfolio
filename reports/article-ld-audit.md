# Article JSON-LD Audit

- Source: tools/check_article_ld_example.html
- Schema: l3-portfolio/article-ld/v1
- Census: nodes_total=4, nodes_clean=2, headline_present=4, date_published_valid=3, author_present=4, author_named=3, image_present=4, findings=4, advisories=1

## Nodes

- **Article** @ L6 — Wind-tunnel reliability study: 84.17% hit rate at 30 m/s | 2026-12-02 | author Jonathon Henderson | image https://jonathonhendersonphd.com/media/og/wind-tunnel-og.png
- **TechArticle** @ L9 — Eval harness parity: 30-second visual explainers cut bounce 22 percent across the portfolio case-study corpus (Q4) | 2026-11-28 | author Fleet Lab | image https://jonathonhendersonphd.com/media/og/eval-harness-og.png
- **TechArticle** @ L12 — Eval harness parity across three model tiers | - | author Jonathon Henderson | image https://jonathonhendersonphd.com/media/og/harness-og.png
- **Article** @ L15 — AI Eval | 2026-12-20 | author Jonathon Henderson | image https://jonathonhendersonphd.com/media/og/ai-eval-og.png

## Findings (laws)

- author_not_named @ L12 stat Jonathon Henderson: author lacks a Person/Organization name
- date_published_missing @ L12: node has no datePublished
- headline_oversized @ L9 stat Eval harness parity: 30-second visual explainers cut bounce 22 percent across the portfolio case-study corpus (Q4): headline is 114 chars (> 110) — Google truncates near 110
- ld_json_invalid @ L18 stat {"@context":"https://schema.org","@type":"Article","headline…: ld+json block is not valid JSON

## Advisories (rc-neutral)

- headline_short @ L15 stat AI Eval: headline is 7 chars (< 40) — a thin card

Verdict: 4 finding(s), 1 advisory(ies) - rc 1
