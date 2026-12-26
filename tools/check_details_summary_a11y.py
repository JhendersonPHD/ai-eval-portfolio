#!/usr/bin/env python3
"""W374 (mm4, 2026-12-26) — details/summary disclosure a11y linter.

`<details>` is the native disclosure widget; its accessible name comes from
its `<summary>`. MDN pins the content-model rules (https://developer
.mozilla.org/en-US/docs/Web/HTML/Element/summary , https://developer
.mozilla.org/en-US/docs/Web/HTML/Element/details):
  * "A <summary> element may only be used as the first child of a <details>
    element."
  * "If a <details> element's first child is not a <summary> element, the
    user agent will use a default string (typically 'Details') as the label"
    — every unnamed disclosure announces the same meaningless word.
  * "The role assigned to the <summary> element varies across browsers. Some
    still assign it a default button role, which removes all roles from its
    children." — controls nested in a summary are a double-activation trap
    and may vanish from the AT controls list.

Sibling-delta: no existing linter owns this axis. check_focus_order.py owns
tab stops (summary merely as a stop); check_demo_links_summary.py (W428)
owns demo/repo HREF health; build_faq_blocks.py GENERATES well-formed
details (summary first child) but never audits hand-written markup. Live
census 2026-12-26: 332 <details> / 324 <summary> across 147 site files —
presence is near-universal, content-model correctness has never been
machine-gated.

FAIL (rc 1):
  D1 missing_summary     <details> with no DIRECT-CHILD <summary> — the
                         browser labels the disclosure with a default string
                         ("Details"), so AT users hear no context.
  D2 summary_not_first   element children before the <summary> (whitespace,
                         comments exempt; <script>/<style>/<template> inert,
                         also exempt) — spec: summary must be the FIRST
                         child; a mis-ordered one can drop the label.
  D3 orphan_summary      <summary> whose parent is not a <details> —
                         invalid content model; renders as plain text, no
                         disclosure control exists. A summary buried inside
                         a div inside a details counts: only the DIRECT
                         child is honored.
  D4 empty_summary_label summary subtree has no visible text, no img alt,
                         and no aria-label/aria-labelledby on summary or its
                         details — an unlabelled disclosure button.
  D5 interactive_in_summary  <a href=..>, <button>, <input>, <select>,
                         <textarea>, nested <details>/<summary> inside the
                         summary subtree — double activation + the MDN
                         child-role-stripping inconsistency.

ADVISORY (rc-neutral):
  A1 unassociated_control  labelable control (input/select/textarea) in a
                         details BODY (nearest details ancestor = this one)
                         with no wrapping <label>, for= target,
                         aria-label/aria-labelledby or title.
  A3 summary_role_override explicit role= on a <summary> — legal, but the
                         UA default already varies (MDN warning).

Scope: text inside script/style/noscript is not label text. Subtrees hidden
from AT (aria-hidden="true", hidden attribute, role=presentation/none) are
exempt from every law.

rc law: 0 clean (advisories allowed), 1 any FAIL, 2 bad invocation /
unreadable input. Deterministic: findings sorted (file, line, law).

Usage:
    check_details_summary_a11y.py PATH [PATH ...]
        [--format md|json] [--out FILE] [--quiet]
PATHs are files or directories (directories expand to *.html + *.htm).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/check-details-summary-a11y/v1"

_TEXTLESS = {"script", "style", "noscript"}      # text not visible
_NONBLOCK = _TEXTLESS | {"template"}             # not a D2 ordering blocker
_VOID = {"img", "br", "hr", "meta", "link", "input", "source", "wbr",
         "col", "base", "area", "track", "param", "embed", "keygen"}
_TRAP = {"a", "button", "input", "select", "textarea", "details", "summary"}
_LABELABLE = {"input", "select", "textarea"}


def _hidden_attrs(attrs: dict) -> bool:
    if (attrs.get("aria-hidden") or "").strip().lower() == "true":
        return True
    if "hidden" in attrs:
        return True
    return (attrs.get("role") or "").strip().lower() in {"presentation",
                                                          "none"}


class _Frame(dict):
    """Open element: tag/line/attrs + child frames + own text runs."""

    def __init__(self, tag, line, attrs):
        super().__init__(tag=tag, line=line, attrs=attrs, kids=[], text=[])

    @property
    def tag(self):
        return self["tag"]

    @property
    def attrs(self):
        return self["attrs"]

    @property
    def line(self):
        return self["line"]

    @property
    def kids(self):
        return self["kids"]

    @property
    def text(self):
        return self["text"]


class _Collector(HTMLParser):
    """Light element tree; details/summary/label facts captured on the way."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Frame("#doc", 1, {})
        self.stack: list[_Frame] = [self.root]
        self.details: list[_Frame] = []
        self.label_ids: set[str] = set()   # for= targets anywhere in doc

    def handle_starttag(self, tag, attrs):
        line = self.getpos()[0]
        a = {k: (v if v is not None else "") for k, v in attrs}
        par = self.stack[-1]
        if tag == "label" and (a.get("for") or "").strip():
            self.label_ids.add(a["for"].strip())
        f = _Frame(tag, line, a)
        par.kids.append(f)
        if tag in _VOID:
            return
        self.stack.append(f)
        if tag == "details":
            self.details.append(f)

    def handle_startendtag(self, tag, attrs):
        line = self.getpos()[0]
        a = {k: (v if v is not None else "") for k, v in attrs}
        if tag == "label" and (a.get("for") or "").strip():
            self.label_ids.add(a["for"].strip())
        self.stack[-1].kids.append(_Frame(tag, line, a))

    def handle_data(self, data):
        self.stack[-1].text.append(data)

    def handle_endtag(self, tag):
        if tag in _VOID:
            return
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return


