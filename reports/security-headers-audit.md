# Security-header policy audit

- sites: 10 · files: 3
- HSTS bounds: 31536000s floor · 63072000s advisory ceiling
- findings: 14 · advisories: 8 · parse errors: 0

## Findings

| site | header | directive | kind | detail |
|---|---|---|---|---|
| inline-scripts | `content-security-policy` | `script-src` | script_src_unsafe_inline | effective script source list (script-src) contains 'unsafe-inline', allowing any injected inline script |
| framable | `content-security-policy` | `frame-ancestors` | frame_ancestors_missing | no frame-ancestors directive; it does not fall back to default-src, so any page may embed this site |
| framable | `strict-transport-security` | `max-age` | hsts_max_age_too_low | max-age=86400 is below the 31536000s floor (one year, the minimum the preload list accepts) |
| wildcard-ancestors | `content-security-policy` | `frame-ancestors` | frame_ancestors_wildcard | frame-ancestors contains *, so any origin may embed this site |
| wildcard-ancestors | `strict-transport-security` | `max-age` | hsts_max_age_zero | max-age=0 explicitly disables HSTS for this host |
| wildcard-ancestors | `content-security-policy` | `script-src` | script_src_wildcard | effective script source list (script-src) contains https:, admitting any origin |
| preload-incomplete | `strict-transport-security` | `preload` | hsts_preload_incomplete | preload requires includeSubDomains (and max-age >= 31536000) before the preload list will accept the host |
| report-only-only | `content-security-policy-report-only` | `` | csp_report_only | only Content-Security-Policy-Report-Only is set, so no policy is enforced |
| report-only-only | `strict-transport-security` | `max-age` | hsts_max_age_missing | Strict-Transport-Security carries no max-age directive; the header is ignored without it |
| no-policy-at-all | `content-security-policy` | `` | csp_missing | no Content-Security-Policy header on this site |
| no-policy-at-all | `strict-transport-security` | `` | hsts_missing | no Strict-Transport-Security header on this site |
| duplicate-and-malformed | `content-security-policy` | `default-src` | csp_directive_duplicate | directive 'default-src' appears more than once; every occurrence after the first is ignored |
| duplicate-and-malformed | `content-security-policy` | `` | csp_directive_malformed | directive "script_src 'self'" has no usable name |
| duplicate-and-malformed | `strict-transport-security` | `max-age` | hsts_max_age_invalid | max-age='forever' is not a non-negative integer of seconds |

## Advisories

| site | header | directive | kind | detail |
|---|---|---|---|---|
| inline-scripts | `content-security-policy` | `script-src` | unsafe_eval_present | effective script source list (script-src) contains 'unsafe-eval' |
| framable | `strict-transport-security` | `includeSubDomains` | hsts_no_include_subdomains | HSTS does not cover subdomains |
| wildcard-ancestors | `strict-transport-security` | `includeSubDomains` | hsts_no_include_subdomains | HSTS does not cover subdomains |
| preload-incomplete | `strict-transport-security` | `includeSubDomains` | hsts_no_include_subdomains | HSTS does not cover subdomains |
| preload-incomplete | `x-frame-options` | `` | x_frame_options_redundant | X-Frame-Options is superseded by an enforcing frame-ancestors directive |
| ignored-inline | `strict-transport-security` | `max-age` | hsts_max_age_very_long | max-age=999999999 exceeds 63072000s; an HSTS mistake persists for that long in every visitor's browser |
| ignored-inline | `x-content-type-options` | `` | nosniff_missing | no X-Content-Type-Options: nosniff header |
| ignored-inline | `content-security-policy` | `script-src` | unsafe_inline_ignored | 'unsafe-inline' is present but a nonce-source, hash-source or 'strict-dynamic' makes the browser ignore it; the policy reads as if inline script were allowed |

## Sites

| site | findings | advisories | file |
|---|---|---|---|
| portfolio-clean | 0 | 0 | `fixtures/security-headers/clean.json` |
| explainer-clean | 0 | 0 | `fixtures/security-headers/clean.json` |
| inline-scripts | 1 | 1 | `fixtures/security-headers/defects.json` |
| framable | 2 | 1 | `fixtures/security-headers/defects.json` |
| wildcard-ancestors | 3 | 1 | `fixtures/security-headers/defects.json` |
| preload-incomplete | 1 | 2 | `fixtures/security-headers/defects.json` |
| report-only-only | 2 | 0 | `fixtures/security-headers/defects.json` |
| no-policy-at-all | 2 | 0 | `fixtures/security-headers/defects.json` |
| duplicate-and-malformed | 3 | 0 | `fixtures/security-headers/defects.json` |
| ignored-inline | 0 | 3 | `fixtures/security-headers/defects.json` |
