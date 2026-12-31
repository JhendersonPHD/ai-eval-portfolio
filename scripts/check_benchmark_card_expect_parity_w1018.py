#!/usr/bin/env python3
"""Benchmark-card Expect parity check (Wave 1018).

Distinct from W1010 (live collect counts + SUMMARY vs JSON) and
check_benchmark_card.py (substring Expect presence + ordering):
exact-equality parity — the 3 <code> strings in the HTML "Expect:"
paragraph must equal JSON expect[0..2] verbatim, the <pre> command
block must equal JSON commands verbatim, and the live
run_all_benchmarks.py --summary SUMMARY line must equal expect[0].
Stdlib only. Exit 0 = aligned, 1 = drift.
"""
import argparse, json, re, subprocess, sys
from pathlib import Path


def _expect_codes(html: str) -> list[str]:
    m = re.search(r"Expect:.*?</p>", html, re.S)
    return re.findall(r"<code>(.*?)</code>", m.group(0), re.S) if m else []


def _command_block(html: str) -> list[str]:
    m = re.search(r"<pre><code>(.*?)</code></pre>", html, re.S)
    if not m:
        return []
    return [ln.replace("&amp;", "&").strip() for ln in m.group(1).strip().splitlines()]


def check(root: Path, live: bool = True) -> list[str]:
    issues = []
    html = (root / "site/recruiter-benchmark-card.html").read_text()
    data = json.loads((root / "site/recruiter-benchmark-card.json").read_text())
    expect = data.get("expect", [])
    if len(expect) != 3:
        issues.append(f"JSON expect has {len(expect)} entries, expected 3")
    codes = _expect_codes(html)
    if codes != expect:
        issues.append(f"HTML Expect codes {codes!r} != JSON expect {expect!r}")
    cmds = _command_block(html)
    if cmds != data.get("commands", []):
        issues.append(f"HTML command block {cmds!r} != JSON commands {data.get('commands')!r}")
    if live and expect:
        out = subprocess.run([sys.executable, "run_all_benchmarks.py", "--summary"],
                             cwd=root, capture_output=True, text=True, timeout=180).stdout
        m = re.search(r"SUMMARY:.*", out)
        if not m or m.group(0).strip() != expect[0]:
            issues.append(f"live SUMMARY {m.group(0).strip() if m else '?'} != JSON expect[0] {expect[0]}")
    return issues


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--no-live", action="store_true", help="skip run_all_benchmarks.py")
    args = ap.parse_args(argv)
    issues = check(Path(args.root), live=not args.no_live)
    for issue in issues:
        print("DRIFT", issue)
    print("OK benchmark-card expect parity" if not issues else f"{len(issues)} drift(s)")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
