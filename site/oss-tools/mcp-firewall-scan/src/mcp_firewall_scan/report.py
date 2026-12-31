"""Zero-CDN interactive HTML audit report.

Everything is inlined: one `<style>` block, one `<script>` block, no font, no
icon set, no analytics, no remote fetch. The file opens offline from a USB stick
and renders identically on a locked-down CI box.
"""

from __future__ import annotations

import html
import json
from typing import Any, Dict, List

from .model import SEVERITY_ORDER, Finding, ScanReport

STYLE = """
:root{color-scheme:dark;--bg:#0b0d12;--panel:#131824;--line:#232b3d;--fg:#e8ecf4;--mut:#93a0b8;
--critical:#ff5d73;--high:#f7864b;--medium:#f7b955;--low:#3ad6f2;--info:#8b96ad;--ok:#3ee0a8}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace}
.wrap{max-width:1100px;margin:0 auto;padding:24px 16px 64px}
h1{font-size:20px;margin:0 0 4px}
.sub{color:var(--mut);font-size:12px;margin-bottom:20px}
.decision{display:inline-block;padding:6px 14px;border-radius:999px;font-weight:700;letter-spacing:.08em;text-transform:uppercase}
.decision.pass{background:rgba(62,224,168,.14);color:var(--ok);border:1px solid var(--ok)}
.decision.warn{background:rgba(247,185,85,.14);color:var(--medium);border:1px solid var(--medium)}
.decision.block{background:rgba(255,93,115,.14);color:var(--critical);border:1px solid var(--critical)}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:10px;margin:18px 0}
.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.card b{display:block;font-size:22px}
.card span{color:var(--mut);font-size:11px;text-transform:uppercase;letter-spacing:.06em}
.bar{display:flex;flex-wrap:wrap;gap:6px;margin:14px 0}
.chip{background:var(--panel);border:1px solid var(--line);color:var(--mut);border-radius:999px;padding:4px 12px;cursor:pointer;font:inherit;font-size:12px}
.chip[aria-pressed=true]{border-color:var(--ok);color:var(--ok)}
input[type=search]{width:100%;background:var(--panel);border:1px solid var(--line);color:var(--fg);border-radius:8px;padding:8px 12px;font:inherit;margin:8px 0 16px}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--mut);font-size:11px;text-transform:uppercase;letter-spacing:.06em}
.sev{font-weight:700}
.sev.critical{color:var(--critical)}.sev.high{color:var(--high)}.sev.medium{color:var(--medium)}
.sev.low{color:var(--low)}.sev.info{color:var(--info)}
details{background:var(--panel);border:1px solid var(--line);border-radius:10px;margin:8px 0;overflow:hidden}
summary{cursor:pointer;padding:10px 12px;display:flex;gap:10px;align-items:baseline;flex-wrap:wrap}
summary .msg{color:var(--fg)}
summary .meta{color:var(--mut);font-size:12px;margin-left:auto}
.body{padding:0 12px 12px;color:var(--mut);font-size:13px}
.body code{color:var(--fg);word-break:break-word}
.pill{border:1px solid var(--line);border-radius:6px;padding:1px 6px;font-size:11px;color:var(--mut)}
.v.pass{color:var(--ok)}.v.warn{color:var(--medium)}.v.block{color:var(--critical)}
footer{color:var(--mut);font-size:11px;margin-top:28px}
"""

SCRIPT = """
(function(){
  var chips=document.querySelectorAll('.chip');
  var input=document.getElementById('q');
  var rows=[].slice.call(document.querySelectorAll('[data-row]'));
  var state={sev:'',det:''};
  function apply(){
    var q=(input.value||'').toLowerCase();
    var shown=0;
    rows.forEach(function(r){
      var okSev=!state.sev||r.getAttribute('data-sev')===state.sev;
      var okDet=!state.det||r.getAttribute('data-det')===state.det;
      var okQ=!q||r.getAttribute('data-text').indexOf(q)>=0;
      var vis=okSev&&okDet&&okQ;
      r.style.display=vis?'':'none';
      if(vis)shown++;
    });
    document.getElementById('shown').textContent=shown;
  }
  chips.forEach(function(c){
    c.addEventListener('click',function(){
      var kind=c.getAttribute('data-kind'),val=c.getAttribute('data-val');
      state[kind]=state[kind]===val?'':val;
      chips.forEach(function(o){
        if(o.getAttribute('data-kind')===kind)o.setAttribute('aria-pressed',o===c&&state[kind]?'true':'false');
      });
      apply();
    });
  });
  input.addEventListener('input',apply);
  apply();
})();
"""


def _sev_class(severity: str) -> str:
    return severity if severity in SEVERITY_ORDER else "info"


