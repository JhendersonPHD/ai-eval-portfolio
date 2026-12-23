#!/usr/bin/env python3
"""W192 (2026-12-23) — static route weight & JS-bundle budget CLI (JSON->MD).

Reads a synthetic manifest of static routes (HTML / CSS / JS / media assets with
declared byte sizes), checks every asset against its kind's performance ceiling
and every route against its total weight budget, and renders a Markdown audit.
Pure stdlib; deterministic; NO CLOCK; fail-closed.

Manifest shape (l3-portfolio/route-weight-budget/v1)::

    {"defaults": {"html": 65536, "css": 61440, "js": 153600, "media": 512000,
                  "route_total": 1048576, "js_share_max_pct": 40.0},
     "routes": [
       {"id": "home", "path": "/",
        "route_total": 400000,          # optional per-route override
        "ceilings": {"js": 120000},     # optional per-kind override
        "assets": [
          {"id": "index.html", "kind": "html", "bytes": 24000,
           "transfer_bytes": 7100,      # optional; measured size when present
           "ceiling_bytes": 30000}      # optional per-asset override
        ]}]}

Measured size
-------------
An asset's **measured** size is its ``transfer_bytes`` when that key is present
and a non-negative number, otherwise its ``bytes``. Ceilings are transfer
budgets: page weight is "the total transfer size of every resource a browser
loads for a single page", and the raw on-disk byte count is only what moves
when the server has compression off. Declaring ``transfer_bytes`` larger than
``bytes`` is therefore a defect (B3), not a saving — it means inline base64,
double encoding, or a mis-declared raw size.

Ceiling resolution (first hit wins, same chain as ``og_image_budget.py`` G2)
----------------------------------------------------------------------------
1. the asset's own ``ceiling_bytes``
2. the route's ``ceilings[<kind>]``
3. the manifest's ``defaults[<kind>]``
4. the built-in ``DEFAULT_CEILINGS``

A ceiling is **inclusive**: an asset exactly on its ceiling is on budget and
stays silent. That is a deliberate divergence from ``og_image_budget.py``'s G2
strictly-under law, where the 5 MB card cap is a hard platform limit rather than
a number a team chose.

Laws
----
B1 ``asset_over_ceiling``      — measured bytes strictly over the resolved
                                 ceiling for its kind.
B2 ``route_over_budget``       — a route's total measured bytes over its
                                 resolved route budget.
B3 ``transfer_exceeds_raw``    — ``transfer_bytes`` > ``bytes``.
B4 ``unknown_kind``            — a kind outside the six budgeted kinds
                                 (html/css/js/image/font/media), so it has no
                                 ceiling and cannot be budgeted.
B5 ``route_without_html``      — a route that loads no HTML document at all.
B6 ``nonpositive_size``        — ``bytes`` (or a declared ``transfer_bytes``)
                                 <= 0: a declared size that is not a size.
E0 ``entry_incomplete``        — a route or asset that is not an object, or is
                                 missing a required key.
A1 ``near_ceiling``            — ADVISORY (rc-neutral): measured >= 90% of the
                                 ceiling but not over it.
A2 ``js_dominant``             — ADVISORY (rc-neutral): JS measured bytes above
                                 the route's JS-share threshold. Byte share is
                                 the standard bundle-bloat diagnostic.
A3 ``asset_shared_across_routes`` — ADVISORY (rc-neutral): the same asset id on
                                 more than one route, so the per-route totals
                                 double-count it for a visitor who navigates;
                                 the browser caches it after the first load.
R0                             — IO/parse fail-closed: manifest missing, bad
                                 JSON, top level not an object, or ``routes``
                                 not a list -> rc 1.

Exit codes: 0 clean (advisories never change rc) · 2 findings · 1 usage/IO error.
This is the lane's dominant convention (``check_reduced_motion.py``, W191);
``og_image_budget.py`` (W353) uses 0/1/2 instead.

Grounding (search_hub web, 2026-12-23):
- xictraq.com/en/blog/page-weight-resource-bloat-monitoring — page weight is the
  total TRANSFER size of every resource for a single page (HTML, CSS, JS,
  images, fonts, video, third-party). The authority for measuring transfer size.
- abacktools.com/tools/compress/web-assets/web-page-total-size-estimator —
  uncompressed size is the raw on-disk byte count and "what gets transferred if
  your server has no compression configured"; gzip transfer is the measured one.
  The authority for the measured-size rule and for B3.
- ffconf.org/talks/lessons-learned-sciencing-the-web/ — "a 170KB budget and team
  accountability … about 170KB of total transferred bytes to play with — and
  bytes aren't equal, JavaScript is byte-for-byte the most [expensive]". The
  aggressive end of the scale; cited for A2, not adopted as the default.
- murattunali.com.tr/en/guides/javascript-budget/ — "a JavaScript budget is an
  upper limit set up front on how much code a page may download and execute …
  the budget is: 150 kilobytes". The authority for DEFAULT_CEILINGS["js"].
- captaindns.com/en/blog/median-web-page-weight-2025 — HTTP Archive: the median
  DESKTOP page weight reached 2,652 KB by late 2024. The reason the default
  route budget is 1 MiB: a budget below the median is the point.
- developly.me/insights/shopify-page-weight — per web.dev a performance budget
  is "a set of limits on the things that affect speed", and "every published
  budget is below the median, so write one down before the design does it for
  you". The authority for shipping defaults at all: the tool enforces the
  contract, it does not invent one.
- khaledahmed.net/blog/nextjs-performance-optimization-2026 — "a performance
  budget is a written contract between engineering and product: no page ships
  with more than X kilobytes of JavaScript, Y kilobytes of image…". Per-kind
  ceilings, not one global number.
- online-tools.radiatus.com/tools/performance-budget-calculator — page weight
  broken out BY TYPE (html, css, js, images, fonts, other). The authority for
  the per-kind model and the by-kind report table.
- web.dev/articles/your-first-performance-budget — the canonical per-kind
  budget table: Slow 3G / Moto G4 -> JS 100, Images 30, CSS 10, HTML 10,
  Fonts 20, Total ~170 KB for a 5s TTI. The authority for splitting `image`
  out of `media` and `font` out of `image` — one `media` bucket would hide a
  font regression — and for the ~170 KB aggressive reference point.
- web.dev/articles/performance-budgets-101 — "you can split these up into
  more granular limits like: Maximum size of images, Maximum number of web
  …". The authority for per-kind ceilings over a single global number.
- perfdelta.com/performance-budget — Total 3,400 KB / goal 2,700 KB;
  JavaScript 1,000 / 800; Images 1,050 / 800; CSS 75 / 60; Fonts 150. The
  authority for DEFAULT_CEILINGS["css"] (its goal line) and ["font"].
- support.sitebulb.com/en/articles/10010931-performance-budgets — quantity
  budgets per Document / Script / Style Sheet / Image / Font / Media / Other /
  Third Party. Corroborates the six-kind split.
- greadme.com/blog/performance/analyze-javascript-with-script-treemap — a
  treemap draws each package "proportional to its byte share … the standard tool
  for diagnosing bundle bloat". The authority for A2 measuring JS *share*.

Usage::

    python3 tools/route_weight_budget.py --manifest tools/route_weight_budget_example.json
    python3 tools/route_weight_budget.py --manifest M.json --json
    python3 tools/route_weight_budget.py --manifest M.json --md
    #   writes reports/route-weight-budget-audit.{md,json}
    python3 tools/route_weight_budget.py --manifest M.json --quiet
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parent.parent
SCHEMA = "l3-portfolio/route-weight-budget/v1"

# ---------------------------------------------------------------------------
# Budgets. Grounded in the citations above; every one is overridable by the
# manifest, because the budget a team writes down beats the lane default.
# ---------------------------------------------------------------------------
KINDS = ("html", "css", "js", "image", "font", "media")
DEFAULT_CEILINGS: Dict[str, int] = {
    "html": 65_536,      # 64 KiB — lane choice; a static document is small
    "css": 61_440,       # 60 KiB — perfdelta.com CSS GOAL (budget 75 KB)
    "js": 153_600,       # 150 KiB — murattunali.com.tr JavaScript budget
    "image": 307_200,    # 300 KiB — lane choice, between web.dev's 30 KB
                         #   slow-3G image line and perfdelta's 800 KB goal
    "font": 153_600,     # 150 KiB — perfdelta.com Fonts budget
    "media": 512_000,    # 500 KiB — lane choice; video/audio is the heavy kind
}
DEFAULT_ROUTE_TOTAL = 1_048_576   # 1 MiB — under the 2,652 KB desktop median
DEFAULT_JS_SHARE_MAX_PCT = 40.0   # A2 lane heuristic. web.dev's own slow-3G
                                  #   budget runs JS at 59% of total, so this
                                  #   is deliberately stricter than that.
NEAR_CEILING_RATIO = 0.90         # A1 advisory threshold

ASSET_REQUIRED = ("id", "kind", "bytes")
ROUTE_REQUIRED = ("id", "assets")


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _size_or_none(v: Any) -> Optional[float]:
    """A declared size, or None when the key is absent/blank/non-numeric."""
    if v is None:
        return None
    if _is_num(v):
        return float(v)
    if isinstance(v, str) and v.strip():
        try:
            return float(v.strip())
        except ValueError:
            return None
    return None


def _fmt_bytes(n: float) -> str:
    """Human bytes, deterministic, no locale, no clock."""
    if n < 1024:
        return f"{int(n)} B"
    for unit in ("KiB", "MiB", "GiB"):
        n /= 1024.0
        if n < 1024.0:
            return f"{n:.1f} {unit}"
    return f"{n:.1f} TiB"


def _num(v: float, signed: bool = False) -> str:
    """A byte count or percentage with NO exponent notation.

    ``%g`` renders 1476659 as ``1.47666e+06``, which reads like a bug in a
    budget report. Integral values print as integers; the rest keep one decimal.
    """
    if v == int(v):
        return f"{int(v):+d}" if signed else str(int(v))
    return f"{v:+.1f}" if signed else f"{v:.1f}"


def _cell(v: Any) -> str:
    """One GFM table cell: collapse whitespace, then escape the pipe.

    W191 lesson — a value that spanned source lines split the row in two, and a
    GFM cell cannot hold a literal newline.
    """
    return " ".join(str(v).split()).replace("|", "\\|")


# ---------------------------------------------------------------------------
# Resolution chains
# ---------------------------------------------------------------------------
def _resolve_ceiling(asset: Dict[str, Any], route: Dict[str, Any],
                     manifest: Dict[str, Any], kind: str) -> Dict[str, Any]:
    """Return {"bytes": int, "source": str} for the asset's kind ceiling."""
    own = _size_or_none(asset.get("ceiling_bytes"))
    if own is not None and own > 0:
        return {"bytes": int(own), "source": "asset.ceiling_bytes"}
    route_ceilings = route.get("ceilings")
    if isinstance(route_ceilings, dict):
        rc = _size_or_none(route_ceilings.get(kind))
        if rc is not None and rc > 0:
            return {"bytes": int(rc), "source": "route.ceilings"}
    defaults = manifest.get("defaults")
    if isinstance(defaults, dict):
        md = _size_or_none(defaults.get(kind))
        if md is not None and md > 0:
            return {"bytes": int(md), "source": "manifest.defaults"}
    return {"bytes": DEFAULT_CEILINGS[kind], "source": "builtin"}


