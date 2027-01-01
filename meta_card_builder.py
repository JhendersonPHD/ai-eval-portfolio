"""Social meta tag builder: OpenGraph + Twitter/X card dicts (stdlib only).

Every shared page needs ``og:*`` and ``twitter:*`` tags. Hand-written tags
clip in the feed (X's card validator truncates titles past 70 characters
and descriptions past 200 — https://lettercounter.org/blog/twitter-card-character-limit/,
https://og-image.org/docs/platforms/twitter), Facebook shows a blank card
when ``og:image`` is relative (https://developers.facebook.com/docs/sharing/webmasters),
and an unescaped ``"`` in a headline breaks out of the ``content="..."``
attribute. This module is the build law — it produces validated, escaped,
deterministically-ordered tag dicts from plain fields:

  * HTTPS IS REQUIRED: ``url`` and ``image`` must be absolute ``https``
    URLs (relative, ``http:``, ``data:``, ``javascript:`` and every other
    scheme raise — crawlers drop non-absolute images outright).
  * LENGTH LAW: X's 70/200 hard limits raise here, so a card can never
    ship clipped; Facebook's ~60-char ``og:title`` truncation and the
    2-4-word ``og:site_name`` rule surface as warnings, not errors.
  * ESCAPED VALUES: every emitted value goes through
    ``html.escape(s, quote=True)`` exactly once — safe to interpolate
    directly into ``content="..."``.
  * IMAGE LAW: positive integer ``image_width``/``image_height`` capped at
    FB's 6000x6000 ceiling (error); under 200x200 or off the 1.91:1
    (1200x630) recommendation warns; an ``image`` with no ``image_alt``
    warns (accessibility, same law set as a11y_alt_text_chk).
  * HANDLES: ``twitter:site``/``twitter:creator`` normalize to ``@`` +
    1-15 chars of ``[A-Za-z0-9_]`` (X username grammar); anything else
    raises.
  * CARD TYPE: ``summary`` or ``summary_large_image``, inferred from the
    presence of an image when not stated; ``gallery``/``player`` need
    extra fields and are rejected fail-closed.
  * DETERMINISTIC: fixed key order, no clock, no randomness — two runs
    over the same fields emit byte-identical tags.
  * AIR-GAP: title/description/url/handles carrying private-brand words
    raise, so a draft page can never ship a leaked reference.

Input: one flat dict of fields (see ``build_card`` docstring). Output:
``{schema, ok, og, twitter, warnings}`` plus ``render_meta_tags`` ->
escaped HTML lines. No I/O, no network, no ``tools/*_cli.py`` wrapper.
"""
from __future__ import annotations

import html
import re
from datetime import datetime
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/meta-card-builder/v1"

#: X card validator limits (lettercounter.org/blog/twitter-card-character-limit,
#: og-image.org/docs/platforms/twitter): exceeding them clips the card,
#: so this builder refuses instead of shipping truncated copy.
TW_TITLE_MAX = 70
TW_DESC_MAX = 200

#: Feed-preview soft limits, deliberately BELOW the hard X caps so the
#: warnings can fire: Facebook truncates og:title near 60 chars, and X
#: shows only ~125 of a 200-char description on two lines
#: (lettercounter.org/blog/twitter-card-character-limit). Advice, so
#: these warn; TW_TITLE_MAX/TW_DESC_MAX raise.
OG_TITLE_SOFT = 60
OG_DESC_SOFT = 125

#: FB share-image law: >= 200x200 to show at all, <= 6000x6000 accepted,
#: 1200x630 (1.91:1) recommended.
IMAGE_MIN_SIDE = 200
IMAGE_MAX_SIDE = 6000
_RECOMMENDED_RATIO = 1200 / 630
_RATIO_TOL = 0.08

OG_TYPES = ("website", "article", "profile")
CARD_TYPES = ("summary", "summary_large_image")
_OVERRIDES = ("title", "description", "url", "image", "image_alt",
              "site_name", "twitter_site", "twitter_creator", "published")
_DATE_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}"
    r"(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?(?:Z|[+-]\d{2}:\d{2})?)?$")
_HANDLE_RE = re.compile(r"^[A-Za-z0-9_]{1,15}$")
_AIR_GAP_RE = re.compile(r"\bL2\b|\bglass[\s._-]?thorn\b", re.I)
_C0 = frozenset(chr(c) for c in range(32)) | {"\x7f"}


class MetaCardError(ValueError):
    """A field is malformed, unsafe, or over a hard platform limit."""


