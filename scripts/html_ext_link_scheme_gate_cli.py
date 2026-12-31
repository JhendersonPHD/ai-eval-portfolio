#!/usr/bin/env python3
"""html_ext_link_scheme_gate_cli.py — W310 HTML-snapshot external-link gate:
``target=_blank`` opener severance JOINED with scheme hygiene. Read-only,
pure stdlib (html.parser), offline, byte-deterministic.

WHY THIS CLI EXISTS (collision disclosed, not implied)
------------------------------------------------------
Six siblings already walk outbound links, and every one of them judges the
TWO axes INDEPENDENTLY:

  * ``scripts/link_target_rel_audit_cli.py`` — R1 ``blank_missing_noopener``
    per anchor, document order; href scheme is only an applicability
    predicate, never joined.
  * ``scripts/check_anchor_rel_noopener.py`` (W107) — N1–N6/M1–M3/J1–J2
    opener-severance over a/area/form/base + injected JS; owns the
    inert-scheme (``mailto:``/``tel:``) carve-out.
  * ``scripts/check_ext_link_rel.py`` (W337) — noopener×noreferrer PAIR
    hygiene; its own docstring: "href scheme is census, not a law".
  * ``tools/portfolio_rel_noopener_cli.py`` (W388) — declaration
    EFFECTIVENESS (does a declared guard reach the browser).
  * ``tools/check_external_link_rel.py`` (W223) — JS-injected links only.
  * ``tools/external_link_lint.py`` (W349) — X1/X2/X3 rel + ``http://``
    scheme laws, BUT by its own docstring "NO dogfood path: input pages are
    synthetic files given on the command line, never a live site scan".

Two things are owned by nobody: (a) a TREE SCANNING gate over the real
snapshot corpus that is CI-wireable (rc + deterministic json/md) — W349
ships the laws but never runs on the repo; (b) the MIXED-SHEME join — the
literally-requested "mixed-scheme" state where the SAME host is linked via
both ``http://`` and ``https://`` inside one page (an intra-page policy
contradiction: the page demonstrably knows https exists), and the COMPOUND
where one and the same anchor opens a new tab, keeps ``window.opener``, and
points at PLAINTEXT http:// — a MITM-swappable document handed a live
handle back into the portfolio (tabnabbing × insecure-transport product,
not sum). Per-anchor presence co-filing with R1 is disclosed below.

Laws (schema ``l3-portfolio/html-ext-link-scheme-gate/v1``)
-----------------------------------------------------------
  L1 blank_missing_noopener   [error]    ``<a>``/``<area>`` whose target is
     ``_blank`` (ASCII case-insensitive) and whose ``rel`` tokens lack
     ``noopener`` (case-insensitive token, W107 precedent), for fetchable
     schemes ``http``/``https`` and protocol-relative ``//`` hrefs.
     CO-FILES with link_target_rel_audit_cli R1 on purpose: this CLI is the
     snapshot-tree dogfood gate; R1 is the per-page auditor. Non-fetch
     schemes (mailto/tel/sms/...) are census A2, never L1 — W107 owns that
     error semantics.
  S1 mixed_scheme_host        [error]    within ONE page, at least one
     external host is referenced by BOTH an explicit ``http://`` and an
     explicit ``https://`` href. One finding per (page, host), lowest
     offending line. No sibling groups hrefs by host; this is the
     mixed-scheme contradiction the task names.
  S2 insecure_newtab_launch   [error]    SAME anchor fires L1 (blank, no
     noopener) AND its href is explicit ``http://``. The compound: the
     opener handle is passed to a document whose transport can be silently
     swapped. Neither R1 (scheme-blind) nor W349 X1/X3 (laws independent,
     no conjunction, synthetic-only) files this pair.

Advisories (rc-neutral unless ``--strict-advisories``)
------------------------------------------------------
  A1 protocol_relative_href   ``//host`` href: scheme inherited from the
     page at load time; counted so an upgrade sweep knows the residue
     (W349 X4 census, here per-anchor with line).
  A2 nonfetch_scheme_blank    ``mailto:``/``tel:``/``sms:``/``callto:``
     with target=_blank: rel attributes are inert there (W107 M-law
     semantics), census only.

Usage:
    html_ext_link_scheme_gate_cli.py [--root DIR]... [--include GLOB]...
        [--exclude GLOB]... [--strict-advisories] [--json]
        [--md-out F.md] [--json-out F.json] [--quiet]

Exit codes: 0 clean | 1 findings (errors, or advisories under --strict) |
2 usage (no root is a directory) | 3 protected-tree path refused (nothing
read, path NOT echoed) or banned explicit vocabulary in a scanned path or
page (nothing written).
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/html-ext-link-scheme-gate/v1"
TOOL = "html_ext_link_scheme_gate_cli.py"
DEFAULT_ROOT = Path(__file__).resolve().parents[1] / "site"

BANNED = (Path("/home/jonathon/ZWork"), Path("/home/jonathon/Probate"),
          Path("/mnt/backup"))

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})

FETCHABLE = ("http", "https")
NONFETCH = frozenset({"mailto", "tel", "sms", "callto"})
LINK_TAGS = ("a", "area")

_WORD_RE = re.compile(r"[a-z]+")
_SCHEME_RE = re.compile(r"^([a-z][a-z0-9+.-]*):", re.I)


class ProtectedRootError(RuntimeError):
    """A --root resolves onto a banned tree; path never echoed."""


class SfwViolation(RuntimeError):
    """Banned explicit vocabulary in a scanned path or page body."""


def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


def _on_banned(p: Path) -> bool:
    s = p.as_posix()
    return any(s == b.as_posix() or s.startswith(b.as_posix() + "/")
               for b in BANNED)


def classify_href(href: str) -> Tuple[str, str]:
    """-> (kind, host_or_scheme). kind: fetch|proto|nonfetch|relative|bad.
    fetch -> host; proto -> host; nonfetch -> scheme; else ''."""
    v = href.strip()
    if not v or v.startswith("#"):
        return "relative", ""
    if v.lower().startswith("//"):
        host = urlparse("https:" + v).netloc.lower()
        return ("proto", host) if host else ("relative", "")
    m = _SCHEME_RE.match(v)
    if not m:
        return "relative", ""
    scheme = m.group(1).lower()
    if scheme in FETCHABLE:
        host = urlparse(v).netloc.lower()
        return ("fetch", host) if host else ("bad", "")
    if scheme in NONFETCH:
        return "nonfetch", scheme
    return ("bad", scheme)


class LinkCollector(HTMLParser):
    """Document-order <a>/<area> records: line, target, rel, href."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: List[Dict[str, str]] = []

    def handle_starttag(self, tag: str,
                        attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag not in LINK_TAGS:
            return
        rec: Dict[str, str] = {"line": str(self.getpos()[0])}
        for k, v in attrs:
            kk = k.lower()
            if kk in ("href", "target", "rel"):
                rec[kk] = (v or "").strip()
        self.links.append(rec)


def judge_page(rel: str, text: str) -> List[dict]:
    parser = LinkCollector()
    try:
        parser.feed(text)
        parser.close()
    except Exception:
        return [{"file": rel, "law": "S0", "severity": "advisory",
                 "line": 1, "detail": "html.parser aborted; page skipped"}]
    findings: List[dict] = []
    http_hosts: Dict[str, int] = {}
    https_hosts: Dict[str, int] = {}
    for rec in parser.links:
        href = rec.get("href", "")
        target = rec.get("target", "")
        reltoks = {t.lower() for t in re.split(r"[\s,]+", rec.get("rel", ""))
                   if t}
        line = int(rec["line"])
        kind, key = classify_href(href)
        if kind == "proto":
            findings.append({"file": rel, "law": "A1",
                             "severity": "advisory", "line": line,
                             "detail": f"protocol-relative href // {key}"})
        if kind == "nonfetch":
            if target.lower() == "_blank":
                findings.append({"file": rel, "law": "A2",
                                 "severity": "advisory", "line": line,
                                 "detail": f"{key}: with target=_blank "
                                           "(rel inert; W107 owns)"})
            continue
        if kind not in ("fetch", "proto"):
            continue
        blank = target.lower() == "_blank"
        explicit_http = kind == "fetch" and href.strip().lower().startswith(
            "http:")
        if kind == "fetch":
            (http_hosts if explicit_http else https_hosts).setdefault(
                key, line)
        if blank and "noopener" not in reltoks:
            findings.append({"file": rel, "law": "L1", "severity": "error",
                             "line": line,
                             "detail": (f"target=_blank without noopener "
                                        f"(rel={rec.get('rel', '')!r})")})
            if explicit_http:
                findings.append({"file": rel, "law": "S2",
                                 "severity": "error", "line": line,
                                 "detail": "same anchor is plaintext http:// "
                                           "with live window.opener"})
    for host in sorted(set(http_hosts) & set(https_hosts)):
        line = min(http_hosts[host], https_hosts[host])
        findings.append({"file": rel, "law": "S1", "severity": "error",
                         "line": line,
                         "detail": f"host {host} linked via BOTH http:// and "
                                   f"https:// in one page"})
    findings.sort(key=lambda f: (f["line"], f["law"], f["detail"]))
    return findings


def iter_html(root: Path, includes: List[str],
              excludes: List[str]) -> List[Path]:
    out = []
    for p in root.rglob("*.html"):
        if any(part.startswith(".") for part in p.relative_to(root).parts):
            continue
        rel = p.relative_to(root).as_posix()
        if includes and not any(fnmatch.fnmatch(rel, g) for g in includes):
            continue
        if any(fnmatch.fnmatch(rel, g) for g in excludes):
            continue
        out.append(p)
    return sorted(out, key=lambda p: p.relative_to(root).as_posix())


def audit_roots(roots: List[Path], includes: List[str],
                excludes: List[str]) -> Dict[str, Any]:
    files = 0
    findings: List[dict] = []
    rel_roots: List[str] = []
    tree_http: set = set()
    tree_https: set = set()
    for root in roots:
        rel_roots.append(root.name if root != root.parent else root.as_posix())
        for fp in iter_html(root, includes, excludes):
            rel = fp.relative_to(root).as_posix()
            where = (f"{rel_roots[-1]}/{rel}" if len(roots) > 1 else rel)
            if _on_banned(fp):
                raise ProtectedRootError()
            hit = sfw_scan(where)
            if hit:
                raise SfwViolation(f"banned token {hit!r} in scanned path")
            try:
                text = fp.read_text(encoding="utf-8", errors="replace")
            except OSError:
                text = ""
            hit = sfw_scan(text)
            if hit:
                raise SfwViolation(f"banned token {hit!r} in page {rel}")
            files += 1
            findings.extend(judge_page(where, text))
            for m in re.finditer(r"""href\s*=\s*["']\s*(https?)://([^/"'>\s]+)""",
                                 text, re.I):
                (tree_http if m.group(1).lower() == "http"
                 else tree_https).add(m.group(2).lower())
    findings.sort(key=lambda f: (f["file"], f["line"], f["law"]))
    by_law = {k: sum(1 for f in findings if f["law"] == k)
              for k in ("L1", "S0", "S1", "S2", "A1", "A2")}
    return {
        "schema": SCHEMA, "tool": TOOL,
        "roots": rel_roots,
        "summary": {
            "pages": files,
            "errors": sum(1 for f in findings if f["severity"] == "error"),
            "advisories": sum(1 for f in findings
                              if f["severity"] == "advisory"),
            "by_law": by_law,
            "tree_mixed_scheme_hosts": sorted(tree_http & tree_https),
        },
        "findings": findings,
    }


def render_md(rep: Dict[str, Any]) -> str:
    s = rep["summary"]
    lines = [
        f"# HTML external-link scheme gate ({TOOL}, W310)",
        "",
        f"roots: {', '.join(rep['roots'])} | pages: {s['pages']} | "
        f"errors: {s['errors']} | advisories: {s['advisories']}",
        "",
        "| law | name | count |",
        "|---|---|---|",
    ]
    names = {"L1": "blank_missing_noopener", "S0": "parser_abort_skipped",
             "S1": "mixed_scheme_host", "S2": "insecure_newtab_launch",
             "A1": "protocol_relative_href",
             "A2": "nonfetch_scheme_blank"}
    for k in names:
        lines.append(f"| {k} | {names[k]} | {s['by_law'][k]} |")
    mixed = s["tree_mixed_scheme_hosts"]
    lines += ["", f"tree mixed-scheme hosts: "
              f"{', '.join(mixed) if mixed else '(none)'}",
              "", "| file | line | law | detail |", "|---|---|---|---|"]
    for f in rep["findings"]:
        det = f["detail"].replace("|", "\\|")
        lines.append(f"| {f['file']} | {f['line']} | {f['law']} | {det} |")
    if not rep["findings"]:
        lines.append("| - | - | - | clean |")
    lines.append("")
    return "\n".join(lines)


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".w310-",
                               suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp, str(path))
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL,
        description="HTML snapshot gate: target=_blank opener severance "
                    "joined with mixed/insecure scheme")
    ap.add_argument("--root", type=str, action="append", default=None,
                    help="directory to scan for *.html (repeatable; "
                         "default: site/)")
    ap.add_argument("--include", action="append", default=[])
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true", help="JSON to stdout")
    ap.add_argument("--md-out", type=str, default=None)
    ap.add_argument("--json-out", type=str, default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    raw_roots = args.root if args.root else [str(DEFAULT_ROOT)]
    roots: List[Path] = []
    for r in raw_roots:
        p = Path(r)
        if _on_banned(p.resolve()) or _on_banned(p):
            print("ERROR: protected-tree path refused (nothing read)",
                  file=sys.stderr)
            return 3
        roots.append(p)
    roots = [p for p in roots if p.is_dir()]
    if not roots:
        print("ERROR: no scan root is a directory", file=sys.stderr)
        return 2

    try:
        rep = audit_roots(roots, args.include, args.exclude)
    except ProtectedRootError:
        print("ERROR: protected-tree path refused (nothing read)",
              file=sys.stderr)
        return 3
    except SfwViolation as e:
        print(f"SFW LAW VIOLATION (nothing written): {e}", file=sys.stderr)
        return 3

    s = rep["summary"]
    rc = 1 if s["errors"] or (args.strict_advisories and s["advisories"]) else 0
    js = json.dumps(rep, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    if args.json_out:
        atomic_write(Path(args.json_out), js)
    if args.md_out:
        atomic_write(Path(args.md_out), render_md(rep))
    if args.json:
        sys.stdout.write(js)
    elif not args.quiet and args.md_out is None:
        sys.stdout.write(render_md(rep))
    if not args.quiet and rc:
        print(f"GATE rc={rc}: errors={s['errors']} "
              f"advisories={s['advisories']}", file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
