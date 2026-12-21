#!/usr/bin/python3
"""check_feed_items.py — feed XML -> Markdown diagnostic report + HTML preview.

Pure-stdlib validator for the two feed dialects this portfolio actually ships
and may ship:

* **RSS 2.0** — root ``<rss>``, items ``<item>``, ``<guid>``, ``<description>``,
  ``<pubDate>`` in **RFC 822** date-time form
  (``Mon, 23 Nov 2026 09:00:00 +0000``; day-name optional, four-digit year
  required, zone required) — https://www.rssboard.org/rss-specification
* **Atom 1.0** — root ``<feed>``, items ``<entry>``, ``<id>``,
  ``<summary>``/``<content>``, ``<updated>``/``<published>`` in **RFC 3339**
  date-time form — RFC 4287 §4.2/§4.3

Each item is checked for the three defects a feed reader actually chokes on:
a **missing summary**, a **duplicate guid**, and a **date that does not parse
in the dialect's own format**. Output is a Markdown report plus a
self-contained dark-theme HTML preview of every item with its findings
badged inline.

Laws
----
- **Parser law.** ``xml.etree.ElementTree`` for structure, never regex over
  the markup for values. A raw lexical scan supplies *line numbers only*
  (``_item_line``); ET supplies every value. Two sources, one job each.
- **Namespace law.** Element comparison uses the LOCAL name
  (``_lname`` strips ``{uri}`` and ``prefix:``), so Atom's
  ``{http://www.w3.org/2005/Atom}entry`` and bare RSS ``item`` are handled by
  one code path. ``content:encoded`` resolves to local name ``encoded``.
- **Format law.** The root element's local name decides the dialect:
  ``feed`` -> atom, ``rss`` -> rss, anything else -> ``root_unrecognized``
  (violation) and items are still scanned using the RSS shape, because a
  mistyped root should not hide the item defects underneath it.
- **Item-shape law.** Atom items are ``entry``, RSS items are ``item``.
  ``no_items`` is a violation, not an empty report (w315
  structural-vs-empty law): a feed with zero items is a broken feed.
- **Required-field law.** ``title``, ``guid`` and the dialect's required date
  must be present AND non-blank. Present-but-blank counts as missing — one
  law for both, no "empty but legal" special case.
- **Summary law.** Resolved as the first of the dialect's summary candidates
  whose text is non-blank: atom ``(summary, content)``, rss
  ``(description, encoded)``. Absent-or-blank -> ``summary_missing``
  (violation). Text is ``itertext()`` joined and stripped, so inline markup
  is STRIPPED, never rendered — a rich or hostile summary cannot break the
  card layout in either surface. Markup presence -> ``summary_has_markup``
  (warning).
- **Guid law.** Atom ``<id>`` / RSS ``<guid>``, first non-blank occurrence.
  Absent-or-blank -> ``guid_missing``. Duplicates are compared on the
  stripped text WITHIN one file (ET already entity-decodes, so ``a&amp;b``
  and ``a&b`` collide); the violation is recorded at the SECOND and later
  occurrences, the first occurrence is clean.
- **Date law.** RSS -> ``pubdate_missing`` / ``pubdate_invalid``; the value
  must parse via ``email.utils.parsedate_to_datetime`` AND carry a time zone
  (a naive result is ``pubdate_invalid``: "RFC 822 date-time without a time
  zone"). A two-digit year (``Mon, 23 Nov 26 ...``) is ACCEPTED: the RSS 2.0
  prose prefers four digits, but ``parsedate_to_datetime`` applies the RFC
  2822 windowing rule and every reader follows it, so the tool follows the
  readers rather than the prose. Atom -> ``updated_missing`` /
  ``updated_invalid`` (required) and ``published_invalid`` (optional, only
  when present and non-blank). Atom dates must match the RFC 3339 date-time
  form AND survive calendar construction, so ``2026-13-45T00:00:00Z`` is
  rejected even though a regex alone would pass it.
- **Link law.** Atom ``<link href>`` (first link element carrying a non-blank
  ``href``); RSS ``<link>`` text. Absent -> ``link_missing`` (warning) —
  the item still validates, but its preview card has no clickable target.
- **Truncation law.** ``--summary-chars N`` (default 240) caps the summary
  shown in BOTH surfaces; when it bites, ``summary_truncated`` is recorded as
  a warning so a reviewer knows the preview is partial. Applied before
  rendering, never after, so MD and HTML agree byte-for-byte.
- **Severity law.** ``VIOLATION_KINDS`` gate rc; ``WARNING_KINDS`` never do
  and get their own table (w318 law).
- **Determinism law.** Findings sort by ``(file, line, item, kind, detail)``;
  file-level findings carry ``item == 0`` and ``line == 0`` so they sort
  first. Items sort by ``(file, index)``. Same input -> same bytes.
- **rc laws.** 0 clean; 2 violations found or zero items in any feed; 1 a
  positional path is missing or unreadable.
- **SHA law.** ``md_sha256``/``html_sha256`` live in the ``--json`` payload
  only; the rendered surfaces never echo them, so neither is self-referential.

CLI
---
    check_feed_items.py [--root DIR] [--summary-chars N] [--json]
                        [--out FEED.md] [--html FEED.html] FEED.xml ...

    --root DIR          resolve positional feed paths against DIR (default .)
                        and record them root-relative, so reports carry no
                        absolute or LAN paths.
    --json              print {schema, root, summary_chars, files, n_items,
                        violations, warnings, by_kind, items, md_sha256,
                        html_sha256} to stdout (schema
                        ``l3-portfolio/feed-items-report/v1``).
    --out PATH          write the Markdown report to PATH (else stdout).
    --html PATH         write the HTML preview to PATH.

Exit: 0 clean / 2 violations / 1 usage-IO.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/feed-items-report/v1"
TOOL = "tools/check_feed_items.py"

FORMAT_ATOM = "atom"
FORMAT_RSS = "rss"
FORMAT_UNKNOWN = "unknown"

VIOLATION_KINDS = frozenset({
    "parse_error",
    "root_unrecognized",
    "no_items",
    "title_missing",
    "summary_missing",
    "guid_missing",
    "duplicate_guid",
    "pubdate_missing",
    "pubdate_invalid",
    "updated_missing",
    "updated_invalid",
    "published_invalid",
})
WARNING_KINDS = frozenset({
    "summary_has_markup",
    "summary_truncated",
    "link_missing",
})

#: Dialect -> item tag name (local).
ITEM_TAG = {FORMAT_ATOM: "entry", FORMAT_RSS: "item", FORMAT_UNKNOWN: "item"}
#: Dialect -> summary candidate local names, first non-blank wins.
SUMMARY_CANDIDATES = {
    FORMAT_ATOM: ("summary", "content"),
    FORMAT_RSS: ("description", "encoded"),
    FORMAT_UNKNOWN: ("description", "encoded", "summary", "content"),
}
#: Dialect -> (required date local name, optional date local name).
DATE_FIELDS = {
    FORMAT_ATOM: ("updated", "published"),
    FORMAT_RSS: ("pubdate", None),
    FORMAT_UNKNOWN: ("pubdate", None),
}

_TAG_OPEN_RE = re.compile(r"<([A-Za-z_][A-Za-z0-9_.:-]*)(?=[\s/>])")
_RFC3339_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}[Tt ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:[Zz]|[+-]\d{2}:\d{2})$"
)
_FRACTION_RE = re.compile(r"^(\d{4}-\d{2}-\d{2}[Tt ]\d{2}:\d{2}:\d{2})"
                          r"(?:\.(\d+))?(.*)$", re.DOTALL)

DEFAULT_SUMMARY_CHARS = 240


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------
def _lname(tag: str) -> str:
    """Local name of an ET tag: strip ``{uri}`` and ``prefix:``."""
    if "}" in tag:
        tag = tag.rsplit("}", 1)[1]
    return tag.rsplit(":", 1)[-1].lower()


def _text(elem: Optional[ET.Element]) -> str:
    """Joined, stripped text of an element including child tails."""
    if elem is None:
        return ""
    return "".join(elem.itertext()).strip()


def _has_markup(elem: Optional[ET.Element]) -> bool:
    return elem is not None and len(list(elem)) > 0


def _find_child(elem: ET.Element, names: Tuple[str, ...]) -> Tuple[Optional[str], Optional[ET.Element]]:
    """First DIRECT child whose local name is in ``names``.

    Direct children only (``for c in elem``), never descendants, so an Atom
    ``<source><title>`` cannot shadow the entry's own ``<title>``.
    """
    for child in elem:
        if _lname(child.tag) in names:
            return _lname(child.tag), child
    return None, None


def _item_spans(text: str, item_name: str) -> List[int]:
    """Offsets of every item OPENING tag in ``text``, in document order.

    ``<item`` followed by whitespace/``/``/``>``; closing ``</item>`` and
    lookalikes (``<itemfoo>``) do not match. Lexical only — a ``<item>``
    inside CDATA would be counted, a documented limitation.
    """
    pat = re.compile(r"<" + re.escape(item_name) + r"(?=[\s/>])", re.IGNORECASE)
    return [m.start() for m in pat.finditer(text)]


def _line_of(text: str, offset: int) -> int:
    """1-based line number of ``offset`` in ``text``."""
    return text.count("\n", 0, offset) + 1


def _valid_rfc822(value: str) -> Tuple[bool, Optional[str], str]:
    """(ok, iso, detail) for an RFC 822 date-time with a required zone."""
    try:
        dt = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return False, None, "not an RFC 822 date-time"
    if dt.tzinfo is None:
        return False, None, "RFC 822 date-time without a time zone"
    return True, dt.isoformat(), ""


def _valid_rfc3339(value: str) -> Tuple[bool, Optional[str], str]:
    """(ok, iso, detail) for an RFC 3339 date-time, calendar-validated."""
    v = value.strip()
    if not _RFC3339_RE.match(v):
        return False, None, "not an RFC 3339 date-time"
    m = _FRACTION_RE.match(v)
    if m is None:  # pragma: no cover - the two regexes agree by construction
        return False, None, "not an RFC 3339 date-time"
    head, frac, tail = m.group(1), m.group(2), m.group(3)
    # fromisoformat wants exactly T/Z-shaped input and <=6 fraction digits.
    norm = head.replace(" ", "T").replace("t", "T")
    if frac is not None:
        norm += "." + (frac[:6].ljust(6, "0"))
    norm += tail.replace("Z", "+00:00").replace("z", "+00:00")
    try:
        dt = datetime.datetime.fromisoformat(norm)
    except ValueError:
        return False, None, "calendar-invalid RFC 3339 date-time"
    return True, dt.isoformat(), ""


def _trunc(text: str, limit: int) -> Tuple[str, bool]:
    """Cap ``text`` at ``limit`` chars on a word boundary. Returns (text, cut)."""
    if limit <= 0 or len(text) <= limit:
        return text, False
    head = text[:limit]
    sp = head.rfind(" ")
    if sp > limit // 2:  # only break on a word boundary when it is not silly
        head = head[:sp]
    return head.rstrip() + " \u2026", True


def _md_cell(value: str) -> str:
    """Pipe-escape and single-line a value for a Markdown table cell."""
    return (
        str(value)
        .replace("\\", "\\\\")
        .replace("|", "\\|")
        .replace("\r", " ")
        .replace("\n", " ")
        .strip()
    )


# --------------------------------------------------------------------------
# parsing / auditing
# --------------------------------------------------------------------------
def _finding(file: str, item: int, line: int, kind: str, detail: str) -> Dict[str, object]:
    return {"file": file, "item": item, "line": line, "kind": kind, "detail": detail}


def _parse_feed(text: str, rel: str) -> Dict[str, object]:
    """Parse one feed document. Returns the file record + its findings/items."""
    rec: Dict[str, object] = {
        "file": rel,
        "format": FORMAT_UNKNOWN,
        "root_element": "",
        "title": "",
        "n_items": 0,
        "violations": 0,
        "warnings": 0,
    }
    findings: List[Dict[str, object]] = []
    items: List[Dict[str, object]] = []

    try:
        doc = ET.fromstring(text)
    except ET.ParseError as exc:
        pos = getattr(exc, "position", None) or (0, 0)
        findings.append(_finding(rel, 0, int(pos[0]), "parse_error", str(exc)))
        rec["findings"] = findings
        rec["items"] = items
        return rec

    root_name = _lname(doc.tag)
    rec["root_element"] = root_name
    if root_name == "feed":
        fmt = FORMAT_ATOM
    elif root_name == "rss":
        fmt = FORMAT_RSS
    else:
        fmt = FORMAT_UNKNOWN
        findings.append(_finding(rel, 0, 0, "root_unrecognized",
                                 f"root element is <{root_name}>, expected <feed> or <rss>"))
    rec["format"] = fmt

    # Feed title: the root's own <title>/<subtitle> (Atom), else <channel>'s
    # (RSS 2.0 nests every field under <channel>).
    _, title_el = _find_child(doc, ("title", "subtitle"))
    if title_el is None or not _text(title_el):
        _cn, channel_el = _find_child(doc, ("channel",))
        if channel_el is not None:
            _tn, title_el = _find_child(channel_el, ("title",))
    rec["title"] = _text(title_el)

    # Locate item elements structurally, then pair them with lexical spans so
    # every finding can carry a 1-based line number. DESCENDANT search, not
    # direct children: Atom puts <entry> directly under <feed> while RSS 2.0
    # nests <item> under <channel>. ElementTree.iter() yields document order.
    item_name = ITEM_TAG[fmt]
    elem_items = [e for e in doc.iter()
                  if e is not doc and _lname(e.tag) == item_name]
    spans = _item_spans(text, item_name)
    if len(elem_items) != len(spans):  # pragma: no cover - CDATA edge case
        spans = [0] * len(elem_items)
    rec["n_items"] = len(elem_items)

    if not elem_items:
        findings.append(_finding(rel, 0, 0, "no_items",
                                 f"<{root_name}> contains no <{ITEM_TAG[fmt]}> elements"))

    for index, item_el in enumerate(elem_items):
        n = index + 1  # 1-based item number; 0 means "file-level finding"
        line = _line_of(text, spans[index]) if index < len(spans) else 0
        _check_item(item_el, rel, n, line, fmt, findings, items)

    rec["findings"] = findings
    rec["items"] = items
    return rec


def _check_item(item_el: ET.Element, rel: str, n: int, line: int, fmt: str,
                findings: List[Dict[str, object]],
                items: List[Dict[str, object]]) -> None:
    """Validate one item, appending findings and the item preview record."""
    local: List[Dict[str, object]] = []

    def add(kind: str, detail: str) -> None:
        findings.append(_finding(rel, n, line, kind, detail))
        local.append(kind)

    # --- title (required) ---
    _, title_el = _find_child(item_el, ("title",))
    title = _text(title_el)
    if not title:
        add("title_missing", "item has no non-blank <title>")
        title = ""

    # --- summary (required; markup stripped) ---
    sname, summary_el = _find_child(item_el, SUMMARY_CANDIDATES[fmt])
    summary = _text(summary_el)
    markup = _has_markup(summary_el)
    if not summary:
        add("summary_missing",
            f"item has no non-blank summary element ({'/'.join(SUMMARY_CANDIDATES[fmt])})")
        summary = ""
    elif markup:
        add("summary_has_markup",
            f"<{sname}> carries inline markup; text kept, markup stripped in both surfaces")

    # --- guid (required, duplicate-checked within the file) ---
    gname, guid_el = _find_child(item_el, ("id", "guid"))
    guid = _text(guid_el)
    if not guid:
        add("guid_missing", f"item has no non-blank <{gname or 'id/guid'}>")
        guid = ""

    # --- date (dialect-specific) ---
    req_name, opt_name = DATE_FIELDS[fmt]
    date_iso = ""
    if fmt == FORMAT_RSS or fmt == FORMAT_UNKNOWN:
        _, el = _find_child(item_el, (req_name,))
        raw = _text(el)
        if not raw:
            add(f"{req_name}_missing", f"item has no non-blank <{req_name}> (RFC 822)")
        else:
            ok, iso, detail = _valid_rfc822(raw)
            if not ok:
                add(f"{req_name}_invalid", f"<{req_name}> {raw!r}: {detail}")
            else:
                date_iso = iso or ""
    else:  # atom
        _, el = _find_child(item_el, (req_name,))
        raw = _text(el)
        if not raw:
            add(f"{req_name}_missing", f"entry has no non-blank <{req_name}> (RFC 3339)")
        else:
            ok, iso, detail = _valid_rfc3339(raw)
            if not ok:
                add(f"{req_name}_invalid", f"<{req_name}> {raw!r}: {detail}")
            else:
                date_iso = iso or ""
        _, opt_el = _find_child(item_el, (opt_name,)) if opt_name else (None, None)
        opt_raw = _text(opt_el)
        if opt_raw:
            ok, _iso, detail = _valid_rfc3339(opt_raw)
            if not ok:
                add(f"{opt_name}_invalid", f"<{opt_name}> {opt_raw!r}: {detail}")

    # --- link (warning; the preview card needs a target) ---
    link = ""
    if fmt == FORMAT_ATOM:
        for child in item_el:
            if _lname(child.tag) == "link":
                href = (child.get("href") or "").strip()
                if href:
                    link = href
                    break
    else:
        _, el = _find_child(item_el, ("link",))
        link = _text(el)
    if not link:
        add("link_missing", "item has no link; its preview card has no clickable target")

    items.append({
        "file": rel,
        "index": n,
        "title": title,
        "link": link,
        "guid": guid,
        "date": date_iso,
        "summary": summary,
        "markup": markup,
        "kinds": local,
    })


def audit(paths: List[Path], root: Path, summary_chars: int) -> Dict[str, object]:
    """Audit every feed path. Returns the full report payload."""
    files: List[Dict[str, object]] = []
    all_findings: List[Dict[str, object]] = []
    all_items: List[Dict[str, object]] = []

    for path in paths:
        try:
            rel = str(path.resolve().relative_to(root.resolve()))
        except ValueError:
            rel = path.name
        text = path.read_text(encoding="utf-8")
        rec = _parse_feed(text, rel)
        file_findings: List[Dict[str, object]] = list(rec["findings"])  # type: ignore[arg-type]
        item_name = ITEM_TAG[str(rec["format"])]

        # duplicate guid law: within one file the SECOND+ occurrence of a
        # stripped guid value is the violation; the first occurrence is clean.
        seen: Dict[str, int] = {}
        for item in rec["items"]:  # type: ignore[union-attr]
            guid = str(item["guid"])  # type: ignore[index]
            if not guid:
                continue
            idx = int(item["index"])  # type: ignore[index]
            if guid in seen:
                file_findings.append(_finding(
                    rel, idx, _item_line(text, item_name, idx), "duplicate_guid",
                    f"guid {guid!r} already used by item {seen[guid]}"))
            else:
                seen[guid] = idx

        # truncation law: applied once here, recorded once per truncated item.
        for item in rec["items"]:  # type: ignore[union-attr]
            summary = str(item["summary"])  # type: ignore[index]
            cut_summary, cut = _trunc(summary, summary_chars)
            item["summary"] = cut_summary  # type: ignore[index]
            if cut:
                file_findings.append(_finding(
                    rel, int(item["index"]),  # type: ignore[index]
                    _item_line(text, item_name, int(item["index"])),  # type: ignore[arg-type]
                    "summary_truncated",
                    f"summary is {len(summary)} chars, over the {summary_chars}-char "
                    f"cap; truncated in both surfaces"))

        rec["violations"] = sum(  # type: ignore[index]
            1 for f in file_findings if f["kind"] in VIOLATION_KINDS)
        rec["warnings"] = sum(  # type: ignore[index]
            1 for f in file_findings if f["kind"] in WARNING_KINDS)
        all_findings.extend(file_findings)
        all_items.extend(rec["items"])  # type: ignore[union-attr]
        # file_findings IS the source for the global payload; leaving the lists
        # on the file record too would emit every finding twice in --json.
        # The per-file COUNTS stay; the lists go.
        rec.pop("findings", None)
        rec.pop("items", None)
        files.append(rec)

    all_findings.sort(key=lambda f: (str(f["file"]), int(f["line"]),
                                     int(f["item"]), str(f["kind"]), str(f["detail"])))
    all_items.sort(key=lambda i: (str(i["file"]), int(i["index"])))  # type: ignore[index]
    files.sort(key=lambda f: str(f["file"]))

    violations = [f for f in all_findings if f["kind"] in VIOLATION_KINDS]
    warnings = [f for f in all_findings if f["kind"] in WARNING_KINDS]
    by_kind: Dict[str, int] = {}
    for f in all_findings:
        by_kind[str(f["kind"])] = by_kind.get(str(f["kind"]), 0) + 1

    md = render_markdown(files, all_items, violations, warnings, by_kind, summary_chars)
    html_doc = render_html(files, all_items, violations, warnings, summary_chars)

    return {
        "schema": SCHEMA,
        "tool": TOOL,
        "root": str(root),
        "summary_chars": summary_chars,
        "files": files,
        "n_items": len(all_items),
        "n_findings": len(all_findings),
        "violations": violations,
        "warnings": warnings,
        "by_kind": dict(sorted(by_kind.items())),
        "items": all_items,
        "md_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
        "html_sha256": hashlib.sha256(html_doc.encode("utf-8")).hexdigest(),
        # The rendered surfaces ride along so the CLI writes exactly the bytes
        # that were hashed. main() pops both before printing the JSON payload.
        "md": md,
        "html": html_doc,
    }


def _item_line(text: str, item_name: str, n: int) -> int:
    """1-based line of the nth (1-based) item's opening tag, lexically."""
    spans = _item_spans(text, item_name)
    if 1 <= n <= len(spans):
        return _line_of(text, spans[n - 1])
    return 0  # pragma: no cover


