#!/usr/bin/env python3
"""check_site_size_budget.py — static-site text-family byte-budget auditor.

Schema: l3-portfolio/site-size-budget/v1

What this owns (and why it is not a re-run of what already exists)
------------------------------------------------------------------
Four weight-adjacent auditors ship in this repo. Each measures a different
object, and none measures the one number a static-site review actually asks
first — "how many bytes of HTML/CSS/JS/SVG does this site carry, in total,
per file, and per page's critical text chain":

* ``scripts/check_page_weight.py`` (W257) audits a page's *media* weight:
  image file bytes, intrinsic pixels, ``<video>`` attributes, a 20 MB page
  ceiling with videos included. It never sums the text families.
* ``scripts/check_asset_byte_budget.py`` owns the image/video attribute
  laws (``loading``, ``poster``, ``preload``) plus media byte budgets, and
  explicitly does not measure markup bytes.
* ``tools/check_inline_svg_budget.py`` measures inline ``<svg>`` *markup*
  bytes per element inside an HTML string. It never sees standalone
  ``*.svg`` files, CSS, or JS.
* ``tools/route_weight_budget.py`` (W192) checks a *synthetic* declared
  manifest (JSON -> Markdown). It does not touch the disk or compute
  anything from real files.

The unowned surface is exactly this tool's contract: measure the real
files under ``site/`` — HTML, CSS, JS, SVG, JSON — raw bytes and a
gzip-proxy compressed size, and check three independent questions:

1. per-file: is any single text asset over the per-file band?
2. per-family: has the site's total for a family blown its budget?
3. per-page: what is the first-load *text* chain — the page's own HTML
   plus every local stylesheet and script the browser fetches before it
   can render — and is that over the page band?

Pure stdlib (``html.parser`` + ``zlib`` + ``pathlib``), read-only, offline,
no clock, deterministic. Strict L2/L3 air-gap: inputs are files on disk
under one root; nothing is fetched, nothing is executed, nothing is written
into the scanned tree.

Byte measurement
----------------
Raw bytes are ``len(path.read_bytes())`` — what ships when the server has
compression off. The compressed column is ``len(zlib.compress(b, 9))``, a
**gzip proxy**: DEFLATE at level 9, within a few percent of gzip for
markup (brotli, which CDNs actually use, is typically smaller still). It
is a stable proxy so regressions in *compressible* bloat (repeated
generated JSON, un-minified JS) are visible even when raw bytes hide them.

First-load text chain
---------------------
For each HTML page: its own bytes, plus the bytes of every local file
reached by ``<link rel="stylesheet" href>``, ``<link rel="modulepreload"
href>`` and ``<script src>``. Media, fonts and images are deliberately
excluded — W257 owns those; mixing a 400 MB mp4 into a text-chain number
destroys the signal. Resolution rules mirror the browser: query/fragment
are stripped, percent-decoding is applied, a leading ``/`` resolves
against the site root and anything else against the page's directory,
``..`` is normalised purely in string space (a chain that escapes the root
is skipped and counted, never stat'd outside the tree), and a reference is
counted once per page even if written twice. ``noscript`` and
``template`` subtrees are excluded: those bytes exist but the render-time
chain never fetches them. Inline ``<script>`` bodies add no chain entry —
they are already inside the page's own bytes. Missing targets are counted
as ``refs_missing`` and skipped; file *existence* is the link checker's
contract (W472), not this tool's.

Budgets (defaults are calibrated against this site on 2026-12-31; every
one is a CLI override)
----------------------------------------------------------------------
Per-file band ......... 192 KiB warn / 256 KiB error.
Per-page text chain ... 320 KiB warn / 512 KiB error, raw bytes
                        (gzip-transferred this is roughly one fifth).
Per-family totals ..... html 6 MiB, css 2 MiB, js 8 MiB, svg 1 MiB,
                        json 0.5 MiB raw; gzip proxies 1.5 / 0.5 / 2.5 /
                        0.25 / 0.125 MiB. A family over budget is G1; a
                        family past 75% of budget is a G2 warning.
Two levels per MDN's budget guide: warnings are proactive debt markers,
errors are the bound past which shipping is a regression.

LAWS
----
Findings (change the exit code):

* ``F1 file_over_error`` / ``F2 file_over_warn`` — one text file's raw
  bytes past the per-file error / into the warn band. Budgets are
  inclusive: exactly on budget passes.
* ``G1 group_raw_over_error`` / ``G2 group_raw_over_warn`` — a family's
  whole-site raw total past its budget / past 75% of it.
* ``G3 group_gz_over_error`` / ``G4 group_gz_over_warn`` — same bands on
  the gzip-proxy total.
* ``P1 page_first_load_over_error`` / ``P2 page_first_load_over_warn`` —
  a page's first-load text chain past the page error / warn bound.

Advisories (NEVER change the exit code):

* ``Z1 zero_byte_text_asset`` — a tracked text asset is empty: dead
  weight or a build gap, but a zero-byte file costs nothing to load.

``__pycache__/`` directories and ``*.pyc`` files are excluded by default
(``site/oss-tools/<pkg>/`` legitimately ships Python packages; their
bytecode is never served), as are ``.git`` and ``node_modules``.
``--include-pycache`` opts back in.

Exit codes (measured, not inherited — see the repo's rc-trap note in
docs/contrast-audit-summary.md §7; this tool is its own contract)
-----------------------------------------------------------------
``0`` no findings (advisories may exist) · ``1`` warn-band findings only ·
``2`` at least one error-band finding · ``3`` usage or IO error.

Usage
-----
    python3 tools/check_site_size_budget.py                  # Markdown summary
    python3 tools/check_site_size_budget.py --json            # payload on stdout
    python3 tools/check_site_size_budget.py --json-out /tmp/site-budget.json
    python3 tools/check_site_size_budget.py --site site --top 15 \
        --max-file-warn 131072 --max-group js=1048576

Sources (retrieved 2026-12-31)
------------------------------
* MDN, "Performance budgets" — a budget is "a limit to prevent
  regressions"; "a budget should include 2 levels: Warning. Error."
  https://developer.mozilla.org/en-US/docs/Web/Performance/Guides/Performance_budgets
* Addy Osmani, "The Cost of JavaScript in 2018" — mobile JS budget
  "< 170KB minified/compressed".
  https://medium.com/@addyosmani/the-cost-of-javascript-in-2018-7d8950fbb5d4
* web.dev, "Fast load times" — "set and enforce performance budgets".
  https://web.dev/explore/fast
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import zlib
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

REPO = Path(__file__).resolve().parent.parent
DEFAULT_SITE = REPO / "site"

SCHEMA = "l3-portfolio/site-size-budget/v1"

# suffix -> family name (first match wins on the lowercase suffix)
GROUP_OF = {
    ".html": "html", ".htm": "html",
    ".css": "css",
    ".js": "js", ".mjs": "js",
    ".svg": "svg",
    ".json": "json",
}
GROUP_ORDER = ("html", "css", "js", "svg", "json")

KIB = 1024
DEFAULT_FILE_WARN = 192 * KIB
DEFAULT_FILE_ERROR = 256 * KIB
DEFAULT_PAGE_WARN = 320 * KIB
DEFAULT_PAGE_ERROR = 512 * KIB

# family -> (raw budget, gzip-proxy budget) in bytes; warn = 75% of budget
DEFAULT_GROUP_BUDGETS = {
    "html": (6 * KIB * KIB, int(1.5 * KIB * KIB)),
    "css": (2 * KIB * KIB, KIB * KIB // 2),
    "js": (8 * KIB * KIB, int(2.5 * KIB * KIB)),
    "svg": (KIB * KIB, KIB * KIB // 4),
    "json": (KIB * KIB // 2, KIB * KIB // 8),
}
GROUP_BUDGETS = dict(DEFAULT_GROUP_BUDGETS)
FILE_WARN = DEFAULT_FILE_WARN
FILE_ERROR = DEFAULT_FILE_ERROR
PAGE_WARN = DEFAULT_PAGE_WARN
PAGE_ERROR = DEFAULT_PAGE_ERROR
GROUP_WARN_FRACTION = 0.75


def reset_budgets() -> None:
    """Restore module budget globals to defaults. main() rebinds them from
    CLI flags; embedders and tests call this to isolate in-process runs."""
    global FILE_WARN, FILE_ERROR, PAGE_WARN, PAGE_ERROR
    GROUP_BUDGETS.clear()
    GROUP_BUDGETS.update(DEFAULT_GROUP_BUDGETS)
    FILE_WARN, FILE_ERROR = DEFAULT_FILE_WARN, DEFAULT_FILE_ERROR
    PAGE_WARN, PAGE_ERROR = DEFAULT_PAGE_WARN, DEFAULT_PAGE_ERROR

EXCLUDED_DIR_NAMES = {".git", "node_modules"}

_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:")


class _RefWalker(HTMLParser):
    """Collect first-load text refs; skip noscript/template subtrees.

    ``html.parser`` holds ``<script>``/``<style>`` content as CDATA, so a
    ``<link ...>`` string inside JavaScript cannot fake a stylesheet ref
    (the trap the W472 link checker documents for naive regexes).
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.stylesheet_refs: list[str] = []
        self.script_refs: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):  # noqa: ANN001, ANN201
        if tag in ("noscript", "template"):
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        a = dict(attrs)
        if tag == "link":
            rel = " ".join((a.get("rel") or "").lower().split())
            href = a.get("href")
            if href is not None and rel in ("stylesheet", "modulepreload"):
                self.stylesheet_refs.append(href)
        elif tag == "script":
            src = a.get("src")
            if src is not None:
                self.script_refs.append(src)

    def handle_startendtag(self, tag, attrs):  # noqa: ANN001, ANN201
        # A self-closing noscript/template cannot open a subtree.
        if tag in ("noscript", "template"):
            return
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):  # noqa: ANN201
        if tag in ("noscript", "template") and self._skip_depth:
            self._skip_depth -= 1


