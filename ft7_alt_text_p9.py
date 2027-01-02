"""Poster alt-text validator for portfolio HTML (pure Python, stdlib).

Single-image verdicts plus an HTML scan. Checks, in order: ``missing``
(no ``alt`` attribute), ``empty`` (blank alt, unless decorative),
``terse`` (fewer than ``min_words`` words), ``redundant_prefix``
("image of ..." / "poster of ..." / ...), ``filename_like`` (alt is
the src stem, ends in an image extension, or slug-echoes the src),
``generic`` (only boilerplate words like "poster" / "cover image"),
and ``too_long`` (> ``max_chars``). Distinct from ``ft7_alt_text_audit``
(char bounds, no missing/empty split), ``ft7_poster_alt_ok`` (dict
entries), and ``mm2_poster_alt_lint`` (slug-overlap scoring).

Public API:
    validate_alt(alt, src=None, *, min_words=3, max_chars=200,
                 decorative=False) -> dict
    validate_html(html, **kwargs) -> dict
    is_alt_valid(html, **kwargs) -> bool
    render_markdown(report) -> str
"""
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/ft7-alt-text-p9/v1"
DEFAULT_MIN_WORDS = 3
DEFAULT_MAX_CHARS = 200
_REDUNDANT_PREFIXES = ("image of", "picture of", "photo of", "graphic of",
                       "poster of", "screenshot of", "banner of", "artwork of")
_GENERIC_WORDS = {"image", "poster", "cover", "photo", "picture", "graphic",
                  "screenshot", "banner", "thumbnail", "art", "artwork",
                  "visual", "asset", "file"}
_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".avif")
_WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)


class AltTextP9Error(ValueError):
    """Raised for bad html or option values."""


def _check_options(min_words, max_chars):
    if isinstance(min_words, bool) or not isinstance(min_words, int) or min_words < 1:
        raise AltTextP9Error(f"min_words must be an int >= 1, got {min_words!r}")
    if isinstance(max_chars, bool) or not isinstance(max_chars, int) or max_chars < 1:
        raise AltTextP9Error(f"max_chars must be an int >= 1, got {max_chars!r}")


def _src_stem(src):
    if not isinstance(src, str) or not src.strip():
        return ""
    path = urlsplit(src.strip()).path
    name = path.rsplit("/", 1)[-1]
    return name.rsplit(".", 1)[0] if "." in name else name


def _normalize(text):
    return re.sub(r"[\s\-_]+", " ", text.casefold()).strip()


def validate_alt(alt, src=None, *, min_words=DEFAULT_MIN_WORDS,
                 max_chars=DEFAULT_MAX_CHARS, decorative=False):
    """Validate one alt caption. Returns ``{ok, issues, alt, src}``.

    ``alt=None`` means the attribute is absent (``missing``); a blank
    alt is ``empty`` and passes only when ``decorative`` is true.
    Non-empty alts collect every applicable issue code.
    """
    _check_options(min_words, max_chars)
    if alt is None:
        return {"ok": False, "issues": ["missing"], "alt": None, "src": src}
    if not isinstance(alt, str):
        raise AltTextP9Error(f"alt must be a string or None, got {alt!r}")
    text = alt.strip()
    if not text:
        return {"ok": bool(decorative), "issues": [] if decorative else ["empty"],
                "alt": alt, "src": src}
    issues = []
    words = _WORD_RE.findall(text)
    if len(words) < min_words:
        issues.append("terse")
    lowered = text.casefold()
    if any(lowered.startswith(prefix + " ") or lowered == prefix
           for prefix in _REDUNDANT_PREFIXES):
        issues.append("redundant_prefix")
    stem = _src_stem(src)
    if stem and (_normalize(text) == _normalize(stem)
                 or _normalize(text) == _normalize(stem.replace("-", " ").replace("_", " "))):
        issues.append("filename_like")
    elif lowered.endswith(_IMAGE_EXTS):
        issues.append("filename_like")
    if words and all(w.casefold() in _GENERIC_WORDS for w in words):
        issues.append("generic")
    if len(text) > max_chars:
        issues.append("too_long")
    return {"ok": not issues, "issues": issues, "alt": alt, "src": src}


class _ImgScanner(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.images = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "img":
            self.images.append((self.getpos()[0], dict(attrs)))

    handle_startendtag = handle_starttag


def validate_html(html, **kwargs):
    """Validate every ``<img>`` in ``html``.

    Returns ``{schema, images, issues, ok}`` where each image record
    carries ``line``, ``src``, ``alt``, ``decorative``, ``ok`` and
    ``issues``; ``issues`` is the flat count of failing images.
    """
    if not isinstance(html, str):
        raise AltTextP9Error(f"html must be a string, got {html!r}")
    scanner = _ImgScanner()
    scanner.feed(html)
    scanner.close()
    records = []
    for line, attrs in scanner.images:
        lowered = {k.lower(): v for k, v in attrs.items()}
        decorative = (lowered.get("aria-hidden", "").strip().lower() == "true"
                      or lowered.get("role", "").strip().lower() == "presentation"
                      or "data-decorative" in lowered)
        verdict = validate_alt(lowered.get("alt"), lowered.get("src"),
                               decorative=decorative, **kwargs)
        records.append({"line": line, "src": lowered.get("src"),
                        "alt": lowered.get("alt"), "decorative": decorative,
                        "ok": verdict["ok"], "issues": verdict["issues"]})
    return {"schema": SCHEMA, "images": records,
            "issues": sum(1 for r in records if not r["ok"]),
            "ok": all(r["ok"] for r in records)}


def is_alt_valid(html, **kwargs):
    """True iff every ``<img>`` in ``html`` passes (vacuously true)."""
    return validate_html(html, **kwargs)["ok"]


def render_markdown(report):
    """Render a validate_html report as a Markdown table."""
    lines = ["## Alt text validation", "",
             f"- images: {len(report['images'])} | failing: {report['issues']} | ok: {report['ok']}", "",
             "| line | src | alt | issues |", "|---|---|---|---|"]
    for record in report["images"]:
        alt = record["alt"] if record["alt"] is not None else "(missing)"
        lines.append(f"| {record['line']} | {record['src'] or ''} | {alt} | "
                     f"{', '.join(record['issues']) or 'ok'} |")
    return "\n".join(lines) + "\n"
