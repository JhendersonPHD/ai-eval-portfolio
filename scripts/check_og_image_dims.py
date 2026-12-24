#!/usr/bin/env python3
"""check_og_image_dims.py — W405 fast live-site og:image DIMENSION + SIZE validator.

Stdlib only, read-only, deterministic, fail-closed. Answers one question over
the WHOLE site: does every ``og:image`` referenced by a committed page under
``site/`` (a) exist on disk, (b) match the Open Graph default 1200x630 or a
valid poster aspect ratio, and (c) stay under the social byte ceiling?

Ownership split (one fact, one owner — W237 header law):

* ``scripts/check_og_canonical_parity.py`` (W327) — og:image is an absolute
  SITE_BASE URL whose path exists on disk (URL parity, reads no pixel).
* ``scripts/check_social_card_image_assets.py`` (W237) — per-page card-type
  band laws (A1-A8) judged against the declared ``twitter:card`` band.
* ``tools/og_image_budget.py`` (W353) — ratio/byte/format laws over a
  SYNTHETIC manifest; never opens the site or an image file.
* THIS CLI — the site-wide og:image dimension+size law, card-type-INDEPENDENT:
  an og:image is valid when its decoded ratio hits EITHER the OG default
  1200x630 (+/-1% relative, the W353 G1 convention) OR the site's poster
  aspect 16:9 (+/-3% relative, which covers the shipped H3 clip poster family:
  1280x720 video posters per the video_poster_budget POSTER law, plus the
  832x480 and 1280x704 hook posters the census proves ship as og:images).

Decoding reuses ``intrinsic_size`` from ``scripts/check_image_crop_fit.py``
(W173) and tag/URL helpers from ``check_social_card_image_assets.py`` (W237)
by unique ``importlib`` spec — no re-implemented header parser, no sys.path
bind. Each DISTINCT asset is judged once; pages only contribute references.

LAWS (findings, rc 2)
---------------------
O1 og_image_missing      a card-image URL under SITE_BASE has no file on disk.
O2 og_ratio_off          decoded ratio outside [OG band] U [poster band]:
                         OG band   = 1200/630 = 1.9048 +/- 1% -> [1.8857, 1.9238]
                         poster band = 16/9 = 1.7778 +/- 3%  -> [1.7244, 1.8311]
O3 og_byte_cap_exceeded  asset is >= 5,000,000 bytes (X card ceiling, the
                         strictest major-platform limit; Facebook allows 8 MB).

ADVISORIES (never move rc — W262 warning-vs-violation split)
------------------------------------------------------------
B1 og_url_not_absolute   an og:image URL is not an absolute https URL.
B2 og_url_not_local      a card-image URL is outside SITE_BASE, so this CLI
                         cannot judge its pixels (it never fetches).

Fragment law (W237): a file with no ``<html`` tag is not a page; it is listed
under ``skipped`` and produces no findings.

Exit codes: 0 clean, 2 findings, 1 bad input (missing reused decoder or
--site). The Markdown/JSON payload is deterministic: sorted, no timestamps,
no absolute paths outside repo-relative asset paths.

CLI:
    --site PATH     HTML root (default: repo ``site/``)
    --json          print the JSON payload
    --quiet         suppress the stdout summary
Importable: audit, audit_site, judge_reference, OG_BAND, POSTER_BAND.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable, Optional

SCHEMA = "l3-portfolio/og-image-dims/v1"
REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SITE = REPO_ROOT / "site"
W237_PATH = REPO_ROOT / "scripts" / "check_social_card_image_assets.py"
W173_PATH = REPO_ROOT / "scripts" / "check_image_crop_fit.py"

# The social byte ceiling: X card law, the strictest major-platform limit
# (Facebook allows 8 MB). Same constant family as W237 A5 / W353 G2.
BYTE_CAP_BYTES = 5_000_000

# OG default card: 1200x630 = 1.9048 (the "1.91:1" standard). +/-1% relative
# deviation, the W353 G1 convention (1180x620 passes at 0.08%; 2:1 fires).
OG_RATIO = 1200.0 / 630.0
OG_TOL = 0.01
OG_BAND = (OG_RATIO * (1 - OG_TOL), OG_RATIO * (1 + OG_TOL))

# Site poster aspect: 16:9 = 1.7778 (video_poster_budget POSTER law ships
# 1280x720 webp posters). +/-3% relative covers the census-proven hook poster
# family: 832x480 (1.7333, -2.5%) and 1280x704 (1.8182, +2.3%).
POSTER_RATIO = 16.0 / 9.0
POSTER_TOL = 0.03
POSTER_BAND = (POSTER_RATIO * (1 - POSTER_TOL), POSTER_RATIO * (1 + POSTER_TOL))

HTML_TAG_RE = re.compile(r"<html\b", re.I)


class BadInput(Exception):
    """Fail-closed input problem (rc 1, never a silent pass)."""


def _load_module(alias: str, path: Path):
    if not path.is_file():
        raise BadInput(f"reused module missing: {path}")
    spec = importlib.util.spec_from_file_location(alias, path)
    if spec is None or spec.loader is None:  # pragma: no cover - defensive
        raise BadInput(f"reused module unloadable: {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)
    return mod


def _load_helpers():
    """Reuse W237 tag/URL helpers + W173 header decoder; never re-implement."""
    w237 = _load_module("w237_social_card_image_assets", W237_PATH)
    w173 = _load_module("w173_image_crop_fit", W173_PATH)
    for name, obj in (("extract_meta", w237), ("resolve_asset", w237),
                      ("normalize", w237), ("intrinsic_size", w173)):
        if not callable(getattr(obj, name, None)):
            raise BadInput(f"reused module {name} missing from {getattr(obj, '__name__', obj)}")
    return w237, w173


def ratio_band_ok(ratio: float) -> bool:
    """True when a decoded ratio hits the OG default band OR the poster band."""
    return (OG_BAND[0] <= ratio <= OG_BAND[1]
            or POSTER_BAND[0] <= ratio <= POSTER_BAND[1])


def judge_reference(url: str, site_root: Path, w237, w173) -> dict:
    """Findings + advisories + facts for one og:image URL reference.

    ``w237``/``w173`` are the reusable helper modules from ``_load_helpers``;
    passing them explicitly keeps this function pure and fixture-friendly.
    """
    findings: list = []
    advisories: list = []
    facts: dict = {"url": url, "asset": None, "bytes": None,
                   "width": None, "height": None, "ratio": None,
                   "reason": None}

    normalized = w237.normalize(url)
    facts["url"] = normalized
    if normalized is None or not normalized.startswith("https://"):
        advisories.append({"law": "B1 og_url_not_absolute", "url": url,
                           "detail": f"og:image is not an absolute https URL: {url!r}"})
        return {"facts": facts, "findings": findings, "advisories": advisories}

    target, reason = w237.resolve_asset(normalized, site_root)
    facts["reason"] = reason
    if target is None:
        advisories.append({"law": "B2 og_url_not_local", "url": normalized,
                           "detail": f"does not resolve under {w237.SITE_BASE}/ so its pixels are not judged: {normalized!r}"})
        return {"facts": facts, "findings": findings, "advisories": advisories}

    facts["asset"] = target.relative_to(site_root.resolve()).as_posix()
    if not target.is_file():
        findings.append({"law": "O1 og_image_missing", "url": normalized,
                         "asset": facts["asset"],
                         "detail": f"no file at site/{facts['asset']}"})
        return {"facts": facts, "findings": findings, "advisories": advisories}

    raw = target.read_bytes()
    facts["bytes"] = len(raw)
    if len(raw) >= BYTE_CAP_BYTES:
        findings.append({"law": "O3 og_byte_cap_exceeded", "url": normalized,
                         "asset": facts["asset"],
                         "detail": f"site/{facts['asset']} is {len(raw)} bytes; the social ceiling is {BYTE_CAP_BYTES} (strictly under)"})

    size = w173.intrinsic_size(raw[:65536], target.suffix.lower())
    if size is None:
        findings.append({"law": "O2 og_ratio_off", "url": normalized,
                         "asset": facts["asset"],
                         "detail": f"site/{facts['asset']} header carries no decodable width/height"})
        return {"facts": facts, "findings": findings, "advisories": advisories}

    width, height = size
    facts["width"], facts["height"] = width, height
    if width <= 0 or height <= 0:
        findings.append({"law": "O2 og_ratio_off", "url": normalized,
                         "asset": facts["asset"],
                         "detail": f"site/{facts['asset']} decoded a non-positive box {width}x{height}"})
        return {"facts": facts, "findings": findings, "advisories": advisories}

    ratio = width / height
    facts["ratio"] = round(ratio, 4)
    if not ratio_band_ok(ratio):
        findings.append({"law": "O2 og_ratio_off", "url": normalized,
                         "asset": facts["asset"],
                         "detail": (f"site/{facts['asset']} is {width}x{height} (ratio {ratio:.4f}); "
                                    f"accepted OG band [{OG_BAND[0]:.4f}, {OG_BAND[1]:.4f}] "
                                    f"or poster band [{POSTER_BAND[0]:.4f}, {POSTER_BAND[1]:.4f}]")})
    return {"facts": facts, "findings": findings, "advisories": advisories}


def audit_site(site_root: Path) -> dict:
    """Whole-site audit: every og:image under ``site_root``, distinct assets judged once."""
    w237, w173 = _load_helpers()
    if not site_root.is_dir():
        raise BadInput(f"--site is not a directory: {site_root}")

    references: dict = {}   # url -> {"pages": [...]}
    pages_with_og: set = set()
    skipped: list = []
    for page in sorted(site_root.rglob("*.html")):
        src = page.read_text(encoding="utf-8", errors="replace")
        if not HTML_TAG_RE.search(src):
            skipped.append(page.relative_to(site_root).as_posix())
            continue
        meta = w237.extract_meta(src)
        url = w237.normalize(meta.get("og:image"))
        if url is None:
            continue
        rel = page.relative_to(site_root).as_posix()
        pages_with_og.add(rel)
        references.setdefault(url, {"pages": []})["pages"].append(rel)

    assets: dict = {}       # asset relpath -> judged once
    findings: list = []
    advisories: list = []
    for url in sorted(references):
        result = judge_reference(url, site_root, w237, w173)
        pages = references[url]["pages"]
        result["facts"]["pages"] = pages
        result["facts"]["page_count"] = len(pages)
        for row in result["findings"]:
            findings.append({**row, "pages": pages})
        for row in result["advisories"]:
            advisories.append({**row, "pages": pages})
        key = result["facts"]["asset"] or result["facts"]["url"]
        assets[key] = result["facts"]

    return {
        "schema": SCHEMA,
        "site": site_root.name,
        "pages_scanned": len(pages_with_og),
        "reference_count": len(references),
        "distinct_assets": len(assets),
        "assets": assets,
        "findings": findings,
        "findings_total": len(findings),
        "advisories": advisories,
        "by_law": _count(findings),
        "by_advisory": _count(advisories),
        "skipped": sorted(skipped),
        "clean": not findings,
        "bands": {"og": list(OG_BAND), "poster": list(POSTER_BAND),
                  "byte_cap": BYTE_CAP_BYTES},
    }


def _count(rows: Iterable[dict]) -> dict:
    out: dict = {}
    for row in rows:
        out[row["law"]] = out.get(row["law"], 0) + 1
    return dict(sorted(out.items()))


def audit(site_root: Optional[Path] = None) -> dict:
    """Convenience wrapper (used by the pins); defaults to the repo ``site/``."""
    return audit_site(site_root or DEFAULT_SITE)


def render_summary(data: dict) -> str:
    lines = [
        f"og:image dims — {data['reference_count']} references, "
        f"{data['distinct_assets']} distinct assets, "
        f"findings={data['findings_total']} "
        f"({'CLEAN' if data['clean'] else 'FINDINGS'})",
    ]
    for law, n in data["by_law"].items():
        lines.append(f"  {law}: {n}")
    for law, n in data["by_advisory"].items():
        lines.append(f"  (advisory) {law}: {n}")
    return "\n".join(lines)


def main(argv: Optional[Iterable[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--site", type=Path, default=DEFAULT_SITE)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(list(argv) if argv is not None else None)
    try:
        data = audit_site(args.site)
    except BadInput as exc:
        print(f"bad input: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(data, indent=1, sort_keys=True))
    elif not args.quiet:
        print(render_summary(data))
        for row in data["findings"][:20]:
            print(f"  {row['law']} [{row.get('asset') or row['url']}] "
                  f"(x{row.get('page_count', 1)}) {row['detail']}")
    return 0 if data["clean"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
