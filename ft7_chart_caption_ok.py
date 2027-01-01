"""Chart accessibility caption lint (pure Python, stdlib only).

Verifies embedded benchmark charts carry a plain-language takeaway a
screen-reader / skimming reader can act on, in addition to a caption
and accessible name. Distinct from ``chart_caption_chk`` (unit / n /
source grounding): this module checks *readability*.

A chart passes when it has:
  * a non-empty caption (``caption`` / ``figcaption``),
  * a takeaway -- an explicit ``takeaway`` / ``plain_language_takeaway``
    / ``summary`` field, or a ``Takeaway:`` / ``In plain language:`` /
    ``What this means:`` / ``Plain language:`` sentence inside the
    caption -- of ``min_takeaway_words``..``max_takeaway_words``
    words, not a copy of the title, and with no unexplained acronyms
    (all-caps tokens without a following ``(gloss)``),
  * an accessible name -- ``alt`` / ``alt_text`` / ``aria_label`` --
    that is not empty, generic (``chart`` / ``image`` / ...), or just
    the source filename,
  * no L2 / GlassThorn terms (strict L3 air-gap).

Public API:
    extract_takeaway(text) -> str | None
    validate_takeaway(text, *, min_words=8, max_words=40) -> list[issue]
    check_chart(chart, **kwargs) -> dict
    check_charts(charts, **kwargs) -> dict
    extract_html_charts(html) -> list[dict]
    extract_markdown_charts(markdown) -> list[dict]
    check_html(html, **kwargs) / check_markdown(markdown, **kwargs)
    check_file(path, **kwargs) -> dict
    render_figure_html(chart, **kwargs) -> str
    render_markdown(report) -> str

Issue codes: ``missing_caption``, ``empty_caption``,
``missing_takeaway``, ``takeaway_too_short``, ``takeaway_too_long``,
``takeaway_mirrors_title``, ``unexplained_acronym`` (warning),
``missing_alt``, ``generic_alt``, ``alt_is_filename``, ``air_gap``.
``ok`` is True when there are no error-severity issues.
"""
import html as _html
import re
from html.parser import HTMLParser
from pathlib import PurePosixPath

SCHEMA = "l3-portfolio/ft7-chart-caption-ok/v1"

_TAKEAWAY_KEYS = ("takeaway", "plain_language_takeaway", "plain_language",
                  "summary", "plain_takeaway")
_CAPTION_KEYS = ("caption", "figcaption", "caption_text")
_ALT_KEYS = ("alt", "alt_text", "aria_label", "aria-label", "accessible_name")
_TITLE_KEYS = ("title", "name", "heading")
_SRC_KEYS = ("src", "source", "href", "url", "image", "file")

_TAKEAWAY_RE = re.compile(
    r"(?:^|\s)(?:\*\*)?"
    r"(?:takeaway|in plain language|what this means|plain language)"
    r"(?:\*\*)?\s*:\s*(.+?)(?=\s(?:\*\*)?"
    r"(?:takeaway|in plain language|what this means|plain language)"
    r"(?:\*\*)?\s*:|\Z)",
    re.I | re.S)
_ACRONYM_RE = re.compile(r"\b([A-Z]{2,6})\b(?!\s*\()")
_GENERIC_ALTS = {"chart", "image", "img", "graph", "plot", "figure",
                 "benchmark", "screenshot", "picture", "photo"}
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn", re.I)
_MD_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_MD_TAKEAWAY_RE = re.compile(
    r"^\s*(?:>\s*)?(?:\*\*)?(?:takeaway|in plain language|what this means|"
    r"plain language)(?:\*\*)?\s*:\s*(.+)$", re.I)


class ChartCaptionError(ValueError):
    """Raised for malformed inputs or invalid word bounds."""


def _first_present(mapping, keys):
    for key in keys:
        if mapping.get(key) is not None:
            return mapping[key]
    return None


def _issue(code, message, severity="error"):
    return {"code": code, "message": message, "severity": severity}


