#!/usr/bin/env python3
"""test_tool_error_recovery_flowchart_pins.py — Wave 205 pins (24 laws).

Harness mirrors test_bbox_overlay_compare_pins.py (w204): importlib-load the
tool, drive the CLI as a subprocess from the repo root, and merge the
example fixture for doc-level mutations.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "tool_error_recovery_flowchart.py"
EXAMPLE = ROOT / "tools" / "tool_error_recovery_flowchart_example.json"
DOGFOOD = ROOT / "runs" / "tool-error-recovery-flowchart" / "preview.html"


def _tool():
    spec = importlib.util.spec_from_file_location("tfc_tool", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def doc():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def _tmp(d) -> str:
    f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                    encoding="utf-8")
    if isinstance(d, str):
        f.write(d)
    else:
        json.dump(d, f)
    f.close()
    return f.name


def run(path: str, *extra: str):
    return subprocess.run([sys.executable, str(TOOL), path, *extra],
                          cwd=ROOT, capture_output=True, text=True)


def run_doc(d, *extra):
    return run(_tmp(d), *extra)


def _mut(**kw):
    d = doc()
    d.update(kw)
    return d


def test_pin01_schema_and_render_contract():
    t = _tool()
    assert t.SCHEMA == "l3-portfolio/tool-error-recovery-flowchart/v1"
    mode, html, env = t.render(doc())
    assert mode == "explicit"
    assert html.startswith("<!doctype html>")
    for k in ("schema", "title", "version", "mode", "n_nodes", "n_edges",
              "node_census", "edge_census", "n_terminals", "n_back_edges",
              "has_cycle", "orphan_nodes", "n_paths", "max_depth",
              "html_bytes", "html_sha256"):
        assert k in env, k


def test_pin02_out_receipt_and_atomic_write():
    t = _tool()
    _, html, _ = t.render(doc())
    with tempfile.TemporaryDirectory() as td:
        r = run_doc(doc(), "--out", td)
        assert r.returncode == 0, r.stderr
        assert "wrote" in r.stderr
        p = Path(td) / "preview.html"
        assert p.exists() and p.read_text(encoding="utf-8") == html


def test_pin03_mode_gates():
    both = _mut(synthetic={"seed": 1, "n_paths": 2})
    assert "mode_exclusive" in run_doc(both).stderr
    neither = {k: v for k, v in doc().items() if k not in ("nodes", "edges")}
    assert "empty_nodes" in run_doc(neither).stderr
    no_seed = {"schema": _tool().SCHEMA,
               "synthetic": {"n_paths": 2}}
    assert "synthetic_incomplete" in run_doc(no_seed).stderr


def test_pin04_validation_battery():
    sc = _tool().SCHEMA
    base_nodes = doc()["nodes"]
    cases = [
        ("[1]", (), "not_object"),
        (_mut(schema="x"), (), "bad_schema"),
        ({"schema": sc, "synthetic": {"seed": "x", "n_paths": 2}}, (),
         "bad_seed"),
        ({"schema": sc, "synthetic": {"seed": 1, "n_paths": 0}}, (),
         "bad_n_paths"),
        ({"schema": sc, "synthetic": {"seed": 1, "n_paths": 9}}, (),
         "bad_n_paths"),
        (_mut(version=""), (), "bad_version"),
        (_mut(title=""), (), "bad_title"),
        (_mut(nodes="x"), (), "bad_nodes"),
        (_mut(nodes=[]), (), "empty_nodes"),
        (_mut(nodes=[1]), (), "bad_node"),
        (_mut(nodes=[{"kind": "start", "label": "x"}]), (), "bad_node_id"),
        (_mut(nodes=[dict(base_nodes[0]), dict(base_nodes[0])]), (),
         "dup_node_id"),
        (_mut(nodes=[{"id": "x", "kind": "nope", "label": "x"}]), (),
         "bad_node_kind"),
        (_mut(nodes=[{"id": "x", "kind": "start", "label": ""}]), (),
         "bad_node_label"),
        (_mut(edges="x"), (), "bad_edges"),
        (_mut(edges=[1]), (), "bad_edge"),
        (_mut(edges=[{"to": "c", "kind": "success"}]), (), "bad_edge_from"),
        (_mut(edges=[{"from": "s", "kind": "success"}]), (), "bad_edge_to"),
        (_mut(edges=[{"from": "s", "to": "c", "kind": "nope"}]), (),
         "bad_edge_kind"),
        (_mut(edges=[{"from": "s", "to": "c", "kind": "success",
                      "label": 5}]), (), "bad_edge_label"),
        (_mut(edges=doc()["edges"] + [{"from": "s", "to": "zzz",
                                       "kind": "success"}]), (),
         "dangling_edge"),
        (_mut(edges=doc()["edges"] + [{"from": "s", "to": "c",
                                       "kind": "success"}]), (),
         "dup_edge"),
        ({"schema": sc,
          "nodes": [{"id": "c", "kind": "tool_call", "label": "x"},
                    {"id": "ok", "kind": "resolve", "label": "y"}],
          "edges": []}, (), "no_start"),
        ({"schema": sc,
          "nodes": [{"id": "s", "kind": "start", "label": "x"},
                    {"id": "c", "kind": "tool_call", "label": "y"}],
          "edges": []}, (), "no_terminal"),
        ("nope{", (), "bad_json"),
    ]
    for d, extra, kind in cases:
        r = run_doc(d, *extra)
        assert r.returncode == 2, (kind, r.stderr)
        assert kind in r.stderr, (kind, r.stderr)
    # io: --out over an existing FILE
    with tempfile.NamedTemporaryFile() as f:
        r = run(_tmp(doc()), "--out", f.name)
        assert r.returncode == 2 and "io:" in r.stderr, r.stderr


def test_pin05_synthetic_determinism():
    t = _tool()
    d = {"schema": t.SCHEMA, "synthetic": {"seed": 7, "n_paths": 3}}
    m1, h1, e1 = t.render(d)
    m2, h2, e2 = t.render(d)
    assert m1 == m2 == "synthetic"
    assert h1 == h2 and e1["html_sha256"] == e2["html_sha256"]
    assert e1["n_paths"] == 3


def test_pin06_synthetic_structure():
    t = _tool()
    d = {"schema": t.SCHEMA, "synthetic": {"seed": 11, "n_paths": 4}}
    mode, nodes, edges, n_paths = t._nodes_and_edges(d)
    ids = [n["id"] for n in nodes]
    assert ids[0] == "syn-start"
    assert all(re.match(r"^p\d+-", i) for i in ids[1:])
    st = t.stats(nodes, edges, n_paths)
    assert st["node_census"]["start"] == 1
    assert st["n_terminals"] == n_paths
    assert st["has_cycle"] == (st["n_back_edges"] > 0)
    assert sum(1 for n in nodes if n["kind"] == "resolve") + \
        sum(1 for n in nodes if n["kind"] == "escalate") == n_paths


def test_pin07_layout_laws():
    t = _tool()
    mode, nodes, edges, _ = t._nodes_and_edges(doc())
    pos, depth, maxd, orphans = t.layout(nodes, edges)
    assert orphans == [] and maxd == 5
    assert depth == {"s": 0, "c": 1, "e": 2, "r1": 3, "r2": 3, "f": 4,
                     "ok": 5, "up": 5}
    for nid, (x, y, d) in pos.items():
        assert x == t.MARGIN + d * t.COL_W, nid
    # same-depth column keeps input order: r1 (index 3) above r2 (index 4)
    assert pos["r1"][1] < pos["r2"][1]
    # forward edge f->ok anchors right-center -> left-center
    fx, fy, _ = pos["f"]
    ox, oy, _ = pos["ok"]
    assert ox > fx and abs(fy - oy) < t.ROW_H


def test_pin08_back_edge_law():
    t = _tool()
    mode, nodes, edges, n_paths = t._nodes_and_edges(doc())
    st = t.stats(nodes, edges, n_paths)
    assert st["n_back_edges"] == 1 and st["has_cycle"] is True
    depth = st["depth"]
    backs = [(e["from"], e["to"]) for e in edges
             if depth[e["to"]] < depth[e["from"]]]
    assert backs == [("r1", "e")]


def test_pin09_orphan_law():
    t = _tool()
    d = _mut(nodes=doc()["nodes"] + [{"id": "z", "kind": "resolve",
                                      "label": "z"}])
    mode, nodes, edges, n_paths = t._nodes_and_edges(d)
    st = t.stats(nodes, edges, n_paths)
    assert st["orphans"] == ["z"]
    assert st["depth"]["z"] == st["max_depth"] + 1
    pos, depth, maxd, orphans = t.layout(nodes, edges)
    assert pos["z"][0] == t.MARGIN + (st["max_depth"] + 1) * t.COL_W


def test_pin10_census_sums():
    t = _tool()
    _, html, env = t.render(doc())
    assert env["n_nodes"] == 8 and env["n_edges"] == 9
    assert sum(env["node_census"].values()) == env["n_nodes"]
    assert sum(env["edge_census"].values()) == env["n_edges"]
    assert set(env["node_census"]) == set(t.NODE_KINDS)
    assert set(env["edge_census"]) == set(t.EDGE_KINDS)


def test_pin11_no_start_no_terminal_kinds():
    sc = _tool().SCHEMA
    r1 = run_doc({"schema": sc,
                  "nodes": [{"id": "c", "kind": "tool_call", "label": "x"},
                            {"id": "ok", "kind": "resolve", "label": "y"}],
                  "edges": []})
    assert "no_start" in r1.stderr
    r2 = run_doc({"schema": sc,
                  "nodes": [{"id": "s", "kind": "start", "label": "x"},
                            {"id": "c", "kind": "tool_call", "label": "y"}],
                  "edges": []})
    assert "no_terminal" in r2.stderr


def test_pin12_a11y_triad():
    _, html, _ = _tool().render(doc())
    assert html.count('id="tfc-t-0"') == 1
    assert html.count('id="tfc-d-0"') == 1
    assert html.count('aria-labelledby="tfc-t-0 tfc-d-0"') == 1
    assert 'class="tfc-svg"' in html and 'role="img"' in html


def test_pin13_escape_law():
    _, html, _ = _tool().render(doc())
    # label legitimately appears twice: node <text> + a11y desc
    assert html.count("search_web &lt;b&gt;") == 2
    assert "search_web <b>" not in html
    assert "<title>Retry &amp; Fallback &lt;flow&gt; &lt;b&gt;</title>" \
        in html


def test_pin14_zero_cdn_law():
    _, html, _ = _tool().render(doc())
    for pat in ("<link", "src=", "@import", "http", "xmlns"):
        assert pat not in html, pat


def test_pin15_theme_laws():
    _, html, _ = _tool().render(doc())
    assert "#0d1117" in html
    assert "prefers-color-scheme:light" in html
    assert "@media print" in html


def test_pin16_dash_identity_law():
    _, html, _ = _tool().render(doc())
    assert "stroke-dasharray:6 4" in html      # retry
    assert "stroke-dasharray:2 3" in html      # fallback
    assert "stroke-dasharray:8 3 2 3" in html  # fail
    assert ".tfc-e-success{stroke:#58a6ff}" in html  # solid, no dasharray


def test_pin17_node_text_law():
    _, html, _ = _tool().render(doc())
    for word in ("TOOL_CALL", "rate_limit", "RETRY", "FALLBACK", "ESCALATE",
                 "backoff 2s", "search_web &lt;b&gt;", "human", "429",
                 "still 429"):
        assert word in html, word


def test_pin18_legend_law():
    t = _tool()
    _, html, _ = t.render(doc())
    assert html.count('class="tfc-legend"') == 1
    assert html.count("<span>") == 11
    for k in t.NODE_KINDS + t.EDGE_KINDS:
        assert f"</svg> {k}</span>" in html, k


def test_pin19_example_totals():
    _, _, env = _tool().render(doc())
    assert env["n_nodes"] == 8 and env["n_edges"] == 9
    assert env["node_census"] == {"start": 1, "tool_call": 1, "error": 1,
                                  "retry": 2, "fallback": 1, "resolve": 1,
                                  "escalate": 1}
    assert env["edge_census"] == {"success": 2, "retry": 3, "fallback": 2,
                                  "fail": 2}
    assert env["n_terminals"] == 2
    assert env["n_back_edges"] == 1 and env["has_cycle"] is True
    assert env["orphan_nodes"] == []
    assert env["n_paths"] == 0 and env["max_depth"] == 5
    assert env["mode"] == "explicit" and env["version"] == "fixture-1"
    assert env["title"] == "Retry & Fallback <flow> <b>"


def test_pin20_bytes_and_sha():
    t = _tool()
    _, html, env = t.render(doc())
    assert env["html_bytes"] == len(html.encode("utf-8"))
    assert env["html_sha256"] == \
        hashlib.sha256(html.encode("utf-8")).hexdigest()


def test_pin21_snippet_law():
    r = run_doc(doc(), "--snippet")
    out = r.stdout
    assert r.returncode == 0 and out.startswith("<style>")
    assert "<svg" in out and "<!doctype" not in out and "<html" not in out


def test_pin22_quiet_law():
    with tempfile.TemporaryDirectory() as td:
        r = run_doc(doc(), "--out", td, "--quiet")
        assert r.returncode == 0
        assert r.stderr == ""
        assert (Path(td) / "preview.html").exists()


def test_pin23_dup_laws():
    sc = _tool().SCHEMA
    d1 = _mut(nodes=doc()["nodes"] + [{"id": "s", "kind": "start",
                                       "label": "again"}])
    assert "dup_node_id" in run_doc(d1).stderr
    d2 = _mut(edges=doc()["edges"] + [{"from": "s", "to": "c",
                                       "kind": "success"}])
    assert "dup_edge" in run_doc(d2).stderr


def test_pin24_dogfood_drift():
    _, html, _ = _tool().render(doc())
    assert DOGFOOD.exists(), "dogfood preview.html missing"
    assert DOGFOOD.read_text(encoding="utf-8") == html