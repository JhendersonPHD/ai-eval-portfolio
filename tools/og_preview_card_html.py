#!/usr/bin/env python3
"""og_preview_card_html.py — OpenGraph social-share preview CARD mockup CLI (wave 320).

Pure-stdlib CLI: a synthetic page descriptor JSON (the SAME schema as
``build_og_meta.py``, wave 312) plus a platform selection
-> one accessible, offline, dark-theme HTML document rendering a social-share
preview card PER PLATFORM: media panel at the declared aspect ratio, site
name, display domain, title, description, type/card badges, and a per-platform
character-budget line.

Complementary, NOT redundant with ``build_og_meta.py``: that tool emits the
``<meta>`` rows for ``<head>``; this tool renders the VISUAL unfurl a reader
actually sees. Both share the descriptor schema, the required-field law, the
``twitter:card`` derivation law and the ``type`` law, so a descriptor that is
valid for one is valid for the other and the two can never disagree.

Laws pinned (18):

1. Descriptor law — a non-object or empty-object descriptor is ``rc 2``
   (house empty-input law, identical to ``build_og_meta.py``).
2. Required-field law — ``title`` and ``url`` are required; either missing ->
   violation ``title_missing`` / ``url_missing`` and rc 1 (fail-closed).
3. type law — default ``website``; a value outside
   {article, website, profile, object} -> violation ``type_invalid`` and the
   default is used.
4. twitter:card derivation law — an explicit ``twitter_card`` wins; else
   image present -> ``summary_large_image``, else ``summary``. Byte-identical
   rule to ``build_og_meta.py`` so the meta tags and the card mockup agree.
5. Platform law — the platform set is FIXED and ordered
   (twitter, linkedin, facebook); ``--platform`` narrows it, an unknown name
   is ``rc 2``. Cards render in that order, never in descriptor order.
6. Character-budget law — per-platform title/description budgets from
   ``PLATFORMS``; over-budget text is truncated ONCE in ``compute()`` so the
   card and the ``--json`` report can never disagree, and the warning detail
   carries the ORIGINAL length. ``--title-chars`` / ``--desc-chars`` override
   the budget for every platform; ``0`` disables truncation.
7. Word-boundary law — truncation backs off to the last space before the cut
   when that still keeps >= 70% of the budget, else it hard-cuts. The
   ellipsis is appended AFTER the boundary, so the shown CONTENT is <= limit.
8. Aspect-ratio law — ``image_width``/``image_height`` reduce to an exact
   ``fractions.Fraction``; 40:21 (1200x630, the og:image recommendation),
   16:9 (1200x675, the X/Twitter card size) and 2:1 (X's own documented
   ``summary_large_image`` ratio, min 300x157, max 4096x4096) are all
   ACCEPTED. Anything narrower -> ``image_ratio_narrow``, wider ->
   ``image_ratio_wide``.
9. Image-dimension law — missing or non-positive dimensions -> warning
   ``image_dimensions_missing`` (crawlers cannot reserve space, so the page
   layout shifts); the media panel then falls back to the platform default
   ratio 1200/630.
10. Contrast law — every TEXT-bearing palette pair is measured with the WCAG
    2.1 relative-luminance formula and must reach ``--min-contrast``
    (default 4.5, AA for normal text). ``RULE`` is a border colour and is
    deliberately NOT a text pair, so it is never audited. A failing pair is a
    violation ``contrast_low`` — the tool grades its own palette.
11. Zero-resource law — the document contains no ``<script``, no ``<link``,
    no ``src=``, no ``@import`` and no ``url(``: descriptor URLs appear only
    as escaped TEXT, never as a fetched resource. The card renders offline
    from a single file.
12. Escape law — ``html.escape(..., quote=True)`` on every text node and
    every attribute value (identical to ``build_og_meta.py``).
13. a11y law — each card is ``<figure role="group">`` with a ``<figcaption>``
    whose id is referenced by ``aria-labelledby``; the media panel is
    ``role="img"`` with a descriptive ``aria-label``; decorative glyphs carry
    ``aria-hidden="true"``; ids are unique per platform; the summary line and
    each budget line are ``role="status"``.
14. Domain law — ``urlsplit().netloc`` with a leading ``www.`` stripped is the
    displayed domain; an EMPTY netloc -> violation ``url_no_host`` (this also
    covers a scheme-less bare ``example.com/x`` and ``mailto:``, both of which
    urlsplit gives an empty netloc); a NON-empty netloc whose scheme is outside
    {http, https} (``ftp://example.com``) -> violation ``url_scheme_bad``.
15. Determinism law — identical descriptor bytes -> identical HTML. Findings
    sort ``(platform, kind, detail)``; cards sort by the fixed platform order;
    contrast rows sort by pair name.
16. rc law — 0 clean / 1 any violation / 2 unreadable-or-empty descriptor,
    unknown platform, or a negative numeric override.
17. --json law — schema ``l3-portfolio/og-preview-card-html/v1`` with
    ``html_sha256`` and ``html_bytes``; ``compute()`` returns data and
    ``render()`` builds HTML, ``main()`` owns the payload. Card records in the
    JSON carry COUNTS only, never the full text, so the payload stays small.
    Under ``--json`` stdout carries ONLY the JSON payload — the HTML document
    goes to ``--out`` or is discarded, so the two surfaces never interleave.
18. Root law — ``--root`` makes every path in the report root-relative, so no
    absolute or LAN path ever reaches a committed artefact.

19. Thumbnail-floor law — an og:image smaller than 600x315 is a warning
    ``image_too_small``: Facebook degrades it to a small thumbnail instead of
    the large preview (https://cardmold.com/guides/og-image-size). The
    OpenGraph protocol itself sets NO image size — only the ``og:image`` URL
    is required and ``og:image:width``/``og:image:height`` are optional
    (https://www.tapflare.com/articles/open-graph-image-size-by-platform) —
    so every image-dimension finding is a WARNING, never a violation.

Sources cited live (wave 320, ``search_hub.py --mode web``):
- https://lettercounter.org/blog/twitter-card-character-limit/ — "Twitter Card
  character limits are 70 characters for the title (55 visible on a single
  line) and 200 characters for the description".
- https://www.ranknibbler.com/open-graph-checker — "Keep OG titles under 60
  characters... Facebook truncates at around 55, LinkedIn at around 70".
- https://scanly.co/og-preview — "Twitter shows about 70 characters for the
  title, Facebook about 60, LinkedIn about 70".
- https://github.com/Hack23/euparliamentmonitor/blob/main/analysis/
  methodologies/seo-headers-policy.md — per-script byte budgets table
  (``og:description`` 200, ``twitter:title`` 70).
- https://www.opengraph.to/articles/missing-image-dimensions — specify
  ``og:image:width`` / ``og:image:height`` so crawlers can reserve space.
- https://moda.app/resources/sizes/twitter-card — X/Twitter card image
  1200x675 (16:9) versus the og:image 1200x630 (1.91:1) recommendation.
- https://aidtoolstack.com/blog/open-graph-and-twitter-card-tags — X
  ``summary_large_image``: 2:1 ratio, minimum 300x157, maximum 4096x4096,
  under 5 MB, SVG not supported; X ``summary``: 1:1, minimum 144x144.
- https://twittercard.com/guides/image-sizes — "One 1200x630 image works
  almost everywhere"; large image cards 2:1, min 300x157, max 4096x4096.

CLI: ``og_preview_card_html.py [descriptor.json] [--out FILE] [--platform
twitter,linkedin] [--title-chars N] [--desc-chars N] [--min-contrast F]
[--root DIR] [--json]``. Importable: ``compute`` / ``render`` / ``main``.
"""
from __future__ import annotations

