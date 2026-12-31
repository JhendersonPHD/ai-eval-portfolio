#!/usr/bin/env python3
"""Viewport contact-sheet HTML CLI (manifest JSON -> single-file HTML).

Standalone, stdlib-only, offline, deterministic: reads a synthetic
desktop/tablet/mobile screenshot manifest and renders ONE clean
side-by-side HTML review sheet — every entry a section, every viewport a
figure in a FIXED desktop -> tablet -> mobile column order, images either
referenced from the manifest or SYNTHESISED as flat placeholder PNGs
(stdlib zlib/struct writer) when the manifest declares no src. Zero CDN,
zero JS, zero external references; responsive via one media query
(3-up grid >= 900px, stacked 1-column below).

Accepted input schema (``l3-portfolio/viewport-contact-sheet/v1``)::

    {
      "title": "...",                 # optional; default below
      "entries": [                    # required, non-empty, input order
        {
          "id":    "home",            # required non-empty slug
          "label": "Homepage",        # required non-empty display name
          "viewports": {              # required; keys from VIEWPORT_ORDER
            "desktop": {"width": 1440, "height": 900,
                        "src": "runs/x/home_desktop.png"},  # src OPTIONAL
            "tablet":  {...}, "mobile": {...}
          }
        }
      ]
    }

``width``/``height`` are positive ints (bools REJECTED). A missing viewport
key, an unknown viewport key, a non-int or non-positive dimension, a
non-string src, or a bad entry/label/id are violations (fail-closed: an
unjudgeable entry is a defect, never a silent pass). ``src`` may be null to
request a synthesised flat placeholder PNG written next to the output.

Laws (pinned by test_viewport_contact_sheet_pins.py):
  - COLUMN-ORDER law: within every entry the three figures render in the
    FIXED order desktop, tablet, mobile — never input/hash order.
  - ENTRY-ORDER law: sections keep FIRST-APPEARANCE input order.
  - ALT law: every <img> carries non-empty alt naming the label, viewport
    and declared dimensions ("Homepage — desktop 1440x900").
  - PLACEHOLDER law: a null/absent src writes a deterministic flat-colour
    PNG (one colour per viewport) at the DECLARED pixel size (capped at
    4096 px per side for encode cost); IHDR dimensions must equal the
    manifest's for any declared size under the cap.
  - SELF-CONTRAST law: the sheet's own text palette (fg/muted on the page
    background) is judged by the module's WCAG luminance maths and must
    pass AA 4.5:1 — a review sheet cannot fail its own law.
  - RESPONSIVE law: <meta name="viewport"> present; exactly one @media
    block; below it the grid collapses to a single column.
  - ZERO-EXTERNAL law: no "http://" or "https://" anywhere in the output.
  - Determinism: no wall-clock field; re-running on the same input is
    byte-identical (placeholders included).
  - rc law (house): 0 = rendered clean, 2 = violations, 1 = IO/CLI error.

Search grounding (search_hub web 2026-12-23, cached): viewport-size guides
(screenshotly.app/blog/choose-screenshot-viewport, screenshotapi.net
/docs/renderScreenshot/viewport-and-full-page-screenshot) agree the
desktop/tablet/mobile triple is the canonical responsive-capture set and
that captions must carry the captured viewport size — mirrored in the
figcaption law.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import zlib
from pathlib import Path

VIEWPORT_ORDER = ("desktop", "tablet", "mobile")
VIEWPORT_COLOURS = {"desktop": "#6cb6ff", "tablet": "#ff9e00",
                    "mobile": "#7ee787"}

PAGE_BG = "#ffffff"
PAGE_FG = "#1a2333"
PAGE_MUTED = "#5a6b81"
PAGE_RULE = "#d7dee8"
PAGE_CHIP = "#eef3f9"

DEFAULT_TITLE = "Viewport contact sheet"

SCHEMA = "l3-portfolio/viewport-contact-sheet/v1"


# --------------------------------------------------------------------------
# WCAG maths (same formulae as tools/theme_contrast_matrix_svg.py)
# --------------------------------------------------------------------------

def parse_hex(value: str) -> tuple[int, int, int] | None:
    if not isinstance(value, str) or value.strip().lstrip("#") == "":
        return None
    h = value.strip().lstrip("#")
    if len(h) not in (3, 6) or any(c not in "0123456789abcdefABCDEF"
                                   for c in h):
        return None
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def relative_luminance(rgb: tuple[int, int, int]) -> float:
    def lin(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    la, lb = relative_luminance(a), relative_luminance(b)
    lighter, darker = max(la, lb), min(la, lb)
    return (lighter + 0.05) / (darker + 0.05)


# --------------------------------------------------------------------------
# Placeholder PNG writer (stdlib only, deterministic)
# --------------------------------------------------------------------------

def png_bytes(rgb: tuple[int, int, int], width: int, height: int) -> bytes:
    """Flat-colour RGB PNG at width x height (capped at 4096 px per side)."""
    w = max(1, min(width, 4096))
    h = max(1, min(height, 4096))
    raw = bytearray()
    row = bytes(rgb) * w
    for _ in range(h):
        raw.append(0)          # filter type 0 (None)
        raw += row
    def chunk(tag: bytes, data: bytes) -> bytes:
        body = tag + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def png_size(data: bytes) -> tuple[int, int]:
    """Read (width, height) back from a PNG's IHDR."""
    w, h = struct.unpack(">II", data[16:24])
    return int(w), int(h)


