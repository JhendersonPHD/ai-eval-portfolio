#!/usr/bin/env python3
"""css_breakpoint_summary_cli.py — responsive @media breakpoint census + drift linter.

Read-only stdlib CLI. Inventories every ``(min-width|max-width|width)`` media
condition across stylesheets (**/*.css plus inline <style> blocks in
**/*.html), builds a breakpoint histogram, and flags the inconsistency
patterns that make a responsive site drift: near-duplicate values that split
a viewport across two stylesheets, px/rem mixing, desktop-first posture, and
overlapping min/max bands. Output is Markdown (stdout or --md-out) plus an
optional byte-deterministic JSON payload. Zero network, zero clock.

Grounding (search_hub web mode, live 2026-12-24, cited here per fleet rule):
- https://www.testmuai.com/blog/common-css-breakpoints/ — widely reused
  breakpoint values (640/768/1024…); "no universal set" but clusters of
  near-identical one-offs are the maintenance smell this CLI names.
- https://ref.coddy.tech/css/css-media-queries and
  https://github.com/mg901/styled-breakpoints — best practice is
  mobile-first: base styles for small screens, min-width progressive
  enhancement. A corpus dominated by max-width queries is desktop-first;
  law A2 measures the ratio instead of asserting it.
- https://www.designyourway.net/blog/rem-to-px-converter/ — rem media
  queries resolve against the USER default font (16px at stock settings,
  20px when zoomed text), so px and rem in one corpus fire at different
  real-device widths; law A3 flags the mix.
- https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_media_queries/Using_media_queries
  — syntax walked here: colon form ``(min-width: 640px)``, CSS-4 range
  form ``(640px <= width)``, and multi-condition ``and`` bands.
- https://github.com/stylelint/stylelint/issues/3311 — the open
  "breakpoint-overlap" proposal: mixing min-width and max-width queries is
  where bands collide; law A4 implements the check that never shipped.
  It flags only CROSS-query overlaps — a single
  ``(min-width:900px) and (max-width:1179px)`` band is intentional.

Laws (every finding carries MEASURED px values — no boolean-only findings):

  E1 near_duplicate_cross_file  two DISTINCT px width values used by media
     queries in DIFFERENT files with a delta in [2, tolerance] (default
     20px): one viewport row (e.g. 900-980) resolves under two different
     "breakpoints". Seam complements (delta == 1, e.g. 1180 / 1179) are
     intentional and excluded.
  A1 near_duplicate_same_file   same cluster shape as E1 but both values
     live in ONE file — drift, advisory only.
  A2 desktop_first              strictly more max-width queries than
     min-width queries in the corpus: the site overrides mobile by
     shrinking, the opposite of the mobile-first practice cited above.
  A3 mixed_width_units          px and rem (or em) both used for media
     width values in the corpus; the same NUMBER means different device
     widths per unit (rem scales with user font default).
  A4 band_overlap               a min-width value M from one query and a
     max-width value V from a DIFFERENT query with V >= M + 2: every
     viewport in [M, V] matches both — desktop and mobile branches of
     (possibly unrelated) components fire together.
  A5 singleton_breakpoint       a width value used exactly once in the
     whole corpus: likely a one-off hand-tuned magic number.

InputLaw (rc 2): --root missing / not a directory / zero CSS sources
found (inline <style> alone does not satisfy it — a stylesheet-less scan
is a wrong --root, not a clean site). Usage (rc 4): negative tolerance.
SFW fail-closed (rc 3): a banned token in any scanned file path, any
media condition text, or any finding detail aborts BEFORE any report is
written; the token itself is never echoed (only <untrusted>).

Exit codes: 0 = no errors (advisories allowed), 1 = findings (errors, or
advisories when --strict-advisories), 2 = InputLaw, 3 = SFW, 4 = usage.

Payload schema: l3-portfolio/css-breakpoint-summary/v1
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/css-breakpoint-summary/v1"

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})
_WORD_RE = re.compile(r"[a-z]+")

# (min-width|max-width): 640px  |  (width <= 640px)  |  (640px <= width)
_COND_COLON = re.compile(
    r"\b(min-width|max-width|width)\s*:\s*(\d+(?:\.\d+)?)(px|rem|em)\b")
# value-first CSS-4: (640px <= width) fires when width is AT LEAST 640 -> min-width
_COND_RANGE = re.compile(
    r"(\d+(?:\.\d+)?)(px|rem|em)\s*(<=|>=|<|>)\s*(?:width\s*\)|width\b)")
# reverse CSS-4: (width <= 640px) fires when width is AT MOST 640 -> max-width
_COND_RANGE_R = re.compile(
    r"\bwidth\s*(<=|>=|<|>)\s*(\d+(?:\.\d+)?)(px|rem|em)")

_MEDIA_HEAD = re.compile(r"@media\b")
_STYLE_BLOCK = re.compile(r"<style\b[^>]*>(.*?)</style>", re.I | re.S)


class InputLaw(Exception):
    """Raised for unusable scan inputs; maps to rc 2."""


class SfwViolation(Exception):
    """Raised before any report is produced when a banned token is found."""


def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


def sfw_guard(token: str) -> str:
    """Sanitize an untrusted id for echo: charset-limited or <untrusted>."""
    if re.fullmatch(r"[A-Za-z0-9._/ -]{1,64}", token or ""):
        return token
    return "<untrusted>"


def strip_comments(text: str) -> str:
    """Blank out /* */ runs but KEEP every newline so line numbers survive."""
    out: List[str] = []
    i = 0
    while True:
        j = text.find("/*", i)
        if j < 0:
            out.append(text[i:])
            break
        out.append(text[i:j])
        k = text.find("*/", j + 2)
        seg = text[j:k] if k >= 0 else text[j:]
        out.append("".join("\n" if c == "\n" else " " for c in seg))
        if k < 0:
            break
        i = k + 2
    return "".join(out)


class Measure:
    """One width condition inside one @media query."""

    def __init__(self, source: str, line: int, kind: str, value: float,
                 unit: str, query_id: int):
        self.source = source
        self.line = line
        self.kind = kind          # min-width | max-width | width
        self.value = value
        self.unit = unit          # px | rem | em
        self.query_id = query_id  # per (source, @media match) band id

    def as_row(self) -> Dict[str, object]:
        return {
            "source": self.source, "line": self.line, "kind": self.kind,
            "value": _fmt(self.value), "unit": self.unit,
            "query_id": self.query_id,
        }


def _fmt(v: float):
    return int(v) if float(v).is_integer() else round(v, 4)



def parse_media_conditions(source: str, text: str) -> List[Measure]:
    """Walk every @media condition in comment-stripped CSS text."""
    clean = strip_comments(text)
    measures: List[Measure] = []
    for qid, mh in enumerate(_MEDIA_HEAD.finditer(clean)):
        open_brace = clean.find("{", mh.start())
        if open_brace < 0:
            continue
        cond = clean[mh.start():open_brace]
        # stop at a nested @media (its head belongs to the next match)
        nxt = _MEDIA_HEAD.search(cond, 6)
        if nxt:
            cond = cond[:nxt.start()]
        line = clean.count("\n", 0, mh.start()) + 1
        seen_query = False
        for m in _COND_COLON.finditer(cond):
            kind, value, unit = m.group(1), float(m.group(2)), m.group(3)
            measures.append(Measure(source, line, kind, value, unit, qid))
            seen_query = True
        if not seen_query:
            for m in _COND_RANGE.finditer(cond):
                value, unit, op = float(m.group(1)), m.group(2), m.group(3)
                kind = {"<=": "min-width", "<": "min-width",
                        ">=": "max-width", ">": "max-width"}[op]
                measures.append(Measure(source, line, kind, value, unit, qid))
            for m in _COND_RANGE_R.finditer(cond):
                op, value, unit = m.group(1), float(m.group(2)), m.group(3)
                kind = {"<=": "max-width", "<": "max-width",
                        ">=": "min-width", ">": "min-width"}[op]
                measures.append(Measure(source, line, kind, value, unit, qid))
    return measures


def collect_sources(root: Path, css_glob: str, html_glob: str,
                    file_filter: Optional[str]) -> Tuple[List[Tuple[str, str]], int]:
    """Return [(display_source, css_text)] deterministically sorted."""
    if not root.exists():
        raise InputLaw(f"root does not exist: {sfw_guard(str(root))}")
    if not root.is_dir():
        raise InputLaw(f"root is not a directory: {sfw_guard(str(root))}")
    pairs: List[Tuple[str, str]] = []
    css_files = sorted(root.glob(css_glob))
    for f in css_files:
        if file_filter and file_filter not in str(f.relative_to(root)):
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputLaw(f"unreadable css: {sfw_guard(str(exc))}") from exc
        tok = sfw_scan(str(f)) or sfw_scan(text)
        if tok:
            raise SfwViolation()
        pairs.append((str(f.relative_to(root)), text))
    if not css_files:
        raise InputLaw(f"zero {css_glob} sources under {sfw_guard(str(root))}")
    for f in sorted(root.glob(html_glob)):
        if file_filter and file_filter not in str(f.relative_to(root)):
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        tok = sfw_scan(str(f)) or sfw_scan(text)
        if tok:
            raise SfwViolation()
        blocks = _STYLE_BLOCK.finditer(text)
        for bi, bm in enumerate(blocks):
            block = bm.group(1)
            if "width" not in block:
                continue
            line_off = text.count("\n", 0, bm.start(1)) + 1
            disp = f"{f.relative_to(root)}<style#{bi}>@{line_off}"
            pairs.append((disp, block))
    return pairs, len(css_files)


def analyze(pairs: List[Tuple[str, str]], tolerance: float
            ) -> Tuple[List[Measure], List[Dict[str, object]], Dict[str, object]]:
    measures: List[Measure] = []
    for source, text in pairs:
        measures.extend(parse_media_conditions(source, text))
    findings: List[Dict[str, object]] = []

    px_vals = sorted({m.value for m in measures if m.unit == "px"})

    # E1 / A1 near-duplicate clusters (px only; rem clusters under A3)
    files_of: Dict[float, set] = {}
    for m in measures:
        files_of.setdefault(m.value, set()).add(_base_source(m.source))
    for a, b in zip(px_vals, px_vals[1:]):
        delta = b - a
        if delta < 2 or delta > tolerance:
            continue
        fa, fb = files_of[a], files_of[b]
        row = {
            "code": "", "values": [_fmt(a), _fmt(b)], "delta_px": _fmt(delta),
            "files_a": sorted(fa), "files_b": sorted(fb),
            "queries": sorted({f"{m.source}:{m.line}" for m in measures
                               if m.unit == "px" and m.value in (a, b)}),
        }
        row["code"] = "A1" if fa == fb else "E1"
        findings.append(row)

    # A2 desktop-first ratio
    n_min = sum(1 for m in measures if m.kind == "min-width")
    n_max = sum(1 for m in measures if m.kind == "max-width")
    if n_max > n_min:
        findings.append({"code": "A2", "min_width_queries": n_min,
                         "max_width_queries": n_max})

    # A3 mixed units
    units = sorted({m.unit for m in measures})
    if "px" in units and ("rem" in units or "em" in units):
        findings.append({"code": "A3", "units": units,
                         "rem_rows": sorted({f"{m.source}:{m.line}"
                                             for m in measures
                                             if m.unit in ("rem", "em")})})

    # A4 band overlap between DIFFERENT @media queries (px)
    mins: Dict[Tuple[float, int, str], None] = {}
    maxs: Dict[Tuple[float, int, str], None] = {}
    for m in measures:
        if m.unit != "px":
            continue
        (mins if m.kind == "min-width" else maxs if m.kind == "max-width"
         else {}).setdefault((m.value, m.query_id, m.source))
    for (mv, mq, ms) in sorted(mins):
        for (vv, vq, vs) in sorted(maxs):
            if (ms, mq) == (vs, vq):
                continue
            if vv >= mv + 2:
                findings.append({"code": "A4", "min_px": _fmt(mv),
                                 "max_px": _fmt(vv),
                                 "overlap_px": _fmt(vv - mv + 1),
                                 "min_at": f"{ms}:{_line_of(measures, mv, mq, ms)}",
                                 "max_at": f"{vs}:{_line_of(measures, vv, vq, vs)}"})

    # A5 singleton breakpoints
    occ: Dict[Tuple[float, str], int] = {}
    for m in measures:
        occ[(m.value, m.unit)] = occ.get((m.value, m.unit), 0) + 1
    for (v, u), c in sorted(occ.items()):
        if c == 1:
            src = next(f"{m.source}:{m.line}" for m in measures
                       if m.value == v and m.unit == u)
            findings.append({"code": "A5", "value": _fmt(v), "unit": u,
                             "at": src})

    hist = {}
    for m in measures:
        k = f"{_fmt(m.value)}{m.unit}"
        hist[k] = hist.get(k, 0) + 1
    census = {
        "sources_css": len({_base_source(s) for s, _ in pairs
                            if "<style" not in s}),
        "sources_inline": sum(1 for s, _ in pairs if "<style" in s),
        "measures": len(measures),
        "distinct_widths": len({(m.value, m.unit) for m in measures}),
        "min_width_queries": n_min,
        "max_width_queries": n_max,
        "units": units,
        "px_span": ([_fmt(min(px_vals)), _fmt(max(px_vals))] if px_vals else None),
        "histogram": [
            {"width": k, "count": hist[k],
             "files": sorted({_base_source(m.source) for m in measures
                              if f"{_fmt(m.value)}{m.unit}" == k})}
            for k in sorted(hist, key=lambda s: (-hist[s], s))
        ],
    }
    return measures, findings, census


def _base_source(source: str) -> str:
    return source.split("<style", 1)[0]


def _line_of(measures: List[Measure], value: float, qid: int,
             source: str) -> int:
    for m in measures:
        if m.value == value and m.query_id == qid and m.source == source:
            return m.line
    return 0


def render_md(census: Dict[str, object],
              errors: List[Dict[str, object]],
              advisories: List[Dict[str, object]]) -> str:
    L: List[str] = []
    L.append("# CSS Breakpoint Summary (l3-portfolio/css-breakpoint-summary/v1)")
    L.append("")
    L.append(f"- stylesheets: {census['sources_css']}  |  inline &lt;style&gt; blocks: "
             f"{census['sources_inline']}  |  width conditions: "
             f"{census['measures']}  |  distinct: {census['distinct_widths']}")
    L.append(f"- min-width queries: {census['min_width_queries']}  |  "
             f"max-width queries: {census['max_width_queries']}  |  "
             f"units: {', '.join(census['units']) or '-'}")
    span = census["px_span"]
    if span:
        L.append(f"- px span: {span[0]}px .. {span[1]}px")
    L.append(f"- findings: {len(errors)} error / {len(advisories)} advisory")
    L.append("")
    L.append("## Breakpoint histogram")
    L.append("")
    L.append("|width|count|files|")
    L.append("|---|---:|---|")
    for row in census["histogram"]:
        L.append(f"|{row['width']}|{row['count']}|{', '.join(row['files'])}|")
    L.append("")
    for title, rows in (("Errors", errors), ("Advisories", advisories)):
        if not rows:
            continue
        L.append(f"## {title}")
        L.append("")
        for f in rows:
            code = f["code"]
            if code in ("E1", "A1"):
                L.append(f"- **{code}** `{f['values'][0]}px` vs `{f['values'][1]}px` "
                         f"(delta {f['delta_px']}px) — files {', '.join(f['files_a'])} "
                         f"↔ {', '.join(f['files_b'])}")
            elif code == "A2":
                L.append(f"- **A2** desktop-first corpus: {f['max_width_queries']} "
                         f"max-width vs {f['min_width_queries']} min-width queries")
            elif code == "A3":
                L.append(f"- **A3** mixed width units {', '.join(f['units'])}: "
                         f"{', '.join(f['rem_rows'])}")
            elif code == "A4":
                L.append(f"- **A4** band overlap {f['min_px']}px..{f['max_px']}px "
                         f"({f['overlap_px']}px shared): `{f['min_at']}` vs `{f['max_at']}`")
            elif code == "A5":
                L.append(f"- **A5** singleton `{f['value']}{f['unit']}` used once: "
                         f"`{f['at']}`")
        L.append("")
    return "\n".join(L) + "\n"


def build_report(root: Path, tolerance: float, css_glob: str, html_glob: str,
                 file_filter: Optional[str]) -> Dict[str, object]:
    pairs, _n_css = collect_sources(root, css_glob, html_glob, file_filter)
    measures, findings, census = analyze(pairs, tolerance)
    errors = [f for f in findings if f["code"].startswith("E")]
    advisories = [f for f in findings if f["code"].startswith("A")]
    return {
        "schema": SCHEMA,
        "root": str(root),
        "options": {"tolerance_px": _fmt(tolerance), "css_glob": css_glob,
                    "html_glob": html_glob, "file_filter": file_filter or None},
        "census": census,
        "findings": sorted(findings,
                           key=lambda f: (f["code"], json.dumps(f, sort_keys=True))),
        "summary": {
            "errors": len(errors), "advisories": len(advisories),
            "counts": {code: sum(1 for f in findings if f["code"] == code)
                       for code in sorted({f["code"] for f in findings})},
        },
        "_measures": [m.as_row() for m in
                      sorted(measures, key=lambda m: (m.source, m.line, m.kind, m.value))],
        "_errors": errors, "_advisories": advisories,
        "exit_code": 1 if errors else 0,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="css_breakpoint_summary_cli.py",
        description="Census @media width breakpoints across stylesheets; "
                    "flag inconsistent breakpoints (E1/A1-A5) into Markdown.")
    ap.add_argument("--root", default="site", help="directory to scan")
    ap.add_argument("--css-glob", default="**/*.css")
    ap.add_argument("--html-glob", default="**/*.html")
    ap.add_argument("--file", default=None, help="substring source filter")
    ap.add_argument("--tolerance-px", type=float, default=20.0,
                    help="near-duplicate cluster bound (default 20)")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories fail the gate like errors")
    ap.add_argument("--json", action="store_true", dest="json_stdout",
                    help="print the JSON payload instead of Markdown")
    ap.add_argument("--json-out", default=None, help="write JSON payload here")
    ap.add_argument("--md-out", default=None, help="write Markdown report here")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout")
    try:
        args = ap.parse_args(argv)
    except SystemExit:
        return 4
    if args.tolerance_px < 0:
        print("usage: --tolerance-px must be >= 0", file=sys.stderr)
        return 4
    root = Path(args.root)
    try:
        rep = build_report(root, args.tolerance_px, args.css_glob,
                           args.html_glob, args.file)
    except InputLaw as exc:
        print(f"InputLaw: {exc}", file=sys.stderr)
        return 2
    except SfwViolation:
        print("SFW fail-closed: banned token in scope. No report written.",
              file=sys.stderr)
        return 3

    if args.strict_advisories:
        rep["exit_code"] = 1 if (rep["_errors"] or rep["_advisories"]) else 0
    payload = {k: v for k, v in rep.items() if not k.startswith("_")}
    md = render_md(rep["census"], rep["_errors"], rep["_advisories"])
    # final SFW sweep over RENDERED output (a token cannot ride the report)
    if sfw_scan(md) or sfw_scan(json.dumps(payload, sort_keys=True)):
        print("SFW fail-closed: banned token in report. No report written.",
              file=sys.stderr)
        return 3
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if not args.quiet:
        if args.json_stdout:
            print(json.dumps(payload, indent=1, sort_keys=True))
        else:
            print(md, end="")
    s = payload["summary"]
    if not args.quiet and not args.json_stdout:
        print(f"W115 census: sources={rep['census']['sources_css']} "
              f"widths={rep['census']['measures']} errors={s['errors']} "
              f"advisories={s['advisories']}")
    return rep["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
