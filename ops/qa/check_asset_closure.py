#!/usr/bin/env python3
"""check_asset_closure.py — ops/qa canary for scripts/asset_reachability_closure_cli.py.

Wave 483 registration of the W481 closure detector (schema
l3-portfolio/asset-reachability-closure/v1) into the ops/qa family
(self-contained tool + checked-in tiny fixture + subprocess test pins,
the w339 check_sitemap_freshness convention). There is no aggregate job
runner in this repo yet, so the job list IS this file plus its golden
expectation: CI runs it, rc 0 means the detector still classifies the
fixture exactly as shipped.

WHAT IT CHECKS — the fixture closure_fixture/ holds one instance of every
law (A1 unreached asset, A2 island-only asset, A3 derelict-dir asset,
C1 island CSS/JS, C2 derelict island) plus two reached assets (page-rel
png + CSS-hop svg):

  run   python3 scripts/asset_reachability_closure_cli.py --repo
        ops/qa/closure_fixture --json
  golden counts          {A1:1 A2:1 A3:1 C1:1 C2:1}
  golden law->rel map    A1 media/orphan.png
                         A2 media/island-only.png
                         A3 media/archive/dep.mp4
                         C1 site/island.css
                         C2 site/archive/parked.css
  golden census          entry_pages 1, assets 5, reached 2, islands 2

EXIT (ops/qa convention: 0 ok / non-zero bad):
  0  detector agrees with the golden census
  2  InputLaw — tool or fixture missing, detector rc 2, or output
     unparsable (the harness itself broke)
  3  DRIFT — detector ran but the law rows / census changed (regression
     in resolution, extraction, or law assignment; re-classify, then
     update GOLDEN deliberately, never silently)

--json emits {"tool","schema","golden_ok","rc","counts","law_rel","summary"}.
Deterministic; read-only; stdlib only; never writes.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
TOOL = REPO / "scripts" / "asset_reachability_closure_cli.py"
FIXTURE = HERE / "closure_fixture"

GOLDEN_COUNTS = {"A1": 1, "A2": 1, "A3": 1, "C1": 1, "C2": 1}
GOLDEN_LAW_REL = {
    "A1": ["media/orphan.png"],
    "A2": ["media/island-only.png"],
    "A3": ["media/archive/dep.mp4"],
    "C1": ["site/island.css"],
    "C2": ["site/archive/parked.css"],
}
GOLDEN_CENSUS = {"entry_pages": 1, "assets": 5, "reached": 2, "islands": 2}


def disp(p: Path) -> str:
    """Repo-relative when possible; absolute fallback (never raises)."""
    try:
        return str(p.relative_to(REPO))
    except ValueError:
        return str(p)


def run_detector() -> tuple[int, dict | None, str]:
    """(rc, parsed report or None, stderr)."""
    p = subprocess.run(
        [sys.executable, str(TOOL), "--repo", str(FIXTURE), "--json"],
        capture_output=True, text=True, cwd=str(REPO), timeout=120)
    rep = None
    if p.stdout.strip():
        try:
            rep = json.loads(p.stdout)
        except json.JSONDecodeError:
            rep = None
    return p.returncode, rep, p.stderr


def law_rel_map(rep: dict) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for row in rep["findings"] + rep["advisories"]:
        out.setdefault(row["law"], []).append(row["rel"])
    return {k: sorted(v) for k, v in sorted(out.items())}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="closure-CLI canary (golden census)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    problems: list[str] = []
    if not TOOL.is_file():
        problems.append(f"tool missing: {disp(TOOL)}")
    if not (FIXTURE / "site" / "index.html").is_file():
        problems.append(f"fixture missing: {disp(FIXTURE)}")
    if problems:
        out = {"tool": "check_asset_closure", "golden_ok": False, "rc": 2,
               "problems": problems}
        print(json.dumps(out, indent=1) if args.json else "\n".join(problems),
              file=sys.stderr if not args.json else sys.stdout)
        return 2

    rc, rep, err = run_detector()
    if rc == 2 or rep is None:
        msg = f"detector InputLaw/parse failure rc={rc}: {(err or rep or '').strip()[:200]}"
        out = {"tool": "check_asset_closure", "golden_ok": False, "rc": 2,
               "problems": [msg]}
        print(json.dumps(out, indent=1) if args.json else msg,
              file=sys.stderr if not args.json else sys.stdout)
        return 2

    counts = rep["summary"]["counts"]
    law_rel = law_rel_map(rep)
    census = {k: rep["summary"][k] for k in GOLDEN_CENSUS}
    drift: list[str] = []
    if counts != GOLDEN_COUNTS:
        drift.append(f"counts {counts} != golden {GOLDEN_COUNTS}")
    if law_rel != GOLDEN_LAW_REL:
        drift.append(f"law->rel {law_rel} != golden {GOLDEN_LAW_REL}")
    if census != GOLDEN_CENSUS:
        drift.append(f"census {census} != golden {GOLDEN_CENSUS}")

    rc_out = 3 if drift else 0
    out = {"tool": "check_asset_closure", "schema": rep["schema"],
           "golden_ok": not drift, "rc": rc_out,
           "detector_rc": rc, "counts": counts, "law_rel": law_rel,
           "summary": rep["summary"], "drift": drift}
    if args.json:
        print(json.dumps(out, indent=1, sort_keys=True))
    elif drift:
        print("check_asset_closure: DRIFT vs golden census", file=sys.stderr)
        for d in drift:
            print(f"  - {d}", file=sys.stderr)
    else:
        print("check_asset_closure: golden census OK "
              "(A1=1 A2=1 A3=1 C1=1 C2=1, 2/5 assets reached)")
    return rc_out


if __name__ == "__main__":
    sys.exit(main())
