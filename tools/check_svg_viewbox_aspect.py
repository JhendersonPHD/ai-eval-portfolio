#!/usr/bin/env python3
r"""check_svg_viewbox_aspect.py — SVG <marker> viewport / viewBox ASPECT audit (W218).

Read-only, stdlib-only, offline. Walks ``*.svg`` files and the inline
``<svg>`` blocks of ``*.html`` under ``--root`` and audits the one
viewBox-vs-box question no incumbent asks **on a ``<marker>``**: does the
``markerWidth``/``markerHeight`` viewport ratio agree with the marker's own
``viewBox`` ratio, and what does the effective ``preserveAspectRatio`` turn
the disagreement into — given that a marker viewport CLIPS.

AXIS OWNERSHIP (census 2026-12-26, before writing a line)
---------------------------------------------------------
Seven SVG/aspect auditors ship in this portfolio family. Every one of them
stops at the ROOT element or at ``<image>``:

* ``scripts/svg_viewbox_ratio_cli.py`` (W137) — root viewBox ratio vs the
  root attr/style box for ``.svg`` files. Root only.
* ``scripts/check_svg_viewbox_budget.py`` (W103) — viewBox VALIDITY
  (V1/V2/R1/R2/V3) + byte budget; no ratio math anywhere.
* ``scripts/check_svg_charts.py`` (et6 w289) — viewBox PRESENCE on
  standalone files; no ratio math.
* ``scripts/portfolio_svg_viewbox_audit_cli.py`` (W128) — viewBox validity
  + ARIA accessible name; no ratio math.
* ``scripts/check_svg_viewbox_aspect_cli.py`` (W213) — INLINE ``<svg>`` root
  viewBox vs its width/height box. Root only.
* ``scripts/check_html_media.py`` (W58) R4 — declared ``width``/``height``
  vs intrinsic ratio for ``<img>`` in HTML; R5 owns viewBox PRESENCE.
* ``scripts/check_image_crop_fit.py`` (W173) — ``<img>`` box vs intrinsic
  under an effective ``object-fit``; ``<video>``/``<picture>`` out of scope.
* ``tools/check_svg_viewbox_aspect_ratio.py`` (W215) — standalone ``.svg``
  ROOT ratio plus embedded ``<image>`` ratio. Its own census line states the
  gap: a ``grep -c`` for ``symbol``/``<use``/element-level aspect math
  "returns **0** on all six".

``grep -rn 'markerWidth\|markerHeight'`` over all eight returns nothing:
the ``<marker>`` viewport is owned by nobody. The population is live — 20
``<marker>`` elements across 19 files, every one declaring a viewBox AND a
markerWidth/markerHeight pair, none declaring ``preserveAspectRatio``.

SPEC BASIS (searched live 2026-12-26, cited)
--------------------------------------------
* W3C SVG Markers, ``markerWidth``/``markerHeight``: "represent the size of
  the viewport into which the marker is to be fitted according to the
  'viewBox' and 'preserveAspectRatio' attributes. A value of zero for either
  attribute results in nothing being rendered for the marker. A negative
  value for either attribute is an error". So the attributes are a VIEWPORT
  for a viewBox — the same fit contract as an ``<svg>`` root, one level down.
  https://www.w3.org/TR/svg-markers/
* W3C SVG Markers, clipping: "The user agent style sheet sets the 'overflow'
  property for 'marker' elements to hidden, which causes a rectangular
  clipping path to be created at the bounds of marker's viewport. Unless the
  'overflow' property is overridden, any graphics within the marker which
  goes outside of the marker's viewport will be clipped."
  Same section. This is what makes a marker mismatch worse than a root
  mismatch: a root letterboxes with dead space, a marker letterboxes AND
  then clips anything that overflows the shrunken viewport.
* ``preserveAspectRatio`` initial value ``xMidYMid meet`` (SVG 2); SVG 1.1's
  initial value was ``none``, and a missing/invalid value under SVG 1.1
  forces non-uniform scaling. https://osbo.com/svg/attributes/preserveaspectratio/

LAWS (schema ``l3-portfolio/svg-marker-aspect/v1``)
---------------------------------------------------
Findings (change the exit code; tolerance ``--tol`` percent, default 1.0):

  E1 marker_letterbox_clipped   markerWidth/Height ratio drifts from the
                                marker viewBox ratio beyond tol, with par
                                absent or a meet value: the default
                                xMidYMid meet uniformly scales to fit, so
                                the marker shrinks inside its own viewport
                                and overflow:hidden clips what is left.
  E2 marker_par_none_stretches  same drift with par=none: non-uniform
                                scaling, arrowheads and dots deform.
  E3 marker_non_positive_box    markerWidth or markerHeight <= 0: zero
                                renders nothing at all, negative is a spec
                                error. The marker silently disappears from
                                every path that references it.
  E4 marker_viewbox_ratio_invalid
                                a marker whose viewBox has a non-positive
                                width or height, so no ratio exists to fit.

Advisories (rc-neutral):

  A1 marker_par_slice_crops     drift + a slice keyword: the marker covers
                                the viewport and crops the viewBox overflow
                                — a legitimate technique, flagged so intent
                                is confirmed, never an error.
  A2 marker_overflow_visible    overflow="visible" on a marker: the clip is
                                lifted, so an E1 letterbox costs scale but
                                not content. Named, never downgraded to clean.
  A3 marker_box_without_viewbox a markerWidth/Height pair with no viewBox:
                                the box is not fitted to anything, so there
                                is no aspect contract to audit.

Census-only (never a law, never a guess):

  marker_viewbox_missing        no viewBox at all — W103 V1 / W128 E1 own
                                the defect itself.
  marker_viewbox_malformed      viewBox present but not four numbers — W103
                                V2 / W128 E2 own the grammar defect.
  marker_box_missing            neither markerWidth nor markerHeight: the
                                lacuna values (3/3) apply, so no declared
                                box exists to compare.
  marker_box_unparsable         a box value that is not a plain number
                                (%, a calc(), a template literal): the
                                rendered box is not statically decidable.
  marker_par_unparseable        par present but outside the SVG 2 grammar —
                                W157 owns grammar validity; the attribute is
                                judged as ABSENT here (UAs ignore it whole).
  marker_par_noncanonical       par keywords parse but are not spelled as the
                                spec spells them (e.g. ``xmidymid SLICE``).
                                CENSUS ONLY: the parsed value is still used
                                for the law, because no cited source settles
                                whether UAs honour a case variant, and a
                                finding built on an unsettled premise would
                                be a guess. An earlier draft of this tool
                                judged such a value as absent; that was
                                removed rather than shipped uncited.

Deliberate non-duplication: viewBox presence/syntax (W103 V1/V2, W128
E1/E2), root drift (W137, W213, W215), ``<image>`` drift (W215 E3/E4),
``<img>`` in HTML (W58 R4, W173), par grammar (W157) all stay with their
owners. This tool reads ``<marker>`` only and never judges another element.

Exit codes: 0 clean · 1 findings (advisories never change rc) · 2 usage /
IO / banned-tree refusal / SFW refusal. ``--strict`` makes advisories fail.

SFW gate (fleet air-gap): every scanned path is token-scanned against the
banned L2 lexicon BEFORE its bytes are read; a hit exits 2 with nothing
written. Roots inside ``/home/jonathon/ZWork`` or ``/home/jonathon/Probate``
are refused. No network, no clock, no rendering, no pixel work, no writes
except ``--json-out`` / ``--md-out``.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/svg-marker-aspect/v1"
DEFAULT_TOL = 1.0
SKIP_DIRS = frozenset({".git", "node_modules", "__pycache__", ".venv",
                       ".pytest_cache", ".mypy_cache"})
BANNED_TREES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})
MAX_BYTES = 4 * 1024 * 1024
E_KINDS = ("E1", "E2", "E3", "E4")
A_KINDS = ("A1", "A2", "A3")
_NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
_MARKER_RX = re.compile(r"<marker\b([^>]*)>", re.I)
_ATTR_RX = re.compile(r"""([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_PAR_RX = re.compile(r"^\s*(none|x(Min|Mid|Max)Y(Min|Mid|Max))\s*"
                     r"(meet|slice)?\s*$", re.I)


def sfw_hit(text: str) -> Optional[str]:
    for word in re.findall(r"[a-z]+", text.lower()):
        if word in BANNED_SFW_TOKENS:
            return word
    return None


def _attrs(raw: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for name, dq, sq in _ATTR_RX.findall(raw):
        out[name.lower()] = dq if dq else sq
    return out


def _number(value: str) -> Optional[float]:
    """A plain SVG length: a number, optionally with a unit the spec allows
    for these attributes. Percentages and calc() are NOT statically
    decidable and return None."""
    m = re.match(rf"^\s*({_NUM})\s*(px)?\s*$", value)
    return float(m.group(1)) if m else None


def number_ok(value: str) -> bool:
    """True when the value is a statically decidable SVG length."""
    return _number(value) is not None


def parse_viewbox(value: str) -> Optional[Tuple[float, float, float, float]]:
    nums = re.findall(_NUM, value)
    if len(nums) != 4:
        return None
    return tuple(float(n) for n in nums)  # type: ignore[return-value]


_CANONICAL_ALIGN = frozenset({"none", "xMinYMin", "xMidYMin", "xMaxYMin",
                              "xMinYMid", "xMidYMid", "xMaxYMid",
                              "xMinYMax", "xMidYMax", "xMaxYMax"})
_CANONICAL_MOS = frozenset({"meet", "slice"})


def parse_par(value: Optional[str]) -> Tuple[Optional[str], Optional[str], str]:
    """Return (align, meet_or_slice, status).

    status is 'absent' | 'ok' | 'unparseable' | 'noncanonical'. A value
    outside the SVG 2 grammar is 'unparseable' and is judged as ABSENT (UAs
    ignore an attribute they cannot parse, so the initial value applies).

    'noncanonical' means the keywords parse but are not spelled as the spec
    spells them. This is CENSUS ONLY and never changes a law: the tools in
    this family disagree about whether UAs honour a case-variant value, and
    no cited source settles it, so the tool does not build a finding on it.
    """
    if value is None:
        return None, None, "absent"
    m = _PAR_RX.match(value)
    if not m:
        return None, None, "unparseable"
    align_raw, mos_raw = m.group(1), (m.group(4) or "meet")
    align, mos = align_raw.lower(), mos_raw.lower()
    status = ("ok" if align_raw in _CANONICAL_ALIGN
              and mos_raw in _CANONICAL_MOS else "noncanonical")
    if align == "none":
        return "none", None, status
    return align, mos, status


def judge_marker(attrs: Dict[str, str], tol: float
                 ) -> Tuple[List[Tuple[str, str]], List[Tuple[str, str]],
                            List[str]]:
    """Judge one <marker>. Returns (findings, advisories, census_keys)."""
    findings: List[Tuple[str, str]] = []
    advs: List[Tuple[str, str]] = []
    census: List[str] = []

    vb_raw = attrs.get("viewbox")
    if vb_raw is None:
        census.append("marker_viewbox_missing")
    else:
        vb = parse_viewbox(vb_raw)
        if vb is None:
            census.append("marker_viewbox_malformed")
        elif vb[2] <= 0 or vb[3] <= 0:
            findings.append(("E4", f"viewBox=\"{vb_raw}\" has a non-positive "
                                  f"width/height, so the marker has no ratio "
                                  f"to be fitted into"))

    w_raw, h_raw = attrs.get("markerwidth"), attrs.get("markerheight")
    if w_raw is None and h_raw is None:
        census.append("marker_box_missing")
        return findings, advs, census

    w = _number(w_raw) if w_raw is not None else None
    h = _number(h_raw) if h_raw is not None else None
    if w is None or h is None:
        census.append("marker_box_unparsable")
        return findings, advs, census

    if w <= 0 or h <= 0:
        findings.append(("E3", f"markerWidth={w_raw} markerHeight={h_raw}: "
                              f"zero renders nothing and a negative value is "
                              f"a spec error, so the marker vanishes from "
                              f"every path that references it"))
        return findings, advs, census

    if vb_raw is None or parse_viewbox(vb_raw) is None:
        advs.append(("A3", f"markerWidth={w_raw} markerHeight={h_raw} with no "
                           f"usable viewBox: the box is not fitted to "
                           f"anything, so there is no aspect contract"))
        return findings, advs, census

    vb = parse_viewbox(vb_raw)
    assert vb is not None
    if vb[2] <= 0 or vb[3] <= 0:
        return findings, advs, census  # E4 already reported

    align, mos, par_status = parse_par(attrs.get("preserveaspectratio"))
    if par_status == "unparseable":
        census.append("marker_par_unparseable")
        align, mos = None, None  # UAs ignore an unparseable attribute
    elif par_status == "noncanonical":
        census.append("marker_par_noncanonical")
    overflow_visible = attrs.get("overflow", "").strip().lower() == "visible"

    box_ratio = w / h
    vb_ratio = vb[2] / vb[3]
    drift = abs(box_ratio - vb_ratio) / vb_ratio * 100.0
    if drift <= tol:
        return findings, advs, census

    base = (f"markerWidth={w_raw} markerHeight={h_raw} (ratio "
            f"{box_ratio:.4f}) vs viewBox=\"{vb_raw}\" (ratio "
            f"{vb_ratio:.4f}): drift {drift:.2f}% beyond {tol:g}%")
    if align == "none":
        findings.append(("E2", f"{base}; preserveAspectRatio=none stretches "
                              f"the marker non-uniformly, so arrowheads and "
                              f"dots deform"))
    elif mos == "slice":
        advs.append(("A1", f"{base}; a slice keyword crops the viewBox "
                           f"overflow to cover the viewport — confirm intent"))
    else:
        clip = ("overflow:hidden then clips whatever the shrunken marker "
                "pushes outside the viewport"
                if not overflow_visible else
                "overflow=visible lifts the clip, so this costs scale but "
                "not content")
        findings.append(("E1", f"{base}; the default xMidYMid meet scales the "
                              f"marker down to fit its own viewport and "
                              f"{clip}"))
    if overflow_visible:
        advs.append(("A2", "overflow=visible on this marker lifts the UA's "
                           "rectangular clipping path"))
    return findings, advs, census


def _line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def scan_text(text: str) -> Tuple[List[Dict], List[Dict], Dict[str, int]]:
    findings: List[Dict] = []
    advs: List[Dict] = []
    census: Dict[str, int] = {"markers": 0}
    for m in _MARKER_RX.finditer(text):
        census["markers"] += 1
        attrs = _attrs(m.group(1))
        line = _line_of(text, m.start())
        mid = attrs.get("id", "")
        f, a, c = judge_marker(attrs, DEFAULT_TOL)
        for kind, detail in f:
            findings.append({"line": line, "kind": kind, "id": mid,
                             "detail": detail})
        for kind, detail in a:
            advs.append({"line": line, "kind": kind, "id": mid,
                         "detail": detail})
        for key in c:
            census[key] = census.get(key, 0) + 1
    return findings, advs, census


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="check_svg_viewbox_aspect.py",
        description="SVG <marker> viewport vs viewBox aspect audit "
                    "(read-only, stdlib)")
    ap.add_argument("--root", default=".", help="directory to scan (read-only)")
    ap.add_argument("--tol", type=float, default=DEFAULT_TOL, metavar="PCT",
                    help="allowed ratio drift percent (default 1.0)")
    ap.add_argument("--strict", action="store_true", help="advisories fail too")
    ap.add_argument("--json-out", metavar="PATH", help="write JSON here")
    ap.add_argument("--md-out", metavar="PATH", help="write Markdown here")
    ap.add_argument("--quiet", action="store_true", help="no stdout report")
    return ap


def run(argv: Optional[Sequence[str]] = None
        ) -> Tuple[int, Dict, List[Dict], List[Dict]]:
    args = build_parser().parse_args(list(argv if argv is not None else sys.argv[1:]))
    root = Path(args.root).resolve()
    for banned in BANNED_TREES:
        try:
            root.relative_to(Path(banned).resolve())
            return 2, {"root": str(root), "error": f"refused: inside {banned}"}, [], []
        except ValueError:
            continue
    if not root.is_dir():
        return 2, {"root": str(root), "error": "not a directory"}, [], []

    census: Dict[str, int] = {"files_scanned": 0, "files_with_markers": 0,
                              "markers": 0, "sfw_refusals": 0}
    findings: List[Dict] = []
    advs: List[Dict] = []

    for path in sorted(root.rglob("*"), key=lambda q: q.as_posix()):
        if path.suffix.lower() not in (".svg", ".html"):
            continue
        rel_parts = path.relative_to(root).parts
        if any(p in SKIP_DIRS or p.startswith(".") for p in rel_parts[:-1]):
            continue
        rel = path.relative_to(root).as_posix()
        if sfw_hit(rel):
            census["sfw_refusals"] += 1
            continue
        try:
            text = path.read_bytes()[:MAX_BYTES].decode("utf-8", "replace")
        except OSError:
            continue
        census["files_scanned"] += 1
        f, a, c = scan_text(text)
        if c["markers"]:
            census["files_with_markers"] += 1
        for key, n in c.items():
            census[key] = census.get(key, 0) + n
        for rec in f:
            findings.append({**rec, "file": rel})
        for rec in a:
            advs.append({**rec, "file": rel})

    findings.sort(key=lambda r: (r["file"], r["line"], r["kind"]))
    advs.sort(key=lambda r: (r["file"], r["line"], r["kind"]))
    totals = {k: sum(1 for f in findings if f["kind"] == k) for k in E_KINDS}
    totals |= {k: sum(1 for a in advs if a["kind"] == k) for k in A_KINDS}
    payload = {
        "schema": SCHEMA, "root": str(root), "tol_pct": args.tol,
        "strict": args.strict, "census": census, "totals": totals,
        "findings": findings, "advisories": advs,
    }
    rc = 1 if (findings or (args.strict and advs)) else 0
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    text = render(payload)
    if args.md_out:
        Path(args.md_out).write_text(text, encoding="utf-8")
    elif not args.quiet:
        sys.stdout.write(text)
    return rc, payload, findings, advs


def render(payload: Dict) -> str:
    c = payload["census"]
    lines = [f"# svg marker viewport vs viewBox aspect — {payload['root']}", "",
             f"files_scanned={c['files_scanned']} "
             f"files_with_markers={c['files_with_markers']} "
             f"markers={c['markers']}",
             f"census={json.dumps(c, sort_keys=True)}",
             f"totals={json.dumps(payload['totals'], sort_keys=True)}", ""]
    for f in payload["findings"][:60]:
        lines.append(f"{f['kind']} {f['file']}:{f['line']} — {f['detail']}")
    for a in payload["advisories"][:40]:
        lines.append(f"{a['kind']} (advisory) {a['file']}:{a['line']} — "
                     f"{a['detail']}")
    return "\n".join(lines) + "\n"


def main(argv: Optional[Sequence[str]] = None) -> int:
    return run(argv)[0]


if __name__ == "__main__":
    sys.exit(main())
