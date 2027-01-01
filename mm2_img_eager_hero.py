#!/usr/bin/env python3
"""mm2_img_eager_hero.py — above-fold hero EAGERNESS audit (mm2 W559).

Pure stdlib, offline, deterministic (no clock, no filesystem in the law
functions, no network). Input markup -> JSON report
``{"schema": "l3-portfolio/mm2-img-eager-hero/v1", "source", "imgs",
"fold_imgs", "images": [{"index","line","role","loading","fetchpriority",
"in_fold","deferrable","id"}], "findings": [{"code","severity","line",
"element","id","message"}], "counts": {...},
"policy": {"fetchpriority_valid","fold_budget_ok"}, "ok": bool}``
where ``ok`` means zero ERROR-severity findings.

WHY A NEW MODULE (incumbents read first; all stay in force). The lane
already ships the LOADING-attribute side of the hero/thumb question:

  * ``mm2_lazy_img_policy.py`` (W556) — MM01-MM06 reconcile ROLE
    (hero/thumb/content from class/id tokens + ``<header>`` ancestor)
    against ``loading``: hero must not be lazy, offscreen thumbs must
    be, bad loading values error.
  * ``image_lazy_attr_chk.py`` (W550) — IL01-IL06 per-element context
    laws, incl. IL03 lazy+``fetchpriority="high"`` contradiction.
  * ``tools/check_image_hints.py`` (W360) — I1 first-img lazy,
    I2 decoding=async, I3 FIRST img missing ``fetchpriority="high"``,
    A1 lazy+high.
  * ``scripts/check_img_fetchpriority_w958.py`` — at most one
    ``fetchpriority="high"`` per page (count rule).

None of them validates the fetchpriority ATTRIBUTE ITSELF: every
incumbent compares values to ``high`` or ``low`` informally; nobody
enforces the WHATWG enum ``high|low|auto`` (+ empty), so
``fetchpriority="highest"`` or ``="1"`` silently degrades to auto while
the author believes the hero is prioritised. Nothing checks that the
priority token is spent on a resource INSIDE the fold ("high" on
position 12 of a gallery delays the real LCP — w958 only counts it).
Nothing reports the position-vs-role contradiction at document index 0
(the thumb strip that ships first: I3 demands fp=high ON it, MM02/03
demand lazy — the two incumbents push opposite fixes and nobody says
so). Nothing catches a base64 ``data:`` hero (uncached, blocks first
paint; IL06 only guards lazy+empty src), and nothing counts how many
eager fetches the fold actually requests at once. THIS module owns
exactly the eagerness/fetch-priority budget side:

  1. EH01_fetchpriority_invalid (ERROR) — ``fetchpriority`` present,
     value not in {high, low, auto, ""} (casefold+strip); the spec
     keyword set is MDN img#fetchpriority and the IDL enum
     high|low|auto (https://developer.mozilla.org/en-US/docs/Web/API/
     HTMLImageElement/fetchPriority); invalid falls back to auto and
     the declared intent is lost.
  2. EH02_high_below_fold (WARNING) — ``fetchpriority="high"`` on an
     image at document index >= fold_imgs: the browser's priority
     budget is spent on a resource nobody has scrolled to, pushing
     the real LCP fetch down the queue (web.dev/articles/fetchpriority:
     "high" is for eager, ABOVE-FOLD images only).
  3. EH03_thumb_first (WARNING, page-level line 0) — the FIRST <img>
     in document order classifies as THUMB (role rule identical to
     W556: token in self/ancestor class-id blob): position says hero,
     naming says otherwise; I3 vs MM02/03 will emit contradictory
     fix advice until a human picks the LCP resource.
  4. EH04_data_uri_hero (ERROR) — the first img's url starts with
     ``data:``: a base64 hero travels inside HTML (no caching, bigger
     transfer, decode on the critical path). Position 0 is the hero by
     the count model, so this blocks first paint.
  5. EH05_eager_wall (WARNING) — more than EAGER_WALL_COUNT (3)
     deferrable in-fold images load eager (explicit or default) while
     no image in the document carries ``fetchpriority="high"``: N
     un-prioritised same-urgency fetches compete for the fold and
     Chrome orders them by DOM position, not importance.

Role classification, fold model, record shape, and the scan itself are
IMPORTED from ``mm2_lazy_img_policy.scan_images`` — one parser, one
role law, no drift between the two auditors.

Deterministic: findings sort by (img index, code); page-level findings
attach at index = len(records) (line 0) so they follow all per-image
laws with equal index ties broken by code. CLI: ``--file`` (repeatable),
``--fold-imgs N``, ``--json``, ``--quiet``; rc 0 clean, 1 findings with
errors, 2 usage/IO.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Dict, List, Optional, Sequence

from mm2_lazy_img_policy import (
    DEFAULT_FOLD_IMGS,
    LazyPolicyError,
    scan_images,
)

__all__ = [
    "SCHEMA",
    "FETCH_PRIORITY_KEYWORDS",
    "EAGER_WALL_COUNT",
    "ERROR_CODES",
    "HeroEagerError",
    "hero_findings",
    "check_html",
    "format_report",
    "check_files",
    "main",
]

#: Report schema id (stable; consumers gate on it).
SCHEMA = "l3-portfolio/mm2-img-eager-hero/v1"

#: WHATWG/MDN fetchpriority keyword set; "" = author left it empty
#: (treated as auto, valid). https://developer.mozilla.org/en-US/docs/Web/
#: API/HTMLImageElement/fetchPriority
FETCH_PRIORITY_KEYWORDS = frozenset({"high", "low", "auto", ""})

#: How many un-hinted eager fetches the fold may request before the
#: browser's DOM-order priority queue starts delaying the real hero.
EAGER_WALL_COUNT = 3

#: Codes whose severity is ERROR (ok=False when any fires).
ERROR_CODES = frozenset({"EH01_fetchpriority_invalid", "EH04_data_uri_hero"})


class HeroEagerError(LazyPolicyError):
    """Bad audit input (non-string markup, fold_imgs out of range)."""


def _fetchpriority(rec: Dict[str, Any]) -> Optional[str]:
    """Lowered/stripped fetchpriority value, or None when absent.

    ``scan_images`` normalises attribute names to lowercase; the raw
    value keeps its original case so the validity check can compare
    against the keyword set casefolded.
    """
    raw = rec["attrs"].get("fetchpriority")
    if raw is None:
        return None
    return raw.strip().lower()


def _finding(code: str, rec: Dict[str, Any], message: str) -> Dict[str, Any]:
    return {"_k": (rec["index"], code), "code": code,
            "severity": "error" if code in ERROR_CODES else "warning",
            "line": rec["line"], "element": "img",
            "id": rec["id"], "message": message}


def hero_findings(records: List[Dict[str, Any]], *,
                  fold_imgs: int = DEFAULT_FOLD_IMGS) -> List[Dict[str, Any]]:
    """Fetch-priority / eagerness findings over W556-scanned records.

    Pure over pre-scanned records (``scan_images`` output). Invalid
    fetchpriority (EH01) never suppresses the other laws: the value
    still sits in the DOM and EH02 only fires for a literal high.
    """
    if isinstance(fold_imgs, bool) or not isinstance(fold_imgs, int) \
            or fold_imgs < 1:
        raise HeroEagerError(
            f"fold_imgs must be an int >= 1, got {fold_imgs!r}")
    findings: List[Dict[str, Any]] = []

    for rec in records:
        fp = _fetchpriority(rec)
        raw = rec["attrs"].get("fetchpriority")
        if fp is not None and fp not in FETCH_PRIORITY_KEYWORDS:
            findings.append(_finding(
                "EH01_fetchpriority_invalid", rec,
                f'fetchpriority="{raw}" is not a spec keyword '
                "(high, low, auto, or empty) — the attribute silently "
                "falls back to auto and whatever priority the author "
                "declared is lost (MDN HTMLImageElement.fetchPriority)"))
        if fp == "high" and rec["index"] >= fold_imgs:
            findings.append(_finding(
                "EH02_high_below_fold", rec,
                f'fetchpriority="high" on document image position '
                f'{rec["index"]} (fold={fold_imgs}) spends the browser '
                "priority budget below the fold; keep high on eager "
                "above-fold images only and drop it here "
                "(web.dev/articles/fetchpriority)"))
        if rec["index"] == 0 and rec["url"].startswith("data:"):
            findings.append(_finding(
                "EH04_data_uri_hero", rec,
                "the first <img> (the hero by the count model) is a "
                "base64 data: URI — no HTTP caching, inflated transfer, "
                "and decode lands on the critical path before first "
                "paint; serve the hero as a real cached resource"))

    if records and records[0]["role"] == "thumb":
        first = records[0]
        findings.append({
            "_k": (len(records), "EH03_thumb_first"),
            "code": "EH03_thumb_first", "severity": "warning",
            "line": 0, "element": "page", "id": "page",
            "message": f'first <img> (line {first["line"]}, '
            f'{first["id"]}) classifies as THUMB by its naming tokens — '
            "document position says LCP hero, the class/id says tile; "
            "hint auditors will demand fetchpriority=high here while the "
            "loading policy demands lazy. Pick the real LCP resource or "
            "move the strip below it",
        })

    fold_eager = [r for r in records
                  if r["index"] < fold_imgs
                  and r["deferrable"]
                  and r["loading"] != "lazy"]
    hinted = any(_fetchpriority(r) == "high" for r in records)
    if len(fold_eager) > EAGER_WALL_COUNT and not hinted:
        findings.append({
            "_k": (len(records), "EH05_eager_wall"),
            "code": "EH05_eager_wall", "severity": "warning",
            "line": 0, "element": "page", "id": "page",
            "message": f"{len(fold_eager)} in-fold images load eagerly "
            f"(default or declared) with no fetchpriority hint — "
            f"more than EAGER_WALL={EAGER_WALL_COUNT}: Chrome queues "
            "same-priority fetches by DOM position, so the actual hero "
            "waits behind decorative fold art; hint the hero with "
            'fetchpriority="high" and lazy-load the rest',
        })

    findings.sort(key=lambda f: f["_k"])
    for f in findings:
        f.pop("_k")
    return findings


def check_html(markup: str, *, source: str = "",
               fold_imgs: int = DEFAULT_FOLD_IMGS) -> Dict[str, Any]:
    """Full eagerness report for one HTML document (pure, deterministic)."""
    records = scan_images(markup)
    findings = hero_findings(records, fold_imgs=fold_imgs)
    errors = sum(1 for f in findings if f["severity"] == "error")
    warnings = len(findings) - errors
    by_code: Dict[str, int] = {}
    for f in findings:
        by_code[f["code"]] = by_code.get(f["code"], 0) + 1
    images = []
    for rec in records:
        images.append({
            "index": rec["index"],
            "line": rec["line"],
            "role": rec["role"],
            "loading": rec["loading"] if rec["loading"] is not None
            else "auto",
            "fetchpriority": _fetchpriority(rec) or "auto",
            "in_fold": rec["index"] < fold_imgs,
            "deferrable": rec["deferrable"],
            "id": rec["id"],
        })
    high_count = sum(1 for rec in records if _fetchpriority(rec) == "high")
    eager_fold = sum(1 for rec in records
                     if rec["index"] < fold_imgs and rec["deferrable"]
                     and rec["loading"] != "lazy")
    return {
        "schema": SCHEMA,
        "source": source,
        "imgs": len(records),
        "fold_imgs": fold_imgs,
        "images": images,
        "high_priority": high_count,
        "eager_in_fold": eager_fold,
        "findings": findings,
        "counts": {"errors": errors, "warnings": warnings,
                   "by_code": by_code},
        "policy": {
            "fetchpriority_valid": not any(
                f["code"] in ("EH01_fetchpriority_invalid",
                              "EH02_high_below_fold") for f in findings),
            "fold_budget_ok": not any(
                f["code"] in ("EH03_thumb_first", "EH04_data_uri_hero",
                              "EH05_eager_wall") for f in findings),
        },
        "ok": errors == 0,
    }


def format_report(report: Dict[str, Any]) -> str:
    """Human-readable CI log lines for one report (no clock)."""
    lines = [
        f"mm2 img eager-hero: {report['source'] or '<inline>'} — "
        f"{report['imgs']} img (fold={report['fold_imgs']}, "
        f"high={report['high_priority']}, "
        f"eager in fold={report['eager_in_fold']})",
    ]
    for f in report["findings"]:
        where = f"line {f['line']}" if f["line"] else "page"
        lines.append(f"  [{f['severity'].upper()}] {f['code']} ({where}, "
                     f"{f['id']}): {f['message']}")
    if not report["findings"]:
        lines.append("  no findings")
    verdict = "PASS" if report["ok"] else "FAIL"
    lines.append(
        f"  policy: fetchpriority_valid={report['policy']['fetchpriority_valid']} "
        f"fold_budget_ok={report['policy']['fold_budget_ok']} -> {verdict} "
        f"({report['counts']['errors']} error"
        f"{'' if report['counts']['errors'] == 1 else 's'}, "
        f"{report['counts']['warnings']} warning"
        f"{'' if report['counts']['warnings'] == 1 else 's'})")
    return "\n".join(lines)


def check_files(paths: Sequence[str], *,
                fold_imgs: int = DEFAULT_FOLD_IMGS) -> List[Dict[str, Any]]:
    """Read files and run check_html on each (caller handles OSError)."""
    reports = []
    for path in paths:
        with open(path, encoding="utf-8", errors="replace") as fh:
            reports.append(check_html(fh.read(), source=path,
                                      fold_imgs=fold_imgs))
    return reports


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="mm2_img_eager_hero",
        description="Above-fold hero eagerness / fetchpriority-budget "
                    "audit (valid keywords, high stays in fold, "
                    "thumb-first contradiction, data: hero, eager wall).")
    ap.add_argument("--file", action="append", default=[], metavar="HTML",
                    help="HTML file to audit (repeatable)")
    ap.add_argument("--fold-imgs", type=int, default=DEFAULT_FOLD_IMGS,
                    metavar="N", help="count-fold size (default "
                    f"{DEFAULT_FOLD_IMGS})")
    ap.add_argument("--json", action="store_true", help="emit JSON reports")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress per-file report text")
    args = ap.parse_args(argv)
    if not args.file:
        print("error: at least one --file is required", file=sys.stderr)
        return 2
    if args.fold_imgs < 1:
        print("error: --fold-imgs must be >= 1", file=sys.stderr)
        return 2
    try:
        reports = check_files(args.file, fold_imgs=args.fold_imgs)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(reports, sort_keys=True, indent=1))
    elif not args.quiet:
        for rep in reports:
            print(format_report(rep))
    return 0 if all(rep["ok"] for rep in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
