#!/usr/bin/env python3
"""css_second_tier_weight_cli.py — the bytes a page pulls that its HTML never names.

Wave 327 (mm4_ci_portfolio; PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md: the
Deep Dive pages are being re-authored with poster images and web fonts, and the
fastest way for a budget pass to start lying is to declare those bytes from
INSIDE a stylesheet — a @import chain or a url() face that no HTML tag mentions).

WHY THIS IS NOT A SECOND copy of the weight family (grep- and read-proven
before writing, live 2026-12-25). The per-page byte-budget axis is already
audited first-tier: **W249** scripts/check_page_asset_weight.py (382 ln) owns
per-page eager/deferred HTML/CSS/JS/image bytes and already flags eager assets
over 250 KiB (A1) plus a 1024 KiB page-eager ceiling (P1) — BUT its collector
is `iter_refs()`, a tag sweep over the HTML text: it resolves <link> hrefs,
<script src>, <img src/srcset>, <video> — and NEVER OPENS A .css FILE. A page
whose stylesheet @imports four 300 KiB sheets, or whose @font-face pulls a
700 KiB woff2, reports the css file's own weight and stops: the actual
critical-path download is invisible. The rest of the family is likewise
first-tier or manifest-fed: **W239** check_asset_budgets.py judges COMPRESSED
transfer ceilings for .js/.css, explicitly punting images/video to W257 and
never walking css content; **W257** check_page_weight.py is image bytes/pixels
with one 20 MB page total; **W192** tools/route_weight_budget.py audits a
hand-written manifest CSV/JSON, not the disk tree; **W266**
font_preload_coverage_cli.py DOES parse url() inside css (line ~355) but only
to cross-check @font-face <-> preload coverage — it never stats the target,
never adds bytes, never follows @import; **W249/W259** census
`unresolved_refs` from HTML only. Unowned and taken here: (a) the SECOND-TIER
set — every asset reachable only from inside CSS (@import chains + url()
targets), measured in BYTES against a budget; (b) @import chain DEPTH as an
LCP cost law (Lighthouse critical-request-chains: each hop is a serialized
fetch before its bytes start — the canonical chain HTML -> CSS -> @import CSS
-> @font-face url() is four round-trips before one glyph paints;
https://developer.chrome.com/docs/lighthouse/performance/critical-request-chains/
— Lighthouse 13 relocated the audit into the "Network dependency tree"
insight, live 2026-12-26).
(c) @import CYCLES; (d) @import placed after rules, which browsers IGNORE
outright — MDN https://developer.mozilla.org/en-US/docs/Web/CSS/@import
verbatim (live 2026-12-26): "An @import rule _must_ be defined at the top of
the stylesheet, before any other at-rule (except @charset and @layer) and
style declarations, or it will be ignored." A stylesheet that ships a dead
@import has a design system silently NOT loaded and a weight ledger that
counts bytes no browser downloads.

LIVE STATE (measured with this CLI before shipping, 2026-12-26): the portfolio
site carries 73 .css files, ZERO url() targets, ZERO @import rules, ZERO
preload tags and ZERO font binaries on disk — every first-tier byte comes from
HTML refs W249 already counts. So every law here is a PROSPECTIVE gate for the
overhaul pass that will introduce poster css/fonts (same clean-first-dogfood
shape as W322/W323/W326; the census earns its keep the day the first @font-face
lands).

LAWS
  E1 second_tier_over_budget  a second-tier asset (reached via @import chain
        or a url() inside any css in the chain) whose ON-DISK bytes STRICTLY
        exceed --max-asset-kb (default 250). Strict > matches W249's boundary
        law ("a value equal to the limit PASSES", tools/build_asset_budget_
        bars_svg.py precedent). ERROR.
  E2 import_chain_too_deep    a css whose chain depth from the page exceeds
        --max-depth (default 4): depth 1 = a sheet the page <link>s directly,
        depth 2 = its first @import hop, etc. Each extra hop serializes one
        more fetch before rendering bytes arrive (critical-request-chains).
        ERROR.
  E3 import_cycle             an @import edge that re-enters a sheet already
        on the current chain: browsers cut the cycle, so the author's cascade
        intent silently differs from what ships. ERROR, chain reported once.
  A1 unresolved_target        an @import or url() with no file on disk after
        two-base resolution (css dir, then site root — the same two bases
        W249's resolve() uses). A CSS 404 is SILENT in the browser (fallback
        font / no background), and no HTML-side checker can see it. ADVISORY
        (broken-file laws belong to W325 B1/W247; this is the css-scope
        discoverability report). data: URIs and #fragment refs are EXEMPT.
  A2 late_import_ignored      an @import that appears AFTER any style rule or
        non-exempt at-rule in its sheet (only @charset and @layer may precede
        it; comments are stripped first). The browser ignores the whole
        statement — dead weight AND a missing design system. ADVISORY.

CENSUS (never findings): external-host refs (http(s)///), data: URIs,
#fragment refs (SVG url(#id)), per-page second-tier total bytes, per-kind
bytes (css/image/font/other), chain-max-depth, sheets_walked, unresolved count.
Each asset counts ONCE PER PAGE regardless of how many sheets reference it
(W249 dedup rule, so the two ledgers add up).

Collection law (W325 lesson, applied): the CSS entry points come from HTML
PARENTED start tags only — <link rel~=stylesheet href> and complete <style>
blocks captured as rawtext by HTMLParser, never regex over page text; a
`<link rel=stylesheet>` inside a <script> template literal is phantom weight
and is NOT followed (counted nowhere; social-tag census belongs to W326).
Inside CSS text, /* */ comments and content:"..." / url-adjacent strings are
stripped BEFORE the url()/@import sweep so prose never fakes a target.

CLI:  --root PATH (default site/)  --pattern GLOB  --max-asset-kb N
      --max-depth N  --out MD  --json-out PATH  --json  --strict  --quiet
Schema: l3-portfolio/css-second-tier-weight/v1
Library entry: scan(root, pattern=None, max_asset_kb=250, max_depth=4)
              -> payload dict.

rc: 0 clean (advisories tolerated) | 1 findings, or advisories under --strict
    | 2 usage (missing root, not a dir, zero pages matched, --out inside root)
    | 3 banned tree (--root under /home/jonathon/ZWork or /home/jonathon/Probate).

Read-only: never writes inside --root; zero site/* edits; fail-closed on the
banned trees. Deterministic: findings sorted (page, law, target, line); zero
clock; byte-identical md+json across runs.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/css-second-tier-weight/v1"
REPO = Path(__file__).resolve().parent.parent
DEFAULT_ROOT = REPO / "site"
DEFAULT_MAX_ASSET_KB = 250
DEFAULT_MAX_DEPTH = 4
BANNED_TREES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")

_KIND_BY_SUFFIX = {
    ".css": "css",
    ".woff": "font", ".woff2": "font", ".ttf": "font", ".otf": "font",
    ".eot": "font",
    ".png": "image", ".jpg": "image", ".jpeg": "image", ".gif": "image",
    ".webp": "image", ".svg": "image", ".avif": "image", ".ico": "image",
    ".jpg2": "image",
}
_EXTERNAL = ("http://", "https://", "//")


def kind_of(name: str) -> str:
    return _KIND_BY_SUFFIX.get(Path(name).suffix.lower(), "other")


def _strip_comments(text: str) -> str:
    """/* */ blanked, newlines preserved so line numbers stay true."""
    def _keep_nl(m: "re.Match[str]") -> str:
        return "".join(ch for ch in m.group(0) if ch == "\n")

    return re.sub(r"/\*.*?\*/", _keep_nl, text, flags=re.S)


def _blank_strings(text: str) -> str:
    """Quoted strings emptied — STRUCTURE SCAN ONLY (a `content:"{"` must not
    fake a rule boundary). Never used for value extraction, which needs them."""
    text = re.sub(r"\"(?:[^\"\\\n]|\\.)*\"", '""', text)
    return re.sub(r"'(?:[^'\\\n]|\\.)*'", "''", text)


class _CssSheet:
    """One stylesheet: its local second-tier edges, url() targets, and the
    line of the first @import that appears after a real rule (A2)."""

    def __init__(self, path: Path) -> None:
        self.path = path
        try:
            self.raw = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            self.raw = ""
        self.code = _strip_comments(self.raw)
        self.skeleton = _blank_strings(self.code)
        try:
            self.size = path.stat().st_size
        except OSError:
            self.size = 0
        self.imports: List[Tuple[int, str]] = []      # (line, raw value)
        self.urls: List[Tuple[int, str]] = []         # (line, raw value)
        self.late_import_lines: List[int] = []
        self._parse()

    def _parse(self) -> None:
        # quote-aware: @import "a.css" | @import 'a.css' | @import url(a.css)
        # | @import url("a.css") — the quoted forms are the common ones in real
        # stylesheets, so extraction runs on comment-stripped code with strings
        # INTACT (blanking them first makes every quoted target invisible).
        imp_re = re.compile(
            r"@import\s+(?:url\(\s*)?[\"']?([^\"')\s;]+)", re.I)
        url_re = re.compile(
            r"url\(\s*(?:[\"']([^\"']+)[\"']|([^)]+))\)", re.I)
        boundary = _first_import_forbidden_line(self.skeleton)
        for m in imp_re.finditer(self.code):
            line = self.code.count("\n", 0, m.start()) + 1
            val = m.group(1).strip()
            self.imports.append((line, val))
            if boundary is not None and line > boundary:
                self.late_import_lines.append(line)
        for m in url_re.finditer(self.code):
            line = self.code.count("\n", 0, m.start()) + 1
            self.urls.append((line, (m.group(1) or m.group(2) or "").strip()))

    def local_refs(self) -> List[Tuple[int, str, str]]:
        """(line, value, via) for every second-tier edge this sheet declares:
        @import targets plus url() targets. classify_ref at the caller sorts
        external/data/fragment census out of the local walk."""
        return [(ln, v, "import") for ln, v in self.imports] + \
               [(ln, v, "url") for ln, v in self.urls]


def _first_import_forbidden_line(skeleton: str) -> Optional[int]:
    """Line of the first construct that FORBIDS a later @import, else None.
    MDN (live 2026-12-26): "@import rule _must_ be defined at the top of the
    stylesheet, before any other at-rule (except @charset and @layer) and style
    declarations, or it will be ignored". So @import/@charset/@layer are legal
    predecessors; every other at-rule (@media, @font-face, …) and every
    qualified style rule is a boundary. Scanning the STRING-BLANKED skeleton so
    `content:"{"` cannot fake a block. Limitation: a url() written inside a
    string value (content:"url(a.png)") is still swept as an edge — that yields
    a loud A1 advisory rather than a silent miss, which is the safe direction."""
    exempt = ("@charset", "@layer", "@import")
    depth = 0
    pending_layer = False
    for m in re.finditer(r"@[\w-]+|[{}]", skeleton):
        tok = m.group(0)
        if tok.startswith("@"):
            if tok.lower() in exempt:
                pending_layer = tok.lower() == "@layer"
                continue
            return skeleton.count("\n", 0, m.start()) + 1
        if tok == "{":
            if depth == 0 and pending_layer:
                depth, pending_layer = 1, False   # @layer base { … } is exempt
                continue
            # top-level style rule, or a rule INSIDE the layer block: both
            # forbid a later @import
            pending_layer = False
            return skeleton.count("\n", 0, m.start()) + 1
        if depth:
            depth -= 1
    return None


def classify_ref(value: str) -> str:
    v = (value or "").strip()
    if not v:
        return "empty"
    if v.startswith("data:"):
        return "data"
    if v.startswith("#"):
        return "fragment"
    if v.startswith(_EXTERNAL):
        return "external"
    return "local"


def ref_path(value: str) -> str:
    return value.split("#", 1)[0].split("?", 1)[0]


def resolve_two_base(root: Path, host: Path, ref: str) -> Optional[Path]:
    """host-dir first, then root — the W249 resolve() bases, generalised from
    page-dir to sheet-dir so a nested sheet's relative url() is right. A
    LEADING-SLASH ref is site-root-relative (not filesystem-absolute): pathlib
    makes `Path(dir) / '/x'` equal `/x`, so the host-dir candidate is SKIPPED
    for such refs — otherwise a css-scope `/fonts/f.woff2` would read files
    outside the tree."""
    cands = () if ref.startswith("/") else (host.parent / ref,)
    for cand in (*cands, root / ref.lstrip("/")):
        try:
            if cand.is_file():
                # resolved so a/../b.css and b.css compare equal in the
                # cycle/dedup Path sets
                return cand.resolve()
        except OSError:
            continue
    return None


class _PageCssCollector(HTMLParser):
    """Linked stylesheets + inline <style> text, start-tag collected only."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: List[Tuple[int, str]] = []        # (line, href)
        self.inline_blocks: List[Tuple[int, str]] = []  # (line, css text)
        self._in_style = False
        self._buf: List[str] = []
        self._style_line = 0

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "link":
            rels = {r.strip().lower() for r in a.get("rel", "").split()}
            href = a.get("href", "").strip()
            if "stylesheet" in rels and href:
                self.links.append((self.getpos()[0], href))
        elif tag == "style":
            self._in_style = True
            self._buf = []
            self._style_line = self.getpos()[0]

    def handle_endtag(self, tag: str) -> None:
        if tag == "style" and self._in_style:
            self._in_style = False
            self.inline_blocks.append((self._style_line, "".join(self._buf)))

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self._buf.append(data)

    def close(self) -> None:
        super().close()
        if self._in_style:  # CPython 86155 close-then-flush lesson
            self._in_style = False
            self.inline_blocks.append((self._style_line, "".join(self._buf)))


