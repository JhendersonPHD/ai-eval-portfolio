#!/usr/bin/env python3
"""check_asset_budgets.py — transfer-size & inline-payload asset-budget auditor.

Wave 239 (2026-12-23) · schema ``l3-portfolio/asset-budget-audit/v1``.

Pure stdlib (``re`` + ``pathlib`` + ``zlib`` + ``json`` + ``hashlib``),
read-only, offline, deterministic, no clock, no network, no browser, no
third-party parser, no image decoder. Strict L3 air-gap: the only inputs are
the HTML pages under ``site/`` and the local ``.js``/``.css`` files they
reference. Nothing is written, downloaded or mutated.


Why this module exists (the gap, stated precisely)
--------------------------------------------------
The site already has three size auditors, and none of them measures what this
one does:

* ``scripts/check_bundle_and_cdn.py`` (W234) owns the **raw-file** bundle laws:
  ``B2`` per-file ``.css``/``.js`` ceiling (320 KB raw), ``B3`` per-page
  referenced-bundle total (640 KB raw), ``B5`` site-wide top-level bundle
  ratchet (1792 KB raw). Every one of those numbers is **bytes on disk**.
  A browser on a CDN-free origin pays the **transfer** number instead: the
  296.4 KB ``ot-span-sim-data.js`` island ships as ~75 KB deflate, and the
  inverse hazard — a payload that *stops* compressing (base64 video frames,
  pasted data-URI posters, an already-compressed blob inlined into a data
  island) — is completely invisible to a raw-byte ceiling, because it can sit
  comfortably under 320 KB raw while costing 300 KB on the wire.
* ``scripts/check_page_weight.py`` (W257) owns images, intrinsic pixels and a
  20 MB page-total that *includes video*. It never splits a page into the code
  a navigation actually downloads, and it skips external refs by design.
* ``scripts/check_asset_refs.py`` (W265) owns ``?v=`` cache-busting
  consistency. It never measures a byte size.

The unowned surface, measured on the live tree before a single line of law
was written (2026-12-23):

* **Inline payload bypasses every file-level law.** The pages carry
  ``827 KB`` of inline ``<script>`` and ``170 KB`` of inline ``<style>`` text.
  ``B2``/``B3``/``B5`` read files on disk and therefore see *none* of it: a
  200 KB paste inside ``index.html`` grows the heaviest page and never trips a
  bundle gate, and inline code re-downloads on every navigation because it has
  no URL to be cached under.
* **Nothing measures transfer bytes.** No checker in the repo compresses an
  asset; ``ls site/**/*.br`` / ``*.gz`` is empty, so the on-disk size is the
  *worst case* a visitor pays if the host never compresses, and the deflate
  figure is the *best case* under gzip-max-equivalent. Both ends matter.
* **Duplicate inline blocks are invisible.** A single ``23.6 KB`` script block
  is copy-pasted across ``7`` pages (141.7 KB shipped where 23.6 KB + six
  cache hits would do). Site-wide, duplicated inline blocks waste ``236 KB``.
  ``tools/hook_clip_parity_audit.py`` ``E3 embed_dup`` covers duplicated
  *video* embeds only; no law covers duplicated *code*.

Every threshold below is set **above the live maximum and below the next
cliff**, i.e. the pin catches the next copy-paste rather than re-litigating a
design that already shipped — the same calibration rule ``B2``/``B3`` state.
The live run therefore reports the duplicate-inline finding and holds the
budget lines as ratchets; it does not manufacture failures.

Non-goals (deliberate, so this never duplicates a sibling)
---------------------------------------------------------
* HTML body weight, image/video bytes, intrinsic pixels → W257.
* Raw per-file / per-page / site-total bundle ceilings → W234.
* Cache-busting query consistency → W265.
* Third-party/CDN hosts → W234 ``B1``.
* ``.json`` data islands fetched at run time by JS: a statically discoverable
  budget for those needs a fetch-graph, which regex cannot give honestly.
  Reported as an explicit unknown in the JSON, not silently treated as zero.
* Compressed sizes here are a ``zlib`` level-9 **estimate** of gzip-max, not a
  measurement of what the host actually sent (no ``Content-Encoding`` probe;
  this tool is offline by charter). ``method`` says so in the report.


Laws
----
Transfer family (compressed bytes a visitor pays)
  T1 ``file_transfer_over_budget``
        A local ``.js``/``.css`` file whose estimated transfer size exceeds
        ``--max-transfer-kb`` (default 96; live max 75.4 KB).
  T2 ``page_transfer_over_budget``
        A page's estimated code weight — its own HTML transfer **plus** every
        inline block's transfer **plus** every referenced local
        ``.js``/``.css`` transfer — over ``--max-page-transfer-kb``
        (default 192; live max 159.5 KB, median 33.1 KB). Video/images are
        excluded: W257 owns them.
  T3 ``compression_ineffective``
        A local ``.js``/``.css`` file of at least ``--min-compressible-kb``
        (default 8) whose transfer/raw ratio exceeds
        ``--max-compression-ratio`` (default 0.60). Small files legitimately
        compress badly, hence the floor; live worst above the floor is 0.386.
        This is the law that catches a base64 blob pasted into a bundle.

Inline family (payload no file-level law can see)
  I1 ``inline_block_oversized``
        One inline ``<script>`` over ``--max-inline-script-kb`` (default 80;
        live max block 64.7 KB) or one inline ``<style>`` over
        ``--max-inline-style-kb`` (default 24; live max block 18.3 KB).
  I2 ``inline_page_oversized``
        A page whose total inline script+style text exceeds
        ``--max-inline-page-kb`` (default 128; live max page 76.2 KB).

Duplicate family (the caching tax)
  D1 ``duplicate_inline_block``
        An identical inline block of at least ``--dup-min-kb`` (default 8)
        appearing on more than ``--dup-max-pages`` (default 3) pages. Identical
        code belongs in one cacheable ``.js``/``.css`` file. Blocks are
        compared byte-for-byte after outer whitespace is stripped — exact
        matching only, never fuzzy, so no two different payloads merge.

Exit codes (the sibling convention): ``0`` clean · ``1`` findings ·
``2`` usage / IO error.


Usage::

    python3 scripts/check_asset_budgets.py                  # human summary
    python3 scripts/check_asset_budgets.py --json           # machine report
    python3 scripts/check_asset_budgets.py --site /tmp/fix  # fixture tree
    python3 scripts/check_asset_budgets.py --files a.html   # explicit pages
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/asset-budget-audit/v1"
REPO = Path(__file__).resolve().parent.parent
DEFAULT_SITE = REPO / "site"

DEFAULT_MAX_TRANSFER_KB = 96           # T1 (live max: ot-span-sim-data.js 75.4 KB)
DEFAULT_MAX_PAGE_TRANSFER_KB = 192     # T2 (live max: index.html 159.5 KB)
DEFAULT_MIN_COMPRESSIBLE_KB = 8        # T3 floor (small files compress poorly)
DEFAULT_MAX_COMPRESSION_RATIO = 0.60   # T3 (live worst above floor: 0.386)
DEFAULT_MAX_INLINE_SCRIPT_KB = 80      # I1 (live max block: 64.7 KB)
DEFAULT_MAX_INLINE_STYLE_KB = 24       # I1 (live max block: 18.3 KB)
DEFAULT_MAX_INLINE_PAGE_KB = 128       # I2 (live max page: 76.2 KB)
DEFAULT_DUP_MIN_KB = 8                 # D1 (the 23.6 KB / 7-page block trips)
DEFAULT_DUP_MAX_PAGES = 3              # D1
DEFAULT_MAX_DATA_URI_ATTR_KB = 32      # A1 (live max payload: 23.5 KB jpeg)
DEFAULT_MAX_DATA_URI_PAGE_KB = 96      # A1 (live max page: 58.6 KB over 4 payloads)

LAW_DESCRIPTIONS = {
    "file_transfer_over_budget": "T1 local .js/.css estimated transfer over budget",
    "page_transfer_over_budget": "T2 page code transfer (HTML+inline+bundles) over budget",
    "compression_ineffective": "T3 large .js/.css compresses worse than the ratio floor",
    "inline_block_oversized": "I1 one inline script/style block over its budget",
    "inline_page_oversized": "I2 total inline text on one page over budget",
    "duplicate_inline_block": "D1 identical inline block pasted across too many pages",
    "data_uri_attribute_oversized": "A1 base64 data-URI payload pasted into a tag attribute",
}

# ``<script>`` bodies and ``<style>`` bodies are extracted separately because a
# style block cannot legally contain a script body and the two budgets differ.
# ``.*?`` stops at the FIRST closing tag, which is exactly what an HTML parser
# does: a JS string containing "</script>" terminates the block in browsers
# too, so a non-greedy match is the faithful model, not a shortcut.
_SCRIPT_RE = re.compile(r"<script\b([^>]*)>(.*?)</script>", re.I | re.S)
_STYLE_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.I | re.S)
_SRC_ATTR_RE = re.compile(r"\bsrc\s*=", re.I)
_BUNDLE_REF_RE = re.compile(
    r"<(?:script|link)\b[^>]*?\b(?:src|href)\s*=\s*[\"']([^\"']+\.(?:js|css))[\"']",
    re.I,
)
_EXTERNAL_PREFIXES = ("http:", "https:", "//", "data:", "mailto:", "tel:", "blob:")

# ---- A1: data-URI payloads pasted into TAG ATTRIBUTES -------------------
# W257 counts image FILES, W239 I1/I2 count inline <script>/<style> BODIES;
# neither sees a base64 blob living in an attribute value, which is why the
# live tree could carry 60 KB of inlined JPEG that every sibling reported as
# zero. Attributes are read with both quote styles; unquoted attribute values
# are out of scope by design (an unquoted value cannot contain the ``,`` or
# ``;`` a data URI needs without breaking the attribute anyway).
_ATTR_RE = re.compile(r"""([A-Za-z_:][-\w:.]*)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
# A data URI inside an attribute value ends at the first whitespace, quote or
# ``)`` — the delimiters ``url(...)`` and inline CSS impose. Unencoded SVG
# data URIs containing literal spaces are therefore under-counted; that is a
# documented floor, never an over-count.
_DATA_URI_RUN_RE = re.compile(r"data:([A-Za-z0-9.+-]+/[A-Za-z0-9.+-]+)?[^,\s\"')]*,[^\s\"')]*")


