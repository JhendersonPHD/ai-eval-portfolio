#!/usr/bin/env python3
"""SVG viewBox + ARIA hygiene audit CLI (W128) - read-only, stdlib-only.

WHY THIS EXISTS. Two tools already walk parts of this tree, and this one is
written to fill the gap between them rather than to re-state either:

  * ``l3-portfolio/scripts/portfolio_svg_viewbox_cli.py`` (W123, schema
    l3-portfolio/svg-viewbox-parity/v1) audits viewBox VALIDITY and
    aspect-ratio parity tree-wide from the PARENT root. It never looks at
    an accessibility attribute.
  * ``ai-eval-portfolio/scripts/check_svg_contrast.py`` (wave 173) audits
    ``<title>`` / ``<desc>`` / contrast for standalone .svg FILES. It never
    opens an .html page, so every INLINE <svg> is outside its reach.

The gap is therefore INLINE <svg> joined to the ACCESSIBLE NAME axis: a chart
that scales perfectly but announces nothing to a screen reader. WCAG 2.2 SC
1.1.1 requires a text alternative for non-text content, and the ARIA ``img``
role carries an explicit accessible-name requirement, so ``role="img"`` with
no ``aria-label``, no resolvable ``aria-labelledby`` and no ``<title>`` is a
conformance failure rather than a style preference. An inline icon marked
neither decorative nor informative is the quieter case: nothing declares an
intent, so an assistive technology has no basis on which to expose or hide it.

WHAT IT CHECKS. Every <svg> element in local ``.html`` and ``.svg`` files,
nested inner elements included (each establishes its own viewport and its own
accessible-name computation). No network, no clock, no rendering, no pixel
work: tag extraction, attribute parsing, and an element-body scan for a
``<title>`` descendant.

LAWS.
  E1_svg_missing_viewbox            an <svg> declaring no viewBox at all.
                                    Error: the element renders at its
                                    intrinsic width/height (or the CSS
                                    default ~300x150 for an inline root) and
                                    clips anything drawn outside that box,
                                    so the asset cannot scale to its
                                    container.
  E2_viewbox_invalid                viewBox present but not exactly four
                                    numbers, or whose width/height is zero or
                                    negative. Error: a zero width or height
                                    disables rendering of the element and a
                                    non-positive one makes the viewBox be
                                    ignored entirely, so the element falls
                                    back to the unscaled viewport.
  E3_role_img_without_accessible_name
                                    ``role="img"`` with no non-empty
                                    ``aria-label``, no ``aria-labelledby``
                                    that resolves to an id in the same
                                    document, and no non-empty ``<title>``
                                    descendant. Error: the role promises an
                                    image and the accessible name is empty,
                                    so a screen reader announces the role
                                    with nothing after it.
  A1_svg_no_accessibility_metadata  no role, no aria-label, no
                                    aria-labelledby, no <title>, and no
                                    aria-hidden. Advisory: legal, but nothing
                                    declares whether the graphic is
                                    informative or decorative, so its
                                    exposure is left to the AT's guess.
  A2_aria_hidden_with_name          ``aria-hidden="true"`` while the element
                                    also carries a non-empty aria-label, a
                                    non-empty aria-labelledby, a
                                    ``role="img"`` or a non-empty ``<title>``.
                                    Advisory: contradictory markup. aria-
                                    hidden wins, so the name is computed and
                                    then discarded - the author believed the
                                    graphic was announced when it is not.
  A3_aria_labelledby_unresolved     ``aria-labelledby`` naming an id that
                                    appears nowhere in the same document.
                                    Advisory: the accessible name resolves to
                                    empty, which silently demotes the element
                                    to A1's undeclared case.
  A4_viewbox_set_at_runtime         no viewBox attribute, but the SAME FILE
                                    assigns one at runtime
                                    (``setAttribute("viewBox", ...)`` or a
                                    ``.viewBox`` property write). Advisory,
                                    never an error, and deliberately
                                    file-scoped rather than element-scoped:
                                    this CLI does not execute the page, so it
                                    cannot prove which element the assignment
                                    reaches. It downgrades E1 so a chart
                                    shell that is filled in by script is not
                                    reported as a scaling defect; confirming
                                    it needs a rendered check.

TWO FALSE-POSITIVE CLASSES THIS CLI REFUSES TO EMIT. Both were observed on
the real tree in wave 128 before the guards below existed.
  1. An <svg> whose open tag lies INSIDE a ``<script>`` span is a string
     literal being concatenated (``var s = ['<svg viewBox="0 0 ' + W + '
     ...'"]``), not markup. Its ``viewBox`` is a JS expression, so every
     viewBox law is meaningless on it. Such elements are counted in
     ``script_built_svg_elements`` and produce no findings.
  2. An <svg> shell with no viewBox in a file that assigns one at runtime
     is A4, not E1 (see above).

SCOPE BOUNDARIES, stated rather than implied.
  * This CLI does NOT re-implement W123's aspect-ratio parity law (A2
    there): that law needs a declared width/height pair and a tolerance, and
    it is already shipped and tested. viewBox validity appears here only
    because E3's accessible-name finding would otherwise be reported against
    an element that does not render at all.
  * Standalone .svg files ARE scanned, but only for the same six laws.
    ``check_svg_contrast.py`` remains the tool that owns <desc> and colour
    contrast, and this CLI does not compute either.
  * ``aria-hidden`` is commonly written as a BARE attribute
    (``<svg aria-hidden>``), which is legal HTML and invisible to a
    name=value regex; ``attrs()`` therefore also collects bare tokens and
    treats them as present with an empty value.
  * Comments are stripped before scanning, with byte offsets PRESERVED
    (bodies replaced by same-length spaces), so an <svg> inside an HTML
    comment is not counted and every reported line number still points at
    the line a reader opens.

CONTRACT. Read-only. Never writes inside the scanned tree. Byte-deterministic
for a fixed tree (findings sorted by (path, line, law); JSON dumped with
sort_keys). SFW fail-closed: banned L2 tokens are matched as whole words over
the root path and every scanned relative path BEFORE any content read, and
again over the rendered report; a hit exits rc 3 and nothing is written.
Exit codes: 0 clean or advisories-only, 1 errors (or advisories under
--strict-advisories), 2 input law violated, 3 SFW law violated.

Usage:
  scripts/portfolio_svg_viewbox_audit_cli.py --root .
  scripts/portfolio_svg_viewbox_audit_cli.py --root site --exclude build/ \
      --strict-advisories --top 15 --md-out report.md --json-out report.json
  scripts/portfolio_svg_viewbox_audit_cli.py --root . --json | jq .census
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "ai-eval-portfolio/svg-viewbox-aria/v1"

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})

SKIP_DIRS = frozenset({".git", "node_modules", "__pycache__", ".venv"})
SRC_EXTS = (".html", ".htm", ".svg")
WORD = re.compile(r"[a-z]+")

HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
# `//` only when it cannot be the scheme separator of a URL or part of a word.
LINE_COMMENT_RE = re.compile(r"(?<![:\w])//[^\n]*")
SCRIPT_RE = re.compile(r"<script\b[^>]*>.*?</script>", re.I | re.S)

# Quote-aware tag body: a `>` inside a quoted attribute value must not end it.
SVG_OPEN_RE = re.compile(r"<svg\b((?:[^>\"']|\"[^\"]*\"|'[^']*')*)>", re.I | re.S)
SVG_CLOSE_RE = re.compile(r"</\s*svg\s*>", re.I)
ATTR_RE = re.compile(r"""([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)""")
BARE_ATTR_RE = re.compile(r"(?:^|\s)([A-Za-z][A-Za-z0-9_:.-]*)(?=[\s/>]|$)")
ID_RE = re.compile(r"\bid\s*=\s*[\"']([^\"']+)[\"']", re.I)
TITLE_RE = re.compile(r"<\s*title\b(?:[^>\"']|\"[^\"]*\"|'[^']*')*>(.*?)<\s*/\s*title\s*>",
                      re.I | re.S)
TAG_STRIP_RE = re.compile(r"<[^>]*>")
# A viewBox written by script in the same file: setAttribute("viewBox", ...)
# or a .viewBox / .viewBox.baseVal property write.
RUNTIME_VIEWBOX_RE = re.compile(
    r"setAttribute\s*\(\s*['\"]viewBox['\"]|\.\s*viewBox\b", re.I)

NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
VIEWBOX_FULL_RE = re.compile(
    r"\s*(" + NUM + r")[\s,]+(" + NUM + r")[\s,]+(" + NUM + r")[\s,]+(" + NUM
    + r")\s*\Z")


class InputLaw(Exception):
    """Bad invocation: missing root, root is not a directory, bad --top."""


class SfwLaw(Exception):
    """L2/L3 air-gap token hit: fail closed, write nothing."""


def sfw_scan(text: str) -> Optional[str]:
    """First banned token appearing as a WHOLE word (lower-cased)."""
    for tok in WORD.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


def attrs(tag_body: str) -> Dict[str, str]:
    """Attribute map of an <svg> tag body, keys lower-cased.

    A BARE boolean attribute (``<svg aria-hidden>``) is legal HTML and must
    read as present with an empty value; W126 lost a whole wave to this.
    """
    out: Dict[str, str] = {}
    for name, raw in ATTR_RE.findall(tag_body):
        value = raw[1:-1] if raw[:1] in "\"'" else raw
        out[name.lower()] = value
    for bare in BARE_ATTR_RE.findall(ATTR_RE.sub("", tag_body)):
        out.setdefault(bare.lower(), "")
    return out


def blank_comments(text: str, html: bool) -> str:
    """Comment bodies replaced by spaces of the SAME length, newlines kept,
    so offsets stay identical to the raw file and a reported line number is a
    line number in the file the reader opens.
    """
    def _blank(m: "re.Match[str]") -> str:
        return re.sub(r"[^\n]", " ", m.group(0))
    out = HTML_COMMENT_RE.sub(_blank, text)
    out = BLOCK_COMMENT_RE.sub(_blank, out)
    if not html:
        return LINE_COMMENT_RE.sub(_blank, out)
    return SCRIPT_RE.sub(lambda m: LINE_COMMENT_RE.sub(_blank, m.group(0)),
                         out)


def script_spans(src: str) -> List[Tuple[int, int]]:
    """(start, end) offsets of every <script> body in `src`."""
    return [(m.start(), m.end()) for m in SCRIPT_RE.finditer(src)]


def element_body(src: str, open_end: int) -> str:
    """Text between this <svg> open tag and its MATCHING </svg>, nesting
    counted. Empty string for an unterminated element (a real defect the
    browser recovers from differently in HTML and XML).
    """
    depth = 1
    pos = open_end
    while depth:
        nxt_open = SVG_OPEN_RE.search(src, pos)
        nxt_close = SVG_CLOSE_RE.search(src, pos)
        if not nxt_close:
            return ""
        if nxt_open and nxt_open.start() < nxt_close.start():
            depth += 1
            pos = nxt_open.end()
            continue
        depth -= 1
        if depth == 0:
            return src[open_end:nxt_close.start()]
        pos = nxt_close.end()
    return ""


def title_text(body: str) -> str:
    """First non-empty <title> descendant's text, tags stripped. A <title>
    nested inside an INNER <svg> is deliberately not counted for the outer
    element: the outer element's accessible name comes from its own title.
    """
    for raw in TITLE_RE.findall(body):
        txt = TAG_STRIP_RE.sub("", raw)
        txt = re.sub(r"\s+", " ", txt).strip()
        if txt:
            return txt
    return ""


def viewbox_state(value: str) -> Tuple[str, str]:
    """('ok'|'missing'|'malformed'|'nonpositive', human reason)."""
    if not value.strip():
        return "missing", "no viewBox attribute"
    m = VIEWBOX_FULL_RE.match(value)
    if not m:
        return "malformed", (f"viewBox {value.strip()[:60]!r} is not exactly "
                             "four numbers separated by whitespace and/or "
                             "commas")
    w, h = float(m.group(3)), float(m.group(4))
    if w <= 0 or h <= 0:
        return "nonpositive", (f"viewBox width/height = {w:g}/{h:g}: a zero "
                               "width or height disables rendering of the "
                               "element, and a non-positive one makes the "
                               "viewBox ignored entirely (SVG 2; WebKit "
                               "bug 320052, Mozilla bug 651696)")
    return "ok", ""


@dataclass
class Finding:
    law: str
    level: str
    path: str
    line: int
    detail: str
    element: str = ""

    def as_dict(self) -> Dict[str, Any]:
        out = {"law": self.law, "level": self.level, "path": self.path,
               "line": self.line, "detail": self.detail}
        if self.element:
            out["element"] = self.element
        return out


def scan(root: Path, exclude: Sequence[str]) -> Tuple[List[Finding],
                                                     Dict[str, Any]]:
    """Findings + census for the tree under `root`. Raises SfwLaw on a hit."""
    if sfw_scan(str(root)):
        raise SfwLaw(f"banned token in root {root}")

    def kept(rel: Path) -> bool:
        if set(rel.parts) & SKIP_DIRS:
            return False
        posix = rel.as_posix()
        return not any(posix == e or posix.startswith(e.rstrip("/") + "/")
                       for e in exclude)

    files = sorted(p for p in root.rglob("*")
                   if p.is_file() and p.suffix.lower() in SRC_EXTS
                   and kept(p.relative_to(root)))
    for p in files:
        hit = sfw_scan(p.relative_to(root).as_posix())
        if hit:
            raise SfwLaw(f"banned token {hit!r} in path {p}")

    findings: List[Finding] = []
    census: Dict[str, int] = {
        "files_scanned": len(files),
        "svg_files": 0,
        "html_files": 0,
        "files_with_svg": 0,
        "svg_elements": 0,
        "inline_svg_elements": 0,
        "standalone_svg_elements": 0,
        "nested_svg_elements": 0,
        "script_built_svg_elements": 0,
        "with_viewbox": 0,
        "role_img": 0,
        "aria_hidden": 0,
        "with_accessible_name": 0,
        "with_title_child": 0,
        "unresolved_labelledby": 0,
        "e1_missing_viewbox": 0,
        "e2_viewbox_invalid": 0,
        "e3_role_img_no_name": 0,
        "a1_no_metadata": 0,
        "a2_hidden_with_name": 0,
        "a3_labelledby_unresolved": 0,
        "a4_viewbox_set_at_runtime": 0,
    }

    for p in files:
        rel = p.relative_to(root).as_posix()
        raw = p.read_text(encoding="utf-8", errors="replace")
        src = blank_comments(raw, html=p.suffix.lower() != ".svg")
        if p.suffix.lower() == ".svg":
            census["svg_files"] += 1
        else:
            census["html_files"] += 1
        ids = set(ID_RE.findall(src))
        spans = script_spans(src)
        runtime_viewbox = bool(RUNTIME_VIEWBOX_RE.search(src))
        opened = 0
        for m in SVG_OPEN_RE.finditer(src):
            opened += 1
            if any(s <= m.start() < e for s, e in spans):
                # string literal inside <script>, not markup: no law applies
                census["script_built_svg_elements"] += 1
                continue
            census["svg_elements"] += 1
            if p.suffix.lower() == ".svg":
                census["standalone_svg_elements"] += 1
            else:
                census["inline_svg_elements"] += 1
            line = src.count("\n", 0, m.start()) + 1
            a = attrs(m.group(1))
            body = element_body(src, m.end())
            # a nested element is one whose open tag sits inside another body
            nested = any(o.start() < m.start() < o_end
                         for o, o_end in _outer_spans(src))
            if nested:
                census["nested_svg_elements"] += 1

            def add(law: str, level: str, detail: str) -> None:
                findings.append(Finding(law, level, rel, line, detail,
                                        element=a.get("id", "")))

            state, why = viewbox_state(a.get("viewbox", ""))
            if state == "missing" and runtime_viewbox:
                census["a4_viewbox_set_at_runtime"] += 1
                add("A4_viewbox_set_at_runtime", "advisory",
                    "no viewBox attribute, but this file assigns one at "
                    "runtime (setAttribute(\"viewBox\", ...) or a .viewBox "
                    "write). File-scoped, not element-scoped: this CLI does "
                    "not execute the page, so it cannot prove the assignment "
                    "reaches this element. Confirm in a rendered check.")
            elif state == "missing":
                census["e1_missing_viewbox"] += 1
                add("E1_svg_missing_viewbox", "error",
                    "no viewBox: the element renders at its intrinsic size "
                    "(or the ~300x150 inline default) and clips anything "
                    "drawn outside it, so it cannot scale to its container")
            elif state in ("malformed", "nonpositive"):
                census["e2_viewbox_invalid"] += 1
                add("E2_viewbox_invalid", "error", why)
            else:
                census["with_viewbox"] += 1

            label = a.get("aria-label", "").strip()
            labelledby = a.get("aria-labelledby", "").strip()
            role = a.get("role", "").strip().lower()
            hidden = "aria-hidden" in a and \
                a.get("aria-hidden", "").strip().lower() != "false"
            title = title_text(body) if body else ""
            if role == "img":
                census["role_img"] += 1
            if hidden:
                census["aria_hidden"] += 1
            if title:
                census["with_title_child"] += 1

            unresolved = [i for i in labelledby.split() if i not in ids]
            if labelledby and unresolved:
                census["unresolved_labelledby"] += 1
                census["a3_labelledby_unresolved"] += 1
                add("A3_aria_labelledby_unresolved", "advisory",
                    f"aria-labelledby names id(s) {unresolved} that appear "
                    "nowhere in this document, so the accessible name "
                    "resolves to empty")

            has_name = bool(label) or bool(title) or bool(
                labelledby and not unresolved)
            if has_name:
                census["with_accessible_name"] += 1

            if role == "img" and not has_name:
                census["e3_role_img_no_name"] += 1
                add("E3_role_img_without_accessible_name", "error",
                    'role="img" promises an image but the accessible name '
                    "is empty: no aria-label, no resolvable "
                    "aria-labelledby, no non-empty <title> descendant")
            if hidden and (has_name or role == "img"):
                census["a2_hidden_with_name"] += 1
                add("A2_aria_hidden_with_name", "advisory",
                    'aria-hidden="true" while the element still carries '
                    f"{'a role=img, ' if role == 'img' else ''}"
                    f"{'an accessible name, ' if has_name else ''}"
                    "so aria-hidden wins and the name is discarded")
            if not (role or label or labelledby or title or hidden):
                census["a1_no_metadata"] += 1
                add("A1_svg_no_accessibility_metadata", "advisory",
                    "no role, aria-label, aria-labelledby, <title> or "
                    "aria-hidden: nothing declares whether the graphic is "
                    "informative or decorative")
        if opened:
            census["files_with_svg"] += 1

    findings.sort(key=lambda f: (f.path, f.line, f.law, f.element))
    return findings, census


def _outer_spans(src: str) -> List[Tuple["re.Match[str]", int]]:
    """(open-tag match, body end) for every <svg> whose body contains at
    least one further <svg>. Used only to classify nested elements.
    """
    out: List[Tuple["re.Match[str]", int]] = []
    opens = list(SVG_OPEN_RE.finditer(src))
    if len(opens) < 2:
        return out
    for m in opens:
        body = element_body(src, m.end())
        if body and SVG_OPEN_RE.search(body):
            out.append((m, m.end() + len(body)))
    return out


def _table(rows: List[List[str]], header: List[str]) -> List[str]:
    out = ["| " + " | ".join(header) + " |",
           "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(r.replace("|", "\\|") for r in row) + " |"
            for row in rows]
    return out


def render_md(findings: Sequence[Finding], census: Dict[str, Any], root: Path,
              strict: bool, top: int) -> str:
    errors = [f for f in findings if f.level == "error"]
    advisories = [f for f in findings if f.level == "advisory"]
    lines = ["# SVG viewBox + ARIA hygiene audit", "",
             f"Schema `{SCHEMA}` · root `{root}` · strict advisories "
             f"`{strict}` · top `{top}`", "", "## Census", ""]
    lines += _table([[k, str(v)] for k, v in census.items()],
                    ["metric", "value"])
    lines += ["", "## Errors (%d)" % len(errors), ""]
    if errors:
        lines += _table([[f.path, str(f.line), f.law, f.element or "-",
                          f.detail] for f in errors[:top]],
                        ["path", "line", "law", "id", "detail"])
    else:
        lines.append("None. Every <svg> declares a valid viewBox and every "
                     'role="img" element carries an accessible name.')
    lines += ["", "## Advisories (%d)" % len(advisories), ""]
    if advisories:
        lines += _table([[f.path, str(f.line), f.law, f.element or "-",
                          f.detail] for f in advisories[:top]],
                        ["path", "line", "law", "id", "detail"])
    else:
        lines.append("None.")
    lines += ["", "Laws: E1_svg_missing_viewbox · E2_viewbox_invalid · "
              "E3_role_img_without_accessible_name · "
              "A1_svg_no_accessibility_metadata · A2_aria_hidden_with_name · "
              "A3_aria_labelledby_unresolved · "
              "A4_viewbox_set_at_runtime. Overlap disclosed: "
              "l3-portfolio/scripts/portfolio_svg_viewbox_cli.py (W123) owns "
              "viewBox validity and aspect-ratio parity from the parent "
              "root; ai-eval-portfolio/scripts/check_svg_contrast.py (wave "
              "173) owns <title>/<desc>/contrast for standalone .svg files. "
              "This CLI owns inline <svg> joined to the accessible-name "
              "axis and does not compute contrast or parity. References: "
              "https://www.accesslint.com/core/docs/rules/text-alternatives/"
              "svg-img-alt/ · https://getwcag.com/en/accessibility-guide/"
              "role-img-alt · https://developer.mozilla.org/en-US/docs/Web/"
              "Accessibility/ARIA/Reference/Roles/img_role · "
              "https://pixelquil.com/guides/svg-accessibility-explained/ · "
              "https://www.w3.org/TR/SVG/latest/coords.html", ""]
    return "\n".join(lines)


def parse_count(name: str):
    def _parse(text: str) -> int:
        try:
            value = int(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"--{name} not an int: {text!r}")
        if value < 0:
            raise argparse.ArgumentTypeError(
                f"--{name} must be >= 0, got {value}")
        return value
    return _parse


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="portfolio_svg_viewbox_audit_cli",
                                 description="SVG viewBox + ARIA hygiene "
                                             "audit")
    ap.add_argument("--root", required=True)
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--top", type=parse_count("top"), default=25)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out")
    ap.add_argument("--md-out")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.root)
    try:
        if not root.exists():
            raise InputLaw(f"root does not exist: {root}")
        if not root.is_dir():
            raise InputLaw(f"root is not a directory: {root}")
        findings, census = scan(root, args.exclude)
    except InputLaw as exc:
        print(f"input law: {exc}", file=sys.stderr)
        return 2
    except SfwLaw as exc:
        print(f"SFW fail-closed: {exc}. No report written.", file=sys.stderr)
        return 3

    errors = [f for f in findings if f.level == "error"]
    advisories = [f for f in findings if f.level == "advisory"]
    payload = {
        "schema": SCHEMA,
        "root": str(root),
        "strict_advisories": args.strict_advisories,
        "exclude": list(args.exclude),
        "census": census,
        "findings": [f.as_dict() for f in findings],
    }
    md = render_md(findings, census, root, args.strict_advisories, args.top)
    blob = json.dumps(payload, indent=1, sort_keys=True) + "\n"

    gate = sfw_scan(md) or sfw_scan(blob)
    if gate:
        print(f"SFW fail-closed: banned token {gate!r} in report text. "
              "Nothing written.", file=sys.stderr)
        return 3

    rc = 1 if errors or (args.strict_advisories and advisories) else 0
    try:
        if args.json_out:
            Path(args.json_out).write_text(blob, encoding="utf-8")
        if args.md_out:
            Path(args.md_out).write_text(md, encoding="utf-8")
    except OSError as exc:
        print(f"io fault: {exc}", file=sys.stderr)
        return 2
    if args.json:
        sys.stdout.write(blob)
    elif not args.quiet:
        print(f"svg-viewbox-aria census: {census['svg_elements']} svg "
              f"({census['inline_svg_elements']} inline / "
              f"{census['standalone_svg_elements']} standalone / "
              f"{census['nested_svg_elements']} nested / "
              f"{census['script_built_svg_elements']} script-built) in "
              f"{census['files_with_svg']} files · viewBox "
              f"{census['with_viewbox']} · role=img "
              f"{census['role_img']} · named "
              f"{census['with_accessible_name']} · E1 "
              f"{census['e1_missing_viewbox']} · E2 "
              f"{census['e2_viewbox_invalid']} · E3 "
              f"{census['e3_role_img_no_name']} · A1 "
              f"{census['a1_no_metadata']} · A2 "
              f"{census['a2_hidden_with_name']} · A3 "
              f"{census['a3_labelledby_unresolved']} · A4 "
              f"{census['a4_viewbox_set_at_runtime']} · "
              f"errors {len(errors)} advisories {len(advisories)} · rc {rc}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
