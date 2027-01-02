"""mm2_dim_par_q38 — Media Dimension Parity (wave 576).

Declared image boxes promise the browser an aspect ratio. When the bytes
behind the promise disagree, the reserved box collapses and the layout
jumps at first paint (CLS); when two pages promise DIFFERENT ratios for
the SAME asset, the lane's visual parity is broken even though every
page passes in isolation.

Gap analysis (probe 2027-01-01, wave 576): scripts/check_img_loading_attrs.py
(W113) owns plain-src attr-vs-intrinsic drift (L5) and box absence (L4),
but REFUSES every srcset/picture image (advisory A6: "the chosen
candidate varies with viewport/DPR") and never reads <video>/<source>/
poster mp4 dims. A probe corpus where every <img src> ratio matched its
header yet the 2x srcset candidate lied returned by_law {A6:1, L3:2} —
zero ratio findings. This module owns exactly the refused surface:
srcset/picture candidate parity, cross-page parity per asset, video
canvas/poster/mp4 agreement, unit-valued declarations, declared
upscaling, and duplicate dimension attrs.

Laws (schema ``l3-portfolio/mm2-dim-par/v1``), errors:

MD01 srcset_aspect      a srcset/picture candidate whose header is
                        readable has an aspect ratio deviating from the
                        img's declared ratio (or, with no usable img
                        declaration, from the src's intrinsic ratio) by
                        more than --tol (relative, inclusive boundary:
                        dev > tol fires). Density descriptors scale
                        uniformly and never change ratio.
MD02 cross_page_aspect  the same local asset is DECLARED with different
                        ratios on different pages beyond --tol: every
                        non-majority declaration is a finding (the mode
                        wins ties by first scan order).
MD03 video_box          a <video> with a readable poster whose ratio
                        deviates from a readable mp4 canvas (tkhd) or
                        from declared w/h beyond --tol; or a <source>
                        child whose mp4 ratio deviates from the poster.
MD04 declared_upscale   declared w or h exceeds the readable intrinsic
                        size of the bound asset (upsampling is blur;
                        the parity promise includes honest scale).
MD05 declaration_integrity  a width/height attr present but not a plain
                        positive integer (units "900px", percentages,
                        garbage) — browsers treat such values as
                        absent — or a duplicated width/height attr.
MD06 picture_src_absent <picture> whose <img> child has no usable src:
                        candidates cannot be bound to a reference.
MD07 video_no_ratio     a <video> with a poster but neither an mp4
                        canvas, declared w/h, nor an aspect-ratio hint:
                        no reservation is provable.

Advisory (never trips rc unless --strict):

AD1 unjudgeable         counted only (with reason): external/data src,
                        missing file, unparsable header, path escaping
                        the audited root. NO verdict is invented.

Header readers are pure stdlib and in-module (no cross-script imports):
PNG IHDR, JPEG SOFn marker walk, WebP VP8/VP8L/VP8X, GIF LSD, BMP DIB,
SVG width/height/viewBox (regex on the raw head — svg is foreign
content, htmlparser lowercases its attrs and breaks camelCase viewBox),
MP4 tkhd matrix (v0 16.16 fixed, v1 9.32 fixed) via a shallow box walk.

CLI: paths as positionals, or --root DIR (default <repo>/site; walks
*.htm(l), skips dotdirs). --tol F (default 0.05), --json, --quiet,
--strict, --ratios (declared-vs-intrinsic parity dump). Exit 0 clean,
1 findings, 2 usage/IO (including paths under banned roots
/home/jonathon/ZWork and /home/jonathon/Probate, refused fail-closed).
Deterministic: findings sorted (file, line, law, detail), sorted-key
JSON, no timestamps. Importable: DimParCollector, audit_pages,
parse_srcset, dims_of, mp4_canvas_dims, main.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import struct
import sys
from collections import Counter
from fractions import Fraction
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/mm2-dim-par/v1"
VERSION = "1.0.0"
DEFAULT_TOL = 0.05
HEAD_BYTES = 65536
SVG_BYTES = 49152

LAW_SRCSET = "MD01_srcset_aspect"
LAW_PARITY = "MD02_cross_page_aspect"
LAW_VIDEO = "MD03_video_box"
LAW_UPSCALE = "MD04_declared_upscale"
LAW_DECL = "MD05_declaration_integrity"
LAW_PORPH = "MD06_picture_src_absent"
LAW_VNORAT = "MD07_video_no_ratio"

ERROR_LAWS = (LAW_SRCSET, LAW_PARITY, LAW_VIDEO, LAW_UPSCALE, LAW_DECL,
              LAW_PORPH, LAW_VNORAT)

BANNED_ROOTS = ("/home/jonathon/ZWork", "/home/jonathon/Probate")

_INT_RE = re.compile(r"^[+-]?\d+$")
_SVG_HEAD_RE = re.compile(r"<svg\b[^>]*>", re.I)
_ATTR_RES = {
    "width": re.compile(r"""\bwidth\s*=\s*["']([^"']*)["']""", re.I),
    "height": re.compile(r"""\bheight\s*=\s*["']([^"']*)["']""", re.I),
    "viewBox": re.compile(r"""\bviewBox\s*=\s*["']([^"']*)["']""", re.I),
}
_SRCSET_SPLIT_RE = re.compile(r"\s*,\s*")


class Finding(dict):
    """Ordered-free finding row; dict subclass for direct JSON dump."""

    def key(self):
        return (self["file"], self["line"], self["law"], self["detail"])


def _ratio(w, h):
    """Exact declared ratio as a Fraction, or None."""
    if w is None or h is None:
        return None
    if w <= 0 or h <= 0:
        return None
    return Fraction(w, h)


def _rel_dev(a, b):
    """Relative deviation of ratio a from reference b (both Fractions)."""
    if a is None or b is None or b == 0:
        return None
    return abs(Fraction(a) / b - 1)


def _fmt(x):
    try:
        f = float(x)
    except (TypeError, ValueError):
        return str(x)
    if math.isnan(f) or math.isinf(f):
        return str(x)
    if abs(f - round(f)) < 1e-9:
        return str(int(round(f)))
    return f"{f:.4f}".rstrip("0").rstrip(".")


def parse_srcset(raw):
    """Split a srcset attribute into [(url, descriptor)].

    Commas separate candidates unless followed by nothing (trailing
    comma) — commas inside a url are kept with the url when the next
    non-space char exists only after a whitespace-free continuation,
    which never happens for data URIs that end in base64. Descriptors
    are the trailing token(s): 2x density, 640w width.
    """
    out = []
    if not raw or not raw.strip():
        return out
    for part in _SRCSET_SPLIT_RE.split(raw.strip()):
        tok = part.strip()
        if not tok:
            continue
        pieces = tok.split()
        url = pieces[0]
        desc = " ".join(pieces[1:])
        out.append((url, desc))
    return out


def _descriptor_density(desc):
    """Density float from a srcset descriptor; None for w-descriptors."""
    d = (desc or "").strip().lower()
    if d.endswith("x") and len(d) > 1:
        try:
            return float(d[:-1])
        except ValueError:
            return None
    return None


def _png(raw):
    if (len(raw) >= 24 and raw[:8] == b"\x89PNG\r\n\x1a\n"
            and raw[12:16] == b"IHDR"):
        w, h = struct.unpack(">II", raw[16:24])
        if w > 0 and h > 0:
            return (w, h)
    return None


def _jpeg(raw):
    if len(raw) < 4 or raw[:2] != b"\xff\xd8":
        return None
    i = 2
    n = len(raw)
    while i + 1 < n:
        if raw[i] != 0xFF:
            i += 1
            continue
        while i < n and raw[i] == 0xFF:
            i += 1
        if i >= n:
            return None
        m = raw[i]
        i += 1
        if m in (0x00, 0x01) or 0xD0 <= m <= 0xD9:
            continue
        if i + 1 >= n:
            return None
        seg = struct.unpack(">H", raw[i:i + 2])[0]
        if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            if i + 7 <= n:
                h, w = struct.unpack(">HH", raw[i + 3:i + 7])
                if w > 0 and h > 0:
                    return (w, h)
            return None
        if seg < 2:
            return None
        i += seg
    return None


def _webp(raw):
    if len(raw) < 12 or raw[:4] != b"RIFF" or raw[8:12] != b"WEBP":
        return None
    i = 12
    n = len(raw)
    while i + 8 <= n:
        tag = raw[i:i + 4]
        size = struct.unpack("<I", raw[i + 4:i + 8])[0]
        body = i + 8
        if tag == b"VP8X" and body + 10 <= n:
            w = int.from_bytes(raw[body + 4:body + 7], "little") + 1
            h = int.from_bytes(raw[body + 7:body + 10], "little") + 1
            return (w, h)
        if tag == b"VP8L" and body + 5 <= n and raw[body] == 0x2B:
            bits = int.from_bytes(raw[body + 1:body + 5], "little")
            w = (bits & 0x3FFF) + 1
            h = ((bits >> 14) & 0x3FFF) + 1
            return (w, h)
        if tag == b"VP8 " and body + 13 <= n:
            if raw[body + 6:body + 9] == b"\x9d\x01\x2a":
                w = int.from_bytes(raw[body + 9:body + 11], "little") & 0x3FFF
                h = int.from_bytes(raw[body + 11:body + 13], "little") & 0x3FFF
                if w > 0 and h > 0:
                    return (w, h)
        step = size + (size & 1)
        if step <= 0:
            return None
        i = body + step
    return None


def _gif(raw):
    if len(raw) >= 10 and raw[:6] in (b"GIF87a", b"GIF89a"):
        w, h = struct.unpack("<HH", raw[6:10])
        if w > 0 and h > 0:
            return (w, h)
    return None


def _bmp(raw):
    if len(raw) >= 26 and raw[:2] == b"BM":
        off = struct.unpack("<I", raw[10:14])[0]
        if 14 <= off and off + 12 <= len(raw):
            w, h = struct.unpack("<ii", raw[off + 4:off + 12])
            if w > 0 and h != 0:
                return (w, abs(h))
    return None


def _svg_dims(text):
    """Intrinsic w,h of an <svg> element from width/height/viewBox."""
    m = _SVG_HEAD_RE.search(text)
    if not m:
        return None
    head = m.group(0)
    wv = _ATTR_RES["width"].search(head)
    hv = _ATTR_RES["height"].search(head)
    vb = _ATTR_RES["viewBox"].search(head)
    w = h = None
    if wv and _INT_RE.match(wv.group(1).strip()):
        w = int(wv.group(1))
    if hv and _INT_RE.match(hv.group(1).strip()):
        h = int(hv.group(1))
    if vb:
        nums = re.split(r"[,\s]+", vb.group(1).strip())
        if len(nums) == 4:
            try:
                vw, vh = float(nums[2]), float(nums[3])
            except ValueError:
                vw = vh = 0
            if vw > 0 and vh > 0:
                if w is None:
                    w = Fraction(int(vw * 1000), 1000)
                if h is None:
                    h = Fraction(int(vh * 1000), 1000)
    if w and h and float(w) > 0 and float(h) > 0:
        return (w, h)
    return None


RASTER_READERS = {
    ".png": _png, ".jpg": _jpeg, ".jpeg": _jpeg, ".webp": _webp,
    ".gif": _gif, ".bmp": _bmp,
}


def dims_of(path):
    """Intrinsic (w, h) of a raster/svg file, or None. Header-only read."""
    try:
        ext = os.path.splitext(str(path))[1].lower()
        reader = RASTER_READERS.get(ext)
        if reader is None and ext != ".svg":
            return None
        with open(path, "rb") as fh:
            if ext == ".svg":
                head = fh.read(SVG_BYTES).decode("utf-8", "replace")
                return _svg_dims(head)
            raw = fh.read(HEAD_BYTES)
    except OSError:
        return None
    return reader(raw) if reader else None


def _read_matrix_dims(raw, box_body, version):
    """Parse width/height from a tkhd box body (relative to body start).

    ISO 14496-12 TrackHeaderBox: version/flags(4), creation+modification
    (4|8 each), track_ID(4), reserved(4), duration(4|8), reserved[2](8),
    layer(2), alternate_group(2), volume(2), reserved(2), matrix 9x4(36),
    then width/height as 16.16 fixed. v0 width lands at body+76, v1 at
    body+88.
    """
    big = version == 1
    base = box_body + 4
    base += 16 if big else 8          # creation_time, modification_time
    base += 4 + 4                     # track_ID, reserved
    base += 8 if big else 4           # duration
    base += 8                         # reserved[2]
    base += 2 + 2 + 2 + 2             # layer, alt_group, volume, reserved
    base += 36                        # matrix
    if base + 8 > len(raw):
        return None
    w = struct.unpack(">I", raw[base:base + 4])[0] / 65536.0
    h = struct.unpack(">I", raw[base + 4:base + 8])[0] / 65536.0
    if w > 0 and h > 0:
        return (w, h)
    return None


def mp4_canvas_dims(path, max_bytes=2 * 1024 * 1024):
    """Canvas (w, h) floats from an MP4/MOV moov>tkhd matrix; None on fail.

    Shallow box walk only (top level + moov); no full parse, no network.
    """
    try:
        with open(path, "rb") as fh:
            raw = fh.read(max_bytes)
    except OSError:
        return None
    if len(raw) < 16:
        return None

    def boxes(buf, start, end):
        i = start
        while i + 8 <= end:
            size = struct.unpack(">I", buf[i:i + 4])[0]
            typ = buf[i + 4:i + 8]
            hdr = 8
            if size == 1:
                if i + 16 > end:
                    return
                size = struct.unpack(">Q", buf[i + 8:i + 16])[0]
                hdr = 16
            elif size == 0:
                size = end - i
            if size < hdr or i + size > end:
                return
            yield typ, i + hdr, i + size
            i += size

    for typ, body, end in boxes(raw, 0, len(raw)):
        if typ != b"moov":
            continue
        for t2, b2, e2 in boxes(raw, body, end):
            if t2 != b"trak":
                continue
            for t3, b3, e3 in boxes(raw, b2, e2):
                if t3 != b"tkhd":
                    continue
                if b3 >= len(raw):
                    continue
                version = raw[b3]
                dims = _read_matrix_dims(raw, b3, version)
                if dims:
                    return dims
        return None
    return None


class DimParCollector(HTMLParser):
    """Collect img / picture / source / video rows with attrs + lines."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.imgs = []          # flat img rows (document order)
        self.videos = []        # video rows with source children
        self.pictures = []      # picture rows: sources + imgs
        self._video = None
        self._pic = None
        self._svg_depth = 0

    def _attrs(self, pairs):
        d = {}
        dupes = Counter()
        for name, val in pairs:
            if name in d:
                dupes[name] += 1
            d[name] = val
        return d, dupes

    def handle_starttag(self, tag, pairs):
        if tag == "svg":
            self._svg_depth += 1
            return
        if self._svg_depth:
            return  # foreign content lowercases attrs; ignore entirely
        d, dupes = self._attrs(pairs)
        line = self.getpos()[0]
        if tag == "img":
            row = {"line": line, "attrs": d, "dupes": dupes,
                   "in_picture": self._pic is not None}
            self.imgs.append(row)
            if self._pic is not None:
                self._pic["imgs"].append(row)
        elif tag == "video":
            row = {"line": line, "attrs": d, "dupes": dupes, "sources": []}
            self.videos.append(row)
            self._video = row
        elif tag == "source":
            row = {"line": line, "attrs": d, "dupes": dupes}
            if self._video is not None:
                self._video["sources"].append(row)
            elif self._pic is not None:
                self._pic["sources"].append(row)
        elif tag == "picture":
            self._pic = {"line": line, "sources": [], "imgs": []}

    def handle_startendtag(self, tag, pairs):
        self.handle_starttag(tag, pairs)
        if tag in ("video", "source", "img"):
            if tag == "video":
                self._video = None

    def handle_endtag(self, tag):
        if tag == "svg":
            self._svg_depth = max(0, self._svg_depth - 1)
        elif tag == "video":
            self._video = None
        elif tag == "picture":
            if self._pic is not None:
                self.pictures.append(self._pic)
                self._pic = None


