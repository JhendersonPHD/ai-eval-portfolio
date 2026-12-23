# Dialog focus-trap parity audit (W184)

Schema `l3-portfolio/dialog-focus-trap/v1` — pages=1 dialogs=2 findings=7 advisories=3 by_law={"F1": 1, "F2": 1, "F3": 1, "F4": 1, "F5": 1, "F6": 1, "F7": 1}

## defects.html

| # | tag | id | role | aria-modal | labelledby | focusables | close | line |
|---|---|---|---|---|---|---|---|---|
| 0 | div | - | dialog | - | ghost-title | 1 | 1 | 1 |
| 1 | aside | ask | - | true | - | 0 | 0 | 5 |

## Findings

- `F1` defects.html dialog 0 (line 1) — dialog surface lacks aria-modal="true" (role=dialog)
- `F2` defects.html dialog 1 (line 5) — aria-modal on a <aside> that is neither role=dialog nor <dialog>
- `F3` defects.html dialog 1 (line 5) — dialog has neither aria-labelledby nor aria-label
- `F4` defects.html dialog 0 (line 1) — aria-labelledby references id(s) not declared in this document: ghost-title
- `F5` defects.html dialog 1 (line 5) — no focusable close control inside the dialog
- `F6` defects.html dialog 0 (line 1) — 1 close control(s) without an accessible name: <button line 2>
- `F7` defects.html dialog 1 (line 5) — dialog has no focusable descendant

## Advisories

- `A1` defects.html dialog -1 (line 0) — no return-focus evidence (activeElement / lastFocus / focus()) in page script, inline handlers or data-* values
- `A2` defects.html dialog -1 (line 0) — no tab-trap evidence (focusin / keydown / Tab) in page script, inline handlers or data-* values
- `A3` defects.html dialog 0 (line 1) — dialog has no id, so no trigger can reference it via aria-controls

