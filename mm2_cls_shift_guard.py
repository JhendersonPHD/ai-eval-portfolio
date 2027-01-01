#!/usr/bin/env python3
"""Wave 560 (mm2, 2027-01-01) — CLS box-reserve auditor: declared dimensions
cross-checked against the image FILE's own pixels (HTML -> JSON/Markdown).

Schema ``l3-portfolio/mm2-cls-shift-guard/v1``. Pure stdlib, read-only,
offline, NO CLOCK (byte-deterministic output). Reads at most the first
65536 bytes of each local image file.

WHY THIS MODULE EXISTS — the measured ownership split
-----------------------------------------------------
Four incumbents answer presence questions; none ever opens the image:

* ``tools/cls_dimension_lint.py`` (W350) — L1/L2/L3 missing width+height
  ATTRIBUTES and L4 non-positive; markup-only (``read_text`` of the HTML),
  never opens CSS, inline style dims are NOT reservation (L4/20, A1/65).
* ``image_lazy_attr_chk.py`` (W550) IL04 — unreserved-box law only for
  ``loading="lazy"``; inline style dims DO count as reserved (323-338).
* ``mm2_img_dim_attr_chk.py`` (W554) — the cascade auditor: E1 fires only
  when NEITHER attributes NOR CSS reserve a box; E2/E3/E4 compare
  attributes against LINKED CSS, never against the file.
* ``scripts/check_img_lazy_cls.py`` (137) — ``reserved = (has_w and has_h)
  or ("aspect-ratio" in style)``; substring test, no linked CSS, no file.

The unowned remainder is the file itself. web.dev (optimize-cls): the
browser computes an aspect ratio from the width/height attributes before
load; serve-images-with-correct-dimensions and corewebvitals.io add that
the declared pair must match the file's own pixel size — a complete,
CSS-clean, positive-integer attribute pair that LIES about the file paints
a different box after load and shifts content anyway. No incumbent can see
this because no incumbent reads image bytes. This module parses PNG, GIF,
JPEG, WebP (VP8/VP8L/VP8X/ANMF-canvas) and BMP headers and reconciles
markup with pixels.

LAWS (severity; warnings never move the exit code)
--------------------------------------------------
  CS01 no_box_reserved        ERROR  in-fold <img>, not lazy, neither a
       width+height attribute pair nor an inline-style
       width+height/aspect-ratio reservation: guaranteed paint shift.
  CS02 unreserved_offscreen   WARN   same absence below the fold or on a
       lazy image: the shift happens when the box enters layout.
  CS03 intrinsic_mismatch     ERROR  attribute pair + readable file,
       |declared ratio - intrinsic ratio| > tol (default 0.02): the
       reserved box is not the painted box.
  CS04 one_dim_derivable      WARN   exactly one of width/height declared:
       the missing dimension is computable from the file (message gives
       it) or must be filled from the asset (file unverifiable).
  CS05 file_unverifiable      WARN   attribute pair present but no usable
       local bytes (remote/data:/missing/unreadable/unrecognised format):
       the declared box cannot be cross-checked — blind spot visible.

Reservation here = attributes or INLINE style only, matching web.dev's
"set the attributes" advice for markup linters; LINKED-CSS defeats belong
to W554 (E1-E5) and are deliberately NOT duplicated here. Fold position is
document order of <img> elements (index < fold_imgs), the same law as
W556/W559.

Citations (live-verified 2027-01-01):
  https://web.dev/articles/optimize-cls — "This calculates an aspect ratio
    based on the width and height attributes before the image has loaded."
  https://web.dev/articles/serve-images-with-correct-dimensions — intrinsic
    w+h or CSS aspect-ratio reserves the box; a mismatch shifts layout.
  https://www.corewebvitals.io/core-web-vitals/cumulative-layout-shift/
    images-and-media — "A width and height attribute with the file's own
    pixel size"; layout shifts when the browser doesn't know the height
    before the file arrives.
"""
from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from mm2_lazy_img_policy import (DEFAULT_FOLD_IMGS, LazyPolicyError,
                                 scan_images)

