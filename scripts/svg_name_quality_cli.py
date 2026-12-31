#!/usr/bin/env python3
"""svg_name_quality_cli.py — inline-SVG accessible-name QUALITY gate (W485).

WHAT THIS OWNS (the gap, stated against incumbents, not implied)
-----------------------------------------------------------------
Five sibling tools grade inline-SVG *declaration shape*:
``svg_aria_label_audit_cli.py`` (named/decorative/undeclared rollup — passes
200/200 svgs on site/ because ANY name counts), ``check_inline_svg_a11y.py``
(W175 per-element S1/S2/S3 empty/dangling), ``svg_role_title_conformance_cli.py``
(W195 declaration-contradiction matrix + <use> shadow), ``portfolio_inline_svg_title_cli.py``
(W282 root-name resolution), ``check_svg_a11y_labels.py`` (W114 standalone
.svg file + host). NONE asks whether a *successfully resolved* name conveys
the graphic's purpose. A page of 200 SVGs each named "chart" is fully clean
to every incumbent. WCAG 1.1.1 requires a text alternative that "serves the
equivalent purpose"; WebAIM/Rutgers alt-text guidance: never start with
"image of"/"graphic of" (AT already announces the role) and generic labels
like "chart" give context-free screen-reader list-skimming users nothing.

LAWS (per outermost inline <svg>, on the resolved accessible name —
aria-label, else aria-labelledby concatenated in order, else first <title>
descendant; unnamed svgs are NOT judged here, that is the incumbents' law)
  E1 generic_placeholder_name   error   name is exactly a bare role word
      (chart/graph/image/graphic/figure/diagram/illustration/svg/logo/icon/
      placeholder/untitled/unnamed/picture, optional trailing digits).
  E2 redundant_role_prefix      error   name starts with
      "image of|photo of|picture of|graphic of|chart of|graph of".
  E3 duplicate_name_on_page     error   >=2 named svgs on one page resolve to
      the SAME casefolded/whitespace-normalised name.
  E4 decorative_with_live_text  error   aria-hidden=true or role=presentation/
      none while the subtree contains non-empty <text>/<tspan> content.
  A1 very_long_name             advisory  resolved name > --max-name-len
      (default 250; AT verbosity / truncation risk).

rc: 0 clean (advisories allowed), 1 errors (or advisories with
--strict-advisories), 2 InputLaw. Deterministic: pages sorted, elements in
document order, zero clock. stdlib html.parser one pass (plain subclass +
super().__init__ per the W484 dataclass-over-HTMLParser lesson). Nested
<svg> fold into the outermost record; aria-labelledby targets capture direct
text until their endtag (deferred so forward refs resolve, W175 precedent).

Payload schema: l3-portfolio/svg-name-quality/v1
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/svg-name-quality/v1"
GENERIC = re.compile(
    r"^(chart|graph|image|graphic|figure|diagram|illustration|svg|logo|icon"
    r"|placeholder|untitled|unnamed|picture)(\s*\d*)$", re.I)
REDUNDANT = re.compile(r"^(image|photo|picture|graphic|chart|graph)\s+of\b", re.I)
VOID = {"br", "img", "hr", "input", "meta", "link", "source", "wbr"}
ROLE_DECOR = ("presentation", "none")


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


class _Collector(HTMLParser):
    """One pass: outermost-svg records + page id->text map."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.svgs: list[dict] = []      # {attrs, line, title, texts}
        self.id_texts: dict[str, list[str]] = {}
        self._depth = 0                  # nested svg depth
        self._in_title = None            # record whose <title> we read
        self._id_capture: list[tuple[str, str, int]] = []  # (id, tag, count)
        self._cur_text: list[str] | None = None
        self._text_stack = None          # record collecting <text>/<tspan>

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        eid = a.get("id")
        if eid is not None:
            self.id_texts.setdefault(eid, [])
            self._id_capture.append((eid, tag, 0))
        if tag == "svg":
            if self._depth == 0:
                self.svgs.append({"attrs": a, "line": self.getpos()[0],
                                  "title": None, "texts": []})
            self._depth += 1
        elif self._depth:
            rec = self.svgs[-1]
            if tag == "title" and rec["title"] is None:
                self._in_title = rec
            if tag in ("text", "tspan"):
                self._text_stack = rec
        if tag not in VOID and self._id_capture and \
                self._id_capture[-1][1] == tag and \
                self._id_capture[-1][0] == eid:
            self._cur_text = self.id_texts[eid]

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag == "svg" and self._depth:
            self._depth -= 1
        elif self._id_capture and self._id_capture[-1][1] == tag:
            self._cur_text = None

    def handle_endtag(self, tag):
        if self._id_capture and self._id_capture[-1][1] == tag:
            if self._id_capture[-1][2] > 0:
                self._id_capture[-1] = (*self._id_capture[-1][:2],
                                        self._id_capture[-1][2] - 1)
            else:
                self._id_capture.pop()
                self._cur_text = None
        if tag == "title" and self._in_title is not None:
            self._in_title = None
        if tag in ("text", "tspan"):
            self._text_stack = None
        if tag == "svg" and self._depth:
            self._depth -= 1

    def handle_data(self, data):
        if self._in_title is not None:
            self._in_title["title"] = (self._in_title["title"] or "") + data
        if self._cur_text is not None:
            self._cur_text.append(data)
        if self._text_stack is not None:
            self._text_stack["texts"].append(data)


