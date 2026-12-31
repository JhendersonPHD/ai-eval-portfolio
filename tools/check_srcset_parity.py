#!/usr/bin/env python3
"""check_srcset_parity.py — responsive srcset PARITY audit (HTML -> MD/JSON).

Checks local HTML ``<img>`` tags for the parity between the ``src``
fallback and the ``srcset`` ladder, plus the layout-shift guards:

Findings (move the exit code)
  P1_src_not_in_srcset    the ``src`` URL appears in NO srcset candidate:
                          browsers without srcset support get a file that
                          is not part of the responsive ladder (usually the
                          wrong size for the slot — parity break).
  P2_missing_dimensions   ``width`` or ``height`` missing, non-integer, or
                          <= 0: no intrinsic aspect ratio, so the layout
                          shifts when the image loads (CLS guard).
  P3_invalid_descriptor   a candidate descriptor is neither a positive
                          integer ``NNw`` nor a positive ``Nx`` density, or
                          one srcset mixes ``w`` and ``x`` descriptors
                          (the HTML spec allows one kind per srcset).
  P4_duplicate_width      the same ``NNw`` (or ``Nx``) descriptor appears
                          twice: the later candidate is unreachable.

Advisories (never move the exit code)
  A1_no_srcset            ``<img src>`` with no srcset at all: no responsive
                          ladder (parity is vacuous, so not a finding).

Measurement laws (stated because they are observable)
  * Parsed with html.parser (stdlib): tag/attribute names case-insensitive,
    line numbers from getpos(). Comments and <script>/<style> bodies are
    not tags. ``<source>`` elements are ignored (picture ladders are a
    separate axis).
  * Candidates split on top-level commas (URL commas must be
    percent-encoded, per spec). A candidate is ``URL [descriptor]``; a
    bare URL with no descriptor is valid (treated as 1x) and never fires
    P3. Descriptor grammar: ``^[1-9]\\d*w$`` or ``^\\d+(\\.\\d+)?x$`` with
    value > 0 (``0w``, ``0x``, ``-3w``, ``1.5w`` all fire P3).
  * P1 compares the exact ``src`` string against candidate URL strings
    (no normalization: ``./a.jpg`` != ``a.jpg`` — parity is literal).
  * P2 requires BOTH attributes as positive integers; ``width="100%"``
    fires (not an integer). ``srcset``-only images (no ``src``) skip P1.
  * Deterministic: findings sorted by (law, file, line, detail).

Divergence check (why a new tool)
  tools/srcset_width_auditor.py (W63) owns ascending order, w-requires-
  sizes, intrinsic-aspect, bare-URL descriptors. tools/check_srcset.py
  (W355) owns ascending, sizes grammar, srcset-without-sizes.
  tools/check_img_srcset_ladder.py (W220) owns rung geometry/overfetch.
  Nobody owns src<->srcset URL parity, w/x mixing, or duplicate density
  descriptors. Disjoint judgment, so a new tool.

Exit contract: 0 = clean, 2 = findings, 1 = usage/IO error (fail-closed).
Same 0/2/1 family as tools/check_touch_target_sizes.py (W314).

Stdlib only: argparse, html.parser, json, os, re, sys.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/srcset-parity-audit/v1"
TOOL_NAME = "tools/check_srcset_parity.py"

FINDING_LAWS = ("P1_src_not_in_srcset", "P2_missing_dimensions",
                "P3_invalid_descriptor", "P4_duplicate_width")
ADVISORY_LAWS = ("A1_no_srcset",)

_W_RE = re.compile(r"^([1-9]\d*)w$")
_X_RE = re.compile(r"^(\d+(?:\.\d+)?)x$")
_INT_RE = re.compile(r"^\d+$")


def _parse_candidates(srcset: str):
    """[(url, descriptor_or_None), …] split on top-level commas."""
    out = []
    for chunk in srcset.split(","):
        parts = chunk.split()
        if not parts:
            continue
        out.append((parts[0], parts[1] if len(parts) > 1 else None))
    return out


def _descriptor_kind(desc):
    """'w' | 'x' | None (bare) | 'bad'."""
    if desc is None:
        return None
    if _W_RE.match(desc):
        return "w"
    m = _X_RE.match(desc)
    if m and float(m.group(1)) > 0:
        return "x"
    return "bad"


class _ImgParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.images = []  # (line, attrs dict)

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "img":
            self.images.append((self.getpos()[0], dict(attrs)))

    handle_startendtag = handle_starttag


def _audit_img(path: str, line: int, attrs: dict):
    findings, advisories = [], []
    ident = attrs.get("src") or attrs.get("alt") or "<img>"
    srcset = attrs.get("srcset")
    src = attrs.get("src")
    if not srcset:
        advisories.append({"law": "A1_no_srcset", "file": path, "line": line,
                           "detail": f"{ident!r} has no srcset ladder"})
    else:
        cands = _parse_candidates(srcset)
        kinds = {_descriptor_kind(d) for _, d in cands}
        if "w" in kinds and "x" in kinds:
            findings.append({"law": "P3_invalid_descriptor", "file": path,
                             "line": line,
                             "detail": "srcset mixes w and x descriptors "
                                       "(one kind per srcset)"})
        seen = {}
        for url, desc in cands:
            kind = _descriptor_kind(desc)
            if kind == "bad":
                findings.append({"law": "P3_invalid_descriptor", "file": path,
                                 "line": line,
                                 "detail": f"descriptor {desc!r} on {url!r} "
                                           "is not a positive NNw or Nx"})
            elif desc is not None:
                if desc in seen:
                    findings.append({"law": "P4_duplicate_width", "file": path,
                                     "line": line,
                                     "detail": f"descriptor {desc!r} used "
                                               "twice ({seen[desc]!r}, {url!r})"})
                else:
                    seen[desc] = url
        if src and src not in {u for u, _ in cands}:
            findings.append({"law": "P1_src_not_in_srcset", "file": path,
                             "line": line,
                             "detail": f"src {src!r} is not among the "
                                       "srcset candidates"})
    bad_dims = []
    for name in ("width", "height"):
        v = attrs.get(name)
        if v is None or not _INT_RE.match(v.strip()) or int(v) <= 0:
            bad_dims.append(name)
    if bad_dims:
        findings.append({"law": "P2_missing_dimensions", "file": path,
                         "line": line,
                         "detail": f"missing/non-positive integer "
                                   f"{' and '.join(bad_dims)}: no intrinsic "
                                   "aspect ratio (CLS guard)"})
    return findings, advisories


def audit(paths: list) -> dict:
    findings, advisories = [], []
    images = 0
    for p in paths:
        with open(p, encoding="utf-8") as fh:
            text = fh.read()
        parser = _ImgParser()
        parser.feed(text)
        parser.close()
        for line, attrs in parser.images:
            images += 1
            f, a = _audit_img(p, line, attrs)
            findings.extend(f)
            advisories.extend(a)
    key = lambda x: (x["law"], x["file"], x["line"], x["detail"])
    findings.sort(key=key)
    advisories.sort(key=key)
    return {"schema": SCHEMA, "tool": TOOL_NAME, "files": list(paths),
            "findings": findings, "advisories": advisories,
            "counts": {"files": len(paths), "images": images,
                       "findings": len(findings),
                       "advisories": len(advisories)}}


def _esc(s: str) -> str:
    return s.replace("|", "\\|")


def render_md(env: dict, title: str) -> str:
    out = [f"# {title}", "",
           f"`{env['tool']}` — schema `{env['schema']}` — exit contract "
           "0 clean / 2 findings / 1 error", "",
           "## Summary", "",
           f"- HTML files scanned: {env['counts']['files']}",
           f"- <img> tags audited: {env['counts']['images']}",
           f"- Findings: {env['counts']['findings']} | "
           f"Advisories: {env['counts']['advisories']}",
           f"- Verdict: {'FINDINGS' if env['counts']['findings'] else 'CLEAN'}",
           "", "## Findings", "",
           "| # | File | Line | Law | Detail |", "|---:|---|---:|---|---|"]
    for i, f in enumerate(env["findings"], 1):
        out.append(f"| {i} | {_esc(f['file'])} | {f['line']} | {f['law']} | "
                   f"{_esc(f['detail'])} |")
    if not env["findings"]:
        out.append("| — | — | — | — | none |")
    out += ["", "## Advisories", "",
            "| # | File | Line | Law | Detail |", "|---:|---|---:|---|---|"]
    for i, a in enumerate(env["advisories"], 1):
        out.append(f"| {i} | {_esc(a['file'])} | {a['line']} | {a['law']} | "
                   f"{_esc(a['detail'])} |")
    if not env["advisories"]:
        out.append("| — | — | — | — | none |")
    out.append("")
    return "\n".join(out) + "\n"


def _write_atomic(path: str, text: str) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description="Responsive srcset parity audit: src<->srcset URL parity, "
                    "width/height CLS guards, descriptor grammar, duplicates.")
    ap.add_argument("files", nargs="*", help="HTML files to audit")
    ap.add_argument("--root", action="append", default=[],
                    help="directory whose *.html files are audited "
                         "(repeatable)")
    ap.add_argument("--json", action="store_true", help="print the envelope")
    ap.add_argument("--out", metavar="PATH",
                    help="write the Markdown report to PATH (atomic); with "
                         "--json also write <stem>.json")
    ap.add_argument("--quiet", action="store_true", help="suppress the report")
    ap.add_argument("--title", metavar="TEXT", help="report title")
    args = ap.parse_args(argv)
    paths = list(args.files)
    for root in args.root:
        if not os.path.isdir(root):
            print(f"error: --root is not a directory: {root}", file=sys.stderr)
            return 1
        paths.extend(sorted(
            os.path.join(root, n) for n in os.listdir(root)
            if n.endswith(".html")
            and os.path.isfile(os.path.join(root, n))))
    if not paths:
        print("error: no input files (pass FILE... or --root DIR)",
              file=sys.stderr)
        return 1
    for p in paths:
        if not os.path.isfile(p):
            print(f"error: not a file: {p}", file=sys.stderr)
            return 1
    try:
        env = audit(paths)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    title = args.title or (
        f"Srcset Parity Audit \u2014 {os.path.basename(paths[0])}")
    md = render_md(env, title)
    if args.out:
        _write_atomic(args.out, md)
        if args.json:
            stem = args.out[:-3] if args.out.endswith(".md") else args.out
            _write_atomic(stem + ".json", json.dumps(env, indent=2) + "\n")
    if args.json:
        print(json.dumps(env, indent=2))
    elif not args.quiet:
        print(md)
    return 2 if env["counts"]["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