def strip_inline_bodies(html: str) -> str:
    """Blank out ``<script>``/``<style>`` bodies, keeping the tags.

    A1 measures attribute payloads only. A data URI inside an inline body is
    already counted by I1/I2, so scanning bodies here would double-bill the
    same bytes under two laws.
    """
    html = _SCRIPT_RE.sub(lambda m: "<script%s></script>" % m.group(1), html)
    return _STYLE_RE.sub("<style></style>", html)


def extract_data_uri_attrs(html: str) -> List[Tuple[str, str, int]]:
    """Return ``[(attribute, mime, payload_bytes), ...]`` for attribute values.

    ``payload_bytes`` is the length of the whole ``data:`` run as it sits in
    the markup — what the browser must download, not the decoded image.
    """
    found: List[Tuple[str, str, int]] = []
    for name, dquoted, squoted in _ATTR_RE.findall(strip_inline_bodies(html)):
        value = dquoted or squoted
        if "data:" not in value.lower():
            continue
        for match in _DATA_URI_RUN_RE.finditer(value):
            found.append((name.lower(), match.group(1) or "unknown",
                          len(match.group(0))))
    return found



def transfer_bytes(data: bytes) -> int:
    """Estimated gzip-max transfer size of ``data`` (deflate level 9).

    Deterministic and offline. Level 9 is chosen over the default level 6
    because the audit asks "how small *could* this get on the wire", and a
    budget must not be able to move by changing a compression flag.
    """
    if not data:
        return 0
    return len(zlib.compress(data, 9))


