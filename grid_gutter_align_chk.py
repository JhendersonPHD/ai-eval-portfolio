#!/usr/bin/env python3
"""Grid gutter alignment validator (Wave 545, mm2) — pure stdlib.

A responsive layout system declares spacing/gutter tokens once and then
re-uses them at every breakpoint. The value of a token grid is that the
numbers stay *commensurate*: gutters, margins and column widths are whole
multiples of a base unit, the derived column width is integral so borders
and hairlines do not land on subpixels, the same base holds across every
breakpoint, and the column count never contradicts the viewport order.
When those invariants drift, two designers' "16px gutter" and a
developer's "15px gutter" quietly diverge and the grid stops aligning.

This module grades a *declared* grid — token scales plus a list of
breakpoint specs — against those invariants. It reads the numbers a
layout spec provides; it does not measure a rendered page.

Distinct from the neighbours in this repo:

* ``tools/check_css_grid_minwidth_overflow_cli.py`` asks one CSS-specific
  question (can ``grid-template-columns`` + gaps ever fit a 320px reflow
  viewport?). It parses stylesheet rules, not token scales.
* ``tools/grid_card_bal_cli.py`` packs cards into rows for even 2/3-column
  parity; it says nothing about token multiples.
* ``typography_scale_chk.py`` / ``font_scale_ratio_chk.py`` own the type
  axis; this owns the *layout* spacing axis.

Public surface: :func:`check_grid` and :func:`format_findings`. Everything
is deterministic (no clock, no filesystem, no randomness) and fail-closed:
unparseable or unsupported inputs raise :class:`InputError` rather than
silently passing.

Laws (``GG`` = Grid Gutter Alignment):

* ``GGA001`` ``off_base``            (warning)  a gutter / margin / declared
       column width, or a spacing token, is not an integer multiple of the
       base unit.
* ``GGA002`` ``fractional_column``   (warning)  the derived column width is
       fractional px — subpixel columns blur hairlines.
* ``GGA003`` ``nonpositive_column``  (error)    the grid formula yields a
       column width <= 0 (the layout cannot exist).
* ``GGA004`` ``content_overflow``    (error)    columns + gutters + margins
       exceed the declared container width.
* ``GGA005`` ``column_narrow``       (warning)  derived column below
       ``min_column_px`` — a touch target / text column too tight to use.
* ``GGA006`` ``gutter_ratio``        (warning)  gutter / column above
       ``max_gutter_ratio`` — the grid is mostly gap.
* ``GGA007`` ``column_width_mismatch`` (error)  a declared column width
       disagrees with the formula beyond ``tolerance``.
* ``GGA008`` ``duplicate_token``     (error)    two spacing tokens resolve
       to the same length — the scale has drifted.
* ``GGA009`` ``columns_non_monotonic`` (error)  a larger viewport declares
       fewer columns than a smaller one.
* ``GGA010`` ``gutter_shrinks``      (warning)  a larger viewport declares
       a smaller gutter than a smaller one.

``ok`` is True when there are no ``error``-severity findings; warnings are
advisory. ``format_findings`` renders the flat finding list to lines.

Citations
  USWDS Layout Grid (12-col / 4-col responsive, gutters + margins as tokens)
    https://designsystem.digital.gov/utilities/layout-grid/
  Spacing & layout tokens on an 8pt base grid
    https://www.css-architecture.com/design-system-token-fundamentals-naming-conventions/spacing-layout-tokens/
  Layout grid tokens: column, gutter, container width
    https://www.dev-toolbox.tech/tools/design-tokens-generator/examples/layout-grid-tokens
  Dell Design System grid (structural foundation, consistent/repeatable)
    https://www.delldesignsystem.com/foundations/grid/
"""
from __future__ import annotations

import math

__all__ = ["check_grid", "format_findings", "InputError"]

_SCHEMA = "l3-portfolio/grid-gutter-align/v1"

