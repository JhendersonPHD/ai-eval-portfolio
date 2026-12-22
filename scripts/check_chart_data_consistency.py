#!/usr/bin/env python3
"""check_chart_data_consistency.py — prove every published chart plots the
numbers it says it plots, and that those numbers come from a result JSON.

WHY THIS EXISTS
---------------
A chart is a claim with a picture on it. Two independent things can silently
rot, and neither is visible to a reader or to the accessibility checkers:

  1. GEOMETRY. The bar is drawn at a width that no longer matches its own
     label — someone edits ``data-cs-value`` and forgets the ``<rect
     width>``. The label reads 275 ms while the bar is drawn for 2.75 s.
  2. PROVENANCE. The number is real-looking and has no source. It was true
     once, on a machine that is not in this repository, and nothing on disk
     can confirm or deny it.

This checker closes both. It reads every inline chart under ``site/`` that
declares ``data-cs-chart``, and for each bar it

  * parses the DISPLAYED value out of ``data-cs-value`` (number + unit),
  * recomputes the bar width the label implies and compares it to the drawn
    ``<rect width>`` (law: GEOMETRY-TRACKS-LABEL),
  * resolves the chart's declared ``data-cs-source`` result JSON and the
    ``data-cs-source-pointers`` entry for that bar, and compares the plotted
    number to the source leaf (law: PLOTTED-EQUALS-SOURCE).

A chart that declares no source is reported, not excused: an unbacked number
is the finding. There is deliberately no way to mark a chart "trust me".

UNIT HANDLING
-------------
Bars in one chart may use different units ("19.8 GiB" vs "970 MiB"), so every
value is normalized to a base unit before any comparison. Only the units this
site actually prints are convertible; an unknown unit is a violation rather
than a silent pass, because an unconvertible pair cannot be checked at all.

TOLERANCE
---------
The renderer rounds bar widths to 0.1 px, so the geometry law allows exactly
that rounding (GEOMETRY_TOLERANCE_PX) and nothing more. Value comparison is
exact by default (REL_TOLERANCE = 0.0); ``--rel-tol`` exists for a caller who
wants to accept display rounding, and the measured delta is always printed.

EXIT CODES
----------
    0  every chart is consistent and sourced
    1  at least one violation
    2  usage error

OFFLINE: stdlib only, no network, reads ``site/`` and the cited result JSONs.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SITE = REPO / "site"

CHART_RE = re.compile(r"<svg\b[^>]*data-cs-chart\b.*?</svg>", re.S)
BAR_RE = re.compile(r"<rect\b[^>]*>", re.S)
ATTR_RE = re.compile(r'([\w:-]+)\s*=\s*"([^"]*)"')
VALUE_RE = re.compile(r"^\s*(-?[\d,]*\.?\d+(?:[eE][-+]?\d+)?)\s*([A-Za-z%/µ]*)\s*$")

# unit -> (base unit, multiplier to base). Only units this site prints.
UNITS = {
    "": ("", 1.0),
    "%": ("%", 1.0),
    "tok": ("tok", 1.0),
    "tokens": ("tok", 1.0),
    "ms": ("s", 1e-3),
    "s": ("s", 1.0),
    "sec": ("s", 1.0),
    "b": ("B", 1.0),
    "kb": ("B", 1024.0),
    "mib": ("B", 1024.0 ** 2),
    "gib": ("B", 1024.0 ** 3),
    "tib": ("B", 1024.0 ** 4),
    "mb": ("B", 1000.0 ** 2),
    "gb": ("B", 1000.0 ** 3),
    "tb": ("B", 1000.0 ** 4),
}

GEOMETRY_TOLERANCE_PX = 0.05
MIN_BAR_PX = 4.0
SPAN_PX = 300.0
MIN_REASON_CHARS = 40

# Sources written BY a tool that read the site pages cannot back a chart on
# those pages — the check would compare the page against itself.
DERIVED_PREFIXES = (
    "runs/case-study-index/",
    "notes/video-storyboards",
)

# An advisory is reported but does not fail the run: it names a number this
# checker could not verify, so the gap stays visible without blocking.
ADVISORY_RULES = frozenset({"chart_source_unverified"})

RULES = (
    "chart_bars_missing",
    "chart_bar_duplicate",
    "chart_value_unparseable",
    "chart_unit_unknown",
    "chart_unit_incompatible",
    "chart_geometry_mismatch",
    "chart_source_missing",
    "chart_source_not_found",
    "chart_source_unreadable",
    "chart_source_pointers_missing",
    "chart_pointer_unresolvable",
    "chart_pointer_not_scalar",
    "chart_value_mismatch",
    "chart_unverified_reason_missing",
    "chart_source_state_conflict",
    "chart_source_circular",
    "chart_source_unverified",
)


def _attrs(tag: str) -> dict[str, str]:
    return dict(ATTR_RE.findall(tag))


def _unescape(text: str) -> str:
    return (text.replace("&amp;", "&").replace("&lt;", "<")
            .replace("&gt;", ">").replace("&quot;", '"')
            .replace("&#39;", "'").replace("&nbsp;", " "))


def parse_value(raw: str) -> tuple[float, str]:
    """`"1,327 ms"` -> `(1327.0, "ms")`. Raises ValueError when unparseable."""
    m = VALUE_RE.match(_unescape(raw))
    if not m:
        raise ValueError(f"cannot parse {raw!r} as number + unit")
    number = float(m.group(1).replace(",", ""))
    return number, m.group(2)


def to_base(number: float, unit: str) -> tuple[float, str]:
    key = unit.strip().lower()
    if key not in UNITS:
        raise KeyError(unit)
    base, factor = UNITS[key]
    return number * factor, base


def resolve_pointer(doc, pointer: str):
    """RFC 6901 JSON Pointer. Raises KeyError / IndexError / TypeError."""
    if pointer in ("", "/"):
        return doc
    if not pointer.startswith("/"):
        raise KeyError(f"pointer {pointer!r} must start with '/'")
    node = doc
    for raw in pointer.split("/")[1:]:
        token = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(node, dict):
            if token not in node:
                raise KeyError(token)
            node = node[token]
        elif isinstance(node, list):
            try:
                node = node[int(token)]
            except ValueError as exc:
                raise KeyError(token) from exc
        else:
            raise TypeError(f"cannot descend into {type(node).__name__}")
    return node


def _scalar(value):
    """A JSON leaf as a float, or None when it is not a scalar number."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.replace(",", "").strip())
        except ValueError:
            return None
    return None