def _resolve_route_total(route: Dict[str, Any],
                         manifest: Dict[str, Any]) -> Dict[str, Any]:
    own = _size_or_none(route.get("route_total"))
    if own is not None and own > 0:
        return {"bytes": int(own), "source": "route.route_total"}
    defaults = manifest.get("defaults")
    if isinstance(defaults, dict):
        md = _size_or_none(defaults.get("route_total"))
        if md is not None and md > 0:
            return {"bytes": int(md), "source": "manifest.defaults"}
    return {"bytes": DEFAULT_ROUTE_TOTAL, "source": "builtin"}


def _resolve_js_share_max(route: Dict[str, Any],
                          manifest: Dict[str, Any]) -> Dict[str, Any]:
    own = _size_or_none(route.get("js_share_max_pct"))
    if own is not None and own > 0:
        return {"pct": float(own), "source": "route.js_share_max_pct"}
    defaults = manifest.get("defaults")
    if isinstance(defaults, dict):
        md = _size_or_none(defaults.get("js_share_max_pct"))
        if md is not None and md > 0:
            return {"pct": float(md), "source": "manifest.defaults"}
    return {"pct": DEFAULT_JS_SHARE_MAX_PCT, "source": "builtin"}


def _measured(asset: Dict[str, Any]) -> float:
    """Transfer size when declared, else the raw size."""
    tr = _size_or_none(asset.get("transfer_bytes"))
    if tr is not None:
        return tr
    raw = _size_or_none(asset.get("bytes"))
    return raw if raw is not None else 0.0