# name -> (code, severity)
_LAWS = {
    "off_base": ("GGA001", "warning"),
    "fractional_column": ("GGA002", "warning"),
    "nonpositive_column": ("GGA003", "error"),
    "content_overflow": ("GGA004", "error"),
    "column_narrow": ("GGA005", "warning"),
    "gutter_ratio": ("GGA006", "warning"),
    "column_width_mismatch": ("GGA007", "error"),
    "duplicate_token": ("GGA008", "error"),
    "columns_non_monotonic": ("GGA009", "error"),
    "gutter_shrinks": ("GGA010", "warning"),
}


class InputError(ValueError):
    """Raised for malformed or unsupported grid input."""


# --------------------------------------------------------------------------
# length resolution
# --------------------------------------------------------------------------

def _resolve_length(value, *, root_px, where):
    """Return ``value`` as pixels (float). Fail-closed.

    Accepts a bare number (treated as px) or a ``px``/``rem`` string.
    Rejects bool, other units (%/em/vw/vh/calc/min/max), non-numeric
    strings, and NaN. Zero and negatives are allowed here and vetted by
    callers (margin may be 0; a gutter may not).
    """
    if isinstance(value, bool):
        raise InputError(f"{where}: length must be a number or px/rem string, "
                         f"got bool {value!r}")
    if isinstance(value, (int, float)):
        if not math.isfinite(value):
            raise InputError(f"{where}: non-finite length {value!r}")
        px = float(value)
    elif isinstance(value, str):
        text = value.strip().lower()
        if not text:
            raise InputError(f"{where}: empty length string")
        if text.endswith("px"):
            number, unit = text[:-2], "px"
        elif text.endswith("rem"):
            number, unit = text[:-3], "rem"
        elif text.endswith(("em", "%", "vw", "vh", "vmin", "vmax", "pt")):
            raise InputError(f"{where}: unsupported unit in {value!r} "
                             f"(only px and rem lengths are grid-safe)")
        else:
            raise InputError(f"{where}: length string {value!r} needs a px or "
                             f"rem unit")
        number = number.strip()
        try:
            magnitude = float(number)
        except ValueError:
            raise InputError(f"{where}: cannot parse number from {value!r}")
        if not math.isfinite(magnitude):
            raise InputError(f"{where}: non-finite length {value!r}")
        px = magnitude * root_px if unit == "rem" else magnitude
    else:
        raise InputError(f"{where}: length must be a number or px/rem string, "
                         f"got {type(value).__name__}")
    return px


def _is_multiple(px, base, tol):
    """True when ``px`` is an integer multiple of ``base`` within ``tol``."""
    if base <= 0:
        return True
    nearest = round(px / base) * base
    return abs(px - nearest) <= tol


# --------------------------------------------------------------------------
# spec normalisation
# --------------------------------------------------------------------------

def _norm_columns(value, where):
    if isinstance(value, bool) or not isinstance(value, int):
        raise InputError(f"{where}: columns must be a positive integer, "
                         f"got {value!r}")
    if value <= 0:
        raise InputError(f"{where}: columns must be positive, got {value}")
    return value


_SPEC_KEYS = frozenset(
    {"name", "viewport", "columns", "gutter", "margin", "container",
     "column_width"}
)


def _as_spec_list(specs):
    """Normalise ``specs`` (list of dicts, or dict name->spec) into a list."""
    if isinstance(specs, dict):
        out = []
        for key, body in specs.items():
            if not isinstance(body, dict):
                raise InputError(f"spec {key!r}: entry must be a mapping")
            entry = dict(body)
            entry.setdefault("name", key)
            _check_spec_keys(entry, f"spec {key!r}")
            out.append(entry)
        return out
    if isinstance(specs, (list, tuple)):
        out = []
        for index, body in enumerate(specs):
            if not isinstance(body, dict):
                raise InputError(f"spec #{index}: entry must be a mapping")
            entry = dict(body)
            _check_spec_keys(entry, f"spec #{index}")
            out.append(entry)
        # Auto-names come from canonical value order, never input order,
        # so reports are identical for permuted input.
        rankable = sorted(
            range(len(out)),
            key=lambda i: _signature(out[i]),
        )
        for rank, i in enumerate(rankable, start=1):
            out[i].setdefault("name", f"spec{rank}")
        return out
    raise InputError(f"specs must be a list or dict, got "
                     f"{type(specs).__name__}")


