#!/usr/bin/env python3
"""build_atom_reader_html.py — Atom feed XML -> printable HTML reader preview.

The lane's XML CONSUMER (w294 check_xml_feeds.py validated feeds; w317
build_atom_entries.py emitted them). A synthetic Atom feed (XML, atom
namespace) -> a readable, printable single-file HTML reader preview:
feed header (title/subtitle/id/updated/author/link), one card per entry in
DOCUMENT order, and an emitted-findings section when laws are violated.
Pure stdlib (xml.etree.ElementTree), ZERO external CDN.

FOURTEEN laws (pinned by tools/test_build_atom_reader_html.py):
1.  XML_PARSE law — input MUST parse as XML and its root MUST be
    ``{http://www.w3.org/2005/Atom}feed``; otherwise STRUCTURAL rc 2 with
    findings ``xml_unparseable`` / ``no_atom_feed_root``.
2.  FEED_HEADER law — feed title non-blank str <=200; feed id non-blank
    <=300. Violations are recorded, the preview still renders (rc 1).
3.  FEED_UPDATED law — feed ``updated`` present and ISO 8601 date-time
    (trailing Z accepted). Violation recorded otherwise.
4.  FEED_OPTIONALS law — subtitle optional <=300; author/name optional
    <=120; feed link href (first one) optional, must be http(s)+netloc and
    <=300. Missing optionals omit their row (no violation).
5.  ENTRY_COUNT law — 0..50 entries; more -> ``too_many_entries`` (rc 1).
6.  ENTRY_REQUIRED law — every entry needs title (non-blank <=200), id
    (non-blank <=300), updated (ISO date-time), a link href (http(s)+netloc)
    and a body: summary (<=400) OR content (<=2000). Each failure is a
    recorded finding ``entry[i].*``.
7.  ENTRY_UNIQUE law — duplicate entry ids -> ``entry[i].entry_id_duplicate``.
8.  ESCAPE law — ``html.escape(quote=True)`` on every text node and
    attribute value; raw markup inside feed text can never break the page.
9.  ZERO-CDN law — no ``<script``, ``<link``, ``<img``, ``@import``, ``url(``
    in the rendered output (pinned over BOTH rc-0 and rc-2 states). Feed
    links render as text anchors; the card never fetches a remote asset.
10. ORDER law — feed header renders title/subtitle/id/updated/author/link;
    entries render in DOCUMENT order; each entry renders
    title -> author/updated meta -> link -> summary -> content.
11. PRINT law — @page A4 18mm/16mm margins + @media print break rules +
    semantic skeleton (DOCTYPE / lang / charset / header / section /
    article / dl / time).
12. RC law — 0 clean; 1 violations recorded (document still renders, the
    findings section lists them); 2 structural errors (rc-2 states render a
    minimal structural-error document).
13. DETERMINISM law — identical feed bytes -> identical output sha256; the
    tool NEVER reads the clock (every stamp is feed-supplied).
14. CLI law — positional feed path; ``--out`` writes the document with
    stdout byte-parity (parents created); ``--format html|json|both``;
    ``--report`` prints stderr JSON {schema, rc, violations, entries, out}.

Importable: ``compute(text)``, ``render(state)``, ``json_payload(state)``,
``main(argv)``.
"""

from __future__ import annotations

import argparse
import datetime
import html
import json
import os
import sys
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/atom-reader-html/v1"
ATOM_NS = "{http://www.w3.org/2005/Atom}"

MAX_TITLE = 200
MAX_ID = 300
MAX_SUBTITLE = 300
MAX_AUTHOR = 120
MAX_LINK = 300
MAX_SUMMARY = 400
MAX_CONTENT = 2000
MAX_ENTRIES = 50

_ENTRY_VIOLATION_KEYS = (
    "title_violation",
    "id_violation",
    "updated_violation",
    "author_violation",
    "link_violation",
    "summary_violation",
    "content_violation",
    "body_violation",
)


def is_iso_dt(value) -> bool:
    """True when value is a non-blank str parseable as an ISO 8601 date-time."""
    if not isinstance(value, str):
        return False
    v = value.strip()
    if not v:
        return False
    if v[-1] in ("Z", "z"):
        v = v[:-1] + "+00:00"
    try:
        datetime.datetime.fromisoformat(v)
    except ValueError:
        return False
    return True


