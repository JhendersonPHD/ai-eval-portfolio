#!/usr/bin/env python3
"""W370 (mm4, 2026-12-26) — code-block language-* class + copy-safety linter.

Every ``<pre>`` that holds a ``<code>`` is a copy target a reader can lift
whole; syntax highlighters (highlight.js, Prism) only light it when a
``language-x`` class rides the element, and browsers make or break the
copied text on the newlines around the last line. This linter audits both,
offline, stdlib-only:

FAIL (rc 1):
  K1 missing_language        a pre>code block whose <pre> and <code> carry
                             no highlightable language: no ``language-*``
                             token, no bare registry alias, and no explicit
                             escape (``nohighlight`` / ``plaintext`` /
                             ``plain`` / ``text`` / ``none`` / ``no-language``
                             / ``notranslate``). kinds:
                               no_class            no class attribute anywhere
                               css_only_classes    classes present but none
                                                   are language-shaped
  K2 conflicting_language    <pre> and <code> name DIFFERENT canonical
                             languages (pre wins in hljs; Prism reads code
                             first — the two disagree silently).
  K3 duplicate_language      one element lists 2+ ``language-*`` tokens
                             (language-python language-bash: first-wins is
                             library-version behaviour, not intent).
  K4 copy_trailing_blank     code content ends with 2+ newlines (or 1
                             newline plus trailing spaces): after the
                             parser strips the one newline directly after
                             <pre>, the copied selection still carries
                             blank line(s) — pasting into a shell runs an
                             empty command, into an editor leaves a phantom
                             line (meta.stackexchange 362161; tiptap 8541).

ADVISORY (rc-neutral):
  A1 non_normalized_class    bare registry alias used (class="bash") instead
                             of class="language-bash" — hljs README
                             recommends the language-* form for consistency.
  A2 trailing_newline        content ends with exactly one \n: parser-safe
                             copy, but the newline is selected; census for
                             the overhaul.
  A3 empty_code_block        <code> content is whitespace-only: nothing to
                             highlight, nothing to copy.

Language tokens resolve against tools/hljs_language_aliases.txt (generated
from highlight.js SUPPORTED_LANGUAGES.md + Prism core ids). An element with
no <code> descendant is a styled text panel, not a highlightable block —
out of scope by design; only pre>code pairs are audited.

rc law: 0 clean (advisories allowed), 1 any FAIL, 2 bad invocation /
unreadable input. Deterministic: findings sorted by (file, line, law).

Usage:
    check_code_block_lang_attr.py PATH [PATH ...]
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

SCHEMA = "l3-portfolio/check-code-block-lang-attr/v1"

HERE = Path(__file__).resolve().parent
ALIASES_FILE = HERE / "hljs_language_aliases.txt"

# escape tokens: the author said "do not highlight this"
_ESCAPES = {"nohighlight", "plaintext", "plain", "text", "none",
            "no-language", "notranslate"}

_VOID = {"img", "br", "hr", "meta", "link", "input", "source", "wbr",
         "col", "base", "area", "track", "param"}
_IGNORE = {"script", "style", "noscript", "template"}


def load_registry() -> frozenset[str]:
    """Lowercased canonical names + aliases from the sidecar file."""
    toks: set[str] = set()
    for line in ALIASES_FILE.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            continue
        toks.update(t for t in line.split() if re.fullmatch(r"[a-z0-9+#.\-]+", t))
    return frozenset(toks)


class Node:
    __slots__ = ("tag", "attrs", "line", "raw", "parent", "kids", "bucket",
                 "ignore")

    def __init__(self, tag, attrs, line, raw, parent):
        self.tag = tag
        self.attrs = dict(attrs)
        self.line = line
        self.raw = raw          # verbatim start-tag text (for pre rule)
        self.parent: Node | None = parent
        self.kids: list[Node] = []
        self.bucket: list[str] = []
        self.ignore = False


class _TreeParser(HTMLParser):
    """Element tree with verbatim raw start tags + text buckets."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("#doc", [], 0, "", None)
        self.cur = self.root
        self._strip_next: Node | None = None

    def handle_starttag(self, tag, attrs):
        line, col = self.getpos()
        raw = self.get_starttag_text() or ""
        node = Node(tag, attrs, line, raw, self.cur)
        node.ignore = self.cur.ignore or tag in _IGNORE
        self.cur.kids.append(node)
        # the "\n right after <pre>" rule dies at any following token
        self._strip_next = node if tag == "pre" else None
        if tag in _VOID:
            return
        self.cur = node

    def handle_startendtag(self, tag, attrs):
        line, col = self.getpos()
        raw = self.get_starttag_text() or ""
        node = Node(tag, attrs, line, raw, self.cur)
        node.ignore = self.cur.ignore or tag in _IGNORE
        self.cur.kids.append(node)
        self._strip_next = None

    def handle_endtag(self, tag):
        n = self.cur
        while n is not self.root and n.tag != tag:
            n = n.parent
        if n is not self.root:
            self.cur = n.parent
        self._strip_next = None

    def handle_data(self, data):
        if self.cur.ignore:
            return
        if self._strip_next is self.cur and data.startswith("\n"):
            # parser rule: ONE \n directly after <pre> never reaches the DOM
            self._strip_next = None
            data = data[1:]
            if not data:
                return
        n = self.cur
        while n is not self.root:
            n.bucket.append(data)
            n = n.parent


