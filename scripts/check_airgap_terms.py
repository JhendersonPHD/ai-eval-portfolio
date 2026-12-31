#!/usr/bin/env python3
"""Air-gap term scanner for public showcase files (stdlib only).

Flags, whole-file (scripts, JSON-LD, attributes included):
  ip         RFC1918 address (192.168.x.x, 10.x.x.x, 172.16-31.x.x)
  host       fleet codenames (koopa, bowser, mario, luigi, kingboo,
             donkeykong, windtoad, earthtoad, firetoad, paiton)
  archive    protected archive paths (ZWork, Probate)
  brand      GlassThorn / Glass Thorn (L2 creative brand, not L3)

Allowlisted files may carry a kind when the term is the point of the
page (toad-pool demos, the GlassThorn lane ADR). Deterministic: sorted
files, line numbers, no clock/RNG/network.

Usage: python3 scripts/check_airgap_terms.py [root ...] [--json]
Default roots: site/ case-studies/ docs/. Exit 0 clean, 1 drift.
"""
import argparse
import json
import re
import sys
from pathlib import Path

DEFAULT_ROOTS = ("site", "case-studies", "docs")
TEXT_EXTS = {".html", ".md", ".json", ".js", ".css", ".txt"}
PATTERNS = {
    "host": re.compile(
        r"\b(koopa|bowser|mario|luigi|kingboo|donkeykong|"
        r"windtoad|earthtoad|firetoad|paiton)\b", re.I),
    "archive": re.compile(r"\b(ZWork|Probate)\b"),
    "brand": re.compile(r"Glass\s?Thorn", re.I),
    "ip": re.compile(r"\b(?:192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|"
                     r"172\.(?:1[6-9]|2\d|3[01])\.\d+\.\d+)\b"),
}
# file (repo-relative) -> kinds allowed there (measured 2026-12-31)
ALLOWLIST = {
    "site/calibration-pareto-safety-eval-lab-data.js": {"host"},
    "site/calibration-pareto-safety-eval-lab.js": {"host"},
    "site/eval-reliability-lab-data.js": {"host"},
    "site/eval-schema-transcript-lab-data.js": {"host"},
    "site/eval-schema-transcript-lab.html": {"host"},
    "site/kv-slo-cliff-data.js": {"host"},
    "site/kv-slo-cliff-explorer.html": {"host"},
    "site/kv-slo-envelope-demo.html": {"host"},
    "site/mcp-firewall-scan-walkthrough.html": {"host"},
    "site/media/videos/manifest.json": {"host"},
    "site/meta-mcp-tool-discovery-firewall.html": {"host"},
    "site/oss-tools/h3-video-eval/docs/QUICKSTART.md": {"host"},
    "site/oss-tools/kv-slo-bench/README.md": {"host"},
    "site/oss-tools/kv-slo-bench/TUTORIAL.md": {"host"},
    "site/oss-tools/kv-slo-bench/docs/H3-PROMO-STORYBOARD.md": {"host"},
    "site/oss-tools/rag-injection-fuzz/docs/H3-PROMO-STORYBOARD.md": {"host"},
    "site/oss-tools-hub.html": {"host"},
    "site/videos.html": {"host"},
    "docs/adr-summary.md": {"brand"},
}


def scan_file(path, repo):
    """Return [(kind, line, match)] for one text file."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    rel = str(path.relative_to(repo)) if path.is_relative_to(repo) else str(path)
    allowed = ALLOWLIST.get(rel, set())
    findings = []
    for kind, pattern in PATTERNS.items():
        if kind in allowed:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for m in pattern.finditer(line):
                findings.append((kind, lineno, m.group(0)))
    return sorted(findings)


def scan(roots, repo):
    results = {}
    for root in roots:
        root = Path(root)
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
            if path.is_file() and path.suffix.lower() in TEXT_EXTS \
                    and ".git" not in path.parts:
                findings = scan_file(path, repo)
                if findings:
                    results[str(path)] = findings
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("roots", nargs="*", default=list(DEFAULT_ROOTS))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    repo = Path(__file__).resolve().parents[1]
    results = scan(args.roots, repo)
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for path, findings in sorted(results.items()):
            for kind, lineno, match in findings:
                print(f"  {path}:{lineno}: {kind}: {match}")
        print(f"DRIFT ({len(results)} files): "
              + ("all public files air-gapped" if not results
                 else "see findings above"))
    return 0 if not results else 1


if __name__ == "__main__":
    raise SystemExit(main())
