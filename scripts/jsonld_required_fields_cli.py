#!/usr/bin/env python3
"""jsonld_required_fields_cli.py — JSON-LD required-fields AUDIT (report CLI).

For every local HTML page under ``--root`` (default ``site/``), extract the
``<script type="application/ld+json">`` blocks, parse each with ``json.loads``
(stdlib only, zero network, zero DOM), and walk the parsed tree for NODES:

  node = a dict carrying ``@type`` (recognized node), OR a dict carrying
  ``@id`` / ``name`` / ``headline`` but no ``@type`` (untyped-node shape ->
  V3). Root ``@graph`` wrapper dicts (no @-identity, no name) are containers,
  never nodes. Traversal recurses into every list and dict value, so
  ``@graph`` items, ``itemListElement`` ListItems, ``mainEntity`` Questions,
  and nested ``author`` Person objects are all audited.

Laws:
  V1 ``json_invalid``     block body fails ``json.loads``
  V2 ``context_missing``  no top-level node carries ``@context``
  V3 ``type_missing``     node-ness dict (``@id``/``name``/``headline``)
                          with no ``@type`` — an untyped Thing
  V4 ``name_missing``     recognized node with none of a non-empty ``name``,
                          ``headline`` (Article-family carrier), or ``text``
                          (schema.org Answer carrier), and no exempt type

  EXEMPT types (schema.org defines none of name/headline/text on them):
  ``BreadcrumbList``, ``ListItem`` (item/position instead), ``FAQPage``
  (mainEntity is the required property), ``QuantitativeValue`` /
  ``UnitPriceSpecification`` (unitText/price carry the meaning).
  Article-family titles ride on ``headline`` (schema.org
  Article/TechArticle) and Answer content on ``text`` — accepted as name
  carriers, never a finding.

Outputs a Markdown report (``--md-out``, or stdout when omitted) plus optional
JSON (``--json-out``). Deterministic: pages sorted, blocks in document order,
nodes in traversal order; byte-identical across runs.

rc: 0 clean | 1 findings | 2 InputLaw (root missing / not a dir / zero pages).
Schema: ``l3-portfolio/jsonld-required-fields/v1``
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/jsonld-required-fields/v1"
EXEMPT_TYPES = frozenset({"BreadcrumbList", "ListItem", "FAQPage",
                          "QuantitativeValue", "UnitPriceSpecification"})
_NODENESS_KEYS = ("@id", "name", "headline")


class _LdJsonCollector(HTMLParser):
    """One-pass collector of <script type="application/ld+json"> bodies."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.blocks: List[str] = []
        self._in_ld = False
        self._buf: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag != "script":
            return
        a = dict(attrs)
        if (a.get("type") or "").strip().lower() == "application/ld+json":
            self._in_ld = True
            self._buf = []

    def handle_data(self, data: str) -> None:
        if self._in_ld:
            self._buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._in_ld:
            self.blocks.append("".join(self._buf))
            self._in_ld = False
            self._buf = []


def _types_of(node: Dict[str, Any]) -> List[str]:
    t = node.get("@type")
    if isinstance(t, str):
        return [t] if t.strip() else []
    if isinstance(t, list):
        return [x for x in t if isinstance(x, str) and x.strip()]
    if isinstance(t, dict):
        v = t.get("@value")
        return [v] if isinstance(v, str) and v.strip() else []
    return []


def _text_of(node: Dict[str, Any], key: str) -> Optional[str]:
    v = node.get(key)
    if isinstance(v, str) and v.strip():
        return v
    if isinstance(v, dict):
        w = v.get("@value")
        if isinstance(w, str) and w.strip():
            return w
    return None


def _is_exempt(node: Dict[str, Any]) -> bool:
    return any(t in EXEMPT_TYPES for t in _types_of(node))


def _walk(obj: Any, path: str, out: List[Tuple[str, Dict[str, Any]]]) -> None:
    """Collect nodes: (node_path, node_dict), document/traversal order."""
    if isinstance(obj, list):
        for i, x in enumerate(obj):
            _walk(x, f"{path}[{i}]", out)
        return
    if not isinstance(obj, dict):
        return
    has_type = bool(_types_of(obj))
    nodey = has_type or any(k in obj for k in _NODENESS_KEYS)
    if nodey:
        out.append((path or "$", obj))
    for k, v in obj.items():
        if k == "@context":
            continue
        _walk(v, f"{path}.{k}" if path else k, out)


def _root_context_ok(data: Any) -> bool:
    tops = data if isinstance(data, list) else [data]
    return any(isinstance(n, dict) and n.get("@context") for n in tops)


