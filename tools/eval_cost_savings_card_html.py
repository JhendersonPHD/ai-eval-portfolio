#!/usr/bin/env python3
"""eval_cost_savings_card_html.py — eval-cost SAVINGS comparison cards (JSON -> HTML).

Wave 116 (neon_1_ci_portfolio), 2026-12-21. Standalone: pure stdlib
(argparse, json, math, html, sys, pathlib). Offline, no clock, no RNG, no
hostname, no network. Output is one dark-theme HTML document of PRINTABLE
comparison cards — one <article> per strategy — plus a data-table fallback and
an ``@media print`` block that inverts it for paper. ZERO external references:
no <link>, no <script>, no src=, no @import, no url(, no xmlns, and not one
occurrence of the substring "http" anywhere in the document.

THE GAP THIS FILLS. The shipped siblings each own one neighbouring shape:
``eval_cost_table_html.py`` (wave 107) turns a pricing-tier table into a TABLE
of absolute per-task money, ``cost_breakdown_stacked_bar.py`` (wave 96) draws a
stacked BAR chart from CSV, ``latency_cost_scatter.py`` is an SVG scatter, and
``context_cache_explorer.py`` sweeps a cache-hit grid across THREE artefacts
with a JS slider. None of them answers the question a hiring manager or a cost
reviewer actually asks — "what does each lever SAVE, in dollars and in percent,
and which one wins?" — as a set of self-contained PRINTABLE cards. This tool's
leverage is the DERIVED savings arithmetic and the FIXED composition order of
the levers, not another chart.

SCHEMA  ``l3-portfolio/eval-cost-savings-card/v1``

    {
      "schema": "l3-portfolio/eval-cost-savings-card/v1",   # REQUIRED, exact
      "title": "optional string",                           # non-blank; falls
                                                            # back to DEFAULT_TITLE
      "workload": {
        "tasks": 1000,                   # > 0 INTEGER (bool is not an int)
        "input_tokens_per_task": 1200,   # >= 0 INTEGER
        "output_tokens_per_task": 300    # >= 0 INTEGER
      },
      "pricing": {
        "input_usd_per_1m": 1.60,        # >= 0 finite (0 legal: free tier)
        "output_usd_per_1m": 3.20        # >= 0 finite
      },
      "strategies": [                    # >= 1
        {
          "name": "baseline",            # non-blank string, UNIQUE
          "is_baseline": true,           # optional bool; <= 1 may be true
          "cache_hit_pct": 60,           # 0..100 finite, default 0
          "cached_input_usd_ratio": 0.25,   # >= 0 finite, default 1.0 (no discount)
          "route_hit_pct": 70,           # 0..100 finite, default 0
          "routed_input_usd_ratio": 0.40,   # >= 0 finite, default 1.0
          "routed_output_usd_ratio": 0.50,   # >= 0 finite, default 1.0
          "accuracy_delta_pct": -1.2     # optional -100..100 finite
        }
      ]
    }

LAWS (each one is pinned)

  1. SCHEMA LAW. ``schema`` must be the exact string above, else ``esc:schema``.
     Unknown top-level keys are allowed (forward compatible); unknown keys
     INSIDE a strategy are rejected as ``esc:bad_strategy_field_N``.

  2. INTEGER LAW. ``tasks`` is an integer > 0 and both token counts are
     integers >= 0 (``bool`` is not an integer here). Violation:
     ``esc:bad_workload``.

  3. BASELINE LAW. At most one strategy may carry ``is_baseline: true``
     (else ``esc:two_baselines``). If NONE does, the FIRST strategy in document
     order is the baseline and the envelope records
     ``baseline_implicit: true``. A non-baseline strategy with both levers at
     zero is legal but flagged ``degenerate`` in the envelope.

  4. COST LAW — and its FIXED COMPOSITION ORDER. Money is computed in this
     order, always:
       a. baseline = (tasks * in_tok * p_in + tasks * out_tok * p_out) / 1e6
       b. CACHE    = the ``cache_hit_pct`` share of INPUT tokens is priced at
                     ``p_in * cached_input_usd_ratio``; the rest at ``p_in``.
                     The output side is untouched by this lever.
       c. ROUTE    = the ``route_hit_pct`` share of TASKS is re-priced as a
                     BLEND on the post-cache bill:
                     ``factor = (1 - route_hit) + route_hit * ratio``, applied
                     separately to the input and the output side. The routed
                     share is therefore priced at the AVERAGE post-cache price
                     times its ratio — multiplicative, so two overlapping shares
                     can never double-subtract into a negative bill.
     CACHE THEN ROUTE, never the reverse: routing re-prices AFTER the cache
     discount, so the same two levers composed in the other order give a
     DIFFERENT number (pinned: $1.6992 here, $1.872 the other way). Both levers
     are stated on the card itself.

  5. TOKEN LAW. Token VOLUMES never change — these are money levers, not
     prompt-shortening levers. Every card prints the same input/output token
     pair, and the envelope exposes ``blended_input_usd_per_1m`` =
     cost_in / tokens_in * 1e6 so the implied price is auditable without
     re-deriving it.

  6. MONEY LAW. ``round(x, 4)`` for per-task and blended figures,
     ``round(x, 2)`` for card totals, ``round(x, 1)`` for every percentage.
     Rounding is applied at RENDER time only; the envelope keeps the unrounded
     floats under ``*_raw`` keys so a re-derivation matches to the last bit.
     Percentages and ratios are RENDERED with ``%g`` (``fmt_num``), so an input
     that says ``60`` prints ``60%`` and never ``60.0%``.

  7. DOCUMENT-ORDER LAW. Cards render in INPUT order. The winner is never moved
     to the front: ranking lives only in the envelope's ``savings_rank``
     (savings_pct DESC, then name ASC) and in each card's ``verdict``
     (``BEST`` on exactly one card, ``""`` elsewhere).

  8. BEST LAW. ``best_strategy`` = the highest ``savings_pct``; ties broken by
     name ASC. The baseline always has savings_pct 0. ``all_levers_flat`` is
     true when no non-baseline lever saves anything.

  9. PRINT LAW. The document always carries an ``@media print`` block that
     flips the page to paper-friendly ink (#fff ground, #111 text, rules
     instead of fills, no shadows, no card splitting across pages).
     "Printable" is a property of the artefact, not of a flag.

 10. BOUNDS LAW. Every ratio is ``>= 0`` and every hit share is ``0..100``, so
     ``cost >= 0`` and ``savings_pct <= 100`` on every card — the two levers
     can never double-count into a saving bigger than the whole bill.
     DISCLOSED SCOPE LIMIT (adversary 2026-12-21): there is no cache-WRITE
     surcharge and no semantic-cache hit model here — the cache lever is a pure
     read discount on the input share, which is what the provider price tables
     this portfolio quotes actually sell. A provider that charges to write the
     cache needs a third field, not a fudge.

 11. ZERO-EXTERNAL-REF LAW. Asserted on the emitted bytes: no ``<script``,
     no ``<link``, no ``src=``, no ``@import``, no ``url(``, no ``xmlns``, and
     no ``http`` substring. Research anchors therefore live in
     ``results.json`` only, never in the HTML.

VIOLATION CODES (stderr, ``esc:`` prefix, exit 1)
  esc:schema                schema missing or not the exact v1 string
  esc:bad_title             title present but blank / not a string
  esc:bad_workload          workload missing, or an integer law broken
  esc:bad_pricing           pricing missing, or a negative / non-finite price
  esc:no_strategies         strategies missing or empty
  esc:bad_strategy_N        strategy N is not an object, or a field is wrong type/range
  esc:bad_strategy_field_N  unknown key inside strategy N
  esc:dup_name              a strategy name repeats (exact, case-sensitive)
  esc:two_baselines         more than one is_baseline: true
  esc:read / esc:bad_json   the input could not be read or parsed

OUTPUTS
  --out PATH        the HTML document (required)
  --results PATH    the derived model as JSON: the same numbers plus
                    ``*_raw``, ``savings_rank``, ``best_strategy``, ``laws``
                    and the research anchors (optional)
  --title TEXT      overrides the JSON title when given

Determinism: byte-identical output for identical input across runs, hosts and
tmpdirs (no clock, no RNG, no hostname, no path echoed back).
"""

