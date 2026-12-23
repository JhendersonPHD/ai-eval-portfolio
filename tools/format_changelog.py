#!/usr/bin/env python3
"""FT5 W366 — portfolio changelog release-note formatter CLI (JSONL -> MD).

Groups synthetic milestone records (one JSON object per line) into crisp
recruiter-friendly changelog sections in Markdown: month sections
(newest first), kind-ordered bullets (feature, video, study, fix, infra),
census, findings, and an rc-neutral thin-record advisory.

Laws (schema l3-portfolio/changelog/v1):
  R1  record_missing_date     record has no "date" (major, rc 1)
  R2  record_bad_date         date is not YYYY-MM-DD (major, rc 1)
  R3  record_missing_title    record has no "title" (major, rc 1)
  R4  record_oversized_title  title > 80 chars (major, rc 1)
  R5  record_oversized_body   body > 200 chars (major, rc 1)
  R6  record_bad_kind         kind not in feature/video/study/fix/infra
  R7  record_missing_kind     record has no "kind" (major, rc 1)
  R8  record_json_invalid     line is not a JSON object (major, rc 1)
  R9  record_duplicate        2nd+ record with same (date, kind, title);
                              the first occurrence wins, the dupe is
                              dropped from the render (major, rc 1)
  R10 changelog_empty         zero valid records rendered (major, rc 1)
  A1  record_thin             advisory (rc-neutral): a rendered record
                              with empty/missing body — the milestone
                              reads as a bare title with no payoff.

Number/classification law:
  - blank lines are ignored; every non-blank line is one record.
  - a record is VALID when date matches YYYY-MM-DD, title is present,
    and kind is present and known. Oversized title/body records are
    still valid AND still rendered (the formatter renders, the lint
    flags). Duplicates count as valid but render once (first wins).
  - findings anchor at the 1-based JSONL line number.
  - census counts: records_total = parsed JSON objects; records_valid =
    structurally valid; records_thin / months / feature / video / study /
    fix / infra = rendered records.
  - month sections sort YYYY-MM descending; bullets within a month sort
    by KIND_ORDER then input line (stable).
  - the result dict carries the 7 public sibling keys (schema, census,
    findings, advisories, by_law, by_code, rc) plus a private
    "_records" carrier for render_md; --json / release-notes.json strip
    underscore keys.

Citations (live, 2026-12-23):
  - keepachangelog.com/en/1.0.0 — "a curated, chronologically ordered
    list of notable changes"; version/month sections.
  - common-changelog.org — style guide adapted from Keep a Changelog:
    entries written by humans, for humans.
  - mychangengenote.com/blog/changelog-format — changelog = terse
    chronological record vs release notes = benefit-led curated story
    (this tool merges both: chronological sections + crisp bullets).
  - roadmaphero.com/en/blog/product-changelog-best-practices — entry
    anatomy: what belongs, title + payoff body.
  - noticeable.io/blog/anatomy-of-a-great-changelog — 7 elements of a
    trust-building changelog entry.

Exit codes: 0 clean, 1 findings, 2 usage/IO (fail-closed). NO CLOCK.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
REPORTS_DIR = REPO_ROOT / "reports"

SCHEMA = "l3-portfolio/changelog/v1"

KIND_ORDER = ("feature", "video", "study", "fix", "infra")
KIND_LABEL = {
    "feature": "Feature",
    "video": "Video",
    "study": "Study",
    "fix": "Fix",
    "infra": "Infra",
}
MONTHS = ("January", "February", "March", "April", "May", "June",
          "July", "August", "September", "October", "November",
          "December")

_MAX_TITLE_LEN = 80
_MAX_BODY_LEN = 200
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _dedup_sorted(items):
    seen = set()
    out = []
    for it in sorted(items, key=lambda d: (d["law"], d["line"],
                                           d["stat"], d["detail"])):
        key = (it["law"], it["line"], it["stat"], it["detail"])
        if key in seen:
            continue
        seen.add(key)
        out.append(it)
    return out


def _stat_snippet(raw):
    raw = raw.strip()
    if len(raw) > 60:
        return raw[:60] + "\u2026"
    return raw


def _as_str(value):
    if value is None:
        return ""
    return value if isinstance(value, str) else str(value)


def check(text: str) -> dict:
    findings = []
    advisories = []
    rendered = []  # [line, month, kind, title, body]
    total = 0
    valid = 0
    seen_dup = set()

    for ln, raw in enumerate(text.splitlines(), 1):
        if not raw.strip():
            continue
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            obj = None
        if not isinstance(obj, dict):
            findings.append({
                "law": "record_json_invalid", "line": ln,
                "stat": _stat_snippet(raw),
                "detail": "line is not a JSON object",
            })
            continue
        total += 1

        date = obj.get("date")
        kind = obj.get("kind")
        title = obj.get("title")
        body = obj.get("body")
        date_s = _as_str(date)
        kind_s = _as_str(kind)
        title_s = _as_str(title)
        body_s = _as_str(body)

        if date is None:
            findings.append({
                "law": "record_missing_date", "line": ln, "stat": "",
                "detail": "record has no date",
            })
        elif not _DATE_RE.match(date_s):
            findings.append({
                "law": "record_bad_date", "line": ln, "stat": date_s,
                "detail": "date %r is not YYYY-MM-DD" % date_s,
            })

        if title is None:
            findings.append({
                "law": "record_missing_title", "line": ln, "stat": "",
                "detail": "record has no title",
            })
        elif len(title_s) > _MAX_TITLE_LEN:
            findings.append({
                "law": "record_oversized_title", "line": ln,
                "stat": title_s,
                "detail": "title is %d chars (> %d) — trim to one crisp "
                          "line" % (len(title_s), _MAX_TITLE_LEN),
            })

        if len(body_s) > _MAX_BODY_LEN:
            findings.append({
                "law": "record_oversized_body", "line": ln,
                "stat": body_s,
                "detail": "body is %d chars (> %d) — trim to one crisp "
                          "sentence" % (len(body_s), _MAX_BODY_LEN),
            })

        if kind is None:
            findings.append({
                "law": "record_missing_kind", "line": ln, "stat": "",
                "detail": "record has no kind",
            })
        elif kind_s not in KIND_ORDER:
            findings.append({
                "law": "record_bad_kind", "line": ln, "stat": kind_s,
                "detail": "kind %r is not one of %s"
                          % (kind_s, "/".join(KIND_ORDER)),
            })

        ok = (date is not None and _DATE_RE.match(date_s)
              and title is not None
              and kind is not None and kind_s in KIND_ORDER)
        if not ok:
            continue
        valid += 1

        key = (date_s, kind_s, title_s)
        if key in seen_dup:
            findings.append({
                "law": "record_duplicate", "line": ln, "stat": title_s,
                "detail": "duplicate of an earlier record "
                          "(date/kind/title) — dropped from the changelog",
            })
            continue
        seen_dup.add(key)

        if not body_s:
            advisories.append({
                "law": "record_thin", "line": ln, "stat": "",
                "detail": "milestone has no body — a bare title with no "
                          "payoff",
            })
        rendered.append([ln, date_s[:7], kind_s, title_s, body_s])

    if valid == 0:
        findings.append({
            "law": "changelog_empty", "line": 1, "stat": "",
            "detail": "changelog is empty — no valid records",
        })

    months = sorted({r[1] for r in rendered}, reverse=True)
    counts = {k: sum(1 for r in rendered if r[2] == k) for k in KIND_ORDER}
    census = {
        "records_total": total,
        "records_valid": valid,
        "records_thin": sum(1 for r in rendered if not r[4]),
        "months": len(months),
    }
    census.update(counts)

    findings = _dedup_sorted(findings)
    advisories = _dedup_sorted(advisories)

    by_law = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    by_code = {}
    for a in advisories:
        by_code[a["law"]] = by_code.get(a["law"], 0) + 1

    return {
        "schema": SCHEMA,
        "census": census,
        "findings": findings,
        "advisories": advisories,
        "by_law": by_law,
        "by_code": by_code,
        "rc": 1 if findings else 0,
        "_records": rendered,
    }


def _month_label(month):
    y, m = month.split("-")
    return "%s %s" % (MONTHS[int(m) - 1], y)


def _clean_payload(result):
    return {k: v for k, v in result.items() if not k.startswith("_")}


def render_md(result: dict, source: str) -> str:
    c = result["census"]
    out = [
        "# Changelog",
        "",
        "- Source: %s" % source,
        "- Schema: %s" % result["schema"],
        "- Census: records_total=%d, records_valid=%d, records_thin=%d, "
        "months=%d, feature=%d, video=%d, study=%d, fix=%d, infra=%d"
        % (c["records_total"], c["records_valid"], c["records_thin"],
           c["months"], c["feature"], c["video"], c["study"], c["fix"],
           c["infra"]),
        "",
    ]
    records = result.get("_records", [])
    months = sorted({r[1] for r in records}, reverse=True)
    for month in months:
        items = [r for r in records if r[1] == month]
        items.sort(key=lambda r: (KIND_ORDER.index(r[2]), r[0]))
        out.append("## %s (%d)" % (_month_label(month), len(items)))
        out.append("")
        for _ln, _m, kind, title, body in items:
            bullet = "- **%s** — %s" % (KIND_LABEL[kind], title)
            if body:
                bullet += ": %s" % body
            out.append(bullet)
        out.append("")
    out.append("## Findings (laws)")
    out.append("")
    if result["findings"]:
        out.extend("- %s @ L%d%s: %s"
                   % (f["law"], f["line"],
                      (" stat %s" % f["stat"]) if f["stat"] else "",
                      f["detail"])
                   for f in result["findings"])
    else:
        out.append("- none")
    out.append("")
    out.append("## Advisories (rc-neutral)")
    out.append("")
    if result["advisories"]:
        out.extend("- %s @ L%d%s: %s"
                   % (a["law"], a["line"],
                      (" stat %s" % a["stat"]) if a["stat"] else "",
                      a["detail"])
                   for a in result["advisories"])
    else:
        out.append("- none")
    out.append("")
    out.append("Verdict: %d finding(s), %d advisory(ies) - rc %d"
               % (len(result["findings"]), len(result["advisories"]),
                  result["rc"]))
    out.append("")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="format_changelog.py",
        description="Group milestone records (JSONL) into "
                    "recruiter-friendly changelog sections in Markdown "
                    "(JSONL -> MD).")
    ap.add_argument("jsonl_file", help="JSONL milestone records to format")
    ap.add_argument("--json", action="store_true",
                    help="print the full result as JSON on stdout")
    ap.add_argument("--md", action="store_true",
                    help="write reports/release-notes.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary on stdout")
    args = ap.parse_args(argv)

    try:
        text = Path(args.jsonl_file).read_text(encoding="utf-8")
    except OSError as exc:
        print("format_changelog: %s" % exc, file=sys.stderr)
        return 2

    result = check(text)

    if args.md:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        (REPORTS_DIR / "release-notes.md").write_text(
            render_md(result, args.jsonl_file), encoding="utf-8")
        (REPORTS_DIR / "release-notes.json").write_text(
            json.dumps(_clean_payload(result), indent=2) + "\n",
            encoding="utf-8")

    if args.json:
        print(json.dumps(_clean_payload(result), indent=2))
    elif not args.quiet:
        c = result["census"]
        print("records_total=%d records_valid=%d thin=%d months=%d "
              "feature=%d video=%d study=%d fix=%d infra=%d "
              "findings=%d advisories=%d"
              % (c["records_total"], c["records_valid"],
                 c["records_thin"], c["months"], c["feature"], c["video"],
                 c["study"], c["fix"], c["infra"],
                 len(result["findings"]), len(result["advisories"])))
        for f in result["findings"][:40]:
            print("  %s @ L%d%s: %s"
                  % (f["law"], f["line"],
                     (" stat %s" % f["stat"]) if f["stat"] else "",
                     f["detail"]))
        for a in result["advisories"][:40]:
            print("  (advisory) %s @ L%d%s: %s"
                  % (a["law"], a["line"],
                     (" stat %s" % a["stat"]) if a["stat"] else "",
                     a["detail"]))

    return result["rc"]


if __name__ == "__main__":
    raise SystemExit(main())