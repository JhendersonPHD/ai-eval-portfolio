#!/usr/bin/env python3
"""W372 (mm4, 2026-12-26) — SVG description REACHABILITY linter.

Nine sibling CLIs in this lane grade SVG naming and they all stop at
PRESENCE: ``check_svg_charts.py`` reports ``missing_desc``/``empty_desc`` for
standalone files, ``check_svg_a11y_labels.py`` (W114) raises A3
``svg_missing_desc``, ``check_inline_svg_a11y.py`` (W175) grades inline
role/name, ``check_svg_title_accessibility.py`` (W209) compares NAME sources.
None of them mentions ``aria-describedby`` at all (verified: 0 hits across all
nine). A ``<desc>`` that exists but is never wired is dead text: it renders
nothing, and no assistive technology reads it, because the SVG accessibility
model exposes ``<desc>`` to AT only through an ``id`` + ``aria-describedby``
reference (or a host ``<img alt>``, out of scope here).

This linter asks the reachability question instead: is the long description
the author wrote actually connected to the graphic, and does every
``aria-describedby`` on an SVG resolve to real text?

FAIL (rc 1):
  D1 orphan_desc        a non-empty ``<desc>`` child of an SVG root that no
                        ``aria-describedby`` in the document references —
                        either the desc has no ``id``, or its ``id`` is never
                        cited. Dead accessibility text. A desc cited only by
                        ``aria-labelledby`` is NOT an orphan (it does reach
                        AT); D3 reports that misuse instead, so one file
                        yields one finding, not two.
  D2 dangling_describedby
                        an SVG's ``aria-describedby`` names an id that does not
                        exist in the document, or exists with empty text.
  D3 desc_used_as_name  the SVG names itself from its ``<desc>`` (via
                        ``aria-labelledby``) or the desc text is identical to
                        the ``<title>`` text — a description is not a name;
                        AT announces it twice and the real name is lost.
  D4 role_img_unnamed   ``role="img"`` declared, no ``aria-hidden``, and no
                        accessible name (no aria-label, no resolvable
                        aria-labelledby, no non-empty ``<title>`` child).
                        The author declared image semantics and supplied no
                        name. NOTE: W175 S2 is the inline-HTML twin of this
                        law; the census key ``overlap_w175_s2`` counts the
                        inline cases so a CI gate can dedupe.

ADVISORY (rc-neutral):
  A1 desc_on_unnamed_root     a wired desc on an SVG with no role and no name
                              — the description has no anchor to hang off.
  A2 describedby_non_desc     ``aria-describedby`` resolves to a non-``<desc>``
                              element (a ``<p>``, a ``<span>``): legal, census
                              only, but usually a sign the desc element was
                              meant to be used.
  A3 duplicate_desc_text      two SVG roots share byte-identical desc text
                              after whitespace collapse.
  A4 aria_hidden_with_desc    an ``aria-hidden`` SVG still carries desc text —
                              hidden from AT, so the text is unreachable by
                              construction (W195 owns the contradiction law;
                              census here).
  A5 desc_used_as_name (standalone only)
                              D3 downgraded. A bare ``.svg`` FILE is normally
                              embedded with ``<img src>``, which renders the
                              internal markup inert and makes the host ``alt``
                              the accessible name, so the misuse is latent
                              rather than live. Inline in HTML it stays D3.

Scope: inline ``<svg>`` roots in ``.html``/``.htm``, and standalone ``.svg``
files (root element). ``<title>``/``<desc>`` are read as DIRECT children of the
root, per SVG's own model (a descendant title belongs to the innermost
ancestor svg). SVG inside ``<img src>`` is a different contract and out of
scope; ``script``/``style``/``noscript``/``template``/``textarea`` interiors are
ignored.

rc law: 0 clean (advisories allowed), 1 any FAIL, 2 bad invocation /
unreadable input. Deterministic: findings sorted by (file, line, law).

Usage:
    check_svg_desc_a11y.py PATH [PATH ...]
        [--format md|json] [--out FILE] [--quiet]
PATHs are files or directories (directories expand to *.html, *.htm, *.svg).
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/check-svg-desc-a11y/v1"

_IGNORE = {"script", "style", "noscript", "template", "textarea"}
_VOID = {"img", "br", "hr", "meta", "link", "input", "source", "wbr",
         "col", "base", "area", "track", "param", "use", "path", "rect",
         "circle", "ellipse", "line", "polyline", "polygon", "stop",
         "image", "feGaussianBlur", "feOffset", "feBlend", "feColorMatrix"}


def _norm(text: str) -> str:
    return " ".join(text.split())


def _casefold(text: str) -> str:
    return _norm(text).casefold()


class _Node:
    __slots__ = ("tag", "attrs", "line", "parent", "kids", "text", "ignore")

    def __init__(self, tag, attrs, line, parent, ignore):
        self.tag = tag
        self.attrs = dict(attrs)
        self.line = line
        self.parent = parent
        self.kids: list[_Node] = []
        self.text: list[str] = []
        self.ignore = ignore


class _Tree(HTMLParser):
    """Element tree with per-node descendant text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node("#doc", [], 0, None, False)
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        ignore = self.cur.ignore or tag in _IGNORE
        node = _Node(tag, attrs, self.getpos()[0], self.cur, ignore)
        self.cur.kids.append(node)
        if tag not in _VOID:
            self.cur = node

    def handle_startendtag(self, tag, attrs):
        ignore = self.cur.ignore or tag in _IGNORE
        self.cur.kids.append(_Node(tag, attrs, self.getpos()[0], self.cur, ignore))

    def handle_endtag(self, tag):
        n = self.cur
        while n is not self.root and n.tag != tag:
            n = n.parent
        if n is not self.root:
            self.cur = n.parent

    def handle_data(self, data):
        n = self.cur
        while n is not self.root:
            n.text.append(data)
            n = n.parent