def _int_attr(val):
    """(positive int or None, raw) from an attr string."""
    if val is None:
        return None, None
    s = val.strip()
    if not s:
        return None, val
    if _INT_RE.match(s):
        n = int(s)
        return (n if n > 0 else None), val
    return None, val


def _is_external(url):
    if not url:
        return False
    u = url.strip().lower()
    return (u.startswith("//") or "://" in u or u.startswith("data:")
            or u.startswith("blob:"))


def _aspect_hint(attrs):
    """Ratio Fraction from an inline style aspect-ratio hint; None."""
    style = attrs.get("style") or ""
    m = re.search(r"aspect-ratio\s*:\s*([^;\"']+)", style, re.I)
    if not m:
        return None
    body = m.group(1).strip()
    parts = body.split("/")
    if len(parts) == 2:
        try:
            a, b = float(parts[0]), float(parts[1])
        except ValueError:
            return None
        if a > 0 and b > 0:
            return Fraction(a).limit_denominator(10**6) / Fraction(b).limit_denominator(10**6)
        return None
    if parts and parts[0]:
        try:
            a = float(parts[0])
        except ValueError:
            return None
        if a > 0:
            return Fraction(a).limit_denominator(10**6)
    return None


def _safe_join(base_dir, url):
    """Resolve a site-relative url under base_dir; refuse escapes."""
    clean = url.split("#", 1)[0].split("?", 1)[0]
    if not clean:
        return None
    cand = os.path.normpath(os.path.join(base_dir, clean))
    base_abs = os.path.abspath(base_dir)
    cand_abs = os.path.abspath(cand)
    if cand_abs != base_abs and not cand_abs.startswith(base_abs
                                                         + os.sep):
        return None
    return cand_abs