SCHEMA = "l3-portfolio/mm2-cls-shift-guard/v1"
POLICY_VERSION = "mm2-cls-shift-guard-v1"
MAX_HEAD_BYTES = 65536
DEFAULT_TOLERANCE = 0.02
MAX_TOLERANCE = 0.5
ERROR_CODES = ("CS01_no_box_reserved", "CS03_intrinsic_mismatch")
WARN_CODES = ("CS02_unreserved_offscreen", "CS04_one_dim_derivable",
              "CS05_file_unverifiable")
ALL_CODES = ERROR_CODES + WARN_CODES


class ClsShiftError(LazyPolicyError):
    """Bad audit input (non-string markup, fold_imgs/tol out of range)."""


_STYLE_PROP_RE = re.compile(
    r"([:;]|^)\s*(width|height|aspect-ratio)\s*:\s*([^;{}!]*(?:!important)?)",
    re.IGNORECASE)
_NUM_RE = re.compile(r"^\d+(?:\.\d+)?(?:px)?$", re.IGNORECASE)
_PCT_SPLIT_RE = re.compile(r"(?<!\\)%([0-9A-Fa-f]{2})")
_SRCSET_SPLIT_RE = re.compile(r"\s+,|,\s+")


def _pos_num(value: Optional[str]) -> Optional[float]:
    """Positive numeric length (bare or px-suffixed), else None."""
    if value is None:
        return None
    v = value.strip()
    if not _NUM_RE.match(v):
        return None
    n = float(v[:-2] if v.lower().endswith("px") else v)
    return n if n > 0 else None


def _style_reserve(attrs: Dict[str, str]) -> Optional[str]:
    """Inline-style reservation kind: "style_wh", "style_ar", or None.

    aspect-ratio alone reserves a box (web.dev: CSS aspect-ratio has the
    same effect as the attribute pair). A bare width or bare height in
    style does not; both together do.
    """
    style = attrs.get("style")
    if not style:
        return None
    has_w = has_h = has_ar = False
    for m in _STYLE_PROP_RE.finditer(style):
        name = m.group(2).lower()
        val = m.group(3).strip().rstrip(";").lower()
        bang = val.find("!")
        if bang != -1:
            val = val[:bang].strip()
        if name == "aspect-ratio":
            if val and val not in ("auto", "none"):
                has_ar = True
        elif _pos_num(val) is not None:
            if name == "width":
                has_w = True
            else:
                has_h = True
    if has_ar:
        return "style_ar"
    if has_w and has_h:
        return "style_wh"
    return None


def _pos_int(value: Optional[str]) -> Optional[int]:
    """Strict positive-int attribute (no px, no 0.5, no sign), else None."""
    if value is None:
        return None
    v = value.strip()
    if v.isdigit() and not v.startswith("0") or v == "0":
        n = int(v)
        return n if n > 0 else None
    return None


def _png_size(head: bytes) -> Optional[Tuple[int, int]]:
    if len(head) >= 24 and head[:8] == b"\x89PNG\r\n\x1a\n":
        if head[12:16] != b"IHDR":
            return None
        w, h = struct.unpack_from(">II", head, 16)
        if w > 0 and h > 0:
            return (w, h)
    return None


def _gif_size(head: bytes) -> Optional[Tuple[int, int]]:
    if len(head) >= 10 and head[:6] in (b"GIF87a", b"GIF89a"):
        w, h = struct.unpack_from("<HH", head, 6)
        if w > 0 and h > 0:
            return (w, h)
    return None


_SOF_SKIP = frozenset((0xC4, 0xC8, 0xCC, 0xD8, 0xD9, 0xDA, 0xDB, 0xDC, 0xDD))


def _jpeg_size(head: bytes) -> Optional[Tuple[int, int]]:
    if len(head) < 4 or head[:2] != b"\xff\xd8":
        return None
    i = 2
    n = len(head)
    while i + 8 <= n:
        if head[i] != 0xFF:
            i += 1
            continue
        while i < n and head[i] == 0xFF:
            i += 1
        if i >= n:
            return None
        marker = head[i]
        i += 1
        if marker in _SOF_SKIP or marker == 0x01 or 0xD0 <= marker <= 0xD7:
            continue
        if marker == 0xDD:  # DNL: 2-byte segment, no image size
            i += 2
            continue
        if 0xC0 <= marker <= 0xCF and marker not in (
                0xC4, 0xC8, 0xCC):  # SOF0-3,5-7,9-11,13-15
            if i + 7 > n:
                return None
            h, w = struct.unpack_from(">HH", head, i + 3)
            if w > 0 and h > 0:
                return (w, h)
            return None
        if i + 1 >= n:
            return None
        seglen = struct.unpack_from(">H", head, i)[0]
        if seglen < 2:
            return None
        i += seglen
    return None


