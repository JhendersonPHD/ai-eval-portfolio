#!/usr/bin/env python3
"""W270 (mm4, 2026-12-24) — favicon link parity: do icon links resolve on disk?

Read-only stdlib CLI. Walks HTML under ``--root`` (default ``site``), collects
every icon ``<link>`` relation, resolves each local ``href`` against the page
(or the served root for an absolute path) and reports to Markdown / JSON
whether the reference lands on a real, non-empty image on disk.

Why this exists next to ``check_icon_manifest_parity.py`` (W106). W106 owns the
*attribute* axis: manifest parsing, ``type`` vs sniffed bytes, ``sizes``
syntax, and a site-level "do all pages agree on one icon set" advisory. It
reports 0 errors on ``site/`` today. The axis neither W106 nor the link
checkers cover is the **undeclared page**: a page that ships no icon link at
all does not render nothing — every browser issues an automatic
``GET /favicon.ico`` at the *served root* (WHATWG HTML, "Link types": the
icon link is explicitly optional because UAs fall back to ``/favicon.ico``;
developer.mozilla.org/docs/Web/HTML/Reference/Elements/link#favicon). If no
``favicon.ico`` exists at the root, that request 404s on every such page.
On this corpus that is 23 of 89 pages with no root ``.ico`` to catch them, and
W106 is silent about it because its ``A5`` advisory compares declared sets and
never asks whether the unprotected remainder has a fallback asset.

Laws (schema ``l3-portfolio/favicon-link-parity/v1``).

Errors (rc 1):

F1 link_unresolved            a local icon ``href`` does not resolve to a
                              *usable image* on disk. Sub-reasons, each
                              recorded in ``detail``: ``empty href`` (the
                              attribute is absent or blank, so no candidate
                              survives selection), ``missing`` (no file),
                              ``empty`` (zero bytes — served 200, painted as
                              nothing) and ``not_image`` (the bytes match no
                              image signature; the usual case is an HTML
                              soft-404 saved under an image name).
F2 iconless_page_no_fallback  the page declares no icon relation of any kind
                              *and* the served root has no *usable*
                              ``favicon.ico``, so the automatic request 404s
                              (absent) or paints nothing (present but
                              zero-byte / not an image). A page whose only
                              reference is remote or ``data:``-inline counts
                              as declared — it never asks this origin.
F3 icon_ref_escapes_root      a local reference resolves above ``--root``
                              (``../`` from a root-level page, or an absolute
                              path that normalises outside it). It may exist
                              on disk in a checkout and still be wrong once
                              deployed, because the deploy root is ``--root``.

Advisories (rc-neutral unless ``--strict-advisories``):

F4 duplicate_icon_link        the same page declares the same ``rel`` +
                              ``href`` pair more than once — a copy-paste
                              artifact; the UA picks one candidate, so the
                              extra line only costs bytes.
F5 root_ico_unlinked          ``favicon.ico`` exists at ``--root`` but no page
                              links it, so the asset is reachable only by the
                              automatic request. The inverse of F2, and the
                              reason both are needed: one file per axis.

Out of scope on purpose (owned by W106, not re-derived here): manifest
parsing and ``purpose``/``sizes`` syntax, declared ``type`` vs sniffed type,
and site-level icon-set agreement. This CLI answers exactly one question —
does the link land on an image — so its counts will not equal W106's.

SFW fail-closed: every page path and every ``rel`` / ``href`` value is
tokenized against a banned vocabulary before anything is written; a hit aborts
with rc 3 and no report. ``;base64,`` payloads are opaque bytes, not
vocabulary, so they are not tokenized (W106 ``check_icon_manifest_parity.py``
is the canonical, larger list; this is the subset that can appear in a
filename or href).

rc law: 0 clean (advisories allowed unless ``--strict-advisories``),
1 errors or promoted advisories, 2 bad invocation (missing/non-directory
``--root``, or an output path inside ``--root``), 3 SFW violation.

Usage:
    favicon_link_parity_cli.py [--root DIR] [--exclude GLOB]...
        [--strict-advisories] [--json] [--md-out FILE] [--json-out FILE]

Verification (W270):
    python3 scripts/favicon_link_parity_cli.py --root site --json
    python3 -m pytest tests/test_wave270_favicon_link_parity_cli.py -q
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
from urllib.parse import unquote

SCHEMA = "l3-portfolio/favicon-link-parity/v1"
DEFAULT_ROOT = "site"

ERROR_CODES = ("F1", "F2", "F3")
ADVISORY_CODES = ("F4", "F5")
LAWS: Dict[str, str] = {
    "F1": "link_unresolved",
    "F2": "iconless_page_no_fallback",
    "F3": "icon_ref_escapes_root",
    "F4": "duplicate_icon_link",
    "F5": "root_ico_unlinked",
}

# Relations that mean "this is an icon". ``manifest`` is deliberately absent:
# its members are W106's jurisdiction.
ICON_RELS = frozenset({
    "icon",
    "shortcut icon",
    "icon shortcut",
    "apple-touch-icon",
    "apple-touch-icon-precomposed",
    "mask-icon",
    "fluid-icon",
})

BANNED_SFW_TOKENS = frozenset({
    "porn", "porno", "pornographic", "nudity", "nude", "nudes", "naked",
    "orgasm", "masturbation", "intercourse", "genitalia", "penis", "vulva",
    "vagina", "breasts", "nipple", "nipples", "anal", "fetish", "bondage",
    "succubus", "lewd", "erotic",
})
_WORD_RE = re.compile(r"[a-z]+")
_ICON_EXT = frozenset({".ico", ".png", ".jpg", ".jpeg", ".gif", ".svg",
                        ".webp", ".bmp"})
_REMOTE_PREFIXES = ("http://", "https://", "//")
_INLINE_PREFIXES = ("data:", "blob:")
_SIGNATURES: Tuple[bytes, ...] = (
    b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF87a", b"GIF89a", b"BM",
)


class SfwViolation(Exception):
    """Raised before any report is produced when a banned token is found."""


def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


def normalize_rel(raw: Optional[str]) -> str:
    return " ".join((raw or "").split()).lower()


def is_icon_rel(rel: str) -> bool:
    """True for an icon relation, tolerant of token order and stray spacing."""
    if rel in ICON_RELS:
        return True
    toks = set(rel.split())
    return bool(toks) and toks <= {"icon", "shortcut"} and "icon" in toks


class IconLink:
    """One icon ``<link>`` element: its relation, href and source line."""

    __slots__ = ("rel", "rel_raw", "href", "lineno", "kind", "target",
                 "reason", "page")

    def __init__(self, rel_raw: str, href: Optional[str], lineno: int) -> None:
        self.rel_raw = rel_raw
        self.rel = normalize_rel(rel_raw)
        self.href = href if href is not None else ""
        self.lineno = lineno
        self.kind = "empty"      # local|remote|inline|empty
        self.target: Optional[Path] = None
        self.reason = ""
        self.page: Optional[Path] = None

    def identity(self) -> Tuple[str, str]:
        return (self.rel, self.href.strip())

    def describe(self) -> str:
        href = self.href if len(self.href) <= 96 else self.href[:93] + "..."
        return f'rel="{self.rel}" href="{href}"'


class LinkCollector(HTMLParser):
    """Collects icon ``<link>`` start tags, tolerating malformed markup."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: List[IconLink] = []
        self.parse_error = ""

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag != "link":
            return
        table: Dict[str, Optional[str]] = {}
        for name, value in attrs:
            key = name.lower()
            if key not in table:          # first wins, as browsers do
                table[key] = value
        rel = normalize_rel(table.get("rel"))
        if not is_icon_rel(rel):
            return
        href = table.get("href")
        link = IconLink((table.get("rel") or "").strip(), href,
                        self.getpos()[0])
        self.links.append(link)

    def error(self, message: str) -> None:  # pragma: no cover - py3.12 hook
        self.parse_error = message


