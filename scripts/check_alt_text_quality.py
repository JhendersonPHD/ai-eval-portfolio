#!/usr/bin/env python3
"""check_alt_text_quality.py — non-decorative ``<img>`` ALT-TEXT QUALITY,
declared-vs-intrinsic DIMENSIONS, and LOCAL PATH audit (HTML -> MD + JSON).

Pure stdlib (``html.parser`` + ``struct`` + ``pathlib`` + ``json`` + ``re``),
read-only, offline: no network, no browser, no third-party parser, no image
library. Intrinsic dimensions are decoded from the file header bytes only
(PNG IHDR, JPEG SOF, GIF LSD, WebP VP8/VP8L/VP8X, SVG width/height).

Scope and DIVERGENCE from the existing image auditors (stated because the
overlap is real and partial):

* ``scripts/check_accessibility_labels.py`` (W326) owns alt PRESENCE: A1
  fires ``img_alt_missing`` / ``img_alt_blank`` and explicitly passes
  ``alt=""`` as legal decorative. It never judges WHAT the alt says — no
  length bound, no filename-derived text, no redundant prefix, no duplicate
  alt, no placeholder vocabulary.
* ``scripts/check_html_media.py`` (W58) owns the layout laws: R1 dimension
  attributes, R3 responsiveness, R4 declared-ratio vs intrinsic RATIO. It
  has no alt-text law at all.
* ``scripts/check_page_weight.py`` (W257) owns image BYTES and intrinsic
  pixels for a weight budget, not alt text.

The NEW surface this module owns is the alt-text CONTENT axis (Q1–Q7), the
decorative-intent declaration (D1), local path resolution (P1–P3), and the
declared-box vs intrinsic-box comparison in PIXELS with an upscale law
(M1–M3) — W58 judges only the ratio, so a 2x-oversized declared box on a
correct-ratio image passes there and fails here.

Decorative classification
-------------------------
An ``<img>`` is DECORATIVE, and exempt from every Q law, when it carries
``alt=""`` (empty after strip), ``role="presentation"``/``"none"``, or
``aria-hidden="true"``. Everything else is non-decorative and must carry a
descriptive alt. A decorative image that does not also declare its intent
via role/aria-hidden is reported as D1 (advisory) — WCAG permits the bare
``alt=""``, this only makes the intent explicit.

Laws
----
Q1 ``alt_missing``            non-decorative ``<img>`` with no ``alt``.
Q2 ``alt_too_short``          non-empty alt shorter than
                              ``--min-alt-chars`` (default 15). A one-word
                              alt rarely conveys a chart's finding.
Q3 ``alt_too_long``           alt longer than ``--max-alt-chars``
                              (default 125). Screen readers announce it
                              verbatim; past ~125 characters it belongs in a
                              caption or ``<figcaption>``.
Q4 ``alt_redundant_prefix``  alt starts with "image of", "picture of",
                              "photo of", "graphic of", "screenshot of",
                              "icon of" — the role is already announced.
Q5 ``alt_is_filename``        alt is derived from the ``src`` basename
                              (stem words, extension, or the raw path).
Q6 ``alt_duplicate``          the same non-empty alt used by >1 image on
                              ONE page — two different images cannot have
                              the same description.
Q7 ``alt_placeholder``        alt is a placeholder token ("image", "photo",
                              "placeholder", "todo", "tbd", "alt", "n/a",
                              "untitled", "test").
D1 ``decorative_undeclared``  ``alt=""`` without ``role=presentation|none``
                              or ``aria-hidden=true`` (advisory).
P1 ``src_missing``            no ``src`` and no ``srcset``.
P2 ``src_unresolved``         a local ``src``/``srcset`` entry with no file
                              under the site root.
P3 ``src_remote``             an ``http(s)``/protocol-relative ``src``
                              (advisory: the page depends on a host this
                              repo cannot verify).
M1 ``dimensions_missing``     non-decorative ``<img>`` with no usable
                              ``width``/``height`` pair and no inline
                              ``aspect-ratio`` reservation.
M2 ``dimensions_mismatch``    declared ``width``/``height`` disagree with
                              the decoded intrinsic size by more than
                              ``--dim-tolerance`` (default 2 px) on either
                              axis.
M3 ``dimensions_upscaled``    declared box larger than the intrinsic box by
                              more than ``--upscale-factor`` (default 1.5)
                              on both axes — a blurry render.

``data:`` URIs are never resolved on disk and never counted as broken; their
intrinsic size is not decoded (no M2/M3), their alt laws still apply.
Findings are sorted by (page, law, detail); the payload carries no clock and
no randomness, so two runs are byte-identical.

Payload schema: l3-portfolio/alt-text-quality/v1
Exit codes: 0 clean · 1 findings · 2 usage / IO error.
"""
from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote, urlsplit

