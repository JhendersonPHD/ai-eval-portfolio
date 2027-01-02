"""mm2_svg_viewbox_ok.py — SVG viewBox/title validator + img-pair reconciler (W561).

Pure stdlib (``html.parser``), offline, no clock, byte-deterministic. Answers
three questions no incumbent answers together:

1. does every ``<svg>`` root (inline in an HTML page, or the root of a
   standalone ``.svg`` file) declare *valid* drawing dimensions — a
   spec-grammar ``viewBox`` and/or an absolute ``width``/``height`` pair —
   and do those two sources agree on the same aspect ratio;
2. does every *informative* svg root carry a real ``<title>`` child whose
   text actually names something (not empty, not a bare placeholder);
3. for ``<img src="*.svg" width height>`` pairs — the exact population W560's
   ``mm2_cls_shift_guard`` reported as 18 ``CS05_file_unverifiable`` warnings
   on the live site — does the declared pair agree with the **file's own**
   ratio, read by parsing the ``.svg`` header itself.

Why this is not a re-run of the neighbours (collision map, all read first):
``mm2_svg_viewbox_chk`` (VB01-VB11) grades the viewBox *inside one element*
and its box against its parent viewport, and never sees a ``<title>`` or an
hosting ``<img>``; ``svg_a11y_attrs`` A3 rejects a bad viewBox with a coarse
split (no SVG 2 number grammar, no e-notation, no ``inf``) and A2 treats a
declared width+height as making viewBox optional without ever comparing the
two ratios; ``mm2_cls_shift_guard`` (W560) stops at "SVG pairs have no header
dims, a human must confirm" — this module IS that confirmation, parsing the
SVG header to produce the truth the img pair is checked against;
``mm2_svg_role_audit`` (W557) owns role/title-node a11y for inline svgs but
says nothing about dimensions, standalone files, or img pairing, and its
SR03 fires even on svgs that carry a legitimate name elsewhere in the
document — VO04 here is deliberately weaker (warning) and scoped to the
root's own title so the two tools agree on severity intent.

Laws (``svg`` roots; decorative roots — effective ``aria-hidden="true"``
inherited or ``role="presentation"``/``"none"`` — skip VO04/VO05):

  1. VO01_bad_viewbox (ERROR)         — viewBox present but malformed /
     zero / negative extent under the SVG 2 grammar (4 numbers, whitespace
     or ONE comma separators, finite decimal, positive width+height).
  2. VO02_no_intrinsic_ratio (WARNING) — no usable viewBox AND no absolute
     width+height pair: the root has no intrinsic aspect ratio; in an
     ``<img>`` it falls back to the CSS default object box (300x150) and
     the browser invents the layout.
  3. VO03_dim_viewbox_conflict (WARNING) — absolute width+height AND a
     valid viewBox both present but their ratios disagree by more than
     ``tol`` (default 2%): content is letter-boxed or cropped inside the
     file itself, before any host element sees it.
  4. VO04_missing_title (WARNING)     — informative root with no DIRECT
     ``<title>`` child (a title nested in ``<g>`` names the group, not the
     image; a self-closing ``<svg/>`` can have none).
  5. VO05_vacuous_title (WARNING)     — root title exists but its
     entity-decoded, stripped text is empty or a bare placeholder from
     ``VACUOUS_TITLES`` (W557's set, imported not forked).
  6. VO06_img_pair_ratio_mismatch (ERROR) — an ``<img>`` whose src resolves
     to a readable local ``.svg`` declares an absolute width+height pair
     whose ratio disagrees with the FILE's own ratio by more than ``tol``:
     guaranteed layout shift when the image arrives, and the W560 CS05
     confirmation the owner-gated list demanded.
  7. VO07_unreserved_dimensionless_svg (WARNING) — img points at an svg
     file that has NO intrinsic ratio and the img declares no absolute
     pair either: nothing anywhere reserves a predictable box.

Public API:
  * ``scan_svg_roots(markup)``  -> svg records, document order
  * ``root_geometry(rec, *, tol)`` -> parsed viewbox/width/height/ratio
  * ``svg_findings(records, *, tol)`` -> VO01-VO05 findings
  * ``inspect_markup(markup, *, source, ...)`` -> full report dict
  * ``inspect_path(path, ...)`` -> report over a UTF-8 file
  * ``format_report(report)`` -> CI log lines (no clock)
  * ``inspect_files(paths, *, root)`` -> multi-file aggregate
  * ``main(argv)`` -> CLI; exit 0 pass / 1 errors / 2 usage or unreadable

Schema: ``l3-portfolio/mm2-svg-viewbox-ok/v1``.
Citations: w3.org/TR/SVG2/geometry.html#ViewBox (viewBox grammar, negative =
attribute error), w3.org/TR/SVG2/coords.html#Sizing (viewBox vs width/height
interaction, preserveAspectRatio), w3.org/TR/css-images-3/#sizing (replaced
element intrinsic dimensions; SVG without intrinsic ratio -> default 300x150),
w3.org/TR/WCAG20-TECHS/G94 + web.dev/optimize-cls (img dimensions reserve).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from mm2_svg_role_audit import VACUOUS_TITLES
from mm2_svg_viewbox_chk import DEFAULT_TOL, parse_length, parse_viewbox

SCHEMA = "l3-portfolio/mm2-svg-viewbox-ok/v1"

VO_BAD_VIEWBOX = "VO01_bad_viewbox"
VO_NO_RATIO = "VO02_no_intrinsic_ratio"
VO_RATIO_CONFLICT = "VO03_dim_viewbox_conflict"
VO_MISSING_TITLE = "VO04_missing_title"
VO_VACUOUS_TITLE = "VO05_vacuous_title"
VO_IMG_RATIO_MISMATCH = "VO06_img_pair_ratio_mismatch"
VO_IMG_UNRESERVED = "VO07_unreserved_dimensionless_svg"

#: codes whose severity is "error"; anything else in ALL_CODES is a warning.
ERROR_CODES = frozenset({VO_BAD_VIEWBOX, VO_IMG_RATIO_MISMATCH})
WARNING_CODES = frozenset({VO_NO_RATIO, VO_RATIO_CONFLICT, VO_MISSING_TITLE,
                           VO_VACUOUS_TITLE, VO_IMG_UNRESERVED})
ALL_CODES = ERROR_CODES | WARNING_CODES

#: roles marking a root decorative for the title laws (VO04/VO05 exempt).
DECORATIVE_ROLES = frozenset({"presentation", "none"})

#: elements that never take children here; pushing them would mis-parent a
#: following sibling title (same law table as W557, imported by value).
_VOID_TAGS = frozenset({
    "area", "base", "br", "circle", "col", "ellipse", "embed", "hr",
    "image", "img", "input", "line", "link", "meta", "path", "polygon",
    "polyline", "rect", "source", "stop", "track", "use", "wbr",
})

_WS = re.compile(r"\s+")
_PCT = re.compile(r"%([0-9A-Fa-f]{2})")
_ROUND = 6


class SvgViewboxError(ValueError):
    """Raised on contract violations of this module's inputs."""


