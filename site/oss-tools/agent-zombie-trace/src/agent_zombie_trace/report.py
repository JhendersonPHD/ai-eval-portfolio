"""Zero-CDN HTML span-waterfall report + JSON summary twin.

The HTML is a single self-contained file: inline CSS, inline JS, no ``<link>``,
no remote ``src``/``href``, no ``@import``, no web fonts, no analytics. It
opens from disk with the network unplugged. Interactivity is inline JS only:
filter chips (all / zombies / retries) and click-to-expand span detail rows.
"""

from __future__ import annotations

import html
import json
from typing import Dict

from .detect import span_families
from .model import (
    FAMILY_ZOMBIE,
    AnalysisReport,
    TraceSummary,
)

_VERDICT_COLORS = {
    "clean": ("#0a7a3d", "#e7f6ec"),
    "retry": ("#9a6700", "#fff4d6"),
    "zombie": ("#b02a37", "#fdecee"),
}

_CSS = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
body { margin: 0; padding: 24px; background: #f6f7f9; color: #1c1e21;
  font-family: system-ui, -apple-system, "Segoe UI", sans-serif; }
header.card { background: #fff; border: 1px solid #d8dbe0; border-radius: 10px;
  padding: 16px 20px; margin-bottom: 20px; }
h1 { font-size: 20px; margin: 0 0 8px; }
h2 { font-size: 15px; margin: 0; }
.banner { display: inline-block; padding: 4px 12px; border-radius: 999px;
  font-weight: 700; font-size: 13px; letter-spacing: .04em; }
.cards { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 12px; }
.stat { background: #f1f3f5; border: 1px solid #d8dbe0; border-radius: 8px;
  padding: 8px 12px; min-width: 120px; }
.stat b { display: block; font-size: 18px; }
.stat span { font-size: 11px; color: #55595e; text-transform: uppercase;
  letter-spacing: .05em; }
.filters { margin-top: 12px; }
.filters button { border: 1px solid #c3c7cd; background: #fff; border-radius: 999px;
  padding: 4px 14px; margin-right: 6px; cursor: pointer; font-size: 13px;
  min-height: 44px; min-width: 44px; }
