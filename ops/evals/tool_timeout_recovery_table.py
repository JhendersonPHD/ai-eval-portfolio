#!/usr/bin/env python3
"""Synthetic tool-timeout recovery table CLI (CSV->MD) - wave 231.

Aggregates raw per-case retry/backoff rows (tool_category, case_id,
timeout_policy, retry_budget, attempts_used, recovered) into a Markdown
recovery table by tool category with per-category recovery rate and mean
attempts, unrecovered-case findings with headroom, a policy census, and a
verdict law.

Laws:
  - TIMEOUT POLICY taxonomy is closed: fixed, linear, exponential,
    exponential_jitter, decorrelated (naive-retry-without-backoff and
    exponential+jitter grounded in the retry-pattern literature; tenacity-
    style library conventions).
  - CATEGORY ORDER = canonical CATEGORIES declaration order (absent
    categories omitted; CSV row order irrelevant). Cases within a category
    and findings are sorted by case_id.
  - ATTEMPTS BOUND: 1 <= attempts_used <= retry_budget + 1 (first attempt
    plus budget retries), else bad_attempts_line_N.
  - recovery_rate = round(recovered/cases, 3); mean_attempts =
    round(sum(attempts_used)/cases, 3); headroom = retry_budget + 1 -
    attempts_used.
  - VERDICT PASS iff unrecovered == 0. rc 0 PASS / 3 FAIL /
    4 --fail-on-verdict FAIL / 2 parse-or-io error.
  - MIRROR: footer schema stamp equals envelope schema; markdown_sha256
    pins determinism (no timestamps in output).

Prefix: ttrec:. Schema: l3-portfolio/tool-timeout-recovery-table/v1.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys

PREFIX = "ttrec"
SCHEMA = "l3-portfolio/tool-timeout-recovery-table/v1"
HEADER = ("tool_category", "case_id", "timeout_policy",
          "retry_budget", "attempts_used", "recovered")

CATEGORIES = ("browser", "shell", "file_io", "network", "vision")
POLICIES = ("fixed", "linear", "exponential", "exponential_jitter",
            "decorrelated")
YES_NO = ("yes", "no")
DEFAULT_TITLE = "Synthetic tool-timeout recovery table"


class TtrecError(Exception):
    """Parse/aggregation error carrying a stable machine code."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _parse(text):
    rows = list(csv.reader(io.StringIO(text)))
    if not rows or not rows[0]:
        raise TtrecError("empty")
    if tuple(rows[0]) != HEADER:
        raise TtrecError("bad_header")
    out = []
    seen = set()
    for i, row in enumerate(rows[1:], start=2):
        if not row:
            continue
        if len(row) != len(HEADER):
            raise TtrecError("bad_field_count_line_%d" % i)
        cat, cid, pol, budget_s, att_s, rec = (c.strip() for c in row)
        if cid in seen:
            raise TtrecError("dup_row_line_%d" % i)
        seen.add(cid)
        if cat not in CATEGORIES:
            raise TtrecError("bad_category_line_%d" % i)
        if pol not in POLICIES:
            raise TtrecError("bad_policy_line_%d" % i)
        if rec not in YES_NO:
            raise TtrecError("bad_recovered_line_%d" % i)
        try:
            budget = int(budget_s)
            att = int(att_s)
        except ValueError:
            raise TtrecError("bad_attempts_line_%d" % i) from None
        if budget < 0:
            raise TtrecError("bad_attempts_line_%d" % i)
        if att < 1 or att > budget + 1:
            raise TtrecError("bad_attempts_line_%d" % i)
        out.append({"tool_category": cat, "case_id": cid,
                    "timeout_policy": pol, "retry_budget": budget,
                    "attempts_used": att, "recovered": rec})
    if not out:
        raise TtrecError("empty")
    return out


def _summarize(rows):
    cases = sorted(rows, key=lambda r: r["case_id"])
    cats = []
    for cat in CATEGORIES:
        group = [r for r in cases if r["tool_category"] == cat]
        if not group:
            continue
        n = len(group)
        recovered = sum(1 for r in group if r["recovered"] == "yes")
        cats.append({
            "tool_category": cat,
            "cases": n,
            "recovered": recovered,
            "recovery_rate": round(recovered / n, 3),
            "mean_attempts": round(sum(r["attempts_used"] for r in group) / n, 3),
            "policies": sorted({r["timeout_policy"] for r in group}),
            "case_ids": [r["case_id"] for r in group],
        })
    findings = [{
        "case_id": r["case_id"],
        "tool_category": r["tool_category"],
        "timeout_policy": r["timeout_policy"],
        "attempts_used": r["attempts_used"],
        "retry_budget": r["retry_budget"],
        "headroom": r["retry_budget"] + 1 - r["attempts_used"],
    } for r in cases if r["recovered"] == "no"]
    policy_census = {p: sum(1 for r in cases if r["timeout_policy"] == p)
                     for p in POLICIES}
    policy_census = {p: n for p, n in policy_census.items() if n}
    census = {
        "cases": len(cases),
        "categories": len(cats),
        "recovered": sum(1 for r in cases if r["recovered"] == "yes"),
        "unrecovered": len(findings),
        "policies": len(policy_census),
    }
    return cats, findings, policy_census, census