class Audit:
    """Shared accumulator: caches, counters, findings, parity census."""

    def __init__(self, root, tol):
        self.root = os.path.abspath(root) if root else None
        self.tol = Fraction(str(tol)).limit_denominator(10**9)
        self.findings = []
        self.dims_cache = {}
        self.mp4_cache = {}
        self.count_imgs = 0
        self.count_videos = 0
        self.count_candidates = 0
        self.count_pages = 0
        self.unjudgeable = Counter()
        self.declared = {}   # asset path -> [(page, line, ratio)]
        self.deferred_w113 = 0

    def add(self, law, fpath, line, detail):
        self.findings.append(Finding(file=fpath, line=line, law=law,
                                     severity="error", detail=detail))

    def asset(self, page_dir, url):
        """Resolve url -> (path, dims, reason); reason set when unjudgeable."""
        if url is None or not str(url).strip():
            return None, None, "src_absent"
        if _is_external(url):
            return None, None, "external_or_data"
        path = _safe_join(page_dir, url)
        if path is None:
            return None, None, "path_escapes_root"
        if path not in self.dims_cache:
            self.dims_cache[path] = dims_of(path)
        dims = self.dims_cache[path]
        if dims is None:
            if not os.path.isfile(path):
                return path, None, "asset_missing"
            ext = os.path.splitext(path)[1].lower()
            if ext not in RASTER_READERS and ext != ".svg":
                return path, None, "non_raster_extension"
            return path, None, "header_unparsable"
        return path, dims, None

    def mp4(self, page_dir, url):
        """Resolve a <video> source url -> (path, dims, reason)."""
        if url is None or not str(url).strip():
            return None, None, "src_absent"
        if _is_external(url):
            return None, None, "external_or_data"
        path = _safe_join(page_dir, url)
        if path is None:
            return None, None, "path_escapes_root"
        if not os.path.isfile(path):
            return None, None, "asset_missing"
        if path not in self.mp4_cache:
            self.mp4_cache[path] = mp4_canvas_dims(path)
        dims = self.mp4_cache[path]
        return path, dims, (None if dims else "header_unparsable")



