#!/usr/bin/env python3
"""build_breadcrumb_nav_html.py — accessible breadcrumb nav + BreadcrumbList JSON-LD (JSON -> HTML).

Wave 332. Pure stdlib (``re``, ``html``, ``argparse``, ``json``, ``os``,
``sys``): a synthetic routes manifest -> ONE single-file obsidian-dark HTML
document carrying, per route, a **semantic breadcrumb nav** (``<nav
aria-label>`` + ``<ol>/<li>`` + CSS ``›`` separators, last crumb
``aria-current="page"`` and link-free) AND its **BreadcrumbList
JSON-LD** (one ``<script type="application/ld+json">`` per route, the
Google-rich-results shape: ``@context`` schema.org, ``itemListElement``
with 1-based ``position``, ``item`` {@id, name}). Zero external CDN; the
ONLY ``<script>`` tags on the page are the ld+json blocks (no executable
JS — pinned as a law).

Research anchors (2026-12-21): mediamorpheuspress *Breadcrumb Structured
Data* (visible breadcrumbs + BreadcrumbList together), the simpyll
``accessible breadcrumbs and BreadcrumbList`` issue and the TanStack.com
``semantic breadcrumbs`` issue (nav/ol semantics + aria-current), and the
Google BreadcrumbList spec shape (position 1-based, item.@id = the crumb
URL).

Input manifest (UTF-8, ``utf-8-sig``; BOM tolerated)::

    {
      "schema": "l3-portfolio/breadcrumb-nav/v1",
      "title": "VexPivot portfolio navigation",
      "home": {"name": "Home", "url": "/"},          // OPTIONAL
      "routes": [
        {"label": "Case studies",
         "chain": [{"name": "Cases", "url": "/cases/"},
                   {"name": "H3 overview", "url": "/cases/h3/"}]},
        ...
      ]
    }

``home`` defaults to ``{"name": "Home", "url": "/"}`` when absent.
Every rendered chain is ``home › …chain``, so the LAST crumb is always
the route's final chain item.

FOURTEEN laws
-------------
1.  SCHEMA — top-level dict with the exact schema string, else rc 2
    (``bad_schema``).
2.  TITLE — required non-empty string after strip (+ ``--title``
    override), else rc 2 (``bad_title``).
3.  HOME — optional dict with non-empty ``name`` (<=120) and ``url``
    (``^/`` or ``^https://``); bad -> ``bad_home`` (rc 1) and the DEFAULT
    home renders instead. Absent -> default.
4.  ROUTES — list, else rc 2 (``routes_not_list``); 1..20 entries, else
    rc 2 (``route_count``).
5.  ROUTE-ENTRY — each route a dict with ``label`` + ``chain``, else
    ``row[N].bad_route_entry``.
6.  LABEL — non-empty string <= 80 after strip, else ``row[N].bad_label``
    (the nav still renders with the raw stripped label).
7.  CHAIN — list of 1..8 dicts, else ``row[N].bad_chain`` /
    ``row[N].chain_too_long``; a too-long chain TRUNCATES to the first 8.
8.  CHAIN-ITEM — ``name`` non-empty <= 120 (``bad_name``) and ``url``
    ``^/`` or ``^https://`` (``bad_url``); bad items still render (the
    anchor keeps the raw url; a bad name renders empty).
9.  CURRENT-LAST — the final crumb of every chain is link-free text with
    ``aria-current="page"``; every earlier crumb is an ``<a href>``.
10. JSONLD — exactly one ld+json block PER ROUTE, in route order:
    ``{"@context": "https://schema.org", "@type": "BreadcrumbList",
    "itemListElement": [{"@type": "ListItem", "position": i (1-based,
    home first), "item": {"@id": url, "name": name}}, ...]}``; ``</``
    inside the serialized JSON is escaped to ``<\\/`` so the block can
    never close early.
11. ESCAPE — ``html.escape(quote=True)`` on every text node and
    attribute value; JSON-LD via ``json.dumps(ensure_ascii=False)``.
12. NO-CDN / NO-EXEC-JS — no ``<link`` / ``@import`` / ``url(http`` /
    ``src=``; every ``<script`` tag carries ``type="application/ld+json"``
    (counts pinned equal).
13. RC — 0 clean / 1 findings / 2 structural (``file_unreadable``,
    ``bad_schema``, ``bad_title``, ``routes_not_list``, ``route_count``).
    Order is DOCUMENT order everywhere; never sorted.
14. DETERMINISM — no clock, no randomness: two renders are byte-identical.
    Print law: ``@media print`` + ``print-color-adjust: exact``.

CLI
---
::

    build_breadcrumb_nav_html.py MANIFEST.json [--title T]
        [--out FILE] [--format html|json|both] [--report]

``--out`` writes the SAME bytes as stdout (byte parity pinned);
``--format json`` prints the state envelope; ``--format both`` prints
HTML then the JSON; ``--report`` prints the envelope to stderr.
"""

from __future__ import annotations

import argparse
import html as html_mod
import json
import os
import re
import sys

