#!/usr/bin/env python3
"""cua-retry-funnel — CUA step-retry failure funnel SVG CLI (CSV -> HTML).

Reads a small CSV of synthetic agent-task retry outcomes and renders ONE
dark-theme inline-SVG funnel chart (zero external CDN): every stage's
surviving task count as a proportional bar, from issued down to failed.

INPUT (CSV, --csv):
  header: task_id,outcome
  rows:   task_1,try_1   (outcome in {try_1, try_2, try_3, fail})

LAWS (pinned):
  CSV LAW       header exactly task_id,outcome; outcome in the 4-value set;
                dup task_id or wrong field count -> error; rc 3, "fnn:" prefix.
                Error keys: bad_header / bad_outcome_line_N / dup_task_line_N /
                bad_row_line_N / empty / empty_input.
  FUNNEL LAW    stages, in fixed order:
                  issued       = n (all tasks)
                  after_try_1  = n - count(try_1)   (needed a 2nd try)
                  after_try_2  = after_try_1 - count(try_2)
                  after_try_3  = after_try_2 - count(try_3)
                  failed       = count(fail)  (== after_try_3 by partition)
                each stage carries count and pct = round(100*count/n, 1).
  WIDTH LAW     bar width = count/issued * 560 px, rounded to 1 decimal.
  COLOR LAW     dark theme: bg #0b0e14, fg #c9d1d9, bar #3fb6f0,
                the failed stage bar #f0655f; monospace stack.
  SVG LAW       inline <svg> inside one HTML doc; NO <script>, NO external
                refs (zero "http://" / "https://" substrings in the output).
  SUMMARY LAW   first body line: "N tasks · issued 100.0% · after_try_1 x% ·
                after_try_2 y% · after_try_3 z% · failed w%".
  ENVELOPE      --json emits {schema, version, title, n, counts, stages,
                html_sha256, html_bytes}; schema l3-portfolio/cua-retry-funnel/v1.

CLI:
  --csv FILE   input CSV
  --out FILE   HTML artifact path (required)
  --json       print the envelope JSON to stdout
  --quiet      suppress stdout on success
  rc: 0 success · 2 argparse · 3 validation
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/cua-retry-funnel/v1"
VERSION = "cua-retry-funnel v1"
OUTCOMES = ("try_1", "try_2", "try_3", "fail")
STAGE_NAMES = ("issued", "after_try_1", "after_try_2", "after_try_3",
               "failed")
DARK_BG = "#0b0e14"
FG = "#c9d1d9"
BAR = "#3fb6f0"
BAR_FAIL = "#f0655f"
BAR_W = 560.0
ROW_H = 56.0
BAR_H = 26.0
TOP = 96.0


def err(msg: str) -> dict:
    return {"rc": 3, "error": msg, "message": "fnn: " + msg}


def parse_csv(text: str) -> dict:
    """CSV LAW. Returns {"rc":0, tasks, counts} or {"rc":3, ...}."""
    lines = text.splitlines()
    while lines and not lines[0].strip():
        lines.pop(0)
    if not lines:
        return err("empty_input")
    header = [c.strip() for c in lines[0].split(",")]
    if header != ["task_id", "outcome"]:
        return err("bad_header")
    tasks = []
    seen = set()
    counts = {o: 0 for o in OUTCOMES}
    for i, ln in enumerate(lines[1:], start=2):
        ln = ln.strip()
        if not ln:
            continue
        parts = [p.strip() for p in ln.split(",")]
        if len(parts) != 2:
            return err("bad_row_line_%d" % i)
        tid, outcome = parts
        if outcome not in OUTCOMES:
            return err("bad_outcome_line_%d" % i)
        if tid in seen:
            return err("dup_task_line_%d" % i)
        seen.add(tid)
        tasks.append((tid, outcome))
        counts[outcome] += 1
    if not tasks:
        return err("empty")
    return {"rc": 0, "tasks": tasks, "counts": counts}


def funnel(counts: dict) -> tuple:
    """FUNNEL LAW + WIDTH LAW + SUMMARY LAW math. Returns (n, stages)."""
    n = sum(counts.values())
    remaining = n
    rows = [("issued", n)]
    for name, key in (("after_try_1", "try_1"), ("after_try_2", "try_2"),
                      ("after_try_3", "try_3")):
        remaining -= counts[key]
        rows.append((name, remaining))
    rows.append(("failed", counts["fail"]))
    stages = [{"stage": name, "count": c,
               "pct": round(100.0 * c / n, 1)} for name, c in rows]
    return n, stages


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def width_of(count: int, n: int) -> float:
    """WIDTH LAW: count/issued * 560, 1 decimal."""
    return round(BAR_W * count / n, 1)


def render_html(title: str, n: int, stages: list, counts: dict) -> str:
    """SVG LAW + COLOR LAW + SUMMARY LAW. Deterministic, zero-CDN."""
    height = TOP + ROW_H * len(stages) + 40.0
    summary = "%d tasks · " % n + " · ".join(
        "%s %s%%" % (s["stage"], s["pct"]) for s in stages)
    rows = []
    for i, s in enumerate(stages):
        y = TOP + i * ROW_H
        w = width_of(s["count"], n)
        fill = BAR_FAIL if s["stage"] == "failed" else BAR
        rows.append(
            '  <g>'
            '<text x="0" y="%s" fill="%s" font-size="14">%s</text>'
            '<rect x="180" y="%s" width="%s" height="%s" fill="%s"/>'
            '<text x="%s" y="%s" fill="%s" font-size="13">%s (%d, %s%%)</text>'
            '</g>' % (
                y + BAR_H - 6, FG, esc(s["stage"]),
                y, w, BAR_H, fill,
                190 + w, y + BAR_H - 6, FG, s["stage"], s["count"], s["pct"]))
    body = "\n".join(rows)
    return (
        '<!doctype html>\n'
        '<html lang="en">\n'
        '<head>\n'
        '<meta charset="utf-8">\n'
        '<title>%s</title>\n'
        '<style>\n'
        'body{background:%s;color:%s;font-family:ui-monospace,SFMono-'
        'Regular,Menlo,Consolas,monospace;margin:24px}\n'
        'h1{font-size:18px}\n'
        '.summary{font-size:14px;margin:8px 0 20px}\n'
        '</style>\n'
        '</head>\n'
        '<body>\n'
        '<h1>%s</h1>\n'
        '<p class="summary">%s</p>\n'
        '<svg width="760" height="%s" '
        'viewBox="0 0 760 %s" role="img" '
        'aria-label="retry funnel">\n%s\n</svg>\n'
        '<p class="summary">counts: %s · %s</p>\n'
        '</body>\n'
        '</html>\n' % (
            esc(title), DARK_BG, FG,
            esc(title), esc(summary), height, height, body,
            " ".join("%s=%d" % (o, counts[o]) for o in OUTCOMES),
            VERSION))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="cua-retry-funnel")
    ap.add_argument("--csv", required=True, help="input CSV path")
    ap.add_argument("--out", required=True, help="HTML artifact path")
    ap.add_argument("--json", action="store_true",
                    help="print the envelope JSON to stdout")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress stdout on success")
    a = ap.parse_args(argv)
    csv_path = Path(a.csv)
    if not csv_path.exists():
        print("fnn: no such file: %s" % csv_path, file=sys.stderr)
        return 3
    parsed = parse_csv(csv_path.read_text(encoding="utf-8"))
    if parsed["rc"] == 3:
        print("fnn: %s" % parsed["error"], file=sys.stderr)
        return 3
    n, stages = funnel(parsed["counts"])
    title = csv_path.stem
    html = render_html(title, n, stages, parsed["counts"])
    out_path = Path(a.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    env = {
        "schema": SCHEMA,
        "version": VERSION,
        "title": title,
        "n": n,
        "counts": {o: parsed["counts"][o] for o in OUTCOMES},
        "stages": stages,
        "html_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest(),
        "html_bytes": len(html.encode("utf-8")),
    }
    if a.json:
        print(json.dumps(env, ensure_ascii=False))
    elif not a.quiet:
        print("fnn: wrote %s (%d B) n=%d" % (out_path, env["html_bytes"], n))
    return 0


if __name__ == "__main__":
    sys.exit(main())