def _video_tag_desc(poster, src_rows):
    """Short identity for a <video> finding detail."""
    bits = []
    if poster:
        bits.append(f"poster=\"{_basename(poster)}\"")
    if src_rows:
        bits.append("src=\"" + ", ".join(_basename(s)
                                         for s in src_rows[:2]) + "\"")
    return " ".join(bits) if bits else "(no sources)"


def _declared_pair(audit, attrs, dupes, rel, line):
    """MD05 legality/duplicates + usable (w, h) positive ints."""
    for name in ("width", "height"):
        if dupes.get(name):
            audit.add(LAW_DECL, rel, line,
                      f"duplicate {name} attribute on one element "
                      "(HTML keeps the first, authors expect the last)")
    w, draw = _int_attr(attrs.get("width"))
    h, dheight = _int_attr(attrs.get("height"))
    for name, raw, val in (("width", draw, w), ("height", dheight, h)):
        if raw is None:
            continue
        if val is None:
            audit.add(LAW_DECL, rel, line,
                      f"{name}=\"{raw.strip()[:40]}\" is not a plain "
                      "positive integer, so browsers treat the reserved "
                      "box as absent")
    return w, h


def _basename(url):
    if not url:
        return "?"
    return os.path.basename(url.split("#", 1)[0].split("?", 1)[0]) or url


