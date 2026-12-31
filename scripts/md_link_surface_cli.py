#!/usr/bin/env python3
r"""Markdown link-surface verifier: parse correctness, then servability.

Schema: ``l3-portfolio/md-link-surface/v1``

Why this tool exists (measured, wave 480). The incumbent link auditors in this
repo match links with regexes that cannot see a link whose text contains a
bracket, and check existence with ``Path.exists()``, which is true for a
directory that no static host will ever serve:

* ``scripts/docs_link_heading_audit.py`` (wave 255) uses
  ``\\[[^\\]]*\\]\\(...`` and *explicitly* ``continue``s on directory targets
  ("bare anchor after strip, or directory target").
* ``scripts/port_anchor_slug_cli.py`` (wave 468) uses ``\\[([^\\]]+)\\]\\([^)]*\\)``,
  the same blind spot, and its fragment check is scoped to
  non-directory candidates only.
* ``scripts/check_internal_links.py`` (wave 282) and
  ``scripts/check_link_anchor_graph.py`` (wave 247) accept any ``.exists()``
  hit.

So two whole classes of relative-link failure are invisible fleet-wide:
a link text carrying nested brackets (its destination is never resolved by
anything), and a destination that resolves to a directory with no page inside.

This tool does not use a regex to find links. A hand-written scanner walks the
line with CommonMark 0.31.2 inline rules: backslash escapes, balanced bracket
nesting, ``<angle-bracket>`` destinations, balanced-paren destinations, optional
titles, image prefix, and reference links (full / collapsed / shortcut) against
a per-document definition table whose labels are normalized the way the spec
requires (case fold + whitespace collapse). That is what makes the findings
below reachable at all.

Laws
----
M1 ``nested_bracket_link_surface``  SEVERE when unresolvable, else ADVISORY
    The link text contains nested or escaped brackets. Both regex incumbents
    silently skip the whole construct, so the destination has never been
    existence-checked by any tool in this repo. SEVERE if the destination is a
    relative path that does not resolve, or escapes the audited root (naming the
    blind incumbent); ADVISORY otherwise, as an inventory of unchecked surface.
    Grounding: CommonMark 0.31.2, "Links" — link text may itself contain
    brackets, balanced and escaped.
M2 ``empty_link_text``  SEVERE
    ``[](dest)`` renders a clickable region with no accessible name. The
    incumbent regexes match ``[^\]]*`` / ``[^\\\]]+`` forms and none of them
    report it. Grounding: WCAG 2.4.4 Link Purpose (In Context), WCAG 4.1.2
    Name, Role, Value. Images are exempt: empty ``alt`` is the *correct*
    markup for decorative content (WCAG Alt Text Technique F65 / H67).
M3 ``bare_url_unlinked``  ADVISORY
    A bare ``http(s)://`` URL in prose. GitHub's autolink *extension* renders
    it as an anchor; CommonMark 0.31.2 core does not — bare URLs become plain
    text under pandoc, remark and python-markdown without the extension
    enabled, and even where they do link, the anchor text is the raw URL.
    Grounding: CommonMark 0.31.2 "Autolinks" (``<scheme:...>`` only) vs the
    GitHub Flavored Markdown spec's autolink extension.

M4 ``directory_target_unservable``  SEVERE under the publish root, ADVISORY elsewhere

    A relative destination resolves on disk to a directory that contains no
    ``index.html`` / ``index.md`` / ``README.md``. ``exists()`` is true, so every
    incumbent passes it. Severity follows the deployment contract rather than a
    guess about renderers: when the linking document lives under the GitHub
    Pages publish root (read from the ``path:`` of the ``upload-pages-artifact``
    step) the visitor really gets a 404 — Pages serves no directory index. In a
    file that github.com renders instead (repo README, docs/) the destination
    shows a source tree, which is broken for every other renderer but not a
    live 404, so it is reported ADVISORY.

M5 ``reference_definition_unresolvable``  SEVERE
    A reference definition ``[label]: path`` whose destination is a relative
    path that does not exist (or escapes the audited root) and that is actually
    used in the document. Verified blind by experiment 2026-12-29: for
    ``see [a]`` plus ``[a]: gone.md``, W255 reports nothing (its regex needs
    ``](``), W468 reports only a fragment law, and
    ``tools/check_md_citation_links.py`` checks label pairing but never the
    destination on disk. Reported against the *definition* line, where the fix
    belongs, with ``used_at`` pointing at the reference.
    Grounding: CommonMark 0.31.2 reference links - a use resolves to the
    winning definition's destination.

Exit codes: 0 clean, 2 findings (SEVERE always; ADVISORY only with ``--strict``),
1 usage or I/O error. Read-only: this tool never writes outside stdout.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA_VERSION = "l3-portfolio/md-link-surface/v1"

CODE_FENCE = re.compile(r"^ {0,3}(?P<fence>`{3,}|~{3,})")
# Label may contain backslash-escaped brackets (CommonMark 0.31.2: a link label
# ends at the first right bracket that is NOT backslash-escaped).
REF_DEF = re.compile(
    r"^ {0,3}\[(?P<label>(?:\\.|[^\[\]])+)\]:[ \t]*"
    r"(?P<dest><[^>\n]*>|\S+)(?:[ \t]+(?P<title>.*?))?[ \t]*$"
)
GFM_FOOTNOTE_LABEL = re.compile(r"\^[\w][\w-]*")  # GFM footnotes: reserved [^...]
URLISH = re.compile(r"(?:https?://|www\.)[^\s<>\[\]()`\"']+")
EXTERNAL = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:")  # http:, mailto:, tel:, data: ...
ESCAPABLE = set("\\`*_{}[]()<>'+#!.~&%$\"-")  # CommonMark ASCII punctuation
PAGE_INDEXES = ("index.html", "index.htm", "index.md", "README.md", "readme.md")

CODE_NAME = {
    "M1": "nested_bracket_link_surface",
    "M2": "empty_link_text",
    "M3": "bare_url_unlinked",
    "M4": "directory_target_unservable",
    "M5": "reference_definition_unresolvable",
}
BLIND_INCUMBENTS = (
    "scripts/docs_link_heading_audit.py(W255)",
    "scripts/port_anchor_slug_cli.py(W468)",
)


# --------------------------------------------------------------------------
# document-level masking: fenced code, indented code, html comments
# --------------------------------------------------------------------------
def mask_blocks(text: str) -> List[bool]:
    """Return per-line flags: True when the line is code/comment (link-free).

    Handles CommonMark fenced code (``` and ~~~), HTML comment regions, and
    indented code blocks. The indented-block rule is the subtle one and is
    where a naive ``line.startswith('    ')`` goes wrong: an indented line is
    code only when it does not interrupt a paragraph or continue a list item.
    Case-study reference bullets wrap onto 4-space-indented continuation lines
    that carry ``(https://aclanthology.org/...)``; masking them as code would
    silently drop exactly the bare-URL findings M3 exists to report.
    """
    lines = text.splitlines()
    masked = [False] * len(lines)
    fence: Optional[str] = None
    fence_indent = 0
    in_comment = False
    prev_kind = "blank"          # blank | para | list | quote | heading | code
    for i, line in enumerate(lines):
        stripped = line.strip()
        if fence is not None:
            masked[i] = True
            m = CODE_FENCE.match(line)
            if m and m.group("fence")[0] == fence and len(m.group("fence")) >= fence_indent:
                # A closing fence is the marker alone: an info string means the
                # block is still open (```bash inside a block never closes it).
                if not stripped[len(m.group("fence")):].strip():
                    fence = None
                    prev_kind = "blank"
            continue
        if in_comment:
            masked[i] = True
            if "-->" in line:
                in_comment = False
                prev_kind = "blank"
            continue
        m = CODE_FENCE.match(line)
        if m:
            marker = m.group("fence")
            rest = stripped[len(marker):]
            # An opening fence may carry an info string, but that string may not
            # contain the fence character; ~~~ may not contain ~.
            if (marker[0] == "`" and "`" not in rest) or (marker[0] == "~" and "~" not in rest):
                fence = marker[0]
                fence_indent = len(marker)
                masked[i] = True
                prev_kind = "code"
                continue
        if stripped.startswith("<!--"):
            masked[i] = True
            if "-->" not in stripped[4:]:
                in_comment = True
            prev_kind = "blank"
            continue
        indented = line.startswith(("    ", "\t"))
        if not stripped:
            prev_kind = "blank"
            continue
        if indented and prev_kind in ("blank", "heading", "code"):
            masked[i] = True
            prev_kind = "code"
            continue
        if stripped.startswith("#"):
            prev_kind = "heading"
        elif stripped.startswith(">"):
            prev_kind = "quote"
        elif re.match(r"([-*+]\s|\d{1,9}[.)]\s)", stripped):
            prev_kind = "list"
        else:
            prev_kind = "para"
    return masked