def _kb(n: int) -> float:
    return round(n / 1024, 1)


def _resolve(page: Path, site: Path, url: str) -> Optional[Path]:
    """Resolve a local bundle reference against the page dir (or site root for
    a leading ``/``). Returns the file only when it exists inside ``site``.

    External schemes are dropped, and so is anything that escapes ``site`` —
    a page must not be able to launder a path outside the audited tree into a
    budget number.
    """
    clean = url.split("?")[0].split("#")[0].strip()
    if not clean or clean.lower().startswith(_EXTERNAL_PREFIXES):
        return None
    root = site.resolve()
    target = (root / clean.lstrip("/")).resolve() if clean.startswith("/") \
        else (page.parent / clean).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return None
    return target if target.is_file() else None


def extract_inline(html: str) -> Tuple[List[Tuple[str, str]], int, int]:
    """Return ``[(kind, body), ...]`` plus the raw script/style byte totals.

    ``kind`` is ``"script"`` or ``"style"``. ``<script src=...>`` carries no
    body worth budgeting; a bodyless tag is skipped so an empty
    ``<script src="x.js"></script>`` cannot register as zero-byte inline.
    """
    blocks: List[Tuple[str, str]] = []
    script_bytes = 0
    style_bytes = 0
    for attrs, body in _SCRIPT_RE.findall(html):
        if _SRC_ATTR_RE.search(attrs):
            continue
        if not body.strip():
            continue
        blocks.append(("script", body.strip()))
        script_bytes += len(body.encode("utf-8", "replace"))
    for body in _STYLE_RE.findall(html):
        if not body.strip():
            continue
        blocks.append(("style", body.strip()))
        style_bytes += len(body.encode("utf-8", "replace"))
    return blocks, script_bytes, style_bytes


class Finding:
    __slots__ = ("rule", "file", "detail")

    def __init__(self, rule: str, file: str, detail: str) -> None:
        self.rule = rule
        self.file = file
        self.detail = detail

    def as_dict(self) -> Dict[str, str]:
        return {"rule": self.rule, "file": self.file, "detail": self.detail}


