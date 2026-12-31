#!/usr/bin/env python3
"""benchmark_footnote_integrity.py — metric-card/methodology footnote link
integrity gate for the built site (stdlib only, read-only, offline).

Every benchmark metric card and methodology footnote on a lab page grounds
its claim by naming the artifact that produced it inside a <code> element:
    <code>runs/confusion-matrix/counts.json</code>   (raw snapshot JSON)
    <code>tools/judge_calibration_svg.py</code>      (reproducible script)
A reader is supposed to be able to copy that path and reproduce the number.
Incumbents do NOT cover this: tools/check_link_anchors.py owns href/#fragment
resolution, scripts/check_card_command_paths_w359.py owns only the single
recruiter card's <pre> commands. Nothing checks that the SNAPSHOT JSONs and
SCRIPT PATHS cited across all 148 pages actually exist, parse, and carry data.

Laws (defect classes, fail rc1):
  MISSING_PATH    cited runs/…|tools/…|scripts/… path does not exist
  JSON_INVALID    cited .json exists but is not valid JSON
  JSON_EMPTY      cited .json parses to an empty container (no data to repro)
  PY_SYNTAX       cited .py exists but does not compile
Law (informational, never fails):
  N_CITATIONS     how many pages cite each artifact

Usage:
  python3 tools/benchmark_footnote_integrity.py [--site DIR] [--json]
      [--out DIR]            write results.json (+ report.md) under DIR
Exit: 0 clean | 1 defects found | 2 usage / missing site dir
Deterministic: all lists sorted, JSON keys sorted, no timestamps.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

SCHEMA = "mm2.benchmark_footnote_integrity/1"
ROOT = Path(__file__).resolve().parents[1]

CITE_RE = re.compile(
    r"<code>\s*((?:runs|tools|scripts|matcher-bench)/"
    r"[A-Za-z0-9_./-]+\.(?:json|py))\s*</code>"
)


def collect_citations(site: Path) -> Dict[str, List[str]]:
    """artifact path -> sorted pages citing it (rel paths), whole-site census."""
    cits: Dict[str, set] = {}
    for page in sorted(site.rglob("*.html")):
        rel = page.relative_to(site).as_posix()
        text = page.read_text(encoding="utf8", errors="replace")
        for m in CITE_RE.finditer(text):
            cits.setdefault(m.group(1), set()).add(rel)
    return {k: sorted(v) for k, v in sorted(cits.items())}


def check_artifact(path: str, root: Path, pages: List[str]) -> Dict[str, Any]:
    """Run every law against one cited artifact."""
    findings: List[Dict[str, str]] = []
    pp = root / path
    if not pp.exists():
        findings.append({"code": "MISSING_PATH", "detail": "file not found"})
    elif path.endswith(".json"):
        try:
            data = json.loads(pp.read_text(encoding="utf8", errors="replace"))
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            findings.append({"code": "JSON_INVALID", "detail": str(e)[:160]})
        else:
            if data == {} or data == [] or data == "" or data is None:
                findings.append({"code": "JSON_EMPTY",
                                 "detail": "parses to empty container"})
    else:  # .py
        try:
            compile(pp.read_text(encoding="utf8", errors="replace"), path, "exec")
        except SyntaxError as e:
            findings.append({"code": "PY_SYNTAX",
                             "detail": f"line {e.lineno}: {e.msg}"})
        except (UnicodeDecodeError, OSError) as e:
            findings.append({"code": "PY_SYNTAX", "detail": str(e)[:160]})
    return {"path": path, "pages": pages, "n_citations": len(pages),
            "exists": pp.exists(),
            "findings": sorted(findings, key=lambda f: (f["code"], f["detail"]))}


def audit(site: Path, root: Path) -> Dict[str, Any]:
    cits = collect_citations(site)
    artifacts = [check_artifact(p, root, pages) for p, pages in cits.items()]
    defects = [{"path": a["path"], "pages": a["pages"], **f}
               for a in artifacts for f in a["findings"]]
    return {
        "schema": SCHEMA,
        "site": site.relative_to(root).as_posix() if site != root else ".",
        "artifacts": artifacts,
        "defects": defects,
        "summary": {
            "pages_cited_from": sorted({p for a in artifacts for p in a["pages"]}),
            "n_artifacts": len(artifacts),
            "n_citation_pairs": sum(a["n_citations"] for a in artifacts),
            "n_defects": len(defects),
            "by_code": _by_code(defects),
            "clean": not defects,
        },
    }


def _by_code(defects: List[Dict[str, Any]]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for d in defects:
        out[d["code"]] = out.get(d["code"], 0) + 1
    return dict(sorted(out.items()))


def render_md(rep: Dict[str, Any]) -> str:
    s = rep["summary"]
    lines = [
        f"# Benchmark footnote link integrity — {SCHEMA}",
        "",
        f"Artifacts cited: **{s['n_artifacts']}** "
        f"({s['n_citation_pairs']} page-citations). "
        f"Defects: **{s['n_defects']}** — "
        + (", ".join(f"`{k}`×{v}" for k, v in s["by_code"].items())
           if s["by_code"] else "none")
        + ".",
        "",
    ]
    if rep["defects"]:
        lines += ["|code|artifact|cited from|detail|", "|---|---|---|---|"]
        for d in rep["defects"]:
            lines.append(f"|{d['code']}|`{d['path']}`|"
                         f"{', '.join(d['pages'])}|{d['detail']}|")
    else:
        lines.append("All cited snapshot JSONs and script paths resolve, "
                     "parse, compile, and carry data.")
    return "\n".join(lines) + "\n"


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Metric-card/methodology footnote link integrity gate")
    ap.add_argument("--root", default=str(ROOT), help="repo root (default: portfolio)")
    ap.add_argument("--site", default=None, help="site dir (default: <root>/site)")
    ap.add_argument("--out", default=None, help="write results.json + report.md here")
    ap.add_argument("--json", action="store_true", help="print report JSON to stdout")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    site = Path(a.site).resolve() if a.site else root / "site"
    if not site.is_dir():
        print(f"SITE_DIR_MISSING: {site}", file=sys.stderr)
        return 2
    rep = audit(site, root)
    if a.out:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "results.json").write_text(
            json.dumps(rep, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf8")
        (out / "report.md").write_text(render_md(rep), encoding="utf8")
    if a.json:
        print(json.dumps(rep, sort_keys=True, ensure_ascii=False))
    s = rep["summary"]
    tag = "CLEAN" if s["clean"] else "DIRTY"
    print(f"FOOTNOTE_INTEGRITY {tag} artifacts={s['n_artifacts']} "
          f"citations={s['n_citation_pairs']} defects={s['n_defects']} "
          + " ".join(f"{k}={v}" for k, v in s["by_code"].items()))
    return 0 if s["clean"] else 1


if __name__ == "__main__":
    sys.exit(main())