GENERATOR = "build_breadcrumb_nav_html"
SCHEMA = "l3-portfolio/breadcrumb-nav/v1"
URL_RE = re.compile(r"^(?:/|https://)")
MAX_ROUTES = 20
MAX_CHAIN = 8
MAX_LABEL = 80
MAX_NAME = 120
DEFAULT_HOME = {"name": "Home", "url": "/"}

# House palette — identical constants to w289/w329/w330/w331.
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
    "main{max-width:920px;margin:0 auto;padding:32px 24px 64px;}"
    "h1{color:var(--obsidian);font-size:1.7rem;border-bottom:2px solid "
    "var(--line);padding-bottom:0.3em;}"
    ".bc-sub{color:var(--muted);margin:0 0 1.2em;}"
    ".bc-nav{background:var(--card);border:1px solid var(--line);"
    "border-radius:10px;padding:12px 16px;margin:0 0 1.1em;}"
    ".bc-nav h2{color:var(--muted);font-size:0.8rem;text-transform:"
    "uppercase;letter-spacing:0.08em;margin:0 0 0.5em;}"
    ".bc{list-style:none;display:flex;flex-wrap:wrap;gap:0.2em 0.15em;"
    "margin:0;padding:0;font-size:0.95rem;}"
    ".bc li{display:flex;align-items:center;gap:0.35em;}"
    ".bc li+li::before{content:'\\203A';color:var(--dim);}"
    ".bc a{color:var(--pass);text-decoration:none;}"
    ".bc a:hover{text-decoration:underline;}"
    ".bc [aria-current]{color:var(--obsidian);font-weight:600;}"
    ".bc-findings{background:var(--card);border:1px solid var(--warn);"
    "border-radius:8px;padding:12px 16px;margin-top:1.5em;}"
    ".bc-findings h2{color:var(--warn);font-size:1.05rem;margin:0 0 "
    "0.5em;}"
    ".bc-findings ul{margin:0;}"
    "@media print{body{background:#fff;color:#111;"
    "print-color-adjust:exact;-webkit-print-color-adjust:exact;}"
    "h1{color:#111;}.bc-nav{border:1px solid #ccc;background:#fff;}"
    ".bc a{color:#111;}.bc [aria-current]{color:#111;}}"
    "@page{margin:18mm 16mm;}"
) % {
    "bg": C_BG, "card": C_CARD, "line": C_LINE, "text": C_TEXT,
    "muted": C_MUTED, "dim": C_DIM, "obsidian": C_OBSIDIAN,
    "pass": C_PASS, "warn": C_WARN,
}


def _ok_url(v) -> bool:
    return isinstance(v, str) and bool(URL_RE.match(v))


def _ok_name(v) -> bool:
    return isinstance(v, str) and 0 < len(v.strip()) <= MAX_NAME


def validate(manifest: dict, source: str, title: str) -> dict:
    """Laws 3-8 + 13. Returns the state dict (never raises)."""
    findings: list = []
    state: dict = {
        "source": source,
        "rc": 0,
        "title": title,
        "findings": findings,
        "home": dict(DEFAULT_HOME),
        "routes": [],
    }
    if not isinstance(manifest, dict):
        state["rc"] = 2
        findings.append("bad_schema")
        return state
    if manifest.get("schema") != SCHEMA:
        state["rc"] = 2
        findings.append("bad_schema")
        return state

    home = manifest.get("home")
    if home is not None:
        if (isinstance(home, dict) and _ok_name(home.get("name"))
                and _ok_url(home.get("url"))):
            state["home"] = {"name": home["name"].strip(),
                             "url": home["url"]}
        else:
            findings.append("bad_home")

    routes = manifest.get("routes")
    if not isinstance(routes, list):
        state["rc"] = 2
        findings.append("routes_not_list")
        return state
    if not (1 <= len(routes) <= MAX_ROUTES):
        state["rc"] = 2
        findings.append("route_count")
        return state

    for n, route in enumerate(routes, start=1):
        where = "row[%d]" % n
        if not isinstance(route, dict):
            findings.append(where + ".bad_route_entry")
            continue
        label = route.get("label")
        label_ok = isinstance(label, str) and 0 < len(label.strip()) <= MAX_LABEL
        if not label_ok:
            findings.append(where + ".bad_label")
        label_txt = label.strip() if isinstance(label, str) else where
        chain = route.get("chain")
        if not isinstance(chain, list) or not chain:
            findings.append(where + ".bad_chain")
            chain = []
        elif len(chain) > MAX_CHAIN:
            findings.append(where + ".chain_too_long")
            chain = chain[:MAX_CHAIN]
        items = []
        for m, item in enumerate(chain, start=1):
            iw = "%s.item[%d]" % (where, m)
            if not isinstance(item, dict):
                findings.append(iw + ".bad_chain_item")
                items.append({"name": "", "url": ""})
                continue
            name = item.get("name")
            if not _ok_name(name):
                findings.append(iw + ".bad_name")
                name = name.strip() if isinstance(name, str) else ""
            url = item.get("url")
            if not _ok_url(url):
                findings.append(iw + ".bad_url")
                url = url if isinstance(url, str) else ""
            items.append({"name": name, "url": url})
        state["routes"].append({
            "label": label_txt, "items": items, "label_ok": label_ok,
        })
    if findings:
        state["rc"] = 1
    return state


