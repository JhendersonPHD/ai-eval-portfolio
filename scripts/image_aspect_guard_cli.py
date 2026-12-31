#!/usr/bin/env python3
"""image_aspect_guard_cli.py — declared-aspect vs ORIENTATION-CORRECTED pixels (W363).

Schema ``l3-portfolio/image-aspect-guard/v1``. Pure-stdlib, read-only, offline:
walk local HTML pages and local JSON gallery/manifest fixtures, decode every
image asset they make a width/height promise about, and judge the promise
against the pixels a browser will ACTUALLY paint.

THE GAP (measured against the incumbents, not implied). Five adjacent axes are
already owned in this lane and NONE of them reads EXIF orientation:

* ``scripts/check_html_media.py`` (W58) R4 compares the declared ``width``/
  ``height`` ratio with the ratio of the RAW header dimensions. A JPEG tagged
  ``Orientation=6`` (the phone-camera default) is stored landscape but painted
  portrait: a 4000x3000 file displays as 3000x4000, so R4 scores the honest
  ``width=4000 height=3000`` authoring as CORRECT while every layout reserves
  a 4:3 box for a 3:4 image.
* ``scripts/img_intrinsic_dim_mismatch_cli.py`` (W487) owns srcset descriptor
  axes on RAW dims for ``<img>`` only; never sees ``<video>``, ``<source>``,
  ``<input type=image>`` or a JSON manifest; decodes no EXIF IFD.
* ``scripts/img_render_ratio_drift_cli.py`` (W335) judges drift only from a
  BROWSER-CAPTURED metadata file — nothing offline/CI can run it on a fixture.
* ``scripts/check_image_crop_fit.py`` (W173) resolves the CSS-text box, never
  opens the asset. ``tools/cls_dimension_lint.py`` (W350) owns the HTML
  missing half-pair; the JSON-gallery missing pair is unowned (D10 here).

Spec basis (live-verified 2026-12-29): MDN ``<img>`` — the width/height pair is
an aspect hint the loaded image's ratio overrides; MDN "Understanding and
setting aspect ratios" + CSS ``image-orientation`` — the ORIENTATION-CORRECTED
size is the used size; MDN Learn Multimedia — once loaded, the intrinsic aspect
of the image is used rather than the ratio from the attributes.

Orientation is decoded for the formats the browser pipeline actually carries it
in: JPEG APP1/Exif IFD0, PNG ``eXIf``, WebP ``EXIF``/``MP2F`` chunks. HEIF/AVIF
EXIF items are NOT parsed (header ISOBMFF item graphs are out of scope): those
assets are judged on stored dims, which equals painted dims absent orientation.

LAWS (severity; advisories never move rc unless ``--strict-advisories``):

  D1 attr_ratio_vs_pixels       ERROR   a declared ``width``/``height`` pair
                                        disagrees with the ORIENTATION-CORRECTED
                                        intrinsic ratio by more than
                                        ``--aspect-tolerance`` (default 0.02,
                                        the W58/W487 drift convention): the box
                                        was authored wrong and the asset fills
                                        it non-uniformly (UA default is stretch).
  D2 exif_orientation_ignored   ERROR   (HTML) ``Orientation`` in 5..8 (axis
                                        transpose) and the declared pair matches
                                        the RAW (stored) aspect: the promise was
                                        read off file bytes, not painted pixels.
                                        Cause-of-D1: suppresses D1 same element.
  D3 poster_ratio_vs_video      ERROR   ``<video width height poster>``: poster
                                        asset's corrected ratio disagrees with
                                        the declared video box: the player
                                        squashes/letterboxes the first frame.
  D4 json_orientation_trap      ERROR   (JSON) a record's claimed aspect matches
                                        the STORED pixels while EXIF transposes
                                        the painted asset: the manifest was
                                        generated from raw headers.
  D5 source_attrs_vs_file       ERROR   ``<video><source src width height>``
                                        pair disagrees with the corrected ratio
                                        of a decodable local image-type source.
  D6 input_image_ratio          ADVISORY ``<input type="image" w h>`` pair
                                        disagrees with corrected intrinsic.
  D7 json_ratio_mismatch        ERROR   a JSON gallery/manifest record's
                                        ``width``/``height`` claim disagrees
                                        with the corrected intrinsic ratio.
  D8 json_asset_missing         ADVISORY record names an absent local file ->
                                        claim unjudgeable (the card 404s).
  D9 asset_undecodable          ADVISORY element/record names a local image
                                        whose file is absent or header
                                        undecodable -> counted, never passed.
  D10 json_dims_absent          ADVISORY record names a decodable local image
                                        with no usable ``width``/``height``
                                        pair: renderer cannot reserve space.
  D11 invalid_attr_value        ADVISORY a present-but-malformed dimension
                                        promise (non-numeric, ``px``/``%``
                                        suffix, zero, negative, bool): no ratio
                                        is derivable, so every law is silent.

Input law: bad ``--root``/``--json-file`` path, no roots at all, or a vacuous
run (no HTML pages AND no JSON fixtures; or fixtures yielding zero media
elements and zero records) -> rc 2 on stderr, no traceback. Boundary law:
protected fleet path, private-LAN literal, or explicit vocabulary in an
argument or in scanned file text -> rc 3. Exit codes: 0 clean | 1 errors (+
advisories under ``--strict-advisories``; any finding under ``--fail-on any``)
| 2 input | 3 boundary. Pure functions (``exif_orientation``,
``corrected_size``, ``ratio``, ``drift_pct``, ``audit_element``,
``audit_json_records``, ``audit``) are importable for the pytest pins.
Deterministic: every collection sorted, no clock, no network, no browser.

Usage:
  python3 scripts/image_aspect_guard_cli.py --root site
  python3 scripts/image_aspect_guard_cli.py --root site --json-file tools/og_image_budget_example.json
  python3 scripts/image_aspect_guard_cli.py --root site --aspect-tolerance 0.05 --json-out r.json
"""
from __future__ import annotations