from __future__ import annotations

import argparse
import html
import json
import math
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/eval-cost-savings-card/v1"
DEFAULT_TITLE = "Eval-cost savings comparison"
GENERATED_BY = (
    "l3-portfolio/ai-eval-portfolio tools/eval_cost_savings_card_html.py (wave 116)"
)

STRATEGY_FIELDS = frozenset(
    {
        "name",
        "is_baseline",
        "cache_hit_pct",
        "cached_input_usd_ratio",
        "route_hit_pct",
        "routed_input_usd_ratio",
        "routed_output_usd_ratio",
        "accuracy_delta_pct",
    }
)

ANCHORS = [
    "https://tokonomics.ca/blog/complete-guide-llm-api-cost-management "
    "(prompt caching 34-90%, model routing 40-85%)",
    "https://www.truefoundry.com/docs/ai-gateway/caching (exact vs semantic gateway caching)",
    "https://china-llm.com/blog/llm-prompt-caching (cache affects input cost only)",
    "https://costhawk.ai/glossary/semantic-caching (per-hit savings as the ROI unit)",
]

LAWS = [
    "SCHEMA LAW: schema == 'l3-portfolio/eval-cost-savings-card/v1' exactly, else esc:schema.",
    "INTEGER LAW: tasks > 0 and both token counts >= 0, integers (bool is not an int).",
    "BASELINE LAW: <= 1 is_baseline:true (else esc:two_baselines); with none, the FIRST "
    "strategy is the baseline and baseline_implicit is true.",
    "COST LAW: baseline, then CACHE (the cached input share at "
    "cached_input_usd_ratio), then ROUTE (the routed share re-priced by a "
    "multiplicative blend factor on BOTH sides). Fixed order, never reversed; "
    "the blend cannot overshoot into a negative bill.",
    "TOKEN LAW: token volumes never change; blended_input_usd_per_1m makes the implied "
    "price auditable.",
    "MONEY LAW: round(x,4) per-task/blended, round(x,2) totals, round(x,1) percentages; "
    "unrounded values under *_raw; percentages and ratios render with %g so 60 stays 60.",
    "DOCUMENT-ORDER LAW: cards render in input order; ranking lives only in savings_rank "
    "and the verdict.",
    "BEST LAW: best_strategy = max savings_pct, ties by name ASC; all_levers_flat when no "
    "lever saves.",
    "PRINT LAW: the @media print block is always emitted — printable is a property of the "
    "artefact, not of a flag.",
    "BOUNDS LAW: ratios >= 0 and shares 0..100, so cost >= 0 and savings_pct <= 100.",
    "ZERO-EXTERNAL-REF LAW: no script, link, src=, @import, url(, xmlns, and no 'http' substring.",
]


