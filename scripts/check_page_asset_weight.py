#!/usr/bin/env python3
"""W249 (2026-12-24) — per-page HTML/CSS/JS/image byte budget + eager-vs-deferred
Core Web Vitals weight ledger (read-only, stdlib, no network, no browser).

What the three existing size auditors do NOT do (measured live 2026-12-24):

* ``scripts/check_page_weight.py`` (W257) — image bytes/pixels plus ONE
  ``page_weight_over_budget`` total (default 20 MB, videos included). It has
  no ``<script src>`` regex at all, so every byte of JS a page pulls is
  invisible to it, and it cannot tell a 3 MB ``preload="none"`` explainer
  (zero navigation cost) from a 3 MB eager fetch (full navigation cost).
* ``scripts/check_asset_budgets.py`` (W239) — compressed **transfer** ceilings
  for ``.js``/``.css`` (T1 96 KB, T2 192 KB) and inline blocks. Images and
  video are explicitly excluded ("W257 owns them"); no load class.
* ``tools/route_weight_budget.py`` (W192) — audits a hand-written manifest of
  routes, not the real site tree.

This CLI owns the axis none of them has: **what a navigation actually
downloads**. Every local asset a page references is resolved, measured on
disk, classified by kind, and split by load class:

  eager     fetched during navigation: ``<script src>`` (also ``defer`` /
            ``async`` — the bytes hit the wire at parse time, only execution
            moves), ``<link rel=stylesheet|preload|modulepreload>``,
            ``<video poster>``, ``<img>`` without ``loading="lazy"``,
            ``<video src>`` / ``<source src>`` whose owning ``<video>`` has no
            ``preload="none"``, and any ``<source>`` outside a ``<video>``
            (conservative: the classifier never understates eager bytes).
  deferred  fetched only on demand: ``<img loading="lazy">`` and video
            sources under ``preload="none"``.

Laws
----
A1 ``eager_asset_over_limit``      [finding]  an eager asset over
        ``--max-asset-kb`` (default 250 KiB — the directive's ceiling).
A2 ``deferred_asset_over_limit``   [advisory] a deferred asset over the same
        ceiling. Reported in Markdown, never gates rc: a 3 MB lazy explainer
        costs nothing at navigation, and flagging it as a violation would
        make the eager signal unreadable. ``--strict`` promotes it.
P1 ``page_eager_over_budget``      [finding]  a page whose eager total (its own
        HTML file + every eager asset, each file counted once per page)
        exceeds ``--max-eager-kb`` (default 1024 KiB). Grounding: Chrome
        Lighthouse "Avoid chaining critical requests" / "render-blocking
        resources" and web.dev's critical-rendering-path guidance — the
        bytes on the critical path, not the page total, are what LCP pays.
        Live max is 553 KiB (54% of the ceiling): a ratchet, not a
        manufactured failure.

Boundary law: a value equal to the limit PASSES (strict ``>``), matching
``tools/build_asset_budget_bars_svg.py``.

Census, never findings: ``unresolved_refs`` (a reference with no file on disk
— W247 L1 / W282 own broken refs), ``inline_bytes`` (already inside
``html_bytes``; W239 I1/I2 own inline budgets), ``distinct_assets`` and
``ref_pages`` (cache-reuse signal). Each asset is counted once per page no
matter how many times the page references it.

W347 adds two census surfaces on that same once-per-page basis; neither is a
finding and neither moves rc:
  ``pages[].requests``   distinct navigation requests per Lighthouse
        ``resourceType`` (document/script/stylesheet/image/…). The raw tag
        count overstates what the browser fetches, so this follows the
        ``seen`` dedup: a page that names one 300 KB bundle twelve times
        reports ``js: 1``. ``html`` is always 1 — the document is request #1.
  ``resource_census`` + ``site_unique_bytes``  site-wide count and bytes per
        kind, every distinct file counted ONCE. ``site_eager_bytes`` is a
        per-page SUM, so an asset linked from 50 pages inflates it 50x; the
        unique figure is what the origin stores and what a cold cache pulls.
        Grounding: the Lighthouse budget format keys every row on
        ``resourceType`` with BOTH ``requestCount`` and ``transferSize``
        (unlighthouse.dev/learn-lighthouse/lighthouse-ci/budgets,
        bitsofco.de/your-first-performance-budget-with-lighthouse/).

Deterministic: no clock, no randomness; findings sort by
``(page, law, asset)``. Schema ``l3-portfolio/page-asset-weight/v1``.
Exit codes (fail-closed, W259/W262/W346/W247/W248 convention): ``0`` clean ·
``1`` findings (plus advisories under ``--strict``) · ``2`` usage/IO.

Usage::

    python3 scripts/check_page_asset_weight.py
    python3 scripts/check_page_asset_weight.py --json
    python3 scripts/check_page_asset_weight.py --out reports/page-asset-weight.md
    python3 scripts/check_page_asset_weight.py --max-asset-kb 250 --max-eager-kb 1024
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/page-asset-weight/v1"
REPO = Path(__file__).resolve().parent.parent
DEFAULT_SITE = REPO / "site"
DEFAULT_MAX_ASSET_KB = 250
DEFAULT_MAX_EAGER_KB = 1024

KINDS = ("html", "css", "js", "image", "video", "font", "other")
_KIND_BY_SUFFIX = {
    ".css": "css", ".js": "js", ".mjs": "js",
    ".png": "image", ".jpg": "image", ".jpeg": "image", ".webp": "image",
    ".gif": "image", ".svg": "image", ".avif": "image", ".ico": "image",
    ".mp4": "video", ".webm": "video", ".mov": "video", ".m4v": "video",
    ".woff": "font", ".woff2": "font", ".ttf": "font", ".otf": "font",
}
_SKIP_PREFIXES = ("data:", "#", "mailto:", "javascript:", "about:", "tel:",
                  "http://", "https://", "//")
_EAGER_RELS = {"stylesheet", "preload", "modulepreload"}

_VIDEO_BLOCK_RE = re.compile(r"<video\b([^>]*)>(.*?)</video>", re.I | re.S)
_TAG_RE = re.compile(r"<(img|video|source|script|link)\b([^>]*)>", re.I)
_ATTR_RE = re.compile(r"""([A-Za-z_:][-\w:.]*)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_INLINE_RE = re.compile(r"<(script|style)\b[^>]*>(.*?)</\1>", re.I | re.S)