# --------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------

def _pos_int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v > 0


def load_entries(doc: object) -> tuple[list[dict], list[dict]]:
    """Return (entries, violations); entries keep input order."""
    entries: list[dict] = []
    violations: list[dict] = []
    if not isinstance(doc, dict):
        return [], [{"kind": "bad_document", "name": "-",
                     "detail": "top-level JSON must be an object"}]
    raw = doc.get("entries")
    if not isinstance(raw, list) or not raw:
        return [], [{"kind": "bad_entries", "name": "-",
                     "detail": "entries must be a non-empty list"}]
    seen: set[str] = set()
    for i, entry in enumerate(raw):
        label = f"entries[{i}]"
        if not isinstance(entry, dict):
            violations.append({"kind": "bad_record", "name": label,
                               "detail": "entry is not an object"})
            continue
        sid = entry.get("id")
        slabel = entry.get("label")
        if not isinstance(sid, str) or not sid.strip():
            violations.append({"kind": "bad_id", "name": label,
                               "detail": "id must be a non-empty string"})
            continue
        sid = sid.strip()
        if sid in seen:
            violations.append({"kind": "duplicate_id", "name": sid,
                               "detail": "entry id appears twice; FIRST wins"})
            continue
        if not isinstance(slabel, str) or not slabel.strip():
            violations.append({"kind": "bad_label", "name": sid,
                               "detail": "label must be a non-empty string"})
            continue
        slabel = slabel.strip()
        vps = entry.get("viewports")
        if not isinstance(vps, dict):
            violations.append({"kind": "bad_viewports", "name": sid,
                               "detail": "viewports must be an object"})
            continue
        for key in vps:
            if key not in VIEWPORT_ORDER:
                violations.append({"kind": "unknown_viewport", "name": sid,
                                   "detail": f"unknown viewport {key!r}"})
        resolved: dict[str, dict] = {}
        for vp in VIEWPORT_ORDER:
            spec = vps.get(vp)
            if spec is None:
                violations.append({"kind": "missing_viewport", "name": sid,
                                   "detail": f"viewport {vp} absent"})
                continue
            if not isinstance(spec, dict):
                violations.append({"kind": "bad_viewport_spec", "name": sid,
                                   "detail": f"viewport {vp} not an object"})
                continue
            w, h = spec.get("width"), spec.get("height")
            if not (_pos_int(w) and _pos_int(h)):
                violations.append({"kind": "bad_dimensions", "name": sid,
                                   "detail": f"viewport {vp} needs positive "
                                             f"int width/height"})
                continue
            src = spec.get("src")
            if src is not None and not isinstance(src, str):
                violations.append({"kind": "bad_src", "name": sid,
                                   "detail": f"viewport {vp} src not a string"})
                continue
            resolved[vp] = {"width": w, "height": h,
                            "src": src.strip() if isinstance(src, str)
                            and src.strip() else None}
        seen.add(sid)
        if not resolved:
            violations.append({"kind": "no_valid_viewports", "name": sid,
                               "detail": "no parsable viewport remains"})
            continue
        entries.append({"id": sid, "label": slabel, "viewports": resolved})
    return entries, violations


# --------------------------------------------------------------------------
# HTML rendering
# --------------------------------------------------------------------------

