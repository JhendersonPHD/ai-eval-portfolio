#!/usr/bin/env python3
"""build_image_srcset_html.py — accessible CLS-safe <picture> + width/height CLI.

Wave 322 of ``et6_l7_repo_hygiene_and_tests`` (lane ``l3-portfolio``, repo
``ai-eval-portfolio``).  Mission 24/7: live web-keyword-driven large projects,
analysis scripts, demos and reproducible eval notebooks.

Reads a SYNTHETIC image-asset manifest (JSON) and emits the accessible,
CLS-safe ``<picture>`` / ``<img width height>`` snippet markup the portfolio
site needs, plus an offline dark-theme audit document that shows BOTH the live
render and the escaped snippet for copy-paste.

Pure stdlib: ``argparse``, ``json``, ``html``, ``hashlib``, ``re``, ``sys``,
``fractions``, ``datetime``, ``pathlib``, ``urllib.parse``, ``html.parser``.
Zero dependencies, zero network, zero external resources in the document.

Why this is not duplication of ``og_preview_card_html.py`` (wave 320)
--------------------------------------------------------------------
That tool renders an OpenGraph social-share CARD mockup from a page record and
emits ``style="aspect-ratio: W / H;"`` on a ``div``.  It never emits
``<picture>`` or ``srcset=``.  This tool is the first ``<picture>``/``srcset``/
``sizes`` emitter in the repo.  The two DO share the exact aspect-ratio
contract (``ratio_fraction`` / ``format_ratio``), and ``test_…py`` pins that
agreement over a matrix of (w, h) pairs by loading the sibling through
``importlib.util`` — so the duplication is VERIFIED duplication, not drift.

The 21 laws
-----------
 1. MANIFEST LAW        unreadable / empty / non-object -> rc 2; a bare JSON
                        list is accepted as ``{"assets": [...]}``; ``assets``
                        missing or empty -> rc 2.
 2. REQUIRED-FIELD LAW  ``id``, ``alt``, ``src``, ``width``, ``height`` are
                        required per asset.  Blank/whitespace-only counts as
                        missing (same rule as ``_clean`` in w320/w321).
                        EXCEPTION: ``src`` is the FALLBACK (law 9), so an
                        asset that offers art-direction ``sources`` needs no
                        bare src and is not penalised for the absence.
 3. CLS LAW             the emitted ``<img>`` MUST carry positive-integer
                        ``width`` AND ``height`` so the UA reserves the box
                        before the bytes land (web.dev /optimize-cls).  A
                        ``<source>`` without them -> ``cls_unreserved_source``.
 4. ASPECT-RATIO LAW    exact reduced ``fractions.Fraction(w, h)``; rendered
                        ``40:21`` when the denominator is <= 1000 else
                        ``1.90:1`` — the SAME contract as
                        ``og_preview_card_html``.  A declared ``aspect`` that
                        disagrees -> ``aspect_mismatch``; a ``<source>`` whose
                        ratio differs is legal ART DIRECTION -> warning
                        ``source_aspect_differs``, never a violation.
 5. SRCSET DESCRIPTOR LAW  a descriptor is ``Nw`` or ``Nx``.  ``Nw`` MUST
                        equal that candidate's declared pixel width (MDN: the
                        ``w`` descriptor "must match the intrinsic width of the
                        referenced image") -> ``srcset_width_mismatch``.
                        ``Nx`` must be a positive number.  Duplicates collapse
                        with a ``srcset_duplicate_descriptor`` warning.
 6. SIZES-PAIRING LAW (SPEC)  MDN: "The spec requires that the ``sizes``
                        attribute only be present when ``srcset`` uses width
                        descriptors."  So: ``sizes`` with a density-only
                        srcset -> ``sizes_needs_width_descriptors``; ``sizes``
                        with no srcset at all -> ``sizes_without_srcset``;
                        ``Nw`` srcset with no ``sizes`` ->
                        ``srcset_widths_need_sizes``.
 7. SIZES-AUTO LAW (SPEC)  ``auto`` must be the FIRST entry of the ``sizes``
                        list; on the ``img`` the value must be exactly
                        ``auto`` or start with ``auto,`` with no whitespace or
                        comment immediately around ``auto``; and ``auto`` lets
                        the UA derive the layout size from the ``width``
                        attribute, so ``sizes="auto"`` with no ``width`` is
                        unresolvable -> ``sizes_auto_without_width``.  The UA
                        implies ``contain-intrinsic-size: 300px`` in that case.
 8. ART-DIRECTION LAW   a ``<source>`` with ``media`` must carry ``srcset``;
                        a ``<source>`` with neither ``media`` nor ``type`` is a
                        no-op; ``type`` must be non-blank when present.
 9. FALLBACK LAW (MDN)  the ``<img>`` inside ``<picture>`` IS the fallback —
                        "in case none of the offered <source> elements are able
                        to provide a usable image".  The emitter ALWAYS writes
                        the ``<img>``, so the reachable failure is an asset
                        with neither ``src`` nor ``sources`` -> nothing to
                        render -> ``asset_without_src_and_sources``; and an
                        ``<img>`` whose ``src`` is not among the ``Nw``
                        candidates matching the declared width ->
                        ``img_src_not_in_srcset`` (warning).
10. ALT LAW             missing ``alt`` -> violation.  ``alt=""`` is legal
                        (decorative) and is flagged ``decorative_alt`` + gets
                        ``aria-hidden="true"`` on the glyph.  ``len(alt) > 150``
                        -> ``alt_too_long`` warning.
11. DUPLICATE-ID LAW    duplicate asset ``id``s collide in the ``figure`` /
                        ``figcaption`` ids -> ``duplicate_asset_id``.
12. ESCAPE LAW          ``html.escape(value, quote=True)`` on every attribute
                        value and every text node; ``"`` -> ``&quot;``; no raw
                        ``&`` runs; no unescaped ``</`` inside an attribute.
13. ZERO-EXTERNAL-RESOURCE LAW  the document emits no ``<link>``, no
                        ``@import``, no ``url(``, and every ``<script>`` is
                        inline ``application/ld+json`` or absent.  ``src`` /
                        ``srcset`` URLs are the deliverable, so they are
                        CLASSED instead: ``src_root_relative`` /
                        ``src_absolute`` / ``src_bare``; a bare one (no leading
                        ``/`` and no scheme) -> ``src_not_root_relative``
                        warning.
14. LOADING LAW         ``loading`` in {lazy, eager}; ``decoding`` in
                        {sync, async, auto}; ``fetchpriority`` in {high, low,
                        auto}.  The FIRST asset is the LCP candidate, so
                        ``loading="lazy"`` on it -> ``lcp_asset_lazy``
                        violation; ``fetchpriority="high"`` on a non-first
                        asset -> ``fetchpriority_non_first`` warning.
15. A11Y LAW            exactly one ``h1``; ``lang`` on ``<html>``;
                        ``role="main"``; every asset wrapped in a ``<section
                        aria-labelledby=…>`` with a UNIQUE id; a real
                        ``<table>`` with ``th scope="row"``; a ``role="status"``
                        summary; ``aria-hidden`` decorative glyphs; no positive
                        ``tabindex``.
16. DETERMINISM LAW     identical manifest bytes AND an identical ``--generated``
                        stamp -> identical HTML, byte for byte; findings sorted
                        by ``(asset, kind, severity, detail)``.  The wall clock
                        is the ONLY non-deterministic input, so the
                        reproducible-builds convention applies: ``--generated
                        STAMP`` pins it, and a malformed stamp -> rc 2.
17. RC CONTRACT         0 = clean, 1 = at least one violation, 2 = empty or
                        unreadable.  Warnings and info NEVER move rc.
18. JSON LAW            ``--json`` carries ``schema``
                        ``l3-portfolio/image-srcset-aspect/v1``,
                        ``html_bytes`` == the on-disk byte length,
                        ``html_sha256`` == ``sha256sum``, and the per-asset
                        records carry COUNTS ONLY (never the HTML body).
19. ROOT LAW            ``--root /site`` prefixes every emitted URL exactly
                        once — no ``//`` doubling, no double-prefix, and no
                        prefixing of an absolute ``https://`` URL.
20. SELF-AUDIT LAW      the emitted FRAGMENT is re-parsed with
                        ``html.parser`` and asserted: the ``<img>`` count equals
                        the asset count, every ``<img>`` carries non-empty
                        ``width``/``height``, and each pair reduces to the
                        manifest's ratio.  The tool audits its own output.
21. FRAGMENT LAW        ``--emit-fragment`` writes ONLY ``<picture>``/``<img>``
                        markup — no ``<html>``, ``<head>``, ``<body>``,
                        ``<style>``, ``<script>`` or ``<link>`` — and the
                        fragment still satisfies law 20.

CLI
---
    build_image_srcset_html.py MANIFEST [--out PATH] [--title TEXT]
                               [--root PREFIX] [--generated STAMP] [--json]
                               [--emit-fragment]

Exit codes: 0 clean, 1 violations, 2 empty/unreadable.
"""

