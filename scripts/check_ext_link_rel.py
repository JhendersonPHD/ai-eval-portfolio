#!/usr/bin/env python3
"""check_ext_link_rel.py — external-link rel-attribute hygiene REPORT.

W337 (mm4, 2026-12-26). Offline stdlib-only, read-only. Walks ``*.html``
under ``--root`` (default ``site``), collects every ``<a>`` whose
``target`` is ``_blank`` (ASCII case-insensitive), and reports the
noopener x noreferrer PAIR hygiene of each — the axis no sibling owns:

  * W107 scripts/check_anchor_rel_noopener.py judges opener-severance
    per-element (N1-N6, M1-M3, J1-J2) over a,b,form,base and scripts.
  * scripts/link_target_rel_audit_cli.py (l3-portfolio/link-target-rel/v1)
    fires a finding whenever the literal ``noopener`` token is absent,
    even if ``noreferrer`` is present (its docstring: noreferrer-only
    fires; the spec says noreferrer severs opener too).
  Neither one CLASSIFIES the pair per anchor, neither catches duplicate
  rel tokens, neither notices non-canonical token casing, and neither
  separates "opener severed, referrer still leaking" from "declared
  protection is malformed". That reporting layer is this CLI.

Laws (schema ``l3-portfolio/ext-link-rel/v1``), one verdict per blank
anchor, first law wins in the order E1 > E2 > A1 > A2 > A3:

  E1 ``blank_neither_keyword``   (finding, rc 1): target=_blank and rel
     carries NEITHER ``noopener`` NOR ``noreferrer`` — missing rel,
     rel="", whitespace-only rel, or rel with other tokens only. Both
     siblings already error here; kept because it is the last-resort
     unsafe class this report must count.
  E2 ``rel_duplicate_token``     (finding, rc 1): rel token multiset has
     a duplicate (``rel="noopener noopener"``) — an authoring defect that
     hides intent and trips strict CSP/HTML-linter baselines. No sibling
     checks it.
  A1 ``noopener_only``           (advisory, rc-neutral): noopener
     declared, noreferrer absent — window.opener is severed but the
     Referer header still names this page to the third-party origin.
     (W107 M2 states the same mechanism for the whole corpus; this CLI
     counts it per anchor so the report can rank pages by leak volume.)
  A2 ``noreferrer_only``         (advisory, rc-neutral): noreferrer
     without the literal noopener token. Spec-safe (noreferrer implies
     noopener, html.spec.whatwg.org/multipage/links.html#link-type-
     no-referrer) yet link_target_rel R1 calls it a finding — this
     report classifies it instead of re-litigating.
  A3 ``rel_token_case``          (advisory, rc-neutral): a rel token
     that is not equal to its own ASCII lowercase (``NoOpener``). Link
     types are ASCII case-insensitive per spec, so the declaration
     works; canonical lowercase is the house style.

Classification ``rel_class`` per blank anchor: both | noopener_only |
noreferrer_only | neither | conflict (rel also carries ``opener`` —
judged by W107 N3/N4, counted here for the report only, never emitted
as this CLI's finding). Anchors whose target is _blank but whose href
is internal/mailto are still audited for rel hygiene (the opener vector
exists for any created context); href scheme is census, not a law.
Non-blank anchors are census only: total ``<a>`` seen, external http(s)
links without any target, blank-count per page.

Exit codes: 0 clean (E-findings == 0), 1 findings present, 2 InputLaw
(missing root / not a directory / zero HTML pages).

Outputs: Markdown on stdout or ``--md-out``, JSON payload via
``--json-out``. Deterministic: pages sorted, anchors in document order,
sorted JSON keys.
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/ext-link-rel/v1"
ERROR_LAWS = ("blank_neither_keyword", "rel_duplicate_token")
ADVISORY_LAWS = ("noopener_only", "noreferrer_only", "rel_token_case")


class _AnchorCollector(HTMLParser):
    """Document-order collector of every <a> start tag's rel hygiene attrs."""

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