def attrs_of(raw: str) -> Dict[str, str]:
    """Lower-cased attribute map; unquoted values are ignored (documented).

    ``re.findall`` yields ``''`` — not ``None`` — for the group that did not
    participate, so the value is the first NON-EMPTY group. Testing for
    ``None`` instead drops every single-quoted attribute and understates the
    byte ledger (caught by test_attrs_of_both_quotes_and_case, W249).
    """
    return {k.lower(): (v1 or v2) for k, v1, v2 in _ATTR_RE.findall(raw)}


def kind_of(path: Path) -> str:
    return _KIND_BY_SUFFIX.get(path.suffix.lower(), "other")


def local_ref(value: Optional[str]) -> Optional[str]:
    """Site-relative reference, or ``None`` when external / data / anchor."""
    v = (value or "").strip()
    if not v or v.startswith(_SKIP_PREFIXES):
        return None
    return v.split("#", 1)[0].split("?", 1)[0] or None


def resolve(site: Path, page: Path, ref: str) -> Optional[Path]:
    """Root-relative refs resolve against the site, bare refs against the page
    directory (the same two bases W247 uses)."""
    for cand in (site / ref.lstrip("/"), page.parent / ref):
        if cand.is_file():
            return cand
    return None


def _video_class(preload: Optional[str]) -> str:
    return "deferred" if (preload or "").strip().lower() == "none" else "eager"


def _srcset_urls(value: Optional[str]) -> List[str]:
    """Every candidate in a ``srcset``, not just the first."""
    out = []
    for part in (value or "").split(","):
        url = part.strip().split(" ")[0].strip()
        if url:
            out.append(url)
    return out