def _eval_img(audit, rel, row, pic_sources, page_dir):
    """Judge one <img>; return its declared ratio for the parity census."""
    attrs = row["attrs"]
    line = row["line"]
    audit.count_imgs += 1
    dw, dh = _declared_pair(audit, attrs, row["dupes"], rel, line)
    src = attrs.get("src")
    src_path, src_dims, reason = audit.asset(page_dir, src)
    decl_ratio = _ratio(dw, dh)
    src_ratio = _ratio(*src_dims) if src_dims else None
    own = parse_srcset(attrs.get("srcset")) if attrs.get("srcset") else []
    refused = bool(own) or bool(row.get("in_picture"))

    if refused and decl_ratio is not None and src_ratio is not None:
        dev = _rel_dev(decl_ratio, src_ratio)
        if dev > audit.tol:
            audit.add(LAW_SRCSET, rel, line,
                      f"<img src=\"{_basename(src)}\"> declared {dw}x{dh} "
                      f"(ratio {_fmt(decl_ratio)}) vs intrinsic "
                      f"{src_dims[0]}x{src_dims[1]} (ratio {_fmt(src_ratio)}"
                      f"): dev {float(dev):.4f} > tol "
                      f"{float(audit.tol):.4f} — the reserved box collapses "
                      "at first paint (CLS)")
    elif decl_ratio is not None and src_ratio is None and reason:
        audit.unjudgeable["bound_" + reason] += 1
    elif decl_ratio is not None and src_ratio is not None:
        audit.deferred_w113 += 1

    if dw and dh and src_dims:
        iw, ih = src_dims
        over = []
        if dw > iw:
            over.append(f"width {dw} > {iw}")
        if dh > ih:
            over.append(f"height {dh} > {ih}")
        if over:
            audit.add(LAW_UPSCALE, rel, line,
                      f"<img src=\"{_basename(src)}\"> declared {dw}x{dh} "
                      f"exceeds intrinsic {iw}x{ih} ({'; '.join(over)}: "
                      "forced upsampling, blur)")

    if decl_ratio is not None and src_path:
        audit.declared.setdefault(src_path, []).append(
            (rel, line, decl_ratio))

    reference = decl_ratio if decl_ratio is not None else src_ratio
    ref_kind = "declared" if decl_ratio is not None else "intrinsic src"
    if reference is None:
        hint = _aspect_hint(attrs)
        if hint is not None:
            reference = hint
            ref_kind = "css aspect-ratio hint"
    for url, desc in own + list(pic_sources or []):
        audit.count_candidates += 1
        _, cdims, creason = audit.asset(page_dir, url)
        if creason:
            audit.unjudgeable["candidate_" + creason] += 1
            continue
        if reference is None:
            audit.unjudgeable["candidate_no_reference"] += 1
            continue
        cr = _ratio(*cdims)
        dev = _rel_dev(cr, reference)
        if dev > audit.tol:
            dens = _descriptor_density(desc)
            audit.add(LAW_SRCSET, rel, line,
                      f"srcset candidate \"{_basename(url)}\""
                      + (f" [{dens}x]" if dens else "")
                      + f" is {cdims[0]}x{cdims[1]} (ratio {_fmt(cr)}) vs "
                      f"{ref_kind} ratio {_fmt(reference)}: "
                      f"dev {float(dev):.4f} > tol {float(audit.tol):.4f} "
                      "— density/viewport switching changes the box aspect")
    if row.get("in_picture") and not str(src or "").strip():
        audit.add(LAW_PORPH, rel, line,
                  "<picture> fallback <img> has no src: candidates cannot "
                  "be bound to a reference ratio")
    return decl_ratio


