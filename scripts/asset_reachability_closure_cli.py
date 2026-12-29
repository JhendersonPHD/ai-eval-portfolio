#!/usr/bin/env python3
"""asset_reachability_closure_cli.py — transitive static-asset reachability
auditor (W481, mm4_ci_portfolio lane).

WHY THIS IS NOT A DUPLICATE (divergence mapped before writing):
  portfolio_asset_orphan_cli.py (W260) owns the BASENAME axis: any `x.mp4`
      token anywhere in repo-wide .html/.md/.json/.js marks x.mp4 referenced.
  portfolio_media_orphan_cli.py (W131) owns the MEDIA-root PATH axis:
      path-resolution over an html/css/js/json/xml corpus + a basename
      superset; M1 requires BOTH unreferenced.
  check_asset_refs.py (W265) owns CACHE-BUST consistency on <link>/<script>.
  Measured gap: none of them computes the TRANSITIVE CLOSURE. A stylesheet
  that no page links, or an image referenced only inside such a stylesheet,
  reads as "referenced" to W260/W131 forever — the bytes ship, the render
  never happens. That island-closure question is what a deploy actually
  carries, and no tool in the tree prints it. This CLI is the closure axis:
  BFS from entry HTML pages through HTML refs -> CSS (@import, url()) -> JS
  (imports + string literals), single-hop by design (a JS-computed asset
  path is not statically derivable; island CSS/JS still seed the queue for
  their own url() refs, so a CSS->CSS @import chain is NOT mistaken for an
  island).

Read-only, stdlib-only, zero clock, byte-deterministic output. It REPORTS;
it NEVER removes.

LAWS (pinned in tests/test_wave481_asset_reachability_closure_cli.py):
  A1 asset_unreachable  — asset file under --root(s) reachable from NO entry
                          page (full closure) AND referenced by NO island
                          file -> finding (rc 1).
  A2 asset_island_only  — asset unreached, but referenced by an unreached
                          CSS/JS island -> ADVISORY (deleting the island
                          makes it A1; rc-neutral).
  A3 asset_in_derelict  — asset under a dir matching --derelict (default
                          archive/) and unreached -> finding (rc 1), reported
                          per-directory for reclaim.
  C1 island_stylesheet  — .css/.js under --code-roots (default site/) with no
                          inbound edge from the reached set -> finding (rc 1).
  C2 island_derelict    — island whose rel path contains a --derelict
                          component -> ADVISORY (intentionally parked;
                          rc-neutral).

No dead-reference law: path-resolved references into the media roots that
miss the file are portfolio_media_orphan_cli.py (W131) M2's axis, and JS
string literals (blob:, runtime-computed fetch paths) are not statically
resolvable, so a closure-only tool must not claim 404s from them.

Exit codes: 0 clean / 1 findings (A1|A3|C1) / 2 InputLaw (bad --root,
zero entry pages).

Usage:
  python3 scripts/asset_reachability_closure_cli.py                 # text
  python3 scripts/asset_reachability_closure_cli.py --json
  python3 scripts/asset_reachability_closure_cli.py --md-out r.md --json-out r.json
  python3 scripts/asset_reachability_closure_cli.py --root site --root media \
      --entry site/index.html --strict-advisories --verbose
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import deque
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import unquote, urlsplit

REPO = Path(__file__).resolve().parent.parent
SCHEMA = "l3-portfolio/asset-reachability-closure/v1"

ASSET_EXTS = ("css", "js", "png", "jpg", "jpeg", "webp", "avif", "gif",
              "svg", "ico", "mp4", "webm", "mov", "mkv", "avi", "woff",
              "woff2", "ttf", "otf", "vtt", "srt", "json", "wasm", "mjs")
ASSET_EXTS_DOTTED = tuple("." + e for e in ASSET_EXTS)
ENTRY_EXTS = (".html", ".htm")
CODE_EXTS = (".css", ".js")

# Reference extraction ------------------------------------------------------------
ATTR_SRC_RE = re.compile(
    r"<[a-zA-Z][^>]*?\b(?:src|href|poster|content|data-src|data-main|srcset|"
    r"xlink:href)\s*=\s*[\"']([^\"']*)[\"']", re.IGNORECASE)
SRCSET_RE = re.compile(r"\bsrcset\s*=\s*[\"']([^\"']*)[\"']", re.IGNORECASE)
CSS_IMPORT_RE = re.compile(
    r"@import\s+(?:url\()?\s*[\"']([^\"']+?)[\"']", re.IGNORECASE)
CSS_URL_RE = re.compile(r"url\(\s*[\"']?([^\"')]+?)[\"']?\s*\)", re.IGNORECASE)
JS_URL_RE = re.compile(r"url\(\s*[\"']?([^\"')]+?)[\"']?\s*\)",
                       re.IGNORECASE)
JS_STR_RE = re.compile(r"[\"']([^\"'\n]{1,255}?)[\"']")
COMMENT_STRIP_RE = re.compile(r"/\*.*?\*/", re.DOTALL)

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".pytest_cache",
             ".pytest-tmp", ".ruff_cache", ".deepeval", ".venv", "venv",
             "build", "dist", ".egg-info"}


def is_skip(name: str) -> bool:
    return name in SKIP_DIRS or name.endswith(".egg-info") or name.startswith(".")


def strip_frag_query(ref: str) -> str:
    """Reduce a raw attribute/URL token to a comparable path, or ''.

    Deliberately CONSERVATIVE toward false orphans: scheme-relative and
    host-qualified references are NOT discarded. A deployed
    `og:image https://jonathonhendersonphd.com/media/x.webp` and a
    site-root-absolute `href="/media/x.png"` are real edges against files in
    the census, so dropping them would manufacture an A1 on a live asset.
    Only data:/mailto:/tel:/blob: and pure fragments yield ''. A token
    containing whitespace or exceeding 2048 chars yields '' too: HTML
    references never legally contain a raw space (it is %20), which is what
    keeps <meta name="description" content="…prose…"> from being treated as
    a path and stat()-ed by the BFS (ENAMETOOLONG on the live corpus).
    """
    ref = ref.strip()
    if not ref:
        return ""
    if len(ref) > 2048 or any(c.isspace() for c in ref):
        return ""
    NON_PATH_SCHEMES = ("data", "mailto", "tel", "blob", "about", "javascript")
    try:
        parts = urlsplit(ref)
    except ValueError:
        return ""
    if parts.scheme.lower() in NON_PATH_SCHEMES:
        return ""
    path = parts.path
    if not path:
        return ""
    path = unquote(path).replace("\\", "/")
    return path if path.startswith("/") else path.lstrip("/")


def resolve_ref(origin: Path, ref: str, roots: List[Path]) -> List[Path]:
    """Candidate absolute paths for `ref` as seen from `origin`'s dir.

    Three resolution modes, all needed because a static site mixes them:
      * PAGE-RELATIVE (HTML/CSS spec) — the primary candidate.
      * DEPLOYED-ROOT-RELATIVE — a ref with a leading `/` or the path part
        of a host-qualified absolute URL (`https://jonathonhendersonphd.com/
        media/social/og/x.png` in an og:image) is served from the deployed
        root, so it resolves under each --root. Without this, every og:image
        on the site is manufactured as an A1 orphan on a live file.
      * ROOT-NAME-RELATIVE — a ref whose leading component names one of
        --root (`media/x.png` in a repo-local manifest) resolves under THAT
        root with the component consumed.
    A `../x` chain is lifted before matching. Returns only candidates
    inside a root; existence is NOT required (BFS tests it).
    """
    ref = ref.replace("\\", "/")
    base_dir = origin.parent
    cands: List[Path] = []
    if not ref.startswith("/"):
        cands.append((base_dir / ref).resolve())
    bare = ref.lstrip("/")
    while bare.startswith("../"):
        bare = bare[3:]
    for r in roots:
        cands.append((r / bare).resolve())
    for r in roots:
        name = r.name
        if bare == name or bare.startswith(name + "/"):
            cands.append((r / bare[len(name):].lstrip("/")).resolve())
    out: List[Path] = []
    for c in cands:
        if any(_inside(c, r) for r in roots):
            out.append(c)
    return out


def _inside(p: Path, root: Path) -> bool:
    try:
        p.relative_to(root)
        return True
    except ValueError:
        return False


def refs_from_html(text: str) -> List[str]:
    raw: List[str] = []
    for m in ATTR_SRC_RE.finditer(text):
        raw.append(m.group(1))
    for m in SRCSET_RE.finditer(text):
        for cand in m.group(1).split(","):
            raw.append(cand.split()[0] if cand.split() else "")
    # inline <style> blocks: url() + @import inside HTML
    for m in re.finditer(r"<style\b[^>]*>(.*?)</style>", text,
                         re.IGNORECASE | re.DOTALL):
        raw.extend(css_refs(m.group(1)))
    return [r for r in (strip_frag_query(x) for x in raw) if r]


def css_refs(text: str) -> List[str]:
    text = COMMENT_STRIP_RE.sub("", text)
    raw = [m.group(1) for m in CSS_IMPORT_RE.finditer(text)]
    raw += [m.group(1) for m in CSS_URL_RE.finditer(text)]
    return [r for r in (strip_frag_query(x) for x in raw) if r]


def js_refs(text: str) -> List[str]:
    text = COMMENT_STRIP_RE.sub("", text)
    raw = [m.group(1) for m in JS_URL_RE.finditer(text)]
    for m in JS_STR_RE.finditer(text):
        s = m.group(1)
        if "." in s and re.search(r"\.(?:png|jpe?g|webp|avif|gif|svg|ico|"
                                  r"mp4|webm|mov|mkv|avi|woff2?|ttf|otf|vtt|"
                                  r"srt|css|js|json|wasm|mjs)$", s,
                                  re.IGNORECASE) and " " not in s:
            raw.append(s)
    return [r for r in (strip_frag_query(x) for x in raw) if r]


def extract_refs(path: Path) -> List[str]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    ext = path.suffix.lower()
    if ext in ENTRY_EXTS:
        return refs_from_html(text)
    if ext == ".css":
        return css_refs(text)
    if ext in (".js", ".mjs"):
        return js_refs(text)
    return []


def scan_files(root: Path, exts: Tuple[str, ...]) -> List[Path]:
    out: List[Path] = []
    stack = [root]
    while stack:
        d = stack.pop()
        try:
            entries = sorted(d.iterdir(), key=lambda p: p.name)
        except OSError:
            continue
        for e in entries:
            if e.is_dir():
                if not is_skip(e.name):
                    stack.append(e)
            elif e.suffix.lower() in exts:
                out.append(e)
    return out


def rel_of(p: Path, base: Path) -> str:
    """Repo-relative label, so asset and island findings share one base."""
    try:
        return p.relative_to(base).as_posix()
    except ValueError:
        return p.as_posix()


def derelict_dir(p: Path, repo: Path, derelict: List[str]) -> str:
    names = list(Path(rel_of(p, repo)).parts)
    for d in derelict:
        if d in names:
            i = names.index(d)
            return "/".join(names[:i + 1])
    return ""


def audit(repo: Path, root_names: List[str], entry_names: List[str],
          code_root_names: List[str], derelict: List[str]) -> dict:
    roots = [(repo / r).resolve() for r in root_names]
    for r in roots:
        if not r.is_dir():
            raise InputLaw(f"--root not a directory: {r.relative_to(repo) if _inside(r, repo) else r}")
    code_roots = [(repo / c).resolve() for c in code_root_names if (repo / c).is_dir()]
    if entry_names:
        entries = [(repo / e).resolve() for e in entry_names]
        entries = [e for e in entries if e.is_file()]
    else:
        entries = []
        for r in sorted(set(roots + code_roots)):
            entries.extend(scan_files(r, ENTRY_EXTS))
        entries = sorted(set(entries))
    if not entries:
        raise InputLaw("zero entry pages (.html/.htm) — pass --entry or fix --root")

    # CSS/JS are judged on the C1 island axis, not A1: same file reported
    # twice for one unreached stylesheet would double the reclaim number.
    asset_exts = tuple(e for e in ASSET_EXTS_DOTTED if e not in (".css", ".js", ".mjs"))
    assets: List[Path] = []
    for r in roots:
        for f in scan_files(r, asset_exts):
            assets.append(f)
    assets = sorted(set(assets))

    # BFS closure from entries
    island_edges: Dict[Path, Set[Path]] = {}   # asset -> unreached island(s)
    reached: Set[Path] = set(entries)
    all_code: List[Path] = []
    for cr in code_roots:
        all_code.extend(scan_files(cr, CODE_EXTS + (".mjs",)))
    all_code = sorted(set(all_code))
    q: deque = deque(entries)
    while q:
        cur = q.popleft()
        for ref in extract_refs(cur):
            cands = resolve_ref(cur, ref, roots + code_roots)
            hit = None
            for c in cands:
                if c.is_file():
                    hit = c
                    break
            if hit is None:
                continue
            if hit not in reached:
                reached.add(hit)
                if hit.suffix.lower() in CODE_EXTS + (".mjs",):
                    q.append(hit)

    islands = [f for f in all_code if f not in reached]
    island_set = set(islands)
    for isl in islands:
        for ref in extract_refs(isl):
            for c in resolve_ref(isl, ref, roots + code_roots):
                if c.is_file():
                    island_edges.setdefault(c, set()).add(isl)

    findings: List[dict] = []
    advisories: List[dict] = []
    reclaim_a1 = 0
    reclaim_a3 = 0
    for f in sorted(assets, key=lambda p: str(p)):
        if f in reached:
            continue
        rel = rel_of(f, repo)
        size = f.stat().st_size
        ddir = derelict_dir(f, repo, derelict)
        via = sorted(rel_of(x, repo) for x in island_edges.get(f, set()) if x in island_set)
        if ddir:
            findings.append({"law": "A3", "rel": rel, "bytes": size,
                             "derelict_dir": ddir, "via": via})
            reclaim_a3 += size
        elif via:
            advisories.append({"law": "A2", "rel": rel, "bytes": size, "via": via})
        else:
            findings.append({"law": "A1", "rel": rel, "bytes": size, "via": []})
            reclaim_a1 += size
    for isl in sorted(islands, key=lambda p: str(p)):
        rel = rel_of(isl, repo)
        if any(d in Path(rel).parts for d in derelict):
            advisories.append({"law": "C2", "rel": rel, "bytes": isl.stat().st_size})
        else:
            findings.append({"law": "C1", "rel": rel, "bytes": isl.stat().st_size})

    counts = {k: sum(1 for x in findings + advisories if x["law"] == k)
              for k in ("A1", "A2", "A3", "C1", "C2")}
    return {
        "schema": SCHEMA,
        "summary": {
            "roots": [r.relative_to(repo).as_posix() for r in roots],
            "entry_pages": len(entries),
            "assets": len(assets),
            "reached": len([f for f in assets if f in reached]),
            "code_files": len(all_code),
            "islands": len(islands),
            "counts": counts,
            "reclaim_bytes_unreached": reclaim_a1 + reclaim_a3,
            "island_bytes": sum(x["bytes"] for x in findings + advisories
                                if x["law"] in ("C1", "C2")),
        },
        "findings": findings,
        "advisories": advisories,
    }


class InputLaw(Exception):
    pass


def fmt_bytes(n: int) -> str:
    return f"{n / 1048576:.1f}MiB" if n >= 1048576 else f"{n}B"


def render_md(rep: dict) -> str:
    s = rep["summary"]
    c = s["counts"]
    lines = [
        "# Static-asset reachability closure audit",
        "",
        f"Schema `{SCHEMA}`. Roots: {', '.join(s['roots'])}.",
        "",
        "|metric|value|",
        "|---|---|",
        f"|entry pages|{s['entry_pages']}|",
        f"|assets in roots|{s['assets']}|",
        f"|reached (closure)|{s['reached']}|",
        f"|A1 unreached assets|{c['A1']}|",
        f"|A2 island-only assets (advisory)|{c['A2']}|",
        f"|A3 derelict-dir assets|{c['A3']}|",
        f"|C1 island stylesheets/scripts|{c['C1']}|",
        f"|C2 island under archive (advisory)|{c['C2']}|",
        f"|reclaimable bytes (A1+A3)|{fmt_bytes(s['reclaim_bytes_unreached'])}|",
        f"|island bytes (C1+C2)|{fmt_bytes(s['island_bytes'])}|",
        "",
    ]
    rows = rep["findings"]
    if rows:
        lines += ["## Findings", "", "|law|path|bytes|detail|", "|---|---|---|---|"]
        for x in rows:
            if x["law"] in ("A1", "A3"):
                detail = f"dir {x['derelict_dir']}" if x["law"] == "A3" else ""
                lines.append(f"|{x['law']}|`{x['rel']}`|{x['bytes']}|{detail}|")
            else:
                lines.append(f"|{x['law']}|`{x['rel']}`|{x['bytes']}|no inbound edge|")
        lines.append("")
    if rep["advisories"]:
        lines += ["## Advisories", "", "|law|path|bytes|", "|---|---|---|"]
        for x in rep["advisories"]:
            lines.append(f"|{x['law']}|`{x['rel']}`|{x['bytes']}|")
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--root", action="append", default=[],
                    help="asset root to census (repeatable); default site,media")
    ap.add_argument("--entry", action="append", default=[],
                    help="entry page (repeatable); default all html under roots/code-roots")
    ap.add_argument("--code-root", action="append", default=[],
                    help="dirs scanned for island css/js; default site")
    ap.add_argument("--derelict", action="append", default=[],
                    help="dir component meaning parked-but-counted (default archive)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out", default="")
    ap.add_argument("--md-out", default="")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="A2/C2 advisories flip rc to 1")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        print(f"InputLaw: repo not a directory: {repo}", file=sys.stderr)
        return 2
    try:
        rep = audit(repo,
                    args.root or ["site", "media"],
                    args.entry,
                    args.code_root or ["site"],
                    args.derelict or ["archive"])
    except InputLaw as e:
        print(f"InputLaw: {e}", file=sys.stderr)
        return 2

    if args.json_out:
        Path(args.json_out).write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n",
                                       encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(rep), encoding="utf-8")
    if args.json:
        print(json.dumps(rep, indent=1, sort_keys=True))
    else:
        sys.stdout.write(render_md(rep))

    n_find = len(rep["findings"])
    n_adv = len(rep["advisories"])
    if args.verbose and (n_find or n_adv):
        pass  # already rendered
    if n_find:
        return 1
    if n_adv and args.strict_advisories:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