def audit_site(site: Path,
               pages: Optional[List[Path]] = None,
               max_transfer_kb: int = DEFAULT_MAX_TRANSFER_KB,
               max_page_transfer_kb: int = DEFAULT_MAX_PAGE_TRANSFER_KB,
               min_compressible_kb: int = DEFAULT_MIN_COMPRESSIBLE_KB,
               max_compression_ratio: float = DEFAULT_MAX_COMPRESSION_RATIO,
               max_inline_script_kb: int = DEFAULT_MAX_INLINE_SCRIPT_KB,
               max_inline_style_kb: int = DEFAULT_MAX_INLINE_STYLE_KB,
               max_inline_page_kb: int = DEFAULT_MAX_INLINE_PAGE_KB,
               dup_min_kb: int = DEFAULT_DUP_MIN_KB,
               dup_max_pages: int = DEFAULT_DUP_MAX_PAGES,
               max_data_uri_attr_kb: int = DEFAULT_MAX_DATA_URI_ATTR_KB,
               max_data_uri_page_kb: int = DEFAULT_MAX_DATA_URI_PAGE_KB) -> Dict[str, Any]:
    """Measure every budget law over ``site`` and return the JSON-ready report.

    Read-only. All collections are sorted before they reach the output so two
    runs on an unchanged tree are byte-identical.
    """
    site = site.resolve()
    html_files = sorted(pages) if pages else sorted(site.rglob("*.html"))

    findings: List[Finding] = []
    files_report: List[Dict[str, Any]] = []
    pages_report: List[Dict[str, Any]] = []
    dup_index: Dict[Tuple[str, str], Dict[str, Any]] = {}

    unresolved = 0
    external_skipped = 0
    worst_data_uri_payload = 0

    # ---- per-file transfer + ratio (T1, T3) ------------------------------
    sizes: Dict[Path, Tuple[int, int]] = {}
    for suffix in (".js", ".css"):
        for path in sorted(site.rglob("*" + suffix)):
            if not path.is_file():
                continue
            data = path.read_bytes()
            raw = len(data)
            trans = transfer_bytes(data)
            sizes[path] = (raw, trans)
            rel = str(path.relative_to(site))
            files_report.append({
                "file": rel,
                "kind": suffix[1:],
                "raw_bytes": raw,
                "raw_kb": _kb(raw),
                "transfer_bytes": trans,
                "transfer_kb": _kb(trans),
                "ratio": round(trans / raw, 3) if raw else 0.0,
            })
            if trans > max_transfer_kb * 1024:
                findings.append(Finding(
                    "file_transfer_over_budget", rel,
                    f"transfer {_kb(trans)} KB > {max_transfer_kb} KB "
                    f"(raw {_kb(raw)} KB, ratio {trans / raw:.3f})"))
            if raw >= min_compressible_kb * 1024:
                ratio = trans / raw if raw else 0.0
                if ratio > max_compression_ratio:
                    findings.append(Finding(
                        "compression_ineffective", rel,
                        f"ratio {ratio:.3f} > {max_compression_ratio:.2f} at "
                        f"{_kb(raw)} KB raw -> {_kb(trans)} KB transfer"))

    # ---- per page: inline (I1, I2), transfer (T2), duplicates (D1) -------
    for page in html_files:
        html = page.read_text(encoding="utf-8", errors="replace")
        rel_page = str(page.relative_to(site)) if page.is_relative_to(site) else str(page)

        blocks, script_bytes, style_bytes = extract_inline(html)
        inline_raw = script_bytes + style_bytes
        inline_transfer = transfer_bytes(
            "".join(b for _, b in blocks).encode("utf-8", "replace"))

        for kind, body in blocks:
            limit = max_inline_script_kb if kind == "script" else max_inline_style_kb
            size = len(body.encode("utf-8", "replace"))
            if size > limit * 1024:
                findings.append(Finding(
                    "inline_block_oversized", rel_page,
                    f"inline <{kind}> block {_kb(size)} KB > {limit} KB"))

        if inline_raw > max_inline_page_kb * 1024:
            findings.append(Finding(
                "inline_page_oversized", rel_page,
                f"inline script+style {_kb(inline_raw)} KB > {max_inline_page_kb} KB "
                f"({len(blocks)} blocks, none cached by URL)"))

        # A browser fetches each unique URL once per page load, so repeated
        # references to the same bundle are counted once: over-counting would
        # invent bytes nobody pays. ``bundle_refs`` stays the raw tag count so
        # the report still shows the markup smell.
        seen_targets: set = set()
        bundle_refs = 0
        bundle_transfer = 0
        for url in _BUNDLE_REF_RE.findall(html):
            if url.lower().startswith(_EXTERNAL_PREFIXES):
                external_skipped += 1
                continue
            target = _resolve(page, site, url)
            if target is None:
                unresolved += 1
                continue
            bundle_refs += 1
            if target in seen_targets:
                continue
            seen_targets.add(target)
            # ``sizes`` is keyed by the case-sensitive rglob; a ``.JS``/``.CSS``
            # file on a case-sensitive FS matches the case-insensitive ref regex
            # but misses that scan, so fall back to measuring it directly.
            known = sizes.get(target)
            bundle_transfer += (known[1] if known
                                else transfer_bytes(target.read_bytes()))

        page_transfer = transfer_bytes(page.read_bytes()) + inline_transfer + bundle_transfer

        # A1: data-URI payloads in attributes. Counted separately from T2 on
        # purpose — T2 models the code a navigation downloads and excludes
        # media, and a base64 JPEG in an attribute IS media; folding it into
        # T2 would double-bill it against the image exclusion this module
        # promises W257.
        data_uris = extract_data_uri_attrs(html)
        data_uri_bytes = sum(size for _name, _mime, size in data_uris)
        if data_uris:
            worst_data_uri_payload = max(worst_data_uri_payload,
                                         max(size for _n, _m, size in data_uris))
        for attr_name, mime, size in data_uris:
            if size > max_data_uri_attr_kb * 1024:
                findings.append(Finding(
                    "data_uri_attribute_oversized", rel_page,
                    f"{attr_name}= data URI ({mime}) {_kb(size)} KB > "
                    f"{max_data_uri_attr_kb} KB (extract to an image file)"))
        if data_uri_bytes > max_data_uri_page_kb * 1024:
            findings.append(Finding(
                "data_uri_attribute_oversized", rel_page,
                f"{len(data_uris)} data-URI attribute payload(s) total "
                f"{_kb(data_uri_bytes)} KB > {max_data_uri_page_kb} KB "
                f"(uncacheable: re-downloaded on every navigation)"))

        pages_report.append({
            "page": rel_page,
            "inline_script_kb": _kb(script_bytes),
            "inline_style_kb": _kb(style_bytes),
            "inline_blocks": len(blocks),
            "bundle_refs": bundle_refs,
            "page_transfer_kb": _kb(page_transfer),
            "data_uri_attrs": len(data_uris),
            "data_uri_kb": _kb(data_uri_bytes),
        })
        if page_transfer > max_page_transfer_kb * 1024:
            findings.append(Finding(
                "page_transfer_over_budget", rel_page,
                f"code transfer {_kb(page_transfer)} KB > {max_page_transfer_kb} KB "
                f"(html+inline+{len(seen_targets)} unique bundles of {bundle_refs} refs; "
                f"images/video excluded -> W257)"))

        # D1 index: exact-body match, keyed by (kind, sha256 prefix)
        for kind, body in blocks:
            size = len(body.encode("utf-8", "replace"))
            if size < dup_min_kb * 1024:
                continue
            key = (kind, hashlib.sha256(body.encode("utf-8", "replace")).hexdigest()[:12])
            entry = dup_index.setdefault(key, {"bytes": size, "pages": []})
            entry["pages"].append(rel_page)

    for (kind, digest), entry in sorted(dup_index.items()):
        pages_seen = sorted(set(entry["pages"]))
        if len(pages_seen) <= dup_max_pages:
            continue
        copies = len(pages_seen)
        wasted = entry["bytes"] * (copies - 1)
        head = ", ".join(pages_seen[:4]) + (", ..." if copies > 4 else "")
        findings.append(Finding(
            "duplicate_inline_block", pages_seen[0],
            f"inline <{kind}> block {_kb(entry['bytes'])} KB identical on "
            f"{copies} pages [{digest}] > {dup_max_pages}; {_kb(wasted)} KB shipped "
            f"redundantly (extract to one .{ 'js' if kind == 'script' else 'css'} file) "
            f"-> {head}"))

    findings.sort(key=lambda f: (f.rule, f.file, f.detail))
    files_report.sort(key=lambda f: (-f["transfer_bytes"], f["file"]))
    pages_report.sort(key=lambda p: (-p["page_transfer_kb"], p["page"]))

    tot_raw = sum(f["raw_bytes"] for f in files_report)
    tot_tr = sum(f["transfer_bytes"] for f in files_report)
    return {
        "files_report": files_report,
        "pages_report": pages_report,
        "schema": SCHEMA,
        "site": str(site),
        "method": {
            "transfer": "zlib level-9 deflate estimate (gzip-max equivalent); "
                        "the site ships no .br/.gz artifacts, so on-disk bytes "
                        "are the worst case a visitor pays",
            "inline": "regex over <script>/<style> bodies, first-closing-tag "
                      "semantics (matches HTML parsing)",
            "excluded": "image/video/document bytes (W257), raw-file ceilings "
                        "(W234 B2/B3/B5), ?v= consistency (W265), run-time "
                        "fetched .json islands (needs a fetch graph)",
        },
        "budgets": {
            "max_transfer_kb": max_transfer_kb,
            "max_page_transfer_kb": max_page_transfer_kb,
            "min_compressible_kb": min_compressible_kb,
            "max_compression_ratio": max_compression_ratio,
            "max_inline_script_kb": max_inline_script_kb,
            "max_inline_style_kb": max_inline_style_kb,
            "max_inline_page_kb": max_inline_page_kb,
            "dup_min_kb": dup_min_kb,
            "dup_max_pages": dup_max_pages,
            "max_data_uri_attr_kb": max_data_uri_attr_kb,
            "max_data_uri_page_kb": max_data_uri_page_kb,
        },
        "counts": {
            "html_pages": len(html_files),
            "js_css_files": len(files_report),
            "duplicate_candidate_blocks": len(dup_index),
            "unresolved_bundle_refs": unresolved,
            "external_refs_skipped": external_skipped,
            "data_uri_attrs": sum(p["data_uri_attrs"] for p in pages_report),
        },
        "totals": {
            "js_css_raw_kb": _kb(tot_raw),
            "js_css_transfer_kb": _kb(tot_tr),
            "ratio": round(tot_tr / tot_raw, 3) if tot_raw else 0.0,
            "inline_raw_kb": _kb(sum(p["inline_script_kb"] + p["inline_style_kb"]
                                     for p in pages_report) * 1024),
            "data_uri_attr_kb": _kb(sum(p["data_uri_kb"] for p in pages_report) * 1024),
            "worst_data_uri_attr_kb": max((p["data_uri_kb"] for p in pages_report),
                                          default=0.0),
            "worst_data_uri_payload_kb": _kb(worst_data_uri_payload),
            "worst_file_transfer_kb": max((f["transfer_kb"] for f in files_report), default=0.0),
            "worst_page_transfer_kb": max((p["page_transfer_kb"] for p in pages_report), default=0.0),
        },
        "by_law": {},
        "findings": [f.as_dict() for f in findings],
    }