__all__ = [
    "SCHEMA", "ERROR_CODES", "WARNING_CODES", "ALL_CODES", "DECORATIVE_ROLES",
    "VO_BAD_VIEWBOX", "VO_NO_RATIO", "VO_RATIO_CONFLICT", "VO_MISSING_TITLE",
    "VO_VACUOUS_TITLE", "VO_IMG_RATIO_MISMATCH", "VO_IMG_UNRESERVED",
    "SvgViewboxError", "scan_svg_roots", "root_geometry", "svg_findings",
    "inspect_markup", "inspect_path", "format_report", "inspect_files",
    "main",
]


def _r(value: float) -> float:
    """Round for report stability; -0.0 collapses to 0.0."""
    out = round(float(value), _ROUND)
    return 0.0 if out == 0 else out


def _norm(value: Optional[str]) -> str:
    return (value or "").strip().lower()



# -- scanning -----------------------------------------------------------------


class _Collector:
    """One HTMLParser walk: every <svg> root (attrs + title) and <img>."""

    def __init__(self) -> None:
        self.svgs: List[Dict[str, Any]] = []
        self.imgs: List[Dict[str, Any]] = []
        self._line = 1
        self._hidden_depth = 0
        # (tag, owning svg record or None, captures title text, own hidden)
        self._stack: List[Tuple[str, Optional[Dict[str, Any]], bool, bool]] = []

    def _push(self, tag: str, rec: Optional[Dict[str, Any]], captures: bool,
              own_hidden: bool) -> None:
        if own_hidden:
            self._hidden_depth += 1
        self._stack.append((tag, rec, captures, own_hidden))

    def start(self, tag: str, attrs: Dict[str, Optional[str]],
              selfclosed: bool) -> None:
        own_hidden = _norm(attrs.get("aria-hidden")) == "true"
        # ARIA inheritance: an aria-hidden ancestor hides the svg too; a
        # child aria-hidden="false" cannot re-expose it (W557's lesson).
        hidden_effective = own_hidden or self._hidden_depth > 0
        svg_rec: Optional[Dict[str, Any]] = None
        if self._stack and self._stack[-1][0] == "svg":
            svg_rec = self._stack[-1][1]

        if tag == "svg":
            rec: Dict[str, Any] = {
                "index": len(self.svgs),
                "line": self._line,
                "self_closed": selfclosed,
                "id": (attrs.get("id") or "").strip(),
                "role": _norm(attrs.get("role")),
                "aria_hidden": _norm(attrs.get("aria-hidden")),
                "hidden_effective": "true" if hidden_effective else "false",
                "label": (attrs.get("aria-label") or "").strip(),
                "attrs": {k: ("" if v is None else v) for k, v in attrs.items()},
                "title_present": False,
                "title_text": "",
                "title_seen": False,
                "title_parts": [],
            }
            self.svgs.append(rec)
            if not selfclosed:
                self._push(tag, rec, False, own_hidden)
            return

        if tag == "title":
            owns = svg_rec is not None and not svg_rec["title_seen"]
            if svg_rec is not None:
                svg_rec["title_seen"] = True
                if owns:
                    svg_rec["title_present"] = True
            if not selfclosed:
                self._push(tag, svg_rec if owns else None, owns, own_hidden)
            return

        if tag == "img":
            self.imgs.append({
                "index": len(self.imgs),
                "line": self._line,
                "id": (attrs.get("id") or "").strip(),
                "attrs": {k: ("" if v is None else v) for k, v in attrs.items()},
            })
            return

        if tag in _VOID_TAGS or selfclosed:
            return
        self._push(tag, None, False, own_hidden)

    def end(self, tag: str) -> None:
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i][0] == tag:
                entry = self._stack[i]
                if entry[2] and entry[1] is not None:
                    entry[1]["title_text"] += "".join(entry[1]["title_parts"])
                    entry[1]["title_parts"] = []
                self._hidden_depth -= sum(1 for e in self._stack[i:] if e[3])
                del self._stack[i:]
                break

    def data(self, text: str) -> None:
        if self._stack:
            tag, rec, captures, _ = self._stack[-1]
            if captures and rec is not None and tag == "title":
                rec["title_parts"].append(text)