def mask_code_spans(line: str) -> str:
    """Replace `` `inline code` `` bodies with a neutral filler, same length.

    The filler must not be whitespace: blanking ``[`a`](b)`` to ``[   ](b)``
    would invent an empty-text link that is not in the source. ``x`` is inert
    for the scanner (no bracket, no paren, no backslash) and keeps every
    column index intact.
    """
    out: List[str] = []
    i = 0
    n = len(line)
    while i < n:
        if line[i] == "\\" and i + 1 < n and line[i + 1] in ESCAPABLE:
            # CommonMark: backslash escapes are recognized before code spans, so
            # `\`` is a literal backtick and cannot open a span. Swallowing the
            # pair keeps the following link visible instead of masking it away;
            # a backslash before a non-punctuation character is literal and the
            # next loop pass handles that character on its own.
            out.append(line[i:i + 2])
            i += 2
            continue
        if line[i] == "`":
            j = i
            while j < n and line[j] == "`":
                j += 1
            run = line[i:j]
            close = line.find(run, j)
            while close != -1 and line[close + len(run):close + len(run) + 1] == "`":
                close = line.find(run, close + 1)
            if close != -1:
                end = close + len(run)
                out.append("`" + "x" * (end - i - 2) + "`")
                i = end
                continue
        out.append(line[i])
        i += 1
    return "".join(out)


