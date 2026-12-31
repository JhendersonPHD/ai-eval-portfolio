#!/usr/bin/env python3
"""check_chart_palette_contrast.py — benchmark-chart palette contrast checker
(stdlib).

Reads one or more JSON chart palettes and judges every declared colour against
the WCAG 2.2 AA contrast thresholds, offline, with no browser and no image
decoding. It exists for the case the sibling contrast tools cannot see: a
benchmark chart is a CATEGORICAL PALETTE, so legibility is not only
"mark against the page" but "series against the series next to it".

Divergence from the repo's other contrast tools (all of which this one does
NOT replace):
  * ``scripts/check_css_contrast.py`` (wave 74) and
    ``scripts/check_style_dark_contrast.py`` (wave 162) audit STYLESHEET token
    pairs — what a rule block paints on a surface token.
  * ``scripts/check_svg_contrast.py`` (wave 173) audits a RENDERED SVG's fills
    against that diagram's own background.
  * ``scripts/check_contrast_pairs.py`` (W181) audits pairs DECLARED IN
    MARKDOWN.
  * ``tools/check_color_contrast.py`` (W359) audits CSS ``color`` /
    ``background-color`` rule blocks.
None of them reads a palette object, none compares a series against the
ADJACENT series, and none detects two series sharing one colour — which is the
failure a 6-series benchmark chart actually ships with.

Input: one or more JSON files (``--file``) or every ``*.json`` under
``--root``. A palette is an object:

    {
      "background": "#0b0f14",
      "text": "#e6edf3",
      "series": [
        {"name": "baseline", "color": "#4c8dff"},
        {"name": "ours",     "color": "#4c8dff"}
      ]
    }

``series`` entries may declare ``"role": "text"`` (an axis label, tick label
or in-bar value rendered in that colour) and ``"large": true`` for large-scale
text. A top-level ``"text"`` member is the default label colour.

Colour model
  Colours are ``#rgb``, ``#rrggbb`` or ``#rrggbbaa`` hex strings only. An
  alpha channel is NOT composited: a translucent series colour's real
  appearance depends on what is behind it, so an entry with alpha < 1 is
  reported as finding ``X2`` rather than silently judged as if opaque.

Laws (findings; exit code 2)
  P1 palette_malformed          — the file is not an object, or ``series`` is
                                  not an array of objects.
  X1 colour_unparseable         — a declared colour is not a hex string.
  X2 colour_translucent         — a declared colour carries alpha < 1, so the
                                  rendered contrast is unknown.
  C1 series_below_non_text      — a series mark is below 3:1 against the
                                  background (SC 1.4.11 Non-text Contrast).
  C3 text_below_aa              — a text-role colour is below 4.5:1 against the
                                  background (SC 1.4.3 Contrast (Minimum)), or
                                  below 3:1 when declared large.
  C4 duplicate_series_colour    — two series declare the SAME colour, so the
                                  categorical encoding carries no information
                                  and no amount of contrast separates them.
  C5 background_missing         — no ``background``, so no pair can be judged.

Advisories (never change the exit code)
  A1 series_pair_below_non_text — a NON-adjacent pair of series is below 3:1.
                                  Reported for every such pair; whether it
                                  matters depends on whether the chart lets the
                                  reader compare those two directly.
  A2 ratio_near_threshold       — a judged ratio is within 0.25 of its
                                  threshold. WCAG says computed values must not
                                  be rounded, so a value printed as 4.5:1 may
                                  in fact fail.
  A3 text_below_aaa             — a text-role colour passes AA but is below
                                  7:1 (SC 1.4.6 Enhanced Contrast).
  A4 large_text_declared        — a text-role entry claims the 3:1 large-scale
                                  allowance; the claim is surfaced because it is
                                  a judgement the tool cannot verify.
  A5 single_series              — one series only, so no adjacent pair exists
                                  and C4 cannot apply.
  A6 adjacent_series_low_luminance
                                — two CONSECUTIVE series are below 3:1 against
                                  each other. Advisory, NOT a finding: WCAG
                                  contrast is a luminance measure, and a
                                  luminance-only test cannot see hue. A blue
                                  and an orange of similar luminance are
                                  1.5:1 apart yet unmistakable, so promoting
                                  this to a law would flag nearly every
                                  categorical palette. Reported because a
                                  low-luminance pair is the one most likely to
                                  collapse for a reader with a colour vision
                                  deficiency — verify it against a CVD
                                  simulation rather than trusting the ratio.

Threshold note. Per SC 1.4.11, "the computed values should not be rounded
(e.g. 2.999:1 would not meet the 3:1 threshold)". Every comparison in this tool
uses the unrounded ratio; the printed value is rounded to 2 decimals for
reading only.

Exit codes: 0 = no findings, 2 = findings, 1 = usage / IO / parse error.

CLI:
    --file PATH          palette JSON to audit (repeatable)
    --root PATH          directory scanned recursively for ``*.json``
    --json               print the JSON payload
    --md                 print the Markdown report
    --out PATH           also write the rendered report (``.json`` writes the
                         payload, anything else writes Markdown)
    --quiet              suppress stdout (exit code only)

Importable API: ``parse_hex``, ``relative_luminance``, ``contrast_ratio``,
``audit_palette``, ``audit``, ``render_md``.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

SCHEMA = "l3-portfolio/chart-palette-contrast/v1"

NON_TEXT_THRESHOLD = 3.0      # SC 1.4.11
TEXT_AA_THRESHOLD = 4.5       # SC 1.4.3
TEXT_AAA_THRESHOLD = 7.0      # SC 1.4.6
LARGE_TEXT_THRESHOLD = 3.0    # SC 1.4.3 large-scale text
NEAR_THRESHOLD_BAND = 0.25

HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")


# ------------------------------------------------------------------- colour
def parse_hex(value):
    """Return ``(rgb, alpha)`` for a hex colour string, or ``(None, None)``.

    ``rgb`` is a ``(r, g, b)`` tuple of 8-bit integers; ``alpha`` is a float in
    ``[0, 1]``. ``#rgb`` and ``#rgba`` shorthands are expanded.
    """
    if not isinstance(value, str) or not HEX_RE.match(value):
        return None, None
    digits = value[1:]
    if len(digits) in (3, 4):
        digits = "".join(ch * 2 for ch in digits)
    rgb = tuple(int(digits[i:i + 2], 16) for i in (0, 2, 4))
    alpha = int(digits[6:8], 16) / 255 if len(digits) == 8 else 1.0
    return rgb, alpha


def _linearise(channel8):
    """Linearise one 8-bit sRGB channel per the WCAG 2.2 luminance definition."""
    c = channel8 / 255
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(rgb):
    """Relative luminance of an 8-bit sRGB triple.

    ``L = 0.2126 R + 0.7152 G + 0.0722 B`` over linearised channels, with the
    ``0.04045`` breakpoint WCAG 2.2 specifies (the pre-May-2021 ``0.03928``
    value has no practical effect).
    """
    r, g, b = (_linearise(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(rgb_a, rgb_b):
    """WCAG contrast ratio ``(L_lighter + 0.05) / (L_darker + 0.05)``."""
    la, lb = relative_luminance(rgb_a), relative_luminance(rgb_b)
    lighter, darker = max(la, lb), min(la, lb)
    return (lighter + 0.05) / (darker + 0.05)


# ------------------------------------------------------------------ auditing
def _finding(path, law, kind, detail, value=None, limit=None):
    return {"file": path, "law": law, "kind": kind, "detail": detail,
            "value": value, "limit": limit}


def _advisory(path, law, kind, detail, value=None, limit=None):
    return {"file": path, "law": law, "kind": kind, "detail": detail,
            "value": value, "limit": limit}


def _near(ratio, threshold):
    return abs(ratio - threshold) <= NEAR_THRESHOLD_BAND


def audit_palette(data, path="palette.json"):
    """Audit one parsed palette object. Pure function of its arguments."""
    findings, advisories = [], []
    if not isinstance(data, dict):
        return {"file": path, "findings": [_finding(
            path, "P1", "palette_malformed",
            "the palette is not a JSON object, so no colour can be read")],
            "advisories": [], "series": 0, "pairs": []}

    raw_series = data.get("series")
    if not isinstance(raw_series, list) or any(
            not isinstance(e, dict) for e in raw_series):
        findings.append(_finding(
            path, "P1", "palette_malformed",
            "series must be an array of objects, one per plotted series"))
        raw_series = []

    # --- background -------------------------------------------------------
    background = None
    if "background" not in data:
        findings.append(_finding(
            path, "C5", "background_missing",
            "no background member, so no mark-against-surface pair can be "
            "judged"))
    else:
        rgb, alpha = parse_hex(data.get("background"))
        if rgb is None:
            findings.append(_finding(
                path, "X1", "colour_unparseable",
                f"background {data.get('background')!r} is not a hex colour "
                f"(#rgb, #rrggbb or #rrggbbaa)"))
        elif alpha < 1.0:
            findings.append(_finding(
                path, "X2", "colour_translucent",
                f"background {data.get('background')!r} has alpha {alpha:g}; "
                f"its rendered colour depends on what is behind the chart, "
                f"so no contrast ratio computed from it is meaningful",
                value=alpha, limit=1.0))
        else:
            background = rgb

    # --- declared colours -------------------------------------------------
    entries = []
    default_text = data.get("text")
    for index, entry in enumerate(raw_series):
        name = entry.get("name") or f"series[{index}]"
        colour = entry.get("color", default_text if entry.get("role") == "text"
                           else None)
        role = entry.get("role", "series")
        large = bool(entry.get("large"))
        rgb, alpha = parse_hex(colour)
        if rgb is None:
            findings.append(_finding(
                path, "X1", "colour_unparseable",
                f"{name}: colour {colour!r} is not a hex colour (#rgb, "
                f"#rrggbb or #rrggbbaa)"))
            continue
        if alpha < 1.0:
            findings.append(_finding(
                path, "X2", "colour_translucent",
                f"{name}: colour {colour!r} has alpha {alpha:g}; a "
                f"translucent mark's rendered contrast depends on what is "
                f"behind it, so this tool will not judge it",
                value=alpha, limit=1.0))
            continue
        if role not in ("series", "text"):
            findings.append(_finding(
                path, "P1", "palette_malformed",
                f"{name}: role {role!r} is neither 'series' nor 'text'"))
            continue
        entries.append({"name": name, "color": colour, "rgb": rgb,
                        "role": role, "large": large, "index": index})

    if default_text is not None and "text" in data:
        rgb, alpha = parse_hex(default_text)
        if rgb is None:
            findings.append(_finding(
                path, "X1", "colour_unparseable",
                f"text: colour {default_text!r} is not a hex colour"))
        elif alpha < 1.0:
            findings.append(_finding(
                path, "X2", "colour_translucent",
                f"text: colour {default_text!r} has alpha {alpha:g}",
                value=alpha, limit=1.0))
        else:
            entries.append({"name": "text", "color": default_text,
                            "rgb": rgb, "role": "text", "large": False,
                            "index": -1})

    # --- against the background ------------------------------------------
    pairs = []
    if background is not None:
        for entry in entries:
            ratio = contrast_ratio(entry["rgb"], background)
            pairs.append({"a": entry["name"], "b": "background",
                          "ratio": round(ratio, 4),
                          "kind": f"{entry['role']}-vs-background"})
            if entry["role"] == "text":
                threshold = (LARGE_TEXT_THRESHOLD if entry["large"]
                             else TEXT_AA_THRESHOLD)
                law, kind = "C3", "text_below_aa"
                if ratio < threshold:
                    findings.append(_finding(
                        path, law, kind,
                        f"{entry['name']}: text colour {entry['color']} on the "
                        f"background is {ratio:.2f}:1, below the SC 1.4.3 "
                        f"minimum of {threshold:g}:1"
                        + (" for large-scale text" if entry["large"] else ""),
                        value=round(ratio, 4), limit=threshold))
                elif ratio < TEXT_AAA_THRESHOLD:
                    advisories.append(_advisory(
                        path, "A3", "text_below_aaa",
                        f"{entry['name']}: text colour {entry['color']} on the "
                        f"background is {ratio:.2f}:1 — passes AA "
                        f"({threshold:g}:1) but is below the SC 1.4.6 enhanced "
                        f"7:1", value=round(ratio, 4),
                        limit=TEXT_AAA_THRESHOLD))
                if entry["large"]:
                    advisories.append(_advisory(
                        path, "A4", "large_text_declared",
                        f"{entry['name']}: claims the large-scale allowance "
                        f"({LARGE_TEXT_THRESHOLD:g}:1 instead of "
                        f"{TEXT_AA_THRESHOLD:g}:1); this tool cannot verify "
                        f"that the text is 18pt / 14pt bold"))
            else:
                if ratio < NON_TEXT_THRESHOLD:
                    findings.append(_finding(
                        path, "C1", "series_below_non_text",
                        f"{entry['name']}: series colour {entry['color']} "
                        f"against the background is {ratio:.2f}:1, below the "
                        f"SC 1.4.11 non-text minimum of "
                        f"{NON_TEXT_THRESHOLD:g}:1",
                        value=round(ratio, 4), limit=NON_TEXT_THRESHOLD))
            if _near(ratio, threshold if entry["role"] == "text"
                     else NON_TEXT_THRESHOLD):
                advisories.append(_advisory(
                    path, "A2", "ratio_near_threshold",
                    f"{entry['name']}: {ratio:.4f}:1 against the background is "
                    f"within {NEAR_THRESHOLD_BAND:g} of its threshold; SC "
                    f"1.4.11 says computed values must not be rounded, so a "
                    f"value printed as {ratio:.1f}:1 can still fail",
                    value=round(ratio, 4)))

    # --- series against series -------------------------------------------
    marks = [e for e in entries if e["role"] == "series"]
    if len(marks) == 1:
        advisories.append(_advisory(
            path, "A5", "single_series",
            "only one series is declared, so no adjacent pair exists and the "
            "duplicate-colour law cannot apply"))
    for i in range(len(marks) - 1):
        first, second = marks[i], marks[i + 1]
        ratio = contrast_ratio(first["rgb"], second["rgb"])
        pairs.append({"a": first["name"], "b": second["name"],
                      "ratio": round(ratio, 4), "kind": "adjacent-series"})
        if ratio < NON_TEXT_THRESHOLD:
            advisories.append(_advisory(
                path, "A6", "adjacent_series_low_luminance",
                f"{first['name']} ({first['color']}) next to {second['name']} "
                f"({second['color']}) is {ratio:.2f}:1 — below "
                f"{NON_TEXT_THRESHOLD:g}:1, but WCAG contrast is a luminance "
                f"measure and cannot see hue, so a hue-distinct pair of "
                f"similar luminance reads fine; confirm with a colour-vision-"
                f"deficiency simulation rather than treating this ratio as a "
                f"verdict", value=round(ratio, 4),
                limit=NON_TEXT_THRESHOLD))
    for i in range(len(marks)):
        for j in range(i + 2, len(marks)):
            first, second = marks[i], marks[j]
            ratio = contrast_ratio(first["rgb"], second["rgb"])
            if ratio < NON_TEXT_THRESHOLD:
                advisories.append(_advisory(
                    path, "A1", "series_pair_below_non_text",
                    f"{first['name']} ({first['color']}) and {second['name']} "
                    f"({second['color']}) are {ratio:.2f}:1 apart but are not "
                    f"adjacent in the palette; whether that matters depends "
                    f"on whether the chart lets the reader compare them "
                    f"directly", value=round(ratio, 4),
                    limit=NON_TEXT_THRESHOLD))

    # --- duplicate colours ------------------------------------------------
    by_rgb = {}
    for entry in marks:
        by_rgb.setdefault(entry["rgb"], []).append(entry)
    for rgb, group in by_rgb.items():
        if len(group) > 1:
            names = ", ".join(e["name"] for e in group)
            findings.append(_finding(
                path, "C4", "duplicate_series_colour",
                f"{names} all declare {group[0]['color']}; the categorical "
                f"encoding carries no information, so contrast cannot "
                f"separate them at any size",
                value=float(len(group)), limit=1.0))

    return {"file": path, "findings": findings, "advisories": advisories,
            "series": len(marks), "pairs": pairs}


def audit(paths):
    """Audit every path. Unreadable / unparseable files become ``errors``."""
    files, findings, advisories, errors, pairs = [], [], [], [], []
    for path in paths:
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError) as exc:
            errors.append({"file": path, "detail": str(exc)})
            continue
        result = audit_palette(data, path)
        files.append({"file": path, "series": result["series"]})
        findings += result["findings"]
        advisories += result["advisories"]
        pairs += [{"file": path, **pair} for pair in result["pairs"]]
    return {"schema": SCHEMA, "files": files, "findings": findings,
            "advisories": advisories, "errors": errors, "pairs": pairs}


def render_md(payload):
    """Render the payload as a Markdown report."""
    out = [f"# Chart palette contrast — {len(payload['files'])} palette(s)",
           "",
           f"_Schema: {payload['schema']} · non-text {NON_TEXT_THRESHOLD:g}:1 "
           f"(SC 1.4.11) · text {TEXT_AA_THRESHOLD:g}:1 (SC 1.4.3) · "
           f"large text {LARGE_TEXT_THRESHOLD:g}:1_",
           "", "## Palettes", "", "| file | series |", "|---|---:|"]
    out += [f"| `{f['file']}` | {f['series']} |" for f in payload["files"]]
    out += ["", "## Findings", ""]
    if payload["findings"]:
        out += ["| file | law | kind | ratio | limit | detail |",
                "|---|---|---|---:|---:|---|"]
        out += [f"| `{f['file']}` | {f['law']} | {f['kind']} | "
                f"{'' if f['value'] is None else f['value']} | "
                f"{'' if f['limit'] is None else f['limit']} | "
                f"{f['detail'].replace('|', chr(92) + '|')} |"
                for f in payload["findings"]]
    else:
        out.append("_none_")
    out += ["", "## Advisories", ""]
    if payload["advisories"]:
        out += ["| file | law | kind | detail |", "|---|---|---|---|"]
        out += [f"| `{a['file']}` | {a['law']} | {a['kind']} | "
                f"{a['detail'].replace('|', chr(92) + '|')} |"
                for a in payload["advisories"]]
    else:
        out.append("_none_")
    out += ["", "## Measured pairs", "",
            "| file | a | b | kind | ratio |", "|---|---|---|---|---:|"]
    out += [f"| `{p['file']}` | {p['a']} | {p['b']} | {p['kind']} | "
            f"{p['ratio']:.2f}:1 |" for p in payload["pairs"]]
    if payload["errors"]:
        out += ["", "## Errors", ""]
        out += [f"- `{e['file']}`: {e['detail']}" for e in payload["errors"]]
    out += ["", f"_Total: {len(payload['findings'])} finding(s), "
                f"{len(payload['advisories'])} advisory(ies)._"]
    return "\n".join(out) + "\n"


def _collect(root):
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            if name.lower().endswith(".json"):
                found.append(os.path.join(dirpath, name))
    return found


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--root")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    paths = list(args.file)
    if args.root:
        if not os.path.isdir(args.root):
            print(f"error: root not a directory: {args.root}", file=sys.stderr)
            return 1
        paths += _collect(args.root)
    if not paths:
        print("error: pass --root and/or --file", file=sys.stderr)
        return 1
    for path in paths:
        if not os.path.isfile(path):
            print(f"error: not a file: {path}", file=sys.stderr)
            return 1

    payload = audit(paths)
    markdown = render_md(payload)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            if args.out.lower().endswith(".json"):
                json.dump(payload, handle, indent=2, sort_keys=True)
                handle.write("\n")
            else:
                handle.write(markdown)
    if not args.quiet:
        if args.json:
            print(json.dumps(payload, indent=2, sort_keys=True))
        if args.md or not args.json:
            print(markdown, end="")
    if payload["errors"]:
        return 1
    return 2 if payload["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