import argparse
import json
import math
import re
import struct
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from img_intrinsic_dim_mismatch_cli import intrinsic_size_ext  # noqa: E402

SCHEMA = "l3-portfolio/image-aspect-guard/v1"
SKIP_TAGS = {"script", "style", "textarea", "noscript"}
MEDIA_TAGS = {"img", "video", "source", "input"}
FILE_KEYS = ("file", "src", "path", "url", "image", "thumb", "thumbnail",
             "img", "poster", "asset", "href")
WIDTH_KEYS = ("width", "w")
HEIGHT_KEYS = ("height", "h")
ASSET_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".heif",
              ".heic", ".svg", ".svgz", ".bmp", ".tif", ".tiff"}
ORIENT_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff"}
TRANSPOSE = {5, 6, 7, 8}

PROTECTED = ("ZWork", "Probate", "/mnt/backup", "koopa:")
LAN_RE = re.compile(r"\b(?:(?:10|192\.168)\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b")
BANNED_RE = re.compile(r"\b(?:porn|nude|explicit[-_ ]?content)\b", re.I)

LAWS: Dict[str, Tuple[str, str]] = {
    "D1": ("attr_ratio_vs_pixels", "error"),
    "D2": ("exif_orientation_ignored", "error"),
    "D3": ("poster_ratio_vs_video", "error"),
    "D4": ("json_orientation_trap", "error"),
    "D5": ("source_attrs_vs_file", "error"),
    "D6": ("input_image_ratio", "advisory"),
    "D7": ("json_ratio_mismatch", "error"),
    "D8": ("json_asset_missing", "advisory"),
    "D9": ("asset_undecodable", "advisory"),
    "D10": ("json_dims_absent", "advisory"),
    "D11": ("invalid_attr_value", "advisory"),
}

# ---------------------------------------------------------------- numbers

NUM_RE = re.compile(r"\d+(?:\.\d+)?")


def num(raw: object) -> Optional[float]:
    """Positive finite UNITLESS pixel number, else None.

    ``px``/``%`` suffixes are REJECTED on purpose: the attribute contract is
    intrinsic pixels; a unit-suffixed promise is malformed (D11), not a hint.
    """
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        v = float(raw)
    else:
        s = str(raw).strip()
        if not NUM_RE.fullmatch(s):
            return None
        v = float(s)
    if not math.isfinite(v) or v <= 0:
        return None
    return v


