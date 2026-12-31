#!/usr/bin/env python3
"""port_ldjson_required_cli.py — embedded JSON-LD syntax + @type/name gate (W452).

Pure stdlib, offline, read-only, deterministic (no wall clock, no network).
Schema: ``l3-portfolio/ldjson-required/v1``

WHY A NINTH JSON-LD TOOL EXISTS (measured 2026-12-28, not assumed)
-----------------------------------------------------------------
The inner repo already ships eight JSON-LD auditors; the three axes this
directive names — JSON SYNTAX, required ``@type``, required ``name`` — each
fall through a real hole in them:

  * W259 ``scripts/jsonld_required_fields_cli.py`` walks deep, but its name
    law V4 accepts ANY carrier (``name`` OR ``headline`` OR ``text``) for any
    recognized node and EXEMPTS five types wholesale. Proven on this waves
    fixture (scratch/deep.html): a ``VideoObject`` carrying only ``headline``
    passes V4 — yet Googles video doc names ``name`` as one of exactly three
    REQUIRED properties (developers.google.com/search/docs/appearance/
    structured-data/video, fetched live 2026-12-28). The SUBSTITUTION class
    — right node, wrong carrier key — is invisible to every incumbent.
  * W346 ``scripts/check_jsonld_fields.py`` IS type-conditional, but its
    walker is block-root + ``@graph`` only (proven: nodes_seen=1 on a page
    holding 5 nested nodes). Every ``author``/``about``/``mainEntity`` node —
    where the VideoObjects for the 30s explainers will actually live — is
    never reached. Worse, its map requires ``contentUrl`` on VideoObject,
    which Google lists as RECOMMENDED, not required (same live fetch).
  * W263 ``tools/check_jsonld.py`` / W362 ``tools/check_jsonld_required_keys.py``
    check per-type key presence for narrow families; W362 reaches every
    ``@type``-carrying dict, but a node with NO ``@type`` at all is invisible
    to all three (they dispatch on type).
  * ``NaN``/``Infinity`` literals parse under ``json.loads`` and die under
    browser ``JSON.parse``; nothing in the inner repo gates the constant
    grammar (the outer W413 CLI owns that seam for the OUTER corpus only).

This CLI owns the JOIN none of them makes: DEEP traversal x TYPE-CONDITIONAL
carrier law x constant-strict syntax, over one corpus, in one gate.

LAWS
  S1_json_syntax        ERROR. Block body fails strict JSON grammar. Cause is
                        classified (trailing_comma_or_key | single_quotes |
                        unquoted_key_or_trailing_comma | non_rfc_constant |
                        other) with file:line:col of the failure inside the
                        script body. The constant-grammar law (W413 A1 class)
                        is folded in here via parse_constant, so a NaN body
                        is an S1 row, not a silent parse.
  S2_untyped_node       ERROR. A dict that LOOKS like a node (carries a
                        nodeness key: name, headline, title, description,
                        image, url, mainEntity, itemListElement, position,
                        item) but declares no usable ``@type``. Pure
                        containers (@context-only / @graph-only wrappers,
                        bare @id stubs) and entity REFERENCE stubs (@id +
                        name only, no other nodeness key) are skipped.
  S3_type_value_invalid ERROR. ``@type`` present but neither a non-empty
                        string nor a list containing one (number, bool,
                        object, empty string, all-non-string list) — the
                        node expands to no type under JSON-LD 1.1.
  S4_required_carrier_missing ERROR. Per-type carrier law (Google rich-result
                        docs): VideoObject / MediaObject / Person /
                        Organization / Product / Service / Event / Course /
                        WebSite -> ``name``; Article / TechArticle /
                        BlogPosting / NewsArticle -> ``headline``; JobPosting
                        -> ``title``. Absent, null, empty or whitespace-only
                        counts as missing; when the node instead carries
                        ANOTHER mapped carrier (VideoObject with only
                        ``headline``) the row says so — the substitution
                        class W259 V4 cannot see.
  S5_video_required_missing ERROR. VideoObject / MediaObject lacking
                        ``thumbnailUrl`` or ``uploadDate`` (the other two of
                        Googles three required video properties; null or
                        whitespace counts as lacking).
  A1_carrier_not_text   ADVISORY. Required carrier present but not a string
                        (number / list / dict).

Exit: 0 clean | 1 findings (advisories count only with --strict) | 2 input law
(no --root/--page, --root not a dir, --page not a file, zero .html matched).

Usage:
  python3 scripts/port_ldjson_required_cli.py --root scripts/fixtures/port_ldjson_required_cli
  python3 scripts/port_ldjson_required_cli.py --page site/index.html --md --strict
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

SCHEMA = "l3-portfolio/ldjson-required/v1"
TOOL = "port_ldjson_required_cli"
WAVE = 452

# node -> required carrier (Google rich-result docs, live-checked 2026-12-28)
CARRIER_MAP: Dict[str, str] = {
    "VideoObject": "name", "MediaObject": "name",
    "Person": "name", "Organization": "name", "Product": "name",
    "Service": "name", "Event": "name", "Course": "name", "WebSite": "name",
    "Article": "headline", "TechArticle": "headline",
    "BlogPosting": "headline", "NewsArticle": "headline",
    "JobPosting": "title",
}
ALL_CARRIERS = ("name", "headline", "title")
VIDEO_TYPES = ("VideoObject", "MediaObject")
VIDEO_EXTRA = ("thumbnailUrl", "uploadDate")
NODENESS_KEYS = ("name", "headline", "title", "description", "image", "url",
                 "mainEntity", "itemListElement", "position", "item")


def _strict_load(text: str) -> Any:
    """json.loads that rejects RFC 8259 §6-excluded constants."""
    def _no_const(val: str) -> Any:
        raise ValueError(f"non-RFC-8259 constant {val!r}")
    return json.loads(text, parse_constant=_no_const)


def _classify_syntax(msg: str) -> str:
    low = msg.lower()
    if "non-rfc-8259 constant" in low:
        return "non_rfc_constant"
    if "expecting property name enclosed in double quotes" in low:
        return "trailing_comma_or_key"
    if "single quote" in low:
        return "single_quotes"
    if "expecting value" in low:
        return "unquoted_key_or_trailing_comma"
    return "other"


class _LdCollector(HTMLParser):
    """Collect (line, body) for every <script ...application/ld+json> block."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.blocks: List[Tuple[int, str]] = []
        self._cap: Optional[List[str]] = None
        self._cap_line = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag != "script" or self._cap is not None:
            return
        tval = ""
        for k, v in attrs:
            if k and k.lower() == "type" and v:
                tval = v
        if tval.strip().lower() == "application/ld+json":
            self._cap = []
            self._cap_line = self.getpos()[0]

    def handle_data(self, data: str) -> None:
        if self._cap is not None:
            self._cap.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._cap is not None:
            self.blocks.append((self._cap_line, "".join(self._cap)))
            self._cap = None


