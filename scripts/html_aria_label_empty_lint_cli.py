#!/usr/bin/env python3
"""W349 — HTML empty aria-label / dangling aria-labelledby lint CLI
(read-only, stdlib-only, offline). Schema ``l3-portfolio/html-aria-label-empty-lint/v1``.

WHY THIS EXISTS, AND WHAT IT IS NOT. Four tools in this repo read
``aria-labelledby``, and every one of them resolves references only INSIDE
its own element scope:

  * ``scripts/check_accessibility_labels.py`` (W326) resolves labelledby
    idrefs only for ``<video>/<a>/<button>`` (its ``control_label_missing``
    / dangling-token frame); a dangling id on ``<div role=dialog>`` or an
    ``<input>`` is invisible to it.
  * ``scripts/html_dialog_aria_label_audit_cli.py`` (W182) is DIALOG-scoped:
    N4 resolves ``aria-describedby`` and N9 ``aria-details`` dangling, but
    only for dialogs, and its docstring names the tree-level case as not
    owned by it.
  * ``scripts/aria_landmark_audit_cli.py`` (W268) covers landmarks only;
    ``svg_aria_label_audit_cli.py`` / ``portfolio_inline_svg_title_cli.py``
    (W143 family) cover svg roots only.

The parent lane additionally owns ``l3-portfolio/scripts/html_aria_label_empty_cli.py``
(W148): the tree-wide EMPTY-attribute census (bare / zero-length /
whitespace / invisible-unicode ``aria-label`` plus blank idref LISTS), with
rc contract 0/1/2/3 and idref RESOLUTION explicitly out of its axis. This
CLI is the resolution axis and the per-element cross-attribute join, shipped
on this repo's CI surface (the W148 file is not importable from
ai-eval-portfolio and does not answer "does this reference go anywhere?").

Under the accessible-name computation
(https://www.w3.org/TR/accname-1.2/ — step 2C: ``aria-labelledby`` takes
PRECEDENCE over ``aria-label`` and over content; step 2F: an ``aria-label``
contributes only when not whitespace-trimmed-empty), three silent failures
exist that no scoped tool in this repo decides:

  1. ``aria-labelledby`` pointing at an id that does not exist: the name
     computation drops the reference and the element falls back to
     name-from-content, i.e. an icon-only button named nothing. axe-core
     historically did NOT check invalid id values at all
     (github.com/dequelabs/axe-core/issues/2620), and frameworks emit
     dangling ids unconditionally
     (github.com/vuetifyjs/vuetify/issues/608 — 0 of 608 components checked
     existence).
  2. ``aria-labelledby`` pointing at an element whose subtree text is EMPTY
     (``<span id="t"></span>``): the reference RESOLVES — the id exists, so
     every existence-only checker passes — yet the computed name is "".
  3. ``aria-label`` present alongside a working ``aria-labelledby``: authors
     write both (html5accessibility.com/stuff/2022-04-03/aria-labelledby-usage-notes/,
     zenn.dev/uhyo/articles/aria-label-and-labelledby) and under 2C the
     label is dead weight whose drift nobody surfaces.

LAWS (per element; one finding per element+code)
------------------------------------------------
E1 ``label_empty``           (error)    ``aria-label`` present, value
    whitespace/invisible-only after entity decoding (HTMLParser decodes
    references inside attribute values, so ``&#8203;`` lands as U+200B).
    Bare ``aria-label`` (written with no ``=``) parses to ``None`` ->
    qualifier ``bare-attribute``. Accname 2F: the label is inert, the
    element silently falls through to name-from-content.
E2 ``labelledby_dangling``   (error)    a non-blank token in
    ``aria-labelledby`` matches no element ``id`` on the page (exact,
    case-sensitive — HTML ids are case-sensitive).
E3 ``labelledby_blank``      (advisory) ``aria-labelledby`` present but its
    value trims to an empty idref list.
E4 ``target_subtree_empty``  (error)    a labelledby token RESOLVES but the
    target element's rendered subtree text (tags stripped, entities decoded,
    invisible codepoints removed) is empty — the contribution is nothing.
E5 ``labelledby_js_dynamic`` (advisory) the token matches no static ``id=``
    but DOES appear as an ``id=`` written by a script the page loads (inline
    or same-tree ``<script src>``): the reference resolves only at runtime.
    Downgraded from E2 so a JS-injected drawer — a legitimate pattern, and
    the flagship's own deep-dive implementation — never reddens the build,
    while staying visible: with the script absent or failed, the element has
    no name at all.
A1 ``label_shadowed``        (advisory) the element carries BOTH a non-blank
    ``aria-label`` and a ``aria-labelledby`` with at least one non-blank
    token: accname 2C drops the aria-label entirely; the inert value is
    quoted in the detail so label/label drift becomes visible.

Deliberately NOT owned here: hidden-target references (``display:none`` /
``hidden`` targets ARE referenceable under accname — disclosure and toggle
widgets rely on it; davidmacd.com/blog/does-aria-override-static-backup.html),
``aria-describedby`` tree-wide (W182 owns it for dialogs; generalising it is
a follow-up, not this contract), computed-nameless verdicts for controls
(W326 A4), duplicate ids (W145 family — a duplicate-id target resolves
against its FIRST occurrence here), the parent-tree blank-label census
(W148), image alt text (W348).

Determinism: the in-memory payload carries no clock; two runs over the same
tree are byte-identical. ``generated_at_utc``/``runtime_s`` are prepended by
``main`` ONLY for ``--json-out``.
Exit: 0 clean (no findings, or advisories-only without --strict-advisories)
· 1 findings (any error, or any advisory under --strict-advisories)
· 2 bad usage: no --root, nonexistent root, unsupported root type, output
path inside a scanned root, ceilings below 1, zero HTML pages matched, or a
refused legacy/historical root.
Read-only: never writes the scanned tree; the only writes are the two
operator-named output files.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/html-aria-label-empty-lint/v1"

# \s in Python does NOT match U+00AD / U+200B..U+200F / U+2060 / U+FEFF, so
# an invisible-only label survives a naive .strip() and looks populated.
_INVISIBLE = "\u00ad\u200b\u200c\u200d\u200e\u200f\u2060\ufeff"
_INVISIBLE_RE = re.compile("[" + _INVISIBLE + "]")

SKIP_DIRS = frozenset({".git", "node_modules", "__pycache__", ".venv",
                       ".pytest_cache", ".mypy_cache", "venv"})
# Historical record trees (fleet rule): refused fail-closed.
BANNED_ROOTS = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
# The archived pre-2026-11 site is out of scope for the live portfolio audit.
DEFAULT_EXCLUDES = [r"/archive-2026-11/"]

HTML_SUFFIXES = (".html", ".htm")

VOID_ELEMENTS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
})
# Ceiling for the runtime-id harvest: a bundle bigger than this is not read.
SCRIPT_MAX_KIB = 2048

LAWS = {
    "E1": ("label_empty", "error"),
    "E2": ("labelledby_dangling", "error"),
    "E3": ("labelledby_blank", "advisory"),
    "E4": ("target_subtree_empty", "error"),
    "E5": ("labelledby_js_dynamic", "advisory"),
    "A1": ("label_shadowed", "advisory"),
}

# id= written inside JS strings/templates: '<h2 id="deep-title">'. A token
# that matches no static id but appears here is DOWNGRADED from E2 (error)
# to E5 (advisory): the reference is runtime-valid on a scripted page (the
# live drawer pattern) yet silently broken if the script never loads —
# tooling must see it without the flagship turning the build red. The
# harvest is deliberately broad (substring scan of inline + sibling .js)
# to fail open toward advisory.
_JS_ID_RE = re.compile(r"""id\s*=\s*\\?["'`]([A-Za-z][\w:.-]*)\\?["'`]""")


def blank(value: str | None) -> bool:
    """True when an attribute value contributes no visible characters."""
    if value is None:
        return True
    return not _INVISIBLE_RE.sub("", value).strip()


def qualifier(value: str | None, bare: bool) -> str:
    """How an empty label was written — the fixer's hint."""
    if bare:
        return "bare-attribute"
    text = value or ""
    if text == "":
        return "zero-length"
    stripped = _INVISIBLE_RE.sub("", text)
    if stripped != text and not stripped.strip():
        return "invisible-unicode"
    return "whitespace"


class _Element:
    """One element that carries a name attribute this CLI cares about."""

    __slots__ = ("tag", "line", "has_label", "label", "bare", "has_refs",
                 "refs")

    def __init__(self, tag: str, line: int) -> None:
        self.tag = tag
        self.line = line
        self.has_label = False
        self.label: str | None = None      # None = absent, or bare attribute
        self.bare = False                  # written `aria-label` with no `=`
        self.has_refs = False              # aria-labelledby present at all
        self.refs = ""                     # decoded value (bare -> "")


class _Collector(HTMLParser):
    """Pass 1: collect every ``id`` and every labelled element on the page.

    Attribute VALUES are entity-decoded by HTMLParser (convert_charrefs),
    so ``aria-label="&#8203;"`` arrives as a real U+200B. Rawtext bodies
    (script/style) are delivered through handle_data, never as tags, so a
    JS string containing ``aria-label=`` cannot fabricate a finding (W128
    guard class)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: dict[str, int] = {}
        self.elements: list[_Element] = []
        self.scripts: list[str] = []
        self.inline_js: list[str] = []
        self._script = 0

    def _open(self, tag: str, attrs, self_closing: bool) -> None:
        el = _Element(tag, self.getpos()[0])
        for name, value in attrs:
            low = name.lower()
            if low == "id" and value:
                self.ids.setdefault(value, self.getpos()[0])
            elif low == "aria-label" and not el.has_label:
                # duplicate attributes: HTML keeps the FIRST one
                el.has_label = True
                el.label = value
                el.bare = value is None
            elif low == "aria-labelledby" and not el.has_refs:
                # duplicate attributes: HTML keeps the FIRST one; a bare
                # `aria-labelledby` normalizes to "" (getAttribute -> "")
                el.has_refs = True
                el.refs = "" if value is None else value
        if el.has_label or el.has_refs:
            self.elements.append(el)
        if tag.lower() == "script":
            for name, value in attrs:
                if name.lower() == "src" and value:
                    self.scripts.append(value)

    def handle_starttag(self, tag, attrs) -> None:
        self._open(tag, attrs, False)
        if tag.lower() == "script":
            self._script += 1

    def handle_startendtag(self, tag, attrs) -> None:
        self._open(tag, attrs, True)

    def handle_endtag(self, tag) -> None:
        if tag.lower() == "script" and self._script:
            self._script -= 1

    def handle_data(self, data) -> None:
        # rawtext body of a <script>: only ever used for the E5 id harvest,
        # never for element parsing
        if self._script:
            self.inline_js.append(data)


class _Subtree(HTMLParser):
    """Pass 2 for one target id: does that element render any text?

    ``found`` stays False when the id is on no element; ``done`` marks the
    target closed. script/style subtrees never contribute (accname uses
    rendered text)."""

    def __init__(self, want: str) -> None:
        super().__init__(convert_charrefs=True)
        self.want = want
        self.found = False
        self.depth = 0
        self.closed = False
        self.chunks: list[str] = []
        self._suppress = 0

    def _match(self, attrs) -> bool:
        return any(n.lower() == "id" and v == self.want for n, v in attrs)

    def handle_starttag(self, tag, attrs) -> None:
        if self.closed:
            return
        if self.depth == 0:
            if self._match(attrs):
                self.found = True
                self.depth = 1
                if tag.lower() in VOID_ELEMENTS:
                    self.closed = True
                elif tag.lower() in ("script", "style"):
                    self._suppress += 1
        else:
            self.depth += 1
            if tag.lower() in ("script", "style"):
                self._suppress += 1

    def handle_startendtag(self, tag, attrs) -> None:
        if self.closed:
            return
        if self.depth == 0:
            if self._match(attrs):
                self.found = True
                self.closed = True
        # a self-closing element inside the target contributes no text

    def handle_endtag(self, tag) -> None:
        if self.closed or self.depth == 0:
            return
        self.depth -= 1
        if tag.lower() in ("script", "style") and self._suppress:
            self._suppress -= 1
        if self.depth == 0:
            self.closed = True

    def handle_data(self, data) -> None:
        if self.depth > 0 and not self._suppress:
            self.chunks.append(data)


def subtree_is_empty(want: str, body: str) -> bool:
    """Rendered-text emptiness of the element whose id == want."""
    p = _Subtree(want)
    try:
        p.feed(body)
        p.close()
    except Exception:
        return False
    if not p.found:
        return False          # dangling is E2's business, not E4's
    text = "".join(p.chunks)
    return not _INVISIBLE_RE.sub("", text).strip()


def _script_targets(page_path: Path, root: Path, src: str) -> list[Path]:
    """Local files a ``<script src>`` could load, in resolution order.

    Remote and data URLs are skipped (this CLI never touches the network);
    site-absolute paths resolve against the scanned root, anything else
    against the page directory. Candidates outside the root are refused."""
    url = re.split(r"[?#]", src.strip())[0]
    if not url or "://" in url or url.startswith("//"):
        return []
    if url.lower().startswith("data:"):
        return []
    rel = url.lstrip("/")
    out: list[Path] = []
    for base in (page_path.parent, root):
        try:
            cand = (base / rel).resolve()
        except OSError:
            continue
        if not cand.is_file() or cand in out:
            continue
        if cand != root and root not in cand.parents:
            continue
        out.append(cand)
    return out


def harvest_runtime_ids(col: _Collector, page_path: Path | None,
                        root: Path | None) -> set[str]:
    """The ids this page's JavaScript can create at runtime.

    A substring scan, not a JS parser: we only need the SET of id spellings
    the page could produce, and over-matching fails open toward the E5
    advisory instead of a false E2 error.
    """
    texts = list(col.inline_js)
    if page_path is not None and root is not None:
        for src in col.scripts:
            for cand in _script_targets(page_path, root, src):
                if cand.suffix.lower() not in (".js", ".mjs", ".cjs"):
                    continue
                try:
                    if cand.stat().st_size > SCRIPT_MAX_KIB * 1024:
                        continue
                    texts.append(cand.read_text(encoding="utf-8",
                                                errors="replace"))
                except OSError:
                    continue
                break
    ids: set[str] = set()
    for text in texts:
        ids.update(_JS_ID_RE.findall(text))
    return ids


def audit_page(rel: str, body: str, page_path: Path | None = None,
               root: Path | None = None) -> tuple[list[dict], Counter, dict]:
    """One page -> findings, per-law counts, census slice."""
    col = _Collector()
    try:
        col.feed(body)
        col.close()
    except Exception as exc:                       # noqa: BLE001
        return [], Counter(), {"page": rel, "labels": 0, "refs": 0,
                               "unparsable": type(exc).__name__}

    findings: list[dict] = []
    counts: Counter = Counter()
    empty_memo: dict[str, bool] = {}
    js_ids = harvest_runtime_ids(col, page_path, root)

    def push(el: _Element, code: str, detail: str) -> None:
        counts[code] += 1
        findings.append({"page": rel, "line": el.line, "tag": el.tag,
                         "code": code, "law": LAWS[code][0],
                         "severity": LAWS[code][1], "detail": detail})

    for el in col.elements:
        label_blank = blank(el.label)
        tokens = ([t for t in re.split(r"\s+", (el.refs or "").strip()) if t]
                  if el.has_refs else [])
        if el.has_refs and not tokens:
            push(el, "E3", 'aria-labelledby is present but its idref list is '
                           'empty — no name contribution at all')
        resolved: list[str] = []
        dangling: list[str] = []
        runtime: list[str] = []
        for tok in tokens:
            if tok in col.ids:
                resolved.append(tok)
            elif tok in js_ids:
                runtime.append(tok)
            else:
                dangling.append(tok)
        if dangling:
            push(el, "E2", 'aria-labelledby token(s) ' +
                 ", ".join('"%s"' % t for t in dangling) +
                 ' match no element id on this page — accname 2C drops the '
                 'reference and the element falls back to name-from-content')
        if runtime:
            push(el, "E5", 'aria-labelledby token(s) ' +
                 ", ".join('"%s"' % t for t in runtime) +
                 ' match no static id but ARE written as id= by a script this '
                 'page loads — resolvable only at runtime, nameless without JS')
        for tok in resolved:
            if tok not in empty_memo:
                empty_memo[tok] = subtree_is_empty(tok, body)
            if empty_memo[tok]:
                push(el, "E4", f'aria-labelledby token "{tok}" resolves to the '
                               f'id= at line {col.ids[tok]} but that subtree '
                               f'renders no text — the computed name '
                               f'contributes nothing')
        if el.has_label and label_blank:
            push(el, "E1", f"aria-label is {qualifier(el.label, el.bare)}; "
                           f"accname 2F drops it and the element falls "
                           f"through to name-from-content")
        elif el.has_label and tokens:
            push(el, "A1", 'aria-label is shadowed: accname step 2C prefers '
                           'aria-labelledby, so the inert label reads "' +
                 (el.label or "").strip()[:60] + '"')

    census = {"page": rel, "labels": sum(1 for e in col.elements if e.has_label),
              "refs": sum(1 for e in col.elements if e.has_refs),
              "runtime_ids": len(js_ids),
              "unparsable": False}
    return findings, counts, census


def iter_pages(roots: list[Path], excludes: list[str], max_files: int,
               max_file_kib: int):
    seen: set[Path] = set()
    emitted = 0
    for root in roots:
        files = [root] if root.is_file() else sorted(root.rglob("*"))
        for path in files:
            if not path.is_file() or path.suffix.lower() not in HTML_SUFFIXES:
                continue
            if any(part in SKIP_DIRS for part in path.parts):
                continue
            if any(re.search(x, str(path)) for x in excludes):
                continue
            rp = path.resolve()
            if rp in seen:
                continue
            seen.add(rp)
            if emitted >= max_files:
                return
            if path.stat().st_size > max_file_kib * 1024:
                continue
            rel = rp.relative_to(root.parent).as_posix() if root.is_file() \
                else path.relative_to(root).as_posix()
            emitted += 1
            yield rel, path, root


def build_payload(roots: list[Path], excludes: list[str],
                  strict_advisories: bool, max_files: int,
                  max_file_kib: int) -> dict:
    all_findings: list[dict] = []
    law_counts: Counter = Counter()
    tag_counts: Counter = Counter()
    pages_scanned = 0
    unparsable: list[str] = []
    labels = refs = runtime = 0
    for rel, path, root in iter_pages(roots, excludes, max_files, max_file_kib):
        pages_scanned += 1
        body = path.read_text(encoding="utf-8", errors="replace")
        findings, counts, census = audit_page(rel, body, path, root)
        all_findings.extend(findings)
        for f in findings:
            tag_counts[f["tag"]] += 1
        law_counts.update(counts)
        if census["unparsable"]:
            unparsable.append(rel)
        labels += census["labels"]
        refs += census["refs"]
        runtime += census["runtime_ids"]

    errors = sum(n for c, n in law_counts.items() if LAWS[c][1] == "error")
    advisories = sum(n for c, n in law_counts.items()
                     if LAWS[c][1] == "advisory")
    all_findings.sort(key=lambda f: (f["page"], f["line"], f["code"]))
    return {
        "schema": SCHEMA,
        "config": {"roots": [str(r) for r in roots],
                   "excludes": excludes,
                   "strict_advisories": strict_advisories,
                   "max_files": max_files, "max_file_kib": max_file_kib},
        "summary": {
            "pages_scanned": pages_scanned,
            "unparsable": unparsable,
            "aria_label_attrs": labels,
            "aria_labelledby_attrs": refs,
            "runtime_script_ids": runtime,
            "errors": errors,
            "advisories": advisories,
            "clean": errors == 0 and advisories == 0,
            "by_law": dict(sorted(law_counts.items())),
            "by_tag": dict(tag_counts.most_common()),
        },
        "findings": all_findings,
    }


def render_md(payload: dict) -> str:
    s = payload["summary"]
    out: list[str] = ["# HTML aria-label / aria-labelledby lint (W349)\n",
                      f"- schema: `{payload['schema']}`",
                      "- roots: " + ", ".join(f"`{r}`"
                                              for r in payload["config"]["roots"]),
                      "- law table: " + ", ".join(
                          f"**{c}** {n} ({sev})"
                          for c, (n, sev) in sorted(LAWS.items())),
                      "", "## Census\n",
                      f"- pages scanned: {s['pages_scanned']}; unparsable: "
                      f"{len(s['unparsable'])}",
                      f"- `aria-label` attributes: {s['aria_label_attrs']}; "
                      f"`aria-labelledby` attributes: {s['aria_labelledby_attrs']}",
                      f"- errors: {s['errors']}; advisories: {s['advisories']}"
                      + ("" if payload["config"]["strict_advisories"]
                         else " (rc-neutral)"),
                      "- finding tags: " + (", ".join(
                          f"{t} {n}" for t, n in sorted(
                              s["by_tag"].items(), key=lambda kv: (-kv[1], kv[0])))
                          if s["by_tag"] else "none"),
                      "", f"## Findings — {len(payload['findings'])} "
                      f"({s['errors']} error, {s['advisories']} advisory)\n"]
    for f in payload["findings"]:
        out.append(f"- **{f['code']}** ({f['severity']}) `{f['page']}:{f['line']}` "
                   f"<{f['tag']}> — {f['detail']}")
    if not payload["findings"]:
        out.append("- none")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="html_aria_label_empty_lint_cli.py",
        description="Read-only audit of empty aria-label strings and "
                    "unresolved aria-labelledby references across HTML "
                    "pages. rc 0 clean · 1 findings · 2 bad usage.")
    ap.add_argument("--root", action="append", default=[],
                    help="directory or single .html file to scan; repeatable")
    ap.add_argument("--exclude", action="append", default=[],
                    help="regex matched against the full path; repeatable "
                         "(additive to the archived-site default)")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisory findings move rc to 1")
    ap.add_argument("--max-files", type=int, default=5000)
    ap.add_argument("--max-file-kib", type=int, default=4096)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    args = ap.parse_args(argv)

    if not args.root:
        print("error: at least one --root is required", file=sys.stderr)
        return 2
    if args.max_files < 1 or args.max_file_kib < 1:
        print("error: --max-files and --max-file-kib must be >= 1",
              file=sys.stderr)
        return 2
    roots: list[Path] = []
    for raw in args.root:
        try:
            rp = Path(raw).resolve()
        except OSError as exc:
            print(f"error: cannot resolve --root {raw}: {exc}", file=sys.stderr)
            return 2
        if not rp.exists():
            print(f"error: --root does not exist: {raw}", file=sys.stderr)
            return 2
        for banned in BANNED_ROOTS:
            if str(rp) == banned or str(rp).startswith(banned + "/"):
                print(f"error: --root {raw} is inside the historical tree "
                      f"{banned}; point --root at the portfolio instead",
                      file=sys.stderr)
                return 2
        if rp.is_dir() or rp.suffix.lower() in HTML_SUFFIXES:
            roots.append(rp)
        else:
            print(f"error: --root is neither a directory nor an .html file: "
                  f"{raw}", file=sys.stderr)
            return 2

    for out in (args.json_out, args.md_out):
        if not out:
            continue
        op = Path(out).resolve()
        for r in roots:
            if r.is_dir() and (op == r or r in op.parents):
                print(f"error: output path {out} resolves inside scanned root "
                      f"{r}; outputs must be outside the audited tree",
                      file=sys.stderr)
                return 2

    payload = build_payload(roots, DEFAULT_EXCLUDES + args.exclude,
                           args.strict_advisories, args.max_files,
                           args.max_file_kib)
    s = payload["summary"]
    if s["pages_scanned"] == 0:
        print("error: the supplied --root set matched zero HTML pages",
              file=sys.stderr)
        return 2

    rc = 0 if s["errors"] == 0 and (not args.strict_advisories
                                    or s["advisories"] == 0) else 1
    print(f"{SCHEMA}: pages {s['pages_scanned']}, "
          f"labels {s['aria_label_attrs']}, refs {s['aria_labelledby_attrs']}, "
          f"errors {s['errors']}, advisories {s['advisories']} -> rc {rc}")
    for code, (law, sev) in sorted(LAWS.items()):
        if s["by_law"].get(code):
            print(f"  {code} {law} ({sev}): {s['by_law'][code]}")
    for f in payload["findings"][:40]:
        print(f"  {f['page']}:{f['line']} <{f['tag']}> {f['code']} {f['law']}"
              f" — {f['detail']}")
    if len(payload["findings"]) > 40:
        print(f"  ... {len(payload['findings']) - 40} more; see --json-out")

    if args.json_out:
        full = {"generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                  time.gmtime()),
                "runtime_s": round(time.time() - _T0, 4)}
        full.update(payload)
        Path(args.json_out).write_text(
            json.dumps(full, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(payload), encoding="utf-8")
    return rc


_T0 = time.time()

if __name__ == "__main__":
    raise SystemExit(main())
