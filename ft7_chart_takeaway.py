"""Chart takeaway coverage audit (pure Python, stdlib only).

Document-level complement to ``ft7_chart_caption_ok`` (per-chart
quality): scans a page for embedded charts and reports what share
carry a plain-language takeaway -- an explicit ``data-takeaway``
attribute, a ``takeaway`` field, or a ``Takeaway:`` /
``In plain language:`` / ``What this means:`` marker in the
caption or following paragraph. A takeaway counts only with at
least ``min_takeaway_words`` words (default 3).

Public API:
    extract_takeaway(text) -> str | None
    audit_coverage(charts, *, min_coverage=1.0, min_takeaway_words=3) -> dict
    extract_html_charts(html) -> list[dict]
    extract_markdown_charts(markdown) -> list[dict]
    check_html(html, **kwargs) / check_markdown(md, **kwargs)
    check_file(path, **kwargs) -> dict
    render_markdown(report) -> str

Report: ``{schema, total, with_takeaway, coverage, ok, missing,
charts}``. ``ok`` requires ``coverage >= min_coverage`` and no
air-gap leaks in takeaways/captions.
"""
import html as _html
import json
import re
from html.parser import HTMLParser
from pathlib import PurePosixPath

SCHEMA = "l3-portfolio/ft7-chart-takeaway/v1"

_TAKEAWAY_RE = re.compile(
    r"(?:^|\n)\s*(?:>\s*)?(?:\*\*)?(?:takeaway|in plain language|"
    r"what this means|plain language)(?:\*\*)?\s*:\s*(.+?)(?=\n\s*(?:>\s*)?(?:\*\*)?"
    r"(?:takeaway|in plain language|what this means|plain language)(?:\*\*)?\s*:|\Z)",
    re.I | re.S)
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn", re.I)
_MD_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_CHART_KEYS = ("charts", "items", "figures")


class TakeawayError(ValueError):
    """Raised for malformed inputs or invalid thresholds."""


def _validate(min_coverage, min_takeaway_words):
    if not isinstance(min_coverage, (int, float)) or isinstance(min_coverage, bool) \
            or not 0 <= min_coverage <= 1:
        raise TakeawayError(f"min_coverage must be between 0 and 1, got {min_coverage!r}")
    if not isinstance(min_takeaway_words, int) or isinstance(min_takeaway_words, bool) \
            or min_takeaway_words < 1:
        raise TakeawayError(f"min_takeaway_words must be a positive int, got {min_takeaway_words!r}")


def _word_count(text):
    return len(re.findall(r"\S+", text))


def extract_takeaway(text):
    """Return the takeaway sentence from *text*, or None if no marker."""
    if not isinstance(text, str):
        return None
    match = _TAKEAWAY_RE.search(text)
    if not match:
        return None
    takeaway = " ".join(match.group(1).split())
    return takeaway or None


def _resolve_takeaway(chart):
    """Explicit takeaway fields win over caption markers."""
    for key in ("takeaway", "plain_language_takeaway", "plain_takeaway", "summary"):
        value = chart.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return extract_takeaway(chart.get("caption") if isinstance(chart.get("caption"), str) else "")


def audit_coverage(charts, *, min_coverage=1.0, min_takeaway_words=3):
    """Audit a list of chart records for takeaway coverage.

    Each record is a dict with optional ``src``/``caption``/
    ``takeaway`` keys (as produced by the extractors, or plain
    ``{"src": ..., "caption": ...}`` dicts).
    """
    _validate(min_coverage, min_takeaway_words)
    if isinstance(charts, dict):
        charts = next((charts[k] for k in _CHART_KEYS if isinstance(charts.get(k), list)), None)
    if not isinstance(charts, (list, tuple)):
        raise TakeawayError("charts must be a list or a {charts|items|figures} wrapper")
    audited, missing = [], []
    for index, chart in enumerate(charts):
        if not isinstance(chart, dict):
            raise TakeawayError(f"chart {index} must be a dict, got {chart!r}")
        takeaway = _resolve_takeaway(chart)
        has = bool(takeaway) and _word_count(takeaway) >= min_takeaway_words
        entry = {"index": index,
                 "src": chart.get("src") if isinstance(chart.get("src"), str) else None,
                 "has_takeaway": has,
                 "takeaway": takeaway,
                 "air_gap": bool(_AIRGAP_RE.search(takeaway or ""))
                 or bool(isinstance(chart.get("caption"), str)
                         and _AIRGAP_RE.search(chart["caption"]))}
        audited.append(entry)
        if not has:
            reason = "no_takeaway" if not takeaway else "takeaway_too_short"
            missing.append({"index": index, "src": entry["src"], "reason": reason})
    total = len(audited)
    with_takeaway = sum(1 for entry in audited if entry["has_takeaway"])
    coverage = (with_takeaway / total) if total else 1.0
    return {"schema": SCHEMA, "total": total, "with_takeaway": with_takeaway,
            "coverage": coverage,
            "ok": coverage >= min_coverage and not any(e["air_gap"] for e in audited),
            "missing": missing, "charts": audited}