def render_html(report: ScanReport) -> str:
    findings: List[Finding] = report.sorted_findings()
    counts = report.counts
    detectors = sorted({f.detector for f in findings})
    parts: List[str] = []
    parts.append("<!doctype html>")
    parts.append('<html lang="en"><head><meta charset="utf-8">')
    parts.append('<meta name="viewport" content="width=device-width,initial-scale=1">')
    parts.append(f"<title>mcp-firewall-scan — {html.escape(report.source)}</title>")
    parts.append(f"<style>{STYLE}</style></head><body><div class=wrap>")
    parts.append("<h1>mcp-firewall-scan audit</h1>")
    parts.append(
        '<div class=sub>source {src} &middot; {n} tools &middot; scanner v{ver} &middot; {ts}</div>'.format(
            src=html.escape(report.source),
            n=report.tool_count,
            ver=html.escape(report.scanner_version or "dev"),
            ts=html.escape(report.scanned_at or "unknown"),
        )
    )
    parts.append(f'<div class="decision {report.decision}">{report.decision}</div>')

    parts.append('<div class=cards>')
    for sev in SEVERITY_ORDER:
        parts.append(f'<div class=card><b>{counts[sev]}</b><span>{sev}</span></div>')
    parts.append(f'<div class=card><b>{report.score}</b><span>risk score</span></div>')
    parts.append('</div>')

    parts.append("<div class=bar>")
    for sev in SEVERITY_ORDER:
        parts.append(
            f'<button class=chip type=button data-kind=sev data-val="{sev}" aria-pressed=false>{sev}</button>'
        )
    for det in detectors:
        parts.append(
            f'<button class=chip type=button data-kind=det data-val="{html.escape(det)}" aria-pressed=false>{html.escape(det)}</button>'
        )
    parts.append(f'<span class=pill>showing <span id=shown>0</span> / {len(findings)} findings</span>')
    parts.append("</div>")
    parts.append('<input id=q type=search placeholder="filter by tool, rule, or message…">')

    parts.append("<h2>Findings</h2>")
    if not findings:
        parts.append("<p>No findings. Every tool passed the firewall.</p>")
    for f in findings:
        text = html.escape(f"{f.tool} {f.rule_id} {f.detector} {f.message} {f.evidence}".lower())
        parts.append(f'<details data-row data-sev="{f.severity}" data-det="{html.escape(f.detector)}" data-text="{text}">')
        parts.append(
            "<summary><span class='sev {cls}'>{sev}</span><span class=pill>{rule}</span>"
            "<span class=msg>{msg}</span><span class=meta>{tool} &middot; {det}</span></summary>".format(
                cls=_sev_class(f.severity),
                sev=f.severity,
                rule=html.escape(f.rule_id),
                msg=html.escape(f.message),
                tool=html.escape(f.tool),
                det=html.escape(f.detector),
            )
        )
        parts.append("<div class=body>")
        if f.field_path:
            parts.append(f"<div>field: <code>{html.escape(f.field_path)}</code></div>")
        if f.evidence:
            parts.append(f"<div>evidence: <code>{html.escape(f.evidence)}</code></div>")
        if f.remediation:
            parts.append(f"<div>fix: <code>{html.escape(f.remediation)}</code></div>")
        parts.append("</div></details>")

    parts.append("<h2>Pass / block trace</h2>")
    parts.append("<table><thead><tr><th>tool</th><th>verdict</th><th>rules</th></tr></thead><tbody>")
    for row in report.trace():
        parts.append(
            "<tr><td>{tool}</td><td class='v {v}'>{v}</td><td>{rules}</td></tr>".format(
                tool=html.escape(row["tool"]),
                v=row["verdict"],
                rules=", ".join(html.escape(r) for r in row["rules"]) or "&mdash;",
            )
        )
    parts.append("</tbody></table>")

    if report.drift:
        parts.append("<h2>Rug-pull drift</h2>")
        parts.append(
            "<pre style='white-space:pre-wrap;color:var(--mut);font-size:12px'>{}</pre>".format(
                html.escape(json.dumps(report.drift, indent=2, sort_keys=True, allow_nan=False))
            )
        )

    parts.append(
        "<footer>Generated by mcp-firewall-scan v{ver} &middot; self-contained: no CDN, no fonts, no network.</footer>".format(
            ver=html.escape(report.scanner_version or "dev")
        )
    )
    parts.append(f"<script>{SCRIPT}</script></div></body></html>")
    return "".join(parts)


def render_json(report: ScanReport) -> str:
    return json.dumps(report.summary(), indent=2, sort_keys=True, allow_nan=False)


def summary_dict(report: ScanReport) -> Dict[str, Any]:
    return report.summary()