def split_lines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


# --------------------------------------------------------------------------
# inline link scanner (no regex for the link construct itself)
# --------------------------------------------------------------------------
class Link:
    __slots__ = ("line", "col", "end", "text", "dest", "is_image", "style",
                 "nested", "escaped")

    def __init__(self, line: int, col: int, end: int, text: str, dest: Optional[str],
                 is_image: bool, style: str, nested: bool, escaped: bool):
        self.line = line
        self.col = col
        self.end = end
        self.text = text
        self.dest = dest
        self.is_image = is_image
        self.style = style
        self.nested = nested
        self.escaped = escaped


def _skip_title(s: str, i: int) -> int:
    """Skip optional whitespace + title after a destination; return new index.

    Returns -1 when what follows cannot be a title, so the caller can reject
    the construct instead of silently mistaking ``(a "b`` for a destination.
    """
    j = i
    while j < len(s) and s[j] in " \t":
        j += 1
    if j >= len(s):
        return i
    if s[j] == ")":
        return j
    if s[j] not in "\"'":
        return -1
    q = s[j]
    j += 1
    while j < len(s):
        if s[j] == "\\":
            j += 2
            continue
        if s[j] == q:
            return j + 1
        j += 1
    return -1


def _read_dest(s: str, i: int) -> Tuple[str, int, bool]:
    """Read a link destination starting at i. Returns (dest, next, balanced)."""
    while i < len(s) and s[i] in " \t":
        i += 1
    if i >= len(s):
        return "", i, False
    if s[i] == "<":
        j = i + 1
        while j < len(s) and s[j] != ">":
            if s[j] == "\\" and j + 1 < len(s):
                j += 2
                continue
            j += 1
        if j >= len(s):
            return "", i, False
        return s[i + 1:j], j + 1, True
    depth = 0
    j = i
    buf = []
    while j < len(s):
        c = s[j]
        if c == "\\" and j + 1 < len(s):
            buf.append(s[j:j + 2])
            j += 2
            continue
        if c in " \t":
            break
        if c == "(":
            depth += 1
        elif c == ")":
            if depth == 0:
                break
            depth -= 1
        buf.append(c)
        j += 1
    return "".join(buf), j, depth == 0