def _parity_pass(audit):
    """MD02: same asset declared with different ratios across pages."""
    for asset in sorted(audit.declared):
        rows = audit.declared[asset]
        if len(rows) < 2:
            continue
        counts = Counter(f"{r.numerator}/{r.denominator}"
                         for _, _, r in rows)
        if len(counts) < 2:
            continue
        mode = Fraction(counts.most_common(1)[0][0])
        rel_asset = (os.path.relpath(asset, audit.root) if audit.root
                     else asset)
        for page, line, r in rows:
            if r == mode:
                continue
            dev = _rel_dev(r, mode)
            if dev > audit.tol:
                audit.add(LAW_PARITY, page, line,
                          f"<img src=\"{rel_asset}\"> declares ratio "
                          f"{_fmt(r)} while the majority declaration is "
                          f"{_fmt(mode)} (dev {float(dev):.4f} > tol "
                          f"{float(audit.tol):.4f}): the same artwork "
                          "reserves a different box per page")


def scan_page(audit, rel, fpath, text):
    page_dir = os.path.dirname(os.path.abspath(fpath))
    collector = DimParCollector()
    try:
        collector.feed(text)
        collector.close()
    except Exception:
        audit.unjudgeable["parse_error"] += 1
        return
    audit.count_pages += 1
    in_pic = set()
    for pic in collector.pictures:
        sources = []
        for s in pic["sources"]:
            raw = (s["attrs"].get("srcset") or s["attrs"].get("src")
                   or "").strip()
            if raw:
                sources.extend(parse_srcset(raw))
        for irow in pic["imgs"]:
            in_pic.add(id(irow))
            _eval_img(audit, rel, irow, sources, page_dir)
        if not pic["imgs"]:
            audit.add(LAW_PORPH, rel, pic["line"],
                      "<picture> has no <img> child: nothing declares the "
                      "fallback box the candidates must match")
    for irow in collector.imgs:
        if id(irow) in in_pic:
            continue
        _eval_img(audit, rel, irow, None, page_dir)
    for vrow in collector.videos:
        _eval_video(audit, rel, vrow, page_dir)


