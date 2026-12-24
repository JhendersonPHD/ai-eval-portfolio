#!/usr/bin/env python3
"""link_target_rel_audit_cli.py — ``target="_blank"`` <-> ``rel="noopener"`` audit.

Read-only stdlib CLI. Scans every ``*.html`` page under ``--root`` for
``<a>`` anchors and flags the ones that open a new tab (``target="_blank"``,
case-insensitive) WITHOUT a ``noopener`` token in ``rel`` — the classic
``window.opener`` security/reverse-tabnabbing rule; every anchor is audited,
in document order.
Laws (one verdict per anchor, first law wins):
  R1 ``blank_missing_noopener``  target="_blank" and ``rel`` tokens lack
     ``noopener`` (rel="" / missing rel / ``noreferrer``-only all fire; the
     mission law is the literal noopener token — modern browsers imply
     noopener for _blank, but the explicit token stays the lint rule).
  A1 ``external_plain``          external http(s) href with NO target at
     all — rc-neutral convention advisory (same-tab external links are a
     style choice, not a defect).

Everything else is ``ok``: internal anchors, ``_self``/``_parent`` targets,
blank+noopener, blank anchors carrying ``noopener`` among extra rel tokens.

Exit codes: 0 clean (findings == 0), 1 findings present, 2 InputLaw
(missing root / root not a directory / zero HTML pages).

Outputs: human Markdown on stdout (or ``--md-out`` file) plus the full JSON
payload (``--json-out``). Schema ``l3-portfolio/link-target-rel/v1``.
Deterministic: pages sorted, anchors in document order, JSON keys sorted.
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/link-target-rel/v1"


class _LinkCollector(HTMLParser):
    """One-pass collector of every ``<a>`` on a page, in document order."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.anchors: List[Dict[str, Any]] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag != "a":
            return
        d = {(k or "").lower(): (v if v is not None else "")
             for k, v in attrs}
        self.anchors.append({"href": d.get("href"),
                             "target": d.get("target"),
                             "rel": d.get("rel")})


def _is_external(href: Optional[str]) -> bool:
    if not href:
        return False
    return urlparse(href.strip()).scheme in ("http", "https")


def _rel_tokens(rel: Optional[str]) -> List[str]:
    return (rel or "").lower().split()


def audit_page(page: Path, root: Path) -> Dict[str, Any]:
    """Audit one HTML page's anchors. Returns the per-page record."""
    collector = _LinkCollector()
    try:
        collector.feed(page.read_text(encoding="utf-8", errors="replace"))
    except OSError as exc:
        return {"page": str(page.relative_to(root)), "error": str(exc),
                "anchors": []}
    records: List[Dict[str, Any]] = []
    blank = 0
    for idx, anchor in enumerate(collector.anchors, start=1):
        href, target, rel = anchor["href"], anchor["target"], anchor["rel"]
        rec: Dict[str, Any] = {"idx": idx, "href": href, "target": target,
                               "rel": rel}
        if (target or "").lower() == "_blank":
            blank += 1
            if "noopener" in _rel_tokens(rel):
                rec["verdict"] = "ok"
            else:
                rec["verdict"] = "blank_missing_noopener"
        elif target is None or target == "":
            if _is_external(href):
                rec["verdict"] = "external_plain"
            else:
                rec["verdict"] = "ok"
        else:
            rec["verdict"] = "ok"  # _self / _parent / custom: no law
        records.append(rec)
    return {"page": str(page.relative_to(root)), "anchors": records,
            "blank_links": blank}


