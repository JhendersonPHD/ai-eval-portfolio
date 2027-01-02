"""Schema.org VideoObject JSON-LD builder (pure stdlib).

Generates VideoObject nodes from raw portfolio video inputs, normalizing
``duration`` (seconds or ISO-8601 ``PT...``) and ``uploadDate`` (date,
datetime, or ISO string) and validating the thumbnail URL, media URL,
and strict L2/L3 air-gap. Distinct from ``ft7_vid_ld_valid`` (audits
existing nodes / HTML): this is the build direction, with
``to_json_ld_script`` emitting an escaped ``<script>`` block.
"""
import json
import math
import re
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/ft7-r0905-video-ld/v1"
CONTEXT = "https://schema.org"
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif", ".svg")
_DURATION_RE = re.compile(
    r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?$")
_LANG_RE = re.compile(r"^[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$")
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn|ZWork|Probate|\.ts\.net$|\.local$"
                        r"|^\d{1,3}(?:\.\d{1,3}){3}$", re.I)


class VideoLdError(ValueError):
    """Raised for bad names, dates, durations, URLs, or dimensions."""


def _check_air_gap(text, field):
    if _AIRGAP_RE.search(str(text)):
        raise VideoLdError(f"{field} breaks the strict L3 air-gap: {text!r}")


def parse_duration(value):
    """Seconds (float) for a duration given as seconds or ISO-8601 ``PT...``.

    Accepts int/float seconds and ``PT`` strings with H/M/S components
    (fractional seconds allowed). Rejects bools, non-finite, <= 0, and
    bare ``PT`` with no components.
    """
    if isinstance(value, bool):
        raise VideoLdError(f"duration must be seconds or ISO-8601 PT: {value!r}")
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            raise VideoLdError(f"duration must be finite: {value!r}")
        if value <= 0:
            raise VideoLdError(f"duration must be > 0: {value!r}")
        return float(value)
    if isinstance(value, str):
        match = _DURATION_RE.match(value.strip())
        if not match or not any(match.groups()):
            raise VideoLdError(f"duration not ISO-8601 PT: {value!r}")
        hours, minutes, seconds = (Decimal(g) if g else Decimal(0)
                                   for g in match.groups())
        total = hours * 3600 + minutes * 60 + seconds
        if total <= 0:
            raise VideoLdError(f"duration must be > 0: {value!r}")
        return float(total)
    raise VideoLdError(f"duration must be seconds or ISO-8601 PT: {value!r}")