# ----------------------------------------------------------------- resolution

def strip_fragment_query(ref: str) -> str:
    path = ref.split("#", 1)[0]
    path = path.split("?", 1)[0]
    return unquote(path).strip()


def classify(link: IconLink, page: Path, root: Path) -> None:
    """Fill ``kind`` / ``target`` / ``reason`` on ``link``."""
    link.page = page
    ref = link.href.strip()
    if not ref:
        link.kind, link.reason = "empty", "empty href"
        return
    lowered = ref.lower()
    if lowered.startswith(_INLINE_PREFIXES):
        link.kind, link.reason = "inline", "inline reference, not on disk"
        return
    if lowered.startswith(_REMOTE_PREFIXES):
        link.kind, link.reason = "remote", "off-origin reference"
        return
    path = strip_fragment_query(ref)
    if not path:
        link.kind, link.reason = "empty", "no path after stripping #query"
        return
    raw = Path(path)
    candidate = root / str(raw)[1:] if path.startswith("/") else page.parent / raw
    link.kind = "local"
    link.target = candidate
    if not _stays_inside(candidate, root):
        link.reason = "resolves outside --root"


def _stays_inside(candidate: Path, root: Path) -> bool:
    """Containment after collapsing ``..`` lexically (no symlink follow-through).

    ``Path.relative_to`` is purely lexical and would happily accept
    ``root/x/../../escape``; ``normpath`` collapses the traversal so the
    escape becomes visible. Symlinks are not resolved on purpose: a checkout
    may point ``site`` anywhere, and the deploy root is what matters.
    """
    target = os.path.normpath(str(candidate))
    base = os.path.normpath(str(root))
    return target == base or target.startswith(base + os.sep)