def _walk(fr: _Frame, *, skip_into: set[str] | None = None):
    """Depth-first over subtree; frames whose tag is in skip_into are
    yielded but not descended into."""
    stack = [fr]
    while stack:
        f = stack.pop()
        yield f
        if f is not fr and skip_into and f.tag in skip_into:
            continue
        stack.extend(reversed(f.kids))


class _Parents:
    """id(frame) -> direct parent, built once per document."""

    def __init__(self, root: _Frame) -> None:
        self.p: dict[int, _Frame] = {}
        stack = [root]
        while stack:
            f = stack.pop()
            for k in f.kids:
                self.p[id(k)] = f
                stack.append(k)

    def of(self, fr: _Frame) -> _Frame | None:
        return self.p.get(id(fr))

    def ancestors(self, fr: _Frame):
        f = self.of(fr)
        while f is not None:
            yield f
            f = self.of(f)


def _hidden(fr: _Frame, par: _Parents) -> bool:
    """Self or any ancestor hides this subtree from AT."""
    return _hidden_attrs(fr.attrs) or any(
        _hidden_attrs(a.attrs) for a in par.ancestors(fr))


def _label_text(sm: _Frame) -> tuple[str, bool]:
    """(collapsed visible text, has img with alt) inside summary."""
    parts: list[str] = ["".join(sm.text)]
    img_alt = False

    def rec(f: _Frame) -> None:
        nonlocal img_alt
        for k in f.kids:
            if k.tag in _TEXTLESS:
                continue
            parts.append("".join(k.text))
            if k.tag == "img" and (k.attrs.get("alt") or "").strip():
                img_alt = True
            rec(k)

    rec(sm)
    txt = re.sub(r"\s+", " ", "".join(parts)).strip()
    return txt, img_alt


def _aria_named(fr: _Frame) -> bool:
    return bool((fr.attrs.get("aria-label") or "").strip()
                or (fr.attrs.get("aria-labelledby") or "").strip())


def audit_text(text: str, *, file_path: Path | None = None) -> list[dict]:
    """Findings for one HTML document (no file label)."""
    c = _Collector()
    c.feed(text)
    c.close()
    par = _Parents(c.root)
    findings: list[dict] = []

    for d in c.details:
        if _hidden(d, par):
            continue
        sm = next((k for k in d.kids if k.tag == "summary"
                   and not _hidden(k, par)), None)

        if sm is None:
            findings.append({
                "law": "D1", "kind": "missing_summary", "line": d.line,
                "detail": "<details> has no <summary> direct child — the "
                          "browser labels the disclosure with a default "
                          "string (typically \"Details\"), so AT users "
                          "hear no context for what the box toggles",
            })
        else:
            blockers = []
            for k in d.kids:
                if k is sm:
                    break
                if k.tag not in _NONBLOCK:
                    blockers.append(k)
            if blockers:
                b0 = blockers[0]
                findings.append({
                    "law": "D2", "kind": "summary_not_first",
                    "line": sm.line,
                    "detail": f"{len(blockers)} element child(ren) (first: "
                              f"<{b0.tag}>:{b0.line}) precede the <summary> "
                              "inside <details> — the spec honors only a "
                              "FIRST-child summary as the disclosure label; "
                              "leading content shifts or drops it",
                })

            txt, img_alt = _label_text(sm)
            if not txt and not img_alt and not _aria_named(sm) \
                    and not _aria_named(d):
                findings.append({
                    "law": "D4", "kind": "empty_summary_label",
                    "line": sm.line,
                    "detail": "<summary> has no visible text, no img alt, "
                              "and no aria-label/aria-labelledby on "
                              "summary or details — an unlabelled "
                              "disclosure button",
                })

            for f in _walk(sm, skip_into={"details"}):
                if f is sm or _hidden(f, par):
                    continue
                t = f.tag
                if t == "a":
                    if (f.attrs.get("href") or "").strip():
                        findings.append(_trap(f, t))
                elif t in _TRAP:
                    findings.append(_trap(f, t))

            if (sm.attrs.get("role") or "").strip():
                findings.append({
                    "law": "A3", "kind": "summary_role_override",
                    "line": sm.line,
                    "detail": f'role="{sm.attrs["role"].strip()}" on '
                              "<summary> — the UA default already varies "
                              "across browsers (MDN: some assign button "
                              "role and strip child roles); pinning a "
                              "role can regress the best-behaving engine",
                })

    for s in [x for x in _walk(c.root) if x.tag == "summary"]:
        p = par.of(s)
        if p is not None and p.tag == "details":
            continue
        # summary nested inside another summary is D5's case, not D3
        if any(a.tag == "summary" for a in par.ancestors(s)):
            continue
        if _hidden(s, par):
            continue
        findings.append({
            "law": "D3", "kind": "orphan_summary", "line": s.line,
            "detail": "<summary> is not a direct child of a <details> "
                      f"(parent: <{p.tag if p else '#doc'}>) — invalid "
                      "content model; it renders as plain text and no "
                      "browser exposes a disclosure control",
        })

    for d in c.details:
        if _hidden(d, par):
            continue
        sm = next((k for k in d.kids if k.tag == "summary"), None)
        for f in _walk(d, skip_into={"details", "summary"}):
            if f is d or f.tag not in _LABELABLE:
                continue
            if _hidden(f, par):
                continue
            if (f.attrs.get("type") or "").lower() == "hidden":
                continue
            if (f.attrs.get("id") or "").strip() in c.label_ids:
                continue
            if any(a.tag == "label" for a in par.ancestors(f)):
                continue                       # wrapped by a label
            if _aria_named(f) or (f.attrs.get("title") or "").strip():
                continue
            findings.append({
                "law": "A1", "kind": "unassociated_control", "line": f.line,
                "detail": f"<{f.tag}> inside a <details> body has no "
                          "wrapping <label>, for= target, aria-label, "
                          "aria-labelledby or title — screen readers "
                          "announce an unlabelled control",
            })

    findings.sort(key=lambda x: (x["line"], x["law"]))
    return findings


