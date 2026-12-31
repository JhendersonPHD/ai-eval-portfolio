#!/usr/bin/env python3
"""MIT-licensed. oss-tools --demo determinism + zero-leak gate (Wave 461).

Every single-file CLI under site/oss-tools/ that advertises --demo must:
  1. run twice with byte-identical stdout AND stderr (synthetic fixtures:
     no clock, no RNG, no disk dependency, no network);
  2. return the pinned exit code (0 pass-demo, 1 deliberate-FAIL showcase,
     2 usage error) so a behaviour change trips this gate, not a reader;
  3. leak nothing: no lane names, client words, private IPs, hostnames,
     usernames, home paths, or internal task ids anywhere in stdout/stderr;
  4. (the four W461 demos) emit valid strict JSON with --demo plus their
     json flag.

Exit 0 = all CLIs conform. Exit 1 = drift (one line per failure, no
tracebacks, CWE-209-safe). Exit 2 = the gate itself is misconfigured
(a pinned CLI file vanished or is unrunnable). Stdlib only, offline.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OSS = HERE.parent / "site" / "oss-tools"
TIMEOUT = 90

# cli -> pinned rc from --demo (measured 2026-12-31, W461 audit table).
# rc=1 entries DELIBERATELY showcase a failing verdict in the fixture.
PINNED = {
    "auroc_gate": 0, "benchmark_card_gate": 0, "bootstrap_ci_gate": 0,
    "brier_gate": 0, "ece_gate": 1, "exec_summary_gate": 0, "f1_gate": 1,
    "fisher_exact_gate": 0, "heading_outline_gate": 0, "judge_kappa_gate": 1,
    "logloss_gate": 0, "mcc_gate": 1, "mcnemar_gate": 0,
    "mcp_recovery_scorer": 0, "pass_at_k_gate": 1, "pre_push_scrub_gate": 0,
    "retry_latency_budget": 1, "rouge_l_gate": 0, "token_f1_gate": 0,
    "wilson_ci_gate": 0,
    # collect_drift's demo shows both OK and DRIFT rows -> rc 1.
    "collect_drift": 1,
}
# W461 additions: --demo + json flag must parse as strict JSON.
JSON_FLAG = {"exec_summary_gate": "--as-json", "heading_outline_gate": "--as-json",
             "pre_push_scrub_gate": "--json", "collect_drift": "--json"}

# Zero-leak surface: lane/client names, private ranges, fleet hosts, people,
# absolute workspace paths, internal task ids. Word-boundaried where short.
LEAKS = [
    re.compile(r"GlassThorn"),
    re.compile(r"consulting", re.IGNORECASE),
    re.compile(r"\bSOW\b"),
    re.compile(r"\b(192\.168|172\.16|10\.0)\.\d"),
    re.compile(r"\b10\.\d+\.\d+\.\d+\b"),
    re.compile(r"Jonathon|Henderson"),
    re.compile(r"/home/"),
    re.compile(r"ts\.net|tail32dd06"),
    re.compile(r"\btask_id\b|\bW4\d\d\b|\bw\d{3,4}\b"),
]


def run(cli: str, extra=()) -> tuple[int, str, str]:
    p = subprocess.run([sys.executable, str(OSS / f"{cli}.py"), "--demo", *extra],
                       capture_output=True, text=True, timeout=TIMEOUT, cwd=OSS)
    return p.returncode, p.stdout, p.stderr


def main() -> int:
    fails: list[str] = []
    for cli in sorted(PINNED):
        if not (OSS / f"{cli}.py").is_file():
            print(f"MISSING {cli}.py", file=sys.stderr)
            return 2
        try:
            rc1, o1, e1 = run(cli)
            rc2, o2, e2 = run(cli)
        except (subprocess.TimeoutExpired, OSError) as exc:
            print(f"UNRUNNABLE {cli}: {type(exc).__name__}", file=sys.stderr)
            return 2
        if rc1 != PINNED[cli]:
            fails.append(f"{cli}: rc {rc1} != pinned {PINNED[cli]}")
        if (o1, e1) != (o2, e2):
            fails.append(f"{cli}: --demo not byte-deterministic")
        blob = o1 + e1
        for pat in LEAKS:
            if pat.search(blob):
                fails.append(f"{cli}: demo output matches leak pattern {pat.pattern!r}")
        if cli in JSON_FLAG:
            rc, out, _ = run(cli, (JSON_FLAG[cli],))
            try:
                json.loads(out)
            except ValueError:
                fails.append(f"{cli}: --demo {JSON_FLAG[cli]} not strict JSON")
    for f in fails:
        print("FAIL " + f)
    print(f"DEMO-FIXTURE {'CLEAN' if not fails else f'{len(fails)} FINDING(S)'} "
          f"({len(PINNED)} CLIs)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