import argparse
import fractions
import hashlib
import html
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

# ---------------------------------------------------------------- house laws

SCHEMA = "l3-portfolio/og-preview-card-html/v1"
TOOL = "og_preview_card_html.py"

#: House dark palette — the same hexes as rubric_diff_html.py / impact_tile_html.py.
BG = "#0d1117"
FG = "#e6edf3"
MUTED = "#8b949e"
ACCENT = "#58a6ff"
BADGE_BG = "#1f2937"
BADGE_FG = "#e6edf3"
RULE = "#30363d"
MEDIA_BG = "#161b22"

#: Text-bearing pairs audited by the contrast law. ``RULE`` is a border colour
#: and is deliberately absent: it never carries text, so it is never graded.
CONTRAST_PAIRS: tuple[tuple[str, str, str], ...] = (
    ("fg_on_bg", FG, BG),
    ("muted_on_bg", MUTED, BG),
    ("accent_on_bg", ACCENT, BG),
    ("badge_fg_on_badge_bg", BADGE_FG, BADGE_BG),
)
DEFAULT_MIN_CONTRAST = 4.5

#: Fixed, ordered platform set (law 5). Budgets from the cited sources; the
#: facebook description budget is HOUSE_CHOSEN (ranknibbler/scanly give title
#: limits only) at the widely-cited two-line unfurl budget.
PLATFORMS: dict[str, dict[str, object]] = {
    "twitter": {
        "label": "X / Twitter",
        "title_chars": 70,
        "desc_chars": 200,
        "default_ratio": (1200, 630),
        "source": "lettercounter.org/blog/twitter-card-character-limit/",
    },
    "linkedin": {
        "label": "LinkedIn",
        "title_chars": 70,
        "desc_chars": 200,
        "default_ratio": (1200, 630),
        "source": "ranknibbler.com/open-graph-checker + scanly.co/og-preview",
    },
    "facebook": {
        "label": "Facebook",
        "title_chars": 60,
        "desc_chars": 110,
        "default_ratio": (1200, 630),
        "source": "scanly.co/og-preview (title); desc = house two-line budget",
    },
}
PLATFORM_ORDER: tuple[str, ...] = tuple(PLATFORMS)

