"""JSON-LD VideoObject validator (pure Python, stdlib only).

Validates portfolio ``VideoObject`` dicts against schema.org required
fields (``@type``, ``name``, ``uploadDate``, ``duration``,
``contentUrl``/``embedUrl``, ``thumbnailUrl``), ISO 8601 date and
duration formats, http(s) URLs, and the L3 air-gap. Distinct from
``ft7_breadcrumb_ld`` / ``ft7_json_ld_person`` (other node types).
Verified against https://schema.org/VideoObject.
"""
import json
import re
from datetime import datetime

SCHEMA = "l3-portfolio/ft7-vid-ld-valid/v1"
CONTEXT = "https://schema.org"
_DURATION_RE = re.compile(
    r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?$")
_SCRIPT_RE = re.compile(
    r'<script[^>]*type\s*=\s*["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.I | re.S)
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn|ZWork|Probate", re.I)
_URL_RE = re.compile(r"^https?://\S+$")


class VidLdValidError(ValueError):
    """Raised for malformed videos, HTML, or JSON input."""


def _is_url(value):
    return isinstance(value, str) and bool(_URL_RE.match(value.strip()))


def _parse_upload_date(value):
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def _parse_duration(value):
    """Seconds for an ISO 8601 PT duration, or None when invalid/zero."""
    if not isinstance(value, str):
        return None
    match = _DURATION_RE.match(value.strip())
    if not match or not any(match.groups()):
        return None
    hours, minutes, seconds = (float(g or 0) for g in match.groups())
    total = hours * 3600 + minutes * 60 + seconds
    return total if total > 0 else None


def check_video(video):
    """Audit one VideoObject dict: ``{ok, issues, warnings, name}``."""
    if not isinstance(video, dict):
        raise VidLdValidError(f"video must be a dict, got {video!r}")
    issues, warnings = [], []
    if video.get("@type") != "VideoObject":
        issues.append("wrong_type")
    context = video.get("@context")
    if context is not None and context not in (CONTEXT, "http://schema.org/"):
        issues.append("bad_context")
    name = video.get("name")
    if not isinstance(name, str) or not name.strip():
        issues.append("missing_name")
    elif _AIRGAP_RE.search(name):
        issues.append("air_gap_name")
    if "description" not in video:
        warnings.append("missing_description")
    elif not isinstance(video["description"], str) or not video["description"].strip():
        issues.append("bad_description")
    if "uploadDate" not in video:
        issues.append("missing_uploadDate")
    elif not _parse_upload_date(video["uploadDate"]):
        issues.append("bad_uploadDate")
    if "duration" not in video:
        issues.append("missing_duration")
    elif _parse_duration(video["duration"]) is None:
        issues.append("bad_duration")
    urls = [video.get("contentUrl"), video.get("embedUrl")]
    if not any(isinstance(u, str) and u.strip() for u in urls):
        issues.append("missing_content_url")
    elif not any(_is_url(u) for u in urls if isinstance(u, str) and u.strip()):
        issues.append("bad_content_url")
    thumbs = video.get("thumbnailUrl")
    if thumbs is None:
        issues.append("missing_thumbnailUrl")
    elif isinstance(thumbs, str):
        if not _is_url(thumbs):
            issues.append("bad_thumbnailUrl")
    elif isinstance(thumbs, (list, tuple)) and thumbs and all(_is_url(t) for t in thumbs):
        pass
    else:
        issues.append("bad_thumbnailUrl")
    if "inLanguage" in video and not isinstance(video["inLanguage"], str):
        issues.append("bad_inLanguage")
    return {"ok": not issues, "issues": issues, "warnings": warnings,
            "name": name if isinstance(name, str) else None}


def check_videos(videos):
    """Batch-check VideoObject dicts, preserving order."""
    if isinstance(videos, (str, dict)) or not isinstance(videos, (list, tuple)):
        raise VidLdValidError("videos must be a list of dicts")
    items = []
    for index, video in enumerate(videos):
        result = check_video(video)
        items.append({"index": index, "name": result["name"],
                      "ok": result["ok"], "issues": result["issues"],
                      "warnings": result["warnings"]})
    counts = {}
    for item in items:
        for code in item["issues"]:
            counts[code] = counts.get(code, 0) + 1
    return {"schema": SCHEMA, "ok": all(i["ok"] for i in items),
            "total": len(items), "counts": counts, "videos": items}


def extract_videos(html):
    """Collect VideoObject nodes from ld+json scripts (incl. ``@graph``)."""
    if not isinstance(html, str):
        raise VidLdValidError(f"html must be a string, got {html!r}")
    videos = []
    for match in _SCRIPT_RE.finditer(html):
        try:
            payload = json.loads(match.group(1).strip())
        except json.JSONDecodeError:
            continue
        nodes = payload.get("@graph", [payload]) if isinstance(payload, dict) else []
        for node in nodes:
            if isinstance(node, dict) and node.get("@type") == "VideoObject":
                videos.append(node)
    return videos


def check_html(html):
    """Extract and batch-check VideoObjects from an HTML document."""
    return check_videos(extract_videos(html))


def render_markdown(report):
    """Render a ``check_videos``/``check_html`` report as Markdown."""
    lines = ["| index | name | ok | issues | warnings |",
             "|---|---|---|---|---|"]
    for item in report["videos"]:
        lines.append(f"| {item['index']} | {item['name'] or ''} | {item['ok']} "
                     f"| {', '.join(item['issues']) or '-'} "
                     f"| {', '.join(item['warnings']) or '-'} |")
    return "\n".join(lines) + "\n"