.filters button:hover { background: #eef0f3; }
section.trace { background: #fff; border: 1px solid #d8dbe0; border-radius: 10px;
  padding: 14px 18px; margin-bottom: 16px; }
.trace-head { display: flex; align-items: center; gap: 10px; margin-bottom: 10px; }
.run-note { font-size: 13px; margin: 4px 0; padding: 6px 10px; border-radius: 6px; }
.run-note.zombie { background: #fdecee; border: 1px solid #f2b8bf; }
.run-note.retry { background: #fff4d6; border: 1px solid #e8d49a; }
.row { border-bottom: 1px solid #eef0f3; padding: 3px 0; cursor: pointer; }
.row:hover { background: #f8f9fb; }
.row[hidden] { display: none; }
.rowline { display: flex; align-items: center; gap: 8px; font-size: 13px; }
.rowline .label { width: 220px; flex: none; overflow: hidden; text-overflow: ellipsis;
  white-space: nowrap; font-family: ui-monospace, monospace; }
.track { position: relative; flex: 1; height: 14px; background: #f1f3f5;
  border-radius: 4px; overflow: hidden; }
.bar { position: absolute; top: 0; bottom: 0; border-radius: 4px; min-width: 3px; }
.bar.zombie { background: #b02a37; }
.bar.retry { background: #9a6700; }
.bar.ok { background: #0a7a3d; }
.rowline .meta { width: 190px; flex: none; color: #55595e; font-size: 12px; }
.detail { padding: 6px 0 6px 228px; }
.detail pre { margin: 0; background: #f6f7f9; border: 1px solid #e3e6ea;
  border-radius: 6px; padding: 8px; font-size: 12px; overflow-x: auto; }
footer { color: #6b7076; font-size: 12px; margin-top: 16px; }
@media (max-width: 560px) {
  body { padding: 12px; }
  header.card { padding: 12px 14px; }
  section.trace { padding: 12px; }
  .rowline { flex-wrap: wrap; }
  .rowline .label { width: auto; flex: 1 1 40%; min-width: 0; }
  .rowline .meta { width: auto; flex: 1 1 auto; order: 2; text-align: right; }
  .track { flex: 1 1 100%; order: 3; }
  .detail { padding-left: 0; }
  .detail pre { white-space: pre-wrap; overflow-wrap: anywhere; }
  .filters button { margin-bottom: 6px; }
}
"""

_JS = """
(function () {
  var rows = Array.prototype.slice.call(document.querySelectorAll(".row"));
  function apply(filter) {
    rows.forEach(function (row) {
      var fam = row.getAttribute("data-family");
      row.hidden = filter !== "all" && fam !== filter;
    });
  }
  Array.prototype.slice.call(document.querySelectorAll("[data-filter]")).forEach(
    function (button) {
      button.addEventListener("click", function () {
        apply(button.getAttribute("data-filter"));
      });
    }
  );
  rows.forEach(function (row) {
    row.addEventListener("click", function () {
      var detail = row.querySelector(".detail");
      if (detail) detail.hidden = !detail.hidden;
    });
  });
})();
"""


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _fmt_run(run) -> str:
    parent = run.parent_span_id if run.parent_span_id is not None else "(root)"
    label = "SILENT ZOMBIE LOOP" if run.family == FAMILY_ZOMBIE else "RETRY LOOP"
    return (
        f'<p class="run-note {run.family}"><b>{label}</b>: <code>{_esc(run.name)}</code>'
        f" x{run.length} under parent <code>{_esc(parent)}</code> —"
        f" wasted {_fmt_int(run.wasted_tokens)} tokens"
        f" ({'all OK, zero output' if run.all_ok else 'mixed status/output'})</p>"
    )


def _fmt_int(value: int) -> str:
    return f"{value:,}"


def _trace_section(trace: TraceSummary, spans, families: Dict[str, str]) -> str:
    color, tint = _VERDICT_COLORS[trace.verdict]
    window0 = min(s.start_ms for s in spans)
    ends = [s.end_ms if s.end_ms is not None else s.start_ms for s in spans]
    window1 = max(ends) if ends else window0
    window = max(window1 - window0, 1)

    run_notes = "".join(_fmt_run(r) for r in trace.runs) or (
        '<p class="run-note ok" style="background:#e7f6ec;border:1px solid #b7e0c5;">'
        "No loop runs — every sibling set is distinct or shorter than the loop floor.</p>"
    )

    rows = []
    for span in spans:
        family = families.get(span.span_id, "ok")
        left = (span.start_ms - window0) / window * 100.0
        width = max(span.duration_ms / window * 100.0, 0.75)
        detail = json.dumps(
            {
                "span_id": span.span_id,
                "parent_span_id": span.parent_span_id,
                "name": span.name,
                "status": span.status,
                "service": span.service,
                "start_ms": span.start_ms,
                "end_ms": span.end_ms,
                "input_tokens": span.input_tokens,
                "output_tokens": span.output_tokens,
            },
            sort_keys=True,
            allow_nan=False,
        )
        rows.append(
            f'<div class="row" data-family="{family}" data-trace="{_esc(trace.trace_id)}">'
            f'<div class="rowline">'
            f'<span class="label">{_esc(span.name)}</span>'
            f'<span class="track"><span class="bar {family}"'
            f' style="left:{left:.2f}%;width:{width:.2f}%"></span></span>'
            f'<span class="meta">{_esc(span.status)} &middot; {_fmt_int(span.tokens)} tok'
            f' &middot; {_fmt_int(span.duration_ms)} ms</span>'
            f"</div>"
            f'<div class="detail" hidden><pre>{_esc(detail)}</pre></div>'
            f"</div>"
        )

    return (
        f'<section class="trace" data-verdict="{trace.verdict}">'
        f'<div class="trace-head">'
        f'<span class="banner" style="color:{color};background:{tint};">'
        f"{trace.verdict.upper()}</span>"
        f"<h2>trace <code>{_esc(trace.trace_id)}</code></h2>"
        f"<span>tokens in {_fmt_int(trace.tokens_in)} &middot; out"
        f" {_fmt_int(trace.tokens_out)} &middot; wasted {_fmt_int(trace.wasted_tokens)}</span>"
        f"</div>{run_notes}{''.join(rows)}</section>"
    )


def render_html(report: AnalysisReport, spans, title: str = "agent-zombie-trace") -> str:
    """Render the self-contained interactive span-waterfall HTML report.

    ``spans`` is the span list the report was analyzed from (needed for the
    waterfall rows); the report carries the verdicts and totals.
    """
    color, tint = _VERDICT_COLORS[report.verdict]
    families = span_families(report)
    by_trace: Dict[str, list] = {}
    for span in spans:
        by_trace.setdefault(span.trace_id, []).append(span)
    ordered = [t for t in report.traces if by_trace.get(t.trace_id)]

    sections = "".join(
        _trace_section(t, sorted(by_trace[t.trace_id], key=lambda s: (s.start_ms, s.span_id)), families)
        for t in ordered
    )

    cards = "".join(
        f'<div class="stat"><b>{_fmt_int(value)}</b><span>{label}</span></div>'
        for label, value in (
            ("spans", report.span_count),
            ("tokens in", report.tokens_in),
            ("tokens out", report.tokens_out),
            ("wasted tokens", report.wasted_tokens),
            ("zombie runs", report.zombie_runs),
            ("retry runs", report.retry_runs),
        )
    )

    return (
        "<!doctype html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{_esc(title)}</title>\n<style>{_CSS}</style>\n</head>\n<body>\n"
        '<header class="card">\n'
        f'<h1><span class="banner" style="color:{color};background:{tint};">'
        f'{report.verdict.upper()}</span> {_esc(title)}</h1>\n'
        f"<p>OpenTelemetry agent-trace loop audit — silent-zombie loops, retry loops,"
        " zero-delta token burn. Single file, zero CDN, works offline.</p>\n"
        f'<div class="cards">{cards}</div>\n'
        '<nav class="filters" aria-label="Filter spans by run family">'
        '<button type="button" data-filter="all">All spans</button>'
        '<button type="button" data-filter="zombie">Zombies</button>'
        '<button type="button" data-filter="retry">Retries</button>'
        "</nav>\n</header>\n<main>\n"
        f"{sections}\n</main>\n"
        "<footer>agent-zombie-trace — loop floor >= 3 consecutive same-name siblings;"
        " zombie = all OK + zero output. Filter chips and row details are inline JS.</footer>\n"
        f"<script>{_JS}</script>\n</body>\n</html>\n"
    )


def render_json(report: AnalysisReport, spans) -> str:
    """Deterministic JSON twin of the HTML report."""
    families = span_families(report)
    by_trace: Dict[str, list] = {}
    for span in spans:
        by_trace.setdefault(span.trace_id, []).append(span)
    traces = []
    for trace in report.traces:
        traces.append(
            {
                "trace_id": trace.trace_id,
                "verdict": trace.verdict,
                "tokens_in": trace.tokens_in,
                "tokens_out": trace.tokens_out,
                "wasted_tokens": trace.wasted_tokens,
                "runs": [
                    {
                        "name": run.name,
                        "parent_span_id": run.parent_span_id,
                        "family": run.family,
                        "length": run.length,
                        "wasted_tokens": run.wasted_tokens,
                        "all_ok": run.all_ok,
                        "span_ids": list(run.span_ids),
                    }
                    for run in trace.runs
                ],
                "spans": [
                    {
                        "span_id": s.span_id,
                        "name": s.name,
                        "status": s.status,
                        "family": families.get(s.span_id, "ok"),
                        "input_tokens": s.input_tokens,
                        "output_tokens": s.output_tokens,
                    }
                    for s in sorted(by_trace.get(trace.trace_id, []), key=lambda s: (s.start_ms, s.span_id))
                ],
            }
        )
    doc = {
        "schema": report.schema,
        "verdict": report.verdict,
        "exit_code": report.exit_code,
        "totals": {
            "spans": report.span_count,
            "tokens_in": report.tokens_in,
            "tokens_out": report.tokens_out,
            "wasted_tokens": report.wasted_tokens,
            "zombie_runs": report.zombie_runs,
            "retry_runs": report.retry_runs,
        },
        "traces": traces,
    }
    return json.dumps(doc, indent=2, allow_nan=False) + "\n"