def jsonld_for(route: dict, home: dict) -> str:
    """Law 10: the BreadcrumbList block for one route (JSON text)."""
    crumbs = [dict(home)] + route["items"]
    elements = []
    for i, crumb in enumerate(crumbs, start=1):
        el = {"@type": "ListItem", "position": i,
              "item": {"@id": crumb["url"], "name": crumb["name"]}}
        elements.append(el)
    doc = {"@context": "https://schema.org",
           "@type": "BreadcrumbList",
           "itemListElement": elements}
    return json.dumps(doc, ensure_ascii=False).replace("</", "<\\/")


def render(state: dict) -> str:
    """The full single-file HTML page (laws 9-12)."""
    esc = html_mod.escape
    parts: list = []
    parts.append("<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n")
    parts.append("<meta charset=\"utf-8\">\n")
    parts.append(f"<title>{esc(state['title'], quote=True)}</title>\n")
    parts.append(
        f"<meta name=\"generator\" content=\"{GENERATOR}\">\n")
    parts.append(
        f"<meta name=\"source\" content=\"{esc(state['source'], quote=True)}\">\n")
    parts.append(f"<style>\n{STYLE}\n</style>\n</head>\n<body>\n<main>\n")
    parts.append(f"<h1>{esc(state['title'])}</h1>\n")
    n_routes = len(state["routes"])
    parts.append(
        f"<p class=\"bc-sub\">{n_routes} route group{'s' if n_routes != 1 else ''}"
        " &middot; semantic nav + BreadcrumbList JSON-LD &middot; last crumb"
        " aria-current=\"page\"</p>\n")
    for route in state["routes"]:
        crumbs = [dict(state["home"])] + route["items"]
        parts.append(
            f"<nav class=\"bc-nav\" aria-label=\"{esc(route['label'], quote=True)}\">\n")
        parts.append(
            f"<h2>{esc(route['label'])}</h2>\n<ol class=\"bc\">\n")
        for i, crumb in enumerate(crumbs):
            last = i == len(crumbs) - 1
            if last:
                parts.append(
                    f"<li><span aria-current=\"page\">{esc(crumb['name'])}"
                    "</span></li>\n")
            else:
                parts.append(
                    f"<li><a href=\"{esc(crumb['url'], quote=True)}\">"
                    f"{esc(crumb['name'])}</a></li>\n")
        parts.append("</ol>\n")
        parts.append(
            "<script type=\"application/ld+json\">"
            + jsonld_for(route, state["home"]) + "</script>\n")
        parts.append("</nav>\n")

    if state["findings"]:
        items = "".join(f"<li>{esc(f)}</li>" for f in state["findings"])
        parts.append(
            "<section class=\"bc-findings\"><h2>Findings</h2>"
            f"<ul>{items}</ul></section>\n")
    parts.append("</main>\n</body>\n</html>\n")
    return "".join(parts)


def json_payload(state: dict) -> dict:
    return {
        "schema": SCHEMA + "-render",
        "source": state["source"],
        "rc": state["rc"],
        "title": state["title"],
        "home": state["home"],
        "counts": {
            "routes": len(state["routes"]),
            "crumbs": sum(len(r["items"]) + 1 for r in state["routes"]),
        },
        "findings": state["findings"],
        "routes": state["routes"],
    }


# ------------------------------------------------------------------- CLI


def compute(text: str, source: str, title: str) -> dict:
    text = text.lstrip("\ufeff")
    t = title.strip()
    if not t:
        return {
            "source": source, "rc": 2, "title": title,
            "findings": ["bad_title"], "home": dict(DEFAULT_HOME),
            "routes": [],
        }
    try:
        manifest = json.loads(text)
    except json.JSONDecodeError:
        return {
            "source": source, "rc": 2, "title": t,
            "findings": ["bad_schema"], "home": dict(DEFAULT_HOME),
            "routes": [],
        }
    return validate(manifest, source, t)


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("json_file", help="the routes manifest JSON")
    ap.add_argument("--title", default=None,
                    help="page title (default: the manifest \"title\","
                         " else the file stem)")
    ap.add_argument("--out", help="write the page here (byte parity)")
    ap.add_argument("--format", choices=("html", "json", "both"),
                    default="html")
    ap.add_argument("--report", action="store_true",
                    help="print the envelope JSON to stderr")
    args = ap.parse_args(argv)

    try:
        with open(args.json_file, encoding="utf-8-sig") as f:
            text = f.read()
    except OSError:
        print("file_unreadable", file=sys.stderr)
        return 2
    title = args.title
    if title is None:
        try:
            title = json.loads(text).get("title") or ""
        except (json.JSONDecodeError, AttributeError):
            title = ""
    if not str(title).strip():
        title = os.path.splitext(os.path.basename(args.json_file))[0]
    state = compute(text, args.json_file, str(title))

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