def format_duration(seconds):
    """ISO-8601 ``PT`` duration for a positive number of seconds.

    Hours appear only when >= 3600s, minutes only when >= 60s or hours
    are present; fractional seconds keep up to 3 decimal places.
    """
    total = parse_duration(seconds)
    remaining = Decimal(str(total))
    hours = int(remaining // 3600)
    remaining -= Decimal(hours * 3600)
    minutes = int(remaining // 60)
    remaining -= Decimal(minutes * 60)
    parts = ["PT"]
    if hours:
        parts.append(f"{hours}H")
    if minutes or hours:
        parts.append(f"{minutes}M")
    if remaining:
        text = f"{remaining:.3f}".rstrip("0").rstrip(".")
        parts.append(f"{text}S")
    elif not hours and not minutes:
        parts.append("0S")  # unreachable: parse_duration rejects <= 0
    return "".join(parts)


def normalize_upload_date(value, *, today=None):
    """Normalize a date/datetime/ISO string to an ISO-8601 UTC datetime.

    Date-only inputs become midnight UTC (``...T00:00:00Z``); naive
    datetimes are assumed UTC; aware datetimes are converted. Future
    dates (relative to injected ``today``) are rejected.
    """
    if today is None:
        today = date.today()
    elif isinstance(today, datetime):
        today = today.astimezone(timezone.utc).date() if today.tzinfo else today.date()
    elif not isinstance(today, date):
        raise VideoLdError(f"today must be a date: {today!r}")
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, date):
        parsed = datetime(value.year, value.month, value.day, tzinfo=timezone.utc)
    elif isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            try:
                day = date.fromisoformat(value.strip())
            except ValueError:
                raise VideoLdError(f"uploadDate not ISO 8601: {value!r}") from None
            parsed = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
    else:
        raise VideoLdError(f"uploadDate must be date/datetime/ISO str: {value!r}")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    parsed = parsed.astimezone(timezone.utc)
    if parsed.date() > today:
        raise VideoLdError(f"uploadDate {parsed.date()} is after today {today}")
    return parsed.strftime("%Y-%m-%dT%H:%M:%SZ")


def _https_url(value, field):
    if not isinstance(value, str) or not value.strip():
        raise VideoLdError(f"{field} must be a non-empty str: {value!r}")
    parts = urlsplit(value.strip())
    if parts.scheme != "https" or not parts.hostname:
        raise VideoLdError(f"{field} must be an absolute https URL: {value!r}")
    _check_air_gap(parts.hostname, field + " host")
    return value.strip()


def _thumbnail_url(value):
    urls = value if isinstance(value, list) else [value]
    if not urls:
        raise VideoLdError("thumbnail_url must be a URL or non-empty list of URLs")
    checked = []
    for url in urls:
        checked.append(_https_url(url, "thumbnail_url"))
        if not urlsplit(url).path.lower().endswith(IMAGE_EXTS):
            raise VideoLdError(f"thumbnail_url path must end in one of {IMAGE_EXTS}: {url!r}")
    return checked if isinstance(value, list) else checked[0]


def _positive_int(value, field):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise VideoLdError(f"{field} must be a positive int: {value!r}")
    return value


def build_video_object(name, *, upload_date, duration, thumbnail_url,
                       content_url=None, embed_url=None, description=None,
                       in_language=None, width=None, height=None, today=None):
    """Build one validated Schema.org VideoObject dict.

    Requires ``content_url`` and/or ``embed_url``. ``duration`` accepts
    seconds or an ISO-8601 ``PT`` string; ``upload_date`` accepts a
    date, datetime, or ISO string. Returns fields in deterministic
    order with ``@context`` / ``@type`` first.
    """
    if not isinstance(name, str) or not name.strip() or "\n" in name:
        raise VideoLdError(f"name must be a non-empty single-line str: {name!r}")
    _check_air_gap(name, "name")
    if description is not None:
        if not isinstance(description, str) or not description.strip():
            raise VideoLdError("description must be a non-empty str or None")
        _check_air_gap(description, "description")
    if in_language is not None and (not isinstance(in_language, str)
                                    or not _LANG_RE.match(in_language)):
        raise VideoLdError(f"in_language must be a BCP 47 tag: {in_language!r}")
    if content_url is None and embed_url is None:
        raise VideoLdError("need content_url and/or embed_url")
    node = {
        "@context": CONTEXT,
        "@type": "VideoObject",
        "name": name.strip(),
        "uploadDate": normalize_upload_date(upload_date, today=today),
        "duration": format_duration(duration),
        "thumbnailUrl": _thumbnail_url(thumbnail_url),
    }
    if content_url is not None:
        node["contentUrl"] = _https_url(content_url, "content_url")
    if embed_url is not None:
        node["embedUrl"] = _https_url(embed_url, "embed_url")
    if description is not None:
        node["description"] = description.strip()
    if in_language is not None:
        node["inLanguage"] = in_language
    if width is not None:
        node["width"] = _positive_int(width, "width")
    if height is not None:
        node["height"] = _positive_int(height, "height")
    return node


def build_videos(videos, *, today=None):
    """Build VideoObjects from a list of input dicts.

    Each dict uses the ``build_video_object`` parameter names
    (``name``, ``upload_date``, ``duration``, ``thumbnail_url``,
    ``content_url``, ``embed_url``, ...). Returns nodes in input order.
    """
    if not isinstance(videos, (list, tuple)) or not videos:
        raise VideoLdError("videos must be a non-empty list")
    nodes = []
    for video in videos:
        if not isinstance(video, dict):
            raise VideoLdError(f"video must be a dict: {video!r}")
        try:
            nodes.append(build_video_object(
                video["name"], upload_date=video["upload_date"],
                duration=video["duration"], thumbnail_url=video["thumbnail_url"],
                content_url=video.get("content_url"), embed_url=video.get("embed_url"),
                description=video.get("description"),
                in_language=video.get("in_language"),
                width=video.get("width"), height=video.get("height"), today=today))
        except KeyError as exc:
            raise VideoLdError(f"video missing required field {exc}: {video!r}") from None
    return nodes


def to_json_ld_script(node_or_nodes):
    """Render one node or a list as an escaped ld+json ``<script>`` block."""
    payload = json.dumps(node_or_nodes, indent=2, ensure_ascii=False)
    return ('<script type="application/ld+json">\n'
            + payload.replace("</", "<\\/") + "\n</script>")


def render_markdown(nodes):
    """Render built VideoObject nodes as a Markdown summary."""
    if isinstance(nodes, dict):
        nodes = [nodes]
    lines = ["# VideoObject JSON-LD", ""]
    for node in nodes:
        lines.append(f"- {node['name']}: {node['duration']} "
                     f"(uploaded {node['uploadDate']})")
    return "\n".join(lines) + "\n"


__all__ = ["SCHEMA", "CONTEXT", "IMAGE_EXTS", "VideoLdError",
           "parse_duration", "format_duration", "normalize_upload_date",
           "build_video_object", "build_videos", "to_json_ld_script",
           "render_markdown"]