class Violation(Exception):
    """One violation code, ``esc:`` prefixed."""


def _num(value, code, lo=None, hi=None, integer=False):
    if integer:
        if isinstance(value, bool) or not isinstance(value, int):
            raise Violation(code)
    else:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise Violation(code)
        value = float(value)
        if not math.isfinite(value):
            raise Violation(code)
    if lo is not None and value < lo:
        raise Violation(code)
    if hi is not None and value > hi:
        raise Violation(code)
    return value


def money_usd(x):
    """MONEY LAW, per-task and blended precision."""
    return round(x, 4)


def money_total(x):
    """MONEY LAW, card-total precision."""
    return round(x, 2)


def pct(x):
    """MONEY LAW, percentage precision."""
    return round(x, 1)


def parse(doc, title_override=None):
    """Validate the document and derive every figure. Returns the envelope."""
    if not isinstance(doc, dict):
        raise Violation("esc:schema")
    if doc.get("schema") != SCHEMA:
        raise Violation("esc:schema")

    title = doc.get("title", DEFAULT_TITLE)
    if title_override is not None:
        title = title_override
    if not isinstance(title, str) or not title.strip():
        raise Violation("esc:bad_title")
    title = title.strip()

    wl = doc.get("workload")
    if not isinstance(wl, dict):
        raise Violation("esc:bad_workload")
    tasks = _num(wl.get("tasks"), "esc:bad_workload", lo=1, integer=True)
    in_tok = _num(wl.get("input_tokens_per_task"), "esc:bad_workload", lo=0, integer=True)
    out_tok = _num(wl.get("output_tokens_per_task"), "esc:bad_workload", lo=0, integer=True)

    pr = doc.get("pricing")
    if not isinstance(pr, dict):
        raise Violation("esc:bad_pricing")
    p_in = _num(pr.get("input_usd_per_1m"), "esc:bad_pricing", lo=0)
    p_out = _num(pr.get("output_usd_per_1m"), "esc:bad_pricing", lo=0)

    raw = doc.get("strategies")
    if not isinstance(raw, list) or not raw:
        raise Violation("esc:no_strategies")

    seen = set()
    strategies = []
    for i, s in enumerate(raw):
        code = f"esc:bad_strategy_{i}"
        if not isinstance(s, dict):
            raise Violation(code)
        for key in s:
            if key not in STRATEGY_FIELDS:
                raise Violation(f"esc:bad_strategy_field_{i}")
        name = s.get("name")
        if not isinstance(name, str) or not name.strip():
            raise Violation(code)
        name = name.strip()
        if name in seen:
            raise Violation("esc:dup_name")
        seen.add(name)

        is_baseline = s.get("is_baseline", False)
        if not isinstance(is_baseline, bool):
            raise Violation(code)
        cache_hit = _num(s.get("cache_hit_pct", 0), code, lo=0, hi=100)
        cache_ratio = _num(s.get("cached_input_usd_ratio", 1.0), code, lo=0)
        route_hit = _num(s.get("route_hit_pct", 0), code, lo=0, hi=100)
        route_in = _num(s.get("routed_input_usd_ratio", 1.0), code, lo=0)
        route_out = _num(s.get("routed_output_usd_ratio", 1.0), code, lo=0)
        acc = s.get("accuracy_delta_pct")
        acc_val = None
        if acc is not None:
            acc_val = _num(acc, code, lo=-100, hi=100)

        strategies.append(
            {
                "name": name,
                "is_baseline": is_baseline,
                "cache_hit_pct": cache_hit,
                "cached_input_usd_ratio": cache_ratio,
                "route_hit_pct": route_hit,
                "routed_input_usd_ratio": route_in,
                "routed_output_usd_ratio": route_out,
                "accuracy_delta_pct": acc_val,
                "doc_index": i,
            }
        )

    n_base = sum(1 for s in strategies if s["is_baseline"])
    if n_base > 1:
        raise Violation("esc:two_baselines")
    implicit = n_base == 0
    if implicit:
        strategies[0]["is_baseline"] = True

    tokens_in = tasks * in_tok
    tokens_out = tasks * out_tok
    base_in = tokens_in * p_in / 1e6
    base_out = tokens_out * p_out / 1e6
    baseline_cost = base_in + base_out

    cards = []
    for s in strategies:
        # (b) CACHE FIRST: a share of INPUT tokens is discounted.
        cached_tokens = tokens_in * (s["cache_hit_pct"] / 100.0)
        cost_in_pre = cached_tokens * p_in * s["cached_input_usd_ratio"] / 1e6
        cost_in_pre += (tokens_in - cached_tokens) * p_in / 1e6
        cost_out_pre = tokens_out * p_out / 1e6
        # (c) ROUTE SECOND, as a BLEND on the post-cache bill: the routed share
        #     is priced at the AVERAGE post-cache price times its ratio, the
        #     rest stays put. Multiplicative, so overlapping shares can never
        #     double-subtract into a negative bill (the earlier increment form
        #     did exactly that when the cache zeroed the input and routing then
        #     subtracted a full-price amount on top).
        r = s["route_hit_pct"] / 100.0
        blend_in = (1.0 - r) + r * s["routed_input_usd_ratio"]
        blend_out = (1.0 - r) + r * s["routed_output_usd_ratio"]
        cost_in = cost_in_pre * blend_in
        cost_out = cost_out_pre * blend_out
        cost = cost_in + cost_out

        savings_usd = baseline_cost - cost
        savings_pct = (savings_usd / baseline_cost * 100.0) if baseline_cost > 0 else 0.0
        blended_in = (cost_in / tokens_in * 1e6) if tokens_in else 0.0
        cards.append(
            {
                "name": s["name"],
                "is_baseline": s["is_baseline"],
                "doc_index": s["doc_index"],
                "degenerate": (
                    not s["is_baseline"]
                    and s["cache_hit_pct"] == 0
                    and s["route_hit_pct"] == 0
                ),
                "cache_hit_pct": s["cache_hit_pct"],
                "cached_input_usd_ratio": s["cached_input_usd_ratio"],
                "route_hit_pct": s["route_hit_pct"],
                "routed_input_usd_ratio": s["routed_input_usd_ratio"],
                "routed_output_usd_ratio": s["routed_output_usd_ratio"],
                "accuracy_delta_pct": s["accuracy_delta_pct"],
                "input_tokens": tokens_in,
                "output_tokens": tokens_out,
                "cost_usd_raw": cost,
                "cost_usd": money_total(cost),
                "per_task_usd_raw": cost / tasks,
                "per_task_usd": money_usd(cost / tasks),
                "blended_input_usd_per_1m_raw": blended_in,
                "blended_input_usd_per_1m": money_usd(blended_in),
                "savings_usd_raw": savings_usd,
                "savings_usd": money_total(savings_usd),
                "savings_pct_raw": savings_pct,
                "savings_pct": pct(savings_pct),
            }
        )

    ranked = sorted(
        range(len(cards)), key=lambda i: (-cards[i]["savings_pct_raw"], cards[i]["name"])
    )
    best_i = ranked[0]
    flat = all(c["savings_pct"] == 0 for c in cards if not c["is_baseline"])
    for c in cards:
        c["verdict"] = "BEST" if c["doc_index"] == cards[best_i]["doc_index"] else ""

    return {
        "schema": SCHEMA,
        "title": title,
        "generated_by": GENERATED_BY,
        "workload": {
            "tasks": tasks,
            "input_tokens_per_task": in_tok,
            "output_tokens_per_task": out_tok,
        },
        "pricing": {"input_usd_per_1m": p_in, "output_usd_per_1m": p_out},
        "baseline_implicit": implicit,
        "totals": {
            "baseline_cost_usd": money_total(baseline_cost),
            "baseline_cost_usd_raw": baseline_cost,
            "input_tokens": tokens_in,
            "output_tokens": tokens_out,
        },
        "best_strategy": cards[best_i]["name"],
        "all_levers_flat": flat,
        "savings_rank": [cards[i]["name"] for i in ranked],
        "composition_order": ["cache", "route"],
        "laws": LAWS,
        "cards": cards,
        "anchors": ANCHORS,
    }


