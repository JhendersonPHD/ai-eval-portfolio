# ai-eval-portfolio static site CSP policy

Site `ai-eval-portfolio` · strict mode ON · 12 directives · 0 violations · 0 warnings

## Content-Security-Policy header

```text
default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; manifest-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; upgrade-insecure-requests
```

## Directives

| Directive | Sources | In header | Note |
|---|---|---|---|
| `default-src` | 'self' | yes | everything falls back to same-origin; the corpus is zero-build static |
| `script-src` | 'self' | yes | no inline JS on shipped pages; no unsafe-inline, no unsafe-eval |
| `style-src` | 'self' | yes | single committed site/style.css |
| `img-src` | 'self' data: | yes | local imagery plus data-URI favicons/badges |
| `font-src` | 'self' | yes | system font stack; no webfont CDN |
| `connect-src` | 'self' | yes | search index and feeds are same-origin |
| `manifest-src` | 'self' | yes | site.webmanifest if served |
| `object-src` | 'none' | yes | zero plugins: no <object>, no <embed> |
| `frame-ancestors` | 'none' | yes | portfolio pages are never framed |
| `base-uri` | 'self' | yes | a <base> tag may only point same-origin |
| `form-action` | 'self' | yes | any form posts same-origin |
| `upgrade-insecure-requests` | (boolean) | yes | boolean directive; http subresources upgrade automatically |

## Findings

(none)

_schema l3-portfolio/csp-policy/v1 · no wall clock: same spec, same bytes_
