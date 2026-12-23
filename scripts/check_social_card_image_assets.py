#!/usr/bin/env python3
"""check_social_card_image_assets.py — social-card IMAGE ASSET auditor
(wave 237, mm4_ci_portfolio, 2026-12-23).

Stdlib only, read-only, deterministic, fail-closed. Answers one question per
page: **does the image a social crawler will actually fetch exist on disk, and
is it shaped like a card?**

Scope split (no duplicated ownership — each tag fact has exactly one owner):

* ``scripts/check_open_graph_meta.py`` (W293) — og tag PRESENCE + non-empty.
* ``scripts/check_og_twitter_meta.py`` (FT5 W343) — M1/M2/M3 presence and
  ``twitter:card`` validity; M3 only proves the card *names* an image.
* ``scripts/check_og_canonical_parity.py`` (W327) — P5 proves ``og:image`` is
  an absolute SITE_BASE URL whose path exists on disk. It reads **no pixel**:
  a 1x1 tracking GIF passes P5.
* ``scripts/check_social_card_parity.py`` (W170) — T4/T5/T8/T10 cross-namespace
  og-vs-twitter agreement on the URL STRING.
* ``tools/og_image_budget.py`` (W353) — ratio/byte/format laws over a
  **synthetic hand-authored manifest** (``--manifest`` required); it never
  opens the site and never opens an image file.
* ``tools/check_og_card_lengths.py`` — text-length laws for the same cards.

This CLI owns the gap none of them covers: the **decoded pixels and bytes of
the asset each card tag points at**, judged against the card type the page
declares. It reuses ``intrinsic_size`` from ``check_image_crop_fit.py`` (W173)
by unique ``importlib`` spec rather than re-implementing a header parser.

Card-type law (X developer docs, read 2026-12-23):

* ``summary_large_image`` — ratio 2:1; min 300x157; max 4096x4096.
* ``summary``              — ratio 1:1; min 144x144; max 4096x4096.
* every card image — under 5 MB; JPG/PNG/WEBP/GIF; **SVG is not supported**.
* 1200x630 (1.91:1) is the Meta/Open Graph default and is what this site ships
  for large cards; X crops it to 2:1, trimming ~15 px top and bottom. That
  crop is accepted, not a finding — see ``--large-ratio`` below.

LAWS (findings)
---------------
A1 asset_missing        a card-image URL under SITE_BASE has no file on disk.
A2 asset_unreadable     the file exists but cannot be read.
A3 asset_undecodable    the header carries no decodable width/height.
A4 format_unsupported   the extension or magic bytes say SVG (or an unknown
                        type); X renders no image at all for SVG.
A5 byte_cap_exceeded    asset is >= 5,000,000 bytes (X card ceiling).
A6 below_minimum        decoded size under the card type's minimum box.
A7 above_maximum        decoded size over 4096 on either axis.
A8 ratio_off            ratio outside the card type's accepted band. Large
                        cards accept [1.90, 2.00] — 1200x630 (1.905) and
                        1200x600 (2.0) both pass, 1280x720 (1.778) does not.
                        ``summary`` cards accept [0.95, 1.05].

ADVISORIES (never move rc — W262 warning-vs-violation split)
------------------------------------------------------------
B1 declared_dims_missing   no ``og:image:width`` / ``og:image:height`` pair;
                           Discord and some crawlers lay out from the declared
                           pair instead of fetching the asset.
B2 large_card_soft         a ``summary_large_image`` asset under 1000 px wide
                           renders soft on high-density phone screens.
B4 absolute_url_missing    a card-image URL is not an absolute https URL.
B5 card_type_undeclared    no ``twitter:card``; the A6-A8 band cannot be
                           chosen, so size/ratio laws are not judged.

There is deliberately no "summary non-square" advisory: for a ``summary``
card it would fire on exactly the condition A8 already reports, and one fact
gets one owner.

An image with no ``twitter:card`` is still judged for A1-A5 (existence,
format, byte cap — those need no card type). ``twitter:image`` absent while
``og:image`` present is X's documented fallback, so the ``og:image`` asset is
judged; the page is not.

Fragment law: a file with no ``<html`` tag is not a page (scratch fixture); it
is listed under ``skipped`` and produces no findings.

Exit codes: 0 clean, 2 findings, 1 bad input (missing/empty --site, missing
reused decoder). Markdown report is deterministic (no timestamps, no absolute
paths outside the repo-relative asset path).

CLI:
    --site PATH     HTML root (default: repo ``site/``)
    --json          print the JSON payload
    --md PATH       write the deterministic Markdown report
    --quiet         suppress the stdout summary
Importable: audit_text, audit_page, audit, render_md, card_band, resolve_asset.
"""