def unescape(s: str) -> str:
    return re.sub(r"\\([\\`*_{}\[\]()<>#+.!~&%$'\"\-])", r"\1", s)


def scan_links(line: str, lineno: int) -> List[Link]:
    """Find inline + reference link usages in one line, bracket-balanced.

    Deliberately not a regex: the whole point of this tool is that the two
    incumbent auditors use ``\\[[^\\]]*\\]\\(`` style patterns, which stop at the
    first ``]`` and therefore never match ``[![alt](badge)](LICENSE)``. The
    scanner walks balanced brackets, so nested and escaped brackets are just
    more link text.
    """
    out: List[Link] = []
    i = 0
    n = len(line)
    while i < n:
        if line[i] == "\\":
            i += 2
            continue
        if line[i] != "[":
            i += 1
            continue
        is_image = i > 0 and line[i - 1] == "!"
        start = i - 1 if is_image else i
        depth = 0
        j = i
        inner_has_bracket = False
        escaped_bracket = False
        while j < n:
            c = line[j]
            if c == "\\":
                if j + 1 < n and line[j + 1] in "[]":
                    escaped_bracket = True
                j += 2
                continue
            if c == "[":
                depth += 1
                if depth > 1:
                    inner_has_bracket = True
            elif c == "]":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        if j >= n:
            i = start + 1
            continue
        text = line[start + (2 if is_image else 1):j]
        k = j + 1
        if k < n and line[k] == "(":
            d, nxt, balanced = _read_dest(line, k + 1)
            after = _skip_title(line, nxt) if balanced else -1
            if after != -1 and after < n and line[after] == ")":
                out.append(Link(lineno, start + 1, after + 1, text,
                                unescape(d), is_image, "inline",
                                inner_has_bracket, escaped_bracket))
                i = after + 1
                continue
            # malformed inline link: CommonMark falls back to literal text,
            # but the bracket construct is still invisible to the incumbents.
            out.append(Link(lineno, start + 1, j + 1, text, None, is_image,
                            "malformed", inner_has_bracket, escaped_bracket))
            i = j + 1
            continue
        if k < n and line[k] == "[":
            close = -1
            d2 = 0
            for pos in range(k, n):
                if line[pos] == "[":
                    d2 += 1
                elif line[pos] == "]":
                    d2 -= 1
                    if d2 == 0:
                        close = pos
                        break
            if close != -1:
                label = line[k + 1:close]
                style = "collapsed" if not label.strip() else "full"
                out.append(Link(lineno, start + 1, close + 1, text,
                                unescape(label or text), is_image, style,
                                inner_has_bracket, escaped_bracket))
                i = close + 1
                continue
        out.append(Link(lineno, start + 1, j + 1, text, text, is_image, "shortcut",
                        inner_has_bracket, escaped_bracket))
        i = j + 1
    return out




def norm_label(label: str) -> str:
    """CommonMark 0.31.2 link label normalization: case fold + whitespace collapse."""
    return " ".join(unescape(label).strip().split()).casefold()


def reference_definitions(lines: Sequence[str],
                          masked: Sequence[bool]) -> Dict[str, Dict[str, Any]]:
    """Winning reference definition per normalized label: dest + definition line.

    CommonMark 0.31.2: ``When there are multiple link definitions with the same
    label, the first one in the document is used``, so ``setdefault`` is the law
    here, not a convenience. The line is kept because a finding on the *use*
    site would point a reader at the wrong place to fix.
    """
    defs: Dict[str, Dict[str, Any]] = {}
    i = 0
    while i < len(lines):
        if masked[i]:
            i += 1
            continue
        m = REF_DEF.match(lines[i])
        if m:
            label = m.group("label")
            # GFM spec: "Footnote Definitions take priority over link reference
            # definitions" — [^label]: prose renders as a footnote, not a link,
            # so its first word must never be judged as a file destination.
            if not GFM_FOOTNOTE_LABEL.fullmatch(label):
                dest = m.group("dest")
                if dest.startswith("<") and dest.endswith(">"):
                    dest = dest[1:-1]
                key = norm_label(label)
                if key:
                    defs.setdefault(key, {"dest": unescape(dest), "line": i + 1})
            i += 1
            continue
        i += 1
    return defs


