#!/usr/bin/env python3
"""build_case_study_filter_index.py — case-study tag filter index CLI (JSON -> HTML).

Wave 330. Pure stdlib (``re``, ``html``, ``argparse``, ``json``, ``os``,
``sys``): ONE synthetic case-study tag manifest JSON -> a browsable
**single-file HTML catalog** with a **CSS-only tag filter bar** (radio
inputs + generated sibling selectors — zero JavaScript, zero external CDN)
on the house obsidian-dark palette. The lane's third JSON consumer and its
first *interactive* (but JS-free) page: w325 emitted a printable CV, w329
converted MD, w330 turns tags into a browsable catalog.

Schema ``l3-portfolio/case-study-filter-index/v1``::

    {
      "schema": "l3-portfolio/case-study-filter-index/v1",
      "title": "Case-Study Filter Index",
      "studies": [
        {"slug": "cs-14", "title": "...", "tags": ["rag", "eval"],
         "summary": "...", "url": "https://...", "year": 2026}
      ]
    }

FOURTEEN laws
-------------
1.  SCHEMA — exact string, else rc 2 (``bad_schema``).
2.  STUDIES — a list of 1..200 dicts, else rc 2 (``bad_studies``); each
    study must be a dict (``bad_study_entry``).
3.  SLUG — ``^[a-z0-9][a-z0-9._-]{0,79}$``; duplicates recorded as
    ``duplicate_slug`` (first occurrence wins the card, the dup still
    renders but is flagged).
4.  TITLE — 1..120 chars after strip, non-blank; blank -> ``empty_title``.
5.  TAGS — 1..8 per study; each ``^[a-z0-9][a-z0-9+-]{0,31}$``;
    per-study dedupe (first occurrence wins, order kept); bad tag ->
    ``tag.charset``. The GLOBAL filter-bar tag order is first-appearance
    across all studies in document order (never sorted — browsable means
    stable against the corpus).
6.  SUMMARY — optional, <=240 chars; longer -> ``summary_too_long``
    (advisory: the card still renders it in full).
7.  URL — optional; when present ``http(s)`` + netloc, <=300 chars;
    else ``bad_url`` (the card renders the slug without a link).
8.  YEAR — optional int 1900..2100 (bool rejected); else ``bad_year``.
9.  FILTER — CSS-only: one ``<input type=radio name=cfi-tag>`` +
    ``<label>`` per tag plus a default-``checked`` ALL radio; generated
    rule ``#cfi-t-N:checked ~ main .card:not(.cfi-t-N){display:none}``
    and an active-label rule per tag; cards carry ``cfi-t-N`` classes.
    Zero JavaScript (pinned over the rendered page).
10. ZERO-CDN — no ``<script`` / ``<link`` / ``@import`` / ``url(`` on the
    page (images allowed but the manifest carries none).
11. ESCAPE — ``html.escape(quote=True)`` on every text node and attribute
    value; raw HTML never passed through.
12. ORDER — cards in manifest document order; the findings section
    (when non-empty) trails the catalog.
13. RC — 0 clean / 1 findings / 2 structural (``file_unreadable``,
    ``bad_json``, ``bad_schema``, ``bad_studies``).
14. DETERMINISM — no clock, no randomness: two renders are byte-identical.

CLI
---
::

    build_case_study_filter_index.py MANIFEST.json [--out FILE]
        [--format html|json|both] [--report]

``--out`` writes the SAME bytes as stdout (byte parity pinned);
``--format json`` prints the state envelope; ``--format both`` prints
HTML then a blank line then the JSON; ``--report`` prints the envelope
JSON to stderr. Exit code = the rc law.
"""

from __future__ import annotations

import argparse
import html as html_mod
import json
import os
import re
import sys

SCHEMA = "l3-portfolio/case-study-filter-index/v1"
GENERATOR = "build_case_study_filter_index"

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,79}$")
TAG_RE = re.compile(r"^[a-z0-9][a-z0-9+-]{0,31}$")
URL_RE = re.compile(r"^https?://[^/\s?#]+(?::\d+)?(?:[/?#]\S*)?$")

MAX_STUDIES = 200
MAX_TAGS_PER_STUDY = 8
MAX_TITLE = 120
MAX_SUMMARY = 240
MAX_URL = 300