def iter_refs(text: str) -> List[Dict[str, Any]]:
    """``{line, tag, attr, url, load}`` for every local reference in ``text``.

    ``<source>`` elements inside a ``<video>`` block inherit that video's
    preload class; every other ``<source>`` is eager.
    """
    refs: List[Dict[str, Any]] = []

    def add(pos: int, tag: str, attr: str, url: Optional[str], load: str) -> None:
        if url:
            refs.append({"line": text.count("\n", 0, pos) + 1, "tag": tag,
                         "attr": attr, "url": url, "load": load})

    spans: List[Tuple[int, int]] = []
    for m in _VIDEO_BLOCK_RE.finditer(text):
        spans.append(m.span())
        va = attrs_of(m.group(1))
        load = _video_class(va.get("preload"))
        add(m.start(), "video", "src", local_ref(va.get("src")), load)
        add(m.start(), "video", "poster", local_ref(va.get("poster")), "eager")
        for sm in _TAG_RE.finditer(m.group(2)):
            if sm.group(1).lower() == "source":
                sa = attrs_of(sm.group(2))
                add(m.start(2) + sm.start(), "source", "src",
                    local_ref(sa.get("src")), load)

    for m in _TAG_RE.finditer(text):
        if any(s <= m.start() < e for s, e in spans):
            continue
        tag, a = m.group(1).lower(), attrs_of(m.group(2))
        if tag == "img":
            load = ("deferred" if (a.get("loading") or "").strip().lower() == "lazy"
                    else "eager")
            add(m.start(), tag, "src", local_ref(a.get("src")), load)
            for url in _srcset_urls(a.get("srcset")):
                add(m.start(), tag, "srcset", local_ref(url), load)
        elif tag == "video":
            load = _video_class(a.get("preload"))
            add(m.start(), tag, "src", local_ref(a.get("src")), load)
            add(m.start(), tag, "poster", local_ref(a.get("poster")), "eager")
        elif tag == "source":
            add(m.start(), tag, "src", local_ref(a.get("src")), "eager")
            for url in _srcset_urls(a.get("srcset")):
                add(m.start(), tag, "srcset", local_ref(url), "eager")
        elif tag == "script":
            add(m.start(), tag, "src", local_ref(a.get("src")), "eager")
        else:  # link
            rels = {r.strip().lower() for r in (a.get("rel") or "").split()}
            if rels & _EAGER_RELS:
                add(m.start(), tag, "href", local_ref(a.get("href")), "eager")
    refs.sort(key=lambda r: (r["line"], r["tag"], r["attr"], r["url"], r["load"]))
    return refs