def _classify_ref(ref: str, page_dir_rel: tuple[str, ...],
                  root: PurePosixPath):
    """Return (absolute target PurePosixPath | None, reason).

    ``page_dir_rel`` is the page's directory relative to the site root;
    normalisation runs in root-relative space so ``..`` can climb to an
    ancestor *inside* the site but never past the root itself.

    reasons: ok | empty | fragment | scheme | protocol_relative | escaped_root
    """
    r = ref.strip()
    if not r:
        return None, "empty"
    if r.startswith("#"):
        return None, "fragment"
    r = r.split("#", 1)[0].split("?", 1)[0]
    if not r:
        return None, "fragment"
    if r.startswith("//"):
        return None, "protocol_relative"
    if _SCHEME_RE.match(r):
        return None, "scheme"
    r = unquote(r)
    if r.startswith("/"):
        rel = PurePosixPath(r.lstrip("/"))
        stack: list[str] = []
    else:
        rel = PurePosixPath(r)
        stack = list(page_dir_rel)
    for part in rel.parts:
        if part == "..":
            if not stack:
                return None, "escaped_root"
            stack.pop()
        elif part in (".", ""):
            continue
        else:
            stack.append(part)
    if not stack:
        return None, "empty"
    return root.joinpath(*stack), "ok"