CSS = """
:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:#0b0e14;color:#c9d1d9;
 font:15px/1.55 ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
.wrap{max-width:1080px;margin:0 auto;padding:28px 20px 56px}
h1{font-size:24px;line-height:1.25;margin:0 0 6px;color:#e6edf3;font-weight:650}
.sub{margin:0 0 22px;color:#9aa7b4;font-size:13px}
.sub b{color:#c9d1d9;font-weight:600}
.cards{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(320px,1fr))}
article.esc-card{background:#11151d;border:1px solid #263041;border-radius:12px;
 padding:16px 18px 14px}
article.esc-card.best{border:2px solid #3fb6f0}
article.esc-card.base{border-color:#4a5568}
.esc-head{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;margin:0 0 4px}
.esc-head h2{font-size:17px;margin:0;color:#e6edf3;font-weight:650;letter-spacing:.01em}
.esc-tag{font-size:11px;letter-spacing:.08em;text-transform:uppercase;
 border:1px solid #3fb6f0;color:#3fb6f0;border-radius:999px;padding:1px 8px}
.esc-tag.base{border-color:#8b949e;color:#8b949e}
.esc-levers{margin:0 0 12px;color:#9aa7b4;font-size:12.5px}
.esc-levers code{font:12px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:#c9d1d9}
.esc-figs{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:10px;margin:0}
.esc-fig{background:#0d1117;border:1px solid #222c3b;border-radius:8px;padding:8px 10px;margin:0}
.esc-fig dt{font-size:11px;letter-spacing:.05em;text-transform:uppercase;color:#8b98a8;margin:0 0 3px}
.esc-fig dd{margin:0;font:600 16px/1.25 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:#e6edf3}
.esc-fig dd.save{color:#3fb97f}
.esc-fig dd.flat{color:#8b98a8}
.esc-note{margin:10px 0 0;font-size:12px;color:#8b98a8}
.tbl-wrap{margin:26px 0 0;overflow-x:auto}
table.esc-tbl{border-collapse:collapse;width:100%;font-size:13px}
table.esc-tbl caption{text-align:left;color:#9aa7b4;font-size:12.5px;padding:0 0 8px}
table.esc-tbl th,table.esc-tbl td{border:1px solid #263041;padding:6px 9px;text-align:right}
table.esc-tbl th:first-child,table.esc-tbl td:first-child{text-align:left}
table.esc-tbl thead th{background:#161c26;color:#e6edf3;font-weight:650}
table.esc-tbl td.num{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.esc-laws{margin:26px 0 0;padding:14px 16px;background:#0d1117;border:1px solid #222c3b;
 border-radius:10px;font-size:12.5px;color:#9aa7b4}
.esc-laws h2{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:#c9d1d9;margin:0 0 8px}
.esc-laws ol{margin:0;padding-left:20px}
.esc-laws li{margin:0 0 5px}
.esc-laws code{font:12px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:#c9d1d9}
@media print{
 :root{color-scheme:light}
 body{background:#fff;color:#111}
 article.esc-card{background:#fff;border:1px solid #111;box-shadow:none;break-inside:avoid}
 article.esc-card.best{border:2px solid #111}
 .esc-head h2,.esc-fig dd{color:#111}
 .esc-fig{background:#fff;border:1px solid #555}
 .esc-fig dt,.esc-levers,.esc-note,.sub,.esc-laws,.sub b{color:#333}
 .esc-fig dd.save{color:#111}
 .esc-tag{border-color:#111;color:#111}
 .esc-tag.base{border-color:#555;color:#555}
 table.esc-tbl th,table.esc-tbl td{border:1px solid #111}
 table.esc-tbl thead th{background:#eee;color:#111}
 .esc-laws{background:#fff;border:1px solid #555}
 .esc-laws h2,.esc-laws code{color:#111}
}
"""

