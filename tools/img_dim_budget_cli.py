#!/usr/bin/env python3
"""img_dim_budget_cli.py — absolute image dimension ceilings, oversized-PNG
detection, and WebP/AVIF alternate existence for a static image manifest.

WHY THIS AXIS (collision map, read before designing a law)
---------------------------------------------------------
Nine shipped siblings touch images. None owns these three questions:

* ``gallery_thumb_audit_cli.py`` (W515) caps probed width at
  ``display_width * pixel_ratio`` — a RELATIVE ceiling tied to a declared CSS
  slot. A 4000x3000 photo with no ``display_width`` (or a legitimate 2400px
  hero slot) passes. It has no absolute dimension ceiling.
* ``img_grid_chk.py`` (W514) E10 is a MINIMUM width; E7 is one uniform byte
  budget with no format awareness.
* ``og_image_budget.py`` (W353) / ``video_poster_budget.py`` (W347) pin exact
  dims for one card/poster type and read manifest fields only.
* ``asset_weight_budget.py`` budgets declared bytes per breakpoint and is
  format-blind: its ``variants`` are breakpoint-keyed, never format-keyed.
* ``check_site_size_budget.py`` excludes images entirely (text families).
* ``case_study_asset_audit.py`` gives PNG the same 350 KiB cap as JPG/WebP.
* ``gallery_thumb_audit_cli`` A1 *advises* webp/avif for a PNG/GIF thumb over
  50 KB — an advisory, never an existence check.
* No tool anywhere checks that a ``.webp``/``.avif`` sibling or declared
  alternate EXISTS, is a real file, decodes as the format its extension
  claims, matches the source dimensions, or is actually smaller.

This tool owns the DECISION for those three: absolute pixel ceilings, a
format-aware byte law (PNG/GIF are lossless and cost 3x their WebP), and
usable-alternate existence with a role exemption so open-graph cards — which
serve one fixed preview URL rather than negotiating a modern format — are not
flagged for lacking a WebP. D12 still judges an og card's FORMAT, and D13 its
bytes, so the exemption never hides a real defect.

MANIFEST SHAPE (``l3-portfolio/img-dim-budget/v1``)
---------------------------------------------------
::

    {"audit": {"max_width": 2400, "max_height": 2400, "max_pixels": 5760000,
               "max_bytes": 400000, "png_max_bytes": 150000,
               "alternate_min_bytes": 51200,
               "exempt_roles": ["og", "icon"], "formats": "png,jpeg,..."},
     "images": [
       {"id": "hero", "src": "media/hero.png", "role": "content",
        "width": 1600, "height": 900, "bytes": 90312,
        "alternates": ["media/hero.webp"]}      # optional, else sibling probe
     ]}

Accepted containers: an object with ``audit{}`` + ``images`` (aliases
``assets`` / ``entries`` / ``items`` / ``files`` / ``records``), a top-level
array, or a JSONL stream (``#`` comments, blank lines; an ``{"audit": ...}``
line merges config). ``role`` defaults to a path heuristic (see ``infer_role``).

LAWS (finding => exit 1)
------------------------
  D1  manifest shape: one of the containers above; audit values numeric and
      positive; ``exempt_roles`` a list of strings.
  D2  each image needs a non-empty string ``id`` and ``src``; ids are unique;
      ``src`` is relative (no absolute path, no ``..`` escape).
  D3  the file resolves under ``--root`` to a readable file.
  D4  the header decodes to pixel dimensions for a supported format
      (png/gif/jpeg/webp/avif/heif, or the ``--formats`` allowlist).
  D5  declared ``width``/``height`` (when present) must EQUAL the probed header.
  D6  declared ``bytes`` (when present) must EQUAL the actual file size.
  D7  dimension ceiling: probed width > ``max_width``, height > ``max_height``,
      or width*height > ``max_pixels``. Absolute — independent of any slot.
  D8  oversized legacy raster: a png/gif over ``png_max_bytes``. PNG is
      lossless; web.dev reports 25-35% JPEG and ~80% PNG savings on WebP
      conversion, so a large PNG is the classic byte sink.
  D9  missing usable alternate: a legacy raster (png/jpeg/gif) at or over
      ``alternate_min_bytes`` whose role is not exempt has NO usable modern
      alternate. Candidates are declared ``alternates`` plus same-stem
      ``.webp``/``.avif`` siblings on disk. An alternate is USABLE only when it
      passes D10 and D11.
  D10 alternate invalid: a declared alternate does not resolve, does not
      decode, or decodes as a format its extension does not claim.
  D11 alternate unusable: an alternate's pixel dims differ from the source, or
      its bytes are not strictly smaller. A WebP larger than its PNG is worse
      than no alternate at all.
  D12 role format: an ``og`` image must not be avif/heif. Measured across 13
      platforms (2026-11): AVIF ``og:image`` is REJECTED by Mastodon, BlueSky,
      WhatsApp, LinkedIn, Signal, Telegram and Slack — 7 of 13 — so an AVIF
      card silently loses its preview on most of the fediverse and every
      messenger. PNG is the only format with no rejection anywhere; WebP is
      accepted by all 13.
  D13 byte ceiling: any image over ``max_bytes``.

ADVISORIES (exit 0 unless ``--strict-advisories``)
--------------------------------------------------
  A5  ``og`` image in a format other than PNG. PNG is the only format no
      tested platform rejects, so a WebP card is supported today but has no
      second source of truth; JPEG failed to render in the tester's Discord
      channels (contested in the comments). Never a finding — D12 owns the
      formats with measured multi-platform rejection.
  A1  within 90% of ``max_bytes`` or (legacy) of ``png_max_bytes``.
  A2  no declared ``width``/``height``/``bytes``: D5/D6 cannot be judged, so
      the manifest is not a verifiable claim.
  A3  bytes-per-pixel over ``--bpp`` (default 3.0) on a lossless raster: the
      usual signature of an unoptimised PNG.
  A4  alternates declared on an exempt-role image: never served, dead weight.

CLI CONTRACT (shared with the ``tools/`` CLI family)
----------------------------------------------------
  img_dim_budget_cli.py MANIFEST [opts]  ->  0 clean / 1 findings / 2 input
  ``-`` reads the manifest from stdin; ``--root`` defaults to the manifest's
  directory; ``--json`` (exclusive of ``--markdown``) / ``--markdown`` /
  default text; ``--out PATH``; ``--check`` re-probes disk with an INDEPENDENT
  dimension parser and re-derives every verdict — a published report that
  disagrees with the bytes on disk exits 2; ``--baseline FILE`` gates only on
  findings absent from a prior ``--json`` report; ``--demo-fixture DIR`` writes
  a runnable passing fixture; ``--version`` prints the schema banner. Pure
  stdlib, no network, no clock; tests are offline and ``tmp_path``-only.

INDEPENDENCE NOTE (W519 lesson): ``--check`` swaps the MEASUREMENT layer — an
independent header parser written here, sharing no code with the imported
``img_grid_chk`` probes — and then applies the SAME law function. Re-deriving
the laws through a second implementation is how the W519 tick tool shipped a
verdict that disagreed with its own primary; independence belongs at the bytes.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import zlib
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import img_grid_chk as G  # noqa: E402  (sibling module: header probes + guards)

SCHEMA = "l3-portfolio/img-dim-budget/v1"
VERSION = "1.0.0"

DEFAULT_MAX_WIDTH = 2400
DEFAULT_MAX_HEIGHT = 2400
DEFAULT_MAX_PIXELS = 2400 * 2400
DEFAULT_MAX_BYTES = 400_000
DEFAULT_PNG_MAX_BYTES = 150_000
DEFAULT_ALTERNATE_MIN_BYTES = 51_200
DEFAULT_BPP = 3.0
NEAR_PCT = 0.90

LOSSLESS = ("png", "gif")
LEGACY = ("png", "jpeg", "gif")
MODERN = ("webp", "avif")
OG_REJECTED = ("avif", "heif")
OG_SAFE = ("png",)
DEFAULT_EXEMPT_ROLES = ("og", "icon")

IMAGE_KEYS = ("images", "assets", "entries", "items", "files", "records")
SRC_KEYS = ("src", "file", "path", "image")
ID_KEYS = ("id", "name", "key")
ALT_KEYS = ("alternates", "variants", "modern", "sources")
EXT_FORMAT = {".png": "png", ".gif": "gif", ".jpg": "jpeg", ".jpeg": "jpeg",
              ".webp": "webp", ".avif": "avif", ".heic": "heif",
              ".heif": "heif"}

PROTECTED_ROOTS = ("ZWork", "Probate")


class InputError(Exception):
    """Manifest/IO contract violation -> exit 2."""


# --------------------------------------------------------------------------
# independent header parser (measurement layer for --check; shares no code
# with the img_grid_chk probes used by the primary path)
# --------------------------------------------------------------------------


def _ind_png(b: bytes):
    if len(b) < 8 or b[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    i = 8
    while i + 8 <= len(b):
        ln = int.from_bytes(b[i:i + 4], "big")
        typ = b[i + 4:i + 8]
        if typ == b"IHDR" and i + 16 <= len(b):
            w = int.from_bytes(b[i + 8:i + 12], "big")
            h = int.from_bytes(b[i + 12:i + 16], "big")
            return (w, h, "png")
        i += 12 + ln
    return None


def _ind_gif(b: bytes):
    if len(b) < 10 or b[:3] != b"GIF":
        return None
    w = int.from_bytes(b[6:8], "little")
    h = int.from_bytes(b[8:10], "little")
    return (w, h, "gif")


def _ind_jpeg(b: bytes):
    if len(b) < 4 or b[0] != 0xFF or b[1] != 0xD8:
        return None
    i = 2
    n = len(b)
    while i + 4 <= n:
        if b[i] != 0xFF:
            i += 1
            continue
        marker = b[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        if marker == 0xD9:
            return None
        seg = int.from_bytes(b[i + 2:i + 4], "big")
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            if i + 9 <= n:
                h = int.from_bytes(b[i + 5:i + 7], "big")
                w = int.from_bytes(b[i + 7:i + 9], "big")
                return (w, h, "jpeg")
            return None
        i += 2 + seg
    return None


def _ind_webp(b: bytes):
    if len(b) < 30 or b[:4] != b"RIFF" or b[8:12] != b"WEBP":
        return None
    fourcc = b[12:16]
    if fourcc == b"VP8X":
        w = int.from_bytes(b[24:27], "little") + 1
        h = int.from_bytes(b[27:30], "little") + 1
        return (w, h, "webp")
    if fourcc == b"VP8L":
        bits = int.from_bytes(b[21:25], "little")
        return ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1, "webp")
    if fourcc == b"VP8 ":
        j = b.find(b"\x9d\x01\x2a", 16, 40)
        if j < 0 or j + 7 > len(b):
            return None
        w = int.from_bytes(b[j + 3:j + 5], "little") & 0x3FFF
        h = int.from_bytes(b[j + 5:j + 7], "little") & 0x3FFF
        return (w, h, "webp")
    return None


def _ind_avif(b: bytes):
    """Scan for the ``ispe`` property fourcc (a different method from
    img_grid_chk's top-level box walk).

    ``ispe`` is a FullBox: size(4) ``ispe``(4) version+flags(4) width(4)
    height(4). Width therefore starts 8 bytes past the fourcc, not 4. The
    box-size prefix is validated so a stray ``ispe`` byte run inside a
    payload is not mistaken for the property.
    """
    if len(b) < 12 or b[4:8] != b"ftyp":
        return None
    brand = b[8:12]
    if brand not in (b"avif", b"avis", b"heic", b"heix", b"hevc", b"mif1"):
        return None
    fmt = "avif" if brand in (b"avif", b"avis") else "heif"
    k = b.find(b"ispe")
    while k >= 4 and k + 16 <= len(b):
        size = int.from_bytes(b[k - 4:k], "big")
        if 20 <= size <= len(b) - (k - 4):
            w = int.from_bytes(b[k + 8:k + 12], "big")
            h = int.from_bytes(b[k + 12:k + 16], "big")
            if w > 0 and h > 0:
                return (w, h, fmt)
        k = b.find(b"ispe", k + 1)
    return None


def independent_dims(b: bytes):
    """(width, height, format) from header bytes, or None."""
    for probe in (_ind_png, _ind_gif, _ind_jpeg, _ind_webp, _ind_avif):
        d = probe(b)
        if d is not None:
            return d
    return None


def independent_read(path: Path):
    """Read a header and parse it with the independent parser."""
    try:
        head = path.open("rb").read(65536)
    except OSError:
        return None
    return independent_dims(head)


# --------------------------------------------------------------------------
# manifest loading
# --------------------------------------------------------------------------


def _first(obj, keys):
    for k in keys:
        if k in obj:
            return obj[k]
    return None


def infer_role(src: str) -> str:
    """Path heuristic for an undeclared ``role``.

    ``og`` is the one role that must never be guessed wrong: an open-graph
    card in a modern format silently loses its social preview.
    """
    s = src.replace("\\", "/").lower()
    base = s.rsplit("/", 1)[-1]
    stem = base.rsplit(".", 1)[0]
    if "/og/" in s or stem.startswith("og-") or stem.startswith("og_") \
            or stem.endswith("-og") or stem.endswith("_og") \
            or "og-image" in stem or "og_image" in stem:
        return "og"
    if "poster" in stem:
        return "poster"
    if "favicon" in stem or "apple-touch-icon" in stem or stem.startswith("icon"):
        return "icon"
    return "content"


def _num(cfg, key, default):
    if key not in cfg or cfg[key] is None:
        return default
    v = cfg[key]
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise InputError(f"audit.{key} must be a number, got {type(v).__name__}")
    if v <= 0:
        raise InputError(f"audit.{key} must be positive, got {v}")
    return v


def _parse_doc(text: str):
    """Return (audit_dict, image_list, source_label)."""
    stripped = text.strip()
    if not stripped:
        raise InputError("empty manifest")
    audit: dict = {}
    images = None
    try:
        doc = json.loads(stripped)
    except json.JSONDecodeError:
        doc = None
    if doc is None:
        # JSONL stream: '#' comments and blank lines; {"audit": ...} merges
        rows = []
        for n, raw in enumerate(stripped.splitlines(), 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise InputError(f"line {n}: bad JSON ({exc.msg})") from None
            if not isinstance(obj, dict):
                raise InputError(f"line {n}: expected an object")
            if set(obj) == {"audit"}:
                if not isinstance(obj["audit"], dict):
                    raise InputError(f"line {n}: audit must be an object")
                audit.update(obj["audit"])
                continue
            rows.append(obj)
        if not rows:
            raise InputError("no image records in manifest")
        return audit, rows, "jsonl"
    if isinstance(doc, list):
        images = doc
    elif isinstance(doc, dict):
        if isinstance(doc.get("audit"), dict):
            audit.update(doc["audit"])
        for k in IMAGE_KEYS:
            if k in doc:
                images = doc[k]
                break
        if images is None:
            raise InputError("manifest object has no images key "
                             f"(looked for {', '.join(IMAGE_KEYS)})")
    else:
        raise InputError("manifest top level must be an object or array")
    if not isinstance(images, list):
        raise InputError("images must be a list")
    return audit, images, "json"


def load_manifest(text: str):
    audit, images, kind = _parse_doc(text)
    out = []
    seen = set()
    for n, rec in enumerate(images, 1):
        if not isinstance(rec, dict):
            raise InputError(f"row {n}: expected an object")
        iid = _first(rec, ID_KEYS)
        src = _first(rec, SRC_KEYS)
        if not isinstance(iid, str) or not iid:
            raise InputError(f"row {n}: missing non-empty string id")
        if not isinstance(src, str) or not src:
            raise InputError(f"row {n}: missing non-empty string src")
        if iid in seen:
            raise InputError(f"row {n}: duplicate id {iid!r}")
        seen.add(iid)
        p = Path(src)
        if p.is_absolute() or src.startswith("~"):
            raise InputError(f"row {n}: src must be relative, got {src!r}")
        if ".." in p.parts:
            raise InputError(f"row {n}: src must not escape the root, got {src!r}")
        role = rec.get("role")
        if role is None:
            role = infer_role(src)
        if not isinstance(role, str) or not role:
            raise InputError(f"row {n}: role must be a non-empty string")
        alts = _first(rec, ALT_KEYS)
        if alts is None:
            alts = []
        if not isinstance(alts, list):
            raise InputError(f"row {n}: alternates must be a list")
        norm_alts = []
        for a in alts:
            if isinstance(a, str):
                norm_alts.append({"src": a, "declared": True})
            elif isinstance(a, dict):
                s = _first(a, SRC_KEYS)
                if not isinstance(s, str) or not s:
                    raise InputError(f"row {n}: alternate needs a non-empty src")
                norm_alts.append({"src": s, "declared": True})
            else:
                raise InputError(f"row {n}: alternate must be a string or object")
        for key in ("width", "height", "bytes"):
            v = rec.get(key)
            if v is not None and (isinstance(v, bool)
                                  or not isinstance(v, int) or v < 0):
                raise InputError(f"row {n}: {key} must be a non-negative int")
        out.append({"id": iid, "src": src, "role": role,
                    "width": rec.get("width"), "height": rec.get("height"),
                    "bytes": rec.get("bytes"), "alternates": norm_alts,
                    "row": n})
    if not out:
        raise InputError("manifest declares no images")
    return audit, out, kind


# --------------------------------------------------------------------------
# probing
# --------------------------------------------------------------------------


def _resolve(root: Path, src: str) -> Path:
    return (root / src).resolve()


def _under(root: Path, target: Path) -> bool:
    try:
        target.relative_to(root.resolve())
        return True
    except ValueError:
        return False


def probe_image(root: Path, rec: dict, allow: tuple, findings: list,
                independent: bool = False):
    """Probe one image; append D3/D4 findings. Returns a census dict or None."""
    path = _resolve(root, rec["src"])
    if not _under(root, path):
        findings.append({"law": "D2", "id": rec["id"], "src": rec["src"],
                         "detail": "src resolves outside --root"})
        return None
    if not path.is_file():
        findings.append({"law": "D3", "id": rec["id"], "src": rec["src"],
                         "detail": "file not found under --root"})
        return None
    try:
        size = path.stat().st_size
    except OSError as exc:
        findings.append({"law": "D3", "id": rec["id"], "src": rec["src"],
                         "detail": f"unreadable: {exc.strerror or exc}"})
        return None
    dims = independent_read(path) if independent else G.read_header(path)[0]
    if dims is None:
        findings.append({"law": "D4", "id": rec["id"], "src": rec["src"],
                         "detail": "header does not decode to pixel dimensions"})
        return None
    w, h, fmt = dims
    if fmt not in allow:
        findings.append({"law": "D4", "id": rec["id"], "src": rec["src"],
                         "detail": f"format {fmt} not in the allowlist"})
        return None
    return {"path": path, "width": w, "height": h, "format": fmt,
            "bytes": size, "pixels": w * h}


def _sibling_candidates(src: str):
    """Same-stem ``.webp``/``.avif`` siblings, never the source itself.

    A source that is ALREADY modern (hero.webp) has itself as a sibling
    candidate, which would fire D11 against its own bytes.
    """
    p = Path(src)
    stem = p.with_suffix("")
    return [f"{stem}{ext}" for ext in (".webp", ".avif")
            if f"{stem}{ext}" != src.replace("\\", "/")]


def probe_alternates(root: Path, rec: dict, census: dict, findings: list,
                     independent: bool = False):
    """Probe declared + sibling alternates. Returns (alternates, usable).

    ``declared`` comes from each entry's own flag, never from list membership:
    a published report round-trips the FULL candidate list (declared plus
    probed siblings), so membership would re-promote every absent sibling to
    "declared" and fire D10 on files nobody claimed.
    """
    declared = {a["src"]: bool(a.get("declared")) for a in rec["alternates"]}
    cands = list(declared)
    for sib in _sibling_candidates(rec["src"]):
        if sib not in cands:
            cands.append(sib)
    out = []
    usable = []
    for cand in cands:
        is_declared = declared.get(cand, False)
        path = _resolve(root, cand)
        ext = Path(cand).suffix.lower()
        claimed = EXT_FORMAT.get(ext)
        entry = {"src": cand, "declared": is_declared, "exists": False}
        if not _under(root, path):
            if is_declared:
                findings.append({"law": "D10", "id": rec["id"], "src": cand,
                                 "detail": "alternate resolves outside --root"})
            out.append(entry)
            continue
        if not path.is_file():
            if is_declared:
                findings.append({"law": "D10", "id": rec["id"], "src": cand,
                                 "detail": "declared alternate does not exist"})
            out.append(entry)
            continue
        entry["exists"] = True
        try:
            entry["bytes"] = path.stat().st_size
        except OSError as exc:
            findings.append({"law": "D10", "id": rec["id"], "src": cand,
                             "detail": f"unreadable: {exc.strerror or exc}"})
            out.append(entry)
            continue
        dims = independent_read(path) if independent else G.read_header(path)[0]
        if dims is None:
            findings.append({"law": "D10", "id": rec["id"], "src": cand,
                             "detail": "alternate header does not decode"})
            out.append(entry)
            continue
        w, h, fmt = dims
        entry.update({"width": w, "height": h, "format": fmt})
        if claimed is not None and fmt != claimed:
            findings.append({"law": "D10", "id": rec["id"], "src": cand,
                             "detail": f"extension claims {claimed} but the "
                                       f"header decodes as {fmt}"})
            out.append(entry)
            continue
        if fmt not in MODERN:
            findings.append({"law": "D10", "id": rec["id"], "src": cand,
                             "detail": f"alternate format {fmt} is not a "
                                       "modern format"})
            out.append(entry)
            continue
        ok = True
        if (w, h) != (census["width"], census["height"]):
            findings.append({"law": "D11", "id": rec["id"], "src": cand,
                             "detail": f"alternate is {w}x{h}, source is "
                                       f"{census['width']}x{census['height']}"})
            ok = False
        if entry["bytes"] >= census["bytes"]:
            findings.append({"law": "D11", "id": rec["id"], "src": cand,
                             "detail": f"alternate is {entry['bytes']} B, not "
                                       f"smaller than the {census['bytes']} B "
                                       "source"})
            ok = False
        entry["usable"] = ok
        if ok:
            usable.append(entry)
        out.append(entry)
    return out, usable


# --------------------------------------------------------------------------
# the law function — the ONE place verdicts are derived
# --------------------------------------------------------------------------


def judge(rec: dict, census: dict, alts: list, usable: list, cfg: dict):
    """Derive (findings, advisories) for one probed image.

    Both the primary path and ``--check`` call this. Independence lives in
    the measurement layer (``independent_dims``), never in a second copy of
    these laws.
    """
    f: list = []
    a: list = []
    iid, src = rec["id"], rec["src"]
    w, h, fmt, nbytes = (census["width"], census["height"], census["format"],
                         census["bytes"])
    exempt = rec["role"] in cfg["exempt_roles"]

    if rec["width"] is not None and rec["width"] != w:
        f.append({"law": "D5", "id": iid, "src": src,
                  "detail": f"declared width {rec['width']} != probed {w}"})
    if rec["height"] is not None and rec["height"] != h:
        f.append({"law": "D5", "id": iid, "src": src,
                  "detail": f"declared height {rec['height']} != probed {h}"})
    if rec["bytes"] is not None and rec["bytes"] != nbytes:
        f.append({"law": "D6", "id": iid, "src": src,
                  "detail": f"declared bytes {rec['bytes']} != actual {nbytes}"})

    if w > cfg["max_width"]:
        f.append({"law": "D7", "id": iid, "src": src,
                  "detail": f"width {w} > max_width {cfg['max_width']}"})
    if h > cfg["max_height"]:
        f.append({"law": "D7", "id": iid, "src": src,
                  "detail": f"height {h} > max_height {cfg['max_height']}"})
    if census["pixels"] > cfg["max_pixels"]:
        f.append({"law": "D7", "id": iid, "src": src,
                  "detail": f"{census['pixels']} px > max_pixels "
                            f"{cfg['max_pixels']}"})

    if fmt in LOSSLESS and nbytes > cfg["png_max_bytes"]:
        f.append({"law": "D8", "id": iid, "src": src,
                  "detail": f"{fmt} is {nbytes} B > png_max_bytes "
                            f"{cfg['png_max_bytes']} (lossless; convert to "
                            "webp/avif)"})

    if nbytes > cfg["max_bytes"]:
        f.append({"law": "D13", "id": iid, "src": src,
                  "detail": f"{nbytes} B > max_bytes {cfg['max_bytes']}"})

    if fmt in LEGACY and nbytes >= cfg["alternate_min_bytes"] and not exempt:
        if not usable:
            rejected = [x["src"] for x in alts if x.get("exists")]
            why = (f" ({len(rejected)} candidate(s) rejected: "
                   f"{', '.join(rejected)})" if rejected else "")
            f.append({"law": "D9", "id": iid, "src": src,
                      "detail": f"{fmt} at {nbytes} B has no usable "
                                f"webp/avif alternate{why}"})
    if exempt and any(x.get("declared") for x in alts):
        a.append({"law": "A4", "id": iid, "src": src,
                  "detail": f"role {rec['role']} is exempt from D9; the "
                            "declared alternate is never served"})

    if rec["role"] == "og":
        if fmt in OG_REJECTED:
            f.append({"law": "D12", "id": iid, "src": src,
                      "detail": f"og image is {fmt}; {fmt} og:image is rejected "
                                "by Mastodon, BlueSky, WhatsApp, LinkedIn, "
                                "Signal, Telegram and Slack (2026-11 test)"})
        elif fmt not in OG_SAFE:
            a.append({"law": "A5", "id": iid, "src": src,
                      "detail": f"og image is {fmt}; PNG is the only format no "
                                "tested platform rejects"})

    near = cfg["near_pct"]
    if nbytes >= cfg["max_bytes"] * near:
        a.append({"law": "A1", "id": iid, "src": src,
                  "detail": f"{nbytes} B is >= {near:.0%} of max_bytes "
                            f"{cfg['max_bytes']}"})
    elif fmt in LOSSLESS and nbytes >= cfg["png_max_bytes"] * near:
        a.append({"law": "A1", "id": iid, "src": src,
                  "detail": f"{nbytes} B is >= {near:.0%} of png_max_bytes "
                            f"{cfg['png_max_bytes']}"})
    if rec["width"] is None and rec["height"] is None and rec["bytes"] is None:
        a.append({"law": "A2", "id": iid, "src": src,
                  "detail": "no declared width/height/bytes: D5/D6 cannot be "
                            "judged"})
    if fmt in LOSSLESS and census["pixels"] > 0:
        bpp = nbytes / census["pixels"]
        if bpp > cfg["bpp"]:
            a.append({"law": "A3", "id": iid, "src": src,
                      "detail": f"{bpp:.2f} bytes/pixel > {cfg['bpp']} on a "
                                "lossless raster (unoptimised)"})
    return f, a


# --------------------------------------------------------------------------
# audit
# --------------------------------------------------------------------------


def resolve_config(audit: dict, overrides: dict | None = None):
    o = overrides or {}
    cfg = {
        "max_width": _num(audit, "max_width", DEFAULT_MAX_WIDTH),
        "max_height": _num(audit, "max_height", DEFAULT_MAX_HEIGHT),
        "max_pixels": _num(audit, "max_pixels", DEFAULT_MAX_PIXELS),
        "max_bytes": _num(audit, "max_bytes", DEFAULT_MAX_BYTES),
        "png_max_bytes": _num(audit, "png_max_bytes", DEFAULT_PNG_MAX_BYTES),
        "alternate_min_bytes": _num(audit, "alternate_min_bytes",
                                    DEFAULT_ALTERNATE_MIN_BYTES),
        "bpp": _num(audit, "bpp", DEFAULT_BPP),
        "near_pct": NEAR_PCT,
    }
    roles = audit.get("exempt_roles", list(DEFAULT_EXEMPT_ROLES))
    if not isinstance(roles, list) or not all(isinstance(r, str) for r in roles):
        raise InputError("audit.exempt_roles must be a list of strings")
    cfg["exempt_roles"] = list(roles)
    fmts = audit.get("formats")
    if fmts is None:
        cfg["formats"] = list(G.SUPPORTED_FORMATS)
    else:
        # A published report carries the resolved list; a manifest carries a
        # comma-separated string. Accept both or --check can never re-read its
        # own output.
        if isinstance(fmts, (list, tuple)):
            parts = [str(x).strip().lower() for x in fmts]
        elif isinstance(fmts, str):
            parts = [x.strip().lower() for x in fmts.split(",") if x.strip()]
        else:
            raise InputError("audit.formats must be a comma-separated string "
                             "or a list of format names")
        cfg["formats"] = [x for x in parts if x]
        if not cfg["formats"]:
            raise InputError("audit.formats is empty")
        unknown = [x for x in cfg["formats"] if x not in G.SUPPORTED_FORMATS]
        if unknown:
            raise InputError(f"audit.formats: unsupported {', '.join(unknown)}")
    for k, v in o.items():
        if v is not None:
            cfg[k] = v
    return cfg


def audit(root: Path, records: list, cfg: dict, independent: bool = False):
    findings: list = []
    advisories: list = []
    census_rows: list = []
    allow = tuple(cfg["formats"])
    for rec in records:
        census = probe_image(root, rec, allow, findings, independent)
        if census is None:
            census_rows.append({"id": rec["id"], "src": rec["src"],
                                "role": rec["role"], "probed": False})
            continue
        alts, usable = probe_alternates(root, rec, census, findings,
                                        independent)
        f, a = judge(rec, census, alts, usable, cfg)
        findings.extend(f)
        advisories.extend(a)
        census_rows.append({
            "id": rec["id"], "src": rec["src"], "role": rec["role"],
            "probed": True, "format": census["format"],
            "width": census["width"], "height": census["height"],
            "bytes": census["bytes"], "pixels": census["pixels"],
            "exempt_from_alternates": rec["role"] in cfg["exempt_roles"],
            "alternates": [{k: v for k, v in x.items() if k != "path"}
                           for x in alts],
            "usable_alternates": [x["src"] for x in usable],
        })
    findings.sort(key=lambda x: (x["law"], x["id"], x["src"]))
    advisories.sort(key=lambda x: (x["law"], x["id"], x["src"]))
    return findings, advisories, census_rows


def build_report(manifest_label: str, root: Path, cfg: dict, findings: list,
                 advisories: list, census: list, kind: str):
    by_law: dict = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    adv_law: dict = {}
    for f in advisories:
        adv_law[f["law"]] = adv_law.get(f["law"], 0) + 1
    probed = [c for c in census if c["probed"]]
    return {
        "schema": SCHEMA, "version": VERSION, "manifest": manifest_label,
        "manifest_kind": kind, "root": str(root),
        "config": {k: (list(v) if isinstance(v, (list, tuple)) else v)
                   for k, v in cfg.items()},
        "totals": {
            "images": len(census), "probed": len(probed),
            "unprobed": len(census) - len(probed),
            "bytes": sum(c["bytes"] for c in probed),
            "pixels": sum(c["pixels"] for c in probed),
            "legacy": sum(1 for c in probed if c["format"] in LEGACY),
            "modern": sum(1 for c in probed if c["format"] in MODERN),
            "lossless": sum(1 for c in probed if c["format"] in LOSSLESS),
            "with_usable_alternate": sum(1 for c in probed
                                        if c["usable_alternates"]),
            "exempt_from_alternates": sum(1 for c in probed
                                          if c["exempt_from_alternates"]),
            "findings": len(findings), "advisories": len(advisories),
        },
        "findings_by_law": dict(sorted(by_law.items())),
        "advisories_by_law": dict(sorted(adv_law.items())),
        "images": census,
        "findings": findings,
        "advisories": advisories,
    }


def render(report: dict, fmt: str) -> str:
    t = report["totals"]
    if fmt == "json":
        return json.dumps(report, indent=2, sort_keys=False) + "\n"
    lines = []
    if fmt == "markdown":
        lines.append(f"# Image dimension & alternate budget — "
                     f"`{report['manifest']}`")
        lines.append("")
        lines.append(f"Schema `{report['schema']}` v{report['version']}. "
                     f"{t['images']} image(s), {t['probed']} probed, "
                     f"{t['bytes']:,} B, {t['pixels']:,} px; "
                     f"{t['legacy']} legacy / {t['modern']} modern, "
                     f"{t['with_usable_alternate']} with a usable alternate, "
                     f"{t['exempt_from_alternates']} exempt by role.")
        lines.append("")
        lines.append("| law | id | src | detail |")
        lines.append("|---|---|---|---|")
        for f in report["findings"]:
            lines.append(f"| {f['law']} | {f['id']} | `{f['src']}` | "
                         f"{f['detail']} |")
        if report["advisories"]:
            lines.append("")
            lines.append("| advisory | id | src | detail |")
            lines.append("|---|---|---|---|")
            for f in report["advisories"]:
                lines.append(f"| {f['law']} | {f['id']} | `{f['src']}` | "
                             f"{f['detail']} |")
    else:
        lines.append(f"img_dim_budget_cli {VERSION} — {report['manifest']}")
        lines.append(f"images={t['images']} probed={t['probed']} "
                     f"bytes={t['bytes']} legacy={t['legacy']} "
                     f"modern={t['modern']} usable_alternates="
                     f"{t['with_usable_alternate']}")
        if not report["findings"]:
            lines.append("laws: CLEAN (0 findings)")
        for f in report["findings"]:
            lines.append(f"[{f['law']}] {f['id']}: {f['detail']}")
        if report["advisories"]:
            lines.append("advisories:")
            for f in report["advisories"]:
                lines.append(f"[{f['law']}] {f['id']}: {f['detail']}")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# --check: re-measure a published report against the bytes on disk
# --------------------------------------------------------------------------


def _key(f):
    return (f["law"], f["id"], f["src"])


def verify_report(report: dict, root: Path):
    """Re-probe with the independent parser and re-derive verdicts.

    Returns (problems, findings, advisories).
    """
    problems: list = []
    if not isinstance(report, dict) or report.get("schema") != SCHEMA:
        return ["not an img-dim-budget report"], [], []
    try:
        cfg = resolve_config(report.get("config") or {})
    except InputError as exc:
        return [f"report config invalid: {exc}"], [], []
    cfg["near_pct"] = NEAR_PCT
    rows = report.get("images")
    if not isinstance(rows, list):
        return ["report has no images list"], [], []
    records = []
    for row in rows:
        if not isinstance(row, dict):
            problems.append("image row is not an object")
            continue
        rec = {"id": row.get("id"), "src": row.get("src"),
               "role": row.get("role", "content"),
               "width": None, "height": None, "bytes": None,
               "alternates": [{"src": a["src"], "declared": bool(a.get("declared"))}
                              for a in (row.get("alternates") or [])
                              if isinstance(a, dict) and isinstance(a.get("src"), str)]}
        if not isinstance(rec["id"], str) or not isinstance(rec["src"], str):
            problems.append("image row missing id/src")
            continue
        records.append(rec)
    findings, advisories, census = audit(root, records, cfg, independent=True)
    published = {_key(f) for f in (report.get("findings") or [])
                 if isinstance(f, dict) and {"law", "id", "src"} <= set(f)}
    recomputed = {_key(f) for f in findings}
    for k in sorted(published - recomputed):
        problems.append(f"published finding {k[0]}/{k[1]} no longer reproduces")
    for k in sorted(recomputed - published):
        problems.append(f"finding {k[0]}/{k[1]} is missing from the report")
    for old, new in zip(report.get("images") or [], census):
        if not isinstance(old, dict) or not old.get("probed") \
                or not new.get("probed"):
            continue
        for field in ("width", "height", "bytes", "format"):
            if old.get(field) != new.get(field):
                problems.append(f"{new['id']}: {field} was {old.get(field)!r}, "
                                f"disk says {new.get(field)!r}")
    return problems, findings, advisories


# --------------------------------------------------------------------------
# --baseline: gate only on findings absent from a prior report
# --------------------------------------------------------------------------


def apply_baseline(findings: list, baseline: dict):
    """Return (new_findings, suppressed_keys)."""
    known = set()
    for f in (baseline.get("findings") or []):
        if isinstance(f, dict) and {"law", "id", "src"} <= set(f):
            known.add(_key(f))
    new = [f for f in findings if _key(f) not in known]
    suppressed = [f for f in findings if _key(f) in known]
    return new, suppressed


# --------------------------------------------------------------------------
# synthetic fixture writers (no deps, header-valid)
# --------------------------------------------------------------------------


def make_png_sized(w: int, h: int, size: int) -> bytes:
    """A header-valid PNG of roughly ``size`` bytes."""
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    body = chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(b"\x00" * 64, 6))
    head_len = 8 + len(body) + 12
    pad = max(0, size - head_len - 12)
    return (b"\x89PNG\r\n\x1a\n" + body
            + chunk(b"tEXt", b"pad\x00" + b"P" * max(0, pad - 5))
            + chunk(b"IEND", b""))


def make_webp_sized(w: int, h: int, size: int) -> bytes:
    """A VP8X WebP of roughly ``size`` bytes."""
    payload = (b"\x00\x00\x00\x00" + (w - 1).to_bytes(3, "little")
               + (h - 1).to_bytes(3, "little") + b"\x00\x00\x00")
    pad = max(0, size - 8 - 12 - len(payload))
    payload = payload + b"\x00" * pad
    return (b"RIFF" + struct.pack("<I", 8 + 12 + len(payload)) + b"WEBP"
            + b"VP8X" + struct.pack("<I", len(payload)) + payload)


def make_avif_sized(w: int, h: int, size: int) -> bytes:
    def box(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", 8 + len(data)) + tag + data

    ispe = box(b"ispe", b"\x00\x00\x00\x00" + struct.pack(">II", w, h))
    ipco = box(b"ipco", ispe)
    iprp = box(b"iprp", ipco)
    meta = box(b"meta", b"\x00\x00\x00\x00" + iprp)
    head = box(b"ftyp", b"avif\x00\x00\x00\x00avifmif1") + meta
    pad = max(0, size - len(head))
    return head + box(b"free", b"\x00" * pad)


def write_demo(dirpath: Path) -> Path:
    """A runnable PASSING fixture: content images with usable alternates and
    an exempt open-graph card."""
    dirpath.mkdir(parents=True, exist_ok=True)
    (dirpath / "hero.png").write_bytes(make_png_sized(1600, 900, 90_000))
    (dirpath / "hero.webp").write_bytes(make_webp_sized(1600, 900, 40_000))
    (dirpath / "card.png").write_bytes(make_png_sized(800, 600, 60_000))
    (dirpath / "card.avif").write_bytes(make_avif_sized(800, 600, 20_000))
    (dirpath / "og.png").write_bytes(make_png_sized(1200, 630, 70_000))
    manifest = {
        "audit": {"max_width": 2400, "max_height": 2400,
                  "png_max_bytes": 150_000, "max_bytes": 400_000},
        "images": [
            {"id": "hero", "src": "hero.png", "role": "content",
             "alternates": ["hero.webp"]},
            {"id": "card", "src": "card.png", "role": "content"},
            {"id": "og", "src": "og.png", "role": "og"},
        ],
    }
    mf = dirpath / "manifest.json"
    mf.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return mf


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def _check_protected(p: Path) -> None:
    s = str(p.resolve()) if p.exists() else str(p)
    for root in PROTECTED_ROOTS:
        if f"/{root}/" in s or s.endswith(f"/{root}"):
            raise InputError(f"refusing to touch protected archive {root}")


def build_parser():
    ap = argparse.ArgumentParser(
        prog="img_dim_budget_cli.py",
        description="Audit an image manifest for absolute dimension ceilings, "
                    "oversized PNGs, and missing WebP/AVIF alternates.")
    ap.add_argument("manifest", nargs="?",
                    help="JSON/JSONL manifest path, or '-' for stdin")
    ap.add_argument("--root", default=None,
                    help="resolve src paths here (default: manifest dir)")
    ap.add_argument("--max-width", type=int, default=None)
    ap.add_argument("--max-height", type=int, default=None)
    ap.add_argument("--max-pixels", type=int, default=None)
    ap.add_argument("--max-bytes", type=int, default=None)
    ap.add_argument("--png-max-bytes", type=int, default=None)
    ap.add_argument("--alternate-min-bytes", type=int, default=None)
    ap.add_argument("--bpp", type=float, default=None)
    ap.add_argument("--exempt-roles", default=None,
                    help="comma-separated roles exempt from D9 "
                         "(default og,icon)")
    ap.add_argument("--formats", default=None,
                    help="comma-separated format allowlist")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="promote A1-A5 to findings")
    ap.add_argument("--check", action="store_true",
                    help="re-probe with the independent parser; rc 2 on drift")
    ap.add_argument("--baseline", default=None,
                    help="prior --json report; gate only on NEW findings")
    ap.add_argument("--json", action="store_true", help="machine envelope")
    ap.add_argument("--markdown", action="store_true", help="markdown report")
    ap.add_argument("--out", default=None, help="write report to PATH")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress incidental stdout (never a requested format)")
    ap.add_argument("--demo-fixture", metavar="DIR",
                    help="write a runnable passing fixture into DIR")
    ap.add_argument("--version", action="store_true")
    return ap


def run(argv=None):
    ap = build_parser()
    args = ap.parse_args(argv)
    if args.version:
        return 0, json.dumps({
            "schema": SCHEMA, "version": VERSION,
            "max_width": DEFAULT_MAX_WIDTH, "max_height": DEFAULT_MAX_HEIGHT,
            "max_pixels": DEFAULT_MAX_PIXELS, "max_bytes": DEFAULT_MAX_BYTES,
            "png_max_bytes": DEFAULT_PNG_MAX_BYTES,
            "alternate_min_bytes": DEFAULT_ALTERNATE_MIN_BYTES,
            "bpp": DEFAULT_BPP, "exempt_roles": list(DEFAULT_EXEMPT_ROLES)},
            allow_nan=False)
    if args.demo_fixture:
        mf = write_demo(Path(args.demo_fixture))
        return 0, f"demo fixture written: {mf}\n"
    if args.json and args.markdown:
        return 2, "error: --json and --markdown are exclusive\n"
    if args.manifest is None:
        return 2, "error: a manifest path (or '-') is required\n"
    if args.strict_advisories and args.check:
        pass

    try:
        if args.manifest == "-":
            text = sys.stdin.read()
            default_root = Path.cwd()
            label = "<stdin>"
            _check_protected(default_root)
        else:
            p = Path(args.manifest)
            _check_protected(p)
            text = p.read_text(encoding="utf-8")
            default_root = p.resolve().parent
            label = str(p)
        root = Path(args.root) if args.root else default_root
        if args.check:
            # A published report is not a manifest: parse it as a report
            # first, or the manifest contract reports a confusing error.
            try:
                report = json.loads(text)
            except json.JSONDecodeError as exc:
                return 2, f"error: --check needs a JSON report ({exc.msg})\n"
            problems, findings, advisories = verify_report(report, root)
            if problems:
                body = "\n".join(f"drift: {p}" for p in problems) + "\n"
                return 2, body
            rc = 1 if findings or (args.strict_advisories and advisories) else 0
            return rc, f"check: report reproduces ({len(findings)} finding(s))\n"
        audit_cfg, records, kind = load_manifest(text)
        overrides = {"max_width": args.max_width, "max_height": args.max_height,
                     "max_pixels": args.max_pixels, "max_bytes": args.max_bytes,
                     "png_max_bytes": args.png_max_bytes,
                     "alternate_min_bytes": args.alternate_min_bytes,
                     "bpp": args.bpp}
        if args.exempt_roles is not None:
            audit_cfg["exempt_roles"] = [r.strip() for r in
                                         args.exempt_roles.split(",") if r.strip()]
        if args.formats is not None:
            audit_cfg["formats"] = args.formats
        cfg = resolve_config(audit_cfg, overrides)
    except InputError as exc:
        return 2, f"error: {exc}\n"
    except OSError as exc:
        return 2, f"error: {exc}\n"

    findings, advisories, census = audit(root, records, cfg)
    report = build_report(label, root, cfg, findings, advisories, census, kind)

    gated = findings
    suppressed: list = []
    if args.baseline:
        try:
            bp = Path(args.baseline)
            _check_protected(bp)
            baseline = json.loads(bp.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            return 2, f"error: baseline: {exc}\n"
        if not isinstance(baseline, dict):
            return 2, "error: baseline must be a JSON object\n"
        gated, suppressed = apply_baseline(findings, baseline)
        report["baseline"] = {"path": str(args.baseline),
                              "suppressed": len(suppressed),
                              "gated": len(gated)}
        report["suppressed_findings"] = suppressed

    if args.strict_advisories and advisories:
        gated = gated + advisories
        report["strict_advisories"] = True

    rc = 1 if gated else 0
    fmt = "json" if args.json else ("markdown" if args.markdown else "text")
    out_text = render(report, fmt)
    if args.out:
        try:
            op = Path(args.out)
            _check_protected(op)
            _check_protected(op.parent)
            op.parent.mkdir(parents=True, exist_ok=True)
            op.write_text(out_text, encoding="utf-8")
        except InputError as exc:
            return 2, f"error: {exc}\n"
        except OSError as exc:
            return 2, f"error: {exc}\n"
        print(f"report: {op}", file=sys.stderr)
        return rc, ""
    if args.quiet and not (args.json or args.markdown):
        return rc, ""
    return rc, out_text


def main(argv=None) -> int:
    rc, out = run(argv)
    if out:
        sys.stdout.write(out)
    return rc


if __name__ == "__main__":
    sys.exit(main())