def audit_site(site: Path, max_asset_kb: int = DEFAULT_MAX_ASSET_KB,
               max_eager_kb: int = DEFAULT_MAX_EAGER_KB) -> Dict[str, Any]:
    """Measure every page's byte ledger. Never writes, never fetches."""
    asset_limit = max_asset_kb * 1024
    eager_limit = max_eager_kb * 1024
    pages = sorted(site.rglob("*.html"))
    rows: List[Dict[str, Any]] = []
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    assets: Dict[str, Dict[str, Any]] = {}
    unresolved = 0
    refs_total = 0

    for page in pages:
        rel = page.relative_to(site).as_posix()
        text = page.read_text(encoding="utf-8", errors="replace")
        buckets = {load: {k: 0 for k in KINDS} for load in ("eager", "deferred")}
        # W347 census: distinct REQUESTS per kind per page. The browser fetches
        # a given file once per navigation even when the markup names it five
        # times, so the count follows the same once-per-page dedup as the bytes
        # (`seen` below) rather than the raw tag count. The document itself is a
        # request too (Lighthouse resourceType "document").
        requests = {k: 0 for k in KINDS}
        seen: Dict[str, str] = {}
        page_refs = 0
        for ref in iter_refs(text):
            refs_total += 1
            page_refs += 1
            target = resolve(site, page, ref["url"])
            if target is None:
                unresolved += 1
                continue
            key = target.relative_to(site).as_posix()
            if key in seen:  # counted once per page, load class of first hit
                continue
            seen[key] = ref["load"]
            size = target.stat().st_size
            kind = kind_of(target)
            buckets[ref["load"]][kind] += size
            requests[kind] += 1
            rec = assets.setdefault(key, {"asset": key, "kind": kind,
                                          "bytes": size, "pages": [], "loads": []})
            rec["pages"].append(rel)
            if ref["load"] not in rec["loads"]:
                rec["loads"].append(ref["load"])
            if size > asset_limit:
                row = {"page": rel, "law": "A1" if ref["load"] == "eager" else "A2",
                       "kind": "eager_asset_over_limit"
                               if ref["load"] == "eager"
                               else "deferred_asset_over_limit",
                       "asset": key, "asset_kind": kind, "bytes": size,
                       "line": ref["line"], "tag": ref["tag"]}
                (findings if ref["load"] == "eager" else advisories).append(row)

        html_bytes = page.stat().st_size
        inline_bytes = sum(len(m.group(2).encode("utf-8"))
                           for m in _INLINE_RE.finditer(text))
        requests["html"] = 1  # the document is navigation request #1
        eager_total = html_bytes + sum(buckets["eager"].values())
        deferred_total = sum(buckets["deferred"].values())
        if eager_total > eager_limit:
            findings.append({"page": rel, "law": "P1",
                             "kind": "page_eager_over_budget", "asset": "",
                             "asset_kind": "html", "bytes": eager_total,
                             "line": 0, "tag": "page"})
        rows.append({"page": rel, "html_bytes": html_bytes,
                     "inline_bytes": inline_bytes, "refs": page_refs,
                     "assets": len(seen), "requests": requests,
                     "eager": buckets["eager"], "deferred": buckets["deferred"],
                     "eager_total": eager_total,
                     "deferred_total": deferred_total,
                     "total": eager_total + deferred_total})

    findings.sort(key=lambda f: (f["page"], f["law"], f["asset"]))
    advisories.sort(key=lambda f: (f["page"], f["law"], f["asset"]))
    rows.sort(key=lambda r: (-r["eager_total"], r["page"]))
    for rec in assets.values():
        rec["pages"] = sorted(rec["pages"])
        rec["loads"] = sorted(rec["loads"])
    over = sorted((a for a in assets.values() if a["bytes"] > asset_limit),
                  key=lambda a: (-a["bytes"], a["asset"]))
    site_eager = sum(r["eager_total"] for r in rows)
    # W347 resource census (Lighthouse budgets key on resourceType +
    # requestCount + transferSize). `site_eager_bytes` above is a per-page
    # SUM, so a shared 250 KiB bundle linked from 50 pages inflates it 50x;
    # this census counts every distinct file once, which is what the origin
    # actually stores and what a cold cache actually pulls. Census only:
    # never a finding, never moves rc.
    census = {k: {"count": 0, "bytes": 0} for k in KINDS}
    for rec in assets.values():
        slot = census[rec["kind"]]
        slot["count"] += 1
        slot["bytes"] += rec["bytes"]
    census["html"]["count"] = len(rows)
    census["html"]["bytes"] += sum(r["html_bytes"] for r in rows)
    site_unique = sum(slot["bytes"] for slot in census.values())
    return {
        "schema": SCHEMA, "site": str(site),
        "max_asset_kb": max_asset_kb, "max_eager_kb": max_eager_kb,
        "page_count": len(rows), "refs_total": refs_total,
        "unresolved_refs": unresolved, "distinct_assets": len(assets),
        "pages": rows, "findings": findings, "advisories": advisories,
        "by_law": {law: sum(1 for f in findings if f["law"] == law)
                   for law in ("A1", "P1")},
        "over_limit_assets": over,
        "site_eager_bytes": site_eager,
        "site_unique_bytes": site_unique,
        "resource_census": census,
        "max_page_eager_bytes": max((r["eager_total"] for r in rows), default=0),
        "clean": not findings,
    }


def _kib(n: int) -> str:
    return f"{n / 1024:.1f}"


