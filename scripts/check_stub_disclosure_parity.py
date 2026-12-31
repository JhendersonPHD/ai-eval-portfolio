#!/usr/bin/env python3
"""Wave 421 — stub-disclosure parity.

The recruiter benchmark cards and study pages carry three kinds of stub
claims: the `(N stubs)` xref chip, the stats-block `disclosed stubs` /
`reproduced byte-for-byte` counters, and the `N aggregate-only stubs`
prose. W882 grew the disclosed set from 3 to 5 studies, and only the
prose moved — the chips and stats silently kept claiming 3 (and, on
`interview-mode.html`, 0). This gate reads the *live* registry out of
`run_all_benchmarks.py` and fails on any card claim that drifts from it.

The runner output itself is owned by `check_benchmark_card.py` (Expect
line vs `--summary`); this gate owns the surrounding marketing copy.
Stdlib only; no network; L2/L3 air-gap safe (reads lane-local files).
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Pages whose card claims are audited. Dated evidence captures
# (runs/**, site/*-data.js embedded transcripts) are deliberately NOT
# audited: they are snapshots of what the runner printed on their
# measurement day, and README already discloses their staleness.
PAGES = [
    "site/index.html",
    "site/proof-matrix.html",
    "site/recruiter-pack.html",
    "site/interview-mode.html",
    "site/recruiter-benchmark-card.html",
    "site/eval-reproduction-guide.html",
    "README.md",
]


def load_registry(root: Path) -> tuple[int, int, list[str]]:
    """(stub_count, reproduced_count, stub_ids) from run_all_benchmarks.py."""
    tree = ast.parse((root / "run_all_benchmarks.py").read_text(encoding="utf-8"))
    wanted = {"STUB_STUDIES", "BENCHMARKS", "ANALYSIS_BENCHMARKS"}
    out: dict[str, list[str]] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            value = node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names, value = [node.target.id], node.value
        else:
            continue
        if not names or names[0] not in wanted or value is None:
            continue
        if not isinstance(value, (ast.List, ast.Tuple)):
            continue
        ids: list[str] = []
        for elt in value.elts:
            if isinstance(elt, ast.Dict):
                for key, val in zip(elt.keys, elt.values):
                    if (isinstance(key, ast.Constant) and key.value == "id"
                            and isinstance(val, ast.Constant)
                            and isinstance(val.value, str)):
                        ids.append(val.value)
            elif isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                ids.append(elt.value)
        out[names[0]] = ids
    missing = wanted - set(out)
    if missing:
        raise SystemExit(f"run_all_benchmarks.py: registries not found: {sorted(missing)}")
    return len(out["STUB_STUDIES"]), len(out["BENCHMARKS"]) + len(out["ANALYSIS_BENCHMARKS"]), out["STUB_STUDIES"]


CHIP_RE = re.compile(r"\((\d+) stubs\)")
STAT_RE = re.compile(r"<div class=n>(\d+)</div><div class=l>([^<]*(?:reproduced byte-for-byte|disclosed stubs)[^<]*)</div>")
PROSE_RE = re.compile(r"(\d+)(?: disclosed)? aggregate-only stubs")


def check_page(text: str, stubs: int, reproduced: int) -> list[str]:
    issues: list[str] = []
    for m in CHIP_RE.finditer(text):
        if int(m.group(1)) != stubs:
            issues.append(f"stub chip says ({m.group(1)} stubs), runner discloses {stubs}")
    for m in STAT_RE.finditer(text):
        n, label = int(m.group(1)), m.group(2)
        want = reproduced if "reproduced byte-for-byte" in label else stubs
        if n != want:
            issues.append(f"stat '{label.strip()[:44]}' says {n}, runner gives {want}")
    for m in PROSE_RE.finditer(text):
        if int(m.group(1)) != stubs:
            issues.append(f"prose says {m.group(1)} aggregate-only stubs, runner discloses {stubs}")
    return issues


def check_root(root: Path) -> dict[str, list[str]]:
    stubs, reproduced, _ = load_registry(root)
    report: dict[str, list[str]] = {}
    for rel in PAGES:
        p = root / rel
        if not p.exists():
            report[rel] = [f"missing {rel}"]
            continue
        report[rel] = check_page(p.read_text(encoding="utf-8"), stubs, reproduced)
    return {k: v for k, v in report.items() if v}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="stub-disclosure parity vs live runner registry")
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    findings = check_root(Path(a.root))
    stubs, reproduced, ids = load_registry(Path(a.root))
    if a.json:
        print(json.dumps({"stubs": stubs, "stub_ids": ids, "reproduced": reproduced,
                          "findings": findings}, indent=2))
    else:
        print(f"runner registry: {stubs} disclosed stubs {ids} · {reproduced} reproduced")
        for page, issues in findings.items():
            for issue in issues:
                print(f"DRIFT {page}: {issue}")
        if not findings:
            print("OK  all stub/reproduced claims match the live runner registry")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