def resolve_name(rec, id_texts) -> tuple[str | None, str]:
    """(name, source) with source in {aria-label, aria-labelledby, title, ''}."""
    a = rec["attrs"]
    lab = norm(a.get("aria-label", ""))
    if lab:
        return lab, "aria-label"
    refs = norm(a.get("aria-labelledby", ""))
    if refs:
        parts = [norm(" ".join(id_texts.get(i, []))) for i in refs.split()]
        name = norm(" ".join(p for p in parts if p))
        if name:
            return name, "aria-labelledby"
    ttl = norm(re.sub(r"<[^>]+>", "", rec["title"] or ""))
    if ttl:
        return ttl, "title"
    return None, ""


def is_decorative(rec) -> bool:
    a = rec["attrs"]
    if a.get("aria-hidden", "").strip().lower() == "true":
        return True
    role = norm(a.get("role", "")).lower().split(" ")
    return bool(role) and role[0] in ROLE_DECOR


def judge_page(page: str, html: str):
    c = _Collector()
    c.feed(html)
    c.close()
    rows: list[dict] = []
    seen: dict[str, list[int]] = {}
    stats = {"svgs": 0, "named": 0, "decorative": 0, "unnamed": 0}
    for rec in c.svgs:
        stats["svgs"] += 1
        if is_decorative(rec):
            stats["decorative"] += 1
            if any(norm(t) for t in rec["texts"]):
                rows.append({"law": "E4", "kind": "error", "page": page,
                             "line": rec["line"], "name": "", "source": "",
                             "detail": "declared decorative but <text> "
                                       "content would be hidden from AT"})
            continue
        name, source = resolve_name(rec, c.id_texts)
        if name is None:
            stats["unnamed"] += 1          # incumbents own unnamed svgs
            continue
        stats["named"] += 1
        key = name.casefold()
        seen.setdefault(key, []).append(rec["line"])
        if GENERIC.match(name):
            rows.append({"law": "E1", "kind": "error", "page": page,
                         "line": rec["line"], "name": name, "source": source,
                         "detail": "bare role word conveys no purpose"})
        elif REDUNDANT.match(name):
            rows.append({"law": "E2", "kind": "error", "page": page,
                         "line": rec["line"], "name": name, "source": source,
                         "detail": "AT already announces the graphic role"})
        if len(name) > JUDGE_OPTS["max_name_len"]:
            rows.append({"law": "A1", "kind": "advisory", "page": page,
                         "line": rec["line"], "name": name[:60] + "…",
                         "source": source,
                         "detail": f"{len(name)} chars > "
                                   f"{JUDGE_OPTS['max_name_len']}"})
    for key, lines in sorted(seen.items()):
        if len(lines) >= 2:
            rows.append({"law": "E3", "kind": "error", "page": page,
                         "line": lines[0], "name": key, "source": "multi",
                         "detail": f"{len(lines)} svgs share this name "
                                   f"(lines {lines})"})
    err = [r for r in rows if r["kind"] == "error"]
    adv = [r for r in rows if r["kind"] == "advisory"]
    return rows, err, adv, stats


