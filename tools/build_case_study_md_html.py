#!/usr/bin/env python3
"""build_case_study_md_html.py — case-study Markdown -> obsidian-dark HTML page.

The lane's MARKDOWN CONSUMER (w302 eval_card_md.py and siblings EMIT case-study
Markdown; this tool renders it). A synthetic-or-live case-study Markdown
document -> a styled, DOWNLOADABLE single-file HTML page in the house
obsidian-dark palette: semantic ``main`` skeleton, fenced code blocks,
pipe tables with alignment, nested lists, blockquotes, headings h1..h6,
links, images, inline emphasis/code, horizontal rules — ZERO external CDN,
ZERO JavaScript, print-ready. Pure stdlib (re/html/argparse/json/os/sys),
no dependencies.

Supported Markdown subset (everything else is escaped literal text):
ATX headings, paragraphs (blank-line separated, soft breaks joined with a
space), ``` / ~~~ fenced code blocks with optional language, pipe tables
(``| a | b |`` + ``|---|---|`` separator with ``:--``/``--:``/``:--:``
alignment, ``\\|`` escaped cells), unordered (-/+/*) and ordered (1.) lists
with two-space-indent nesting, blockquotes (``>``), horizontal rules
(``---``/``***``/``___``), inline ``**bold**``, ``*italic*``,
`` `code` ``, ``[text](url)`` and ``![alt](src)``.

FOURTEEN laws (pinned by tools/test_build_case_study_md_html.py):
1.  HEADINGS law — ``#``..``######`` -> h1..h6; trailing/leading spaces
    trimmed; the inline markup inside a heading is rendered.
2.  PARAGRAPH law — non-blank, non-special lines accumulate into ONE
    ``<p>`` per blank-line-separated run; soft breaks join with a single
    space.
3.  FENCE law — ``` / ~~~ blocks -> ``<pre><code>``; a language tag becomes
    ``class="language-X"``; an UNCLOSED fence records ``unclosed_code_fence``
    and still renders what it captured.
4.  TABLE law — a pipe row followed by a separator row -> ``<table>`` with
    ``<thead>``/``<tbody>``; separator alignment maps to text-align; rows
    with a cell count != the header's record ``table.cell_count_mismatch``;
    ``\\|`` inside a cell is a literal pipe, not a split.
5.  LIST law — contiguous marker lines -> ONE ``<ul>``/``<ol>``; a kind or
    depth switch closes and restarts; two-space indent nests one level
    INSIDE the previous ``<li>``; empty-marker text is allowed.
6.  QUOTE law — ``>`` lines -> ONE ``<blockquote>`` with one ``<p>`` per
    quoted line.
7.  HR law — a line of only ``-{3,}``/``*{3,}``/``_{3,}`` -> ``<hr>``
    (checked BEFORE list markers, so ``---`` is never an empty bullet).
8.  INLINE law — escape-first (``html.escape(quote=True)``), then code
    spans via placeholder stash (so ``*`` inside code never becomes em),
    then images, links, bold, italic; RAW HTML in the Markdown is escaped,
    never passed through.
9.  LINK_URL law — ``[text](url)``/``![alt](src)`` render an anchor/img only
    when the url is non-blank after strip; a blank url renders as literal
    text (no empty href).
10. TITLE law — ``<title>`` is the FIRST h1's text; with no h1 it falls back
    to the source basename and records ``no_h1``; a first heading that is
    not h1 records ``h1_not_first``.
11. ZERO-CDN law — no ``<script``, ``<link``, ``@import`` or ``url(`` in the
    rendered page; ``<img>`` is allowed (case-study figures), every img
    carries ``alt`` and ``loading="lazy"``.
12. RC law — 0 clean; 1 findings recorded (page still renders, a findings
    section lists them); 2 structural (unreadable file ->
    ``file_unreadable``, minimal error page).
13. DETERMINISM law — identical Markdown bytes -> identical page sha256;
    the tool NEVER reads the clock.
14. CLI law — positional md path; ``--out`` writes the page with stdout
    byte-parity (parents created); ``--format html|json|both``; ``--report``
    prints stderr JSON {schema, rc, title, counts, findings, out}.

Importable: ``compute(text, source)``, ``render(state)``, ``json_payload(state)``,
``main(argv)``.
"""

