#!/usr/bin/env python3
"""Wave 82 (mm2) — emit the agent-zombie-trace tool-loop + token-burn
flamegraph comparison widget.

SCHEMA ``l3-portfolio/zombie-flamegraph/v1``. Pure stdlib, no deps, no network.

Source of truth is ``site/agent-zombie-trace-waterfall-demo.html`` — the
already-verified agent-zombie-trace fixture report. Every span row there
carries its raw OTel-shaped span JSON in a ``<pre>`` block; this builder
re-reads those spans and re-derives, from nothing but ``span_id`` /
``parent_span_id`` / ``name`` / token counts:

  * the span tree per trace,
  * the loop runs (maximal runs of >= 3 consecutive same-name siblings under
    one parent) and, for each, the burn it accounts for,
  * an icicle layout (root on top, per the flame-graph convention) whose frame
    widths are proportional to subtree token totals.

Nothing is copied from the page's own summary: the derived per-trace totals are
asserted equal to the header figures the demo prints, and the derived loop
membership is asserted equal to the ``data-family`` labels the tool wrote — a
mismatch is a hard failure (rc 2), never a silent rewrite.

Accounting rule (identical to scripts/build_ztb_data.py, so the two islands
cannot drift):

    tokens = input_tokens + output_tokens
    burn   = tokens of spans inside a detected loop run whose output_tokens == 0

Usage:
    python3 scripts/build_ztb_flamegraph.py            # write the artifacts
    python3 scripts/build_ztb_flamegraph.py --check    # rc 1 if anything differs
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEMO = REPO / "site" / "agent-zombie-trace-waterfall-demo.html"
OUT_HTML = REPO / "site" / "ztb-flame.html"
OUT_JS = REPO / "site" / "ztb-flame-data.js"
OUT_JSON = REPO / "site" / "ztb-flame-data.json"
SCHEMA = "l3-portfolio/zombie-flamegraph/v1"
LOOP_FLOOR = 3
LOOP_FAMILIES = ("zombie", "retry")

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


class SourceError(RuntimeError):
    """The demo page could not be parsed into the expected shape."""


def _int(text: str) -> int:
    return int(text.replace(",", ""))


def parse_demo(path: Path = DEMO) -> dict:
    if not path.is_file():
        raise SourceError(f"demo_missing: {path}")
    text = path.read_text(encoding="utf-8")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]

    headers: dict[str, dict] = {}
    for m in TRACE_RE.finditer(text):
        headers[m.group("trace")] = {
            "verdict": m.group("verdict"),
            "tokens_in": _int(m.group("tin")),
            "tokens_out": _int(m.group("tout")),
            "wasted": _int(m.group("wasted")),
        }
    if not headers:
        raise SourceError("no_trace_headers")

    raw: dict[str, list[dict]] = {}
    for m in ROW_RE.finditer(text):
        span = json.loads(html.unescape(m.group("json")))
        span["family"] = m.group("family")
        raw.setdefault(m.group("trace"), []).append(span)
    if not raw:
        raise SourceError("no_span_rows")

    traces = []
    for trace_id, spans in raw.items():
        if trace_id not in headers:
            raise SourceError(f"trace_without_header: {trace_id}")
        traces.append(_build_trace(trace_id, headers[trace_id], spans))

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
        "source_sha256": digest,
        "rule": (
            "burn = input_tokens + output_tokens of spans inside a detected "
            "loop run whose output_tokens == 0"
        ),
        "layout": "icicle: root at depth 0, frame width proportional to subtree tokens",
        "loop_floor": LOOP_FLOOR,
        "loop_floor_rule": (
            f">= {LOOP_FLOOR} consecutive same-name siblings under one parent"
        ),
        "totals": {
            "traces": len(traces),
            "spans": sum(t["spans"] for t in traces),
            "frames": sum(len(t["frames"]) for t in traces),
            "runs": sum(len(t["runs"]) for t in traces),
            "tokens_in": total_in,
            "tokens_out": total_out,
            "tokens": total_in + total_out,
            "burn": total_burn,
        },
        "traces": traces,
    }


def _detect_runs(siblings: list[dict]) -> list[list[dict]]:
    """Maximal runs of >= LOOP_FLOOR consecutive same-name siblings."""
    runs: list[list[dict]] = []
    current: list[dict] = []
    for span in siblings:
        if current and span["name"] == current[-1]["name"]:
            current.append(span)
            continue
        if len(current) >= LOOP_FLOOR:
            runs.append(current)
        current = [span]
    if len(current) >= LOOP_FLOOR:
        runs.append(current)
    return runs


def _build_trace(trace_id: str, head: dict, spans: list[dict]) -> dict:
    by_id = {s["span_id"]: s for s in spans}
    if len(by_id) != len(spans):
        raise SourceError(f"duplicate_span_id: {trace_id}")
    for s in spans:
        s["tokens"] = int(s["input_tokens"]) + int(s["output_tokens"])
        s["in_loop"] = False
    roots = [s for s in spans if s["parent_span_id"] is None]
    if len(roots) != 1:
        raise SourceError(f"root_count: {trace_id} has {len(roots)}")
    root = roots[0]
    for s in spans:
        parent = s["parent_span_id"]
        if parent is not None and parent not in by_id:
            raise SourceError(f"orphan_span: {trace_id}/{s['span_id']}")

    def children_of(span_id: str) -> list[dict]:
        kids = [s for s in spans if s["parent_span_id"] == span_id]
        kids.sort(key=lambda s: (s["start_ms"], s["span_id"]))
        return kids

    runs: list[dict] = []
    frames: list[dict] = []

    def subtree(span: dict) -> int:
        return span["tokens"] + sum(subtree(c) for c in children_of(span["span_id"]))

    total = subtree(root)
    if total != sum(s["tokens"] for s in spans):
        raise SourceError(f"subtree_total_mismatch: {trace_id}")

    def layout(span: dict, depth: int, x: float) -> tuple[list[dict], list[dict]]:
        """Emit frames for span's children plus span's own leftover slab."""
        emitted: list[dict] = []
        kids = children_of(span["span_id"])
        detected = _detect_runs(kids)
        in_run = {id(s) for run in detected for s in run}

        cursor = x
        for kid in kids:
            if id(kid) in in_run:
                continue
            kid_total = subtree(kid)
            emitted.append(_frame(kid, depth + 1, cursor, kid_total / total, kid_total))
            sub_frames, sub_rem = layout(kid, depth + 1, cursor)
            emitted.extend(sub_frames)
            emitted.extend(sub_rem)
            cursor += kid_total / total

        for run in detected:
            run_total = sum(subtree(s) for s in run)
            run_burn = 0
            member_ids = []
            for s in run:
                s["in_loop"] = True
                member_ids.append(s["span_id"])
                if int(s["output_tokens"]) == 0:
                    run_burn += s["tokens"]
            # Retry vs zombie is derivable from the spans themselves: a run with
            # any ERROR member is a retry (the previous attempt failed); a run
            # whose members all succeeded and emitted nothing is a zombie loop.
            kind = "retry" if any(s["status"] == "ERROR" for s in run) else "zombie"
            run_id = f"run:{span['span_id']}:{run[0]['name']}"
            emitted.append({
                "id": run_id,
                "kind": "run",
                "name": run[0]["name"],
                "label": f"loop run: {run[0]['name']} x{len(run)}",
                "parent": span["span_id"],
                "depth": depth + 1,
                "x": round(cursor, 6),
                "w": round(run_total / total, 6),
                "tokens": run_total,
                "input_tokens": sum(int(s["input_tokens"]) for s in run),
                "output_tokens": sum(int(s["output_tokens"]) for s in run),
                "burn": run_burn,
                "self_tokens": 0,
                "status": "LOOP",
                "family": kind,
                "start_ms": min(int(s["start_ms"]) for s in run),
                "end_ms": max(int(s["end_ms"]) for s in run),
                "loop_len": len(run),
                "members": member_ids,
            })
            runs.append({
                "id": run_id,
                "parent": span["span_id"],
                "name": run[0]["name"],
                "kind": kind,
                "length": len(run),
                "members": member_ids,
                "tokens": run_total,
                "burn": run_burn,
                "error_members": [s["span_id"] for s in run if s["status"] == "ERROR"],
                "zero_output_members": [
                    s["span_id"] for s in run if int(s["output_tokens"]) == 0
                ],
            })
            inner = cursor
            for s in run:
                s_total = subtree(s)
                emitted.append(_frame(s, depth + 2, inner, s_total / total, s_total))
                sub_frames, sub_rem = layout(s, depth + 2, inner)
                emitted.extend(sub_frames)
                emitted.extend(sub_rem)
                inner += s_total / total
            cursor += run_total / total

        # A leaf's own frame already IS its self tokens; only a parent with
        # children gets the leftover slab beside them.
        remainders: list[dict] = []
        self_tokens = span["tokens"]
        if kids and self_tokens:
            remainders.append({
                "id": f"self:{span['span_id']}",
                "kind": "self",
                "name": f"{span['name']} (self)",
                "label": f"{span['name']} self tokens",
                "parent": span["span_id"],
                "depth": depth + 1,
                "x": round(cursor, 6),
                "w": round(self_tokens / total, 6),
                "tokens": self_tokens,
            })
        return emitted, remainders

    root_frame = _frame(root, 0, 0.0, 1.0, total)
    frames.append(root_frame)
    kid_frames, kid_rem = layout(root, 0, 0.0)
    frames.extend(kid_frames)
    frames.extend(kid_rem)
    frames.sort(key=lambda f: (f["depth"], f["x"], f["id"]))

    # --- cross-checks against the page's own labels and figures
    # Membership is the whole run (the tool labels every member, including the
    # recovering attempt r-http-3); burn is only the zero-delta subset.
    loop_ids = {sid for run in runs for sid in run["members"]}
    labelled = {s["span_id"] for s in spans if s["family"] in LOOP_FAMILIES}
    if loop_ids != labelled:
        raise SourceError(
            f"loop_membership_mismatch: {trace_id} derived={sorted(loop_ids)} "
            f"labelled={sorted(labelled)}"
        )
    for s in spans:
        expected = "ok" if s["family"] == "ok" else "loop"
        got = "loop" if s["in_loop"] else "ok"
        if expected != got:
            raise SourceError(f"family_mismatch: {trace_id}/{s['span_id']}")
    # the derived run kind must equal the label the tool wrote on its members
    for run in runs:
        labelled_kinds = {s["family"] for s in spans if s["span_id"] in run["members"]}
        if labelled_kinds != {run["kind"]}:
            raise SourceError(
                f"run_kind_mismatch: {trace_id}/{run['id']} derived={run['kind']} "
                f"labelled={sorted(labelled_kinds)}"
            )
    if head["verdict"] in LOOP_FAMILIES and not runs:
        raise SourceError(f"verdict_without_run: {trace_id}")
    if head["verdict"] not in LOOP_FAMILIES and runs:
        raise SourceError(f"run_in_clean_trace: {trace_id}")

    tokens_in = sum(int(s["input_tokens"]) for s in spans)
    tokens_out = sum(int(s["output_tokens"]) for s in spans)
    burn = sum(
        s["tokens"] for s in spans if s["in_loop"] and int(s["output_tokens"]) == 0
    )
    if tokens_in != head["tokens_in"]:
        raise SourceError(f"tokens_in_mismatch: {trace_id}")
    if tokens_out != head["tokens_out"]:
        raise SourceError(f"tokens_out_mismatch: {trace_id}")
    if burn != head["wasted"]:
        raise SourceError(f"burn_mismatch: {trace_id}")

    return {
        "id": trace_id,
        "verdict": head["verdict"],
        "spans": len(spans),
        "root": root["span_id"],
        "depth_max": max(f["depth"] for f in frames),
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "tokens": tokens_in + tokens_out,
        "burn": burn,
        "burn_share": round(burn / (tokens_in + tokens_out), 6),
        "runs": runs,
        "frames": frames,
    }


def _frame(span: dict, depth: int, x: float, w: float, subtree_tokens: int) -> dict:
    burn = span["tokens"] if (span["in_loop"] and int(span["output_tokens"]) == 0) else 0
    return {
        "id": span["span_id"],
        "kind": "span",
        "name": span["name"],
        "label": span["name"],
        "parent": span["parent_span_id"],
        "depth": depth,
        "x": round(x, 6),
        "w": round(w, 6),
        "tokens": subtree_tokens,
        "input_tokens": int(span["input_tokens"]),
        "output_tokens": int(span["output_tokens"]),
        "burn": burn,
        "self_tokens": int(span["tokens"]),
        "status": span["status"],
        "family": span["family"],
        "start_ms": int(span["start_ms"]),
        "end_ms": int(span["end_ms"]),
    }


# --------------------------------------------------------------------- render
PAGE_CSS = """
:root{color-scheme:dark light;--bg:#0d1b2a;--panel:#12233a;--panel2:#1a2f4a;
--line:#33475f;--fg:#e8eef6;--fg2:#c3d0df;--muted:#9fb2c8;--dim:#8ba0b8;
--ok:#4cc38a;--warn:#f0a04b;--acc:#58a6ff;--mono:ui-monospace,SFMono-Regular,Menlo,monospace}
@media (prefers-color-scheme:light){:root{--bg:#f7fafc;--panel:#ffffff;--panel2:#eef3f8;
--line:#b9c7d6;--fg:#0d1b2a;--fg2:#1f3349;--muted:#3d566f;--dim:#4a6079;
--ok:#0f7a4d;--warn:#9a5a00;--acc:#0b62c4}}
*{box-sizing:border-box}
body{margin:0;padding:20px;background:var(--bg);color:var(--fg);
font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;font-size:14px;line-height:1.5}
.wrap{max-width:1180px;margin:0 auto}
h1{font-size:clamp(20px,3vw,27px);margin:0 0 6px}
h2{font-size:16px;margin:0 0 8px}
h3{font-size:14px;margin:0 0 6px}
.sub{margin:0 0 16px;color:var(--muted);max-width:78ch}
.badges{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 16px;padding:0;list-style:none}
.badges li{border:1px solid var(--line);border-radius:999px;padding:4px 11px;
font-family:var(--mono);font-size:12px;color:var(--fg2)}
.badges li.ok{border-color:var(--ok);color:var(--ok)}
.badges li.warn{border-color:var(--warn);color:var(--warn)}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px;margin:0 0 16px}
.controls{display:flex;flex-wrap:wrap;gap:10px 20px;margin:0 0 14px}
.group{display:flex;flex-wrap:wrap;align-items:center;gap:6px}
.glabel{font-size:12px;color:var(--muted);margin-right:2px}
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chip{background:var(--panel2);border:1px solid var(--line);color:var(--fg);border-radius:9px;
padding:8px 14px;font-size:13px;font-family:inherit;cursor:pointer;min-height:44px;min-width:44px}
.chip:hover{border-color:var(--muted)}
.chip:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.chip[aria-pressed="true"]{border-color:var(--acc);background:var(--panel);font-weight:600}
.chip[aria-pressed="true"]::before{content:"\\2713\\00a0";color:var(--acc)}
.kpi{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 14px}
.kpi .c{border:1px solid var(--line);border-radius:10px;padding:8px 12px;min-width:112px;background:var(--panel2)}
.kpi .k{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.05em}
.kpi .v{font-family:var(--mono);font-size:15px;color:var(--fg)}
.kpi .v.ok{color:var(--ok)}
.kpi .v.warn{color:var(--warn)}
.charts{display:flex;flex-direction:column;gap:18px}
.chart h3{font-family:var(--mono);font-size:13px;margin:0 0 6px}
.chart .meta{font-size:12px;color:var(--muted);margin:0 0 6px;font-family:var(--mono)}
.scroll{overflow-x:auto;border:1px solid var(--line);border-radius:8px;background:var(--panel2)}
svg{display:block;min-width:640px;width:100%;height:auto}
svg text{font-family:var(--mono);font-size:11px;fill:#0d1b2a}
.legend{display:flex;flex-wrap:wrap;gap:14px;margin:12px 0 0;padding:0;list-style:none;font-size:12px;color:var(--muted)}
.legend li{display:inline-flex;align-items:center;gap:6px}
.sw{width:14px;height:10px;border-radius:2px;display:inline-block;border:1px solid var(--line)}
.inspect{font-family:var(--mono);font-size:12.5px;color:var(--fg2);margin:12px 0 0}
.inspect b{color:var(--fg)}
table{border-collapse:collapse;width:100%;font-size:12.5px}
caption{text-align:left;color:var(--muted);font-size:12px;padding:6px 8px}
th,td{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left}
th{color:var(--muted);font-weight:600;font-size:11.5px;text-transform:uppercase;letter-spacing:.04em}
td.num,th.num{text-align:right;font-family:var(--mono)}
tr[data-burn="1"] td{color:var(--warn)}
.note{font-size:12px;color:var(--muted);margin:12px 0 0;max-width:78ch}
"""

PAGE_JS = r"""
(function(){
  "use strict";
  var D = window.ZTB_FLAME;
  var root = document.getElementById("app");
  if (!D) { root.textContent = "Payload missing: ztb-flame-data.js failed to load."; return; }

  function el(t, a, kids){
    var n = document.createElement(t);
    if (a) for (var k in a) {
      if (k === "text") n.textContent = a[k];
      else if (k === "cls") n.className = a[k];
      else n.setAttribute(k, a[k]);
    }
    (kids || []).forEach(function(c){ n.appendChild(c); });
    return n;
  }
  function fmt(n){ return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ","); }
  function pct(x){ return (Math.round(x * 1000) / 10).toFixed(1) + "%"; }

  var state = { trace: D.traces[0].id, scale: "tokens", focus: "all", frame: null };
  var NS = "http://www.w3.org/2000/svg";
  var ROW_H = 30, PAD = 4, VIEW_W = 640;

  function byId(id){
    for (var i = 0; i < D.traces.length; i++) if (D.traces[i].id === id) return D.traces[i];
    return null;
  }

  // ---- badges
  var T = D.totals;
  var badges = document.getElementById("badges");
  [[T.spans + " spans", ""],
   [T.frames + " frames", ""],
   [T.runs + " loop runs", T.runs ? "warn" : "ok"],
   [fmt(T.tokens) + " tokens", ""],
   [fmt(T.burn) + " burned", T.burn ? "warn" : "ok"],
   ["burn share " + pct(T.burn / T.tokens), T.burn ? "warn" : "ok"],
   ["loop floor >= " + D.loop_floor, ""],
   ["sha " + D.source_sha256, ""]
  ].forEach(function(b){
    badges.appendChild(el("li", {cls: b[1], text: b[0]}));
  });

  // ---- controls
  function chipGroup(host, label, items, key, onPick){
    var g = el("div", {cls: "group"});
    g.appendChild(el("span", {cls: "glabel", text: label}));
    var wrap = el("div", {cls: "chips", role: "group", "aria-label": label});
    items.forEach(function(it){
      var c = el("button", {cls: "chip", type: "button", "data-key": it.id,
                            "aria-pressed": "false", text: it.label});
      c.addEventListener("click", function(){ state[key] = it.id; state.frame = null; onPick(); });
      wrap.appendChild(c);
    });
    g.appendChild(wrap);
    host.appendChild(g);
    return wrap;
  }
  var controls = document.getElementById("controls");
  var traceChips = chipGroup(controls, "Trace", D.traces.map(function(t){
    return {id: t.id, label: t.id + " (" + t.verdict + ")"};
  }), "trace", render);
  var scaleChips = chipGroup(controls, "Scale", [
    {id: "tokens", label: "Absolute tokens"},
    {id: "share", label: "Share of trace"}
  ], "scale", render);
  var focusChips = chipGroup(controls, "Highlight", [
    {id: "all", label: "All frames"},
    {id: "burn", label: "Burn only"}
  ], "focus", render);

  function syncChips(wrap, key){
    Array.prototype.forEach.call(wrap.children, function(c){
      c.setAttribute("aria-pressed", c.getAttribute("data-key") === state[key] ? "true" : "false");
    });
  }

  // ---- charts host (filled by render(), so every chip change redraws all three)
  var charts = document.getElementById("charts");

  function chart(t){
    var rows = t.depth_max + 1;
    var h = rows * ROW_H + PAD * 2;
    var svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 " + VIEW_W + " " + h);
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label",
      "Icicle flamegraph for trace " + t.id + ": " + t.spans + " spans, " +
      fmt(t.tokens) + " tokens, " + fmt(t.burn) + " burned" +
      (t.runs.length ? ", loop run " + t.runs[0].name + " x" + t.runs[0].length : ", no loop run") +
      ". Every frame is also listed in the table below.");
    t.frames.forEach(function(f){
      var x = PAD + f.x * (VIEW_W - PAD * 2);
      var w = Math.max(1, f.w * (VIEW_W - PAD * 2));
      var y = PAD + f.depth * ROW_H;
      var g = document.createElementNS(NS, "g");
      var rect = document.createElementNS(NS, "rect");
      rect.setAttribute("x", x.toFixed(2));
      rect.setAttribute("y", y);
      rect.setAttribute("width", w.toFixed(2));
      rect.setAttribute("height", ROW_H - 3);
      rect.setAttribute("rx", 3);
      var fill = f.kind === "self" ? "var(--panel2)"
               : f.kind === "run" ? "var(--acc)"
               : (f.burn > 0 ? "var(--warn)" : "var(--ok)");
      rect.setAttribute("fill", fill);
      rect.setAttribute("stroke", "var(--line)");
      if (state.focus === "burn" && !(f.burn > 0) && f.kind !== "run") {
        rect.setAttribute("opacity", "0.35");
      }
      var title = document.createElementNS(NS, "title");
      var val = state.scale === "share" ? pct(f.w) + " of trace" : fmt(f.tokens) + " tokens";
      title.textContent = f.label + " — depth " + f.depth + ", " + val +
        (f.burn ? ", burn " + fmt(f.burn) : "") +
        (f.status ? ", status " + f.status : "");
      g.appendChild(title);
      g.appendChild(rect);
      if (w > 34) {
        // identity first, the scale-dependent figure second; narrow frames keep
        // the truncated name only, and the full text is always in the table twin
        var raw = (f.kind === "run" ? f.name + " x" + f.loop_len : f.name) +
                  " · " + (state.scale === "share" ? pct(f.w) : fmt(f.tokens));
        var maxChars = Math.max(3, Math.floor((w - 10) / 6.6));
        var txt = document.createElementNS(NS, "text");
        txt.setAttribute("x", (x + 5).toFixed(2));
        txt.setAttribute("y", y + 18);
        txt.setAttribute("data-value", state.scale === "share" ? pct(f.w) : fmt(f.tokens));
        txt.textContent = raw.length > maxChars ? raw.slice(0, maxChars - 1) + "…" : raw;
        if (f.kind === "self") txt.setAttribute("fill", "var(--fg2)");
        g.appendChild(txt);
      }
      g.setAttribute("data-frame", f.id);
      g.setAttribute("data-kind", f.kind);
      svg.appendChild(g);
    });
    return svg;
  }

  // ---- frame buttons + inspect + table for the selected trace
  var frameBtns = document.getElementById("frame-buttons");
  var inspect = document.getElementById("inspect");
  var tableHost = document.getElementById("table-host");

  function renderSelected(){
    var t = byId(state.trace);
    frameBtns.textContent = "";
    t.frames.forEach(function(f){
      var b = el("button", {cls: "chip", type: "button", "data-frame": f.id,
                            "aria-pressed": f.id === state.frame ? "true" : "false",
                            text: f.label});
      b.addEventListener("click", function(){ state.frame = f.id; renderSelected(); });
      frameBtns.appendChild(b);
    });

    inspect.textContent = "";
    var sel = null;
    t.frames.forEach(function(f){ if (f.id === state.frame) sel = f; });
    if (!sel) {
      inspect.appendChild(el("span", {text:
        "Select a frame to inspect it. Every frame above is also a row in the table."}));
    } else {
      var parts = [
        ["frame", sel.label],
        ["kind", sel.kind],
        ["depth", String(sel.depth)],
        ["width", state.scale === "share" ? pct(sel.w) : fmt(sel.tokens) + " tokens"],
        ["share", pct(sel.w)]
      ];
      if (sel.kind !== "self") {
        parts.push(["in/out", fmt(sel.input_tokens) + " / " + fmt(sel.output_tokens)]);
        parts.push(["burn", fmt(sel.burn)]);
        parts.push(["status", sel.status]);
      }
      if (sel.kind === "run") {
        parts.push(["members", sel.members.join(", ")]);
        parts.push(["loop length", String(sel.loop_len)]);
      }
      parts.forEach(function(p, i){
        if (i) inspect.appendChild(document.createTextNode(" · "));
        inspect.appendChild(el("span", {text: p[0] + " "}));
        inspect.appendChild(el("b", {text: p[1]}));
      });
    }

    tableHost.textContent = "";
    var table = el("table", {id: "frame-table"});
    table.appendChild(el("caption", {text:
      "Frame twin for " + t.id + " — every flamegraph frame as text (" +
      t.frames.length + " rows)."}));
    var thead = el("thead");
    var hr = el("tr");
    ["depth","frame","kind","tokens","share","in","out","burn","status"].forEach(function(h, i){
      hr.appendChild(el("th", {scope: "col", cls: i > 2 ? "num" : "", text: h}));
    });
    thead.appendChild(hr);
    table.appendChild(thead);
    var tb = el("tbody");
    t.frames.forEach(function(f){
      var tr = el("tr", {"data-frame": f.id, "data-burn": f.burn > 0 ? "1" : "0"});
      tr.appendChild(el("td", {cls: "num", text: String(f.depth)}));
      tr.appendChild(el("th", {scope: "row", text: f.label}));
      tr.appendChild(el("td", {text: f.kind}));
      tr.appendChild(el("td", {cls: "num", text: fmt(f.tokens)}));
      tr.appendChild(el("td", {cls: "num", text: pct(f.w)}));
      tr.appendChild(el("td", {cls: "num", text: f.kind === "self" ? "—" : fmt(f.input_tokens)}));
      tr.appendChild(el("td", {cls: "num", text: f.kind === "self" ? "—" : fmt(f.output_tokens)}));
      tr.appendChild(el("td", {cls: "num", text: f.kind === "self" ? "—" : fmt(f.burn)}));
      tr.appendChild(el("td", {text: f.status || "—"}));
      tb.appendChild(tr);
    });
    table.appendChild(tb);
    tableHost.appendChild(table);
  }

  function render(){
    syncChips(traceChips, "trace");
    syncChips(scaleChips, "scale");
    syncChips(focusChips, "focus");
    charts.textContent = "";
    D.traces.forEach(function(t){
      var box = el("div", {cls: "chart", "data-trace": t.id});
      box.appendChild(el("h3", {text: t.id + " — verdict " + t.verdict}));
      box.appendChild(el("p", {cls: "meta", text:
        t.spans + " spans · " + fmt(t.tokens) + " tokens · burn " + fmt(t.burn) +
        " (" + pct(t.burn_share) + ") · runs " + t.runs.length + " · depth " + t.depth_max}));
      var scroll = el("div", {cls: "scroll"});
      scroll.appendChild(chart(t));
      box.appendChild(scroll);
      charts.appendChild(box);
    });
    renderSelected();
  }
  render();
})();
"""


def render_html(data: dict) -> str:
    t = data["totals"]
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>agent-zombie-trace — tool-loop and token-burn flamegraph comparison</title>
<meta name="description" content="Icicle flamegraph comparison of three agent-zombie-trace fixture traces: loop runs, subtree token widths, and zero-delta burn.">
<style>{PAGE_CSS}</style>
</head>
<body>
<div class="wrap">
<h1>agent-zombie-trace — tool-loop and token-burn flamegraph</h1>
<p class="sub">The same three fixture traces the
<a href="agent-zombie-trace-waterfall-demo.html">span waterfall</a> renders, re-accounted as an
icicle flamegraph. Frame width is proportional to <em>subtree</em> tokens, so a tool loop that
returns nothing is a wide plateau rather than a status code nobody reads. A run is
&ge;&nbsp;{data['loop_floor']} consecutive same-name siblings under one parent; the burn is the tokens
of run members whose <code>output_tokens</code> is zero.</p>
<ul class="badges" id="badges" aria-label="Derived totals"></ul>

<section class="panel" aria-labelledby="charts-h">
<h2 id="charts-h">Three traces, one width scale</h2>
<div class="controls" id="controls"></div>
<div class="charts" id="charts"></div>
<ul class="legend" aria-label="Frame legend">
<li><span class="sw" style="background:var(--ok)"></span>useful span</li>
<li><span class="sw" style="background:var(--warn)"></span>zero-delta burn</li>
<li><span class="sw" style="background:var(--acc)"></span>detected loop run</li>
<li><span class="sw" style="background:var(--panel2)"></span>parent self tokens</li>
</ul>
</section>

<section class="panel" aria-labelledby="inspect-h">
<h2 id="inspect-h">Frame inspector and table twin</h2>
<div class="chips" id="frame-buttons" role="group" aria-label="Frames of the selected trace"></div>
<p class="inspect" id="inspect" aria-live="polite"></p>
<div class="scroll" id="table-host"></div>
<p class="note">Layout: icicle (root at depth&nbsp;0). Widths are subtree token totals, so a parent is
never narrower than its children and the leftover on its right is the parent's own tokens. Every frame
is a row in the table above, so no number is carried by colour alone. Source:
<code>{data['source']}</code> (sha256 {data['source_sha256']}), {t['spans']} spans,
{t['frames']} frames, {t['runs']} loop runs, {t['tokens']:,} tokens, {t['burn']:,} burned.</p>
</section>
</div>
<script src="ztb-flame-data.js"></script>
<script>{PAGE_JS}</script>
</body>
</html>
"""


def render_js(data: dict) -> str:
    body = json.dumps(data, indent=1, ensure_ascii=False)
    return (
        "/* GENERATED by scripts/build_ztb_flamegraph.py from "
        "site/agent-zombie-trace-waterfall-demo.html — do not hand-edit. */\n"
        "window.ZTB_FLAME = " + body + ";\n"
    )


def main(argv: list[str]) -> int:
    try:
        data = parse_demo()
    except (SourceError, json.JSONDecodeError, KeyError) as exc:
        print(f"BLOCK {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    targets = {
        OUT_HTML: render_html(data),
        OUT_JS: render_js(data),
        OUT_JSON: json.dumps(data, indent=1, ensure_ascii=False) + "\n",
    }
    t = data["totals"]
    summary = (
        f"traces={t['traces']} spans={t['spans']} frames={t['frames']} runs={t['runs']} "
        f"tokens={t['tokens']} burn={t['burn']} sha={data['source_sha256']}"
    )
    if "--check" in argv:
        stale = []
        for path, text in targets.items():
            if not path.is_file():
                stale.append(f"out_missing: {path.relative_to(REPO)}")
            elif path.read_text(encoding="utf-8") != text:
                stale.append(f"out_stale: {path.relative_to(REPO)}")
        if stale:
            for line in stale:
                print(f"BLOCK {line}", file=sys.stderr)
            return 1
        print(f"OK ztb-flame.html {summary}")
        return 0
    for path, text in targets.items():
        path.write_text(text, encoding="utf-8")
    print(f"OK ztb-flame.html {OUT_HTML.stat().st_size} B {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
