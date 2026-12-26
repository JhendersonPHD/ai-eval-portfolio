#!/usr/bin/env python3
"""W369 (mm4, 2026-12-26) — figure <-> figcaption PARITY + labelling linter.

Offline, read-only, stdlib-only. Audits local HTML fixtures and the site
corpus for the naming/association layer of <figure>/<figcaption>: does every
media-carrying figure actually CARRY a non-empty caption, is each caption
really OWNED by a figure, and do the figure id / aria-labelledby labelling
hooks resolve (the click-to-open Deep Dive overlay in
PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22 depends on them).

Why this axis is unowned. W198 scripts/check_figcaption_bounds.py audits
placement/clarity/LENGTH of captions that EXIST; its A1 "figure_without_
caption" is a page-wide advisory that never distinguishes media from
non-media figures. tools/check_aria_landmarks.py models duplicate ids only
for landmark gates; scripts/html_dup_id_audit_cli.py counts duplicate ids
generically, never figure-scoped, never dangling idrefs. Nothing verifies
that a CHART figure (img/svg/canvas/video/iframe or role=img) is actually
captioned/named, that a stray figcaption outside any figure is dead weight,
or that a figure's aria-labelledby hook resolves. That is W369.

Grounding (live-fetched this wave):
- developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/figcaption
  — figcaption is the figure's caption only as FIRST or LAST child.
- developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Attributes/
  aria-labelledby — idrefs MUST resolve; duplicate ids make the reference
  ambiguous (Accessibility Insights duplicate-id-aria).
- scottohara.me/blog/2019/01/21/how-do-you-figure.html — figure naming
  reality across AT; charts need text alternatives.
- kb.daisy.org/publishing/docs/html/figures.html — one caption per figure.
- WCAG 1.1.1.

Laws (schema l3-portfolio/check-figure-figcaption-parity/v1).

FAIL (rc 1):
  P1 missing_or_empty_caption  a media-carrying figure (<img>/<svg>/<canvas>/
                               <video>/<audio>/<iframe>/<object>/<embed> or
                               role=img descendant) whose OWNED captions are
                               all empty/absent AND has no aria-label /
                               resolvable aria-labelledby on the figure.
  P2 orphan_figcaption         a figcaption whose nearest element ancestor
                               is not a <figure> (outside any figure, or
                               buried in a div inside the figure).
  P3 duplicate_figure_id       two <figure> elements sharing one id.
  P4 dangling_labelledby       figure aria-labelledby references a
                               document-unknown id.

ADVISORY (rc-neutral):
  A1 caption_midflow           figure has exactly one direct caption but it
                               is neither first nor last child (W198 F3
                               owns the FAIL; census here).
  A2 duplicate_caption_text    two captions on one page share identical
                               normalised text.
  A3 extra_caption             figure with >1 direct figcaption (W198 F2
                               owns the FAIL; naming hook ambiguous here).

rc law: 0 clean (advisories allowed), 1 any FAIL, 2 bad invocation /
unreadable input. Deterministic: findings sorted by (file, line, law).

Usage:
    check_figure_figcaption_parity.py PATH [PATH ...]
        [--format md|json] [--out FILE] [--quiet]
PATHs are files or directories (directories expand to *.html + *.htm).
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/check-figure-figcaption-parity/v1"

_MEDIA_TAGS = {"img", "svg", "canvas", "video", "audio", "iframe",
               "object", "embed"}
_MEDIA_ROLES = {"img", "graphics-document", "graphics-object", "math"}
_VOID = {"img", "br", "hr", "meta", "link", "input", "source", "wbr",
         "col", "base", "area", "track", "param"}
_IGNORE = {"script", "style", "noscript", "template"}


def _norm(text: str) -> str:
    return " ".join(text.replace("\xa0", " ").split())


class Node:
    __slots__ = ("tag", "attrs", "line", "parent", "kids", "bucket",
                 "ignore")

    def __init__(self, tag, attrs, line, parent):
        self.tag = tag
        self.attrs = dict(attrs)
        self.line = line
        self.parent = parent
        self.kids: list[Node] = []
        self.bucket: list[str] = []
        self.ignore = False


class _TreeParser(HTMLParser):
    """Element tree with text buckets; enough for figure scoping."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("#doc", [], 0, None)
        self.cur = self.root

    def _close_open_figure(self) -> None:
        # HTML forbids figure inside figure: implicit-close any open one.
        p = self.cur
        while p is not self.root and p.tag != "figure":
            p = p.parent
        if p is not self.root and p.tag == "figure":
            self.cur = p.parent

    def handle_starttag(self, tag, attrs):
        line = self.getpos()[0]
        if tag == "figure":
            self._close_open_figure()
        node = Node(tag, attrs, line, self.cur)
        node.ignore = self.cur.ignore or tag in _IGNORE
        self.cur.kids.append(node)
        if tag in _VOID:
            return
        self.cur = node

    def handle_startendtag(self, tag, attrs):
        line = self.getpos()[0]
        if tag == "figure":
            self._close_open_figure()
        node = Node(tag, attrs, line, self.cur)
        node.ignore = self.cur.ignore or tag in _IGNORE
        self.cur.kids.append(node)

    def handle_endtag(self, tag):
        n = self.cur
        while n is not self.root and n.tag != tag:
            n = n.parent
        if n is not self.root:
            self.cur = n.parent

    def handle_data(self, data):
        if self.cur.ignore:
            return
        n = self.cur
        while n is not self.root:
            n.bucket.append(data)
            n = n.parent