# --------------------------------------------------------------------------
# Markdown rendering
# --------------------------------------------------------------------------
def render_markdown(files: List[Dict[str, object]], items: List[Dict[str, object]],
                    violations: List[Dict[str, object]], warnings: List[Dict[str, object]],
                    by_kind: Dict[str, int], summary_chars: int) -> str:
    out: List[str] = []
    out.append("# Feed validity report")
    out.append("")
    out.append(f"- **Tool:** `{TOOL}`")
    out.append(f"- **Feeds:** {len(files)}")
    out.append(f"- **Items:** {len(items)}")
    out.append(f"- **Violations:** {len(violations)}")
    out.append(f"- **Warnings:** {len(warnings)} (advisory; never gate the exit code)")
    out.append(f"- **Summary truncation:** {summary_chars} chars")
    out.append("")
    if not violations:
        out.append("> **No violations.** Every item carries a title, a unique guid, a "
                   "summary and a date that parses in its own dialect.")
        out.append("")
    else:
        kinds = ", ".join(f"{k}={v}" for k, v in sorted(by_kind.items())
                          if k in VIOLATION_KINDS)
        out.append(f"> **{len(violations)} violation(s).** {kinds or '(uncategorised)'}")
        out.append("")

    out.append("## Findings")
    out.append("")
    if not violations:
        out.append("_No violations._")
    else:
        out.append("| File | Item | Line | Kind | Severity | Detail |")
        out.append("| --- | ---: | ---: | --- | --- | --- |")
        for f in violations:
            out.append(f"| `{_md_cell(f['file'])}` | {f['item']} | {f['line']} "
                       f"| `{f['kind']}` | violation | {_md_cell(f['detail'])} |")
    out.append("")

    if warnings:
        out.append("## Warnings (advisory)")
        out.append("")
        out.append("| File | Item | Line | Kind | Detail |")
        out.append("| --- | ---: | ---: | --- | --- |")
        for f in warnings:
            out.append(f"| `{_md_cell(f['file'])}` | {f['item']} | {f['line']} "
                       f"| `{f['kind']}` | {_md_cell(f['detail'])} |")
        out.append("")

    out.append("## Feed inventory")
    out.append("")
    out.append("| File | Format | Root | Feed title | Items | Violations | Warnings |")
    out.append("| --- | --- | --- | --- | ---: | ---: | ---: |")
    for f in files:
        out.append(f"| `{_md_cell(f['file'])}` | {f['format']} | `<{f['root_element']}>` "
                   f"| {_md_cell(f['title']) or '_none_'} | {f['n_items']} "
                   f"| {f['violations']} | {f['warnings']} |")
    out.append("")

    out.append("## Item preview")
    out.append("")
    out.append("| File | # | Title | GUID / id | Date | Summary |")
    out.append("| --- | ---: | --- | --- | --- | --- |")
    for it in items:
        out.append(f"| `{_md_cell(it['file'])}` | {it['index']} "
                   f"| {_md_cell(it['title']) or '_untitled_'} "
                   f"| `{_md_cell(it['guid']) or '_none_'}` "
                   f"| {_md_cell(it['date']) or '_none_'} "
                   f"| {_md_cell(it['summary']) or '_none_'} |")
    out.append("")
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------------
# HTML preview rendering
# --------------------------------------------------------------------------
_CSS = """
:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;padding:2rem 1.25rem 3rem;background:#101418;color:#e6edf7;
font:15px/1.55 ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:64rem;margin:0 auto}
h1{font-size:1.5rem;margin:0 0 .35rem;letter-spacing:-.01em}
h2{font-size:1.05rem;margin:2rem 0 .6rem;color:#c2cbda;
text-transform:uppercase;letter-spacing:.06em;font-weight:600}
p.meta{margin:0;color:#94a3b8;font-size:.85rem}
table{width:100%;border-collapse:collapse;font-size:.85rem;margin:.4rem 0 0}
caption{text-align:left;color:#94a3b8;font-size:.8rem;padding-bottom:.35rem}
th,td{text-align:left;padding:.4rem .55rem;border-bottom:1px solid #1f2937;
vertical-align:top}
th{color:#94a3b8;font-weight:600;white-space:nowrap}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:.82em;
color:#93a4bc;overflow-wrap:anywhere}
.clean{color:#4ade80;margin:.4rem 0 0}
.badges{list-style:none;display:flex;flex-wrap:wrap;gap:.35rem;margin:.5rem 0 0;padding:0}
.badge{display:inline-block;padding:.1rem .45rem;border-radius:999px;
font-size:.72rem;font-weight:600;border:1px solid;white-space:nowrap}
.badge.v{color:#f87171;border-color:#7f3b3b;background:#241416}
.badge.w{color:#fbbf24;border-color:#7a5c1c;background:#241d10}
.badge.ok{color:#4ade80;border-color:#2f6b45;background:#12241a}
ul.cards{list-style:none;margin:0;padding:0;display:grid;gap:.75rem}
li.card{background:#161b22;border:1px solid #1f2937;border-radius:10px;padding:.85rem 1rem}
li.card.has-v{border-left:3px solid #f87171}
li.card.has-w{border-left:3px solid #fbbf24}
li.card.has-ok{border-left:3px solid #4ade80}
h3{margin:0;font-size:1rem;overflow-wrap:anywhere}
h3 a{color:#38bdf8;text-decoration:none}
h3 a:hover,h3 a:focus{text-decoration:underline}
dl{display:grid;grid-template-columns:max-content 1fr;gap:.15rem .7rem;
margin:.55rem 0 0;font-size:.82rem}
dt{color:#94a3b8}
dd{margin:0;color:#c2cbda;overflow-wrap:anywhere}
p.sum{margin:.55rem 0 0;color:#93a4bc;font-size:.85rem;overflow-wrap:anywhere}
footer{margin-top:2.5rem;padding-top:.8rem;border-top:1px solid #1f2937;
color:#64748b;font-size:.78rem}
"""