def _eval_video(audit, rel, row, page_dir):
    """MD03/MD07: poster vs mp4 canvas vs declared w/h on one <video>."""
    attrs = row["attrs"]
    line = row["line"]
    audit.count_videos += 1
    dw, dh = _declared_pair(audit, attrs, row["dupes"], rel, line)
    decl_ratio = _ratio(dw, dh)
    poster = attrs.get("poster")
    p_path, p_dims, p_reason = audit.asset(page_dir, poster) if poster \
        else (None, None, None)
    p_ratio = _ratio(*p_dims) if p_dims else None

    mp4_ratios = []
    src_rows = []
    if str(attrs.get("src") or "").strip():
        src_rows.append(str(attrs.get("src")).strip())
    for srow in row["sources"]:
        su = str(srow["attrs"].get("src") or "").strip()
        if su:
            src_rows.append(su)
    for su in src_rows:
        _, m, creason = audit.mp4(page_dir, su)
        if creason:
            audit.unjudgeable["video_" + creason] += 1
            continue
        mr = (Fraction(m[0]).limit_denominator(10**6)
              / Fraction(m[1]).limit_denominator(10**6))
        mp4_ratios.append((_basename(su), m, mr))

    if p_ratio is None and decl_ratio is None and not mp4_ratios:
        if poster and p_reason:
            audit.unjudgeable["video_" + p_reason] += 1
        if poster or src_rows:
            audit.add(LAW_VNORAT, rel, line,
                      f"<video {_video_tag_desc(poster, src_rows)}> has no "
                      "provable canvas: no readable mp4 dims and no "
                      "declared w/h — the reservation cannot be checked")
        return

    if p_ratio is not None:
        for name, m, mr in mp4_ratios:
            dev = _rel_dev(p_ratio, mr)
            if dev > audit.tol:
                audit.add(LAW_VIDEO, rel, line,
                          f"poster {_basename(poster)} ratio "
                          f"{_fmt(p_ratio)} vs canvas {name} "
                          f"{_fmt(mr)} ({m[0]:g}x{m[1]:g}): "
                          f"dev {float(dev):.4f} > tol "
                          f"{float(audit.tol):.4f} — the player "
                          "letterboxes or crops on the first frame")
    if decl_ratio is not None:
        for name, m, mr in mp4_ratios:
            dev = _rel_dev(decl_ratio, mr)
            if dev > audit.tol:
                audit.add(LAW_VIDEO, rel, line,
                          f"<video> declared {dw}x{dh} "
                          f"(ratio {_fmt(decl_ratio)}) vs canvas {name} "
                          f"{_fmt(mr)} ({m[0]:g}x{m[1]:g}): "
                          f"dev {float(dev):.4f} > tol "
                          f"{float(audit.tol):.4f}")
    if decl_ratio is not None and p_ratio is not None:
        dev = _rel_dev(decl_ratio, p_ratio)
        if dev > audit.tol:
            audit.add(LAW_VIDEO, rel, line,
                      f"<video> declared {dw}x{dh} "
                      f"(ratio {_fmt(decl_ratio)}) vs poster "
                      f"{_basename(poster)} {_fmt(p_ratio)}: "
                      f"dev {float(dev):.4f} > tol "
                      f"{float(audit.tol):.4f}")
    if dw and dh and p_dims:
        over = []
        if dw > p_dims[0]:
            over.append(f"width {dw} > {p_dims[0]}")
        if dh > p_dims[1]:
            over.append(f"height {dh} > {p_dims[1]}")
        if over:
            audit.add(LAW_UPSCALE, rel, line,
                      f"<video> declared {dw}x{dh} exceeds poster "
                      f"{p_dims[0]}x{p_dims[1]} ({'; '.join(over)})")


def iter_pages(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames
                             if not d.startswith(".")
                             and not _refuse_banned(os.path.join(dirpath, d)))
        for name in sorted(filenames):
            if name.lower().endswith((".html", ".htm")):
                yield os.path.join(dirpath, name)