class _ChartParser(HTMLParser):
    """Collect <figure>/<img>/<canvas>/<svg role=img> chart records."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.charts = []
        self._figure = None
        self._in_caption = False
        self._buf = []

    def _record(self, src, takeaway=None):
        entry = {"src": src, "caption": None}
        if takeaway:
            entry["takeaway"] = takeaway
        self.charts.append(entry)
        return entry

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag == "figure":
            self._figure = {"takeaway": attr.get("data-takeaway"), "caption": None}
            return
        if tag == "figcaption" and self._figure is not None:
            self._in_caption = True
            self._buf = []
            return
        if tag == "img":
            entry = self._record(attr.get("src"), attr.get("data-takeaway"))
            if self._figure is not None and "entry" not in self._figure:
                self._figure["entry"] = entry
            return
        if tag == "canvas":
            self._record(attr.get("data-src") or attr.get("id"))
            return
        if tag == "svg" and attr.get("role", "").lower() == "img":
            self._record(attr.get("aria-label") or attr.get("data-src"))

    def handle_data(self, data):
        if self._in_caption:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if tag == "figcaption" and self._in_caption:
            self._in_caption = False
            if self._figure is not None:
                caption = " ".join("".join(self._buf).split())
                entry = self._figure.get("entry")
                if entry is not None:
                    entry["caption"] = caption or None
                    if self._figure.get("takeaway"):
                        entry.setdefault("takeaway", self._figure["takeaway"])
        if tag == "figure" and self._figure is not None:
            if "entry" not in self._figure and self._figure.get("takeaway"):
                self._record(None, self._figure["takeaway"])
            self._figure = None


def extract_html_charts(html_text):
    """Extract chart records from <figure> blocks and role=img SVGs."""
    if not isinstance(html_text, str):
        raise TakeawayError(f"html must be a string, got {html_text!r}")
    parser = _ChartParser()
    parser.feed(html_text)
    return parser.charts


def extract_markdown_charts(markdown):
    """Extract chart records from Markdown image embeds.

    The paragraph following an image embed (until a blank line or
    heading) is treated as its caption candidate.
    """
    if not isinstance(markdown, str):
        raise TakeawayError(f"markdown must be a string, got {markdown!r}")
    charts, pending = [], None
    for line in markdown.splitlines():
        match = _MD_IMAGE_RE.search(line)
        if match:
            if pending is not None:
                charts.append(pending)
            pending = {"src": match.group(2), "caption": None}
            continue
        if pending is not None:
            if line.startswith("#"):
                charts.append(pending)
                pending = None
            elif not line.strip():
                if pending["caption"]:
                    charts.append(pending)
                    pending = None
            elif not line.startswith("```"):
                pending["caption"] = (pending["caption"] or "") + " " + line.strip()
    if pending is not None:
        charts.append(pending)
    for chart in charts:
        if chart["caption"]:
            chart["caption"] = " ".join(chart["caption"].split())
        else:
            chart.pop("caption", None)
    return charts


def check_html(html_text, **kwargs):
    """Audit takeaway coverage of every embedded chart in HTML."""
    return audit_coverage(extract_html_charts(html_text), **kwargs)


def check_markdown(markdown, **kwargs):
    """Audit takeaway coverage of every embedded chart in markdown."""
    return audit_coverage(extract_markdown_charts(markdown), **kwargs)


def check_json_text(text, **kwargs):
    """Audit takeaway coverage of chart records in a JSON document."""
    if not isinstance(text, str):
        raise TakeawayError(f"text must be a string, got {text!r}")
    try:
        parsed = json.loads(text)
    except ValueError as exc:
        raise TakeawayError(f"invalid JSON: {exc}") from exc
    return audit_coverage(parsed, **kwargs)


def check_file(path, **kwargs):
    """Read a .md/.markdown/.html/.htm/.json file and audit its charts."""
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
    except OSError as exc:
        raise TakeawayError(f"cannot read {path!r}: {exc}") from exc
    suffix = PurePosixPath(str(path)).suffix.lower()
    if suffix in (".html", ".htm"):
        report = check_html(text, **kwargs)
    elif suffix in (".md", ".markdown"):
        report = check_markdown(text, **kwargs)
    elif suffix == ".json":
        report = check_json_text(text, **kwargs)
    else:
        raise TakeawayError(f"unsupported chart file extension: {suffix!r}")
    report["path"] = str(path)
    return report


def render_markdown(report):
    """Render an audit_coverage/check_* report as Markdown."""
    lines = [f"# Chart Takeaway Coverage ({report['schema']})", "",
             f"- charts: {report['total']}  with takeaway: {report['with_takeaway']}  "
             f"coverage: {report['coverage']:.0%}  ok: {report['ok']}", ""]
    for entry in report["charts"]:
        status = "OK" if entry["has_takeaway"] else "MISSING"
        label = entry["src"] or f"chart {entry['index']}"
        lines.append(f"- [{entry['index']}] {status} `{label}`")
    return "\n".join(lines) + "\n"
