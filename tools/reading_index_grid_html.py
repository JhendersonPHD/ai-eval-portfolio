#!/usr/bin/env python3
"""reading_index_grid_html.py — portfolio reading-time & navigation index grid (JSON -> HTML).

The lane's JSON->HTML NAVIGATOR (sibling ``case_study_index.py`` reads committed
HTML pages -> JSON+MD outlines; ``build_search_index.py`` extracts a client-side
search blob; this tool consumes ONE synthetic case-study-summary spec and
renders the scannable reading index: a grouped card grid with per-study
reading-time badges and an anchored navigation rail). House obsidian-editorial
palette, inline ``<style>`` only, zero CDN, zero JS, ``@media print``.

Schema ``l3-portfolio/reading-index-grid/v1``::

    {
      "schema":   "l3-portfolio/reading-index-grid/v1",
      "title":    "Case-study reading index",     # required non-empty string
      "subtitle": "…",                             # optional string
      "wpm":      238,                             # optional finite >0 (default 238)
      "items": [                                   # 1..24, input order kept
        {
          "study":      "decoy-roster-identity-gate",  # required non-empty id
          "title":      "…",                            # required non-empty
          "summary":    "…",                            # required non-empty
          "tags":       ["multimodal", "video-qa"],    # optional 1..6 strings
          "word_count": 2100,                           # required finite >=1
          "path":       "case-studies/x.md"             # optional link target
        }
      ]
    }

FOURTEEN laws (pinned by tools/test_reading_index_grid_html.py):

1.  SCHEMA law — top level a dict, ``schema`` exactly the pinned string,
    else ``not-object`` / ``bad-schema``.
2.  TITLE law — ``title`` required non-empty (trimmed); ``--title T``
    overrides and trims; else ``bad-title``.
3.  SUBTITLE law — optional; non-string -> ``bad-subtitle``; trimmed-empty
    means absent (no ``<p class="rg-sub">``).
4.  WPM law — optional reading speed; bool rejected; non-number / non-finite /
    <=0 -> ``bad-wpm``; default ``DEFAULT_WPM = 238``.
5.  ITEM-COUNT law — ``items`` must be a list (else ``items-not-list``) with
    1..MAX_ITEMS(24) entries boundary-exact (else ``bad-item-count``).
6.  ITEM-ROW law — each entry a dict (``bad-item-entry``); ``study``, ``title``
    and ``summary`` required non-empty strings (``bad-study`` /
    ``bad-item-title`` / ``bad-summary``); ``word_count`` a number (bool
    rejected) finite >=1 (``bad-word-count``); ``tags`` optional list of 1..6
    non-empty strings (``bad-tags`` / ``bad-tag``); ``path`` optional string
    (``bad-path``); all trimmed.
7.  READING-TIME law — ``minutes_for(word_count, wpm) = max(1, ceil(wc/wpm))``;
    every card carries a ``"N min read"`` badge; the header stat line carries
    the summed ``total_minutes`` and the effective wpm.
8.  GROUPING law — a study's group is its FIRST tag; tagless studies group
    under ``General``; group order = FIRST APPEARANCE in the input, never
    sorted; card order inside a group = input order, never sorted.
9.  SLUG law — group anchor id = ``#grp-`` + ``re.sub(r"[^a-z0-9]+", "-",
    key.lower()).strip("-")`` (empty -> ``general``); slug collisions get a
    ``-2``/``-3`` suffix (first-wins, ``build_toc_nav`` precedent); every nav
    ``href="#grp-…"`` resolves to exactly one section id.
10. NAV law — ``<nav class="rg-nav" aria-label="Study groups">`` with a
    visible ``Contents`` ``h2`` and one ``li`` per group (name + count +
    minutes), linking to the group sections.
11. CARD law — ``<article class="rg-card">`` per study: ``h3`` title (wrapped
    in ``<a href=path>`` when a path is present, bare otherwise), ``p.rg-sum``
    summary, ``p.rg-meta`` with the reading-time badge, one ``.rg-chip`` per
    tag, and a ``code.rg-id`` study id. Heading levels never skip: h1 page
    title, h2 Contents/groups, h3 cards.
12. PALETTE + PRINT law — pinned house hexes (bg ``#070b13``, card
    ``#101828``, text ``#e6edf7``, muted ``#93a4bc``, dim ``#64748b``,
    obsidian ``#a882ff``, pass ``#38bdf8``, warn ``#fb7185``); ``@media
    print`` + ``print-color-adjust: exact``.
13. NO-CDN / NO-JS / ESCAPE laws — no ``<script>``, ``<link>``, ``<img>``,
    ``@import`` or ``url(http…)`` (``href`` links to relative/absolute targets
    are allowed); every interpolated string HTML-escaped.
14. RC + DETERMINISM laws — rc 0 clean, 2 usage / bad-spec-json / any Fail
    kind (stderr carries the kind); identical spec -> byte-identical HTML;
    the tool NEVER reads the clock.

CLI::

    reading_index_grid_html.py <spec.json> [--json] [--title T] [--out FILE]

``--json`` prints the payload ``{schema, title, studies, groups,
total_minutes, wpm, bytes}`` instead of the document; ``--out FILE`` writes
the document atomically (tmp + ``os.replace``, parents created) and stdout
stays byte-parity.

Importable: ``minutes_for(word_count, wpm)``, ``validate(spec,
title_override)``, ``render(spec, title_override)``, ``main(argv)``.
"""

