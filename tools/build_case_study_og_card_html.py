#!/usr/bin/env python3
"""build_case_study_og_card_html.py — case-study OG/Twitter meta + preview-card mockup builder (wave 326).

Pure-stdlib CLI: a case-study manifest JSON
``{"schema": …, "site_name": …, "case_study": {slug, title, summary, url,
image, image_alt, image_width, image_height, metrics, tags, published}}``
-> ONE deterministic single-file HTML document: OpenGraph + Twitter
``<meta>`` rows in FIXED order, a local zero-CDN preview-card mockup, and an
emitted-meta review table with a findings list. NO external CDN, NO wall
clock, NO ``<script>``/``<link>``/``<img>``/``@import``/``url(`` anywhere in
the output (the card image is an aspect-ratio placeholder div, never a tag).

FOURTEEN laws (pinned by test_build_case_study_og_card_html.py):

1.  SCHEMA law — ``schema`` must equal ``l3-portfolio/case-study-og-card-html/v1``;
    non-dict document / schema mismatch / missing ``case_study`` -> rc 2.
2.  SLUG law — ``^[a-z0-9](?:[a-z0-9-]{0,78}[a-z0-9])?$``, else ``slug_invalid``.
3.  TITLE/SUMMARY law — non-blank str; title <= 100, summary <= 200;
    missing/invalid -> ``title_missing``/``title_invalid``/``summary_missing``/``summary_invalid``.
4.  URL/IMAGE law — ``url`` and ``image`` must parse http/https + netloc,
    else ``url_missing``/``url_invalid``/``bad_image``.
5.  DIMENSIONS law — ``image_width``/``image_height`` int (bool rejected)
    1..4096 when present, else ``bad_dimensions`` (dims dropped).
6.  RATIOS law (advisory) — with image + valid dims, w/h outside
    [3/2, 11/5] (the OG 1.91:1 sweet spot band) -> ``ratio_out_of_band`` WARN;
    dims without image -> ``dims_without_image`` WARN; image missing ->
    ``image_missing`` WARN; alt without image -> ``alt_without_image`` WARN.
7.  LIST laws — ``metrics`` list 1..4 x <= 60 chars; ``tags`` list 1..6 x
    <= 24 chars; non-list -> ``bad_metrics``/``bad_tags``; empty/overflow ->
    ``bad_metric_count``/``bad_tag_count``; blank/long item -> ``bad_metric``/``bad_tag``.
8.  DATE law — ``published`` ISO ``YYYY-MM-DD`` via ``datetime.date.fromisoformat``,
    else ``bad_published`` WARN (row omitted).
9.  TWITTER law — explicit ``twitter_card`` in {summary, summary_large_image}
    wins; else derived (image present -> ``summary_large_image``, else
    ``summary``); invalid explicit -> ``twitter_card_invalid`` + derivation.
    ``twitter:title``/``twitter:description``/``twitter:image`` MIRROR the og
    rows so cards never depend on crawler fallback.
10. ORDER law — fixed meta row order: og:title, og:description, og:type,
    og:url, og:image, og:image:alt, og:image:width, og:image:height,
    og:site_name, article:published_time, twitter:card, twitter:title,
    twitter:description, twitter:image. ``og:type`` is the constant
    ``article``. Missing values omit their row entirely.
11. ESCAPE law — ``html.escape(quote=True)`` on every text node AND
    attribute value.
12. ZERO-CDN law — no ``<script``, ``<link``, ``<img``, ``@import``, ``url(``
    in the document (pinned over the rendered output).
13. RC law — 0 clean; 1 violations recorded (document still renders, the
    findings section lists them); 2 structural errors (rc-2 states render "").
14. DETERMINISM law — identical manifest bytes -> identical output sha256;
    the tool NEVER reads the clock.

CLI: ``build_case_study_og_card_html.py manifest.json [--out FILE]
[--format html|json|both] [--report]``. ``--out`` writes the HTML with
stdout byte-parity. ``--report`` prints stderr JSON
``{schema, counts, violations, warnings, html_sha256}``. rc 0/1/2.
Importable: ``compute`` / ``main``.
"""
from __future__ import annotations

import argparse
import datetime
import fractions
import hashlib
import html
import json
import os
import re
import sys
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/case-study-og-card-html/v1"
SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,78}[a-z0-9])?$")
OG_TYPE = "article"
CARD_OK = ("summary", "summary_large_image")
RATIO_LO = fractions.Fraction(3, 2)
RATIO_HI = fractions.Fraction(11, 5)
MAX_TITLE = 100
MAX_SUMMARY = 200
MAX_ALT = 200
MAX_METRIC = 60
MAX_TAG = 24
MAX_METRICS = 4
MAX_TAGS = 6
MAX_DIM = 4096
STRUCTURAL = ("schema_type", "schema_mismatch", "case_study_missing")

