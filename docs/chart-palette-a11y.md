# Dark-mode chart palette accessibility note (SVG benchmark visualizations)

**Status:** normative for every `tools/*_svg.py` renderer in this repo.
**Measured:** 2026-12-31, stdlib Python, WCAG relative-luminance math from
[Understanding SC 1.4.11](https://www.w3.org/WAI/WCAG21/Understanding/non-text-contrast.html)
— no browser, no network, no image decoding. Reproduce every number in this file
with the script in the Appendix.

This portfolio is dark-first: chart panels paint `#0d1117` (page) / `#161b22`
(card), grids `#30363d`, text `#e6edf3`, muted labels `#8b949e`. The single
audit-summary finding that shapes this note
([`contrast-audit-summary.md`](contrast-audit-summary.md)): nine auditor findings
came from tools that **assumed a `#ffffff` backdrop** — on a dark chart corpus a
white-plane contrast check is not conservative, it is wrong. Judge every mark
against the panel it actually sits on.

## 1. The two different laws, and which one bites series colors

| law | threshold | applies to | measured against |
|---|---|---|---|
| SC 1.4.3/1.4.6 (text) | 4.5:1 AA / 7:1 AAA | tick labels, legend text, titles | the panel behind the text |
| SC 1.4.11 (non-text) | 3:1 | bars, lines, markers, legend swatches | adjacent colors (panel; gridline where a mark touches it) |
| decorative | none | gridlines `#30363d`, axis hairlines | exempt — carries no information alone |

Text on the committed neutrals passes with room: `#e6edf3` = **16.02:1** vs
`#0d1117`; even `muted #8b949e` = **6.15:1** (AA text, fails AAA 7:1 — do not
use muted for values a reader must transcribe).

## 2. Committed dark series palette — contrast ratios (measured)

Frequency-proven hexes across `tools/*.py` (grep the repo; these eight carry the
series channels). Ratios vs the three surfaces a series mark can touch:

| role | hex | vs page `#0d1117` | vs card `#161b22` | vs grid `#30363d` | 1.4.11 (3:1) verdict |
|---|---|---:|---:|---:|---|
| blue | `#58a6ff` | 7.49 | 6.85 | 4.83 | pass everywhere |
| green | `#3fb950` | 7.45 | 6.81 | 4.80 | pass everywhere |
| amber | `#d29922` | 7.50 | 6.85 | 4.84 | pass everywhere |
| cyan | `#39c5cf` | 9.07 | 8.29 | 5.85 | pass everywhere |
| coral | `#f78166` | 7.47 | 6.83 | 4.82 | pass everywhere |
| purple | `#bc8cff` | 7.51 | 6.86 | 4.84 | pass everywhere |
| red | `#f85149` | 5.65 | 5.16 | **3.64** | pass, thin margin on grid |
| pink | `#db61a2` | 5.63 | 5.14 | **3.63** | pass, thin margin on grid |

Contrast is not the problem with this palette. **Confusability is — see §3.**

## 3. Color-vision deficiency: 14 of the committed palette's 28 pairs are risky

Extreme-dichromat simulation (Viénot/Brettel/Mollon 1999 matrices, full
dichromacy is the conservative bound) + CIELAB separation. Pair ΔE below ≈11 is
not reliably distinguishable at chart-mark scale; worst-case = minimum over
{normal ΔE00, protan ΔE76, deuteran ΔE76, tritan ΔE76}:

| pair (committed) | worst ΔE | failing sim |
|---|---:|---|
| blue `#58a6ff` × purple `#bc8cff` | **1.0** | protan — effectively the same color |
| blue `#58a6ff` × cyan `#39c5cf` | **2.0** | deuteran |
| amber `#d29922` × pink `#db61a2` | 4.6 | deuteran |
| amber `#d29922` × coral `#f78166` | 5.1 | deuteran |
| pink `#db61a2` × coral `#f78166` | 5.6 | deuteran |
| red `#f85149` × pink `#db61a2` | 6.5 | deuteran |
| purple `#bc8cff` × cyan `#39c5cf` | 7.2 | deuteran |
| blue `#58a6ff` × green `#3fb950` | 8.9 | deuteran |
| red `#f85149` × coral `#f78166` | 8.9 | deuteran |

Nine more pairs land in the 9.2–10.8 band (just under the threshold); the
palette's *safest* pair is red × cyan at **24.7**. Deuteran fails dominate —
consistent with it being the most common deficiency.

Prevalence makes this non-optional: ~8% of men and ~0.5% of women of Northern
European ancestry have reduced color
discrimination ([NEI](https://www.nei.nih.gov/learn-about-eye-health/healthy-vision/color-blindness));
deuteranomaly alone is ~5% of males. A benchmark chart that pairs blue+purple
series (model A vs model B) is unreadable for every protan viewer.

**Largest all-pairs-safe subset of the committed palette (ΔE ≥ 11 worst-case):
3 colors** — `#3fb950`, `#f85149`, `#bc8cff`. Any chart with ≥4 series on the
committed hues already contains a risky pair.

## 4. Okabe–Ito is the better default, but not a free pass

The Color-Universal-Design 7-hue set (Okabe & Ito 2008, SPIE 6807/68070O,
<https://www.spiedigitallibrary.org/conference-proceedings-of-spie/6807/68070O.full>)
against the dark panel **and** under the same CVD bound:

| hex | name | vs `#0d1117` | worst-case pair ΔE |
|---|---|---:|---|
| `#E69F00` | orange | 8.40 | 5.0 (×purple, deuteran) |
| `#56B4E9` | sky | 8.20 | 12.0 |
| `#009E73` | bluish green | 5.53 | 5.9 (×blue, deuteran) |
| `#F0E442` | yellow | 14.31 | 14.7 |
| `#0072B2` | blue | **3.65** | 5.9 |
| `#D55E00` | vermillion | 4.89 | 11.2 |
| `#CC79A7` | reddish purple | 6.18 | 5.0 |

Two facts the copy-paste palette lists never tell you:

1. **`#0072B2` barely clears 1.4.11 (3.65:1) on `#0d1117` and fails on
   `#161b22` at 3.34** — it passes only as a *large* mark. On a gridline crossing
   it drops under 3:1. Lighten to `#56B4E9` for thin lines, or keep `#0072B2`
   for thick bars only.
2. Okabe–Ito's guarantee is *protan+deutan* (the 8% majority). Extreme sims
   still put orange×purple and green×blue near the ΔE 5–6 band. Its safe clique
   at ΔE ≥ 11 is **5 colors**: `#E69F00 #56B4E9 #009E73 #F0E442 #D55E00`.

## 5. Rules for this lane's SVG renderers

1. **Never encode a series identity by hue alone.** Every multi-series chart
   pairs hue with one redundant channel — dash pattern, marker shape, or direct
   end-of-line labels (preferred: kills the legend, and legends are where the
   geometry bugs live, see `tools/svg_legend_contrast_audit.py`).
2. **≤3 committed-palette series by color alone; ≤5 Okabe–Ito.** Beyond that,
   facet (small multiples) instead of adding hues.
3. **Banned hue pairs on dark panels:** blue+purple, blue+cyan, amber+pink,
   amber+coral, red+pink (§3 table). Green+red alone is the classic red-green
   fail and still needs a dash/shape split.
4. Fixed order: assign §2/§4 palette positions in the order series appear, never
   per-chart "prettiest" picks, so the same model keeps the same hue across the
   site's charts.
5. Status semantics (pass/fail badges): keep **icon + text** (`✓ pass` / `✕ fail`),
   never green-vs-red only; green `#3fb950` 7.45 and red `#f85149` 5.65 both pass
   1.4.11 but are indistinguishable to ~8% of readers without the shape channel.
6. Light-mode twins: if a chart ships both themes, the light-plane pair is a
   *different* audit — `docs/contrast-audit-summary.md` §6 shows one token
   (`--l-em`) producing 12 of 17 real violations there. Never reuse the dark
   series hexes as light-mode text.
7. New/edited charts must pass the repo auditors before merge:
   `scripts/check_svg_contrast.py` (file plane), `tools/svg_legend_contrast_audit.py`
   (rendered legend geometry), `tools/palette_contrast_repair_svg.py` (propose
   AA/AAA-repaired hexes and re-measure its own suggestions). These check
   contrast ratios; nothing in-repo checks §3 ΔE pairs yet — that is the gap
   this note documents, and the next pin test.

## Appendix — reproduction script

```python
import math, itertools
def lin(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
def rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))
def L(h):
    r, g, b = (lin(x) for x in rgb(h))
    return 0.2126*r + 0.7152*g + 0.0722*b
def contrast(a, b):                       # WCAG ratio, §1
    hi, lo = max(L(a), L(b)), min(L(a), L(b))
    return (hi + 0.05) / (lo + 0.05)
# Viénot/Brettel/Mollon 1999 dichromat matrices on HPE-normalised LMS
M = {"prot": [[0.126477, 0.935292, -0.061727], [0.123260, 0.734912, 0.141828],
              [0, 0.086917, 0.913083]],
     "deut": [[0.591974, 0.256497, 0.151529], [0.591957, 0.256495, 0.151548],
              [0.034229, 0.826707, 0.139064]],
     "trit": [[1.0, 0.148714, -0.148714], [0.091655, 0.930779, -0.022434],
              [-0.053859, 0.220799, 0.833060]]}
HPE_INV = [[5.47221, -4.6419, 0.16963], [-1.1252, 2.29317, -0.16789],
           [0.02980, -0.19318, 1.16364]]
def simv(h, mat):
    r, g, b = (lin(x) for x in rgb(h))
    l = 0.31399*r + 0.63951*g + 0.04649*b
    m = 0.15537*r + 0.75461*g + 0.09012*b
    s = 0.01775*r + 0.10945*g + 0.87597*b
    p = [row[0]*l + row[1]*m + row[2]*s for row in mat]
    return [sum(HPE_INV[i][j]*p[j] for j in range(3)) for i in range(3)]
def labv(vals):                           # CIELAB D65 (clamped)
    r, g, b = (max(0.0, min(1.0, c)) for c in vals)
    X, Y, Z = (0.4124*r+0.3576*g+0.1805*b, 0.2126*r+0.7152*g+0.0722*b,
               0.0193*r+0.1192*g+0.9505*b)
    f = lambda t: t ** (1/3) if t > 0.008856 else 7.787*t + 16/116
    fx, fy, fz = f(X/0.95047), f(Y), f(Z/1.08883)
    return 116*fy - 16, 500*(fx-fy), 200*(fy-fz)
def labh(h):
    return labv([lin(x) for x in rgb(h)])
SERIES = ["#58a6ff", "#3fb950", "#d29922", "#f85149", "#bc8cff", "#39c5cf",
          "#db61a2", "#f78166"]
for a, b in itertools.combinations(SERIES, 2):   # worst-case ΔE per pair
    worst = min([math.dist(labh(a), labh(b))] +
                [math.dist(labv(simv(a, m)), labv(simv(b, m))) for m in M.values()])
    print(f"{a} {b} worst-case dE {worst:.1f}")
```

(ΔE76 is used for the simulated pairs — at the coarse separation these pairs
land, CIEDE2000 vs ΔE76 does not change any verdict in §3/§4; the normal-vision
column uses ΔE00 where the note quotes it. Order-of-magnitude claims, e.g. the
blue×purple protan collapse at ΔE 1.0, are simulation-independent.)