def _validate_bounds(min_words, max_words):
    for name, value in (("min_words", min_words), ("max_words", max_words)):
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            raise ChartCaptionError(f"{name} must be a positive int, got {value!r}")
    if min_words > max_words:
        raise ChartCaptionError(f"min_words {min_words} > max_words {max_words}")


def _word_count(text):
    return len(re.findall(r"\S+", text))


def extract_takeaway(text):
    """Return the takeaway sentence from *text*, or None if no marker."""
    if not isinstance(text, str) or not text.strip():
        return None
    match = _TAKEAWAY_RE.search(text)
    if not match:
        return None
    takeaway = " ".join(match.group(1).split())
    return takeaway or None


def validate_takeaway(text, *, min_words=8, max_words=40):
    """Check one takeaway string; return a list of issues."""
    _validate_bounds(min_words, max_words)
    if not isinstance(text, str) or not text.strip():
        return [_issue("missing_takeaway", "chart has no plain-language takeaway")]
    words = _word_count(text)
    issues = []
    if words < min_words:
        issues.append(_issue("takeaway_too_short",
                             f"takeaway has {words} words, minimum is {min_words}"))
    if words > max_words:
        issues.append(_issue("takeaway_too_long",
                             f"takeaway has {words} words, maximum is {max_words}"))
    for acronym in dict.fromkeys(_ACRONYM_RE.findall(text)):
        issues.append(_issue("unexplained_acronym",
                             f"acronym {acronym!r} has no parenthetical gloss",
                             severity="warning"))
    return issues


def _resolve_takeaway(chart, caption):
    explicit = _first_present(chart, _TAKEAWAY_KEYS)
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip()
    if isinstance(explicit, str) and not explicit.strip():
        return ""
    return extract_takeaway(caption) if isinstance(caption, str) else None


def check_chart(chart, *, require_takeaway=True, require_alt=True,
                min_takeaway_words=8, max_takeaway_words=40,
                max_caption_words=80):
    """Check one chart dict; return ``{schema, ok, issues, normalized}``."""
    if not isinstance(chart, dict):
        raise ChartCaptionError(f"chart must be a dict: {chart!r}")
    _validate_bounds(min_takeaway_words, max_takeaway_words)
    if not isinstance(max_caption_words, int) or isinstance(max_caption_words, bool) \
            or max_caption_words < 1:
        raise ChartCaptionError(
            f"max_caption_words must be a positive int, got {max_caption_words!r}")

    title = _first_present(chart, _TITLE_KEYS)
    caption = _first_present(chart, _CAPTION_KEYS)
    alt = _first_present(chart, _ALT_KEYS)
    src = _first_present(chart, _SRC_KEYS)
    issues = []

    for field, value in (("title", title), ("caption", caption),
                         ("takeaway", _first_present(chart, _TAKEAWAY_KEYS)),
                         ("alt", alt)):
        if isinstance(value, str) and _AIRGAP_RE.search(value):
            issues.append(_issue("air_gap", f"{field} breaks the strict L3 air-gap"))

    if caption is None:
        issues.append(_issue("missing_caption", "chart has no caption"))
    elif not isinstance(caption, str) or not caption.strip():
        issues.append(_issue("empty_caption", "caption is present but empty"))
    elif _word_count(caption) > max_caption_words:
        issues.append(_issue("caption_too_long",
                             f"caption has {_word_count(caption)} words, "
                             f"maximum is {max_caption_words}"))

    takeaway = _resolve_takeaway(chart, caption)
    if takeaway is None:
        if require_takeaway:
            issues.append(_issue("missing_takeaway",
                                 "no Takeaway: sentence or takeaway field"))
    else:
        issues.extend(validate_takeaway(
            takeaway, min_words=min_takeaway_words, max_words=max_takeaway_words))
        if isinstance(title, str) and title.strip() \
                and " ".join(takeaway.lower().split()) == " ".join(title.lower().split()):
            issues.append(_issue("takeaway_mirrors_title",
                                 "takeaway just repeats the title"))

    if alt is None:
        if require_alt:
            issues.append(_issue("missing_alt", "chart has no alt / aria-label"))
    elif not isinstance(alt, str) or not alt.strip():
        issues.append(_issue("missing_alt", "alt / aria-label is present but empty"))
    else:
        if alt.strip().lower().strip(" .") in _GENERIC_ALTS:
            issues.append(_issue("generic_alt", f"alt is generic: {alt.strip()!r}"))
        if isinstance(src, str) and src.strip():
            basename = PurePosixPath(src.strip().replace("\\", "/")).name
            if basename and alt.strip().lower() == basename.lower():
                issues.append(_issue("alt_is_filename",
                                     f"alt is just the filename: {basename!r}"))

    return {"schema": SCHEMA,
            "ok": not any(i["severity"] == "error" for i in issues),
            "issues": issues,
            "normalized": {
                "title": title.strip() if isinstance(title, str) else None,
                "caption": caption.strip() if isinstance(caption, str) else None,
                "takeaway": takeaway,
                "alt": alt.strip() if isinstance(alt, str) else None,
                "src": src.strip() if isinstance(src, str) else None}}


