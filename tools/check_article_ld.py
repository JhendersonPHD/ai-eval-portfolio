#!/usr/bin/env python3
"""FT5 W367 — portfolio Article/TechArticle JSON-LD validator CLI (HTML -> MD).

Parses every ``<script type="application/ld+json">`` block in an HTML page,
extracts Article/TechArticle nodes (top-level, list, or @graph-nested), and
checks the four recruiter-critical field families — headline, datePublished,
author, image — rendering the audit as Markdown.

Laws (findings, rc-affecting):
  L1  article_node_missing     page has no Article/TechArticle ld+json node
  H1  headline_missing         node has no (non-empty) headline
  H2  headline_oversized       headline > 110 chars (Google truncates ~110)
  D1  date_published_missing   node has no datePublished
  D2  date_published_invalid   datePublished not ISO 8601 (YYYY-MM-DD…)
  U1  author_missing           node has no author
  U2  author_not_named         author is bare text / lacks a Person name
  I1  image_missing            node has no image
  I2  image_not_url            image is not a URL string or list thereof
  J1  ld_json_invalid          an ld+json block does not parse as JSON

Advisory (rc-neutral):
  A1  headline_short           headline < 40 chars — a thin card

Census (9 exact keys): nodes_total, nodes_clean, headline_present,
date_published_valid, author_present, author_named, image_present,
findings, advisories.

Result dict siblings: schema, census, findings, advisories, by_law,
by_code, rc (1 if findings else 0). Exit codes: 0 clean, 1 findings,
2 unreadable file. NO CLOCK — output is byte-stable.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
REPORTS_DIR = REPO_ROOT / "reports"

SCHEMA = "l3-portfolio/article-ld/v1"

ARTICLE_TYPES = ("Article", "TechArticle")

_MAX_HEADLINE_LEN = 110
_MIN_HEADLINE_LEN = 40
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}([Tt ].*)?$")


def _dedup_sorted(items):
    seen = set()
    out = []
    for it in sorted(items, key=lambda d: (d["law"], d["line"],
                                           d["stat"], d["detail"])):
        key = (it["law"], it["line"], it["stat"], it["detail"])
        if key in seen:
            continue
        seen.add(key)
        out.append(it)
    return out


def _stat_snippet(raw):
    raw = raw.strip()
    if len(raw) > 60:
        return raw[:60] + "\u2026"
    return raw


def _as_str(value):
    if value is None:
        return ""
    return value if isinstance(value, str) else str(value)


class _LdCollector(HTMLParser):
    """Collect (start_line, text) for every application/ld+json script."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []
        self._cur = None

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if (tag == "script"
                and (d.get("type") or "").strip().lower()
                == "application/ld+json"):
            self._cur = [self.getpos()[0], []]

    def handle_data(self, data):
        if self._cur is not None:
            self._cur[1].append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self._cur is not None:
            self.blocks.append((self._cur[0], "".join(self._cur[1])))
            self._cur = None


def _node_types(obj):
    t = obj.get("@type")
    if isinstance(t, str):
        return [t]
    if isinstance(t, list):
        return [x for x in t if isinstance(x, str)]
    return []


def _is_article(obj):
    return (isinstance(obj, dict)
            and any(t in ARTICLE_TYPES for t in _node_types(obj)))


def _iter_nodes(parsed):
    """Yield Article/TechArticle dicts, incl. list and @graph nesting."""
    if isinstance(parsed, dict):
        if _is_article(parsed):
            yield parsed
        g = parsed.get("@graph")
        if isinstance(g, list):
            yield from _iter_nodes(g)
    elif isinstance(parsed, list):
        for item in parsed:
            yield from _iter_nodes(item)


def _type_label(node):
    ts = _node_types(node)
    for t in ARTICLE_TYPES:
        if t in ts:
            return t
    return ts[0] if ts else "Article"


def _author_ok(author):
    if isinstance(author, dict):
        return bool(_as_str(author.get("name")).strip())
    if isinstance(author, list) and author:
        return all(isinstance(a, dict) and _as_str(a.get("name")).strip()
                   for a in author)
    return False


def _author_disp(author):
    if isinstance(author, dict):
        name = _as_str(author.get("name")).strip()
        return name or "-"
    if isinstance(author, list) and author:
        names = [_author_disp(a) for a in author]
        return ", ".join(n for n in names if n != "-") or "-"
    if isinstance(author, str) and author.strip():
        return author.strip()
    return "-"


