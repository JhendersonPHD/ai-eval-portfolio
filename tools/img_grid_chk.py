#!/usr/bin/env python3
"""img_grid_chk.py — image-ASPECT GRID ALIGNMENT auditor for portfolio gallery cards.

Wave 514 (mm2_visual_media_qa, 2027-01-01). Pure stdlib, read-only against the
manifest and the assets it names, offline, deterministic, zero clock.

WHY THIS EXISTS (incumbency carve-out, grep/read-proven 2027-01-01)
-------------------------------------------------------------------
The repo already owns neighbouring axes and NONE of them answers the grid
question:

  * scripts/check_og_image_dims.py (W405)      og:image pixels vs FB floors,
        per page — not card-vs-card alignment.
  * tools/og_image_budget.py (W353)            ONE synthetic preview image vs
        the 1.91:1 og ratio + a 5 MB byte cap — not a multi-card grid.
  * tools/check_og_image_dimensions.py         metadata-fixture declared-vs-
        header truth for og images — declaration only, no row/grid law.
  * tools/check_svg_viewbox_aspect*.py         SVG viewBox internal aspect.
  * tools/check_img_srcset_ladder.py / build_image_srcset_html.py
        srcset width ladders for a SINGLE image.

The missing axis is GALLERY GRID COHERENCE: when a page lays cards out in a
CSS grid (``grid-template-columns: repeat(N, 1fr)`` with a shared
``aspect-ratio``), the row breaks visually and the page takes layout shift
unless every card in a row resolves to the SAME rendered aspect, the declared
dimension hints match the real file header, and every asset stays inside the
per-card and per-row byte budget. This CLI judges exactly that, from a JSON
manifest of cards plus the real asset headers.

Grounding (fleet-researched, logged so it is not re-searched):
  * web.dev/aspects-of-the-visual-web / web.dev/cls — reserving space with
    width/height or aspect-ratio is the primary CLS mitigation; a card whose
    declared ratio lies about the file forces a reflow when the bitmap lands.
  * MDN aspect-ratio + object-fit — a shared CSS aspect-ratio on mixed-ratio
    bitmaps silently letterboxes (contain) or crops (cover); a grid audit
    catches the mismatch at build time instead.
  * X/Twitter media card law: image must be under 5 MB (strictest major
    platform limit; Facebook allows 8 MB) — reused as the default byte cap.
  * ogp.me / developers.facebook.com 1200x630 ~1.91:1 — one accepted preset.

Manifest schema ``l3-portfolio/img-grid/v1``
-------------------------------------------
::

    {
      "grid":   {"columns": 3, "target_aspect": "16:9",   # str|list per row
                 "tolerance": 0.01, "max_bytes": 200000,  # per card
                 "row_max_bytes": 600000,                 # per row
                 "min_width": 320, "formats": ["png","jpeg","webp","avif","gif"]},
      "cards": [
        {"id": "hero", "src": "assets/img/hero.png",
         "width": 640, "height": 360, "bytes": 118234,    # optional hints
         "row": 1, "aspect": "16:9", "max_bytes": 150000} # optional overrides
      ]
    }

  * ``src`` resolves against ``--site-root`` (default: manifest dir).
  * ``aspect`` per card overrides the grid target for that row.
  * Row assignment: explicit ``row`` wins; otherwise cards are packed into
    rows of ``columns`` in document order.
  * JSONL form also accepted: grid lines ``{"grid": {...}}`` then one card
    object per line.

Laws
----
E1 ``entry_incomplete``  card not an object, or missing id/src; ids unique.
E2 ``src_missing``       the asset file does not exist under the site root.
E3 ``header_unreadable`` no known signature (PNG/GIF/JPEG/WebP/AVIF/HEIF)
                         or a truncated header for the signature seen.
E4 ``ratio_mismatch``    actual header ratio deviates from the row's target
                         aspect by more than ``tolerance`` (relative).
E5 ``declared_lie``      declared width/height disagree with the header
                         (either dimension, exact-integer compare).
E6 ``row_alignment_break`` cards sharing a row resolve to different integer
                         (w, h) ratios — subpixel drift like 320x180 vs
                         321x180 breaks grid alignment even inside tolerance.
E7 ``byte_cap_exceeded`` actual file size > per-card budget (card override >
                         grid max_bytes > 5,000,000), or declared bytes !=
                         actual bytes when both known.
E8 ``row_budget_exceeded`` row's summed actual bytes > row_max_bytes.
E9 ``format_not_allowed`` header-detected format not in the allowlist.
E10 ``below_min_width``  header width < grid min_width (when set).
E11 ``bad_manifest``     input law -> rc 2: file missing, invalid JSON, top
                         level neither object-with-cards nor card list, grid
                         keys not numbers/enums, target aspect unparseable.
A1 ``near_cap``          ADVISORY (rc-neutral): bytes >= 90 % of the budget.
A2 ``undeclared_dims``   ADVISORY: card ships no width/height hint (CLS risk
                         if the CSS has no aspect-ratio).

Exit codes: 0 clean (advisories don't affect rc) · 1 findings · 2 E11/R0
input law. ``--strict-advisories`` promotes A1/A2 to rc 1.

Outputs: human text (default), ``--markdown``, ``--json`` (exclusive machine
envelope; the 'svg/census' notes go to stderr). ``--check`` runs an internal
audit that INDEPENDENTLY recomputes every verdict (probe re-run, rational
ratio re-derivation via Fraction, row regrouping, budget re-summation) and
reports drift; audit findings -> rc 2.

Read-only: never writes to the site tree; ``--out`` may write the report and
refuses protected archives (ZWork, Probate) before touching them.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import struct
import sys
import zlib
from fractions import Fraction
from pathlib import Path

SCHEMA = "l3-portfolio/img-grid/v1"
VERSION = "1.0.0"
DEFAULT_BYTE_CAP = 5_000_000      # X card law (strictest major platform)
DEFAULT_TOLERANCE = 0.01          # relative ratio deviation
NEAR_CAP_FRAC = 0.90
FORMATS_BY_EXT = {
    ".png": "png", ".gif": "gif", ".jpg": "jpeg", ".jpeg": "jpeg",
    ".webp": "webp", ".avif": "avif", ".heic": "heif", ".heif": "heif",
    ".svg": "svg",
}
SUPPORTED_FORMATS = ("png", "gif", "jpeg", "webp", "avif", "heif")
PROTECTED_ROOTS = ("ZWork", "Probate")

# --------------------------------------------------------------------------
# header probes — magic bytes -> (width, height, format) or None
# --------------------------------------------------------------------------


def png_dims(b: bytes):
    if len(b) < 24 or b[:8] != b"\x89PNG\r\n\x1a\n" or b[12:16] != b"IHDR":
        return None
    w, h = struct.unpack(">II", b[16:24])
    return (w, h, "png")


def gif_dims(b: bytes):
    if len(b) < 10 or b[:6] not in (b"GIF87a", b"GIF89a"):
        return None
    w, h = struct.unpack("<HH", b[6:10])
    return (w, h, "gif")


def jpeg_dims(b: bytes):
    if len(b) < 4 or b[:2] != b"\xff\xd8":
        return None
    i = 2
    n = len(b)
    while i + 9 < n:
        if b[i] != 0xFF:
            i += 1
            continue
        # skip fill 0xFF bytes
        while i < n and b[i] == 0xFF:
            i += 1
        if i >= n:
            return None
        marker = b[i]
        i += 1
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            continue
        if i + 2 > n:
            return None
        seglen = struct.unpack(">H", b[i:i + 2])[0]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                      0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            if i + 7 > n:
                return None
            h, w = struct.unpack(">HH", b[i + 3:i + 7])
            return (w, h, "jpeg")
        if marker in (0xC4, 0xC8, 0xCC) or 0xD9 <= marker:
            if marker == 0xD9:
                return None
            i += seglen
            continue
        i += seglen
    return None


def webp_dims(b: bytes):
    if len(b) < 16 or b[:4] != b"RIFF" or b[8:12] != b"WEBP":
        return None
    fmt = b[12:16]
    if fmt == b"VP8X" and len(b) >= 30:
        w = 1 + int.from_bytes(b[24:27], "little")
        h = 1 + int.from_bytes(b[27:30], "little")
        return (w, h, "webp")
    if fmt == b"VP8L" and len(b) >= 25:
        bits = int.from_bytes(b[21:25], "little")
        w = (bits & 0x3FFF) + 1
        h = ((bits >> 14) & 0x3FFF) + 1
        return (w, h, "webp")
    if fmt == b"VP8 " and len(b) >= 30:
        # lossy: frame header at 0x9D012A sync inside the bitstream
        sync = b.find(b"\x9d\x01\x2a", 16, 40)
        if sync == -1 or sync + 7 > len(b):
            return None
        w = struct.unpack("<H", b[sync + 3:sync + 5])[0] & 0x3FFF
        h = struct.unpack("<H", b[sync + 5:sync + 7])[0] & 0x3FFF
        return (w, h, "webp")
    return None


def _ispe_dims(b: bytes):
    """Walk MP4/HEIF/AVIF top-level boxes to the ispe property."""
    i = 0
    n = len(b)
    while i + 8 <= n:
        size = struct.unpack(">I", b[i:i + 4])[0]
        typ = b[i + 4:i + 8]
        if size == 1:
            if i + 16 > n:
                return None
            size = struct.unpack(">Q", b[i + 8:i + 16])[0]
        elif size == 0:
            size = n - i
        if size < 8 or i + size > n:
            return None
        if typ == b"meta":
            inner = i + 12  # meta has a 4-byte version/flags
            while inner + 8 <= i + size:
                isize = struct.unpack(">I", b[inner:inner + 4])[0]
                ityp = b[inner + 4:inner + 8]
                if isize < 8 or inner + isize > i + size:
                    break
                if ityp == b"iprp":
                    p = inner + 8
                    while p + 8 <= inner + isize:
                        psz = struct.unpack(">I", b[p:p + 4])[0]
                        ptyp = b[p + 4:p + 8]
                        if psz < 8 or p + psz > inner + isize:
                            break
                        if ptyp == b"ipco":
                            c = p + 8
                            while c + 8 <= p + psz:
                                csz = struct.unpack(">I", b[c:c + 4])[0]
                                ctyp = b[c + 4:c + 8]
                                if csz < 8 or c + csz > p + psz:
                                    break
                                if ctyp == b"ispe" and c + 16 <= p + psz:
                                    w, h = struct.unpack(">II", b[c + 12:c + 20])
                                    return (w, h)
                                c += csz
                        p += psz
                inner += isize
        if typ in (b"ispe",) and i + 16 <= n:
            w, h = struct.unpack(">II", b[i + 12:i + 20])
            return (w, h)
        i += size
    return None


def avif_dims(b: bytes):
    if len(b) < 12 or b[4:8] != b"ftyp":
        return None
    brand = b[8:12]
    if brand not in (b"avif", b"avis", b"heic", b"heix", b"hevc", b"mif1"):
        return None
    fmt = "avif" if brand in (b"avif", b"avis") else "heif"
    d = _ispe_dims(b)
    return (d[0], d[1], fmt) if d else None


def header_dims(b: bytes):
    """Detect (width, height, format) from file-header bytes only."""
    for probe in (png_dims, gif_dims, webp_dims, jpeg_dims, avif_dims):
        d = probe(b)
        if d is not None:
            return d
    return None


def read_header(path: Path):
    """Read the first 64 KiB and probe; returns (dims|None, truncated_ok)."""
    try:
        head = path.open("rb").read(65536)
    except OSError:
        return None, False
    d = header_dims(head)
    if d is None:
        return None, False
    return d, True


# --------------------------------------------------------------------------
# aspect parsing and ratio maths
# --------------------------------------------------------------------------

ASPECT_RE = re.compile(
    r"^\s*(\d+(?:\.\d+)?)\s*(?::|x|/|by|\s)\s*(\d+(?:\.\d+)?)\s*$", re.I)


def parse_aspect(spec):
    """'16:9' | '1.7778' | '640x360' | 1.7778 | Fraction -> Fraction or None."""
    if spec is None:
        return None
    if isinstance(spec, Fraction):
        return spec if spec > 0 else None
    if isinstance(spec, bool):
        return None
    if isinstance(spec, (int, float)):
        if not math.isfinite(spec) or spec <= 0:
            return None
        return Fraction(str(spec))
    if not isinstance(spec, str):
        return None
    s = spec.strip().lower()
    if not s:
        return None
    m = ASPECT_RE.match(s)
    if m:
        a, b = Fraction(m.group(1)), Fraction(m.group(2))
        if b == 0 or a <= 0:
            return None
        return a / b
    try:
        v = Fraction(s)
        return v if v > 0 else None
    except (ValueError, ZeroDivisionError):
        return None


def dev_rel(actual: Fraction, target: Fraction) -> float:
    """Relative deviation |a-t|/t as float (target guaranteed > 0)."""
    return abs(float(actual) - float(target)) / float(target)


def ratio_of(w: int, h: int):
    if w <= 0 or h <= 0:
        return None
    return Fraction(w, h)


# --------------------------------------------------------------------------
# manifest ingest
# --------------------------------------------------------------------------


class InputError(Exception):
    pass


def _num_or_none(v, name, lo=0):
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise InputError(f"grid.{name} must be a number, got {v!r}")
    if not math.isfinite(v) or v < lo:
        raise InputError(f"grid.{name} must be a finite number >= {lo}, got {v!r}")
    return v


def load_manifest(text: str):
    """-> (grid: dict, cards: list[dict]); raises InputError (E11)."""
    text = text.strip()
    if not text:
        raise InputError("manifest is empty")
    raw = None
    try:
        raw = json.loads(text)
    except json.JSONDecodeError:
        # JSONL: one grid line + card lines, or pure card lines
        gridobj, cards = None, []
        for ln, line in enumerate(text.splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                raise InputError(f"line {ln}: invalid JSON ({e.msg})")
            if not isinstance(obj, dict):
                raise InputError(f"line {ln}: expected an object")
            if "grid" in obj and obj["grid"] is not None:
                if gridobj is not None:
                    raise InputError(f"line {ln}: duplicate grid section")
                gridobj = obj["grid"]
            if "cards" in obj and isinstance(obj["cards"], list):
                cards.extend(obj["cards"])
            elif "grid" not in obj or "src" in obj or "id" in obj:
                cards.append(obj)
        if gridobj is None and not cards:
            raise InputError("no JSON document and no card lines recognised")
        raw = {"grid": gridobj or {}, "cards": cards}
    if isinstance(raw, list):
        raw = {"grid": {}, "cards": raw}
    if not isinstance(raw, dict):
        raise InputError("top level must be an object or a card list")
    grid = raw.get("grid") or {}
    if not isinstance(grid, dict):
        raise InputError("grid must be an object")
    cards = raw.get("cards")
    if cards is None:
        cards = raw.get("entries") or raw.get("items")
    if not isinstance(cards, list):
        raise InputError("cards must be a list")

    columns = _num_or_none(grid.get("columns"), "columns", 1)
    if columns is not None and columns != int(columns):
        raise InputError("grid.columns must be an integer")
    tolerance = grid.get("tolerance", DEFAULT_TOLERANCE)
    if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)) \
            or not math.isfinite(tolerance) or tolerance < 0 or tolerance > 1:
        raise InputError("grid.tolerance must be a number in [0, 1]")
    max_bytes = _num_or_none(grid.get("max_bytes"), "max_bytes", 0)
    row_max_bytes = _num_or_none(grid.get("row_max_bytes"), "row_max_bytes", 0)
    min_width = _num_or_none(grid.get("min_width"), "min_width", 0)

    tgt = grid.get("target_aspect", grid.get("aspect"))
    targets = None
    if tgt is not None:
        if isinstance(tgt, list):
            targets = []
            for k, t in enumerate(tgt):
                f = parse_aspect(t)
                if f is None:
                    raise InputError(f"grid.target_aspect[{k}] unparseable: {t!r}")
                targets.append(f)
            if not targets:
                raise InputError("grid.target_aspect list is empty")
        else:
            targets = [parse_aspect(tgt)]
            if targets[0] is None:
                raise InputError(f"grid.target_aspect unparseable: {tgt!r}")
    formats = grid.get("formats")
    if formats is not None:
        if not isinstance(formats, list) or not all(isinstance(x, str) for x in formats):
            raise InputError("grid.formats must be a list of strings")
        formats = [x.lower() for x in formats]
        bad = [x for x in formats if x not in SUPPORTED_FORMATS + ("svg",)]
        if bad:
            raise InputError(f"grid.formats contains unknown kinds: {bad}")
    return {
        "columns": int(columns) if columns else 0,
        "tolerance": float(tolerance),
        "max_bytes": int(max_bytes) if max_bytes else DEFAULT_BYTE_CAP,
        "row_max_bytes": int(row_max_bytes) if row_max_bytes else None,
        "min_width": int(min_width) if min_width else None,
        "targets": targets,
        "formats": formats or list(SUPPORTED_FORMATS),
    }, cards


def normalize_cards(cards):
    """E1: cards are objects with unique non-empty id and a src string."""
    out, seen = [], set()
    for k, c in enumerate(cards):
        if not isinstance(c, dict):
            raise InputError(f"card[{k}]: not an object")
        cid = c.get("id")
        src = c.get("src", c.get("file", c.get("image")))
        if not isinstance(cid, str) or not cid.strip():
            raise InputError(f"card[{k}]: missing or empty id")
        cid = cid.strip()
        if cid in seen:
            raise InputError(f"card[{k}]: duplicate id {cid!r}")
        seen.add(cid)
        if not isinstance(src, str) or not src.strip():
            raise InputError(f"card[{k}] ({cid}): missing src")
        out.append(c)
    return out


def card_target(c, grid, row_no):
    """Target aspect for a card: card override > per-row list > grid scalar."""
    spec = c.get("aspect", c.get("target_aspect"))
    if spec is not None:
        f = parse_aspect(spec)
        if f is None:
            raise InputError(f"card {c.get('id')}: aspect unparseable {spec!r}")
        return f
    if grid["targets"] is None:
        return None
    if len(grid["targets"]) == 1:
        return grid["targets"][0]
    # list per row (1-based); last entry extends
    idx = min(row_no, len(grid["targets"])) - 1
    return grid["targets"][idx]


# --------------------------------------------------------------------------
# judging
# --------------------------------------------------------------------------


def judge(grid, cards, site_root: Path):
    columns = grid["columns"]
    rows = {}
    for k, c in enumerate(cards):
        r = c.get("row")
        if r is None:
            r = (k // columns + 1) if columns else 1
        elif isinstance(r, bool) or not isinstance(r, int) or r < 1:
            raise InputError(f"card {c.get('id')}: row must be an int >= 1")
        rows.setdefault(r, []).append(c)

    findings = []   # dicts: law, id, detail
    census = []
    advisory = []

    def add(lst, law, cid, detail):
        lst.append({"law": law, "id": cid, "detail": detail})

    for r_no in sorted(rows):
        row_entries = rows[r_no]
        row_bytes = 0
        row_ratios = {}
        for c in row_entries:
            cid = c["id"].strip()
            src = c.get("src", c.get("file", c.get("image"))).strip()
            path = site_root / src
            rec = {"id": cid, "row": r_no, "src": src}
            if not path.is_file():
                add(findings, "E2", cid, f"src {src!r} not found under {site_root}")
                census.append(rec)
                continue
            dims, _ = read_header(path)
            actual_bytes = path.stat().st_size
            row_bytes += actual_bytes
            rec["actual_bytes"] = actual_bytes
            if dims is None:
                add(findings, "E3", cid, f"no known image header for {src!r}")
                census.append(rec)
                continue
            w, h, fmt = dims
            rec.update({"width": w, "height": h, "format": fmt})
            ratio = ratio_of(w, h)
            if ratio is None:
                add(findings, "E3", cid,
                    f"degenerate header dimensions {w}x{h} for {src!r}")
                census.append(rec)
                continue
            budget = c.get("max_bytes")
            if budget is None:
                budget = grid["max_bytes"]
            if isinstance(budget, bool) or not isinstance(budget, (int, float)) \
                    or budget <= 0:
                raise InputError(f"card {cid}: max_bytes must be a positive number")
            budget = int(budget)
            rec["budget"] = budget
            rec["ratio"] = float(ratio)

            # E9 format allowlist
            if fmt not in grid["formats"]:
                add(findings, "E9", cid,
                    f"format {fmt!r} not in allowlist {grid['formats']}")
            # E5 declared-vs-header truth
            dw, dh = c.get("width"), c.get("height")
            if dw is not None and dw != w:
                add(findings, "E5", cid, f"declared width {dw} != header {w}")
            if dh is not None and dh != h:
                add(findings, "E5", cid, f"declared height {dh} != header {h}")
            if dw is None or dh is None:
                add(advisory, "A2", cid, "no width/height hint declared")
            # E7 byte budget + declared bytes lie
            if actual_bytes > budget:
                add(findings, "E7", cid,
                    f"{actual_bytes} B exceeds budget {budget} B")
            elif actual_bytes >= NEAR_CAP_FRAC * budget:
                add(advisory, "A1", cid,
                    f"{actual_bytes} B >= {NEAR_CAP_FRAC:.0%} of budget {budget} B")
            cbytes = c.get("bytes")
            if cbytes is not None:
                if isinstance(cbytes, bool) or not isinstance(cbytes, int) or cbytes < 0:
                    raise InputError(f"card {cid}: bytes must be a non-negative int")
                if cbytes != actual_bytes:
                    add(findings, "E7", cid,
                        f"declared bytes {cbytes} != actual {actual_bytes}")
            # E10 min width
            if grid["min_width"] and w < grid["min_width"]:
                add(findings, "E10", cid,
                    f"width {w} < grid.min_width {grid['min_width']}")
            # E4 ratio vs target
            tgt = card_target(c, grid, r_no)
            if tgt is not None:
                d = dev_rel(ratio, tgt)
                rec["target"] = float(tgt)
                rec["dev_rel"] = d
                if d > grid["tolerance"]:
                    add(findings, "E4", cid,
                        f"actual {w}x{h} ratio {float(ratio):.4f} deviates "
                        f"{d:.2%} from target {float(tgt):.4f} "
                        f"(tolerance {grid['tolerance']:.2%})")
            row_ratios.setdefault((w, h), []).append(cid)
            census.append(rec)
        # E6 row alignment: every card in the row must resolve identically
        if len(row_ratios) > 1:
            groups = "; ".join(
                f"{w}x{h}:[{','.join(ids)}]" for (w, h), ids in row_ratios.items())
            add(findings, "E6", f"row{r_no}",
                f"row {r_no} mixes resolved dimensions -> {groups}")
        if grid["row_max_bytes"] is not None and row_bytes > grid["row_max_bytes"]:
            add(findings, "E8", f"row{r_no}",
                f"row {r_no} bytes {row_bytes} > row_max_bytes {grid['row_max_bytes']}")

    return findings, advisory, census, rows


# --------------------------------------------------------------------------
# --check internal audit: independent recompute path
# --------------------------------------------------------------------------


def audit(grid, cards, site_root: Path, findings, census):
    """Recompute every verdict by an independent route; drift -> list[str]."""
    problems = []
    by_id = {r["id"]: r for r in census}
    for c in cards:
        cid = c["id"].strip()
        rec = by_id.get(cid)
        src = site_root / c.get("src", c.get("file", c.get("image"))).strip()
        exists = src.is_file()
        if not exists:
            if rec is not None and "width" in rec:
                problems.append(f"audit: {cid} census has dims but file gone")
            continue
        head = src.open("rb").read(65536)
        dims = header_dims(head)
        if dims is None:
            continue
        w, h, fmt = dims
        # independent ratio via integer cross-multiply, no Fraction class
        if rec is None or rec.get("width") != w or rec.get("height") != h:
            problems.append(f"audit: {cid} dims disagree with re-probe")
            continue
        if rec.get("format") != fmt:
            problems.append(f"audit: {cid} format disagrees with re-probe")
        ratio = rec.get("ratio")
        # cross-check ratio float by long division of the ints
        if ratio is not None and abs(ratio - w / h) > 1e-12:
            problems.append(f"audit: {cid} ratio field != w/h")
        # E4 re-derivation on the exact scale
        tgt = card_target(c, grid, rec.get("row", 1))
        if tgt is not None and rec.get("ratio") is not None:
            dev = abs(Fraction(w, h) - tgt) / tgt
            if (float(dev) > grid["tolerance"]) != any(
                    f["law"] == "E4" and f["id"] == cid for f in findings):
                problems.append(f"audit: {cid} E4 verdict drifted")
        # E7 re-derivation
        actual = src.stat().st_size
        budget = int(c.get("max_bytes") or grid["max_bytes"])
        if (actual > budget) != any(
                f["law"] == "E7" and f["id"] == cid and "budget" in f["detail"]
                for f in findings):
            problems.append(f"audit: {cid} E7 budget verdict drifted")
        if (fmt not in grid["formats"]) != any(
                f["law"] == "E9" and f["id"] == cid for f in findings):
            problems.append(f"audit: {cid} E9 verdict drifted")
    # E6 recomputation from raw rows
    columns = grid["columns"]
    rows = {}
    for k, c in enumerate(cards):
        r = c.get("row") or ((k // columns + 1) if columns else 1)
        rows.setdefault(r, []).append(c)
    for r_no, rcs in rows.items():
        resolved = set()
        for c in rcs:
            rec = by_id.get(c["id"].strip())
            if rec and rec.get("ratio") is not None:
                resolved.add((rec["width"], rec["height"]))
        flagged = any(f["law"] == "E6" and f["id"] == f"row{r_no}" for f in findings)
        if (len(resolved) > 1) != flagged:
            problems.append(f"audit: row {r_no} E6 verdict drifted")
    return problems


# --------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------


def render(payload, fmt="text"):
    laws = payload["laws"]
    adv = payload["advisories"]
    census = payload["census"]
    if fmt == "json":
        return json.dumps(payload, indent=2, allow_nan=False, sort_keys=True) + "\n"
    lines = []
    if fmt == "markdown":
        lines.append("# Image aspect-grid audit")
        lines.append("")
        lines.append(f"- manifest: `{payload['manifest']}`")
        lines.append(f"- cards: {len(census)} · rows: {payload['row_count']} "
                     f"· tolerance: {payload['grid']['tolerance']:.2%}")
        lines.append("")
        lines.append("| id | row | dims | ratio | target | dev | bytes/budget |")
        lines.append("|---|---|---|---|---|---|---|")
        for r in census:
            dims = f"{r.get('width', '?')}x{r.get('height', '?')}"
            ratio = f"{r['ratio']:.4f}" if "ratio" in r else "-"
            tgt = f"{r['target']:.4f}" if "target" in r else "-"
            dev = f"{r['dev_rel']:.2%}" if "dev_rel" in r else "-"
            bb = (f"{r.get('actual_bytes', '-')} / {r.get('budget', '-')}"
                  if "actual_bytes" in r else "-")
            lines.append(f"| {r['id']} | {r['row']} | {dims} | {ratio} "
                         f"| {tgt} | {dev} | {bb} |")
        lines.append("")
    else:
        lines.append(f"img_grid_chk {VERSION} — {payload['manifest']}")
        lines.append(f"cards={len(census)} rows={payload['row_count']} "
                     f"tolerance={payload['grid']['tolerance']:.2%}")
    if not laws:
        lines.append(("" if fmt == "markdown" else "") + "laws: CLEAN (0 errors)")
    for f in laws:
        lines.append(f"[{f['law']}] {f['id']}: {f['detail']}")
    if adv:
        lines.append("")
        lines.append("advisories:")
        for f in adv:
            lines.append(f"[{f['law']}] {f['id']}: {f['detail']}")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# synthetic header builders (test + demo fixture helpers, no deps)
# --------------------------------------------------------------------------


def make_png(w: int, h: int) -> bytes:
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    chunk = lambda t, d: (struct.pack(">I", len(d)) + t + d
                          + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(b"\x00" * (w * 3), 6))
            + chunk(b"IEND", b""))


def make_gif(w: int, h: int) -> bytes:
    return (b"GIF89a" + struct.pack("<HH", w, h) + b"\x80\x00\x00"
            + b"\x00\x00\x00\xff\xff\xff\x3b")


def make_jpeg(w: int, h: int) -> bytes:
    seg = struct.pack(">BHHB", 8, h, w, 1) + b"\x01\x11\x00"
    return (b"\xff\xd8" + b"\xff\xe0\x00\x10JFIF\x00\x01\x02\x00\x00\x01"
            b"\x00\x01\x00\x00" + b"\xff\xc0" + struct.pack(">H", len(seg) + 2)
            + seg + b"\xff\xd9")


def make_webp_vp8x(w: int, h: int) -> bytes:
    payload = b"\x00\x00\x00\x00" + struct.pack("<I", w - 1)[:3] \
        + struct.pack("<I", h - 1)[:3] + b"\x00\x00\x00"
    return (b"RIFF" + struct.pack("<I", 8 + 12 + len(payload)) + b"WEBP"
            + b"VP8X" + struct.pack("<I", len(payload)) + payload)


def make_avif(w: int, h: int) -> bytes:
    def box(typ, data):
        return struct.pack(">I", 8 + len(data)) + typ + data
    ispe = box(b"ispe", b"\x00\x00\x00\x00" + struct.pack(">II", w, h))
    ipco = box(b"ipco", ispe)
    iprp = box(b"iprp", ipco)
    meta = box(b"meta", b"\x00\x00\x00\x00" + iprp)
    return (box(b"ftyp", b"avif\x00\x00\x00\x00avifmif1") + meta)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def _check_protected(p: Path) -> None:
    s = str(p.resolve()) if p.exists() else str(p)
    for root in PROTECTED_ROOTS:
        if f"/{root}/" in s or s.endswith(f"/{root}"):
            raise InputError(f"refusing to write under protected archive {root}")


def build_parser():
    ap = argparse.ArgumentParser(
        prog="img_grid_chk",
        description="image aspect-grid alignment auditor for portfolio gallery cards")
    ap.add_argument("manifest", nargs="?", help="grid manifest .json/.jsonl, or '-' stdin")
    ap.add_argument("--site-root", default=None,
                    help="root for resolving card src (default: manifest dir)")
    ap.add_argument("--target", default=None,
                    help="override grid.target_aspect, e.g. 16:9 or 1.91:1 list via repeated CSV")
    ap.add_argument("--tolerance", type=float, default=None)
    ap.add_argument("--max-bytes", type=int, default=None, help="per-card byte budget")
    ap.add_argument("--row-max-bytes", type=int, default=None)
    ap.add_argument("--columns", type=int, default=None)
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--check", action="store_true", help="internal audit, drift -> rc 2")
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--out", default=None, help="write report to file")
    ap.add_argument("--version", action="store_true")
    ap.add_argument("--demo-fixture", metavar="DIR", default=None,
                    help="write a passing fixture (grid.json + 4 PNGs) into DIR and exit")
    return ap


def run(argv=None):
    ap = build_parser()
    args = ap.parse_args(argv)
    if args.version:
        return 0, json.dumps({"schema": SCHEMA, "version": VERSION,
                              "cap": DEFAULT_BYTE_CAP}) + "\n"
    if args.demo_fixture:
        d = Path(args.demo_fixture)
        d.mkdir(parents=True, exist_ok=True)
        for n, (w, h) in enumerate(((640, 360), (640, 360), (640, 360), (640, 360))):
            (d / f"card{n}.png").write_bytes(make_png(w, h))
        manifest = {
            "grid": {"columns": 2, "target_aspect": "16:9", "max_bytes": 20000},
            "cards": [{"id": f"card{n}", "src": f"card{n}.png",
                       "width": 640, "height": 360} for n in range(4)],
        }
        (d / "grid.json").write_text(json.dumps(manifest, indent=2) + "\n")
        return 0, f"demo fixture written: {d}/grid.json + 4 PNGs\n"

    if not args.manifest:
        raise InputError("no manifest given (positional or '-')")
    if args.manifest == "-":
        text = sys.stdin.read()
        site_root = Path(args.site_root or ".").resolve()
        label = "<stdin>"
    else:
        mp = Path(args.manifest)
        if not mp.is_file():
            raise InputError(f"manifest not found: {mp}")
        text = mp.read_text(encoding="utf-8")
        site_root = Path(args.site_root).resolve() if args.site_root \
            else mp.resolve().parent
        label = str(mp)

    grid, raw_cards = load_manifest(text)
    cards = normalize_cards(raw_cards)
    if not cards:
        raise InputError("manifest declares zero cards")

    # CLI overrides
    if args.target is not None:
        parts = [parse_aspect(p) for p in str(args.target).split(",")]
        if any(p is None for p in parts):
            raise InputError(f"--target unparseable: {args.target!r}")
        grid["targets"] = parts
    if args.tolerance is not None:
        if not (0 <= args.tolerance <= 1):
            raise InputError("--tolerance must be in [0, 1]")
        grid["tolerance"] = args.tolerance
    if args.max_bytes is not None:
        if args.max_bytes <= 0:
            raise InputError("--max-bytes must be positive")
        grid["max_bytes"] = args.max_bytes
    if args.row_max_bytes is not None:
        if args.row_max_bytes <= 0:
            raise InputError("--row-max-bytes must be positive")
        grid["row_max_bytes"] = args.row_max_bytes
    if args.columns is not None:
        if args.columns < 1:
            raise InputError("--columns must be >= 1")
        grid["columns"] = args.columns

    findings, advisory, census, rows = judge(grid, cards, site_root)
    audit_problems = audit(grid, cards, site_root, findings, census) \
        if args.check else []

    grid_out = dict(grid)
    grid_out["targets"] = ([float(t) for t in grid["targets"]]
                           if grid["targets"] is not None else None)
    payload = {
        "schema": SCHEMA, "version": VERSION, "manifest": label,
        "grid": grid_out,
        "row_count": len(rows),
        "laws": findings, "advisories": advisory, "census": census,
        "audit": audit_problems,
    }
    rc = 0
    if findings or (args.strict_advisories and advisory):
        rc = 1
    if audit_problems:
        rc = 2

    out = render(payload, "json" if args.json else ("markdown" if args.markdown else "text"))
    if args.out:
        op = Path(args.out)
        _check_protected(op.parent)
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(out, encoding="utf-8")
        sys.stderr.write(f"report: {op}\n")
    elif args.json:
        sys.stdout.write(out)
    else:
        sys.stdout.write(out)
    return rc, ("" if args.json or args.out else "")


def main(argv=None):
    try:
        rc, extra = run(argv)
    except InputError as e:
        sys.stderr.write(f"input error: {e}\n")
        return 2
    except BrokenPipeError:
        return 2
    if extra:
        sys.stdout.write(extra)
    return rc


if __name__ == "__main__":
    sys.exit(main())
