#!/usr/bin/env python3
"""poster_ratio_src_cli.py — three-way video box agreement + declarative src audit.

W490 (2026-12-28). The gap this closes: the incumbent poster checkers each look at
one edge of a triangle and never at the third vertex.

  * ``video_poster_dims_cli.py`` (W405) compares the POSTER's intrinsic ratio with
    the DECLARED ratio (tag width/height, else style aspect-ratio). It never opens
    the MP4, and it never cross-checks width/height against style. A <video> with no
    poster attribute is skipped outright.
  * ``media_poster_paths_cli.py`` (W474) resolves poster PATHS and hashes them. It
    never decodes a dimension, and an element with no poster ref at all is simply
    nothing to resolve.
  * ``check_poster_budgets.py`` (W324) and ``audit_video_manifest_faststart.py``
    (W318) are manifest-driven: they never read the HTML, and W318 reads only
    ``mvhd``/box order — it never touches ``tkhd`` width/height.

So the failure this tool is named for is invisible to all of them: a card whose
poster is 16:9, whose declared box is 16:9, and whose MP4 is 9:16. It screenshots
perfectly and jumps / letterboxes the moment it is played. Nothing on the site
connects ``tkhd`` to ``poster=``.

Laws (severity in parens; every finding is deterministic and cites the numbers):

  P1 poster_vs_mp4_ratio       (ERROR)     poster ratio disagrees with the MP4's
                                           intrinsic ``tkhd`` ratio beyond --tolerance.
                                           The play-time box jump.
  P2 declared_vs_mp4           (ERROR)     tag width/height disagree with the MP4's
                                           intrinsic ratio beyond --tolerance. The
                                           reserved box is the wrong shape, so CLS
                                           lands when metadata arrives.
  P3 declared_internals        (ADVISORY)  the SAME tag declares two different
                                           boxes: width/height attrs vs style
                                           aspect-ratio. UA and CSS pick different
                                           sizes; which one wins depends on whether
                                           a stylesheet overrides the attrs.
  P4 no_intrinsic_source       (ERROR)     no declarative source at all: no ``src``
                                           attribute and no <source src=...> child
                                           that resolves to a readable file, and no
                                           data-* fallback. Without JS the element is
                                           an empty box; with JS it is poster-only
                                           until the modal script fills it in.
  P5 mp4_undecidable           (ADVISORY)  the MP4 resolves but ``tkhd`` cannot be
                                           read. Unverified is not the same as clean:
                                           P1/P2 are simply not decidable for it.

Census keys (never affect the exit code; they are the traceability numbers):
``with_poster``, ``posters_absent``, ``mp4_decoded``, ``mp4_undecidable``,
``deferred_media`` (a source ref exists but the file is absent — W474/V1 own that
finding, so it is counted here, not re-reported), ``external_media``, ``matrix_rotated``
(the tkhd transform matrix has off-diagonal terms, so the stored width/height may be
pre-rotation), ``off_canonical_ratio`` (poster and mp4 agree but both sit off
--canonical; census-only by design), ``case_study_pages``, ``case_study_videos``,
``case_study_without_poster``.

Poster intrinsic dimensions are obtained by delegating to
``check_og_image_dims.dims_of`` through importlib (the W405 reuse precedent); the MP4
side is a self-contained ISO/IEC 14496-12 top-level box walk that descends
``moov`` -> ``trak`` -> ``tkhd`` and reads the TRAILING 16.16 fixed-point display
width/height — the last 44 bytes of the payload are matrix(36) + width(4) + height(4)
in BOTH track-header versions, which sidesteps the version arithmetic entirely
(v0 payload is 84 B, v1 is 96 B: the 64-bit creation/modification/duration fields add
4+4+8 = 16 bytes, a common off-by-8 trap). Rotation comes from the matrix's b (row0
col1) and c (row1 col0) 16.16 coefficients.

Grounding (live web search 2026-12-28):
  https://developer.mozilla.org/en-US/docs/Web/HTML/Element/video  width/height attrs
      reflect the display size; poster reflects the preview-URL (attr-poster).
  https://web.dev/learn/performance/video-performance  the poster attribute hints at
      content before the first frame decodes.
  https://developer.chrome.com/docs/modern-web-guidance/guides/performance/lazy-load-video-and-audio
      "Always specify integer width and height"; unloaded videos default to 300x150.
  https://neko-note.org/en/core-web-vitals-cls-video-size  measured CLS with/without
      the reserved box (16:9 0.0507 vs 0.2345 with poster, 0.2846 portrait).
  https://www.iso.org/standard/74426.html  ISO/IEC 14496-12 track header box layout.

Usage:
  python3 scripts/poster_ratio_src_cli.py [--root site ...] [--base .]
      [--tolerance 0.01] [--canonical 16/9] [--allow REGEX] [--strict]
      [--json] [--json-out F] [--md-out F]
Exit: 0 clean, 1 findings (or advisories with --strict), 2 input law.
"""

