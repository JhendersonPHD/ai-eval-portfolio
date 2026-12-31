#!/usr/bin/env python3
"""test_oss_benchmark_diff_table.py — pins for the zero-CDN OSS benchmark
DIFF TABLE HTML generator (tools/oss_benchmark_diff_table.py).

Covers: example render + a11y, fail-closed violations, rc laws, the
diff law (improved/regressed/tie incl. higher_is_better flip), added/
removed rows, worst-first sort law, version law, zero-CDN law, escape
law, determinism, --out/--json atomicity, and dogfood byte-equality.
Targeted run only (never full-repo pytest).
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "oss_benchmark_diff_table.py"
EXAMPLE = REPO / "tools" / "oss-benchmark-diff-example.json"
DOGFOOD = REPO / "runs" / "oss-benchmark-diff" / "oss_benchmark_diff_table.html"

SCHEMA = "l3-portfolio/oss-benchmark-diff/v1"
EIGHT_TOOLS = [
    "agent-zombie-trace", "cua-ruler-bench", "h3-video-eval",
    "jepa-occlusion-probe", "judge-drift-check", "kv-slo-bench",
    "mcp-firewall-scan", "rag-injection-fuzz",
]
TOOL_RE = re.compile(r'<th scope="row">(.*?)</th>', re.S)


def _run(args, cwd=REPO):
    return subprocess.run([sys.executable, str(TOOL)] + args,
                          capture_output=True, text=True, cwd=str(cwd))


def _mod():
    sys.path.insert(0, str(TOOL.parent))
    import oss_benchmark_diff_table
    return oss_benchmark_diff_table

def _example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def _tool(name, metrics, version=None):
    t = {"name": name, "metrics": metrics}
    if version is not None:
        t["version"] = version
    return t


def _metric(key, label, value, hib=True):
    return {"key": key, "label": label, "value": value,
            "higher_is_better": hib}


def _doc(b_tools, c_tools, **kw):
    doc = {"schema": SCHEMA,
           "baseline": {"label": "b", "tools": b_tools},
           "candidate": {"label": "c", "tools": c_tools}}
    doc.update(kw)
    return doc


def test_example_renders_all_eight_tools():
    r = _run(["--input", str(EXAMPLE)])
    assert r.returncode == 0, r.stderr
    doc = r.stdout
    assert doc.startswith("<!doctype html>")
    assert '<html lang="en">' in doc
    assert "<caption>" in doc and 'scope="col"' in doc
    names = {html_unescape(m).split(" ")[0] for m in TOOL_RE.findall(doc)}
    assert set(EIGHT_TOOLS) <= names, names
    # real matrix deltas: +12 zombie, +40 h3, +33 jepa, +28 judge, +10 kv
    for delta in ("+12", "+40", "+33", "+28", "+10"):
        assert delta in doc, delta
    assert doc.count("+40") == 1 and doc.count("+33") == 1


def html_unescape(s: str) -> str:
    import html
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def test_fail_closed_violations():
    m = _mod()
    cases = [
        ({"schema": "nope"}, "bad_schema"),
        ({"schema": SCHEMA, "candidate": {"label": "c", "tools": []}},
         "snapshot_missing"),
        ({"schema": SCHEMA, "baseline": 5,
          "candidate": {"label": "c", "tools": []}}, "snapshot_not_object"),
        ({"schema": SCHEMA,
          "baseline": {"label": "b"},
          "candidate": {"label": "c", "tools": []}}, "snapshot_tools_missing"),
        ({"schema": SCHEMA,
          "baseline": {"label": "b", "tools": []},
          "candidate": {"label": "c", "tools": []}}, "empty_snapshot"),
        ({"schema": SCHEMA,
          "baseline": {"label": "b", "tools": [{"metrics": []}]},
          "candidate": {"label": "c", "tools": []}}, "snapshot_tool_missing_name"),
    ]
    for payload, kind in cases:
        _doc_html, violations = m.build_html(payload)
        assert violations, (payload, kind)
        assert kind in {v["kind"] for v in violations}, (payload, violations)
        assert violations == sorted(violations, key=lambda v: (v["row"], v["kind"]))
        assert _doc_html == ""


def test_rc_laws(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert _run(["--input", str(bad)]).returncode == 1
    assert _run(["--input", str(REPO / "nope.json")]).returncode == 1
    viol = tmp_path / "viol.json"
    viol.write_text(json.dumps({"schema": "wrong"}), encoding="utf-8")
    r = _run(["--input", str(viol)])
    assert r.returncode == 2 and "bad_schema" in r.stderr


def test_diff_law_improved_regressed_tie():
    m = _mod()
    doc, violations = m.build_html(_doc(
        [_tool("t", [_metric("k", "K", 10)])],
        [_tool("t", [_metric("k", "K", 20), _metric("z", "Z", 5)]),
    ]))
    assert not violations
    assert '<span class="s improved">improved</span>' in doc
    assert ">+10</td>" in doc
    # z is candidate-only -> added
    assert '<span class="s added">added</span>' in doc


def test_higher_is_better_false_flips_status():
    m = _mod()
    doc, _ = m.build_html(_doc(
        [_tool("t", [_metric("k", "K", 0.2, hib=False)])],
        [_tool("t", [_metric("k", "K", 0.9, hib=False)])],
    ))
    assert '<span class="s regressed">regressed</span>' in doc
    assert '<span class="s improved">improved</span>' not in doc


def test_removed_and_sort_worst_first():
    m = _mod()
    # tool A regresses, tool C improves, tool B removed -> rank law
    # (regressed=0, improved=1, tie=2, added=3, removed=4) => A, C, B.
    b = [_tool("a", [_metric("k", "K", 10)]),
         _tool("b", [_metric("k", "K", 5)]),
         _tool("c", [_metric("k", "K", 1)])]
    c = [_tool("a", [_metric("k", "K", 5)]),
         _tool("c", [_metric("k", "K", 2)])]
    doc, violations = m.build_html(_doc(b, c))
    assert not violations
    order = [html_unescape(x.split("<")[0]) for x in TOOL_RE.findall(doc)]
    statuses = re.findall(r'<span class="s (\w+)">', doc)
    assert statuses == ["regressed", "improved", "removed"], statuses
    assert order[0].startswith("a") and order[1].startswith("c") \
        and order[2].startswith("b")


def test_tie_is_zero_delta_muted():
    m = _mod()
    doc, _ = m.build_html(_doc(
        [_tool("t", [_metric("k", "K", 7)])],
        [_tool("t", [_metric("k", "K", 7)])],
    ))
    assert '<span class="s tie">tie</span>' in doc
    assert '<td class="delta tie">0</td>' in doc


def test_version_law():
    m = _mod()
    doc, _ = m.build_html(_doc(
        [_tool("t", [_metric("k", "K", 1)], version="0.1.0")],
        [_tool("t", [_metric("k", "K", 2)], version="0.2.0")],
    ))
    assert "v0.2.0" in doc and "(was v0.1.0)" in doc
    doc2, _ = m.build_html(_doc(
        [_tool("t", [_metric("k", "K", 1)])],
        [_tool("t", [_metric("k", "K", 2)], version="0.2.0")],
    ))
    assert "(was" not in doc2 and "v0.2.0" in doc2


def test_zero_cdn_and_escape_law():
    m = _mod()
    doc, _ = m.build_html(_doc(
        [_tool("<b>evil</b>", [_metric("k", "<i>K</i>", 1)])],
        [_tool("<b>evil</b>", [_metric("k", "<i>K</i>", 2)])],
    ))
    assert "http" not in doc and "https" not in doc
    assert "<script" not in doc and "<link" not in doc and "url(" not in doc
    assert "<b>evil</b>" not in doc.split("</style>")[-1]
    assert "&lt;b&gt;evil&lt;/b&gt;" in doc


def test_determinism():
    m = _mod()
    a, _ = m.build_html(_example())
    b, _ = m.build_html(_example())
    assert a == b


def test_out_json_and_title_override(tmp_path):
    out = tmp_path / "diff.html"
    r = _run(["--input", str(EXAMPLE), "--out", str(out),
              "--title", "Pinned Title", "--json"])
    assert r.returncode == 0, r.stderr
    payload = json.loads(r.stdout)
    assert payload["rows"] == 16  # 8 tools x 2 metrics
    assert payload["sha256"] and payload["bytes"] > 0
    assert out.read_text(encoding="utf-8").startswith("<!doctype html>")
    assert "Pinned Title" in out.read_text(encoding="utf-8")
    assert not list(tmp_path.glob("*.html.tmp"))


def test_dogfood_byte_equality():
    assert DOGFOOD.exists(), "dogfood render missing — run the CLI on the example"
    r = _run(["--input", str(EXAMPLE)])
    assert r.returncode == 0, r.stderr
    assert r.stdout == DOGFOOD.read_text(encoding="utf-8")


# ---- wave 448: CSV/JSON round-trip export ----

EXPORT_SCHEMA = "l3-portfolio/oss-benchmark-diff-export/v1"
COLUMNS = ["baseline_label", "candidate_label", "tool", "key", "label",
           "baseline_value", "candidate_value", "delta", "status"]
NUMERIC = ("baseline_value", "candidate_value", "delta")


def _csv_rows(text):
    import csv
    import io
    rd = csv.DictReader(io.StringIO(text))
    assert rd.fieldnames == COLUMNS
    out = []
    for r in rd:
        row = {}
        for c in COLUMNS:
            v = r[c]
            if c in NUMERIC:
                row[c] = float(v) if v != "" else None
            else:
                row[c] = v
        out.append(row)
    return out


def test_csv_json_export_flags_and_roundtrip(tmp_path):
    csv_path = tmp_path / "diff.csv"
    json_path = tmp_path / "diff.json"
    r = _run(["--input", str(EXAMPLE),
              "--csv-out", str(csv_path), "--json-out", str(json_path)])
    assert r.returncode == 0, r.stderr
    # stdout law: any explicit output flag suppresses the HTML dump
    assert r.stdout == ""
    csv_text = csv_path.read_text(encoding="utf-8")
    doc = json.loads(json_path.read_text(encoding="utf-8"))
    assert doc["schema"] == EXPORT_SCHEMA
    assert doc["columns"] == COLUMNS
    assert csv_text.startswith(",".join(COLUMNS) + "\n")
    # round-trip identity: re-parsed CSV == JSON export rows, exactly
    assert _csv_rows(csv_text) == doc["rows"]
    assert len(doc["rows"]) > 0
    assert not list(tmp_path.glob("*.tmp"))


def test_export_missing_value_null_law(tmp_path):
    m = _mod()
    payload = _doc([_tool("a", [_metric("m", "M", 5.0)])],
                   [_tool("a", [_metric("m", "M", 5.0)]),
                    _tool("b", [_metric("m", "M", 1.0)])])
    items, viols = m.build_export(payload)
    assert viols == []
    added = [it for it in items if it["status"] == "added"]
    assert len(added) == 1
    assert added[0]["baseline_value"] is None and added[0]["delta"] is None
    # empty CSV cell == JSON null (round-trip law)
    row = [r for r in _csv_rows(m.rows_to_csv(items))
           if r["status"] == "added"][0]
    assert row["baseline_value"] is None and row["delta"] is None
    assert row["tool"] == "b"


def test_export_determinism(tmp_path):
    for flag, name in (("--csv-out", "d.csv"), ("--json-out", "d.json")):
        a, b = tmp_path / (name + "a"), tmp_path / (name + "b")
        r1 = _run(["--input", str(EXAMPLE), flag, str(a)])
        r2 = _run(["--input", str(EXAMPLE), flag, str(b)])
        assert r1.returncode == r2.returncode == 0
        assert a.read_bytes() == b.read_bytes()
    assert not list(tmp_path.glob("*.tmp"))


def test_export_sort_worst_first_and_table_parity():
    m = _mod()
    payload = _example()
    items, viols = m.build_export(payload)
    assert viols == []
    ranks = [m.STATUS_RANK[it["status"]] for it in items]
    assert ranks == sorted(ranks)  # worst status first
    doc, _ = m.build_html(payload)
    # parity law: one export row per HTML table row
    assert len(items) == doc.count('<tr><th scope="row">')


def test_export_violations_rc2_no_files(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text('{"schema": "nope"}', encoding="utf-8")
    csv_path = tmp_path / "x.csv"
    json_path = tmp_path / "x.json"
    r = _run(["--input", str(bad),
              "--csv-out", str(csv_path), "--json-out", str(json_path)])
    assert r.returncode == 2 and "bad_schema" in r.stderr
    assert not csv_path.exists() and not json_path.exists()


def test_json_summary_export_rows(tmp_path):
    r = _run(["--input", str(EXAMPLE), "--json",
              "--json-out", str(tmp_path / "d.json")])
    assert r.returncode == 0, r.stderr
    summary = json.loads(r.stdout)
    assert summary["export_rows"] == summary["rows"]
    assert summary["rows"] > 0
    assert "sha256" in summary and "bytes" in summary