from __future__ import annotations

import argparse
import datetime
import fractions
import hashlib
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/image-srcset-aspect/v1"
MANIFEST_SCHEMA = "l3-portfolio/image-asset-manifest/v1"
EM_DASH = "\u2014"

#: ``format_ratio`` renders ``N:M`` while the denominator is small; past this
#: it renders ``F:F``.  Identical to ``og_preview_card_html.RATIO_DEN_MAX``.
RATIO_DEN_MAX = 1000
#: Alt text longer than this is a warning, not a violation (law 10).
ALT_MAX = 150
#: ``sizes="auto"`` implies this UA default (spec, law 7).
AUTO_CONTAIN_INTRINSIC = 300

LOADING_OK = ("lazy", "eager")
DECODING_OK = ("sync", "async", "auto")
FETCHPRIORITY_OK = ("high", "low", "auto")
URL_SCHEMES = ("http", "https")

#: ``url 640w`` / ``url 2x`` — the descriptor is the whole trailing token.
_SRCSET_ITEM_RE = re.compile(
    r"^(?P<url>\S+)\s+(?P<desc>(?:\d+(?:\.\d+)?|\.\d+)(?:w|x))$"
)
_W_DESCRIPTOR_RE = re.compile(r"^(?P<n>\d+(?:\.\d+)?|\.\d+)w$")
_X_DESCRIPTOR_RE = re.compile(r"^(?P<n>\d+(?:\.\d+)?|\.\d+)x$")
_MEDIA_TYPES = frozenset(
    {"all", "screen", "print", "tty", "tv", "projection", "handheld", "embossed",
     "braille", "touch", "speech"}
)
_MEDIA_QUERY_RE = re.compile(r"^\(\s*[a-z-]+\s*[:)]", re.IGNORECASE)


def media_plausible(text: str) -> bool:
    """A ``media`` value is a media type, a feature query, or a comma list."""
    t = (text or "").strip().lower()
    if not t:
        return False
    for part in t.split(","):
        p = part.strip()
        if not p:
            return False
        if p in _MEDIA_TYPES or _MEDIA_QUERY_RE.match(p):
            continue
        return False
    return True


# --------------------------------------------------------------------------
# scalar helpers (same semantics as og_preview_card_html / build_case_study_*)
# --------------------------------------------------------------------------
def _clean(value) -> str | None:
    """Trim; ``None`` and blank/whitespace-only both become ``None``."""
    if value is None:
        return None
    if not isinstance(value, str):
        value = str(value)
    value = value.strip()
    return value or None


def _esc(value) -> str:
    """Escape for BOTH an attribute value and a text node (law 12)."""
    return html.escape("" if value is None else str(value), quote=True)


def _int(value, default: int = 0) -> int:
    """Coerce to ``int`` without ever raising; garbage -> ``default``."""
    if isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if value.is_integer() else default
    if isinstance(value, str):
        try:
            return int(value.strip())
        except ValueError:
            return default
    return default