from __future__ import annotations

import argparse
import html
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable, Optional, Tuple
from urllib.parse import unquote, urlsplit

SCHEMA = "l3-portfolio/social-card-image-assets/v1"
SITE_BASE = "https://jonathonhendersonphd.com"
REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SITE = REPO_ROOT / "site"
DECODER_PATH = REPO_ROOT / "scripts" / "check_image_crop_fit.py"

# X card image laws (developer.x.com, read 2026-12-23).
BYTE_CAP_BYTES = 5_000_000
MAX_AXIS = 4096
LARGE_MIN = (300, 157)
SUMMARY_MIN = (144, 144)
LARGE_BAND = (1.90, 2.00)
SUMMARY_BAND = (0.95, 1.05)
SOFT_WIDTH = 1000
SUPPORTED_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
SVG_EXT = {".svg", ".svgz"}

META_RE = re.compile(r"<meta\b[^>]*>", re.I)
ATTR_RE = re.compile(r"""\b([a-zA-Z_:][-\w:.]*)\s*=\s*("([^"]*)"|'([^']*)')""")
HTML_TAG_RE = re.compile(r"<html\b", re.I)

LAWS = (
    "A1 asset_missing",
    "A2 asset_unreadable",
    "A3 asset_undecodable",
    "A4 format_unsupported",
    "A5 byte_cap_exceeded",
    "A6 below_minimum",
    "A7 above_maximum",
    "A8 ratio_off",
)
ADVISORIES = (
    "B1 declared_dims_missing",
    "B2 large_card_soft",
    "B4 absolute_url_missing",
    "B5 card_type_undeclared",
)


class BadInput(Exception):
    """Fail-closed input problem (rc 1, never a silent pass)."""


