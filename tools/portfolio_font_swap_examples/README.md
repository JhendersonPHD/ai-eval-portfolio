# portfolio_font_swap_examples — dogfood corpus (W386)

Fixture stylesheets for `tools/portfolio_font_swap_cli.py` (the @font-face
`font-display` POLICY auditor). Exercised by
`tools/test_portfolio_font_swap_cli.py::test_dogfood_corpus`.

|file|expectation|
|---|---|
|`clean.css`|rc 0 — four faces / three families, every value a valid CSS Fonts 4 keyword, one descriptor per face, consistent policy within each family. The `url(data:font/woff2;base64,AA{BB};CC==)` braces and the words `font-display`/`fallback` inside comments produce **no** phantom findings. The `auto` face is *counted* (`faces_effective_blocking=1`), not fired — W358 W3 / budget F2 own that axis.|
|`dirty.css`|rc 1, six findings planted so **every law fires at least once**:<br>**D1** ×2 — `swape` typo and `swap !important` (UA drops the whole declaration → face behaves `auto`/FOIT).<br>**D2** ×1 — `font-display: swap` on `:root` (a descriptor, not a property; browsers ignore it).<br>**D3** ×1 — `swap; block` in one face; cascade keeps the **last valid** → effective `block`.<br>**D4** ×2 — `Grotesk Sans` (auto/block/… mixed) and `Slate Serif` (swap vs a no-descriptor face = auto).|

## The fail-open bug these fixtures pin

`tools/check_webfont_hints.py` (W358 W3) captures only the **first**
`font-display\s*:\s*([A-Za-z-]+)` match and fires just when it lands in
`{block, auto}`. So a face that says `swap; block` reports `swap` and looks
healthy, and a face that says `swape` is neither in the set nor caught at all —
yet the real CSS parser **drops** the invalid declaration and the last valid
one wins. Both cases FOIT in the browser and pass the hint tool. `test_failopen_*`
proves it by re-running that exact regex side by side; `D1`/`D3` are the laws
this CLI adds to close the hole.

```
python3 tools/portfolio_font_swap_cli.py \
    tools/portfolio_font_swap_examples/clean.css     # rc 0
python3 tools/portfolio_font_swap_cli.py \
    tools/portfolio_font_swap_examples/dirty.css     # rc 1
```

Sources (verified 2026-12-26):
- MDN `font-display` — https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@font-face/font-display
- CSS Fonts 4 — https://www.w3.org/TR/css-fonts-4/
- duplicate-property last-wins — https://validatehtml.com/css-errors/duplicate-property
- `font-display` not a property outside @font-face — https://rocketvalidator.com/html-validation/css-font-display-property-font-display-doesnt-exist
