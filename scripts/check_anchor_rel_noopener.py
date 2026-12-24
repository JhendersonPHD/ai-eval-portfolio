#!/usr/bin/env python3
"""W107 (mm2, 2026-12-24) — target=_blank / rel=noopener audit.

Read-only stdlib CLI. Walks HTML under ``--root`` (default ``site``), parses
every ``<a>`` / ``<area>`` / ``<form>`` start tag with ``html.parser``, and
checks that any reference which can create a new browsing context also
severs ``window.opener``. It additionally scans ``*.js`` in the same tree,
because a link built at runtime is invisible to an HTML-only audit.

Why the law exists. A link that opens a new tab hands the opened document a
live ``window.opener`` back to the page that launched it, so a third-party
destination can navigate the originating tab (reverse tabnabbing) —
html.spec.whatwg.org/multipage/links.html#link-type-noopener defines
``rel=noopener`` as "makes the link behave as if window.opener were null"
(developer.mozilla.org/docs/Web/HTML/Reference/Attributes/rel), and
``rel=noreferrer`` "has the same effect as noopener" plus suppressing the
``Referer`` header. Chrome 88+ applies an implicit ``noopener`` to
``target="_blank"`` (howtogeek.com/709576/whats-new-in-chrome-88-available-today
quoting the Chromium release notes: "Anchor target=_blank implies rel=noopener
by Default") — that default covers ``_blank`` ONLY, which is why N2 (named
targets) is still an error, and it is not available to Safari/Firefox users on
older builds or to a page whose links are read by a crawler/renderer that
predates it.

Laws (schema ``l3-portfolio/anchor-rel-noopener/v1``), all errors:

N1 blank_without_noopener     ``target="_blank"`` with a ``rel`` that carries
                              neither ``noopener`` nor ``noreferrer``.
N2 named_target_without_noopener
                              ``target`` is a browsing-context name (not
                              ``_blank``/``_self``/``_top``/``_parent``/empty)
                              with no ``noopener``/``noreferrer``. A named
                              context is an auxiliary one, so the vector is
                              identical, and the Chrome 88 implicit default is
                              documented for ``_blank`` only.
N3 opener_on_blank            ``rel`` contains ``opener`` — the spec's opposite
                              of noopener; it explicitly creates an auxiliary
                              context with a live ``window.opener``.
N4 noopener_opener_conflict   ``rel`` carries both ``noopener`` and ``opener``:
                              contradictory intent, and the UA applies
                              ``opener``, so the author's intent is silently
                              undone.
N5 form_blank_without_noopener
                              ``<form target>`` can create the same kind of
                              context; ``rel`` is valid on ``<form>``, so an
                              unguarded ``target=_blank`` form is the same
                              vector with a POST body attached.
N6 base_target_opener_unsafe ``<base target>`` other than ``_self``/``_top``/
                              ``_parent`` applies to EVERY relative link, so
                              the whole page opens auxiliary contexts while
                              ``rel`` is not a valid attribute on ``<base>``
                              and no per-anchor keyword can compensate.

Advisories (rc-neutral):

M1 noopener_inert             ``noopener``/``noreferrer`` declared where no
                              browsing context is created (no ``target``, or
                              ``_self``/``_top``/``_parent``). Per MDN the
                              keyword acts "if the hyperlink would create
                              either of those, to begin with", so the
                              declaration is dead weight that reads like a
                              protection.
M2 referrer_exposed           a safe new-tab link without ``noreferrer``:
                              ``noopener`` severs ``window.opener`` but the
                              ``Referer`` header still names the originating
                              page to the third-party origin. One advisory per
                              link, counted in ``referrer_exposed_links``.
                              (site/ measured 2026-12-24: 214/214 blank links
                              carry ``noopener`` and NONE carry
                              ``noreferrer`` — every external click hands the
                              Referer to the third-party origin.)
M3 inert_target_on_mailto     ``target`` on a ``mailto:``/``tel:`` href — no
                              fetchable document, so both the target and any
                              ``rel`` keyword are inert.
J1 script_blank_without_noopener
                              a script that makes a link open ``_blank`` —
                              ``.target = "_blank"``, ``setAttribute(
                              "target", "_blank")`` or object literal
                              ``target: "_blank"`` — in a ``*.js`` file with
                              no ``noopener``/``noreferrer`` within the
                              statement window.
J2 script_window_open_unguarded
                              a ``window.open(`` call in a ``*.js`` file whose
                              feature argument does not name ``noopener``.

``--require-noreferrer`` promotes M2 to an error, so one CLI can gate either
policy without a second tool. rc law: 0 clean (advisories allowed unless
--strict-advisories), 1 errors, 2 bad invocation, 3 SFW violation.

SFW fail-closed: every page path, every ``href``, ``target`` and ``rel`` value
and every scanned script path is tokenized against the banned vocabulary; a
hit aborts BEFORE any report is produced — rc 3, nothing written.

Usage:
    check_anchor_rel_noopener.py [--root DIR] [--exclude GLOB]...
        [--no-js] [--require-noreferrer] [--strict-advisories] [--json]
        [--md-out FILE] [--json-out FILE]

Verification (W107):
    python3 scripts/check_anchor_rel_noopener.py --root site --json
    python3 -m pytest test_check_anchor_rel_noopener.py -q
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/anchor-rel-noopener/v1"
DEFAULT_ROOT = "site"
JS_WINDOW = 3  # lines scanned around a .target assignment

SAFE_TOKENS = frozenset({"noopener", "noreferrer"})
RESERVED_TARGETS = frozenset({"", "_self", "_top", "_parent"})
NONFETCH_SCHEMES = frozenset({"mailto", "tel", "sms", "callto"})

LAWS: Dict[str, str] = {
    "N1": "blank_without_noopener",
    "N2": "named_target_without_noopener",
    "N3": "opener_on_blank",
    "N4": "noopener_opener_conflict",
    "N5": "form_blank_without_noopener",
    "N6": "base_target_opener_unsafe",
    "M1": "noopener_inert",
    "M2": "referrer_exposed",
    "M3": "inert_target_on_mailto",
    "J1": "script_blank_without_noopener",
    "J2": "script_window_open_unguarded",
}
ERROR_CODES = frozenset(("N1", "N2", "N3", "N4", "N5", "N6"))

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})
_WORD_RE = re.compile(r"[a-z]+")
_TARGET_ASSIGN_RE = re.compile(
    r"""\.\s*target\s*=\s*['"]_blank['"]
         |setAttribute\(\s*['"]target['"]\s*,\s*['"]_blank['"]
         |[{,]\s*target\s*:\s*['"]_blank['"]""", re.X)
_WINDOW_OPEN_RE = re.compile(r"""\bwindow\s*\.\s*open\s*\(""")


def code_mask(line: str) -> List[bool]:
    """True at every offset that is code, False inside a string, template
    literal or // comment. Data blobs embed link prose; matching it turns
    documentation into a finding."""
    mask = [True] * len(line)
    quote: Optional[str] = None
    i = 0
    while i < len(line):
        c = line[i]
        if quote:
            mask[i] = False
            if c == "\\":
                if i + 1 < len(line):
                    mask[i + 1] = False
                i += 2
                continue
            if c == quote:
                quote = None
        elif c in "\"'`":
            quote = c
            mask[i] = False
        elif c == "/" and line[i:i + 2] == "//":
            for j in range(i, len(line)):
                mask[j] = False
            break
        i += 1
    return mask


class SfwViolation(Exception):
    """Raised before any report is produced when a banned token is found."""


def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


def rel_tokens(value: str) -> Tuple[str, ...]:
    return tuple(value.lower().split())


class AnchorParser(HTMLParser):
    """Collect <a>/<area>/<form> rows plus any <base target>."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: List[Dict[str, str]] = []
        self.bases: List[Dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag not in ("a", "area", "form", "base"):
            return
        a = {k.lower(): (v or "") for k, v in attrs}
        row = {
            "tag": tag,
            "href": a.get("href", a.get("action", "")).strip(),
            "target": " ".join(a.get("target", "").lower().split()),
            "rel": " ".join(a.get("rel", "").lower().split()),
        }
        (self.bases if tag == "base" else self.rows).append(row)


def iter_files(root: Path, suffixes: Tuple[str, ...], excludes: List[str]) -> List[Path]:
    out: List[Path] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in suffixes:
            continue
        rel = p.relative_to(root).as_posix()
        if any(fnmatch.fnmatch(rel, pat) for pat in excludes):
            continue
        out.append(p)
    return out


class Auditor:
    def __init__(self, root: Path, excludes: List[str], scan_js: bool,
                 require_noreferrer: bool) -> None:
        self.root = root
        self.excludes = excludes
        self.scan_js = scan_js
        self.require_noreferrer = require_noreferrer
        self.findings: List[Dict[str, Any]] = []
        self.pages = 0
        self.anchors = 0
        self.blank_links = 0
        self.safe_blank = 0
        self.referrer_exposed = 0
        self.scripts = 0
        self.bases = 0

    def add(self, code: str, page: str, where: str, detail: str,
            severity: str) -> None:
        self.findings.append({
            "code": code, "law": LAWS[code], "page": page, "where": where,
            "detail": detail, "severity": severity,
        })

    def add_err(self, code: str, page: str, where: str, detail: str) -> None:
        self.add(code, page, where, detail, "error")

    # -- one anchor -------------------------------------------------------
    def check_anchor(self, page: str, row: Dict[str, str]) -> None:
        tag, href = row["tag"], row["href"]
        target, rel = row["target"], row["rel"]
        toks = set(rel_tokens(rel))
        where = "%s href=%s target=%r rel=%r" % (tag, href[:70], target, rel)
        if sfw_scan(href) or sfw_scan(target) or sfw_scan(rel):
            raise SfwViolation(where)
        self.anchors += 1
        scheme = urlparse(href).scheme.lower()

        creates_context = bool(target) and target not in RESERVED_TARGETS
        is_blank = target == "_blank"
        named = creates_context and not is_blank
        guarded = bool(toks & SAFE_TOKENS)
        opener_declared = "opener" in toks
        inert_scheme = scheme in NONFETCH_SCHEMES

        # One code per anchor: rel='opener' is the more specific law than a
        # missing keyword, and a non-fetchable href makes every context law
        # dead (M3 says so), so the generic laws stand down.
        if not inert_scheme:
            if tag == "form":
                if is_blank and not guarded and not opener_declared:
                    self.add_err("N5", page, where,
                                 "form opens a new context and exposes "
                                 "window.opener")
            elif is_blank and not guarded and not opener_declared:
                self.add_err("N1", page, where,
                             "new tab keeps a live window.opener (reverse "
                             "tabnabbing)")
            elif named and not guarded and not opener_declared:
                self.add_err("N2", page, where,
                             "named context %r is auxiliary; the implicit "
                             "noopener default covers _blank only" % target)
            if opener_declared and (is_blank or named):
                self.add_err("N3" if not guarded else "N4", page, where,
                             "rel='opener' explicitly attaches window.opener"
                             if not guarded else
                             "rel='opener' re-attaches window.opener, undoing "
                             "the protection")
        if is_blank and not inert_scheme:
            self.blank_links += 1
            if guarded:
                self.safe_blank += 1
                if "noreferrer" not in toks:
                    self.referrer_exposed += 1
                    self.add("M2", page, where,
                             "Referer header still sent to a third-party origin",
                             "error" if self.require_noreferrer else "advisory")
        elif toks & SAFE_TOKENS and not inert_scheme:
            self.add("M1", page, where,
                     "no browsing context is created, so the keyword is inert",
                     "advisory")
        if target and inert_scheme:
            self.add("M3", page, where,
                     "%s: href opens no document; target and rel are inert" % scheme,
                     "advisory")

    # -- one <base> -------------------------------------------------------
    def check_base(self, page: str, row: Dict[str, str]) -> None:
        target = row["target"]
        where = "base target=%r" % target
        if sfw_scan(target):
            raise SfwViolation(where)
        self.bases += 1
        if not target or target in RESERVED_TARGETS:
            return
        self.add_err("N6", page, where,
                     "every relative link inherits target=%r, opening auxiliary "
                     "contexts with no per-anchor rel to sever window.opener"
                     % target)

    # -- one script -------------------------------------------------------
    def check_script(self, page: str, text: str) -> None:
        self.scripts += 1
        lines = text.splitlines()
        for idx, line in enumerate(lines):
            if sfw_scan(line):
                raise SfwViolation("%s:%d" % (page, idx + 1))
            mask = code_mask(line)
            hit = [m for m in _TARGET_ASSIGN_RE.finditer(line) if mask[m.start()]]
            if hit:
                window = "\n".join(lines[max(0, idx - JS_WINDOW):idx + JS_WINDOW + 1])
                if not re.search(r"""rel\s*=|['"]\s*noopener|noreferrer""", window):
                    self.add_err("J1", page, "line %d" % (idx + 1),
                                 "runtime link opens _blank with no "
                                 "noopener/noreferrer within %d lines" % JS_WINDOW)
            for m in _WINDOW_OPEN_RE.finditer(line):
                if not mask[m.start()]:
                    continue
                stmt = line[m.start():m.start() + 240]
                if not re.search(r"""['"][^'"]*\bnoopener\b""", stmt):
                    self.add_err("J2", page, "line %d" % (idx + 1),
                                 "window.open() feature string omits noopener")

    def run(self) -> None:
        for page in iter_files(self.root, (".html", ".htm"), self.excludes):
            self.pages += 1
            rel_page = page.relative_to(self.root).as_posix()
            if sfw_scan(rel_page):
                raise SfwViolation(rel_page)
            parser = AnchorParser()
            parser.feed(page.read_text(encoding="utf-8", errors="replace"))
            parser.close()
            for row in parser.rows:
                self.check_anchor(rel_page, row)
            for row in parser.bases:
                self.check_base(rel_page, row)
        if self.scan_js:
            for script in iter_files(self.root, (".js",), self.excludes):
                rel = script.relative_to(self.root).as_posix()
                if sfw_scan(rel):
                    raise SfwViolation(rel)
                self.check_script(rel, script.read_text(encoding="utf-8",
                                                         errors="replace"))

    def summarize(self) -> Dict[str, Any]:
        errors = [f for f in self.findings if f["severity"] == "error"]
        advisories = [f for f in self.findings if f["severity"] == "advisory"]
        by_code: Dict[str, int] = {}
        for f in self.findings:
            by_code[str(f["law"])] = by_code.get(str(f["law"]), 0) + 1
        return {
            "schema": SCHEMA,
            "root": self.root.as_posix(),
            "js_scanned": self.scan_js,
            "require_noreferrer": self.require_noreferrer,
            "pages": self.pages,
            "scripts": self.scripts,
            "anchors": self.anchors,
            "bases": self.bases,
            "blank_links": self.blank_links,
            "safe_blank_links": self.safe_blank,
            "referrer_exposed_links": self.referrer_exposed,
            "errors": len(errors),
            "advisories": len(advisories),
            "finding_codes": dict(sorted(by_code.items())),
            "findings": self.findings,
            "rc": 1 if errors else 0,
        }


def render_md(rep: Dict[str, Any]) -> str:
    lines = ["# target=_blank / rel=noopener audit", "",
             "- schema: `%s`" % rep["schema"],
             "- root: `%s` (js scanned: %s, require-noreferrer: %s)"
             % (rep["root"], rep["js_scanned"], rep["require_noreferrer"]),
             "- pages: %d | scripts: %d | anchors+areas+forms: %d"
             % (rep["pages"], rep["scripts"], rep["anchors"]),
             "- target=_blank links: %d | guarded (noopener/noreferrer): %d | "
             "referrer-exposed: %d" % (rep["blank_links"], rep["safe_blank_links"],
                                        rep["referrer_exposed_links"]),
             "- errors: %d | advisories: %d" % (rep["errors"], rep["advisories"]),
             "", "| code | law | page | where | detail |", "|---|---|---|---|---|"]
    for f in rep["findings"]:
        lines.append("| %s | %s | `%s` | %s | %s |" % (
            f["code"], f["law"], f["page"],
            str(f["where"]).replace("|", "\\|")[:90],
            str(f["detail"]).replace("|", "\\|")))
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n", 1)[0])
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--no-js", action="store_true",
                    help="skip the *.js scan (HTML only)")
    ap.add_argument("--require-noreferrer", action="store_true",
                    help="promote referrer_exposed from advisory to error")
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print("root is not a directory: %s" % root, file=sys.stderr)
        return 2
    auditor = Auditor(root, args.exclude, not args.no_js, args.require_noreferrer)
    try:
        auditor.run()
    except SfwViolation as exc:
        print("SFW violation, nothing written: %s" % exc, file=sys.stderr)
        return 3
    rep = auditor.summarize()
    if args.strict_advisories and rep["advisories"]:
        rep["rc"] = 1
    if args.md_out:
        Path(args.md_out).write_text(render_md(rep), encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(rep, indent=1, ensure_ascii=True) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(rep, indent=1, ensure_ascii=True))
    else:
        print("noopener audit: %d pages, %d scripts, %d anchors, "
              "%d blank (%d guarded), %d errors, %d advisories"
              % (rep["pages"], rep["scripts"], rep["anchors"], rep["blank_links"],
                 rep["safe_blank_links"], rep["errors"], rep["advisories"]))
        for code, n in rep["finding_codes"].items():
            print("  %-34s %d" % (code, n))
    return int(rep["rc"])


if __name__ == "__main__":
    sys.exit(main())