def _image_ok(image):
    if isinstance(image, str):
        return bool(image.strip())
    if isinstance(image, list) and image:
        return all(isinstance(u, str) and u.strip() for u in image)
    return False


def _image_disp(image):
    if isinstance(image, str) and image.strip():
        return image.strip()
    if isinstance(image, list) and image:
        urls = [u.strip() for u in image if isinstance(u, str) and u.strip()]
        return ", ".join(urls) or "-"
    return "-"


def check(text: str) -> dict:
    findings = []
    advisories = []
    nodes = []  # [line, type_label, headline, date, author_disp, image_disp]

    collector = _LdCollector()
    collector.feed(text)
    collector.close()

    node_total = 0
    node_clean = 0
    headline_present = 0
    date_valid = 0
    author_present = 0
    author_named = 0
    image_present = 0

    for ln, raw in collector.blocks:
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            findings.append({
                "law": "ld_json_invalid", "line": ln,
                "stat": _stat_snippet(raw),
                "detail": "ld+json block is not valid JSON",
            })
            continue

        for node in _iter_nodes(parsed):
            node_total += 1
            before = len(findings)

            headline_s = _as_str(node.get("headline")).strip()
            date_s = _as_str(node.get("datePublished")).strip()
            author = node.get("author")
            image = node.get("image")

            if not headline_s:
                findings.append({
                    "law": "headline_missing", "line": ln, "stat": "",
                    "detail": "node has no headline",
                })
            elif len(headline_s) > _MAX_HEADLINE_LEN:
                findings.append({
                    "law": "headline_oversized", "line": ln,
                    "stat": headline_s,
                    "detail": "headline is %d chars (> %d) — Google "
                              "truncates near 110"
                              % (len(headline_s), _MAX_HEADLINE_LEN),
                })

            if not date_s:
                findings.append({
                    "law": "date_published_missing", "line": ln, "stat": "",
                    "detail": "node has no datePublished",
                })
            elif not _DATE_RE.match(date_s):
                findings.append({
                    "law": "date_published_invalid", "line": ln,
                    "stat": date_s,
                    "detail": "datePublished %r is not ISO 8601 "
                              "(YYYY-MM-DD)" % date_s,
                })

            if not author:
                findings.append({
                    "law": "author_missing", "line": ln, "stat": "",
                    "detail": "node has no author",
                })
            elif not _author_ok(author):
                raw_author = (_as_str(author) if not isinstance(author,
                                                               (list, dict))
                              else json.dumps(author))
                findings.append({
                    "law": "author_not_named", "line": ln,
                    "stat": _stat_snippet(raw_author),
                    "detail": "author lacks a Person/Organization name",
                })

            if not image:
                findings.append({
                    "law": "image_missing", "line": ln, "stat": "",
                    "detail": "node has no image",
                })
            elif not _image_ok(image):
                raw_image = (_as_str(image) if not isinstance(image,
                                                              (list, dict))
                             else json.dumps(image))
                findings.append({
                    "law": "image_not_url", "line": ln,
                    "stat": _stat_snippet(raw_image),
                    "detail": "image is not a URL string or list of URLs",
                })

            if headline_s and len(headline_s) < _MIN_HEADLINE_LEN:
                advisories.append({
                    "law": "headline_short", "line": ln, "stat": headline_s,
                    "detail": "headline is %d chars (< %d) — a thin card"
                              % (len(headline_s), _MIN_HEADLINE_LEN),
                })

            hp = bool(headline_s)
            hv = bool(date_s) and bool(_DATE_RE.match(date_s))
            ap = bool(author)
            an = _author_ok(author)
            ip = bool(image) and _image_ok(image)
            headline_present += hp
            date_valid += hv
            author_present += ap
            author_named += an
            image_present += ip
            if (hp and hv and ap and an and ip
                    and len(findings) == before):
                node_clean += 1

            nodes.append([ln, _type_label(node), headline_s or "(no headline)",
                          date_s or "-", _author_disp(author),
                          _image_disp(image)])

    if node_total == 0:
        findings.append({
            "law": "article_node_missing", "line": 1, "stat": "",
            "detail": "page has no Article/TechArticle ld+json node",
        })

    census = {
        "nodes_total": node_total,
        "nodes_clean": node_clean,
        "headline_present": headline_present,
        "date_published_valid": date_valid,
        "author_present": author_present,
        "author_named": author_named,
        "image_present": image_present,
        "findings": len(findings),
        "advisories": len(advisories),
    }

    findings = _dedup_sorted(findings)
    advisories = _dedup_sorted(advisories)

    by_law = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    by_code = {}
    for a in advisories:
        by_code[a["law"]] = by_code.get(a["law"], 0) + 1

    return {
        "schema": SCHEMA,
        "census": census,
        "findings": findings,
        "advisories": advisories,
        "by_law": by_law,
        "by_code": by_code,
        "rc": 1 if findings else 0,
        "_nodes": nodes,
    }