SCHEMA = "l3-portfolio/alt-text-quality/v1"

DEFAULT_MIN_ALT_CHARS = 15
DEFAULT_MAX_ALT_CHARS = 125
DEFAULT_DIM_TOLERANCE = 2
DEFAULT_UPSCALE_FACTOR = 1.5

REDUNDANT_PREFIX_RE = re.compile(
    r"^\s*(an?\s+)?(image|picture|photo|photograph|graphic|screenshot|icon|"
    r"thumbnail|diagram)\s+(of|showing|with)\b", re.I)
PLACEHOLDERS = {"image", "photo", "picture", "placeholder", "todo", "tbd",
                "alt", "n/a", "na", "untitled", "test", "img", "graphic"}
ASPECT_RE = re.compile(r"aspect-ratio", re.I)
REMOTE_PREFIXES = ("http://", "https://", "//")


def _px(value: Optional[str]) -> Optional[float]:
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(?:px)?\s*$", value or "", re.I)
    return float(m.group(1)) if m else None


def _local_ref(ref: str) -> Optional[str]:
    """Site-relative path for a local reference, else None."""
    ref = (ref or "").strip()
    if not ref or ref.startswith(("#", "data:", "mailto:", "javascript:")):
        return None
    if ref.lower().startswith(REMOTE_PREFIXES):
        return None
    parts = urlsplit(ref)
    if parts.scheme:
        return None
    return unquote(parts.path or ref) or None


def _is_remote(ref: str) -> bool:
    ref = (ref or "").strip().lower()
    return ref.startswith(REMOTE_PREFIXES)


def intrinsic_size(path: Path) -> Optional[Tuple[int, int]]:
    """(width, height) in px decoded from the file header, or None."""
    try:
        head = path.read_bytes()[:4096]
    except OSError:
        return None
    if head.startswith(b"\x89PNG\r\n\x1a\n") and len(head) >= 24:
        w, h = struct.unpack(">II", head[16:24])
        return (w, h)
    if head[:6] in (b"GIF87a", b"GIF89a") and len(head) >= 10:
        w, h = struct.unpack("<HH", head[6:10])
        return (w, h)
    if head.startswith(b"\xff\xd8"):
        i = 2
        while i + 9 < len(head):
            if head[i] != 0xFF:
                i += 1
                continue
            marker = head[i + 1]
            if marker in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack(">HH", head[i + 5:i + 9])
                return (w, h)
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            seglen = int.from_bytes(head[i + 2:i + 4], "big")
            i += 2 + seglen
        return None
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        chunk = head[12:16]
        if chunk == b"VP8 " and len(head) >= 30:
            w, h = struct.unpack("<HH", head[26:30])
            return (w & 0x3FFF, h & 0x3FFF)
        if chunk == b"VP8L" and len(head) >= 25:
            bits = int.from_bytes(head[21:25], "little")
            return ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
        if chunk == b"VP8X" and len(head) >= 30:
            w = int.from_bytes(head[24:27], "little") + 1
            h = int.from_bytes(head[27:30], "little") + 1
            return (w, h)
        return None
    if path.suffix.lower() == ".svg":
        text = head.decode("utf-8", errors="ignore")
        wm = re.search(r"\bwidth=[\"'](\d+(?:\.\d+)?)", text, re.I)
        hm = re.search(r"\bheight=[\"'](\d+(?:\.\d+)?)", text, re.I)
        if wm and hm:
            return (int(float(wm.group(1))), int(float(hm.group(1))))
        vb = re.search(r"\bviewBox=[\"']\s*[\d.-]+[\s,]+[\d.-]+[\s,]+"
                       r"([\d.]+)[\s,]+([\d.]+)", text, re.I)
        if vb:
            return (int(float(vb.group(1))), int(float(vb.group(2))))
    return None