def _md(title, cats, findings, policy_census, census):
    verdict = "PASS" if census["unrecovered"] == 0 else "FAIL"
    lines = ["# %s" % title, ""]
    lines.append(
        "census: cases %d · categories %d · recovered %d · unrecovered %d ·"
        " policies %d · verdict **%s**"
        % (census["cases"], census["categories"], census["recovered"],
           census["unrecovered"], census["policies"], verdict))
    lines.append("")
    lines.append("## Recovery by tool category")
    lines.append("")
    lines.append("| tool_category | cases | recovered | recovery_rate"
                 " | mean_attempts | policies | case_ids |")
    lines.append("|---|---|---|---|---|---|---|")
    for c in cats:
        lines.append("| %s | %d | %d | %.3f | %.3f | %s | %s |"
                     % (c["tool_category"], c["cases"], c["recovered"],
                        c["recovery_rate"], c["mean_attempts"],
                        ", ".join(c["policies"]), ", ".join(c["case_ids"])))
    lines.append("")
    lines.append("## Unrecovered cases")
    lines.append("")
    if findings:
        lines.append("| case_id | tool_category | timeout_policy | attempts_used"
                     " | retry_budget | headroom |")
        lines.append("|---|---|---|---|---|---|")
        for f in findings:
            lines.append("| %s | %s | %s | %d | %d | %d |"
                         % (f["case_id"], f["tool_category"],
                            f["timeout_policy"], f["attempts_used"],
                            f["retry_budget"], f["headroom"]))
    else:
        lines.append("_No unrecovered cases — every case recovered within"
                     " budget._")
    lines.append("")
    lines.append("## Policy census")
    lines.append("")
    lines.append("| timeout_policy | cases |")
    lines.append("|---|---|")
    for p, n in policy_census.items():
        lines.append("| %s | %d |" % (p, n))
    lines.append("")
    lines.append("schema %s · %d case rows" % (SCHEMA, census["cases"]))
    return "\n".join(lines) + "\n", verdict


def run(text, title=None):
    """Parse + aggregate; returns (envelope, markdown)."""
    title = title or DEFAULT_TITLE
    rows = _parse(text)
    cats, findings, policy_census, census = _summarize(rows)
    md, verdict = _md(title, cats, findings, policy_census, census)
    env = {
        "schema": SCHEMA,
        "title": title,
        "census": census,
        "categories": cats,
        "findings": findings,
        "policy_census": policy_census,
        "verdict": verdict,
        "markdown_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
    }
    return env, md


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="tool_timeout_recovery_table.py",
        description="Synthetic tool-timeout recovery table (CSV->MD).")
    ap.add_argument("input", help="CSV with header %s" % ",".join(HEADER))
    ap.add_argument("--out", help="also write the Markdown to this path")
    ap.add_argument("--json", action="store_true",
                    help="print the JSON envelope to stdout instead of the MD")
    ap.add_argument("--title", help="override the default table title")
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="rc 4 instead of 3 when verdict is FAIL")
    a = ap.parse_args(argv)
    try:
        with open(a.input, encoding="utf-8") as fh:
            text = fh.read()
        env, md = run(text, title=a.title)
    except OSError:
        print("%s: bad_input" % PREFIX, file=sys.stderr)
        return 2
    except TtrecError as e:
        print("%s: %s" % (PREFIX, e.code), file=sys.stderr)
        return 2
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(md)
        if not a.json:
            print("%s: wrote %s (sha256 %s) verdict %s"
                  % (PREFIX, a.out, env["markdown_sha256"][:12],
                     env["verdict"]), file=sys.stderr)
    if a.json:
        print(json.dumps(env, indent=2, ensure_ascii=False, sort_keys=True))
    else:
        sys.stdout.write(md)
    if env["verdict"] == "FAIL":
        return 4 if a.fail_on_verdict else 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
