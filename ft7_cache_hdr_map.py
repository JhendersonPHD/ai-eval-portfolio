"""Static asset Cache-Control header map (pure Python, stdlib only).

Maps a static path to a safe Cache-Control policy by extension and
whether the filename carries a content hash:

- hashed assets (``app-1a2b3c4d.js``) -> ``public, max-age=31536000,
  immutable`` (name changes when content changes)
- HTML -> ``no-cache`` (always revalidate; never serve stale shell)
- JSON/data -> ``public, max-age=300, stale-while-revalidate=1800``
- images/fonts/media -> ``public, max-age=86400,
  stale-while-revalidate=604800``
- anything else -> ``public, max-age=3600``

Verified against hashed-asset immutable caching practice via
search_hub (SearXNG tier1, 2027-01-02).
"""
import re
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/ft7-cache-hdr-map/v1"
_HASH_RE = re.compile(r"[-_.][a-f0-9]{8,}(?=[-_.]|\.)", re.I)
_HTML_EXTS = {".html", ".htm"}
_DATA_EXTS = {".json", ".xml", ".rss", ".atom", ".txt", ".csv"}
_MEDIA_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico",
               ".avif", ".woff", ".woff2", ".ttf", ".otf", ".mp4", ".webm",
               ".mp3", ".wav", ".pdf"}


class CacheHdrError(ValueError):
    """Raised for bad paths."""


def _clean_path(path):
    if not isinstance(path, str) or not path.strip():
        raise CacheHdrError(f"path must be a non-empty string, got {path!r}")
    return urlsplit(path.strip()).path or "/"


def _extension(clean):
    name = clean.rsplit("/", 1)[-1]
    if "." not in name or name.startswith("."):
        return ""
    return "." + name.rsplit(".", 1)[-1].lower()


def is_hashed_asset(path):
    """True when the basename carries a >=8 hex-char hash segment."""
    return bool(_HASH_RE.search(_clean_path(path).rsplit("/", 1)[-1]))


def policy_for(path, *, hashed_max_age=31536000):
    """Return the Cache-Control policy record for a static path."""
    if isinstance(hashed_max_age, bool) or not isinstance(hashed_max_age, int) or hashed_max_age < 0:
        raise CacheHdrError("hashed_max_age must be a non-negative int")
    clean = _clean_path(path)
    extension = _extension(clean)
    hashed = is_hashed_asset(clean)
    if hashed and extension not in _HTML_EXTS:
        policy, cache_control = "hashed", f"public, max-age={hashed_max_age}, immutable"
    elif extension in _HTML_EXTS:
        policy, cache_control = "html", "no-cache"
    elif extension in _DATA_EXTS:
        policy, cache_control = "data", "public, max-age=300, stale-while-revalidate=1800"
    elif extension in _MEDIA_EXTS:
        policy, cache_control = "media", "public, max-age=86400, stale-while-revalidate=604800"
    else:
        policy, cache_control = "default", "public, max-age=3600"
    return {"schema": SCHEMA, "path": clean, "extension": extension,
            "hashed": hashed, "policy": policy, "cache_control": cache_control,
            "etag_recommended": policy != "hashed"}


def cache_headers(path, **kwargs):
    """Return ``{'Cache-Control': ...}`` (plus ETag hint) for a path."""
    record = policy_for(path, **kwargs)
    headers = {"Cache-Control": record["cache_control"]}
    if record["etag_recommended"]:
        headers["ETag"] = "recommended"
    return headers


def build_map(paths, **kwargs):
    """Map many paths to policy records, preserving input order."""
    if isinstance(paths, str) or not isinstance(paths, (list, tuple)):
        raise CacheHdrError("paths must be a list of strings")
    return [policy_for(path, **kwargs) for path in paths]


def render_markdown(records):
    """Render policy records as a Markdown table."""
    lines = ["| path | policy | hashed | Cache-Control |", "|---|---|---|---|"]
    for record in records:
        lines.append(f"| `{record['path']}` | {record['policy']} | {record['hashed']} | `{record['cache_control']}` |")
    return "\n".join(lines) + "\n"
