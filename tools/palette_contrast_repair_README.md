# palette_contrast_repair_svg.py — WCAG contrast matrix + repair advisor

Pure-Python **stdlib only**, zero CDN, zero network. Reads a dark-theme palette
as JSON and writes (1) a standalone accessible SVG contrast-ratio matrix and
(2) a machine-readable `results.json`.

## Why this exists

`theme_contrast_matrix_svg.py` (wave 78) answers *"does this pair pass?"*. This
tool answers the question a reviewer always asks next: *"it fails — what do I
change it to?"* For every colour on the canvas it computes the **minimum**
same-hue AA (4.5:1) and AAA (7.0:1) repair hex, or honestly reports
`UNREACHABLE` instead of fabricating a colour.
## Input schema `l3-portfolio/palette-contrast-repair/v1`

```json
{
  "title": "Portfolio dark theme — contrast repair matrix",
  "canvas": "bg",
  "colors": [
    {"name": "bg",      "hex": "#0d1b2a"},
    {"name": "panel",   "hex": "#16283c"},
    {"name": "fg",      "hex": "#e6edf3"},
    {"name": "muted",   "hex": "#8fa3b8"},
    {"name": "link",    "hex": "#6cb6ff"},
    {"name": "danger",  "hex": "#f07178"}
  ]
}
```

- `title` optional (default "Palette contrast repair matrix"); 2..12 colours,
  first-appearance order; `#rgb` and `#rrggbb` accepted.
- `canvas` optional — the colour text sits on; defaults to the **dimmest**
  colour. A canvas that names a missing colour is a violation.
- Alpha, `hsl()`, CSS colour names and duplicate names are VIOLATIONS
  (fail-closed: an unjudgeable colour is never reported as passing).

## Run

```sh
python3 tools/palette_contrast_repair_svg.py \
  --input tools/palette_contrast_repair_example.json \
  --out-svg runs/palette-contrast-repair/palette_contrast_repair.svg \
  --out-json runs/palette-contrast-repair/results.json
```

Exit codes (house law): `0` rendered and every text colour passes or has a
proven repair; `2` input violations or an UNREACHABLE colour; `1` IO error.

## Invariants (pinned in `test_palette_contrast_repair_pins.py`, 25 tests)

- **Math** matches WCAG 2.x exactly: sRGB relative luminance with the 0.04045
  threshold and 12.92/2.4 branches, ratio computed **unrounded**, WebAIM
  boundary pairs (`#767676` passes 4.5 on white, `#777777` fails).
- **Repair is minimal, not extreme**: binary search to the *first* hex on the
  light/dark ray from the input that clears the target; a passing colour is
  returned untouched; channel ratios are preserved (hue survives; lightness moves).
- **No fabrication**: when no hex on the ray reaches a target tier, that hex
  column prints `UNREACHABLE` (never an approximate colour); if even AA is
  unreachable the row verdict is `UNREACHABLE` and the run exits `2`.
  (For a full light/dark ray, AA 4.5:1 is provably always reachable — the
  worst canvas luminance still yields 4.58:1 — so `UNREACHABLE` realistically
  appears in the AAA column; the AA branch is kept as a defensive pin.)
- **Accessibility of the artifact**: `role="img"` + full summary `aria-label`
  on the root, `<title>`, `<desc>`, a `<title>` tooltip on every matrix cell,
  row/column headers, a legend, and every ratio/badge printed as direct text
  (the wave-61 lesson: never colour-only).
- **ZERO-EXTERNAL**: no `http://`/`https://` anywhere in output except the
  mandatory `xmlns` namespace URI.
- **DETERMINISM**: no wall-clock; re-runs are byte-identical (verified
  independent of output path); an input digest (sha256) replaces timestamps.
- Input violations exit `2` with per-item messages, never a silent skip.