def _summarize(report: Dict[str, Any]) -> None:
    by_law: Dict[str, int] = {}
    for f in report["findings"]:
        by_law[f["rule"]] = by_law.get(f["rule"], 0) + 1
    report["by_law"] = dict(sorted(by_law.items()))


def render(report: Dict[str, Any]) -> str:
    lines = [
        f"check_asset_budgets — {report['site']}",
        f"  {report['counts']['html_pages']} pages · "
        f"{report['counts']['js_css_files']} js/css files · "
        f"raw {report['totals']['js_css_raw_kb']} KB -> "
        f"transfer {report['totals']['js_css_transfer_kb']} KB "
        f"(ratio {report['totals']['ratio']})",
        f"  inline total {report['totals']['inline_raw_kb']} KB · "
        f"worst file transfer {report['totals']['worst_file_transfer_kb']} KB · "
        f"worst page transfer {report['totals']['worst_page_transfer_kb']} KB",
        f"  unresolved bundle refs {report['counts']['unresolved_bundle_refs']} · "
        f"external refs skipped {report['counts']['external_refs_skipped']} "
        f"(W234 B1/B4 own those)",
        f"  data-URI attribute payloads {report['counts']['data_uri_attrs']} · "
        f"{report['totals']['data_uri_attr_kb']} KB total · "
        f"worst page {report['totals']['worst_data_uri_attr_kb']} KB (A1)",
    ]
    if not report["findings"]:
        lines.append("  OK — every transfer, inline and duplicate budget holds.")
    else:
        lines.append(f"  {len(report['findings'])} finding(s):")
        for f in report["findings"]:
            lines.append(f"    [{LAW_DESCRIPTIONS.get(f['rule'], f['rule'])}] "
                         f"{f['file']}: {f['detail']}")
    return "\n".join(lines)