TYPES_OK = {"article", "website", "profile", "object"}
DEFAULT_TYPE = "website"
SCHEMES_OK = {"http", "https"}

ELLIPSIS = "\u2026"
EM_DASH = "\u2014"
WORD_FLOOR = 0.7

VIOLATION_KINDS = frozenset({
    "not_object",
    "descriptor_empty",
    "title_missing",
    "url_missing",
    "type_invalid",
    "url_no_host",
    "url_scheme_bad",
    "contrast_low",
})
WARNING_KINDS = frozenset({
    "title_truncated",
    "desc_truncated",
    "image_missing",
    "image_dimensions_missing",
    "image_ratio_narrow",
    "image_ratio_wide",
    "description_missing",
    "site_name_missing",
    "image_too_small",
})

#: Accepted aspect ratios as exact Fractions (law 8).
RATIO_OK: tuple[fractions.Fraction, ...] = (
    fractions.Fraction(1200, 630),   # 40:21 ~= 1.9048, the og:image recommendation
    fractions.Fraction(16, 9),       # 1200x675, the X/Twitter card size
    fractions.Fraction(2, 1),       # X's own summary_large_image ratio:
                                    #   2:1, min 300x157, max 4096x4096 (<5 MB)
)
RATIO_TOL = 0.02

#: Below 600x315 Facebook shows a small thumbnail instead of the large
#: preview (cardmold.com/guides/og-image-size).
THUMB_MIN_W, THUMB_MIN_H = 600, 315


# ------------------------------------------------------------------ utilities


def _esc(value) -> str:
    return html.escape(str(value), quote=True)


def _clean(value) -> str | None:
    """String-strip; empty/None -> None (mirrors build_og_meta._clean)."""
    if value is None:
        return None
    s = str(value).strip()
    return s or None


def _int(value, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def relative_luminance(hex_colour: str) -> float:
    """WCAG 2.1 relative luminance of a #rrggbb colour."""
    s = hex_colour.lstrip("#")
    if len(s) != 6:
        raise ValueError(f"not a #rrggbb colour: {hex_colour!r}")
    chans = []
    for i in (0, 2, 4):
        c8 = int(s[i:i + 2], 16) / 255.0
        chans.append(c8 / 12.92 if c8 <= 0.03928 else ((c8 + 0.055) / 1.055) ** 2.4)
    r, g, b = chans
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg: str, bg: str) -> float:
    """WCAG 2.1 contrast ratio, rounded to 2 dp (never below 1.0)."""
    a = relative_luminance(fg)
    b = relative_luminance(bg)
    hi, lo = max(a, b), min(a, b)
    return round((hi + 0.05) / (lo + 0.05), 2)


def audit_contrast(min_ratio: float) -> list[dict]:
    """Grade every text-bearing palette pair (law 10)."""
    out = []
    for name, fg, bg in CONTRAST_PAIRS:
        ratio = contrast_ratio(fg, bg)
        out.append({
            "pair": name,
            "fg": fg,
            "bg": bg,
            "ratio": ratio,
            "ok": ratio >= min_ratio,
        })
    out.sort(key=lambda r: r["pair"])
    return out


def ratio_fraction(width, height) -> fractions.Fraction | None:
    """Exact reduced aspect ratio, or None when either side is not positive."""
    w = _int(width, 0)
    h = _int(height, 0)
    if w <= 0 or h <= 0:
        return None
    return fractions.Fraction(w, h)


