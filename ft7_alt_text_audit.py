"""Image alt text quality checker (pure Python, stdlib only).

Scans ``<img>`` tags and flags missing, filename-like, redundant
("image of ..."), empty (unless decorative), or over-long alt text.
Distinct from the legacy ``check_alt_*``/``mm2_poster_alt_lint`` suites.
No I/O. Strict L2/L3 air-gap.
"""
import re
from html.parser import HTMLParser
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/ft7-alt-text-audit/v1"

MAX_ALT = 125
MIN_ALT = 10
REDUNDANT_PREFIXES = ("image of", "picture of", "photo of", "screenshot of",
                      "graphic of", "alt text:", "alt:")
_EXTENSION_RE = re.compile(r"\.(png|jpe?g|gif|webp|svg|avif|bmp)$", re.IGNORECASE)


class AltTextError(ValueError):
    """Raised for bad HTML input."""


def _src_basename(src):
    if not src:
        return ""
    return urlparse(src).path.rsplit("/", 1)[-1]


def check_alt_text(alt, src=None, *, max_alt=MAX_ALT, min_alt=MIN_ALT,
                   decorative=False):
    """Return issue dicts for one alt value (``alt=None`` means attribute absent)."""
    issues = []
    if alt is None:
        issues.append({"kind": "missing", "detail": "alt attribute missing"})
        return issues
    text = alt.strip()
    if not text:
        if not decorative:
            issues.append({"kind": "empty", "detail": "alt is empty (decorative only)"})
        return issues
    basename = _src_basename(src)
    stem = basename.rsplit(".", 1)[0] if "." in basename else basename
    if basename and text.casefold() == basename.casefold():
        issues.append({"kind": "filename", "detail": f"alt duplicates filename: {basename}"})
    elif stem and text.casefold() == stem.casefold():
        issues.append({"kind": "filename", "detail": f"alt is bare filename stem: {stem}"})
    elif _EXTENSION_RE.search(text):
        issues.append({"kind": "filename", "detail": "alt contains a file extension"})
    lowered = text.casefold()
    for prefix in REDUNDANT_PREFIXES:
        if lowered.startswith(prefix):
            issues.append({"kind": "redundant",
                           "detail": f"redundant prefix {prefix!r}: drop it"})
            break
    if len(text) > max_alt:
        issues.append({"kind": "too_long", "detail": f"alt {len(text)} > {max_alt} chars"})
    elif len(text) < min_alt:
        issues.append({"kind": "too_short", "detail": f"alt {len(text)} < {min_alt} chars"})
    return issues


class _ImgParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.images = []

    def handle_starttag(self, tag, attrs):
        if tag != "img":
            return
        values = dict(attrs)
        decorative = (values.get("aria-hidden", "").casefold() == "true"
                      or values.get("role", "").casefold() == "presentation"
                      or "decorative" in values.get("data-decorative", "").casefold())
        self.images.append({"line": self.getpos()[0], "src": values.get("src", ""),
                            "alt": values.get("alt"), "decorative": decorative})


def audit_alt_text(html, **kwargs):
    """Audit every ``<img>`` in an HTML string. Returns {schema, ok, images, issues, counts}."""
    if not isinstance(html, str) or not html.strip():
        raise AltTextError("html must be a non-empty string")
    parser = _ImgParser()
    parser.feed(html)
    parser.close()
    images, issues = [], []
    for image in parser.images:
        found = check_alt_text(image["alt"], image["src"],
                               decorative=image["decorative"], **kwargs)
        images.append({**image, "issues": found})
        for issue in found:
            issues.append({"line": image["line"], "src": image["src"], **issue})
    return {"schema": SCHEMA, "ok": not issues, "images": images, "issues": issues,
            "counts": {"images": len(images), "with_issues": sum(bool(i["issues"]) for i in images)}}


def is_alt_text_ok(html, **kwargs):
    """True iff every ``<img>`` has good alt text."""
    return audit_alt_text(html, **kwargs)["ok"]


def render_markdown(report):
    """Render image alt audit as Markdown."""
    lines = [f"# Alt text audit ({SCHEMA})", "",
             f"Images: {report['counts']['images']}  With issues: {report['counts']['with_issues']}", ""]
    for image in report["images"]:
        status = "OK" if not image["issues"] else "FAIL"
        lines.append(f"- [{status}] line {image['line']}: {image['src'] or '(no src)'} "
                     f"alt={image['alt']!r}")
        for issue in image["issues"]:
            lines.append(f"  - {issue['detail']}")
    if not report["issues"]:
        lines.append("- OK: all alt text good")
    lines.append("")
    return "\n".join(lines)
