# responsive srcset/sizes pairing + auto gate — `site`

Schema `l3-portfolio/responsive-srcset-sizes/v1` · 140 html files · 164 img/source tags · 0 with srcset · 0 with sizes · 0 using auto

Delegated to W104 (not judged here): X3 widths_not_ascending 0 · X4 srcset_without_sizes 0 · X5 sizes_invalid 0

**Clean** — every `sizes` is paired with width descriptors and every `auto` meets its preconditions.

## Cross-corpus read (`tools/`, 33 files)

Same binary, `--root tools` → **rc 1**, 2 errors, both `R1`: `check_srcset_example.html:20`
and `srcset_example.html:21` declare `sizes` over a **density-descriptor** candidate list.
W104 reports these two pages as advisory `Y1 density_only_srcset` only (rc-neutral), so
they shipped clean until now — this is the live proof the axis was unowned, not a
hypothetical. W104's own delegated tally on that root is X3 4 / X4 4 / X5 1, unchanged by
this CLI.

## What this CLI refuses to own

Strictly-ascending `w` descriptors, `srcset`-without-`sizes`, `sizes` grammar and
candidate file existence stay with W104 (`check_srcset_width_audit.py`). The CLI imports
W104's `parse_srcset` / `sizes_error` / `sfw_scan` rather than re-implementing them, and
reports the delegated counts under `delegated_to_w104` on every run.

## Grounding (live, 2026-12-25)

- Spec: *"If an element has a `sizes` attribute present, all image candidate strings for
  that element must have the width descriptor specified."* and the `auto` conditions
  (*source whose parent is `picture`, or an `img`; the `img` must allow auto-sizes;
  the `img`'s `sizes` must be exactly `auto` or start `auto,` with no whitespace before or
  directly after `auto`*) — <https://html.spec.whatwg.org/multipage/images.html>
- `<source sizes='(min-width: 0px) auto'>` is invalid even when lazy —
  <https://github.com/web-platform-tests/wpt/blob/master/html/semantics/embedded-content/the-img-element/sizes/sizes-auto-parsing.html>
- `sizes="auto"` requires `loading="lazy"` —
  <https://markuplint.dev/docs/rules/sizes-auto-requires-lazy-loading>
- Limited availability of `<img sizes="auto" loading="lazy">` —
  <https://web-platform-dx.github.io/web-features-explorer/features/sizes-auto>