def _esc(value: object) -> str:
    return html.escape(str(value), quote=False)


def _esc_attr(value: object) -> str:
    return html.escape(str(value), quote=True)


def render_html(files: List[Dict[str, object]], items: List[Dict[str, object]],
                violations: List[Dict[str, object]], warnings: List[Dict[str, object]],
                summary_chars: int) -> str:
    o: List[str] = []
    a = o.append
    a("<!DOCTYPE html>")
    a('<html lang="en">')
    a("<head>")
    a('<meta charset="utf-8">')
    a('<meta name="viewport" content="width=device-width, initial-scale=1">')
    a("<title>Feed validity report</title>")
    a(f"<style>{_CSS}</style>")
    a("</head>")
    a("<body>")
    a("<main>")

    a("<header>")
    a("<h1>Feed validity report</h1>")
    a('<p class="meta">Generated by <code>' + _esc(TOOL) + "</code> &middot; "
      f"{len(files)} feed(s) &middot; {len(items)} item(s) &middot; "
      f"{len(violations)} violation(s) &middot; {len(warnings)} warning(s) &middot; "
      f"summaries truncated at {summary_chars} chars</p>")
    a("</header>")

    # --- summary table ---
    a('<section aria-labelledby="h-sum">')
    a('<h2 id="h-sum">Summary</h2>')
    a('<table><caption>Per-feed counts. Violations gate the exit code; '
      "warnings are advisory.</caption>")
    a("<thead><tr><th>File</th><th>Format</th><th>Root</th><th>Feed title</th>"
      '<th class="num">Items</th><th class="num">Violations</th>'
      '<th class="num">Warnings</th></tr></thead><tbody>')
    for f in files:
        a(f'<tr><td><code>{_esc(f["file"])}</code></td><td>{_esc(f["format"])}</td>'
          f'<td><code>&lt;{_esc(f["root_element"])}&gt;</code></td>'
          f'<td>{_esc(f["title"]) or "&mdash;"}</td>'
          f'<td class="num">{f["n_items"]}</td><td class="num">{f["violations"]}</td>'
          f'<td class="num">{f["warnings"]}</td></tr>')
    a("</tbody></table>")
    a("</section>")

    # --- findings ---
    a('<section aria-labelledby="h-find">')
    a('<h2 id="h-find">Findings</h2>')
    if not violations and not warnings:
        a('<p class="clean">No violations and no warnings.</p>')
    else:
        for label, rows, cls in (("Violations", violations, "v"),
                                 ("Warnings", warnings, "w")):
            if not rows:
                continue
            a(f'<h3>{_esc(label)} ({len(rows)})</h3>')
            a("<table><thead><tr><th>File</th>"
              '<th class="num">Item</th><th class="num">Line</th>'
              "<th>Kind</th><th>Detail</th></tr></thead><tbody>")
            for f in rows:
                a(f'<tr><td><code>{_esc(f["file"])}</code></td>'
                  f'<td class="num">{f["item"]}</td><td class="num">{f["line"]}</td>'
                  f'<td><span class="badge {_esc_attr(cls)}">{_esc(f["kind"])}</span></td>'
                  f'<td>{_esc(f["detail"])}</td></tr>')
            a("</tbody></table>")
    a("</section>")

    # --- item preview cards ---
    a('<section aria-labelledby="h-items">')
    a('<h2 id="h-items">Item preview</h2>')
    a('<p class="meta">One card per feed item. Summaries are text-only: inline '
      "markup is stripped, never rendered.</p>")
    a('<ul class="cards">')
    per_file: Dict[str, List[Dict[str, object]]] = {}
    for f in violations + warnings:
        per_file.setdefault(str(f["file"]), []).append(f)
    for it in items:
        rel = str(it["file"])
        idx = int(it["index"])  # type: ignore[arg-type]
        mine = [f for f in per_file.get(rel, []) if int(f["item"]) == idx]  # type: ignore[arg-type]
        nv = sum(1 for f in mine if f["kind"] in VIOLATION_KINDS)
        nw = len(mine) - nv
        cls = "has-v" if nv else ("has-w" if nw else "has-ok")
        hid = f"item-{_esc_attr(rel)}-{idx}"
        a(f'<li class="card {_esc_attr(cls)}">')
        a(f'<h3 id="{hid}">')
        if it["link"]:
            a(f'<a href="{_esc_attr(it["link"])}">{_esc(it["title"]) or "&lt;untitled&gt;"}</a>')
        else:
            a(_esc(it["title"]) or "&lt;untitled&gt;")
        a("</h3>")
        a('<ul class="badges">')
        if nv:
            a(f'<li><span class="badge v">{nv} violation(s)</span></li>')
        if nw:
            a(f'<li><span class="badge w">{nw} warning(s)</span></li>')
        if not nv and not nw:
            a('<li><span class="badge ok">clean</span></li>')
        for f in mine:
            c = "v" if f["kind"] in VIOLATION_KINDS else "w"
            a(f'<li><span class="badge {_esc_attr(c)}">{_esc(f["kind"])}</span></li>')
        a("</ul>")
        a("<dl>")
        a(f"<dt>GUID / id</dt><dd><code>{_esc(it['guid']) or '&mdash;'}</code></dd>")
        a(f"<dt>Date</dt><dd>{_esc(it['date']) or '&mdash;'}</dd>")
        a(f"<dt>Item</dt><dd>{_esc(rel)} #{idx}</dd>")
        a("</dl>")
        if it["summary"]:
            a(f'<p class="sum">{_esc(it["summary"])}</p>')
        else:
            a('<p class="sum">&mdash; no summary &mdash;</p>')
        a("</li>")
    a("</ul>")
    a("</section>")

    a("<footer>Generated by <code>" + _esc(TOOL) + "</code>. Deterministic: "
      "same input, same bytes.</footer>")
    a("</main>")
    a("</body>")
    a("</html>")
    return "\n".join(o) + "\n"


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL,
        description="Validate RSS 2.0 / Atom 1.0 feed items; emit a Markdown "
                    "report and an HTML preview.",
    )
    ap.add_argument("feeds", nargs="+", metavar="FEED.xml",
                    help="feed document(s) to validate")
    ap.add_argument("--root", type=Path, default=Path("."),
                    help="resolve feeds against this directory and record them "
                         "root-relative (default: .)")
    ap.add_argument("--summary-chars", type=int, default=DEFAULT_SUMMARY_CHARS,
                    metavar="N",
                    help=f"truncate summaries to N chars in both surfaces "
                         f"(default {DEFAULT_SUMMARY_CHARS}; 0 disables)")
    ap.add_argument("--json", action="store_true", help="print the JSON payload")
    ap.add_argument("--out", type=Path, default=None, metavar="PATH",
                    help="write the Markdown report to PATH (else stdout)")
    ap.add_argument("--html", type=Path, default=None, metavar="PATH",
                    help="write the HTML preview to PATH")
    args = ap.parse_args(argv)

    root: Path = args.root
    paths: List[Path] = []
    for raw in args.feeds:
        p = Path(raw)
        if not p.is_absolute():
            p = root / p
        if not p.is_file():
            print(f"not a readable file: {raw}", file=sys.stderr)
            return 1
        paths.append(p)

    if args.summary_chars < 0:
        print(f"--summary-chars must be >= 0: {args.summary_chars}", file=sys.stderr)
        return 1

    result = audit(paths, root, args.summary_chars)
    md = result.pop("md")  # type: ignore[union-attr]
    html_doc = result.pop("html")  # type: ignore[union-attr]

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(md, encoding="utf-8")
    if args.html is not None:
        args.html.parent.mkdir(parents=True, exist_ok=True)
        args.html.write_text(html_doc, encoding="utf-8")

    n_v = len(result["violations"])  # type: ignore[arg-type]
    n_w = len(result["warnings"])  # type: ignore[arg-type]

    if args.json:
        print(json.dumps(result, indent=1, sort_keys=True))
    elif args.out is None:
        sys.stdout.write(md)

    if not args.json:
        target = f" -> {args.out}" if args.out else ""
        html_t = f" -> {args.html}" if args.html else ""
        print(f"feeds={len(result['files'])} items={result['n_items']} "
              f"violations={n_v} warnings={n_w}{target}{html_t}", file=sys.stderr)

    return 2 if (n_v or not result["items"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