# House palette — identical constants to case_study_metric_bars_svg.py
# (w289) and build_case_study_md_html.py (w329): the fleet's dark theme.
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
    "font:16px/1.6 system-ui,-apple-system,'Segoe UI',sans-serif;}"
    "main{max-width:900px;margin:0 auto;padding:32px 24px 64px;}"
    "h1{color:var(--obsidian);font-size:1.8rem;border-bottom:2px solid "
    "var(--line);padding-bottom:0.3em;}"
    ".cfi-sub{color:var(--muted);margin:0 0 1.2em;}"
    ".cfi-bar{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 1.6em;}"
    ".cfi-r{position:absolute;opacity:0;pointer-events:none;}"
    ".cfi-bar label{display:inline-block;background:var(--card);"
    "border:1px solid var(--line);border-radius:999px;padding:4px 14px;"
    "color:var(--muted);cursor:pointer;font-size:0.85rem;}"
    ".cfi-bar label:hover{border-color:var(--obsidian);color:var(--text);}"
    ".card{background:var(--card);border:1px solid var(--line);"
    "border-radius:10px;padding:16px 18px;margin:12px 0;}"
    ".card h2{margin:0 0 0.3em;font-size:1.1rem;color:var(--text);}"
    ".card h2 a{color:var(--pass);text-decoration:none;}"
    ".card h2 a:hover{text-decoration:underline;}"
    ".card .cfi-meta{color:var(--dim);font-size:0.8rem;"
    "font-family:ui-monospace,'Cascadia Code',monospace;margin:0 0 0.5em;}"
    ".card p{margin:0.4em 0;color:var(--muted);}"
    ".card .cfi-tags{display:flex;flex-wrap:wrap;gap:6px;margin-top:0.6em;}"
    ".card .cfi-tagchip{background:rgba(168,130,255,0.12);"
    "border:1px solid rgba(168,130,255,0.35);border-radius:999px;"
    "padding:1px 10px;font-size:0.75rem;color:var(--obsidian);}"
    ".cfi-findings{background:var(--card);border:1px solid var(--warn);"
    "border-radius:8px;padding:12px 16px;margin-top:2.5em;}"
    ".cfi-findings h2{color:var(--warn);font-size:1.05rem;margin:0 0 0.5em;}"
    ".cfi-findings ul{margin:0;}"
    "@media print{body{background:#fff;color:#111;}"
    "h1{color:#111;}.card{border:1px solid #ccc;background:#fff;}"
    ".card h2 a{color:#0b57d0;}.cfi-bar{display:none;}}"
    "@page{margin:18mm 16mm;}"
    "%(filter_rules)s"
) % {
    "bg": C_BG, "card": C_CARD, "line": C_LINE, "text": C_TEXT,
    "muted": C_MUTED, "dim": C_DIM, "obsidian": C_OBSIDIAN,
    "pass": C_PASS, "warn": C_WARN, "filter_rules": "",
}


# ------------------------------------------------------------ validation


def _norm_tags(raw: object, findings: list, where: str) -> list:
    """Law 5: 1..8 charset-clean tags, per-study dedupe, order kept."""
    out: list = []
    if not isinstance(raw, list):
        findings.append(f"{where}.tag_not_list")
        return out
    for t in raw:
        if not isinstance(t, str):
            findings.append(f"{where}.tag_not_string")
            continue
        tag = t.strip().lower()
        if not TAG_RE.match(tag):
            findings.append(f"{where}.tag.charset")
            continue
        if tag not in out:
            out.append(tag)
        if len(out) > MAX_TAGS_PER_STUDY:
            findings.append(f"{where}.tag_count")
            break
    if not out:
        findings.append(f"{where}.no_tags")
    return out


