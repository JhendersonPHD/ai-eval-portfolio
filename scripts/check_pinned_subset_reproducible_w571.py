#!/usr/bin/env python3
"""Pinned passed-count claims must name a scope a recruiter can run (W571).

check_card_command_census.py (W565) classifies every "<N> passed" on a card
page against the live collect census of the three SCOPES the card pastes. A
claim that matches none is not an error: it downgrades to PINNED as soon as
the page discloses the number as a pinned subset. So the pinned 498 has
shipped through every CI leg since wave 308 while no command on the page —
or anywhere in the repo — reproduces it.

Measured 2026-12-30 (`pytest --collect-only -q`):
    bare root                 23,742
    tests/                     6,055  (drifts +8..+22/day as siblings land tests)
    matcher-bench/tests            5
    tests/test_benchmark_card*   161
    -m offline -> 0 collected: the marker is not registered, so a recruiter
                   pasting `pytest -m offline` gets "no tests ran", not 498.
A "<N> passed (0 failed)" claim asserts N == collected for its scope, so a
pinned claim is only honest if some *published* scope collects exactly N.

This gate closes the hole: every pinned passed claim inside the audit zones
must equal the collect count of a scope that (a) is registered in SCOPES and
(b) is pasted on the page itself. Per-project counts in data tables ("23
passed / 0 failed" rows) belong to their harness scopes and are skipped.
Verdict: UNREPRODUCIBLE per violating claim. Exit 0 = clean or advisory;
--strict exits 1. Default advisory because closing the 5-page 498 re-stamp is
a cutover queued as W572-A; the tests pin both directions for that flip.
CLI: python3 scripts/check_pinned_subset_reproducible_w571.py
"""
from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["site/recruiter-benchmark-card.html", "site/index.html",
         "site/proof-matrix.html", "site/recruiter-pack.html",
         "site/eval-reproduction-guide.html"]

# Registered scopes: label -> argv passed to `pytest --collect-only -q` after
# the fixed flags. A scope counts as published on a page when the page pastes
# a `pytest` command whose non-flag args equal the scope's non-flag args.
SCOPES: dict[str, list[str]] = {
    "root": [],
    "tests/": ["tests/"],
    "matcher-bench/tests": ["matcher-bench/tests"],
    "tests/test_benchmark_card*": sorted(
        str(p.relative_to(ROOT))
        for p in ROOT.glob("tests/test_benchmark_card*.py")),
}

PASSED_RE = re.compile(r"(\d[\d,]*)\s+passed")
PIN_WORDS_RE = re.compile(r"pinned|offline[- ]check|subset|zero-credential",
                          re.I)
PYTEST_CMD_RE = re.compile(r"pytest\s+([^\n<]*)")

AUDIT_DIV_RE = re.compile(r"<div[^>]*id=[\"']audit-90s[\"'].*?(?=<section|\Z)",
                          re.S)
COMMANDS_SECTION_RE = re.compile(
    r"<section[^>]*aria-label=[\"'][^\"']*commands[^\"']*[\"'].*?</section>",
    re.S | re.I)


def _num(s: str) -> int:
    return int(s.replace(",", ""))


def collect_census(root: Path, timeout: int = 240) -> dict[str, int]:
    """Live collected-count per registered scope. Failure is an error, never
    a silent zero (same law as W565 live_census)."""
    out: dict[str, int] = {}
    for name, argv in SCOPES.items():
        cmd = [sys.executable, "-m", "pytest", "--collect-only", "-q",
               "-p", "no:cacheprovider", *argv]
        r = subprocess.run(cmd, cwd=str(root), capture_output=True,
                           text=True, timeout=timeout)
        found = re.findall(r"(\d+) tests? collected", r.stdout + r.stderr)
        if not found:
            raise RuntimeError(f"{name}: no 'N tests collected' line "
                               f"(rc={r.returncode})")
        out[name] = _num(found[-1])
    return out