def scan(site: Path, *, include_pycache: bool = False) -> dict:
    """Read-only scan of the text families under ``site``."""
    root_posix = PurePosixPath(site.resolve().as_posix())
    files = []          # (posix_path, suffix_lower, raw_bytes, gz_bytes)
    for path in sorted(site.rglob("*")):
        if not path.is_file():
            continue
        rel_parts = path.relative_to(site).parts
        if not include_pycache and (
            "__pycache__" in rel_parts or path.suffix.lower() == ".pyc"
        ):
            continue
        if EXCLUDED_DIR_NAMES.intersection(rel_parts):
            continue
        group = GROUP_OF.get(path.suffix.lower())
        if group is None:
            continue
        raw = path.read_bytes()
        files.append((
            PurePosixPath(path.resolve().as_posix()),
            group,
            len(raw),
            len(zlib.compress(raw, 9)),
        ))

    # ---- per-file bands
    findings: list[dict] = []
    advisories: list[dict] = []
    largest: list[dict] = []
    for posix, group, raw, gz in files:
        rel = posix.relative_to(root_posix).as_posix()
        largest.append({"path": rel, "group": group,
                        "raw_bytes": raw, "gz_bytes": gz})
        if raw == 0:
            advisories.append({"kind": "Z1_zero_byte_text_asset",
                               "path": rel, "group": group})
        elif raw > FILE_ERROR:
            findings.append({"kind": "F1_file_over_error", "path": rel,
                             "group": group, "raw_bytes": raw,
                             "budget_bytes": FILE_ERROR})
        elif raw > FILE_WARN:
            findings.append({"kind": "F2_file_over_warn", "path": rel,
                             "group": group, "raw_bytes": raw,
                             "budget_bytes": FILE_WARN,
                             "error_bytes": FILE_ERROR})

    # ---- family totals
    groups: dict[str, dict] = {}
    for name in GROUP_ORDER:
        members = [f for f in files if f[1] == name]
        raw_total = sum(f[2] for f in members)
        gz_total = sum(f[3] for f in members)
        groups[name] = {
            "files": len(members),
            "raw_bytes": raw_total,
            "gz_bytes": gz_total,
        }
    for name in GROUP_ORDER:
        raw_budget, gz_budget = GROUP_BUDGETS[name]
        raw_total = groups[name]["raw_bytes"]
        gz_total = groups[name]["gz_bytes"]
        for total, budget, over_kind, warn_kind in (
            (raw_total, raw_budget,
             "G1_group_raw_over_error", "G2_group_raw_over_warn"),
            (gz_total, gz_budget,
             "G3_group_gz_over_error", "G4_group_gz_over_warn"),
        ):
            warn_line = int(budget * GROUP_WARN_FRACTION)
            if total > budget:
                findings.append({"kind": over_kind, "group": name,
                                 "bytes": total, "budget_bytes": budget})
            elif total > warn_line:
                findings.append({"kind": warn_kind, "group": name,
                                 "bytes": total, "budget_bytes": warn_line,
                                 "error_bytes": budget})
        groups[name]["raw_budget_bytes"] = raw_budget
        groups[name]["gz_budget_bytes"] = gz_budget

    # ---- per-page first-load text chain
    pages: list[dict] = []
    for posix, group, raw, gz in files:
        if group != "html":
            continue
        text = Path(posix).read_text(
            encoding="utf-8", errors="replace")
        walker = _RefWalker()
        walker.feed(text)
        page_dir_rel = posix.relative_to(root_posix).parent.parts
        chain_paths: set[PurePosixPath] = set()
        skipped = {"scheme": 0, "fragment": 0, "protocol_relative": 0,
                   "escaped_root": 0, "empty": 0}
        missing = 0
        for ref in walker.stylesheet_refs + walker.script_refs:
            target, reason = _classify_ref(ref, page_dir_rel, root_posix)
            if target is None or reason != "ok":
                skipped[reason] += 1
                continue
            if target in chain_paths:
                continue
            if not Path(target).is_file():
                missing += 1
                continue
            chain_paths.add(target)
        chain_bytes = raw + sum(
            Path(t).stat().st_size for t in chain_paths)
        rel = posix.relative_to(root_posix).as_posix()
        pages.append({
            "path": rel,
            "html_bytes": raw,
            "css_js_bytes": chain_bytes - raw,
            "first_load_text_bytes": chain_bytes,
            "chain_files": sorted(t.relative_to(root_posix).as_posix()
                                  for t in chain_paths),
            "refs_missing": missing,
            "refs_skipped": skipped,
        })

    for page in sorted(pages, key=lambda p: p["path"]):
        total = page["first_load_text_bytes"]
        if total > PAGE_ERROR:
            findings.append({"kind": "P1_page_first_load_over_error",
                             "path": page["path"], "bytes": total,
                             "budget_bytes": PAGE_ERROR})
        elif total > PAGE_WARN:
            findings.append({"kind": "P2_page_first_load_over_warn",
                             "path": page["path"], "bytes": total,
                             "budget_bytes": PAGE_WARN,
                             "error_bytes": PAGE_ERROR})

    findings.sort(key=lambda f: (f["kind"], f.get("path", f.get("group", ""))))
    advisories.sort(key=lambda a: a["path"])
    largest.sort(key=lambda f: (-f["raw_bytes"], f["path"]))
    pages.sort(key=lambda p: (-p["first_load_text_bytes"], p["path"]))

    return {
        "schema": SCHEMA,
        "site": site.resolve().as_posix(),
        "files_scanned": len(files),
        "pages_scanned": len(pages),
        "options": {
            "include_pycache": include_pycache,
            "file_warn_bytes": FILE_WARN,
            "file_error_bytes": FILE_ERROR,
            "page_warn_bytes": PAGE_WARN,
            "page_error_bytes": PAGE_ERROR,
            "group_warn_fraction": GROUP_WARN_FRACTION,
        },
        "groups": groups,
        "total_raw_bytes": sum(f[2] for f in files),
        "total_gz_bytes": sum(f[3] for f in files),
        "largest_files": largest,
        "pages": pages,
        "findings": findings,
        "advisories": advisories,
    }