from __future__ import annotations

import argparse
import html as html_mod
import json
import os
import re
import sys

SCHEMA = "l3-portfolio/case-study-md-html/v1"

# --- house palette (pinned, obsidian-editorial family; shared with
# --- case_study_metric_bars_svg.py / impact_tile_html.py / explainer_sheet_html.py)
C_BG = "#070b13"
C_CARD = "#101828"
C_LINE = "rgba(148, 163, 184, 0.16)"
C_TEXT = "#e6edf7"
C_MUTED = "#93a4bc"
C_DIM = "#64748b"
C_OBSIDIAN = "#a882ff"
C_PASS = "#38bdf8"
C_WARN = "#fb7185"

STYLE = (
    ":root{--bg:%(bg)s;--card:%(card)s;--line:%(line)s;--text:%(text)s;"
    "--muted:%(muted)s;--dim:%(dim)s;--obsidian:%(obsidian)s;"
    "--pass:%(pass)s;--warn:%(warn)s;}"
    "*{box-sizing:border-box}"
    "body{margin:0;background:var(--bg);color:var(--text);"
    "font:16px/1.65 system-ui,-apple-system,'Segoe UI',sans-serif;}"
    "main{max-width:860px;margin:0 auto;padding:32px 24px 64px;}"
    "h1,h2,h3,h4,h5,h6{color:var(--obsidian);letter-spacing:0.02em;"
    "line-height:1.25;}"
    "h1{font-size:1.9rem;border-bottom:2px solid var(--line);"
    "padding-bottom:0.3em;}"
    "h2{font-size:1.45rem;margin-top:2em;}"
    "h3{font-size:1.2rem;margin-top:1.6em;}"
    "p{margin:0.8em 0;}"
    "a{color:var(--pass);}"
    "code{background:var(--card);border:1px solid var(--line);"
    "border-radius:4px;padding:0.1em 0.35em;"
    "font-family:ui-monospace,'Cascadia Code',Menlo,monospace;"
    "font-size:0.9em;}"
    "pre{background:var(--card);border:1px solid var(--line);"
    "border-radius:8px;padding:14px 16px;overflow-x:auto;}"
    "pre code{background:none;border:none;padding:0;}"
    "blockquote{margin:1em 0;padding:0.4em 1em;border-left:3px solid "
    "var(--obsidian);background:var(--card);border-radius:0 8px 8px 0;"
    "color:var(--muted);}"
    "blockquote p{margin:0.3em 0;}"
    "table{border-collapse:collapse;width:100%%;margin:1em 0;"
    "background:var(--card);border:1px solid var(--line);"
    "border-radius:8px;}"
    "th,td{border:1px solid var(--line);padding:7px 10px;text-align:left;}"
    "th{color:var(--obsidian);border-bottom:2px solid var(--line);}"
    "tbody tr:nth-child(even){background:rgba(148,163,184,0.05);}"
    "ul,ol{margin:0.6em 0;padding-left:1.6em;}"
    "li{margin:0.25em 0;}"
    "hr{border:none;border-top:1px solid var(--line);margin:2em 0;}"
    "img{max-width:100%%;border-radius:8px;border:1px solid var(--line);}"
    ".cs-findings{background:var(--card);border:1px solid var(--warn);"
    "border-radius:8px;padding:12px 16px;margin-top:2.5em;}"
    ".cs-findings h2{color:var(--warn);font-size:1.05rem;margin:0 0 0.5em;}"
    ".cs-findings ul{margin:0;}"
    "@media print{body{background:#fff;color:#111;}"
    "h1,h2,h3,h4,h5,h6{color:#111;}a{color:#0b57d0;}"
    "pre,blockquote,table,.cs-findings{background:#f6f8fa;}"
    "@page{margin:18mm 16mm;}}" % {
        "bg": C_BG, "card": C_CARD, "line": C_LINE, "text": C_TEXT,
        "muted": C_MUTED, "dim": C_DIM, "obsidian": C_OBSIDIAN,
        "pass": C_PASS, "warn": C_WARN,
    }
)

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
HR_RE = re.compile(r"^\s*(-{3,}|\*{3,}|_{3,})\s*$")
FENCE_RE = re.compile(r"^(\s*)(`{3,}|~{3,})(.*)$")
QUOTE_RE = re.compile(r"^\s*>\s?(.*)$")
LIST_RE = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
_IMG_RE = re.compile(r"!\[([^\]]*)\]\(([^()\s]+)\)")
_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^()\s]+)\)")
_BOLD_RE = re.compile(r"\*\*([^*]+)\*\*")
_EM_RE = re.compile(r"\*([^*]+)\*")
_CODE_RE = re.compile(r"`([^`]+)`")


