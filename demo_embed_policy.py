"""Demo embed sandbox checker (pure Python, stdlib only).

Validates iframe/demo embed metadata: a non-empty title, sandbox
flags, and an aspect ratio (explicit ``aspect_ratio`` or positive
``width``/``height``). No CLI wrapper.

Public API: ``validate_embed``, ``validate_embeds``, ``parse_iframes``,
``validate_html``, ``parse_aspect``. Report schema
``l3-portfolio/demo-embed/v1``.
"""
import re
from html.parser import HTMLParser
from math import gcd
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/demo-embed/v1"
SANDBOX_FLAGS = {
    "allow-downloads", "allow-forms", "allow-modals",
    "allow-orientation-lock", "allow-pointer-lock", "allow-popups",
    "allow-popups-to-escape-sandbox", "allow-presentation",
    "allow-same-origin", "allow-scripts", "allow-top-navigation",
    "allow-top-navigation-by-user-activation",
    "allow-top-navigation-to-custom-protocols",
}
DEFAULT_ALLOWED_ASPECTS = {"16:9", "4:3", "1:1", "9:16", "21:9"}
_ASPECT_RE = re.compile(r"^\s*(\d+)\s*:\s*(\d+)\s*$")


def _issue(code, message, severity="error"):
    return {"code": code, "message": message, "severity": severity}


def parse_aspect(value):
    """Parse ``"W:H"`` to ``(width, height)`` or return None."""
    if not isinstance(value, str):
        return None
    match = _ASPECT_RE.match(value)
    if not match:
        return None
    width, height = int(match.group(1)), int(match.group(2))
    return (width, height) if width > 0 and height > 0 else None


def _format_aspect(width, height):
    divisor = gcd(width, height)
    return f"{width // divisor}:{height // divisor}"


def _sandbox_flags(value):
    if isinstance(value, str):
        return value.split()
    if isinstance(value, (list, tuple, set)):
        return [str(flag).strip() for flag in value if str(flag).strip()]
    return None


def _positive_int(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and value > 0:
        return value
    if isinstance(value, str) and value.strip().isdigit() and int(value) > 0:
        return int(value)
    return None


def validate_embed(embed, *, require_title=True, require_sandbox=True,
                   require_aspect=True, allowed_aspects=None,
                   allowed_schemes=("https",)):
    """Validate one embed dict; return ``{schema, ok, issues, normalized}``."""
    if not isinstance(embed, dict):
        return {"schema": SCHEMA, "ok": False,
                "issues": [_issue("not_object", "embed must be an object")],
                "normalized": {}}
    issues = []
    src = embed.get("src") or embed.get("url")
    if not src or not isinstance(src, str):
        issues.append(_issue("missing_src", "embed needs a src/url"))
    else:
        parsed = urlparse(src)
        if parsed.scheme not in allowed_schemes or not parsed.hostname:
            issues.append(_issue("bad_src",
                                 f"src must be an absolute {allowed_schemes} URL: {src!r}"))
    title = embed.get("title")
    if require_title and (not isinstance(title, str) or not title.strip()):
        issues.append(_issue("missing_title", "embed needs a non-empty title"))
    flags = _sandbox_flags(embed.get("sandbox"))
    if require_sandbox and not flags:
        issues.append(_issue("missing_sandbox", "embed needs non-empty sandbox flags"))
    elif flags:
        unknown = sorted({f for f in flags if f not in SANDBOX_FLAGS})
        if unknown:
            issues.append(_issue("unknown_sandbox_flag",
                                 f"unknown sandbox flags: {', '.join(unknown)}"))
        if "allow-scripts" in flags and "allow-same-origin" in flags:
            issues.append(_issue("scripts_same_origin",
                                 "allow-scripts + allow-same-origin can escape the sandbox",
                                 severity="warning"))
    aspect = parse_aspect(embed.get("aspect_ratio"))
    width, height = _positive_int(embed.get("width")), _positive_int(embed.get("height"))
    if aspect is None and width and height:
        aspect = (width, height)
    if aspect is None:
        if require_aspect:
            issues.append(_issue("missing_aspect",
                                 "embed needs aspect_ratio or positive width/height"))
    else:
        if width and height and (width, height) != aspect:
            issues.append(_issue("aspect_mismatch",
                                 f"width/height {width}x{height} != aspect_ratio {aspect[0]}:{aspect[1]}"))
        formatted = _format_aspect(*aspect)
        if allowed_aspects is not None and formatted not in allowed_aspects:
            issues.append(_issue("aspect_not_allowed",
                                 f"aspect {formatted} not in allowed {sorted(allowed_aspects)}"))
    normalized = {"src": src if isinstance(src, str) else None,
                  "title": title.strip() if isinstance(title, str) else None,
                  "sandbox": sorted(set(flags)) if flags else [],
                  "aspect_ratio": _format_aspect(*aspect) if aspect else None,
                  "width": width, "height": height}
    return {"schema": SCHEMA,
            "ok": not any(i["severity"] == "error" for i in issues),
            "issues": issues, "normalized": normalized}


def validate_embeds(embeds, **kwargs):
    """Validate a list (or ``{embeds|items}`` wrapper); return a report."""
    if isinstance(embeds, dict):
        for key in ("embeds", "items"):
            if key in embeds:
                embeds = embeds[key]
                break
    if not isinstance(embeds, list):
        raise ValueError("embeds must be a list")
    results = [validate_embed(embed, **kwargs) for embed in embeds]
    return {"schema": SCHEMA, "ok": all(r["ok"] for r in results),
            "checked": len(results), "embeds": results,
            "issues": [issue for r in results for issue in r["issues"]]}


class _IframeParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.iframes = []

    def handle_starttag(self, tag, attrs):
        if tag == "iframe":
            self.iframes.append(dict(attrs))


def parse_iframes(html):
    """Extract iframe attribute dicts from HTML text."""
    parser = _IframeParser()
    parser.feed(html)
    return parser.iframes


def validate_html(html, **kwargs):
    """Parse iframes from HTML and validate each one."""
    return validate_embeds(parse_iframes(html), **kwargs)
