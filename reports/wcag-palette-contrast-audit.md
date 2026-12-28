# WCAG palette contrast matrix — wave 312 (2026-12-28)

Tool: `scripts/wcag_palette_contrast_cli.py` · schema `l3-portfolio/wcag-palette-contrast/v1` v1.0.0 · run `runs/css-contrast/tokens/site_tokens.json` → **rc 1**

Maths: WCAG 2.x relative luminance with the **normative 0.04045** linearisation cut (May-2021 errata; 0.03928 is the pre-2021 legacy value, opt-in via `--legacy-cut`). Floors AA 4.5 / AA-large 3.0 / AAA 7.0.

- pairs measured: **35** (errors 20, advisories 1, unjudgeable 0)
- by law: C1 4, C2 16, C3 1, C4 0

## Worst failures (C2 — fails 3:1, unusable at any size)

- `style.css::--bg` — **1.00:1** (margin to 3:1 2.0)
- `style.css::--fg` — **1.03:1** (margin to 3:1 1.971)
- `style.css::--bg2` — **1.04:1** (margin to 3:1 1.957)
- `style.css::--fg` — **1.09:1** (margin to 3:1 1.912)
- `style.css::--panel` — **1.10:1** (margin to 3:1 1.897)
- `style.css::--panel2` — **1.19:1** (margin to 3:1 1.813)
- `style.css::--fg2` — **1.33:1** (margin to 3:1 1.671)
- `style.css::--line` — **1.38:1** (margin to 3:1 1.619)

## C1 (passes 3:1 large, fails 4.5:1 normal)

- `style.css::--dim` — **3.04:1** (needs +1.461 to reach AA normal)
- `style.css::--warn` — **3.37:1** (needs +1.129 to reach AA normal)
- `style.css::--ok` — **3.54:1** (needs +0.956 to reach AA normal)
- `style.css::--accent2` — **4.47:1** (needs +0.028 to reach AA normal)

## C3 advisory (AA but below AAA)

- `style.css::--dim` — **6.82:1** (needs +0.185 to reach AAA)

## Corpus self-pair observation

1 array entries pair a token with itself (e.g. `style.css::--bg` 1.00:1 where fg == bg hex). The tool reports what the corpus declares — but this is the exact failure class that `ui_contrast_fontsize_audit.py` (W306) produces by *deriving* self-pairs. Wave 312c triages the source file.
- `style.css::--bg` fg==bg==`#0b0d12`

## Verification

```
22 passed in 2.10s
```

Grounds: w3.org/WAI/WCAG22/Understanding/relative-luminance.html (cut corrected to 0.04045 per May-2021 errata, fetched 2026-12-28) · contrast-minimum.html (SC 1.4.3/1.4.6/1.4.11) · design-tokens.github.io community-group/format.