def extract_blocks(text: str) -> List[Tuple[int, str]]:
    p = _LdCollector()
    try:
        p.feed(text)
        p.close()
    except Exception:
        pass  # an HTMLParser crash is not a JSON finding; census skips it
    return p.blocks


def _types_of(node: Dict[str, Any]) -> Tuple[List[str], bool]:
    """(@type string members, shape_valid). Empty members + valid=False is the
    present-but-garbage case (S3); absent key is valid=True, empty members."""
    if "@type" not in node:
        return [], True
    raw = node["@type"]
    if isinstance(raw, str):
        return ([raw] if raw.strip() else []), bool(raw.strip())
    if isinstance(raw, list):
        strs = [t for t in raw if isinstance(t, str) and t.strip()]
        return strs, bool(strs)
    return [], False


def _is_container(node: Dict[str, Any]) -> bool:
    """Pure JSON-LD wrappers: no payload beyond @context/@graph(/@id)."""
    return set(node) - {"@context", "@graph", "@id"} == set()


def _is_reference_stub(node: Dict[str, Any]) -> bool:
    """Entity link (@id + name/url only) — exemption, not a node."""
    if "@id" not in node:
        return False
    return set(node) <= {"@id", "name", "url"}


def _looks_like_node(node: Dict[str, Any]) -> bool:
    return any(k in node for k in NODENESS_KEYS)


def _carrier_state(node: Dict[str, Any], carrier: str) -> str:
    """missing | empty | non_text | ok"""
    if carrier not in node:
        return "missing"
    v = node[carrier]
    if v is None:
        return "empty"
    if isinstance(v, str):
        return "ok" if v.strip() else "empty"
    return "non_text"