def render_inline(text: str) -> str:
    """Law 8: escape-first, placeholder-stashed code, then links/emphasis."""
    esc = html_mod.escape(text, quote=True)
    codes: list[str] = []

    def stash(m: re.Match) -> str:
        codes.append(m.group(1))
        return f"\x00{len(codes) - 1}\x00"

    esc = _CODE_RE.sub(stash, esc)

    def img(m: re.Match) -> str:
        alt, src = m.group(1), m.group(2)
        if not src.strip():
            return m.group(0)
        return f'<img src="{src}" alt="{alt}" loading="lazy">'

    def link(m: re.Match) -> str:
        label, href = m.group(1), m.group(2)
        if not href.strip():
            return m.group(0)
        return f'<a href="{href}">{label}</a>'

    esc = _IMG_RE.sub(img, esc)
    esc = _LINK_RE.sub(link, esc)
    esc = _BOLD_RE.sub(r"<strong>\1</strong>", esc)
    esc = _EM_RE.sub(r"<em>\1</em>", esc)
    esc = re.sub(
        r"\x00(\d+)\x00",
        lambda m: "<code>" + codes[int(m.group(1))] + "</code>",
        esc,
    )
    return esc


def _split_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    s = s.replace("\\|", "\x01")
    return [c.replace("\x01", "|").strip() for c in s.split("|")]


def _aligns(sep: str) -> list[str]:
    out = []
    for cell in _split_row(sep):
        left = cell.startswith(":")
        right = cell.endswith(":")
        out.append("center" if left and right else "right" if right
                   else "left" if left else "")
    return out


def parse_blocks(lines: list[str]):
    """Block state machine -> (blocks, findings). Laws 1-7."""
    blocks: list[tuple] = []
    findings: list[str] = []
    para: list[str] = []
    i, n = 0, len(lines)

    def flush_para():
        if para:
            blocks.append(("p", " ".join(para)))
            para.clear()

    while i < n:
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            flush_para()
            i += 1
            continue
        m = FENCE_RE.match(line)
        if m:
            flush_para()
            fence = m.group(2)
            lang = m.group(3).strip()
            buf: list[str] = []
            i += 1
            closed = False
            while i < n:
                fm = FENCE_RE.match(lines[i])
                if (fm and fm.group(2)[0] == fence[0]
                        and len(fm.group(2)) >= len(fence)
                        and not fm.group(3).strip()):
                    closed = True
                    i += 1
                    break
                buf.append(lines[i])
                i += 1
            if not closed:
                findings.append("unclosed_code_fence")
            blocks.append(("code", (lang, "\n".join(buf))))
            continue
        if HR_RE.match(stripped):
            flush_para()
            blocks.append(("hr", None))
            i += 1
            continue
        m = HEADING_RE.match(line)
        if m:
            flush_para()
            blocks.append(("h", (len(m.group(1)), m.group(2))))
            i += 1
            continue
        if "|" in stripped and i + 1 < n and \
                TABLE_SEP_RE.match(lines[i + 1].strip()) and \
                "-" in lines[i + 1]:
            flush_para()
            header = _split_row(stripped)
            aligns = _aligns(lines[i + 1])
            i += 2
            rows: list[list[str]] = []
            while i < n and "|" in lines[i].strip():
                rows.append(_split_row(lines[i]))
                i += 1
            if any(len(r) != len(header) for r in rows):
                findings.append("table.cell_count_mismatch")
            blocks.append(("table", (header, aligns, rows)))
            continue
        if QUOTE_RE.match(line):
            flush_para()
            buf = []
            while i < n and QUOTE_RE.match(lines[i]):
                buf.append(QUOTE_RE.match(lines[i]).group(1))
                i += 1
            blocks.append(("quote", buf))
            continue
        m = LIST_RE.match(line)
        if m:
            flush_para()
            items: list[tuple] = []
            while i < n:
                lm = LIST_RE.match(lines[i])
                if not lm:
                    break
                indent = len(lm.group(1)) // 2
                kind = "ol" if lm.group(2)[0].isdigit() else "ul"
                items.append((indent, kind, lm.group(3)))
                i += 1
            blocks.append(("list", items))
            continue
        para.append(stripped)
        i += 1
    flush_para()
    return blocks, findings


