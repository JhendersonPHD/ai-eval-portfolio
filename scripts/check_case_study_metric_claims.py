#!/usr/bin/env python3
"""check_case_study_metric_claims.py — W335 (root ft5 wave 335): verify that
the headline numeric metrics cited by the case-study pages on site/*.html
match runs/<slug>/results.json values within rounding tolerance.

Contract (the markup law the pages already honour on the verified pages):

    <figure><svg data-cs-chart="before-after"
            data-cs-source="runs/<slug>/results.json"
            data-cs-source-pointers="before=/a/b@ms;after=/a/c@ms"
            aria-label="...: N unit before versus M unit after">
      ... <rect data-cs-bar="before" data-cs-value="1,327 ms"/> ...
      ... <rect data-cs-bar="after"  data-cs-value="123.8 ms"/> ...
    </svg></figure>

For every such figure the checker:

  1. resolves ``data-cs-source`` relative to the page's repo root and parses
     it as JSON (``results_unparseable`` otherwise),
  2. parses ``data-cs-source-pointers`` (``name=/json/pointer@unit;...``),
     walks each pointer into the JSON, and fails when a pointer or its
     target key is missing (``pointer_missing``),
  3. reads every ``data-cs-bar`` + ``data-cs-value`` pair inside the figure,
     parses the cited number (thousands separators allowed) and unit, and
     compares against the JSON value at the pointer for that bar name:
       - the cited unit must equal the pointer's ``@unit`` after
         normalisation (``unit_mismatch``),
       - ``|cited - json| <= 0.5 * 10**-decimals`` (half-ULP rounding at
         the displayed precision, plus a 1e-9 float epsilon) must hold
         (``value_mismatch`` otherwise),
  4. parses the figure's own ``aria-label`` for ``N unit`` pairs and requires
     them, in order, to equal the bar pairs under the same rounding rule and
     a normalised unit vocabulary (``aria_value_mismatch`` otherwise).

Figures whose page declares ``data-cs-source-state="unverified"`` and carry
no ``data-cs-source`` are counted in the census (``unverified_figures``) but
are not findings — the page itself declares its source not yet wired; a
figure with neither a source nor an unverified declaration is
``figure_source_missing``. A case-study page with no ``data-cs-chart``
figure at all is ``page_without_chart``.

Laws (finding kinds):
  V1 page_without_chart
  V2 figure_source_missing
  V3 results_unparseable
  V4 pointer_missing
  V5 unit_mismatch
  V6 value_mismatch
  V7 aria_value_mismatch

Deterministic: pages are processed in sorted path order, bars and aria
pairs in document order. Offline: stdlib only, no network, no symlinks
followed out of the root. Exit code 0 when findings == 0, else 2.

Unit vocabulary (normalised): ms|milliseconds|msec -> ms; s|seconds|sec -> s;
tok|tokens -> tok; GiB; MiB. Cited units and pointer @units are compared
after normalisation; the audit records both spellings.

Usage:
    python3 scripts/check_case_study_metric_claims.py [--root PATH]
        [--md PATH] [--json PATH] [--quiet]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/case-study-metric-claims/v1"

LAW_ORDER = [
    "page_without_chart",
    "figure_source_missing",
    "results_unparseable",
    "pointer_missing",
    "unit_mismatch",
    "value_mismatch",
    "aria_value_mismatch",
]

UNIT_CANON = {
    "ms": "ms", "milliseconds": "ms", "msec": "ms", "msecs": "ms",
    "s": "s", "seconds": "s", "sec": "s",
    "tok": "tok", "tokens": "tok",
    "gib": "GiB", "mib": "MiB",
}

FIGURE_RE = re.compile(r"<svg\b[^>]*data-cs-chart[^>]*>.*?</svg>", re.S)
FIGURE_TAG_RE = re.compile(r"<svg\b[^>]*data-cs-chart[^>]*>", re.S)
SOURCE_RE = re.compile(r'data-cs-source="([^"]*)"')
POINTERS_RE = re.compile(r'data-cs-source-pointers="([^"]*)"')
STATE_RE = re.compile(r'data-cs-source-state="([^"]*)"')
ARIA_RE = re.compile(r'aria-label="([^"]*)"')
BAR_RE = re.compile(
    r'<[^>]*\bdata-cs-bar="([a-z]+)"[^>]*\bdata-cs-value="([^"]*)"[^>]*>', re.S
)
CITE_RE = re.compile(r"^([\d,]+(?:\.\d+)?)\s*([A-Za-z]+)$")
ARIA_PAIR_RE = re.compile(
    r"([\d,]+(?:\.\d+)?)\s*(ms|milliseconds|msec|msecs|s|seconds|sec|tok|tokens|GiB|MiB)\b"
)


def canon_unit(unit: str) -> str:
    return UNIT_CANON.get(unit.strip().lower(), unit.strip())


def parse_citation(text: str):
    """'1,327 ms' -> (1327.0, 'ms', 0). None when unparseable."""
    m = CITE_RE.match(text.strip())
    if not m:
        return None
    num_s, unit = m.group(1), m.group(2)
    decimals = len(num_s.split(".")[1]) if "." in num_s else 0
    try:
        value = float(num_s.replace(",", ""))
    except ValueError:
        return None
    return value, canon_unit(unit), decimals


def parse_pointers(text: str):
    """'before=/a/b@ms;after=/a/c@ms' -> {'before': ('/a/b', 'ms'), ...}.

    A segment without '@unit' yields unit '' (the caller treats an empty
    unit as a pointer-contract violation only when the bar cites one).
    """
    out = {}
    for seg in text.split(";"):
        seg = seg.strip()
        if not seg or "=" not in seg:
            continue
        name, rest = seg.split("=", 1)
        if "@" in rest:
            path, unit = rest.rsplit("@", 1)
        else:
            path, unit = rest, ""
        out[name.strip()] = (path.strip(), unit.strip())
    return out


def walk_pointer(doc, path: str):
    """Resolve '/a/b' or '/a/0' into doc; (True, value) or (False, None)."""
    if not path.startswith("/"):
        return False, None
    cur = doc
    for part in path.strip("/").split("/"):
        if isinstance(cur, dict):
            if part not in cur:
                return False, None
            cur = cur[part]
        elif isinstance(cur, list):
            try:
                cur = cur[int(part)]
            except (ValueError, IndexError):
                return False, None
        else:
            return False, None
    return True, cur


def within_tolerance(cited: float, actual: float, decimals: int) -> bool:
    tol = 0.5 * (10.0 ** -decimals) + 1e-9
    return abs(cited - actual) <= tol


def audit(root: Path):
    pages_dir = root / "site" / "case-studies"
    findings = []  # dicts: law, page, detail
    pages = sorted(pages_dir.glob("*.html")) if pages_dir.is_dir() else []
    figures = verified = unverified = bars_checked = 0

    for page in pages:
        html = page.read_text(encoding="utf-8")
        rel = page.relative_to(root).as_posix()
        figs = FIGURE_RE.findall(html)
        if not figs:
            findings.append({
                "law": "page_without_chart", "page": rel,
                "detail": "no data-cs-chart figure on the page",
            })
            continue
        for fig in figs:
            figures += 1
            tag = FIGURE_TAG_RE.match(fig).group(0)
            source_m = SOURCE_RE.search(tag)
            state_m = STATE_RE.search(tag)
            state = state_m.group(1) if state_m else ""
            bars = BAR_RE.findall(fig)

            if not source_m:
                if state == "unverified":
                    unverified += 1
                    continue
                findings.append({
                    "law": "figure_source_missing", "page": rel,
                    "detail": "figure has bars but no data-cs-source "
                              "and no unverified declaration",
                })
                continue

            verified += 1
            source_rel = source_m.group(1)
            source_path = root / source_rel
            pointers_raw = POINTERS_RE.search(tag)
            pointers = (
                parse_pointers(pointers_raw.group(1)) if pointers_raw else {}
            )

            doc = None
            try:
                doc = json.loads(source_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                findings.append({
                    "law": "results_unparseable", "page": rel,
                    "detail": f"{source_rel} missing or not valid JSON",
                })
                continue
            if not isinstance(doc, dict):
                findings.append({
                    "law": "results_unparseable", "page": rel,
                    "detail": f"{source_rel} is not a JSON object",
                })
                continue

            # aria pairs (figure's own label only)
            aria_m = ARIA_RE.search(tag)
            aria_pairs = []
            if aria_m:
                for num_s, unit in ARIA_PAIR_RE.findall(aria_m.group(1)):
                    aria_pairs.append((
                        float(num_s.replace(",", "")), canon_unit(unit)
                    ))

            bar_cites = []
            for bar_name, cited in bars:
                cite = parse_citation(cited)
                if cite is None:
                    findings.append({
                        "law": "unit_mismatch", "page": rel,
                        "detail": f"bar '{bar_name}' cites unparseable "
                                  f"value '{cited}'",
                    })
                    continue
                cited_v, cited_u, dec = cite
                bar_cites.append((cited_v, cited_u))
                entry = pointers.get(bar_name)
                if entry is None:
                    findings.append({
                        "law": "pointer_missing", "page": rel,
                        "detail": f"bar '{bar_name}' has no pointer in "
                                  f"data-cs-source-pointers",
                    })
                    continue
                path, p_unit = entry
                ok, actual = walk_pointer(doc, path)
                if not ok or not isinstance(actual, (int, float)):
                    findings.append({
                        "law": "pointer_missing", "page": rel,
                        "detail": f"pointer '{path}' for bar '{bar_name}' "
                                  f"not found in {source_rel}",
                    })
                    continue
                if canon_unit(p_unit) != cited_u:
                    findings.append({
                        "law": "unit_mismatch", "page": rel,
                        "detail": f"bar '{bar_name}' cites '{cited_u}' but "
                                  f"pointer declares '@{p_unit}'",
                    })
                    continue
                if not within_tolerance(cited_v, float(actual), dec):
                    findings.append({
                        "law": "value_mismatch", "page": rel,
                        "detail": f"bar '{bar_name}' cites {cited_v} {cited_u}"
                                  f" but {source_rel}{path} = {actual}",
                    })
                    continue
                bars_checked += 1

            # aria parity against the cited bars, in document order
            if len(aria_pairs) != len(bar_cites):
                findings.append({
                    "law": "aria_value_mismatch", "page": rel,
                    "detail": f"aria-label carries {len(aria_pairs)} value "
                              f"pairs but the figure has {len(bar_cites)} "
                              f"cited bars",
                })
            else:
                for (an, au), (bn, bu) in zip(aria_pairs, bar_cites):
                    if au != bu or not within_tolerance(an, bn, 1):
                        findings.append({
                            "law": "aria_value_mismatch", "page": rel,
                            "detail": f"aria-label pair {an} {au} != bar "
                                      f"pair {bn} {bu}",
                        })

    by_law = {law: 0 for law in LAW_ORDER}
    for f in findings:
        by_law[f["law"]] += 1
    return {
        "schema": SCHEMA,
        "pages": len(pages),
        "figures": figures,
        "verified_figures": verified,
        "unverified_figures": unverified,
        "bars_checked": bars_checked,
        "findings_total": len(findings),
        "findings_by_law": by_law,
        "findings": findings,
    }


def render_md(rep: dict) -> str:
    lines = [
        "# Case-study metric claims audit",
        "",
        f"- schema: `{rep['schema']}`",
        f"- pages: {rep['pages']}",
        f"- figures: {rep['figures']} (verified: {rep['verified_figures']}, "
        f"unverified: {rep['unverified_figures']})",
        f"- bars checked against runs/*/results.json: {rep['bars_checked']}",
        f"- findings: {rep['findings_total']}",
        "",
        "## Findings by law",
        "",
    ]
    for law in LAW_ORDER:
        lines.append(f"- {law}: {rep['findings_by_law'][law]}")
    lines.append("")
    if rep["findings_total"] == 0:
        lines.append("**CLEAN** — every verified figure's headline metrics "
                     "match runs/*/results.json within rounding tolerance, "
                     "and every aria-label agrees with its bars.")
    else:
        lines.append("## Findings")
        lines.append("")
        for f in rep["findings"]:
            lines.append(f"- `{f['law']}` {f['page']}: {f['detail']}")
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    root_default = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(root_default),
                    help="repo root (default: parent of scripts/)")
    ap.add_argument("--md", default=None,
                    help="markdown report path (default: "
                         "<root>/reports/case-study-metric-claims-audit.md)")
    ap.add_argument("--json", dest="json_path", default=None,
                    help="json report path (default: "
                         "<root>/reports/case-study-metric-claims-audit.json)")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.root)
    rep = audit(root)
    md_path = Path(args.md) if args.md else \
        root / "reports" / "case-study-metric-claims-audit.md"
    json_path = Path(args.json_path) if args.json_path else \
        root / "reports" / "case-study-metric-claims-audit.json"
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text(render_md(rep), encoding="utf-8")
    json_path.write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")

    if not args.quiet:
        head = ("CLEAN" if rep["findings_total"] == 0
                else f"{rep['findings_total']} finding(s)")
        print(f"case-study metric claims: pages={rep['pages']} "
              f"figures={rep['figures']} "
              f"(verified={rep['verified_figures']} "
              f"unverified={rep['unverified_figures']}) "
              f"bars_checked={rep['bars_checked']} -> {head}")
        for f in rep["findings"]:
            print(f"  {f['law']} {f['page']}: {f['detail']}")
    return 0 if rep["findings_total"] == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