def _walk(node: Any, path: str) -> Iterator[Tuple[str, Dict[str, Any], List[str], bool]]:
    """Yield (json_path, dict, types, type_shape_ok) for every node dict,
    in deterministic sorted-key order."""
    if isinstance(node, dict):
        types, shape_ok = _types_of(node)
        if not _is_container(node) and not _is_reference_stub(node):
            yield path, node, types, shape_ok
        for key in sorted(node):
            yield from _walk(node[key], f"{path}.{key}")
    elif isinstance(node, list):
        for i, item in enumerate(node):
            yield from _walk(item, f"{path}[{i}]")


def _err_pos(message: str) -> Tuple[int, int]:
    m = re.search(r"line (\d+) column (\d+)", message)
    if m:
        return int(m.group(1)), int(m.group(2))
    return 1, 1


def audit_page(path: Path, root: Optional[Path]) -> Tuple[Dict[str, Any], List[Dict[str]]]:
    try:
        rel = str(path.relative_to(root)) if root is not None else str(path)
    except ValueError:
        rel = str(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    rows: List[Dict[str]] = []
    census = {"file": rel, "blocks": 0, "parsed": 0, "nodes": 0,
              "typed": 0, "untyped": 0, "types": {}}
    for bi, (line, body) in enumerate(extract_blocks(text)):
        census["blocks"] += 1
        loc = {"file": rel, "block": bi, "line": line}
        try:
            data = _strict_load(body)
        except ValueError as exc:
            eline, ecol = _err_pos(str(exc))
            rows.append({**loc, "law": "S1", "severity": "error",
                         "cause": _classify_syntax(str(exc)),
                         "detail": str(exc)[:160],
                         "error_line": line + eline - 1, "error_col": ecol})
            continue
        census["parsed"] += 1
        for jpath, node, types, shape_ok in _walk(data, "$"):
            census["nodes"] += 1
            if types:
                census["typed"] += 1
                for t in types:
                    census["types"][t] = census["types"].get(t, 0) + 1
            else:
                census["untyped"] += 1
            if not shape_ok:
                rows.append({**loc, "law": "S3", "severity": "error",
                             "path": jpath,
                             "detail": "@type present but not a non-empty "
                                       "string or list containing one"})
                continue
            if not types:
                if _looks_like_node(node):
                    keys = sorted(k for k in node if k in NODENESS_KEYS)
                    rows.append({**loc, "law": "S2", "severity": "error",
                                 "path": jpath,
                                 "detail": "node-like dict without @type "
                                           f"(carries {', '.join(keys[:4])})"})
                continue
            tset = set(types)
            for carrier in sorted({CARRIER_MAP[t] for t in tset if t in CARRIER_MAP}):
                state = _carrier_state(node, carrier)
                if state == "non_text":
                    rows.append({**loc, "law": "A1", "severity": "advisory",
                                 "path": jpath, "types": sorted(tset),
                                 "detail": f"{carrier} present but not a string"})
                    continue
                if state in ("missing", "empty"):
                    others = [c for c in ALL_CARRIERS if c != carrier
                              and _carrier_state(node, c) in ("ok", "non_text")]
                    note = f" (has {others[0]} only — substitution class)" if others else ""
                    rows.append({**loc, "law": "S4", "severity": "error",
                                 "path": jpath, "types": sorted(tset),
                                 "detail": f"required carrier {carrier} "
                                           f"{state}{note}"})
            if tset & set(VIDEO_TYPES):
                for prop in VIDEO_EXTRA:
                    if _carrier_state(node, prop) in ("missing", "empty"):
                        rows.append({**loc, "law": "S5", "severity": "error",
                                     "path": jpath, "types": sorted(tset),
                                     "detail": f"Google-required {prop} "
                                               f"{'empty' if prop in node else 'absent'}"})
    return census, rows


def discover(args: argparse.Namespace) -> List[Tuple[Path, Optional[Path]]]:
    out: List[Tuple[Path, Optional[Path]]] = []
    seen = set()
    for page in args.page:
        p = Path(page)
        if str(p) not in seen:
            seen.add(str(p))
            out.append((p, None))
    for root in args.root:
        r = Path(root)
        for p in sorted(r.rglob("*.html")):
            if str(p) not in seen:
                seen.add(str(p))
                out.append((p, r))
    return out


def render_md(payload: Dict[str, Any]) -> str:
    c = payload["counts"]
    z = payload["census"]
    ln = [f"# {TOOL} W{WAVE} — {payload['verdict']}", "",
          f"pages {c['pages']} · blocks {z['blocks_total']} · parsed "
          f"{z['parsed_total']} · nodes {z['nodes_total']} (typed "
          f"{z['typed_total']}, untyped {z['untyped_total']}) · errors "
          f"{c['errors']} · advisories {c['advisories']}", "",
          "|file|block|law|path|detail|", "|---|---|---|---|---|"]
    for r in payload["rows"]:
        ln.append(f"|{r['file']}|{r['block']}|{r['law']}|"
                  f"{r.get('path', '-')}|{r['detail']}|")
    if payload["rows_truncated"]:
        ln.append(f"|… {payload['rows_truncated']} more rows|")
    return "\n".join(ln) + "\n"


def run(argv: List[str]) -> Tuple[int, Dict[str, Any]]:
    ap = argparse.ArgumentParser(prog=TOOL)
    ap.add_argument("--root", action="append", default=[],
                    help="directory to scan for *.html (repeatable)")
    ap.add_argument("--page", action="append", default=[],
                    help="explicit .html file (repeatable)")
    ap.add_argument("--md", action="store_true", help="Markdown instead of JSON")
    ap.add_argument("--strict", action="store_true",
                    help="advisories count toward rc 1")
    ap.add_argument("--max-rows", type=int, default=200)
    args = ap.parse_args(argv)

    if not args.root and not args.page:
        return 2, {"tool": TOOL, "error": "no --root/--page given"}
    for root in args.root:
        if not Path(root).is_dir():
            return 2, {"tool": TOOL, "error": f"--root not a directory: {root}"}
    for page in args.page:
        if not Path(page).is_file():
            return 2, {"tool": TOOL, "error": f"--page not a file: {page}"}
    targets = discover(args)
    if not targets:
        return 2, {"tool": TOOL, "error": "zero .html pages matched"}

    all_rows: List[Dict[str]] = []
    censuses: List[Dict[str]] = []
    for p, r in targets:
        cen, rows = audit_page(p, r)
        censuses.append(cen)
        all_rows.extend(rows)

    errors = sum(1 for x in all_rows if x["severity"] == "error")
    advisories = len(all_rows) - errors
    by_law: Dict[str, int] = {}
    for x in all_rows:
        by_law[x["law"]] = by_law.get(x["law"], 0) + 1
    types: Dict[str, int] = {}
    for c in censuses:
        for t, n in c["types"].items():
            types[t] = types.get(t, 0) + n

    payload = {
        "tool": TOOL, "wave": WAVE, "schema": SCHEMA,
        "verdict": "clean" if not all_rows else "findings",
        "counts": {"pages": len(targets), "errors": errors,
                   "advisories": advisories, "by_law": by_law},
        "census": {
            "blocks_total": sum(c["blocks"] for c in censuses),
            "parsed_total": sum(c["parsed"] for c in censuses),
            "nodes_total": sum(c["nodes"] for c in censuses),
            "typed_total": sum(c["typed"] for c in censuses),
            "untyped_total": sum(c["untyped"] for c in censuses),
            "types": dict(sorted(types.items(), key=lambda kv: (-kv[1], kv[0]))),
        },
        "rows": all_rows[: args.max_rows],
        "rows_truncated": max(0, len(all_rows) - args.max_rows),
        "per_page": [{"file": c["file"], "blocks": c["blocks"],
                      "nodes": c["nodes"]} for c in censuses],
    }
    rc = 0 if errors == 0 and (advisories == 0 or not args.strict) else 1
    return rc, payload


def main(argv: Optional[List[str]] = None) -> int:
    effective = sys.argv[1:] if argv is None else argv
    rc, payload = run(effective)
    if payload.get("error"):
        print(f"{TOOL}: {payload['error']}", file=sys.stderr)
        return rc
    print(render_md(payload) if "--md" in effective
          else json.dumps(payload, indent=2, sort_keys=True))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
