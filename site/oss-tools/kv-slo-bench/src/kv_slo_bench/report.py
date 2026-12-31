"""Report assembly and zero-CDN interactive HTML rendering."""

from __future__ import annotations

import html as html_mod
import json
import re
from typing import Any, Dict, List, Optional

from .metrics import enrich, prefix_buckets, prefix_degraded, summarize
from .model import ParsedTrace, SCHEMA, SloConfig

_RFC1918_RE = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|192\.168\.\d{1,3}\.\d{1,3}"
    r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}"
    r"|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3})\b"
)


def scrub_lan(text: str) -> str:
    """Replace RFC1918 (and CGNAT 100.64/10) IPv4 literals with ``[lan-host]``."""
    return _RFC1918_RE.sub("[lan-host]", text)


def build_report(parsed: ParsedTrace, cfg: SloConfig, source: str = "") -> Dict[str, Any]:
    """Deterministic report dict: rows sorted by (host, request_id), hosts ASC."""
    enriched: List[Dict[str, Any]] = []
    for row in parsed.rows:
        derived = enrich(row, cfg)
        derived["host"] = scrub_lan(derived["host"])
        enriched.append(derived)
    enriched.sort(key=lambda d: (d["host"], d["request_id"]))

    ttfts = [d["ttft_ms"] for d in enriched]
    tpots = [d["tpot_ms"] for d in enriched if d["tpot_ms"] is not None]
    buckets = prefix_buckets(parsed.rows, k=4)
    degraded = prefix_degraded(buckets)

    ttft_viols = [d for d in enriched if d["ttft_violation"]]
    tpot_viols = [d for d in enriched if d["tpot_violation"]]
    warns = [d for d in enriched if d["pressure_warning"]]

    if ttft_viols or tpot_viols:
        verdict = "VIOLATED"
    elif warns or degraded:
        verdict = "DEGRADED"
    else:
        verdict = "OK"

    hosts: List[Dict[str, Any]] = []
    for name in sorted({d["host"] for d in enriched}):
        hrows = [d for d in enriched if d["host"] == name]
        ts = [d["tpot_ms"] for d in hrows if d["tpot_ms"] is not None]
        hosts.append(
            {
                "host": name,
                "requests": len(hrows),
                "ttft_mean_ms": round(sum(d["ttft_ms"] for d in hrows) / len(hrows), 1),
                "tpot_mean_ms": round(sum(ts) / len(ts), 1) if ts else None,
                "ttft_violations": sum(1 for d in hrows if d["ttft_violation"]),
                "tpot_violations": sum(1 for d in hrows if d["tpot_violation"]),
                "pressure_warnings": sum(1 for d in hrows if d["pressure_warning"]),
            }
        )

    violations: List[Dict[str, Any]] = []
    for d in sorted(enriched, key=lambda x: x["request_id"]):
        if d["ttft_violation"]:
            violations.append(
                {
                    "request_id": d["request_id"],
                    "host": d["host"],
                    "kind": "ttft",
                    "value": d["ttft_ms"],
                    "slo": cfg.ttft_slo_ms,
                }
            )
        if d["tpot_violation"]:
            violations.append(
                {
                    "request_id": d["request_id"],
                    "host": d["host"],
                    "kind": "tpot",
                    "value": d["tpot_ms"],
                    "slo": cfg.tpot_slo_ms,
                }
            )

    return {
        "schema": SCHEMA,
        "source": scrub_lan(str(source)),
        "slo": {
            "ttft_slo_ms": cfg.ttft_slo_ms,
            "tpot_slo_ms": cfg.tpot_slo_ms,
            "pressure_warn_pct": cfg.pressure_warn_pct,
        },
        "verdict": verdict,
        "summary": {
            "requests": len(enriched),
            "rejected": len(parsed.zoo),
            "blank_lines": parsed.blank_lines,
            "ttft_ms": summarize(ttfts),
            "tpot_ms": summarize(tpots),
            "ttft_violations": len(ttft_viols),
            "tpot_violations": len(tpot_viols),
            "pressure_warnings": len(warns),
            "prefix_degraded": degraded,
        },
        "hosts": hosts,
        "prefix_buckets": buckets,
        "rows": enriched,
        "rows_rejected": [{"line": line_no, "reason": reason} for line_no, reason in parsed.zoo],
        "violations": violations,
    }


