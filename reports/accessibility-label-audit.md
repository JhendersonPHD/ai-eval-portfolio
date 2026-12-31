# Accessibility Label Audit (HTML -> MD)

schema: l3-portfolio/accessibility-label-audit/v1
site_root: site
pages_audited: 145
findings: 0 (clean: true)

## Findings by kind

| kind | law | count |
|---|---|---|

## Findings

(no findings)

## Laws

- A1 alt — every <img> carries a non-missing alt; alt="" is legal decorative; whitespace-only alt is ambiguous (img_alt_blank).
- A2 video-label — every <video> shell carries aria-label or aria-labelledby (video_label_missing).
- A3 headings — every <h1>-<h6> subtree accumulates non-whitespace text (heading_empty).
- A4 names — every <a>/<button> accumulates a non-empty accessible name (text, descendant img alt, aria-label/aria-labelledby); every aria-labelledby token resolves to a same-page id.

WCAG 2.1 SC 1.1.1 / 2.4.6 / 4.1.2. Complements check_a11y_headings.py (W177 outline laws: h1-single, heading-skip, landmarks).