def render_md(p: Dict[str, Any]) -> str:
    n = p["page_count"]
    lines = [
        "# Per-page asset weight & eager/deferred CWV budget", "",
        f"- schema: `{p['schema']}`",
        f"- limits: asset {p['max_asset_kb']} KiB · page eager "
        f"{p['max_eager_kb']} KiB (strict `>`, equal passes)",
        f"- pages: {n} · refs: {p['refs_total']} · distinct assets: "
        f"{p['distinct_assets']} · unresolved refs (W247 axis): "
        f"{p['unresolved_refs']}",
        f"- site eager bytes: {_kib(p['site_eager_bytes'])} KiB · heaviest page "
        f"eager: {_kib(p['max_page_eager_bytes'])} KiB",
        f"- site UNIQUE bytes (every distinct file once): "
        f"{_kib(p['site_unique_bytes'])} KiB — the per-page eager sum above "
        f"counts a shared asset once per page that links it",
        "",
        "## Resource census (Lighthouse resourceType, distinct files)", "",
        "| resourceType | files | KiB |", "|---|---|---|",
    ]
    for kind, slot in sorted(p["resource_census"].items(),
                             key=lambda kv: (-kv[1]["bytes"], kv[0])):
        lines.append(f"| {kind} | {slot['count']} | {_kib(slot['bytes'])} |")
    lines += [
        "",
        f"- **findings: {len(p['findings'])}** (A1 {p['by_law']['A1']} · "
        f"P1 {p['by_law']['P1']}) · advisories (rc-neutral): "
        f"{len(p['advisories'])}",
        "",
        "## Per-page requests (distinct files fetched, heaviest eager first)",
        "",
        "| page | document | script | stylesheet | image | media | font |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in p["pages"]:
        q = r["requests"]
        lines.append(f"| `{r['page']}` | {q['html']} | {q['js']} | "
                     f"{q['css']} | {q['image']} | {q['video']} | "
                     f"{q['font']} |")
    lines += [
        "",
        "## Per-page ledger (heaviest eager first)", "",
        "| page | html | eager css | eager js | eager img | eager video | "
        "eager total | deferred | total |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in p["pages"]:
        e = r["eager"]
        lines.append(f"| `{r['page']}` | {_kib(r['html_bytes'])} | "
                     f"{_kib(e['css'])} | {_kib(e['js'])} | {_kib(e['image'])} | "
                     f"{_kib(e['video'])} | **{_kib(r['eager_total'])}** | "
                     f"{_kib(r['deferred_total'])} | {_kib(r['total'])} |")
    if p["findings"]:
        lines += ["", "## Findings (gating)", "",
                  "| page | law | kind | asset | kind | KiB | line |",
                  "|---|---|---|---|---|---|---|"]
        lines += [f"| `{f['page']}` | {f['law']} | {f['kind']} | "
                  f"`{f['asset']}` | {f['asset_kind']} | {_kib(f['bytes'])} | "
                  f"{f['line']} |" for f in p["findings"]]
    if p["advisories"]:
        lines += ["", "## Advisories — deferred assets over the ceiling "
                  "(never gate rc)", "",
                  "| page | asset | kind | KiB | line |", "|---|---|---|---|---|"]
        lines += [f"| `{a['page']}` | `{a['asset']}` | {a['asset_kind']} | "
                  f"{_kib(a['bytes'])} | {a['line']} |" for a in p["advisories"]]
    if p["over_limit_assets"]:
        lines += ["", "## Distinct assets over the ceiling", "",
                  "| asset | kind | KiB | loads | pages |", "|---|---|---|---|---|"]
        lines += [f"| `{a['asset']}` | {a['kind']} | {_kib(a['bytes'])} | "
                  f"{'/'.join(a['loads'])} | {len(a['pages'])} |"
                  for a in p["over_limit_assets"]]
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", default=str(DEFAULT_SITE))
    ap.add_argument("--max-asset-kb", type=int, default=DEFAULT_MAX_ASSET_KB)
    ap.add_argument("--max-eager-kb", type=int, default=DEFAULT_MAX_EAGER_KB)
    ap.add_argument("--strict", action="store_true",
                    help="treat A2 advisories as blocking")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    site = Path(args.site)
    if not site.is_dir() or args.max_asset_kb < 1 or args.max_eager_kb < 1:
        print("page-asset-weight: bad --site / --max-*-kb "
              f"({site} / {args.max_asset_kb} / {args.max_eager_kb})",
              file=sys.stderr)
        return 2
    payload = audit_site(site, args.max_asset_kb, args.max_eager_kb)
    md = render_md(payload)
    if args.out:
        out = Path(args.out)
        try:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(md, encoding="utf-8")
        except OSError as exc:
            print(f"page-asset-weight: cannot write {out}: {exc}", file=sys.stderr)
            return 2
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    elif not args.quiet:
        print(md, end="")
    blocking = len(payload["findings"]) + (len(payload["advisories"])
                                           if args.strict else 0)
    return 1 if blocking else 0


if __name__ == "__main__":
    sys.exit(main())