def _ancestors_in(fr: _Frame, stop: _Frame, par: _Parents):
    """Ancestors of fr up to but excluding stop."""
    f = par.of(fr)
    while f is not None:
        yield f
        if f is stop:
            return
        f = par.of(f)


def _trap(f: _Frame, t: str) -> dict:
    return {
        "law": "D5", "kind": "interactive_in_summary", "line": f.line,
        "detail": f"<{t}> nested inside <summary> — clicking it both "
                  "activates the control and toggles the disclosure "
                  "(double activation), and per MDN some browsers assign "
                  "summary a button role that removes roles from its "
                  "children, so the nested control can vanish from the "
                  "AT controls list",
    }


# ---------------------------------------------------------------- CLI

def _expand(paths: list[str]) -> list[Path]:
    out: list[Path] = []
    for p in paths:
        pp = Path(p)
        if pp.is_dir():
            out += sorted(pp.rglob("*.html")) + sorted(pp.rglob("*.htm"))
        elif pp.is_file():
            out.append(pp)
        else:
            raise FileNotFoundError(str(pp))
    return sorted(set(out))


def run(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="check_details_summary_a11y.py",
        description="details/summary disclosure a11y linter "
                    "(D1-D5 FAIL, A1/A3 advisory)")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--format", choices=["md", "json"], default="md")
    ap.add_argument("--out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    try:
        files = _expand(args.paths)
    except (FileNotFoundError, NotADirectoryError) as e:
        print(f"unreadable input: {e}", file=sys.stderr)
        return 2

    rows: list[dict] = []
    for fp in files:
        try:
            t = fp.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            print(f"unreadable input: {e}", file=sys.stderr)
            return 2
        for f in audit_text(t, file_path=fp):
            rows.append({"file": str(fp), **f})
    rows.sort(key=lambda r: (r["file"], r["line"], r["law"]))
    fails = [r for r in rows if r["law"].startswith("D")]

    if args.format == "json":
        body = json.dumps({"schema": SCHEMA, "files": len(files),
                           "fail_count": len(fails),
                           "advisory_count": len(rows) - len(fails),
                           "findings": rows}, indent=2) + "\n"
    else:
        lines = [f"# check_details_summary_a11y — {len(files)} file(s), "
                 f"{len(fails)} FAIL, {len(rows) - len(fails)} advisory", ""]
        for r in rows:
            mark = "FAIL" if r["law"].startswith("D") else "ADVISORY"
            lines.append(f"- **{r['law']}** `{r['kind']}` {mark} "
                         f"`{r['file']}:{r['line']}` — {r['detail']}")
        if not rows:
            lines.append("No findings: every disclosure has a first-child, "
                         "labelled summary with no nested interactive "
                         "traps.")
        body = "\n".join(lines) + "\n"

    if args.out:
        Path(args.out).write_text(body, encoding="utf-8")
    if not args.quiet or args.format == "json":
        sys.stdout.write(body)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(run())