class _Parser(HTMLParser):
    """Thin bridge: forwards tag/text events + line numbers."""

    def __init__(self, collector: _Collector) -> None:
        super().__init__(convert_charrefs=True)
        self._c = collector

    def handle_starttag(self, tag, attrs):  # noqa: ANN001
        self._c._line = self.getpos()[0]
        self._c.start(tag, dict(attrs), False)

    def handle_startendtag(self, tag, attrs):  # noqa: ANN001
        self._c._line = self.getpos()[0]
        self._c.start(tag, dict(attrs), True)

    def handle_endtag(self, tag):  # noqa: ANN001
        self._c.end(tag)

    def handle_data(self, data):  # noqa: ANN001
        self._c.data(data)


def _walk(markup: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    if not isinstance(markup, str):
        raise TypeError(f"markup must be str, got {type(markup).__name__}")
    collector = _Collector()
    parser = _Parser(collector)
    parser.feed(markup)
    parser.close()
    for rec in collector.svgs:  # unterminated roots: flush title buffers
        if rec["title_parts"]:
            rec["title_text"] += "".join(rec["title_parts"])
            rec["title_parts"] = []
        rec.pop("title_seen", None)
    return collector.svgs, collector.imgs


def scan_svg_roots(markup: str) -> List[Dict[str, Any]]:
    """Every ``<svg>`` root in document order (nested roots counted).

    Record: ``index``, ``line`` (1-based), ``self_closed``, ``id``, ``role``
    (normalised, "" absent), ``aria_hidden``, ``hidden_effective``
    (inherited-aware), ``label``, ``attrs`` (lower-cased names, first wins),
    ``title_present`` (DIRECT-child ``<title>`` of this root), ``title_text``
    (entity-decoded text of that first title).
    """
    return _walk(markup)[0]


# -- geometry -----------------------------------------------------------------


def root_geometry(record: Dict[str, Any], *, tol: float = DEFAULT_TOL
                  ) -> Dict[str, Any]:
    """Parse one root's declared dimensions and derive its intrinsic ratio.

    Returns ``{viewbox, width, height, ratio, ratio_source, conflict_drift}``
    where ``ratio`` is the effective intrinsic aspect (viewBox wins when a
    valid viewBox exists; else an absolute px pair), ``ratio_source`` one of
    ``"viewbox"`` / ``"attrs"`` / ``"none"``, and ``conflict_drift`` the
    relative disagreement between the two sources when BOTH are usable
    (None otherwise).
    """
    attrs = record["attrs"]
    vb = parse_viewbox(attrs.get("viewbox"))
    w = parse_length(attrs.get("width"))
    h = parse_length(attrs.get("height"))
    out: Dict[str, Any] = {"viewbox": vb, "width": w, "height": h,
                           "ratio": None, "ratio_source": "none",
                           "conflict_drift": None}
    vb_ratio: Optional[float] = None
    if vb["state"] == "ok" and vb["width"] > 0 and vb["height"] > 0:
        vb_ratio = _r(vb["width"] / vb["height"])
        out["ratio"] = vb_ratio
        out["ratio_source"] = "viewbox"
    if (w["kind"] == "absolute" and h["kind"] == "absolute"
            and w["px"] and h["px"] and w["px"] > 0 and h["px"] > 0):
        pair_ratio = _r(w["px"] / h["px"])
        if vb_ratio is not None:
            drift = abs(vb_ratio - pair_ratio) / pair_ratio
            if _r(drift) > _r(tol):
                out["conflict_drift"] = _r(drift)
        else:
            out["ratio"] = pair_ratio
            out["ratio_source"] = "attrs"
    return out


def _informative(rec: Dict[str, Any]) -> bool:
    return not (rec["hidden_effective"] == "true"
                or rec["role"] in DECORATIVE_ROLES)


def _element(rec: Dict[str, Any]) -> str:
    return rec["id"] or "svg#%d" % rec["index"]


def _finding(code: str, rec: Dict[str, Any], message: str,
             **extra: Any) -> Dict[str, Any]:
    out = {
        "_k": ("svg", rec["index"], code),
        "code": code,
        "severity": "error" if code in ERROR_CODES else "warning",
        "line": rec["line"],
        "element": _element(rec),
        "message": message,
    }
    out.update(extra)
    return out


# -- root laws (VO01-VO05) ------------------------------------------------------


def svg_findings(records: Sequence[Dict[str, Any]],
                 *, tol: float = DEFAULT_TOL) -> List[Dict[str, Any]]:
    """VO01-VO05 over pre-scanned roots (geometry attached if missing).

    Pure and clock-free; the only input is the record list. Records without
    a ``geometry`` key get ``root_geometry`` applied first.
    """
    if isinstance(tol, bool) or not isinstance(tol, (int, float)) or tol < 0:
        raise SvgViewboxError("tol must be a non-negative number")
    findings: List[Dict[str, Any]] = []
    for rec in records:
        geom = rec.get("geometry") or root_geometry(rec, tol=tol)
        vb = geom["viewbox"]
        if vb["state"] in ("malformed", "zero", "negative"):
            findings.append(_finding(
                VO_BAD_VIEWBOX, rec,
                "viewBox=%r %s" % (rec["attrs"].get("viewbox", ""),
                                   vb["reason"]),
                viewbox_state=vb["state"]))
        ratio = geom["ratio"]
        if ratio is None:
            findings.append(_finding(
                VO_NO_RATIO, rec,
                "no usable viewBox and no absolute width+height pair: "
                "in an <img> the browser falls back to a 300x150 default "
                "box"))
        if geom["conflict_drift"] is not None:
            findings.append(_finding(
                VO_RATIO_CONFLICT, rec,
                "viewBox ratio %s vs declared size ratio %s (drift %s%%): "
                "letter-boxed or cropped inside the file"
                % (ratio, _r(geom["width"]["px"] / geom["height"]["px"]),
                   _r(geom["conflict_drift"] * 100)),
                ratio=ratio, drift=geom["conflict_drift"]))
        if _informative(rec):
            if not rec["title_present"]:
                findings.append(_finding(
                    VO_MISSING_TITLE, rec,
                    "informative svg has no direct <title> child"
                    + (" (self-closing root can have none)"
                       if rec["self_closed"] else "")))
            else:
                text = _WS.sub(" ", rec["title_text"]).strip()
                if not text:
                    findings.append(_finding(
                        VO_VACUOUS_TITLE, rec, "root <title> is empty"))
                elif text.casefold() in VACUOUS_TITLES:
                    findings.append(_finding(
                        VO_VACUOUS_TITLE, rec,
                        "root <title> is the bare placeholder %r" % text))
    findings.sort(key=lambda f: f["_k"])
    return findings


# -- img pairing (VO06-VO07) ----------------------------------------------------


def _unquote(value: str) -> str:
    """Percent-decode; utf-8 first, then %HH (same law as W560)."""
    if "%" not in value:
        return value.replace("\\", "/")
    raw = bytearray()
    pos = 0
    for m in _PCT.finditer(value):
        raw.extend(value[pos:m.start()].encode("utf-8"))
        raw.append(int(m.group(1), 16))
        pos = m.end()
    raw.extend(value[pos:].encode("utf-8"))
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def _svg_target(attrs: Dict[str, str]) -> Optional[str]:
    """Normalised local path if this img's src points at a .svg, else None."""
    src = (attrs.get("src") or "").strip()
    if not src or src.startswith("#"):
        return None
    low = src.lower()
    if low.startswith("data:") or "://" in low:
        return None
    path = _unquote(src)
    for sep in ("?", "#"):
        cut = path.find(sep)
        if cut != -1:
            path = path[:cut]
    if not path.lower().endswith(".svg"):
        return None
    return path


def _pair_finding(code: str, img: Dict[str, Any], message: str,
                  **extra: Any) -> Dict[str, Any]:
    out = {
        "_k": ("img", img["index"], code),
        "code": code,
        "severity": "error" if code in ERROR_CODES else "warning",
        "line": img["line"],
        "element": img["id"] or "img#%d" % img["index"],
        "message": message,
    }
    out.update(extra)
    return out


def pair_findings(imgs: Sequence[Dict[str, Any]], *, base_dir: str = "",
                  root: Optional[str] = None, tol: float = DEFAULT_TOL,
                  read_file: Optional[Callable[[Path], Optional[str]]] = None,
                  ) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """VO06/VO07 over <img> records whose src resolves to a local .svg.

    ``read_file`` (path -> text or None) is injectable for tests; files are
    read at most once per call (cache keyed by resolved path string).
    Returns (findings, census) with census counting every img->svg src
    scanned, resolved, missing, and ratioless-file pairs checked.
    """
    if read_file is None:
        read_file = _read_text
    findings: List[Dict[str, Any]] = []
    census = {"svg_refs": 0, "files_read": 0, "files_missing": 0,
              "pairs_checked": 0, "files_ratioless": 0}
    cache: Dict[str, Optional[Dict[str, Any]]] = {}

    def file_ratio_of(path: Path) -> Optional[Dict[str, Any]]:
        key = str(path)
        if key not in cache:
            text = read_file(path)
            if text is None:
                cache[key] = None
            else:
                roots = scan_svg_roots(text)
                geom = None
                if roots:
                    geom = root_geometry(roots[0], tol=tol)
                cache[key] = geom
        return cache[key]

    for img in imgs:
        path = _svg_target(img["attrs"])
        if path is None:
            continue
        census["svg_refs"] += 1
        if path.startswith("/"):
            if not root:
                census["files_missing"] += 1
                continue
            cand = Path(root) / path.lstrip("/")
        else:
            if not base_dir:
                census["files_missing"] += 1
                continue
            cand = Path(base_dir) / path
        geom = file_ratio_of(cand)
        if geom is None:
            census["files_missing"] += 1
            continue
        census["files_read"] += 1
        file_ratio = geom["ratio"]
        w = parse_length(img["attrs"].get("width"))
        h = parse_length(img["attrs"].get("height"))
        has_pair = (w["kind"] == "absolute" and h["kind"] == "absolute"
                    and w["px"] and h["px"] and w["px"] > 0 and h["px"] > 0)
        if file_ratio is None:
            census["files_ratioless"] += 1
            if not has_pair:
                findings.append(_pair_finding(
                    VO_IMG_UNRESERVED, img,
                    "src=%r: svg file has no intrinsic ratio and the img "
                    "declares no absolute width+height pair" % path,
                    src=path))
            continue
        if not has_pair:
            continue  # unreserved but predictable: mm2_cls_shift_guard CS01
        pair_ratio = _r(w["px"] / h["px"])
        drift = abs(file_ratio - pair_ratio) / pair_ratio
        if _r(drift) > _r(tol):
            census["pairs_checked"] += 1
            findings.append(_pair_finding(
                VO_IMG_RATIO_MISMATCH, img,
                "declared %sx%s (ratio %s) vs file ratio %s from %s: drift "
                "%s%% — guaranteed shift at arrival; declare width=\"%s\" "
                "or fix the file" % (
                    _r(w["px"]), _r(h["px"]), pair_ratio, file_ratio,
                    geom["ratio_source"], _r(drift * 100),
                    _r(h["px"] * file_ratio)),
                src=path, pair_ratio=pair_ratio, file_ratio=file_ratio,
                file_ratio_source=geom["ratio_source"], drift=_r(drift)))
        else:
            census["pairs_checked"] += 1
    findings.sort(key=lambda f: f["_k"])
    return findings, census


# -- reports --------------------------------------------------------------------


def _read_text(path: Path) -> Optional[str]:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return None


def _strip_keys(findings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out = []
    for f in findings:
        g = dict(f)
        g.pop("_k", None)
        out.append(g)
    return out


def inspect_markup(markup: str, *, source: str = "",
                   base_dir: str = "", root: Optional[str] = None,
                   tol: float = DEFAULT_TOL,
                   read_file: Optional[Callable[[Path], Optional[str]]] = None
                   ) -> Dict[str, Any]:
    """Full VO01-VO07 report for one HTML page or standalone .svg file.

    ``kind`` is ``"svg"`` when ``source`` ends with ``.svg`` (img pairing
    skipped — a standalone file hosts no imgs); otherwise ``"html"`` and
    img->file pairing runs against ``base_dir`` / ``root``.
    """
    if not isinstance(markup, str):
        raise TypeError("markup must be str")
    if isinstance(tol, bool) or not isinstance(tol, (int, float)) or tol < 0:
        raise SvgViewboxError("tol must be a non-negative number")
    kind = "svg" if source.lower().endswith(".svg") else "html"
    records, imgs = _walk(markup)
    for rec in records:
        rec["geometry"] = root_geometry(rec, tol=tol)
    findings = svg_findings(records, tol=tol)
    census = {"svg_refs": 0, "files_read": 0, "files_missing": 0,
              "pairs_checked": 0, "files_ratioless": 0}
    if kind == "html":
        pair_list, census = pair_findings(imgs, base_dir=base_dir, root=root,
                                          tol=tol, read_file=read_file)
        findings.extend(pair_list)
        findings.sort(key=lambda f: f["_k"])
    informative = sum(1 for r in records if _informative(r))
    by_code: Dict[str, int] = {}
    for f in findings:
        by_code[f["code"]] = by_code.get(f["code"], 0) + 1
    errors = sum(1 for f in findings if f["severity"] == "error")
    report = {
        "schema": SCHEMA,
        "source": source,
        "kind": kind,
        "tol": _r(tol),
        "roots": len(records),
        "informative": informative,
        "decorative": len(records) - informative,
        "titled": sum(1 for r in records if r["title_present"]),
        "imgs": len(imgs),
        "census": census,
        "findings": _strip_keys(findings),
        "counts": {"errors": errors, "warnings": len(findings) - errors,
                   "by_code": dict(sorted(by_code.items()))},
        "policy": {"tol": _r(tol), "pair_checked": kind == "html"},
        "ok": errors == 0,
    }
    return report


def inspect_path(path: str, *, root: Optional[str] = None,
                 tol: float = DEFAULT_TOL,
                 read_file: Optional[Callable[[Path], Optional[str]]] = None
                 ) -> Dict[str, Any]:
    """``inspect_markup`` over a UTF-8 file; undecodable bytes replaced."""
    p = Path(path)
    text = _read_text(p)
    if text is None:
        raise OSError("unreadable file: %s" % path)
    return inspect_markup(text, source=str(p), base_dir=str(p.parent),
                          root=root, tol=tol, read_file=read_file)


def format_report(report: Dict[str, Any]) -> List[str]:
    """CI log lines: one per finding plus a summary tail (no clock)."""
    lines: List[str] = []
    for f in report["findings"]:
        lines.append("%s %s line %d <%s> %s" % (
            f["code"], f["severity"], f["line"], f["element"], f["message"]))
    c = report["counts"]
    lines.append("%s: %d root(s), %d img->svg checked, %d error(s), "
                 "%d warning(s) — %s" % (
                     report["source"] or "(markup)", report["roots"],
                     report["census"]["pairs_checked"]
                     + report["census"]["files_ratioless"],
                     c["errors"], c["warnings"],
                     "PASS" if report["ok"] else "FAIL"))
    return lines


def inspect_files(paths: Sequence[str], *, root: Optional[str] = None,
                  tol: float = DEFAULT_TOL,
                  read_file: Optional[Callable[[Path], Optional[str]]] = None
                  ) -> Dict[str, Any]:
    """Per-file reports plus an aggregate; unreadable files list, never crash."""
    reports: List[Dict[str, Any]] = []
    unreadable: List[str] = []
    for path in paths:
        try:
            reports.append(inspect_path(path, root=root, tol=tol,
                                        read_file=read_file))
        except OSError:
            unreadable.append(str(path))
    totals = {"errors": 0, "warnings": 0, "files": len(reports),
              "roots": 0, "by_code": {}}
    for rep in reports:
        totals["errors"] += rep["counts"]["errors"]
        totals["warnings"] += rep["counts"]["warnings"]
        totals["roots"] += rep["roots"]
        for code, n in rep["counts"]["by_code"].items():
            totals["by_code"][code] = totals["by_code"].get(code, 0) + n
    totals["by_code"] = dict(sorted(totals["by_code"].items()))
    return {
        "schema": SCHEMA,
        "tol": _r(tol),
        "files": reports,
        "unreadable": unreadable,
        "totals": totals,
        "ok": totals["errors"] == 0 and not unreadable,
    }


# -- CLI ------------------------------------------------------------------------


def _build_argp() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="mm2_svg_viewbox_ok.py",
        description="Validate inline/standalone SVG viewBox dimensions, "
                    "root titles, and <img> pair agreement with the svg "
                    "file's own ratio (pure stdlib, offline).")
    ap.add_argument("--file", action="append", default=[], metavar="PATH",
                    help="HTML page or .svg file (repeatable)")
    ap.add_argument("--root", default=None, metavar="DIR",
                    help="site root for src starting with /")
    ap.add_argument("--tol", type=float, default=DEFAULT_TOL,
                    help="relative ratio disagreement allowed (default %s)"
                         % DEFAULT_TOL)
    ap.add_argument("--json", action="store_true", dest="as_json",
                    help="emit the full aggregate as JSON")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress per-finding lines, summary only")
    return ap


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _build_argp().parse_args(argv)
    if not args.file:
        print("error: at least one --file is required", file=sys.stderr)
        return 2
    if isinstance(args.tol, bool) or args.tol < 0:
        print("error: --tol must be a non-negative number", file=sys.stderr)
        return 2
    aggregate = inspect_files(args.file, root=args.root, tol=args.tol)
    if aggregate["unreadable"]:
        for path in aggregate["unreadable"]:
            print("error: unreadable file: %s" % path, file=sys.stderr)
        if args.as_json:
            print(json.dumps(aggregate, indent=2, sort_keys=True))
        return 2
    if args.as_json:
        print(json.dumps(aggregate, indent=2, sort_keys=True))
    elif args.quiet:
        t = aggregate["totals"]
        print("%d file(s), %d root(s), %d error(s), %d warning(s) — %s" % (
            t["files"], t["roots"], t["errors"], t["warnings"],
            "PASS" if aggregate["ok"] else "FAIL"))
    else:
        for rep in aggregate["files"]:
            for line in format_report(rep):
                print(line)
            if rep["findings"] or rep["roots"]:
                print()
        t = aggregate["totals"]
        print("TOTAL: %d file(s), %d error(s), %d warning(s) — %s" % (
            t["files"], t["errors"], t["warnings"],
            "PASS" if aggregate["ok"] else "FAIL"))
    return 0 if aggregate["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
