#!/usr/bin/env python3
"""Static demo bundle budget check: HTML/JS/CSS transfer sizes.

Pure Python, stdlib only. Scans a file or directory (recursively,
skipping hidden dirs and ``node_modules``) for ``.html``/``.htm``,
``.js`` and ``.css`` assets and reports raw and gzip-compressed
sizes (gzip at level 9 as the transfer proxy). Budgets default to
256 KiB raw / 100 KiB gzip per file and 1024 KiB raw / 400 KiB gzip
for the whole bundle, all overridable in KB. Exit 0 within budget,
1 over budget, 2 bad input. Schema ``l3-portfolio/demo-budget/v1``;
``--out`` writes the JSON report (stdout default).
"""
import argparse
import gzip
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/demo-budget/v1"
EXTENSIONS = {".html", ".htm", ".js", ".css"}
SKIP_DIRS = {".git", "node_modules", "__pycache__"}
KIB = 1024


def collect_files(path):
    """Return sorted asset paths under ``path`` (a file or directory)."""
    if path.is_file():
        return [path] if path.suffix.lower() in EXTENSIONS else []
    if not path.is_dir():
        raise ValueError(f"not a file or directory: {path}")
    found = []
    for candidate in sorted(path.rglob("*")):
        if candidate.is_file() and candidate.suffix.lower() in EXTENSIONS:
            if not any(part in SKIP_DIRS or part.startswith(".") for part in candidate.relative_to(path).parts[:-1]):
                found.append(candidate)
    return found


def file_sizes(path):
    data = path.read_bytes()
    return {"path": str(path), "raw_bytes": len(data),
            "gzip_bytes": len(gzip.compress(data, compresslevel=9))}


def build_report(path, max_file_kb=256, max_total_kb=1024,
                 max_file_gzip_kb=100, max_total_gzip_kb=400):
    if min(max_file_kb, max_total_kb, max_file_gzip_kb, max_total_gzip_kb) < 1:
        raise ValueError("all budget limits must be >= 1 KiB")
    files = [file_sizes(p) for p in collect_files(path)]
    if not files:
        raise ValueError(f"no .html/.js/.css assets found under {path}")
    violations = []
    for entry in files:
        if entry["raw_bytes"] > max_file_kb * KIB:
            violations.append({"path": entry["path"], "kind": "file_raw",
                               "bytes": entry["raw_bytes"], "limit_bytes": max_file_kb * KIB})
        if entry["gzip_bytes"] > max_file_gzip_kb * KIB:
            violations.append({"path": entry["path"], "kind": "file_gzip",
                               "bytes": entry["gzip_bytes"], "limit_bytes": max_file_gzip_kb * KIB})
    total_raw = sum(e["raw_bytes"] for e in files)
    total_gzip = sum(e["gzip_bytes"] for e in files)
    if total_raw > max_total_kb * KIB:
        violations.append({"path": str(path), "kind": "total_raw",
                           "bytes": total_raw, "limit_bytes": max_total_kb * KIB})
    if total_gzip > max_total_gzip_kb * KIB:
        violations.append({"path": str(path), "kind": "total_gzip",
                           "bytes": total_gzip, "limit_bytes": max_total_gzip_kb * KIB})
    return {"schema": SCHEMA, "root": str(path), "n_files": len(files),
            "limits_kib": {"max_file": max_file_kb, "max_total": max_total_kb,
                           "max_file_gzip": max_file_gzip_kb, "max_total_gzip": max_total_gzip_kb},
            "total_raw_bytes": total_raw, "total_gzip_bytes": total_gzip,
            "total_raw_kib": total_raw / KIB, "total_gzip_kib": total_gzip / KIB,
            "within_budget": not violations, "violations": violations, "files": files}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("path", help="demo HTML/JS/CSS file or directory to check")
    ap.add_argument("--max-file-kb", type=int, default=256)
    ap.add_argument("--max-total-kb", type=int, default=1024)
    ap.add_argument("--max-file-gzip-kb", type=int, default=100)
    ap.add_argument("--max-total-gzip-kb", type=int, default=400)
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    args = ap.parse_args(argv)
    try:
        report = build_report(Path(args.path), args.max_file_kb, args.max_total_kb,
                              args.max_file_gzip_kb, args.max_total_gzip_kb)
    except (OSError, ValueError) as exc:
        print(f"demo_budget_chk: {exc}", file=sys.stderr)
        return 2
    text_out = json.dumps(report, indent=2) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text_out, encoding="utf-8")
    print(text_out, end="")
    return 1 if report["violations"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