JUDGE_OPTS = {"max_name_len": 250}


def audit(roots: list[str], base: Path, max_name_len: int = 250) -> dict:
    JUDGE_OPTS["max_name_len"] = max_name_len
    pages: list[tuple[str, str]] = []
    for root in roots:
        d = base / root
        if not d.is_dir():
            raise InputLaw(f"root is not a directory: {root}")
        for f in sorted(d.rglob("*.html")):
            pages.append((f.relative_to(base).as_posix(),
                          f.read_text(encoding="utf-8", errors="replace")))
    if not pages:
        raise InputLaw("zero .html pages under the given roots")
    findings: list[dict] = []
    advisories: list[dict] = []
    counts: dict[str, int] = {}
    page_rows = []
    fail_pages = 0
    tot = {"svgs": 0, "named": 0, "decorative": 0, "unnamed": 0}
    for page, html in pages:
        rows, err, adv, stats = judge_page(page, html)
        findings += err
        advisories += adv
        for r in rows:
            counts[r["law"]] = counts.get(r["law"], 0) + 1
        for k in tot:
            tot[k] += stats[k]
        if err:
            fail_pages += 1
        page_rows.append({"page": page, "status": "fail" if err else "pass",
                          **stats})
    return {
        "schema": SCHEMA,
        "summary": {"pages": len(pages), "fail": fail_pages,
                    "pass": len(pages) - fail_pages, "counts": counts, **tot},
        "pages": page_rows, "findings": findings, "advisories": advisories,
    }


class InputLaw(Exception):
    pass


def to_md(rep: dict) -> str:
    s = rep["summary"]
    out = ["# Inline-SVG name-quality audit", "",
           f"pages {s['pages']} · pass {s['pass']} · fail {s['fail']} · "
           f"svgs {s['svgs']} (named {s['named']}, decorative "
           f"{s['decorative']}, unnamed {s['unnamed']})", ""]
    for r in rep["findings"]:
        out.append(f"- **{r['law']}** {r['page']}:{r['line']} "
                   f"[{r['name'] or '—'}] {r['detail']}")
    for r in rep["advisories"]:
        out.append(f"- _{r['law']}_ {r['page']}:{r['line']} "
                   f"[{r['name'] or '—'}] {r['detail']}")
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="inline-SVG accessible-name quality")
    ap.add_argument("--repo", default=".", type=Path)
    ap.add_argument("--root", action="append", default=None)
    ap.add_argument("--max-name-len", type=int, default=250)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out", type=Path, default=None)
    ap.add_argument("--md-out", type=Path, default=None)
    args = ap.parse_args(argv)
    roots = args.root or ["site"]
    try:
        rep = audit(roots, args.repo, args.max_name_len)
    except InputLaw as e:
        print(f"InputLaw: {e}", file=sys.stderr)
        return 2
    rc = 1 if rep["findings"] or (args.strict_advisories and rep["advisories"]) \
        else 0
    if args.json:
        print(json.dumps(rep, indent=1, sort_keys=True))
    else:
        s = rep["summary"]
        print(f"svg-name-quality: {s['pages']} page(s), {s['svgs']} svg(s), "
              f"{s['named']} named, {len(rep['findings'])} error(s), "
              f"{len(rep['advisories'])} advisory(ies), rc={rc}")
    if args.json_out:
        args.json_out.write_text(json.dumps(rep, indent=1, sort_keys=True),
                                 encoding="utf-8")
    if args.md_out:
        args.md_out.write_text(to_md(rep), encoding="utf-8")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
