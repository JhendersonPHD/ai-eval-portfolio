#!/usr/bin/env python3
"""selector_repair_diff.py — synthetic Playwright selector-repair diff CLI (JSON -> MD).

Reads a repair-proposal document (before/after DOM locators with strategies and
confidence scores) and renders a Markdown diff report: per-repair proposal
blocks (before/after code spans, strategy ranks, tier delta, confidence,
verdict) plus a census table and a JSON envelope with markdown_sha256.

Schema: l3-portfolio/selector-repair-diff/v1
  {"title": str, "repairs": [
     {"id": str, "element": str, "page": str,
      "before": str, "before_strategy": strat,
      "after": str,  "after_strategy": strat,
      "confidence": float in [0,1]}, ...]}

Strategies follow the Playwright resilience hierarchy (most -> least
resilient), ranked 1..6:
  role(1) > label(2) > text(3) > testid(4) > css(5) > xpath(6)
Grounding: playwright.dev/docs/locators (recommended built-in locators,
auto-waiting/retry-ability); scrolltest.com resilient-locator-strategies
(5-tier hierarchy getByRole most resilient, CSS least).

LAWS:
- VERDICT LAW: before == after -> "unchanged" (any confidence); else
  confidence >= 0.85 -> "adopt", >= 0.60 -> "review", < 0.60 -> "reject".
  Boundaries inclusive on the adopted/review side.
- TIER LAW: tier_delta = rank(before_strategy) - rank(after_strategy);
  positive = upgrade (more resilient), zero = same tier, negative = downgrade.
- CENSUS LAW: census = {repairs, adopted, review, rejected, unchanged,
  tier_upgrades, by_strategy(after-strategy counts)}; sum(by_strategy) ==
  repairs; tier_upgrades = count(tier_delta > 0).
- ORDER LAW: document order everywhere; no sorting, no re-pairing; equal
  confidences keep input order.
- SCHEMA LAW: required keys id/element/page/before/before_strategy/after/
  after_strategy/confidence; unique ids; strategies in whitelist; confidence
  numeric in [0,1]. Codes: bad_schema / empty / bad_record_line_N /
  dup_id_line_N / bad_strategy_line_N / bad_confidence_line_N -> rc 3,
  "srd:" prefix.
- DETERMINISM LAW: byte-identical Markdown for identical input; the
  envelope carries markdown_sha256.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys

SCHEMA = "l3-portfolio/selector-repair-diff/v1"

# Playwright resilience hierarchy: lower rank = more resilient.
RANKS = {"role": 1, "label": 2, "text": 3, "testid": 4, "css": 5, "xpath": 6}
STRATEGY_NAMES = tuple(RANKS)

ADOPT_MIN = 0.85
REVIEW_MIN = 0.60

REQUIRED_KEYS = (
    "id",
    "element",
    "page",
    "before",
    "before_strategy",
    "after",
    "after_strategy",
    "confidence",
)


class SrdError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _validate(doc):
    if not isinstance(doc, dict):
        raise SrdError("bad_schema")
    repairs = doc.get("repairs")
    if not isinstance(repairs, list) or not repairs:
        raise SrdError("empty")
    title = doc.get("title")
    if not isinstance(title, str) or not title:
        raise SrdError("bad_schema")
    seen = set()
    for i, rec in enumerate(repairs, start=1):
        if not isinstance(rec, dict):
            raise SrdError(f"bad_record_line_{i}")
        for key in REQUIRED_KEYS:
            if key not in rec:
                raise SrdError(f"bad_record_line_{i}")
        rid = rec["id"]
        if not isinstance(rid, str) or not rid:
            raise SrdError(f"bad_record_line_{i}")
        if rid in seen:
            raise SrdError(f"dup_id_line_{i}")
        seen.add(rid)
        for field in ("element", "page", "before", "after"):
            if not isinstance(rec[field], str):
                raise SrdError(f"bad_record_line_{i}")
        for field in ("before_strategy", "after_strategy"):
            if rec[field] not in RANKS:
                raise SrdError(f"bad_strategy_line_{i}")
        conf = rec["confidence"]
        if isinstance(conf, bool) or not isinstance(conf, (int, float)):
            raise SrdError(f"bad_confidence_line_{i}")
        if not (0.0 <= float(conf) <= 1.0):
            raise SrdError(f"bad_confidence_line_{i}")


def _verdict(rec):
    if rec["before"] == rec["after"]:
        return "unchanged"
    conf = float(rec["confidence"])
    if conf >= ADOPT_MIN:
        return "adopt"
    if conf >= REVIEW_MIN:
        return "review"
    return "reject"


def score(doc):
    _validate(doc)
    repairs_out = []
    census = {
        "repairs": 0,
        "adopted": 0,
        "review": 0,
        "rejected": 0,
        "unchanged": 0,
        "tier_upgrades": 0,
        "by_strategy": {name: 0 for name in STRATEGY_NAMES},
    }
    verdict_key = {"adopt": "adopted", "review": "review", "reject": "rejected"}
    for rec in doc["repairs"]:
        verdict = _verdict(rec)
        tier_delta = RANKS[rec["before_strategy"]] - RANKS[rec["after_strategy"]]
        census["repairs"] += 1
        if verdict == "unchanged":
            census["unchanged"] += 1
        else:
            census[verdict_key[verdict]] += 1
        if tier_delta > 0:
            census["tier_upgrades"] += 1
        census["by_strategy"][rec["after_strategy"]] += 1
        repairs_out.append(
            {
                "id": rec["id"],
                "element": rec["element"],
                "page": rec["page"],
                "before": rec["before"],
                "before_strategy": rec["before_strategy"],
                "after": rec["after"],
                "after_strategy": rec["after_strategy"],
                "before_rank": RANKS[rec["before_strategy"]],
                "after_rank": RANKS[rec["after_strategy"]],
                "tier_delta": tier_delta,
                "confidence": float(rec["confidence"]),
                "verdict": verdict,
            }
        )
    env = {
        "schema": SCHEMA,
        "title": doc["title"],
        "census": census,
        "repairs": repairs_out,
    }
    md = _render(doc["title"], census, repairs_out)
    env["markdown_sha256"] = hashlib.sha256(md.encode("utf-8")).hexdigest()
    return env, md


def _tier_word(delta):
    if delta > 0:
        return "upgrade"
    if delta < 0:
        return "downgrade"
    return "same tier"


def _fmt_tier(delta):
    return f"{delta:+d}"


def _fmt_conf(conf):
    return f"{conf * 100:.1f}%"


def _render(title, census, repairs_out):
    lines = [
        f"# Selector Repair Diff — {title}",
        "",
        f"- repairs: {census['repairs']} · adopted: {census['adopted']} · "
        f"review: {census['review']} · rejected: {census['rejected']} · "
        f"unchanged: {census['unchanged']} · tier upgrades: "
        f"{census['tier_upgrades']}",
        "",
        "## Repair proposals",
        "",
    ]
    for r in repairs_out:
        lines.extend(
            [
                f"### {r['id']} — {r['element']} (`{r['page']}`)",
                "",
                f"- before: `{r['before']}` ({r['before_strategy']}, rank "
                f"{r['before_rank']})",
                f"- after: `{r['after']}` ({r['after_strategy']}, rank "
                f"{r['after_rank']})",
                f"- tier Δ: {_fmt_tier(r['tier_delta'])} "
                f"({_tier_word(r['tier_delta'])})",
                f"- confidence: {_fmt_conf(r['confidence'])}",
                f"- verdict: **{r['verdict']}**",
                "",
            ]
        )
    lines.extend(
        [
            "## Census table",
            "",
            "| repair | element | page | before | after | tier Δ | confidence | verdict |",
            "|---|---|---|---|---|---|---|---|",
        ]
    )
    for r in repairs_out:
        lines.append(
            f"| {r['id']} | {r['element']} | {r['page']} | "
            f"{r['before_strategy']}({r['before_rank']}) | "
            f"{r['after_strategy']}({r['after_rank']}) | "
            f"{_fmt_tier(r['tier_delta'])} | {_fmt_conf(r['confidence'])} | "
            f"{r['verdict']} |"
        )
    lines.append("")
    return "\n".join(lines)


def run(doc):
    env, md = score(doc)
    return env, md


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON input document")
    ap.add_argument("--out", help="write the Markdown report to this path")
    ap.add_argument("--json", action="store_true", help="print JSON envelope to stdout")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout report")
    args = ap.parse_args(argv)
    try:
        with open(args.input, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"srd: bad_input ({exc})", file=sys.stderr)
        return 3
    try:
        env, md = run(doc)
    except SrdError as exc:
        print(f"srd: {exc.code}", file=sys.stderr)
        return 3
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md)
    if args.json:
        print(json.dumps(env, indent=1, sort_keys=True))
    elif not args.quiet:
        print(md, end="")
    if args.out and not args.quiet:
        print(
            f"srd: wrote {args.out} (sha256 {env['markdown_sha256'][:12]})",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
