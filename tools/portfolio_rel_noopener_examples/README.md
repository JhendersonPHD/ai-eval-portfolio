# portfolio_rel_noopener_examples (Wave 388)

Fixtures for `tools/portfolio_rel_noopener_cli.py` — the rel=noopener
EFFECTIVENESS auditor. Schema `l3-portfolio/rel-noopener-effect/v1`.

```
python3 tools/portfolio_rel_noopener_cli.py --fixture tools/portfolio_rel_noopener_examples/clean.html   # exit 0
python3 tools/portfolio_rel_noopener_cli.py --fixture tools/portfolio_rel_noopener_examples/dirty.html   # exit 1, R1:2 R2:2 R3:3 R4:2
python3 tools/portfolio_rel_noopener_cli.py --root site/                                                 # exit 0 (2026-12-26: 147 pages, 0 findings)
```

## Why these shapes are findings

The browser keeps the **first** occurrence of a duplicate attribute
(WHATWG tokenizer: duplicate attribute is a parse error, later ones
dropped). `check_anchor_rel_noopener.py` (W107) builds
`{k.lower(): v for k, v in attrs}` — a dict keeps the **last**. Any
disagreement between first and last flips the audit verdict; that is the
whole R1 family. R2/R3/R4 are context-creating or guard-declaring shapes
no incumbent tool reads at all.

## Ownership table — who reports what

| Shape | Owner | Notes |
|---|---|---|
| static `<a>/<area>` blank/named without guard | W107 N1/N2 | counted here (census), never re-fired |
| `rel="opener"` conflict on valid elements | W107 N3/N4 | same |
| `<form target>` / `<base target>` unguarded | W107 N5/N6 | same |
| inert-keyword advisories on valid elements | W107 M1–M3 | same |
| standalone `*.js` `window.open` / `.target` | W107 J1/J2 | this tool scans HTML only |
| injected-`<a>`-string + inline `<script>` rel | W223 L1–L3/A1–A3 | `html.parser` keeps script bodies as raw text |
| duplicate attr flipping guarded-vs-unguarded or ctx-vs-inert | **this tool R1** | fail-open vs false-positive named in detail |
| `<button>/<input>` `formtarget` creating a context | **this tool R2** | rel invalid on controls; guard must sit on owning `<form>` |
| unguarded `window.open` / `_blank` in `on*` attributes (entity-encoded included) | **this tool R3** | parsers deliver decoded values; raw-line scanners do not see `&#x77;indow` |
| `rel` security keyword on a/area/link/form **only** elements | **this tool R4** | spec defines no rel keywords elsewhere — security theater |
| image loading hints / srcset | W387 lazy-img CLI | disjoint axis |

## Grounding (verified 2026-12-26 via search_hub; re-verify before quoting)

- https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/noopener
- https://html.spec.whatwg.org/multipage/links.html#link-type-noopener — rel
  keywords defined for a/area/link/form; implicit noopener covers
  target=_blank anchors only.
- https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#attr-fs-formtarget
- https://html.spec.whatwg.org/multipage/parsing.html#parse-error-duplicate-attribute — first wins.
- https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/event_handler_content_attribute
- https://owasp.org/www-community/attacks/Reverse_Tabnabbing
- https://stackoverflow.com/questions/70294272 — Chrome 96 / Firefox 94
  (2021): FORM `target=_blank` still exposed `window.opener` where the
  anchor case was already protected; author tried `rel=noopener` on the
  form and on a `formtarget` submit input — unsupported. Field evidence
  the form-side vector is real; Safari-only support reported.
- Chrome 88 (2021-02) ships implicit `rel=noopener` for
  `target=_blank` anchors; never for `window.open` or named contexts.
