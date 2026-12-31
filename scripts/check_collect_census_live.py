#!/usr/bin/env python3
"""Live collect-census gate (W562). Stdlib only.

The audit-90s footnotes stamp a live pytest collect census
("N in tests/ + M in matcher-bench/tests, measured DATE"). Waves 308/309/
413/618 re-stamped it by hand; between stamps it silently rots (2026-12-30:
pages said 5,803 while the tree collected 5,850, and the card JSON said
5,801 — three different numbers in one afternoon). This gate measures the
census LIVE and fails when any of the 5 card pages (or the JSON) is stale.

Staleness rule: stamped < live - GRACE is stale-low; stamped > live is
stale-high (inflated, never honest); GRACE absorbs tests added by other
waves between stamp and check so CI doesn't red on every sibling commit.
GRACE default 120 (~2 sibling waves/day on 2026-12-30: +49 in ~6h).

CLI: python3 scripts/check_collect_census_live.py [--root R] [--json]
     --live to also run pytest --collect-only (rc 0 = all fresh)
Exit 0 = fresh, 1 = drift, 2 = measurement failed.
"""
import argparse, json, re, subprocess, sys
from pathlib import Path

PAGES = ["site/recruiter-benchmark-card.html", "site/index.html",
         "site/proof-matrix.html", "site/recruiter-pack.html",
         "site/eval-reproduction-guide.html"]
JSON_PAGE = "site/recruiter-benchmark-card.json"
CENSUS_RE = re.compile(r"([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests")
COLLECTED_RE = re.compile(r"(\d+) tests? collected")
GRACE = 120


def parse_stamps(text):
    """All (tests, matcher) censuses stamped in a page; comma-tolerant."""
    return {(int(a.replace(",", "")), int(b)) for a, b in CENSUS_RE.findall(text)}


def live_census(root, runner=None):
    """(tests, matcher) collected right now. runner(cmd, cwd) -> CompletedProcess."""
    run = runner or (lambda cmd, cwd: subprocess.run(
        cmd, cwd=cwd, capture_output=True, text=True, timeout=240))
    out = {}
    for key, target in (("tests", "tests"), ("matcher", "matcher-bench/tests")):
        r = run([sys.executable, "-m", "pytest", "-q", "--collect-only", target], root)
        m = COLLECTED_RE.search(r.stdout)
        if r.returncode not in (0, 5) or not m:  # rc 5 = no tests collected
            raise RuntimeError(f"collect {target} failed rc={r.returncode}")
        out[key] = int(m.group(1))
    return out["tests"], out["matcher"]


def json_stamps(text):
    """(stamps, issues) for the card JSON footnote block."""
    try:
        data = json.loads(text)
    except ValueError:
        return set(), ["card JSON unparseable"]
    fn = data.get("footnote") or {}
    t, m = fn.get("tests_collected"), fn.get("matcher_bench_collected")
    if not isinstance(t, int) or not isinstance(m, int):
        return set(), ["card JSON footnote census keys missing"]
    return {(t, m)}, []


def audit(root, live=None, grace=GRACE):
    """Return (issues, keys). live=(tests,matcher) or None to skip freshness."""
    issues, seen = [], {}
    for rel in PAGES + [JSON_PAGE]:
        path = Path(root) / rel
        if not path.is_file():
            issues.append(f"{rel}: MISSING"); continue
        text = path.read_text(encoding="utf-8")
        if rel == JSON_PAGE:
            stamps, errs = json_stamps(text)
            issues.extend(f"{rel}: {e}" for e in errs)
            if not stamps: continue
        else:
            stamps = parse_stamps(text)
            if not stamps:
                issues.append(f"{rel}: no collect census stamped"); continue
        for t, m in stamps:
            seen.setdefault((t, m), []).append(rel)
        if live and all(t + grace < live[0] or t > live[0] or m > live[1]
                        for t, m in stamps):
            issues.append(f"{rel}: stamped {sorted(stamps)} not fresh vs live "
                          f"{live[0]}+{live[1]} (grace {grace}) — restamp pages + "
                          f"python3 scripts/build_recruiter_benchmark_card_json.py")
    if len(seen) > 1:
        issues.append(f"sources disagree on census: { {str(k): v for k, v in seen.items()} }")
    return issues, seen


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--live", action="store_true", help="measure pytest collect now")
    ap.add_argument("--grace", type=int, default=GRACE)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    live = None
    if args.live:
        try:
            live = live_census(args.root)
        except (RuntimeError, subprocess.TimeoutExpired) as exc:
            print(f"MEASURE_FAIL {exc}"); return 2
    issues, seen = audit(args.root, live, args.grace)
    if args.json:
        print(json.dumps({"live": live, "stamped": {f"{t}+{m}": r for (t, m), r in seen.items()},
                          "issues": issues}, indent=1))
    else:
        for i in issues: print("STALE", i)
        print(f"{'STALE' if issues else 'CENSUS_FRESH'} "
              f"{len(seen)} census value(s)" + (f" live={live[0]}+{live[1]}" if live else ""))
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