def audit_block(page: str, bi: int, body: str,
                findings: List[Dict[str, Any]]) -> Tuple[Optional[Any], int]:
    """Audit one ld+json block; returns (parsed data or None, node count)."""
    try:
        data = json.loads(body)
    except (json.JSONDecodeError, ValueError) as exc:
        findings.append({"page": page, "block": bi, "law": "json_invalid",
                         "type": None, "path": None,
                         "detail": str(exc)[:120]})
        return None, 0
    nodes: List[Tuple[str, Dict[str, Any]]] = []
    _walk(data, "$", nodes)
    if not _root_context_ok(data):
        findings.append({"page": page, "block": bi, "law": "context_missing",
                         "type": None, "path": "$",
                         "detail": "no @context on any top-level node"})
    for npath, node in nodes:
        types = _types_of(node)
        if not types:
            findings.append({"page": page, "block": bi,
                             "law": "type_missing", "type": None,
                             "path": npath,
                             "detail": "node-ness keys without @type"})
            continue
        if _is_exempt(node):
            continue
        carriers = (_text_of(node, "name"), _text_of(node, "headline"),
                    _text_of(node, "text"))
        if all(c is None for c in carriers):
            findings.append({"page": page, "block": bi,
                             "law": "name_missing",
                             "type": types[0], "path": npath,
                             "detail": "no name/headline/text carrier"})
    return data, len(nodes)


def audit_page(root: Path, page: Path) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    rel = str(page.relative_to(root))
    html = page.read_text(encoding="utf-8", errors="replace")
    col = _LdJsonCollector()
    col.feed(html)
    col.close()
    findings: List[Dict[str, Any]] = []
    blocks = 0
    nodes = 0
    for bi, body in enumerate(col.blocks):
        blocks += 1
        _, n = audit_block(rel, bi, body, findings)
        nodes += n
    rec = {"page": rel, "blocks": blocks, "nodes": nodes,
           "findings_by_law": _law_counts(findings)}
    return rec, findings


def _law_counts(findings: List[Dict[str, Any]]) -> Dict[str, int]:
    c: Dict[str, int] = {}
    for f in findings:
        c[f["law"]] = c.get(f["law"], 0) + 1
    return c


def summarize(root: Path) -> Dict[str, Any]:
    pages = sorted(p for p in root.rglob("*.html") if p.is_file())
    page_recs: List[Dict[str, Any]] = []
    all_findings: List[Dict[str, Any]] = []
    for p in pages:
        rec, fs = audit_page(root, p)
        page_recs.append(rec)
        all_findings.extend(fs)
    by_law = _law_counts(all_findings)
    return {
        "schema": SCHEMA,
        "root": str(root),
        "pages": page_recs,
        "findings": all_findings,
        "summary": {
            "pages": len(page_recs),
            "blocks": sum(r["blocks"] for r in page_recs),
            "nodes": sum(r["nodes"] for r in page_recs),
            "findings": len(all_findings),
            "by_law": by_law,
            "clean": len(all_findings) == 0,
        },
    }


def render_md(payload: Dict[str, Any], title: str) -> str:
    s = payload["summary"]
    lines = [f"# {title}", "",
             f"- schema: `{payload['schema']}`",
             f"- root: `{payload['root']}`",
             f"- pages: {s['pages']}  ld+json blocks: {s['blocks']}"
             f"  nodes audited: {s['nodes']}",
             f"- findings: {s['findings']}"
             f"  by_law: {json.dumps(s['by_law'], sort_keys=True)}",
             f"- verdict: {'CLEAN' if s['clean'] else 'FINDINGS'}",
             f"- exempt types (no name/headline carrier):"
             f" {', '.join(sorted(EXEMPT_TYPES))}", ""]
    if s["findings"]:
        lines += ["## Findings", "",
                  "|page|block|law|type|path|detail|",
                  "|---|---|---|---|---|---|"]
        for f in payload["findings"]:
            lines.append(
                f"|{f['page']}|{f['block']}|{f['law']}|{f['type'] or '-'}"
                f"|{f['path'] or '-'}|{f['detail']}|")
        lines.append("")
    lines += ["## Per-page rollup", "",
              "|page|blocks|nodes|findings|",
              "|---|---|---|---|"]
    fmap: Dict[str, int] = {}
    for f in payload["findings"]:
        fmap[f["page"]] = fmap.get(f["page"], 0) + 1
    for rec in payload["pages"]:
        lines.append(f"|{rec['page']}|{rec['blocks']}|{rec['nodes']}"
                     f"|{fmap.get(rec['page'], 0)}|")
    lines.append("")
    return "\n".join(lines)


def _inputlaw(msg: str) -> int:
    print(f"jsonld-required-fields InputLaw: {msg}", file=sys.stderr)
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
    try:
        payload = summarize(root)
    except FileNotFoundError as exc:
        return _inputlaw(str(exc))
    if payload["summary"]["pages"] == 0:
        return _inputlaw(f"zero HTML pages under {root}")

    md = render_md(payload, "JSON-LD required-fields audit")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    else:
        print(md)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n",
            encoding="utf-8")
    s = payload["summary"]
    print(f"jsonld-required-fields: pages={s['pages']} blocks={s['blocks']}"
          f" nodes={s['nodes']} findings={s['findings']}"
          f" by_law={json.dumps(s['by_law'], sort_keys=True)}",
          file=sys.stderr)
    return 0 if s["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