def _webp_size(head: bytes) -> Optional[Tuple[int, int]]:
    if len(head) < 16 or head[:4] != b"RIFF" or head[8:12] != b"WEBP":
        return None
    i = 12
    n = len(head)
    while i + 8 <= n:
        tag = head[i:i + 4]
        size = struct.unpack_from("<I", head, i + 4)[0]
        body = i + 8
        if tag == b"VP8 ":
            k = head.find(b"\x9d\x01\x2a", body, min(n, body + size + 1))
            if k != -1 and k + 6 <= n:
                w, h = struct.unpack_from("<HH", head, k + 3)
                if (w & 0xC000) == 0 and (h & 0xC000) == 0 and w and h:
                    return (w, h)
            return None
        if tag == b"VP8L" and body + 5 <= n and head[body] == 0x21:
            bits = int.from_bytes(head[body + 1:body + 5], "little")
            w = (bits & 0x3FFF) + 1
            h = ((bits >> 14) & 0x3FFF) + 1
            return (w, h)
        if tag == b"VP8X" and body + 10 <= n:
            b = head[body + 4:body + 10]
            w = int.from_bytes(b[0:3], "little") + 1
            h = int.from_bytes(b[3:6], "little") + 1
            return (w, h)
        step = size + (size & 1)
        if step < 8:
            return None
        i = body + step
    return None


def _bmp_size(head: bytes) -> Optional[Tuple[int, int]]:
    if len(head) >= 26 and head[:2] == b"BM":
        w, h = struct.unpack_from("<ii", head, 18)
        if w > 0:
            h = abs(h)
            if h > 0:
                return (w, h)
    return None


def intrinsic_size(head: bytes) -> Optional[Tuple[int, int]]:
    """(width, height) parsed from a file header, or None if unknown."""
    for probe in (_png_size, _gif_size, _jpeg_size, _webp_size, _bmp_size):
        got = probe(head)
        if got is not None:
            return got
    return None


def _unquote(value: str) -> str:
    """Percent-decode (``%20`` etc.) and normalise backslashes.

    Percent-escaped octets are re-decoded as UTF-8 — the byte-faithful
    reading of a URL path, matching how a browser resolves the file.
    """
    value = value.replace("\\", "/")
    if "%" in value:
        parts = _PCT_SPLIT_RE.split(value)
        raw = bytearray()
        for idx in range(0, len(parts), 2):
            raw.extend(parts[idx].encode("utf-8"))
            if idx + 1 < len(parts):
                raw.append(int(parts[idx + 1], 16))
        try:
            value = raw.decode("utf-8")
        except UnicodeDecodeError:
            value = raw.decode("latin-1")
    return value


def _resolve_src(attrs: Dict[str, str], base_dir: str,
                 root: Optional[str]) -> Tuple[Optional[Path], str]:
    """Local Path for the image source, or (None, reason)."""
    src = (attrs.get("src") or "").strip()
    if not src:
        src = _first_srcset(attrs.get("srcset"))
    if not src or src.startswith("#"):
        return (None, "empty")
    low = src.lower()
    if low.startswith("data:") or "://" in low:
        return (None, "remote")
    path = _unquote(src)
    for sep in ("?", "#"):
        cut = path.find(sep)
        if cut != -1:
            path = path[:cut]
    if not path:
        return (None, "empty")
    if path.startswith("/"):
        if not root:
            return (None, "remote")
        cand = Path(root) / path.lstrip("/")
    else:
        if not base_dir:
            return (None, "no-dir")
        cand = Path(base_dir) / path
    return (cand, "local")