def _walk(node: Node):
    yield node
    for k in node.kids:
        yield from _walk(k)


def _is_media(node: Node) -> bool:
    if node.tag in _MEDIA_TAGS:
        return True
    return (node.attrs.get("role") or "").lower() in _MEDIA_ROLES


def _caption_text(cap: Node) -> str:
    raw = "".join(cap.bucket)
    if _norm(raw):
        return _norm(raw)
    # accNAME-ish rescue: aria-label on the caption itself
    return _norm(cap.attrs.get("aria-label") or "")


def audit_text(text: str) -> list[dict]:
    """Findings for one HTML document (no file label)."""
    tp = _TreeParser()
    tp.feed(text)
    tp.close()
    doc = tp.root
    findings: list[dict] = []

    # document-wide id census (for P4 resolution)
    doc_ids = set()
    for n in _walk(doc):
        if n.tag != "#doc" and not n.ignore:
            i = (n.attrs.get("id") or "").strip()
            if i:
                doc_ids.add(i)

    figures = [n for n in _walk(doc) if n.tag == "figure" and not n.ignore]

    # P3 duplicate figure id
    seen: dict[str, Node] = {}
    for f in figures:
        fid = (f.attrs.get("id") or "").strip()
        if not fid:
            continue
        if fid in seen:
            findings.append({
                "law": "P3", "kind": "duplicate_figure_id",
                "line": f.line, "detail":
                    f'figure id "{fid}" reused (also at line '
                    f"{seen[fid].line}) — labelling hook ambiguous",
            })
        else:
            seen[fid] = f

    # P4 dangling labelledby
    for f in figures:
        for ref in (f.attrs.get("aria-labelledby") or "").split():
            ref = ref.strip()
            if ref and ref not in doc_ids:
                findings.append({
                    "law": "P4", "kind": "dangling_labelledby",
                    "line": f.line, "detail":
                        f'aria-labelledby target "{ref}" not in document',
                })

    # captions: ownership + emptiness
    caps = [n for n in _walk(doc) if n.tag == "figcaption" and not n.ignore]
    cap_texts: dict[str, int] = {}
    for cap in caps:
        parent = cap.parent
        direct = parent is not None and parent.tag == "figure"
        owner = None
        if direct:
            owner = parent
        else:
            # buried: nearest figure ancestor
            p = parent
            while p is not None and p.tag != "figure":
                p = p.parent
            if p is not None and not p.ignore:
                owner = p  # inside a figure but not a direct child
        if not direct:
            findings.append({
                "law": "P2", "kind": "orphan_figcaption",
                "line": cap.line, "detail":
                    "figcaption not a direct first/last child of its "
                    "figure — not associated by AT"
                    if owner is not None else
                    "figcaption outside any <figure> — names nothing",
            })
        t = _caption_text(cap)
        if t:
            cap_texts.setdefault(t.lower(), 0)
            cap_texts[t.lower()] += 1
    # parity + P1 per figure (direct caption slots computed above)
    for f in figures:
        direct_caps = [c for c in caps if c.parent is f]
        n = len(direct_caps)
        if n > 1:
            findings.append({
                "law": "A3", "kind": "extra_caption", "line": f.line,
                "detail": f"figure has {n} direct figcaptions",
            })
        elif n == 1:
            idx = f.kids.index(direct_caps[0])
            first_last = idx in (0, len(f.kids) - 1)
            if not first_last:
                findings.append({
                    "law": "A1", "kind": "caption_midflow",
                    "line": direct_caps[0].line,
                    "detail": "caption neither first nor last child",
                })
        # P1: media figure needs a non-empty caption or aria name
        has_media = any(_is_media(d) for d in _walk(f) if d is not f)
        if not has_media:
            continue
        named = any(_caption_text(c) for c in direct_caps)
        if named:
            continue
        label = _norm(f.attrs.get("aria-label") or "")
        if label:
            continue
        lb = (f.attrs.get("aria-labelledby") or "").split()
        resolved = any(
            _norm("".join(t.bucket))
            for nid in lb for t in _walk(doc)
            if (t.attrs.get("id") or "").strip() == nid and not t.ignore)
        if resolved:
            continue
        kind = ("empty_caption" if direct_caps or
                any(_caption_text(c) for c in
                    [x for x in _walk(f) if x.tag == "figcaption"])
                else "no_caption")
        findings.append({
            "law": "P1", "kind": kind, "line": f.line,
            "detail": f"media figure ({next(d.tag for d in _walk(f) if d is not f and _is_media(d))}) "
                      f"without non-empty caption or aria name",
        })

    # A2 duplicate caption text within the page
    for t, count in sorted(cap_texts.items()):
        if count > 1:
            first_line = min(c.line for c in caps if _caption_text(c).lower()
                             == t)
            findings.append({
                "law": "A2", "kind": "duplicate_caption_text",
                "line": first_line,
                "detail": f"caption text repeated {count}x: "
                          f"\"{t[:48]}{'...' if len(t) > 48 else ''}\"",
            })

    findings.sort(key=lambda x: (x["line"], x["law"]))
    return findings