from __future__ import annotations

import json
import math
import os
import re
import sys

SCHEMA = "l3-portfolio/reading-index-grid/v1"

DEFAULT_WPM = 238
MIN_ITEMS = 1
MAX_ITEMS = 24
MAX_TAGS = 6
GENERAL = "General"

# --- house palette (pinned, obsidian-editorial family) -----------------------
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
    "--pass:%(pass)s;--warn:%(warn)s}"
    "*{box-sizing:border-box}"
    "body{margin:0;background:var(--bg);color:var(--text);"
    "font-family:Georgia,'Times New Roman',serif;line-height:1.5}"
    ".rg{max-width:68rem;margin:2rem auto;background:var(--card);"
    "border:1px solid var(--line);border-radius:12px;padding:2rem 1.5rem}"
    ".rg h1{font-size:1.4rem;letter-spacing:0.02em;color:var(--obsidian);"
    "margin:0 0 0.3rem}"
    ".rg-sub{color:var(--muted);font-size:0.85rem;margin:0 0 0.6rem}"
    ".rg-stats{color:var(--pass);font-size:0.8rem;margin:0 0 1rem;"
    "font-family:ui-monospace,monospace}"
    ".rg-nav{border:1px solid var(--line);border-radius:8px;"
    "padding:0.6rem 1rem;margin-bottom:1.2rem}"
    ".rg-nav h2{font-size:0.8rem;text-transform:uppercase;"
    "letter-spacing:0.08em;color:var(--dim);margin:0 0 0.4rem}"
    ".rg-nav ul{margin:0;padding-left:1.1rem}"
    ".rg-nav li{margin:0.15rem 0;font-size:0.85rem}"
    ".rg-nav a{color:var(--pass)}"
    ".rg-sec{margin-bottom:1.4rem}"
    ".rg-sec>h2{font-size:1rem;color:var(--obsidian);margin:0 0 0.6rem;"
    "border-bottom:1px solid var(--line);padding-bottom:0.3rem}"
    ".rg-grid{display:grid;grid-template-columns:repeat(auto-fill,"
    "minmax(17rem,1fr));gap:0.9rem}"
    ".rg-card{background:var(--bg);border:1px solid var(--line);"
    "border-radius:10px;padding:0.9rem 1rem;display:flex;"
    "flex-direction:column;gap:0.45rem}"
    ".rg-card h3{font-size:0.95rem;margin:0}"
    ".rg-card h3 a{color:var(--text);text-decoration:none}"
    ".rg-card h3 a:hover{color:var(--pass)}"
    ".rg-sum{color:var(--muted);font-size:0.82rem;margin:0;flex:1}"
    ".rg-meta{margin:0;display:flex;flex-wrap:wrap;gap:0.35rem;"
    "align-items:center}"
    ".rg-min{color:var(--obsidian);border:1px solid var(--obsidian);"
    "border-radius:999px;padding:0.05rem 0.5rem;font-size:0.7rem;"
    "font-family:ui-monospace,monospace;white-space:nowrap}"
    ".rg-chip{color:var(--dim);border:1px solid var(--line);"
    "border-radius:999px;padding:0.05rem 0.5rem;font-size:0.7rem;"
    "font-family:ui-monospace,monospace}"
    ".rg-id{color:var(--dim);font-size:0.65rem;"
    "font-family:ui-monospace,monospace;overflow-wrap:anywhere}"
    ".rg-cap{color:var(--dim);font-size:0.72rem;margin-top:1rem;"
    "text-transform:uppercase;letter-spacing:0.08em}"
    "@media print{body{background:#fff;color:#111}.rg{max-width:100%%;"
    "margin:0;border:none;background:#fff;-webkit-print-color-adjust:exact;"
    "print-color-adjust:exact}.rg h1{color:#4c1d95}"
    ".rg-grid{grid-template-columns:repeat(2,1fr)}}"
) % {
    "bg": C_BG, "card": C_CARD, "line": C_LINE, "text": C_TEXT,
    "muted": C_MUTED, "dim": C_DIM, "obsidian": C_OBSIDIAN,
    "pass": C_PASS, "warn": C_WARN,
}