# --------------------------------------------------------------------------
# resolution
# --------------------------------------------------------------------------
def classify(dest: str) -> str:
    if not dest.strip():
        return "empty"
    if EXTERNAL.match(dest):
        return "external"
    if dest.startswith("#"):
        return "anchor"
    return "file"


def resolve(page: Path, root: Path, dest: str) -> Tuple[Optional[Path], str]:
    """Resolve a file-class destination. Returns (path, status).

    status in {ok, missing, escape}; ok means a path was found on disk.
    """
    path = dest.split("#", 1)[0].split("?", 1)[0]
    if not path:
        return None, "anchoronly"
    raw = unescape(path).strip()
    tried = []
    for base in (page.parent, root):
        cand = (base / raw)
        try:
            real = cand.resolve()
        except OSError:
            continue
        tried.append(real)
        try:
            real.relative_to(root.resolve())
        except (ValueError, OSError):
            continue
        if real.exists():
            return real, "ok"
    if any(t.exists() for t in tried):
        return None, "escape"
    return None, "missing"


def servable(target: Path) -> Tuple[bool, str]:
    """A directory is servable only if a real page sits inside it."""
    if target.is_file():
        return True, "file"
    if target.is_dir():
        for idx in PAGE_INDEXES:
            if (target / idx).is_file():
                return True, f"dir:{idx}"
        return False, "dir-no-page"
    return True, "absent"


def detect_publish_root(root: Path, override: Optional[str] = None) -> Path:
    """Where the site is actually served from, for M4 severity scoping.

    GitHub Pages publishes exactly one directory and serves no directory
    listing, so a destination that resolves to a folder with no page inside is
    a hard 404 for a visitor. A markdown file rendered on github.com instead
    shows a file tree: reachable, still broken for every other renderer. The
    distinction only matters if we know the deploy target, so read the
    ``path:`` of the upload-pages-artifact step rather than assuming a layout.
    """
    if override:
        return (root / override).resolve()
    wf = root / ".github" / "workflows"
    if wf.is_dir():
        for cand in sorted(wf.glob("*.yml")) + sorted(wf.glob("*.yaml")):
            try:
                body = cand.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if "upload-pages-artifact" not in body:
                continue
            m = re.search(r"^\s*path:\s*[\"']?\.?/?([A-Za-z0-9_.\-/]+?)/?[\"']?\s*$",
                          body, re.M)
            if m:
                p = (root / m.group(1)).resolve()
                if p.is_dir():
                    return p
    return root


