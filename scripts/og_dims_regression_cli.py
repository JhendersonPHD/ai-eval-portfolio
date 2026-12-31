#!/usr/bin/env python3
"""og_dims_regression_cli.py — STRICT SFW og:image dimension REGRESSION diff.

Wave 303 (mm2_visual_media_qa). The mission asked for "a Markdown report +
check listing og:image dimensions across all pages". That listing already
exists twice — the W101 law checker (``check_og_image_dims.py``, G1-G9) and
the W185 cross-page inventory (``og_image_dimension_report_cli.py``). The
piece nobody owns is the axis both leave open: **reports rot silently**.
W185 pinned a 2026-12-04 live census (64 hint matches, ZERO mismatches);
today the same site scans 2 hint mismatches and the W185 JSON on disk still
says "clean". Nothing compares a fresh inventory against a committed
baseline, so a card that silently swaps from a true 1200x630 PNG to a
misdeclared video poster (what actually happened to ``index.html`` and
``mcp-firewall-scan-walkthrough.html``) ships unnoticed.

This CLI is that diff. It reuses W185's collector as a library (importlib,
the same delegation pattern W185 uses toward W105's dims probes) — zero
parser duplication — and judges only DELTAS. Absolute verdict laws stay
with their owners: pixels vs FB floors = W101 G1-G9, pixels vs 1200x630
guideline = W105 H1-H4, declared-hint truth = W326 E1, per-asset census =
W283 C1-C4.

Laws (all keyed on baseline-vs-current deltas)
----------------------------------------------
R1 page_added_without_og   [error]     page in the current scan set with no
                                       og:image row, absent from the
                                       baseline's page set (new page shipped
                                       without a social card).
R2 page_removed_with_og    [error]     page had og rows in the baseline but
                                       is gone from the current inventory
                                       (card silently deleted / page 404ed).
R3 hint_match_regresses    [error]     page-level declared-vs-pixels status
                                       True/None in baseline -> False now
                                       (the hint started lying; the og:image
                                       asset swap case lands here too).
R4 og_asset_resolution_drops [advisory] page's max resolved-asset pixel area
                                       strictly smaller than baseline (card
                                       downgraded to a lower-res source).
R5 coverage_delta          [advisory]   pages_with_og / pages_scanned
                                       strictly lower than baseline.

A clean diff exits 0. A missing baseline is not an error: the tool prints
the fresh inventory summary with a "no baseline to diff" note and exits 0,
so it doubles as the regeneration lever (see --write-baseline).

SFW gate (fail-closed, BEFORE any output write): banned trees
(/home/jonathon/ZWork, /home/jonathon/Probate — the fleet historical-record
and air-gap rule, same constant as the anchor/heading CLIs) refuse root or
output paths, and every page/asset rel-path is token-scanned with W105's
BANNED_SFW_TOKENS vocabulary via W185's build_rows; any hit -> rc 3,
nothing written. Same law as W98/W99/W100/W185.

Payload schema: l3-portfolio/og-dims-regression/v1. The diff is derived
only from the two inventories' rows/summaries — no clock, no randomness ->
byte-deterministic JSON for identical (root, baseline) inputs.

Exit codes: 0 no regression (or no baseline) · 1 any R1-R3 error ·
2 usage/IO (bad baseline JSON, missing root, non-dict payload, bad --site)
· 3 SFW law violation (banned tree or banned token; nothing written).

Usage
-----
    python3 scripts/og_dims_regression_cli.py \
        --site site --baseline reports/W185-OG-IMAGE-DIMENSION-INVENTORY.json \
        --md-out reports/W303-OG-DIMS-REGRESSION-2026-12-28.md \
        --json-out reports/W303-OG-DIMS-REGRESSION-2026-12-28.json

    --strict          advisories also set rc 1
    --write-baseline  atomically write the CURRENT inventory as a W185
                      payload (schema/tool fields included) to
                      reports/W185-OG-IMAGE-DIMENSION-INVENTORY.json after
                      the SFW pass, so the next wave diffs against today.

Pure stdlib; read-only w.r.t. the site tree (only --write-baseline and the
explicit --md-out/--json-out paths are written).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from importlib import util
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/og-dims-regression/v1"
TOOL = "og-dims-regression"
DEFAULT_BASELINE = "reports/W185-OG-IMAGE-DIMENSION-INVENTORY.json"
W185_SCHEMA = "l3-portfolio/og-image-dimension-report/v1"

BANNED = (Path("/home/jonathon/ZWork"), Path("/home/jonathon/Probate"))
_ERR_LAWS = {"R1", "R2", "R3"}

_INVENTORY = None  # lazy: W185 supplies build_rows/summarize/render_md


def _load_inventory():
    global _INVENTORY
    if _INVENTORY is None:
        sibling = (Path(__file__).resolve().parent
                   / "og_image_dimension_report_cli.py")
        if not sibling.is_file():
            raise FileNotFoundError(f"inventory module missing: {sibling}")
        spec = util.spec_from_file_location("_og_inv_w303", sibling)
        if spec is None or spec.loader is None:
            raise FileNotFoundError(f"inventory module unloadable: {sibling}")
        mod = util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _INVENTORY = mod
    return _INVENTORY


def _on_banned(p: Path) -> bool:
    s = p.resolve().as_posix()
    return any(s == b.as_posix() or s.startswith(b.as_posix() + "/")
               for b in BANNED)


# ----------------------------------------------------------------- inventories

def page_status(rows: List[Dict[str, Any]]) -> Dict[str, str]:
    """page -> hint status: 'mismatch' | 'match' | 'unknown'.

    A page-level status because og:image:width/:height describe whichever
    og:image the crawler picks; any False row makes the page's declared
    picture wrong.
    """
    out: Dict[str, str] = {}
    for r in rows:
        cur = out.get(r["page"])
        flag = r["hint_matches_pixels"]
        new = "mismatch" if flag is False else ("match" if flag is True else "unknown")
        if cur == "mismatch" or (cur == "match" and new != "mismatch"):
            continue
        if cur is None or new == "mismatch" or (cur == "unknown" and new == "match"):
            out[r["page"]] = new
    return out


def page_max_area(rows: List[Dict[str, Any]]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for r in rows:
        d = r["actual_wh"]
        if d:
            a = d[0] * d[1]
            if a > out.get(r["page"], 0):
                out[r["page"]] = a
    return out


def snapshot(payload: Dict[str, Any]) -> Dict[str, Any]:
    rows = payload["rows"]
    s = payload["summary"]
    return {
        "pages": sorted({r["page"] for r in rows}),
        "status": page_status(rows),
        "max_area": page_max_area(rows),
        "pages_scanned": s["pages_scanned"],
        "pages_with_og": s["pages_with_og_image"],
    }


def load_baseline(path: Path) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    """Parse a W185-shaped inventory payload -> (payload, errors)."""
    errs: List[str] = []
    if _on_banned(path):
        return None, [f"baseline on banned tree: {path}"]
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None, errs  # absent baseline: not an error, a note
    except OSError as e:
        return None, [f"baseline unreadable: {e}"]
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        return None, [f"baseline not valid JSON: {e}"]
    if not isinstance(data, dict) or not isinstance(data.get("rows"), list) \
            or not isinstance(data.get("summary"), dict):
        return None, ["baseline payload missing rows/summary (not a W185 inventory)"]
    if data.get("schema") != W185_SCHEMA:
        errs.append(f"baseline schema drift: expected {W185_SCHEMA!r}, "
                    f"got {data.get('schema')!r}")
    return data, errs


# ---------------------------------------------------------------------- laws

def diff(baseline: Dict[str, Any], current: Dict[str, Any],
         disk_pages: List[str]) -> List[Dict[str, Any]]:
    b, c = snapshot(baseline), snapshot(current)
    findings: List[Dict[str, Any]] = []
    b_pages, c_pages = set(b["pages"]), set(c["pages"])

    def add(law: str, sev: str, page: str, detail: str) -> None:
        findings.append({"law": law, "severity": sev, "page": page,
                         "detail": detail})

    # R1: pages on disk now with no og:image row, beyond the baseline's
    # no-og tolerance. The baseline payload does not name its no-og pages,
    # so the rule fires on the COUNT surplus and lists every current no-og
    # page; the pre-existing tolerated ones are identifiable against the
    # baseline report by hand.
    cur_no_og = sorted(set(disk_pages) - c_pages)
    b_tolerance = b["pages_scanned"] - b["pages_with_og"]
    if len(cur_no_og) > b_tolerance:
        add("R1", "error", "(site)",
            f"{len(cur_no_og)} pages carry no og:image vs baseline "
            f"tolerance {b_tolerance}: "
            + ", ".join(f"`{p}`" for p in cur_no_og))

    # R2
    for page in sorted(b_pages - c_pages):
        add("R2", "error", page,
            "page carried og:image rows in the baseline but is gone from "
            "the current inventory (card deleted or page removed)")

    # R3, R4
    for page in sorted(b_pages & c_pages):
        bs, cs = b["status"][page], c["status"][page]
        if cs == "mismatch" and bs in ("match", "unknown"):
            add("R3", "error", page,
                f"declared-vs-pixels hint regressed {bs} -> mismatch")
        ba, ca = b["max_area"].get(page), c["max_area"].get(page)
        if ba and ca and ca < ba:
            add("R4", "advisory", page,
                f"max resolved og:image area {ba} -> {ca} px^2 (card "
                "downgraded to a lower-res source)")
        elif ba and not ca:
            add("R4", "advisory", page,
                f"og:image asset no longer decodes (was {ba} px^2 in baseline)")

    # R5
    b_cov = b["pages_with_og"] / b["pages_scanned"] if b["pages_scanned"] else 1.0
    c_cov = c["pages_with_og"] / c["pages_scanned"] if c["pages_scanned"] else 1.0
    if c_cov < b_cov:
        add("R5", "advisory", "(site)",
            f"og coverage {b_cov:.4f} -> {c_cov:.4f} "
            f"({b['pages_with_og']}/{b['pages_scanned']} -> "
            f"{c['pages_with_og']}/{c['pages_scanned']})")
    return findings


def build_diff(baseline_payload: Dict[str, Any],
               current_payload: Dict[str, Any],
               disk_pages: List[str]) -> Dict[str, Any]:
    """Full payload; R1 needs the disk page list (rows omit no-og pages)."""
    findings = diff(baseline_payload, current_payload, disk_pages)
    findings.sort(key=lambda f: (f["law"], f["page"]))
    errors = [f for f in findings if f["severity"] == "error"]
    advisories = [f for f in findings if f["severity"] == "advisory"]
    bs, cs = snapshot(baseline_payload), snapshot(current_payload)
    return {
        "schema": SCHEMA,
        "tool": TOOL,
        "baseline_schema": baseline_payload.get("schema"),
        "root": current_payload.get("root"),
        "findings": findings,
        "summary": {
            "errors": len(errors), "advisories": len(advisories),
            "baseline": {"pages_scanned": bs["pages_scanned"],
                         "pages_with_og": bs["pages_with_og"],
                         "og_pages": len(bs["pages"]),
                         "mismatch_pages": sum(
                             1 for v in bs["status"].values()
                             if v == "mismatch")},
            "current": {"pages_scanned": cs["pages_scanned"],
                        "pages_with_og": cs["pages_with_og"],
                        "og_pages": len(cs["pages"]),
                        "mismatch_pages": sum(
                            1 for v in cs["status"].values()
                            if v == "mismatch")},
            "pages_added": sorted(set(cs["pages"]) - set(bs["pages"])),
            "pages_removed": sorted(set(bs["pages"]) - set(cs["pages"])),
        },
    }


def render_payload_md(payload: Dict[str, Any], title: str,
                      notes: List[str]) -> str:
    s = payload["summary"]
    L = [f"# {title}", "",
         f"Schema `{payload['schema']}` · root `{payload['root']}` · "
         "read-only, stdlib, deterministic, strictly SFW. Deltas vs the "
         f"baseline inventory (`{payload.get('baseline_schema')}`); absolute "
         "laws stay with W101/W105/W326/W283 — this tool only reports ROT.",
         ""]
    if notes:
        L += [f"> {n}" for n in notes] + [""]
    L += ["## Delta summary", "",
          "| metric | baseline | current |", "|---|---|---|"]
    if s["baseline"] is None:
        L.append(f"| inventory | (no baseline) | {s['current']['pages_with_og']}"
                 f"/{s['current']['pages_scanned']} pages with og:image |")
    else:
        L += [f"| pages scanned | {s['baseline']['pages_scanned']} "
              f"| {s['current']['pages_scanned']} |",
              f"| pages with og:image | {s['baseline']['pages_with_og']} "
              f"| {s['current']['pages_with_og']} |",
              f"| pages with a hint mismatch | {s['baseline']['mismatch_pages']} "
              f"| {s['current']['mismatch_pages']} |"]
    L += [f"| findings | — | {s['errors']} error(s), "
          f"{s['advisories']} advisory(ies) |", ""]
    if payload["summary"]["pages_added"]:
        L += [f"- pages added (og): {', '.join('`%s`' % p for p in s['pages_added'])}", ""]
    if payload["summary"]["pages_removed"]:
        L += [f"- pages removed: {', '.join('`%s`' % p for p in s['pages_removed'])}", ""]
    L += ["## Findings", "",
          "| law | severity | page | detail |", "|---|---|---|---|"]
    if not payload["findings"]:
        L.append("| — | — | — | no regressions vs baseline |")
    for f in payload["findings"]:
        L.append(f"| {f['law']} | {f['severity']} | `{f['page']}` "
                 f"| {f['detail']} |")
    L += ["", "## Laws", "",
          "- R1 page_added_without_og [error] — new page shipped cardless.",
          "- R2 page_removed_with_og [error] — card/page silently gone.",
          "- R3 hint_match_regresses [error] — declared-vs-pixels hint went "
          "true/unknown -> lie (includes og:image swapped to a misdeclared "
          "asset).",
          "- R4 og_asset_resolution_drops [advisory] — page's max resolved "
          "card area shrank or stopped decoding.",
          "- R5 coverage_delta [advisory] — og coverage ratio dropped.",
          "", "## Ownership (no law duplication)", "",
          "- absolute dims vs FB floors: `scripts/check_og_image_dims.py` (G1-G9).",
          "- the current inventory itself: `scripts/og_image_dimension_report_cli.py`.",
          "- per-asset cross-page census: `scripts/og_card_dimension_census_cli.py` (C1-C4).",
          "- declared-hint truth PASS/FAIL: `scripts/social_card_declaration_integrity_cli.py` (E1).",
          "", "## Sources", "",
          "- https://ogp.me/ — og:image:width/:height declared surfaces.",
          "- https://developers.facebook.com/documentation/sharing/webmasters/images/ "
          "— 1200x630 / 600x314 / 200x200.",
          "- https://www.opengraph.to/articles/missing-image-dimensions "
          "— stale-declaration harm.",
          ""]
    return "\n".join(L)


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".w303-tmp-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def current_inventory(root: Path) -> Tuple[Optional[Dict[str, Any]], List[str],
                                           List[str], List[str]]:
    """-> (payload, sfw_hits, disk_page_relpaths, hard_errors)."""
    inv = _load_inventory()
    pages = sorted(p for p in root.rglob("*.html") if p.is_file())
    html_pages = [p for p in pages
                  if "<html" in p.read_text(encoding="utf-8",
                                            errors="replace").lower()[:4000]]
    rows, sfw_hits = inv.build_rows(root)
    payload = {"schema": inv.SCHEMA, "tool": "og-image-dimension-report",
               "root": root.name, "rows": rows,
               "summary": inv.summarize(rows, len(html_pages))}
    return payload, sfw_hits, [p.relative_to(root).as_posix() for p in html_pages], []


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="og:image dimension regression diff (W303)")
    ap.add_argument("--site", default="site",
                    help="site root to inventory now (default: site)")
    ap.add_argument("--baseline", default=DEFAULT_BASELINE,
                    help="W185 inventory JSON to diff against")
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--strict", action="store_true",
                    help="advisories also set exit code 1")
    ap.add_argument("--write-baseline", action="store_true",
                    help="atomically refresh the W185 inventory baseline "
                         "with today's scan after the SFW pass")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.site).resolve()
    if not root.is_dir():
        print(f"ERROR: site root not a directory: {root}", file=sys.stderr)
        return 2
    if _on_banned(root):
        print(f"ERROR: root on banned tree: {root}", file=sys.stderr)
        return 3
    for out in (args.md_out, args.json_out):
        if out and _on_banned(Path(out)):
            print(f"ERROR: output on banned tree: {out}", file=sys.stderr)
            return 3
    try:
        _load_inventory()
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    current, sfw_hits, disk_pages, _ = current_inventory(root)
    if sfw_hits:
        print(f"SFW LAW VIOLATION (nothing written): {len(sfw_hits)} hit(s): "
              + "; ".join(sfw_hits[:4]), file=sys.stderr)
        return 3

    base_path = Path(args.baseline).resolve()
    if _on_banned(base_path):
        print(f"ERROR: baseline on banned tree: {base_path}", file=sys.stderr)
        return 3
    baseline, errs = load_baseline(base_path)
    hard = [e for e in errs if "schema drift" not in e]
    if hard:
        print("ERROR: " + "; ".join(hard), file=sys.stderr)
        return 2
    notes = list(errs)

    if baseline is None:
        notes.append(f"no baseline at {base_path.name}: reporting the fresh "
                     "inventory summary only; rerun with --write-baseline "
                     "to seed one")
        payload = {
            "schema": SCHEMA, "tool": TOOL, "baseline_schema": None,
            "root": current["root"], "findings": [],
            "summary": {"errors": 0, "advisories": 0,
                        "baseline": None,
                        "current": {"pages_scanned": current["summary"]["pages_scanned"],
                                    "pages_with_og": current["summary"]["pages_with_og_image"],
                                    "og_pages": len({r["page"] for r in current["rows"]}),
                                    "mismatch_pages": current["summary"]["hint_mismatches"]},
                        "pages_added": [], "pages_removed": []},
        }
        rc = 0
    else:
        payload = build_diff(baseline, current, disk_pages)
        s = payload["summary"]
        rc = 1 if (s["errors"] or (args.strict and s["advisories"])) else 0

    md = render_payload_md(payload, "OG:image dimension regression (W303)", notes)
    js = json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n"

    if args.write_baseline:
        atomic_write(base_path, json.dumps(
            current, indent=2, ensure_ascii=False, sort_keys=True) + "\n")

    if args.md_out:
        atomic_write(Path(args.md_out), md)
    else:
        sys.stdout.write(md)
    if args.json_out:
        atomic_write(Path(args.json_out), js)
    if not args.quiet and rc:
        s = payload["summary"]
        print(f"REGRESSION rc={rc}: errors={s['errors']} "
              f"advisories={s['advisories']}", file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
