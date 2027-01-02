#!/usr/bin/env python3
"""mm2_palette_ct_ok.py — Wave 572 (mm2, 2027-01-02): categorical chart
palette distinguishability IN GREYSCALE, on both grey transforms that
actually exist in the wild.

Schema ``l3-portfolio/mm2-palette-ct/v1``. Pure stdlib, offline, read-only,
NO CLOCK, byte-deterministic.

WHY TWO TRANSFORMS
------------------
"Does this palette survive greyscale?" has two different answers, because
two different desaturations exist and they do not agree:

* **CSS ``filter: grayscale(1)``** — the screen path (a print stylesheet,
  a "no colour" toggle, an OS-level desaturation, a screenshot pipeline).
  Filter Effects Module Level 1 §13.1.1 builds the shorthand from an
  ``feColorMatrix`` whose rows use the Rec.709 luma coefficients
  0.2126 / 0.7152 / 0.0722 (verified verbatim in the 1 January 2027 ED),
  and the §10 note states that "The color-interpolation-filters property
  has no effect on filter functions, which operate in the sRGB color
  space" (§5 says the same normatively: "Filter Functions must operate in
  the sRGB color space"). So the coefficients are applied to the
  **sRGB-encoded** channel values, not to linear light.
  <https://drafts.csswg.org/filter-effects-1/> (read 2027-01-02; the
  ``drafts.fxtf.org`` host now serves only a "Moved to" stub)

  MEASURED, not inferred.  Chromium 149.0.7827.0 (Playwright, arm64),
  2027-01-02: 18 opaque swatches with ``filter: grayscale(1)``, rendered
  to a screenshot and read back as pixels. Every swatch came back
  R == G == B, and every grey landed within **0.49 of an 8-bit step** of
  ``0.2126R + 0.7152G + 0.0722B`` on the ENCODED channels, while the
  linear-light prediction missed by up to **72.96** steps
  (``#808080``: measured 128, encoded prediction 128.0, linear-light
  prediction 55.04). The spec reading and the engine agree. The residual
  sub-step delta is rounding inside the compositor; it is why ``grey_srgb``
  returns an exact ``Fraction`` instead of a float.

* **Print / photocopier grey** — the paper path. A greyscale conversion
  in a print pipeline operates on **linear light**, i.e. WCAG relative
  luminance (IEC 61966-2-1 linearisation, breakpoint 0.04045). That is
  what ``palette_contrast_qa.relative_luminance`` /
  ``contrast_ratio`` already compute, and what
  ``mm2_chart_palette_ok`` law A1 grades.

The two disagree on real palettes: ``#E69F00`` (Okabe-Ito orange) and
``#56B4E9`` (sky blue) sit 1.007 apart under the CSS transform and 1.025
apart under linear light — both merges, but ``#009E73`` vs ``#0072B2``
is 1.251 on screen and 1.516 on paper, and ``#2ca02c`` vs ``#1f77b4`` is
1.190 vs 1.417. A palette can pass one and fail the other, and a palette
can even change its **dark-to-light ORDER** between the two (measured:
8 rank inversions inside the six-colour ggplot2 default, 3 inside
d3 ``schemeCategory10``, 1 inside Okabe-Ito).

LAWS
----
  PC01_grey_collision    ERROR     a pair whose grey contrast ratio is
      below ``--hard`` (default 1.10) under EITHER transform: the two
      series are the same grey, and no legend order, marker or label
      rescues a reader who cannot see the swatches apart at all.
  PC02_rank_inversion    WARN      the two transforms disagree about
      which of the pair is darker (sign of the grey difference flips).
      A reader who learned "the darker swatch is series X" from the
      screen is told the opposite by the printed figure.
  PC03_grey_weak         WARN      a pair below ``--soft`` (default 1.25)
      but at or above ``--hard``: readable when adjacent, marginal in a
      legend column or a thin line.
  PC04_single_series     ADVISORY  a one-colour palette: every pair law is
      vacuous, reported so a census shows it rather than reading as a
      clean pass.

SEVERITY IS A CHOICE, AND HERE IS THE ARGUMENT
----------------------------------------------
``mm2_chart_palette_ok`` (W555) deliberately made its greyscale law A1 an
ADVISORY at ``GRAY_RATIO = 1.9``, on the grounds that WCAG SC 1.4.1
("Use of Color", <https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html>)
asks for a non-colour channel — pattern, marker, direct label — rather
than for a recolour. This module does not contradict that: its floors sit
far below 1.9 and mean something different.

SC 1.4.1's own text (verified verbatim 2027-01-02) is what licenses a
luminance law at all: "If information is conveyed through the use of
colors that have a significant difference in lightness, then this counts
as an additional visual distinction, as long as the difference in
relative luminance between the colors leads to a contrast ratio of 3:1
or greater." Chart series are exactly the "colour within an image"
situation, whose sufficient techniques are G111 (colour **and pattern**)
and G14 (text), and whose named chart failure is F13. Both floors here
are far below that 3:1 line on purpose — see the next bullet.

* ``--soft`` 1.25 and ``--hard`` 1.10 describe **near-identity**, not
  "leans on hue". At 1.10 the two swatches are the same grey to within
  the tolerance of a legend key; the non-colour channel SC 1.4.1 asks for
  is then the ONLY channel left, so the pair is reported as an ERROR
  because the palette alone cannot carry the distinction.
* The linear axis here is numerically identical to W555's A1 input
  (``contrast_ratio`` on relative luminance), so the two tools are NOT
  additive and this module must not be read as a second, stricter A1.
  Measured over all 23,220 pairs of a 216-colour 6x6x6 sRGB grid:
  of the 3,177 pairs this module convicts at ``--hard``, W555 already
  raises A1 (advisory) on 2,774 (87.3%) and an E-law ERROR on 320 (10.1%);
  **83 pairs (2.6%) draw nothing from W555 at all** — e.g.
  ``#003333`` / ``#6600ff`` is 1.001 apart under CSS grayscale but 1.978
  apart in relative luminance, so A1's 1.9 floor passes it. Those, plus
  every PC02 rank inversion (1,429 pairs in the same grid, 76 of them
  invisible to W555), are the genuine increment. The sRGB axis is the
  reason this module exists; the linear axis is a cross-check.

NOT CONVICTED HERE (owned elsewhere)
------------------------------------
  * simulated colour-vision deficiency — ``chart_color_cvd_chk``,
    ``tools/cvd_palette_chk``, ``tools/colorblind_pair_cli``
  * mark-vs-background contrast on a canvas — ``palette_luma_cli``,
    ``palette_contrast_qa`` law 1
  * OKLab hue / chroma / lightness distinctness in colour —
    ``mm2_chart_palette_ok`` (E1, E2, A2, A3)
  * sequential / diverging ramp monotonicity — ``mm2_chart_palette_ok``
    (E3, E4)

Colour PARSING is not re-derived: ``parse_palette`` (which itself calls
``parse_hex`` / ``to_hex`` and enforces ``MAX_SERIES`` and the
duplicate-colour rule) and ``relative_luminance`` come from
``palette_contrast_qa`` — the same one-source-of-truth pattern
``chart_color_cvd_chk`` already follows. A ``PaletteQAError`` from that
module is re-raised as ``PaletteCTError`` so callers see one error type.

INPUT SHAPES (whatever ``parse_palette`` accepts)
------------------------------------------------
  ``["#1f6feb", "#bf3989"]``
  ``{"leader": "#1f6feb", "challenger": "#bf3989"}``
  ``{"series": ["#1f6feb", {"name": "leader", "color": "#1f6feb"}]}``

EXIT CODES
----------
  0  no errors (warnings and advisories allowed)
  1  at least one ERROR, or any warning under ``--strict``
  2  usage / bounds / bad input — an input fault, never a verdict

Importable: ``grey_srgb``, ``grey_linear``, ``grey_ratio``,
``parse_entries``, ``analyse_pair``, ``grade_entries``, ``grade_json``,
``grade_file``, ``to_json``, ``format_report``, ``main``.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Dict, List, Optional, Sequence, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from palette_contrast_qa import (  # noqa: E402
    PaletteQAError, parse_palette, relative_luminance)

SCHEMA = "l3-portfolio/mm2-palette-ct/v1"
TOOL_NAME = "mm2_palette_ct_ok"
VERSION = "1.0.0"

ERROR_LAWS = ("PC01_grey_collision",)
WARNING_LAWS = ("PC02_rank_inversion", "PC03_grey_weak")
ADVISORY_LAWS = ("PC04_single_series",)
ALL_LAWS = ERROR_LAWS + WARNING_LAWS + ADVISORY_LAWS

__all__ = [
    "SCHEMA", "TOOL_NAME", "VERSION", "ERROR_LAWS", "WARNING_LAWS",
    "ADVISORY_LAWS", "ALL_LAWS", "COEF", "DEFAULT_HARD", "DEFAULT_SOFT",
    "PaletteCTError", "Finding", "PairRow", "Report", "grey_srgb",
    "grey_linear", "grey_ratio", "parse_entries", "analyse_pair",
    "grade_entries", "grade_json", "grade_file", "to_json", "format_report",
    "main",
]

#: Rec.709 luma coefficients, exactly as the filter-effects grayscale
#: matrix writes them (three decimals, so exactly representable as
#: rationals).  ``Fraction("0.2126")`` keeps the sRGB axis exact; no
#: binary-float ghost can move a pair across a floor.
COEF: Tuple[Fraction, Fraction, Fraction] = (
    Fraction("0.2126"), Fraction("0.7152"), Fraction("0.0722"))

#: Below this grey contrast ratio the two swatches are the same grey.
DEFAULT_HARD = Fraction("1.10")
#: Below this the pair is marginal in a legend column or a thin line.
DEFAULT_SOFT = Fraction("1.25")

MAX_FILE_BYTES = 1 * 1024 * 1024
_BANNED_ROOTS = ("/home/jonathon/ZWork", "/home/jonathon/Probate")


class PaletteCTError(ValueError):
    """Input no grey budget can be computed from (never a verdict)."""


#: One series exactly as ``palette_contrast_qa.parse_palette`` returns it.
Entry = Tuple[str, str, Tuple[int, int, int]]


# --------------------------------------------------------------------------
# the two grey transforms
# --------------------------------------------------------------------------

def grey_srgb(rgb: Sequence[int]) -> Fraction:
    """CSS ``filter: grayscale(1)`` grey in [0, 1], exact.

    Filter Effects §13.1.1 applies the 0.2126/0.7152/0.0722 matrix, and
    §10 says filter functions operate in the sRGB color space — so the
    coefficients multiply the **encoded** 8-bit channels.  Returned as a
    ``Fraction`` because every term is an exact decimal over 255.
    """
    if len(rgb) != 3:
        raise PaletteCTError("rgb must hold 3 channels, got %r" % (rgb,))
    total = Fraction(0)
    for coef, channel in zip(COEF, rgb):
        if not isinstance(channel, int) or isinstance(channel, bool):
            raise PaletteCTError("channel must be an int, got %r"
                                 % (channel,))
        if not 0 <= channel <= 255:
            raise PaletteCTError("channel out of 0..255: %r" % (channel,))
        total += coef * Fraction(channel, 255)
    return total


def grey_linear(rgb: Sequence[int]) -> float:
    """Print / photocopier grey in [0, 1]: WCAG relative luminance.

    Delegates to ``palette_contrast_qa.relative_luminance`` so the linear
    axis is numerically the SAME quantity ``mm2_chart_palette_ok`` law A1
    grades; this module never forks the linearisation.
    """
    return relative_luminance(tuple(rgb))


def grey_ratio(a: Any, b: Any) -> Any:
    """WCAG contrast ratio between two grey luminances.

    ``Fraction`` in, ``Fraction`` out (the sRGB axis stays exact); a float
    argument yields a float.
    """
    hi, lo = (a, b) if a >= b else (b, a)
    return (hi + Fraction(1, 20)) / (lo + Fraction(1, 20))


# --------------------------------------------------------------------------
# data model
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Finding:
    code: str
    severity: str
    kind: str
    detail: str
    pair: Optional[Tuple[str, str]] = None


@dataclass(frozen=True)
class PairRow:
    name_a: str
    hex_a: str
    name_b: str
    hex_b: str
    grey_srgb_a: Fraction
    grey_srgb_b: Fraction
    grey_linear_a: float
    grey_linear_b: float
    ratio_srgb: Fraction
    ratio_linear: float
    worst_ratio: Any
    worst_axis: str
    inverted: bool

    @property
    def subject(self) -> str:
        return "%s/%s" % (self.name_a, self.name_b)


@dataclass
class Report:
    entries: List[Entry] = field(default_factory=list)
    pairs: List[PairRow] = field(default_factory=list)
    findings: List[Finding] = field(default_factory=list)
    hard: Fraction = DEFAULT_HARD
    soft: Fraction = DEFAULT_SOFT

    @property
    def errors(self) -> List[Finding]:
        return [f for f in self.findings if f.code in ERROR_LAWS]

    @property
    def warnings(self) -> List[Finding]:
        return [f for f in self.findings if f.code in WARNING_LAWS]

    @property
    def advisories(self) -> List[Finding]:
        return [f for f in self.findings if f.code in ADVISORY_LAWS]

    def rank_srgb(self) -> List[str]:
        """Series names darkest -> lightest under the CSS transform."""
        return [e[0] for e in sorted(self.entries,
                                     key=lambda e: (grey_srgb(e[2]), e[0]))]

    def rank_linear(self) -> List[str]:
        """Series names darkest -> lightest under print grey."""
        return [e[0] for e in sorted(self.entries,
                                     key=lambda e: (grey_linear(e[2]), e[0]))]


# --------------------------------------------------------------------------
# input
# --------------------------------------------------------------------------

def parse_entries(obj: Any) -> List[Entry]:
    """Any ``parse_palette`` shape -> ``[(name, hex, rgb), ...]``.

    Re-raises ``PaletteQAError`` (duplicate colour, bad hex, empty or
    oversized palette) as ``PaletteCTError``.
    """
    try:
        return parse_palette(obj)
    except PaletteQAError as exc:
        raise PaletteCTError(str(exc)) from exc


def _threshold(value: Any, what: str) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, float,
                                                         Fraction)):
        raise PaletteCTError("%s must be a number, got %r" % (what, value))
    if isinstance(value, Fraction):
        num = value
    else:
        if value != value or value in (float("inf"), float("-inf")):
            raise PaletteCTError("%s must be finite, got %r" % (what, value))
        num = Fraction(str(value))
    if num < 1:
        raise PaletteCTError("%s must be >= 1, got %r" % (what, value))
    return num


def _bounds(hard: Any, soft: Any) -> Tuple[Fraction, Fraction]:
    hard_f = _threshold(hard, "--hard")
    soft_f = _threshold(soft, "--soft")
    if soft_f < hard_f:
        raise PaletteCTError("--soft (%s) must be >= --hard (%s)"
                             % (_num(soft_f), _num(hard_f)))
    return hard_f, soft_f


# --------------------------------------------------------------------------
# pair analysis
# --------------------------------------------------------------------------

def analyse_pair(entry_a: Entry, entry_b: Entry) -> PairRow:
    """One unordered pair -> both grey ratios, the worse axis, inversion."""
    (name_a, hex_a, rgb_a) = entry_a
    (name_b, hex_b, rgb_b) = entry_b
    gs_a, gs_b = grey_srgb(rgb_a), grey_srgb(rgb_b)
    gl_a, gl_b = grey_linear(rgb_a), grey_linear(rgb_b)
    ratio_srgb = grey_ratio(gs_a, gs_b)
    ratio_linear = grey_ratio(gl_a, gl_b)
    if ratio_srgb <= ratio_linear:
        worst_ratio, worst_axis = ratio_srgb, "srgb"
    else:
        worst_ratio, worst_axis = ratio_linear, "linear"
    inverted = ((gs_a - gs_b) * (gl_a - gl_b)) < 0
    return PairRow(
        name_a=name_a, hex_a=hex_a, name_b=name_b, hex_b=hex_b,
        grey_srgb_a=gs_a, grey_srgb_b=gs_b, grey_linear_a=gl_a,
        grey_linear_b=gl_b, ratio_srgb=ratio_srgb, ratio_linear=ratio_linear,
        worst_ratio=worst_ratio, worst_axis=worst_axis, inverted=inverted)


def _num(value: Any, places: int = 4) -> str:
    """Shortest honest decimal for a Fraction or a float."""
    if isinstance(value, Fraction):
        for k in range(places + 1):
            scaled = value * (10 ** k)
            if scaled.denominator == 1:
                digits = str(abs(scaled.numerator)).rjust(k + 1, "0")
                sign = "-" if scaled.numerator < 0 else ""
                if k == 0:
                    return sign + digits
                return "%s%s.%s" % (sign, digits[:-k], digits[-k:])
        return "%.*f" % (places, float(value))
    return "%.*f" % (places, float(value))


def grade_entries(entries: Sequence[Entry], *,
                  hard: Any = DEFAULT_HARD,
                  soft: Any = DEFAULT_SOFT) -> Report:
    """Every unordered pair -> findings.  Never guesses a colour."""
    hard_f, soft_f = _bounds(hard, soft)
    rows: List[PairRow] = []
    findings: List[Finding] = []
    for i in range(len(entries)):
        for j in range(i + 1, len(entries)):
            row = analyse_pair(entries[i], entries[j])
            rows.append(row)
            pair = (row.name_a, row.name_b)
            detail = ("%s (%s) vs %s (%s): grey ratio %.3f under CSS "
                      "grayscale(1) (sRGB), %.3f under print grey (linear "
                      "light)" % (row.name_a, row.hex_a, row.name_b,
                                  row.hex_b, float(row.ratio_srgb),
                                  row.ratio_linear))
            if row.worst_ratio < hard_f:
                findings.append(Finding(
                    "PC01_grey_collision", "error", "grey_collision",
                    detail + " — worst axis %s is below the hard floor %s: "
                    "the two series are the same grey, so a non-colour "
                    "channel (pattern, marker, direct label) is the only "
                    "one left (WCAG SC 1.4.1)"
                    % (row.worst_axis, _num(hard_f)), pair))
            elif row.worst_ratio < soft_f:
                findings.append(Finding(
                    "PC03_grey_weak", "warning", "grey_weak",
                    detail + " — worst axis %s is below the soft floor %s: "
                    "readable side by side, marginal in a legend column or "
                    "a thin line" % (row.worst_axis, _num(soft_f)), pair))
            if row.inverted:
                findings.append(Finding(
                    "PC02_rank_inversion", "warning", "rank_inversion",
                    "%s (%s) vs %s (%s): the transforms disagree on which is "
                    "darker — CSS grayscale grey %s vs %s, print grey %.4f "
                    "vs %.4f. A reader who learned the order from the screen "
                    "is told the opposite by the printed figure"
                    % (row.name_a, row.hex_a, row.name_b, row.hex_b,
                       _num(row.grey_srgb_a), _num(row.grey_srgb_b),
                       row.grey_linear_a, row.grey_linear_b), pair))
    if len(entries) == 1:
        findings.append(Finding(
            "PC04_single_series", "advisory", "single_series",
            "one-colour palette %r (%s): every pair law is vacuous — this is "
            "a clean pass over zero pairs, not evidence of distinctness"
            % (entries[0][0], entries[0][1])))
    findings.sort(key=lambda f: (f.code, f.pair or ()))
    return Report(entries=list(entries), pairs=rows, findings=findings,
                   hard=hard_f, soft=soft_f)


def grade_json(obj: Any, *, hard: Any = DEFAULT_HARD,
               soft: Any = DEFAULT_SOFT) -> Report:
    """A parsed palette document -> a ``Report``."""
    return grade_entries(parse_entries(obj), hard=hard, soft=soft)


def grade_file(path: str, *, hard: Any = DEFAULT_HARD,
               soft: Any = DEFAULT_SOFT) -> Report:
    """A JSON palette file -> a ``Report``; banned roots are input errors.

    Every filesystem fault (absent, unreadable, oversized, unparsable)
    surfaces as ``PaletteCTError`` — an input fault, never a verdict.
    """
    real = os.path.realpath(path)
    for banned in _BANNED_ROOTS:
        if real == banned or real.startswith(banned + os.sep):
            raise PaletteCTError("refusing to read inside a banned root: %s"
                                 % (path,))
    try:
        size = os.path.getsize(real)
    except OSError as exc:
        raise PaletteCTError("cannot stat palette file %s: %s"
                             % (path, exc)) from exc
    if size > MAX_FILE_BYTES:
        raise PaletteCTError("palette file exceeds %d bytes: %s"
                             % (MAX_FILE_BYTES, path))
    try:
        with open(real, "r", encoding="utf-8") as handle:
            obj = json.load(handle)
    except (OSError, ValueError) as exc:
        raise PaletteCTError("cannot read palette file %s: %s"
                             % (path, exc)) from exc
    return grade_json(obj, hard=hard, soft=soft)


# --------------------------------------------------------------------------
# reporting
# --------------------------------------------------------------------------

def to_json(report: Report, strict: bool = False) -> str:
    counts: Dict[str, int] = {}
    for finding in report.findings:
        counts[finding.code] = counts.get(finding.code, 0) + 1
    payload = {
        "schema": SCHEMA,
        "tool": TOOL_NAME,
        "version": VERSION,
        "strict": strict,
        "thresholds": {"hard": float(report.hard), "soft": float(report.soft),
                       "coef": [float(c) for c in COEF]},
        "series": [{"name": name, "hex": hex_norm,
                    "grey_srgb": round(float(grey_srgb(rgb)), 6),
                    "grey_linear": round(grey_linear(rgb), 6)}
                   for name, hex_norm, rgb in report.entries],
        "rank_srgb": report.rank_srgb(),
        "rank_linear": report.rank_linear(),
        "pairs": [{"a": row.name_a, "hex_a": row.hex_a, "b": row.name_b,
                   "hex_b": row.hex_b,
                   "ratio_srgb": round(float(row.ratio_srgb), 6),
                   "ratio_linear": round(row.ratio_linear, 6),
                   "worst_axis": row.worst_axis,
                   "worst_ratio": round(float(row.worst_ratio), 6),
                   "inverted": row.inverted}
                  for row in report.pairs],
        "findings": [{"code": f.code, "severity": f.severity, "kind": f.kind,
                      "detail": f.detail,
                      "pair": list(f.pair) if f.pair else None}
                     for f in report.findings],
        "counts": counts,
        "errors": len(report.errors),
        "warnings": len(report.warnings),
        "advisories": len(report.advisories),
    }
    return json.dumps(payload, sort_keys=True, indent=2)


def format_report(report: Report, quiet: bool = False) -> str:
    lines: List[str] = []
    if not quiet:
        for name, hex_norm, rgb in report.entries:
            lines.append("%s %s: grey_srgb %s grey_linear %.4f"
                         % (name, hex_norm, _num(grey_srgb(rgb)),
                            grey_linear(rgb)))
        lines.append("rank sRGB   : %s" % ", ".join(report.rank_srgb()))
        lines.append("rank linear : %s" % ", ".join(report.rank_linear()))
        for row in report.pairs:
            lines.append(
                "  %s/%s: ratio srgb %.3f linear %.3f worst %s%s"
                % (row.name_a, row.name_b, float(row.ratio_srgb),
                   row.ratio_linear, row.worst_axis,
                   " INVERTED" if row.inverted else ""))
    for finding in report.findings:
        lines.append("%s %s%s: %s"
                     % (finding.severity.upper(), finding.code,
                        (" " + "/".join(finding.pair)) if finding.pair else "",
                        finding.detail))
    lines.append("TOTAL %d error(s) %d warning(s) %d advisory(ies)"
                 % (len(report.errors), len(report.warnings),
                    len(report.advisories)))
    return "\n".join(lines)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def _parse_cli_palette(text: str) -> List[str]:
    parts = [p.strip() for p in text.split(",") if p.strip()]
    if not parts:
        raise PaletteCTError("--palette needs at least one colour")
    return parts


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description="Categorical chart palette distinguishability in "
                    "grayscale, on both the CSS filter:grayscale(1) and the "
                    "print (linear-light) transforms.")
    parser.add_argument("--palette",
                        help="comma-separated hex list, e.g. '#1f6feb,#bf3989'")
    parser.add_argument("--file", help="JSON palette document")
    parser.add_argument("--hard", type=float, default=float(DEFAULT_HARD),
                        help="grey ratio below which a pair is the same "
                             "grey (default 1.10)")
    parser.add_argument("--soft", type=float, default=float(DEFAULT_SOFT),
                        help="grey ratio below which a pair is marginal "
                             "(default 1.25)")
    parser.add_argument("--json", action="store_true",
                        help="emit the machine payload under SCHEMA")
    parser.add_argument("--quiet", action="store_true",
                        help="findings and totals only")
    parser.add_argument("--strict", action="store_true",
                        help="warnings also exit 1")
    args = parser.parse_args(argv)

    try:
        if args.palette and args.file:
            raise PaletteCTError("--palette and --file are mutually exclusive")
        if args.palette:
            report = grade_json(_parse_cli_palette(args.palette),
                                hard=args.hard, soft=args.soft)
        elif args.file:
            report = grade_file(args.file, hard=args.hard, soft=args.soft)
        else:
            raise PaletteCTError("one of --palette or --file is required")
    except (PaletteCTError, PaletteQAError) as exc:
        print("error: %s" % (exc,), file=sys.stderr)
        return 2

    if args.json:
        print(to_json(report, strict=args.strict))
    else:
        print(format_report(report, quiet=args.quiet))
    if report.errors:
        return 1
    if args.strict and report.warnings:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