def validate(doc: object, source: str) -> dict:
    """Laws 1-8 + 13. Returns the state dict (never raises)."""
    findings: list = []
    state: dict = {
        "schema": SCHEMA,
        "source": source,
        "rc": 0,
        "title": "",
        "counts": {"studies": 0, "tags": 0, "cards": 0},
        "findings": findings,
        "studies": [],
        "tags": [],
    }
    if not isinstance(doc, dict):
        state["rc"] = 2
        findings.append("bad_schema")
        return state
    if doc.get("schema") != SCHEMA:
        state["rc"] = 2
        findings.append("bad_schema")
        return state
    page_title = doc.get("title")
    if isinstance(page_title, str) and page_title.strip():
        state["title"] = page_title.strip()[:MAX_TITLE]
    else:
        state["title"] = os.path.basename(source) or "Case-Study Filter Index"
    raw_studies = doc.get("studies")
    if not isinstance(raw_studies, list) or not (1 <= len(raw_studies) <= MAX_STUDIES):
        state["rc"] = 2
        findings.append("bad_studies")
        return state

    studies: list = []
    tags: list = []
    seen_slugs: set = set()
    for idx, s in enumerate(raw_studies):
        where = f"study[{idx}]"
        if not isinstance(s, dict):
            findings.append("bad_study_entry")
            continue
        slug = s.get("slug")
        slug = slug.strip() if isinstance(slug, str) else ""
        if not SLUG_RE.match(slug):
            findings.append(f"{where}.bad_slug")
        elif slug in seen_slugs:
            findings.append(f"{where}.duplicate_slug")
        seen_slugs.add(slug)

        title = s.get("title")
        title = title.strip() if isinstance(title, str) else ""
        if not (1 <= len(title) <= MAX_TITLE):
            findings.append(f"{where}.empty_title" if not title
                            else f"{where}.title_too_long")
        tags_i = _norm_tags(s.get("tags"), findings, where)
        for t in tags_i:
            if t not in tags:
                tags.append(t)

        summary = s.get("summary")
        summary = summary.strip() if isinstance(summary, str) else ""
        if len(summary) > MAX_SUMMARY:
            findings.append(f"{where}.summary_too_long")

        url = s.get("url")
        url = url.strip() if isinstance(url, str) else ""
        if url and not (len(url) <= MAX_URL and URL_RE.match(url)):
            findings.append(f"{where}.bad_url")
            url = ""

        year = s.get("year")
        if year is not None:
            if isinstance(year, bool) or not isinstance(year, int) \
                    or not (1900 <= year <= 2100):
                findings.append(f"{where}.bad_year")
                year = None

        studies.append({
            "slug": slug, "title": title, "tags": tags_i,
            "summary": summary, "url": url, "year": year,
        })

    state["studies"] = studies
    state["tags"] = tags
    state["counts"] = {
        "studies": len(studies), "tags": len(tags), "cards": len(studies),
    }
    if findings:
        state["rc"] = 1
    return state


# ------------------------------------------------------------- rendering


def _tag_index_of(tags: list, tag: str) -> int:
    return tags.index(tag)


def _filter_css(tags: list) -> str:
    """Law 9: the generated CSS-only filter rules (one block per tag)."""
    out = []
    for i, _t in enumerate(tags):
        out.append(
            f"#cfi-t-{i}:checked ~ main .card:not(.cfi-t-{i})"
            "{display:none}"
        )
        out.append(
            f"#cfi-t-{i}:checked ~ main label[for=cfi-t-{i}]"
            "{background:var(--obsidian);color:#0b0716;"
            "border-color:var(--obsidian);}"
        )
    return "".join(out)