def image_state(target: Path) -> Tuple[bool, str]:
    """``(usable, reason)`` for a local reference on disk."""
    if not target.is_file():
        return False, "missing"
    try:
        size = target.stat().st_size
        head = target.open("rb").read(16)
    except OSError as exc:                       # unreadable is unresolved
        return False, f"unreadable ({exc.strerror or exc.__class__.__name__})"
    if size == 0:
        return False, "empty"
    if not head:
        return False, "empty"
    for sig in _SIGNATURES:
        if head.startswith(sig):
            return True, ""
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return True, ""
    if head[:4] in (b"\x00\x00\x01\x00", b"\x00\x00\x02\x00"):
        return True, ""                          # .ico / .cur icon container
    text = head.decode("utf-8", "replace").lstrip("\ufeff").lstrip()
    if text.startswith("<") and target.suffix.lower() == ".svg":
        return True, ""
    if text.startswith("<"):
        return False, "not_image (HTML bytes under an image name)"
    return False, "not_image (no known image signature)"


# -------------------------------------------------------------------- walking

def find_pages(root: Path, excludes: Sequence[str]) -> List[Path]:
    pages: List[Path] = []
    for path in sorted(root.rglob("*.html")):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if rel.lower().endswith(".xhtml"):
            continue
        if any(fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(path.name, pat)
               for pat in excludes):
            continue
        pages.append(path)
    # .htm pages exist in some corpora; include them for parity.
    for path in sorted(root.rglob("*.htm")):
        if path.is_file() and path not in pages:
            rel = path.relative_to(root).as_posix()
            if not any(fnmatch.fnmatch(rel, pat) for pat in excludes):
                pages.append(path)
    return sorted(pages)


def scan_page(root: Path, page: Path,
              excludes: Sequence[str]) -> Tuple[List[IconLink], str]:
    try:
        raw = page.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return [], f"unreadable ({exc.strerror or exc.__class__.__name__})"
    sfw_scan_text = str(page.relative_to(root).as_posix())
    hit = sfw_scan(sfw_scan_text)
    if hit:
        raise SfwViolation(f"{hit} in page path {page.relative_to(root)}")
    collector = LinkCollector()
    try:
        collector.feed(raw)
        collector.close()
    except Exception as exc:                     # noqa: BLE001 - keep scanning
        return [], f"parse error ({exc.__class__.__name__})"
    for link in collector.links:
        hit = sfw_scan(link.rel_raw) or sfw_scan(link.href)
        if hit and ";base64," not in link.href.lower():
            raise SfwViolation(
                f"{hit} in {page.relative_to(root)}:{link.lineno} {link.describe()}")
    for link in collector.links:
        classify(link, page, root)
    return collector.links, ""