def _clean_payload(result):
    return {k: v for k, v in result.items() if not k.startswith("_")}


def render_md(result: dict, source: str) -> str:
    c = result["census"]
    out = [
        "# Article JSON-LD Audit",
        "",
        "- Source: %s" % source,
        "- Schema: %s" % result["schema"],
        "- Census: nodes_total=%d, nodes_clean=%d, headline_present=%d, "
        "date_published_valid=%d, author_present=%d, author_named=%d, "
        "image_present=%d, findings=%d, advisories=%d"
        % (c["nodes_total"], c["nodes_clean"], c["headline_present"],
           c["date_published_valid"], c["author_present"], c["author_named"],
           c["image_present"], c["findings"], c["advisories"]),
        "",
    ]
    nodes = result.get("_nodes", [])
    out.append("## Nodes")
    out.append("")
    if nodes:
        out.extend("- **%s** @ L%d — %s | %s | author %s | image %s"
                   % (n[1], n[0], n[2], n[3], n[4], n[5])
                   for n in nodes)
    else:
        out.append("- none")
    out.append("")
    out.append("## Findings (laws)")
    out.append("")
    if result["findings"]:
        out.extend("- %s @ L%d%s: %s"
                   % (f["law"], f["line"],
                      (" stat %s" % f["stat"]) if f["stat"] else "",
                      f["detail"])
                   for f in result["findings"])
    else:
        out.append("- none")
    out.append("")
    out.append("## Advisories (rc-neutral)")
    out.append("")
    if result["advisories"]:
        out.extend("- %s @ L%d%s: %s"
                   % (a["law"], a["line"],
                      (" stat %s" % a["stat"]) if a["stat"] else "",
                      a["detail"])
                   for a in result["advisories"])
    else:
        out.append("- none")
    out.append("")
    out.append("Verdict: %d finding(s), %d advisory(ies) - rc %d"
               % (len(result["findings"]), len(result["advisories"]),
                  result["rc"]))
    out.append("")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="check_article_ld.py",
        description="Validate Article/TechArticle JSON-LD headline, "
                    "datePublished, author, and image fields in an HTML "
                    "page, rendering the audit as Markdown (HTML -> MD).")
    ap.add_argument("html_file", help="HTML page to audit")
    ap.add_argument("--json", action="store_true",
                    help="print the full result as JSON on stdout")
    ap.add_argument("--md", action="store_true",
                    help="write reports/article-ld-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary on stdout")
    args = ap.parse_args(argv)

    try:
        text = Path(args.html_file).read_text(encoding="utf-8")
    except OSError as exc:
        print("check_article_ld: %s" % exc, file=sys.stderr)
        return 2

    result = check(text)

    if args.md:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        (REPORTS_DIR / "article-ld-audit.md").write_text(
            render_md(result, args.html_file), encoding="utf-8")
        (REPORTS_DIR / "article-ld-audit.json").write_text(
            json.dumps(_clean_payload(result), indent=2) + "\n",
            encoding="utf-8")

    if args.json:
        print(json.dumps(_clean_payload(result), indent=2))
    elif not args.quiet:
        c = result["census"]
        print("nodes_total=%d nodes_clean=%d headline_present=%d "
              "date_published_valid=%d author_present=%d author_named=%d "
              "image_present=%d findings=%d advisories=%d"
              % (c["nodes_total"], c["nodes_clean"], c["headline_present"],
                 c["date_published_valid"], c["author_present"],
                 c["author_named"], c["image_present"],
                 len(result["findings"]), len(result["advisories"])))
        for f in result["findings"][:40]:
            print("  %s @ L%d%s: %s"
                  % (f["law"], f["line"],
                     (" stat %s" % f["stat"]) if f["stat"] else "",
                     f["detail"]))
        for a in result["advisories"][:40]:
            print("  (advisory) %s @ L%d%s: %s"
                  % (a["law"], a["line"],
                     (" stat %s" % a["stat"]) if a["stat"] else "",
                     a["detail"]))

    return result["rc"]


if __name__ == "__main__":
    raise SystemExit(main())