def _generated_stamp(injected: str | None = None) -> str:
    """Normalise an RFC 3339 UTC stamp, or ``""`` when it is malformed.

    Law 16: the wall clock is the only non-deterministic input, so ``--generated``
    pins it (the reproducible-builds ``SOURCE_DATE_EPOCH`` idea).  Normalising
    through ``fromisoformat`` is what makes the determinism law testable at all.
    """
    text = _clean(injected)
    if not text:
        return datetime.datetime.now(datetime.timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
    try:
        dt = datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ratio_fraction(width, height) -> fractions.Fraction | None:
    """Exact reduced aspect ratio, or ``None`` when either side is not positive.

    Byte-for-byte the same contract as ``og_preview_card_html.ratio_fraction``
    (law 4); ``test_build_image_srcset_html.py`` pins the agreement.
    """
    w = _int(width, 0)
    h = _int(height, 0)
    if w <= 0 or h <= 0:
        return None
    return fractions.Fraction(w, h)


def format_ratio(fr: fractions.Fraction | None) -> str:
    """``40:21`` when the reduced denominator is small, else ``1.90:1``."""
    if fr is None:
        return EM_DASH
    if fr.denominator <= RATIO_DEN_MAX:
        return f"{fr.numerator}:{fr.denominator}"
    return f"{float(fr):.2f}:1"


# --------------------------------------------------------------------------
# URL classification (law 13 + law 19)
# --------------------------------------------------------------------------
def classify_url(url: str | None) -> str:
    """``src_absolute`` / ``src_root_relative`` / ``src_bare`` / ``src_empty``."""
    text = _clean(url)
    if text is None:
        return "src_empty"
    parts = urlsplit(text)
    if parts.scheme:
        return "src_absolute" if parts.scheme.lower() in URL_SCHEMES else "src_scheme_other"
    if text.startswith("//"):
        return "src_protocol_relative"
    if text.startswith("/"):
        return "src_root_relative"
    return "src_bare"


def rootify(url: str | None, root: str) -> str | None:
    """Prefix ``url`` with ``root`` exactly once (law 19).

    ``root`` is normalised to a leading-slash, no-trailing-slash form.  An
    absolute ``https://`` URL and an empty URL are passed through untouched; a
    ``root`` that is already present is not doubled.
    """
    text = _clean(url)
    if text is None:
        return None
    if not root:
        return text
    prefix = "/" + root.strip().lstrip("/")
    prefix = prefix.rstrip("/")
    if not prefix:
        return text
    parts = urlsplit(text)
    if parts.scheme or text.startswith("//"):
        return text
    if text.startswith(prefix + "/"):
        return text
    return prefix + text


# --------------------------------------------------------------------------
# sizes parsing (laws 6 + 7)
# --------------------------------------------------------------------------
def split_sizes(sizes: str) -> list[str]:
    """Split a ``sizes`` list on top-level commas (commas inside ``()`` safe)."""
    out: list[str] = []
    depth = 0
    buf: list[str] = []
    for ch in sizes:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            out.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        out.append(tail)
    return out


def sizes_auto_ok(sizes: str) -> tuple[bool, str | None]:
    """Return ``(ok, violation_kind)`` for the ``auto`` rules of law 7.

    Spec: on the ``img`` the ``sizes`` value must be exactly ``auto`` or start
    with ``auto,`` with no comment or whitespace before or directly after
    ``auto``.  A space AFTER the comma is fine — ``auto, 100vw`` is the spec's
    own example — while ``auto ,`` and ``auto\n`` are not.  ``auto`` must also
    be the first entry, or the UA has no fallback to resolve against.
    """
    low = sizes.lower()
    if low == "auto":
        return True, None
    if low.startswith("auto,"):
        return True, None
    if low.startswith("auto"):
        return False, "sizes_auto_spacing"
    if any(entry == "auto" for entry in split_sizes(sizes)):
        return False, "sizes_auto_not_first"
    return True, None


def sizes_has_auto(sizes: str | None) -> bool:
    if not sizes:
        return False
    return any(e == "auto" for e in split_sizes(sizes))


# --------------------------------------------------------------------------
# srcset parsing (law 5)
# --------------------------------------------------------------------------
def normalise_candidate(item) -> dict:
    """Normalise one srcset entry to ``{src, width, density, descriptor}``.

    Accepts ``{"src":…, "width":…}``, ``{"src":…, "density":…}``, an explicit
    ``{"src":…, "descriptor": "800w"}`` (which may DELIBERATELY disagree with
    ``width`` — law 5 is what catches that), or the raw string form
    ``"url 640w"`` / ``"url 2x"``.
    """
    out = {"src": None, "width": None, "density": None, "descriptor": None}
    if isinstance(item, str):
        m = _SRCSET_ITEM_RE.match(item.strip())
        if m:
            out["src"] = _clean(m.group("url"))
            desc = m.group("desc")
            wm = _W_DESCRIPTOR_RE.match(desc)
            xm = _X_DESCRIPTOR_RE.match(desc)
            if wm:
                out["width"] = _int(float(wm.group("n")), 0) or None
            elif xm:
                out["density"] = float(xm.group("n"))
            out["descriptor"] = desc
        else:
            out["src"] = _clean(item)
        return out
    if isinstance(item, dict):
        out["src"] = _clean(item.get("src") or item.get("url"))
        w = _int(item.get("width"), 0)
        if w > 0:
            out["width"] = w
        d = item.get("density")
        if d is not None:
            try:
                out["density"] = float(d)
            except (TypeError, ValueError):
                out["density"] = None
        explicit = _clean(item.get("descriptor"))
        if explicit:
            # Kept verbatim even when malformed, so law 5 can report it rather
            # than the entry silently vanishing as "incomplete".
            out["descriptor"] = explicit
        elif out["width"] and out["density"] is None:
            out["descriptor"] = f"{out['width']}w"
        elif out["density"]:
            out["descriptor"] = f"{out['density']:g}x"
        return out
    return out


def parse_srcset(value) -> list[dict]:
    """Parse a srcset given as a list of dicts/strings OR one comma string."""
    if value is None:
        return []
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return []
        # A single comma string: split on commas that are not inside parens.
        chunks: list[str] = []
        depth = 0
        buf: list[str] = []
        for ch in text:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth = max(0, depth - 1)
            if ch == "," and depth == 0:
                chunks.append("".join(buf).strip())
                buf = []
            else:
                buf.append(ch)
        tail = "".join(buf).strip()
        if tail:
            chunks.append(tail)
        return [normalise_candidate(c) for c in chunks]
    if isinstance(value, (list, tuple)):
        return [normalise_candidate(c) for c in value]
    return []


def render_srcset(candidates: list[dict], root: str) -> tuple[str, list[dict]]:
    """Render ``url Nd, url Ne`` and return ``(text, candidates)``."""
    parts: list[str] = []
    for cand in candidates:
        src = rootify(cand.get("src"), root)
        if not src or not cand.get("descriptor"):
            continue
        parts.append(f"{src} {cand['descriptor']}")
    return ", ".join(parts), candidates


# --------------------------------------------------------------------------
# manifest normalisation (laws 1 + 2)
# --------------------------------------------------------------------------
def normalise_manifest(raw) -> tuple[dict, list[str]]:
    """Accept an object or a bare list; return ``(manifest, structural_findings)``."""
    findings: list[str] = []
    if isinstance(raw, list):
        raw = {"assets": raw}
    if not isinstance(raw, dict):
        return {"assets": []}, ["manifest_not_object"]
    manifest = dict(raw)
    assets = manifest.get("assets")
    if assets is None:
        for key in ("image_assets", "images", "items", "records"):
            if isinstance(manifest.get(key), list):
                assets = manifest[key]
                findings.append(f"manifest_key_{key}")
                break
    if assets is None:
        return manifest, findings + ["assets_missing"]
    if not isinstance(assets, list):
        return manifest, findings + ["assets_not_list"]
    manifest["assets"] = assets
    return manifest, findings


def normalise_asset(item, index: int) -> dict:
    """Coerce one manifest entry into the internal asset shape."""
    asset = item if isinstance(item, dict) else {}
    slug = _clean(asset.get("slug") or asset.get("name"))
    ident = _clean(asset.get("id")) or slug or f"asset-{index + 1}"
    width = _int(asset.get("width"), 0)
    height = _int(asset.get("height"), 0)
    alt_raw = asset.get("alt")
    alt_text = alt_raw if isinstance(alt_raw, str) else ""
    return {
        "index": index,
        "id": ident,
        "slug": slug,
        "alt": alt_text,
        "alt_raw": alt_raw,
        "caption": _clean(asset.get("caption")),
        "src": _clean(asset.get("src") or asset.get("url")),
        "width": width,
        "height": height,
        "aspect": _clean(asset.get("aspect") or asset.get("ratio")),
        "srcset": parse_srcset(asset.get("srcset") or asset.get("srcset_candidates")),
        "sizes": _clean(asset.get("sizes")),
        "sources": normalise_sources(asset.get("sources") or asset.get("art_sources")),
        "loading": _clean(asset.get("loading")),
        "decoding": _clean(asset.get("decoding")),
        "fetchpriority": _clean(asset.get("fetchpriority") or asset.get("fetch_priority")),
        "decorative": bool(asset.get("decorative")) or alt_text.strip() == "",
        "unknown_keys": sorted(
            k for k in asset if k not in ASSET_KNOWN_KEYS
        ),
    }


ASSET_KNOWN_KEYS = frozenset(
    {
        "id", "slug", "name", "alt", "caption", "src", "url", "width", "height",
        "aspect", "ratio", "srcset", "srcset_candidates", "sizes", "sources",
        "art_sources", "loading", "decoding", "fetchpriority", "fetch_priority",
        "decorative",
    }
)


def normalise_sources(items) -> list[dict]:
    out: list[dict] = []
    if not isinstance(items, (list, tuple)):
        return out
    for item in items:
        if isinstance(item, str):
            out.append({"src": _clean(item), "media": None, "type": None,
                        "srcset": [], "width": None, "height": None,
                        "sizes": None})
            continue
        if not isinstance(item, dict):
            continue
        w = _int(item.get("width"), 0)
        h = _int(item.get("height"), 0)
        out.append(
            {
                "src": _clean(item.get("src") or item.get("url")),
                "media": _clean(item.get("media")),
                "type": _clean(item.get("type")),
                "srcset": parse_srcset(item.get("srcset")),
                "width": w or None,
                "height": h or None,
                "sizes": _clean(item.get("sizes")),
            }
        )
    return out


# --------------------------------------------------------------------------
# per-asset computation
# --------------------------------------------------------------------------
def _finding(asset_id: str, kind: str, severity: str, detail: str) -> dict:
    return {"asset": asset_id, "kind": kind, "severity": severity, "detail": detail}


def compute_asset(asset: dict, root: str, lcp: bool) -> tuple[dict, list[dict]]:
    """Build the markup for one asset.  Returns ``(asset, findings)``."""
    aid = asset["id"]
    f: list[dict] = []
    VIOL = lambda k, d: f.append(_finding(aid, k, "violation", d))
    WARN = lambda k, d: f.append(_finding(aid, k, "warning", d))
    INFO = lambda k, d: f.append(_finding(aid, k, "info", d))

    # -- law 2: required fields -------------------------------------------
    for field in ("id", "alt", "src", "width", "height"):
        if field in ("width", "height"):
            if asset[field] <= 0:
                VIOL("asset_required_field", f"{field} missing or non-positive")
        elif field == "alt":
            if asset["alt_raw"] is None or (
                isinstance(asset["alt_raw"], str) and not asset["alt_raw"].strip()
                and not asset["decorative"]
            ):
                VIOL("asset_required_field", "alt missing or blank")
        elif field == "src":
            # `src` is the FALLBACK (law 9).  An asset that offers art-direction
            # <source> elements needs no bare src, so it is not unconditionally
            # required — only when there is nothing else to render.
            if not asset["src"] and not asset["sources"]:
                VIOL("asset_required_field", "src missing and there are no sources")
        else:
            if not asset[field]:
                VIOL("asset_required_field", f"{field} missing or blank")

    if not asset["id"]:
        asset["id"] = f"asset-{asset['index'] + 1}"
        aid = asset["id"]

    # -- law 4: aspect ratio ----------------------------------------------
    fr = ratio_fraction(asset["width"], asset["height"])
    ratio_text = format_ratio(fr)
    if asset["aspect"]:
        declared = ratio_fraction(*_split_aspect(asset["aspect"]))
        if declared is None:
            VIOL("aspect_unparsable", f"aspect {asset['aspect']!r} is not W:H")
        elif fr is not None and declared != fr:
            VIOL("aspect_mismatch", f"declared {asset['aspect']} but measured {ratio_text}")

    # -- law 14: loading / decoding / fetchpriority -----------------------
    loading = (asset["loading"] or "").lower() or None
    if asset["loading"] and loading not in LOADING_OK:
        VIOL("loading_bad", f"loading={asset['loading']!r}")
    decoding = (asset["decoding"] or "").lower() or None
    if asset["decoding"] and decoding not in DECODING_OK:
        VIOL("decoding_bad", f"decoding={asset['decoding']!r}")
    fp = (asset["fetchpriority"] or "").lower() or None
    if asset["fetchpriority"] and fp not in FETCHPRIORITY_OK:
        VIOL("fetchpriority_bad", f"fetchpriority={asset['fetchpriority']!r}")
    if lcp and loading == "lazy":
        VIOL("lcp_asset_lazy", "the first asset is the LCP candidate and must not be lazy")
    if not lcp and fp == "high":
        WARN("fetchpriority_non_first", "fetchpriority=high on a non-first asset")

    # -- law 5: srcset descriptors ----------------------------------------
    candidates = asset["srcset"]
    seen_desc: set[str] = set()
    width_descriptors = 0
    for cand in candidates:
        desc = cand.get("descriptor")
        if not desc or not cand.get("src"):
            WARN("srcset_entry_incomplete", "a srcset entry has no usable src+descriptor")
            continue
        wm = _W_DESCRIPTOR_RE.match(desc)
        xm = _X_DESCRIPTOR_RE.match(desc)
        if wm:
            width_descriptors += 1
            declared_w = cand.get("width")
            if declared_w is None:
                WARN("srcset_width_undeclared", f"{desc} candidate declares no width")
            elif declared_w != int(float(wm.group("n"))):
                VIOL("srcset_width_mismatch",
                  f"{desc} candidate declares width={declared_w}")
        elif xm:
            density = cand.get("density")
            if density is None or density <= 0:
                VIOL("srcset_density_bad", f"{desc} is not a positive number")
        else:
            VIOL("srcset_descriptor_bad", f"descriptor {desc!r} is neither Nw nor Nx")
        if desc in seen_desc:
            WARN("srcset_duplicate_descriptor", f"duplicate descriptor {desc}")
        seen_desc.add(desc)

    # -- laws 6 + 7: sizes -------------------------------------------------
    sizes = asset["sizes"]
    if sizes:
        if not candidates:
            VIOL("sizes_without_srcset", "sizes is present but there is no srcset at all")
        elif width_descriptors == 0:
            VIOL("sizes_needs_width_descriptors",
              "sizes is present but no srcset entry uses a width descriptor")
        _, auto_kind = sizes_auto_ok(sizes)
        if auto_kind:
            VIOL(auto_kind, f"sizes={sizes!r}")
        if sizes_has_auto(sizes) and asset["width"] <= 0:
            VIOL("sizes_auto_without_width",
              'sizes="auto" needs the width attribute to derive a layout size')
        for entry in split_sizes(sizes):
            if entry == "auto":
                continue
            if not _sizes_entry_plausible(entry):
                WARN("sizes_entry_unparsable", f"entry {entry!r}")
    elif width_descriptors:
        VIOL("srcset_widths_need_sizes",
          f"{width_descriptors} width descriptors but no sizes attribute")

    # -- law 8: art direction ---------------------------------------------
    sources = asset["sources"]
    for i, src in enumerate(sources):
        label = f"source[{i}]"
        if src["media"] and not src["srcset"] and not src["src"]:
            VIOL("source_media_without_srcset", f"{label} has media but no srcset")
        if src["type"] is None and "type" in src and src.get("type") == "":
            VIOL("source_type_blank", f"{label} has a blank type")
        if not src["media"] and not src["type"]:
            VIOL("source_neither_media_nor_type", f"{label} is a no-op source")
        if src["media"] and not media_plausible(src["media"]):
            WARN("source_media_unparsable", f"{label} media={src['media']!r}")
        if src["width"] or src["height"]:
            if not (src["width"] and src["height"]):
                VIOL("cls_unreserved_source", f"{label} declares only one dimension")
            else:
                sfr = ratio_fraction(src["width"], src["height"])
                if fr is not None and sfr is not None and sfr != fr:
                    WARN("source_aspect_differs",
                      f"{label} is {format_ratio(sfr)} vs {ratio_text} (legal art direction)")
        else:
            WARN("cls_unreserved_source", f"{label} declares no width/height")

    # -- law 9: fallback ---------------------------------------------------
    if not sources and not asset["src"]:
        VIOL("asset_without_src_and_sources", "no src and no art-direction sources")
    img_src_widths = {
        c["width"] for c in candidates
        if c.get("width") and _W_DESCRIPTOR_RE.match(c.get("descriptor") or "")
    }
    if asset["src"] and img_src_widths and asset["width"] not in img_src_widths:
        WARN("img_src_not_in_srcset",
          f"src is not among the {asset['width']}w candidates")

    # -- law 10: alt -------------------------------------------------------
    alt = asset["alt"] or ""
    if len(alt) > ALT_MAX:
        WARN("alt_too_long", f"alt is {len(alt)} chars (limit {ALT_MAX})")
    if alt == "":
        INFO("decorative_alt", "empty alt marks the image decorative")
    if asset["decorative"] and alt:
        WARN("decorative_alt_conflict", "decorative=true but alt is non-empty")

    # -- law 14b: unknown keys pass through (w321 law 14) ------------------
    for key in asset["unknown_keys"]:
        WARN("unknown_asset_key", f"unrecognised manifest key {key!r} (passed through)")

    # -- law 13: URL classification (the deliverable is a URL, so CLASS it) --
    src_class = classify_url(asset["src"])
    if src_class == "src_bare":
        WARN("src_not_root_relative",
          f"src={asset['src']!r} has no leading slash and no scheme")
    elif src_class == "src_protocol_relative":
        WARN("src_protocol_relative", f"src={asset['src']!r} is protocol-relative")
    elif src_class == "src_scheme_other":
        WARN("src_scheme_other", f"src={asset['src']!r} uses a non-http(s) scheme")
    bare = [
        c.get("descriptor") for c in candidates
        if classify_url(c.get("src")) == "src_bare"
    ]
    if bare:
        WARN("srcset_not_root_relative",
          f"{len(bare)} srcset candidate(s) are not root-relative")

    # -- build the markup --------------------------------------------------
    srcset_text, _ = render_srcset(candidates, root)
    img_attrs: list[str] = []
    img_src = rootify(asset["src"], root)
    if img_src:
        img_attrs.append(f'src="{_esc(img_src)}"')
    if srcset_text:
        img_attrs.append(f'srcset="{_esc(srcset_text)}"')
    if sizes:
        img_attrs.append(f'sizes="{_esc(sizes)}"')
    if asset["width"] > 0:
        img_attrs.append(f'width="{asset["width"]}"')
    if asset["height"] > 0:
        img_attrs.append(f'height="{asset["height"]}"')
    img_attrs.append(f'alt="{_esc(alt)}"')
    if loading:
        img_attrs.append(f'loading="{_esc(loading)}"')
    if decoding:
        img_attrs.append(f'decoding="{_esc(decoding)}"')
    if fp:
        img_attrs.append(f'fetchpriority="{_esc(fp)}"')
    if not decoding:
        # Default: async decoding keeps the main thread free while the image
        # decodes, which is the CLS-safe choice (law 3 + web.dev /optimize-cls).
        img_attrs.append('decoding="async"')

    source_html: list[str] = []
    for src in sources:
        attrs: list[str] = []
        s_srcset, _ = render_srcset(src["srcset"], root)
        s_src = rootify(src["src"], root)
        if s_srcset:
            attrs.append(f'srcset="{_esc(s_srcset)}"')
        elif s_src:
            attrs.append(f'srcset="{_esc(s_src)}"')
        if src["media"]:
            attrs.append(f'media="{_esc(src["media"])}"')
        if src["type"]:
            attrs.append(f'type="{_esc(src["type"])}"')
        if src["sizes"]:
            attrs.append(f'sizes="{_esc(src["sizes"])}"')
        if src["width"]:
            attrs.append(f'width="{src["width"]}"')
        if src["height"]:
            attrs.append(f'height="{src["height"]}"')
        source_html.append("    " + "<source " + " ".join(attrs) + ">")

    img_tag = "<img " + " ".join(img_attrs) + ">"
    if source_html:
        picture_html = "<picture>\n" + "\n".join(source_html) + "\n    " + img_tag + "\n  </picture>"
    else:
        picture_html = img_tag

    fig_id = f"fig-{_slugify(aid)}"
    cap_id = f"cap-{_slugify(aid)}"
    figure_attrs = [f'id="{_esc(fig_id)}"', 'class="asset"']
    if asset["decorative"]:
        figure_attrs.append('data-decorative="true"')
    fig = f'<figure {" ".join(figure_attrs)}>\n  {picture_html}'
    if asset["caption"]:
        fig += f'\n  <figcaption id="{_esc(cap_id)}">{_esc(asset["caption"])}</figcaption>'
    fig += "\n</figure>"

    out = dict(asset)
    out.update(
        {
            "ratio": fr,
            "ratio_text": ratio_text,
            "src_class": src_class,
            "srcset_text": srcset_text,
            "img_src": img_src,
            "picture_html": picture_html,
            "figure_html": fig,
            "fig_id": fig_id,
            "cap_id": cap_id,
            "n_sources": len(sources),
            "n_candidates": len(candidates),
            "n_width_candidates": width_descriptors,
            "uses_sizes_auto": sizes_has_auto(sizes),
            "contain_intrinsic_px": AUTO_CONTAIN_INTRINSIC if sizes_has_auto(sizes) else None,
        }
    )
    return out, f


def _split_aspect(text: str) -> tuple[int, int]:
    """``"16:9"`` / ``"16 / 9"`` / ``"1.78"`` -> ``(w, h)`` or ``(0, 0)``."""
    t = text.strip()
    m = re.match(r"^(\d+(?:\.\d+)?)\s*[:/]\s*(\d+(?:\.\d+)?)$", t)
    if m:
        return _int(float(m.group(1)), 0), _int(float(m.group(2)), 0)
    m = re.match(r"^(\d+(?:\.\d+)?)x$", t, re.IGNORECASE)
    if m:
        return 1, _int(float(m.group(1)), 0)
    try:
        # A bare decimal is parsed as 100:N.  ``_int`` rejects a non-integral
        # float, so round explicitly — otherwise EVERY decimal aspect collapsed
        # to height 0 and became unparsable, contradicting the docstring.
        return 100, (int(round(100 / float(t))) if float(t) else 0)
    except ValueError:
        return 0, 0


def _sizes_entry_plausible(entry: str) -> bool:
    """A ``sizes`` entry is ``<media-condition> <length>`` or a bare length."""
    t = entry.strip()
    if not t:
        return False
    if t.endswith(("px", "vw", "vh", "em", "rem", "%", "ch", "ex", "vmin", "vmax")):
        return True
    if t.startswith("(") and ")" in t:
        return bool(re.search(r"\)\s*[-\d]", t))
    return bool(re.match(r"^-?\d*\.?\d+(px|vw|vh|em|rem|%)?$", t))


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")
    return slug or "asset"


# --------------------------------------------------------------------------
# duplicate ids (law 11)
# --------------------------------------------------------------------------
def flag_duplicate_ids(assets: list[dict]) -> list[dict]:
    counts: dict[str, int] = {}
    for asset in assets:
        counts[asset["id"]] = counts.get(asset["id"], 0) + 1
    out: list[dict] = []
    for asset in assets:
        if counts[asset["id"]] > 1:
            out.append(
                _finding(asset["id"], "duplicate_asset_id", "violation",
                         f"id appears {counts[asset['id']]} times")
            )
    return out


# --------------------------------------------------------------------------
# self-audit (law 20)
# --------------------------------------------------------------------------
class _ImgAudit(HTMLParser):
    """Collect every ``<img>`` and ``<picture>`` start tag in a fragment."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.imgs: list[dict] = []
        self.pictures = 0
        self.sources = 0
        self.tags: set[str] = set()

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        d = dict(attrs)
        if tag == "img":
            self.imgs.append(d)
        elif tag == "picture":
            self.pictures += 1
        elif tag == "source":
            self.sources += 1


def self_audit(assets: list[dict], fragment: str) -> list[dict]:
    """Re-parse the emitted fragment and assert laws 3 + 4 + 20 hold."""
    parser = _ImgAudit()
    parser.feed(fragment)
    parser.close()
    out: list[dict] = []
    if len(parser.imgs) != len(assets):
        out.append(
            _finding("*", "audit_img_count", "violation",
                     f"fragment has {len(parser.imgs)} <img> for {len(assets)} assets")
        )
    for asset, img in zip(assets, parser.imgs):
        w = _int(img.get("width"), 0)
        h = _int(img.get("height"), 0)
        if not w or not h:
            out.append(
                _finding(asset["id"], "audit_missing_dimensions", "violation",
                         "the emitted <img> has no width/height pair (law 3)")
            )
            continue
        got = ratio_fraction(w, h)
        want = ratio_fraction(asset["width"], asset["height"])
        if got is not None and want is not None and got != want:
            out.append(
                _finding(asset["id"], "audit_aspect_drift", "violation",
                         f"emitted {format_ratio(got)} but the manifest declares {format_ratio(want)}")
            )
    return out


# --------------------------------------------------------------------------
# fragment + document rendering
# --------------------------------------------------------------------------
def render_fragment(assets: list[dict]) -> str:
    """Law 21: ONLY ``<picture>``/``<img>`` markup, no shell of any kind."""
    return "\n".join(a["figure_html"] for a in assets) + "\n"


_STYLE = """
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  body { margin: 0; padding: 2rem 1.5rem 4rem; background: #0d1117; color: #e6edf3;
         font: 15px/1.6 ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif; }
  main { max-width: 78rem; margin: 0 auto; }
  h1 { font-size: 1.6rem; margin: 0 0 .35rem; letter-spacing: -.01em; }
  h2 { font-size: 1.05rem; margin: 2.2rem 0 .6rem; color: #79c0ff;
       text-transform: uppercase; letter-spacing: .06em; }
  p.sub { margin: 0 0 1.4rem; color: #8b949e; font-size: .85rem; }
  .status { display: inline-block; padding: .35rem .7rem; border-radius: 999px;
            font-size: .78rem; font-weight: 600; letter-spacing: .03em;
            border: 1px solid #30363d; background: #161b22; color: #8b949e; }
  .status.v { border-color: #f8514966; color: #ff7b72; }
  .status.w { border-color: #d2992266; color: #e3b341; }
  .status.c { border-color: #3fb95066; color: #56d364; }
  section.asset { border: 1px solid #21262d; border-radius: 10px; padding: 1rem;
                  margin: 0 0 1.2rem; background: #010409; }
  section.asset > h3 { font-size: .9rem; margin: 0 0 .7rem; color: #79c0ff;
                       font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  figure.asset { margin: 0; }
  figure.asset img { max-width: 100%; height: auto; display: block;
                     border: 1px solid #21262d; border-radius: 6px; background: #161b22; }
  figcaption { margin-top: .5rem; font-size: .8rem; color: #8b949e; }
  pre { margin: .6rem 0 0; padding: .8rem; overflow-x: auto; background: #161b22;
        border: 1px solid #21262d; border-radius: 8px; font-size: .76rem;
        line-height: 1.5; color: #c9d1d9; }
  code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  table { width: 100%; border-collapse: collapse; font-size: .8rem; margin-top: .5rem; }
  caption { text-align: left; color: #8b949e; font-size: .76rem; padding-bottom: .4rem; }
  th, td { text-align: left; padding: .4rem .55rem; border-bottom: 1px solid #21262d;
           vertical-align: top; }
  th { color: #79c0ff; font-weight: 600; white-space: nowrap; }
  td.num { font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
           text-align: right; white-space: nowrap; }
  tbody tr:hover { background: #161b22; }
  .k { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: .76rem; }
  .v { color: #ff7b72; } .w { color: #e3b341; } .i { color: #8b949e; }
  footer { margin-top: 2.5rem; padding-top: 1rem; border-top: 1px solid #21262d;
           color: #6e7681; font-size: .74rem; }
"""


def _style() -> str:
    return _STYLE


def _counts(findings: list[dict]) -> tuple[int, int, int]:
    v = sum(1 for x in findings if x["severity"] == "violation")
    w = sum(1 for x in findings if x["severity"] == "warning")
    i = sum(1 for x in findings if x["severity"] == "info")
    return v, w, i


def _asset_section(asset: dict, n_v: int, n_w: int) -> str:
    badge = "ok"
    cls = "c"
    if n_v:
        badge = f"{n_v} violation{'s' if n_v != 1 else ''}"
        cls = "v"
    elif n_w:
        badge = f"{n_w} warning{'s' if n_w != 1 else ''}"
        cls = "w"
    lines = [
        f'<section class="asset" aria-labelledby="{_esc(asset["fig_id"])}-h">',
        f'  <h3 id="{_esc(asset["fig_id"])}-h">'
        f'<code>{_esc(asset["id"])}</code> '
        f'<span class="status {cls}">{_esc(badge)}</span></h3>',
        "  " + asset["figure_html"].replace("\n", "\n  "),
        f'  <p class="sub"><code>sizes</code> {_esc(asset["sizes"] or EM_DASH)} · '
        f'<code>{asset["n_width_candidates"]}</code> width candidate(s) · '
        f'<code>{asset["n_sources"]}</code> art-direction source(s) · '
        f'ratio <code>{_esc(asset["ratio_text"])}</code>'
        + (
            f' · <code>contain-intrinsic-size: {asset["contain_intrinsic_px"]}px</code>'
            if asset["contain_intrinsic_px"]
            else ""
        )
        + "</p>",
        "  <pre><code>" + _esc(asset["figure_html"]) + "</code></pre>",
        "</section>",
    ]
    return "\n".join(lines)


def _audit_table(assets: list[dict], audit: list[dict]) -> str:
    rows = []
    for asset in assets:
        f = asset["findings"] + [
            x for x in audit if x["asset"] in (asset["id"], "*")
        ]
        v, w, _ = _counts(f)
        kind_sev: dict[str, str] = {}
        for x in f:
            kind_sev.setdefault(x["kind"], x["severity"])
        kinds = ", ".join(
            f'<code class="{kind_sev[k][0]}">{_esc(k)}</code>' for k in sorted(kind_sev)
        ) or EM_DASH
        rows.append(
            "<tr>"
            f'<th scope="row"><code>{_esc(asset["id"])}</code></th>'
            f'<td class="num">{_esc(asset["width"])}&times;{_esc(asset["height"])}</td>'
            f'<td class="num">{_esc(asset["ratio_text"])}</td>'
            f'<td class="num">{asset["n_width_candidates"]}</td>'
            f'<td class="num">{asset["n_sources"]}</td>'
            f'<td class="num">{asset["n_candidates"]}</td>'
            f'<td>{_esc(asset["sizes"] or EM_DASH)}</td>'
            f'<td>{_esc(asset["loading"] or EM_DASH)}</td>'
            f'<td>{_esc(asset["fetchpriority"] or EM_DASH)}</td>'
            f'<td class="num">{v}</td><td class="num">{w}</td>'
            f'<td>{kinds}</td>'
            "</tr>"
        )
    return (
        '<table>\n'
        "<caption>Per-asset audit. Every row is a manifest entry; "
        "every count is recomputed from the emitted markup.</caption>\n"
        "<thead>\n<tr>"
        '<th scope="col">asset</th><th scope="col">declared</th>'
        '<th scope="col">ratio</th><th scope="col">w-cand</th>'
        '<th scope="col">sources</th><th scope="col">cands</th>'
        '<th scope="col">sizes</th><th scope="col">loading</th>'
        '<th scope="col">fetchprio</th><th scope="col">V</th>'
        '<th scope="col">W</th><th scope="col">finding kinds</th>'
        "</tr>\n</thead>\n<tbody>\n" + "\n".join(rows) + "\n</tbody>\n</table>"
    )


def _findings_table(findings: list[dict]) -> str:
    rows = []
    for x in findings:
        rows.append(
            "<tr>"
            f'<th scope="row"><code>{_esc(x["asset"])}</code></th>'
            f'<td><span class="{x["severity"][0]}">{_esc(x["severity"])}</span></td>'
            f'<td><code>{_esc(x["kind"])}</code></td>'
            f'<td>{_esc(x["detail"])}</td>'
            "</tr>"
        )
    return (
        '<table>\n'
        "<caption>Every finding, sorted by (asset, kind, severity, detail) — "
        "law 16 determinism.</caption>\n"
        "<thead>\n<tr>"
        '<th scope="col">asset</th><th scope="col">severity</th>'
        '<th scope="col">kind</th><th scope="col">detail</th>'
        "</tr>\n</thead>\n<tbody>\n" + "\n".join(rows) + "\n</tbody>\n</table>"
    )


def _empty_table(empty: str) -> str:
    return (
        '<table>\n<caption>' + _esc(empty) + '</caption>\n<thead>\n<tr>'
        '<th scope="col">&mdash;</th></tr>\n</thead>\n<tbody>\n</tbody>\n</table>'
    )


def render_doc(state: dict) -> str:
    """Law 13: offline, dark, zero external resource, one ``h1``, real table."""
    assets = state["assets"]
    findings = state["findings"]
    v, w, i = _counts(findings)
    audit = state["audit"]
    av, aw, _ = _counts(audit)
    total_v = v + av
    total_w = w + aw
    badge_cls = "v" if total_v else ("w" if total_w else "c")
    badge_txt = (
        f"{total_v} violation{'s' if total_v != 1 else ''}, "
        f"{total_w} warning{'s' if total_w != 1 else ''}"
        if (total_v or total_w)
        else "clean"
    )
    now = state["generated_utc"]
    title = state["title"]

    sections = []
    for asset in assets:
        af = [x for x in findings if x["asset"] == asset["id"]]
        nv, nw, _ = _counts(af)
        sections.append(_asset_section(asset, nv, nw))

    ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "Dataset",
            "name": title,
            "description": (
                f"Synthetic image-asset manifest rendered to accessible CLS-safe "
                f"<picture> and width/height snippets. {len(assets)} assets, "
                f"{total_v} violations, {total_w} warnings."
            ),
            "schemaVersion": SCHEMA,
            "variableMeasured": [
                {"@type": "PropertyValue", "name": "assets", "value": len(assets)},
                {"@type": "PropertyValue", "name": "violations", "value": total_v},
                {"@type": "PropertyValue", "name": "warnings", "value": total_w},
            ],
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    # w321 escape law: a <script> body is RAW TEXT, so character references are
    # NOT decoded there.  Escape < and > as JSON \u003c / \u003e — which also
    # closes the `</script` breakout hole — and leave & literal.
    ld = ld.replace("<", "\\u003c").replace(">", "\\u003e")

    return "\n".join(
        [
            "<!DOCTYPE html>",
            '<html lang="en">',
            "<head>",
            '<meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width, initial-scale=1">',
            f"<title>{_esc(title)}</title>",
            f'<script type="application/ld+json">{ld}</script>',
            "<style>" + _style() + "</style>",
            "</head>",
            '<body>',
            '<main role="main">',
            f"<h1>{_esc(title)}</h1>",
            f'<p class="sub">generated {now} &middot; schema <code>{_esc(SCHEMA)}</code> '
            f"&middot; pure stdlib, offline, zero external resource &middot; "
            f'<code>--emit-fragment</code> writes the bare markup</p>',
            f'<p><span class="status {badge_cls}" role="status">{_esc(badge_txt)}</span></p>',
            "<h2>Rendered assets</h2>",
            "\n".join(sections),
            "<h2>Per-asset audit</h2>",
            _audit_table(assets, audit) if assets else _empty_table("no assets"),
            "<h2>Findings</h2>",
            (_findings_table(findings + audit) if (findings or audit)
             else _empty_table("no findings — every law holds")),
            "<h2>Self-audit</h2>",
            "<p>The emitted fragment is re-parsed with <code>html.parser</code> and "
            "asserted against the manifest: the <code>&lt;img&gt;</code> count, the "
            "presence of a <code>width</code>/<code>height</code> pair on every "
            "<code>&lt;img&gt;</code>, and the reduced aspect ratio of each pair "
            "(laws 3, 4 and 20).</p>",
            _findings_table(audit) if audit else _empty_table("self-audit clean"),
            "<footer>",
            f"{len(assets)} assets &middot; {total_v} violations &middot; "
            f"{total_w} warnings &middot; {i} informational &middot; "
            f"21 laws &middot; wave 322 et6_l7_repo_hygiene_and_tests",
            "</footer>",
            "</main>",
            "</body>",
            "</html>",
            "",
        ]
    )


# --------------------------------------------------------------------------
# compute
# --------------------------------------------------------------------------
def compute(manifest_raw, title: str, root: str = "",
            generated: str | None = None) -> dict:
    """Normalise, compute every asset, sort findings, self-audit."""
    manifest, structural = normalise_manifest(manifest_raw)
    assets_raw = manifest.get("assets") or []
    findings: list[dict] = []
    assets: list[dict] = []
    for index, item in enumerate(assets_raw):
        asset = normalise_asset(item, index)
        asset, f = compute_asset(asset, root, lcp=(index == 0))
        asset["findings"] = f
        assets.append(asset)
        findings.extend(f)
    findings.extend(
        _finding("*", kind, "violation" if kind in ("assets_missing", "assets_not_list",
                                                    "manifest_not_object") else "info",
                 f"manifest structure: {kind}")
        for kind in structural
    )
    dupes = flag_duplicate_ids(assets)
    findings.extend(dupes)
    for asset in assets:
        # Attach the duplicate-id finding to the asset rows too, so the
        # per-asset audit table and the --json per-asset violation counts agree
        # with the global findings list (law 18).
        asset["findings"] = sorted(
            asset["findings"] + [d for d in dupes if d["asset"] == asset["id"]],
            key=lambda x: (x["kind"], x["severity"], x["detail"]),
        )
    fragment = render_fragment(assets) if assets else ""
    audit = self_audit(assets, fragment) if assets else []
    findings.sort(key=lambda x: (x["asset"], x["kind"], x["severity"], x["detail"]))
    state = {
        "schema": SCHEMA,
        "manifest_schema": _clean(manifest.get("schema")) or MANIFEST_SCHEMA,
        "title": title,
        "root": root,
        "generated_utc": _generated_stamp(generated),
        "assets": assets,
        "findings": findings,
        "audit": audit,
        "fragment": fragment,
        "n_assets": len(assets),
    }
    v, w, i = _counts(findings + audit)
    state["n_violations"] = v
    state["n_warnings"] = w
    state["n_info"] = i
    return state


def _json_payload(state: dict, doc: str) -> dict:
    """Law 18: counts only, plus byte-identical html_bytes / html_sha256."""
    raw = doc.encode("utf-8")
    records = []
    for asset in state["assets"]:
        f = [x for x in state["findings"] if x["asset"] == asset["id"]]
        af = [x for x in state["audit"] if x["asset"] == asset["id"]]
        v, w, i = _counts(f + af)
        records.append(
            {
                "id": asset["id"],
                "declared": f'{asset["width"]}x{asset["height"]}',
                "ratio": asset["ratio_text"],
                "src": asset["img_src"],
                "srcset_bytes": len(asset["srcset_text"].encode("utf-8")),
                "sizes": asset["sizes"],
                "uses_sizes_auto": asset["uses_sizes_auto"],
                "contain_intrinsic_px": asset["contain_intrinsic_px"],
                "n_width_candidates": asset["n_width_candidates"],
                "n_sources": asset["n_sources"],
                "n_candidates": asset["n_candidates"],
                "loading": asset["loading"],
                "fetchpriority": asset["fetchpriority"],
                "picture_bytes": len(asset["picture_html"].encode("utf-8")),
                "violations": v,
                "warnings": w,
                "info": i,
            }
        )
    v, w, i = _counts(state["findings"] + state["audit"])
    return {
        "schema": SCHEMA,
        "manifest_schema": state["manifest_schema"],
        "title": state["title"],
        "root": state["root"],
        "generated_utc": state["generated_utc"],
        "n_assets": state["n_assets"],
        "violations": v,
        "warnings": w,
        "info": i,
        "rc": (2 if (state["n_assets"] == 0 or not state["generated_utc"])
               else (1 if v else 0)),
        "html_bytes": len(raw),
        "html_sha256": hashlib.sha256(raw).hexdigest(),
        "fragment_sha256": hashlib.sha256(
            state["fragment"].encode("utf-8")
        ).hexdigest(),
        "records": records,
        "finding_kinds": sorted({x["kind"] for x in state["findings"] + state["audit"]}),
    }


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="build_image_srcset_html.py",
        description="Accessible CLS-safe <picture> + width/height HTML snippets "
        "from a synthetic image-asset manifest.",
    )
    p.add_argument("manifest", help="path to the asset-manifest JSON")
    p.add_argument("--out", help="write the HTML here instead of stdout")
    p.add_argument("--title", help="document title (default: the manifest title)")
    p.add_argument("--root", default="", help="prefix every emitted URL, exactly once")
    p.add_argument("--generated", default=None,
                   help="pin the RFC 3339 UTC stamp (law 16 determinism); "
                        "a malformed stamp is rc 2")
    p.add_argument("--json", action="store_true", dest="as_json",
                   help="emit the counts-only JSON payload")
    p.add_argument("--emit-fragment", action="store_true",
                   help="write ONLY the <picture>/<img> markup, no shell (law 21)")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    path = Path(args.manifest)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not text.strip():
        print("error: manifest is empty", file=sys.stderr)
        return 2
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    title = _clean(args.title) or _clean(
        (raw.get("title") if isinstance(raw, dict) else None)
    ) or "Portfolio image srcset & aspect-ratio audit"

    state = compute(raw, title, root=args.root, generated=args.generated)
    doc = render_fragment(state["assets"]) if args.emit_fragment else render_doc(state)
    payload = _json_payload(state, doc)

    if args.as_json:
        out = json.dumps(payload, indent=1, ensure_ascii=False, sort_keys=True) + "\n"
    else:
        out = doc

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(out, encoding="utf-8")
    else:
        sys.stdout.write(out)

    if args.as_json:
        print(
            f"{payload['n_assets']} assets | {payload['violations']} violations | "
            f"{payload['warnings']} warnings | rc {payload['rc']}",
            file=sys.stderr,
        )
    return payload["rc"]


if __name__ == "__main__":
    raise SystemExit(main())