def audit(root: Path, excludes: Sequence[str]) -> Dict[str, Any]:
    """Resolve every icon link and return the report dict (no findings text)."""
    pages = find_pages(root, excludes)
    root_ico = root / "favicon.ico"
    # absent .ico is NOT usable: image_state reports ("missing") for it, which
    # is exactly what makes an iconless page's automatic request a 404 (F2).
    root_ico_usable, root_ico_state = image_state(root_ico)

    findings: List[Dict[str, str]] = []
    links: List[IconLink] = []
    per_page: Dict[str, List[str]] = {}
    rel_counts: Dict[str, int] = {}
    skipped: List[Dict[str, str]] = []
    linked_root_ico = False

    def add(code: str, page: str, link: Optional[IconLink], detail: str) -> None:
        findings.append({
            "code": code,
            "law": LAWS[code],
            "severity": "error" if code in ERROR_CODES else "advisory",
            "page": page,
            "line": str(link.lineno) if link else "",
            "rel": link.rel if link else "",
            "ref": link.href if link else "",
            "detail": detail,
        })

    for page in pages:
        rel = page.relative_to(root).as_posix()
        try:
            page_links, note = scan_page(root, page, excludes)
        except SfwViolation:
            raise
        if note:
            skipped.append({"page": rel, "reason": note})
            continue
        links.extend(page_links)
        # An empty/absent href is the same failure as a missing file: the UA
        # keeps no usable candidate and falls back to the automatic request.
        local = [x for x in page_links if x.kind in ("local", "empty")]
        per_page[rel] = [x.identity()[0] + "|" + x.identity()[1]
                         for x in page_links]

        for link in page_links:
            rel_counts[link.rel] = rel_counts.get(link.rel, 0) + 1

        for link in local:
            if link.kind == "empty":
                add("F1", rel, link,
                    f'{link.describe()} -> empty href (no candidate to select)')
                continue
            assert link.target is not None
            if not _stays_inside(link.target, root):
                add("F3", rel, link,
                    f'{link.describe()} escapes {root.name}/ (deploy root)')
                continue
            if _same(link.target, root_ico) and root_ico.is_file():
                linked_root_ico = True
            usable, why = image_state(link.target)
            if not usable:
                add("F1", rel, link, f"{link.describe()} -> {why}")

        seen: Dict[Tuple[str, str], int] = {}
        for link in page_links:
            key = link.identity()
            seen[key] = seen.get(key, 0) + 1
            if seen[key] == 2:
                add("F4", rel, link,
                    f"{link.describe()} declared more than once on this page")

        if not page_links and not root_ico_usable:
            why2 = ("no favicon.ico at the served root, so the automatic "
                    "/favicon.ico request 404s" if not root_ico.is_file() else
                    f"the only fallback, favicon.ico, is not a usable image "
                    f"({root_ico_state}), so the automatic request renders nothing")
            add("F2", rel, None, f"no icon relation declared and {why2}")

    if root_ico.is_file() and not linked_root_ico:
        add("F5", "<site>", None,
            f"favicon.ico exists at the served root "
            f"(state: {root_ico_state or 'image'}) but no page declares an "
            "icon relation pointing at it; only the automatic request reaches it")

    counts = {"errors": 0, "advisories": 0}
    code_counts: Dict[str, int] = {}
    law_counts: Dict[str, int] = {}
    for f in findings:
        bucket = "errors" if f["severity"] == "error" else "advisories"
        counts[bucket] += 1
        code_counts[f["code"]] = code_counts.get(f["code"], 0) + 1
        law_counts[f["law"]] = law_counts.get(f["law"], 0) + 1

    by_page: Dict[str, int] = {}
    for f in findings:
        by_page[f["page"]] = by_page.get(f["page"], 0) + 1

    return {
        "schema": SCHEMA,
        "root": root.as_posix(),
        "pages_scanned": len(pages),
        "pages_skipped": skipped,
        "icon_links": len(links),
        "icon_links_local": sum(1 for x in links if x.kind == "local"),
        "icon_links_remote": sum(1 for x in links if x.kind == "remote"),
        "icon_links_inline": sum(1 for x in links if x.kind == "inline"),
        "icon_links_empty_href": sum(1 for x in links if x.kind == "empty"),
        "rel_counts": dict(sorted(rel_counts.items())),
        "root_favicon_ico": ("absent" if not root_ico.is_file()
                             else ("image" if root_ico_usable
                                   else f"present but {root_ico_state}")),
        "pages_with_icon_link": len([v for v in per_page.values() if v]),
        "pages_without_icon_link": len(pages) - len(skipped)
        - len([v for v in per_page.values() if v]),
        "errors": counts["errors"],
        "advisories": counts["advisories"],
        "finding_codes": dict(sorted(law_counts.items())),
        "code_counts": dict(sorted(code_counts.items())),
        "findings_by_page": dict(sorted(by_page.items(),
                                        key=lambda kv: (-kv[1], kv[0]))),
        "findings": findings,
    }