def _check_spec_keys(entry, where):
    """Reject unknown spec keys — a typo'd knob must not pass silently."""
    unknown = sorted(set(entry) - _SPEC_KEYS)
    if unknown:
        raise InputError(f"{where}: unknown key(s) {unknown}; allowed "
                         f"{sorted(_SPEC_KEYS)}")


def _signature(entry):
    """Stable sort key for one spec mapping (order-independent naming)."""
    return (
        repr(entry.get("viewport")),
        repr(entry.get("columns")),
        repr(entry.get("gutter")),
        repr(entry.get("margin")),
        repr(entry.get("container")),
        repr(entry.get("column_width")),
    )


# --------------------------------------------------------------------------
# finding helpers
# --------------------------------------------------------------------------

def _mk(findings, law, spec, viewport, detail):
    code, severity = _LAWS[law]
    findings.append({
        "code": code,
        "law": law,
        "severity": severity,
        "spec": spec,
        "viewport": viewport,
        "detail": detail,
    })


def _round(value):
    # two decimals keeps JSON tidy without hiding subpixel drift.
    return round(value + 0.0, 2)


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

def check_grid(specs, tokens=None, *, base_unit=8.0, root_px=16.0,
               tolerance=0.01, min_column_px=44.0, max_gutter_ratio=0.35):
    """Validate a responsive grid's column/gutter token consistency.

    ``specs`` — list or dict of breakpoint specs, each mapping supporting:

      ``viewport``     number, CSS px (required; also the default container)
      ``columns``      positive integer (required)
      ``gutter``       px/rem length (required) — inter-column gap
      ``margin``       px/rem length (default ``0``) — outer side margin
      ``container``    px/rem length (default = ``viewport``) — available width
      ``column_width`` px/rem length (optional) — a declared column width to
                       cross-check against the formula
      ``name``         str (default = key / index) — the spec label

    ``tokens`` — optional mapping of spacing-token name -> px/rem length.
    Every token is checked against ``base_unit`` and for duplicates.

    ``base_unit`` — the grid base (default 8px). A spacing value is on-grid
    when it is an integer multiple of it.
    ``root_px``   — root font size for ``rem`` resolution (default 16).
    ``tolerance`` — slack, in px, for integral/match comparisons.
    ``min_column_px`` / ``max_gutter_ratio`` — readability knobs.

    Returns a report dict::

      {schema, base_unit, ok, counts:{errors, warnings},
       findings:[...], matrix:[{name, viewport, columns, gutter_px,
        margin_px, container_px, column_px, content_px, gutter_ratio,
        on_base}]}

    Findings are sorted by (viewport, code, spec). Input is never mutated.
    Raises :class:`InputError` on malformed input.
    """
    for knob, value in (("base_unit", base_unit), ("root_px", root_px),
                        ("tolerance", tolerance),
                        ("min_column_px", min_column_px),
                        ("max_gutter_ratio", max_gutter_ratio)):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise InputError(f"{knob} must be a number, got {value!r}")
        if value < 0:
            raise InputError(f"{knob} must be non-negative, got {value}")
    if base_unit <= 0:
        raise InputError(f"base_unit must be positive, got {base_unit}")
    if root_px <= 0:
        raise InputError(f"root_px must be positive, got {root_px}")

    entries = _as_spec_list(specs)
    if not entries:
        raise InputError("specs must not be empty")

    findings = []
    matrix = []
    seen_names = set()
    for index, entry in enumerate(entries):
        name = entry["name"]
        if not isinstance(name, str) or not name:
            raise InputError(f"spec #{index}: name must be a non-empty string")
        if name in seen_names:
            raise InputError(f"spec #{index}: duplicate name {name!r}")
        seen_names.add(name)

        if "viewport" not in entry:
            raise InputError(f"spec {name!r}: viewport is required")
        viewport = entry["viewport"]
        if isinstance(viewport, bool) or not isinstance(viewport, (int, float)):
            raise InputError(f"spec {name!r}: viewport must be a number, "
                             f"got {viewport!r}")
        if not math.isfinite(viewport) or viewport <= 0:
            raise InputError(f"spec {name!r}: viewport must be a finite "
                             f"positive number, got {viewport!r}")
        viewport = float(viewport)

        if "columns" not in entry:
            raise InputError(f"spec {name!r}: columns is required")
        columns = _norm_columns(entry["columns"], f"spec {name!r}")

        if "gutter" not in entry:
            raise InputError(f"spec {name!r}: gutter is required")
        gutter = _resolve_length(entry["gutter"], root_px=root_px,
                                 where=f"spec {name!r} gutter")
        if gutter <= 0:
            raise InputError(f"spec {name!r}: gutter must be positive, "
                             f"got {entry['gutter']!r}")

        margin = _resolve_length(entry.get("margin", 0), root_px=root_px,
                                 where=f"spec {name!r} margin")
        if margin < 0:
            raise InputError(f"spec {name!r}: margin must be non-negative, "
                             f"got {entry['margin']!r}")

        if "container" in entry:
            container = _resolve_length(entry["container"], root_px=root_px,
                                        where=f"spec {name!r} container")
        else:
            container = viewport
        if container <= 0:
            raise InputError(f"spec {name!r}: container must be positive")

        # ---- per-spec token multiples ----------------------------------
        for label, px in (("gutter", gutter), ("margin", margin)):
            if not _is_multiple(px, base_unit, tolerance):
                _mk(findings, "off_base", name, viewport,
                    f"{label} {_round(px)}px is not a multiple of "
                    f"{_round(base_unit)}px base")

        # ---- derived column width --------------------------------------
        gutters_total = (columns - 1) * gutter
        available = container - 2 * margin - gutters_total
        derived = available / columns

        declared = None
        if "column_width" in entry:
            declared = _resolve_length(entry["column_width"],
                                       root_px=root_px,
                                       where=f"spec {name!r} column_width")
            if declared <= 0:
                raise InputError(f"spec {name!r}: column_width must be "
                                 f"positive, got {entry['column_width']!r}")
            if not _is_multiple(declared, base_unit, tolerance):
                _mk(findings, "off_base", name, viewport,
                    f"column_width {_round(declared)}px is not a multiple of "
                    f"{_round(base_unit)}px base")

        effective = declared if declared is not None else derived

        if derived <= tolerance:
            _mk(findings, "nonpositive_column", name, viewport,
                f"derived column width {_round(derived)}px <= 0 for "
                f"{columns} columns / {_round(gutter)}px gutters / "
                f"{_round(container)}px container")
        elif declared is not None:
            if abs(declared - derived) > tolerance:
                _mk(findings, "column_width_mismatch", name, viewport,
                    f"declared column_width {_round(declared)}px != formula "
                    f"{_round(derived)}px (delta {_round(abs(declared-derived))}px)")
        else:
            # integral-px check only for derived columns; a designer's
            # rounded declared column is intentionally on_base.
            if not _is_multiple(effective, 1.0, tolerance):
                _mk(findings, "fractional_column", name, viewport,
                    f"derived column width {_round(effective)}px is not a "
                    f"whole number of px — subpixel drift")

        # ---- content overflow ------------------------------------------
        content_px = columns * effective + gutters_total + 2 * margin
        if content_px > container + tolerance:
            _mk(findings, "content_overflow", name, viewport,
                f"content {_round(content_px)}px exceeds container "
                f"{_round(container)}px by {_round(content_px - container)}px")

        # ---- readability -----------------------------------------------
        if effective > tolerance and effective < min_column_px:
            _mk(findings, "column_narrow", name, viewport,
                f"column width {_round(effective)}px below min "
                f"{_round(min_column_px)}px")
        if effective > tolerance:
            ratio = gutter / effective
            if ratio > max_gutter_ratio + tolerance:
                _mk(findings, "gutter_ratio", name, viewport,
                    f"gutter/column ratio {round(ratio, 3)} exceeds "
                    f"{max_gutter_ratio}")
        else:
            ratio = None
        matrix.append({
            "name": name,
            "viewport": _round(viewport),
            "columns": columns,
            "gutter_px": _round(gutter),
            "margin_px": _round(margin),
            "container_px": _round(container),
            "column_px": _round(effective),
            "content_px": _round(content_px),
            "gutter_ratio": round(ratio, 3) if ratio is not None else None,
            "on_base": (_is_multiple(gutter, base_unit, tolerance)
                        and _is_multiple(margin, base_unit, tolerance)),
        })

    # ---- spacing token scale -------------------------------------------
    token_rows = []
    if tokens is not None:
        if not isinstance(tokens, dict):
            raise InputError(f"tokens must be a mapping, got "
                             f"{type(tokens).__name__}")
        by_px = {}
        for tok_name, tok_val in sorted(tokens.items()):
            if not isinstance(tok_name, str) or not tok_name:
                raise InputError("token names must be non-empty strings")
            px = _resolve_length(tok_val, root_px=root_px,
                                 where=f"token {tok_name!r}")
            if px <= 0:
                raise InputError(f"token {tok_name!r}: must be positive, "
                                 f"got {tok_val!r}")
            if not _is_multiple(px, base_unit, tolerance):
                _mk(findings, "off_base", f"token:{tok_name}", None,
                    f"spacing token {tok_name!r} = {_round(px)}px is not a "
                    f"multiple of {_round(base_unit)}px base")
            by_px.setdefault(round(px, 6), []).append(tok_name)
            token_rows.append({"name": tok_name, "px": _round(px)})
        for px_val, names in sorted(by_px.items()):
            if len(names) > 1:
                _mk(findings, "duplicate_token", f"tokens:{','.join(names)}",
                    None,
                    f"tokens {names} all resolve to {_round(px_val)}px — the "
                    f"spacing scale has duplicate steps")

    # ---- cross-breakpoint ordering -------------------------------------
    ordered = sorted(range(len(matrix)),
                     key=lambda i: (matrix[i]["viewport"], matrix[i]["name"]))
    prev = None
    for i in ordered:
        cur = matrix[i]
        if prev is not None and cur["viewport"] > prev["viewport"]:
            if cur["columns"] < prev["columns"]:
                _mk(findings, "columns_non_monotonic", cur["name"],
                    cur["viewport"],
                    f"{cur['name']}@{_round(cur['viewport'])}px declares "
                    f"{cur['columns']} columns but smaller "
                    f"{prev['name']}@{_round(prev['viewport'])}px declares "
                    f"{prev['columns']}")
            if cur["gutter_px"] < prev["gutter_px"] - tolerance:
                _mk(findings, "gutter_shrinks", cur["name"], cur["viewport"],
                    f"{cur['name']}@{_round(cur['viewport'])}px gutter "
                    f"{_round(cur['gutter_px'])}px is smaller than "
                    f"{prev['name']}@{_round(prev['viewport'])}px "
                    f"{_round(prev['gutter_px'])}px")
        if prev is None or cur["viewport"] > prev["viewport"]:
            prev = cur

    findings.sort(key=lambda f: (-1 if f["viewport"] is None else f["viewport"],
                                 f["code"], f["spec"]))
    errors = sum(1 for f in findings if f["severity"] == "error")
    warnings = sum(1 for f in findings if f["severity"] == "warning")
    return {
        "schema": _SCHEMA,
        "base_unit": _round(base_unit),
        "ok": errors == 0,
        "counts": {"errors": errors, "warnings": warnings},
        "findings": findings,
        "matrix": matrix,
        "tokens": token_rows,
    }


def format_findings(report):
    """Render ``check_grid`` output to deterministic text lines."""
    lines = [
        f"grid-gutter-align base={report['base_unit']}px "
        f"ok={report['ok']} errors={report['counts']['errors']} "
        f"warnings={report['counts']['warnings']}",
    ]
    for f in report["findings"]:
        vp = "-" if f["viewport"] is None else f"{f['viewport']}px"
        lines.append(f"[{f['code']} {f['severity']}] {f['spec']} @{vp}: "
                     f"{f['detail']}")
    if not report["findings"]:
        lines.append("no findings — grid tokens stay on-base and consistent "
                     "across specs")
    return "\n".join(lines)