def _walk_page(root: Path, page: Path, collector: _PageCssCollector,
               max_kb: int, max_depth: int,
               sheet_cache: Dict[Path, _CssSheet]) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    counted_once: set = set()          # resolved assets already in this page total
    seen_edges: set = set()           # (sheet, line, value) dedup across pages
    kinds: Dict[str, int] = {}
    stats = {"second_tier_bytes": 0, "chain_max_depth": 0,
             "sheets_walked": 0, "external": 0, "data": 0, "fragment": 0,
             "unresolved": 0}

    def sheet_of(path: Path) -> _CssSheet:
        s = sheet_cache.get(path)
        if s is None:
            s = _CssSheet(path)
            sheet_cache[path] = s
        return s

    seeds: List[Tuple[Path, int, int, str]] = []   # (path, line, depth, via)
    for line, href in collector.links:
        cls = classify_ref(href)
        if cls == "local":
            rp = resolve_two_base(root, page, ref_path(href))
            if rp is not None:
                seeds.append((rp, line, 1, "link"))
            else:
                # a dead FIRST-tier css is W249/W257 territory (it is HTML-visible);
                # census only, this CLI's A1 is css-scope.
                stats["unresolved"] += 1
        elif cls != "empty":
            stats[cls] += 1
    for line, css in collector.inline_blocks:
        virtual = page.with_name(page.name + "#inline")
        seeds.append((virtual, line, 1, "inline"))
        sheet_cache[virtual] = _make_inline_sheet(virtual, css, page)

    queue: List[Tuple[_CssSheet, int, List[Path]]] = []
    for sp, line, depth, via in seeds:
        queue.append((sheet_of(sp), depth, [sp]))

    walked_once: set = set()
    while queue:
        sheet, depth, chain = queue.pop(0)
        stats["sheets_walked"] += 1
        first_visit = sheet.path not in walked_once
        walked_once.add(sheet.path)
        if depth > stats["chain_max_depth"]:
            stats["chain_max_depth"] = depth
        if depth > max_depth:
            findings.append({"law": "E2", "severity": "error",
                             "target": _rel(root, chain[-1]), "line": None,
                             "detail": f"import chain depth {depth} exceeds "
                                       f"--max-depth {max_depth}: "
                                       f"{' -> '.join(_rel(root, c) for c in chain)}"})
            continue
        for line, value, via_edge in sheet.local_refs():
            cls = classify_ref(value)
            if cls in ("external", "data", "fragment"):
                stats[cls] += 1
                continue
            if cls == "empty":
                continue
            edge_key = (str(sheet.path), line, value)
            if edge_key in seen_edges:
                continue
            seen_edges.add(edge_key)
            rp = resolve_two_base(root, sheet.path, ref_path(value))
            if rp is None:
                stats["unresolved"] += 1
                findings.append({"law": "A1", "severity": "advisory",
                                 "target": value, "line": line,
                                 "detail": f"{via_edge} in "
                                           f"{sheet.path.name} resolves to no "
                                           f"file (css-scope 404, silent "
                                           f"fallback in browsers)"})
                continue
            if rp in chain:
                findings.append({"law": "E3", "severity": "error",
                                 "target": _rel(root, rp), "line": line,
                                 "detail": f"@import cycle: "
                                           f"{' -> '.join(_rel(root, c) for c in chain)} "
                                           f"-> {_rel(root, rp)}"})
                continue
            sub = sheet_of(rp) if rp.suffix.lower() == ".css" else None
            if rp not in counted_once:
                counted_once.add(rp)
                try:
                    size = rp.stat().st_size
                except OSError:
                    size = 0
                stats["second_tier_bytes"] += size
                k = kind_of(rp.name)
                kinds[k] = kinds.get(k, 0) + size
                if size > max_kb * 1024:
                    findings.append({"law": "E1", "severity": "error",
                                     "target": _rel(root, rp),
                                     "line": line,
                                     "detail": f"{via_edge} asset is {size} B "
                                               f"(> {max_kb} KiB budget), "
                                               f"reached via "
                                               f"{' -> '.join(_rel(root, c) for c in chain)}"})
            if sub is not None:
                queue.append((sub, depth + 1, chain + [rp]))
        if not first_visit:
            continue
        for late_line in dict.fromkeys(sheet.late_import_lines):
            findings.append({"law": "A2", "severity": "advisory",
                             "target": _rel(root, sheet.path), "line": late_line,
                             "detail": "@import after a style rule/at-rule — "
                                       "browsers IGNORE it (MDN: only @charset/"
                                       "@layer may precede); the sheet's design "
                                       "system is not loaded"})
    page_bytes = stats["second_tier_bytes"]
    return {"findings": findings, "stats": stats, "kinds": kinds,
            "page_bytes": page_bytes}


