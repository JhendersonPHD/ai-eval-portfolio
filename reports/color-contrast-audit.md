# Color contrast audit

- Source: tools/check_color_contrast_example.css
- Schema: l3-portfolio/color-contrast/v1
- Census: tokens_seen=6, pairs_seen=4, pairs_computed=3, aa_pass=2, aaa_pass=1

## Findings (laws)

- pair_below_aa @ L24: .footer: var(--fg-dim) on var(--bg-page) => 3.91:1, below AA (4.5:1) for normal text
- pair_below_aaa @ L19: .card: var(--fg-muted) on var(--bg-surface) => 6.86:1, passes AA but is below AAA (7.0:1) for normal text
- pair_undefined_var @ L28: .badge: color var(--fg-ghost) references --fg-ghost; the contrast ratio cannot be computed

## Advisories (rc-neutral)

- pair_passes_aaa @ L14: .page: var(--fg-primary) on var(--bg-page) => 16.02:1, passes AAA (>= 7.0:1) for normal text

Verdict: 3 finding(s), 1 advisory(ies) - rc 1