# --------------------------------------------------------------------------
# audit
# --------------------------------------------------------------------------
def audit_doc(rel: str, page: Path, root: Path,
              publish_root: Optional[Path] = None
              ) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    text = split_lines(page.read_text(encoding="utf-8", errors="replace"))
    lines = text.splitlines()
    masked = mask_blocks(text)
    defs = reference_definitions(lines, masked)
    findings: List[Dict[str, Any]] = []
    stats = {"links": 0, "nested": 0, "bare_urls": 0, "dir_targets": 0, "ref_defs": len(defs)}

    for idx, line in enumerate(lines):
        if masked[idx]:
            continue
        lineno = idx + 1
        # A reference-definition line is markup bookkeeping, not a clickable
        # link; its destination is audited once by M5 against the winning
        # definition, so scanning it here would let a duplicate definition
        # masquerade as a link usage.
        if REF_DEF.match(line):
            continue
        plain = mask_code_spans(line)
        links = scan_links(plain, lineno)
        # Anything inside a real link construct is linked: the destination, the
        # visible text and the closing bracket all count, so a URL typed as link
        # text is never mistaken for a bare URL.
        linked_spans = [(lk.col - 1, lk.end) for lk in links]
        for m in URLISH.finditer(plain):
            if any(a <= m.start() < b for a, b in linked_spans):
                continue
            pre = plain[:m.start()]
            if pre.rstrip().endswith("<"):
                continue  # CommonMark autolink <https://...>
            if re.search(r"\]\([^)\s]*$", pre):
                continue  # inside an inline destination
            stats["bare_urls"] += 1
            findings.append(mk("M3", "ADVISORY", rel, lineno, m.start() + 1,
                               f"bare URL is not a link: {m.group(0)[:80]} — GitHub's "
                               f"autolink extension anchors it, CommonMark core renders "
                               f"it as plain text; anchor text is the raw URL either way",
                               {"url": m.group(0)[:200]}))

        for lk in links:
            stats["links"] += 1
            dest = lk.dest or ""
            def_line = 0
            if lk.style == "shortcut":
                hit = defs.get(norm_label(lk.text))
                if hit is None:
                    continue  # bracketed prose such as [T2], [0], [0.95]
                dest, def_line = hit["dest"], hit["line"]
            elif lk.style in ("full", "collapsed"):
                label = norm_label(dest) if lk.style == "full" else norm_label(lk.text)
                hit = defs.get(label)
                if hit is None:
                    continue  # undefined references belong to W219/W245 (R2)
                dest, def_line = hit["dest"], hit["line"]
            elif lk.style == "malformed":
                dest = ""
            kind = classify(dest)
            if lk.style == "inline" and not unescape(lk.text).strip() and not lk.is_image:
                # Checked before the file/external split: an empty accessible
                # name is the same defect whatever the destination points at.
                findings.append(mk("M2", "SEVERE", rel, lineno, lk.col,
                                   f"link has empty text but destination {dest!r}: clickable "
                                   f"region with no accessible name (WCAG 2.4.4 / 4.1.2)",
                                   {"dest": dest[:200]}))
            target = None
            status = "notfile"
            if kind == "file":
                target, status = resolve(page, root, dest)
            if lk.nested or lk.escaped:
                # Counted whatever the destination class: the number is the
                # coverage figure (how many surfaces the regex incumbents never
                # saw), not a defect tally.
                stats["nested"] += 1
                if kind == "file" and not (def_line and status in ("missing", "escape")):
                    # A broken definition destination is M5's claim (reported at
                    # the definition line); duplicating it here would print the
                    # same root cause twice.
                    if status == "missing":
                        findings.append(mk("M1", "SEVERE", rel, lineno, lk.col,
                                           f"link text carries nested/escaped brackets, so "
                                           f"{BLIND_INCUMBENTS[0]} and {BLIND_INCUMBENTS[1]} "
                                           f"never matched it and its relative destination is "
                                           f"missing on disk: {dest!r}",
                                           {"dest": dest[:200], "text": lk.text[:120]}))
                    elif status == "escape":
                        findings.append(mk("M1", "SEVERE", rel, lineno, lk.col,
                                           f"nested/escaped-bracket link text escapes both regex "
                                           f"incumbents; destination {dest!r} resolves outside "
                                           f"the audited root, so the link breaks the moment the "
                                           f"document is published",
                                           {"dest": dest[:200], "text": lk.text[:120],
                                            "status": status}))
                    else:
                        findings.append(mk("M1", "ADVISORY", rel, lineno, lk.col,
                                           f"nested/escaped-bracket link text escapes both regex "
                                           f"incumbents; destination {dest!r} resolves, but no "
                                           f"other tool has ever checked it",
                                           {"dest": dest[:200], "text": lk.text[:120],
                                            "status": status}))
            if kind != "file":
                continue  # anchors belong to W348; externals to W468 (S3) / no law
            if def_line and status in ("missing", "escape"):
                # Reported on the definition line, where the fix belongs.
                findings.append(mk("M5", "SEVERE", rel, def_line, 1,
                                   f"reference destination {dest!r} "
                                   f"{'resolves outside the audited root' if status == 'escape' else 'does not exist'}"
                                   f"; used at line {lineno}. No incumbent sees this: "
                                   f"tools/check_md_citation_links.py audits label pairing only, "
                                   f"and W255/W468 regexes require \"](\" so a shortcut use never "
                                   f"matched",
                                   {"dest": dest[:200], "used_at": lineno}))
            if status != "ok" or target is None:
                continue  # inline missing destinations belong to W255 (L1) / W468 (S1)
            if target.is_dir():
                stats["dir_targets"] += 1
            ok, how = servable(target)
            if not ok:
                # Severity follows the deployment contract instead of a guess
                # about renderers: a page under the Pages publish root really
                # 404s for the visitor, while the same destination in a file
                # github.com renders shows a directory tree (broken elsewhere).
                served = publish_root is not None and _under(page, publish_root)
                outcome = ("404s: the Pages publish root is served without a "
                           "directory index" if served else
                           "renders as a GitHub file tree here and 404s on a "
                           "static host serving this page")
                findings.append(mk("M4", "SEVERE" if served else "ADVISORY",
                                   rel, lineno, lk.col,
                                   f"relative destination {dest!r} is a directory with no "
                                   f"{', '.join(PAGE_INDEXES)} inside: exists() is true so "
                                   f"W255/W282/W247 pass it, but it {outcome}",
                                   {"dest": dest[:200], "target": str(target)[:200],
                                    "served_from_publish_root": served}))
    findings.sort(key=lambda f: (f["line"], f["code"], f["col"]))
    return findings, stats


