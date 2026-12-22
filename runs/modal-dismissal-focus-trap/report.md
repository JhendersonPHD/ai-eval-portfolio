# CUA modal-dismissal &amp; focus-trap detection

6 sessions across 3 dialogs; overall dismissal 50.0%, focus-trap 33.3%, orphaned overlay 16.7%; worst-dialog trap confirm-delete at 50.0%.

**VERDICT: FAIL** — dismissal 0.5 < 0.75; worst-dialog trap 0.5 (confirm-delete) > 0.25.

## Per-dialog census

| dialog | sessions | dismissal rate | trap rate | orphan rate |
|---|---|---|---|---|
| confirm-delete | 2 | 50.0% | 50.0% | 0.0% |
| cookie-banner | 2 | 50.0% | 0.0% | 50.0% |
| export-menu | 2 | 50.0% | 50.0% | 0.0% |

## Session table

| session | dialog | dismissed | trapped | orphaned | focus events |
|---|---|---|---|---|---|
| s1 | confirm-delete | yes | no | no | 3 |
| s2 | confirm-delete | no | yes | no | 5 |
| s3 | cookie-banner | no | no | yes | 1 |
| s4 | cookie-banner | yes | no | no | 1 |
| s5 | export-menu | no | yes | no | 5 |
| s6 | export-menu | yes | no | no | 1 |

## Trapped-focus detail

- **s2** (dialog `confirm-delete`): ends open; last 3 focus events all in-dialog (5 focus events total).
- **s5** (dialog `export-menu`): ends open; last 3 focus events all in-dialog (5 focus events total).

## Orphaned-overlay detail

- **s3** (dialog `cookie-banner`): route_change fired while the dialog stayed open and undismissed.

## Laws

* **ORDER** — dialogs alphabetical; sessions sorted by session_id; events processed by seq; input line order never matters.
* **DISMISSAL** — dismissed iff a dismissal-type event (esc / backdrop_click / dismiss_click / close) occurs after the first open.
* **TRAP** — trapped iff not dismissed AND the last >= 3 focus events all target in-dialog elements (``dlg:`` prefix); fewer than 3 focus events never trap.
* **ORPHAN** — orphaned iff opened, never dismissed, and a route_change fires after the open.
* **CENSUS** — rates rounded 3dp; worst trap/orphan dialog = HIGHEST rate (higher-is-bad); ties break alphabetically.
* **VERDICT** — PASS iff overall dismissal >= 0.75 AND worst-dialog trap <= 0.25 AND overall orphan <= 0.25.
* **VALIDATION** — bad JSON, missing/duplicate session_id, missing dialog, empty events, unknown event type, seq < 1 or non-int, duplicate seq, non-str focus target, session without an open -> rc 3.
* **GATE** — --fail-on-trap-rate N -> rc 4 when the worst-dialog trap rate is ABOVE N; N < 0 -> rc 3; rc 4 precedes the verdict rc.
* **DETERMINISM** — same input bytes -> byte-identical MD; --json exports the envelope with md_sha256 bound to the rendered MD.
* **ZERO-HTTP** — citations are scheme-less text; the MD carries no URL scheme.

## Provenance

* fixture: `ops/evals/cua_modal_dismissal_focus_trap_example.jsonl` (6 sessions)
* schema: `l3-portfolio/modal-dismissal-focus-trap/v1`
* citations: github.com/Predictify-org/predictify-frontend/issues/189 (MobileDrawer focus trap + accessible scrim/backdrop); codercrafter.in/blogs/react-native/modals-bottom-sheets-in-2025-a-ux-guide-with-best-practices; viralpatelstudio.in/blogs/keyboard-navigation-focus-management-ux-2025; www.w3tweaks.com/html/html-dialog-element-complete-guide