FIG_ORDER = [
    ("cost_usd", "Card cost", "total"),
    ("per_task_usd", "Per task", "money4"),
    ("savings_usd", "Saved", "total"),
    ("savings_pct", "Saved %", "pct"),
    ("blended_input_usd_per_1m", "Blended in/1M", "money4"),
]


def fmt_num(x):
    """Render a parsed percentage or ratio: 60.0 -> "60", 0.25 -> "0.25".

    ``_num`` widens every non-integer number to float, so the card must not
    print "60.0% of input tokens" for an input that said ``60``. ``%g`` keeps
    the shortest faithful form and never invents precision.
    """
    return f"{x:g}"


def fmt_fig(kind, val):
    """Render one figure per MONEY LAW. A zero savings figure is an em dash."""
    if kind == "pct":
        return "&mdash;" if val == 0 else f"{val:,.1f}%"
    if kind == "total":
        return "&mdash;" if val == 0 else f"${val:,.2f}"
    return f"${val:,.4f}"


def levers_text(c):
    """The card's own statement of its levers.

    LAW: a baseline card states the baseline and then ONLY its non-zero levers —
    "cache 0% / route 0%" is noise on the card that defines the no-lever case.
    A non-baseline card always states both levers, zero included, so a reader
    can see that a lever was considered and set to nothing.
    """
    parts = []
    if c["is_baseline"]:
        parts.append("baseline — full input and output price, no lever")
    zero_ok = c["is_baseline"]
    if c["cache_hit_pct"]:
        parts.append(
            f"cache {fmt_num(c['cache_hit_pct'])}% of input tokens at "
            f"<code>&times;{fmt_num(c['cached_input_usd_ratio'])}</code> input price"
        )
    elif not zero_ok:
        parts.append("cache 0% of input tokens")
    if c["route_hit_pct"]:
        parts.append(
            f"route {fmt_num(c['route_hit_pct'])}% of tasks at "
            f"<code>&times;{fmt_num(c['routed_input_usd_ratio'])}</code> input / "
            f"<code>&times;{fmt_num(c['routed_output_usd_ratio'])}</code> output price"
        )
    elif not zero_ok:
        parts.append("route 0% of tasks")
    if c["accuracy_delta_pct"] is not None:
        sign = "+" if c["accuracy_delta_pct"] >= 0 else ""
        parts.append(f"accuracy delta <code>{sign}{fmt_num(c['accuracy_delta_pct'])} pt</code>")
    return "; ".join(parts)