def _kb(n: int) -> str:
    return f"{n / KIB:,.1f}"


def render_md(payload: dict, top: int = 12) -> str:
    out: list[str] = []
    out.append("# Site size budget — l3-portfolio/site-size-budget/v1\n")
    out.append(f"Root: `{payload['site']}` · files scanned: "
               f"{payload['files_scanned']} · pages: {payload['pages_scanned']}"
               f" · total raw: {_kb(payload['total_raw_bytes'])} KiB · "
               f"gzip-proxy: {_kb(payload['total_gz_bytes'])} KiB\n")
    out.append("| family | files | raw KiB | gz KiB | raw budget KiB | "
               "gz budget KiB | band |")
    out.append("|---|---:|---:|---:|---:|---:|---|")
    for name in GROUP_ORDER:
        g = payload["groups"][name]
        kinds = {f["kind"] for f in payload["findings"]
                 if f.get("group") == name}
        band = ("error" if kinds & {"G1_group_raw_over_error",
                                    "G3_group_gz_over_error"}
                else "warn" if kinds & {"G2_group_raw_over_warn",
                                         "G4_group_gz_over_warn"}
                else "ok")
        out.append(f"| {name} | {g['files']} | {_kb(g['raw_bytes'])} | "
                   f"{_kb(g['gz_bytes'])} | {_kb(g['raw_budget_bytes'])} | "
                   f"{_kb(g['gz_budget_bytes'])} | {band} |")
    out.append("")
    o = payload["options"]
    out.append(f"Per-file band: warn {o['file_warn_bytes'] // KIB} KiB / "
               f"error {o['file_error_bytes'] // KIB} KiB. First-load text "
               f"chain per page: warn {o['page_warn_bytes'] // KIB} KiB / "
               f"error {o['page_error_bytes'] // KIB} KiB (raw bytes, "
               "HTML + local stylesheets + local scripts; media excluded — "
               "W257 owns media weight). Family warn line: "
               f"{int(o['group_warn_fraction'] * 100)}% of budget. "
               "`__pycache__`/`*.pyc` excluded unless --include-pycache.\n")
    out.append(f"## Largest text assets (top {top}, raw bytes)")
    out.append("| path | family | raw KiB | gz KiB |")
    out.append("|---|---|---:|---:|")
    for f in payload["largest_files"][:top]:
        out.append(f"| `{f['path']}` | {f['group']} | "
                   f"{_kb(f['raw_bytes'])} | {_kb(f['gz_bytes'])} |")
    out.append("")
    over_pages = [p for p in payload["pages"]
                  if p["first_load_text_bytes"] > payload["options"]["page_warn_bytes"]]
    out.append(f"## Heaviest first-load text chains over the warn band "
               f"({len(over_pages)} of {payload['pages_scanned']} pages)")
    out.append("| path | page KiB | chain KiB | first-load KiB |")
    out.append("|---|---:|---:|---:|")
    for p in over_pages[:top]:
        out.append(f"| `{p['path']}` | {_kb(p['html_bytes'])} | "
                   f"{_kb(p['css_js_bytes'])} | "
                   f"{_kb(p['first_load_text_bytes'])} |")
    out.append("")
    out.append(f"## Findings ({len(payload['findings'])})")
    if payload["findings"]:
        out.append("| kind | subject | bytes | budget |")
        out.append("|---|---|---:|---:|")
        for f in payload["findings"]:
            subject = f.get("path", f.get("group", ""))
            budget = f.get("budget_bytes", f.get("error_bytes", 0))
            out.append(f"| {f['kind']} | `{subject}` | "
                       f"{_kb(f.get('bytes', f.get('raw_bytes', 0)))} | "
                       f"{_kb(budget)} |")
    else:
        out.append("none")
    out.append("")
    out.append(f"## Advisories ({len(payload['advisories'])}, rc-neutral)")
    if payload["advisories"]:
        for a in payload["advisories"][:top]:
            out.append(f"- {a['kind']}: `{a['path']}` ({a['group']})")
        if len(payload["advisories"]) > top:
            out.append(f"- … {len(payload['advisories']) - top} more")
    else:
        out.append("none")
    out.append("")
    out.append("Budget rationale: MDN *Performance budgets* (warning + error "
               "levels; a budget is a limit to prevent regressions), Osmani "
               "*The Cost of JavaScript* (<170 KB mobile JS compressed), "
               "web.dev *Fast load times*. Compressed column is zlib level 9 "
               "as a gzip proxy; brotli on a CDN is typically smaller.")
    out.append("")
    return "\n".join(out)


