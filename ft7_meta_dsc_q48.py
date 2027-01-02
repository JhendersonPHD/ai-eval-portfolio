"""SEO meta description length checker, strict 120-160 (pure stdlib).

Description-only companion to ``ft7_og_meta_checker`` (whole head,
short description is only a warning) and ``ft7_meta_title_fit``
(titles). Both bounds are hard: <120 is ``short``, >160 is ``long``.
Length is measured on the stripped text; raw whitespace, double
spaces, and a trailing ellipsis are quality issues, not length.
``check_html`` also flags missing and duplicate description tags.

Public API:
    check_description(text, *, min_len=120, max_len=160) -> dict
    extract_descriptions(html) -> list[str]
    check_html(html, **kwargs) -> dict
    check_descriptions(texts, **kwargs) -> list[dict]
    is_description_ok(text_or_html, **kwargs) -> bool
    render_markdown(report) -> str
"""
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/ft7-meta-dsc-q48/v1"
DEFAULT_MIN_LEN = 120
DEFAULT_MAX_LEN = 160


class MetaDscError(ValueError):
    """Raised for bad text/html or inverted bounds."""


def _check_bounds(min_len, max_len):
    for name, value in (("min_len", min_len), ("max_len", max_len)):
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise MetaDscError(f"{name} must be an int >= 1, got {value!r}")
    if min_len > max_len:
        raise MetaDscError(f"min_len {min_len} > max_len {max_len}")


def check_description(text, *, min_len=DEFAULT_MIN_LEN, max_len=DEFAULT_MAX_LEN):
    """Check one description. Returns ``{ok, status, length, issues}``.

    ``status``: ``missing`` (None/blank), ``short`` (< min_len),
    ``ok`` (within bounds), ``long`` (> max_len). ``length`` is the
    stripped character count. ``ok`` requires status ``ok`` and no
    quality issues.
    """
    _check_bounds(min_len, max_len)
    if text is None:
        return {"ok": False, "status": "missing", "length": 0,
                "issues": ["missing"]}
    if not isinstance(text, str):
        raise MetaDscError(f"text must be a string or None, got {text!r}")
    stripped = text.strip()
    if not stripped:
        return {"ok": False, "status": "missing", "length": 0,
                "issues": ["missing"]}
    issues = []
    if text != stripped:
        issues.append("whitespace")
    if "  " in stripped:
        issues.append("double_space")
    if stripped.endswith("...") or stripped.endswith("\u2026"):
        issues.append("trailing_ellipsis")
    length = len(stripped)
    if length < min_len:
        status = "short"
    elif length > max_len:
        status = "long"
    else:
        status = "ok"
    return {"ok": status == "ok" and not issues, "status": status,
            "length": length, "issues": issues}


class _DescParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.descriptions = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "meta":
            lowered = {k.lower(): v for k, v in attrs}
            if lowered.get("name", "").strip().lower() == "description":
                self.descriptions.append(lowered.get("content", ""))

    handle_startendtag = handle_starttag


def extract_descriptions(html):
    """All ``meta[name=description]`` contents in document order."""
    if not isinstance(html, str):
        raise MetaDscError(f"html must be a string, got {html!r}")
    parser = _DescParser()
    parser.feed(html)
    parser.close()
    return parser.descriptions


def check_html(html, **kwargs):
    """Check the description tag(s) in an HTML document.

    Returns ``{schema, count, ok, results}``; ``ok`` requires exactly
    one description tag that passes ``check_description``.
    """
    descriptions = extract_descriptions(html)
    results = [check_description(d, **kwargs) for d in descriptions]
    ok = len(descriptions) == 1 and bool(results and results[0]["ok"])
    return {"schema": SCHEMA, "count": len(descriptions), "ok": ok,
            "results": results}


def check_descriptions(texts, **kwargs):
    """Check an iterable of description strings, preserving order."""
    if isinstance(texts, (str, bytes)) or not isinstance(texts, (list, tuple)):
        raise MetaDscError(f"texts must be a list or tuple, got {texts!r}")
    return [check_description(t, **kwargs) for t in texts]


def is_description_ok(text_or_html, **kwargs):
    """True iff a plain description passes, or HTML has one passing tag."""
    if isinstance(text_or_html, str) and "<meta" in text_or_html.lower():
        return check_html(text_or_html, **kwargs)["ok"]
    return check_description(text_or_html, **kwargs)["ok"]


def render_markdown(report):
    """Render a check_html report as a Markdown summary."""
    lines = ["## Meta description", "",
             f"- description tags: {report['count']} | ok: {report['ok']}", ""]
    for result in report["results"]:
        lines.append(f"- status: `{result['status']}` | length: "
                     f"{result['length']} | issues: "
                     f"{', '.join(result['issues']) or 'none'}")
    return "\n".join(lines) + "\n"