def summarize(root: Path) -> Dict[str, Any]:
    pages = sorted(p for p in root.rglob("*.html") if p.is_file())
    results = [audit_page(p, root) for p in pages]
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    anchors_checked = 0
    blank_links = 0
    for res in results:
        for rec in res["anchors"]:
            anchors_checked += 1
            if rec["verdict"] == "blank_missing_noopener":
                findings.append({"page": res["page"], **rec})
            elif rec["verdict"] == "external_plain":
                advisories.append({"page": res["page"], **rec})
        blank_links += res["blank_links"]
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["verdict"]] = by_law.get(f["verdict"], 0) + 1
    return {
        "schema": SCHEMA,
        "root": str(root),
        "summary": {
            "pages": len(pages),
            "anchors_checked": anchors_checked,
            "blank_links": blank_links,
            "findings": len(findings),
            "advisories": len(advisories),
            "by_law": dict(sorted(by_law.items())),
            "clean": not findings,
        },
        "findings": findings,
        "advisories": advisories,
        "pages": results,
    }


def render_md(payload: Dict[str, Any], title: str) -> str:
    s = payload["summary"]
    lines = [f"# {title}", "",
             f"- schema: `{payload['schema']}`",
             f"- root: `{payload['root']}`",
             f"- pages: {s['pages']}  anchors checked: {s['anchors_checked']}"
             f"  target=_blank: {s['blank_links']}",
             f"- findings: {s['findings']}  advisories: {s['advisories']}"
             f"  by_law: {json.dumps(s['by_law'], sort_keys=True)}",
             f"- verdict: {'CLEAN' if s['clean'] else 'FINDINGS'}", ""]
    if s["findings"]:
        lines += ["## Findings", "",
                  "|page|idx|law|href|rel|",
                  "|---|---|---|---|---|"]
        for f in payload["findings"]:
            lines.append(
                f"|{f['page']}|{f['idx']}|{f['verdict']}"
                f"|{f.get('href') or '-'}|{f.get('rel') or '-'}|")
        lines.append("")
    if payload["advisories"]:
        lines += ["## Advisories (rc-neutral)", ""]
        by_page: Dict[str, List[str]] = {}
        for a in payload["advisories"]:
            by_page.setdefault(a["page"], []).append(a["verdict"])
        for page, laws in by_page.items():
            lines.append(f"- {page}: {', '.join(sorted(set(laws)))}")
        lines.append("")
    lines += ["## Per-page rollup", "",
              "|page|anchors|blank|findings|advisories|",
              "|---|---|---|---|---|"]
    fmap: Dict[str, int] = {}
    amap: Dict[str, int] = {}
    for f in payload["findings"]:
        fmap[f["page"]] = fmap.get(f["page"], 0) + 1
    for a in payload["advisories"]:
        amap[a["page"]] = amap.get(a["page"], 0) + 1
    for res in payload["pages"]:
        lines.append(f"|{res['page']}|{len(res['anchors'])}"
                     f"|{res['blank_links']}|{fmap.get(res['page'], 0)}"
                     f"|{amap.get(res['page'], 0)}|")
    lines.append("")
    return "\n".join(lines)


def _inputlaw(msg: str) -> int:
    print(f"link-target-rel InputLaw: {msg}", file=sys.stderr)
    return 2


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default="site",
                    help="HTML root to scan (default: site)")
    ap.add_argument("--md-out", default=None,
                    help="write the Markdown report here (default: stdout)")
    ap.add_argument("--json-out", default=None,
                    help="write the JSON payload here")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.exists():
        return _inputlaw(f"root missing: {root}")
    if not root.is_dir():
        return _inputlaw(f"root not a directory: {root}")
    payload = summarize(root)
    if payload["summary"]["pages"] == 0:
        return _inputlaw(f"zero HTML pages under {root}")

    md = render_md(payload, "Link target/rel audit (target=_blank vs noopener)")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    else:
        print(md)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n",
            encoding="utf-8")
    s = payload["summary"]
    print(f"link-target-rel: pages={s['pages']} anchors={s['anchors_checked']}"
          f" blank={s['blank_links']} findings={s['findings']}"
          f" advisories={s['advisories']}"
          f" by_law={json.dumps(s['by_law'], sort_keys=True)}")
    return 0 if s["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