def mk(code: str, sev: str, rel: str, line: int, col: int, msg: str,
       extra: Dict[str, Any]) -> Dict[str, Any]:
    return {"code": code, "name": CODE_NAME[code], "severity": sev, "file": rel,
            "line": line, "col": col, "message": msg, **extra}


SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", ".pytest_cache",
             ".next", "dist", "build"}


def iter_md(root: Path, explicit: Sequence[Path] = (),
            excludes: Sequence[str] = ()) -> List[Path]:
    """Collect Markdown files under --root, honouring SKIP_DIRS and --exclude.

    ``excludes`` match path fragments so another tool's synthetic fixture corpus
    (which deliberately contains broken links) can be left out of a report
    without touching the files.
    """
    needles = [e.strip("/") for e in excludes if e.strip("/")]

    def keep(rel_parts: Sequence[str]) -> bool:
        if any(part in SKIP_DIRS for part in rel_parts):
            return False
        s = "/".join(rel_parts)
        return not any(n in s for n in needles)

    files: List[Path] = []
    if explicit:
        for p in explicit:
            if p.is_dir():
                for x in sorted(p.rglob("*.md")):
                    if x.is_file() and keep(x.relative_to(p).parts):
                        files.append(x)
            elif p.is_file():
                files.append(p)
        return sorted(set(files), key=str)
    for p in sorted(root.rglob("*.md")):
        if p.is_file() and keep(p.relative_to(root).parts):
            files.append(p)
    return files


def audit(root: Path, explicit: Sequence[Path] = (), publish_root: Optional[str] = None,
          excludes: Sequence[str] = ()) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    stats = {"links": 0, "nested": 0, "bare_urls": 0, "dir_targets": 0, "ref_defs": 0}
    pub = detect_publish_root(root, publish_root)
    files = iter_md(root, explicit, excludes)
    for p in files:
        rel = str(p.relative_to(root)) if _under(p, root) else str(p)
        found, s = audit_doc(rel, p, root, pub)
        findings.extend(found)
        for k in stats:
            stats[k] += s.get(k, 0)
    findings.sort(key=lambda f: (f["file"], f["line"], f["col"], f["code"]))
    sev = [f for f in findings if f["severity"] == "SEVERE"]
    adv = [f for f in findings if f["severity"] == "ADVISORY"]
    by_code: Dict[str, int] = {}
    for f in findings:
        by_code[f["code"]] = by_code.get(f["code"], 0) + 1
    return {
        "schema": SCHEMA_VERSION,
        "root": str(root),
        "publish_root": str(pub),
        "files_scanned": len(files),
        "stats": stats,
        "summary": {"severe": len(sev), "advisory": len(adv), "total": len(findings),
                    "by_code": dict(sorted(by_code.items()))},
        "findings": findings,
    }


