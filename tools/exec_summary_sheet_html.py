#!/usr/bin/env python3
"""exec_summary_sheet_html.py — printable executive-summary HTML sheet (cases -> HTML).

Wave 147 (neon_1_ci_portfolio, 2026-12-22): pure-Python stdlib
(argparse/html/json/sys/re/importlib + case_study_digest reuse), zero deps,
offline, read-only on the inputs. Renders ONE single-file printable HTML
digest for hiring panels: a card per key case study (title, abstract, key
metrics, links with URLs printed as bare text so they survive paper), the
per-case 30s explainer video URL, and a site-level explainer video index
from the sitemap's <video:content_loc> entries.

Schema: l3-portfolio/exec-summary-sheet/v1 (--json payload)

Research anchors (2026-12-22 search_hub --mode web):
  * flaviocopes.com/css-printing/ — print-color-adjust + page-mindset CSS;
  * alistapart.com/article/goingtoprint/ — print stylesheets invert the
    screen palette (dark card -> white card, light text -> near-black);
  * smashingmagazine.com/2018/05/print-stylesheets-in-2018/ — break-inside:
    avoid keeps one study per paper block.
House palette convention: same hex family as tools/explainer_sheet_html.py
(bg #070b13, card #101828, obsidian accent #a882ff).

Laws (pinned by test_wave327_exec_summary_sheet.py):
  * EXTRACTION law — title/abstract/metrics/links per card come from
    tools/case_study_digest.py::extract (wave-92 laws: first <h1> > <title>
    > stem; meta description > first <p>; dl > table.metrics > ul.metrics;
    every <a href> deduped on (text, href)).
  * EXPLAINER law — the first `(?:src|href)="((?:../)?media/videos/...mp4)"`
    match in each case file, verbatim (relative kept), is the card's 30s
    explainer URL; absent -> "" and the row is omitted.
  * SITEMAP INDEX law — every <video:content_loc> .mp4 URL from --sitemap in
    document order, deduped, becomes the "30s explainer video index"
    section; --sitemap unreadable -> rc 1 (fail-closed).
  * ZERO_CDN_ZERO_JS law — output contains no "<script", no "<link ",
    no "@import", no "url(" (inline <style> only).
  * PRINT law — output carries "@media print" with print-color-adjust:exact
    and break-inside:avoid on every .card.
  * DETERMINISM law — no clock/hostname/randomness: same inputs ->
    byte-identical output (html AND --json payload).
  * LEAK law — no "/home/" anywhere; sources render as basenames only.
  * rc law — 0 rendered / 1 usage-IO (bad extension, missing file,
    non-UTF-8, unreadable sitemap, unwritable --out) / 2 zero inputs
    (header-only sheet, still rc 2).

CLI::

  exec_summary_sheet_html.py CASE.html [CASE2.html ...]
      [--sitemap site/sitemap.xml] [--out sheet.html] [--title T] [--json]

--json prints the {schema,title,n_cases,cases,explainers} payload on stdout
(in place of the html dump); --out always writes the html file.
"""

from __future__ import annotations

import argparse
import html
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

SCHEMA = "l3-portfolio/exec-summary-sheet/v1"
DEFAULT_TITLE = "Printable Executive Summary"
_EXPLAINER_RE = re.compile(
    r'(?:src|href)="((?:\.\./)?media/videos/[^"]+\.mp4)"')
_CONTENT_LOC_RE = re.compile(
    r"<video:content_loc>([^<]+\.mp4)</video:content_loc>")


