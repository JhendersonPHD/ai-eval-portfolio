# W310 — HTML external-link scheme gate (2026-12-28)

New standalone stdlib CLI [scripts/html_ext_link_scheme_gate_cli.py](scripts/html_ext_link_scheme_gate_cli.py):
`target=_blank` opener-severance **joined with** scheme hygiene over local HTML
snapshots. Six siblings walk outbound links (R1 auditor, W107 N-laws, W337 pair
hygiene — its own docstring says "href scheme is census, not a law" — W388
effectiveness, W223 JS-injected, W349 X1/X3 laws but synthetic inputs only, "NO
dogfood path"). Nobody ships (a) a tree-scanning rc-gate over the real corpus or
(b) the two joins: intra-page **mixed-scheme host** and the **compound** anchor that
is blank + opener-live + plaintext `http://` at once.

## Laws
| law | sev | rule |
|---|---|---|
| L1 blank_missing_noopener | error | a/area `target=_blank` without `noopener` token (case-insensitive), fetchable + `//` hrefs; rel="" / noreferrer-only fire; mailto/tel census A2 (W107 carve-out) |
| S1 mixed_scheme_host | error | same host via BOTH explicit http:// and https:// in ONE page, min offending line |
| S2 insecure_newtab_launch | error | same anchor L1 AND explicit http:// — MITM-swappable doc handed a live window.opener |
| A1 / A2 / S0 | advisory | protocol-relative census / non-fetch blank / parser abort |

## Live dogfood
- default `--root site` (147 pages): **rc 0 — zero findings**. The shipped site is
  clean because W107/W337 backfills landed; this gate confirms it from the scheme
  side rather than re-asserting presence.
- `--root .` (384 pages): **rc 1 — 7 L1 errors, 2 advisories**, ALL in deliberate
  negative fixtures: `ops/qa/link_rel_fixture/bad.html` ×4, `tools/external_link_lint_example.html`
  (W349's reference fixture), `tools/portfolio_rel_noopener_examples/dirty.html` ×2.
  Zero S1/S2 in production files. Tree mixed-scheme rollup = {example.com,
  synthetic.test} — fixture-only hosts.
- parent `--root ../outbox` (6 snapshot pages): **rc 0**.

## Verification
```
$ /usr/bin/python3 -m pytest tests/test_wave310_html_ext_link_scheme_gate_cli.py -q
5 passed in 0.21s
```
Pins: TARGET="_BLANK" case-insensitive, rel="" fires, noreferrer-only fires,
`rel="NoOpener"` satisfies, `<area>` counted, line numbers exact, HTTP:// upper
scheme fires S2, `//` never S2, S1 min-line + cross-page tree rollup semantics,
mailto/tel A2-only, relative/fragment never L1, rc 0/1/2/3 (protected path never
echoed; SFW body fail-closed nothing written), --strict-advisories flips rc,
byte-deterministic --json-out.

Docs cited (live via search_hub today): MDN rel attribute reference
https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel
(noopener severs window.opener; noreferrer hides referrer); WCAG/mixed-content
rationale carried from W349 header (synexiscore.com fix-mixed-content).

Limits: static html.parser only — JS-assigned `target`/`rel` owned by W223;
protocol-relative hrefs can't be magnitude-gated (A1); S1 is intra-page by
design — cross-page same-host mixing reports in tree_mixed_scheme_hosts rollup
without an error, because per-page policy is the unit of review; attribute
regex-free but CDATA/`<template>`-nested anchors are parsed as ordinary markup.