def _rel_tokens(rel: Optional[str]) -> List[str]:
    return (rel or "").split()


def _is_blank(target: Optional[str]) -> bool:
    return (target or "").strip().lower() == "_blank"


def _is_external(href: Optional[str]) -> bool:
    if not href:
        return False
    return urlparse(href.strip()).scheme in ("http", "https")


def classify(rel: Optional[str]) -> Tuple[str, List[str], List[str], bool]:
    """(rel_class, tokens, bad_case_tokens, has_dup) for one rel value.

    Tokens are matched ASCII case-insensitively (spec behaviour); the
    canonical-spelling check compares against .lower() only. rel_class:
      neither        no noopener and no noreferrer (may still hold
                     ``opener`` — that is W107 N3's error, and E1 here)
      conflict       a severance keyword AND ``opener`` (W107 N4's error)
      both | noopener_only | noreferrer_only
    """
    toks = _rel_tokens(rel)
    low = [t.lower() for t in toks]
    has_no = "noopener" in low
    has_nr = "noreferrer" in low
    opener = "opener" in low
    if not (has_no or has_nr):
        cls = "neither"
    elif opener:
        cls = "conflict"
    elif has_no and has_nr:
        cls = "both"
    elif has_no:
        cls = "noopener_only"
    else:
        cls = "noreferrer_only"
    bad_case = [t for t in toks if t != t.lower()]
    dup = len(low) != len(set(low))
    return cls, toks, bad_case, dup


def judge_anchor(anchor: Dict[str, Any]) -> Optional[str]:
    """One verdict for a blank anchor, or None when hygiene is clean.

    Precedence E1 > E2 > A1 > A2 > A3; a ``conflict`` rel is deferred to
    W107 N3/N4 (never double-charged) unless the duplicate law also
    applies, which is an authoring defect either way.
    """
    if not _is_blank(anchor.get("target")):
        return None
    cls, _toks, bad_case, dup = classify(anchor.get("rel"))
    if cls == "neither":
        return "blank_neither_keyword"
    if dup:
        return "rel_duplicate_token"
    if cls == "conflict":
        return None
    if cls == "noopener_only":
        return "noopener_only"
    if cls == "noreferrer_only":
        return "noreferrer_only"
    if bad_case:
        return "rel_token_case"
    return None


def audit_page(page: Path, root: Path) -> Dict[str, Any]:
    """One page: census + per-blank-anchor verdicts. Read-only."""
    text = page.read_text(encoding="utf-8", errors="replace")
    parser = _AnchorCollector()
    parser.feed(text)
    records: List[Dict[str, Any]] = []
    external_plain = 0
    for idx, a in enumerate(parser.anchors):
        blank = _is_blank(a.get("target"))
        ext = _is_external(a.get("href"))
        if ext and not (a.get("target") or "").strip():
            external_plain += 1
        if not blank:
            continue
        cls, toks, bad_case, dup = classify(a.get("rel"))
        records.append({
            "idx": idx,
            "href": a.get("href"),
            "rel": a.get("rel"),
            "rel_class": cls,
            "rel_tokens": toks,
            "rel_bad_case": bad_case,
            "rel_duplicate": dup,
            "external": ext,
            "verdict": judge_anchor(a),
        })
    return {"page": str(page.relative_to(root)),
            "anchors": len(parser.anchors),
            "external_plain": external_plain,
            "blank": len(records),
            "blank_records": records}