def check_charts(charts, **kwargs):
    """Check a list (or ``{charts|items|figures}`` wrapper); return a report."""
    if isinstance(charts, dict):
        charts = next((charts[k] for k in ("charts", "items", "figures")
                       if isinstance(charts.get(k), list)), None)
    if not isinstance(charts, (list, tuple)):
        raise ChartCaptionError("charts must be a list or a {charts|items|figures} wrapper")
    results = [check_chart(chart, **kwargs) for chart in charts]
    return {"schema": SCHEMA, "checked": len(results),
            "ok": all(r["ok"] for r in results), "charts": results,
            "issues": [{"index": i, **issue} for i, r in enumerate(results)
                       for issue in r["issues"]]}


class _FigureParser(HTMLParser):
    """Collect <figure>/<img>/<canvas>/<svg role=img> chart records."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.charts = []
        self._figure = None
        self._in_figcaption = False
        self._caption_parts = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "figure" and self._figure is None:
            self._figure = {"src": None, "alt": None, "caption": None,
                            "takeaway": attrs.get("data-takeaway")}
        elif self._figure is not None and tag in ("img", "canvas"):
            if self._figure.get("src") is None:
                self._figure["src"] = attrs.get("src")
            if self._figure.get("alt") is None:
                self._figure["alt"] = attrs.get("alt") or attrs.get("aria-label")
            if self._figure.get("takeaway") is None:
                self._figure["takeaway"] = attrs.get("data-takeaway")
        elif tag == "svg" and attrs.get("role") == "img" and self._figure is None:
            self.charts.append({"src": None, "alt": attrs.get("aria-label"),
                                "caption": None, "takeaway": attrs.get("data-takeaway")})
        elif tag == "figcaption" and self._figure is not None:
            self._in_figcaption = True
            self._caption_parts = []

    def handle_data(self, data):
        if self._in_figcaption:
            self._caption_parts.append(data)

    def handle_endtag(self, tag):
        if tag == "figcaption" and self._in_figcaption:
            self._in_figcaption = False
            if self._figure is not None:
                text = " ".join("".join(self._caption_parts).split())
                self._figure["caption"] = text or None
        elif tag == "figure" and self._figure is not None:
            self.charts.append(self._figure)
            self._figure = None


def extract_html_charts(html_text):
    """Extract chart records from <figure> blocks and role=img SVGs."""
    if not isinstance(html_text, str):
        raise ChartCaptionError(f"html must be a string, got {html_text!r}")
    parser = _FigureParser()
    parser.feed(html_text)
    if parser._figure is not None:  # unclosed figure: keep what was seen
        parser.charts.append(parser._figure)
    return parser.charts


def extract_markdown_charts(markdown):
    """Extract chart records from Markdown image embeds.

    The paragraph immediately following an embed is its caption; a
    ``Takeaway:`` line inside that paragraph (or as its first line)
    is split out as the takeaway.
    """
    if not isinstance(markdown, str):
        raise ChartCaptionError(f"markdown must be a string, got {markdown!r}")
    lines = markdown.splitlines()
    charts = []
    in_fence = False
    for idx, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _MD_IMAGE_RE.search(line)
        if not match:
            continue
        caption_parts, takeaway = [], None
        for following in lines[idx + 1:]:
            if not following.strip():
                if caption_parts:
                    break
                continue
            if following.lstrip().startswith("#"):
                break
            takeaway_match = _MD_TAKEAWAY_RE.match(following)
            if takeaway_match:
                takeaway = takeaway_match.group(1).strip()
                break
            caption_parts.append(following.strip())
        charts.append({"src": match.group(2), "alt": match.group(1) or None,
                       "caption": " ".join(caption_parts) or None,
                       "takeaway": takeaway})
    return charts


def check_html(html_text, **kwargs):
    """Lint every embedded chart in an HTML document."""
    return check_charts(extract_html_charts(html_text), **kwargs)


def check_markdown(markdown, **kwargs):
    """Lint every embedded chart in a Markdown document."""
    return check_charts(extract_markdown_charts(markdown), **kwargs)


def check_file(path, **kwargs):
    """Read a .md/.markdown/.html/.htm file and lint its charts."""
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
    except OSError as exc:
        raise ChartCaptionError(f"cannot read {path!r}: {exc}") from exc
    suffix = PurePosixPath(str(path)).suffix.lower()
    if suffix in (".html", ".htm"):
        report = check_html(text, **kwargs)
    elif suffix in (".md", ".markdown", ""):
        report = check_markdown(text, **kwargs)
    else:
        raise ChartCaptionError(f"unsupported chart file extension: {suffix!r}")
    report["path"] = str(path)
    return report


def render_figure_html(chart, **kwargs):
    """Render an accessible <figure> with img + figcaption + takeaway.

    Requires a takeaway (explicit or ``Takeaway:`` in the caption);
    raises ChartCaptionError otherwise. Alt falls back to the title.
    """
    result = check_chart(chart, **kwargs)
    norm = result["normalized"]
    if not norm["takeaway"]:
        raise ChartCaptionError("render_figure_html needs a takeaway")
    alt = norm["alt"] or norm["title"] or "Benchmark chart"
    src = norm["src"] or ""
    parts = ['<figure class="benchmark-chart">']
    if src:
        parts.append(f'<img src="{_html.escape(src, quote=True)}" '
                     f'alt="{_html.escape(alt, quote=True)}" loading="lazy" '
                     f'decoding="async">')
    caption = norm["caption"]
    if caption:
        parts.append(f"<figcaption><p>{_html.escape(caption)}</p>"
                     f'<p class="takeaway"><strong>Takeaway:</strong> '
                     f"{_html.escape(norm['takeaway'])}</p></figcaption>")
    else:
        parts.append(f'<figcaption><p class="takeaway"><strong>Takeaway:</strong> '
                     f"{_html.escape(norm['takeaway'])}</p></figcaption>")
    parts.append("</figure>")
    return "".join(parts)


def render_markdown(report):
    """Render a check_* report as Markdown."""
    lines = [f"# Chart Caption Accessibility ({report['schema']})", "",
             f"- charts checked: {report['checked']}  ok: "
             f"{sum(1 for c in report['charts'] if c['ok'])}  "
             f"bad: {sum(1 for c in report['charts'] if not c['ok'])}", ""]
    for index, chart in enumerate(report["charts"]):
        label = chart["normalized"].get("src") or f"chart {index}"
        if chart["ok"]:
            lines.append(f"- OK `{label}`")
        else:
            codes = ", ".join(i["code"] for i in chart["issues"])
            lines.append(f"- BAD `{label}` ({codes})")
    return "\n".join(lines) + "\n"