def _first_srcset(srcset: Optional[str]) -> str:
    if not srcset:
        return ""
    first = _SRCSET_SPLIT_RE.split(srcset.strip())[0].strip()
    return first.split()[0] if first else ""


def _read_head(path: Path) -> Optional[bytes]:
    try:
        with open(path, "rb") as fh:
            return fh.read(MAX_HEAD_BYTES)
    except OSError:
        return None


def _finding(code: str, rec: Dict[str, Any], message: str) -> Dict[str, Any]:
    return {"_k": (rec["index"], code), "code": code,
            "severity": "error" if code in ERROR_CODES else "warning",
            "line": rec["line"], "element": rec["element"],
            "id": rec["id"], "message": message}


def cls_findings(records: Sequence[Dict[str, Any]], *,
                 base_dir: str = "", root: Optional[str] = None,
                 fold_imgs: int = DEFAULT_FOLD_IMGS,
                 tol: float = DEFAULT_TOLERANCE,
                 read_bytes: Callable[[Path], Optional[bytes]] = _read_head,
                 ) -> List[Dict[str, Any]]:
    """Box-reserve findings over pre-scanned <img> records.

    ``base_dir`` is the directory containing the markup (relative srcs
    resolve against it); ``root`` optionally maps site-absolute ``/x``
    paths. ``read_bytes`` is injectable for tests.
    """
    if isinstance(fold_imgs, bool) or not isinstance(fold_imgs, int) \
            or fold_imgs < 1:
        raise ClsShiftError(
            f"fold_imgs must be an int >= 1, got {fold_imgs!r}")
    if isinstance(tol, bool) or not isinstance(tol, (int, float)) \
            or not (0 < tol <= MAX_TOLERANCE):
        raise ClsShiftError(
            f"tol must be a number in (0, {MAX_TOLERANCE}], got {tol!r}")
    findings: List[Dict[str, Any]] = []
    for rec in records:
        attrs = rec["attrs"]
        dw = _pos_int(attrs.get("width"))
        dh = _pos_int(attrs.get("height"))
        pair = dw is not None and dh is not None
        one = (dw is None) != (dh is None)
        style = None if (pair or one) else _style_reserve(attrs)
        reservation = "attrs" if pair else ("partial" if one else
                                            (style or "none"))
        loading = (attrs.get("loading") or "").strip().lower()
        offscreen = rec["index"] >= fold_imgs
        cand: Optional[Path] = None
        size: Optional[Tuple[int, int]] = None
        reason = ""
        if reservation != "none":
            cand, reason = _resolve_src(attrs, base_dir, root)
            if cand is not None:
                head = read_bytes(cand)
                if head is None:
                    reason = "unreadable"
                else:
                    size = intrinsic_size(head)
                    reason = "ok" if size else "format"
        where = "above the fold" if not offscreen else "below the fold"
        if reservation == "none":
            hint = ""
            if cand is None and size is None:
                cand, reason = _resolve_src(attrs, base_dir, root)
                if cand is not None:
                    head = read_bytes(cand)
                    if head is not None:
                        size = intrinsic_size(head)
            if size:
                hint = (f" The file's own pixels are {size[0]}x{size[1]}: "
                        f'declare width="{size[0]}" height="{size[1]}".')
            if offscreen or loading == "lazy":
                findings.append(_finding(
                    "CS02_unreserved_offscreen", rec,
                    f"img ({where}"
                    f"{', loading=lazy' if loading == 'lazy' else ''}) with "
                    "no width+height attributes and no inline-style "
                    "width+height/aspect-ratio reservation: the box has no "
                    "size until pixels arrive and shifts content when it "
                    "enters layout." + hint))
            else:
                findings.append(_finding(
                    "CS01_no_box_reserved", rec,
                    "in-fold img with no width+height attributes and no "
                    "inline-style width+height/aspect-ratio reservation: "
                    "the browser reserves nothing, the first paint of the "
                    "file pushes everything below it down (web.dev "
                    "optimize-cls)." + hint))
            continue
        if one:
            missing = "height" if dw is not None else "width"
            have = "width" if dw is not None else "height"
            hv = dw if dw is not None else dh
            if size:
                iw, ih = size
                other = round(hv * iw / ih) if missing == "width" \
                    else round(hv * ih / iw)
                findings.append(_finding(
                    "CS04_one_dim_derivable", rec,
                    f'only {have}="{hv}" declared: {missing} is computable '
                    f"from the file ({iw}x{ih}) — declare "
                    f'{missing}="{other}" so the reserved box matches the '
                    "painted box."))
            else:
                findings.append(_finding(
                    "CS04_one_dim_derivable", rec,
                    f"only {have} declared: a single dimension reserves no "
                    f"box; fill the missing {missing} from the asset "
                    "(the file itself is not verifiable here)."))
            continue
        if pair:
            if size is None:
                if not (dw == 1 and dh == 1):
                    findings.append(_finding(
                        "CS05_file_unverifiable", rec,
                        f'width="{dw}" height="{dh}" declared but the image '
                        f"file could not be checked locally ({reason}): the "
                        "reserved box is unverifiable against the asset's "
                        "own pixels — confirm the pair matches the real "
                        "size."))
                continue
            iw, ih = size
            declared = dw / dh
            intrinsic = iw / ih
            delta = abs(declared - intrinsic) / intrinsic
            if delta > tol + 1e-9:
                findings.append(_finding(
                    "CS03_intrinsic_mismatch", rec,
                    f'declared box width="{dw}" height="{dh}" is '
                    f"{delta:.1%} off the file's own aspect "
                    f"({iw}x{ih}): the box reserved before load is not the "
                    "box painted after load, so content shifts at image "
                    f"arrival — declare width=\"{iw}\" height=\"{ih}\" "
                    "or the file's exact ratio (web.dev "
                    "serve-images-with-correct-dimensions)."))
    findings.sort(key=lambda f: f["_k"])
    return findings