def is_url(value) -> bool:
    """True when value is a non-blank str with http(s) scheme and a netloc."""
    if not isinstance(value, str) or not value:
        return False
    try:
        parsed = urlparse(value)
    except ValueError:
        return False
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def _find_text(parent, name: str) -> str:
    child = parent.find(ATOM_NS + name)
    if child is None or child.text is None:
        return ""
    return child.text


def _first_link_href(parent) -> str:
    for link in parent.findall(ATOM_NS + "link"):
        href = link.get("href") or ""
        if href:
            return href
    return ""


def compute(text: str) -> dict:
    """Validate an Atom feed document; return the state dict (laws 1-7)."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return {
            "schema": SCHEMA,
            "rc": 2,
            "violations": ["xml_unparseable"],
            "feed": None,
            "entries": [],
        }
    if root.tag != ATOM_NS + "feed":
        return {
            "schema": SCHEMA,
            "rc": 2,
            "violations": ["no_atom_feed_root"],
            "feed": None,
            "entries": [],
        }

    violations: list[str] = []

    feed: dict = {}
    title = _find_text(root, "title").strip()
    if not title:
        violations.append("feed_title_missing")
    elif len(title) > MAX_TITLE:
        violations.append("feed_title_too_long")
    feed["title"] = title

    fid = _find_text(root, "id").strip()
    if not fid:
        violations.append("feed_id_missing")
    elif len(fid) > MAX_ID:
        violations.append("feed_id_too_long")
    feed["id"] = fid

    fupd = _find_text(root, "updated").strip()
    if not fupd:
        violations.append("feed_updated_missing")
    elif not is_iso_dt(fupd):
        violations.append("feed_updated_not_iso")
    feed["updated"] = fupd

    subtitle = _find_text(root, "subtitle").strip()
    if len(subtitle) > MAX_SUBTITLE:
        violations.append("feed_subtitle_too_long")
    feed["subtitle"] = subtitle

    author_el = root.find(ATOM_NS + "author")
    author = ""
    if author_el is not None:
        author = _find_text(author_el, "name").strip()
    if len(author) > MAX_AUTHOR:
        violations.append("feed_author_too_long")
    feed["author"] = author

    flink = _first_link_href(root)
    if len(flink) > MAX_LINK:
        violations.append("feed_link_too_long")
    elif flink and not is_url(flink):
        violations.append("feed_link_bad")
    feed["link"] = flink

    entries: list[dict] = []
    seen_ids: set[str] = set()
    entry_els = root.findall(ATOM_NS + "entry")
    if len(entry_els) > MAX_ENTRIES:
        violations.append("too_many_entries")
    for index, el in enumerate(entry_els):
        entry: dict = {"index": index}

        etitle = _find_text(el, "title").strip()
        if not etitle:
            entry["title_violation"] = "entry_title_missing"
        elif len(etitle) > MAX_TITLE:
            entry["title_violation"] = "entry_title_too_long"
        entry["title"] = etitle

        eid = _find_text(el, "id").strip()
        if not eid:
            entry["id_violation"] = "entry_id_missing"
        elif len(eid) > MAX_ID:
            entry["id_violation"] = "entry_id_too_long"
        elif eid in seen_ids:
            entry["id_violation"] = "entry_id_duplicate"
        else:
            seen_ids.add(eid)
        entry["id"] = eid

        eupd = _find_text(el, "updated").strip()
        if not eupd:
            entry["updated_violation"] = "entry_updated_missing"
        elif not is_iso_dt(eupd):
            entry["updated_violation"] = "entry_updated_not_iso"
        entry["updated"] = eupd

        eauthor_el = el.find(ATOM_NS + "author")
        eauthor = ""
        if eauthor_el is not None:
            eauthor = _find_text(eauthor_el, "name").strip()
        if len(eauthor) > MAX_AUTHOR:
            entry["author_violation"] = "entry_author_too_long"
        entry["author"] = eauthor

        elink = _first_link_href(el)
        if not elink:
            entry["link_violation"] = "entry_link_missing"
        elif not is_url(elink):
            entry["link_violation"] = "entry_link_bad"
        entry["link"] = elink

        esummary = _find_text(el, "summary").strip()
        if len(esummary) > MAX_SUMMARY:
            entry["summary_violation"] = "entry_summary_too_long"
        entry["summary"] = esummary

        econtent = _find_text(el, "content").strip()
        if len(econtent) > MAX_CONTENT:
            entry["content_violation"] = "entry_content_too_long"
        entry["content"] = econtent

        if not esummary and not econtent:
            entry["body_violation"] = "entry_body_missing"

        for key in _ENTRY_VIOLATION_KEYS:
            if entry.get(key):
                violations.append("entry[%d].%s" % (index, entry[key]))
        entries.append(entry)

    rc = 0 if not violations else 1
    return {
        "schema": SCHEMA,
        "rc": rc,
        "violations": violations,
        "feed": feed,
        "entries": entries,
    }


PRINT_CSS = """\
:root { color-scheme: light; }
* { box-sizing: border-box; }
body {
  margin: 0;
  padding: 8mm;
  font-family: ui-serif, Georgia, "Times New Roman", serif;
  background: #f3f4f6;
  color: #111827;
}
.atom-reader { max-width: 720px; margin: 0 auto; }
.feed-head {
  background: #ffffff; border: 1px solid #d1d5db; border-radius: 8px;
  padding: 14px 16px; margin-bottom: 14px;
}
.feed-title { margin: 0 0 4px; font-size: 24px; line-height: 1.25; }
.feed-subtitle { margin: 0 0 10px; font-size: 14px; color: #4b5563; }
.feed-meta { margin: 0; font-size: 12px; color: #374151; }
.feed-meta div { margin-bottom: 3px; }
.feed-meta dt {
  display: inline; font-weight: 600; text-transform: uppercase;
  letter-spacing: 0.4px; font-size: 10px; color: #6b7280; margin-right: 6px;
}
.feed-meta dd { display: inline; margin: 0; overflow-wrap: anywhere; }
.entries h2 { font-size: 16px; margin: 0 0 8px; }
.entry {
  background: #ffffff; border: 1px solid #d1d5db; border-radius: 8px;
  padding: 12px 14px; margin-bottom: 10px;
}
.entry-title { margin: 0 0 4px; font-size: 17px; line-height: 1.3; }
.entry-meta { margin: 0 0 6px; font-size: 11px; color: #6b7280; }
.entry-link { margin: 0 0 6px; font-size: 11px; overflow-wrap: anywhere; }
.entry-summary { margin: 0 0 6px; font-size: 13px; line-height: 1.5; }
.entry-content {
  margin: 0; font-size: 13px; line-height: 1.55; color: #1f2937;
  border-left: 3px solid #e5e7eb; padding-left: 10px;
}
.entry a, .feed-meta a { color: #1d4ed8; }
.structural-error, .findings {
  background: #fffbeb; border: 1px solid #f59e0b; border-radius: 8px;
  padding: 12px 14px; margin-top: 14px;
}
.structural-error h1, .findings h2 { font-size: 14px; margin: 0 0 8px; }
.structural-error ul, .findings ul { margin: 0; padding-left: 18px; font-size: 12px; }
.structural-error li, .findings li { margin-bottom: 2px; }
@media print {
  body { background: #ffffff; padding: 0; }
  .atom-reader { max-width: none; }
  @page { size: A4; margin: 18mm 16mm; }
  .feed-head, .entry, .structural-error, .findings {
    border: 1px solid #9ca3af; break-inside: avoid;
  }
  .entry { break-after: auto; }
}
"""


def _esc(value: str) -> str:
    return html.escape(value, quote=True)


def _structural_document(state: dict) -> str:
    lines = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>Atom reader preview — structural error</title>",
        "<style>",
        PRINT_CSS,
        "</style>",
        "</head>",
        "<body>",
        '<main class="atom-reader">',
        '<section class="structural-error"><h1>Structural error (rc 2)</h1><ul>',
    ]
    for finding in state["violations"]:
        lines.append("<li>%s</li>" % _esc(finding))
    lines += ["</ul></section>", "</main>", "</body>", "</html>", ""]
    return "\n".join(lines)


def render(state: dict) -> str:
    """Render the state dict to the single-file HTML reader preview."""
    if state["rc"] == 2:
        return _structural_document(state)

    feed = state["feed"]
    entries = state["entries"]
    lines: list[str] = []
    lines.append("<!DOCTYPE html>")
    lines.append('<html lang="en">')
    lines.append("<head>")
    lines.append('<meta charset="utf-8">')
    lines.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    lines.append("<title>%s — Atom reader preview</title>" % _esc(feed["title"]))
    lines.append("<style>")
    lines.append(PRINT_CSS)
    lines.append("</style>")
    lines.append("</head>")
    lines.append("<body>")
    lines.append('<main class="atom-reader">')
    lines.append('<header class="feed-head">')
    lines.append('<h1 class="feed-title">%s</h1>' % _esc(feed["title"]))
    if feed["subtitle"]:
        lines.append('<p class="feed-subtitle">%s</p>' % _esc(feed["subtitle"]))
    lines.append('<dl class="feed-meta">')
    lines.append("<div><dt>id</dt><dd>%s</dd></div>" % _esc(feed["id"]))
    lines.append(
        '<div><dt>updated</dt><dd><time datetime="%s">%s</time></dd></div>'
        % (_esc(feed["updated"]), _esc(feed["updated"]))
    )
    if feed["author"]:
        lines.append("<div><dt>author</dt><dd>%s</dd></div>" % _esc(feed["author"]))
    if feed["link"]:
        lines.append(
            '<div><dt>link</dt><dd><a href="%s">%s</a></dd></div>'
            % (_esc(feed["link"]), _esc(feed["link"]))
        )
    lines.append("</dl>")
    lines.append("</header>")
    lines.append('<section class="entries" aria-label="Feed entries">')
    lines.append("<h2>Entries (%d)</h2>" % len(entries))
    for entry in entries:
        lines.append('<article class="entry">')
        lines.append('<h3 class="entry-title">%s</h3>' % _esc(entry["title"]))
        bits: list[str] = []
        if entry["author"]:
            bits.append(_esc(entry["author"]))
        bits.append(
            '<time datetime="%s">%s</time>'
            % (_esc(entry["updated"]), _esc(entry["updated"]))
        )
        lines.append('<p class="entry-meta">%s</p>' % " · ".join(bits))
        if entry["link"]:
            lines.append(
                '<p class="entry-link"><a href="%s">%s</a></p>'
                % (_esc(entry["link"]), _esc(entry["link"]))
            )
        if entry["summary"]:
            lines.append('<p class="entry-summary">%s</p>' % _esc(entry["summary"]))
        if entry["content"]:
            lines.append('<div class="entry-content">%s</div>' % _esc(entry["content"]))
        lines.append("</article>")
    lines.append("</section>")
    if state["violations"]:
        lines.append('<section class="findings"><h2>Findings</h2><ul>')
        for finding in state["violations"]:
            lines.append("<li>%s</li>" % _esc(finding))
        lines.append("</ul></section>")
    lines.append("</main>")
    lines.append("</body>")
    lines.append("</html>")
    lines.append("")
    return "\n".join(lines)


def json_payload(state: dict) -> str:
    """The --format json payload: schema, rc, feed, entries, violations."""
    entries = []
    for entry in state["entries"]:
        entries.append(
            {
                "index": entry["index"],
                "title": entry["title"],
                "id": entry["id"],
                "author": entry.get("author", ""),
                "updated": entry["updated"],
                "link": entry["link"],
                "summary": entry["summary"],
                "content": entry["content"],
            }
        )
    return json.dumps(
        {
            "schema": state["schema"],
            "rc": state["rc"],
            "feed": state["feed"],
            "entries": entries,
            "violations": state["violations"],
        },
        indent=2,
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="build_atom_reader_html.py",
        description="Render an Atom feed (XML) into a printable HTML reader "
        "preview. Zero external CDN; deterministic (no clock).",
    )
    parser.add_argument("feed", help="path to the Atom feed XML file")
    parser.add_argument(
        "--out",
        help="write the document here (stdout byte-parity; parents created)",
    )
    parser.add_argument(
        "--format",
        choices=("html", "json", "both"),
        default="html",
        help="stdout payload format (default html)",
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="print a stderr JSON {schema, rc, violations, entries, out}",
    )
    args = parser.parse_args(argv)

    try:
        with open(args.feed, encoding="utf-8") as handle:
            text = handle.read()
    except OSError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2

    state = compute(text)
    html_text = render(state)
    if args.format == "html":
        out = html_text
    elif args.format == "json":
        out = json_payload(state) + "\n"
    else:
        out = html_text + "\n" + json_payload(state) + "\n"
    sys.stdout.write(out)

    if args.out:
        parent = os.path.dirname(os.path.abspath(args.out))
        os.makedirs(parent, exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(out)

    if args.report:
        report = {
            "schema": SCHEMA,
            "rc": state["rc"],
            "violations": state["violations"],
            "entries": len(state["entries"]),
            "out": args.out,
        }
        print(json.dumps(report, sort_keys=True), file=sys.stderr)

    return state["rc"]


if __name__ == "__main__":
    sys.exit(main())