def audit_root(root, tol=DEFAULT_TOL):
    audit = Audit(root, Fraction(str(tol)))
    for fpath in iter_pages(root):
        rel = os.path.relpath(fpath, root)
        try:
            with open(fpath, "r", encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError:
            audit.unjudgeable["page_unreadable"] += 1
            continue
        scan_page(audit, rel, fpath, text)
    _parity_pass(audit)
    audit.findings.sort(key=lambda f: f.key())
    return audit


def audit_files(paths, tol=DEFAULT_TOL):
    audit = Audit(None, Fraction(str(tol)))
    for fpath in paths:
        try:
            with open(fpath, "r", encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError:
            audit.unjudgeable["page_unreadable"] += 1
            continue
        scan_page(audit, os.path.abspath(fpath), fpath, text)
    _parity_pass(audit)
    audit.findings.sort(key=lambda f: f.key())
    return audit


def summary(audit, mode, tol):
    by_law = Counter(f["law"] for f in audit.findings)
    errors = [f for f in audit.findings if f["law"] in ERROR_LAWS]
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "mode": mode,
        "tol": float(tol),
        "pages": audit.count_pages,
        "imgs": audit.count_imgs,
        "videos": audit.count_videos,
        "srcset_candidates": audit.count_candidates,
        "deferred_w113_plain_src": audit.deferred_w113,
        "unjudgeable": dict(sorted(audit.unjudgeable.items())),
        "by_law": dict(sorted(by_law.items())),
        "errors": len(errors),
        "clean": not errors,
    }


def to_json(audit, mode, tol):
    payload = summary(audit, mode, tol)
    payload["findings"] = [dict(f) for f in audit.findings]
    return json.dumps(payload, sort_keys=True, indent=1)


def render_md(audit, mode, tol):
    s = summary(audit, mode, tol)
    out = [f"# Media Dimension Parity ({SCHEMA})", ""]
    out.append(f"- mode `{mode}`, tol `{s['tol']}`")
    out.append(f"- pages `{s['pages']}`, imgs `{s['imgs']}`, videos "
               f"`{s['videos']}`, srcset candidates "
               f"`{s['srcset_candidates']}`, plain-src deferred to W113 "
               f"`{s['deferred_w113_plain_src']}`")
    out.append("- unjudgeable: "
               + (", ".join(f"{k}={v}" for k, v in
                            s["unjudgeable"].items()) or "none"))
    out.append(f"- findings: **{s['errors']} error(s)** by law: "
               + (", ".join(f"{k}={v}" for k, v in s["by_law"].items())
                  or "clean"))
    out.append("")
    if audit.findings:
        out.append("| file | line | law | detail |")
        out.append("|---|---|---|---|")
        for f in audit.findings:
            detail = f["detail"].replace("|", "\\|")
            out.append(f"| {f['file']} | {f['line']} | {f['law']} "
                       f"| {detail} |")
    else:
        out.append("No findings: every declared box matches its bytes, "
                   "across every page that declares it.")
    out.append("")
    return "\n".join(out)


def _refuse_banned(path):
    ap = os.path.abspath(path)
    for banned in BANNED_ROOTS:
        b = os.path.abspath(banned)
        if ap == b or ap.startswith(b + os.sep):
            return True
    return False


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="mm2_dim_par_q38",
        description="Declared-vs-intrinsic media dimension parity "
                    "(wave 576, mm2)")
    ap.add_argument("paths", nargs="*",
                    help="HTML files (default: --root walk)")
    ap.add_argument("--root", default=None,
                    help="HTML root to walk (default: <repo>/site)")
    ap.add_argument("--tol", type=float, default=DEFAULT_TOL,
                    help="relative ratio tolerance (default 0.05)")
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--strict", action="store_true",
                    help="unjudgeable counts also trip rc 1")
    args = ap.parse_args(argv)

    if args.tol is None or args.tol <= 0 or args.tol >= 1:
        print("error: --tol must be in (0, 1)", file=sys.stderr)
        return 2
    if args.paths and args.root:
        print("error: pass files or --root, not both", file=sys.stderr)
        return 2
    for p in args.paths:
        if _refuse_banned(p):
            print(f"error: refused path under a banned root: {p}",
                  file=sys.stderr)
            return 2
    if len(args.paths) == 1 and os.path.isdir(args.paths[0]):
        args.root = args.paths[0]
        args.paths = []
    for p in args.paths:
        if not os.path.isfile(p):
            print(f"error: not a file: {p}", file=sys.stderr)
            return 2
    if args.paths:
        audit = audit_files(args.paths, args.tol)
        mode = "files"
    else:
        root = args.root
        if root is None:
            root = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "site")
        if _refuse_banned(root) or not os.path.isdir(root):
            print(f"error: --root is not a directory: {root}",
                  file=sys.stderr)
            return 2
        audit = audit_root(root, args.tol)
        mode = "root"

    if args.as_json:
        print(to_json(audit, mode, args.tol))
    elif not args.quiet:
        print(render_md(audit, mode, args.tol))
    errors = any(f["law"] in ERROR_LAWS for f in audit.findings)
    if errors or (args.strict and audit.unjudgeable):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
