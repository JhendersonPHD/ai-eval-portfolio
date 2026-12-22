#!/usr/bin/env python3
"""Agent-trajectory step timeline (JSON -> single-file HTML).

Wave 208 (l3-portfolio/ai-eval-portfolio): synthetic tool-call traces in,
ONE clean single-file HTML execution timeline out (zero external CDN).

LAWS (pinned by test_agent_trajectory_timeline_pins.py):
- SCHEMA: l3-portfolio/agent-trajectory-timeline/v1; doc = {title, steps};
  each step = {id, kind, label, detail, duration_ms, tokens?};
  kind in tool_call|observation|thought|error|final; order = INPUT order
  (a timeline of execution sequence, no clock, fully deterministic).
- VALIDATION: errors bad_schema, no_steps, bad_kind, bad_label (non-str or
  empty), bad_duration (bool/neg/non-int), bad_tokens (bool/neg/non-int),
  dup_step_id -> rc 3.
- TIMELINE MARKUP: <ol class="att-tl" aria-label="Execution timeline: N
  steps."> with one <li class="att-step" id="att-step-k"> per step
  (semantic ordered list; step order == input order, pinned).
- KIND LAW: every step shows its kind as a TEXT badge
  (<span class="att-kd att-k-<kind>">kind</span>, per-kind background,
  dark text) — color is never the sole carrier.
- DURATION LAW: every step shows "<n> ms" text; a proportional bar
  (<div class="att-bar" style="width:PCT%" aria-hidden="true"> inside
  .att-track) renders ONLY when duration_ms > 0;
  PCT = round(duration*100/max_duration, 1) — max_duration 0 -> no bars;
  width_pct also in the envelope (single source of truth).
- TOKENS LAW: "N tokens" chip only when the step carries tokens.
- SUMMARY LAW: "<n> steps · <total> ms total · 1 error|N errors."
- A11Y LAW: ol aria-label; badge TEXT; bar aria-hidden (decoration).
- PRINT LAW: @media print flips body/cards to background:#fff.
- ZERO-CDN/OFFLINE LAW: no <link>, no src=, no @import, no http, no
  <img>, no url(, no xmlns — every visual is HTML/CSS.
- ENVELOPE: n_steps, kind_census (ALL five kinds, sum == n_steps),
  total_duration_ms, max_duration_ms, n_errors, per-step
  {id, kind, duration_ms, width_pct, tokens?}, html_bytes, html_sha256.
- CLI: prefix "att:"; --out/--json/--snippet (timeline markup only, no
  shell)/--quiet; rc 0 ok, 2 bad args/IO, 3 bad doc; stderr receipt line.

stdlib only. Deterministic: same bytes every run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys

SCHEMA = "l3-portfolio/agent-trajectory-timeline/v1"
KINDS = ("tool_call", "observation", "thought", "error", "final")
KIND_COLOR = {
    "tool_call": "#58a6ff",
    "observation": "#3fb950",
    "thought": "#d2a8ff",
    "error": "#f85149",
    "final": "#d29922",
}

USAGE = (
    "usage: agent_trajectory_timeline.py --in TRACE.json --out TIMELINE.html "
    "[--json] [--snippet] [--quiet]\n"
    "schema: " + SCHEMA
)


class DocError(Exception):
    """Raised for any law violation (rc 3)."""


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def esc(s):
    """HTML-escape user strings (title/label/detail law)."""
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def parse_doc(doc):
    """Validate the trace; return (doc, envelope-ish steps). Raises DocError."""
    if not isinstance(doc, dict):
        raise DocError("bad_schema")
    title = doc.get("title")
    steps = doc.get("steps")
    if not isinstance(title, str) or not isinstance(steps, list):
        raise DocError("bad_schema")
    if not steps:
        raise DocError("no_steps")
    seen = set()
    for st in steps:
        if not isinstance(st, dict):
            raise DocError("bad_schema")
        sid = st.get("id")
        if not isinstance(sid, str) or not sid:
            raise DocError("bad_schema")
        if sid in seen:
            raise DocError("dup_step_id")
        seen.add(sid)
        if st.get("kind") not in KINDS:
            raise DocError("bad_kind")
        label = st.get("label")
        if not isinstance(label, str) or not label:
            raise DocError("bad_label")
        detail = st.get("detail", "")
        if not isinstance(detail, str):
            raise DocError("bad_label")
        dur = st.get("duration_ms")
        if not _is_int(dur) or dur < 0:
            raise DocError("bad_duration")
        if "tokens" in st:
            tok = st["tokens"]
            if not _is_int(tok) or tok < 0:
                raise DocError("bad_tokens")
    return doc


def width_pct(dur_ms, max_dur_ms):
    """Proportional bar width law: round(dur*100/max, 1); max 0 -> 0.0."""
    if max_dur_ms <= 0:
        return 0.0
    return round(dur_ms * 100.0 / max_dur_ms, 1)


def summary_text(doc):
    total = sum(st["duration_ms"] for st in doc["steps"])
    n_err = sum(1 for st in doc["steps"] if st["kind"] == "error")
    err = "1 error" if n_err == 1 else "%d errors" % n_err
    return "%d steps · %d ms total · %s." % (len(doc["steps"]), total, err)


def render_timeline(doc):
    """The semantic ordered-list timeline (snippet-able, no shell)."""
    rows = []
    max_dur = max(st["duration_ms"] for st in doc["steps"])
    for k, st in enumerate(doc["steps"]):
        cells = []
        kind = st["kind"]
        cells.append('<span class="att-kd att-k-%s">%s</span>' % (kind, kind))
        cells.append('<span class="att-label">%s</span>' % (esc(st["label"]),))
        cells.append(
            '<span class="att-dur">%d ms</span>' % st["duration_ms"]
        )
        if "tokens" in st:
            cells.append(
                '<span class="att-tok">%d tokens</span>' % st["tokens"]
            )
        wp = width_pct(st["duration_ms"], max_dur)
        if st["duration_ms"] > 0:
            cells.append(
                '<div class="att-track"><div class="att-bar" '
                'style="width:%.1f%%" aria-hidden="true"></div></div>' % wp
            )
        cells.append('<span class="att-detail">%s</span>' % (esc(st["detail"]),))
        rows.append(
            '<li class="att-step" id="att-step-%d">%s</li>' % (k, "".join(cells))
        )
    n = len(doc["steps"])
    return (
        '<ol class="att-tl" aria-label="Execution timeline: %d steps.">%s</ol>'
        % (n, "".join(rows))
    )


def render_page(doc):
    parts = [
        "<!doctype html>\n",
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n',
        "<meta name=\"viewport\" "
        'content="width=device-width, initial-scale=1">\n<title>%s</title>\n'
        % (esc(doc["title"]),),
        "<style>\n"
        "body{background:#0d1117;color:#c9d1d9;font:14px/1.5 system-ui,"
        "sans-serif;margin:0;padding:24px}\n"
        "h1{font-size:20px;color:#e6edf3;margin:0 0 6px}\n"
        ".atts-sum{color:#8b949e;margin:0 0 18px}\n"
        "ol.att-tl{list-style:none;margin:0;padding:0 0 0 18px;"
        "border-left:2px solid #30363d}\n"
        "li.att-step{position:relative;margin:0 0 10px;padding:8px 12px;"
        "background:#161b22;border:1px solid #30363d;border-radius:8px}\n"
        ".att-kd{font:600 10px ui-monospace,monospace;padding:1px 6px;"
        "border-radius:4px;color:#0d1117;text-transform:none}\n"
        ".att-k-tool_call{background:#58a6ff}\n"
        ".att-k-observation{background:#3fb950}\n"
        ".att-k-thought{background:#d2a8ff}\n"
        ".att-k-error{background:#f85149}\n"
        ".att-k-final{background:#d29922}\n"
        ".att-label{font-weight:600;margin-left:8px;color:#c9d1d9}\n"
        ".att-dur{font:10px ui-monospace,monospace;color:#8b949e;"
        "margin-left:8px}\n"
        ".att-tok{font:10px ui-monospace,monospace;color:#8b949e;"
        "border:1px solid #30363d;border-radius:4px;padding:0 5px;"
        "margin-left:6px}\n"
        ".att-track{background:#21262d;border-radius:3px;height:8px;"
        "margin:5px 0;max-width:420px}\n"
        ".att-bar{background:#58a6ff;height:8px;border-radius:3px}\n"
        ".att-detail{display:block;font:11px system-ui,sans-serif;"
        "color:#8b949e;margin-top:4px}\n"
        "footer{color:#6e7681;font-size:11px;margin-top:18px}\n"
        "@media print{body{background:#fff;color:#111}"
        "li.att-step{background:#fff;border-color:#999}"
        ".att-detail,.att-dur,.att-tok{color:#333}"
        ".att-track{background:#eee}.att-bar{background:#58a6ff}}\n"
        "</style>\n</head>\n<body>\n",
        "<h1>%s</h1>\n" % (esc(doc["title"]),),
        '<p class="atts-sum">%s</p>\n' % (summary_text(doc),),
        render_timeline(doc),
        "\n<footer>agent-trajectory-timeline v1 · deterministic · "
        "zero-CDN</footer>\n</body>\n</html>\n",
    ]
    return "".join(parts)


def build_envelope(doc, html):
    steps = doc["steps"]
    census = {k: 0 for k in KINDS}
    total = 0
    max_dur = 0
    n_err = 0
    for st in steps:
        census[st["kind"]] += 1
        total += st["duration_ms"]
        max_dur = max(max_dur, st["duration_ms"])
        if st["kind"] == "error":
            n_err += 1
    per = []
    for st in steps:
        e = {
            "id": st["id"],
            "kind": st["kind"],
            "duration_ms": st["duration_ms"],
            "width_pct": width_pct(st["duration_ms"], max_dur),
        }
        if "tokens" in st:
            e["tokens"] = st["tokens"]
        per.append(e)
    return {
        "schema": SCHEMA,
        "title": doc["title"],
        "n_steps": len(steps),
        "kind_census": census,
        "total_duration_ms": total,
        "max_duration_ms": max_dur,
        "n_errors": n_err,
        "steps": per,
        "html_bytes": len(html.encode("utf-8")),
        "html_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest(),
    }


def load_doc(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Agent-trajectory step timeline (JSON -> HTML).",
        usage=USAGE,
    )
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", dest="out", required=True)
    ap.add_argument("--json", action="store_true", dest="emit_json")
    ap.add_argument(
        "--snippet", action="store_true",
        help="write the timeline markup only (no shell)",
    )
    ap.add_argument("--quiet", action="store_true")
    ns = ap.parse_args(argv)

    try:
        doc = parse_doc(load_doc(ns.inp))
    except DocError as exc:
        print("agent_trajectory_timeline: %s" % exc, file=sys.stderr)
        return 3
    except OSError as exc:
        print("agent_trajectory_timeline: %s" % exc, file=sys.stderr)
        return 2

    if ns.snippet:
        html = render_timeline(doc)
    else:
        html = render_page(doc)
    try:
        with open(ns.out, "w", encoding="utf-8") as fh:
            fh.write(html)
    except OSError as exc:
        print("agent_trajectory_timeline: %s" % exc, file=sys.stderr)
        return 2

    if ns.emit_json:
        print(json.dumps(build_envelope(doc, html), indent=2, sort_keys=True))
    if not ns.quiet:
        print(
            "att: wrote %s (%d bytes)" % (ns.out, len(html.encode("utf-8"))),
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())