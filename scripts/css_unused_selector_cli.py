#!/usr/bin/env python3
"""css_unused_selector_cli.py — heuristic UNUSED CSS CLASS REPORTER with
evidence tiers, stylesheet reachability, and a dead-weight ranking.

Read-only, stdlib-only, offline, no clock, no RNG, byte-deterministic.
Schema: ``l3-portfolio/css-unused-selector/v1``.

Why this tool and not another law on a sibling (measured overlap, 2026-12-29):
  scripts/check_css_usage.py — the incumbent. It reports ``unused_class`` for
    every class defined in the CSS corpus and absent from HTML ``class=``
    attributes, with a documented hedge: "JS-added or externally-consumed
    classes". Measured live on site/: 1906 unused of 6838 defined, and it
    NEVER OPENS A .js FILE (70 of the site's JS files touch classList /
    className / querySelector) — so its headline number is an upper bound it
    cannot defend. Its docstring also states the corpus law: "a class defined
    in an UNLINKED css file still counts as defined (the checker does not
    trace <link> graphs)" — reachability is explicitly out of its scope.
  scripts/css_duplicate_selector_audit_cli.py — selector IDENTITY dupes.
  scripts/css_unused_custom_prop_cli.py / port_css_dead_token_cli.py — dead
    custom properties / design tokens, not class selectors.
  scripts/check_css_dupes.py — byte-similar redundant blocks.
  This CLI owns the axis none of them touch: per class, WHAT KIND OF EVIDENCE
  keeps it alive (HTML attribute / JS literal / dynamic construction), and
  whether the stylesheet that defines it is even REACHABLE from the pages that
  use it. It is a REPORTER, not a hard gate: dynamic classes are unprovable by
  construction (PurgeCSS safelist law), so they are reported as ADVISORY
  "unprovable", never as dead.

Evidence model (each tier pinned by offline tests):
  html_attr   a token of a ``class="..."`` attribute in any scanned page.
  js_literal  a token of a string literal that sits in a CLASS-ISH context in
              JS (``classList.add|remove|toggle|contains|replace``,
              ``className =``/``+=``, ``setAttribute('class', ...)``,
              ``querySelector[All](``, ``getElementsByClassName(``), scanned
              over ``*.js`` AND inline ``<script>`` blocks. The lookback
              window is 80 chars; a token only counts inside that window.
  dynamic     a class whose name starts or ends with a FRAGMENT taken from a
              class-ish literal that is concatenated (``'chip-' + kind``) or
              interpolated (`` `chip-${kind}` ``). Such a class cannot be
              proven dead by static reading — that is exactly why PurgeCSS
              ships a safelist. Fragments shorter than 3 chars are ignored.
  none        no evidence anywhere -> the only tier that may be called dead.

Laws (rc1 = SEVERE present; --advisory-as-error extends rc1 to ADVISORY):
  U1 dead_class            SEVERE   defined, zero evidence in HTML and JS and
                                     no dynamic fragment match, in a stylesheet
                                     (or inline <style>) reachable from >=1
                                     page. ADVISORY when every defining site is
                                     an orphan stylesheet (U5 owns the file).
  U2 js_only_class         ADVISORY evidence exists ONLY in JS literals — the
                                     incumbent's documented false positive,
                                     now attributed instead of guessed.
  U3 dynamic_class         ADVISORY no literal evidence, but the name matches a
                                     dynamic construction fragment: unprovable,
                                     do not delete without a safelist decision.
  U4 unreachable_class     SEVERE   used in HTML, but NO page that uses it
                                     links (directly or through the @import
                                     chain) any stylesheet defining it — dead
                                     in practice, or a missing <link>.
  U5 orphan_stylesheet     ADVISORY a .css file no page links and no reachable
                                     stylesheet imports: whole-file dead
                                     weight, reported with its bytes.
  U6 census                INFO     counts + per-stylesheet dead-class density
                                     ranking (the actionable page-weight view).

Hedges (stated, not hidden): JS literal scanning is window-heuristic, so a
class name that coincides with an unrelated word inside a class-ish literal
reads as live; a class built by a fragment this scanner cannot see reads as
dead. Both directions are why U1 is SEVERE-only-on-reachable-stylesheets and
why the tool prints its evidence tier per class.

Exit codes: 0 clean, 1 findings, 2 usage/IO/input-law error (no .css files).
"""
from __future__ import annotations