def _esc(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


CSS = f"""
:root {{ color-scheme: light; }}
body {{ margin: 0; background: {PAGE_BG}; color: {PAGE_FG};
  font: 15px/1.5 -apple-system, "Segoe UI", Roboto, "DejaVu Sans",
  Verdana, sans-serif; }}
header, main {{ max-width: 1200px; margin: 0 auto; padding: 16px; }}
h1 {{ font-size: 22px; margin: 8px 0 4px; }}
p.sub {{ color: {PAGE_MUTED}; margin: 0 0 16px; }}
section.entry {{ border-top: 1px solid {PAGE_RULE}; padding: 12px 0; }}
section.entry h2 {{ font-size: 17px; margin: 0 0 4px; }}
p.meta {{ color: {PAGE_MUTED}; margin: 0 0 10px; font-size: 13px; }}
.grid {{ display: grid; gap: 12px; grid-template-columns: 1fr; }}
@media (min-width: 900px) {{
  .grid {{ grid-template-columns: repeat(3, 1fr); }}
}}
figure {{ margin: 0; border: 1px solid {PAGE_RULE}; border-radius: 8px;
  background: {PAGE_CHIP}; overflow: hidden; }}
figure img {{ display: block; width: 100%; height: auto;
  background: {PAGE_BG}; }}
figcaption {{ padding: 6px 8px; font-size: 12.5px; color: {PAGE_FG};
  border-top: 1px solid {PAGE_RULE}; }}
figcaption .vp {{ font-weight: 700; text-transform: capitalize; }}
footer {{ max-width: 1200px; margin: 0 auto; padding: 8px 16px 24px;
  color: {PAGE_MUTED}; font-size: 12.5px; }}
"""


def render_html(title: str, entries: list[dict]) -> str:
    parts: list[str] = []
    add = parts.append
    add("<!DOCTYPE html>")
    add('<html lang="en">')
    add("<head>")
    add('<meta charset="utf-8">')
    add('<meta name="viewport" content="width=device-width, '
        'initial-scale=1">')
    add(f"<title>{_esc(title)}</title>")
    add(f"<style>{CSS}</style>")
    add("</head>")
    add("<body>")
    add("<header>")
    add(f"<h1>{_esc(title)}</h1>")
    add('<p class="sub">Desktop / tablet / mobile screenshots side by '
        "side. Columns are fixed in that order; placeholders are flat "
        "synthetic captures when the manifest declares no src.</p>")
    add("</header>")
    add("<main>")
    for entry in entries:
        add(f'<section class="entry" id="{_esc(entry["id"])}">')
        add(f"<h2>{_esc(entry['label'])}</h2>")
        dims = ", ".join(
            f"{vp} {entry['viewports'][vp]['width']}x"
            f"{entry['viewports'][vp]['height']}"
            for vp in VIEWPORT_ORDER if vp in entry["viewports"])
        add(f'<p class="meta">id: {_esc(entry["id"])} &middot; {dims}</p>')
        add('<div class="grid">')
        for vp in VIEWPORT_ORDER:                       # COLUMN-ORDER law
            spec = entry["viewports"].get(vp)
            if spec is None:
                continue
            src = spec["src"] or f"{entry['id']}__{vp}.png"
            alt = (f"{entry['label']} — {vp} "
                   f"{spec['width']}x{spec['height']}")
            add("<figure>")
            add(f'<img src="{_esc(src)}" alt="{_esc(alt)}" '
                f'width="{spec["width"]}" height="{spec["height"]}">')
            add(f"<figcaption><span class=\"vp\">{vp}</span> — "
                f"{spec['width']}&times;{spec['height']} px"
                + ("" if spec["src"] else " (synthetic placeholder)")
                + "</figcaption>")
            add("</figure>")
        add("</div>")
        add("</section>")
    add("</main>")
    add("<footer>Viewport contact sheet — zero CDN, zero JS, single "
        "file. Generated from the manifest; placeholders synthesised "
        "with stdlib zlib PNG.</footer>")
    add("</body>")
    add("</html>")
    return "\n".join(parts) + "\n"


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Render a desktop/tablet/mobile screenshot manifest "
                    "as a side-by-side HTML contact sheet.")
    ap.add_argument("--input", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path,
                    help="destination HTML path; placeholders are written "
                         "NEXT TO it")
    ap.add_argument("--title", default=None)
    args = ap.parse_args(argv)

    try:
        doc = json.loads(args.input.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(f"error: input not found: {args.input}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as exc:
        print(f"error: malformed JSON: {exc}", file=sys.stderr)
        return 1

    entries, violations = load_entries(doc)
    if not entries:
        for v in sorted(violations, key=lambda v: (v["kind"], v["name"])):
            print(f"{v['kind']}: {v['name']} — {v['detail']}", file=sys.stderr)
        return 2

    title = (args.title or
             (doc.get("title") if isinstance(doc.get("title"), str)
              else DEFAULT_TITLE))

    # PLACEHOLDER law: synthesise flat PNGs for null-src viewports.
    for entry in entries:
        for vp in VIEWPORT_ORDER:
            spec = entry["viewports"].get(vp)
            if spec is not None and spec["src"] is None:
                rgb = parse_hex(VIEWPORT_COLOURS[vp])
                assert rgb is not None
                path = args.out.parent / f"{entry['id']}__{vp}.png"
                path.write_bytes(png_bytes(rgb, spec["width"],
                                           spec["height"]))

    html = render_html(title, entries)
    try:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(html, encoding="utf-8")
    except OSError as exc:
        print(f"error: IO: {exc}", file=sys.stderr)
        return 1

    if violations:
        for v in sorted(violations, key=lambda v: (v["kind"], v["name"])):
            print(f"{v['kind']}: {v['name']} — {v['detail']}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())