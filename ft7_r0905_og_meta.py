"""Portfolio OpenGraph meta builder (pure stdlib).

Formats ``<title>``, description, canonical link, ``og:*`` and
``twitter:*`` head tags from explicit inputs, escaping every value and
truncating titles to 60 and descriptions to 160 characters on word
boundaries (ellipsis included in the cap). Distinct from
``ft7_og_meta_r54`` / ``ft7_og_val_r56`` (audit existing HTML) and
``ft7_card_seo_r05`` (validates case-study dicts, rejects over-length):
this is the format direction, with canonical-URL normalization and
twitter-card inference from the image.
"""
import html
import re
from urllib.parse import urlsplit, urlunsplit

SCHEMA = "l3-portfolio/ft7-r0905-og-meta/v1"
TITLE_MAX = 60
DESCRIPTION_MAX = 160
TYPE_VALUES = ("website", "article")
CARD_VALUES = ("summary", "summary_large_image")
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif", ".svg")
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn|ZWork|Probate|\.ts\.net$|\.local$"
                        r"|^\d{1,3}(?:\.\d{1,3}){3}$", re.I)


class OgMetaError(ValueError):
    """Raised for bad titles, descriptions, URLs, types, or dimensions."""


def _check_text(value, field, *, max_len):
    if not isinstance(value, str) or not value.strip():
        raise OgMetaError(f"{field} must be a non-empty str: {value!r}")
    if "\n" in value or "\r" in value:
        raise OgMetaError(f"{field} must be single-line: {value!r}")
    _check_air_gap(value, field)
    return value.strip()


def _check_air_gap(text, field):
    if _AIRGAP_RE.search(str(text)):
        raise OgMetaError(f"{field} breaks the strict L3 air-gap: {text!r}")


def truncate_text(value, max_len):
    """Truncate to ``max_len`` chars on a word boundary, adding ``…``.

    Text already within the cap is returned unchanged (whitespace
    collapsed). The ellipsis counts toward ``max_len``; a cut that
    lands mid-word backtracks to the last space, and dangling
    punctuation is stripped before the ellipsis.
    """
    if max_len < 2:
        raise OgMetaError(f"max_len must be >= 2: {max_len!r}")
    text = " ".join(str(value).split())
    if len(text) <= max_len:
        return text
    cut = text[:max_len - 1].rstrip()
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0].rstrip(" ,.;:!?-")
    return cut + "…" if cut else "…"


def canonical_url(url, field="canonical_url"):
    """Canonical absolute https URL: lowercase host, no default port,
    userinfo, query, or fragment; path trailing slash preserved."""
    if not isinstance(url, str) or not url.strip():
        raise OgMetaError(f"{field} must be a non-empty str: {url!r}")
    parts = urlsplit(url.strip())
    if parts.scheme != "https" or not parts.hostname:
        raise OgMetaError(f"{field} must be an absolute https URL: {url!r}")
    if parts.username or parts.password:
        raise OgMetaError(f"{field} must not carry userinfo: {url!r}")
    _check_air_gap(parts.hostname, field + " host")
    try:
        port = parts.port
    except ValueError:
        raise OgMetaError(f"{field} has a bad port: {url!r}") from None
    netloc = parts.hostname.lower() if port in (None, 443) else \
        f"{parts.hostname.lower()}:{port}"
    return urlunsplit(("https", netloc, parts.path, "", ""))


def _image_url(url):
    canonical = canonical_url(url, "image_url")
    if not urlsplit(canonical).path.lower().endswith(IMAGE_EXTS):
        raise OgMetaError(f"image_url path must end in one of {IMAGE_EXTS}: {url!r}")
    return canonical


def _positive_int(value, field):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise OgMetaError(f"{field} must be a positive int: {value!r}")
    return value


def build_meta_tags(title, description, *, canonical_url_value=None,
                    image_url=None, site_name=None, type="website",
                    twitter_card=None, image_width=None, image_height=None):
    """Build an ordered ``{tag: content}`` dict for a page's head.

    ``canonical_url_value`` is required (keyword named to avoid
    shadowing the ``canonical_url`` helper). Titles truncate at 60 and
    descriptions at 160 characters. ``twitter_card`` defaults to
    ``summary_large_image`` when an image is given, else ``summary``.
    """
    if canonical_url_value is None:
        raise OgMetaError("canonical_url_value is required")
    if type not in TYPE_VALUES:
        raise OgMetaError(f"type must be one of {TYPE_VALUES}: {type!r}")
    if twitter_card is not None and twitter_card not in CARD_VALUES:
        raise OgMetaError(f"twitter_card must be one of {CARD_VALUES}: {twitter_card!r}")
    if (image_width is None) != (image_height is None):
        raise OgMetaError("image_width and image_height must be given together")
    title_text = truncate_text(_check_text(title, "title", max_len=TITLE_MAX),
                               TITLE_MAX)
    description_text = truncate_text(
        _check_text(description, "description", max_len=DESCRIPTION_MAX),
        DESCRIPTION_MAX)
    canonical = canonical_url(canonical_url_value)
    image = _image_url(image_url) if image_url is not None else None
    if site_name is not None:
        _check_text(site_name, "site_name", max_len=60)
    tags = {
        "title": title_text,
        "description": description_text,
        "canonical": canonical,
        "og:title": title_text,
        "og:description": description_text,
        "og:url": canonical,
        "og:type": type,
    }
    if site_name is not None:
        tags["og:site_name"] = site_name.strip()
    if image is not None:
        tags["og:image"] = image
        if image_width is not None:
            tags["og:image:width"] = str(_positive_int(image_width, "image_width"))
            tags["og:image:height"] = str(_positive_int(image_height, "image_height"))
    tags["twitter:card"] = twitter_card or (
        "summary_large_image" if image is not None else "summary")
    tags["twitter:title"] = title_text
    tags["twitter:description"] = description_text
    if image is not None:
        tags["twitter:image"] = image
    return tags


def render_meta_tags(tags):
    """Render a ``build_meta_tags`` dict as escaped head tags."""
    lines = []
    if "title" in tags:
        lines.append(f"<title>{html.escape(tags['title'])}</title>")
    if "description" in tags:
        lines.append(f'<meta name="description" content="{html.escape(tags["description"], quote=True)}">')
    if "canonical" in tags:
        lines.append(f'<link rel="canonical" href="{html.escape(tags["canonical"], quote=True)}">')
    for key, value in tags.items():
        if key.startswith("og:"):
            lines.append(f'<meta property="{key}" content="{html.escape(value, quote=True)}">')
        elif key.startswith("twitter:"):
            lines.append(f'<meta name="{key}" content="{html.escape(value, quote=True)}">')
    return "\n".join(lines) + "\n" if lines else ""


def render_markdown(tags):
    """Render a ``build_meta_tags`` dict as a Markdown summary."""
    lines = ["# OpenGraph meta", ""]
    for key, value in tags.items():
        lines.append(f"- `{key}`: {value}")
    return "\n".join(lines) + "\n"


__all__ = ["SCHEMA", "TITLE_MAX", "DESCRIPTION_MAX", "TYPE_VALUES",
           "CARD_VALUES", "IMAGE_EXTS", "OgMetaError", "truncate_text",
           "canonical_url", "build_meta_tags", "render_meta_tags",
           "render_markdown"]