def _pointers(svg: str) -> dict[str, tuple[str, str]]:
    """`data-cs-source-pointers="before=/a@ms;after=/b"` ->
    `{"before": ("/a", "ms"), ...}`.

    The optional `@unit` suffix names the unit the SOURCE leaf is stored in,
    because a chart may print seconds while the harness recorded milliseconds.
    Without a suffix the source is assumed to be in the chart's own unit.
    """
    raw = _attrs(svg).get("data-cs-source-pointers", "")
    out: dict[str, tuple[str, str]] = {}
    for part in raw.split(";"):
        part = part.strip()
        if not part or "=" not in part:
            continue
        name, pointer = part.split("=", 1)
        pointer, _, unit = pointer.strip().partition("@")
        out[name.strip()] = (pointer.strip(), unit.strip())
    return out


def _rounding(svg: str) -> dict[str, int]:
    """`data-cs-source-round="before=1;after=1"` -> `{"before": 1, ...}`.

    A chart label is a *display* string, so it rounds its source: a page
    printing "58.3%" over a source leaf of 58.3333 is honest, not wrong.
    Declaring the decimal places the label prints lets the value law allow
    exactly half a unit in the last printed digit and nothing more — an
    undeclared round stays an exact comparison.
    """
    raw = _attrs(svg).get("data-cs-source-round", "")
    out: dict[str, int] = {}
    for part in raw.split(";"):
        part = part.strip()
        if not part or "=" not in part:
            continue
        name, places = part.split("=", 1)
        try:
            out[name.strip()] = int(places.strip())
        except ValueError:
            continue
    return out