def format_ratio(fr: fractions.Fraction | None) -> str:
    """``40:21`` when the reduced denominator is small, else ``1.90:1``."""
    if fr is None:
        return EM_DASH
    if fr.denominator <= 1000:
        return f"{fr.numerator}:{fr.denominator}"
    return f"{float(fr):.2f}:1"


def ratio_finding(fr: fractions.Fraction | None) -> str | None:
    """Narrow/wide classification for a ratio outside RATIO_OK (law 8)."""
    if fr is None or fr in RATIO_OK or abs(float(fr) - 1.91) <= RATIO_TOL:
        return None
    return "image_ratio_narrow" if float(fr) < 1.91 else "image_ratio_wide"


def truncate(text: str, limit: int) -> tuple[str, bool, int]:
    """Truncate to ``limit`` CONTENT chars (law 6 + law 7).

    Returns ``(shown, truncated, original_len)``. ``limit <= 0`` disables
    truncation. A word boundary is preferred when backing off still keeps at
    least ``WORD_FLOOR`` of the budget; the ellipsis is appended after the
    boundary so the shown content never exceeds ``limit``.
    """
    original = len(text)
    if limit <= 0 or original <= limit:
        return text, False, original
    cut = text[:limit]
    space = cut.rfind(" ")
    if space >= 0 and space >= WORD_FLOOR * limit:
        cut = cut[:space]
    return cut + ELLIPSIS, True, original


def display_domain(url: str) -> str:
    """netloc with a leading ``www.`` stripped (law 14)."""
    netloc = urlsplit(url).netloc
    if netloc.startswith("www."):
        netloc = netloc[4:]
    return netloc


# --------------------------------------------------------------------- compute


def compute_cards(
    desc: dict,
    platforms: list[str],
    title_chars: int,
    desc_chars: int,
) -> tuple[list[dict], list[dict]]:
    """One card record per platform, in fixed platform order (law 5).

    Every descriptor-level finding is attributed to platform ``"*"`` so the
    sort key ``(platform, kind, detail)`` stays total.
    """
    findings: list[dict] = []

    title = _clean(desc.get("title"))
    url = _clean(desc.get("url"))
    description = _clean(desc.get("description"))
    site_name = _clean(desc.get("site_name"))
    image = _clean(desc.get("image"))
    img_w = desc.get("image_width")
    img_h = desc.get("image_height")

    if title is None:
        findings.append({"platform": "*", "kind": "title_missing", "detail": ""})
    if url is None:
        findings.append({"platform": "*", "kind": "url_missing", "detail": ""})
    else:
        netloc = urlsplit(url).netloc
        scheme = urlsplit(url).scheme
        if not netloc:
            findings.append({"platform": "*", "kind": "url_no_host", "detail": url})
        elif scheme not in SCHEMES_OK:
            findings.append({"platform": "*", "kind": "url_scheme_bad",
                             "detail": f"{scheme or '(none)'}"})
    if description is None:
        findings.append({"platform": "*", "kind": "description_missing", "detail": ""})
    if site_name is None:
        findings.append({"platform": "*", "kind": "site_name_missing", "detail": ""})

    ptype = _clean(desc.get("type")) or DEFAULT_TYPE
    if ptype not in TYPES_OK:
        findings.append({"platform": "*", "kind": "type_invalid", "detail": ptype})
        ptype = DEFAULT_TYPE

    tw_card = _clean(desc.get("twitter_card"))
    if tw_card is None:
        tw_card = "summary_large_image" if image else "summary"

    if image is None:
        findings.append({"platform": "*", "kind": "image_missing", "detail": ""})
    fr = ratio_fraction(img_w, img_h)
    if image is not None and fr is None:
        findings.append({"platform": "*", "kind": "image_dimensions_missing",
                         "detail": f"width={img_w!r} height={img_h!r}"})
    elif image is not None:
        rf = ratio_finding(fr)
        if rf:
            findings.append({"platform": "*", "kind": rf,
                             "detail": format_ratio(fr)})
    if image is not None and fr is not None:
        _w, _h = _int(img_w, 0), _int(img_h, 0)
        if _w < THUMB_MIN_W or _h < THUMB_MIN_H:
            findings.append({"platform": "*", "kind": "image_too_small",
                             "detail": f"{_w}x{_h} < {THUMB_MIN_W}x{THUMB_MIN_H}"})

    title_val = title or ""
    url_val = url or ""
    domain = display_domain(url_val) if url_val else ""

    cards: list[dict] = []
    for plat in platforms:
        spec = PLATFORMS[plat]
        t_lim = title_chars if title_chars >= 0 else _int(spec["title_chars"], 0)
        d_lim = desc_chars if desc_chars >= 0 else _int(spec["desc_chars"], 0)
        raw_title = title_val or ""
        raw_desc = description or ""
        t_shown, t_trunc, t_len = truncate(raw_title, t_lim)
        d_shown, d_trunc, d_len = truncate(raw_desc, d_lim)
        if t_trunc:
            findings.append({"platform": plat, "kind": "title_truncated",
                             "detail": f"{t_len} chars over the {t_lim}-char budget"})
        if d_trunc:
            findings.append({"platform": plat, "kind": "desc_truncated",
                             "detail": f"{d_len} chars over the {d_lim}-char budget"})
        dw, dh = spec["default_ratio"]
        cards.append({
            "platform": plat,
            "label": str(spec["label"]),
            "aria_id": f"ogc-cap-{plat}",
            "site_name": site_name or "",
            "domain": domain,
            "title": t_shown,
            "title_len": t_len,
            "title_limit": t_lim,
            "title_truncated": t_trunc,
            "description": d_shown,
            "desc_len": d_len,
            "desc_limit": d_lim,
            "desc_truncated": d_trunc,
            "type": ptype,
            "twitter_card": tw_card,
            "image": image or "",
            "ratio_w": _int(img_w, dw) if (image and fr is not None) else dw,
            "ratio_h": _int(img_h, dh) if (image and fr is not None) else dh,
            "ratio_text": (format_ratio(fr)
                           if (image and fr is not None) else EM_DASH),
            "ratio_known": bool(image and fr is not None),
            "media_aria": (
                f"{site_name or 'Page'} social preview image, "
                f"{format_ratio(fr)} aspect ratio"
                if image else
                "No og:image declared; the card shows a placeholder panel"
            ),
        })
    return cards, findings