def _clean_text(value, field):
    """Require a non-empty string with no control characters, stripped."""
    if not isinstance(value, str):
        raise MetaCardError(f"{field}: must be a str, got {type(value).__name__}")
    text = value.strip()
    if not text:
        raise MetaCardError(f"{field}: must be a non-empty string")
    if _C0 & set(text):
        raise MetaCardError(f"{field}: control characters are not allowed")
    if _AIR_GAP_RE.search(text):
        raise MetaCardError(f"{field}: carries a private-brand reference")
    return text


def _clean_url(value, field):
    """Require an absolute https URL (crawler law: relative images vanish)."""
    text = _clean_text(value, field)
    parts = urlsplit(text)
    if parts.scheme.lower() != "https" or not parts.netloc:
        raise MetaCardError(f"{field}: must be an absolute https URL, got {text!r}")
    return text


def _clean_handle(value, field):
    """Normalize an X handle to '@' + the username grammar."""
    name = _clean_text(value, field).lstrip("@")
    if not _HANDLE_RE.match(name):
        raise MetaCardError(
            f"{field}: not an X handle (1-15 of [A-Za-z0-9_], got {name!r})")
    return "@" + name


def _clean_size(value, field):
    """Positive int image side, capped at the platform ceiling."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise MetaCardError(f"{field}: must be a positive int, got {value!r}")
    if not 0 < value <= IMAGE_MAX_SIDE:
        raise MetaCardError(f"{field}: must be in 1..{IMAGE_MAX_SIDE}, got {value}")
    return value


def _clean_published(value):
    """Validate an ISO-8601 date or datetime for article:published_time."""
    text = _clean_text(value, "published")
    if not _DATE_RE.match(text):
        raise MetaCardError(f"published: not ISO-8601 YYYY-MM-DD[Thh:mm[:ss]], got {text!r}")
    try:
        datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise MetaCardError(f"published: invalid calendar value: {exc}") from exc
    return text


def _esc(text):
    return html.escape(text, quote=True)


def build_card(fields):
    """Validate ``fields`` and return the escaped OG/Twitter card dicts.

    ``fields`` (dict):
      required ``title`` (<=70), ``description`` (<=200), ``url`` (https),
      ``site_name``; optional ``image`` (https), ``image_alt``,
      ``image_width``/``image_height`` (positive ints), ``card_type``
      ("summary" | "summary_large_image"; inferred from ``image``),
      ``twitter_site`` / ``twitter_creator`` (handles), ``type``
      ("website" | "article" | "profile", default "website"),
      ``published`` (ISO date/datetime, article type only),
      ``twitter_title`` / ``twitter_description`` (platform overrides).

    Returns ``{"schema", "ok": True, "og", "twitter", "warnings"}`` —
    ``og``/``twitter`` keys are the full property names, values HTML-
    escaped. Soft-limit breaches append ``{"code", "field", "detail"}``
    to ``warnings``; every hard breach raises ``MetaCardError``.
    """
    if not isinstance(fields, dict):
        raise MetaCardError(f"fields: must be a dict, got {type(fields).__name__}")
    unknown = sorted(set(fields) - set(_OVERRIDES) - {
        "card_type", "image", "image_alt", "image_width", "image_height",
        "type", "twitter_title", "twitter_description"})
    if unknown:
        raise MetaCardError(f"unknown field(s): {', '.join(unknown)}")

    title = _clean_text(fields.get("title"), "title")
    description = _clean_text(fields.get("description"), "description")
    url = _clean_url(fields.get("url"), "url")
    site_name = _clean_text(fields.get("site_name"), "site_name")

    if len(title) > TW_TITLE_MAX:
        raise MetaCardError(f"title: {len(title)} chars exceeds the X limit of {TW_TITLE_MAX}")
    if len(description) > TW_DESC_MAX:
        raise MetaCardError(
            f"description: {len(description)} chars exceeds the X limit of {TW_DESC_MAX}")

    page_type = fields.get("type", "website")
    if page_type not in OG_TYPES:
        raise MetaCardError(f"type: must be one of {OG_TYPES}, got {page_type!r}")

    image = fields.get("image")
    image = _clean_url(image, "image") if image is not None else None
    image_alt = fields.get("image_alt")
    if image_alt is not None:
        image_alt = _clean_text(image_alt, "image_alt")
        if image is None:
            raise MetaCardError("image_alt: given without an image")
    width = fields.get("image_width")
    width = _clean_size(width, "image_width") if width is not None else None
    height = fields.get("image_height")
    height = _clean_size(height, "image_height") if height is not None else None

    card_type = fields.get("card_type")
    if card_type is None:
        card_type = "summary_large_image" if image else "summary"
    elif card_type not in CARD_TYPES:
        raise MetaCardError(
            f"card_type: must be one of {CARD_TYPES} (gallery/player need "
            f"extra fields and are not emitted), got {card_type!r}")

    twitter_title = fields.get("twitter_title")
    twitter_title = _clean_text(twitter_title, "twitter_title") if twitter_title is not None else title
    twitter_description = fields.get("twitter_description")
    twitter_description = _clean_text(twitter_description, "twitter_description") \
        if twitter_description is not None else description
    if len(twitter_title) > TW_TITLE_MAX:
        raise MetaCardError(
            f"twitter_title: {len(twitter_title)} chars exceeds the X limit of {TW_TITLE_MAX}")
    if len(twitter_description) > TW_DESC_MAX:
        raise MetaCardError(
            f"twitter_description: {len(twitter_description)} chars exceeds "
            f"the X limit of {TW_DESC_MAX}")

    twitter_site = fields.get("twitter_site")
    if twitter_site is not None:
        twitter_site = _clean_handle(twitter_site, "twitter_site")
    twitter_creator = fields.get("twitter_creator")
    if twitter_creator is not None:
        twitter_creator = _clean_handle(twitter_creator, "twitter_creator")

    published = fields.get("published")
    if published is not None:
        if page_type != "article":
            raise MetaCardError(
                f"published: article:published_time requires type='article', got {page_type!r}")
        published = _clean_published(published)

    warnings = []
    if len(title) > OG_TITLE_SOFT:
        warnings.append({"code": "W_TITLE_LONG", "field": "title",
                         "detail": f"og:title {len(title)} chars; Facebook truncates near {OG_TITLE_SOFT}"})
    if len(description) > OG_DESC_SOFT:
        warnings.append({"code": "W_DESC_LONG", "field": "description",
                         "detail": f"og:description {len(description)} chars; feeds show ~{OG_DESC_SOFT}"})
    if len(site_name.split()) > 4:
        warnings.append({"code": "W_SITE_NAME_LONG", "field": "site_name",
                         "detail": "og:site_name should be 2-4 words "
                                   f"(got {len(site_name.split())})"})
    if image is not None:
        if image_alt is None:
            warnings.append({"code": "W_IMAGE_NO_ALT", "field": "image_alt",
                             "detail": "og:image ships without og:image:alt"})
        if width is not None and height is not None:
            if width < IMAGE_MIN_SIDE or height < IMAGE_MIN_SIDE:
                warnings.append({"code": "W_IMAGE_SMALL", "field": "image",
                                 "detail": f"{width}x{height} is below the {IMAGE_MIN_SIDE}x{IMAGE_MIN_SIDE} floor"})
            if abs(width / height - _RECOMMENDED_RATIO) > _RECOMMENDED_RATIO * _RATIO_TOL:
                warnings.append({"code": "W_IMAGE_RATIO", "field": "image",
                                 "detail": f"{width}x{height} is off the recommended 1.91:1 (1200x630)"})

    og = {"og:type": page_type, "og:site_name": site_name,
          "og:title": _esc(title), "og:description": _esc(description),
          "og:url": _esc(url)}
    if image is not None:
        og["og:image"] = _esc(image)
        if width is not None:
            og["og:image:width"] = str(width)
        if height is not None:
            og["og:image:height"] = str(height)
        if image_alt is not None:
            og["og:image:alt"] = _esc(image_alt)
    if published is not None:
        og["article:published_time"] = _esc(published)

    twitter = {"twitter:card": card_type,
               "twitter:title": _esc(twitter_title),
               "twitter:description": _esc(twitter_description)}
    if image is not None:
        twitter["twitter:image"] = _esc(image)
        if image_alt is not None:
            twitter["twitter:image:alt"] = _esc(image_alt)
    if twitter_site is not None:
        twitter["twitter:site"] = twitter_site
    if twitter_creator is not None:
        twitter["twitter:creator"] = twitter_creator

    return {"schema": SCHEMA, "ok": True, "og": og, "twitter": twitter,
            "warnings": warnings}


def render_meta_tags(card):
    """Render a ``build_card`` result as escaped ``<meta>`` lines, og first."""
    if not isinstance(card, dict) or "og" not in card or "twitter" not in card:
        raise MetaCardError("card: must be a build_card result")
    lines = []
    for key, value in card["og"].items():
        lines.append(f'<meta property="{key}" content="{value}">')
    for key, value in card["twitter"].items():
        lines.append(f'<meta name="{key}" content="{value}">')
    return "\n".join(lines)
