# Third-party script / font / stylesheet origin audit

Schema: `l3-portfolio/third-party-origins/v1`
Root: `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site`
Self-origin allowlist: `jonathonhendersonphd.com`, `www.jonathonhendersonphd.com`
Pages scanned: 53 | skipped fragments: 1 | findings: 0

Boundary: resource loads only (script src, link stylesheet/preload/preconnect, inline CSS url()/@import). Outbound `<a href>`, `<img>`, `<iframe>`, `<video>` and JSON-LD URLs are not loads and are never flagged.

## Laws

- X1 external_script_src
- X2 external_stylesheet_href
- X3 external_font_href
- X4 external_css_url
- X5 external_preconnect

## Third-party origins

None: every resource load is relative or self-origin.

## Findings by law

- none

## Advisories (do not affect rc)

- C1 csp_meta_missing (advisory): 53 pages

## Findings

Clean: no off-origin script, font or stylesheet load.

## Skipped (no `<html>` tag)

- page.html