def summarize(root: Path) -> Dict[str, Any]:
    pages = sorted(p for p in root.rglob("*.html") if p.is_file())
    results = [audit_page(p, root) for p in pages]
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    class_counts: Dict[str, int] = {c: 0 for c in
                                    ("both", "noopener_only",
                                     "noreferrer_only", "neither",
                                     "conflict")}
    blank_total = anchors_total = external_plain_total = 0
    for res in results:
        anchors_total += res["anchors"]
        external_plain_total += res["external_plain"]
        blank_total += res["blank"]
        for rec in res["blank_records"]:
            if rec["rel_class"] in class_counts:
                class_counts[rec["rel_class"]] += 1
            v = rec["verdict"]
            if v in ERROR_LAWS:
                findings.append({"page": res["page"], **rec})
            elif v in ADVISORY_LAWS:
                advisories.append({"page": res["page"], **rec})
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["verdict"]] = by_law.get(f["verdict"], 0) + 1
    by_advisory: Dict[str, int] = {}
    for a in advisories:
        by_advisory[a["verdict"]] = by_advisory.get(a["verdict"], 0) + 1
    return {
        "schema": SCHEMA,
        "root": str(root),
        "summary": {
            "pages": len(pages),
            "anchors": anchors_total,
            "blank_links": blank_total,
            "external_plain_links": external_plain_total,
            "findings": len(findings),
            "advisories": len(advisories),
            "by_law": dict(sorted(by_law.items())),
            "by_advisory": dict(sorted(by_advisory.items())),
            "rel_class": dict(sorted(class_counts.items())),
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
             f"- pages: {s['pages']}  anchors: {s['anchors']}  "
             f"target=_blank: {s['blank_links']}  "
             f"external-no-target: {s['external_plain_links']}",
             f"- findings: {s['findings']}  advisories: {s['advisories']}  "
             f"by_law: {json.dumps(s['by_law'], sort_keys=True)}",
             f"- rel_class: {json.dumps(s['rel_class'], sort_keys=True)}",
             f"- by_advisory: "
             f"{json.dumps(s['by_advisory'], sort_keys=True)}",
             f"- verdict: {'CLEAN' if s['clean'] else 'FINDINGS'}", ""]
    if s["findings"]:
        lines += ["## Findings", "", "|page|idx|law|href|rel|",
                  "|---|---|---|---|---|"]
        for f in payload["findings"]:
            lines.append(f"|{f['page']}|{f['idx']}|{f['verdict']}"
                         f"|{f.get('href') or '-'}|{f.get('rel') or '-'}|")
        lines.append("")
    if payload["advisories"]:
        lines += ["## Advisories (rc-neutral)", ""]
        per_page: Dict[str, List[str]] = {}
        for a in payload["advisories"]:
            per_page.setdefault(a["page"], []).append(a["verdict"])
        ranked = sorted(per_page.items(),
                        key=lambda kv: (-len(kv[1]), kv[0]))
        lines += ["|page|advisory_count|laws|", "|---|---|---|"]
        for page, laws in ranked:
            uniq = ", ".join(sorted(set(laws)))
            lines.append(f"|{page}|{len(laws)}|{uniq}|")
        lines.append("")
    lines += ["## Per-page rollup", "",
              "|page|anchors|blank|ext_no_target|findings|advisories|",
              "|---|---|---|---|---|---|"]
    fmap: Dict[str, int] = {}
    amap: Dict[str, int] = {}
    for f in payload["findings"]:
        fmap[f["page"]] = fmap.get(f["page"], 0) + 1
    for a in payload["advisories"]:
        amap[a["page"]] = amap.get(a["page"], 0) + 1
    for res in payload["pages"]:
        lines.append(f"|{res['page']}|{res['anchors']}|{res['blank']}"
                     f"|{res['external_plain']}"
                     f"|{fmap.get(res['page'], 0)}"
                     f"|{amap.get(res['page'], 0)}|")
    lines.append("")
    return "\n".join(lines)


def _inputlaw(msg: str) -> int:
    print(f"ext-link-rel InputLaw: {msg}", file=sys.stderr)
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

    md = render_md(payload,
                   "External-link rel audit (noopener x noreferrer hygiene)")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    else:
        print(md)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n",
            encoding="utf-8")
    s = payload["summary"]
    print(f"ext-link-rel: pages={s['pages']} anchors={s['anchors']}"
          f" blank={s['blank_links']} findings={s['findings']}"
          f" advisories={s['advisories']}"
          f" rel_class={json.dumps(s['rel_class'], sort_keys=True)}")
    return 0 if s["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