def _merged_defaults(manifest: Dict[str, Any]) -> Dict[str, Any]:
    """The ceiling set actually in force, for the report header."""
    out: Dict[str, Any] = {"ceilings": dict(DEFAULT_CEILINGS),
                          "route_total": DEFAULT_ROUTE_TOTAL,
                          "js_share_max_pct": DEFAULT_JS_SHARE_MAX_PCT}
    defaults = manifest.get("defaults")
    if isinstance(defaults, dict):
        for kind in KINDS:
            v = _size_or_none(defaults.get(kind))
            if v is not None and v > 0:
                out["ceilings"][kind] = int(v)
        for key, target in (("route_total", "route_total"),
                            ("js_share_max_pct", "js_share_max_pct")):
            v = _size_or_none(defaults.get(key))
            if v is not None and v > 0:
                out[target] = (int(v) if target == "route_total"
                               else float(v))
    return out


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------
def audit_manifest(manifest: Dict[str, Any]) -> Dict[str, Any]:
    routes = manifest.get("routes")
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []

    def add(out: List[Dict[str, Any]], rid: str, law: str, kind: str,
            detail: str) -> None:
        out.append({"route": rid, "law": law, "kind": kind, "detail": detail})

    if not isinstance(routes, list):
        return {"schema": SCHEMA, "routes_seen": 0, "assets_seen": 0,
                "routes": [], "findings": findings, "advisories": advisories,
                "finding_kinds": {}, "ceilings_in_use": _merged_defaults(manifest),
                "error": "manifest.routes is not a list"}

    route_reports: List[Dict[str, Any]] = []
    asset_owner: Dict[str, List[str]] = {}
    routes_seen = assets_seen = 0

    for i, route in enumerate(routes):
        rid = f"routes[{i}]"
        if not isinstance(route, dict):
            add(findings, rid, "E0", "entry_incomplete",
                f"route is {type(route).__name__}, not an object")
            continue
        routes_seen += 1
        rid = str(route.get("id") or rid)
        for key in ROUTE_REQUIRED:
            if key not in route:
                add(findings, rid, "E0", "entry_incomplete",
                    f"missing required key {key!r}")

        assets = route.get("assets")
        if not isinstance(assets, list):
            if "assets" in route:
                add(findings, rid, "E0", "entry_incomplete",
                    f"assets is {type(assets).__name__}, not a list")
            assets = []

        path = route.get("path")
        total_budget = _resolve_route_total(route, manifest)
        share_budget = _resolve_js_share_max(route, manifest)

        asset_rows: List[Dict[str, Any]] = []
        by_kind: Dict[str, Dict[str, float]] = {}
        kind_seen: Dict[str, bool] = {}

        for j, asset in enumerate(assets):
            aid = f"routes[{i}].assets[{j}]"
            if not isinstance(asset, dict):
                add(findings, rid, "E0", "entry_incomplete",
                    f"asset is {type(asset).__name__}, not an object")
                continue
            assets_seen += 1
            aid = str(asset.get("id") or aid)
            for key in ASSET_REQUIRED:
                if key not in asset:
                    add(findings, rid, "E0", "entry_incomplete",
                        f"asset {aid}: missing required key {key!r}")

            kind = asset.get("kind")
            kind = kind.lower() if isinstance(kind, str) else kind
            raw = _size_or_none(asset.get("bytes"))
            transfer = _size_or_none(asset.get("transfer_bytes"))

            # -- B6 a declared size that is not a size -----------------------
            if raw is None:
                pass  # E0 already reports the missing key
            elif raw <= 0:
                add(findings, rid, "B6", "nonpositive_size",
                    f"asset {aid}: bytes {_num(raw)} <= 0")
            if transfer is not None and transfer <= 0:
                add(findings, rid, "B6", "nonpositive_size",
                    f"asset {aid}: transfer_bytes {_num(transfer)} <= 0")

            # -- B3 compression that grew the file ---------------------------
            if raw is not None and transfer is not None and transfer > raw:
                add(findings, rid, "B3", "transfer_exceeds_raw",
                    f"asset {aid}: transfer_bytes {_num(transfer)} > bytes "
                    f"{_num(raw)} (delta {_num(transfer - raw, True)}); "
                    "inline base64, double "
                    "encoding or a mis-declared raw size")

            # -- B4 a kind with no ceiling -----------------------------------
            #    A MISSING `kind` key is E0's job, not B4's: report it once.
            if kind not in KINDS and "kind" in asset:
                add(findings, rid, "B4", "unknown_kind",
                    f"asset {aid}: kind {asset.get('kind')!r} is outside "
                    f"{'/'.join(KINDS)}, so it has no ceiling")
            if kind not in KINDS:
                measured = _measured(asset)
                ceiling = None
                source = "none"
            else:
                resolved = _resolve_ceiling(asset, route, manifest, kind)
                ceiling, source = resolved["bytes"], resolved["source"]
                measured = _measured(asset)
                # -- B1 over the ceiling (inclusive: on-budget is silent) ----
                if measured > ceiling:
                    add(findings, rid, "B1", "asset_over_ceiling",
                        f"asset {aid} ({kind}): {_num(measured)} bytes measured "
                        f"> ceiling {ceiling} ({_fmt_bytes(ceiling)}, from "
                        f"{source}); over by "
                        f"{_fmt_bytes(measured - ceiling)}")
                # -- A1 near the ceiling -------------------------------------
                elif measured >= NEAR_CEILING_RATIO * ceiling:
                    add(advisories, rid, "A1", "near_ceiling",
                        f"asset {aid} ({kind}): {_num(measured)} bytes is "
                        f"{measured / ceiling:.1%} of the {ceiling} ceiling "
                        f"({source})")

            kind_row = by_kind.setdefault(
                kind if isinstance(kind, str) else str(kind),
                {"bytes": 0.0, "transfer_bytes": 0.0, "measured": 0.0,
                 "count": 0, "ceiling": 0.0, "over": 0})
            kind_row["bytes"] += raw or 0.0
            kind_row["transfer_bytes"] += transfer or 0.0
            kind_row["measured"] += measured
            kind_row["count"] += 1
            if ceiling is not None:
                kind_row["ceiling"] += ceiling
            if kind in KINDS and measured > (ceiling or 0):
                kind_row["over"] += 1
            kind_seen[kind if isinstance(kind, str) else str(kind)] = True

            asset_rows.append({
                "id": aid, "kind": kind if isinstance(kind, str) else str(kind),
                "bytes": raw, "transfer_bytes": transfer,
                "measured": measured, "ceiling": ceiling, "ceiling_source": source,
                "path": asset.get("path"),
            })
            asset_owner.setdefault(aid, []).append(rid)

        # -- B5 a route with no HTML document --------------------------------
        total = sum(row["measured"] for row in asset_rows)
        if "html" not in kind_seen:
            add(findings, rid, "B5", "route_without_html",
                f"route {rid} loads no kind=html asset; a route that never "
                "serves a document cannot be weighed against a page budget")

        # -- B2 the route over its total budget ------------------------------
        if total > total_budget["bytes"]:
            add(findings, rid, "B2", "route_over_budget",
                f"route {rid} measures {_num(total)} bytes "
                f"({_fmt_bytes(total)}) > budget {total_budget['bytes']} "
                f"({_fmt_bytes(total_budget['bytes'])}, from "
                f"{total_budget['source']}); over by "
                f"{_fmt_bytes(total - total_budget['bytes'])}")

        # -- A2 JS share of the route ----------------------------------------
        js_measured = by_kind.get("js", {}).get("measured", 0.0)
        share_pct = (js_measured / total * 100.0) if total > 0 else 0.0
        if total > 0 and share_pct > share_budget["pct"]:
            add(advisories, rid, "A2", "js_dominant",
                f"route {rid}: JS is {_num(js_measured)} of {_num(total)} "
                f"measured bytes = {share_pct:.1f}% > the "
                f"{_num(share_budget['pct'])}% threshold "
                f"({share_budget['source']}); "
                "JavaScript is byte-for-byte the most expensive kind to ship")

        route_reports.append({
            "id": rid,
            "path": path if isinstance(path, str) else None,
            "assets": len(asset_rows),
            "total_bytes": total,
            "total_budget": total_budget["bytes"],
            "total_budget_source": total_budget["source"],
            "over_budget": total > total_budget["bytes"],
            "headroom_bytes": total_budget["bytes"] - total,
            "js_share_pct": share_pct,
            "js_share_max_pct": share_budget["pct"],
            "js_share_max_source": share_budget["source"],
            "by_kind": {k: dict(v) for k, v in sorted(by_kind.items())},
            "assets_detail": asset_rows,
        })

    # -- A3 the same asset weighed twice ------------------------------------
    for aid, owners in sorted(asset_owner.items()):
        uniq = sorted(set(owners))
        if len(uniq) > 1:
            add(advisories, aid, "A3", "asset_shared_across_routes",
                f"asset {aid} appears on {len(uniq)} routes ({', '.join(uniq)}); "
                "per-route totals double-count it for a visitor who navigates — "
                "the browser caches it after the first load")

    findings.sort(key=lambda f: (f["route"], f["law"], f["kind"], f["detail"]))
    advisories.sort(key=lambda a: (a["route"], a["law"], a["kind"], a["detail"]))
    kind_counts: Dict[str, int] = {}
    for f in findings:
        kind_counts[f["kind"]] = kind_counts.get(f["kind"], 0) + 1
    return {"schema": SCHEMA, "routes_seen": routes_seen,
            "assets_seen": assets_seen, "routes": route_reports,
            "findings": findings, "advisories": advisories,
            "finding_kinds": dict(sorted(kind_counts.items())),
            "ceilings_in_use": _merged_defaults(manifest),
            "error": None}