def _walk(node: Node):
    yield node
    for k in node.kids:
        yield from _walk(k)


def _first_code(pre: Node) -> Node | None:
    for d in _walk(pre):
        if d is not pre and d.tag == "code" and not d.ignore:
            return d
    return None


def _class_tokens(el: Node) -> list[str]:
    return (el.attrs.get("class") or "").lower().split()


def _lang_of(el: Node, registry: frozenset[str]):
    """(canon|'ESCAPE', bare_flag, dup_flag) or None for this element.

    canon 'ESCAPE' means an explicit no-highlight token; bare_flag counts
    language-* tokens on this element (K3 if >1); first bare alias seen is
    normalised to its language-* canon but reported via bare_flag callers.
    """
    toks = _class_tokens(el)
    explicit = [t[9:] for t in toks if t.startswith("language-") and len(t) > 9]
    if any(t in _ESCAPES for t in toks):
        return ("ESCAPE", False, len(explicit))
    if explicit:
        return (explicit[0], False, len(explicit))
    bare = [t for t in toks if t in registry]
    if bare:
        return (bare[0], True, 0)
    return None


def audit_text(text: str, registry: frozenset[str] | None = None) -> list[dict]:
    """Findings for one HTML document (no file label)."""
    if registry is None:
        registry = load_registry()
    tp = _TreeParser()
    tp.feed(text)
    tp.close()
    findings: list[dict] = []

    for pre in [n for n in _walk(tp.root) if n.tag == "pre" and not n.ignore]:
        code = _first_code(pre)
        if code is None:
            continue  # styled text panel, not a highlightable block

        line = min(pre.line, code.line)
        lp = _lang_of(pre, registry)
        lc = _lang_of(code, registry)

        # K3: two language-* tokens on one element
        for el, lang in ((pre, lp), (code, lc)):
            if lang and lang[2] > 1:
                findings.append({
                    "law": "K3", "kind": "duplicate_language",
                    "line": el.line,
                    "detail": f"<{el.tag}> lists multiple language-* tokens: "
                              f"{' '.join(t for t in _class_tokens(el) if t.startswith('language-'))}",
                })

        escaped = (lp and lp[0] == "ESCAPE") or (lc and lc[0] == "ESCAPE")
        if not escaped:
            if lp is None and lc is None:
                toks = _class_tokens(pre) + _class_tokens(code)
                findings.append({
                    "law": "K1",
                    "kind": "css_only_classes" if toks else "no_class",
                    "line": line,
                    "detail": "pre>code has no language-* class and no "
                              "highlightable alias"
                              + (f"; classes seen: {' '.join(sorted(set(toks)))[:64]}"
                                 if toks else ""),
                })
            elif lp and lc and lp[0] != lc[0]:
                findings.append({
                    "law": "K2", "kind": "conflicting_language",
                    "line": line,
                    "detail": f"<pre> says language-{lp[0]}, <code> says "
                              f"language-{lc[0]} — highlighters disagree "
                              f"(pre wins in hljs, code first in Prism)",
                })
            # A1: bare alias used where language-* is the documented form
            for el, lang in ((pre, lp), (code, lc)):
                if lang and lang[1]:
                    findings.append({
                        "law": "A1", "kind": "non_normalized_class",
                        "line": el.line,
                        "detail": f'<{el.tag}> uses bare alias class '
                                  f'"{lang[0]}" — normalize to '
                                  f'"language-{lang[0]}" (hljs README)',
                    })

        # copy-safety on the code content
        content = "".join(code.bucket)
        if not content.strip():
            findings.append({
                "law": "A3", "kind": "empty_code_block", "line": code.line,
                "detail": "code content is whitespace-only",
            })
        else:
            trailing_ws = content[len(content.rstrip()):]
            n_nl = trailing_ws.count("\n")
            if n_nl >= 2 or (n_nl == 1 and trailing_ws.rstrip("\n")):
                findings.append({
                    "law": "K4", "kind": "copy_trailing_blank",
                    "line": code.line,
                    "detail": f"content ends with {n_nl} newline(s)"
                              + (" + spaces" if trailing_ws.rstrip("\n") else "")
                              + " — copied text carries a blank line",
                })
            elif n_nl == 1:
                findings.append({
                    "law": "A2", "kind": "trailing_newline",
                    "line": code.line,
                    "detail": "content ends with exactly one newline — "
                              "selected on copy (census for the overhaul)",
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


def audit_file(path: Path, registry: frozenset[str]) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    tp = _TreeParser()
    tp.feed(text)
    tp.close()
    pres = [n for n in _walk(tp.root) if n.tag == "pre" and not n.ignore]
    pairs = sum(1 for n in pres if _first_code(n) is not None)
    return {"file": str(path), "findings": audit_text(text, registry),
            "pres": len(pres), "pairs": pairs}


def render_md(census: dict, rows: list[dict]) -> str:
    fails = [r for r in rows if r["law"].startswith("K")]
    lines = ["# Code-block language-attr + copy-safety report",
             "",
             "| metric | value |", "|---|---|",
             f"| files | {census['files_total']} |",
             f"| pre elements | {census['pres_total']} |",
             f"| pre>code blocks audited | {census['pairs_total']} |",
             f"| K1 missing language | {census['k1']} |",
             f"| K2 conflicting language | {census['k2']} |",
             f"| K3 duplicate language | {census['k3']} |",
             f"| K4 copy trailing blank | {census['k4']} |",
             f"| advisories | {census['advisories']} |",
             ""]
    if not rows:
        lines.append("No findings. Every pre>code block is named (or "
                     "explicitly escaped) and copies clean.")
        return "\n".join(lines) + "\n"
    lines += ["| sev | file | line | law | kind | detail |", "|---|---|---|"
              "---|---|---|"]
    for r in rows:
        sev = "FAIL" if r["law"].startswith("K") else "adv"
        lines.append(f"| {sev} | {r['file']} | {r['line']} | {r['law']} | "
                     f"{r['kind']} | {r['detail']} |")
    lines.append("")
    lines.append(f"{len(fails)} FAIL finding(s), "
                 f"{len(rows) - len(fails)} advisory(ies).")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="pre>code language-* class + copy-safety linter (W370 mm4)")
    ap.add_argument("paths", nargs="+", help="HTML files or directories")
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--out", help="write report to FILE instead of stdout")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress stdout (with --out)")
    args = ap.parse_args(argv)

    registry = load_registry()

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
    pres_total = pairs_total = 0
    for f in files:
        try:
            r = audit_file(f, registry)
        except OSError as exc:
            print(f"unreadable: {f}: {exc}", file=sys.stderr)
            return 2
        pres_total += r["pres"]
        pairs_total += r["pairs"]
        for finding in r["findings"]:
            rows.append({"file": str(f), **finding})

    fails = [r for r in rows if r["law"].startswith("K")]
    census = {
        "files_total": len(files),
        "pres_total": pres_total,
        "pairs_total": pairs_total,
        "k1": sum(1 for r in rows if r["law"] == "K1"),
        "k2": sum(1 for r in rows if r["law"] == "K2"),
        "k3": sum(1 for r in rows if r["law"] == "K3"),
        "k4": sum(1 for r in rows if r["law"] == "K4"),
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