_CSS = """
body{font-family:system-ui,sans-serif;margin:2rem auto;max-width:1100px;color:#1a1a2e;background:#f7f7fb}
h1{font-size:1.5rem}h2{font-size:1.1rem;margin-top:2rem}
.badge{padding:.15rem .6rem;border-radius:999px;font-size:.85rem;color:#fff}
.v-ok{background:#2e7d32}.v-degraded{background:#ef6c00}.v-violated{background:#c62828}
table{border-collapse:collapse;width:100%;background:#fff;font-size:.85rem}
th,td{border:1px solid #d8d8e4;padding:.3rem .5rem;text-align:left}
th{cursor:pointer;background:#ececf4;user-select:none}
tr.viol td{background:#fdecea}tr.warn td{background:#fff4e5}
.cards{display:flex;flex-wrap:wrap;gap:.75rem}
.card{background:#fff;border:1px solid #d8d8e4;border-radius:8px;padding:.6rem .9rem;min-width:180px}
.card b{display:block;font-size:1.2rem}
.meta{color:#555}
.chart{width:100%;height:auto;background:#fff;border:1px solid #d8d8e4;border-radius:8px}
.bar{fill:#4a6fa5}.bar.warn{fill:#ef6c00}.bar.viol{fill:#c62828}
.axis{stroke:#888;stroke-width:1}
.slo{stroke:#c62828;stroke-width:1.5;stroke-dasharray:6 4}
.slo-label{fill:#c62828;font-size:11px}
.xlab{fill:#444;font-size:9px}
footer{margin-top:2rem;color:#777;font-size:.8rem}
"""

_JS = """
document.querySelectorAll("table.sortable th").forEach(function(th){
  th.addEventListener("click",function(){
    var table=th.closest("table");var tbody=table.tBodies[0];
    var idx=th.cellIndex;var numeric=th.getAttribute("data-numeric")==="1";
    var dir=th.getAttribute("data-dir")==="asc"?-1:1;
    var rows=Array.prototype.slice.call(tbody.rows);
    rows.sort(function(a,b){
      var x=a.cells[idx].getAttribute("data-v")||a.cells[idx].textContent;
      var y=b.cells[idx].getAttribute("data-v")||b.cells[idx].textContent;
      if(numeric){x=parseFloat(x);y=parseFloat(y);}
      if(x<y)return -dir;if(x>y)return dir;return 0;
    });
    rows.forEach(function(r){tbody.appendChild(r);});
    th.setAttribute("data-dir",dir===1?"asc":"desc");
  });
});
"""


def _fmt(value: Any) -> str:
    if value is None:
        return "-"
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def _num(value: Any) -> str:
    return "" if value is None else repr(float(value))