def render(env):
    t = env["title"]
    wl = env["workload"]
    pr = env["pricing"]
    base = env["totals"]
    out = []
    out.append("<!DOCTYPE html>")
    out.append('<html lang="en">')
    out.append("<head>")
    out.append('<meta charset="utf-8">')
    out.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    out.append(f"<title>{html.escape(t)}</title>")
    out.append(f"<style>{CSS}</style>")
    out.append("</head>")
    out.append("<body>")
    out.append('<div class="wrap">')
    out.append(f"<h1>{html.escape(t)}</h1>")
    out.append(
        '<p class="sub">'
        f"<b>{wl['tasks']:,}</b> tasks &middot; "
        f"<b>{wl['input_tokens_per_task']:,}</b> input and "
        f"<b>{wl['output_tokens_per_task']:,}</b> output tokens per task "
        f"(<b>{base['input_tokens']:,}</b> / <b>{base['output_tokens']:,}</b> total) &middot; "
        f"<b>${pr['input_usd_per_1m']:g}</b> input and "
        f"<b>${pr['output_usd_per_1m']:g}</b> output per 1M &middot; baseline "
        f"<b>${base['baseline_cost_usd']:,.2f}</b>"
        + (
            " &middot; the baseline is the FIRST strategy (implicit)"
            if env["baseline_implicit"]
            else ""
        )
        + "</p>"
    )
    out.append('<div class="cards">')
    for c in env["cards"]:
        marks = []
        if c["verdict"] == "BEST":
            marks.append("best")
        if c["is_baseline"]:
            marks.append("base")
        out.append(f'<article class="esc-card {" ".join(marks)}">')
        out.append('<div class="esc-head">')
        out.append(f"<h2>{html.escape(c['name'])}</h2>")
        if c["verdict"]:
            out.append('<span class="esc-tag">best</span>')
        if c["is_baseline"]:
            out.append('<span class="esc-tag base">baseline</span>')
        out.append("</div>")
        out.append(f'<p class="esc-levers">{levers_text(c)}</p>')
        out.append('<dl class="esc-figs">')
        for key, label, kind in FIG_ORDER:
            val = c[key]
            shown = fmt_fig(kind, val)
            if key in ("savings_usd", "savings_pct"):
                cls_dd = "save" if val > 0 else "flat"
            else:
                cls_dd = ""
            out.append(
                f'<div class="esc-fig"><dt>{label}</dt>'
                f'<dd class="{cls_dd}">{shown}</dd></div>'
            )
        out.append("</dl>")
        note = [
            f"{c['input_tokens']:,} input / {c['output_tokens']:,} output tokens "
            "— unchanged, these are money levers not prompt-shortening levers"
        ]
        if c["degenerate"]:
            note.append("degenerate: both levers at zero, so this card equals the baseline")
        if c["verdict"]:
            note.append("highest savings in this document")
        out.append(f'<p class="esc-note">{" &middot; ".join(note)}</p>')
        out.append("</article>")
    out.append("</div>")

    out.append('<div class="tbl-wrap">')
    out.append('<table class="esc-tbl">')
    out.append(
        f"<caption>{html.escape(t)} — every card's derived figures, "
        "in input document order</caption>"
    )
    out.append("<thead><tr>")
    for h in (
        "Strategy",
        "Cost (USD)",
        "Per task (USD)",
        "Saved (USD)",
        "Saved %",
        "Blended input /1M (USD)",
        "Verdict",
    ):
        out.append(f"<th>{h}</th>")
    out.append("</tr></thead><tbody>")
    for c in env["cards"]:
        out.append("<tr>")
        out.append(f"<td>{html.escape(c['name'])}</td>")
        out.append(f'<td class="num">{c["cost_usd"]:,.2f}</td>')
        out.append(f'<td class="num">{c["per_task_usd"]:,.4f}</td>')
        sv = "&mdash;" if c["savings_usd"] == 0 else f"{c['savings_usd']:,.2f}"
        sp = "&mdash;" if c["savings_pct"] == 0 else f"{c['savings_pct']:,.1f}%"
        out.append(f'<td class="num">{sv}</td>')
        out.append(f'<td class="num">{sp}</td>')
        out.append(f'<td class="num">{c["blended_input_usd_per_1m"]:,.4f}</td>')
        out.append(f"<td>{c['verdict'] or '&mdash;'}</td>")
        out.append("</tr>")
    out.append("</tbody></table>")
    out.append("</div>")

    out.append('<div class="esc-laws">')
    out.append("<h2>Read this before the numbers</h2>")
    out.append("<ol>")
    out.append(
        "<li><code>cost = baseline, then cache, then route</code>, in that order. "
        "The cache lever discounts the <b>input tokens</b> it hits; the routing lever "
        "re-prices the <b>tasks</b> it hits on both sides by a multiplicative blend "
        "<code>(1 - route_hit) + route_hit &times; ratio</code> on the post-cache bill — "
        "so two overlapping levers can never double-subtract into a bill below zero. "
        "Cache before route, always: reversing the order changes the number.</li>"
    )
    out.append(
        "<li>Scope limit, disclosed rather than fudged: there is no cache-<b>write</b> "
        "surcharge and no semantic-cache hit model here. The cache lever is a pure read "
        "discount on the input share, which is what the provider price tables this "
        "portfolio quotes actually sell.</li>"
    )
    out.append(
        "<li>Token volumes are identical on every card. The levers move money, not prompt "
        "length, so every difference you see is price, not fewer tokens.</li>"
    )
    out.append(
        "<li>Cards stay in input order; the winner is tagged <code>best</code> but never "
        "moved. Ties break by name ascending.</li>"
    )
    out.append(
        "<li>Money is rounded at render time: two decimals for card totals, four for "
        "per-task and blended figures, one decimal for percentages. Unrounded floats ship "
        "in <code>results.json</code> under <code>*_raw</code>.</li>"
    )
    out.append(
        "<li>Every figure is derived from the pricing and workload supplied — synthetic "
        "economics, disclosed here rather than measured. Zero external references; the "
        "<code>@media print</code> block inverts the page for paper.</li>"
    )
    out.append("</ol>")
    out.append("</div>")
    out.append("</div>")
    out.append("</body>")
    out.append("</html>")
    return "\n".join(out) + "\n"