def resolve_exit(payload: dict) -> int:
    kinds = {f["kind"] for f in payload["findings"]}
    if kinds & {"F1_file_over_error", "G1_group_raw_over_error",
                "G3_group_gz_over_error", "P1_page_first_load_over_error"}:
        return 2
    if kinds:
        return 1
    return 0


def _parse_override(spec: str):
    name, sep, value = spec.partition("=")
    if not sep or name not in GROUP_BUDGETS or not value.isdigit():
        raise ValueError(f"bad --max-group {spec!r}; want NAME=BYTES "
                         f"(NAME in {', '.join(GROUP_ORDER)})")
    return name, int(value)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="check_site_size_budget.py",
        description="Static-site HTML/CSS/JS/SVG/JSON byte-budget auditor "
                    "(raw + gzip-proxy; per file, per family, per-page "
                    "first-load text chain). rc 0 clean / 1 warn / 2 error "
                    "/ 3 usage-IO.")
    ap.add_argument("--site", default=str(DEFAULT_SITE),
                    help="site root to scan (default: repo site/)")
    ap.add_argument("--top", type=int, default=12,
                    help="rows in the Markdown largest-files table")
    ap.add_argument("--max-file-warn", type=int, default=None,
                    help="per-file warn band, bytes")
    ap.add_argument("--max-file-error", type=int, default=None,
                    help="per-file error band, bytes")
    ap.add_argument("--max-page-warn", type=int, default=None,
                    help="first-load text chain warn band, bytes")
    ap.add_argument("--max-page-error", type=int, default=None,
                    help="first-load text chain error band, bytes")
    ap.add_argument("--max-group", action="append", default=[],
                    metavar="NAME=BYTES",
                    help="override a family RAW budget (repeatable), e.g. "
                         "--max-group js=1048576")
    ap.add_argument("--include-pycache", action="store_true",
                    help="count __pycache__ dirs and *.pyc files")
    ap.add_argument("--json", action="store_true",
                    help="print the JSON payload to stdout")
    ap.add_argument("--json-out", default=None, metavar="PATH",
                    help="write the JSON payload to PATH (outside the tree)")
    ap.add_argument("--md", action="store_true",
                    help="also print the Markdown report")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the default Markdown summary")
    args = ap.parse_args(argv)

    global FILE_WARN, FILE_ERROR, PAGE_WARN, PAGE_ERROR
    reset_budgets()
    if args.max_file_warn is not None:
        FILE_WARN = args.max_file_warn
    if args.max_file_error is not None:
        FILE_ERROR = args.max_file_error
    if args.max_page_warn is not None:
        PAGE_WARN = args.max_page_warn
    if args.max_page_error is not None:
        PAGE_ERROR = args.max_page_error
    if FILE_WARN > FILE_ERROR or PAGE_WARN > PAGE_ERROR:
        print("size-budget: warn band must not exceed error band",
              file=sys.stderr)
        return 3
    try:
        for spec in args.max_group:
            name, value = _parse_override(spec)
            _, gz_budget = GROUP_BUDGETS[name]
            GROUP_BUDGETS[name] = (value, gz_budget)
    except ValueError as exc:
        print(f"size-budget: {exc}", file=sys.stderr)
        return 3

    site = Path(args.site)
    if not site.is_dir():
        print(f"size-budget: not a directory: {site}", file=sys.stderr)
        return 3

    payload = scan(site, include_pycache=args.include_pycache)

    try:
        if args.json_out:
            Path(args.json_out).write_text(
                json.dumps(payload, indent=2, sort_keys=True) + "\n",
                encoding="utf-8")
    except OSError as exc:
        print(f"size-budget: cannot write {args.json_out}: {exc}",
              file=sys.stderr)
        return 3

    rc = resolve_exit(payload)
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    if args.md or not (args.json or args.quiet):
        print(render_md(payload, top=args.top), end="")
    if args.quiet and not args.json:
        counts: dict[str, int] = {}
        for f in payload["findings"]:
            counts[f["kind"]] = counts.get(f["kind"], 0) + 1
        print("SIZE_BUDGET "
              + ("CLEAN" if rc == 0 else "DIRTY")
              + f" rc={rc} files={payload['files_scanned']} "
                f"pages={payload['pages_scanned']} "
                f"findings={len(payload['findings'])} "
                f"advisories={len(payload['advisories'])} "
                + " ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