def ratio(w: Optional[float], h: Optional[float]) -> Optional[float]:
    if not w or not h:
        return None
    return w / h


def drift_pct(a: Optional[float], b: Optional[float]) -> Optional[float]:
    if a is None or b is None or not b:
        return None
    return 100.0 * abs(1.0 - a / b)


def _fmt(r: Optional[float]) -> str:
    return "n/a" if r is None else "%.4f" % r


# ---------------------------------------------------------------- EXIF


def _tiff_orientation(tiff: bytes) -> Optional[int]:
    """Orientation tag (0x0112) from a raw TIFF block (EXIF payload)."""
    if len(tiff) < 8:
        return None
    bo = tiff[:2]
    if bo == b"II":
        end = "<"
    elif bo == b"MM":
        end = ">"
    else:
        return None
    try:
        if struct.unpack(end + "H", tiff[2:4])[0] != 42:
            return None
        ifd = struct.unpack(end + "I", tiff[4:8])[0]
        if ifd + 2 > len(tiff):
            return None
        count = struct.unpack(end + "H", tiff[ifd:ifd + 2])[0]
        for i in range(count):
            off = ifd + 2 + i * 12
            if off + 12 > len(tiff):
                return None
            tag = struct.unpack(end + "H", tiff[off:off + 2])[0]
            if tag != 0x0112:
                continue
            typ = struct.unpack(end + "H", tiff[off + 2:off + 4])[0]
            if typ == 3:
                val = struct.unpack(end + "H", tiff[off + 8:off + 10])[0]
            elif typ == 4:
                val = struct.unpack(end + "I", tiff[off + 8:off + 12])[0]
            else:
                return None
            return val if 1 <= val <= 8 else None
    except (struct.error, IndexError):
        return None
    return None


def exif_orientation(path: Path) -> Optional[int]:
    """EXIF Orientation for JPEG (APP1), PNG (eXIf), WebP (EXIF/MP2F)."""
    try:
        blob = path.read_bytes()
    except OSError:
        return None
    if not blob:
        return None
    if blob[:2] == b"\xff\xd8":
        i, n = 2, len(blob)
        while i + 4 <= n:
            if blob[i] != 0xFF:
                i += 1
                continue
            marker = blob[i + 1]
            if marker in (0x01,) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            if marker == 0xDA:
                return None
            seglen = struct.unpack(">H", blob[i + 2:i + 4])[0]
            if marker == 0xE1 and blob[i + 4:i + 10] == b"Exif\x00\x00":
                return _tiff_orientation(blob[i + 10:i + 2 + seglen])
            if seglen < 2:
                return None
            i += 2 + seglen
        return None
    if blob[:8] == b"\x89PNG\r\n\x1a\n":
        j = 8
        while j + 8 <= len(blob):
            ln = struct.unpack(">I", blob[j:j + 4])[0]
            typ = blob[j + 4:j + 8]
            if typ == b"eXIf":
                return _tiff_orientation(blob[j + 8:j + 8 + ln])
            if typ == b"IDAT":
                return None
            j += 12 + ln
        return None
    if blob[:4] == b"RIFF" and blob[8:12] == b"WEBP":
        j = 12
        while j + 8 <= len(blob):
            cid = blob[j:j + 4]
            sz = struct.unpack("<I", blob[j + 4:j + 8])[0]
            if cid in (b"EXIF", b"MP2F"):
                payload = blob[j + 8:j + 8 + sz]
                if cid == b"MP2F":
                    payload = payload[4:] if len(payload) > 4 else payload
                got = _tiff_orientation(payload)
                if got is not None:
                    return got
            j += 8 + sz + (sz & 1)
        return None
    return None


# ---------------------------------------------------------------- sizing

SizeCache = Dict[str, Tuple[Optional[Tuple[float, float]], Optional[int]]]


def corrected_size(path: Path) -> Tuple[Optional[Tuple[float, float]], Optional[int]]:
    """((painted_w, painted_h) or None, raw EXIF orientation or None)."""
    size = intrinsic_size_ext(path)
    if size is None:
        return None, None
    ori = exif_orientation(path) if path.suffix.lower() in ORIENT_EXTS else None
    if ori in TRANSPOSE:
        size = (size[1], size[0])
    return size, ori