def compute(
    desc,
    platforms: list[str] | None = None,
    title_chars: int = -1,
    desc_chars: int = -1,
    min_contrast: float = DEFAULT_MIN_CONTRAST,
) -> dict:
    """Return the full render state (law 17: data only, no HTML)."""
    if platforms:
        plats = sorted({p for p in platforms if p in PLATFORMS},
                       key=PLATFORM_ORDER.index)
    else:
        plats = list(PLATFORM_ORDER)
    contrasts = audit_contrast(min_contrast)
    contrasts_findings = [{
        "platform": "*", "kind": "contrast_low",
        "detail": f"{row['pair']} {row['ratio']}:1 < {min_contrast}:1",
    } for row in contrasts if not row["ok"]]

    if not isinstance(desc, dict):
        return {
            "cards": [],
            "findings": [{"platform": "*", "kind": "not_object",
                          "detail": type(desc).__name__}],
            "contrasts": contrasts,
            "min_contrast": min_contrast,
            "platforms": plats,
            "descriptor_empty": False,
        }
    if not desc:
        return {
            "cards": [],
            "findings": [{"platform": "*", "kind": "descriptor_empty", "detail": ""}],
            "contrasts": contrasts,
            "min_contrast": min_contrast,
            "platforms": plats,
            "descriptor_empty": True,
        }

    cards, findings = compute_cards(desc, plats, title_chars, desc_chars)
    findings.extend(contrasts_findings)
    findings.sort(key=lambda f: (f["platform"], f["kind"], f["detail"]))
    return {
        "cards": cards,
        "findings": findings,
        "contrasts": contrasts,
        "min_contrast": min_contrast,
        "platforms": plats,
        "descriptor_empty": False,
    }


# ---------------------------------------------------------------------- render

