#!/usr/bin/env python3
"""W223 — emit ``site/ztb-data.js`` for the hub token-burn comparison island.

SCHEMA ``l3-portfolio/zombie-token-burn/1``. Pure stdlib, no deps, no network.

Source of truth is ``site/agent-zombie-trace-waterfall-demo.html`` — the
already-verified agent-zombie-trace fixture report. Every span row in that
page carries its raw OTel-shaped span JSON in a ``<pre>`` block; this builder
re-reads those spans and re-derives the numbers the island renders, so the
hub can never drift from the demo it cites.

Accounting rule (re-derived here, not copied from the page's own summary):

    tokens      = input_tokens + output_tokens
    burn        = tokens of spans that are (a) inside a detected loop run
                  (``data-family`` of ``zombie`` or ``retry``) AND
                  (b) produced ``output_tokens == 0``

That is the "zero-delta" burn the detector attributes to a loop: a span that
consumed tokens and emitted nothing. The builder asserts its re-derived
per-trace burn equals the ``wasted N`` figure the demo page prints in each
trace header, and that the summed in/out totals equal the page's header stat
cards — a mismatch is a hard failure (rc 2), never a silent rewrite.

Usage:
    python3 scripts/build_ztb_data.py            # write site/ztb-data.js
    python3 scripts/build_ztb_data.py --check    # rc 1 if on-disk file differs
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEMO = REPO / "site" / "agent-zombie-trace-waterfall-demo.html"
OUT = REPO / "site" / "ztb-data.js"
SCHEMA = "l3-portfolio/zombie-token-burn/1"

ROW_RE = re.compile(
    r'<div class="row" data-family="(?P<family>[a-z]+)" '
    r'data-trace="(?P<trace>[\w-]+)">.*?<pre>(?P<json>.*?)</pre>',
    re.S,
)
TRACE_RE = re.compile(
    r'<section class="trace" data-verdict="(?P<verdict>[a-z]+)">'
    r'.*?trace <code>(?P<trace>[\w-]+)</code>.*?'
    r'tokens in (?P<tin>[\d,]+) &middot; out (?P<tout>[\d,]+) &middot; '
    r'wasted (?P<wasted>[\d,]+)',
    re.S,
)
STAT_RE = re.compile(r'<div class="stat"><b>([\d,]+)</b><span>([^<]+)</span></div>')
LOOP_FAMILIES = ("zombie", "retry")


class SourceError(RuntimeError):
    """The demo page could not be parsed into the expected shape."""


def _int(text: str) -> int:
    return int(text.replace(",", ""))


def parse_demo(path: Path = DEMO) -> dict:
    if not path.is_file():
        raise SourceError(f"demo_missing: {path}")
    text = path.read_text(encoding="utf-8")

    headers = {}
    for m in TRACE_RE.finditer(text):
        headers[m.group("trace")] = {
            "verdict": m.group("verdict"),
            "tokens_in": _int(m.group("tin")),
            "tokens_out": _int(m.group("tout")),
            "wasted": _int(m.group("wasted")),
        }
    if not headers:
        raise SourceError("no_trace_headers")

    spans: dict[str, list[dict]] = {}
    for m in ROW_RE.finditer(text):
        raw = json.loads(html.unescape(m.group("json")))
        trace = m.group("trace")
        family = m.group("family")
        tin = int(raw["input_tokens"])
        tout = int(raw["output_tokens"])
        spans.setdefault(trace, []).append(
            {
                "name": raw["name"],
                "family": family,
                "status": raw["status"],
                "input_tokens": tin,
                "output_tokens": tout,
                "tokens": tin + tout,
                "burn": (tin + tout)
                if family in LOOP_FAMILIES and tout == 0
                else 0,
            }
        )
    if not spans:
        raise SourceError("no_span_rows")

    traces = []
    for trace, rows in spans.items():
        if trace not in headers:
            raise SourceError(f"trace_without_header: {trace}")
        head = headers[trace]
        derived = {
            "id": trace,
            "verdict": head["verdict"],
            "spans": len(rows),
            "tokens_in": sum(r["input_tokens"] for r in rows),
            "tokens_out": sum(r["output_tokens"] for r in rows),
            "burn": sum(r["burn"] for r in rows),
        }
        derived["tokens"] = derived["tokens_in"] + derived["tokens_out"]
        if derived["tokens_in"] != head["tokens_in"]:
            raise SourceError(f"tokens_in_mismatch: {trace}")
        if derived["tokens_out"] != head["tokens_out"]:
            raise SourceError(f"tokens_out_mismatch: {trace}")
        if derived["burn"] != head["wasted"]:
            raise SourceError(f"burn_mismatch: {trace}")
        traces.append(derived)

    stats = {_int(n): label.strip() for n, label in STAT_RE.findall(text)}
    by_label = {label: n for n, label in stats.items()}
    total_in = sum(t["tokens_in"] for t in traces)
    total_out = sum(t["tokens_out"] for t in traces)
    total_burn = sum(t["burn"] for t in traces)
    for label, derived in (
        ("tokens in", total_in),
        ("tokens out", total_out),
        ("wasted tokens", total_burn),
    ):
        if by_label.get(label) != derived:
            raise SourceError(f"header_stat_mismatch: {label}")

    order = {"zombie": 0, "retry": 1, "clean": 2}
    traces.sort(key=lambda t: (order.get(t["verdict"], 9), t["id"]))
    return {
        "schema": SCHEMA,
        "source": "site/agent-zombie-trace-waterfall-demo.html",
        "rule": (
            "burn = input_tokens + output_tokens of spans inside a detected "
            "loop run (zombie or retry family) whose output_tokens == 0"
        ),
        "loop_floor": ">= 3 consecutive same-name siblings under one parent",
        "totals": {
            "spans": sum(t["spans"] for t in traces),
            "tokens_in": total_in,
            "tokens_out": total_out,
            "tokens": total_in + total_out,
            "burn": total_burn,
        },
        "traces": traces,
    }


def render(data: dict) -> str:
    body = json.dumps(data, indent=1, ensure_ascii=False)
    return (
        "/* GENERATED by scripts/build_ztb_data.py from "
        "site/agent-zombie-trace-waterfall-demo.html — do not hand-edit. */\n"
        'window.__ZTB__ = ' + body + ";\n"
    )


def main(argv: list[str]) -> int:
    try:
        data = parse_demo()
    except (SourceError, json.JSONDecodeError, KeyError) as exc:
        print(f"BLOCK {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    text = render(data)
    if "--check" in argv:
        if not OUT.is_file():
            print(f"BLOCK out_missing: {OUT}", file=sys.stderr)
            return 1
        if OUT.read_text(encoding="utf-8") != text:
            print(f"BLOCK out_stale: {OUT}", file=sys.stderr)
            return 1
        print(f"OK {OUT.relative_to(REPO)} up to date")
        return 0
    OUT.write_text(text, encoding="utf-8")
    t = data["totals"]
    print(
        f"wrote {OUT.relative_to(REPO)}: traces={len(data['traces'])} "
        f"spans={t['spans']} tokens={t['tokens']} burn={t['burn']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
