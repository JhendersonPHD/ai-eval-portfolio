#!/usr/bin/env python3
"""heading_contract_cli.py — W484 combined per-page heading-contract gate.

Read-only, offline, stdlib-only, deterministic (zero clock, sorted output).
CI question per page, answered jointly by NO existing tool:

  is the heading contract (one h1, h1 first, no skips) intact for the
  sequence an assistive-tech user actually perceives?

Gap, verified by reading the standing heading tools (not assumed):
  * W121 page_h1_uniqueness_cli.py — COUNT only (E1/E2 + A1-A5); never looks
    at document order, inert content never mind skip distance.
  * W171 check_heading_skip_links.py / W177 check_a11y_headings.py — adjacency
    over ALL headings: no template/noscript filtering (grep-empty), so inert
    content fakes or masks skips; both skip the law when h1_count is zero, so
    a heading-less page is silently "clean"; and a page `h2 … h1` passes —
    2->1 goes UP, so adjacency never sees that the outline starts headless.
  * W118 heading_outline_depth_cli.py — a level is "reachable" if the parent
    exists ANYWHERE, not before; h2-before-h1 is silent here too.

Laws (errors = broken contract for the perceived outline):
  S1 missing_h1        no non-empty, non-inert h1 declared on the page
  S2 multiple_h1       2+ non-empty, non-inert h1 declared (W121's census,
                       re-asserted jointly so one gate can pass/fail a page)
  S3 first_heading_not_h1  first AT-visible heading is level != 1
  S4 heading_skip      consecutive AT-visible headings jump 2+ levels down
Advisories (real pages, latent risk):
  I1 inert_would_skip  an inert (template/noscript/svg) heading whose level
                       exceeds prev-visible+1: a landmine if ever made live
  I2 h1_invisible_to_at page declares h1(s) but ZERO are AT-visible
                       (hidden/aria-hidden/display:none/dialog) — W121's A1
                       counts it declared; the perceived outline has no root
  I3 fragment_not_judged no doctype AND no <html>: not a page (W121 A5 parity)

Sequence model: inert = inside <template>/<noscript>/<svg> (never rendered,
never counted); AT-hidden = [hidden], aria-hidden="true", inline
display:none, or inside <dialog> (present, excluded from S3/S4 sequence);
whitespace-only headings excluded everywhere. Empty h1 alongside non-empty
one stays W121 A4's cleanup law, not duplicated here.

rc: 0 no error rows (advisories pass unless --strict-advisories) / 1 findings
/ 2 InputLaw. --json schema l3-portfolio/heading-contract/v1.

  python3 scripts/heading_contract_cli.py --root site --json
  python3 scripts/heading_contract_cli.py --md-out r.md --json-out r.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO = Path(__file__).resolve().parent.parent
SCHEMA = "l3-portfolio/heading-contract/v1"
TOOL = "heading_contract_cli"

INERT_TAGS = ("template", "noscript", "svg")
HIDDEN_TAGS = ("dialog",)
HEAD_RE = re.compile(r"^h([1-6])$")
DISPLAY_NONE_RE = re.compile(r"display\s*:\s*none", re.I)
ERROR_LAWS = ("S1", "S2", "S3", "S4")
LAW_TEXT = {
    "S1": "missing_h1", "S2": "multiple_h1", "S3": "first_heading_not_h1",
    "S4": "heading_skip", "I1": "inert_would_skip", "I2": "h1_invisible_to_at",
    "I3": "fragment_not_judged",
}


class InputLaw(Exception):
    pass


@dataclass
class Head:
    level: int
    line: int
    ctx: str = "visible"       # visible | hidden | inert
    text: str = ""

    @property
    def nonempty(self) -> bool:
        return bool(self.text.strip())


class _Parser(HTMLParser):
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
            "link", "meta", "param", "source", "track", "wbr"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.heads: List[Head] = []
        self.stack: List[str] = []           # open containers
        self.has_html = False
        self.has_doctype = False
        self.pending: Optional[Head] = None

    def _inert_depth(self) -> int:
        return sum(1 for t in self.stack if t in INERT_TAGS)

    def _hidden_depth(self, plus_attrs: bool) -> bool:
        if any(t in HIDDEN_TAGS for t in self.stack):
            return True
        return plus_attrs

    def handle_decl(self, decl: str) -> None:
        if decl.lower().startswith("doctype"):
            self.has_doctype = True

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        d = dict(attrs)
        if tag == "html":
            self.has_html = True
        m = HEAD_RE.match(tag)
        if m:
            if self.pending is not None:      # browsers close h2 implicitly
                self.heads.append(self.pending)
                self.pending = None
            hid = self._hidden_depth(
                "hidden" in d
                or str(d.get("aria-hidden", "")).lower() == "true"
                or bool(DISPLAY_NONE_RE.search(d.get("style") or "")))
            ctx = ("inert" if self._inert_depth() else
                   "hidden" if hid else "visible")
            self.pending = Head(level=int(m.group(1)), line=self.getpos()[0], ctx=ctx)
            return
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag: str, attrs: Any) -> None:
        m = HEAD_RE.match(tag)
        if m:
            ctx = "inert" if self._inert_depth() else "visible"
            self.heads.append(Head(int(m.group(1)), self.getpos()[0], ctx, ""))
        # <h1/> never carries content; no pending state

    def handle_endtag(self, tag: str) -> None:
        if self.pending is not None and HEAD_RE.match(tag) \
                and int(tag[1]) == self.pending.level:
            self.heads.append(self.pending)
            self.pending = None
            return
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i] == tag:
                del self.stack[i:]
                return

    def handle_data(self, data: str) -> None:
        if self.pending is not None:
            self.pending.text += data

    def close(self) -> None:
        HTMLParser.close(self)
        if self.pending is not None:            # left open at EOF
            self.heads.append(self.pending)
            self.pending = None


def judge(heads: List[Head], judged: bool) -> Tuple[List[Tuple[str, Head, str]], bool]:
    """(rows of (law, head|synthetic-anchor, detail), pass)."""
    rows: List[Tuple[str, Head, str]] = []
    if not judged:
        anchor = heads[0] if heads else Head(0, 0)
        return [("I3", anchor, "no doctype and no <html>: not a page")], False
    declared = [h for h in heads if h.ctx != "inert" and h.nonempty]
    h1s = [h for h in declared if h.level == 1]
    visible = [h for h in declared if h.ctx == "visible"]
    if not h1s:
        anchor = visible[0] if visible else (declared[0] if declared else Head(0, 0))
        rows.append(("S1", anchor, "no non-empty non-inert <h1> on the page"))
    if len(h1s) > 1:
        where = ", ".join(f"line {h.line}" for h in h1s)
        rows.append(("S2", h1s[0], f"{len(h1s)} h1 declared ({where})"))
    if visible and visible[0].level != 1:
        rows.append(("S3", visible[0],
                     f"outline starts at h{visible[0].level}: no h1 before it"))
    for prev, cur in zip(visible, visible[1:]):
        if cur.level > prev.level + 1:
            rows.append(("S4", cur,
                         f"h{prev.level}->h{cur.level} line {cur.line} "
                         f"skips {cur.level - prev.level - 1} level(s)"))
    if h1s and not any(h.ctx == "visible" for h in h1s):
        rows.append(("I2", h1s[0],
                     f"declared h1 line {h1s[0].line} is AT-hidden; "
                     "perceived outline has no root"))
    last_vis = 1
    for h in heads:
        if h.ctx == "visible" and h.nonempty:
            last_vis = h.level
        elif h.ctx == "inert" and h.nonempty and h.level > last_vis + 1:
            rows.append(("I1", h,
                         f"h{h.level} line {h.line} inert (would skip past "
                         f"h{last_vis} if made live)"))
    return rows, not any(l in ERROR_LAWS for l, _, _ in rows)


def render_md(rep: Dict[str, Any]) -> str:
    s = rep["summary"]
    out = [f"# Heading contract audit — {TOOL}", "",
           f"Pages judged: **{s['judged']}**  passing: **{s['pass']}**  "
           f"failing: **{s['fail']}**  fragments: **{s['fragments']}**",
           f"Law counts: " + ", ".join(f"{k}={s['counts'][k]}" for k in sorted(s["counts"])),
           "", "|law|page|line|detail|", "|-|-|-|-|"]
    for r in rep["findings"] + rep["advisories"]:
        out.append(f"|{r['law']} {LAW_TEXT[r['law']]}|{r['page']}|{r['line']}|{r['detail']}|")
    if len(out) == 7:
        out.append("||none|||contract intact|")
    out.append("")
    return "\n".join(out)


def audit(roots: Sequence[str], repo: Path) -> Dict[str, Any]:
    pages: List[Tuple[str, Path]] = []
    for root in roots:
        rp = repo / root
        if not rp.is_dir():
            raise InputLaw(f"root not a directory: {root}")
        for p in sorted(rp.rglob("*.html")):
            pages.append((str(p.relative_to(repo)), p))
    if not pages:
        raise InputLaw(f"no .html files under {list(roots)}")
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    page_rows: List[Dict[str, Any]] = []
    counts = {k: 0 for k in LAW_TEXT}
    n_pass = n_frag = 0
    for rel, path in pages:
        try:
            src = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputLaw(f"unreadable {rel}: {exc}") from exc
        par = _Parser()
        try:
            par.feed(src)
            par.close()
        except Exception as exc:                      # noqa: BLE001 - parse law
            raise InputLaw(f"unparseable {rel}: {exc}") from exc
        judged = par.has_html or par.has_doctype
        rows, ok = judge(par.heads, judged)
        if not judged:
            n_frag += 1
        else:
            n_pass += ok
        declared = [h for h in par.heads if h.ctx != "inert" and h.nonempty]
        page_rows.append({
            "page": rel, "judged": judged, "ok": ok,
            "h1_declared": sum(1 for h in declared if h.level == 1),
            "visible_headings": sum(1 for h in declared if h.ctx == "visible"),
            "laws": sorted({l for l, _, _ in rows})})
        for law, head, detail in rows:
            counts[law] += 1
            row = {"law": law, "rule": LAW_TEXT[law], "page": rel,
                   "line": head.line, "detail": detail}
            (advisories if law.startswith("I") else findings).append(row)
    total = sum(1 for r in page_rows if r["judged"])
    return {
        "schema": SCHEMA, "tool": TOOL, "roots": list(roots),
        "pages": page_rows, "findings": findings, "advisories": advisories,
        "summary": {"pages": len(page_rows), "judged": total, "pass": n_pass,
                    "fail": total - n_pass, "fragments": n_frag,
                    "counts": {k: v for k, v in counts.items() if v}},
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="combined heading-contract gate")
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--root", action="append", default=[],
                    help="dir to scan for *.html; default: site")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out", default="")
    ap.add_argument("--md-out", default="")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisory rows flip rc to 1")
    args = ap.parse_args(argv)
    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        print(f"InputLaw: repo not a directory: {repo}", file=sys.stderr)
        return 2
    try:
        rep = audit(args.root or ["site"], repo)
    except InputLaw as e:
        print(f"InputLaw: {e}", file=sys.stderr)
        return 2
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n",
                                       encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(rep), encoding="utf-8")
    if args.json:
        print(json.dumps(rep, indent=1, sort_keys=True))
    else:
        sys.stdout.write(render_md(rep))
    if rep["findings"]:
        return 1
    if rep["advisories"] and args.strict_advisories:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