class _Doc(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.imgs: List[Dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag.lower() == "img":
            self.imgs.append({k.lower(): (v if v is not None else "")
                              for k, v in attrs})

    def handle_startendtag(self, tag: str, attrs) -> None:
        self.handle_starttag(tag, attrs)


def _decorative(attrs: Dict[str, str]) -> bool:
    alt = attrs.get("alt")
    role = (attrs.get("role") or "").lower()
    if alt is not None and not alt.strip():
        return True
    if role in ("presentation", "none"):
        return True
    return (attrs.get("aria-hidden") or "").lower() == "true"


def _srcset_refs(value: str) -> List[str]:
    out = []
    for part in (value or "").split(","):
        part = part.strip()
        if part:
            out.append(part.split()[0])
    return out


def _filenameish(alt: str, refs: List[str]) -> Optional[str]:
    """Return the ref whose basename the alt appears to be derived from."""
    norm_alt = re.sub(r"[^a-z0-9]+", " ", alt.lower()).strip()
    for ref in refs:
        base = unquote(urlsplit(ref).path.rsplit("/", 1)[-1])
        stem = base.rsplit(".", 1)[0]
        if not stem:
            continue
        stem_words = re.sub(r"[^a-z0-9]+", " ", stem.lower()).strip()
        if norm_alt == stem_words or norm_alt == base.lower() \
                or norm_alt == ref.lower() or norm_alt == stem_words.replace(" ", ""):
            return ref
    return None


def audit_page(page: Path, site: Path, *,
               min_alt_chars: int = DEFAULT_MIN_ALT_CHARS,
               max_alt_chars: int = DEFAULT_MAX_ALT_CHARS,
               dim_tolerance: int = DEFAULT_DIM_TOLERANCE,
               upscale_factor: float = DEFAULT_UPSCALE_FACTOR) -> Dict[str, Any]:
    doc = _Doc()
    doc.feed(page.read_text(encoding="utf-8"))
    page_dir = page.parent
    try:
        rel_page = page.resolve().relative_to(site.resolve()).as_posix()
    except ValueError:
        rel_page = page.as_posix()

    findings: List[Dict[str, str]] = []

    def add(law: str, element: str, detail: str) -> None:
        findings.append({"page": rel_page, "law": law,
                         "element": element, "detail": detail})

    alt_owners: Dict[str, List[str]] = defaultdict(list)
    decorative = 0
    for ordinal, a in enumerate(doc.imgs):
        src = a.get("src", "")
        refs = ([src] if src else []) + _srcset_refs(a.get("srcset", ""))
        element = f"img[{ordinal}] src={(src or '(none)')[:70]}"
        is_decorative = _decorative(a)
        if is_decorative:
            decorative += 1
            if (a.get("alt") is not None and not a.get("alt").strip()
                    and (a.get("role") or "").lower() not in ("presentation", "none")
                    and (a.get("aria-hidden") or "").lower() != "true"):
                add("D1", element,
                    'alt="" without role=presentation|none or aria-hidden=true '
                    "— decorative intent is legal but undeclared")

        # -- P laws (apply to every img, decorative or not) -------------
        if not refs:
            add("P1", element, "<img> has neither src nor srcset")
        for ref in refs:
            if _is_remote(ref):
                add("P3", element, f"remote reference not verifiable here: {ref[:70]}")
                continue
            local = _local_ref(ref)
            if local is None:
                continue  # data: / anchor
            target = (site / local.lstrip("/")) if local.startswith("/") \
                else (page_dir / local)
            if not target.is_file():
                add("P2", element, f"local reference has no file: {local[:70]}")

        if is_decorative:
            continue

        # -- Q laws -----------------------------------------------------
        alt = a.get("alt")
        if alt is None:
            add("Q1", element, "non-decorative <img> has no alt attribute")
        else:
            text = " ".join(alt.split())
            if text.lower().strip(" .") in PLACEHOLDERS:
                add("Q7", element, f"alt is a placeholder token: {text!r}")
            if len(text) < min_alt_chars:
                add("Q2", element,
                    f"alt is {len(text)} chars < {min_alt_chars}: {text[:80]!r}")
            if len(text) > max_alt_chars:
                add("Q3", element,
                    f"alt is {len(text)} chars > {max_alt_chars}: {text[:80]!r}…")
            if REDUNDANT_PREFIX_RE.match(text):
                add("Q4", element,
                    f"alt starts with a role word the screen reader already "
                    f"announces: {text[:60]!r}")
            hit = _filenameish(text, refs)
            if hit is not None:
                add("Q5", element,
                    f"alt is derived from the file name ({hit[:60]}): {text[:60]!r}")
            if text:
                alt_owners[text.lower()].append(element)

        # -- M laws -----------------------------------------------------
        w = _px(a.get("width"))
        h = _px(a.get("height"))
        reserved = (w is not None and h is not None) or \
            bool(ASPECT_RE.search(a.get("style", "")))
        if not reserved:
            add("M1", element,
                f"width={a.get('width') or None} height={a.get('height') or None} "
                "and no inline aspect-ratio reserve")
        local = _local_ref(src) if src else None
        if w is None or h is None or local is None:
            continue
        target = (site / local.lstrip("/")) if local.startswith("/") \
            else (page_dir / local)
        if not target.is_file():
            continue
        size = intrinsic_size(target)
        if size is None:
            continue
        iw, ih = size
        if abs(w - iw) > dim_tolerance or abs(h - ih) > dim_tolerance:
            add("M2", element,
                f"declared {w:g}x{h:g} != intrinsic {iw}x{ih} "
                f"(tolerance {dim_tolerance}px)")
        if w > iw * upscale_factor and h > ih * upscale_factor:
            add("M3", element,
                f"declared {w:g}x{h:g} upscales the intrinsic {iw}x{ih} by "
                f">{upscale_factor}x on both axes")

    for alt_key, owners in sorted(alt_owners.items()):
        if len(owners) > 1:
            for element in owners:
                add("Q6", element,
                    f"alt {alt_key[:60]!r} is used by {len(owners)} images on "
                    "this page")

    findings.sort(key=lambda f: (f["page"], f["law"], f["element"], f["detail"]))
    return {"page": rel_page, "images": len(doc.imgs),
            "decorative": decorative,
            "non_decorative": len(doc.imgs) - decorative,
            "findings": findings}


def audit_site(site: Path, pages: Optional[List[Path]] = None, **kw) -> Dict[str, Any]:
    if pages is None:
        pages = sorted(site.rglob("*.html"))
    rows = [audit_page(p, site, **kw) for p in pages]
    rows.sort(key=lambda r: r["page"])
    findings: List[Dict[str, str]] = []
    for row in rows:
        findings.extend(row["findings"])
    findings.sort(key=lambda f: (f["page"], f["law"], f["element"], f["detail"]))
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    return {
        "schema": SCHEMA,
        "site": str(site),
        "budgets": {
            "min_alt_chars": kw.get("min_alt_chars", DEFAULT_MIN_ALT_CHARS),
            "max_alt_chars": kw.get("max_alt_chars", DEFAULT_MAX_ALT_CHARS),
            "dim_tolerance": kw.get("dim_tolerance", DEFAULT_DIM_TOLERANCE),
            "upscale_factor": kw.get("upscale_factor", DEFAULT_UPSCALE_FACTOR),
        },
        "pages_audited": len(rows),
        "images_audited": sum(r["images"] for r in rows),
        "decorative_images": sum(r["decorative"] for r in rows),
        "non_decorative_images": sum(r["non_decorative"] for r in rows),
        "pages": rows,
        "findings": findings,
        "finding_count": len(findings),
        "by_law": dict(sorted(by_law.items())),
        "clean": not findings,
    }


def render_md(payload: Dict[str, Any]) -> str:
    b = payload["budgets"]
    lines = [
        "# Alt-text quality & image path audit",
        "",
        f"- site: `{payload['site']}`",
        f"- pages audited: {payload['pages_audited']}",
        f"- images audited: {payload['images_audited']} "
        f"({payload['non_decorative_images']} non-decorative, "
        f"{payload['decorative_images']} decorative)",
        f"- bounds: alt {b['min_alt_chars']}–{b['max_alt_chars']} chars · "
        f"dimension tolerance {b['dim_tolerance']}px · upscale "
        f"{b['upscale_factor']}x",
        f"- findings: {payload['finding_count']}",
        "",
        "| law | count |",
        "|---|---|",
    ]
    for law, count in payload["by_law"].items():
        lines.append(f"| `{law}` | {count} |")
    lines += ["", "## Findings", ""]
    if not payload["findings"]:
        lines.append("- none")
    for f in payload["findings"]:
        lines.append(f"- `{f['law']}` — **{f['page']}** {f['element']}: "
                     f"{f['detail']}")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="non-decorative <img> alt-text quality, dimension and "
                    "local-path auditor (HTML -> MD)")
    ap.add_argument("--site", default=None, help="site dir (default: ../site)")
    ap.add_argument("--page", default=None,
                    help="audit ONE page (relative to --site) instead of a sweep")
    ap.add_argument("--min-alt-chars", type=int, default=DEFAULT_MIN_ALT_CHARS)
    ap.add_argument("--max-alt-chars", type=int, default=DEFAULT_MAX_ALT_CHARS)
    ap.add_argument("--dim-tolerance", type=int, default=DEFAULT_DIM_TOLERANCE)
    ap.add_argument("--upscale-factor", type=float,
                    default=DEFAULT_UPSCALE_FACTOR)
    ap.add_argument("--json", action="store_true", help="JSON payload on stdout")
    ap.add_argument("--md-out", default=None, help="write the Markdown report here")
    ap.add_argument("--json-out", default=None, help="write the JSON payload here")
    args = ap.parse_args(argv)

    repo = Path(__file__).resolve().parent.parent
    site = Path(args.site) if args.site else repo / "site"
    try:
        if not site.is_dir():
            raise OSError(f"site dir not found: {site}")
        pages = [site / args.page] if args.page else None
        payload = audit_site(
            site, pages,
            min_alt_chars=args.min_alt_chars,
            max_alt_chars=args.max_alt_chars,
            dim_tolerance=args.dim_tolerance,
            upscale_factor=args.upscale_factor)
    except OSError as exc:
        print(f"IO error: {exc}", file=sys.stderr)
        return 2
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(payload), encoding="utf-8")
    print(json.dumps(payload, indent=1) if args.json else render_md(payload))
    return 0 if payload["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
