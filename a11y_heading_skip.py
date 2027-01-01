"""Heading hierarchy skip checker — outlines never skip levels across pages.

Pure Python, stdlib only, offline, deterministic, no I/O side effects and
no CLI wrapper. Case-study hubs stitch several Markdown/HTML pages into
one reading order: a screen-reader user pressing ``H`` walks the
concatenated outline of EVERY page as a single document (W3C G142:
https://www.w3.org/WAI/WCAG22/Techniques/general/G142; H21/H22:
https://www.w3.org/WAI/WCAG22/Techniques/html/H21). A level skipped
downward (``H2 -> H4``) makes the intermediate heading vanish from that
walk — so the boundary between two pages is exactly as load-bearing as
any line inside one page.

Single-document checkers already exist here (``heading_outline_chk.py``,
``tools/check_heading_hierarchy.py``); neither models the CROSS-PAGE
transition where a hub's per-page outlines meet. This module is the
skip law itself, importable by builders, CI gates and the site sweep.

Laws this module guarantees (and the tests assert):
  * only DOWNWARD skips are findings: ``to - from > 1``; going back UP
    (``H4 -> H2``) is normal un-nesting and never flagged (axe-core
      heading-order);
  * the outline is the CONCATENATION of pages in order — state carries
    across boundaries, and those findings are marked ``cross_page``;
  * the first heading of the outline must sit at ``start_level``
    (default 1); a deeper start is a skip from the implicit root;
  * a page with no headings is a warning, not silence;
  * Markdown: ATX (1-6 ``#``, up to 3 leading spaces, optional closing
    hashes) and setext (``=`` -> h1 / ``-`` -> h2 under a real text
    line); YAML front matter, fenced code (``` or ~~~), indented code
    (>= 4 spaces) and list-item lines NEVER produce headings;
  * HTML: ``<h1>``-``<h6>`` text content; ``<script>``/``<style>``
    content is ignored; an empty heading falls back to its
    ``aria-label``;
  * levels outside 1-6 cannot parse as headings (``#######`` is literal
    text in CommonMark);
  * reports are deterministic: findings sorted by (page order, line,
    code), 1-based line numbers, and caller input is never mutated.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/a11y-heading-skip/v1"

HS_SKIP = "HS001_skip_down"
HS_START = "HS002_start_level"
HS_EMPTY_PAGE = "HS003_empty_page"

_ATX_RE = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*#*[ \t]*$")
_SETEXT_RE = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")
_FENCE_RE = re.compile(r"^ {0,3}(```+|~~~+)")
_LISTISH_RE = re.compile(r"^(?:[-*+]\s|\d+[.)]\s|>\s?)")
_TAG_RE = re.compile(r"^ {0,3}<h([1-6])[\s>]", re.IGNORECASE | re.MULTILINE)


class HeadingSkipError(ValueError):
    """Input is malformed: unknown page shape, format, or heading level."""


def _finding(code, *, page, line, level=None, from_level=None, to_level=None,
             text="", severity="error", message):
    return {"code": code, "severity": severity, "page": page, "line": line,
            "level": level, "from_level": from_level, "to_level": to_level,
            "text": text, "cross_page": False, "message": message}


def _heading(level, text, line, page):
    return {"level": level, "text": text, "line": line, "page": page}


def extract_markdown(text, *, page=None):
    """Return [{level, text, line, page}] for ATX + setext headings."""
    if not isinstance(text, str):
        raise HeadingSkipError(f"text: must be a str, got {type(text).__name__}")
    lines = text.splitlines()
    out = []
    fence_char = None
    in_front = False
    for idx, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        if fence_char is not None:
            if stripped.startswith(fence_char) and set(stripped) <= {stripped[0]}:
                fence_char = None
            continue
        fence_match = _FENCE_RE.match(raw)
        if fence_match:
            fence_char = fence_match.group(1)[0] * 3
            continue
        if idx == 1 and stripped in ("---", "..."):
            in_front = True
            continue
        if in_front:
            if stripped in ("---", "..."):
                in_front = False
            continue
        atx = _ATX_RE.match(raw)
        if atx:
            out.append(_heading(len(atx.group(1)),
                                (atx.group(2) or "").strip(), idx, page))
            continue
        setext = _SETEXT_RE.match(raw)
        if setext and idx > 1:
            prev = lines[idx - 2]
            prev_stripped = prev.strip()
            if (prev_stripped and not prev.startswith(("    ", "\t"))
                    and not _ATX_RE.match(prev)
                    and not _LISTISH_RE.match(prev_stripped)
                    and not _SETEXT_RE.match(prev)):
                out.append(_heading(1 if setext.group(1)[0] == "=" else 2,
                                    prev_stripped, idx - 1, page))
                continue
    return out


class _HeadingParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.headings = []
        self._open = None   # (level, chunks, line, attrs)
        self._ignore = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._ignore += 1
            return
        if self._ignore or self._open is not None:
            return
        match = re.fullmatch(r"h([1-6])", tag)
        if match:
            self._open = (int(match.group(1)), [], self.getpos()[0],
                          dict(attrs))

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._ignore = max(0, self._ignore - 1)
            return
        if (self._open is not None and tag == f"h{self._open[0]}"
                and self._ignore == 0):
            level, chunks, line, attrs = self._open
            text = "".join(chunks).strip()
            if not text:
                text = (attrs.get("aria-label") or "").strip()
            self.headings.append((level, text, line))
            self._open = None

    def handle_data(self, data):
        if self._open is not None and self._ignore == 0:
            self._open[1].append(data)


def extract_html(text, *, page=None):
    """Return [{level, text, line, page}] for ``<h1>``-``<h6>`` elements."""
    if not isinstance(text, str):
        raise HeadingSkipError(f"text: must be a str, got {type(text).__name__}")
    parser = _HeadingParser()
    parser.feed(text)
    parser.close()
    return [_heading(level, " ".join(text.split()), line, page)
            for level, text, line in parser.headings]


def detect_format(text):
    """'html' when a line opens with an h1-h6 tag, else 'markdown'."""
    if not isinstance(text, str):
        raise HeadingSkipError(f"text: must be a str, got {type(text).__name__}")
    return "html" if _TAG_RE.search(text) else "markdown"


def extract_headings(text, *, format="auto", page=None):
    """Parse one document into a heading outline (1-based line numbers)."""
    fmt = detect_format(text) if format == "auto" else format
    if fmt in ("md", "markdown"):
        return extract_markdown(text, page=page)
    if fmt == "html":
        return extract_html(text, page=page)
    raise HeadingSkipError(f"format: must be auto/markdown/html, got {fmt!r}")


def _norm_pages(pages):
    """Accept [(name, text), ...] or [{name, text, format?}, ...]."""
    if isinstance(pages, (str, bytes, dict)) or pages is None:
        raise HeadingSkipError(
            f"pages: must be a sequence of (name, text) pairs or dicts, "
            f"got {type(pages).__name__}")
    if not hasattr(pages, "__iter__"):
        raise HeadingSkipError(
            f"pages: must be an iterable of pairs/dicts, got "
            f"{type(pages).__name__}")
    entries = []
    for index, item in enumerate(pages):
        if isinstance(item, dict):
            if "text" not in item:
                raise HeadingSkipError(f"pages[{index}]: dict needs a 'text' key")
            name = item.get("name") or f"page{index + 1}"
            fmt = item.get("format", "auto")
            text = item["text"]
        elif isinstance(item, (tuple, list)) and len(item) == 2:
            name, text = item
            fmt = "auto"
        else:
            raise HeadingSkipError(
                f"pages[{index}]: must be a (name, text) pair or dict, "
                f"got {item!r}")
        if not isinstance(name, str) or not name.strip():
            raise HeadingSkipError(
                f"pages[{index}]: name must be a non-empty str, got {name!r}")
        entries.append((name, text, fmt))
    return entries


def check_outline(headings, *, start_level=1):
    """Run the skip law over one flat outline; return findings.

    ``headings`` is the concatenated outline in page order. A transition
    whose two headings sit on different pages is marked ``cross_page``.
    """
    findings = []
    previous = None
    if (isinstance(start_level, bool) or not isinstance(start_level, int)
            or not 1 <= start_level <= 6):
        raise HeadingSkipError(
            f"start_level: must be an int in 1..6, got {start_level!r}")
    for head in headings:
        level, text = head["level"], head["text"]
        if previous is None:
            if level != start_level:
                findings.append(_finding(
                    HS_START, page=head["page"], line=head["line"],
                    level=level, from_level=start_level, to_level=level,
                    text=text,
                    message=f"first heading is H{level} "
                            f"(expected H{start_level}): {text!r}"))
        elif level - previous["level"] > 1:
            skipped = ", ".join(f"H{n}"
                                for n in range(previous["level"] + 1, level))
            finding = _finding(
                HS_SKIP, page=head["page"], line=head["line"],
                level=level, from_level=previous["level"], to_level=level,
                text=text,
                message=f"H{previous['level']} -> H{level} skips {skipped}: "
                        f"{text!r}")
            finding["cross_page"] = (previous["page"] is not None
                                     and previous["page"] != head["page"])
            findings.append(finding)
        previous = head
    return findings


def _report(pages, headings, findings, empty_pages):
    for page in empty_pages:
        findings.append(_finding(
            HS_EMPTY_PAGE, page=page, line=None, severity="warning",
            message=f"page {page!r} contains no headings"))
    order = {name: index for index, name in enumerate(pages)}
    findings.sort(key=lambda f: (order.get(f["page"], len(pages)),
                                 f["line"] if f["line"] is not None
                                 else 10 ** 9,
                                 f["code"]))
    errors = [f for f in findings if f["severity"] == "error"]
    return {
        "schema": SCHEMA,
        "ok": not errors,
        "pages": list(pages),
        "headings": [_heading(h["level"], h["text"], h["line"], h["page"])
                     for h in headings],
        "findings": findings,
        "counts": {"pages": len(pages), "headings": len(headings),
                   "errors": len(errors),
                   "warnings": len(findings) - len(errors),
                   "cross_page": sum(1 for f in findings
                                     if f.get("cross_page"))},
    }


def check_page(text, *, name="page", format="auto", start_level=1):
    """Check one document's own outline; return the standard report."""
    headings = extract_headings(text, format=format, page=name)
    findings = check_outline(headings, start_level=start_level)
    return _report([name], headings, findings,
                   [name] if not headings else [])


def check_pages(pages, *, start_level=1):
    """Check an ORDERED set of pages as one stitched outline.

    Continuity carries across page boundaries: the last heading of
    page N is the "previous" of the first heading of page N+1, and a
    skip over that boundary is reported with ``cross_page: True``.
    """
    entries = _norm_pages(pages)
    names = [name for name, _, _ in entries]
    outline = []
    empty_pages = []
    for name, text, fmt in entries:
        headings = extract_headings(text, format=fmt, page=name)
        if not headings:
            empty_pages.append(name)
        outline.extend(headings)
    findings = check_outline(outline, start_level=start_level)
    return _report(names, outline, findings, empty_pages)


def format_findings(report):
    """One stable line per finding: ``page:line CODE [sev] message``."""
    lines = []
    for finding in report["findings"]:
        location = finding["page"] if finding["page"] is not None else "?"
        if finding["line"] is not None:
            location += f":{finding['line']}"
        marker = " (cross-page)" if finding.get("cross_page") else ""
        lines.append(f"{location} {finding['code']} "
                     f"[{finding['severity']}] {finding['message']}{marker}")
    return lines