def render_html(report: Dict[str, Any]) -> str:
    """Self-contained interactive HTML: inline CSS/JS, SVG chart, zero CDN."""
    e = html_mod.escape
    slo = report["slo"]
    summary = report["summary"]
    verdict = report["verdict"]
    out: List[str] = []
    ap = out.append

    ap("<!DOCTYPE html>")
    ap('<html lang="en"><head><meta charset="utf-8">')
    ap('<meta name="viewport" content="width=device-width, initial-scale=1">')
    ap("<title>kv-slo-bench report</title>")
    ap("<style>" + _CSS + "</style></head><body><main>")
    ap(
        '<h1>kv-slo-bench <span class="badge v-%s">%s</span></h1>'
        % (verdict.lower(), e(verdict))
    )
    ap(
        '<p class="meta">source: %s &middot; schema %s &middot; %d requests &middot; '
        "%d rejected &middot; %d blank lines &middot; SLO: ttft &lt;= %s ms, "
        "tpot &lt;= %s ms, pressure warn &gt;= %s%%</p>"
        % (
            e(report["source"]),
            e(report["schema"]),
            summary["requests"],
            summary["rejected"],
            summary["blank_lines"],
            e(_fmt(slo["ttft_slo_ms"])),
            e(_fmt(slo["tpot_slo_ms"])),
            e(_fmt(slo["pressure_warn_pct"])),
        )
    )

    ttft_stats = summary["ttft_ms"]
    tpot_stats = summary["tpot_ms"]
    ap('<div class="cards">')
    for label, stats in (("TTFT ms", ttft_stats), ("TPOT ms", tpot_stats)):
        ap('<div class="card">%s<p>n=%s &middot; mean=%s &middot; p50=%s</p>'
           "<p>p95=%s &middot; p99=%s &middot; max=%s</p></div>"
           % (
               e(label),
               e(_fmt(stats["n"])),
               e(_fmt(stats["mean"])),
               e(_fmt(stats["p50"])),
               e(_fmt(stats["p95"])),
               e(_fmt(stats["p99"])),
               e(_fmt(stats["max"])),
           ))
    ap('<div class="card">SLO breaches<p>ttft=%s &middot; tpot=%s</p>'
       "<p>pressure warns=%s &middot; prefix degraded=%s</p></div>"
       % (
           e(_fmt(summary["ttft_violations"])),
           e(_fmt(summary["tpot_violations"])),
           e(_fmt(summary["pressure_warnings"])),
           e(_fmt(summary["prefix_degraded"])),
       ))
    ap("</div>")

    ap("<h2>Hosts (click a header to sort)</h2>")
    ap('<table class="sortable"><thead><tr>'
       "<th>host</th><th data-numeric=\"1\">requests</th>"
       "<th data-numeric=\"1\">ttft mean ms</th><th data-numeric=\"1\">tpot mean ms</th>"
       "<th data-numeric=\"1\">ttft viol</th><th data-numeric=\"1\">tpot viol</th>"
       "<th data-numeric=\"1\">pressure warn</th></tr></thead><tbody>")
    for h in report["hosts"]:
        ap(
            "<tr><td>%s</td>"
            '<td data-v="%s">%s</td><td data-v="%s">%s</td><td data-v="%s">%s</td>'
            '<td data-v="%s">%s</td><td data-v="%s">%s</td><td data-v="%s">%s</td></tr>'
            % (
                e(h["host"]),
                _num(h["requests"]), e(_fmt(h["requests"])),
                _num(h["ttft_mean_ms"]), e(_fmt(h["ttft_mean_ms"])),
                _num(h["tpot_mean_ms"]), e(_fmt(h["tpot_mean_ms"])),
                _num(h["ttft_violations"]), e(_fmt(h["ttft_violations"])),
                _num(h["tpot_violations"]), e(_fmt(h["tpot_violations"])),
                _num(h["pressure_warnings"]), e(_fmt(h["pressure_warnings"])),
            )
        )
    ap("</tbody></table>")

    ap("<h2>Prefix-hit buckets</h2>")
    ap('<table><thead><tr><th>bucket</th><th data-numeric="1">requests</th>'
       '<th data-numeric="1">mean hit rate</th></tr></thead><tbody>')
    for b in report["prefix_buckets"]:
        ap(
            "<tr><td>%s</td><td data-v=\"%s\">%s</td><td data-v=\"%s\">%s</td></tr>"
            % (
                e(_fmt(b["bucket"])),
                _num(b["requests"]), e(_fmt(b["requests"])),
                _num(b["mean_hit_rate"]), e(_fmt(b["mean_hit_rate"])),
            )
        )
    ap("</tbody></table>")

    ap("<h2>TTFT per request (dashed line = SLO)</h2>")
    rows = report["rows"]
    ttfts = [d["ttft_ms"] for d in rows]
    mx = max(ttfts + [slo["ttft_slo_ms"], 1.0])
    n = len(rows)
    bw, gap, pad, plot_h = 22, 8, 16, 240
    width = pad * 2 + max(n, 1) * (bw + gap)
    base_y = plot_h + 20
    slo_y = base_y - (slo["ttft_slo_ms"] / mx) * plot_h
    ap(
        '<svg viewBox="0 0 %d %d" class="chart" role="img" '
        'aria-label="TTFT per request">' % (width, base_y + 40)
    )
    ap('<line x1="%d" y1="%d" x2="%d" y2="%d" class="axis"/>'
       % (pad, base_y, width - pad, base_y))
    ap('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" class="slo"/>'
       % (pad, slo_y, width - pad, slo_y))
    ap('<text x="%d" y="%.1f" class="slo-label">SLO %s ms</text>'
       % (width - pad - 110, slo_y - 4, e(_fmt(slo["ttft_slo_ms"]))))
    for i, d in enumerate(rows):
        value = d["ttft_ms"]
        bar_h = (value / mx) * plot_h
        x = pad + i * (bw + gap)
        y = base_y - bar_h
        cls = "bar viol" if d["ttft_violation"] else ("bar warn" if d["pressure_warning"] else "bar")
        tooltip = "%s @ %s: ttft=%s ms%s" % (
            d["request_id"], d["host"], _fmt(value),
            " (SLO breach)" if d["ttft_violation"] else "",
        )
        ap('<rect x="%.1f" y="%.1f" width="%d" height="%.1f" class="%s"><title>%s</title></rect>'
           % (x, y, bw, bar_h, cls, e(tooltip)))
        ap('<text x="%.1f" y="%d" class="xlab" transform="rotate(-60 %.1f %d)">%s</text>'
           % (x + bw / 2, base_y + 10, x + bw / 2, base_y + 10, e(d["request_id"])))
    ap("</svg>")

    ap("<h2>Requests (click a header to sort)</h2>")
    ap('<table class="sortable"><thead><tr>'
       "<th>request</th><th>host</th><th>model</th>"
       "<th data-numeric=\"1\">prompt tok</th><th data-numeric=\"1\">output tok</th>"
       "<th data-numeric=\"1\">cached tok</th><th data-numeric=\"1\">ttft ms</th>"
       "<th data-numeric=\"1\">tpot ms</th><th data-numeric=\"1\">prefix hit</th>"
       "<th data-numeric=\"1\">kv pressure %</th><th>flags</th></tr></thead><tbody>")
    for d in rows:
        flags = []
        if d["ttft_violation"]:
            flags.append("ttft-viol")
        if d["tpot_violation"]:
            flags.append("tpot-viol")
        if d["pressure_warning"]:
            flags.append("pressure-warn")
        row_cls = ""
        if d["ttft_violation"] or d["tpot_violation"]:
            row_cls = ' class="viol"'
        elif d["pressure_warning"]:
            row_cls = ' class="warn"'
        ap(
            "<tr%s><td>%s</td><td>%s</td><td>%s</td>"
            '<td data-v="%s">%s</td><td data-v="%s">%s</td><td data-v="%s">%s</td>'
            '<td data-v="%s">%s</td><td data-v="%s">%s</td><td data-v="%s">%s</td>'
            '<td data-v="%s">%s</td><td>%s</td></tr>'
            % (
                row_cls,
                e(d["request_id"]), e(d["host"]), e(d["model"]),
                _num(d["prompt_tokens"]), e(_fmt(d["prompt_tokens"])),
                _num(d["output_tokens"]), e(_fmt(d["output_tokens"])),
                _num(d["cached_tokens"]), e(_fmt(d["cached_tokens"])),
                _num(d["ttft_ms"]), e(_fmt(d["ttft_ms"])),
                _num(d["tpot_ms"]), e(_fmt(d["tpot_ms"])),
                _num(d["prefix_hit_rate"]), e(_fmt(d["prefix_hit_rate"])),
                _num(d["kv_pressure_pct"]), e(_fmt(d["kv_pressure_pct"])),
                e(", ".join(flags) or "-"),
            )
        )
    ap("</tbody></table>")

    ap("<h2>Rejected rows</h2>")
    if report["rows_rejected"]:
        ap("<ul>")
        for rej in report["rows_rejected"]:
            ap("<li>line %s: %s</li>" % (e(_fmt(rej["line"])), e(rej["reason"])))
        ap("</ul>")
    else:
        ap("<p>none</p>")

    ap("<footer>kv-slo-bench &middot; zero-dependency &middot; deterministic report</footer>")
    ap("<script>" + _JS + "</script>")
    ap("</main></body></html>")
    return "\n".join(out) + "\n"


def report_json(report: Dict[str, Any]) -> str:
    """Stable JSON serialization (sorted keys, 2-space indent)."""
    return json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"