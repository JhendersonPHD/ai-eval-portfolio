#!/usr/bin/env python3
"""W331 (2026-12-26) — Core-Web-Vitals BUDGET-ARTIFACT emitter + category
headroom report (read-only against the site, stdlib, no network).

Why this exists (the gap, measured 2026-12-26)
----------------------------------------------
The wave-331 focus says "per-page HTML/CSS/JS/image byte budgets and flag
assets over 250 KiB in Markdown" — that literal audit is ALREADY owned by
**W249** ``check_page_asset_weight.py`` (A1/A2 250 KiB per-asset ceilings,
P1 page-eager budget, eager-vs-deferred load classes; its own docstring
names check_page_weight/W239/W192 as the rest of the space). Re-listing it
would duplicate (W329/W330 precedent: chase the NEXT unowned leg, not the
directive's wording).

The unowned leg: **no tool turns the site's measured bytes into a machine-
readable performance budget.** The repo has no ``budget.json`` and no
``.lighthouserc`` (``find``/``ls`` verified 2026-12-26);
``grep -rln resourceSizes scripts/ tools/`` hits only
``tools/check_inline_svg_budget.py`` (unrelated inline-SVG law). W249 answers
"is anything over my hand-tuned ratchet"; it cannot answer "what SHOULD the
budget be, does the site fit Google's documented example ceilings, and what
do I hand Lighthouse CI". The overhaul spec adds a 90s intro showcase + 6
case-study explainers with Deep Dive panels to these exact pages — the gate
that catches that content's weight regression is a budget artifact derived
from measured reality, which nothing emits today.

What it does
------------
Per public HTML page it reuses W249's classification verbatim (import, not
reimplementation — the eager/deferred load-class bugs are already pinned
there) and buckets eager bytes into Lighthouse ``resourceType`` categories:
css->stylesheet, js->script, image->image, video->media, font->font,
other->other; ``document`` = the page's own HTML bytes (W249's tag set is
img/video/source/script/link — a locally embedded iframe document is
invisible to it, so no embedded HTML lands in any bucket; pinned by test).
Page total = W249's ``eager_total``
(html + every eager asset, each file once per page). Third-party REQUESTS
(distinct external src/href on img/script/link/video/source/iframe) are
censused per page — W249 skips externals entirely, so that count exists
nowhere in the fleet today.

Budgets
-------
Default ceilings are the DOCUMENTED Lighthouse example numbers, cited in
``sources``: ``total`` 300 KB and ``script`` 125 KB — web.dev "Use
Lighthouse for performance budgets" budget.json example (fetched
2026-12-26 via ops/research/search_hub.py; https://web.dev/articles/
use-lighthouse-for-performance-budgets). Google publishes NO per-type
ceiling for the other categories, so without ``--ratchet`` they get
headroom ROWS but never findings — inventing a stylesheet cap is not this
CLI's law to make. ``--ratchet`` derives every budget from the site's own
measured maximum: ``ceil(max * (1 + margin))`` KB (margin default 0.10),
so the artifact fails a build ONLY on regression.

Output
------
Markdown report (worst-first per-page category table with headroom vs the
total budget, then findings) or ``--json`` payload (schema
``l3-portfolio/webvitals-budget-emitter/v1``). ``--out F.json`` writes the
Lighthouse budget.json array: one entry, ``"path": "/*"``,
``resourceSizes`` (every budgeted type + total) and ``resourceCounts``
third-party — the exact schema shape web.dev documents. The writer refuses
targets inside the audited tree (an audit never mutates the site).
Boundary law: a value equal to the budget PASSES (strict `>`, the W249 /
build_asset_budget_bars convention). `_kb` rounds UP (a budget must never
understate). Deterministic: no clock, no randomness; findings sort by
``(page, law)``.

Exit codes (fail-closed fleet convention): ``0`` clean · ``1`` findings ·
``2`` usage (missing/not-a-dir root, zero pages, non-positive budget or
margin, ``--out`` inside site) · ``3`` banned root (``/home/jonathon/ZWork``,
``/home/jonathon/Probate`` — the locked historical record).
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_page_asset_weight import (  # noqa: E402  (W249 engine reuse)
    KINDS, audit_site,
)

SCHEMA = "l3-portfolio/webvitals-budget-emitter/v1"
KIB = 1024
# Lighthouse budget.json resourceType for each W249 eager bucket.
RT_BY_KIND = {"css": "stylesheet", "js": "script", "image": "image",
              "video": "media", "font": "font", "other": "other"}
RT_ORDER = ("document", "stylesheet", "script", "image", "media", "font",
            "other", "total")
DEFAULT_TOTAL_KB = 300
DEFAULT_SCRIPT_KB = 125
SOURCES = (
    "https://web.dev/articles/use-lighthouse-for-performance-budgets "
    "(budget.json schema + total 300 / script 125 example, fetched "
    "2026-12-26)",
    "https://github.com/GoogleChrome/budget.json (community preset "
    "repo; resourceSizes shape, fetched 2026-12-26)",
    "scripts/check_page_asset_weight.py W249 (eager/deferred "
    "classification engine, imported verbatim)",
)
EXTERNAL_RE = re.compile(
    r"<(img|script|link|video|source|iframe)\b[^>]*?"
    r"\b(?:src|href)\s*=\s*[\"']((?:https?://|//)[^\"']+)[\"']", re.I)
BANNED_ROOTS = (Path("/home/jonathon/ZWork"), Path("/home/jonathon/Probate"))


def _kb(n: int) -> int:
    """Bytes -> whole KiB, rounded UP: a budget must never understate."""
    return math.ceil(n / KIB)


def third_party_counts(site: Path, pages: List[Path]) -> Dict[str, int]:
    """Distinct external URLs per page — a cache makes repeats one request."""
    out: Dict[str, int] = {}
    for page in pages:
        rel = page.relative_to(site).as_posix()
        try:
            text = page.read_text(encoding="utf-8", errors="replace")
        except OSError:
            out[rel] = 0
            continue
        out[rel] = len({m.group(2).split("#", 1)[0]
                        for m in EXTERNAL_RE.finditer(text)})
    return out


def build_payload(site: Path, budget_kb: Dict[str, int], margin: float,
                  ratchet: bool, quiet: bool) -> Dict[str, Any]:
    """Measure every page against the budgets. Never writes, never fetches."""
    led = audit_site(site)
    pages = sorted(site.rglob("*.html"))
    tp = third_party_counts(site, pages)

    rows: List[Dict[str, Any]] = []
    maxima: Dict[str, int] = {rt: 0 for rt in RT_ORDER}
    for row in led["pages"]:
        eager = row["eager"]
        kb: Dict[str, int] = {RT_BY_KIND[k]: _kb(eager.get(k, 0))
                              for k in KINDS if k != "html"}
        kb["document"] = _kb(row["html_bytes"] + eager.get("html", 0))
        kb["total"] = _kb(row["eager_total"])
        rec = {"page": row["page"], "kb": kb,
               "third_party_requests": tp.get(row["page"], 0)}
        rows.append(rec)
        for rt in RT_ORDER:
            maxima[rt] = max(maxima[rt], kb[rt])

    budgets = dict(budget_kb)
    if ratchet:
        # round(.,6) guards IEEE error: 100 * 1.1 == 110.00000000000001 would
        # ceil to 111 for an exact-100 KiB maximum (pinned by W331 tests).
        budgets = {rt: max(1, math.ceil(round(v * (1 + margin), 6)))
                   for rt, v in maxima.items() if v > 0}

    findings: List[Dict[str, Any]] = []
    for rec in rows:
        for rt, limit in sorted(budgets.items()):
            val = rec["kb"][rt]
            if val > limit:
                findings.append({"law": f"{rt}_over_budget",
                                 "page": rec["page"], "kb": val,
                                 "budget_kb": limit})
    findings.sort(key=lambda f: (f["page"], f["law"]))

    rows.sort(key=lambda r: (-r["kb"]["total"], r["page"]))
    return {"schema": SCHEMA, "site": str(site), "quiet": quiet,
            "ratchet": ratchet, "margin": margin if ratchet else None,
            "budgets_kb": budgets, "page_count": len(rows),
            "third_party_requests": sum(r["third_party_requests"]
                                        for r in rows),
            "maxima_kb": maxima, "pages": rows, "findings": findings,
            "sources": list(SOURCES)}


def emit_budget_json(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Lighthouse budget.json array (web.dev-documented schema shape)."""
    sizes = [{"resourceType": rt, "budget": payload["budgets_kb"][rt]}
             for rt in RT_ORDER if rt in payload["budgets_kb"]]
    peak_tp = max((r["third_party_requests"] for r in payload["pages"]),
                  default=0)
    tp_budget = max(1, math.ceil(peak_tp * (1 + (payload["margin"]
                                                 if payload["ratchet"]
                                                 else 0.10))))
    return [{"path": "/*", "resourceSizes": sizes,
             "resourceCounts": [{"resourceType": "third-party",
                                 "budget": tp_budget}]}]


