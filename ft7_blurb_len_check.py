"""Showcase blurb word limiter (pure Python, stdlib only).

Keeps portfolio card summaries scannable: a blurb must be under
``max_words`` words (default 40, exclusive), non-empty, free of
placeholder text, private contact tokens, and L2/GlassThorn
air-gap leaks. Distinct from ``ft7_card_excerpt_cap`` (line/char
caps on markdown card excerpts): this is word-based and works on
plain text, dicts, HTML, markdown, and JSON.

Public API:
    count_words(text) -> int
    check_blurb(text, *, max_words=40, min_words=1) -> dict
    check_blurbs(blurbs, **kwargs) -> dict
    truncate_blurb(text, *, max_words=40) -> str
    extract_blurbs(html) -> list[str]
    check_html(html, **kwargs) / check_markdown(md, **kwargs)
    check_json_text(text, **kwargs) / check_file(path, **kwargs)
    render_markdown(report) -> str

Issue codes: ``empty_blurb``, ``too_short``, ``too_long``,
``placeholder_blurb``, ``private_token``, ``air_gap``.
"""
import html as _html
import json
import re
from html.parser import HTMLParser
from pathlib import PurePosixPath

SCHEMA = "l3-portfolio/ft7-blurb-len-check/v1"
DEFAULT_MAX_WORDS = 40  # exclusive: a blurb must have < 40 words

_TAG_RE = re.compile(r"<[^>]+>")
_PLACEHOLDERS = {"lorem ipsum", "todo", "tbd", "placeholder", "your blurb here",
                 "write a blurb here", "summary here"}
