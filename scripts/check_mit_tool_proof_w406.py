#!/usr/bin/env python3
"""ft7 Wave 406 — MIT tool proof stays aligned with the CLIs on disk.

Distinct from W403 (498 footnote), W400 (copy lines visible), W405
(kappa math): the printable recruiter-benchmark-card.html must name
every MIT CLI in TOOLS with its exact --demo output, and each CLI file
must exist, be executable, and carry "MIT-licensed" in its docstring —
so the card's proof line can never drift from the tools it cites.
Stdlib only. Exit 0 = aligned, 1 = drift, 2 = usage.

Roster history: seven (W406) -> ten (W421) -> eleven (W422) -> twelve
(W598, after et1 W1571 added mcnemar_gate to the card) -> fourteen
(W462, after rouge_l_gate + token_f1_gate joined the card). TOOLS and WORDS
are a hand-maintained copy of the card's proof bullets; W599-A tracks
deriving them from the card so a sibling card edit cannot red this gate.
Until then tests/test_mit_tool_proof_roster_sync_w462.py triangulates this
roster against the card and the W461 --demo map: any surface moving alone
trips that test, and this file must be updated in the same wave as the card.
"""
import argparse
import os
import re
import sys
from pathlib import Path

CARD = "recruiter-benchmark-card.html"
TOOLS = [("judge_kappa_gate.py", "kappa=0.5238"),
         ("retry_latency_budget.py", "p90=4500.0ms"),
         ("pass_at_k_gate.py", "pass@3=0.3542"),
         ("wilson_ci_gate.py", "Wilson CI [0.7149, 0.9166]"),
         ("f1_gate.py", "F1=0.7755"),
         ("auroc_gate.py", "AUROC 0.875"),
         ("ece_gate.py", "ECE=0.08"),
         ("brier_gate.py", "Brier 0.025"),
         ("bootstrap_ci_gate.py", "Bootstrap CI [0.7400, 0.9400]"),
         ("mcc_gate.py", "MCC=0.5604"),
         ("logloss_gate.py", "Log-loss 0.1643"),
         ("mcnemar_gate.py", "chi2=4.2667 p=0.0389"),
         ("rouge_l_gate.py", "mean_f1=0.5833"),
         ("token_f1_gate.py", "mean token F1=0.8364")]


def check_card(text: str) -> list[str]:
    issues = []
    if "MIT OSS tool proof" not in text:
        issues.append("card has no 'MIT OSS tool proof' section")
    for name, demo_out in TOOLS:
        if name not in text:
            issues.append(f"card does not name {name}")
        if demo_out not in text:
            issues.append(f"card does not cite {name} demo output {demo_out!r}")
    if "MIT-licensed" not in text:
        issues.append("card does not say MIT-licensed")
    return issues


def check_tool(root: Path, name: str) -> list[str]:
    p = root / "site" / "oss-tools" / name
    if not p.is_file():
        return [f"{name} missing"]
    issues = []
    if not os.access(p, os.X_OK):
        issues.append(f"{name} not executable")
    if "MIT-licensed" not in p.read_text(encoding="utf-8").splitlines()[1]:
        issues.append(f"{name} docstring lacks MIT-licensed")
    return issues


WORDS = {i: w for i, w in enumerate(
    ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight",
     "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen",
     "sixteen", "seventeen", "eighteen", "nineteen", "twenty"], start=0)}


def check_count(html: str, n: int) -> list[str]:
    """Proof bullets, spelled-out counts and len(TOOLS) must agree (W453).

    pass@k joined the card at W409 and Wilson at W412 while the intro
    still said "Two ... CLIs" and the close still said "Both are
    MIT-licensed" — nothing compared the prose count to the bullets.
    The law: the proof section has exactly n <li> bullets and both
    spelled-out numbers ("Four ... CLIs", "All four are MIT-licensed")
    name n.
    """
    issues = []
    m = re.search(r"<h2>MIT OSS tool proof</h2>(.*?)</section>", html, re.S)
    if not m:
        return ["proof section not found for count check"]
    sec = m.group(1)
    bullets = len(re.findall(r"^<li>", sec, re.M))
    if bullets != n:
        issues.append(f"proof section has {bullets} <li> bullets, TOOLS names {n}")
    want = WORDS.get(n, str(n))
    intro = re.search(r"<p>([A-Za-z]+) MIT-licensed", sec)
    if not intro:
        issues.append("intro prose count line not found")
    elif intro.group(1).lower() != want:
        issues.append(f"intro says '{intro.group(1)} MIT-licensed' "
                      f"but {n} tools cited (want '{want}')")
    close = re.search(r"<p>All ([a-z]+) are MIT-licensed", sec)
    if not close:
        issues.append("'All <count> are MIT-licensed' close line not found")
    elif close.group(1) != want:
        issues.append(f"close says 'All {close.group(1)} are' "
                      f"but {n} tools cited (want '{want}')")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"no such root: {root}", file=sys.stderr)
        return 2
    rc = 0
    card = root / "site" / CARD
    if card.is_file():
        text = card.read_text(encoding="utf-8")
        issues = check_card(text) + check_count(text, len(TOOLS))
    else:
        issues = ["card missing"]
    print(("OK  " if not issues else "DRIFT ") + f"site/{CARD}")
    for i in issues:
        print(f"  - {i}")
    rc = rc or bool(issues)
    for name, _ in TOOLS:
        issues = check_tool(root, name)
        print(("OK  " if not issues else "DRIFT ") + f"site/oss-tools/{name}")
        for i in issues:
            print(f"  - {i}")
        rc = rc or bool(issues)
    return rc


if __name__ == "__main__":
    sys.exit(main())