DIFF_SCHEMA = "l3-portfolio/asset-budget-diff/v1"


def _finding_key(f: Dict[str, Any]) -> Tuple[str, str]:
    """Stable identity of a finding: (law, file).

    ``detail`` is deliberately NOT part of the key. It embeds measured sizes
    and the page list, so a one-byte edit to a duplicated block would otherwise
    re-report every finding on that page as brand new and make the ratchet
    useless. Drift inside a known finding is reported separately, as
    ``changed_findings``.
    """
    return (str(f.get("rule", "")), str(f.get("file", "")))


def _group(findings: List[Dict[str, Any]]) -> Dict[Tuple[str, str], List[str]]:
    out: Dict[Tuple[str, str], List[str]] = {}
    for f in findings:
        out.setdefault(_finding_key(f), []).append(str(f.get("detail", "")))
    for details in out.values():
        details.sort()
    return out


def diff_reports(current: Dict[str, Any], baseline: Dict[str, Any]) -> Dict[str, Any]:
    """Compare a fresh audit against a stored ``--json`` report.

    Set semantics on (law, file): a finding absent from the baseline is a
    regression, one absent from the current run is an improvement, and one
    present in both whose detail text moved is an advisory only — a size that
    drifts by a few bytes is not a new law violation, and the totals deltas
    below make the drift visible without failing the gate.
    """
    cur = _group(current.get("findings", []))
    base = _group(baseline.get("findings", []))

    def _rows(group: Dict[Tuple[str, str], List[str]],
              keys) -> List[Dict[str, str]]:
        rows = []
        for key in keys:
            for detail in group[key]:
                rows.append({"rule": key[0], "file": key[1], "detail": detail})
        return rows

    new_keys = sorted(cur.keys() - base.keys())
    resolved_keys = sorted(base.keys() - cur.keys())
    shared = sorted(cur.keys() & base.keys())

    changed = [
        {"rule": key[0], "file": key[1],
         "baseline_detail": base[key][0], "detail": cur[key][0]}
        for key in shared if base[key] != cur[key]
    ]

    totals_delta: Dict[str, Dict[str, Any]] = {}
    cur_totals = current.get("totals", {})
    base_totals = baseline.get("totals", {})
    for name in sorted(set(cur_totals) & set(base_totals)):
        now, was = cur_totals[name], base_totals[name]
        if isinstance(now, (int, float)) and isinstance(was, (int, float)):
            totals_delta[name] = {"baseline": was, "current": now,
                                  "delta": round(now - was, 3)}

    cur_budgets = current.get("budgets", {})
    base_budgets = baseline.get("budgets", {})
    budgets_changed = sorted(
        k for k in set(cur_budgets) | set(base_budgets)
        if cur_budgets.get(k) != base_budgets.get(k))

    return {
        "schema": DIFF_SCHEMA,
        "baseline_schema": baseline.get("schema"),
        "new_findings": _rows(cur, new_keys),
        "resolved_findings": _rows(base, resolved_keys),
        "changed_findings": changed,
        "counts": {
            "new": sum(len(cur[k]) for k in new_keys),
            "resolved": sum(len(base[k]) for k in resolved_keys),
            "changed": len(changed),
        },
        "totals_delta": totals_delta,
        "budgets_changed": budgets_changed,
        "regressed": bool(new_keys),
    }