def _build_list(items: list, idx: int, indent: int):
    """Law 5: one nested list builder; returns (html, next_idx)."""
    kind = items[idx][1]
    parts = [f"<{kind}>"]
    li_open = False
    while idx < len(items):
        ind, k, text = items[idx]
        if ind < indent:
            break
        if ind > indent:
            sub, idx = _build_list(items, idx, ind)
            if li_open:
                parts[-1] += sub + "</li>"
                li_open = False
            else:
                parts.append(sub)
            continue
        if k != kind:
            if li_open:
                parts.append("</li>")
                li_open = False
            break
        if li_open:
            parts.append("</li>")
        parts.append(f"<li>{render_inline(text)}")
        li_open = True
        idx += 1
    if li_open:
        parts.append("</li>")
    parts.append(f"</{kind}>")
    return "".join(parts), idx


def render_list(items: list) -> str:
    out = []
    idx = 0
    while idx < len(items):
        frag, idx = _build_list(items, idx, items[idx][0])
        out.append(frag)
    return "".join(out)


def _render_table(header: list, aligns: list, rows: list) -> str:
    def style(col: int) -> str:
        a = aligns[col] if col < len(aligns) else ""
        return f' style="text-align:{a}"' if a else ""

    ths = "".join(
        f"<th{style(i)}>{render_inline(c)}</th>"
        for i, c in enumerate(header)
    )
    trs = []
    for r in rows:
        tds = "".join(
            f"<td{style(i)}>{render_inline(c)}</td>"
            for i, c in enumerate(r)
        )
        trs.append(f"<tr>{tds}</tr>")
    return (
        "<table><thead><tr>" + ths + "</tr></thead><tbody>"
        + "".join(trs) + "</tbody></table>"
    )


def compute(text: str, source: str) -> dict:
    """Parse + derive findings + title (laws 1-10). Returns state."""
    lines = text.splitlines()
    blocks, findings = parse_blocks(lines)

    headings = [b[1] for b in blocks if b[0] == "h"]
    h1s = [t for lvl, t in headings if lvl == 1]
    title = h1s[0] if h1s else os.path.basename(source)
    if not blocks:
        findings.append("empty_document")
    elif not h1s:
        findings.append("no_h1")
    elif headings and headings[0][0] != 1:
        findings.append("h1_not_first")

    counts = {
        "headings": len(headings),
        "paragraphs": sum(1 for b in blocks if b[0] == "p"),
        "lists": sum(1 for b in blocks if b[0] == "list"),
        "tables": sum(1 for b in blocks if b[0] == "table"),
        "code_blocks": sum(1 for b in blocks if b[0] == "code"),
        "quotes": sum(1 for b in blocks if b[0] == "quote"),
        "images": text.count("!["),
    }
    return {
        "schema": SCHEMA,
        "source": source,
        "rc": 1 if findings else 0,
        "title": title,
        "blocks": blocks,
        "counts": counts,
        "findings": findings,
    }


