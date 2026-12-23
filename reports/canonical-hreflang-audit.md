# Canonical & Hreflang Audit

- Sources: tools/check_canonical_hreflang_examples/alpha.html, tools/check_canonical_hreflang_examples/beta.html, tools/check_canonical_hreflang_examples/gamma.html, tools/check_canonical_hreflang_examples/delta.html, tools/check_canonical_hreflang_examples/zeta.html
- Schema: l3-portfolio/canonical-hreflang/v1
- Census: pages_total=5, canonical_present=4, canonical_https=3, hreflang_tags=9, hreflang_symmetric_pairs=4, hreflang_asymmetric_pairs=4, slash_conflicts=1, findings=9, advisories=3

## Pages

- **tools/check_canonical_hreflang_examples/alpha.html** — canonical https://synthetic.test/alpha/ | 2 hreflang tag(s)
- **tools/check_canonical_hreflang_examples/beta.html** — canonical https://synthetic.test/beta/ | 2 hreflang tag(s)
- **tools/check_canonical_hreflang_examples/gamma.html** — canonical http://synthetic.test/gamma/ | 1 hreflang tag(s)
- **tools/check_canonical_hreflang_examples/delta.html** — canonical https://synthetic.test/delta/ | 3 hreflang tag(s)
- **tools/check_canonical_hreflang_examples/zeta.html** — canonical - | 1 hreflang tag(s)

## Findings (laws)

- S1 @ L13 (tools/check_canonical_hreflang_examples/alpha.html) stat /gamma: trailing-slash minority variant of https://synthetic.test/gamma (3 slash-suffixed vs 1 bare refs)
- H2 @ L7 (tools/check_canonical_hreflang_examples/delta.html) stat https://synthetic.test/gamma/: hreflang "en" -> https://synthetic.test/gamma/ lacks a "en" back-link from the target page
- H2 @ L8 (tools/check_canonical_hreflang_examples/delta.html) stat https://synthetic.test/gamma/: hreflang "en" -> https://synthetic.test/gamma/ lacks a "en" back-link from the target page
- H3 @ L9 (tools/check_canonical_hreflang_examples/delta.html) stat https://synthetic.test/epsilon/: hreflang "fr" -> https://synthetic.test/epsilon/ resolves to no corpus page
- H4 @ L8 (tools/check_canonical_hreflang_examples/delta.html) stat en: hreflang code "en" declared more than once on one page
- C2 @ L6 (tools/check_canonical_hreflang_examples/gamma.html) stat http://synthetic.test/gamma/: canonical http://synthetic.test/gamma/ is not https
- H2 @ L7 (tools/check_canonical_hreflang_examples/gamma.html) stat https://synthetic.test/delta/: hreflang "fr" -> https://synthetic.test/delta/ lacks a "fr" back-link from the target page
- C1 @ L3 (tools/check_canonical_hreflang_examples/zeta.html): page declares no <link rel=canonical>
- H2 @ L6 (tools/check_canonical_hreflang_examples/zeta.html) stat https://synthetic.test/alpha/: hreflang "en" -> https://synthetic.test/alpha/ lacks a "en" back-link from the target page

## Advisories (rc-neutral)

- A1 @ L3 (tools/check_canonical_hreflang_examples/delta.html): hreflang alternates present but no x-default entry
- A1 @ L3 (tools/check_canonical_hreflang_examples/gamma.html): hreflang alternates present but no x-default entry
- A1 @ L3 (tools/check_canonical_hreflang_examples/zeta.html): hreflang alternates present but no x-default entry

Verdict: 9 finding(s), 3 advisory(ies) - rc 1