def render(state: dict) -> str:
    """The full single-file HTML page (laws 9-12)."""
    tags = state["tags"]
    style = STYLE.replace("@page{margin:18mm 16mm;}",
                          "@page{margin:18mm 16mm;}" + _filter_css(tags))
    esc = html_mod.escape
    parts: list = []
    parts.append("<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n")
    parts.append("<meta charset=\"utf-8\">\n")
    parts.append(f"<title>{esc(state['title'], quote=True)}</title>\n")
    parts.append(
        f"<meta name=\"generator\" content=\"{GENERATOR}\">\n")
    parts.append(
        f"<meta name=\"source\" content=\"{esc(state['source'], quote=True)}\">\n")
    parts.append(f"<style>\n{style}\n</style>\n</head>\n<body>\n")

    # Law 9: radios BEFORE <main> so the `~` sibling selector reaches cards.
    parts.append(
        f"<input class=\"cfi-r\" type=\"radio\" name=\"cfi-tag\" "
        f"id=\"cfi-all\" checked>\n")
    for i, _t in enumerate(tags):
        parts.append(
            f"<input class=\"cfi-r\" type=\"radio\" name=\"cfi-tag\" "
            f"id=\"cfi-t-{i}\">\n")

    parts.append("<main>\n")
    parts.append(f"<h1>{esc(state['title'])}</h1>\n")
    parts.append(
        f"<p class=\"cfi-sub\">{state['counts']['studies']} case studies "
        f"&middot; {state['counts']['tags']} tags &middot; click a tag to "
        f"filter (CSS-only, zero JavaScript)</p>\n")

    parts.append("<nav class=\"cfi-bar\" aria-label=\"Tag filter\">\n")
    parts.append("<label for=\"cfi-all\">all</label>\n")
    for i, t in enumerate(tags):
        parts.append(f"<label for=\"cfi-t-{i}\">{esc(t)}</label>\n")
    parts.append("</nav>\n")

    for s in state["studies"]:
        classes = " ".join(
            ["card"] + [f"cfi-t-{_tag_index_of(tags, t)}" for t in s["tags"]]
        )
        parts.append(f"<article class=\"{classes}\">\n")
        head = esc(s["title"]) or esc(s["slug"]) or "(untitled)"
        if s["url"]:
            head = f"<a href=\"{esc(s['url'], quote=True)}\">{head}</a>"
        parts.append(f"<h2>{head}</h2>\n")
        meta_bits = [b for b in (s["slug"], s["year"]) if b not in ("", None)]
        if meta_bits:
            parts.append(
                f"<p class=\"cfi-meta\">{esc(' · '.join(str(b) for b in meta_bits))}</p>\n")
        if s["summary"]:
            parts.append(f"<p>{esc(s['summary'])}</p>\n")
        chips = "".join(
            f"<span class=\"cfi-tagchip\">{esc(t)}</span>" for t in s["tags"])
        parts.append(f"<div class=\"cfi-tags\">{chips}</div>\n")
        parts.append("</article>\n")

    if state["findings"]:
        items = "".join(
            f"<li>{esc(f)}</li>" for f in state["findings"])
        parts.append(
            "<section class=\"cfi-findings\"><h2>Findings</h2>"
            f"<ul>{items}</ul></section>\n")
    parts.append("</main>\n</body>\n</html>\n")
    return "".join(parts)


def json_payload(state: dict) -> dict:
    """The ``--format json`` envelope (no render internals)."""
    return {
        "schema": SCHEMA,
        "source": state["source"],
        "rc": state["rc"],
        "title": state["title"],
        "counts": state["counts"],
        "findings": state["findings"],
        "tags": state["tags"],
        "studies": state["studies"],
    }


# ------------------------------------------------------------------- CLI


def compute(text: str, source: str) -> dict:
    try:
        doc = json.loads(text)
    except json.JSONDecodeError:
        return {
            "schema": SCHEMA, "source": source, "rc": 2, "title": "",
            "counts": {"studies": 0, "tags": 0, "cards": 0},
            "findings": ["bad_json"], "studies": [], "tags": [],
        }
    return validate(doc, source)


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("manifest", help="the case-study tag manifest JSON")
    ap.add_argument("--out", help="write the page here (byte parity)")
    ap.add_argument("--format", choices=("html", "json", "both"),
                    default="html")
    ap.add_argument("--report", action="store_true",
                    help="print the envelope JSON to stderr")
    args = ap.parse_args(argv)

    try:
        with open(args.manifest, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        print("file_unreadable", file=sys.stderr)
        return 2
    state = compute(text, args.manifest)

    if args.report:
        print(json.dumps(json_payload(state), ensure_ascii=False),
              file=sys.stderr)

    if args.format == "json":
        out = json.dumps(json_payload(state), indent=1, ensure_ascii=False)
    elif args.format == "both":
        out = render(state) + "\n" + json.dumps(
            json_payload(state), indent=1, ensure_ascii=False)
    else:
        out = render(state)

    if args.out:
        parent = os.path.dirname(args.out)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(out)
    sys.stdout.write(out + "\n" if not out.endswith("\n") else out)
    return state["rc"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