STYLE = """\
:root { color-scheme: dark; }
* { box-sizing: border-box; }
body { margin: 0; background: %(bg)s; color: %(fg)s;
  font: 15px/1.55 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
.%(p)s-main { max-width: 62rem; margin: 0 auto; padding: 1.5rem 1rem 3rem; }
.%(p)s-h1 { font-size: 1.35rem; margin: 0 0 .35rem; letter-spacing: -.01em; }
.%(p)s-h2 { font-size: 1rem; margin: 2rem 0 .5rem; color: %(muted)s;
  text-transform: uppercase; letter-spacing: .06em; }
.%(p)s-summary { margin: 0 0 1.25rem; color: %(muted)s; font-size: .875rem; }
.%(p)s-card { margin: 0 0 1.25rem; border: 1px solid %(rule)s;
  border-radius: 10px; overflow: hidden; background: %(bg)s; }
.%(p)s-media { position: relative; display: flex; align-items: center;
  justify-content: center; background: %(media_bg)s;
  border-bottom: 1px solid %(rule)s; }
.%(p)s-media-glyph { font-size: 2rem; color: %(muted)s; opacity: .55; }
.%(p)s-media-ratio { position: absolute; right: .5rem; bottom: .4rem;
  font-size: .72rem; color: %(muted)s; background: %(badge_bg)s;
  border: 1px solid %(rule)s; border-radius: 999px; padding: .05rem .45rem; }
.%(p)s-cap { padding: .7rem .85rem .85rem; }
.%(p)s-platform { margin: 0 0 .3rem; font-size: .72rem; color: %(accent)s;
  text-transform: uppercase; letter-spacing: .06em; }
.%(p)s-site { margin: 0 0 .45rem; font-size: .78rem; color: %(muted)s; }
.%(p)s-title { margin: 0 0 .35rem; font-size: 1.02rem; font-weight: 650;
  color: %(fg)s; }
.%(p)s-desc { margin: 0 0 .5rem; font-size: .86rem; color: %(fg)s; }
.%(p)s-limits { margin: 0; font-size: .74rem; color: %(muted)s; }
.%(p)s-badge { display: inline-block; margin: 0 .3rem .3rem 0;
  font-size: .72rem; color: %(badge_fg)s; background: %(badge_bg)s;
  border: 1px solid %(rule)s; border-radius: 999px; padding: .1rem .5rem; }
.%(p)s-table { width: 100%%; border-collapse: collapse; font-size: .82rem; }
.%(p)s-table caption { caption-side: top; text-align: left; color: %(muted)s;
  font-size: .76rem; padding-bottom: .35rem; }
.%(p)s-table th, .%(p)s-table td { text-align: left; padding: .3rem .5rem;
  border-bottom: 1px solid %(rule)s; }
.%(p)s-table th { color: %(muted)s; font-weight: 600; }
.%(p)s-ok { color: %(accent)s; }
.%(p)s-bad { color: %(fg)s; font-weight: 650; }
.%(p)s-swatch { display: inline-block; width: .8rem; height: .8rem;
  border: 1px solid %(rule)s; border-radius: 3px; vertical-align: -2px;
  margin-right: .3rem; }
.%(p)s-empty { color: %(muted)s; font-size: .86rem; margin: 0; }
.%(p)s-img { word-break: break-all; }
"""


def _style() -> str:
    return STYLE % {
        "p": "ogc",
        "bg": BG, "fg": FG, "muted": MUTED, "accent": ACCENT,
        "rule": RULE, "media_bg": MEDIA_BG,
        "badge_bg": BADGE_BG, "badge_fg": BADGE_FG,
    }


def _card_html(card: dict) -> str:
    p = "ogc"
    badges = "".join(
        '<span class="%s-badge">%s</span>' % (p, _esc(b))
        for b in (card["type"], card["twitter_card"])
    )
    site = card["site_name"] or EM_DASH
    dom = f' &middot; {_esc(card["domain"])}' if card["domain"] else ""
    img = (' &middot; <span class="%s-img">og:image %s</span>'
           % (p, _esc(card["image"]))) if card["image"] else ""
    desc = card["description"] or EM_DASH
    title = card["title"] or EM_DASH
    t_state = ("truncated" if card["title_truncated"] else "within budget")
    d_state = ("truncated" if card["desc_truncated"] else "within budget")
    limits = (
        "title %s/%s chars (%s)" % (card["title_len"], card["title_limit"], t_state)
        + " &middot; description %s/%s chars (%s)"
        % (card["desc_len"], card["desc_limit"], d_state)
        + " &middot; media %s" % (card["ratio_text"] if card["ratio_known"]
                                  else "no declared dimensions")
    )
    glyph = "" if card["image"] else (
        '<span class="%s-media-glyph" aria-hidden="true">&#9633;</span>' % p)
    return "\n".join([
        '<figure class="%s-card" role="group" aria-labelledby="%s">'
        % (p, card["aria_id"]),
        ' <div class="%s-media" role="img" aria-label="%s" '
        'style="aspect-ratio: %d / %d;">%s'
        '  <span class="%s-media-ratio">%s</span></div>'
        % (p, _esc(card["media_aria"]), card["ratio_w"], card["ratio_h"],
           glyph, p, _esc(card["ratio_text"])),
        ' <figcaption class="%s-cap" id="%s">' % (p, card["aria_id"]),
        '  <p class="%s-platform">%s</p>' % (p, _esc(card["label"])),
        '  <p class="%s-site">%s%s%s</p>' % (p, _esc(site), dom, img),
        '  <p class="%s-title">%s</p>' % (p, _esc(title)),
        '  <p class="%s-desc">%s</p>' % (p, _esc(desc)),
        '  <p class="%s-limits" role="status">%s</p>' % (p, limits),
        '  <p>%s</p>' % badges,
        ' </figcaption>',
        '</figure>',
    ])


