#!/usr/bin/env python3
"""svg_viewbox_title_host_cli.py — W492: viewBox/title HOST-element audit.

Read-only, stdlib-only, offline, deterministic. No clock, no network, no
pixels. Walks local ``.html`` / ``.htm`` / ``.svg`` files and judges the two
SVG attributes every incumbent in this lane reads WITHOUT asking which
ELEMENT carries them: ``viewBox`` and ``<title>``.

WHY THIS AXIS IS UNOWNED (measured 2026-12-29, not asserted)
------------------------------------------------------------
Ten SVG auditors ship here and every one of them scores the ROOT or the
GEOMETRY, never the HOST element:

  portfolio_svg_viewbox_audit_cli.py    E1 missing viewBox / E2 invalid
                                        viewBox / E3 unnamed role=img
  check_svg_viewbox_budget.py           viewBox parse + byte budget
  check_svg_viewbox_aspect_cli.py       viewBox ratio vs width/height attrs
  port_svg_viewbox_clip_cli.py          drawn geometry vs viewBox rect
  svg_viewport_box_consistency_cli.py   resolved CSS box vs viewBox
  portfolio_inline_svg_title_cli.py     root accessible NAME (V1/V2/V4)
  check_svg_title_a11y.py               runtime roots inside <script>
  svg_role_title_conformance_cli.py     role/title conformance matrix
  check_inline_svg_a11y.py              inline root role/name
  tools/portfolio_svg_title_cli.py      ELEMENT-level title laws E1-E6
  svg_name_quality_cli.py               name QUALITY

ALL ELEVEN were executed against the probe corpus /tmp/w492-fx2 (a body-level
``<div><title>``, a duplicate ``viewBox`` pair, a ``<g viewBox>``, a
``<title>`` inside ``<defs>``/``<clipPath>``, and a standalone ``.svg``
carrying lowercase ``viewbox``). Every one returned **rc 0**. Each law below
was therefore proven blind, not assumed.

LAWS (schema ``l3-portfolio/svg-viewbox-title-host/v1``)

ERROR (rc 1)
  H1 viewbox_on_non_viewport   ``viewBox`` on an element that establishes no
      viewport. Per MDN the attribute applies to ``<svg>``, ``<symbol>``,
      ``<marker>``, ``<pattern>`` and ``<view>`` ONLY; on ``<g>``/``<rect>``/
      ``<path>``/``<text>``/``<defs>``/... it is a parsed, ignored no-op, so
      the coordinate system the author believed they set is not the one that
      renders.
      https://developer.mozilla.org/en-US/docs/Web/SVG/Reference/Attribute/viewBox
  H2 duplicate_viewbox_attr    one start tag carries ``viewBox`` twice. The
      HTML tokenizer keeps the FIRST occurrence and drops later ones, so the
      value every tool reports is not the one the author's second (usually
      corrected) attribute declares. Every incumbent parses attributes into a
      dict — first-wins by construction — and is therefore silent.
  H3 title_in_unrendered       an SVG ``<title>`` whose nearest rendering
      ancestors are ``<defs>``/``<clipPath>``/``<mask>``. Those subtrees are
      never painted and never exposed, so the name is dead text. The clip CLI
      explicitly EXCLUDES these subtrees from geometry, and the title CLIs
      score the root/element they were handed, not reachability.
  H4 xml_case_mismatch         a STANDALONE ``.svg`` file (parsed as XML, where
      attribute names are case-sensitive) spells the attribute ``viewbox`` /
      ``VIEWBOX`` / ``Viewbox``. XML matching is exact, so the viewport falls
      back to the unscaled default. In HTML the same spelling is silently
      case-adjusted and is NOT reported — the law is XML-only by design.
  H5 body_title_swallows_tail  an HTML-namespace ``<title>`` start tag that
      appears in the BODY, outside any ``<svg>``. WHATWG "in body" routes a
      ``title`` start tag to the "in head" rules, which insert the element and
      run the generic RCDATA algorithm: EVERYTHING after it up to the next
      ``</title>`` — or to end of file when none follows — is consumed as
      title text. The swallowed markup is parsed as text, so the rest of the
      page silently vanishes from the rendered document. Measured on
      ``site/grounding-pareto-frontier.html``: the footer and everything
      after line 131 are absent from the browser DOM (Chromium dump).
      Escaped ``&lt;title&gt;`` prose is correct and never reported.
      https://html.spec.whatwg.org/multipage/parsing.html

ADVISORY (rc-neutral; ``--strict-advisories`` promotes them)
  A1 title_in_referenced_def   an SVG ``<title>`` inside ``<marker>``/
      ``<pattern>``/``<symbol>``: the subtree IS rendered by reference, but
      tooltip and AT exposure for a referenced instance are inconsistent, so
      the name may never be announced.
  A2 title_in_foreignobject    an SVG-namespace ``<title>`` inside
      ``<foreignObject>``, where HTML/SVG namespace assignment is tokenizer-
      dependent; reported rather than judged.
  A3 stray_title_no_root       a file with no ``<svg>`` at all that still
      carries a body-level ``<title>`` (H5 on a page that draws nothing).

Exit codes: 0 clean (advisories allowed) · 1 any ERROR (plus advisories under
``--strict-advisories``) · 2 InputLaw (no root, root not a directory, zero
files matched, unreadable file, ``--max-examples`` < 1, output path inside a
scanned root).

Determinism: findings sorted by (file, line, law, detail); no timestamps; two
runs over the same tree are byte-identical.

Usage:
    svg_viewbox_title_host_cli.py [--root PATH]... [--json]
        [--json-out FILE] [--md-out FILE] [--max-examples N]
        [--strict-advisories] [--quiet]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/svg-viewbox-title-host/v1"

# Elements on which viewBox has an effect (MDN, SVG 2 coords §8.6).
VIEWPORT_ELEMENTS = frozenset({"svg", "symbol", "marker", "pattern", "view"})

# Subtrees that are never painted and never exposed to AT.
UNRENDERED = frozenset({"defs", "clippath", "mask"})
# Subtrees rendered only by reference.
REFERENCED = frozenset({"marker", "pattern", "symbol"})

VOID_HTML = frozenset(
    """area base br col embed hr img input link meta param source track wbr""".split()
)

TAG_RE = re.compile(
    r"""<(?P<slash>/?)(?P<name>[A-Za-z][^\s/>]*)"""
    r"""(?P<attrs>(?:[^>"']|"[^"]*"|'[^']*')*?)"""
    r"""(?P<close>/?)>""",
    re.S,
)
ATTR_RE = re.compile(
    r"""(?P<name>[^\s=/>"']+)(?:\s*=\s*(?P<q>["'])(?P<vq>.*?)(?P=q)|(?=\s|$))""",
    re.S,
)
RAW_SPAN_RE = re.compile(r"(?is)<(script|style)\b.*?</\1\s*>")
COMMENT_RE = re.compile(r"(?s)<!--.*?-->")
DOCTYPE_RE = re.compile(r"(?i)<!DOCTYPE[^>]*>")
PI_RE = re.compile(r"(?s)<\?.*?\?>")

# Elements the tokenizer may see while still in the "in head" insertion mode.
# Anything else before an explicit <body> means the parser has left the head,
# so a later HTML <title> is an in-body one (H5).
HEAD_ELEMENTS = frozenset(
    """html head title base basefont bgsound link meta noframes script style
       template""".split()
)

LAWS = {
    "H1": "viewbox_on_non_viewport",
    "H2": "duplicate_viewbox_attr",
    "H3": "title_in_unrendered",
    "H4": "xml_case_mismatch",
    "H5": "body_title_swallows_tail",
    "A1": "title_in_referenced_def",
    "A2": "title_in_foreignobject",
    "A3": "stray_title_no_root",
}


class InputLaw(Exception):
    """Unusable invocation or corpus (maps to rc 2)."""


def blank_preserve_lines(text: str, pattern: re.Pattern) -> str:
    """Replace matches with spaces, keeping every newline so line numbers
    stay true to the source."""

    def sub(m: re.Match) -> str:
        return re.sub(r"[^\n]", " ", m.group(0))

    return pattern.sub(sub, text)


def attrs_of(chunk: str) -> List[Tuple[str, Optional[str]]]:
    """Attribute list in source order, duplicates preserved, original case."""
    out: List[Tuple[str, Optional[str]]] = []
    for m in ATTR_RE.finditer(chunk):
        out.append((m.group("name"), m.group("vq") if m.group("q") else None))
    return out


def line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def is_xml_file(path: Path) -> bool:
    return path.suffix.lower() == ".svg"


def scan_text(text: str, rel: str, xml: bool) -> Dict[str, Any]:
    """Return findings/advisories/census for one document."""
    text = blank_preserve_lines(text, COMMENT_RE)
    text = blank_preserve_lines(text, DOCTYPE_RE)
    text = blank_preserve_lines(text, PI_RE)
    text = blank_preserve_lines(text, RAW_SPAN_RE)

    errors: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []

    stack: List[str] = []
    body_seen = False
    svg_roots = 0
    viewbox_attrs = 0
    svg_titles = 0
    head_titles = 0

    def add(bucket: List[Dict[str, Any]], law: str, line: int, where: str,
            detail: str) -> None:
        bucket.append({
            "law": law,
            "kind": LAWS[law],
            "file": rel,
            "line": line,
            "where": where,
            "detail": detail,
        })

    for m in TAG_RE.finditer(text):
        name = m.group("name")
        lname = name.lower()
        line = line_of(text, m.start())
        if m.group("slash"):
            for i in range(len(stack) - 1, -1, -1):
                if stack[i] == lname:
                    del stack[i:]
                    break
            continue

        attrs = attrs_of(m.group("attrs") or "")
        vb = [(n, v) for (n, v) in attrs if n.lower() == "viewbox"]
        foreign = "svg" in stack
        ancestors = list(stack)

        if lname == "body":
            body_seen = True
        elif not body_seen and lname not in HEAD_ELEMENTS:
            # An implied <body>: any element that is not head content means the
            # insertion mode has left "in head", so a later <title> is in body.
            body_seen = True

        if vb:
            viewbox_attrs += len(vb)
            if len(vb) > 1:
                add(errors, "H2", line, name,
                    f"{len(vb)} viewBox attributes on one start tag "
                    f"({', '.join(repr(v) for _, v in vb)}); the HTML "
                    "tokenizer keeps the first and drops the rest")
            for n, v in vb:
                if lname not in VIEWPORT_ELEMENTS:
                    add(errors, "H1", line, name,
                        f"viewBox={v!r} on <{name}>: the attribute applies "
                        "only to svg/symbol/marker/pattern/view, so it is "
                        "parsed and ignored")
                elif xml and n != "viewBox":
                    add(errors, "H4", line, name,
                        f"{n}={v!r} in an XML document: attribute matching is "
                        "case-sensitive, so only the exact spelling viewBox "
                        "establishes a viewport")

        if lname == "title":
            if foreign:
                svg_titles += 1
                nearest: Optional[str] = None
                for a in reversed(ancestors):
                    if a in UNRENDERED or a in REFERENCED:
                        nearest = a
                        break
                    if a == "foreignobject":
                        nearest = "foreignobject"
                        break
                if nearest in UNRENDERED:
                    add(errors, "H3", line, "title",
                        f"<title> inside <{nearest}>: the subtree is never "
                        "painted and never exposed, so the name is dead text")
                elif nearest in REFERENCED:
                    add(advisories, "A1", line, "title",
                        f"<title> inside <{nearest}>: rendered only by "
                        "reference; tooltip/AT exposure of the instance is "
                        "inconsistent")
                elif nearest == "foreignobject":
                    add(advisories, "A2", line, "title",
                        "<title> inside <foreignObject>: HTML/SVG namespace "
                        "assignment is tokenizer-dependent")
            elif body_seen:
                add(errors, "H5", line, "title",
                    "HTML <title> in the body: the in-body insertion mode "
                    "routes it to the in-head rules, which run the RCDATA "
                    "algorithm, so every byte up to the next </title> (or to "
                    "end of file) is consumed as title text and the rest of "
                    "the page never renders")
            else:
                head_titles += 1

        if lname == "svg" and not foreign:
            svg_roots += 1

        if m.group("close") or (not foreign and lname in VOID_HTML):
            continue
        if foreign and m.group("close"):
            continue
        stack.append(lname)

    if svg_roots == 0 and any(f["law"] == "H5" for f in errors):
        advisories.append({
            "law": "A3",
            "kind": LAWS["A3"],
            "file": rel,
            "line": 1,
            "where": "document",
            "detail": "body-level <title> in a file that contains no <svg>",
        })

    census = {
        "svg_roots": svg_roots,
        "viewbox_attrs": viewbox_attrs,
        "svg_titles": svg_titles,
        "head_titles": head_titles,
    }
    return {"errors": errors, "advisories": advisories, "census": census}


def collect_files(roots: Sequence[Path]) -> List[Tuple[Path, str]]:
    out: List[Tuple[Path, str]] = []
    for root in roots:
        base = root.resolve()
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            if path.suffix.lower() not in (".html", ".htm", ".svg"):
                continue
            try:
                rel = path.relative_to(base).as_posix()
            except ValueError:  # pragma: no cover - rglob guarantees nesting
                rel = path.name
            out.append((path, f"{root.name}/{rel}"))
    return out


def audit(roots: Sequence[Path]) -> Dict[str, Any]:
    if not roots:
        raise InputLaw("no --root given")
    for r in roots:
        if not r.exists():
            raise InputLaw(f"root not found: {r}")
        if not r.is_dir():
            raise InputLaw(f"root is not a directory: {r}")
    files = collect_files(roots)
    if not files:
        raise InputLaw("zero .html/.htm/.svg files under the given roots")

    errors: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    census = {
        "files": len(files),
        "html_files": 0,
        "svg_files": 0,
        "svg_roots": 0,
        "viewbox_attrs": 0,
        "svg_titles": 0,
        "head_titles": 0,
        "read_errors": 0,
    }
    for path, rel in files:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            census["read_errors"] += 1
            raise InputLaw(f"unreadable file: {path}")
        xml = is_xml_file(path)
        if xml:
            census["svg_files"] += 1
        else:
            census["html_files"] += 1
        res = scan_text(text, rel, xml)
        errors.extend(res["errors"])
        advisories.extend(res["advisories"])
        for k, v in res["census"].items():
            census[k] += v

    key = lambda f: (f["file"], f["line"], f["law"], f["detail"])
    errors.sort(key=key)
    advisories.sort(key=key)
    return {
        "schema": SCHEMA,
        "roots": [str(r) for r in roots],
        "census": census,
        "by_law": {
            law: sum(1 for f in errors if f["law"] == law)
            for law in ("H1", "H2", "H3", "H4", "H5")
        },
        "errors": errors,
        "advisories": advisories,
    }


def render_md(payload: Dict[str, Any], max_examples: int) -> str:
    c = payload["census"]
    out = [
        f"# SVG viewBox / title HOST audit — `{', '.join(payload['roots'])}`",
        "",
        f"Schema `{payload['schema']}` · {c['files']} files "
        f"({c['html_files']} html, {c['svg_files']} svg) · "
        f"{c['svg_roots']} svg roots · {c['viewbox_attrs']} viewBox attrs · "
        f"{c['svg_titles']} svg titles · {c['head_titles']} head titles",
        "",
    ]
    by = payload["by_law"]
    out.append("**Errors** — " + " · ".join(f"{k}: {by[k]}" for k in sorted(by)))
    out.append("")
    for label, bucket in (("ERROR", payload["errors"]),
                          ("ADVISORY", payload["advisories"])):
        if not bucket:
            out.append(f"_{label}: none_")
            out.append("")
            continue
        out.append(f"## {label} ({len(bucket)})")
        for f in bucket[:max_examples]:
            out.append(f"- `{f['file']}:{f['line']}` **{f['law']} "
                       f"{f['kind']}** — {f['detail']}")
        if len(bucket) > max_examples:
            out.append(f"- … {len(bucket) - max_examples} more")
        out.append("")
    return "\n".join(out)


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", action="append", default=None,
                    help="root directory (repeatable; default: site)")
    ap.add_argument("--json", action="store_true", help="print JSON payload")
    ap.add_argument("--json-out")
    ap.add_argument("--md-out")
    ap.add_argument("--max-examples", type=int, default=40)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if args.max_examples < 1:
        print("InputLaw: --max-examples must be >= 1", file=sys.stderr)
        return 2

    roots = [Path(r) for r in (args.root or ["site"])]
    try:
        payload = audit(roots)
    except InputLaw as exc:
        print(f"InputLaw: {exc}", file=sys.stderr)
        return 2

    md = render_md(payload, args.max_examples)
    wrote = False
    for flag, body in ((args.json_out, json.dumps(payload, indent=2,
                                                  sort_keys=True) + "\n"),
                       (args.md_out, md)):
        if not flag:
            continue
        target = Path(flag)
        resolved_roots = {r.resolve() for r in roots}
        if any(_is_within(target.resolve(), rr) for rr in resolved_roots):
            print(f"InputLaw: output path inside a scanned root: {target}",
                  file=sys.stderr)
            return 2
        target.write_text(body, encoding="utf-8")
        wrote = True

    if not args.quiet and not wrote:
        if args.json:
            print(json.dumps(payload, indent=2, sort_keys=True))
        else:
            print(md)

    if payload["errors"]:
        return 1
    if args.strict_advisories and payload["advisories"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