def _load_digest_tool():
    """importlib-load the sibling case_study_digest module (sys.modules first:
    dataclass __module__ resolution trap logged in wave 145 notes)."""
    path = Path(__file__).resolve().parent / "case_study_digest.py"
    spec = importlib.util.spec_from_file_location("case_study_digest", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["case_study_digest"] = mod
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def _esc(text: str) -> str:
    return html.escape(text, quote=True)


def build_cards(cases: List[Path], digest_mod) -> List[Dict[str, Any]]:
    """extract() per case + the EXPLAINER law on the raw bytes."""
    cards = []
    for case in cases:
        card: Dict[str, Any] = digest_mod.extract(case)
        raw = case.read_bytes().decode("utf-8")
        m = _EXPLAINER_RE.search(raw)
        card["explainer"] = m.group(1) if m else ""
        cards.append(card)
    return cards


def sitemap_explainers(sitemap: Path) -> List[str]:
    """<video:content_loc> .mp4 URLs, document order, deduped."""
    text = sitemap.read_bytes().decode("utf-8")
    seen: set[str] = set()
    out: List[str] = []
    for url in _CONTENT_LOC_RE.findall(text):
        if url not in seen:
            seen.add(url)
            out.append(url)
    return out


def render_sheet(cards: List[Dict[str, Any]],
                 explainers: List[str],
                 title: str | None = None) -> str:
    t = title or DEFAULT_TITLE
    n = len(cards)
    parts: List[str] = [
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>%s</title>" % _esc(t),
        "<style>",
        ":root{color-scheme:dark}",
        "*{box-sizing:border-box}",
        "body{margin:0;background:#070b13;color:#e6e8ef;"
        'font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;padding:2rem}',
        "main{max-width:52rem;margin:0 auto}",
        "h1{font-size:1.6rem;color:#fff;margin:0 0 .25rem}",
        "h2{font-size:1.15rem;color:#a882ff;margin:0 0 .5rem}",
        ".meta{color:#9aa3b2;margin:0 0 1.5rem;font-size:.85rem}",
        ".card{background:#101828;border:1px solid #232c3d;border-radius:10px;"
        "padding:1rem 1.25rem;margin:0 0 1rem;break-inside:avoid}",
        ".src{color:#9aa3b2;font-size:.8rem;margin:0 0 .5rem}",
        ".abstract{margin:0 0 .75rem}",
        ".explainer{margin:0 0 .75rem}",
        ".metrics{margin:0 0 .75rem;display:grid;"
        "grid-template-columns:max-content 1fr;gap:.15rem .75rem}",
        ".metrics dt{color:#a882ff;font-weight:600}",
        ".metrics dd{margin:0}",
        ".links,.index{margin:0;padding-left:1.2rem}",
        ".links li,.index li{margin:0 0 .25rem}",
        "code{font-family:ui-monospace,Menlo,Consolas,monospace;"
        "font-size:.8em;color:#7dd3fc;word-break:break-all}",
        "a{color:#c4b5fd}",
        "@media print{",
        "body{background:#fff;color:#111;padding:0;font-size:11.5pt}",
        ".card{background:#fff;border:1px solid #bbb;border-radius:0;"
        "padding:.6rem .8rem;margin:0 0 .7rem;break-inside:avoid;"
        "print-color-adjust:exact;-webkit-print-color-adjust:exact}",
        "h1{color:#000}",
        "h2{color:#4c1d95}",
        ".meta,.src{color:#555}",
        ".metrics dt{color:#4c1d95}",
        "code{color:#333}",
        "a{color:#111;text-decoration:none}",
        "}",
        "</style>",
        "</head>",
        "<body>",
        "<main>",
        "<h1>%s</h1>" % _esc(t),
        '<p class="meta">%d key case %s &mdash; printable executive summary '
        "for hiring panels &mdash; generated offline by "
        "tools/exec_summary_sheet_html.py (no clock, byte-identical reruns)"
        "</p>" % (n, "study" if n == 1 else "studies"),
    ]
    for i, card in enumerate(cards, 1):
        parts.append('<section class="card">')
        parts.append("<h2>%d. %s</h2>" % (i, _esc(card["title"])))
        parts.append('<p class="src">Source: %s</p>' % _esc(card["source"]))
        if card["abstract"]:
            parts.append('<p class="abstract">%s</p>' % _esc(card["abstract"]))
        if card["metrics"]:
            parts.append('<dl class="metrics">')
            for k, v in card["metrics"]:
                parts.append("<dt>%s</dt><dd>%s</dd>" % (_esc(k), _esc(v)))
            parts.append("</dl>")
        if card["explainer"]:
            parts.append('<p class="explainer">30s explainer: '
                         "<code>%s</code></p>" % _esc(card["explainer"]))
        if card["links"]:
            parts.append('<ul class="links">')
            for text, href in card["links"]:
                parts.append('<li><a href="%s">%s</a> <code>%s</code></li>'
                             % (_esc(href), _esc(text), _esc(href)))
            parts.append("</ul>")
        parts.append("</section>")
    if explainers:
        parts.append('<section class="card">')
        parts.append("<h2>30s explainer video index</h2>")
        parts.append('<ol class="index">')
        for url in explainers:
            parts.append("<li><code>%s</code></li>" % _esc(url))
        parts.append("</ol>")
        parts.append("</section>")
    parts += ["</main>", "</body>", "</html>", ""]
    return "\n".join(parts)


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="exec_summary_sheet_html",
        description="Render a zero-CDN printable executive-summary HTML "
                    "sheet (case-study cards + metrics + 30s explainer "
                    "URLs) for hiring panels. rc 0/1/2.")
    ap.add_argument("cases", nargs="*", help=".html/.htm case-study files")
    ap.add_argument("--sitemap", help="sitemap XML with <video:content_loc> "
                    "entries (optional; fail-closed rc 1 when unreadable)")
    ap.add_argument("--out", help="write the sheet html here (default: stdout)")
    ap.add_argument("--title", help="sheet H1 override")
    ap.add_argument("--json", action="store_true",
                    help="print the {schema,title,n_cases,cases,explainers} "
                         "payload (suppresses the html stdout dump)")
    args = ap.parse_args(argv)

    if not args.cases:
        # zero inputs -> header-only sheet, rc 2 (digest law convention).
        sheet = render_sheet([], [], args.title)
        if args.out:
            try:
                Path(args.out).write_text(sheet, encoding="utf-8")
            except OSError as e:
                print("exec_summary_sheet_html: %s" % e, file=sys.stderr)
                return 1
        elif not args.json:
            sys.stdout.write(sheet)
        if args.json:
            print(json.dumps({"schema": SCHEMA, "title": args.title
                              or DEFAULT_TITLE, "n_cases": 0, "cases": [],
                              "explainers": []}, indent=2))
        return 2

    for case in args.cases:
        if Path(case).suffix.lower() not in (".html", ".htm"):
            print("exec_summary_sheet_html: not html: %s" % case,
                  file=sys.stderr)
            return 1

    digest_mod = _load_digest_tool()
    try:
        cards = build_cards([Path(c) for c in args.cases], digest_mod)
    except (OSError, ValueError) as e:
        print("exec_summary_sheet_html: %s" % e, file=sys.stderr)
        return 1

    explainers: List[str] = []
    if args.sitemap:
        try:
            explainers = sitemap_explainers(Path(args.sitemap))
        except (OSError, UnicodeDecodeError) as e:
            print("exec_summary_sheet_html: sitemap: %s" % e, file=sys.stderr)
            return 1

    sheet = render_sheet(cards, explainers, args.title)
    payload = {"schema": SCHEMA, "title": args.title or DEFAULT_TITLE,
               "n_cases": len(cards),
               "cases": [{k: card[k] for k in
                          ("source", "title", "abstract", "metrics",
                           "explainer", "links")} for card in cards],
               "explainers": explainers}

    if args.out:
        try:
            Path(args.out).write_text(sheet, encoding="utf-8")
        except OSError as e:
            print("exec_summary_sheet_html: %s" % e, file=sys.stderr)
            return 1
    if args.json:
        print(json.dumps(payload, indent=2))
    elif not args.out:
        sys.stdout.write(sheet)
    return 0


if __name__ == "__main__":
    sys.exit(main())