class Fail(Exception):
    """Fail-closed validation error carrying a pinned kind name."""

    def __init__(self, kind: str):
        super().__init__(kind)
        self.kind = kind


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _slug(key: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", key.lower()).strip("-")
    return s or "general"


def minutes_for(word_count: float, wpm: float) -> int:
    """READING-TIME law: ceil(word_count / wpm), minimum 1."""
    return max(1, math.ceil(word_count / wpm))


def _text(raw: object, kind: str) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise Fail(kind)
    return raw.strip()


def validate(spec: object, title_override: str | None) -> dict:
    """Return the validated document dict (title/subtitle/wpm/groups/…)."""
    if not isinstance(spec, dict):
        raise Fail("not-object")
    if spec.get("schema") != SCHEMA:
        raise Fail("bad-schema")
    raw_title = title_override if title_override is not None else spec.get("title")
    title = _text(raw_title, "bad-title")
    subtitle = spec.get("subtitle")
    if subtitle is not None:
        if not isinstance(subtitle, str):
            raise Fail("bad-subtitle")
        subtitle = subtitle.strip() or None
    wpm = spec.get("wpm", DEFAULT_WPM)
    if (isinstance(wpm, bool) or not isinstance(wpm, (int, float))
            or not math.isfinite(wpm) or wpm <= 0):
        raise Fail("bad-wpm")
    items = spec.get("items")
    if not isinstance(items, list):
        raise Fail("items-not-list")
    if not (MIN_ITEMS <= len(items) <= MAX_ITEMS):
        raise Fail("bad-item-count")

    rows: list[dict] = []
    for it in items:
        if not isinstance(it, dict):
            raise Fail("bad-item-entry")
        row = {
            "study": _text(it.get("study"), "bad-study"),
            "title": _text(it.get("title"), "bad-item-title"),
            "summary": _text(it.get("summary"), "bad-summary"),
        }
        wc = it.get("word_count")
        if (isinstance(wc, bool) or not isinstance(wc, (int, float))
                or not math.isfinite(wc) or wc < 1):
            raise Fail("bad-word-count")
        row["word_count"] = float(wc)
        tags = it.get("tags")
        clean_tags: list[str] = []
        if tags is not None:
            if not isinstance(tags, list) or len(tags) > MAX_TAGS:
                raise Fail("bad-tags")
            for tg in tags:
                if not isinstance(tg, str) or not tg.strip():
                    raise Fail("bad-tag")
                clean_tags.append(tg.strip())
        row["tags"] = clean_tags
        path = it.get("path")
        if path is not None:
            if not isinstance(path, str):
                raise Fail("bad-path")
            path = path.strip() or None
        row["path"] = path
        row["minutes"] = minutes_for(row["word_count"], wpm)
        rows.append(row)

    # GROUPING law: first tag, else General; FIRST-APPEARANCE order.
    groups: dict[str, dict] = {}
    order: list[str] = []
    seen: dict[str, int] = {}
    for r in rows:
        key = r["tags"][0] if r["tags"] else GENERAL
        if key not in groups:
            base = _slug(key)
            seen[base] = seen.get(base, 0) + 1
            slug = base if seen[base] == 1 else "%s-%d" % (base, seen[base])
            groups[key] = {"name": key, "slug": slug, "items": [], "minutes": 0}
            order.append(key)
        g = groups[key]
        g["items"].append(r)
        g["minutes"] += r["minutes"]

    return {
        "title": title,
        "subtitle": subtitle,
        "wpm": float(wpm),
        "groups": [groups[k] for k in order],
        "studies": len(rows),
        "total_minutes": sum(r["minutes"] for r in rows),
    }


def render(spec: object, title_override: str | None = None) -> tuple[str, dict]:
    """Return (html_text, payload). Raises Fail(kind) on the first violation."""
    doc = validate(spec, title_override)
    lines: list[str] = []
    lines.append("<!doctype html>")
    lines.append('<html lang="en">')
    lines.append("<head>")
    lines.append('<meta charset="utf-8">')
    lines.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    lines.append("<title>%s</title>" % esc(doc["title"]))
    lines.append("<style>%s</style>" % STYLE)
    lines.append("</head>")
    lines.append("<body>")
    lines.append('<main class="rg">')
    lines.append("<h1>%s</h1>" % esc(doc["title"]))
    if doc["subtitle"]:
        lines.append('<p class="rg-sub">%s</p>' % esc(doc["subtitle"]))
    lines.append(
        '<p class="rg-stats">%d studies &middot; %d groups &middot; '
        "total reading time %d min @ %g wpm</p>"
        % (doc["studies"], len(doc["groups"]), doc["total_minutes"], doc["wpm"]))
    # NAV law
    lines.append('<nav class="rg-nav" aria-label="Study groups">')
    lines.append('<h2 id="rg-contents">Contents</h2>')
    lines.append("<ul>")
    for g in doc["groups"]:
        lines.append('<li><a href="#grp-%s">%s</a> (%d &middot; %d min)</li>'
                     % (g["slug"], esc(g["name"]), len(g["items"]), g["minutes"]))
    lines.append("</ul>")
    lines.append("</nav>")
    # sections + cards
    for g in doc["groups"]:
        lines.append('<section class="rg-sec" id="grp-%s">' % g["slug"])
        lines.append("<h2>%s</h2>" % esc(g["name"]))
        lines.append('<div class="rg-grid">')
        for r in g["items"]:
            lines.append('<article class="rg-card">')
            if r["path"]:
                lines.append('<h3><a href="%s">%s</a></h3>'
                             % (esc(r["path"]), esc(r["title"])))
            else:
                lines.append("<h3>%s</h3>" % esc(r["title"]))
            lines.append('<p class="rg-sum">%s</p>' % esc(r["summary"]))
            lines.append('<p class="rg-meta">')
            lines.append('<span class="rg-min">%d min read</span>' % r["minutes"])
            for tg in r["tags"]:
                lines.append('<span class="rg-chip">%s</span>' % esc(tg))
            lines.append('<code class="rg-id">%s</code>' % esc(r["study"]))
            lines.append("</p>")
            lines.append("</article>")
        lines.append("</div>")
        lines.append("</section>")
    lines.append('<p class="rg-cap">reading time = ceil(word_count / wpm), '
                 "minimum 1 min &middot; groups follow each study's first "
                 "tag &middot; card order never sorted</p>")
    lines.append("</main>")
    lines.append("</body>")
    lines.append("</html>")
    out = "\n".join(lines) + "\n"

    payload = {
        "schema": SCHEMA,
        "title": doc["title"],
        "studies": doc["studies"],
        "groups": len(doc["groups"]),
        "total_minutes": doc["total_minutes"],
        "wpm": doc["wpm"],
        "bytes": len(out.encode("utf-8")),
    }
    return out, payload


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    title_override: str | None = None
    out_path: str | None = None
    as_json = False
    pos: list[str] = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--json":
            as_json = True
            i += 1
        elif a == "--title" and i + 1 < len(argv):
            title_override = argv[i + 1]
            i += 2
        elif a == "--out" and i + 1 < len(argv):
            out_path = argv[i + 1]
            i += 2
        else:
            pos.append(a)
            i += 1
    if len(pos) != 1:
        print("usage: reading_index_grid_html.py <spec.json> [--json] "
              "[--title T] [--out FILE]", file=sys.stderr)
        return 2
    try:
        with open(pos[0], encoding="utf-8") as fh:
            spec = json.load(fh)
    except (OSError, json.JSONDecodeError):
        print("reading_index_grid_html: bad-spec-json", file=sys.stderr)
        return 2
    try:
        out, payload = render(spec, title_override)
    except Fail as f:
        print("reading_index_grid_html: %s" % f.kind, file=sys.stderr)
        return 2
    if out_path:
        d = os.path.dirname(out_path)
        if d:
            os.makedirs(d, exist_ok=True)
        tmp = out_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(out)
        os.replace(tmp, out_path)
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        sys.stdout.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
