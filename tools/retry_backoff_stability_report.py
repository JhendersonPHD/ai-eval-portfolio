#!/usr/bin/env python3
"""Agent retry-backoff stability report (JSONL -> Markdown). Wave 266, wt4_cua_grounding_v2.

Pure-stdlib CLI. Reads JSONL where each line is one synthetic
tool-retry attempt inside a burst:
``{"burst": ..., "run": ..., "tool": ..., "attempt": ..., "delay_ms": ...,
"outcome": ...}`` (attempt >= 1 int, delay_ms >= 0 int, outcome in
{fail, success, exhausted}). Groups records into bursts keyed by
(run, burst), sorts each burst by attempt, and enforces two sequence
laws: attempts must be exactly 1..n (bad_attempt), and every record
but the last must be ``fail`` with the last ``success`` or
``exhausted`` (bad_terminal). All records of one burst must name the
same tool (bad_tool).

Backoff-cap law (AWS full jitter, ``sleep = random(0, min(cap, base *
2^attempt))``): an attempt is *capped* when ``delay_ms >= --cap-ms``
(default 30000) and *overshoots* when ``delay_ms > cap``. Cap
saturation = capped attempts / total attempts (exact Fraction).

Storm law: a burst is a *storm* when its attempt count >=
``--storm-attempts`` (default 5, inclusive). Storm rate = storm
bursts / bursts (exact Fraction).

Gate: ``--max-storm-rate`` (default 0.25) — storm rate above it is a
strict breach (inclusive pass at equality).

Findings (advisory): ``single_burst`` (1 burst), ``all_storms``
(every burst a storm, n > 1), ``overshoot`` (a delay exceeded the
cap), ``cap_never_binds`` (no delay reached the cap), ``flat_delays``
(every delay equal — no backoff growth, n > 1), ``all_exhausted`` (no
burst ended in success).

rc: 0 PASS / 1 advisory (findings only) / 2 structural (bad_* codes) /
3 gate breach / 4 breach + ``--fail-on-verdict``.

Report line:
``rbs: rc=N verdict=PASS|FAIL bursts=N storms=M storm_rate=X
cap_sat=Y mean_attempts=Z`` (+ `` findings=...``).

Determinism: utf-8-sig BOM, no timestamps, record-order invariant
(bursts sorted by (run, burst), attempts sorted within a burst, tools
sorted); the ``md_sha256`` stat pins the report with the placeholder
blanked.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from fractions import Fraction
from pathlib import Path

PREFIX = "rbs"
MAX_RECORDS = 400
OUTCOMES = ("fail", "success", "exhausted")

FINDING_TEXT = {
    "all_exhausted": "no burst ended in success",
    "all_storms": "every burst is a retry storm",
    "cap_never_binds": "no delay reached --cap-ms (cap never binds)",
    "flat_delays": "every delay equal - no backoff growth",
    "overshoot": "a delay exceeded --cap-ms (full-jitter cap breach)",
    "single_burst": "single burst - rates are degenerate",
}


class Structural(Exception):
    """A bad_* structural defect; rc 2."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(code)
        self.code = code
        self.detail = detail


def _dec(x: Fraction, places: int = 4) -> str:
    """HALF-UP fixed-point display of a non-negative Fraction."""
    scaled = x * (10 ** places) + Fraction(1, 2)
    whole = scaled.numerator // scaled.denominator
    s = str(whole).rjust(places + 1, "0")
    return f"{s[:-places]}.{s[-places:]}"


