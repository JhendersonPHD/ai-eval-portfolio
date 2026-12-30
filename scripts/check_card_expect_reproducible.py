#!/usr/bin/env python3
"""Card Expect claims vs the real output of the command they document (W415).

check_benchmark_card.py proves the five audit-90s cards agree with EACH OTHER.
check_benchmark_expect_live.py proves one claim (the SUMMARY line) against one
command. Neither asks the general question a recruiter asks: *if I paste this
command, do I get the number the card printed next to it?*

This gate runs the card's own commands and compares the card's Expect claims
against what actually came back:

  cmd 1  python3 run_all_benchmarks.py --summary
         claim: the literal SUMMARY line
  cmd 2  pytest -q && pytest -q matcher-bench/tests
         claim: "<N> passed" — a NUMBER, so it is compared as a number
  cmd 3  python3 ../build/preflight_publish_audit.py --dry-run
         claim: "exit 1" — compared against the real exit status

cmd 2 is the full suite (minutes), so it is opt-in via --with-pytest; without
that flag claim 2 is reported NOT-RUN, and the run ends with an UNCHECKED
tally. --strict turns that tally into a failure, so a CI job can demand that a
green means every claim on the card was actually reproduced.

Stdlib only. Exit 0 = every checked claim reproduced, 1 = at least one claim is
contradicted by the command it documents (or, under --strict, unchecked), 2 = a
command failed to run.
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

# The card pins exactly these three commands (check_benchmark_card.py
# EXPECTED_COMMANDS); this gate is about their OUTPUT, not their spelling.
CMD_SUMMARY = ["python3", "run_all_benchmarks.py", "--summary"]
CMD_PYTEST = [["python3", "-m", "pytest", "-q"],
              ["python3", "-m", "pytest", "-q", "matcher-bench/tests"]]
CMD_PREFLIGHT = ["python3", "../build/preflight_publish_audit.py", "--dry-run"]

SUMMARY_RE = re.compile(r"SUMMARY: [^<\n]+")
PASSED_RE = re.compile(r"(\d+) passed")
# Anchored to PREFLIGHT so an unrelated "exit 0" elsewhere on the page cannot
# be mistaken for the third command's claim.
PREFLIGHT_EXIT_RE = re.compile(r"PREFLIGHT AUDIT:[^<]*?exit (\d+)")


CODE_RE = re.compile(r"<code[^>]*>(.*?)</code>", re.S)
OUT_RE = re.compile(r'class="audit90-out"[^>]*>([^<]*)', re.S)


def claim_cells(page_html):
    """Page fragments a card claim can live in: every <code> element plus every
    audit90-out div. recruiter-pack.html writes its Expect claims as bare
    audit90-out text (no <code>); the other four code them. index.html's
    unrelated "launch_ready 23 passed / 0 failed" prose is neither, so it is
    excluded and cannot masquerade as a claim.

    Cells are scanned one at a time, never joined: SUMMARY_RE runs to the next
    tag or newline, so a joined blob would let one claim swallow its
    neighbours and report a conflict that does not exist."""
    return [html.unescape(c) for c in
            CODE_RE.findall(page_html) + OUT_RE.findall(page_html)]


def claims(page_html):
    """The checkable claims on one page, as (label, kind, value) triples.

    The bare <code>SUMMARY:</code> label on the standalone card matches
    SUMMARY_RE but asserts nothing, so a match is kept only if it contains a
    digit. A claim stated twice with different values is reported as a
    conflict rather than silently resolved to whichever cell matched first.
    """
    summary, passed, exits = set(), set(), set()
    for cell in claim_cells(page_html):
        summary.update(m.group(0).strip() for m in SUMMARY_RE.finditer(cell)
                       if any(ch.isdigit() for ch in m.group(0)))
        passed.update(PASSED_RE.findall(cell))
        exits.update(PREFLIGHT_EXIT_RE.findall(cell))

    def one(values):
        if not values:
            return None
        if len(values) > 1:
            return "CONFLICT:" + ",".join(sorted(values, key=repr))
        return next(iter(values))

    return [("summary", "literal", one(summary)),
            ("passed", "number", one(passed)),
            ("preflight-exit", "exit", one(exits))]


def run(cmd, timeout):
    """(stdout, returncode). A command that cannot run is an error, not a drift."""
    try:
        r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return "", None
    except OSError as exc:
        return f"__unrunnable__: {exc}", None
    return r.stdout + r.stderr, r.returncode


def check(root=ROOT, with_pytest=False, timeout=600, strict=False):
    """Every claim checked -> one line. Returns (lines, status).

    strict=True turns an unverified claim (NOT-RUN) into a failure: exit 0
    then means "every claim on the card was reproduced", not "the two claims
    I felt like running happened to match". Without it, NOT-RUN is reported
    but stays green, which is only honest if the reader sees the tally line.
    """
    lines, status, unchecked = [], 0, []
    found = {name: claims((Path(root) / name).read_text(encoding="utf-8"))
             for name in PAGES if (Path(root) / name).is_file()}
    if not found:
        return ["no card pages found"], 2
    # Every page must make the SAME claims, or "reproducible" is meaningless.
    distinct = {tuple(c) for c in found.values()}
    if len(distinct) > 1:
        # repr() not sorted(): a missing claim is None, and None < str raises.
        lines.append("DRIFT cards disagree on their own claims: "
                     + " | ".join(repr(c) for c in sorted(distinct, key=repr)))
        status = 1
    want = {label: value for label, _kind, value in next(iter(found.values()))}

    out, rc = run(CMD_SUMMARY, timeout)
    if rc is None:
        return lines + ["ERROR run_all_benchmarks.py --summary did not run"], 2
    live = SUMMARY_RE.search(out)
    live = live.group(0).strip() if live else None
    if want["summary"] is None:
        lines.append("DRIFT card states no SUMMARY claim")
        status = 1
    elif live != want["summary"]:
        lines.append(f"UNREPRODUCIBLE summary: card says {want['summary']!r}, "
                     f"command printed {live!r}")
        status = 1
    else:
        lines.append(f"OK         summary: {live!r}")

    out, rc = run(CMD_PREFLIGHT, timeout)
    if rc is None:
        return lines + ["ERROR preflight_publish_audit.py did not run"], 2
    if want["preflight-exit"] is None:
        lines.append("DRIFT card states no exit-code claim")
        status = 1
    elif str(rc) != want["preflight-exit"]:
        lines.append(f"UNREPRODUCIBLE preflight-exit: card says exit "
                     f"{want['preflight-exit']}, command exited {rc}")
        status = 1
    else:
        lines.append(f"OK         preflight-exit: {rc}")

    if not with_pytest:
        if want["passed"] is None:
            lines.append("DRIFT card states no passed-count claim")
            status = 1
        else:
            lines.append(f"NOT-RUN    passed: card says {want['passed']} — "
                         "re-run with --with-pytest to check it")
            unchecked.append("passed")
    else:
        # The card's cmd 2 is `pytest -q && pytest -q matcher-bench/tests`, and
        # its claim is the TOTAL across both halves. Each -q run prints its own
        # "<N> passed" line, so sum them; taking the last would compare the card
        # total against matcher-bench alone and cry wolf.
        total, seen_any = 0, False
        for cmd in CMD_PYTEST:
            out, rc = run(cmd, timeout)
            if rc is None:
                return lines + [f"ERROR {' '.join(cmd)} did not finish"], 2
            seen = PASSED_RE.findall(out)
            if seen:
                total += int(seen[-1])
                seen_any = True
        live_n = str(total) if seen_any else None
        if want["passed"] is None:
            lines.append("DRIFT card states no passed-count claim")
            status = 1
        elif live_n != want["passed"]:
            lines.append(f"UNREPRODUCIBLE passed: card says {want['passed']}, "
                         f"command printed {live_n}")
            status = 1
        else:
            lines.append(f"OK         passed: {live_n}")

    # Tally LAST: a bare exit 0 must not read as "the card is verified".
    if unchecked:
        lines.append(f"UNCHECKED  {len(unchecked)} claim(s) not verified "
                     f"({', '.join(unchecked)}); --strict fails on these")
        if strict:
            status = 1
    else:
        lines.append("VERIFIED   every card claim reproduced")
    return lines, status


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--with-pytest", action="store_true",
                    help="also run the full suite to check the '<N> passed' "
                         "claim (minutes); without it that claim is NOT-RUN")
    ap.add_argument("--strict", action="store_true",
                    help="exit 1 if any card claim went unchecked, so a CI job "
                         "can demand that every claim was actually reproduced")
    ap.add_argument("--timeout", type=int, default=600)
    args = ap.parse_args(argv)
    lines, status = check(args.root, args.with_pytest, args.timeout, args.strict)
    for line in lines:
        print(line)
    return status


if __name__ == "__main__":
    sys.exit(main())
