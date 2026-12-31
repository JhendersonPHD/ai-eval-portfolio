#!/usr/bin/env python3
"""svg_aria_label_audit_cli.py — inline-SVG accessible-declaration AUDIT
(HTML -> per-page rollup MD + JSON).

Read-only stdlib CLI. Every inline ``<svg>`` in every local HTML page under
--root (default ``site``, glob ``**/*.html``) must declare ONE of the
accessible shapes the portfolio charts ship:

  NAMED        a non-empty ``<title>`` descendant, a non-empty
               ``aria-label``, or an ``aria-labelledby`` that resolves to
               non-empty text on the page. ``role="img"`` + a name is the
               canonical chart shape; the name sources are what announce.
  DECORATIVE   ``aria-hidden="true"`` or ``role="presentation"``/``"none"``
               — removed from the accessibility tree; legal for ornament.
  UNDECLARED   none of the above -> violation ``undeclared_svg``.
  ROLE-IMG-UNNAMED  ``role="img"`` with no name source at all ->
               violation ``role_img_unnamed`` (announces nothing useful).

Advisory (never changes rc): ``hidden_and_role`` — ``aria-hidden="true"``
together with ``role="img"``: contradictory intent, recorded not failed
(W175 A1 precedent).

WHY THIS CLI EXISTS (divergence stated, not implied)
----------------------------------------------------
* ``scripts/check_inline_svg_a11y.py`` (W175) owns the PER-ELEMENT S1/S2/S3
  law set over ``site/**/*.html`` with per-element findings.
* ``tools/check_svg_a11y.py`` (W352) owns the same law set over explicit
  file arguments.
* THIS module owns the PER-PAGE ROLLUP: one row per page (svgs / named /
  decorative / violations by kind) consolidated into a dated census —
  the coverage view the 24/7 mission needs ("which pages ship unnamed
  inline SVGs?"). Element-level re-derivation is deliberately NOT here.

Parser: ``html.parser`` one pass (no DOM, no JS, no CSS). Nested ``<svg>``
blocks are tracked by depth; a ``<title>`` inside any open svg counts for
the OUTERMOST open svg (charts wrap titles in defs/groups). ``id`` -> text
map is page-level for ``aria-labelledby`` resolution.

Exit codes: 0 = zero violations, 1 = violations, 2 = InputLaw (root
missing / not a dir / zero html pages). Deterministic: pages sorted by
path, elements in document order; zero clock.

Payload schema: l3-portfolio/svg-aria-label-audit/v1
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/svg-aria-label-audit/v1"
ROLE_NAMES = {"img", "graphics-document", "graphics-symbol"}
ROLE_DECOR = {"presentation", "none"}


class _SvgCollector(HTMLParser):
    """One-pass collector: svg records + page-level id->text map."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.svgs = []            # [{attrs, line, titles}] document order
        self.id_texts = {}        # id -> concatenated text (page-level)
        self._svg_stack = []      # open svg records (nesting by depth)
        self._open_ids = []       # [tag, id, textbuf] for labelledby
        self._title_depth = 0     # >0 while inside a <title> in an svg

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "svg":
            self._svg_stack.append({"attrs": a,
                                    "line": self.getpos()[0],
                                    "titles": []})
        if tag == "title" and self._svg_stack:
            self._title_depth += 1
        if "id" in a:
            self._open_ids.append([tag, a["id"], []])

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag == "title" and self._title_depth > 0:
            self._title_depth -= 1
        if tag == "svg" and self._svg_stack:
            self.svgs.append(self._svg_stack.pop())
        if self._open_ids and self._open_ids[-1][0] == tag:
            entry = self._open_ids.pop()
            text = "".join(entry[2]).strip()
            if text:
                prev = self.id_texts.get(entry[1], "")
                self.id_texts[entry[1]] = (prev + " " + text).strip()
            elif entry[1] not in self.id_texts:
                self.id_texts[entry[1]] = ""

    def handle_data(self, data):
        if self._title_depth and self._svg_stack:
            self._svg_stack[-1]["titles"].append(data)
        for entry in self._open_ids:
            entry[2].append(data)


def _name_of(attrs, titles, id_texts):
    """Resolve the accessible name; return (name, source|None, declared)."""
    label = attrs.get("aria-label")
    if label and label.strip():
        return label.strip(), "aria-label", True
    labelledby = attrs.get("aria-labelledby")
    if labelledby:
        parts = [id_texts.get(i, "").strip() for i in labelledby.split()]
        joined = " ".join(p for p in parts if p).strip()
        if joined:
            return joined, "aria-labelledby", True
        return "", "labelledby-dangling", (labelledby is not None)
    title = " ".join(t for t in titles if t and t.strip()).strip()
    if title:
        return title, "title", True
    return "", None, False