def claim_zone(text: str) -> str:
    """Audit zones only: the id="audit-90s" region (four card pages) or the
    "The 3 commands" section (the standalone card page). Data-table rows with
    per-harness passed counts are out of scope."""
    zones = AUDIT_DIV_RE.findall(text) + COMMANDS_SECTION_RE.findall(text)
    return "\n".join(zones) if zones else text


def _pinned_discloses(body: str, n: int) -> bool:
    """True when any mention of n sits within 90 chars of a pin disclosure.
    Pages phrase it 4 ways: "N is the pinned offline-check subset", "pinned
    offline-check subset is N", "N pinned offline checks", "N offline
    checks" — each discloses a DATED pinned number; none proves the number
    is reproducible from a published command."""
    for m in re.finditer(rf"\b{n:,}\b|\b{n}\b", body):
        lo, hi = max(0, m.start() - 90), min(len(body), m.end() + 90)
        if PIN_WORDS_RE.search(body[lo:hi]):
            return True
    return False


def page_claims(text: str) -> list[dict]:
    """Distinct '<N> passed' claims in the zone, flagged pinned or bare."""
    body = html.unescape(text)
    out, seen = [], set()
    for m in PASSED_RE.finditer(body):
        n = _num(m.group(1))
        if n in seen:
            continue
        seen.add(n)
        out.append({"n": n, "pinned": _pinned_discloses(body, n)})
    return out


def published_scopes(text: str) -> set[str]:
    """Registered scope labels the page itself pastes as a runnable command."""
    body = html.unescape(text).replace("&#10;", "\n")
    hits: set[str] = set()
    for m in PYTEST_CMD_RE.finditer(body):
        rest = m.group(1).split("&&")[0].strip()
        toks = [t for t in rest.split() if not t.startswith("-")]
        for name, argv in SCOPES.items():
            atoks = [t for t in argv if not t.startswith("-")]
            if toks == atoks:
                hits.add(name)
    return hits


def audit(pages: dict[str, str], census: dict[str, int]) -> list[dict]:
    """One finding per pinned claim no published scope reproduces."""
    findings: list[dict] = []
    for name, text in pages.items():
        published = published_scopes(text)
        for claim in page_claims(claim_zone(text)):
            if not claim["pinned"]:
                continue  # bare claims are the W565 census gate's job
            if any(census.get(label) == claim["n"] for label in published):
                continue  # REPRODUCIBLE
            shown = ", ".join(f"{k}={census[k]:,}" for k in sorted(census)
                              if k in published) or "none"
            findings.append({
                "verdict": "UNREPRODUCIBLE", "page": name,
                "claim": claim["n"], "published_scopes": sorted(published),
                "detail": (f"pinned {claim['n']} passed matches no scope the "
                           f"page publishes ({shown})")})
    return findings


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--strict", action="store_true",
                    help="exit 1 on findings (default: advisory exit 0)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--census", default=None,
                    help="pre-measured {scope: count} JSON (tests/CI reuse; "
                         "live --collect-only runs when omitted)")
    args = ap.parse_args(argv)
    root = Path(args.root)
    pages = {p: (root / p).read_text(encoding="utf-8")
             for p in PAGES if (root / p).is_file()}
    if not pages:
        print("ERROR no card pages found")
        return 2
    census = (json.loads(args.census) if args.census
              else collect_census(root))
    findings = audit(pages, census)
    if args.json:
        print(json.dumps({"clean": not findings, "census": census,
                          "findings": findings}, indent=1))
    else:
        for k, v in sorted(census.items()):
            print(f"CENSUS     {k}={v:,}")
        for f in findings:
            print(f"{f['verdict']:<14}{f['page']}: {f['detail']}")
        print("PINNED_SUBSET_OK" if not findings else
              f"PINNED_SUBSET_UNREPRODUCIBLE {len(findings)}")
    return 1 if (findings and args.strict) else 0


if __name__ == "__main__":
    sys.exit(main())
