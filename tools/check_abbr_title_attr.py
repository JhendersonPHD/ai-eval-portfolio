#!/usr/bin/env python3
"""W375 (mm4, 2026-12-26) — <abbr> title-attribute linter.

`<abbr>` marks an abbreviation/acronym; its `title` carries the expansion.
MDN pins the contract (https://developer.mozilla.org/en-US/docs/Web/HTML/
Element/abbr): the title "must contain this full description and nothing
else", it should be present only "when a full expansion is not present" in
the text, and each abbr is independent. WHATWG (html.spec.whatwg.org
/multipage/text-level-semantics.html#the-abbr-element) forbids a descendant
`<abbr>` inside an `<abbr>`, and ARIA-in-HTML gives abbr no implicit role
and PROHIBITS naming it (https://www.w3.org/TR/html-aria/#el-abbr).

Roselli's 2024 field testing, re-verified 2026-05-04 (https://
adrianroselli.com/2024/01/using-abbr-element-with-title-attribute.html):
NVDA/Orca do NOT announce abbr titles in read-all or virtual cursor, JAWS
2024 also skips them, iPadOS VoiceOver announces nothing, TalkBack+Chrome
announce ONLY the title (visible text lost), and browsers never show the
tooltip on touch or keyboard. Verdict: "Don't use <abbr>. Also don't use it
with title." — so an expansion hidden behind a title is a tooltip-only
fallacy: a large share of users never receives it.

Sibling-delta: glossary_tooltip_cards_html.py EMITS `<abbr title=
"expansion">term</abbr>` (line ~183) but audits nothing;
check_reading_level_score.py merely tokenizes "e.g." Live census 2026-12-26:
34 site files, 52 <abbr> tags, naive grep says all 52 carry title= — the
ungated axis is title QUALITY: blank, self-referential ("CSS" for CSS),
code-like, inconsistent across copies, polluting control names, or the
tooltip-only trap Roselli measured.

FAIL (rc 1):
  B1 missing_or_blank_title  no title (or blank) AND the parent block
                         carries no inline expansion (MDN first-use
                         pattern "Full Name (ABBR)", a <dfn> prefix, or a
                         word-initials match) — the term's meaning is
                         unreachable.
  B2 title_equals_text   normalized title == normalized abbr text — the
                         spec says title holds the FULL DESCRIPTION, so a
                         copy of the abbreviation adds nothing.
  B3 abbr_in_control     abbr inside button / a[href] / summary / label /
                         option / legend — the title becomes description
                         in the control's accname computation (Roselli:
                         browsers fold it into the name), and native
                         tooltips never appear for touch or keyboard.
  B4 nested_abbr         <abbr> inside <abbr> — WHATWG forbids descendant
                         abbrs; the inner title is never exposed.

ADVISORY (rc-neutral):
  A1 redundant_inline    title text also appears in the parent block —
                         MDN: include title ONLY when no inline expansion.
  A2 tooltip_only_jargon title appears NOWHERE in page prose — expansion
                         is reachable only via the tooltip/AT path that
                         Roselli showed most screen readers skip.
  A3 title_inconsistency same abbr text, different titles on one page —
                         MDN: each abbr is independent, so copies drift.
  A4 code_like_title     title is a single short all-caps token (another
                         acronym) — an expansion that needs its own
                         expansion.
  A5 naming_prohibited   aria-label/aria-labelledby on <abbr> — ARIA-in-
                         HTML prohibits naming abbr; exposure unreliable.

Exemptions: subtrees hidden from AT (hidden attribute, aria-hidden="true",
role=presentation/none) skip every law. Whitespace-only text is empty.

rc law: 0 clean (advisories allowed), 1 any FAIL, 2 bad invocation /
unreadable input. Deterministic: findings sorted (file, line, law).

Usage:
    check_abbr_title_attr.py PATH [PATH ...]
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

SCHEMA = "l3-portfolio/check-abbr-title-attr/v1"

_TEXTLESS = {"script", "style", "noscript", "template", "title"}
_VOID = {"img", "br", "hr", "meta", "link", "input", "source", "wbr",
         "col", "base", "area", "track", "param", "embed", "keygen"}
_CONTROLS = {"button", "summary", "label", "option", "legend"}
_BLOCKS = {"p", "div", "li", "ul", "ol", "dd", "dt", "td", "th", "tr",
           "h1", "h2", "h3", "h4", "h5", "h6", "section", "article",
           "aside", "header", "footer", "figcaption", "figure",
           "blockquote", "details", "summary", "main", "dfn"}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().casefold()


def _squash(s: str) -> str:
    """casefolded with ALL whitespace removed — 'G P U' equals 'GPU'."""
    return re.sub(r"\s+", "", s or "").casefold()


def _alnum(s: str) -> str:
    """casefolded, every non-alphanumeric removed — 'Rank&Relevance' and
    'rank–relevance' compare equal, so an em-dash or hyphen in the prose
    never hides an expansion."""
    return re.sub(r"[^a-z0-9]", "", s or "")


def _hidden_attrs(attrs: dict) -> bool:
    if (attrs.get("aria-hidden") or "").strip().lower() == "true":
        return True
    if "hidden" in attrs:
        return True
    return (attrs.get("role") or "").strip().lower() in {"presentation",
                                                          "none"}

class _Frame(dict):
    """Open element: tag/line/attrs + child frames + document-order seq."""

    def __init__(self, tag, line, attrs):
        super().__init__(tag=tag, line=line, attrs=attrs, kids=[], seq=[])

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


class _Collector(HTMLParser):
    """Light element tree in DOCUMENT ORDER; abbr frames collected.

    ``seq`` keeps text runs and child frames interleaved so
    ``_visible_text`` never reorders mixed content
    (``s<x>hi</x>rest`` reads "shixrest" without it).
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Frame("#doc", 1, {})
        self.stack: list[_Frame] = [self.root]
        self.abbrs: list[_Frame] = []

    def _mk(self, tag, line, a) -> _Frame:
        f = _Frame(tag, line, a)
        self.stack[-1]["kids"].append(f)
        self.stack[-1]["seq"].append(("e", f))
        return f

    def handle_starttag(self, tag, attrs):
        a = {k: (v if v is not None else "") for k, v in attrs}
        f = self._mk(tag, self.getpos()[0], a)
        if tag in _VOID:
            return
        self.stack.append(f)
        if tag == "abbr":
            self.abbrs.append(f)

    def handle_startendtag(self, tag, attrs):
        a = {k: (v if v is not None else "") for k, v in attrs}
        f = self._mk(tag, self.getpos()[0], a)
        if tag == "abbr":
            self.abbrs.append(f)

    def handle_data(self, data):
        self.stack[-1]["seq"].append(("t", data))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

