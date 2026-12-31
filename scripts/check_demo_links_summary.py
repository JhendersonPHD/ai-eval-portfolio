#!/usr/bin/env python3
"""check_demo_links_summary.py — case-study demo/repo href health summary.

Wave 428 (ft5_l3_jobhunt_outreach_packs lane; PORTFOLIO-VIDEO-OVERHAUL-SPEC-
2026-12-22.md: "30s visual explainer videos for remaining projects/studies,
VideoObject JSON-LD parity, Core Web Vitals & Playwright QA").

Sibling of check_video_explainer_parity.py (W425): same two case-study
surfaces, but for the DEMO/REPO hyperlink layer instead of the video layer.

Surfaces scanned (defaults, zero clock):
  - site/case-studies/*.html  -> ``<a href>`` anchors only (canonical-domain
    URLs live in ``<link rel=canonical>`` / ``<meta>`` tags, never anchors,
    so they are out of scope by construction).
  - case-studies/*.md         -> inline markdown links + images
    ``![alt](src)`` (the live corpus has zero reference-style link
    definitions — grep-proven 2026-12-24).

Every href is classified REPO (github.com host) or DEMO (everything else)
and checked against four laws (pinned by
tests/test_wave428_demo_links_summary_pins.py):

  - REPO_FORMAT_LAW: the canonical repo href is
    ``https://github.com/JhendersonPHD/ai-eval-portfolio/(blob|tree)/main/<path>``
    (the documented ``/username/repo/blob/main/path`` GitHub URL shape).
    Violations: ``repo_scheme`` (not https), ``repo_host`` (not github.com),
    ``repo_owner`` (owner/repo mismatch, case-sensitive), ``repo_branch``
    (not main), ``repo_shape`` (neither blob nor tree — releases, bare repo).
  - REPO_DISK_LAW: for canonical-owner blob/tree hrefs, ``blob/main/<path>``
    must be a FILE and ``tree/main/<path>`` a DIR under the repo root
    (``#fragment`` and ``?query`` stripped before mapping)
    -> else ``repo_asset_missing``.
  - DEMO_FORMAT_LAW: the canonical demo href is a bare relative path.
    Violations: ``demo_absolute`` (leading ``/``), ``demo_dot_slash``
    (leading ``./``), ``demo_scheme`` (any scheme: external site, mailto,
    protocol-relative ``//``), ``demo_empty`` (empty/whitespace href).
  - DEMO_DISK_LAW: a canonically-formatted relative href must resolve to an
    existing file OR dir next to its page (``#fragment`` and ``?query``
    stripped; pure ``#fragment`` in-page anchors skip the disk law —
    fragment EXISTENCE is check_fragment_targets.py's law, never this
    CLI's) -> else ``demo_asset_missing``.

Findings carry (page, line, href, class, kind, detail); page paths are
repo-relative (leak hygiene).

Exit codes (W343/W259 fail-closed convention): 0 = clean, 1 = findings,
2 = InputLaw (repo root missing/not a dir, explicit page missing or not a
file, unreadable page, zero pages on both surfaces).

Pure stdlib, read-only, deterministic: findings sorted by
(page, line, href, kind); no clock; byte-identical across runs.

Usage::

    python3 scripts/check_demo_links_summary.py                  # MD summary
    python3 scripts/check_demo_links_summary.py --json           # JSON
    python3 scripts/check_demo_links_summary.py --html a.html --md b.md
    python3 scripts/check_demo_links_summary.py --repo /path/to/repo
    python3 scripts/check_demo_links_summary.py --md-out r.md --json-out r.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlsplit

REPO = Path(__file__).resolve().parent.parent

OUT_SCHEMA = "ai-eval-portfolio/demo-links-summary/v1"
DEFAULT_HTML_GLOB = "site/case-studies/*.html"
DEFAULT_MD_GLOB = "case-studies/*.md"

REPO_HOST = "github.com"
REPO_OWNER = "JhendersonPHD"
REPO_NAME = "ai-eval-portfolio"
REPO_BRANCH = "main"

_KINDS = ("repo_scheme", "repo_host", "repo_owner", "repo_branch",
          "repo_shape", "repo_asset_missing",
          "demo_absolute", "demo_dot_slash", "demo_scheme", "demo_empty",
          "demo_asset_missing")

# <a ... href="..."> or <a ... href='...'> (anchors only; <link>/<meta> out).
_ANCHOR_RE = re.compile(
    r'<a\b[^>]*?\bhref\s*=\s*(?:"([^"]*)"|\'([^\']*)\')', re.I)
# Inline markdown links + images, optional <...> wrap and optional "title".
_MD_LINK_RE = re.compile(
    r'!?\[[^\]]*\]\(\s*(<[^>]*>|[^)\s]+)(?:\s+"[^"]*")?\s*\)')
_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:")

_GITHUB_HOSTS = ("github.com", "www.github.com")


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _rel(page: Path, repo: Path) -> str:
    try:
        return str(page.relative_to(repo))
    except ValueError:
        return str(page)


def classify(href: str) -> str:
    """``'repo'`` for github.com hosts, ``'demo'`` for everything else."""
    if href.startswith("//"):
        host = href[2:].split("/", 1)[0].lower()
        return "repo" if host in _GITHUB_HOSTS else "demo"
    if _SCHEME_RE.match(href):
        host = (urlsplit(href).hostname or "").lower()
        return "repo" if host in _GITHUB_HOSTS else "demo"
    return "demo"


def check_repo(href: str, repo: Path) -> List[Dict[str, str]]:
    """REPO_FORMAT_LAW + REPO_DISK_LAW for one github.com href."""
    out: List[Dict[str, str]] = []
    parts = urlsplit(href)
    if parts.scheme != "https":
        out.append({"kind": "repo_scheme",
                    "detail": "scheme %r != 'https'" % (parts.scheme,)})
    if (parts.hostname or "").lower() != REPO_HOST:
        out.append({"kind": "repo_host",
                    "detail": "host %r != %r" % (parts.hostname, REPO_HOST)})
    segs = [s for s in parts.path.split("/") if s]
    owner = segs[0] if len(segs) > 0 else ""
    name = segs[1] if len(segs) > 1 else ""
    kind = segs[2] if len(segs) > 2 else ""
    branch = segs[3] if len(segs) > 3 else ""
    rest = "/".join(segs[4:])
    owner_canonical = (owner, name) == (REPO_OWNER, REPO_NAME)
    if not owner_canonical:
        out.append({"kind": "repo_owner",
                    "detail": "%s/%s != %s/%s" % (owner or "?", name or "?",
                                                  REPO_OWNER, REPO_NAME)})
    if kind not in ("blob", "tree"):
        out.append({"kind": "repo_shape",
                    "detail": "segment %r not blob|tree" % (kind or "(none)",)})
    elif branch != REPO_BRANCH:
        out.append({"kind": "repo_branch",
                    "detail": "branch %r != %r" % (branch or "(none)",
                                                  REPO_BRANCH)})
    # Disk law: canonical owner + blob/tree + non-empty rest (scheme/branch
    # mismatches are format findings; the local checkout IS main).
    if owner_canonical and kind in ("blob", "tree") and rest:
        target = repo / rest
        ok = target.is_file() if kind == "blob" else target.is_dir()
        if not ok:
            out.append({"kind": "repo_asset_missing",
                        "detail": "%s %r not a %s under the repo root"
                                  % (kind, rest,
                                     "file" if kind == "blob" else "dir")})
    return out


def check_demo(href: str, page: Path) -> List[Dict[str, str]]:
    """DEMO_FORMAT_LAW + DEMO_DISK_LAW for one non-github href."""
    out: List[Dict[str, str]] = []
    if not href.strip():
        return [{"kind": "demo_empty", "detail": "empty href"}]
    if href.startswith("//") or _SCHEME_RE.match(href):
        out.append({"kind": "demo_scheme",
                    "detail": "scheme'd non-github href %r" % (href[:60],)})
    elif href.startswith("/"):
        out.append({"kind": "demo_absolute",
                    "detail": "leading '/' — canonical form is bare relative"})
    elif href.startswith("./"):
        out.append({"kind": "demo_dot_slash",
                    "detail": "leading './' — canonical form is bare relative"})
    else:
        base = href.split("#", 1)[0].split("?", 1)[0]
        if base:  # pure #fragment = in-page anchor; disk law skips
            target = (page.parent / base).resolve()
            if not target.exists():
                out.append({"kind": "demo_asset_missing",
                            "detail": "%r not on disk next to page %s"
                                      % (base, page.name)})
    return out


def check_page(page: Path, surface: str,
               repo: Path) -> Tuple[List[Dict[str, Any]], int, int]:
    """(findings, n_anchors, n_repo_anchors) for one page. InputLaw raises."""
    if not page.is_file():
        raise ValueError("page is not a file: %s" % page)
    try:
        text = page.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ValueError("unreadable page %s: %s" % (page, exc)) from exc
    if surface == "html":
        refs = [((m.group(1) if m.group(1) is not None else m.group(2)),
                 _line_of(text, m.start()))
                for m in _ANCHOR_RE.finditer(text)]
    elif surface == "md":
        refs = []
        for m in _MD_LINK_RE.finditer(text):
            href = m.group(1)
            if len(href) > 2 and href.startswith("<") and href.endswith(">"):
                href = href[1:-1]
            refs.append((href, _line_of(text, m.start())))
    else:
        raise ValueError("unknown surface %r (html|md)" % surface)
    findings: List[Dict[str, Any]] = []
    n_repo = 0
    page_key = _rel(page, repo)
    for href, line in refs:
        klass = classify(href)
        if klass == "repo":
            n_repo += 1
            law = check_repo(href, repo)
        else:
            law = check_demo(href, page)
        for f in law:
            findings.append({"page": page_key, "line": line, "href": href,
                             "class": klass, "kind": f["kind"],
                             "detail": f["detail"]})
    findings.sort(key=lambda f: (f["page"], f["line"], f["href"], f["kind"]))
    return findings, len(refs), n_repo


def scan(html_pages: List[Path], md_pages: List[Path],
         repo: Path) -> Tuple[List[List[Dict[str, Any]]], Dict[str, int]]:
    """All pages -> per-page findings (sorted) + census dict."""
    results: List[List[Dict[str, Any]]] = []
    anchors_total = 0
    anchors_repo = 0
    for page, surface in ([(p, "html") for p in html_pages]
                          + [(p, "md") for p in md_pages]):
        findings, n_a, n_r = check_page(page, surface, repo)
        results.append(findings)
        anchors_total += n_a
        anchors_repo += n_r
    results.sort(key=lambda r: [(f["page"], f["line"], f["href"], f["kind"])
                                for f in r])
    census = {"html_pages": len(html_pages), "md_pages": len(md_pages),
              "anchors_total": anchors_total, "anchors_repo": anchors_repo,
              "anchors_demo": anchors_total - anchors_repo}
    return results, census


def render_md(results: List[List[Dict[str, Any]]], pages: List[Path],
              census: Dict[str, int]) -> str:
    total = sum(len(r) for r in results)
    lines = ["# Demo-link health summary — case-study demo/repo hrefs "
             "(W428 family)", ""]
    by_kind = {k: 0 for k in _KINDS}
    for r in results:
        for f in r:
            by_kind[f["kind"]] += 1
    lines.append(
        "**Pages:** %d (%d HTML + %d MD)  ·  **Anchors:** %d "
        "(repo %d / demo %d)  ·  **Findings:** %d  ·  "
        % (len(pages), census["html_pages"], census["md_pages"],
           census["anchors_total"], census["anchors_repo"],
           census["anchors_demo"], total)
        + "  ·  ".join("**%s:** %d" % (k, by_kind[k]) for k in _KINDS))
    lines.append("")
    if not total:
        lines.append("Every case-study demo/repo href is canonically "
                     "formatted and resolves on disk.")
        lines.append("")
    else:
        lines.append("| page | line | class | kind | href | detail |")
        lines.append("|---|---|---|---|---|---|")
        for r in results:
            for f in r:
                lines.append("| %s | %d | %s | %s | %s | %s |"
                             % (f["page"], f["line"], f["class"], f["kind"],
                                f["href"], f["detail"]))
        lines.append("")
    lines.append(
        "_Laws: REPO_FORMAT_LAW (canonical "
        "https://github.com/JhendersonPHD/ai-eval-portfolio/(blob|tree)/main/<path>) / "
        "REPO_DISK_LAW (blob->file, tree->dir under the repo root; "
        "#fragment and ?query stripped) / DEMO_FORMAT_LAW (bare relative "
        "canonical; no leading / or ./; no scheme) / DEMO_DISK_LAW "
        "(relative href resolves to a file or dir next to its page; pure "
        "#fragment in-page anchors skip). Surfaces: site/case-studies/*.html "
        "<a href> anchors + case-studies/*.md inline links/images. Findings "
        "sorted by (page, line, href, kind); no clock; byte-deterministic._")
    lines.append("")
    return "\n".join(lines)


def render_json(results: List[List[Dict[str, Any]]], pages: List[Path],
                census: Dict[str, int]) -> str:
    doc = {
        "schema": OUT_SCHEMA,
        "counts": {
            "pages": len(pages),
            "html_pages": census["html_pages"],
            "md_pages": census["md_pages"],
            "anchors_total": census["anchors_total"],
            "anchors_repo": census["anchors_repo"],
            "anchors_demo": census["anchors_demo"],
            "findings": sum(len(r) for r in results),
            "by_kind": {k: sum(1 for r in results for f in r
                               if f["kind"] == k) for k in _KINDS},
        },
        "pages": [_rel(p, REPO) for p in pages],
        "violations": [f for r in results for f in r],
    }
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def _collect(explicit: Optional[List[Path]], default_glob: str,
             repo: Path) -> List[Path]:
    if explicit is not None:
        pages = []
        for p in explicit:
            if not p.is_file():
                raise ValueError("explicit page is not a file: %s" % p)
            pages.append(p)
        return sorted(set(pages), key=str)
    return sorted(repo.glob(default_glob), key=str)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Case-study demo/repo href health summary (canonical "
                    "format + on-disk laws over site/case-studies HTML and "
                    "case-studies markdown).")
    ap.add_argument("--html", type=Path, nargs="+", default=None,
                    help="explicit case-study HTML page(s); default: %s "
                         "under the repo root" % DEFAULT_HTML_GLOB)
    ap.add_argument("--md", type=Path, nargs="+", default=None,
                    help="explicit case-study markdown file(s); default: %s "
                         "under the repo root" % DEFAULT_MD_GLOB)
    ap.add_argument("--repo", type=Path, default=REPO,
                    help="repo root that blob/tree hrefs resolve against "
                         "(default: this script's parent)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out", type=Path, default=None)
    ap.add_argument("--json-out", type=Path, default=None)
    args = ap.parse_args(argv)

    if not args.repo.is_dir():
        print("InputLaw: repo root is not a directory: %s" % args.repo,
              file=sys.stderr)
        return 2
    try:
        html_pages = _collect(args.html, DEFAULT_HTML_GLOB, args.repo)
        md_pages = _collect(args.md, DEFAULT_MD_GLOB, args.repo)
    except ValueError as exc:
        print("InputLaw: %s" % exc, file=sys.stderr)
        return 2
    if not html_pages and not md_pages:
        print("InputLaw: no pages match %s + %s under %s"
              % (DEFAULT_HTML_GLOB, DEFAULT_MD_GLOB, args.repo),
              file=sys.stderr)
        return 2

    results, census = scan(html_pages, md_pages, args.repo)
    pages = html_pages + md_pages

    if args.md_out:
        args.md_out.write_text(render_md(results, pages, census),
                               encoding="utf-8")
    if args.json_out:
        args.json_out.write_text(render_json(results, pages, census),
                                 encoding="utf-8")
    if args.md_out or args.json_out:
        total = sum(len(r) for r in results)
        print("wrote outputs (%d findings)" % total)
    else:
        print(render_json(results, pages, census) if args.json
              else render_md(results, pages, census), end="")
    return 1 if any(results) else 0


if __name__ == "__main__":
    sys.exit(main())