_TOKEN_PATTERNS = (
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("phone", re.compile(r"(?<!\d)(?:\+?1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]\d{3}[-.\s]\d{4}(?!\d)")),
    ("ipv4", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
    ("tailnet", re.compile(r"\b[A-Za-z0-9-]+\.ts\.net\b", re.I)),
    ("local_domain", re.compile(r"\b[A-Za-z0-9-]+\.local\b", re.I)),
)
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn", re.I)
_BLURB_KEYS = ("blurb", "summary", "excerpt", "description", "card_summary")
_BLURB_CLASS_RE = re.compile(r"blurb|card-summary|card_summary|excerpt", re.I)


class BlurbError(ValueError):
    """Raised for malformed inputs or invalid limits."""


def _validate_limits(max_words, min_words):
    if not isinstance(max_words, int) or isinstance(max_words, bool) or max_words < 2:
        raise BlurbError(f"max_words must be an int >= 2, got {max_words!r}")
    if not isinstance(min_words, int) or isinstance(min_words, bool) or min_words < 0:
        raise BlurbError(f"min_words must be a non-negative int, got {min_words!r}")


def _plain_text(text):
    """Strip HTML tags and unescape entities; collapse whitespace."""
    return " ".join(_html.unescape(_TAG_RE.sub(" ", text)).split())


def count_words(text):
    """Count whitespace tokens carrying at least one alphanumeric character."""
    if not isinstance(text, str):
        raise BlurbError(f"text must be a string, got {text!r}")
    return sum(1 for tok in _plain_text(text).split() if any(c.isalnum() for c in tok))


def _issue(code, message):
    return {"code": code, "message": message, "severity": "error"}


def check_blurb(text, *, max_words=DEFAULT_MAX_WORDS, min_words=1):
    """Check one blurb; return ``{schema, ok, word_count, issues}``."""
    _validate_limits(max_words, min_words)
    if not isinstance(text, str):
        raise BlurbError(f"blurb must be a string, got {text!r}")
    plain = _plain_text(text)
    count = count_words(plain)
    issues = []
    if not plain:
        issues.append(_issue("empty_blurb", "blurb is empty"))
    else:
        if count < min_words:
            issues.append(_issue("too_short", f"blurb has {count} words, need >= {min_words}"))
        if count >= max_words:
            issues.append(_issue("too_long", f"blurb has {count} words, must be under {max_words}"))
        if plain.lower().rstrip(".!") in _PLACEHOLDERS:
            issues.append(_issue("placeholder_blurb", f"blurb looks like a placeholder: {plain!r}"))
        for kind, pattern in _TOKEN_PATTERNS:
            match = pattern.search(plain)
            if match:
                issues.append(_issue("private_token", f"{kind} token in blurb: {match.group(0)!r}"))
        if _AIRGAP_RE.search(plain):
            issues.append(_issue("air_gap", "blurb breaks the strict L3 air-gap"))
    return {"schema": SCHEMA, "ok": not issues, "word_count": count, "issues": issues}


def _blurb_text(item):
    """Extract blurb text from a string or a dict with a known blurb key."""
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        for key in _BLURB_KEYS:
            if isinstance(item.get(key), str):
                return item[key]
    raise BlurbError(f"blurb must be a string or dict with one of {_BLURB_KEYS}: {item!r}")


def check_blurbs(blurbs, **kwargs):
    """Check a list of blurbs (strings or dicts); return a batch report."""
    if isinstance(blurbs, dict):
        blurbs = next((blurbs[k] for k in ("blurbs", "items", "cards")
                       if isinstance(blurbs.get(k), list)), None)
    if not isinstance(blurbs, (list, tuple)):
        raise BlurbError("blurbs must be a list or a {blurbs|items|cards} wrapper")
    results = [check_blurb(_blurb_text(item), **kwargs) for item in blurbs]
    return {"schema": SCHEMA, "checked": len(results),
            "ok": all(r["ok"] for r in results), "blurbs": results,
            "issues": [{"index": i, **issue} for i, r in enumerate(results)
                       for issue in r["issues"]]}


def truncate_blurb(text, *, max_words=DEFAULT_MAX_WORDS):
    """Cut *text* to at most ``max_words - 1`` words, appending an ellipsis.

    Text already under the limit is returned unchanged (HTML-stripped).
    """
    _validate_limits(max_words, 0)
    if not isinstance(text, str):
        raise BlurbError(f"text must be a string, got {text!r}")
    plain = _plain_text(text)
    tokens = plain.split()
    if len(tokens) < max_words:
        return plain
    return " ".join(tokens[:max_words - 1]) + " …"


class _BlurbParser(HTMLParser):
    """Collect text of elements marked as blurbs (class or data-blurb)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blurbs = []
        self._depth = 0
        self._buf = []

    def handle_starttag(self, tag, attrs):
        if self._depth:
            self._depth += 1
            return
        attr = dict(attrs)
        if "data-blurb" in attr or _BLURB_CLASS_RE.search(attr.get("class", "")):
            self._depth = 1
            self._buf = []

    def handle_data(self, data):
        if self._depth:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if self._depth:
            self._depth -= 1
            if not self._depth:
                text = " ".join("".join(self._buf).split())
                if text:
                    self.blurbs.append(text)


def extract_blurbs(html_text):
    """Extract blurb texts from HTML (``data-blurb`` or blurb-ish classes)."""
    if not isinstance(html_text, str):
        raise BlurbError(f"html must be a string, got {html_text!r}")
    parser = _BlurbParser()
    parser.feed(html_text)
    return parser.blurbs


def check_html(html_text, **kwargs):
    """Lint every blurb element in an HTML document."""
    return check_blurbs(extract_blurbs(html_text), **kwargs)


def _markdown_blurbs(markdown):
    """First paragraph block after each ``##`` heading is a card blurb."""
    blurbs, current = [], None
    for line in markdown.splitlines():
        if re.match(r"^##\s+", line):
            if current:
                blurbs.append(current)
            current = None
            continue
        if current is None and line.strip() and not line.startswith(("#", "!", "- ", "* ", "```")):
            current = line.strip()
        elif current is not None and line.strip() and not line.startswith("#"):
            current += " " + line.strip()
        elif current is not None and not line.strip():
            blurbs.append(current)
            current = None
    if current:
        blurbs.append(current)
    return blurbs


def check_markdown(markdown, **kwargs):
    """Lint the first paragraph (blurb) of every ``##`` card in markdown."""
    if not isinstance(markdown, str):
        raise BlurbError(f"markdown must be a string, got {markdown!r}")
    return check_blurbs(_markdown_blurbs(markdown), **kwargs)


def check_json_text(text, **kwargs):
    """Lint blurb fields in a JSON document (list, wrapper, or single dict)."""
    if not isinstance(text, str):
        raise BlurbError(f"text must be a string, got {text!r}")
    try:
        parsed = json.loads(text)
    except ValueError as exc:
        raise BlurbError(f"invalid JSON: {exc}") from exc
    if isinstance(parsed, dict) and not any(k in parsed for k in _BLURB_KEYS) \
            and not any(isinstance(parsed.get(k), list) for k in ("blurbs", "items", "cards")):
        raise BlurbError("JSON object has no blurb field")
    return check_blurbs(parsed, **kwargs)


def check_file(path, **kwargs):
    """Read a .html/.htm/.md/.markdown/.json file and lint its blurbs."""
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
    except OSError as exc:
        raise BlurbError(f"cannot read {path!r}: {exc}") from exc
    suffix = PurePosixPath(str(path)).suffix.lower()
    if suffix in (".html", ".htm"):
        report = check_html(text, **kwargs)
    elif suffix in (".md", ".markdown"):
        report = check_markdown(text, **kwargs)
    elif suffix == ".json":
        report = check_json_text(text, **kwargs)
    else:
        raise BlurbError(f"unsupported blurb file extension: {suffix!r}")
    report["path"] = str(path)
    return report


def render_markdown(report):
    """Render a check_* report as Markdown."""
    lines = [f"# Blurb Length Audit ({report['schema']})", "",
             f"- blurbs checked: {report['checked']}  ok: "
             f"{sum(1 for b in report['blurbs'] if b['ok'])}  "
             f"bad: {sum(1 for b in report['blurbs'] if not b['ok'])}", ""]
    for index, blurb in enumerate(report["blurbs"]):
        status = "OK" if blurb["ok"] else f"BAD ({', '.join(i['code'] for i in blurb['issues'])})"
        lines.append(f"- [{index}] {status} — {blurb['word_count']} words")
    return "\n".join(lines) + "\n"