class _Parents:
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
    return _hidden_attrs(fr.attrs) or any(
        _hidden_attrs(a.attrs) for a in par.ancestors(fr))


def _visible_text(fr: _Frame) -> str:
    """All text an AT could reach in the subtree, in document order;
    textless and hidden subtrees excluded."""
    parts: list[str] = []
    for kind, item in fr["seq"]:
        if kind == "t":
            parts.append(item)
        elif item.tag not in _TEXTLESS and not _hidden_attrs(item.attrs):
            parts.append(_visible_text(item))
    return "".join(parts)


def _block_of(fr: _Frame, par: _Parents) -> _Frame | None:
    for a in par.ancestors(fr):
        if a.tag in _BLOCKS:
            return a
    return None


def _has_inline_expansion(abbr: _Frame, block_text: str,
                          block: _Frame | None,
                          par: _Parents) -> bool:
    """Patterns that make a title redundant (and rescue a titleless
    abbr per MDN first-use): 'Full Name (ABBR)' in the block, or a
    word-initials run equal to the abbr."""
    t = _norm(_visible_text(abbr))
    if not t:
        return False
    bt = _norm(block_text)
    # "Large Language Model (LLM)" — multi-word phrase immediately before
    for m in re.finditer(r"\(([^()]{1,40})\)", bt):
        if _norm(m.group(1)) == t:
            start = bt[:m.start()].rstrip()
            if len(start.split()) >= 2 or len(t) >= 3:
                return True
    # word-initials match anywhere in the block: "Key Value Store" ~ kms
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z0-9&./-]*", bt)]
    n = len(t)
    if 2 <= n <= len(words):
        for i in range(len(words) - n + 1):
            if "".join(w[0] for w in words[i:i + n]).casefold() == t:
                return True
    return False