def verdict(svg, id_texts):
    """Return (verdict, violation|None, advisory|None, name_source)."""
    attrs = svg["attrs"]
    role = (attrs.get("role") or "").strip().lower()
    hidden = (attrs.get("aria-hidden") or "").strip().lower() == "true"
    name, source, declared = _name_of(attrs, svg["titles"], id_texts)
    advisory = "hidden_and_role" if hidden and role == "img" else None
    if hidden or role in ROLE_DECOR:
        return "decorative", None, advisory, source
    if role in ROLE_NAMES:
        if name:
            return "named", None, advisory, source
        return "violation", "role_img_unnamed", advisory, source
    if name:
        return "named", None, advisory, source
    if attrs.get("aria-label") is not None or attrs.get("aria-labelledby"):
        return "violation", "name_empty_or_dangling", advisory, source
    return "violation", "undeclared_svg", advisory, None


def audit_page(path: Path):
    collector = _SvgCollector()
    try:
        collector.feed(path.read_text(encoding="utf-8"))
        collector.close()
    except (OSError, UnicodeDecodeError):
        return {"page": str(path), "svgs": 0, "named": 0, "decorative": 0,
                "violations": {}, "advisories": 0, "readable": False}
    records = []
    for svg in collector.svgs:
        v, viol, adv, src = verdict(svg, collector.id_texts)
        records.append({"verdict": v, "violation": viol, "advisory": adv,
                        "name_source": src, "line": svg["line"]})
    viols = {}
    for r in records:
        if r["violation"]:
            viols[r["violation"]] = viols.get(r["violation"], 0) + 1
    return {"page": str(path), "svgs": len(records),
            "named": sum(1 for r in records if r["verdict"] == "named"),
            "decorative": sum(1 for r in records
                              if r["verdict"] == "decorative"),
            "violations": viols,
            "advisories": sum(1 for r in records if r["advisory"]),
            "readable": True}


def summarize(paths) -> dict:
    results = [audit_page(p) for p in sorted(paths)]
    return {"schema": SCHEMA, "pages": len(results),
            "svgs": sum(r["svgs"] for r in results),
            "named": sum(r["named"] for r in results),
            "decorative": sum(r["decorative"] for r in results),
            "violations": sum(sum(r["violations"].values())
                              for r in results),
            "advisories": sum(r["advisories"] for r in results),
            "results": results}


def render_md(summary: dict, title: str) -> str:
    lines = [f"# {title}", "",
             f"Schema `{summary['schema']}` — {summary['pages']} page(s), "
             f"{summary['svgs']} inline svg(s): {summary['named']} named, "
             f"{summary['decorative']} decorative, "
             f"**{summary['violations']} violation(s)**, "
             f"{summary['advisories']} advisory(ies).", "",
             "| page | svgs | named | decorative | violations |",
             "|---|---:|---:|---:|---|"]
    for r in summary["results"]:
        v = ", ".join(f"{k}×{n}" for k, n in sorted(r["violations"].items()))
        lines.append(f"| {r['page']} | {r['svgs']} | {r['named']} | "
                     f"{r['decorative']} | {v or '—'} |")
    lines += ["",
              "Law: NAMED (non-empty title / aria-label / resolving "
              "aria-labelledby) or DECORATIVE (aria-hidden=true / "
              "role=presentation|none); violations `undeclared_svg` / "
              "`role_img_unnamed` / `name_empty_or_dangling`. Advisory "
              "`hidden_and_role` never fails rc.", ""]
    return "\n".join(lines)


def _inputlaw(msg: str):
    print(f"svg-aria-label-audit InputLaw: {msg}", file=sys.stderr)
    return 2


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default="site",
                    help="directory to sweep for **/*.html (default: site)")
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.exists():
        return _inputlaw(f"root missing: {root}")
    if not root.is_dir():
        return _inputlaw(f"root not a directory: {root}")
    paths = sorted(root.rglob("*.html"))
    if not paths:
        return _inputlaw(f"zero html pages under {root}")

    summary = summarize(paths)
    rc = 0 if summary["violations"] == 0 else 1
    md = render_md(summary, f"Inline SVG aria-label audit — {root}")
    js = json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(js, encoding="utf-8")
    if args.md_out is None and args.json_out is None:
        print(md, end="")
        print()
        print(js, end="")
    print(f"svg-aria-label-audit: {summary['pages']} page(s), "
          f"{summary['svgs']} svg(s), {summary['violations']} violation(s), "
          f"rc={rc}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