def render(state: dict) -> str:
    """The full single-file HTML page (laws 8, 10, 11, 12)."""
    body = []
    for kind, payload in state["blocks"]:
        if kind == "h":
            lvl, text = payload
            body.append(f"<h{lvl}>{render_inline(text)}</h{lvl}>")
        elif kind == "p":
            body.append(f"<p>{render_inline(payload)}</p>")
        elif kind == "code":
            lang, code = payload
            cls = f' class="language-{html_mod.escape(lang, quote=True)}"' \
                if lang else ""
            body.append(
                f"<pre><code{cls}>{html_mod.escape(code)}</code></pre>"
            )
        elif kind == "table":
            body.append(_render_table(*payload))
        elif kind == "list":
            body.append(render_list(payload))
        elif kind == "quote":
            qs = "".join(f"<p>{render_inline(q)}</p>" for q in payload)
            body.append(f"<blockquote>{qs}</blockquote>")
        elif kind == "hr":
            body.append("<hr>")
    if state["findings"]:
        items = "".join(f"<li>{html_mod.escape(f)}</li>"
                        for f in state["findings"])
        body.append(
            '<section class="cs-findings"><h2>Findings</h2>'
            f"<ul>{items}</ul></section>"
        )
    title = html_mod.escape(state["title"], quote=True)
    source = html_mod.escape(state["source"], quote=True)
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        f"<title>{title}</title>\n"
        f"<meta name=\"generator\" content=\"build_case_study_md_html\">\n"
        f"<meta name=\"source\" content=\"{source}\">\n"
        f"<style>\n{STYLE}\n</style>\n</head>\n<body>\n<main>\n"
        + "\n".join(body)
        + "\n</main>\n</body>\n</html>\n"
    )


def _error_page(source: str, reason: str) -> dict:
    return {
        "schema": SCHEMA,
        "source": source,
        "rc": 2,
        "title": os.path.basename(source),
        "blocks": [],
        "counts": {"headings": 0, "paragraphs": 0, "lists": 0,
                   "tables": 0, "code_blocks": 0, "quotes": 0,
                   "images": 0},
        "findings": [f"file_unreadable: {reason}"],
    }


def json_payload(state: dict) -> dict:
    """Law 14: JSON emission shape."""
    return {
        "schema": state["schema"],
        "source": state["source"],
        "rc": state["rc"],
        "title": state["title"],
        "counts": state["counts"],
        "findings": list(state["findings"]),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("md_path", help="case-study Markdown file to render")
    ap.add_argument("--out", help="write the page here (byte parity)")
    ap.add_argument("--format", choices=("html", "json", "both"),
                    default="html")
    ap.add_argument("--report", action="store_true",
                    help="print stderr JSON summary")
    args = ap.parse_args(argv)

    try:
        with open(args.md_path, "r", encoding="utf-8",
                  errors="replace") as fh:
            text = fh.read()
    except OSError as exc:
        state = _error_page(args.md_path, exc.strerror or str(exc))
    else:
        state = compute(text, os.path.basename(args.md_path))

    payload = json_payload(state)
    if args.format == "json":
        doc = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    elif args.format == "both":
        doc = render(state) + "\n" + json.dumps(
            payload, indent=2, ensure_ascii=False) + "\n"
    else:
        doc = render(state)

    if args.out:
        parent = os.path.dirname(os.path.abspath(args.out))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(doc)

    sys.stdout.write(doc)

    if args.report:
        sys.stderr.write(json.dumps({
            "schema": SCHEMA,
            "rc": state["rc"],
            "title": state["title"],
            "counts": state["counts"],
            "findings": state["findings"],
            "out": args.out,
        }, ensure_ascii=False) + "\n")

    return state["rc"]


if __name__ == "__main__":
    raise SystemExit(main())