_STYLE = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
body {
  margin: 0;
  padding: 8mm;
  font-family: ui-sans-serif, system-ui, "Segoe UI", sans-serif;
  background: #f3f4f6;
  color: #111827;
}
.og-card-page { max-width: 560px; margin: 0 auto; }
.card-mock {
  background: #ffffff; border: 1px solid #d1d5db; border-radius: 8px;
  overflow: hidden;
}
.card-image {
  display: flex; align-items: center; justify-content: center;
  background: #1f2937; color: #f9fafb; font-size: 13px;
  letter-spacing: 0.4px; text-align: center; padding: 4px; overflow: hidden;
}
.card-body { padding: 12px 14px 14px; }
.card-domain {
  margin: 0 0 4px; font-size: 11px; color: #6b7280;
  text-transform: uppercase; letter-spacing: 0.6px;
}
.card-title { margin: 0 0 6px; font-size: 17px; line-height: 1.3; }
.card-summary { margin: 0 0 10px; font-size: 13px; color: #374151; line-height: 1.45; }
.card-metrics, .card-tags {
  list-style: none; display: flex; flex-wrap: wrap; gap: 6px;
  margin: 0 0 8px; padding: 0;
}
.card-metrics li {
  background: #ecfdf5; border: 1px solid #10b981; color: #065f46;
  border-radius: 999px; padding: 2px 8px; font-size: 11px;
}
.card-tags li {
  background: #eef2ff; border: 1px solid #6366f1; color: #3730a3;
  border-radius: 999px; padding: 2px 8px; font-size: 11px;
}
.card-foot { margin: 8px 0 0; font-size: 11px; color: #6b7280; }
.meta-table {
  margin-top: 16px; background: #ffffff; border: 1px solid #d1d5db;
  border-radius: 8px; padding: 12px 14px;
}
.meta-table h2 { font-size: 14px; margin: 0 0 8px; }
.meta-table table { border-collapse: collapse; width: 100%; font-size: 12px; }
.meta-table th, .meta-table td {
  border: 1px solid #e5e7eb; padding: 4px 6px; text-align: left;
  vertical-align: top;
}
.meta-table td:first-child { white-space: nowrap; color: #374151; }
.findings {
  margin-top: 16px; background: #fffbeb; border: 1px solid #f59e0b;
  border-radius: 8px; padding: 12px 14px;
}
.findings h2 { font-size: 14px; margin: 0 0 8px; }
.findings ul { margin: 0; padding-left: 18px; font-size: 12px; }
.findings li { margin-bottom: 2px; }
"""


def _esc(value) -> str:
    return html.escape(str(value), quote=True)


def _text(value, limit: int) -> bool:
    return isinstance(value, str) and value.strip() != "" and len(value) <= limit


def _http_url(value) -> bool:
    if not isinstance(value, str) or value.strip() == "":
        return False
    try:
        parts = urlsplit(value)
    except ValueError:
        return False
    return parts.scheme in ("http", "https") and parts.netloc != ""


def _dim(value) -> bool:
    return (isinstance(value, int) and not isinstance(value, bool)
            and 1 <= value <= MAX_DIM)


def is_iso_date(value) -> bool:
    if not isinstance(value, str):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def display_domain(url: str) -> str:
    try:
        netloc = urlsplit(url).netloc
    except ValueError:
        return ""
    return netloc[4:] if netloc.startswith("www.") else netloc


def compute(document) -> dict:
    """Validate a manifest and build the render state. Never raises."""
    violations: list = []
    warnings: list = []

    def structural(code: str) -> dict:
        state = {
            "schema": SCHEMA, "slug": None, "site_name": None, "domain": "",
            "title": None, "summary": None, "metrics": [], "tags": [],
            "image": None, "image_alt": None, "image_width": None,
            "image_height": None, "published": None, "card": None,
            "rows": [], "violations": [code], "warnings": [],
            "counts": {"meta_rows": 0, "metrics": 0, "tags": 0,
                       "violations": 1, "warnings": 0},
        }
        state["html"] = ""
        state["html_sha256"] = hashlib.sha256(b"").hexdigest()
        return state

    if not isinstance(document, dict):
        return structural("schema_type")
    if document.get("schema") != SCHEMA:
        return structural("schema_mismatch")
    case = document.get("case_study")
    if not isinstance(case, dict):
        return structural("case_study_missing")

    slug_raw = case.get("slug")
    if isinstance(slug_raw, str) and SLUG_RE.match(slug_raw):
        slug = slug_raw
    else:
        violations.append("slug_invalid")
        slug = None

    title_raw = case.get("title")
    if title_raw is None:
        violations.append("title_missing")
        title = None
    elif _text(title_raw, MAX_TITLE):
        title = title_raw
    else:
        violations.append("title_invalid")
        title = None

    summary_raw = case.get("summary")
    if summary_raw is None:
        violations.append("summary_missing")
        summary = None
    elif _text(summary_raw, MAX_SUMMARY):
        summary = summary_raw
    else:
        violations.append("summary_invalid")
        summary = None

    url_raw = case.get("url")
    if url_raw is None:
        violations.append("url_missing")
        url = None
    elif _http_url(url_raw):
        url = url_raw
    else:
        violations.append("url_invalid")
        url = None

    image_raw = case.get("image")
    image = image_raw if (image_raw is not None and _http_url(image_raw)) else None
    if image_raw is not None and image is None:
        violations.append("bad_image")

    width = case.get("image_width")
    height = case.get("image_height")
    dims_bad = any(val is not None and not _dim(val) for val in (width, height))
    if dims_bad:
        violations.append("bad_dimensions")
    if image is not None:
        if dims_bad:
            width = height = None
        elif width is not None and height is not None:
            ratio = fractions.Fraction(width, height)
            if not (RATIO_LO <= ratio <= RATIO_HI):
                warnings.append("ratio_out_of_band")
    else:
        if width is not None or height is not None:
            warnings.append("dims_without_image")
        warnings.append("image_missing")
        width = height = None

    alt_raw = case.get("image_alt")
    image_alt = None
    if alt_raw is not None:
        if _text(alt_raw, MAX_ALT):
            image_alt = alt_raw
        else:
            violations.append("bad_image_alt")
        if image_alt is not None and image is None:
            warnings.append("alt_without_image")

    site_name_raw = document.get("site_name")
    if site_name_raw is None:
        site_name = None
    elif _text(site_name_raw, MAX_SUMMARY):
        site_name = site_name_raw
    else:
        violations.append("bad_site_name")
        site_name = None

    def check_list(raw, list_code, count_code, item_code, item_limit, max_count):
        out = []
        if raw is None:
            return out
        if not isinstance(raw, list):
            violations.append(list_code)
            return out
        if len(raw) == 0 or len(raw) > max_count:
            violations.append(count_code)
        for item in raw:
            if _text(item, item_limit):
                out.append(item)
            else:
                violations.append(item_code)
        return out

    metrics = check_list(case.get("metrics"), "bad_metrics", "bad_metric_count",
                         "bad_metric", MAX_METRIC, MAX_METRICS)
    tags = check_list(case.get("tags"), "bad_tags", "bad_tag_count",
                      "bad_tag", MAX_TAG, MAX_TAGS)

    published_raw = case.get("published")
    published = None
    if published_raw is not None:
        if is_iso_date(published_raw):
            published = published_raw
        else:
            warnings.append("bad_published")

    card_raw = document.get("twitter_card")
    derived = "summary_large_image" if image is not None else "summary"
    if card_raw is None:
        card = derived
    elif card_raw in CARD_OK:
        card = card_raw
    else:
        violations.append("twitter_card_invalid")
        card = derived

    rows = []

    def add(key: str, content) -> None:
        if content is None:
            return
        rows.append({
            "key": key,
            "attr": "name" if key.startswith("twitter:") else "property",
            "content": content if isinstance(content, str) else str(content),
        })

    add("og:title", title)
    add("og:description", summary)
    add("og:type", OG_TYPE)
    add("og:url", url)
    add("og:image", image)
    add("og:image:alt", image_alt)
    add("og:image:width", width)
    add("og:image:height", height)
    add("og:site_name", site_name)
    add("article:published_time", published)
    add("twitter:card", card)
    add("twitter:title", title)
    add("twitter:description", summary)
    add("twitter:image", image)

    state = {
        "schema": SCHEMA,
        "slug": slug,
        "site_name": site_name,
        "domain": display_domain(url) if url is not None else "",
        "title": title,
        "summary": summary,
        "metrics": metrics,
        "tags": tags,
        "image": image,
        "image_alt": image_alt,
        "image_width": width,
        "image_height": height,
        "published": published,
        "card": card,
        "rows": rows,
        "violations": violations,
        "warnings": warnings,
        "counts": {
            "meta_rows": len(rows),
            "metrics": len(metrics),
            "tags": len(tags),
            "violations": len(violations),
            "warnings": len(warnings),
        },
    }
    state["html"] = _document(state)
    state["html_sha256"] = hashlib.sha256(state["html"].encode("utf-8")).hexdigest()
    return state


def _document(state: dict) -> str:
    rows_html = "\n".join(
        '<meta {attr}="{key}" content="{content}">'.format(
            attr=row["attr"], key=_esc(row["key"]), content=_esc(row["content"]))
        for row in state["rows"])

    table_rows = "\n".join(
        '<tr><td>{attr}="{key}"</td><td>{content}</td></tr>'.format(
            attr=row["attr"], key=_esc(row["key"]), content=_esc(row["content"]))
        for row in state["rows"])

    if state["title"]:
        page_title = state["title"]
        if state["site_name"]:
            page_title = page_title + " \u2014 " + state["site_name"]
    elif state["slug"]:
        page_title = state["slug"]
    else:
        page_title = "Case study"

    width = state["image_width"] or 1200
    height = state["image_height"] or 630
    label = state["slug"] or state["domain"] or "case study"

    metrics_html = "".join("<li>{}</li>".format(_esc(m)) for m in state["metrics"])
    tags_html = "".join("<li>#{}</li>".format(_esc(t)) for t in state["tags"])
    metrics_block = (
        '<ul class="card-metrics">{}</ul>'.format(metrics_html)
        if metrics_html else "")
    tags_block = (
        '<ul class="card-tags">{}</ul>'.format(tags_html)
        if tags_html else "")

    foot_parts = []
    if state["site_name"]:
        foot_parts.append(_esc(state["site_name"]))
    if state["published"]:
        foot_parts.append('<time datetime="{}">{}</time>'.format(
            _esc(state["published"]), _esc(state["published"])))
    foot_block = (
        '<p class="card-foot">{}</p>'.format(" \u00b7 ".join(foot_parts))
        if foot_parts else "")

    findings_items = ["<li><strong>violation</strong> {}</li>".format(_esc(v))
                      for v in state["violations"]]
    findings_items += ["<li><strong>warning</strong> {}</li>".format(_esc(w))
                       for w in state["warnings"]]
    findings_block = ""
    if findings_items:
        findings_block = (
            '<section class="findings">\n<h2>Findings</h2>\n<ul>\n{}\n</ul>\n'
            "</section>".format("\n".join(findings_items)))

    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "<title>{}</title>\n"
        "{}\n"
        "<style>{}\n</style>\n"
        "</head>\n"
        "<body>\n"
        '<main class="og-card-page">\n'
        '<section class="card-mock" aria-label="Social preview card mockup">\n'
        '<div class="card-image" style="aspect-ratio: {} / {};">'
        "<span>{}</span></div>\n"
        '<div class="card-body">\n'
        '<p class="card-domain">{}</p>\n'
        '<h2 class="card-title">{}</h2>\n'
        '<p class="card-summary">{}</p>\n'
        "{}\n"
        "{}\n"
        "{}\n"
        "</div>\n"
        "</section>\n"
        '<section class="meta-table">\n'
        "<h2>Emitted meta rows ({})</h2>\n"
        "<table>\n"
        "<thead><tr><th>attribute</th><th>content</th></tr></thead>\n"
        "<tbody>\n{}\n</tbody>\n"
        "</table>\n"
        "</section>\n"
        "{}\n"
        "</main>\n"
        "</body>\n"
        "</html>\n"
    ).format(
        _esc(page_title), rows_html, _STYLE, width, height, _esc(label),
        _esc(state["domain"]), _esc(state["title"] or label),
        _esc(state["summary"] or ""), metrics_block, tags_block, foot_block,
        len(state["rows"]), table_rows, findings_block)


def _json_payload(state: dict) -> dict:
    return {
        "schema": SCHEMA,
        "counts": state["counts"],
        "violations": state["violations"],
        "warnings": state["warnings"],
        "meta_rows": state["rows"],
        "html": state["html"],
        "html_sha256": state["html_sha256"],
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Case-study OG/Twitter meta + zero-CDN preview-card "
                    "mockup builder (wave 326).")
    parser.add_argument("manifest", help="case-study manifest JSON path")
    parser.add_argument("--out", help="write the HTML document to this path "
                                      "(stdout byte-parity)")
    parser.add_argument("--format", choices=("html", "json", "both"),
                        default="html", help="stdout format (default html)")
    parser.add_argument("--report", action="store_true",
                        help="print a stderr JSON summary")
    args = parser.parse_args(argv)

    try:
        with open(args.manifest, "r", encoding="utf-8") as handle:
            document = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        print("rc 2: unreadable manifest: {}".format(exc), file=sys.stderr)
        return 2

    state = compute(document)
    if args.report:
        print(json.dumps({
            "schema": SCHEMA,
            "counts": state["counts"],
            "violations": state["violations"],
            "warnings": state["warnings"],
            "html_sha256": state["html_sha256"],
        }, indent=2), file=sys.stderr)

    if args.format == "json":
        print(json.dumps(_json_payload(state), indent=2))
    else:
        sys.stdout.write(state["html"])
        if args.format == "both":
            print(json.dumps(_json_payload(state), indent=2))

    if args.out:
        out_dir = os.path.dirname(os.path.abspath(args.out))
        if out_dir and not os.path.isdir(out_dir):
            os.makedirs(out_dir, exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(state["html"])

    if state["violations"] and state["violations"][0] in STRUCTURAL:
        return 2
    if state["violations"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