def _walk(node: _Node):
    yield node
    for k in node.kids:
        yield from _walk(k)


def _direct_child(node: _Node, tag: str) -> _Node | None:
    for k in node.kids:
        if k.tag == tag and not k.ignore:
            return k
    return None


def _refs(value: str) -> list[str]:
    return [t for t in (value or "").split() if t]


def audit_text(text: str, standalone: bool = False) -> dict:
    """Findings + census for one document.

    ``standalone`` marks a bare ``.svg`` file: such files are normally
    embedded via ``<img src>``, which makes their internal markup inert,
    so D3 drops to the A5 advisory there while staying a FAIL inline.
    """
    tp = _Tree()
    tp.feed(text)
    tp.close()

    # id -> (node) for aria-describedby / aria-labelledby resolution
    by_id: dict[str, _Node] = {}
    for n in _walk(tp.root):
        if n.ignore:
            continue
        i = n.attrs.get("id")
        if i and i not in by_id:
            by_id[i] = n

    cited_describedby: set[str] = set()
    cited_labelledby: set[str] = set()
    for n in _walk(tp.root):
        if n.ignore:
            continue
        cited_describedby.update(_refs(n.attrs.get("aria-describedby", "")))
        cited_labelledby.update(_refs(n.attrs.get("aria-labelledby", "")))

    svgs = [n for n in _walk(tp.root) if n.tag == "svg" and not n.ignore]
    findings: list[dict] = []
    census = {
        "svg_total": len(svgs),
        "role_img_total": 0,
        "aria_hidden_total": 0,
        "named_total": 0,
        "desc_present": 0,
        "desc_wired": 0,
        "describedby_total": 0,
        "overlap_w175_s2": 0,
    }
    desc_texts: dict[str, list[int]] = {}

    for svg in svgs:
        attrs = svg.attrs
        role = (attrs.get("role") or "").strip().lower()
        hidden = (attrs.get("aria-hidden") or "").strip().lower() == "true"
        census["aria_hidden_total"] += hidden
        if role == "img":
            census["role_img_total"] += 1

        title_el = _direct_child(svg, "title")
        desc_el = _direct_child(svg, "desc")
        title_text = _norm("".join(title_el.text)) if title_el else ""
        desc_text = _norm("".join(desc_el.text)) if desc_el else ""
        desc_id = (desc_el.attrs.get("id") or "").strip() if desc_el else ""

        label = _norm(attrs.get("aria-label") or "")
        labelledby = _refs(attrs.get("aria-labelledby", ""))
        describedby = _refs(attrs.get("aria-describedby", ""))
        census["describedby_total"] += len(describedby)

        # accessible name
        name = label
        if not name and title_text:
            name = title_text
        if not name and labelledby:
            name = " ".join(_norm("".join(by_id[r].text)) for r in labelledby
                            if r in by_id)
        named = bool(name.strip())
        if named:
            census["named_total"] += 1

        # ---- D4: role=img with no name and not hidden
        if role == "img" and not hidden and not named:
            census["overlap_w175_s2"] += 1
            findings.append({
                "law": "D4", "kind": "role_img_unnamed", "line": svg.line,
                "detail": 'role="img" declared with no aria-label, no '
                          "resolvable aria-labelledby and no non-empty "
                          "<title> child — AT announces an unnamed image",
            })

        # ---- D2: dangling aria-describedby
        for ref in describedby:
            target = by_id.get(ref)
            if target is None:
                findings.append({
                    "law": "D2", "kind": "dangling_describedby",
                    "line": svg.line,
                    "detail": f'aria-describedby="{ref}" names an id that does '
                              "not exist in this document",
                })
            elif not _norm("".join(target.text)):
                findings.append({
                    "law": "D2", "kind": "empty_describedby_target",
                    "line": svg.line,
                    "detail": f'aria-describedby="{ref}" resolves to an '
                              "element with no text",
                })

        # ---- D1 / A1 / A4: the desc element itself
        if desc_el is not None and desc_text:
            census["desc_present"] += 1
            wired = bool(desc_id) and desc_id in cited_describedby
            # A desc cited by aria-labelledby DOES reach AT (as the name),
            # so it is not an orphan; D3 below reports the misuse. Reporting
            # both would double-count one fact per file.
            named_by_desc = bool(desc_id) and desc_id in cited_labelledby
            if wired:
                census["desc_wired"] += 1
            if hidden:
                findings.append({
                    "law": "A4", "kind": "aria_hidden_with_desc",
                    "line": desc_el.line,
                    "detail": "aria-hidden SVG carries desc text — unreachable "
                              "by construction (W195 owns the contradiction)",
                })
            elif not wired and not named_by_desc:
                why = ("the <desc> has no id" if not desc_id
                       else f'id "{desc_id}" is never cited by any '
                            "aria-describedby in this document")
                findings.append({
                    "law": "D1", "kind": "orphan_desc", "line": desc_el.line,
                    "detail": f"non-empty <desc> is not wired to the graphic: "
                              f"{why} — AT never reads it",
                })
            if not hidden and not named and not role:
                findings.append({
                    "law": "A1", "kind": "desc_on_unnamed_root",
                    "line": svg.line,
                    "detail": "SVG has no role and no accessible name, so the "
                              "description has no anchor to hang off",
                })

            # ---- D3: desc doubling as the name
            # A standalone .svg file is usually embedded via <img src>, where
            # the internal markup is inert and the host alt carries the name.
            # There the misuse is latent, so it is an advisory; inline in HTML
            # it is live and a FAIL.
            d3_law = "A5" if standalone else "D3"
            if desc_id and desc_id in labelledby:
                findings.append({
                    "law": d3_law, "kind": "desc_used_as_name",
                    "line": desc_el.line,
                    "detail": f'aria-labelledby cites the <desc id="{desc_id}"> '
                              "— a description is not a name; use "
                              "aria-describedby"
                              + (" (latent: standalone .svg file, inert when "
                                 "embedded via <img src>)" if standalone else ""),
                })
            elif title_text and _casefold(title_text) == _casefold(desc_text):
                findings.append({
                    "law": d3_law, "kind": "desc_duplicates_title",
                    "line": desc_el.line,
                    "detail": "<desc> text is identical to the <title> text — "
                              "AT announces the same string twice and no "
                              "description is conveyed",
                })

            desc_texts.setdefault(_casefold(desc_text), []).append(desc_el.line)

        # ---- A2: describedby resolving to a non-desc element
        for ref in describedby:
            target = by_id.get(ref)
            if target is not None and target.tag != "desc":
                findings.append({
                    "law": "A2", "kind": "describedby_non_desc",
                    "line": svg.line,
                    "detail": f'aria-describedby="{ref}" resolves to a '
                              f"<{target.tag}> rather than a <desc> (legal; "
                              "census)",
                })

    for text_key, lines in desc_texts.items():
        if len(lines) > 1:
            for line in lines:
                findings.append({
                    "law": "A3", "kind": "duplicate_desc_text", "line": line,
                    "detail": f"{len(lines)} SVG roots share identical desc "
                              f"text (lines {', '.join(str(x) for x in sorted(lines))})",
                })

    findings.sort(key=lambda x: (x["line"], x["law"]))
    return {"findings": findings, "census": census}