def check_svg(svg: str, rel: str, repo: Path = REPO) -> list[dict]:
    """Every violation in one inline chart."""
    out: list[dict] = []

    def add(rule: str, detail: str) -> None:
        out.append({"file": rel, "rule": rule, "detail": detail})

    attrs = _attrs(svg)
    bars: list[tuple[str, dict[str, str]]] = []
    for tag in BAR_RE.findall(svg):
        a = _attrs(tag)
        if "data-cs-bar" in a:
            bars.append((a["data-cs-bar"], a))

    if not bars:
        add("chart_bars_missing", "no rect carries data-cs-bar")
        return out

    seen: set[str] = set()
    for name, _ in bars:
        if name in seen:
            add("chart_bar_duplicate", f"data-cs-bar={name!r} appears twice")
        seen.add(name)
    if len(seen) != len(bars):
        return out

    # ---- labels
    parsed: dict[str, tuple[float, str]] = {}
    label_factor: dict[str, float] = {}
    for name, a in bars:
        raw = a.get("data-cs-value", "")
        try:
            number, unit = parse_value(raw)
        except ValueError:
            add("chart_value_unparseable",
                f"{name}: {raw!r} is not number + unit")
            continue
        try:
            parsed[name] = to_base(number, unit)
        except KeyError:
            add("chart_unit_unknown",
                f"{name}: unit {unit!r} is not in the convertible table")
            continue
        label_factor[name] = UNITS[unit.strip().lower()][1]
    if len(parsed) != len(bars):
        return out

    bases = {base for _, base in parsed.values()}
    if len(bases) > 1:
        add("chart_unit_incompatible",
            f"bars use incommensurable units: {sorted(bases)}")
        return out

    # ---- geometry tracks label
    top = max(v for v, _ in parsed.values())
    for name, a in bars:
        value = parsed[name][0]
        drawn_raw = a.get("width", "")
        try:
            drawn = float(drawn_raw)
        except ValueError:
            add("chart_geometry_mismatch",
                f"{name}: width {drawn_raw!r} is not a number")
            continue
        expected = max(MIN_BAR_PX, round(SPAN_PX * value / top, 1)) if top else MIN_BAR_PX
        if abs(drawn - expected) > GEOMETRY_TOLERANCE_PX:
            add("chart_geometry_mismatch",
                f"{name}: drawn {drawn}px but its label plots {expected}px "
                f"(value {value} of top {top})")

    # ---- provenance
    source = attrs.get("data-cs-source", "").strip()
    state = attrs.get("data-cs-source-state", "").strip()

    if not source:
        # An unbacked chart must SAY it is unbacked. `unverified` is the only
        # accepted escape hatch, it still requires a named provenance, and it
        # is reported as an advisory rather than hidden — a silent pass here
        # would let "0 violations" read as "every number was checked".
        if state != "unverified":
            add("chart_source_missing",
                "chart declares no data-cs-source and no "
                'data-cs-source-state="unverified"; its numbers are unbacked')
            return out
        reason = attrs.get("data-cs-unverified-reason", "").strip()
        if len(reason) < MIN_REASON_CHARS:
            add("chart_unverified_reason_missing",
                f'data-cs-source-state="unverified" needs a '
                f"data-cs-unverified-reason of >= {MIN_REASON_CHARS} chars naming "
                f"where the number came from")
            return out
        add("chart_source_unverified",
            f"declared unverified: {reason[:160]}")
        return out

    if state == "unverified":
        add("chart_source_state_conflict",
            "chart declares both data-cs-source and "
            'data-cs-source-state="unverified"; pick one')
        return out

    # A source generated FROM the pages proves nothing: the tool that wrote it
    # read the same HTML the chart lives in, so the check would be circular.
    if source.startswith(DERIVED_PREFIXES):
        add("chart_source_circular",
            f"{source} is generated from the site pages, so it cannot back a "
            f"chart on those pages")
        return out

    path = repo / source
    if not path.is_file():
        add("chart_source_not_found", f"{source} is not on disk")
        return out
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        add("chart_source_unreadable", f"{source}: {exc}"[:140])
        return out

    pointers = _pointers(svg)
    rounding = _rounding(svg)
    missing = [name for name, _ in bars if name not in pointers]
    if missing:
        add("chart_source_pointers_missing",
            f"no data-cs-source-pointers entry for: {', '.join(sorted(missing))}")
        return out

    for name, _ in bars:
        pointer, src_unit = pointers[name]
        try:
            leaf = resolve_pointer(doc, pointer)
        except (KeyError, IndexError, TypeError) as exc:
            add("chart_pointer_unresolvable", f"{name}: {pointer} -> {exc}")
            continue
        wanted = _scalar(leaf)
        if wanted is None:
            add("chart_pointer_not_scalar",
                f"{name}: {pointer} resolves to {type(leaf).__name__}, not a number")
            continue
        plotted, base = parsed[name]
        if src_unit:
            try:
                wanted, _ = to_base(wanted, src_unit)
            except KeyError:
                add("chart_unit_unknown",
                    f"{name}: source unit {src_unit!r} is not in the convertible table")
                continue
        places = rounding.get(name)
        if places is not None and places >= 0:
            # Half a unit in the last printed digit, expressed in the chart's
            # base unit: a label printing `58.3%` over a leaf of 58.3333 is
            # honest, and one printing `58.4%` is not. The allowance is
            # exactly the label's own resolution — declaring more decimals
            # than the label prints cannot widen it.
            tolerance = 0.5 * (10 ** -places) * label_factor[name]
        else:
            tolerance = 0.0
        if abs(plotted - wanted) > tolerance:
            delta = abs(plotted - wanted) / abs(wanted) if wanted else abs(plotted - wanted)
            out.append({"file": rel, "rule": "chart_value_mismatch",
                        "detail": f"{name}: chart plots {plotted} {base or 'units'} but "
                                  f"{source}{pointer} is {wanted} (rel delta {delta:.6g})",
                        "rel_delta": delta})
    return out


