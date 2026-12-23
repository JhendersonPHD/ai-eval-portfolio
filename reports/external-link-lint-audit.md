# external-link-lint audit

schema: l3-portfolio/external-link-lint/v1

files_scanned: 1
links_total: 9
external_total: 6
X1 blank_without_noopener: 1
X2 blank_without_noreferrer: 2
X3 http_scheme: 1
A1 protocol_relative (advisory): 1

## tools/external_link_lint_example.html

links: 9 (external 6) | findings: 4

### Links

- line 8: https://arxiv.org/abs/2401.00001 — external, target=_blank, rel=-
- line 9: https://github.com/example/repo — external, target=_blank, rel=noopener
- line 10: http://legacy.example.com/old-page — external, rel=noopener noreferrer
- line 11: //cdn.example.com/asset.json — external, rel=-
- line 12: https://web.dev/articles/rel-noopener — external, target=_blank, rel=noopener noreferrer
- line 13: #method — internal, rel=-
- line 13: /about — internal, rel=-
- line 13: mailto:hi@example.com — internal, rel=-
- line 14: HTTPS://EXAMPLE.COM/UP — external, target=_blank, rel=noopener noreferrer

### Findings

- line 8: X1 blank_without_noopener — target="_blank" without rel=noopener (window.opener tab-nabbing leak)
- line 8: X2 blank_without_noreferrer — external target="_blank" without rel=noreferrer
- line 9: X2 blank_without_noreferrer — external target="_blank" without rel=noreferrer
- line 10: X3 http_scheme — external http:// link: upgrade to https:// (http://legacy.example.com/old-page)

### Advisories

- line 11: A1 protocol_relative — protocol-relative //href inherits the page scheme; prefer explicit https:// (//cdn.example.com/asset.json)