def _under(p: Path, root: Path) -> bool:
    try:
        p.relative_to(root)
        return True
    except ValueError:
        return False


# --------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------
def to_json(report: Dict[str, Any]) -> str:
    return json.dumps(report, indent=1, ensure_ascii=False, sort_keys=False) + "\n"


def to_md(report: Dict[str, Any]) -> str:
    s = report["summary"]
    st = report["stats"]
    out = ["# Markdown link-surface audit", "",
           f"- schema: `{report['schema']}`",
           f"- root: `{report['root']}`",
           f"- files scanned: {report['files_scanned']}",
           f"- link constructs parsed: {st['links']} ({st['nested']} with nested/escaped "
           f"bracket text), directory destinations: {st['dir_targets']}, bare URLs: "
           f"{st['bare_urls']}, reference definitions: {st['ref_defs']}",
           f"- findings: **{s['severe']} SEVERE**, {s['advisory']} ADVISORY", ""]
    if not report["findings"]:
        out += ["No link-surface findings.", ""]
        return "\n".join(out)
    out += ["|code|severity|file:line|message|", "|---|---|---|---|"]
    for f in report["findings"]:
        msg = f["message"].replace("|", "\\|")
        out.append(f"|{f['code']}|{f['severity']}|`{f['file']}:{f['line']}`|{msg}|")
    out.append("")
    return "\n".join(out)


def main(argv: Optional[Iterable[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Verify Markdown link surfaces: nested "
                                             "bracket blindness, empty link text, bare "
                                             "URLs, unservable directory destinations.")
    ap.add_argument("paths", nargs="*", help="files or directories (default: all *.md under --root)")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent),
                    help="audit root (default: repository root)")
    ap.add_argument("--json", action="store_true", help="machine-readable report")
    ap.add_argument("--md", action="store_true", help="Markdown table report")
    ap.add_argument("--strict", action="store_true", help="ADVISORY findings also fail the run")
    ap.add_argument("--publish-root", default=None,
                    help="override the served directory (default: the path: of the "
                         "upload-pages-artifact step, else the audit root)")
    ap.add_argument("--exclude", action="append", default=[], metavar="FRAGMENT",
                    help="skip files whose relative path contains FRAGMENT (repeatable)")
    ap.add_argument("--limit", type=int, default=0, help="cap printed findings (0 = all)")
    args = ap.parse_args(list(argv) if argv is not None else None)


    root = Path(args.root).expanduser().resolve()
    if not root.is_dir():
        print(f"error: --root is not a directory: {root}", file=sys.stderr)
        return 1
    explicit: List[Path] = []
    for raw in args.paths:
        p = Path(raw).expanduser()
        if not p.exists():
            print(f"error: no such file or directory: {raw}", file=sys.stderr)
            return 1
        explicit.append(p.resolve())

    report = audit(root, explicit, args.publish_root, args.exclude)
    flagged = [f for f in report["findings"]
               if args.strict or f["severity"] == "SEVERE"]
    if args.json:
        sys.stdout.write(to_json(report))
    elif args.md:
        sys.stdout.write(to_md(report))
    else:
        s = report["summary"]
        print(f"md-link-surface: {report['files_scanned']} files, "
              f"{s['severe']} SEVERE, {s['advisory']} ADVISORY "
              f"(parsed {report['stats']['links']} links, "
              f"{report['stats']['nested']} bracket-nested)")
        for f in (report["findings"] if not args.limit else report["findings"][:args.limit]):
            print(f"  {f['code']} {f['severity'][0]} {f['file']}:{f['line']}:{f['col']} {f['message']}")
        if args.limit and len(report["findings"]) > args.limit:
            print(f"  ... {len(report['findings']) - args.limit} more")
    return 2 if flagged else 0


if __name__ == "__main__":
    raise SystemExit(main())
