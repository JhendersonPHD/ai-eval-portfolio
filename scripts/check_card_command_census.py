#!/usr/bin/env python3
"""Card "<N> passed" claims vs the collection census (W565).

check_card_expect_reproducible.py (W415) answers "does the Expect line come out
of the command?" by RUNNING the suite, which takes minutes, so in practice the
"<N> passed" claim is skipped (NOT-RUN) every wave. This gate is the cheap
NECESSARY-condition check: `pytest -q` can never report more passes than it
collects, so a claim larger than the census of every command on the card is
falsified in ~50 s without running anything.

Verdicts per numeric claim on the five card pages:

  IMPOSSIBLE     n exceeds the census of every card command (and every sum of
                 the two legs of cmd 2). passed <= collected always, so no
                 paste can produce n. This is the only failing verdict.
  CENSUS-MATCH   n equals some card command's census. Necessary, NOT
                 sufficient: skips, xfail and errors make passed < collected.
                 Confirming the exact number still needs W415 --with-pytest.
  PINNED         n matches no census, but the page discloses it as a pinned
                 subset ("N is the pinned offline-check subset ...").
  UNSELECTABLE   n matches no census and the page does not disclose it. The
                 number may still be reachable (a suite with skips prints
                 fewer passes than it collects), so this is reported, not
                 failed — it means no card command is scoped to produce it.

Exit 0 = no IMPOSSIBLE claim. Everything else is reported so the drift is
visible instead of silent. Footnote-census staleness ("N in tests/ + M in
matcher-bench/tests") is NOT checked here: check_benchmark_card.py --live owns
it and already fails on it.

Stdlib only. Runs three `--collect-only` passes (~50 s).
"""
from __future__ import annotations

import argparse
import html
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["site/index.html", "site/proof-matrix.html", "site/recruiter-pack.html",
         "site/eval-reproduction-guide.html", "site/recruiter-benchmark-card.html"]

# The pytest legs the card's second command pastes, plus the footnote's own
# scope. Bare root is what `pytest -q` really collects, which is why a
# tests/-scoped footnote and an unscoped command cannot agree.
SCOPES = {
    "root": [],
    "tests/": ["tests/"],
    "matcher-bench/tests": ["matcher-bench/tests"],
}

CODE_RE = re.compile(r"<code[^>]*>(.*?)</code>", re.S)
OUT_RE = re.compile(r'class="audit90-out"[^>]*>([^<]*)', re.S)
PASSED_RE = re.compile(r"(\d[\d,]*) passed")
PINNED_RE = re.compile(r"(\d[\d,]*) is the pinned offline-check subset")
COLLECTED_RE = re.compile(r"(\d[\d,]*) tests? collected")


def _num(s: str) -> int:
    return int(s.replace(",", ""))


def claim_cells(page_html: str) -> list[str]:
    """Fragments a claim can live in, scanned one at a time so one claim cannot
    swallow its neighbour (same rule as W415)."""
    return [html.unescape(c) for c in
            CODE_RE.findall(page_html) + OUT_RE.findall(page_html)]


def page_claims(page_html: str) -> dict:
    """{passed: set[int], pinned: set[int]} for one page."""
    passed, pinned = set(), set()
    for cell in claim_cells(page_html):
        passed.update(_num(m.group(1)) for m in PASSED_RE.finditer(cell))
        pinned.update(_num(m.group(1)) for m in PINNED_RE.finditer(cell))
    # The pinned-subset disclosure is prose, not always inside a claim cell.
    pinned.update(_num(m.group(1)) for m in PINNED_RE.finditer(page_html))
    return {"passed": passed, "pinned": pinned}


def live_census(root: Path, timeout: int) -> dict[str, int]:
    """Collected-test count per scope. A scope that cannot be collected is an
    error, not a zero: a silent 0 would read as "no tests, claim reproduced"."""
    out: dict[str, int] = {}
    for name, args in SCOPES.items():
        cmd = [sys.executable, "-m", "pytest", "--collect-only", "-q",
               "-p", "no:cacheprovider", *args]
        try:
            r = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True,
                               timeout=timeout)
        except (subprocess.TimeoutExpired, OSError) as exc:
            raise RuntimeError(f"{name}: collect did not run ({exc})") from exc
        found = COLLECTED_RE.findall(r.stdout + r.stderr)
        if not found:
            raise RuntimeError(f"{name}: no 'N tests collected' line "
                               f"(rc={r.returncode})")
        out[name] = _num(found[-1])
    return out


def classify(claims: dict, census: dict[str, int]) -> list[tuple[str, str]]:
    """One (verdict, detail) per distinct claim on a page."""
    lines: list[tuple[str, str]] = []
    # `pytest -q && pytest -q matcher-bench/tests` prints two totals; a claim
    # may legitimately be either leg or their sum.
    candidates = set(census.values())
    candidates.add(census["root"] + census["matcher-bench/tests"])
    candidates.add(census["tests/"] + census["matcher-bench/tests"])
    ceiling = max(candidates)

    for n in sorted(claims["passed"]):
        if n > ceiling:
            lines.append(("IMPOSSIBLE", f"passed {n:,} exceeds every card "
                                        f"command census (max {ceiling:,}); "
                                        "passed <= collected always"))
        elif n in candidates:
            lines.append(("CENSUS-MATCH", f"passed {n:,} equals a card command's "
                                          "census (necessary, not sufficient)"))
        elif n in claims["pinned"]:
            lines.append(("PINNED", f"passed {n:,} matches no card command census; "
                                    "page discloses it as a pinned subset"))
        else:
            lines.append(("UNSELECTABLE", f"passed {n:,} matches no card command "
                                          f"census (max {ceiling:,}) and is not "
                                          "disclosed as pinned"))
    return lines


def check(root: Path = ROOT, timeout: int = 600) -> tuple[list[str], int]:
    pages = {p: (root / p).read_text(encoding="utf-8")
             for p in PAGES if (root / p).is_file()}
    if not pages:
        return ["no card pages found"], 2
    census = live_census(root, timeout)
    lines = [f"CENSUS     root={census['root']:,} tests/={census['tests/']:,} "
             f"matcher-bench/tests={census['matcher-bench/tests']:,}"]
    status = 0
    for name, text in pages.items():
        for verdict, detail in classify(page_claims(text), census):
            lines.append(f"{verdict:<14}{name}: {detail}")
            if verdict == "IMPOSSIBLE":
                status = 1
    return lines, status


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--timeout", type=int, default=600)
    args = ap.parse_args(argv)
    try:
        lines, status = check(Path(args.root), args.timeout)
    except RuntimeError as exc:
        print(f"ERROR {exc}")
        return 2
    for line in lines:
        print(line)
    return status


if __name__ == "__main__":
    sys.exit(main())
