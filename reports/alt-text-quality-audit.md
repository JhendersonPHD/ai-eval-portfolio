# Alt-text quality audit

- Source: tools/check_alt_text_quality_example.html
- Schema: l3-portfolio/alt-text-quality/v1
- Census: alt_elements=9, alt_descriptive=6, alt_decorative=1, alt_missing=1, alt_whitespace_only=1, alt_generic=1, alt_filename=2, alt_oversized=1, alt_redundant_prefix=2

## Findings (laws)

- alt_filename @ L15 stat hero-banner.png: alt looks like a filename (hero-banner.png)
- alt_filename @ L18 stat Photo of hero-banner.png: alt looks like a filename (Photo of hero-banner.png)
- alt_generic @ L14 stat Photo: generic alt 'Photo' — describe the image, not the element
- alt_missing @ L12: no alt attribute on the <img> element
- alt_oversized @ L16 stat A photograph showing, in considerable de…: alt is 325 chars (> 125) — trim to the essentials
- alt_redundant_prefix @ L17 stat Image of a rocket launching: redundant 'Image' prefix — assistive tech already announces the element
- alt_redundant_prefix @ L18 stat Photo of hero-banner.png: redundant 'Photo' prefix — assistive tech already announces the element
- alt_whitespace_only @ L13: alt attribute is whitespace-only; use alt="" for decorative or real text

## Advisories (rc-neutral)

- none

Verdict: 8 finding(s), 0 advisory(ies) - rc 1