def render_diff(diff: Dict[str, Any]) -> str:
    lines = [
        f"baseline diff — {diff['counts']['new']} new · "
        f"{diff['counts']['resolved']} resolved · "
        f"{diff['counts']['changed']} changed",
    ]
    if diff["budgets_changed"]:
        lines.append("  WARNING budgets differ from baseline: "
                     + ", ".join(diff["budgets_changed"])
                     + " — findings may be threshold artifacts, not tree changes")
    for f in diff["new_findings"]:
        lines.append(f"  + NEW      [{f['rule']}] {f['file']}: {f['detail']}")
    for f in diff["resolved_findings"]:
        lines.append(f"  - RESOLVED [{f['rule']}] {f['file']}: {f['detail']}")
    for f in diff["changed_findings"]:
        lines.append(f"  ~ CHANGED  [{f['rule']}] {f['file']}: {f['detail']}")
    for name, row in diff["totals_delta"].items():
        if row["delta"]:
            lines.append(f"  = {name}: {row['baseline']} -> {row['current']} "
                         f"({row['delta']:+})")
    if not diff["new_findings"]:
        lines.append("  ratchet holds — no finding absent from the baseline.")
    return "\n".join(lines)


# ---- F1: per-file size budgets (images / SVG / JSON fixtures) -----------
# The HTML laws above price transfer and inline payloads; nothing priced
# the asset FILES themselves. Budgets sit just above the live maxima
# measured 2026-12-31 (site og png 327.1 KiB, svg 148.4 KiB) so a new
# oversized asset trips without flagging the corpus. Default roots are
# the transfer corpus only (site/, assets/); runs/ holds QA screenshots
# and evidence charts, not shipped assets.
DEFAULT_FILE_BUDGETS_KB = {".png": 350, ".jpg": 350, ".jpeg": 350,
                           ".webp": 350, ".gif": 350, ".svg": 150,
                           ".json": 512}
DEFAULT_FILE_BUDGET_ROOTS = ("site", "assets")


