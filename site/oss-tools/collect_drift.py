#!/usr/bin/env python3
"""collect-drift — stamped collect-count footnotes are claims, not facts.

Runs a collect command exactly once, parses the trailing
'N tests collected' line, and compares every
'N in tests/ + M in <suite>' footnote in the given docs.

Usage: python3 collect_drift.py --collect-cmd "<pytest --collect-only -q>"
       --docs <file>... [--json]
Exit 0 = all stamped == live, 1 = any drift, 2 = collect unparseable.
MIT, stdlib only.
"""
import argparse, json, re, subprocess, sys
from pathlib import Path

FOOTNOTE = re.compile(r"(\d[\d,]*)\s+in\s+tests/\s*\+\s*(\d[\d,]*)\s+in\s+(\S+)")
COLLECTED = re.compile(r"(\d[\d,]*)\s+tests?\s+collected")


def parse_count(s):
    return int(s.replace(",", ""))


def run_collect(cmd, timeout=180):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    m = COLLECTED.search(r.stdout + r.stderr)
    return parse_count(m.group(1)) if m else None


def check_docs(docs, live):
    out = []
    for doc in docs:
        t = Path(doc).read_text(errors="ignore")
        for m in FOOTNOTE.finditer(t):
            stamped, suite_n, suite = parse_count(m.group(1)), parse_count(m.group(2)), m.group(3)
            out.append({"file": doc, "stamped": stamped, "suite_stamped": suite_n,
                        "suite": suite, "live": live, "drift": stamped != live})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--collect-cmd", required=True)
    ap.add_argument("--docs", nargs="+", required=True)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    live = run_collect(args.collect_cmd)
    if live is None:
        print("collect output unparseable: no 'N tests collected' line", file=sys.stderr)
        return 2
    rows = check_docs(args.docs, live)
    if args.json:
        print(json.dumps({"live": live, "rows": rows}, indent=2))
    else:
        for r in rows:
            print(f"{r['file']}: stamped {r['stamped']:,} vs live {live:,} "
                  f"({'DRIFT' if r['drift'] else 'OK'}) + {r['suite_stamped']:,} in {r['suite']}")
    return 1 if any(r["drift"] for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