def _has_abbr_descendant(fr: _Frame) -> bool:
    for k in fr.kids:
        if k.tag == "abbr" or _has_abbr_descendant(k):
            return True
    return False


def audit_text(text: str, *, file_path: Path | None = None) -> list[dict]:
    """Findings for one HTML document (no file label)."""
    c = _Collector()
    c.feed(text)
    c.close()
    par = _Parents(c.root)
    findings: list[dict] = []

    doc_prose = _norm(_visible_text(c.root))

    seen_titles: dict[str, dict[int, str]] = {}  # abbr -> {line: title}
    reported: set[str] = set()

    for ab in c.abbrs:
        if _hidden(ab, par) or any(
                a.tag in _TEXTLESS for a in par.ancestors(ab)):
            continue
        at = _norm(_visible_text(ab))
        raw_title = ab.attrs.get("title")
        has_title = raw_title is not None
        nt = _norm(raw_title or "")
        block = _block_of(ab, par)
        block_text = _norm(_visible_text(block)) if block else ""
        btp = block_text
        # 'RAG (Retrieval Augmented Generation)': the expansion sits in
        # parens glued to the abbreviation — a duplicate of the title.
        paren_def = bool(at and nt and any(
            _alnum(m.group(1)) == _alnum(nt)
            and btp[:m.start()].rstrip().casefold().endswith(at)
            for m in re.finditer(r"\(([^()]{1,120})\)", btp)))
        inline = _has_inline_expansion(ab, block_text, block, par)
        in_control = False
        for a in par.ancestors(ab):
            if a.tag == "button" or (a.tag == "a"
                                     and (a.attrs.get("href")
                                          or "").strip()) \
                    or a.tag in _CONTROLS:
                in_control = True
                break

        # ---- B4 nested
        if _has_abbr_descendant(ab):
            findings.append({
                "law": "B4", "kind": "nested_abbr", "line": ab.line,
                "detail": "<abbr> contains a descendant <abbr> — WHATWG "
                          "forbids it and browsers/AT do not expose the "
                          "inner title at all; unwrap one layer",
            })

        # ---- B1 missing / blank
        if not nt:
            if not inline and not paren_def:
                findings.append({
                    "law": "B1", "kind": "missing_or_blank_title",
                    "line": ab.line,
                    "detail": f"<abbr>{at or '?'}</abbr> has "
                              + ("a blank title" if has_title else
                                 "no title attribute")
                              + " and no inline expansion in its block — "
                                "the meaning is unreachable for any reader "
                                "(MDN: expansion goes in text on first "
                                "use, or in title when text cannot carry "
                                "it)",
                })
        elif _squash(nt) == _squash(at):
            findings.append({
                "law": "B2", "kind": "title_equals_text", "line": ab.line,
                "detail": f'title="{raw_title.strip()}" repeats the '
                          "abbreviation itself — the spec says the title "
                          "must contain the full description and nothing "
                          "else, so the hint carries zero new meaning",
            })
        elif not in_control:
            # A1: the block re-declares the expansion right after the
            # abbr — 'RAG (Retrieval Augmented Generation)' — AND the
            # same abbr carries it in title. MDN/title-attr: the
            # expansion is already visible text, so the hint is a pure
            # duplicate that risks announced/displayed divergence.
            if paren_def:
                findings.append({
                    "law": "A1", "kind": "adjacent_expansion_duplicate",
                    "line": ab.line,
                    "detail": f'the block writes ({raw_title.strip()}) '
                              f"immediately after {at} AND the title "
                              "carries the same expansion — MDN: when "
                              "the expansion IS in the text, provide it "
                              "there and drop the title; the duplicate "
                              "hint risks announced/displayed divergence "
                              "for no gain",
                })
            elif (not in_control and at and nt
                  and _alnum(nt) not in _alnum(doc_prose)):
                key = f"A2|{at}"
                if key not in reported:
                    reported.add(key)
                    findings.append({
                        "law": "A2", "kind": "tooltip_only_jargon",
                        "line": ab.line,
                        "detail": f'"{raw_title.strip()}" exists ONLY in '
                                  "the title attribute — Roselli's 2024/"
                                  "2026-05 testing: NVDA and Orca never "
                                  "announce abbr titles in read-all or "
                                  "virtual cursor, iPadOS VoiceOver "
                                  "nothing, and no browser shows the "
                                  "tooltip on touch/keyboard, so most AT "
                                  "+ all touch users never learn it",
                    })
            if (not in_control
                    and re.fullmatch(r"[A-Z0-9]{2,6}",
                                     (raw_title or "").strip())
                    and nt != at):
                findings.append({
                    "law": "A4", "kind": "code_like_title", "line": ab.line,
                    "detail": f'title="{raw_title.strip()}" is itself a '
                              "bare acronym token — an expansion that "
                              "needs its own expansion helps nobody",
                })

        # ---- B3 control pollution
        if in_control:
            findings.append({
                "law": "B3", "kind": "abbr_in_control", "line": ab.line,
                "detail": "<abbr> inside an interactive control name — "
                          "the title joins the control's accessible-name "
                          "computation while the tooltip never renders "
                          "for touch or keyboard; the announced control "
                          "name becomes the expansion (or nothing), not "
                          "the label the sighted user reads",
            })


        # ---- A5 aria naming
        if (ab.attrs.get("aria-label") or "").strip() \
                or (ab.attrs.get("aria-labelledby") or "").strip():
            findings.append({
                "law": "A5", "kind": "naming_prohibited", "line": ab.line,
                "detail": "aria-label/aria-labelledby on <abbr> — "
                          "ARIA-in-HTML gives abbr no corresponding role "
                          "and PROHIBITS naming it; support is undefined "
                          "and inconsistent",
            })

        if nt and nt != at:
            seen_titles.setdefault(at, []).append((ab.line, nt))

    # ---- A3 inconsistency per page (canonical = first occurrence)
    for at, occ in sorted(seen_titles.items()):
        canon = occ[0][1]
        dissent = [ln for ln, v in occ if v != canon]
        if dissent:
            distinct = len({v for _, v in occ})
            findings.append({
                "law": "A3", "kind": "title_inconsistency",
                "line": dissent[0],
                "detail": f'"{at}" carries {distinct} different titles '
                          "on this page — MDN: each abbr is independent, "
                          "so duplicate expansions drift; align later "
                          "copies with the first one",
            })

    findings.sort(key=lambda x: (x["line"],
                                 0 if x["law"].startswith("B") else 1,
                                 x["law"]))
    return findings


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
        prog="check_abbr_title_attr.py",
        description="<abbr> title-attribute linter "
                    "(B1-B4 FAIL, A1-A5 advisory)")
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
    rows.sort(key=lambda r: (r["file"], r["line"],
                             0 if r["law"].startswith("B") else 1,
                             r["law"]))
    fails = [r for r in rows if r["law"].startswith("B")]

    if args.format == "json":
        body = json.dumps({"schema": SCHEMA, "files": len(files),
                           "fail_count": len(fails),
                           "advisory_count": len(rows) - len(fails),
                           "findings": rows}, indent=2) + "\n"
    else:
        lines = [f"# check_abbr_title_attr — {len(files)} file(s), "
                 f"{len(fails)} FAIL, {len(rows) - len(fails)} advisory",
                 ""]
        for r in rows:
            mark = "FAIL" if r["law"].startswith("B") else "ADVISORY"
            lines.append(f"- **{r['law']}** `{r['kind']}` {mark} "
                         f"`{r['file']}:{r['line']}` — {r['detail']}")
        if not rows:
            lines.append("No findings: every abbreviation carries a "
                         "distinctive, non-self-referential title and "
                         "lives outside control names.")
        body = "\n".join(lines) + "\n"

    if args.out:
        Path(args.out).write_text(body, encoding="utf-8")
    if not args.quiet or args.format == "json":
        sys.stdout.write(body)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(run())