def _same(a: Path, b: Path) -> bool:
    try:
        return a.resolve(strict=False) == b.resolve(strict=False)
    except OSError:
        return a.as_posix() == b.as_posix()


# -------------------------------------------------------------------- output

def _cell(value: str) -> str:
    """Markdown-table-safe: escape pipes, collapse newlines."""
    return (value or "").replace("|", "\\|").replace("\n", " ")


def render_markdown(rep: Dict[str, Any], strict: bool) -> str:
    lines: List[str] = []
    push = lines.append
    push("# Favicon link parity report")
    push("")
    push(f"Schema: `{rep['schema']}`  ")
    push(f"Root: `{rep['root']}`  ")
    push(f"Pages scanned: {rep['pages_scanned']}  ")
    push(f"Icon links found: {rep['icon_links']} "
         f"(local {rep['icon_links_local']}, remote {rep['icon_links_remote']}, "
         f"inline {rep['icon_links_inline']}, empty {rep['icon_links_empty_href']})")
    push("")
    push("## Summary")
    push("")
    push("|measure|value|")
    push("|---|---|")
    push(f"|errors (F1-F3)|{rep['errors']}|")
    push(f"|advisories (F4-F5)|{rep['advisories']}|")
    push(f"|pages with at least one icon link|{rep['pages_with_icon_link']}|")
    push(f"|pages with no icon link at all|{rep['pages_without_icon_link']}|")
    push(f"|served-root `favicon.ico`|{rep['root_favicon_ico']}|")
    push(f"|advisories treated as errors|{'yes (--strict-advisories)' if strict else 'no'}|")
    push("")
    push("## What this gate owns")
    push("")
    push("`F1` a local icon reference that is not a usable image on disk")
    push("(`missing` / `empty` / `not_image`); `F2` a page with no icon relation")
    push("when the served root has no `favicon.ico` to answer the browser's")
    push("automatic request; `F3` a local reference that escapes the deploy")
    push("root. `F4` duplicate declaration on one page and `F5` an unlinked")
    push("root `favicon.ico` are advisory. Manifest parsing, `type`/`sizes`")
    push("syntax and site-level set agreement belong to")
    push("`check_icon_manifest_parity.py` (W106) and are not re-derived here.")
    push("")
    push("## Findings by law")
    push("")
    if rep["finding_codes"]:
        push("|law|code|findings|")
        push("|---|---|---|")
        for law, count in rep["finding_codes"].items():
            code = next((c for c, n in LAWS.items() if n == law), "?")
            push(f"|`{law}`|`{code}`|{count}|")
    else:
        push("No findings.")
    push("")
    if rep["rel_counts"]:
        push("## Relations declared")
        push("")
        push("|rel|count|")
        push("|---|---|")
        for rel, count in rep["rel_counts"].items():
            push(f"|`{rel}`|{count}|")
        push("")
    if rep["pages_skipped"]:
        push("## Pages skipped")
        push("")
        for row in rep["pages_skipped"]:
            push(f"- `{row['page']}` — {row['reason']}")
        push("")
    if rep["findings"]:
        push("## Errors")
        push("")
        push("|code|page|line|reference|detail|")
        push("|---|---|---|---|---|")
        for f in rep["findings"]:
            if f["severity"] != "error":
                continue
            push(f"|`{f['code']}`|`{f['page']}`|{f['line'] or '-'}|"
                 f"`{_cell(f['ref']) or '-'}`|{_cell(f['detail'])}|")
        push("")
        advisories = [f for f in rep["findings"] if f["severity"] == "advisory"]
        if advisories:
            push("## Advisories")
            push("")
            push("|code|page|line|reference|detail|")
            push("|---|---|---|---|---|")
            for f in advisories:
                push(f"|`{f['code']}`|`{f['page']}`|{f['line'] or '-'}|"
                     f"`{_cell(f['ref']) or '-'}`|{_cell(f['detail'])}|")
            push("")
        if rep["findings_by_page"]:
            push("## Pages by finding count")
            push("")
            push("|page|findings|")
            push("|---|---|")
            for page, count in rep["findings_by_page"].items():
                push(f"|`{page}`|{count}|")
            push("")
    push("## Verdict")
    push("")
    if rep["errors"] == 0 and rep["advisories"] == 0:
        push("Clean: every icon link resolves to an image on disk and every page")
        push("is covered by a declaration or a root `favicon.ico`.")
    elif rep["errors"] == 0:
        push(f"No errors. {rep['advisories']} advisory finding(s)"
             + (" — promoted to failures by `--strict-advisories`."
                if strict else "; rc stays 0."))
    else:
        err_pages = {f["page"] for f in rep["findings"]
                     if f["severity"] == "error"}
        push(f"{rep['errors']} error finding(s) across "
             f"{len(err_pages)} page(s).")
    push("")
    return "\n".join(lines)