def _rel(root: Path, p: Path) -> str:
    try:
        return str(p.relative_to(root))
    except ValueError:
        return str(p)


def _make_inline_sheet(virtual: Path, css: str, host_page: Path) -> _CssSheet:
    s = _CssSheet.__new__(_CssSheet)
    s.path = host_page          # relative resolution base = the page dir
    s.raw = css
    s.code = _strip_comments(css)
    s.skeleton = _blank_strings(s.code)
    s.imports = []
    s.urls = []
    s.late_import_lines = []
    s._parse()
    return s


def scan(root: Path, pattern: Optional[str] = None,
         max_asset_kb: int = DEFAULT_MAX_ASSET_KB,
         max_depth: int = DEFAULT_MAX_DEPTH) -> Dict[str, Any]:
    root = Path(root).resolve()
    pages = sorted(root.rglob("*.html") if not pattern
                   else root.glob(pattern), key=lambda p: str(p))
    sheet_cache: Dict[Path, _CssSheet] = {}
    all_findings: List[Dict[str, Any]] = []
    census = {"pages": len(pages), "pages_with_second_tier": 0,
              "second_tier_bytes_total": 0, "sheets_walked": 0,
              "external": 0, "data": 0, "fragment": 0, "unresolved": 0,
              "chain_max_depth": 0}
    kinds_total: Dict[str, int] = {}
    for page in pages:
        col = _PageCssCollector()
        try:
            text = page.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        col.feed(text)
        col.close()
        if not col.links and not col.inline_blocks:
            continue
        rel = str(page.relative_to(root))
        out = _walk_page(root, page, col, max_asset_kb, max_depth, sheet_cache)
        for f in out["findings"]:
            f["page"] = rel
        all_findings.extend(out["findings"])
        st = out["stats"]
        census["sheets_walked"] += st["sheets_walked"]
        for k in ("external", "data", "fragment", "unresolved"):
            census[k] += st[k]
        census["chain_max_depth"] = max(census["chain_max_depth"],
                                        st["chain_max_depth"])
        if out["page_bytes"]:
            census["pages_with_second_tier"] += 1
            census["second_tier_bytes_total"] += out["page_bytes"]
            for k, v in out["kinds"].items():
                kinds_total[k] = kinds_total.get(k, 0) + v
    all_findings.sort(key=lambda f: (f["page"], f["law"],
                                     str(f["target"]), f["line"] or 0))
    errors = [f for f in all_findings if f["severity"] == "error"]
    advisories = [f for f in all_findings if f["severity"] == "advisory"]
    return {"schema": SCHEMA, "root": str(root),
            "settings": {"max_asset_kb": max_asset_kb, "max_depth": max_depth},
            "census": census, "kinds_bytes": dict(sorted(kinds_total.items())),
            "findings": all_findings,
            "summary": {"errors": len(errors), "advisories": len(advisories),
                        "by_law": _by_law(all_findings),
                        "clean": not all_findings}}