def scan_file_budgets(roots, budgets=None):
    """Return [(path, kind, size_kib, budget_kib)] for files over budget.

    ``roots`` may be Paths or strings; missing roots are skipped. Only
    extensions in ``budgets`` are considered; comparison is strict
    greater-than (a file exactly at budget passes).
    """
    budgets = DEFAULT_FILE_BUDGETS_KB if budgets is None else budgets
    over = []
    for root in roots:
        root = Path(root)
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
            if not path.is_file() or ".git" in path.parts:
                continue
            budget = budgets.get(path.suffix.lower())
            if budget is not None and path.stat().st_size > budget * 1024:
                over.append((str(path), path.suffix.lower(),
                             _kb(path.stat().st_size), budget))
    return over


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Offline asset transfer/inline/duplicate budget audit.")
    ap.add_argument("--file-budgets", action="store_true",
                    help="scan site/assets asset FILES (images, SVG, JSON) "
                         "against per-extension KB budgets instead of HTML laws")
    ap.add_argument("--site", default=str(DEFAULT_SITE), help="site root (default: repo site/)")
    ap.add_argument("--files", nargs="*", default=None,
                    help="explicit page list instead of rglob over --site")
    ap.add_argument("--max-transfer-kb", type=int, default=DEFAULT_MAX_TRANSFER_KB)
    ap.add_argument("--max-page-transfer-kb", type=int, default=DEFAULT_MAX_PAGE_TRANSFER_KB)
    ap.add_argument("--min-compressible-kb", type=int, default=DEFAULT_MIN_COMPRESSIBLE_KB)
    ap.add_argument("--max-compression-ratio", type=float, default=DEFAULT_MAX_COMPRESSION_RATIO)
    ap.add_argument("--max-inline-script-kb", type=int, default=DEFAULT_MAX_INLINE_SCRIPT_KB)
    ap.add_argument("--max-inline-style-kb", type=int, default=DEFAULT_MAX_INLINE_STYLE_KB)
    ap.add_argument("--max-inline-page-kb", type=int, default=DEFAULT_MAX_INLINE_PAGE_KB)
    ap.add_argument("--dup-min-kb", type=int, default=DEFAULT_DUP_MIN_KB)
    ap.add_argument("--dup-max-pages", type=int, default=DEFAULT_DUP_MAX_PAGES)
    ap.add_argument("--max-data-uri-attr-kb", type=int, default=DEFAULT_MAX_DATA_URI_ATTR_KB)
    ap.add_argument("--max-data-uri-page-kb", type=int, default=DEFAULT_MAX_DATA_URI_PAGE_KB)
    ap.add_argument("--json", action="store_true", help="machine report on stdout")
    ap.add_argument("--baseline", default=None, metavar="REPORT_JSON",
                    help="diff against a stored --json report (same schema). "
                         "Exit code then reports REGRESSIONS ONLY: 1 when a "
                         "finding absent from the baseline appears, 0 when the "
                         "only findings are ones the baseline already records.")
    ap.add_argument("--write-baseline", default=None, metavar="REPORT_JSON",
                    help="write this run's report as JSON to PATH (the file "
                         "--baseline later compares against)")
    args = ap.parse_args(argv)

    if args.file_budgets:
        roots = [REPO / r for r in DEFAULT_FILE_BUDGET_ROOTS]
        over = scan_file_budgets(roots)
        if args.json:
            print(json.dumps({"checked_roots": [str(r) for r in roots],
                              "budgets_kb": DEFAULT_FILE_BUDGETS_KB,
                              "over_budget": [
                                  {"file": p, "kind": k, "size_kib": s,
                                   "budget_kib": b}
                                  for p, k, s, b in over]}, indent=2))
        else:
            for path, kind, size, budget in over:
                print(f"  {path}: {kind} {size} KiB > {budget} KiB budget")
            print(f"OVER_BUDGET ({len(over)}): "
                  + ("all asset files within KB budgets" if not over
                     else "see files above"))
        return 1 if over else 0

    site = Path(args.site).expanduser()
    if not site.is_dir():
        print(f"check_asset_budgets: site root not found: {site}", file=sys.stderr)
        return 2

    pages: Optional[List[Path]] = None
    if args.files:
        missing = [p for p in args.files if not Path(p).is_file()]
        if missing:
            print(f"check_asset_budgets: page(s) not found: {', '.join(missing)}",
                  file=sys.stderr)
            return 2
        pages = [Path(p).resolve() for p in args.files]

    try:
        report = audit_site(
            site,
            pages=pages,
            max_transfer_kb=args.max_transfer_kb,
            max_page_transfer_kb=args.max_page_transfer_kb,
            min_compressible_kb=args.min_compressible_kb,
            max_compression_ratio=args.max_compression_ratio,
            max_inline_script_kb=args.max_inline_script_kb,
            max_inline_style_kb=args.max_inline_style_kb,
            max_inline_page_kb=args.max_inline_page_kb,
            dup_min_kb=args.dup_min_kb,
            dup_max_pages=args.dup_max_pages,
            max_data_uri_attr_kb=args.max_data_uri_attr_kb,
            max_data_uri_page_kb=args.max_data_uri_page_kb,
        )
    except OSError as exc:
        print(f"check_asset_budgets: IO error: {exc}", file=sys.stderr)
        return 2

    _summarize(report)

    if args.write_baseline:
        target = Path(args.write_baseline).expanduser()
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(
                json.dumps(report, indent=2, sort_keys=True) + "\n",
                encoding="utf-8")
        except OSError as exc:
            print(f"check_asset_budgets: cannot write baseline: {exc}",
                  file=sys.stderr)
            return 2

    if args.baseline:
        base_path = Path(args.baseline).expanduser()
        try:
            baseline = json.loads(base_path.read_text(encoding="utf-8"))
        except OSError as exc:
            print(f"check_asset_budgets: baseline not readable: {exc}",
                  file=sys.stderr)
            return 2
        except json.JSONDecodeError as exc:
            print(f"check_asset_budgets: baseline is not valid JSON: {exc}",
                  file=sys.stderr)
            return 2
        if not isinstance(baseline, dict) or "findings" not in baseline:
            print("check_asset_budgets: baseline is not a "
                  f"{SCHEMA} report (no 'findings' key)", file=sys.stderr)
            return 2
        if baseline.get("schema") != SCHEMA:
            print("check_asset_budgets: WARNING baseline schema "
                  f"{baseline.get('schema')!r} != {SCHEMA!r}",
                  file=sys.stderr)
        diff = diff_reports(report, baseline)
        if args.json:
            print(json.dumps(diff, indent=2, sort_keys=True))
        else:
            print(render_diff(diff))
        return 1 if diff["regressed"] else 0

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(render(report))
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