def render_md(p: Dict[str, Any]) -> str:
    b = p["budgets_kb"]
    budget_line = " · ".join(f"{rt} {v} KiB" for rt, v in sorted(b.items()))
    provenance = (f"ratchet: measured max +{int(p['margin'] * 100)}%"
                  if p["ratchet"] else "documented Lighthouse example defaults")
    lines = [f"# W331 CWV budget report — {p['page_count']} pages", "",
             f"- schema: `{p['schema']}` · budgets ({provenance}): "
             f"{budget_line or '—'}",
             "- eager-only bytes; deferred assets cost nothing at "
             "navigation (W249 P1/A2 own them)",
             "",
             "| page | doc | css | js | img | media | font | other "
             "| total | headroom | 3P |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in p["pages"]:
        kb = r["kb"]
        head = (f"{b['total'] - kb['total']:+d}" if "total" in b else "—")
        lines.append(f"| `{r['page']}` | {kb['document']} | {kb['stylesheet']} "
                     f"| {kb['script']} | {kb['image']} | {kb['media']} "
                     f"| {kb['font']} | {kb['other']} | **{kb['total']}** "
                     f"| {head} | {r['third_party_requests']} |")
    lines += ["", f"**Findings: {len(p['findings'])}**", ""]
    for f in p["findings"]:
        lines.append(f"- `{f['law']}` — `{f['page']}`: {f['kb']} KiB > "
                     f"budget {f['budget_kb']} KiB")
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="W331 CWV budget-artifact emitter (read-only audit)")
    ap.add_argument("--site", required=True, type=Path,
                    help="site root directory of HTML pages")
    ap.add_argument("--ratchet", action="store_true",
                    help="derive every budget from measured maxima instead "
                         "of the documented example ceilings")
    ap.add_argument("--margin", type=float, default=0.10,
                    help="ratchet headroom fraction (default 0.10)")
    ap.add_argument("--budget-total-kb", type=int, default=DEFAULT_TOTAL_KB)
    ap.add_argument("--budget-script-kb", type=int, default=DEFAULT_SCRIPT_KB)
    ap.add_argument("--out", type=Path, default=None,
                    help="write the budget.json artifact here "
                         "(refused inside --site)")
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    site: Path = args.site.expanduser().resolve()
    if any(site == r or r in site.parents for r in BANNED_ROOTS):
        print(f"REFUSED: {site} is inside a locked legacy root",
              file=sys.stderr)
        return 3
    if not site.is_dir():
        print(f"ERROR: --site {site} is not a directory", file=sys.stderr)
        return 2
    if not sorted(site.rglob("*.html")):
        print("ERROR: no HTML pages under --site", file=sys.stderr)
        return 2
    if args.margin < 0:
        print("ERROR: --margin must be >= 0", file=sys.stderr)
        return 2
    if args.budget_total_kb < 1 or args.budget_script_kb < 1:
        print("ERROR: budgets must be >= 1 KiB", file=sys.stderr)
        return 2
    if args.out is not None:
        out = args.out.expanduser().resolve()
        if site == out or site in out.parents:
            print("REFUSED: --out is inside the audited site tree",
                  file=sys.stderr)
            return 2

    budget_kb = {"total": args.budget_total_kb, "script": args.budget_script_kb}
    payload = build_payload(site, budget_kb, args.margin, args.ratchet,
                            args.quiet)
    if args.out is not None:
        artifact = emit_budget_json(payload)
        json.loads(json.dumps(artifact))  # serializability self-check
        args.out.write_text(json.dumps(artifact, indent=2) + "\n",
                            encoding="utf-8")
    if args.as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    elif not args.quiet:
        print(render_md(payload))
    else:
        print(f"W331 pages={payload['page_count']} "
              f"findings={len(payload['findings'])} "
              f"3p={payload['third_party_requests']} "
              f"ratchet={payload['ratchet']}")
    return 1 if payload["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