from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from html.parser import HTMLParser
from importlib import util
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote

SCHEMA = "l3-portfolio/poster-ratio-src/v1"
DEFAULT_TOLERANCE = 0.01  # relative, matches W405/W324
DEFAULT_CANONICAL = "16/9"
_AR_RX = re.compile(r"aspect-ratio\s*:\s*([0-9.]+)\s*/\s*([0-9.]+)")
_EMPTY_RX = re.compile(r"^\s*$")

# HTML void elements we must not treat as containers.
_VOID = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}

ERROR_LAWS = ("P1", "P2", "P4")
ADVISORY_LAWS = ("P3", "P5")
LAW_TEXT = {
    "P1": "poster_vs_mp4_ratio",
    "P2": "declared_vs_mp4",
    "P3": "declared_internals",
    "P4": "no_intrinsic_source",
    "P5": "mp4_undecidable",
}

CENSUS_KEYS = (
    "with_poster", "posters_absent", "mp4_decoded", "mp4_undecidable",
    "deferred_media", "external_media", "matrix_rotated", "off_canonical_ratio",
    "case_study_pages", "case_study_videos", "case_study_without_poster",
)


def _load_dims_of():
    """Lazy importlib delegate to check_og_image_dims.dims_of (W405 precedent)."""
    sibling = Path(__file__).resolve().parent / "check_og_image_dims.py"
    spec = util.spec_from_file_location("_prsc_dims_probe", sibling)
    if spec is None or spec.loader is None:  # pragma: no cover - packaging guard
        raise FileNotFoundError(f"probe module missing: {sibling}")
    mod = util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.dims_of


