"""Schema.org TechArticle JSON-LD builder (pure stdlib, zero side effects).

Builds validated ``TechArticle`` dicts for L3 Portfolio case studies:
ISO-8601 UTC dates, optional reading time as ``timeRequired`` (ISO-8601
duration), word count, author/publisher, and https page/image URLs.
Distinct from ``ft7_r0905_video_ld`` (VideoObject). No file I/O, no
network: inputs in, dicts out.
"""
import json
import re
from datetime import datetime, timezone
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/ft7-r0930z-jsonld-article-bld/v1"
CONTEXT = "https://schema.org"
MAX_HEADLINE_CHARS = 110
_LANG_RE = re.compile(r"^[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$")
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn|ZWork|Probate|\.ts\.net$|\.local$"
                        r"|^\d{1,3}(?:\.\d{1,3}){3}$", re.I)


class ArticleLdError(ValueError):
    """Raised for bad headlines, dates, URLs, counts, or parties."""


def _check_air_gap(text, field):
    if _AIRGAP_RE.search(str(text)):
        raise ArticleLdError(f"{field} breaks the strict L3 air-gap: {text!r}")


def _text(value, field, *, required=True, max_chars=None):
    if not isinstance(value, str) or not value.strip():
        if required:
            raise ArticleLdError(f"{field} must be a non-empty str: {value!r}")
        return None
    value = value.strip()
    if max_chars and len(value) > max_chars:
        raise ArticleLdError(f"{field} must be <= {max_chars} chars: {len(value)}")
    _check_air_gap(value, field)
    return value


def normalize_date(value, field="date"):
    """Normalize a date/datetime/ISO string to an ISO-8601 UTC datetime."""
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str) and value.strip():
        try:
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            raise ArticleLdError(f"{field} must be ISO-8601: {value!r}") from None
    else:
        raise ArticleLdError(f"{field} must be a date/datetime/ISO str: {value!r}")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _https_url(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ArticleLdError(f"{field} must be a non-empty https URL: {value!r}")
    value = value.strip()
    parts = urlsplit(value)
    if parts.scheme != "https" or not parts.netloc:
        raise ArticleLdError(f"{field} must be an https URL: {value!r}")
    _check_air_gap(value, field)
    return value


def _party(value, field, default_type):
    """Author/publisher: str -> typed name node, or validated dict."""
    if isinstance(value, str):
        name = _text(value, field)
        return {"@type": default_type, "name": name}
    if isinstance(value, dict):
        node = {"@type": value.get("@type", default_type)}
        if node["@type"] not in ("Person", "Organization"):
            raise ArticleLdError(f"{field} @type must be Person/Organization: {value!r}")
        node["name"] = _text(value.get("name"), field)
        if value.get("url"):
            node["url"] = _https_url(value["url"], f"{field}.url")
        return node
    raise ArticleLdError(f"{field} must be a str or dict: {value!r}")


def _non_negative_int(value, field):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ArticleLdError(f"{field} must be a non-negative int: {value!r}")
    return value


def _time_required(minutes):
    """ISO-8601 duration for a positive reading time in minutes."""
    if isinstance(minutes, bool) or not isinstance(minutes, (int, float)) \
            or minutes <= 0:
        raise ArticleLdError(f"reading_minutes must be positive: {minutes!r}")
    total_seconds = int(round(minutes * 60))
    hours, remainder = divmod(total_seconds, 3600)
    mins, secs = divmod(remainder, 60)
    parts = "PT"
    if hours:
        parts += f"{hours}H"
    if mins:
        parts += f"{mins}M"
    if secs:
        parts += f"{secs}S"
    return parts or "PT0S"


def build_article(headline, *, date_published, description=None,
                  date_modified=None, author=None, publisher=None,
                  url=None, image=None, article_section=None,
                  keywords=None, reading_minutes=None, word_count=None,
                  in_language="en"):
    """Build one validated Schema.org TechArticle dict.

    ``date_modified`` defaults to ``date_published``. ``author`` /
    ``publisher`` accept a name string or a ``{"name", "@type", "url"}``
    dict. ``reading_minutes`` becomes ``timeRequired``.
    """
    node = {
        "@context": CONTEXT,
        "@type": "TechArticle",
        "headline": _text(headline, "headline", max_chars=MAX_HEADLINE_CHARS),
        "datePublished": normalize_date(date_published, "date_published"),
    }
    if date_modified is None:
        node["dateModified"] = node["datePublished"]
    else:
        node["dateModified"] = normalize_date(date_modified, "date_modified")
    if description:
        node["description"] = _text(description, "description")
    if author is not None:
        node["author"] = _party(author, "author", "Person")
    if publisher is not None:
        node["publisher"] = _party(publisher, "publisher", "Organization")
    if url:
        node["mainEntityOfPage"] = {"@type": "WebPage", "@id": _https_url(url, "url")}
    if image:
        node["image"] = _https_url(image, "image")
    if article_section:
        node["articleSection"] = _text(article_section, "article_section")
    if keywords:
        if isinstance(keywords, str):
            keywords = [keywords]
        if not isinstance(keywords, (list, tuple)) or not keywords:
            raise ArticleLdError(f"keywords must be a non-empty list: {keywords!r}")
        node["keywords"] = [_text(k, "keyword") for k in keywords]
    if reading_minutes is not None:
        node["timeRequired"] = _time_required(reading_minutes)
    if word_count is not None:
        node["wordCount"] = _non_negative_int(word_count, "word_count")
    if in_language is not None:
        if not isinstance(in_language, str) or not _LANG_RE.match(in_language):
            raise ArticleLdError(f"in_language must be a BCP-47 tag: {in_language!r}")
        node["inLanguage"] = in_language
    return node


def build_articles(articles):
    """Build TechArticle nodes from a list of input dicts."""
    if not isinstance(articles, (list, tuple)) or not articles:
        raise ArticleLdError("articles must be a non-empty list")
    nodes = []
    for article in articles:
        if not isinstance(article, dict):
            raise ArticleLdError(f"article must be a dict: {article!r}")
        nodes.append(build_article(
            article.get("headline"), date_published=article.get("date_published"),
            description=article.get("description"),
            date_modified=article.get("date_modified"),
            author=article.get("author"), publisher=article.get("publisher"),
            url=article.get("url"), image=article.get("image"),
            article_section=article.get("article_section"),
            keywords=article.get("keywords"),
            reading_minutes=article.get("reading_minutes"),
            word_count=article.get("word_count"),
            in_language=article.get("in_language", "en")))
    return nodes


def to_json_ld_script(node_or_nodes):
    """Render one node or a list as an escaped ld+json ``<script>`` block."""
    payload = json.dumps(node_or_nodes, indent=2, ensure_ascii=False)
    return ('<script type="application/ld+json">\n'
            + payload.replace("</", "<\\/") + "\n</script>")


def render_markdown(nodes):
    """Render built TechArticle nodes as a Markdown summary."""
    lines = ["# TechArticle JSON-LD", ""]
    for node in nodes:
        lines.append(f"- **{node['headline']}** — published "
                     f"{node['datePublished']}"
                     + (f", {node['timeRequired']}" if "timeRequired" in node else "")
                     + (f", {node['wordCount']} words" if "wordCount" in node else ""))
    return "\n".join(lines) + "\n"


__all__ = ["SCHEMA", "CONTEXT", "MAX_HEADLINE_CHARS", "ArticleLdError",
           "normalize_date", "build_article", "build_articles",
           "to_json_ld_script", "render_markdown"]