def corrected_size_cached(path: Path, cache: SizeCache) -> Tuple[Optional[Tuple[float, float]], Optional[int]]:
    """Memoised corrected_size — the ORIENTATION survives the cache, so the
    second reference to one asset can still fire D2."""
    key = str(path)
    if key not in cache:
        cache[key] = corrected_size(path)
    return cache[key]


# ---------------------------------------------------------------- refs


def is_local(url: str) -> bool:
    u = url.strip().lower()
    return bool(u) and not u.startswith(("data:", "http:", "https:", "//",
                                         "blob:", "#", "mailto:"))


def strip_url(url: str) -> str:
    return url.strip().split("#", 1)[0].split("?", 1)[0]


def resolve(url: str, base: Path, roots: Iterable[Path]) -> Optional[Path]:
    rel = strip_url(url)
    if not rel:
        return None
    cands = [r / rel.lstrip("/") for r in roots] if rel.startswith("/") else \
            [base / rel] + [r / rel for r in roots]
    for c in cands:
        try:
            if c.is_file():
                return c
        except OSError:
            continue
    return None


def case_only(url: str, base: Path, roots: Iterable[Path]) -> Optional[Path]:
    """Path exists ONLY under different case -> loud unresolved (dev-laptop
    fs is case-insensitive, Linux CI is not)."""
    rel = strip_url(url)
    if not rel or rel.startswith("/"):
        return None
    for start in [base] + list(roots):
        cur, exact, mismatch = start, True, None
        ok = True
        for part in Path(rel).parts:
            try:
                entries = {p.name: p for p in cur.iterdir()} if cur.is_dir() else {}
            except OSError:
                ok = False
                break
            if part in entries:
                cur = entries[part]
                continue
            hit = [v for k, v in entries.items() if k.lower() == part.lower()]
            if hit and mismatch is None:
                mismatch, exact, cur = hit[0], False, hit[0]
                continue
            ok = False
            break
        if ok and not exact and mismatch is not None and mismatch.is_file():
            return mismatch
    return None


# ---------------------------------------------------------------- HTML


class MediaParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.records: List[Dict[str, object]] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag in SKIP_TAGS:
            self._skip += 1
            return
        if self._skip or tag not in MEDIA_TAGS:
            return
        a: Dict[str, Optional[str]] = {}
        for k, v in attrs:
            key = k.lower()
            if key not in a:  # HTML: first occurrence wins
                a[key] = v.strip() if isinstance(v, str) else v
        self.records.append({"tag": tag, "attrs": a, "line": self.getpos()[0]})

    def handle_endtag(self, tag: str) -> None:
        if tag in SKIP_TAGS and self._skip:
            self._skip -= 1


# ---------------------------------------------------------------- elements


def _img_asset(a: Dict[str, Optional[str]], key: str) -> Optional[str]:
    v = a.get(key)
    if isinstance(v, str) and v and is_local(v) and \
            Path(strip_url(v)).suffix.lower() in ASSET_EXTS:
        return v
    return None