def _load_decoder():
    """Reuse check_image_crop_fit.intrinsic_size; never re-implement a parser."""
    if not DECODER_PATH.is_file():
        raise BadInput(f"reused decoder missing: {DECODER_PATH}")
    spec = importlib.util.spec_from_file_location(
        "w173_image_crop_fit", DECODER_PATH)
    if spec is None or spec.loader is None:  # pragma: no cover - defensive
        raise BadInput(f"reused decoder unloadable: {DECODER_PATH}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    fn = getattr(mod, "intrinsic_size", None)
    if not callable(fn):
        raise BadInput("reused decoder exposes no intrinsic_size")
    return fn


def normalize(value: Optional[str]) -> Optional[str]:
    """Entity-decode + whitespace-collapse; None/blank -> None (W170 law)."""
    if value is None:
        return None
    s = re.sub(r"\s+", " ", html.unescape(value)).strip()
    return s or None


def extract_meta(src: str) -> dict:
    """First occurrence wins per key; lowercased og:*/twitter:* -> raw content."""
    out: dict = {}
    for tag in META_RE.findall(src):
        attrs: dict = {}
        for m in ATTR_RE.finditer(tag):
            attrs[m.group(1).lower()] = (
                m.group(3) if m.group(3) is not None else m.group(4))
        key = attrs.get("property") or attrs.get("name")
        if not key:
            continue
        key = key.strip().lower()
        if not (key.startswith("og:") or key.startswith("twitter:")):
            continue
        content = attrs.get("content")
        if content is None or key in out:
            continue
        out[key] = content
    return out


def card_band(card: Optional[str]) -> Optional[Tuple[Tuple[float, float],
                                                   Tuple[int, int], str]]:
    """(ratio band, minimum box, label) for a twitter:card value, else None."""
    if card == "summary_large_image":
        return LARGE_BAND, LARGE_MIN, "summary_large_image"
    if card == "summary":
        return SUMMARY_BAND, SUMMARY_MIN, "summary"
    return None


def resolve_asset(url: str, site_root: Path) -> Tuple[Optional[Path], str]:
    """Map a card-image URL to a file under ``site_root``.

    Returns (path, reason). A URL outside SITE_BASE, a non-http(s) scheme, or
    a path that escapes the site root is ``not_local`` — this CLI never
    fetches, so it cannot judge a remote asset and must not pretend to.
    """
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        return None, "not_local"
    if f"{parts.scheme}://{parts.netloc}" != SITE_BASE:
        return None, "not_local"
    path = unquote(parts.path)
    if not path or path.endswith("/"):
        return None, "not_local"
    target = (site_root / path.lstrip("/")).resolve()
    try:
        target.relative_to(site_root.resolve())
    except ValueError:
        return None, "not_local"
    return target, "ok"


def _magic_kind(head: bytes) -> Optional[str]:
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith(b"\xff\xd8"):
        return "jpeg"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    if b"<svg" in head[:4096].lower():
        return "svg"
    return None


def judge_asset(url: str, surface: str, card: Optional[str], site_root: Path,
                intrinsic_size) -> dict:
    """Findings + advisories + facts for one card-image URL.

    ``surface`` is ``og:image`` or ``twitter:image`` and appears in every
    record so a page carrying two different assets is not collapsed.
    """
    findings: list = []
    advisories: list = []
    facts: dict = {"surface": surface, "url": url, "card": card,
                   "asset": None, "bytes": None, "width": None,
                   "height": None, "ratio": None, "format": None,
                   "reason": None}

    def add(law: str, detail: str) -> None:
        findings.append({"law": law, "surface": surface, "url": url,
                         "detail": detail})

    def advise(law: str, detail: str) -> None:
        advisories.append({"law": law, "surface": surface, "url": url,
                           "detail": detail})

    if not url.startswith("https://"):
        advise("B4 absolute_url_missing",
               f"{surface} is not an absolute https URL: {url!r}")

    target, reason = resolve_asset(url, site_root)
    facts["reason"] = reason
    if target is None:
        if reason == "not_local":
            advise("B4 absolute_url_missing",
                   f"{surface} does not resolve under {SITE_BASE}/ so this "
                   f"CLI cannot judge its pixels: {url!r}")
        return {"facts": facts, "findings": findings, "advisories": advisories}

    facts["asset"] = target.relative_to(site_root.resolve()).as_posix()
    if not target.is_file():
        add("A1 asset_missing", f"no file at site/{facts['asset']}")
        return {"facts": facts, "findings": findings, "advisories": advisories}

    suffix = target.suffix.lower()
    try:
        raw = target.read_bytes()
    except OSError as exc:
        add("A2 asset_unreadable", f"site/{facts['asset']}: {exc.strerror}")
        return {"facts": facts, "findings": findings, "advisories": advisories}

    facts["bytes"] = len(raw)
    head = raw[:65536]
    magic = _magic_kind(head)
    facts["format"] = magic or (suffix.lstrip(".") or None)

    if suffix in SVG_EXT or magic == "svg":
        add("A4 format_unsupported",
            f"site/{facts['asset']} is SVG; X renders no card image for SVG")
        return {"facts": facts, "findings": findings, "advisories": advisories}
    if magic is None:
        add("A4 format_unsupported",
            f"site/{facts['asset']} is not JPG/PNG/WEBP/GIF by magic bytes "
            f"(extension {suffix or '<none>'})")
        return {"facts": facts, "findings": findings, "advisories": advisories}
    if suffix not in SUPPORTED_EXT:
        add("A4 format_unsupported",
            f"site/{facts['asset']} has extension {suffix!r} outside "
            f"{sorted(SUPPORTED_EXT)}")

    if len(raw) >= BYTE_CAP_BYTES:
        add("A5 byte_cap_exceeded",
            f"site/{facts['asset']} is {len(raw)} bytes; X card ceiling is "
            f"{BYTE_CAP_BYTES} (strictly under)")

    size = intrinsic_size(head, suffix)
    if size is None:
        add("A3 asset_undecodable",
            f"site/{facts['asset']} header carries no decodable width/height")
        return {"facts": facts, "findings": findings, "advisories": advisories}

    width, height = size
    facts["width"], facts["height"] = width, height
    if width <= 0 or height <= 0:
        add("A3 asset_undecodable",
            f"site/{facts['asset']} decoded a non-positive box "
            f"{width}x{height}")
        return {"facts": facts, "findings": findings, "advisories": advisories}

    ratio = width / height
    facts["ratio"] = round(ratio, 4)

    band = card_band(card)
    if band is None:
        # B5 is emitted once per page by audit_text, not here: it is a fact
        # about the page's missing twitter:card, not about this asset, and it
        # must survive the A1-A4 early returns above.
        return {"facts": facts, "findings": findings, "advisories": advisories}

    (lo, hi), (min_w, min_h), label = band
    if width > MAX_AXIS or height > MAX_AXIS:
        add("A7 above_maximum",
            f"site/{facts['asset']} is {width}x{height}; X card maximum is "
            f"{MAX_AXIS}x{MAX_AXIS}")
    if width < min_w or height < min_h:
        add("A6 below_minimum",
            f"site/{facts['asset']} is {width}x{height}; {label} minimum is "
            f"{min_w}x{min_h}")
    if not (lo <= ratio <= hi):
        add("A8 ratio_off",
            f"site/{facts['asset']} is {width}x{height} (ratio {ratio:.4f}); "
            f"{label} accepts [{lo}, {hi}]")
    if label == "summary_large_image" and width < SOFT_WIDTH:
        advise("B2 large_card_soft",
               f"site/{facts['asset']} is {width}px wide; under "
               f"{SOFT_WIDTH}px renders soft on high-density phone screens")
    return {"facts": facts, "findings": findings, "advisories": advisories}


def audit_text(src: str, page: str, site_root: Path, intrinsic_size) -> dict:
    """Findings for one page source. ``skipped`` True for non-documents."""
    if not HTML_TAG_RE.search(src):
        return {"page": page, "skipped": True, "findings": [], "advisories": [],
                "assets": []}
    meta = extract_meta(src)
    card = normalize(meta.get("twitter:card"))
    og_image = normalize(meta.get("og:image"))
    tw_image = normalize(meta.get("twitter:image"))

    findings: list = []
    advisories: list = []
    assets: list = []

    if card not in ("summary", "summary_large_image"):
        card_for_laws = None
    else:
        card_for_laws = card

    # X falls back to og:image when twitter:image is absent (documented), so
    # the og asset is judged either way; a present twitter:image is judged too.
    surfaces: list = []
    if og_image is not None:
        surfaces.append(("og:image", og_image))
    if tw_image is not None:
        surfaces.append(("twitter:image", tw_image))

    for surface, url in surfaces:
        result = judge_asset(url, surface, card_for_laws, site_root,
                             intrinsic_size)
        assets.append(result["facts"])
        for row in result["findings"]:
            findings.append({**row, "page": page})
        for row in result["advisories"]:
            advisories.append({**row, "page": page})

    if surfaces and card_for_laws is None:
        advisories.append({
            "law": "B5 card_type_undeclared", "page": page,
            "surface": "twitter:card", "url": card or "",
            "detail": f"twitter:card is {card!r}; no accepted band, so A6-A8 "
                      f"were not judged for "
                      f"{len(surfaces)} card-image tag(s) on this page",
        })

    if og_image is not None and not (
            normalize(meta.get("og:image:width"))
            and normalize(meta.get("og:image:height"))):
        advisories.append({
            "law": "B1 declared_dims_missing", "page": page,
            "surface": "og:image", "url": og_image,
            "detail": "no og:image:width + og:image:height pair; some "
                      "crawlers lay the card out from the declared pair",
        })

    return {"page": page, "skipped": False, "findings": findings,
            "advisories": advisories, "assets": assets}


def audit_page(path: Path, site_root: Path, intrinsic_size) -> dict:
    return audit_text(path.read_text(encoding="utf-8", errors="replace"),
                      path.name, site_root, intrinsic_size)


def audit(site_root: Path) -> dict:
    site_root = Path(site_root)
    if not site_root.is_dir():
        raise BadInput(f"--site is not a directory: {site_root}")
    pages = sorted(site_root.glob("*.html"))
    if not pages:
        raise BadInput(f"no *.html under {site_root}")
    intrinsic_size = _load_decoder()

    page_rows: list = []
    findings: list = []
    advisories: list = []
    for path in pages:
        row = audit_page(path, site_root, intrinsic_size)
        page_rows.append(row)
        findings.extend(row["findings"])
        advisories.extend(row["advisories"])

    findings.sort(key=lambda r: (r["page"], r["law"], r["surface"], r["url"]))
    advisories.sort(key=lambda r: (r["page"], r["law"], r["surface"], r["url"]))
    by_law: dict = {}
    for row in findings:
        by_law[row["law"]] = by_law.get(row["law"], 0) + 1
    by_advisory: dict = {}
    for row in advisories:
        by_advisory[row["law"]] = by_advisory.get(row["law"], 0) + 1

    assets = [a for p in page_rows if not p["skipped"] for a in p["assets"]]
    # One asset is judged once per surface that names it, so the finding count
    # is per-tag while this is the number of distinct files behind those tags.
    distinct = sorted({a["asset"] for a in assets if a["asset"]})
    return {
        "schema": SCHEMA,
        "site": site_root.name,
        "pages_scanned": sum(1 for p in page_rows if not p["skipped"]),
        "skipped": [p["page"] for p in page_rows if p["skipped"]],
        "assets_judged": len(assets),
        "distinct_assets": len(distinct),
        "assets": assets,
        "findings": findings,
        "advisories": advisories,
        "by_law": by_law,
        "by_advisory": by_advisory,
        "findings_total": len(findings),
        "clean": not findings,
    }


def render_md(data: dict) -> str:
    lines = [
        "# Social-card image asset audit",
        "",
        f"- schema: `{data['schema']}`",
        f"- site: `{data['site']}`",
        f"- pages scanned: {data['pages_scanned']} "
        f"(skipped fragments: {len(data['skipped'])})",
        f"- card-image assets judged: {data['assets_judged']} "
        f"({data['distinct_assets']} distinct files)",
        f"- findings: {data['findings_total']}",
        f"- advisories: {len(data['advisories'])}",
        "",
        "## Findings",
        "",
    ]
    if not data["findings"]:
        lines.append("None.")
    else:
        for row in data["findings"]:
            lines.append(f"- `{row['page']}` **{row['law']}** "
                         f"({row['surface']}) — {row['detail']}")
    lines += ["", "## Advisories", ""]
    if not data["advisories"]:
        lines.append("None.")
    else:
        for row in data["advisories"]:
            lines.append(f"- `{row['page']}` **{row['law']}** "
                         f"({row['surface']}) — {row['detail']}")
    return "\n".join(lines) + "\n"


def main(argv: Optional[Iterable[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", type=Path, default=DEFAULT_SITE,
                    help="HTML root (default: repo site/)")
    ap.add_argument("--json", action="store_true",
                    help="print the JSON payload instead of Markdown")
    ap.add_argument("--md", type=Path, default=None,
                    help="also write the deterministic Markdown report here")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the stdout report")
    args = ap.parse_args(list(argv) if argv is not None else None)

    try:
        data = audit(args.site)
    except BadInput as exc:
        print(f"check_social_card_image_assets: {exc}", file=sys.stderr)
        return 1

    md = render_md(data)
    if args.md is not None:
        args.md.write_text(md, encoding="utf-8")
    if args.quiet:
        return 2 if data["findings_total"] else 0
    if args.json:
        print(json.dumps(data, indent=2, sort_keys=True))
    else:
        print(md, end="")
    return 2 if data["findings_total"] else 0


if __name__ == "__main__":
    sys.exit(main())