def collect_files(paths: list[str]) -> list[Path]:
    out: list[Path] = []
    for p in paths:
        path = Path(p)
        if path.is_dir():
            out += sorted(q for q in path.rglob("*")
                          if q.suffix.lower() in (".html", ".htm", ".svg")
                          and q.is_file())
        elif path.exists():
            out.append(path)
        else:
            raise FileNotFoundError(f"no such file or directory: {p}")
    return out


def render_md(totals: dict, rows: list[dict]) -> str:
    fails = [r for r in rows if r["law"].startswith("D")]
    lines = ["# SVG description reachability report",
             "",
             "| metric | value |", "|---|---|",
             f"| files | {totals['files_total']} |",
             f"| svg roots | {totals['svg_total']} |",
             f"| role=img | {totals['role_img_total']} |",
             f"| aria-hidden | {totals['aria_hidden_total']} |",
             f"| named | {totals['named_total']} |",
             f"| desc present | {totals['desc_present']} |",
             f"| desc wired | {totals['desc_wired']} |",
             f"| aria-describedby refs | {totals['describedby_total']} |",
             f"| D1 orphan desc | {totals['d1']} |",
             f"| D2 dangling describedby | {totals['d2']} |",
             f"| D3 desc used as name | {totals['d3']} |",
             f"| D4 role=img unnamed | {totals['d4']} |",
             f"| advisories | {totals['advisories']} |",
             ""]
    if not rows:
        lines.append("No findings. Every desc is wired to its graphic and "
                     "every aria-describedby resolves to real text.")
        return "\n".join(lines) + "\n"
    lines += ["| sev | file | line | law | kind | detail |",
              "|---|---|---|---|---|---|"]
    for r in rows:
        sev = "FAIL" if r["law"].startswith("D") else "adv"
        lines.append(f"| {sev} | {r['file']} | {r['line']} | {r['law']} | "
                     f"{r['kind']} | {r['detail']} |")
    lines.append("")
    lines.append(f"{len(fails)} FAIL finding(s), "
                 f"{len(rows) - len(fails)} advisory(ies).")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="SVG desc / aria-describedby reachability linter (W372 mm4)")
    ap.add_argument("paths", nargs="+", help="HTML/SVG files or directories")
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--out", help="write report to FILE instead of stdout")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress stdout (with --out)")
    args = ap.parse_args(argv)

    try:
        files = collect_files(args.paths)
    except (FileNotFoundError, NotADirectoryError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not files:
        print("error: no HTML/SVG files found in the given paths",
              file=sys.stderr)
        return 2

    rows: list[dict] = []
    totals = {"files_total": len(files), "svg_total": 0, "role_img_total": 0,
              "aria_hidden_total": 0, "named_total": 0, "desc_present": 0,
              "desc_wired": 0, "describedby_total": 0, "overlap_w175_s2": 0}
    for f in files:
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            print(f"unreadable: {f}: {exc}", file=sys.stderr)
            return 2
        res = audit_text(text, standalone=f.suffix.lower() == ".svg")
        for key in ("svg_total", "role_img_total", "aria_hidden_total",
                    "named_total", "desc_present", "desc_wired",
                    "describedby_total", "overlap_w175_s2"):
            totals[key] += res["census"][key]
        for finding in res["findings"]:
            rows.append({"file": str(f), **finding})

    totals["d1"] = sum(1 for r in rows if r["law"] == "D1")
    totals["d2"] = sum(1 for r in rows if r["law"] == "D2")
    totals["d3"] = sum(1 for r in rows if r["law"] == "D3")
    totals["d4"] = sum(1 for r in rows if r["law"] == "D4")
    totals["advisories"] = sum(1 for r in rows if r["law"].startswith("A"))

    if args.format == "json":
        report = {"schema": SCHEMA, "census": totals, "findings": rows}
        rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    else:
        rendered = render_md(totals, rows)

    if args.out:
        Path(args.out).write_text(rendered, encoding="utf-8")
    elif not args.quiet:
        sys.stdout.write(rendered)

    return 1 if any(r["law"].startswith("D") for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