class _VideoSite(HTMLParser):
    """One pass over a page collecting <video> elements with their <source> children.

    ``line`` is the line of the <video> start tag; ``sources`` are the <source src=...>
    descendants in document order. Nesting is tracked with a stack so a <source> that
    lives outside any <video> is ignored rather than mis-attached.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.videos: List[Dict[str, Any]] = []
        self._stack: List[Dict[str, Any]] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        d = {k: (v or "") for k, v in attrs}
        if tag == "video":
            rec = {
                "line": self.getpos()[0],
                "attrs": d,
                "sources": [],
                "id": d.get("id", ""),
                "depth": len(self._stack),
            }
            self.videos.append(rec)
            self._stack.append(rec)
            return
        if tag == "source" and self._stack:
            src = unquote(d.get("src", "")).strip()
            if src:
                self._stack[-1]["sources"].append({
                    "src": src,
                    "type": d.get("type", ""),
                    "line": self.getpos()[0],
                })
            return
        if tag in _VOID:
            return
        # Any other open tag: nothing to track; HTMLParser keeps implicit closes
        # out of our way because media tags are always explicit in this corpus.

    def handle_startendtag(self, tag: str, attrs) -> None:
        if tag == "source" and self._stack:
            d = {k: (v or "") for k, v in attrs}
            src = unquote(d.get("src", "")).strip()
            if src:
                self._stack[-1]["sources"].append({
                    "src": src, "type": d.get("type", ""), "line": self.getpos()[0]})

    def handle_endtag(self, tag: str) -> None:
        if tag == "video" and self._stack:
            self._stack.pop()


# --------------------------------------------------------------------------- #
# MP4 tkhd reader
# --------------------------------------------------------------------------- #

def _read_boxes(buf: bytes, start: int, end: int) -> List[Tuple[bytes, int, int]]:
    """Top-level (sibling) boxes of ``buf[start:end]`` as (type, payload_start, payload_end)."""
    out: List[Tuple[bytes, int, int]] = []
    i = start
    while i + 8 <= end:
        size = struct.unpack_from(">I", buf, i)[0]
        btype = buf[i + 4:i + 8]
        head = 8
        if size == 1:
            if i + 16 > end:
                break
            size = struct.unpack_from(">Q", buf, i + 8)[0]
            head = 16
        elif size == 0:
            size = end - i
        if size < head or i + size > end:
            break
        out.append((btype, i + head, i + size))
        i += size
    return out

_MP4_HEAD_BYTES = 512 * 1024


def mp4_dims(path: Path) -> Tuple[Optional[Tuple[int, int]], Dict[str, Any]]:
    """Intrinsic display size of the first video track, per ISO/IEC 14496-12 tkhd.

    Returns ``(None, meta)`` with a reason in ``meta['why']`` when undecidable.
    ``meta`` always carries ``tracks``, ``rotated`` and ``reason``.
    """
    meta: Dict[str, Any] = {"tracks": 0, "rotated": False, "reason": ""}
    try:
        # Only the head matters: moov sits at the front of a faststart file (W318
        # asserts moov-before-mdat), so reading a whole multi-MB mp4 is waste.
        with path.open("rb") as fh:
            buf = fh.read(_MP4_HEAD_BYTES)
    except OSError as exc:
        meta["reason"] = f"unreadable: {exc.__class__.__name__}"
        return None, meta
    if buf[:4] == b"RIFF" and buf[8:12] == b"WEBP":
        meta["reason"] = "webp_container (not an MP4)"
        return None, meta
    if len(buf) < 16:
        meta["reason"] = "truncated"
        return None, meta
    moov = [b for b in _read_boxes(buf, 0, len(buf)) if b[0] == b"moov"]
    if not moov:
        meta["reason"] = "no_moov_in_first_512KiB"
        return None, meta
    traks = [b for b in _read_boxes(buf, moov[0][1], moov[0][2]) if b[0] == b"trak"]
    meta["tracks"] = len(traks)
    if not traks:
        meta["reason"] = "no_trak"
        return None, meta
    for _, ps, pe in traks:
        tk = [b for b in _read_boxes(buf, ps, pe) if b[0] == b"tkhd"]
        if not tk:
            continue
        s, e = tk[0][1], tk[0][2]
        # Version-independent tail: matrix(36) width(16.16) height(16.16) = last 44B.
        # v0 payload is 84B (width at offset 76), v1 is 96B (width at 88) because the
        # 64-bit creation/modification/duration fields add 4+4+8=16B. Reading from the
        # end avoids that version arithmetic entirely.
        if e - s < 52:
            meta["reason"] = "tkhd_too_short"
            continue
        w = struct.unpack_from(">I", buf, e - 8)[0] >> 16
        h = struct.unpack_from(">I", buf, e - 4)[0] >> 16
        if w <= 0 or h <= 0:
            continue  # audio / hint track carries zero display size
        mat_start = e - 44                # 36B transform, ends where width begins
        try:
            b_coef = struct.unpack_from(">i", buf, mat_start + 4)[0]   # row0 col1
            c_coef = struct.unpack_from(">i", buf, mat_start + 24)[0]  # row1 col0
        except struct.error:
            b_coef = c_coef = 0
        if (b_coef >> 16) or (c_coef >> 16):
            meta["rotated"] = True
        return (w, h), meta
    meta["reason"] = meta["reason"] or "no_video_track_dims"
    return None, meta


# --------------------------------------------------------------------------- #
# ratio helpers
# --------------------------------------------------------------------------- #

def _ratio(w: Any, h: Any) -> Optional[float]:
    try:
        fw, fh = float(w), float(h)
    except (TypeError, ValueError):
        return None
    if fw <= 0 or fh <= 0:
        return None
    return fw / fh


def _parse_canonical(text: str) -> Tuple[int, int]:
    m = re.fullmatch(r"\s*(\d+)\s*[/:x]\s*(\d+)\s*", text)
    if not m:
        raise ValueError(f"bad canonical ratio: {text!r}")
    a, b = int(m.group(1)), int(m.group(2))
    if a <= 0 or b <= 0:
        raise ValueError(f"bad canonical ratio: {text!r}")
    return a, b


def _rel_diff(a: Optional[float], b: Optional[float]) -> Optional[float]:
    if a is None or b is None or b == 0:
        return None
    return abs(a / b - 1.0)


def _fmt(v: Optional[float]) -> str:
    return "-" if v is None else f"{v:.4f}"


def _dims_txt(d: Optional[Tuple[int, int]]) -> str:
    return "-" if d is None else f"{d[0]}x{d[1]}"


# --------------------------------------------------------------------------- #
# path resolution
# --------------------------------------------------------------------------- #

def _resolve(ref: str, page: Path, base: Path) -> Tuple[Optional[Path], str]:
    """Map an HTML ref to a file under ``base``. Returns (path|None, form).

    Forms: ``site-root`` (leading / -> base), ``relative`` (-> page dir),
    ``external`` (scheme or // -> never fetched), ``empty``.
    """
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", ref) or ref.startswith("//"):
        return None, "external"
    ref = ref.split("?", 1)[0].split("#", 1)[0]
    if not ref or _EMPTY_RX.match(ref):
        return None, "empty"
    if ref.startswith("/"):
        return (base / ref.lstrip("/")).resolve(), "site-root"
    return (page.parent / ref).resolve(), "relative"


# --------------------------------------------------------------------------- #
# audit
# --------------------------------------------------------------------------- #

def audit_page(page: Path, root: Path, base: Path, tolerance: float,
               canonical: Optional[float], dims_of) -> Dict[str, Any]:
    """Audit one page. Every <video> element yields exactly one record."""
    try:
        text = page.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return {"page": str(page), "error": str(exc), "records": []}
    parser = _VideoSite()
    parser.feed(text)
    if page.is_relative_to(base):
        rel_page = str(page.relative_to(base))
    elif root and page.is_relative_to(root):
        rel_page = str(page.relative_to(root))
    else:
        rel_page = str(page)
    records: List[Dict[str, Any]] = []
    for rec in parser.videos:
        attrs = rec["attrs"]
        line = rec["line"]
        findings: List[Dict[str, str]] = []
        census: Dict[str, int] = {}

        poster_ref = unquote(attrs.get("poster", "")).strip()
        src_attr = unquote(attrs.get("src", "")).strip()
        child_srcs = rec["sources"]
        data_fb = [k for k in ("data-video", "data-mp4", "data-src", "data-video-src")
                   if attrs.get(k, "").strip()]

        declared_w = attrs.get("width", "").strip()
        declared_h = attrs.get("height", "").strip()
        declared = _ratio(declared_w, declared_h)
        style_m = _AR_RX.search(attrs.get("style", ""))
        style_r = _ratio(style_m.group(1), style_m.group(2)) if style_m else None

        out: Dict[str, Any] = {
            "page": rel_page, "line": line, "id": rec["id"],
            "poster": poster_ref or None,
            "src_attr": src_attr or None,
            "child_sources": len(child_srcs),
            "declared_wh": [declared_w, declared_h],
            "declared_ratio": round(declared, 6) if declared else None,
            "style_ratio": round(style_r, 6) if style_r else None,
            "data_fallback": bool(data_fb),
            "findings": findings,
            "census": census,
        }

        # --- poster dims -------------------------------------------------- #
        poster_dims: Optional[Tuple[int, int]] = None
        if poster_ref:
            census["with_poster"] = 1
            p, form = _resolve(poster_ref, page, base)
            out["poster_form"] = form
            if p is not None and p.is_file():
                poster_dims = dims_of(p)
            out["poster_exists"] = p is not None and p.is_file()
            out["poster_dims"] = list(poster_dims) if poster_dims else None
        else:
            census["posters_absent"] = 1

        # --- mp4 dims ----------------------------------------------------- #
        mp4_dims_v: Optional[Tuple[int, int]] = None
        mp4_path: Optional[Path] = None
        refs = ([src_attr] if src_attr else []) + [s["src"] for s in child_srcs]
        for ref in refs:
            p, form = _resolve(ref, page, base)
            if form == "external":
                census["external_media"] = 1
                continue
            if p is None:
                continue
            if p.is_file():
                mp4_path = p
                break
            census["deferred_media"] = 1  # ref present, file absent -> W474/V1 own it
        if mp4_path is not None:
            got, meta = mp4_dims(mp4_path)
            out["mp4"] = mp4_path.name if mp4_path else None
            out["mp4_tracks"] = meta["tracks"]
            out["mp4_rotated"] = bool(meta["rotated"])
            mp4_dims_v = got
            if got is None:
                out["mp4_undecidable"] = meta["reason"]
                census["mp4_undecidable"] = 1
                findings.append({"law": "P5", "severity": "ADVISORY",
                                 "detail": f"tkhd undecidable: {meta['reason']}; "
                                           f"poster-vs-video agreement not verifiable"})
            else:
                census["mp4_decoded"] = 1
                out["mp4_dims"] = list(got)
                if meta["rotated"]:
                    census["matrix_rotated"] = 1
        elif not refs and not data_fb:
            findings.append({"law": "P4", "severity": "ERROR",
                             "detail": "no src attribute and no <source> child "
                                       "resolving to a file, and no data-* fallback: "
                                       "without JS this element renders an empty box"})
        elif not refs and data_fb:
            out["deferred_to_script"] = True
        elif refs and mp4_path is None:
            out["deferred_media"] = True  # P4 not raised: a ref exists (W474 owns it)

        # --- P1 poster vs mp4 -------------------------------------------- #
        pr = _ratio(*(poster_dims or (0, 0))) if poster_dims else None
        vr = _ratio(*(mp4_dims_v or (0, 0))) if mp4_dims_v else None
        d1 = _rel_diff(pr, vr)
        if d1 is not None and d1 > tolerance:
            findings.append({"law": "P1", "severity": "ERROR",
                             "detail": f"poster {_fmt(pr)} vs mp4 {_fmt(vr)} "
                                       f"(|Δ|={d1:.3f} > {tolerance:g}): the box jumps "
                                       f"or letterboxes on play"})

        # --- P2 declared vs mp4 ------------------------------------------ #
        d2 = _rel_diff(declared, vr)
        if d2 is not None and d2 > tolerance:
            findings.append({"law": "P2", "severity": "ERROR",
                             "detail": f"declared width/height {_fmt(declared)} "
                                       f"({declared_w}x{declared_h}) vs mp4 {_fmt(vr)} "
                                       f"(|Δ|={d2:.3f} > {tolerance:g}): reserved box is "
                                       f"the wrong shape, CLS on metadata load"})

        # --- P3 width/height vs style aspect-ratio ----------------------- #
        d3 = _rel_diff(declared, style_r)
        if d3 is None:
            d3 = _rel_diff(style_r, declared)
        if d3 is not None and d3 > tolerance:
            findings.append({"law": "P3", "severity": "ADVISORY",
                             "detail": f"same tag declares two boxes: attrs "
                                       f"{declared_w}x{declared_h} = {_fmt(declared)} vs "
                                       f"style aspect-ratio = {_fmt(style_r)} "
                                       f"(|Δ|={d3:.3f}): whichever CSS wins, the other "
                                       f"is dead weight"})

        # --- census: off canonical (never a finding) ---------------------- #
        agree = [r for r in (pr, vr) if r is not None]
        if canonical is not None and agree:
            if all(_rel_diff(r, canonical) is not None
                   and _rel_diff(r, canonical) > tolerance for r in agree):
                census["off_canonical_ratio"] = 1

        out["poster_ratio"] = round(pr, 6) if pr else None
        out["mp4_ratio"] = round(vr, 6) if vr else None
        records.append(out)
    return {"page": rel_page, "abs": str(page.resolve()), "records": records}


def _page_iter(roots: List[Path]) -> List[Path]:
    seen: Dict[str, Path] = {}
    for root in roots:
        for p in sorted(root.rglob("*.html")):
            if p.is_file():
                seen[str(p)] = p
    return [seen[k] for k in sorted(seen)]


def summarize(roots: List[Path], base: Path, tolerance: float,
              canonical: Optional[float], case_glob: str) -> Dict[str, Any]:
    dims_of = _load_dims_of()
    pages = _page_iter(roots)
    audits = [audit_page(p, roots[0], base, tolerance, canonical, dims_of)
              for p in pages]
    findings: List[Dict[str, Any]] = []
    census: Dict[str, int] = {k: 0 for k in CENSUS_KEYS}
    for a in audits:
        for rec in a["records"]:
            for k, v in rec["census"].items():
                census[k] = census.get(k, 0) + int(v)
            for f in rec["findings"]:
                findings.append({
                    "law": f["law"], "token": LAW_TEXT[f["law"]],
                    "severity": f["severity"],
                    "location": f"{rec['page']}:{rec['line']}"
                                + (f" #{rec['id']}" if rec.get("id") else ""),
                    "poster": rec.get("poster") or "-",
                    "mp4": rec.get("mp4") or "-",
                    "ratios": {"poster": rec.get("poster_ratio"),
                               "mp4": rec.get("mp4_ratio"),
                               "declared": rec.get("declared_ratio"),
                               "style": rec.get("style_ratio")},
                    "detail": f["detail"],
                })
    case_files = sorted({p for root in roots for p in root.glob(case_glob) if p.is_file()})
    case_keys = {str(p) for p in case_files}
    cs = [a for a in audits if a.get("abs") in case_keys]
    census["case_study_pages"] = len(case_files)
    census["case_study_videos"] = sum(len(a["records"]) for a in cs)
    census["case_study_without_poster"] = sum(
        1 for a in cs for rec in a["records"] if rec["census"].get("posters_absent"))
    census.setdefault("posters_absent", 0)
    summary = {
        "schema": SCHEMA,
        "roots": [str(r) for r in roots],
        "tolerance": tolerance,
        "canonical_ratio": canonical,
        "census": census,
        "videos": sum(len(a["records"]) for a in audits),
        "findings": findings,
        "errors": sum(1 for f in findings if f["severity"] == "ERROR"),
        "advisories": sum(1 for f in findings if f["severity"] == "ADVISORY"),
        "by_law": {k: sum(1 for f in findings if f["law"] == k)
                   for k in sorted(LAW_TEXT)},
        "case_study": {
            "glob": case_glob,
            "pages": len(case_files),
            "records": len(cs),
            "videos": sum(len(a["records"]) for a in cs),
        },
    }
    summary["clean"] = summary["errors"] == 0
    return {"summary": summary, "pages": audits}


def render_md(payload: Dict[str, Any], title: str) -> str:
    s = payload["summary"]
    lines = [f"# {title}", "",
             f"- schema: `{s['schema']}`",
             f"- roots: {', '.join('`%s`' % r for r in s['roots'])}",
             f"- tolerance: relative {s['tolerance']:g}; canonical ratio: "
             f"{'-' if s['canonical_ratio'] is None else format(s['canonical_ratio'], '.4f')}",
             f"- videos inspected: **{s['videos']}** across "
             f"{len(payload['pages'])} pages",
             f"- errors: **{s['errors']}**; advisories: **{s['advisories']}**",
             f"- by law: " + ", ".join(f"{k}={v}" for k, v in s["by_law"].items()),
             "", "## Findings", ""]
    if not s["findings"]:
        lines.append("- none — every poster ratio matches its MP4, every declared box "
                     "matches the media, and every element carries a declarative source.")
    else:
        lines.append("|R|severity|location|poster|mp4|detail|")
        lines.append("|-|-|-|-|-|-|")
        for f in s["findings"]:
            lines.append(f"|{f['law']}|{f['severity']}|`{f['location']}`|"
                         f"`{f['poster']}`|`{f['mp4']}`|{f['detail']}|")
    lines += ["", "## Census", ""]
    for k in sorted(s["census"]):
        lines.append(f"- `{k}`: {s['census'][k]}")
    cs = s["case_study"]
    lines += ["", f"Case-study roster (`{cs['glob']}`): {cs['pages']} pages, "
                  f"{cs['videos']} video elements — the 30-second-explainer spec surface."]
    return "\n".join(lines) + "\n"


def _inputlaw(msg: str) -> int:
    print(f"poster-ratio-src: INPUT LAW — {msg}", file=sys.stderr)
    return 2


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Audit <video> poster/MP4/declared box agreement and "
                    "declarative source presence (W490).")
    ap.add_argument("--root", action="append", default=None,
                    help="HTML root to scan; repeatable (default: site)")
    ap.add_argument("--base", default=".", help="site root for / refs (default: .)")
    ap.add_argument("--tolerance", type=float, default=DEFAULT_TOLERANCE,
                    help="relative aspect tolerance (default 0.01 = 1%%)")
    ap.add_argument("--canonical", default=DEFAULT_CANONICAL,
                    help="canonical WxH ratio for the census (default 16/9; "
                         "'none' disables)")
    ap.add_argument("--case-glob", default="case-studies/*.html",
                    help="page glob for the case-study roster (relative to each root)")
    ap.add_argument("--allow", default=None,
                    help="regex; findings whose key|detail match are demoted to census")
    ap.add_argument("--strict", action="store_true",
                    help="advisories also fail the run")
    ap.add_argument("--json", action="store_true", help="print the JSON payload")
    ap.add_argument("--json-out", default=None, help="write the JSON payload here")
    ap.add_argument("--md-out", default=None, help="write the Markdown report here")
    args = ap.parse_args(argv)

    roots = [Path(r) for r in (args.root or ["site"])]
    for root in roots:
        if not root.exists():
            return _inputlaw(f"root missing: {root}")
        if not root.is_dir():
            return _inputlaw(f"root not a directory: {root}")
    base = Path(args.base)
    if not base.is_dir():
        return _inputlaw(f"base not a directory: {base}")
    if args.tolerance < 0:
        return _inputlaw(f"negative tolerance: {args.tolerance}")
    canonical: Optional[float] = None
    if args.canonical.strip().lower() not in ("none", "-", ""):
        try:
            a, b = _parse_canonical(args.canonical)
        except ValueError as exc:
            return _inputlaw(str(exc))
        canonical = a / b
    allow_rx = None
    if args.allow:
        try:
            allow_rx = re.compile(args.allow)
        except re.error as exc:
            return _inputlaw(f"bad --allow regex: {exc}")

    payload = summarize(roots, base, args.tolerance, canonical, args.case_glob)
    s = payload["summary"]
    if allow_rx is not None:
        kept = []
        demoted = 0
        for f in s["findings"]:
            key = (f"{f['law']}|{f['token']}|{f['location']}|{f['detail']}"
                   f"|{f['mp4']}|{f['poster']}")
            if allow_rx.search(key):
                demoted += 1
            else:
                kept.append(f)
        s["findings"] = kept
        s["allowed_away"] = demoted
        s["errors"] = sum(1 for f in kept if f["severity"] == "ERROR")
        s["advisories"] = sum(1 for f in kept if f["severity"] == "ADVISORY")
        s["clean"] = s["errors"] == 0

    md = render_md(payload, "Video poster / MP4 / declared-box audit")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    elif not args.json:
        print(md)
    if args.json:
        print(json.dumps(payload, indent=1, sort_keys=True))
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"poster-ratio-src: videos={s['videos']} errors={s['errors']}"
          f" advisories={s['advisories']} allowed_away={s.get('allowed_away', 0)}"
          f" by_law={json.dumps(s['by_law'], sort_keys=True)}", file=sys.stderr)
    if args.strict:
        return 0 if s["clean"] and s["advisories"] == 0 else 1
    return 0 if s["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
