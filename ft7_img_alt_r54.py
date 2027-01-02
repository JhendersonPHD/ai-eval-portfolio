"""Image alt coverage QA for showcase HTML (pure stdlib).

Classifies every ``<img>`` as ``ok``, ``decorative``, ``missing``,
``empty`` or ``filename_like`` and reports coverage: the share of
images with usable alt text (``ok`` plus intentionally decorative
``alt=""`` with ``role="presentation"`` or ``aria-hidden="true"``).
Filename-like means the alt repeats the src stem (separators
normalized) or carries an image extension. Distinct from
``ft7_alt_text_p9`` (caption quality: word count, prefixes, generic
words, length) and ``ft7_poster_alt_ok`` (dict entries): this is an
HTML coverage census with per-image line numbers. No I/O.
"""
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/ft7-img-alt-r54/v1"
_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".avif", ".bmp")


class ImgAltError(ValueError):
    """Raised for non-string HTML input."""


class _ImgScanner(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.images = []

    def handle_starttag(self, tag, attrs):
        if tag == "img":
            self.images.append({"attrs": dict(attrs), "line": self.getpos()[0]})

    handle_startendtag = handle_starttag


def _src_basename(src):
    if not isinstance(src, str) or not src.strip():
        return ""
    try:
        path = urlsplit(src.strip()).path
    except ValueError:
        path = src.strip()
    return path.rstrip("/").rsplit("/", 1)[-1]


def _normalize(text):
    return re.sub(r"[\s\-_]+", " ", text.casefold()).strip()


def _is_filename_like(alt, src):
    basename = _src_basename(src)
    if not basename:
        return alt.strip().casefold().endswith(_IMAGE_EXTS)
    stem = basename.rsplit(".", 1)[0] if "." in basename else basename
    norm_alt = _normalize(alt)
    return norm_alt in (_normalize(stem), _normalize(basename)) \
        or alt.strip().casefold().endswith(_IMAGE_EXTS)


def classify_img(attrs):
    """Classify one ``<img>`` attrs dict. Returns {status, issues}."""
    issues = []
    if not attrs.get("src", "").strip():
        issues.append("missing_src")
    if "alt" not in attrs:
        return {"status": "missing", "issues": issues + ["missing_alt"]}
    alt = attrs["alt"] or ""
    if not alt.strip():
        decorative = (attrs.get("role", "").strip().casefold() == "presentation"
                      or attrs.get("aria-hidden", "").strip().casefold() == "true")
        return {"status": "decorative" if decorative else "empty",
                "issues": issues + ([] if decorative else ["empty_alt"])}
    if _is_filename_like(alt, attrs.get("src", "")):
        return {"status": "filename_like", "issues": issues + ["filename_like"]}
    return {"status": "ok", "issues": issues}


def check_alt(html):
    """Check every ``<img>`` in *html*.

    Returns ``{schema, ok, total, counts, coverage_percent, images}``
    where ``ok`` means no missing/empty/filename_like images and
    ``coverage_percent`` is ``(ok + decorative) / total * 100``
    (100.0 when there are no images).
    """
    if not isinstance(html, str):
        raise ImgAltError(f"html must be a str, got {type(html).__name__}")
    scanner = _ImgScanner()
    scanner.feed(html)
    scanner.close()
    images = []
    for found in scanner.images:
        result = classify_img(found["attrs"])
        images.append({"line": found["line"], "src": found["attrs"].get("src"),
                       "alt": found["attrs"].get("alt"), **result})
    counts = {status: sum(1 for i in images if i["status"] == status)
              for status in ("ok", "decorative", "missing", "empty", "filename_like")}
    total = len(images)
    covered = counts["ok"] + counts["decorative"]
    return {"schema": SCHEMA, "ok": total == covered, "total": total,
            "counts": counts,
            "coverage_percent": round(covered / total * 100, 1) if total else 100.0,
            "images": images}


def coverage(html):
    """Return just the alt coverage percentage for *html*."""
    return check_alt(html)["coverage_percent"]


def render_markdown(report):
    """Render a check_alt report as Markdown."""
    if not isinstance(report, dict) or report.get("schema") != SCHEMA:
        raise ImgAltError("report must come from check_alt")
    lines = [f"# Image alt coverage: {report['coverage_percent']}% "
             f"({report['total']} images)", ""]
    lines += [f"- {status}: {count}" for status, count in report["counts"].items()]
    bad = [i for i in report["images"] if i["status"] not in ("ok", "decorative")]
    if bad:
        lines += ["", "## Needs alt text"]
        lines += [f"- line {i['line']} [{i['status']}] src={i['src']!r} alt={i['alt']!r}"
                  for i in bad]
    return "\n".join(lines) + "\n"


__all__ = ["SCHEMA", "ImgAltError", "classify_img", "check_alt",
           "coverage", "render_markdown"]
