#!/usr/bin/env python3
"""oss_benchmark_diff_table.py — dark-theme zero-CDN OSS benchmark DIFF
TABLE HTML generator (schema l3-portfolio/oss-benchmark-diff/v1).

Renders a BASELINE vs CANDIDATE snapshot pair of the eight OSS eval tools
into ONE self-contained accessible HTML table: rows = (tool, metric key)
diffs sorted worst-first (regressed, improved, tie, added, removed), each
row = baseline value, candidate value, signed delta and a word status.
Sibling of ``tools/oss_benchmark_compare_svg.py`` (side-by-side bar
comparison); new here: the REPRODUCIBLE BENCHMARK DIFF law across two
snapshots of the whole suite.

Contract (stdlib-only, deterministic, read-only input):
  ``--input`` JSON ``{"schema": "l3-portfolio/oss-benchmark-diff/v1",
  "title": str?, "source": str?, "baseline": {"label": str,
  "tools": [{"name": str, "version": str?, "metrics": [{"key": str,
  "label": str?, "value": num, "higher_is_better": bool?}, ...]}, ...]},
  "candidate": {"label": str, "tools": [ ... same shape ... ]}}``.

Laws:
  - order law: tools render in baseline order, then candidate-only tools
    in candidate order; per-tool metric rows are the union of keys in
    first-appearance order (baseline snapshot first, then candidate);
    a duplicate tool name or duplicate metric key inside ONE snapshot ->
    LAST wins (deterministic, matches the sibling tool's rule).
  - diff law: ``delta = candidate.value - baseline.value`` rendered as
    signed ``%+g`` text; status = ``tie`` when delta == 0, else
    ``improved``/``regressed`` per ``higher_is_better`` (default true)
    read from the baseline side first, then the candidate side. A key
    missing on one side renders ``added``/``removed`` with an em-dash
    delta. Values are DIRECT text (never colour alone).
  - sort law: rows sorted by ``(status rank, tool order index, metric
    key)`` with ranks regressed=0, improved=1, tie=2, added=3,
    removed=4 — worst-first, then deterministic.
  - version law: the Tool cell shows the candidate version when present
    (else baseline); when both sides define DIFFERENT versions a muted
    ``(was vX)`` note is appended.
  - a11y law: ``<caption>`` names both snapshots; column headers carry
    ``scope="col"``; the tool cell is a ``<th scope="row">``; status is
    a WORD, never colour alone; ``lang="en"`` + viewport meta.
  - zero-CDN law: inline ``<style>`` only; NO ``<script>``, ``<link>``,
    ``url()``, or any external http(s) reference anywhere in the file.
  - determinism: same input -> byte-identical HTML; no timestamps, no
    network, no git.
  - rc law: 0 = table emitted; 2 = violations (fail-closed, reasons on
    stderr); 1 = usage/IO error.

Violation kinds (each ``{"row": int, "kind": str, "detail": str}``,
sorted by ``(row, kind)``; ``row`` is -1 for corpus-level kinds, the
0-based SNAPSHOT index (0=baseline, 1=candidate) for snapshot kinds,
the 0-based tool index WITHIN that snapshot for tool kinds, and the
0-based FLAT metric index (tool-major within that snapshot) for metric
kinds):
    bad_schema                                     (row -1)
    snapshot_missing / snapshot_not_object
    snapshot_tools_missing / snapshot_tools_not_list
    empty_snapshot                                 (row = snapshot idx)
    snapshot_tool_missing_name                     (row = tool idx)
    snapshot_tool_metrics_missing /
    snapshot_tool_metrics_not_list                 (row = tool idx)
    metric_not_object / metric_missing_key
    metric_value_not_numeric                       (row = flat metric idx)

CLI:
    --input PATH   diff JSON (required)
    --out PATH     write HTML here (atomic mkstemp+rename; default stdout)
    --title TEXT   override the page title
    --json         compact one-line {"sha256","bytes","rows"} payload

Importable API: ``build_html(payload, title=None)`` returns
``(html_text, violations)``.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/oss-benchmark-diff/v1"

# w80 dark palette (shared with oss_benchmark_compare_svg.py).
BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
ACCENT = "#5b9dff"
GOOD = "#34d399"

STATUS_RANK = {"regressed": 0, "improved": 1, "tie": 2, "added": 3, "removed": 4}
SNAP_NAMES = ("baseline", "candidate")

_STYLE = (
    "<style>"
    f":root{{--bg:{BG};--panel:{PANEL};--grid:{GRID};--text:{TEXT};"
    f"--muted:{MUTED};--accent:{ACCENT};--good:{GOOD}}}"
    "html{color-scheme:dark}"
    "body{margin:0;padding:24px 16px;background:var(--bg);color:var(--text);"
    "font:14px/1.5 system-ui,-apple-system,'Segoe UI',Roboto,sans-serif}"
    "main{max-width:960px;margin:0 auto}"
    "h1{font-size:20px;margin:0 0 4px}"
    ".src{color:var(--muted);font-size:12px;margin:0 0 16px}"
    "table{border-collapse:collapse;width:100%;background:var(--panel);"
    "border:1px solid var(--grid)}"
    "caption{text-align:left;color:var(--muted);font-size:12px;"
    "padding:8px 10px;border:1px solid var(--grid);border-bottom:0}"
    "th,td{border:1px solid var(--grid);padding:6px 10px;text-align:left;"
    "vertical-align:top}"
    "thead th{background:#10151d;color:var(--muted);font-weight:600;"
    "white-space:nowrap}"
    "tbody tr:hover,tbody tr:focus-within{outline:1px solid var(--accent)}"
    "td.num,td.delta{font-variant-numeric:tabular-nums;white-space:nowrap}"
    ".d.improved{color:var(--good)}"
    ".d.regressed{color:var(--accent)}"
    ".d.tie,.d.added,.d.removed{color:var(--muted)}"
    ".s.improved{color:var(--good)}"
    ".s.regressed{color:var(--accent)}"
    ".s.tie,.s.added,.s.removed{color:var(--muted)}"
    ".v{color:var(--muted);font-size:12px}"
    ".w{color:var(--muted);font-size:12px;font-style:italic}"
    ".foot{color:var(--muted);font-size:12px;margin-top:12px}"
    "</style>"
)


def _violation(row: int, kind: str, detail: str) -> Dict[str, Any]:
    return {"row": row, "kind": kind, "detail": detail}


def _fmt_val(v: float) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if v == int(v) and abs(v) < 1e15:
        return str(int(v))
    return f"{v:g}"


def _fmt_delta(delta: float) -> str:
    if delta == 0:
        return "0"
    if isinstance(delta, float) and delta == int(delta) and abs(delta) < 1e15:
        return f"{int(delta):+d}"
    return f"{delta:+g}"


def _atomic_write(path: Path, text: str) -> None:
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".html.tmp")
    try:
        with open(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        Path(tmp).replace(path)
    except BaseException:
        try:
            Path(tmp).unlink()
        except OSError:
            pass
        raise


def _parse_snapshot(
    snap: Any, snap_idx: int, violations: List[Dict[str, Any]]
) -> Optional[Dict[str, Any]]:
    """Validate one snapshot. Returns ``{"label", "tools"}`` where tools
    is a list of ``{"name", "version", "metrics": {key: {...}}}`` in
    first-appearance order (LAST wins on duplicate names/keys), or None
    when the snapshot itself is unusable."""
    if not isinstance(snap, dict):
        violations.append(_violation(snap_idx, "snapshot_not_object",
                                     f"{SNAP_NAMES[snap_idx]} is not an object"))
        return None
    if "tools" not in snap:
        violations.append(_violation(snap_idx, "snapshot_tools_missing",
                                     f"{SNAP_NAMES[snap_idx]} has no 'tools'"))
        return None
    raw_tools = snap["tools"]
    if not isinstance(raw_tools, list):
        violations.append(_violation(snap_idx, "snapshot_tools_not_list",
                                     f"{SNAP_NAMES[snap_idx]}.tools is not a list"))
        return None
    if not raw_tools:
        violations.append(_violation(snap_idx, "empty_snapshot",
                                     f"{SNAP_NAMES[snap_idx]}.tools is empty"))
        return None
    label = snap.get("label")
    if not isinstance(label, str) or not label.strip():
        label = SNAP_NAMES[snap_idx]
    tools: Dict[str, Dict[str, Any]] = {}
    order: List[str] = []
    for t_i, tool in enumerate(raw_tools):
        if not isinstance(tool, dict) or not isinstance(tool.get("name"), str) \
                or not tool["name"].strip():
            violations.append(_violation(t_i, "snapshot_tool_missing_name",
                                         f"{SNAP_NAMES[snap_idx]} tool #{t_i} "
                                         "has no string 'name'"))
            continue
        name = tool["name"]
        if name not in tools:
            order.append(name)
        entry: Dict[str, Any] = {"name": name, "version": None, "metrics": {}}
        version = tool.get("version")
        if isinstance(version, str) and version.strip():
            entry["version"] = version
        raw_metrics = tool.get("metrics")
        if raw_metrics is None:
            violations.append(_violation(t_i, "snapshot_tool_metrics_missing",
                                         f"{SNAP_NAMES[snap_idx]} tool "
                                         f"'{name}' has no 'metrics'"))
        elif not isinstance(raw_metrics, list):
            violations.append(_violation(t_i, "snapshot_tool_metrics_not_list",
                                         f"{SNAP_NAMES[snap_idx]} tool "
                                         f"'{name}' metrics is not a list"))
            raw_metrics = []
        flat = 0
        for metric in raw_metrics:
            if not isinstance(metric, dict):
                violations.append(_violation(flat, "metric_not_object",
                                             f"{SNAP_NAMES[snap_idx]} tool "
                                             f"'{name}' metric #{flat} is not "
                                             "an object"))
                flat += 1
                continue
            key = metric.get("key")
            if not isinstance(key, str) or not key.strip():
                violations.append(_violation(flat, "metric_missing_key",
                                             f"{SNAP_NAMES[snap_idx]} tool "
                                             f"'{name}' metric #{flat} has no "
                                             "string 'key'"))
                flat += 1
                continue
            value = metric.get("value")
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                violations.append(_violation(flat, "metric_value_not_numeric",
                                             f"{SNAP_NAMES[snap_idx]} tool "
                                             f"'{name}' metric '{key}' value "
                                             "is not numeric"))
                flat += 1
                continue
            entry["metrics"][key] = {
                "label": metric.get("label") if isinstance(metric.get("label"), str)
                else None,
                "value": value,
                "hib": bool(metric.get("higher_is_better", True)),
            }
            flat += 1
        tools[name] = entry  # LAST wins on duplicate names
    return {"label": label, "tools": tools, "order": order}


def _tool_display(name: str, b_ver: Optional[str], c_ver: Optional[str]) -> str:
    n = html.escape(name)
    ver = c_ver if c_ver else b_ver
    out = n
    if ver:
        out += f" <span class=\"v\">v{html.escape(ver)}</span>"
    if b_ver and c_ver and b_ver != c_ver:
        out += f" <span class=\"w\">(was v{html.escape(b_ver)})</span>"
    return out


def build_html(
    payload: Any, title: Optional[str] = None
) -> Tuple[str, List[Dict[str, Any]]]:
    """Render the diff-table HTML. Returns (html, violations)."""
    violations: List[Dict[str, Any]] = []
    if not isinstance(payload, dict) or payload.get("schema") != SCHEMA:
        violations.append(_violation(-1, "bad_schema",
                                     f"schema must be '{SCHEMA}'"))
        return "", violations

    snaps: List[Optional[Dict[str, Any]]] = []
    for idx, name in enumerate(SNAP_NAMES):
        snap = payload.get(name)
        if snap is None:
            violations.append(_violation(idx, "snapshot_missing",
                                         f"'{name}' snapshot missing"))
            snaps.append(None)
        else:
            snaps.append(_parse_snapshot(snap, idx, violations))
    if any(s is None for s in snaps):
        return "", violations

    base, cand = snaps[0], snaps[1]

    # order law: baseline order, then candidate-only tools.
    tool_order: List[str] = list(base["order"])
    for name in cand["order"]:
        if name not in tool_order:
            tool_order.append(name)

    rows: List[Dict[str, Any]] = []
    for t_i, name in enumerate(tool_order):
        b_tool = base["tools"].get(name)
        c_tool = cand["tools"].get(name)
        b_metrics = b_tool["metrics"] if b_tool else {}
        c_metrics = c_tool["metrics"] if c_tool else {}
        # first-appearance order: baseline keys, then candidate-only keys.
        key_order: List[str] = list(b_metrics.keys())
        for key in c_metrics:
            if key not in b_metrics:
                key_order.append(key)
        for key in key_order:
            bm = b_metrics.get(key)
            cm = c_metrics.get(key)
            label = (bm or cm)["label"] or key
            hib = (bm or cm)["hib"]
            if bm and cm:
                delta = cm["value"] - bm["value"]
                if delta == 0:
                    status = "tie"
                elif (delta > 0) == hib:
                    status = "improved"
                else:
                    status = "regressed"
            elif cm:
                delta = None
                status = "added"
            else:
                delta = None
                status = "removed"
            rows.append({
                "tool_idx": t_i, "key": key, "label": label, "status": status,
                "base_text": _fmt_val(bm["value"]) if bm else "\u2014",
                "cand_text": _fmt_val(cm["value"]) if cm else "\u2014",
                "delta_text": _fmt_delta(delta) if delta is not None else "\u2014",
                "tool_display": _tool_display(
                    name,
                    b_tool["version"] if b_tool else None,
                    c_tool["version"] if c_tool else None,
                ),
            })

    rows.sort(key=lambda r: (STATUS_RANK[r["status"]], r["tool_idx"], r["key"]))

    page_title = title or (payload.get("title") if isinstance(payload.get("title"), str)
                           and payload["title"].strip() else None) \
        or "OSS eval-tool benchmark diff"
    source = payload.get("source")
    source_html = (f'<p class="src">{html.escape(source)} \u00b7 generated by '
                   f"oss_benchmark_diff_table.py (schema {SCHEMA})</p>"
                   if isinstance(source, str) and source.strip() else
                   f'<p class="src">generated by oss_benchmark_diff_table.py '
                   f"(schema {SCHEMA})</p>")

    body = "".join(
        "<tr>"
        f"<th scope=\"row\">{r['tool_display']}</th>"
        f"<td>{html.escape(r['label'])}</td>"
        f"<td class=\"num\">{html.escape(r['base_text'])}</td>"
        f"<td class=\"num\">{html.escape(r['cand_text'])}</td>"
        f"<td class=\"delta {r['status']}\">{html.escape(r['delta_text'])}</td>"
        f"<td><span class=\"s {r['status']}\">{r['status']}</span></td>"
        "</tr>"
        for r in rows
    )

    doc = (
        "<!doctype html>\n"
        "<html lang=\"en\">\n<head>\n"
        "<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        f"<title>{html.escape(page_title)}</title>\n"
        f"{_STYLE}\n</head>\n<body>\n<main>\n"
        f"<h1>{html.escape(page_title)}</h1>\n"
        f"{source_html}\n"
        "<table>\n"
        f"<caption>Benchmark diff: {html.escape(base['label'])} (baseline) vs "
        f"{html.escape(cand['label'])} (candidate) \u2014 worst status first; "
        "values are direct text, colour is secondary.</caption>\n"
        "<thead>\n<tr>"
        "<th scope=\"col\">Tool</th>"
        "<th scope=\"col\">Metric</th>"
        f"<th scope=\"col\">{html.escape(base['label'])}</th>"
        f"<th scope=\"col\">{html.escape(cand['label'])}</th>"
        "<th scope=\"col\">\u0394</th>"
        "<th scope=\"col\">Status</th>"
        "</tr>\n</thead>\n"
        f"<tbody>\n{body}\n</tbody>\n</table>\n"
        "<p class=\"foot\">Zero-CDN law: inline styles only, no scripts, no "
        "external references. Determinism law: byte-identical output for "
        "identical input.</p>\n"
        "</main>\n</body>\n</html>\n"
    )
    return doc, violations


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input", required=True,
                    help=f"diff JSON (schema {SCHEMA})")
    ap.add_argument("--out", default="", help="write HTML here (atomic); default stdout")
    ap.add_argument("--title", default="", help="override the page title")
    ap.add_argument("--json", action="store_true",
                    help="compact sha256/bytes/rows payload on stdout")
    args = ap.parse_args(argv)

    src = Path(args.input)
    try:
        raw = src.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"read_error: {src}: {exc}", file=sys.stderr)
        return 1
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"bad_json: {src}: {exc}", file=sys.stderr)
        return 1

    doc, violations = build_html(payload, title=args.title or None)
    if violations:
        for v in violations:
            print(f"violation row={v['row']} kind={v['kind']}: {v['detail']}",
                  file=sys.stderr)
        return 2

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        _atomic_write(out_path, doc)
    elif not args.json:
        sys.stdout.write(doc)

    if args.json:
        print(json.dumps(
            {"sha256": hashlib.sha256(doc.encode("utf-8")).hexdigest(),
             "bytes": len(doc.encode("utf-8")),
             "rows": doc.count("<tr><th scope=\"row\">")},
            separators=(",", ":"),
        ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