def _census(records: Sequence[Dict[str, Any]], *, base_dir: str = "",
            root: Optional[str] = None,
            fold_imgs: int = DEFAULT_FOLD_IMGS,
            read_bytes: Callable[[Path], Optional[bytes]] = _read_head,
            ) -> List[Dict[str, Any]]:
    """Per-image box-reserve census (same resolution path as the laws)."""
    rows: List[Dict[str, Any]] = []
    for rec in records:
        attrs = rec["attrs"]
        dw = _pos_int(attrs.get("width"))
        dh = _pos_int(attrs.get("height"))
        pair = dw is not None and dh is not None
        one = (dw is None) != (dh is None)
        style = None if (pair or one) else _style_reserve(attrs)
        reservation = "attrs" if pair else ("partial" if one else
                                            (style or "none"))
        cand, reason = _resolve_src(attrs, base_dir, root)
        size: Optional[Tuple[int, int]] = None
        if cand is not None:
            head = read_bytes(cand)
            if head is not None:
                size = intrinsic_size(head)
                reason = "ok" if size else "format"
            else:
                reason = "unreadable"
        iw, ih = size if size else (None, None)
        source = "attrs" if pair else ("style" if style else "none")
        ratio = None
        if pair and dw and dh:
            ratio = round(dw / dh, 4)
        rows.append({
            "index": rec["index"], "line": rec["line"], "id": rec["id"],
            "loading": (attrs.get("loading") or "auto").strip().lower()
                       or "auto",
            "in_fold": rec["index"] < fold_imgs,
            "reservation": reservation,
            "declared_w": dw, "declared_h": dh,
            "intrinsic_w": iw, "intrinsic_h": ih,
            "ratio_source": source, "declared_ratio": ratio,
            "src_resolved": reason,
        })
    return rows


