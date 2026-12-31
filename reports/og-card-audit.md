# OG preview card audit

- Source: tools/check_og_card_example.html
- Schema: l3-portfolio/og-card/v1
- Census: og_title_present=1, og_title_len=74, og_description_present=1, og_description_len=91, og_image_present=1, og_image_dims_present=0, canonical_present=1, canonical_len=34

## Findings (laws)

- og_canonical_not_https @ L9 stat http://example.com/case-studies/99: canonical URL is not https
- og_image_dims_missing @ L8 stat assets/og-card.webp: og:image has no width/height — specify both (CLS + crawler rendering)
- og_title_oversized @ L6 stat Case Study 99 — Rooftop Confetti Launcher Telemetry and Wind Tunnel Report: og:title is 74 chars (> 60) — trim to the essentials

## Advisories (rc-neutral)

- none

Verdict: 3 finding(s), 0 advisory(ies) - rc 1
