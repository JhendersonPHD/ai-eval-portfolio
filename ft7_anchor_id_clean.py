"""Section anchor normalizer (pure Python, stdlib only).

Normalizes an *existing* fragment identifier — a bare id, a ``#frag``
href, a full URL with ``#frag``, or a percent-encoded value — into a
stable lowercase hyphenated HTML fragment identifier. Distinct from
the heading-text slugifiers (``toc_heading_slugify``, ``anchor_id_dedupe``):
this one cleans ids that already exist, keeps digits, and dedupes a
batch deterministically (first occurrence wins, later ones get ``-2``,
``-3``, ...).

Public API:
    normalize_anchor_id(value, *, fallback="section", max_length=None) -> str
    is_valid_anchor_id(value) -> bool
    normalize_anchor_href(value, **kwargs) -> str
    normalize_anchor_ids(values, **kwargs) -> list[str]
    render_markdown(pairs) -> str

Normalization: strip URL prefix at ``#``, percent-decode, NFKD
transliterate to ASCII, casefold, map each run of non-alphanumerics
(including underscores) to one hyphen, strip edge hyphens. Empty
result -> ``fallback``. Strict L2/L3 air-gap.
"""
import re
import unicodedata
from urllib.parse import unquote

SCHEMA = "l3-portfolio/ft7-anchor-id-clean/v1"
_VALID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_NON_ALNUM_RUN = re.compile(r"[^a-z0-9]+")


class AnchorIdError(ValueError):
    """Raised for bad input, fallback, or max_length."""


def _check_fallback(fallback):
    if not isinstance(fallback, str) or not fallback.strip():
        raise AnchorIdError("fallback must be a non-empty string")
    return fallback.strip()


def _check_max_length(max_length):
    if max_length is None:
        return None
    if isinstance(max_length, bool) or not isinstance(max_length, int) or max_length < 1:
        raise AnchorIdError(f"max_length must be a positive int or None, got {max_length!r}")
    return max_length


def _truncate(slug, max_length):
    if max_length is None or len(slug) <= max_length:
        return slug
    cut = slug[:max_length].rstrip("-")
    if "-" in cut:
        cut = cut.rsplit("-", 1)[0]
    return cut or slug[:max_length].rstrip("-")


def normalize_anchor_id(value, *, fallback="section", max_length=None):
    """Normalize one id/href/fragment to a lowercase hyphenated identifier."""
    fallback = _check_fallback(fallback)
    max_length = _check_max_length(max_length)
    if not isinstance(value, str):
        raise AnchorIdError(f"value must be a string, got {type(value).__name__}")
    text = value.strip()
    if "#" in text:
        text = text.rsplit("#", 1)[1]
    text = unquote(text).strip()
    ascii_text = (unicodedata.normalize("NFKD", text)
                  .encode("ascii", "ignore").decode("ascii"))
    slug = _NON_ALNUM_RUN.sub("-", ascii_text.casefold()).strip("-")
    slug = _truncate(slug, max_length) or _truncate(fallback, max_length) or fallback
    return slug


def is_valid_anchor_id(value):
    """True iff ``value`` is already a normalized anchor id."""
    return isinstance(value, str) and bool(_VALID_RE.match(value))


def normalize_anchor_href(value, *, fallback="section", max_length=None):
    """Normalize any id/href/URL fragment into a ``#<id>`` href."""
    return "#" + normalize_anchor_id(value, fallback=fallback, max_length=max_length)


def normalize_anchor_ids(values, *, fallback="section", max_length=None):
    """Normalize a batch, deduping repeats with ``-2``, ``-3``, ... suffixes."""
    _check_fallback(fallback)
    _check_max_length(max_length)
    try:
        items = list(values)
    except TypeError:
        raise AnchorIdError(f"values must be iterable, got {type(values).__name__}") from None
    seen, out = {}, []
    for item in items:
        slug = normalize_anchor_id(item, fallback=fallback, max_length=max_length)
        count = seen.get(slug, 0) + 1
        seen[slug] = count
        out.append(slug if count == 1 else f"{slug}-{count}")
    return out


def render_markdown(pairs):
    """Render ``(input, output)`` pairs as a Markdown table."""
    lines = ["# Anchor id normalization", "",
             "| Input | Normalized |", "|---|---|"]
    if not pairs:
        lines.append("| _(none)_ | _(none)_ |")
    else:
        for pair in pairs:
            if isinstance(pair, dict):
                source, output = pair.get("input", ""), pair.get("output", "")
            else:
                source, output = pair
            lines.append(f"| `{source}` | `{output}` |")
    return "\n".join(lines) + "\n"