def _is_int(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _req_str(rec: dict, key: str, lineno: int, code: str) -> str:
    val = rec.get(key)
    if not isinstance(val, str) or not val.strip():
        raise Structural(code, f"line {lineno}")
    return val.strip()


def load_records(path: Path) -> list[dict]:
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except OSError:
        raise Structural("bad_name", str(path))
    recs: list[dict] = []
    for lineno, line in enumerate(raw.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            raise Structural("bad_json", f"line {lineno}")
        if not isinstance(rec, dict):
            raise Structural("bad_record", f"line {lineno}")
        burst = _req_str(rec, "burst", lineno, "bad_burst")
        run = _req_str(rec, "run", lineno, "bad_run")
        tname = _req_str(rec, "tool", lineno, "bad_tool")
        attempt = rec.get("attempt")
        if not _is_int(attempt) or attempt < 1:
            raise Structural("bad_attempt", f"line {lineno}")
        delay = rec.get("delay_ms")
        if not _is_int(delay) or delay < 0:
            raise Structural("bad_delay", f"line {lineno}")
        outcome = rec.get("outcome")
        if outcome not in OUTCOMES:
            raise Structural("bad_outcome", f"line {lineno}")
        recs.append(
            {
                "burst": burst,
                "run": run,
                "tool": tname,
                "attempt": attempt,
                "delay_ms": delay,
                "outcome": outcome,
            }
        )
    if not recs:
        raise Structural("bad_rows")
    if len(recs) > MAX_RECORDS:
        raise Structural("bad_max_records", str(len(recs)))
    return recs


def group_bursts(recs: list[dict]) -> list[dict]:
    """Group by (run, burst); enforce contiguity + terminal-outcome laws."""
    groups: dict[tuple[str, str], list[dict]] = {}
    for rec in recs:
        groups.setdefault((rec["run"], rec["burst"]), []).append(rec)
    bursts: list[dict] = []
    for key in sorted(groups):
        rows = sorted(groups[key], key=lambda r: r["attempt"])
        n = len(rows)
        if [r["attempt"] for r in rows] != list(range(1, n + 1)):
            raise Structural("bad_attempt", f"{key[0]}/{key[1]} not 1..{n}")
        if len({r["tool"] for r in rows}) > 1:
            raise Structural("bad_tool", f"{key[0]}/{key[1]} mixed tools")
        for row in rows[:-1]:
            if row["outcome"] != "fail":
                raise Structural("bad_terminal", f"{key[0]}/{key[1]} mid {row['outcome']}")
        last = rows[-1]["outcome"]
        if last not in ("success", "exhausted"):
            raise Structural("bad_terminal", f"{key[0]}/{key[1]} last {last}")
        bursts.append(
            {
                "run": key[0],
                "burst": key[1],
                "tool": rows[0]["tool"],
                "attempts": n,
                "outcome": last,
                "delays": [r["delay_ms"] for r in rows],
            }
        )
    return bursts


def analyze(bursts: list[dict], cap: int, storm_attempts: int) -> dict:
    per: list[dict] = []
    for b in bursts:
        per.append(
            {
                "run": b["run"],
                "burst": b["burst"],
                "tool": b["tool"],
                "attempts": b["attempts"],
                "outcome": b["outcome"],
                "total_delay_ms": sum(b["delays"]),
                "capped": sum(1 for d in b["delays"] if d >= cap),
                "overshoot": sum(1 for d in b["delays"] if d > cap),
                "delay_on_capped_ms": sum(d for d in b["delays"] if d >= cap),
                "storm": b["attempts"] >= storm_attempts,
                "delays": b["delays"],
            }
        )
    n = len(per)
    storms = [b for b in per if b["storm"]]
    total_attempts = sum(b["attempts"] for b in per)
    capped_attempts = sum(b["capped"] for b in per)
    succ = [b for b in per if b["outcome"] == "success"]
    mean_attempts = (
        Fraction(sum(b["attempts"] for b in succ), len(succ)) if succ else None
    )
    findings: set[str] = set()
    if n == 1:
        findings.add("single_burst")
    if n > 1 and len(storms) == n:
        findings.add("all_storms")
    if any(b["overshoot"] for b in per):
        findings.add("overshoot")
    if capped_attempts == 0:
        findings.add("cap_never_binds")
    all_delays = [d for b in per for d in b["delays"]]
    if n > 1 and len(set(all_delays)) == 1:
        findings.add("flat_delays")
    if not succ:
        findings.add("all_exhausted")
    return {
        "per": per,
        "n": n,
        "storms": len(storms),
        "storm_rate": Fraction(len(storms), n),
        "total_attempts": total_attempts,
        "capped_attempts": capped_attempts,
        "cap_sat": Fraction(capped_attempts, total_attempts),
        "delay_on_capped_ms": sum(b["delay_on_capped_ms"] for b in per),
        "mean_attempts": mean_attempts,
        "exhausted": n - len(succ),
        "findings": sorted(findings),
    }


def tool_rows(per: list[dict]) -> list[dict]:
    acc: dict[str, dict] = {}
    for b in per:
        row = acc.setdefault(b["tool"], {"bursts": 0, "storms": 0, "attempts": 0})
        row["bursts"] += 1
        row["attempts"] += b["attempts"]
        row["storms"] += 1 if b["storm"] else 0
    return [
        {
            "tool": tname,
            "bursts": row["bursts"],
            "storms": row["storms"],
            "storm_rate": Fraction(row["storms"], row["bursts"]),
            "mean_attempts": Fraction(row["attempts"], row["bursts"]),
        }
        for tname, row in sorted(acc.items())
    ]


def render_md(
    a: dict,
    tools: list[dict],
    gate_passed: bool,
    cap: int,
    storm_attempts: int,
    max_storm_rate: Fraction,
    title: str,
) -> str:
    verdict = "PASS" if gate_passed else "FAIL"
    mean_disp = _dec(a["mean_attempts"]) if a["mean_attempts"] is not None else "none"
    parts = [
        "\ufeff# " + title,
        "",
        f"**VERDICT:** {verdict} - {a['storms']} of {a['n']} bursts are retry "
        f"storms (storm = >= {storm_attempts} attempts, inclusive; gate "
        f"--max-storm-rate {_dec(max_storm_rate)}, inclusive).",
        "",
        "## Summary",
        "",
        "| metric | value |",
        "|---|---|",
        f"| bursts | {a['n']} |",
        f"| storm bursts | {a['storms']} |",
        f"| storm rate | {_dec(a['storm_rate'])} |",
        f"| total attempts | {a['total_attempts']} |",
        f"| cap saturation (delay >= {cap} ms) | {_dec(a['cap_sat'])} |",
        f"| delay on capped attempts (ms) | {a['delay_on_capped_ms']} |",
        f"| mean attempts to success | {mean_disp} |",
        f"| exhausted bursts | {a['exhausted']} |",
        "",
        "## Bursts",
        "",
        "| run | burst | tool | attempts | outcome | delay_ms | capped | storm |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for b in a["per"]:
        parts.append(
            f"| {b['run']} | {b['burst']} | {b['tool']} | {b['attempts']} | "
            f"{b['outcome']} | {b['total_delay_ms']} | {b['capped']} | "
            f"{'yes' if b['storm'] else 'no'} |"
        )
    parts += [
        "",
        "## Tools",
        "",
        "| tool | bursts | storms | storm rate | mean attempts |",
        "|---|---|---|---|---|",
    ]
    for t in tools:
        parts.append(
            f"| {t['tool']} | {t['bursts']} | {t['storms']} | "
            f"{_dec(t['storm_rate'])} | {_dec(t['mean_attempts'])} |"
        )
    parts += ["", "## Findings", ""]
    if a["findings"]:
        parts += [f"- `{f}` - {FINDING_TEXT[f]}" for f in a["findings"]]
    else:
        parts.append("- _none_")
    parts += [
        "",
        f"n_bursts: {a['n']} | cap_ms: {cap} | storm_attempts: {storm_attempts} | "
        f"max_storm_rate: {_dec(max_storm_rate)} | gate: {verdict} | "
        f"findings: {','.join(a['findings']) or 'none'} | md_sha256: {{SHA}}",
        "",
    ]
    text = "\n".join(parts)
    sha = hashlib.sha256(text.replace("{SHA}", "").encode("utf-8")).hexdigest()
    return text.replace("{SHA}", sha)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Agent retry-backoff stability report (JSONL -> Markdown)."
    )
    ap.add_argument("--jsonl", required=True, help="input JSONL of retry attempts")
    ap.add_argument("--out", help="write the Markdown report here (default: stdout)")
    ap.add_argument(
        "--cap-ms",
        default="30000",
        help="backoff cap in ms; delay >= cap counts as capped (default 30000)",
    )
    ap.add_argument(
        "--storm-attempts",
        default="5",
        help="bursts with >= this many attempts are storms (default 5)",
    )
    ap.add_argument(
        "--max-storm-rate",
        default="0.25",
        help="gate: storm rate above this fails (default 0.25)",
    )
    ap.add_argument("--title", default="Agent retry-backoff stability report")
    ap.add_argument("--fail-on-verdict", action="store_true", help="rc 4 on gate breach")
    args = ap.parse_args(argv)

    try:
        if not args.title.strip():
            raise Structural("bad_title")
        try:
            cap = int(args.cap_ms.strip())
        except ValueError:
            raise Structural("bad_cap", args.cap_ms)
        if cap < 1:
            raise Structural("bad_cap", args.cap_ms)
        try:
            storm_attempts = int(args.storm_attempts.strip())
        except ValueError:
            raise Structural("bad_storm", args.storm_attempts)
        if storm_attempts < 2:
            raise Structural("bad_storm", args.storm_attempts)
        try:
            max_rate = Fraction(args.max_storm_rate.strip())
        except (ValueError, ZeroDivisionError):
            raise Structural("bad_storm_rate", args.max_storm_rate)
        if max_rate < 0:
            raise Structural("bad_storm_rate", args.max_storm_rate)
        recs = load_records(Path(args.jsonl))
        bursts = group_bursts(recs)
        a = analyze(bursts, cap, storm_attempts)
        tools = tool_rows(a["per"])
        gate_passed = a["storm_rate"] <= max_rate
        md = render_md(
            a, tools, gate_passed, cap, storm_attempts, max_rate, args.title.strip()
        )
    except Structural as exc:
        detail = f" {exc.detail}" if exc.detail else ""
        print(f"{PREFIX}: rc=2 {exc.code}{detail}")
        return 2

    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
    else:
        sys.stdout.write(md)

    if not gate_passed:
        rc = 4 if args.fail_on_verdict else 3
    elif a["findings"]:
        rc = 1
    else:
        rc = 0
    mean_disp = _dec(a["mean_attempts"]) if a["mean_attempts"] is not None else "none"
    line = (
        f"{PREFIX}: rc={rc} verdict={'PASS' if gate_passed else 'FAIL'} "
        f"bursts={a['n']} storms={a['storms']} storm_rate={_dec(a['storm_rate'])} "
        f"cap_sat={_dec(a['cap_sat'])} mean_attempts={mean_disp}"
    )
    if a["findings"]:
        line += f" findings={','.join(a['findings'])}"
    print(line)
    return rc


if __name__ == "__main__":
    sys.exit(main())