# ---------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------
def _render_md(report: Dict[str, Any], manifest_path: str) -> str:
    r = report
    lines = [
        "# Static route weight & JS-bundle budget audit (W192)",
        "",
        f"- schema: `{r['schema']}`",
        f"- manifest: `{manifest_path}`",
        f"- routes checked: {r['routes_seen']} · assets checked: {r['assets_seen']}",
        f"- **findings: {len(r['findings'])}**"
        + (f" ({', '.join(f'{k} x{v}' for k, v in r['finding_kinds'].items())})"
           if r["finding_kinds"] else ""),
        f"- advisories (rc-neutral): {len(r['advisories'])}",
        "",
        "Measured size = `transfer_bytes` when declared, else `bytes`; ceilings "
        "are TRANSFER budgets. A ceiling is inclusive — landing exactly on it "
        "is on budget. Resolution chain: asset `ceiling_bytes` > route "
        "`ceilings` > manifest `defaults` > built-in.",
        "",
        "## Budgets in force",
        "",
        "| kind | ceiling (bytes) | ceiling (human) |",
        "|---|---|---|",
    ]
    for kind in KINDS:
        c = r["ceilings_in_use"]["ceilings"].get(kind)
        lines.append(f"| `{kind}` | {c} | {_fmt_bytes(c)} |")
    rt = r["ceilings_in_use"]["route_total"]
    js = r["ceilings_in_use"]["js_share_max_pct"]
    lines += [
        "",
        f"- default route budget: **{rt} bytes ({_fmt_bytes(rt)})**",
        f"- default JS-share advisory threshold: **{_num(js)}%** of route weight",
        "",
        "## Route weight",
        "",
    ]
    _rw_header = (["route", "path", "assets"] + [f"`{k}`" for k in KINDS]
                  + ["total measured", "budget", "headroom", "JS share"])
    lines += ["| " + " | ".join(_rw_header) + " |",
              "|" + "|".join(["---"] * len(_rw_header)) + "|"]
    for route in r["routes"]:
        bk = route["by_kind"]

        def kind_cell(kind: str, _bk: Dict[str, Any] = bk) -> str:
            row = _bk.get(kind)
            if not row:
                return "—"
            flag = " ⚠" if row["over"] else ""
            return _cell(f"{_num(row['measured'])}{flag}")

        headroom = route["headroom_bytes"]
        headroom_txt = (_num(headroom) if headroom >= 0
                        else f"**{_num(headroom)}**")
        lines.append("| " + " | ".join([
            f"`{_cell(route['id'])}`", _cell(route["path"] or "—"),
            str(route["assets"]),
            *[kind_cell(k) for k in KINDS],
            _num(route["total_bytes"]),
            str(route["total_budget"]),
            headroom_txt,
            _cell(f"{route['js_share_pct']:.1f}%"),
        ]) + " |")
    lines += [
        "",
        "⚠ marks a kind with at least one asset over its ceiling. `—` marks a "
        "kind the route does not load. An asset whose `kind` is outside the "
        "budgeted six still counts toward `assets` and `total measured`, but "
        "has no kind column — B4 names it.",
        "",
        "## JS share",
        "",
        "| route | JS measured | route measured | share | threshold | source | verdict |",
        "|---|---|---|---|---|---|---|",
    ]
    for route in r["routes"]:
        js_bytes = route["by_kind"].get("js", {}).get("measured", 0.0)
        verdict = ("over" if route["js_share_pct"] > route["js_share_max_pct"]
                   else "ok")
        total_txt = _num(route["total_bytes"])
        share_txt = _cell(f"{route['js_share_pct']:.1f}%")
        thresh_txt = _cell(f"{_num(route['js_share_max_pct'])}%")
        source_txt = _cell(route.get("js_share_max_source", "builtin"))
        lines.append(
            f"| `{_cell(route['id'])}` | {_cell(_num(js_bytes))} | "
            f"{total_txt} | {share_txt} | {thresh_txt} | {source_txt} | "
            f"{verdict} |")
    lines += ["", "## Findings", ""]
    if r["findings"]:
        lines += ["| route | law | kind | detail |", "|---|---|---|---|"]
        for f in r["findings"]:
            lines.append(f"| `{_cell(f['route'])}` | {f['law']} | "
                         f"`{f['kind']}` | {_cell(f['detail'])} |")
    else:
        lines.append("_No findings._")
    if r["advisories"]:
        lines += ["", "## Advisories (rc-neutral)", ""]
        for a in r["advisories"]:
            lines.append(f"- `{_cell(a['route'])}` [{a['law']}] {a['kind']}: "
                         f"{_cell(a['detail'])}")
    return "\n".join(lines) + "\n"


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--manifest", required=True,
                    help="path to the route weight manifest JSON")
    ap.add_argument("--json", action="store_true",
                    help="print the machine report on stdout")
    ap.add_argument("--md", action="store_true",
                    help="emit reports/route-weight-budget-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary")
    args = ap.parse_args(argv)

    mpath = Path(args.manifest)
    if not mpath.is_file():
        print(f"route-weight-budget: manifest not found: {mpath}",
              file=sys.stderr)
        return 1
    try:
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        print(f"route-weight-budget: bad manifest: {exc}", file=sys.stderr)
        return 1
    if not isinstance(manifest, dict):
        print("route-weight-budget: manifest top level is not an object",
              file=sys.stderr)
        return 1

    report = audit_manifest(manifest)
    if report["error"]:
        print(f"route-weight-budget: {report['error']}", file=sys.stderr)
        return 1

    if args.md:
        out = REPO / "reports"
        out.mkdir(parents=True, exist_ok=True)
        (out / "route-weight-budget-audit.md").write_text(
            _render_md(report, str(mpath)), encoding="utf-8")
        (out / "route-weight-budget-audit.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    elif not args.quiet:
        print(f"routes={report['routes_seen']} "
              f"assets={report['assets_seen']} "
              f"findings={len(report['findings'])} "
              f"advisories={len(report['advisories'])}")
        for route in report["routes"]:
            print(f"  {route['id']}: {_num(route['total_bytes'])} / "
                  f"{route['total_budget']} bytes"
                  f"{' OVER' if route['over_budget'] else ''}")
        for f in report["findings"][:40]:
            print(f"  [{f['law']}] {f['route']} {f['kind']}: {f['detail']}")
        if len(report["findings"]) > 40:
            print(f"  ... {len(report['findings']) - 40} more")

    return 2 if report["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