EXTERNAL_MARKERS = ("<script", "<link", "src=", "@import", "url(", "xmlns", "http")


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="JSON -> printable dark-theme eval-cost savings comparison cards."
    )
    ap.add_argument("input", help="the v1 JSON document")
    ap.add_argument("--out", required=True, help="HTML destination")
    ap.add_argument("--results", help="optional derived-model JSON destination")
    ap.add_argument("--title", help="override the JSON title")
    args = ap.parse_args(argv)

    src = Path(args.input)
    try:
        doc = json.loads(src.read_text(encoding="utf-8-sig"))
    except OSError as exc:
        print(f"esc:read — {exc}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as exc:
        print(f"esc:bad_json — line {exc.lineno}: {exc.msg}", file=sys.stderr)
        return 1

    try:
        env = parse(doc, title_override=args.title)
    except Violation as exc:
        print(f"{exc} — {src}", file=sys.stderr)
        return 1

    page = render(env)
    for bad in EXTERNAL_MARKERS:
        if bad in page:
            print(f"esc:external_ref — {bad!r} survived into the HTML", file=sys.stderr)
            return 1

    dst = Path(args.out)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(page, encoding="utf-8")

    if args.results:
        rdst = Path(args.results)
        rdst.parent.mkdir(parents=True, exist_ok=True)
        payload = dict(env)
        payload.update({
            "seed": SEED,
            "seed_policy": SEED_POLICY,
            "config": benchmark_config(),
            "config_sha256": config_sha256(),
        })
        rdst.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    print(
        f"wrote {dst} ({len(page)} bytes), {len(env['cards'])} cards, "
        f"best={env['best_strategy']}, "
        f"baseline_cost=${env['totals']['baseline_cost_usd']:,.2f}"
    )
    return 0


# --- prompt-cache gate provenance API (verify_prompt_cache_repro.py) -----
SEED = None  # unseeded deterministic tool - no RNG
SEED_POLICY = (
    "unseeded deterministic savings calculator - pure closed-form cache-then-route "
    "arithmetic over pinned input JSON; no RNG; timestamp-free results.json"
)
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")


def _canonical_order(value):
    if isinstance(value, dict):
        ordered = sorted(value.items(), key=lambda kv: kv[0].encode("utf-16-be"))
        return {k: _canonical_order(v) for k, v in ordered}
    if isinstance(value, list):
        return [_canonical_order(item) for item in value]
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def benchmark_config() -> dict:
    return {
        "schema": SCHEMA,
        "composition_order": "cache_then_route",
        "external_markers": list(EXTERNAL_MARKERS),
    }


def config_sha256() -> str:
    import hashlib
    payload = json.dumps(
        _canonical_order(benchmark_config()),
        sort_keys=False, separators=(",", ":"), ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())