def emit(text: str, out: Optional[Path]) -> None:
    if out is None:
        sys.stdout.write(text)
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="favicon_link_parity_cli.py",
        description="Check that local HTML icon links resolve to image assets.")
    ap.add_argument("--root", default=DEFAULT_ROOT,
                    help=f"HTML tree to audit, also the deploy root (default {DEFAULT_ROOT})")
    ap.add_argument("--exclude", action="append", default=[], metavar="GLOB",
                    help="glob matched against the root-relative page path (repeatable)")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="treat F4/F5 as rc-1 failures")
    ap.add_argument("--json", action="store_true",
                    help="print the JSON report to stdout instead of Markdown")
    ap.add_argument("--md-out", metavar="FILE", help="write the Markdown report here")
    ap.add_argument("--json-out", metavar="FILE", help="write the JSON report here")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        sys.stderr.write(f"error: --root is not a directory: {args.root}\n")
        return 2
    try:
        root = root.resolve()
    except OSError as exc:
        sys.stderr.write(f"error: cannot resolve --root: {exc}\n")
        return 2

    outs: List[Tuple[str, Path]] = []
    for flag, value in (("--md-out", args.md_out), ("--json-out", args.json_out)):
        if not value:
            continue
        path = Path(value)
        if _is_within(path, root):
            sys.stderr.write(
                f"error: {flag} must not write inside --root ({root.name}/): {value}\n")
            return 2
        outs.append((flag, path))

    try:
        rep = audit(root, args.exclude)
    except SfwViolation as exc:
        sys.stderr.write(f"SFW violation, no report written: {exc}\n")
        return 3

    rep["strict_advisories"] = bool(args.strict_advisories)
    rep["rc"] = _rc(rep, args.strict_advisories)

    payload = json.dumps(rep, indent=2, sort_keys=True) + "\n"
    if args.json:
        sys.stdout.write(payload)
    else:
        emit(render_markdown(rep, args.strict_advisories), None)
    for flag, path in outs:
        emit(payload if flag == "--json-out"
             else render_markdown(rep, args.strict_advisories), path)
    return rep["rc"]


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve(strict=False).relative_to(root.resolve(strict=False))
        return True
    except (OSError, ValueError):
        return False


def _rc(rep: Dict[str, Any], strict: bool) -> int:
    if rep["errors"]:
        return 1
    if strict and rep["advisories"]:
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