def audit_element(rec: Dict[str, object], page: Path, rel_page: str,
                  roots: List[Path], cache: SizeCache, tol: float
                  ) -> Tuple[List[Dict[str, object]], int]:
    out: List[Dict[str, object]] = []
    tag = str(rec["tag"])
    a: Dict[str, Optional[str]] = dict(rec["attrs"])  # type: ignore[arg-type]
    line = int(rec["line"])
    claims = 0

    def add(law: str, detail: str, **kw: object) -> None:
        name, sev = LAWS[law]
        f: Dict[str, object] = {"law": law, "name": name, "severity": sev,
                                "where": "%s:%d" % (rel_page, line),
                                "page": rel_page, "line": line, "tag": tag,
                                "detail": detail}
        f.update(kw)
        out.append(f)

    def size_for(url: str) -> Tuple[Optional[Path], Optional[Tuple[float, float]], Optional[int]]:
        asset = resolve(url, page.parent, roots)
        if asset is None:
            co = case_only(url, page.parent, roots)
            if co is not None:
                add("D9", "asset resolves only under different case (%s) -> "
                    "unjudgeable on case-sensitive CI: %s" % (co.name, url), src=url)
            else:
                add("D9", "local asset absent on disk -> aspect claim unjudgeable: %s" % url, src=url)
            return None, None, None
        eff, ori = corrected_size_cached(asset, cache)
        if eff is None:
            add("D9", "asset header undecodable: %s" % url, src=url)
        return asset, eff, ori

    dw, dh = num(a.get("width")), num(a.get("height"))
    for key in ("width", "height"):
        raw = a.get(key)
        if raw is not None and num(raw) is None:
            add("D11", "malformed %s promise %r: no aspect is derivable" % (key, raw))
    if dw and dh:
        claims = 1
        d_ratio = ratio(dw, dh)

        if tag == "img":
            src = _img_asset(a, "src")
            if src:
                _, eff, ori = size_for(src)
                if eff:
                    i_ratio = ratio(eff[0], eff[1])
                    dp = drift_pct(d_ratio, i_ratio)
                    if dp is not None and dp > tol * 100.0:
                        raw_dp = drift_pct(d_ratio, ratio(eff[1], eff[0])) if ori in TRANSPOSE else None
                        if raw_dp is not None and raw_dp <= tol * 100.0:
                            add("D2", "declared %s matches STORED pixels; EXIF "
                                "Orientation=%d transposes the painted asset to %s"
                                % (_fmt(d_ratio), ori, _fmt(i_ratio)),
                                src=src, exif_orientation=ori,
                                declared_ratio=round(d_ratio, 6),
                                painted_ratio=round(i_ratio, 6))
                        else:
                            add("D1", "declared %s vs painted %s: drift %.1f%% -> "
                                "UA default fills (stretches) the box"
                                % (_fmt(d_ratio), _fmt(i_ratio), dp),
                                src=src, drift_pct=round(dp, 2),
                                exif_orientation=ori,
                                declared_ratio=round(d_ratio, 6),
                                painted_ratio=round(i_ratio, 6))

        elif tag == "input":
            if isinstance(a.get("type"), str) and a["type"].lower() == "image":
                src = _img_asset(a, "src")
                if src:
                    _, eff, ori = size_for(src)
                    if eff:
                        dp = drift_pct(d_ratio, ratio(eff[0], eff[1]))
                        if dp is not None and dp > tol * 100.0:
                            add("D6", "input[type=image] declared %s vs painted %s: "
                                "drift %.1f%%" % (_fmt(d_ratio), _fmt(ratio(eff[0], eff[1])), dp),
                                src=src, drift_pct=round(dp, 2))

        elif tag == "video":
            poster = _img_asset(a, "poster")
            if poster:
                _, peff, pori = size_for(poster)
                if peff:
                    pr = ratio(peff[0], peff[1])
                    pd = drift_pct(d_ratio, pr)
                    if pd is not None and pd > tol * 100.0:
                        add("D3", "video box %s vs poster %s: drift %.1f%% -> "
                            "player squashes/letterboxes the first frame"
                            % (_fmt(d_ratio), _fmt(pr), pd),
                            poster=poster, drift_pct=round(pd, 2),
                            exif_orientation=pori,
                            declared_ratio=round(d_ratio, 6), poster_ratio=round(pr or 0, 6))

        elif tag == "source":
            src = _img_asset(a, "src")
            if src:
                _, eff, ori = size_for(src)
                if eff:
                    dp = drift_pct(d_ratio, ratio(eff[0], eff[1]))
                    if dp is not None and dp > tol * 100.0:
                        add("D5", "source declared %s vs asset %s: drift %.1f%%"
                            % (_fmt(d_ratio), _fmt(ratio(eff[0], eff[1])), dp),
                            src=src, drift_pct=round(dp, 2))
    return out, claims



# ---------------------------------------------------------------- JSON


def walk_records(node: object, path: str = "$") -> Iterable[Tuple[str, Dict[str, object]]]:
    if isinstance(node, dict):
        for k in sorted(node):
            yield from walk_records(node[k], "%s/%s" % (path, k))
        for key in FILE_KEYS:
            v = node.get(key)
            if isinstance(v, str) and v and Path(strip_url(v)).suffix.lower() in ASSET_EXTS:
                yield path, {"ref_key": key, "ref": v, "node": node}
                return
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk_records(v, "%s[%d]" % (path, i))


