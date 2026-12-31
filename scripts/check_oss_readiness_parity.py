#!/usr/bin/env python3
"""Wave 396 (2026-12-23) — #oss-compare-matrix <-> LAUNCH-READINESS.md parity CLI.

Promotes the W392 rendered-DOM parity law (test_wave392_hub_compare_matrix_
playwright.py::test_matrix_rows_and_readiness_parity) into a standalone,
browser-free CI checker: the hub matrix rows are STATIC HTML inside
``<tbody id="ocm-body">``, so stdlib parsing of the hub plus
``site/oss-tools/LAUNCH-READINESS.md`` reproduces the parity surface without
Playwright. The W392 test stays as the rendered-DOM law; this checker guards
the source of truth the rendered DOM is built from, so CI can run it on any
checkout in seconds.

Laws (mirroring the W392 test):
  * LAUNCH-READINESS.md audits all 8 tools and the hub matrix has exactly
    those rows, in EXPECTED_ORDER (featured badges carry no id change);
  * every hub row exists in LAUNCH-READINESS.md;
  * the ``ocm-ver`` cell carries ``v<version>``, ``<tests> tests`` and a
    verdict segment (text after the last ``·``) equal to the md verdict;
  * every row carries exactly 4 links: README.md, TUTORIAL.md (same package
    dir), ``media/hooks/<id>-hook-12s.mp4`` and one deep-dive ``.html``.

Exit codes: ``0`` = clean, ``2`` = parity findings, ``1`` = usage/IO error.
Same contract as ``scripts/check_internal_links.py`` (wave 282). Offline,
deterministic, stdlib only; pure functions importable for pytest pins.
"""
from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path
from typing import Dict, List

HERE = Path(__file__).resolve().parent
DEFAULT_HUB = HERE.parent / "site" / "oss-tools-hub.html"
DEFAULT_READINESS = HERE.parent / "site" / "oss-tools" / "LAUNCH-READINESS.md"

EXPECTED_ORDER = [
    "mcp-firewall-scan",
    "agent-zombie-trace",
    "rag-injection-fuzz",
    "kv-slo-bench",
    "cua-ruler-bench",
    "judge-drift-check",
    "jepa-occlusion-probe",
    "h3-video-eval",
]

READINESS_ROW_RE = re.compile(
    r"\| \[`([a-z0-9-]+)`\]\([^)]*\) \| `([^`]+)` \| ([^|]+) \|.*\|[^|]*`(\d+) passed`"
)
TAG_RE = re.compile(r"<[^>]+>")


def readiness_rows(path: Path) -> Dict[str, Dict[str, str]]:
    """Parse the LAUNCH-READINESS.md master table -> {id: {version, tests, verdict}}."""
    out: Dict[str, Dict[str, str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        m = READINESS_ROW_RE.match(line.strip())
        if m:
            tid, version, verdict, tests = m.groups()
            out[tid] = {
                "version": version,
                "tests": tests,
                "verdict": verdict.strip().strip("`").strip()
                           .lstrip("✓✖ ").strip(),
            }
    return out


def hub_matrix_rows(path: Path) -> List[Dict[str, object]]:
    """Parse the static #ocm-body matrix -> [{tool, ver, hrefs}]."""
    src = path.read_text(encoding="utf-8")
    start = src.index('<tbody id="ocm-body">')
    end = src.index("</tbody>", start)
    rows: List[Dict[str, object]] = []
    for tr in re.findall(r"<tr[^>]*>.*?</tr>", src[start:end], re.S):  # W402: rows may carry data-ocm-* filter attrs
        m = re.search(r'<a class="ocm-name"[^>]*>(.*?)</a>', tr, re.S)
        v = re.search(r'<td class="ocm-ver">(.*?)</td>', tr, re.S)
        if not m or not v:
            continue
        tool_html = re.sub(r'<span class="ocm-badge">.*?</span>', "", m.group(1), flags=re.S)
        rows.append({
            "tool": TAG_RE.sub("", tool_html).strip(),
            "ver": TAG_RE.sub("", html.unescape(v.group(1))).strip(),
            "hrefs": re.findall(r'<a[^>]*href="([^"]+)"', tr),
        })
    return rows


def check(hub: Path, readiness: Path,
          order: List[str] | None = None) -> List[str]:
    """Return the sorted parity findings (empty = clean).

    ``order`` defaults to EXPECTED_ORDER (the 8-tool site law); fixtures may
    pass their own roster so the count+order laws stay meaningful off-site.
    """
    order = list(order or EXPECTED_ORDER)
    rows = hub_matrix_rows(hub)
    rr = readiness_rows(readiness)
    findings: List[str] = []
    if len(rr) != len(order):
        findings.append(f"readiness: {len(rr)} rows, expected {len(order)}")
    if [r["tool"] for r in rows] != order:
        findings.append(
            f"hub: row order {[r['tool'] for r in rows]} != {order}")
    for r in rows:
        tid = str(r["tool"])
        exp = rr.get(tid)
        if exp is None:
            findings.append(f"{tid}: missing from LAUNCH-READINESS.md")
            continue
        ver = str(r["ver"])
        if f"v{exp['version']}" not in ver:
            findings.append(f"{tid}: version drift {ver!r} vs {exp['version']!r}")
        if f"{exp['tests']} tests" not in ver:
            findings.append(f"{tid}: test-count drift {ver!r}")
        verdict = ver.split("·")[-1].strip()
        if verdict != exp["verdict"]:
            findings.append(f"{tid}: verdict drift {verdict!r} vs {exp['verdict']!r}")
        hrefs = [str(h) for h in r["hrefs"]]  # type: ignore[index]
        if len(hrefs) != 4:
            findings.append(f"{tid}: expected 4 links, got {len(hrefs)}")
            continue
        if hrefs[0] != f"oss-tools/{tid}/README.md":
            findings.append(f"{tid}: readme link {hrefs[0]!r}")
        if not (hrefs[1].startswith(f"oss-tools/{tid}/")
                and hrefs[1].endswith("TUTORIAL.md")):
            findings.append(f"{tid}: tutorial link {hrefs[1]!r}")
        if hrefs[2] != f"media/hooks/{tid}-hook-12s.mp4":
            findings.append(f"{tid}: hook link {hrefs[2]!r}")
        if not hrefs[3].endswith(".html"):
            findings.append(f"{tid}: deep-dive link {hrefs[3]!r}")
    return sorted(findings)


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hub", type=Path, default=DEFAULT_HUB)
    ap.add_argument("--readiness", type=Path, default=DEFAULT_READINESS)
    ap.add_argument("--json", action="store_true", help="emit findings as JSON")
    args = ap.parse_args(argv)
    for p in (args.hub, args.readiness):
        if not p.is_file():
            print(f"missing input: {p}", file=sys.stderr)
            return 1
    findings = check(args.hub, args.readiness)
    if args.json:
        import json
        print(json.dumps({"clean": not findings, "findings": findings}))
    else:
        for f in findings:
            print("PARITY:", f)
        print(f"oss-readiness-parity: cells={len(hub_matrix_rows(args.hub))} "
              f"findings={len(findings)} clean={not findings}")
    return 0 if not findings else 2


if __name__ == "__main__":
    raise SystemExit(main())