def collect_files(paths: list[str]) -> list[Path]:
    out: list[Path] = []
    for p in paths:
        path = Path(p)
        if path.is_dir():
            out += sorted(q for q in path.rglob("*")
                          if q.suffix.lower() in (".html", ".htm")
                          and q.is_file())
        elif path.exists():
            out.append(path)
        else:
            raise FileNotFoundError(f"no such file or directory: {p}")
    return out


def audit_file(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    findings = audit_text(text)
    tp = _TreeParser()
    tp.feed(text)
    tp.close()
    n_fig = sum(1 for n in _walk(tp.root)
                if n.tag == "figure" and not n.ignore)
    n_cap = sum(1 for n in _walk(tp.root)
                if n.tag == "figcaption" and not n.ignore)
    return {"file": str(path), "findings": findings,
            "figures": n_fig, "captions": n_cap}


def render_md(census: dict, rows: list[dict]) -> str:
    fails = [r for r in rows if r["law"].startswith("P")]
    lines = ["# Figure/figcaption parity report",
             "",
             "| metric | value |", "|---|---|",
             f"| files | {census['files_total']} |",
             f"| figures | {census['figures_total']} |",
             f"| figcaptions | {census['captions_total']} |",
             f"| P1 missing/empty caption | {census['p1']} |",
             f"| P2 orphan caption | {census['p2']} |",
             f"| P3 duplicate figure id | {census['p3']} |",
             f"| P4 dangling labelledby | {census['p4']} |",
             f"| advisories | {census['advisories']} |",
             ""]
    if not rows:
        lines.append("No findings. Every media figure is captioned and every "
                     "labelling hook resolves.")
        return "\n".join(lines) + "\n"
    lines += ["| sev | file | line | law | kind | detail |", "|---|---|---|"
              "---|---|---|"]
    for r in rows:
        sev = "FAIL" if r["law"].startswith("P") else "adv"
        lines.append(f"| {sev} | {r['file']} | {r['line']} | {r['law']} | "
                     f"{r['kind']} | {r['detail']} |")
    lines.append("")
    lines.append(f"{len(fails)} FAIL finding(s), "
                 f"{len(rows) - len(fails)} advisory(ies).")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="figure<->figcaption parity + labelling-hook linter "
                    "(W369 mm4)")
    ap.add_argument("paths", nargs="+", help="HTML files or directories")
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
        print("error: no HTML files found in the given paths",
              file=sys.stderr)
        return 2

    rows: list[dict] = []
    figures_total = captions_total = 0
    for f in files:
        try:
            r = audit_file(f)
        except OSError as exc:
            print(f"unreadable: {f}: {exc}", file=sys.stderr)
            return 2
        figures_total += r["figures"]
        captions_total += r["captions"]
        for finding in r["findings"]:
            rows.append({"file": str(f), **finding})

    fails = [r for r in rows if r["law"].startswith("P")]
    census = {
        "files_total": len(files),
        "figures_total": figures_total,
        "captions_total": captions_total,
        "p1": sum(1 for r in rows if r["law"] == "P1"),
        "p2": sum(1 for r in rows if r["law"] == "P2"),
        "p3": sum(1 for r in rows if r["law"] == "P3"),
        "p4": sum(1 for r in rows if r["law"] == "P4"),
        "advisories": sum(1 for r in rows if r["law"].startswith("A")),
    }

    if args.format == "json":
        report = {"schema": SCHEMA, "census": census, "findings": rows}
        rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    else:
        rendered = render_md(census, rows)

    if args.out:
        Path(args.out).write_text(rendered, encoding="utf-8")
    elif not args.quiet:
        sys.stdout.write(rendered)

    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