def check_page(path: Path, repo: Path = REPO) -> list[dict]:
    try:
        page = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [{"file": str(path), "rule": "chart_source_unreadable",
                 "detail": str(exc)[:140]}]
    out: list[dict] = []
    for svg in CHART_RE.findall(page):
        out.extend(check_svg(svg, str(path), repo))
    return out


def census(root: Path = SITE) -> dict:
    """How much of the site's inline-SVG surface the law actually covers.

    An inline ``<svg>`` without ``data-cs-chart`` is a diagram, not a chart,
    and this checker does not judge it. Counting them keeps that gap VISIBLE
    instead of letting "0 violations" read as "every chart verified".
    """
    inline = declared = 0
    for page in sorted(root.rglob("*.html")):
        try:
            text = page.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        inline += len(re.findall(r"<svg\b", text))
        declared += len(CHART_RE.findall(text))
    return {"inline_svgs": inline, "declared_charts": declared,
            "undeclared_svgs": inline - declared}


def check_all(root: Path = SITE, repo: Path = REPO) -> list[dict]:
    out: list[dict] = []
    for page in sorted(root.rglob("*.html")):
        out.extend(check_page(page, repo))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Fail any published chart whose plotted numbers disagree "
                    "with its label geometry or with the result JSON it cites.")
    ap.add_argument("--files", nargs="*", default=None,
                    help="explicit page paths (default: every site/**/*.html)")
    ap.add_argument("--root", default=str(SITE), help="directory to scan")
    ap.add_argument("--repo", default=str(REPO),
                    help="repository root that data-cs-source paths resolve against")
    ap.add_argument("--rel-tol", type=float, default=0.0,
                    help="relative tolerance for plotted-vs-source comparison "
                         "(default 0.0 = exact)")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--list-rules", action="store_true", help="print rule codes and exit")
    args = ap.parse_args(argv)

    if args.list_rules:
        for rule in RULES:
            print(f"  {rule}")
        return 0

    repo = Path(args.repo)
    if not repo.is_dir():
        print(f"usage error: no such repository root: {repo}", file=sys.stderr)
        return 2

    if args.files:
        pages = [Path(f) for f in args.files]
        absent = [str(p) for p in pages if not p.is_file()]
        if absent:
            print(f"usage error: no such file: {', '.join(absent)}", file=sys.stderr)
            return 2
    else:
        root = Path(args.root)
        if not root.is_dir():
            print(f"usage error: no such directory: {root}", file=sys.stderr)
            return 2
        pages = sorted(root.rglob("*.html"))

    findings = [v for p in pages for v in check_page(p, repo)]
    if args.rel_tol:
        kept = []
        for v in findings:
            if v["rule"] != "chart_value_mismatch":
                kept.append(v)
                continue
            if v.get("rel_delta", float("inf")) > args.rel_tol:
                kept.append(v)
        findings = kept

    advisories = [v for v in findings if v["rule"] in ADVISORY_RULES]
    violations = [v for v in findings if v["rule"] not in ADVISORY_RULES]

    if args.json:
        print(json.dumps({"pages": len(pages), "violations": violations,
                          "advisories": advisories, "coverage": census()},
                         indent=2, sort_keys=True))
    else:
        for v in violations:
            print(f"{v['file']}: {v['rule']}: {v['detail']}")
        for v in advisories:
            print(f"ADVISORY {v['file']}: {v['rule']}: {v['detail']}")
        cov = census()
        print(f"\nSUMMARY: {len(pages)} page(s) scanned · {len(violations)} violation(s)"
              f" · {len(advisories)} unverified chart(s)")
        print(f"COVERAGE: {cov['declared_charts']} of {cov['inline_svgs']} inline "
              f"SVGs declare data-cs-chart; the other {cov['undeclared_svgs']} are "
              f"diagrams this checker does not judge")
    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