import argparse
import html.parser
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

SCHEMA = "l3-portfolio/css-unused-selector/v1"

_CSS_CLASS_RE = re.compile(r"\.[A-Za-z_][A-Za-z0-9_-]*")
_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_URL_RE = re.compile(r"url\(\s*[^)]*?\s*\)", re.IGNORECASE)
_CSS_STRING_RE = re.compile(r'"[^"]*"|\'[^\']*\'')
_IMPORT_RE = re.compile(r"@import\s+(?:url\(\s*)?['\"]?([^'\")\s]+)",
                        re.IGNORECASE)
_STYLE_BLOCK_RE = re.compile(r"<style[^>]*>(.*?)</style>",
                             re.IGNORECASE | re.DOTALL)
_SCRIPT_BLOCK_RE = re.compile(r"<script[^>]*>(.*?)</script>",
                              re.IGNORECASE | re.DOTALL)
_JS_LITERAL_RE = re.compile(
    r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|`(?:\\.|[^`\\])*`", re.DOTALL)
_JS_CTX_RE = re.compile(
    r"classList\s*\.\s*(?:add|remove|toggle|contains|replace)"
    r"|className\s*(?:\+?=)"
    r"|setAttribute\s*\(\s*['\"]class['\"]"
    r"|querySelector(?:All)?\s*\("
    r"|getElementsByClassName\s*\(")
_JS_TEMPLATE_HOLE_RE = re.compile(r"\$\{[^}]*\}")
_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*")
_FRAGMENT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")
_JS_WINDOW = 80
_MIN_FRAGMENT = 3
_EXTERNAL_RE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:)?//", re.IGNORECASE)

SEVERE = "SEVERE"
ADVISORY = "ADVISORY"
INFO = "INFO"


def _blank(m: "re.Match[str]") -> str:
    return "\n" * m.group(0).count("\n")


def strip_css(text: str) -> str:
    """Blank comments (newline-preserving), url(...) and quoted strings."""
    text = _COMMENT_RE.sub(_blank, text)
    text = _URL_RE.sub("url()", text)
    return _CSS_STRING_RE.sub('""', text)


def css_classes_with_lines(text: str) -> Dict[str, List[int]]:
    """``{class: [definition lines]}`` (1-based) over CSS ``text``."""
    out: Dict[str, List[int]] = {}
    for i, line in enumerate(strip_css(text).splitlines(), 1):
        for m in _CSS_CLASS_RE.finditer(line):
            out.setdefault(m.group(0)[1:], []).append(i)
    return out


def css_imports(text: str) -> List[str]:
    """``@import`` targets (comments blanked; strings kept — they ARE refs)."""
    return [m.group(1) for m in _IMPORT_RE.finditer(_COMMENT_RE.sub(_blank, text))]


class _PageScan(html.parser.HTMLParser):
    """Collects class-attribute tokens and stylesheet ``<link>`` hrefs."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.classes: List[Tuple[int, str]] = []
        self.links: List[Tuple[int, str]] = []

    def handle_starttag(self, tag: str, attrs) -> None:  # noqa: ANN001
        line = self.getpos()[0]
        found = dict(attrs)
        if tag == "link":
            rel = (found.get("rel") or "").lower()
            href = found.get("href")
            if "stylesheet" in rel and href:
                self.links.append((line, href))
        value = found.get("class")
        if value:
            for token in value.split():
                self.classes.append((line, token))


def js_evidence(text: str) -> Tuple[Dict[str, int], Dict[str, int]]:
    """``(literal_tokens, dynamic_fragments)`` -> first 1-based line each.

    Only literals sitting in a class-ish context (see ``_JS_CTX_RE``) count.
    """
    literals: Dict[str, int] = {}
    fragments: Dict[str, int] = {}
    for m in _JS_LITERAL_RE.finditer(text):
        back = text[max(0, m.start() - _JS_WINDOW):m.start()]
        cut = max(back.rfind(";"), back.rfind("{"), back.rfind("}"),
                  back.rfind("\n"))
        if cut >= 0:
            back = back[cut + 1:]
        if not _JS_CTX_RE.search(back):
            continue
        line = text.count("\n", 0, m.start()) + 1
        raw = m.group(0)[1:-1]
        if "${" in raw:
            for part in _JS_TEMPLATE_HOLE_RE.split(raw):
                part = part.strip()
                if len(part) >= _MIN_FRAGMENT and _FRAGMENT_RE.match(part):
                    fragments.setdefault(part, line)
            continue
        for token in _TOKEN_RE.findall(raw):
            literals.setdefault(token, line)
        tail = text[m.end():m.end() + 20].lstrip()
        if tail.startswith("+") or raw.endswith(("-", "_")):
            if len(raw) >= _MIN_FRAGMENT and _FRAGMENT_RE.match(raw):
                fragments.setdefault(raw, line)
    return literals, fragments


def dynamic_fragment(cls: str, fragments) -> Optional[str]:
    """First fragment (sorted) that ``cls`` starts or ends with, else None."""
    for frag in sorted(fragments):
        if len(frag) >= _MIN_FRAGMENT and (cls.startswith(frag) or cls.endswith(frag)):
            return frag
    return None


def _files(root: Path, pattern: str) -> List[Path]:
    out: List[Path] = []
    for p in sorted(root.rglob(pattern)):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if any(part.startswith(".") for part in rel.split("/")):
            continue
        out.append(p)
    return out


def _resolve(base: Path, ref: str, root: Path) -> Tuple[Optional[Path], bool]:
    """``(path, external)``; path is None when local-but-missing."""
    ref = ref.split("#")[0].split("?")[0].strip()
    if not ref or ref.startswith("data:"):
        return None, True
    if _EXTERNAL_RE.match(ref):
        return None, True
    target = (root / ref.lstrip("/")) if ref.startswith("/") else (base.parent / ref)
    try:
        target = target.resolve()
    except OSError:
        return None, False
    return (target if target.is_file() else None), False


def scan(site_root) -> dict:
    """Scan ``site_root`` for class evidence, reachability and findings."""
    root = Path(site_root).resolve()
    if not root.is_dir():
        raise NotADirectoryError(f"site root not a directory: {site_root}")
    html_files = _files(root, "*.html")
    css_files = _files(root, "*.css")
    js_files = _files(root, "*.js")
    if not css_files and not any("<style" in p.read_text(encoding="utf-8",
                                                         errors="ignore").lower()
                                 for p in html_files):
        raise ValueError(f"no .css files and no inline <style> under {root}")

    defs: Dict[str, List[Tuple[str, int]]] = {}
    imports: Dict[str, List[str]] = {}
    css_bytes: Dict[str, int] = {}
    read_errors: List[str] = []
    for p in css_files:
        rel = p.relative_to(root).as_posix()
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            read_errors.append(f"{rel}: {exc}")
            continue
        css_bytes[rel] = len(text.encode("utf-8"))
        for cls, lines in css_classes_with_lines(text).items():
            for line in lines:
                defs.setdefault(cls, []).append((rel, line))
        imports[rel] = css_imports(text)

    page_classes: Dict[str, Dict[str, int]] = {}
    page_links: Dict[str, List[str]] = {}
    missing_links: List[Tuple[str, int, str]] = []
    js_sources: List[Tuple[str, str]] = []
    for p in html_files:
        rel = p.relative_to(root).as_posix()
        try:
            raw = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            read_errors.append(f"{rel}: {exc}")
            continue
        parser = _PageScan()
        parser.feed(raw)
        parser.close()
        used: Dict[str, int] = {}
        for line, token in parser.classes:
            used.setdefault(token, line)
        page_classes[rel] = used
        resolved: List[str] = []
        for line, href in parser.links:
            target, external = _resolve(p, href, root)
            if target is None:
                if not external:
                    missing_links.append((rel, line, href))
                continue
            try:
                resolved.append(target.relative_to(root).as_posix())
            except ValueError:
                missing_links.append((rel, line, href))
        page_links[rel] = sorted(set(resolved))
        for m in _STYLE_BLOCK_RE.finditer(raw):
            start = raw.count("\n", 0, m.start()) + 1
            padded = "\n" * (start - 1) + m.group(1)
            for cls, lines in css_classes_with_lines(padded).items():
                for line in lines:
                    defs.setdefault(cls, []).append((f"{rel}#style", line))
        for m in _SCRIPT_BLOCK_RE.finditer(raw):
            start = raw.count("\n", 0, m.start()) + 1
            js_sources.append((f"{rel}#script",
                               "\n" * (start - 1) + m.group(1)))
    for p in js_files:
        rel = p.relative_to(root).as_posix()
        try:
            js_sources.append((rel, p.read_text(encoding="utf-8")))
        except (OSError, UnicodeDecodeError) as exc:
            read_errors.append(f"{rel}: {exc}")

    js_literals: Dict[str, Tuple[str, int]] = {}
    js_fragments: Dict[str, Tuple[str, int]] = {}
    for label, text in js_sources:
        literals, fragments = js_evidence(text)
        for token, line in literals.items():
            js_literals.setdefault(token, (label, line))
        for frag, line in fragments.items():
            js_fragments.setdefault(frag, (label, line))

    reach: Dict[str, Set[str]] = {}
    for rel, direct in page_links.items():
        seen: Set[str] = set()
        stack = list(direct)
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.add(cur)
            for ref in imports.get(cur, []):
                target, external = _resolve(root / cur, ref, root)
                if target is None:
                    continue
                try:
                    stack.append(target.relative_to(root).as_posix())
                except ValueError:
                    continue
        reach[rel] = seen
    reachable_any: Set[str] = set()
    for seen in reach.values():
        reachable_any |= seen

    html_users: Dict[str, List[Tuple[str, int]]] = {}
    for rel in sorted(page_classes):
        for cls, line in page_classes[rel].items():
            html_users.setdefault(cls, []).append((rel, line))

    findings: List[dict] = []
    dead_by_sheet: Dict[str, int] = {}
    counts = {"dead": 0, "js_only": 0, "dynamic": 0, "unreachable": 0}
    for cls in sorted(defs):
        sites = sorted(set(defs[cls]))
        primary_file, primary_line = sites[0]
        users = html_users.get(cls, [])
        in_js = cls in js_literals
        frag = dynamic_fragment(cls, js_fragments)
        if users or in_js:
            if users and not in_js:
                satisfied = False
                for page, _line in users:
                    for site, _sline in sites:
                        if site == f"{page}#style" or site in reach.get(page, set()):
                            satisfied = True
                            break
                    if satisfied:
                        break
                if not satisfied:
                    counts["unreachable"] += 1
                    findings.append({
                        "kind": "U4", "severity": SEVERE, "cls": cls,
                        "file": primary_file, "line": primary_line,
                        "detail": (f'class "{cls}" is used by {len(users)} page(s) '
                                   f'({", ".join(p for p, _ in users[:3])}) but none of '
                                   "them links a stylesheet defining it (direct or "
                                   "@import chain) — dead in practice, or a missing "
                                       "<link>")})
            elif in_js and not users:
                counts["js_only"] += 1
                where, wline = js_literals[cls]
                findings.append({
                    "kind": "U2", "severity": ADVISORY, "cls": cls,
                    "file": primary_file, "line": primary_line,
                    "detail": (f'class "{cls}" has JS-literal evidence only '
                               f'({where}:{wline}) — live-in-JS, the incumbent '
                               "check_css_usage.py false-positive class")})
            continue
        if frag is not None:
            counts["dynamic"] += 1
            where, wline = js_fragments[frag]
            findings.append({
                "kind": "U3", "severity": ADVISORY, "cls": cls,
                "file": primary_file, "line": primary_line,
                "detail": (f'class "{cls}" matches dynamic fragment "{frag}" '
                           f'({where}:{wline}) — unprovable by static reading; '
                           "PurgeCSS-safelist class, do not delete blind")})
            continue
        reachable_def = any(
            site.endswith("#style") or site in reachable_any for site, _ in sites)
        counts["dead"] += 1
        for site in sorted({s for s, _ in sites}):
            dead_by_sheet[site] = dead_by_sheet.get(site, 0) + 1
        findings.append({
            "kind": "U1", "severity": SEVERE if reachable_def else ADVISORY,
            "cls": cls, "file": primary_file, "line": primary_line,
            "detail": (f'class "{cls}" defined at {len(sites)} site(s) with zero '
                       "evidence in HTML class attributes, JS literals and dynamic "
                       "fragments" + ("" if reachable_def else
                                      " (every defining stylesheet is an orphan)"))})

    orphan_sheets = sorted(set(css_bytes) - reachable_any)
    for rel in orphan_sheets:
        findings.append({
            "kind": "U5", "severity": ADVISORY, "cls": "", "file": rel, "line": 1,
            "detail": (f"stylesheet linked by no page and imported by no reachable "
                       f"stylesheet — {css_bytes[rel]} bytes of dead weight")})

    findings.sort(key=lambda f: (f["kind"], f["file"], f["line"], f["cls"], f["detail"]))

    sheets = []
    for rel in sorted(css_bytes):
        defined = sum(1 for sites in defs.values()
                      if any(site == rel for site, _ in sites))
        sheets.append({"file": rel, "bytes": css_bytes[rel],
                       "classes_defined": defined,
                       "dead_classes": dead_by_sheet.get(rel, 0),
                       "dead_ratio": (round(dead_by_sheet.get(rel, 0) / defined, 3)
                                      if defined else 0.0),
                       "reachable": rel in reachable_any})
    sheets.sort(key=lambda s: (-s["dead_classes"], -s["bytes"], s["file"]))

    by_kind: Dict[str, int] = {}
    for f in findings:
        by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1

    return {
        "schema": SCHEMA,
        "root": str(root),
        "html_files": len(html_files),
        "css_files": len(css_files),
        "js_files": len(js_files),
        "js_sources": len(js_sources),
        "classes_defined": len(defs),
        "classes_used_html": len(html_users),
        "js_literal_tokens": len(js_literals),
        "js_dynamic_fragments": sorted(js_fragments),
        "dead_classes": counts["dead"],
        "js_only_classes": counts["js_only"],
        "dynamic_classes": counts["dynamic"],
        "unreachable_classes": counts["unreachable"],
        "orphan_stylesheets": orphan_sheets,
        "orphan_stylesheet_bytes": sum(css_bytes[r] for r in orphan_sheets),
        "total_css_bytes": sum(css_bytes.values()),
        "reachable_stylesheets": sorted(reachable_any),
        "missing_links": [{"file": f, "line": l, "href": h}
                          for f, l, h in sorted(missing_links)],
        "read_errors": sorted(read_errors),
        "stylesheets": sheets,
        "findings": findings,
        "by_kind": by_kind,
    }


def render_md(payload: dict, top: int = 10) -> str:
    """Deterministic Markdown report."""
    lines: List[str] = []
    add = lines.append
    add("# Unused CSS class selector report")
    add("")
    add(f"schema `{payload['schema']}` · root `{payload['root']}`")
    add("")
    add("| metric | value |")
    add("|---|---|")
    for key in ("html_files", "css_files", "js_files", "js_sources",
                "classes_defined", "classes_used_html", "js_literal_tokens",
                "dead_classes", "js_only_classes", "dynamic_classes",
                "unreachable_classes", "total_css_bytes",
                "orphan_stylesheet_bytes"):
        add(f"| {key} | {payload[key]} |")
    add(f"| orphan_stylesheets | {len(payload['orphan_stylesheets'])} |")
    add(f"| missing_stylesheet_links | {len(payload['missing_links'])} |")
    add("")
    add("## Laws")
    add("")
    add("| law | kind | count |")
    add("|---|---|---|")
    for law, kind in (("U1", "dead_class"), ("U2", "js_only_class"),
                      ("U3", "dynamic_class"), ("U4", "unreachable_class"),
                      ("U5", "orphan_stylesheet")):
        add(f"|{law}|{kind}|{payload['by_kind'].get(law, 0)}|")
    add("")
    add(f"## Findings ({len(payload['findings'])})")
    add("")
    if not payload["findings"]:
        add("_none_")
    else:
        add("| law | severity | class | site | detail |")
        add("|---|---|---|---|---|")
        for f in payload["findings"]:
            site = f"{f['file']}:{f['line']}"
            detail = f["detail"].replace("|", "\\|")
            add(f"|{f['kind']}|{f['severity']}|{f['cls']}|{site}|{detail}|")
    add("")
    add(f"## Stylesheet dead-class density (top {top})")
    add("")
    add("| stylesheet | bytes | classes | dead | dead ratio | reachable |")
    add("|---|---|---|---|---|---|")
    for s in payload["stylesheets"][:top]:
        add(f"| {s['file']} | {s['bytes']} | {s['classes_defined']} | "
            f"{s['dead_classes']} | {s['dead_ratio']:.3f} | "
            f"{'yes' if s['reachable'] else 'no'} |")
    add("")
    if payload["js_dynamic_fragments"]:
        add("## Dynamic fragments seen in JS")
        add("")
        for frag in payload["js_dynamic_fragments"]:
            add(f"- `{frag}`")
        add("")
    add("## Hedges")
    add("")
    add("- JS literal scanning is a 80-char lookback window heuristic: a class "
        "name colliding with an unrelated word inside a class-ish literal reads "
        "as live.")
    add("- A class built by a fragment this scanner cannot see reads as dead — "
        "U1 is SEVERE only when the defining stylesheet is reachable.")
    add("- U3 classes are unprovable by construction (PurgeCSS safelist law).")
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site-root", default=None,
                    help="site directory (default: <repo>/site)")
    ap.add_argument("--md", default=None, metavar="PATH", help="write Markdown")
    ap.add_argument("--json", default=None, metavar="PATH", help="write JSON")
    ap.add_argument("--top", type=int, default=10,
                    help="stylesheet rows in the density table (default 10)")
    ap.add_argument("--advisory-as-error", action="store_true",
                    help="ADVISORY findings also set rc 1")
    ap.add_argument("--quiet", action="store_true", help="no stdout summary")
    args = ap.parse_args(argv)

    root = Path(args.site_root) if args.site_root else \
        Path(__file__).resolve().parent.parent / "site"
    try:
        payload = scan(root)
    except (NotADirectoryError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(
            json.dumps(payload, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8")
    if args.md:
        Path(args.md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.md).write_text(render_md(payload, args.top), encoding="utf-8")

    severe = sum(1 for f in payload["findings"] if f["severity"] == SEVERE)
    advisory = sum(1 for f in payload["findings"] if f["severity"] == ADVISORY)
    if not args.quiet:
        print(f"css-unused-selector: {payload['classes_defined']} classes defined, "
              f"{payload['classes_used_html']} used in HTML, "
              f"{payload['js_literal_tokens']} JS literal tokens; "
              f"U1 dead {payload['dead_classes']}, U2 js-only "
              f"{payload['js_only_classes']}, U3 dynamic "
              f"{payload['dynamic_classes']}, U4 unreachable "
              f"{payload['unreachable_classes']}, U5 orphan sheets "
              f"{len(payload['orphan_stylesheets'])} "
              f"({payload['orphan_stylesheet_bytes']} B of "
              f"{payload['total_css_bytes']} B) -> {severe} SEVERE / {advisory} "
              "ADVISORY")
    if severe or (args.advisory_as_error and advisory):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