def _json_line(fp: Path, needle: str) -> int:
    try:
        for i, line in enumerate(fp.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if needle in line:
                return i
    except OSError:
        pass
    return 1


def audit_json_records(fp: Path, roots: List[Path], rel_json: str,
                       cache: SizeCache, tol: float
                       ) -> Tuple[List[Dict[str, object]], int, int]:
    out: List[Dict[str, object]] = []

    def add(law: str, ptr: str, detail: str, line: int, **kw: object) -> None:
        name, sev = LAWS[law]
        f: Dict[str, object] = {"law": law, "name": name, "severity": sev,
                                "where": "%s:%d %s" % (rel_json, line, ptr),
                                "json": rel_json, "pointer": ptr, "line": line,
                                "detail": detail}
        f.update(kw)
        out.append(f)

    try:
        data = json.loads(fp.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError) as exc:
        add("D9", "$", "unreadable JSON fixture (%s)" % type(exc).__name__, 1)
        return out, 0, 0

    claims = records = 0
    for ptr, rec in sorted(walk_records(data), key=lambda kv: kv[0]):
        records += 1
        node = rec.get("node")
        node = node if isinstance(node, dict) else {}
        ref = str(rec["ref"])
        line = _json_line(fp, ref)
        raw_w = next((node[k] for k in WIDTH_KEYS if k in node), None)
        raw_h = next((node[k] for k in HEIGHT_KEYS if k in node), None)
        dw, dh = num(raw_w), num(raw_h)
        present = any(k in node for k in WIDTH_KEYS) or any(k in node for k in HEIGHT_KEYS)
        if present and not (dw and dh):
            add("D11", ptr, "malformed dimension claim (width=%r height=%r)"
                % (raw_w, raw_h), line, ref=ref)
            continue
        if dw and dh:
            claims += 1
        if not is_local(ref):
            continue
        asset = resolve(ref, fp.parent, roots)
        if asset is None:
            co = case_only(ref, fp.parent, roots)
            if co is not None:
                add("D8", ptr, "record resolves only under different case (%s): %s"
                    % (co.name, ref), line, ref=ref)
            else:
                add("D8", ptr, "record names a missing local asset: %s" % ref, line, ref=ref)
            continue
        eff, ori = corrected_size_cached(asset, cache)
        if eff is None:
            add("D9", ptr, "asset header undecodable: %s" % ref, line, ref=ref)
            continue
        i_ratio = ratio(eff[0], eff[1])
        if not (dw and dh):
            add("D10", ptr, "record names %s with no usable width/height pair -> "
                "renderer cannot reserve space (CLS)" % ref, line, ref=ref,
                painted_ratio=round(i_ratio or 0, 6))
            continue
        d_ratio = ratio(dw, dh)
        dp = drift_pct(d_ratio, i_ratio)
        if dp is not None and dp > tol * 100.0:
            raw_dp = drift_pct(d_ratio, ratio(eff[1], eff[0])) if ori in TRANSPOSE else None
            if raw_dp is not None and raw_dp <= tol * 100.0:
                add("D4", ptr, "claim %s matches STORED pixels; EXIF Orientation=%d "
                    "transposes the painted asset to %s"
                    % (_fmt(d_ratio), ori, _fmt(i_ratio)), line,
                    exif_orientation=ori, ref=ref,
                    declared_ratio=round(d_ratio, 6), painted_ratio=round(i_ratio or 0, 6))
            else:
                add("D7", ptr, "record claims %s, file paints %s: drift %.1f%%"
                    % (_fmt(d_ratio), _fmt(i_ratio), dp), line, ref=ref,
                    drift_pct=round(dp, 2), exif_orientation=ori,
                    declared_ratio=round(d_ratio, 6), painted_ratio=round(i_ratio or 0, 6))
    return out, claims, records


# ---------------------------------------------------------------- scan


def _boundary(text: str, origin: str) -> Optional[str]:
    if LAN_RE.search(text):
        return "private-LAN literal in %s" % origin
    if BANNED_RE.search(text):
        return "banned explicit vocabulary in %s" % origin
    return None


def _rel(p: Path, roots: List[Path]) -> str:
    for r in roots:
        try:
            return str(p.relative_to(r))
        except ValueError:
            continue
    return str(p)


def audit(roots: List[Path], json_files: List[Path], tol: float,
          max_pages: int = 4000) -> Tuple[Dict[str, object], List[Dict[str, object]]]:
    findings: List[Dict[str, object]] = []
    cache: SizeCache = {}
    pages: List[Path] = []
    for r in roots:
        pages.extend(r.glob("**/*.html"))
    seen_pages = sorted(set(pages), key=str)[:max_pages]
    by_tag: Dict[str, int] = {}
    claims_html = claims_json = records_json = 0
    assets: Dict[str, int] = {}
    orientations: Dict[int, int] = {}

    for page in seen_pages:
        try:
            text = page.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        b = _boundary(text, "page text %s" % page)
        if b:
            raise BoundaryError(b)
        rel = _rel(page, roots)
        mp = MediaParser()
        try:
            mp.feed(text)
            mp.close()
        except Exception:
            findings.append({"law": "D9", "name": LAWS["D9"][0], "severity": LAWS["D9"][1],
                             "where": "%s:1" % rel, "page": rel, "line": 1,
                             "tag": "page", "detail": "unparseable HTML fixture"})
            continue
        for rec in mp.records:
            by_tag[str(rec["tag"])] = by_tag.get(str(rec["tag"]), 0) + 1
            a: Dict[str, Optional[str]] = dict(rec["attrs"])  # type: ignore[arg-type]
            for key in ("src", "poster"):
                v = _img_asset(a, key)
                if v:
                    assets[strip_url(v)] = assets.get(strip_url(v), 0) + 1
                    asset = resolve(v, page.parent, roots)
                    if asset is not None and asset.suffix.lower() in ORIENT_EXTS:
                        o = exif_orientation(asset)
                        if o:
                            orientations[o] = orientations.get(o, 0) + 1
            f, claims = audit_element(rec, page, rel, roots, cache, tol)
            claims_html += claims
            findings.extend(f)

    for fp in sorted(set(json_files), key=str):
        try:
            b = _boundary(fp.read_text(encoding="utf-8", errors="replace"),
                          "json text %s" % fp)
        except OSError:
            b = None
        if b:
            raise BoundaryError(b)
        rel = _rel(fp, roots)
        f, claims, recs = audit_json_records(fp, roots, rel, cache, tol)
        claims_json += claims
        records_json += recs
        findings.extend(f)

    order = {k: i for i, k in enumerate(LAWS)}
    findings.sort(key=lambda f: (order.get(str(f["law"]), 99), str(f["where"])))
    counts: Dict[str, int] = {}
    err = adv = 0
    for f in findings:
        counts[str(f["law"])] = counts.get(str(f["law"]), 0) + 1
        if f["severity"] == "error":
            err += 1
        else:
            adv += 1
    census = {
        "pages": len(seen_pages),
        "json_files": len(set(map(str, json_files))),
        "elements": sum(by_tag.values()),
        "elements_by_tag": by_tag,
        "assets_referenced": len(assets),
        "assets_decoded": sum(1 for v in cache.values() if v[0] is not None),
        "assets_undecodable_or_missing": sum(1 for v in cache.values() if v[0] is None),
        "claims_html": claims_html,
        "claims_json": claims_json,
        "records_json": records_json,
        "exif_orientation_histogram": {str(k): v for k, v in sorted(orientations.items())},
        "findings_by_law": counts,
        "errors": err,
        "advisories": adv,
    }
    return census, findings


class BoundaryError(Exception):
    pass


# ---------------------------------------------------------------- output


def to_markdown(census: Dict[str, object], findings: List[Dict[str, object]]) -> str:
    lines = ["# Image aspect guard (W363)", ""]
    lines.append("- pages %s · json %s · elements %s · claims html %s json %s" % (
        census["pages"], census["json_files"], census["elements"],
        census["claims_html"], census["claims_json"]))
    lines.append("- assets: %s referenced, %s decoded, %s missing/undecodable" % (
        census["assets_referenced"], census["assets_decoded"],
        census["assets_undecodable_or_missing"]))
    lines.append("- errors %s · advisories %s" % (census["errors"], census["advisories"]))
    lines.append("")
    for f in findings:
        lines.append("- **%s %s** %s — %s" % (f["law"], f["severity"], f["where"], f["detail"]))
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="declared-aspect vs orientation-corrected pixels for HTML "
                    "media elements and JSON gallery fixtures (offline stdlib)")
    ap.add_argument("--root", action="append", default=[],
                    help="directory to scan for HTML pages (repeatable)")
    ap.add_argument("--json-file", action="append", default=[],
                    help="explicit gallery/manifest JSON file (repeatable)")
    ap.add_argument("--json-glob", default=None,
                    help="glob under each --root for additional JSON fixtures")
    ap.add_argument("--aspect-tolerance", type=float, default=0.02)
    ap.add_argument("--max-pages", type=int, default=4000)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--fail-on", choices=("error", "any"), default="error")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--version", action="version", version=SCHEMA)
    args = ap.parse_args(argv)

    if args.aspect_tolerance <= 0 or args.aspect_tolerance > 1:
        sys.stderr.write("INPUT: --aspect-tolerance must be in (0,1]\n")
        return 2
    if args.max_pages < 1:
        sys.stderr.write("INPUT: --max-pages must be >= 1\n")
        return 2

    try:
        for arg in list(args.root) + list(args.json_file) + \
                ([args.json_glob] if args.json_glob else []) + \
                [args.json_out or "", args.md_out or ""]:
            b = _boundary(str(arg), "argument")
            if b:
                sys.stderr.write("BOUNDARY: %s\n" % b)
                return 3

        roots: List[Path] = []
        for raw in args.root:
            p = Path(raw).expanduser()
            if any(tok in str(p) for tok in PROTECTED):
                sys.stderr.write("BOUNDARY: protected path %s\n" % p)
                return 3
            if not p.is_dir():
                sys.stderr.write("INPUT: --root not a directory: %s\n" % p)
                return 2
            roots.append(p)
        if not roots:
            sys.stderr.write("INPUT: at least one --root is required\n")
            return 2

        json_files: List[Path] = []
        for raw in args.json_file:
            p = Path(raw).expanduser()
            if any(tok in str(p) for tok in PROTECTED):
                sys.stderr.write("BOUNDARY: protected path %s\n" % p)
                return 3
            if not p.is_file():
                sys.stderr.write("INPUT: --json-file not a file: %s\n" % p)
                return 2
            json_files.append(p)
        if args.json_glob:
            for r in roots:
                json_files.extend(r.glob(args.json_glob))
        json_files = sorted(set(json_files), key=str)

        has_html = any(bool(list(r.glob("**/*.html"))) for r in roots)
        if not has_html and not json_files:
            sys.stderr.write("INPUT: vacuous run (no HTML pages, no JSON fixtures)\n")
            return 2

        census, findings = audit(roots, json_files, args.aspect_tolerance,
                                 max_pages=args.max_pages)
        if int(census["elements"]) == 0 and int(census["records_json"]) == 0:
            sys.stderr.write("INPUT: vacuous run (fixtures held zero media elements "
                             "and zero image records)\n")
            return 2
    except BoundaryError as exc:
        sys.stderr.write("BOUNDARY: %s\n" % exc)
        return 3

    payload = {"schema": SCHEMA, "census": census,
               "totals": {"errors": census["errors"],
                          "advisories": census["advisories"],
                          "findings": len(findings)},
               "findings": findings,
               "laws": {k: {"name": v[0], "severity": v[1]} for k, v in LAWS.items()}}
    blob = json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=False)
    if args.json_out:
        Path(args.json_out).write_text(blob + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(to_markdown(census, findings), encoding="utf-8")
    if not args.quiet:
        print(blob)

    err = int(census["errors"]) > 0
    adv = int(census["advisories"]) > 0 and args.strict_advisories
    if args.fail_on == "any":
        return 1 if (err or adv or findings) else 0
    return 1 if (err or adv) else 0

if __name__ == "__main__":
    raise SystemExit(main())
