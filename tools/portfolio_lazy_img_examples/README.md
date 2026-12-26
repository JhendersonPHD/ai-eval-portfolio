# portfolio_lazy_img_cli — dogfood corpus (Wave 387, 2026-12-26)

`tools/portfolio_lazy_img_cli.py` audits whether image **loading/priority hints
actually reach the browser** — the layer after "did you declare one".

| file | expected | what it pins |
|---|---|---|
| `clean.html` | rc **0** | 5 imgs / 2 sources; single `fetchpriority="high"` on the hero; below-fold lazy+async; a fake `<img ... fetchpriority="high">` string **inside `<script>`** that must stay invisible (html.parser CDATA) |
| `dirty.html` | rc **1**, `by_law {L1:1, L2:3, L3:2, L4:2}` | 3× high on one page (L1); hints on `<source>` (L2 — `loading="lazy"`, `decoding="async"`, `fetchpriority="high"`); duplicate `loading`/`fetchpriority` on one `<img>` (L3, both risk directions); `loading="lazy"` on a base64 `data:` src and on `src=""` (L4) |

Run them:

```sh
python3 tools/portfolio_lazy_img_cli.py --fixture tools/portfolio_lazy_img_examples/clean.html
python3 tools/portfolio_lazy_img_cli.py --fixture tools/portfolio_lazy_img_examples/dirty.html --format json
```

## The four laws (nothing else is fired)

- **L1 priority_dilution** — `> --max-high` (default 1) effective
  `<img fetchpriority="high">` on one page. A hint applied to everything
  prioritises nothing; the browser has ONE LCP candidate.
- **L2 inert_source_attribute** — `loading=` / `decoding=` / `fetchpriority=`
  on `<source>` or `<picture>`: those elements read no such attribute, the
  hint applies to the selected `<img>`. Silent fail-open.
- **L3 priority_shadowed** — a duplicate hint attribute on one tag. HTML keeps
  the **first** occurrence (tokenizer parse error for the rest), while
  `dict(attrs)` — how `tools/check_image_hints.py:53` and
  `scripts/check_img_lazy_cls.py:78` read attributes — keeps the **last**.
  eager→lazy = fail-open; lazy→eager = false positive.
- **L4 lazy_on_inlined_source** — `loading="lazy"` on a `data:`/`about:blank`/
  empty **present** src: zero network savings, only delayed paint. (Missing
  src stays W58 R8's.)

## Live measurement (2026-12-26)

`--root site`: 147 pages, 109 imgs, 94 lazy, 7 high, 55 source/picture tags →
**1 finding, rc 1**: `site/videos.html` line 83 declares **3×
`fetchpriority="high"`** on one line. `tools/check_image_hints.py` (W360) on
the same page reports `fetchpriority_high=3` but fires **zero** findings for
it — counting and gatekeeping are different things, and only this CLI gates.

## Ownership map (counted here, never re-fired)

| axis | owner |
|---|---|
| below-fold lazy presence | W58 R2 · W100 L1 · W113 · W345 L1 |
| attribute value legality (`""`, typos) | W113 |
| box reservation / CLS | W345 L2 · W100 L5 · W113 L4–L5 |
| eager byte debt | W200 E1/E2 |
| hero ordinal/signal + missing-high + lazy∧high | W360 I1–I3, A1 · W365 F1–F5 |
| preload join | W214 · srcset descriptors W104 · alt/SFW W98/W99 |

Sources (verified 2026-12-26):
- MDN fetchpriority (Baseline newly-available 2024-10-29; Chrome 103 / Edge /
  Firefox) — https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/fetchpriority
- Chrome LCP request discovery — https://developer.chrome.com/docs/performance/insights/lcp-discovery
- WHATWG HTML tokenizer, duplicate attribute = parse error, first kept —
  https://html.spec.whatwg.org/multipage/parsing.html#tokenizing
- MDN `<img>` (loading/decoding live on img, not source) —
  https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img
- web.dev lazy-load images and iframes —
  https://web.dev/learn/performance/lazy-load-images-and-iframe-elements