def _findings_table(rows: list[dict], heading: str, empty: str) -> str:
    p = "ogc"
    if not rows:
        return ('<h2 class="%s-h2">%s</h2>\n<p class="%s-empty">%s</p>'
                % (p, _esc(heading), p, _esc(empty)))
    body = ["<table class=\"%s-table\">" % p,
            "<caption>%s</caption>" % _esc(heading),
            "<thead><tr><th scope=\"col\">Platform</th>"
            "<th scope=\"col\">Kind</th><th scope=\"col\">Detail</th></tr></thead>",
            "<tbody>"]
    for r in rows:
        body.append("<tr><td>%s</td><td class=\"%s-bad\">%s</td><td>%s</td></tr>"
                    % (_esc(r["platform"]), p, _esc(r["kind"]), _esc(r["detail"])))
    body += ["</tbody>", "</table>"]
    return "\n".join(body)


def _contrast_table(rows: list[dict], min_ratio: float) -> str:
    p = "ogc"
    body = ["<table class=\"%s-table\">" % p,
            "<caption>WCAG 2.1 text-bearing pairs; minimum %.2f:1 (AA normal "
            "text). Border colours are never audited.</caption>" % min_ratio,
            "<thead><tr><th scope=\"col\">Pair</th><th scope=\"col\">FG</th>"
            "<th scope=\"col\">BG</th><th scope=\"col\">Ratio</th>"
            "<th scope=\"col\">AA</th></tr></thead>",
            "<tbody>"]
    for r in rows:
        cls = "%s-ok" % p if r["ok"] else "%s-bad" % p
        verdict = "pass" if r["ok"] else "fail"
        body.append(
            "<tr><td>%s</td>"
            "<td><span class=\"%s-swatch\" style=\"background:%s\" "
            "aria-hidden=\"true\"></span>%s</td>"
            "<td><span class=\"%s-swatch\" style=\"background:%s\" "
            "aria-hidden=\"true\"></span>%s</td>"
            "<td>%.2f:1</td><td class=\"%s\">%s</td></tr>"
            % (_esc(r["pair"]), p, _esc(r["fg"]), _esc(r["fg"]),
               p, _esc(r["bg"]), _esc(r["bg"]),
               r["ratio"], cls, verdict))
    body += ["</tbody>", "</table>"]
    return "\n".join(body)


def render(state: dict) -> str:
    """Build the self-contained offline document (laws 11-13)."""
    p = "ogc"
    cards = state["cards"]
    findings = state["findings"]
    violations = [f for f in findings if f["kind"] in VIOLATION_KINDS]
    warnings = [f for f in findings if f["kind"] in WARNING_KINDS]
    ratios = [r["ratio"] for r in state["contrasts"]]
    worst = min(ratios) if ratios else 0.0

    parts = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>Social preview cards</title>",
        "<style>%s</style>" % _style(),
        "</head>",
        "<body>",
        '<main class="%s-main">' % p,
        '<h1 class="%s-h1">Social preview cards &mdash; %d platform%s</h1>'
        % (p, len(cards), "" if len(cards) == 1 else "s"),
        '<p class="%s-summary" role="status">%d violation%s, %d warning%s, '
        'worst text contrast %.2f:1 (minimum %.2f:1)</p>'
        % (p, len(violations), "" if len(violations) == 1 else "s",
           len(warnings), "" if len(warnings) == 1 else "s",
           worst, state["min_contrast"]),
    ]
    if cards:
        parts.append('<h2 class="%s-h2">Cards</h2>' % p)
        parts.extend(_card_html(c) for c in cards)
    else:
        parts.append('<p class="%s-empty">No card rendered: the descriptor '
                     'carried no usable page metadata.</p>' % p)
    parts.append('<h2 class="%s-h2">Contrast audit</h2>' % p)
    parts.append(_contrast_table(state["contrasts"], state["min_contrast"]))
    parts.append('<h2 class="%s-h2">Findings</h2>' % p)
    parts.append(_findings_table(violations, "Violations (gate the exit code)",
                                 "No violations."))
    parts.append('<h2 class="%s-h2">Warnings</h2>' % p)
    parts.append(_findings_table(warnings,
                                 "Warnings (advisory, never gate the exit code)",
                                 "No warnings."))
    parts.append("</main>")
    parts.append("</body>")
    parts.append("</html>")
    return "\n".join(parts) + "\n"


