# Interactive-media keyboard parity audit (W182)

Schema `l3-portfolio/keyboard-parity-audit/v1` — pages=2 findings=6 advisories=1 by_law={"E1": 1, "L1": 3, "T1": 2}

| page | controls | unnamed | tabindex | surfaces | Esc documented | Esc handler |
|---|---|---|---|---|---|---|
| clean.html | 3 | 0 | 0 | 1 | yes | yes |
| defects.html | 4 | 3 | 3 | 1 | NO | yes |

## Findings

- `E1` defects.html:5 `<aside>` — 1 dismissible surface(s); visible text never mentions Escape
- `L1` defects.html:8 `<a>` — <a> has no aria-label, aria-labelledby, text or title
- `L1` defects.html:6 `<button>` — <button> has no aria-label, aria-labelledby, text or title
- `L1` defects.html:7 `<video>` — <video> has no aria-label, aria-labelledby, text or title
- `T1` defects.html:10 `<div>` — tabindex=3 reorders the document tab sequence
- `T1` defects.html:11 `<div>` — tabindex='foo' is not an integer

## Advisories

- `A2` defects.html:12 `<button>` — tabindex=-1 removes a control from the tab order