def _by_law(findings: List[Dict[str, Any]]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for f in findings:
        out[f["law"]] = out.get(f["law"], 0) + 1
    return dict(sorted(out.items()))


def render_md(payload: Dict[str, Any]) -> str:
    c = payload["census"]
    s = payload["summary"]
    ln = [f"# CSS second-tier weight ledger (`{SCHEMA}`)", ""]
    ln.append(f"- root: `{payload['root']}` · pages {c['pages']} · sheets "
              f"walked {c['sheets_walked']} · chain max depth "
              f"{c['chain_max_depth']} · second-tier bytes total "
              f"{c['second_tier_bytes_total']} across "
              f"{c['pages_with_second_tier']} page(s) · external {c['external']}"
              f" · data {c['data']} · fragment {c['fragment']} · unresolved "
              f"{c['unresolved']} · budget {payload['settings']['max_asset_kb']}"
              f" KiB/asset, depth {payload['settings']['max_depth']}")
    ln.append(f"- FINDINGS errors={s['errors']} advisories={s['advisories']} "
              f"by_law `{json.dumps(s['by_law'])}`")
    if s["clean"]:
        ln.append("")
        ln.append("**CLEAN.** No page pulls a second-tier byte today — every "
                  "style asset is HTML-visible (W249's ledger is complete for "
                  "this corpus). These laws arm themselves the moment the "
                  "overhaul adds @font-face or @import.")
    for heading, sev in (("## Findings", "error"), ("## Advisories", "advisory")):
        rows = [f for f in payload["findings"] if f["severity"] == sev]
        if rows or sev == "error":
            ln += ["", heading, ""]
            if not rows:
                ln.append("_none_")
            for f in rows:
                ln.append(f"- **{f['law']}** `{f['page']}` "
                          f"{f['target']}"
                          + (f":{f['line']}" if f["line"] else "")
                          + f" — {f['detail']}")
    return "\n".join(ln) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(DEFAULT_ROOT))
    ap.add_argument("--pattern", default=None)
    ap.add_argument("--max-asset-kb", type=int, default=DEFAULT_MAX_ASSET_KB)
    ap.add_argument("--max-depth", type=int, default=DEFAULT_MAX_DEPTH)
    ap.add_argument("--out", default=None)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)

    root = Path(a.root)
    resolved = root.resolve()
    for banned in BANNED_TREES:
        bp = Path(banned).resolve()
        if resolved == bp or bp in resolved.parents:
            print(f"REFUSED: --root under banned tree {banned}", file=sys.stderr)
            return 3
    if not resolved.is_dir():
        print(f"error: --root not a directory: {a.root}", file=sys.stderr)
        return 2
    for opt in (a.out, a.json_out):
        if opt and resolved in Path(opt).resolve().parents:
            print(f"error: output inside scanned root: {opt}", file=sys.stderr)
            return 2
    payload = scan(resolved, a.pattern, a.max_asset_kb, a.max_depth)
    if payload["census"]["pages"] == 0:
        print("error: zero pages matched", file=sys.stderr)
        return 2
    md = render_md(payload)
    if a.out:
        Path(a.out).write_text(md, encoding="utf-8")
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(payload, ensure_ascii=False,
                                               sort_keys=True, indent=1),
                                    encoding="utf-8")
    if a.json:
        print(json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=1))
    elif not a.quiet:
        print(md)
    s = payload["summary"]
    if s["errors"]:
        return 1
    if s["advisories"] and a.strict:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