# ------------------------------------------------------------------------ main


def _json_payload(state: dict, doc: str) -> dict:
    cards = []
    for c in state["cards"]:
        cards.append({
            "platform": c["platform"],
            "title_len": c["title_len"],
            "title_limit": c["title_limit"],
            "title_truncated": c["title_truncated"],
            "desc_len": c["desc_len"],
            "desc_limit": c["desc_limit"],
            "desc_truncated": c["desc_truncated"],
            "ratio_text": c["ratio_text"],
            "ratio_known": c["ratio_known"],
            "type": c["type"],
            "twitter_card": c["twitter_card"],
            "domain": c["domain"],
            "site_name": c["site_name"],
            "has_image": bool(c["image"]),
        })
    findings = state["findings"]
    return {
        "schema": SCHEMA,
        "tool": TOOL,
        "platforms": list(state["platforms"]),
        "n_cards": len(cards),
        "n_violations": sum(1 for f in findings if f["kind"] in VIOLATION_KINDS),
        "n_warnings": sum(1 for f in findings if f["kind"] in WARNING_KINDS),
        "violations": [f for f in findings if f["kind"] in VIOLATION_KINDS],
        "warnings": [f for f in findings if f["kind"] in WARNING_KINDS],
        "contrasts": state["contrasts"],
        "min_contrast": state["min_contrast"],
        "cards": cards,
        "html_bytes": len(doc.encode("utf-8")),
        "html_sha256": hashlib.sha256(doc.encode("utf-8")).hexdigest(),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("descriptor", nargs="?", default=None,
                    help="page descriptor JSON path")
    ap.add_argument("--out", default=None, help="write the HTML document to FILE")
    ap.add_argument("--platform", default=None,
                    help="comma-separated subset of %s" % ",".join(PLATFORM_ORDER))
    ap.add_argument("--title-chars", type=int, default=-1,
                    help="override every platform's title budget; 0 disables")
    ap.add_argument("--desc-chars", type=int, default=-1,
                    help="override every platform's description budget; 0 disables")
    ap.add_argument("--min-contrast", type=float, default=DEFAULT_MIN_CONTRAST,
                    help="WCAG minimum text contrast (default 4.5)")
    ap.add_argument("--root", default=None,
                    help="report paths relative to this directory")
    ap.add_argument("--json", action="store_true", help="print the JSON report")
    args = ap.parse_args(argv)

    if args.descriptor is None:
        print("usage: og_preview_card_html.py DESCRIPTOR.json", file=sys.stderr)
        return 2
    if args.title_chars < -1 or args.desc_chars < -1:
        print("negative budget override (use 0 to disable)", file=sys.stderr)
        return 2
    if args.min_contrast <= 0:
        print("--min-contrast must be positive", file=sys.stderr)
        return 2

    if args.platform:
        plats = [p.strip() for p in args.platform.split(",") if p.strip()]
        unknown = [p for p in plats if p not in PLATFORMS]
        if unknown:
            print("unknown platform(s): %s (known: %s)"
                  % (", ".join(unknown), ", ".join(PLATFORM_ORDER)), file=sys.stderr)
            return 2
        if not plats:
            print("--platform was empty", file=sys.stderr)
            return 2
    else:
        plats = list(PLATFORM_ORDER)

    path = Path(args.descriptor)
    try:
        desc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"unreadable descriptor: {exc}", file=sys.stderr)
        return 2

    state = compute(desc, plats, args.title_chars, args.desc_chars,
                    args.min_contrast)
    doc = render(state)

    if args.root:
        root = Path(args.root)
        try:
            shown = str(path.resolve().relative_to(root.resolve()))
        except (OSError, ValueError):
            shown = path.name
    else:
        shown = path.name

    if args.out:
        Path(args.out).write_text(doc, encoding="utf-8")
    elif not args.json:
        sys.stdout.write(doc)

    if args.json:
        payload = _json_payload(state, doc)
        payload["descriptor"] = shown
        print(json.dumps(payload, sort_keys=True, ensure_ascii=False))
    if not state["cards"]:
        return 2
    return 1 if any(f["kind"] in VIOLATION_KINDS for f in state["findings"]) else 0


if __name__ == "__main__":
    sys.exit(main())