def check_html(markup: str, *, source: str = "",
               base_dir: str = "", root: Optional[str] = None,
               fold_imgs: int = DEFAULT_FOLD_IMGS,
               tol: float = DEFAULT_TOLERANCE,
               read_bytes: Callable[[Path], Optional[bytes]] = _read_head,
               ) -> Dict[str, Any]:
    """Audit one markup string; deterministic JSON-ready report."""
    if not isinstance(markup, str):
        raise ClsShiftError(f"markup must be str, got {type(markup).__name__}")
    records = scan_images(markup)
    findings = cls_findings(records, base_dir=base_dir, root=root,
                            fold_imgs=fold_imgs, tol=tol,
                            read_bytes=read_bytes)
    images = _census(records, base_dir=base_dir, root=root,
                     fold_imgs=fold_imgs, read_bytes=read_bytes)
    errs = sum(1 for f in findings if f["severity"] == "error")
    warns = len(findings) - errs
    fold_unreserved = sum(1 for f in findings
                          if f["code"] == "CS01_no_box_reserved")
    mismatches = sum(1 for f in findings
                     if f["code"] == "CS03_intrinsic_mismatch")
    report = {
        "schema": SCHEMA,
        "policy_version": POLICY_VERSION,
        "source": source,
        "fold_imgs": fold_imgs,
        "tolerance": tol,
        "imgs": len(records),
        "errors": errs,
        "warnings": warns,
        "policy": {
            "above_fold_reserved": fold_unreserved == 0,
            "declared_match_file": mismatches == 0,
        },
        "images": images,
        "findings": [{k: f[k] for k in
                      ("code", "severity", "line", "element", "id",
                       "message")} for f in findings],
        "ok": errs == 0,
    }
    return report


def format_report(report: Dict[str, Any]) -> str:
    """Clock-free Markdown lines (stable ordering, no counters)."""
    lines = [
        f"# mm2 CLS box-reserve audit ({report['policy_version']})",
        f"source: {report['source'] or '(memory)'} | {report['imgs']} img "
        f"(fold={report['fold_imgs']}, tol={report['tolerance']}, "
        f"errors={report['errors']}, warnings={report['warnings']})",
    ]
    if not report["findings"]:
        lines.append("clean: every box is reserved and declared sizes match "
                     "the files checked.")
        return "\n".join(lines) + "\n"
    for f in report["findings"]:
        where = f"line {f['line']}" if f["line"] else "page"
        ident = f" #{f['id']}" if f["id"] and f["id"] != "page" else ""
        lines.append(f"- {f['severity'].upper()} {f['code']} ({where}"
                     f"{ident}): {f['message']}")
    return "\n".join(lines) + "\n"


def check_files(paths: Sequence[Path], *, root: Optional[str] = None,
                fold_imgs: int = DEFAULT_FOLD_IMGS,
                tol: float = DEFAULT_TOLERANCE) -> List[Dict[str, Any]]:
    """Audit real files on disk; one report per path."""
    out: List[Dict[str, Any]] = []
    for p in paths:
        markup = Path(p).read_text(encoding="utf-8", errors="replace")
        out.append(check_html(markup, source=str(p),
                              base_dir=str(Path(p).parent), root=root,
                              fold_imgs=fold_imgs, tol=tol))
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="mm2_cls_shift_guard",
        description="Cross-check <img> box reservations against the image "
                    "files' own pixels (pure stdlib, offline).")
    ap.add_argument("--file", action="append", default=None,
                    help="HTML file to audit (repeatable)")
    ap.add_argument("--root", default=None,
                    help="document root that site-absolute /src paths map to")
    ap.add_argument("--fold-imgs", type=int, default=DEFAULT_FOLD_IMGS,
                    help=f"images inside the fold (default "
                         f"{DEFAULT_FOLD_IMGS})")
    ap.add_argument("--tol", type=float, default=DEFAULT_TOLERANCE,
                    help=f"ratio mismatch tolerance (default "
                         f"{DEFAULT_TOLERANCE})")
    ap.add_argument("--json", action="store_true", help="JSON reports")
    ap.add_argument("--quiet", action="store_true",
                    help="exit code only")
    args = ap.parse_args(argv)
    if not args.file:
        print("mm2_cls_shift_guard: no --file given", file=sys.stderr)
        return 2
    try:
        reports = check_files([Path(f) for f in args.file], root=args.root,
                              fold_imgs=args.fold_imgs, tol=args.tol)
    except OSError as exc:
        print(f"mm2_cls_shift_guard: {exc}", file=sys.stderr)
        return 2
    except ClsShiftError as exc:
        print(f"mm2_cls_shift_guard: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(reports if len(reports) > 1 else reports[0],
                         indent=2, sort_keys=True))
    elif not args.quiet:
        for rep in reports:
            sys.stdout.write(format_report(rep))
    return 0 if all(rep["ok"] for rep in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
