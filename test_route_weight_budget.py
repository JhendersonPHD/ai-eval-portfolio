#!/usr/bin/env python3
"""W192 pins for tools/route_weight_budget.py (JSON->MD route-weight CLI).

P1 clean fixture rc 0 · P2 every B/E law planted · P3 B1 inclusivity boundary ·
P4 B2 measures transfer not raw · P5 B3 both directions · P6 B4 unknown kind ·
P7 B5 route without html · P8 B6 zero/negative · P9 E0 non-object + missing key
· P10 four-step ceiling resolution chain · P11 route-total + js-share chains ·
P12 advisories are rc-neutral · P13 A3 names every route · P14 R0 rc-1 laws ·
P15 determinism (NO CLOCK) · P16 source scan for clock/random · P17 --md
artifacts + GFM column-count parity · P18 --json/--quiet · P19 example CLI
end-to-end · P20 six-kind model completeness · P21 _cell pipe escaping ·
P22 empty routes list. tmp_path fixtures only; NO dogfood paths; NO CLOCK.
"""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "route_weight_budget.py"
EXAMPLE = REPO / "tools" / "route_weight_budget_example.json"
FIX = REPO / "fixtures" / "route-weight-budget"


def _load():
    spec = importlib.util.spec_from_file_location("route_weight_budget_w192",
                                                  TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load()


def _fixture(name):
    return json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))


def _route(report, rid):
    for r in report["routes"]:
        if r["id"] == rid:
            return r
    raise AssertionError(f"no route {rid!r} in {report['routes']}")


def _asset(report, rid, aid):
    for a in _route(report, rid)["assets_detail"]:
        if a["id"] == aid:
            return a
    raise AssertionError(f"no asset {aid!r} on route {rid!r}")


def _kinds(report):
    return sorted(f["kind"] for f in report["findings"])


def _table_rows(md):
    """GFM tables -> list of tables, each a list of cell lists."""
    tables, cur = [], []
    for line in md.splitlines():
        if line.lstrip().startswith("|"):
            cur.append([c.strip() for c in
                        re.split(r"(?<!\\)\|", line.strip())[1:-1]])
        elif cur:
            tables.append(cur)
            cur = []
    if cur:
        tables.append(cur)
    return tables


def _man(*assets, **route_over):
    """A one-route manifest; keeps the nested literals readable."""
    route = {"id": "r", "assets": list(assets)}
    route.update(route_over)
    return {"routes": [route]}


# P1 clean fixture -> rc 0, zero findings, zero advisories --------------------
def test_p1_clean():
    rep = M.audit_manifest(_fixture("clean"))
    assert rep["error"] is None
    assert rep["routes_seen"] == 3 and rep["assets_seen"] == 13
    assert rep["findings"] == [], rep["findings"]
    assert rep["advisories"] == [], rep["advisories"]
    assert M.main(["--manifest", str(FIX / "clean.json"), "--quiet"]) == 0


# P2 the defects fixture plants every B/E law ---------------------------------
def test_p2_defects_plant_every_law():
    rep = M.audit_manifest(_fixture("defects"))
    assert sorted(set(_kinds(rep))) == sorted([
        "asset_over_ceiling",     # B1 bundle.js over the 150 KiB js ceiling
        "route_over_budget",      # B2 planted route over 1 MiB
        "transfer_exceeds_raw",   # B3 font.woff2 48000 > 40000
        "unknown_kind",           # B4 kind "wasm"
        "route_without_html",     # B5 the no-html route
        "nonpositive_size",       # B6 empty.css bytes 0 + transfer 0 + neg.html
        "entry_incomplete",       # E0 missing kind + non-object asset
    ]), _kinds(rep)
    counts = {}
    for k in _kinds(rep):
        counts[k] = counts.get(k, 0) + 1
    assert counts["nonpositive_size"] == 3      # two zeros and one negative
    assert counts["entry_incomplete"] == 2      # missing key + non-object
    assert counts["asset_over_ceiling"] == 1
    assert rep["finding_kinds"] == counts       # the report's counts agree
    assert M.main(["--manifest", str(FIX / "defects.json"), "--quiet"]) == 2


# P3 B1 is INCLUSIVE: landing on the ceiling is on budget ---------------------
def test_p3_b1_inclusive_boundary():
    def probe(size):
        rep = M.audit_manifest({"routes": [{"id": "r", "assets": [
            {"id": "a.html", "kind": "html", "bytes": 1000},
            {"id": "a.js", "kind": "js", "bytes": size}]}]})
        return [f for f in rep["findings"] if f["law"] == "B1"]

    assert probe(M.DEFAULT_CEILINGS["js"]) == []          # exactly on budget
    assert len(probe(M.DEFAULT_CEILINGS["js"] + 1)) == 1  # one byte over
    assert probe(1) == []                                 # far under


# P4 B2 weighs MEASURED bytes, not raw disk bytes -----------------------------
def test_p4_b2_uses_measured():
    # raw 900 KB each (1.8 MB total, over budget) but 9 KB transfer each.
    rep = M.audit_manifest({"routes": [{"id": "r", "assets": [
        {"id": "a.html", "kind": "html", "bytes": 900000,
         "transfer_bytes": 4500},
        {"id": "b.css", "kind": "css", "bytes": 900000,
         "transfer_bytes": 4500}]}]})
    assert [f for f in rep["findings"] if f["law"] == "B2"] == []
    route = _route(rep, "r")
    assert route["total_bytes"] == 9000.0
    assert route["over_budget"] is False
    assert route["headroom_bytes"] == M.DEFAULT_ROUTE_TOTAL - 9000.0
    # ... and without transfer_bytes the raw sizes count and B2 fires.
    rep2 = M.audit_manifest({"routes": [{"id": "r", "assets": [
        {"id": "a.html", "kind": "html", "bytes": 900000},
        {"id": "b.css", "kind": "css", "bytes": 900000}]}]})
    assert len([f for f in rep2["findings"] if f["law"] == "B2"]) == 1


# P5 B3 fires only when transfer GROWS the file -------------------------------
def test_p5_b3_direction():
    rep = M.audit_manifest(_man({"id": "a.html", "kind": "html",
                                 "bytes": 40000, "transfer_bytes": 48000}))
    assert len([f for f in rep["findings"] if f["law"] == "B3"]) == 1
    rep2 = M.audit_manifest(_man({"id": "a.html", "kind": "html",
                                  "bytes": 40000, "transfer_bytes": 9000}))
    assert [f for f in rep2["findings"] if f["law"] == "B3"] == []


# P6 B4 unknown kind: no ceiling, source "none", still weighed ----------------
def test_p6_unknown_kind():
    rep = M.audit_manifest({"routes": [{"id": "r", "assets": [
        {"id": "a.html", "kind": "html", "bytes": 1000},
        {"id": "w.wasm", "kind": "wasm", "bytes": 30000}]}]})
    b4 = [f for f in rep["findings"] if f["law"] == "B4"]
    assert len(b4) == 1 and "wasm" in b4[0]["detail"]
    a = _asset(rep, "r", "w.wasm")
    assert a["ceiling"] is None and a["ceiling_source"] == "none"
    # unknown kinds still count toward the route total
    assert _route(rep, "r")["total_bytes"] == 31000.0
    # kind casing is normalised, so "JS" is budgeted as js and is not B4
    rep2 = M.audit_manifest({"routes": [{"id": "r", "assets": [
        {"id": "a.html", "kind": "HTML", "bytes": 1000},
        {"id": "a.js", "kind": "JS", "bytes": 1000}]}]})
    assert rep2["findings"] == []


# P7 B5 a route that serves no document ---------------------------------------
def test_p7_route_without_html():
    rep = M.audit_manifest({"routes": [{"id": "r", "assets": [
        {"id": "a.css", "kind": "css", "bytes": 20480}]}]})
    b5 = [f for f in rep["findings"] if f["law"] == "B5"]
    assert len(b5) == 1 and "no kind=html" in b5[0]["detail"]
    # an image-only route is also caught; a font+html route is not
    assert [f for f in M.audit_manifest({"routes": [{"id": "r", "assets": [
        {"id": "a.html", "kind": "html", "bytes": 100},
        {"id": "f.woff2", "kind": "font", "bytes": 100}]}]})["findings"]
        if f["law"] == "B5"] == []


# P8 B6 zero and negative declared sizes --------------------------------------
def test_p8_nonpositive_sizes():
    rep = M.audit_manifest({"routes": [{"id": "r", "assets": [
        {"id": "z.css", "kind": "css", "bytes": 0},
        {"id": "n.html", "kind": "html", "bytes": -1},
        {"id": "t.js", "kind": "js", "bytes": 1000, "transfer_bytes": 0},
        {"id": "ok.html", "kind": "html", "bytes": 1000}]}]})
    b6 = [f for f in rep["findings"] if f["law"] == "B6"]
    assert len(b6) == 3, b6
    assert any("bytes 0" in f["detail"] for f in b6)
    assert any("bytes -1" in f["detail"] for f in b6)
    assert any("transfer_bytes 0" in f["detail"] for f in b6)
    # a string size is parsed, not rejected
    assert M.audit_manifest({"routes": [{"id": "r", "assets": [
        {"id": "s.html", "kind": "html", "bytes": "1000"}]}]})["findings"] == []


# P9 E0 non-object records and missing required keys --------------------------
def test_p9_entry_incomplete():
    rep = M.audit_manifest({"routes": [
        "not-a-route",
        {"id": "no-assets"},
        {"id": "assets-not-list", "assets": "nope"},
        {"path": "/x/", "assets": [{"kind": "html", "bytes": 1}]},
        {"id": "r", "assets": ["not-an-asset", {"id": "a", "bytes": 1}]}]})
    e0 = [f for f in rep["findings"] if f["law"] == "E0"]
    details = " ".join(f["detail"] for f in e0)
    assert "not an object" in details                      # bad route + asset
    assert "missing required key 'assets'" in details
    assert "missing required key 'id'" in details
    assert "assets is str, not a list" in details
    assert "missing required key 'kind'" in details


# P10 the four-step ceiling resolution chain ----------------------------------
def test_p10_ceiling_resolution():
    rep = M.audit_manifest(_fixture("resolution"))
    assert _asset(rep, "r-builtin", "b.html")["ceiling"] == 65536
    assert _asset(rep, "r-builtin", "b.html")["ceiling_source"] == "builtin"
    assert _asset(rep, "r-builtin", "b.js")["ceiling"] == 100000
    assert _asset(rep, "r-builtin", "b.js")["ceiling_source"] == "manifest.defaults"
    assert _asset(rep, "r-route", "r.js")["ceiling"] == 12000
    assert _asset(rep, "r-route", "r.js")["ceiling_source"] == "route.ceilings"
    assert _asset(rep, "r-asset", "a.js")["ceiling"] == 8000
    assert _asset(rep, "r-asset", "a.js")["ceiling_source"] == "asset.ceiling_bytes"
    # and the asset override is what makes B1 fire there
    assert len([f for f in rep["findings"]
                if f["law"] == "B1" and "a.js" in f["detail"]]) == 1
    # a non-positive override falls through instead of dividing by zero
    rep2 = M.audit_manifest({"defaults": {"js": 0}, "routes": [{"id": "r",
        "assets": [{"id": "a.js", "kind": "js", "bytes": 100}]}]})
    assert _asset(rep2, "r", "a.js")["ceiling_source"] == "builtin"


# P11 route-total and js-share resolution chains ------------------------------
def test_p11_budget_resolution():
    rep = M.audit_manifest(_fixture("resolution"))
    assert _route(rep, "r-builtin")["total_budget"] == 200000
    assert _route(rep, "r-builtin")["total_budget_source"] == "manifest.defaults"
    assert _route(rep, "r-route")["total_budget"] == 60000
    assert _route(rep, "r-route")["total_budget_source"] == "route.route_total"
    assert _route(rep, "r-asset")["total_budget_source"] == "manifest.defaults"
    assert _route(rep, "r-builtin")["js_share_max_pct"] == 25.0
    assert _route(rep, "r-builtin")["js_share_max_source"] == "manifest.defaults"
    assert M.DEFAULT_ROUTE_TOTAL == 1048576
    assert M.DEFAULT_JS_SHARE_MAX_PCT == 40.0


# P12 advisories never change the exit code -----------------------------------
def test_p12_advisories_rc_neutral():
    rep = M.audit_manifest(_fixture("advisories"))
    assert rep["findings"] == [], rep["findings"]
    assert sorted(a["law"] for a in rep["advisories"]) == ["A1", "A2", "A3"]
    assert M.main(["--manifest", str(FIX / "advisories.json"), "--quiet"]) == 0
    # A1 boundary: exactly 90% of the ceiling is the first advisory byte
    css = M.DEFAULT_CEILINGS["css"]
    near = M.audit_manifest({"routes": [{"id": "r", "assets": [
        {"id": "h.html", "kind": "html", "bytes": 1000},
        {"id": "a.css", "kind": "css", "bytes": int(0.90 * css) - 1}]}]})
    assert near["advisories"] == []
    at = M.audit_manifest({"routes": [{"id": "r", "assets": [
        {"id": "h.html", "kind": "html", "bytes": 1000},
        {"id": "a.css", "kind": "css", "bytes": int(0.90 * css)}]}]})
    assert [a["law"] for a in at["advisories"]] == ["A1"]


# P13 A3 names every route the asset is shared across -------------------------
def test_p13_shared_asset():
    rep = M.audit_manifest(_fixture("advisories"))
    a3 = [a for a in rep["advisories"] if a["law"] == "A3"]
    assert len(a3) == 1
    assert "shared.css" in a3[0]["detail"]
    assert "shared-a" in a3[0]["detail"] and "shared-b" in a3[0]["detail"]
    # the same asset once is not an advisory
    solo = M.audit_manifest({"routes": [{"id": "r", "assets": [
        {"id": "h.html", "kind": "html", "bytes": 1000},
        {"id": "s.css", "kind": "css", "bytes": 1000}]}]})
    assert solo["advisories"] == []


# P14 R0 fail-closed: every IO/parse failure is rc 1 --------------------------
def test_p14_io_rc(tmp_path):
    assert M.main(["--manifest", str(tmp_path / "nope.json"),
                   "--quiet"]) == 1
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert M.main(["--manifest", str(bad), "--quiet"]) == 1
    nonobj = tmp_path / "list.json"
    nonobj.write_text("[1, 2]", encoding="utf-8")
    assert M.main(["--manifest", str(nonobj), "--quiet"]) == 1
    noroutes = tmp_path / "nr.json"
    noroutes.write_text(json.dumps(_fixture("broken")), encoding="utf-8")
    assert M.main(["--manifest", str(noroutes), "--quiet"]) == 1
    rep = M.audit_manifest(_fixture("broken"))
    assert rep["error"] == "manifest.routes is not a list"
    # an empty routes list is NOT an error
    empty = tmp_path / "empty.json"
    empty.write_text(json.dumps({"routes": []}), encoding="utf-8")
    assert M.main(["--manifest", str(empty), "--quiet"]) == 0


# P15 determinism: same manifest twice -> byte-identical output ---------------
def test_p15_determinism():
    man = _fixture("defects")
    a = M.audit_manifest(man)
    b = M.audit_manifest(man)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    md1 = M._render_md(a, "x.json")
    md2 = M._render_md(M.audit_manifest(_fixture("defects")), "x.json")
    assert md1 == md2
    # findings and advisories are sorted, not insertion-ordered
    assert a["findings"] == sorted(a["findings"],
                                   key=lambda f: (f["route"], f["law"],
                                                  f["kind"], f["detail"]))
    assert a["advisories"] == sorted(a["advisories"],
                                     key=lambda f: (f["route"], f["law"],
                                                    f["kind"], f["detail"]))


# P16 NO CLOCK: nothing in the source reads a clock or a random source --------
def test_p16_no_clock():
    src = TOOL.read_text(encoding="utf-8")
    for banned in ("import time", "import datetime", "import random",
                   "time.time()", "time.monotonic", "time.perf_counter",
                   "getmtime", "strftime", "uuid", "os.urandom"):
        assert banned not in src, f"clock/random source: {banned!r}"


# P17 --md artifacts + GFM column-count parity in every table -----------------
def test_p17_md(tmp_path, monkeypatch):
    monkeypatch.setattr(M, "REPO", tmp_path)
    mf = tmp_path / "m.json"
    mf.write_text(json.dumps(_fixture("defects")), encoding="utf-8")
    assert M.main(["--manifest", str(mf), "--md", "--quiet"]) == 2
    md_path = tmp_path / "reports" / "route-weight-budget-audit.md"
    js_path = tmp_path / "reports" / "route-weight-budget-audit.json"
    assert md_path.is_file() and js_path.is_file()
    text = md_path.read_text(encoding="utf-8")
    for heading in ("# Static route weight & JS-bundle budget audit (W192)",
                    "## Budgets in force", "## Route weight",
                    "## JS share", "## Findings"):
        assert heading in text, heading
    rep = json.loads(js_path.read_text(encoding="utf-8"))
    assert rep["schema"] == M.SCHEMA == "l3-portfolio/route-weight-budget/v1"
    # every table: one header row, and every row the header's column count
    tables = _table_rows(text)
    assert len(tables) >= 4, len(tables)
    for t in tables:
        assert len(t[0]) == len(t[1]), f"delimiter row mismatch: {t[:2]}"
        widths = {len(row) for row in t}
        assert widths == {len(t[0])}, f"ragged table: {widths} vs {len(t[0])}"
    # the route-weight table carries exactly one column per budgeted kind
    rw = next(t for t in tables if t[0][:3] == ["route", "path", "assets"])
    assert rw[0][3:3 + len(M.KINDS)] == [f"`{k}`" for k in M.KINDS]
    # the route table has a row per route
    assert len(rw) - 2 == rep["routes_seen"]


# P18 --json round-trips; --quiet prints nothing ------------------------------
def test_p18_json_quiet(tmp_path, capsys):
    mf = tmp_path / "m.json"
    mf.write_text(json.dumps(_fixture("clean")), encoding="utf-8")
    assert M.main(["--manifest", str(mf), "--json"]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["routes_seen"] == 3 and rep["assets_seen"] == 13
    assert rep["finding_kinds"] == {}
    M.main(["--manifest", str(mf), "--quiet"])
    assert capsys.readouterr().out == ""


# P19 the shipped example audits end-to-end through the real CLI --------------
def test_p19_example_cli():
    proc = subprocess.run([sys.executable, str(TOOL),
                           "--manifest", str(EXAMPLE), "--quiet"],
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode == 2, proc.stderr   # findings present by design
    rep = M.audit_manifest(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    assert rep["routes_seen"] == 4
    assert set(rep["finding_kinds"]) >= {"asset_over_ceiling",
                                         "route_over_budget",
                                         "transfer_exceeds_raw",
                                         "unknown_kind"}
    # the example is a realistic site: shared css/fonts must raise A3
    assert any(a["law"] == "A3" for a in rep["advisories"])
    # and its three ordinary routes stay clean
    for rid in ("home", "case-studies", "contact"):
        assert _route(rep, rid)["over_budget"] is False
        assert not [f for f in rep["findings"] if f["route"] == rid], rid


# P20 the six-kind model is complete: every kind has a built-in ceiling -------
def test_p20_kind_model():
    assert M.KINDS == ("html", "css", "js", "image", "font", "media")
    assert set(M.DEFAULT_CEILINGS) == set(M.KINDS)
    assert all(v > 0 for v in M.DEFAULT_CEILINGS.values())
    # every default ceiling is overridable through manifest.defaults
    man = {"defaults": {k: 1 for k in M.KINDS}, "routes": [{"id": "r",
           "assets": [{"id": "h.html", "kind": "html", "bytes": 1}]}]}
    rep = M.audit_manifest(man)
    assert rep["ceilings_in_use"]["ceilings"] == {k: 1 for k in M.KINDS}
    assert _asset(rep, "r", "h.html")["ceiling"] == 1
    assert _asset(rep, "r", "h.html")["ceiling_source"] == "manifest.defaults"


# P21 _cell escapes the pipe and collapses whitespace (GFM row integrity) -----
def test_p21_cell_escaping():
    assert M._cell("a|b") == "a\\|b"
    assert M._cell("a\n  b") == "a b"
    assert M._cell("x | y\n z") == "x \\| y z"
    # an embedded pipe must not split a GFM row, inside or outside code spans
    rep = M.audit_manifest({"routes": [
        {"id": "a|b", "path": "/x|y/", "assets": [
            {"id": "h|k.html", "kind": "html", "bytes": 1000},
            {"id": "z|bundle.js", "kind": "js", "bytes": 999999}]}]})
    md = M._render_md(rep, "p.json")
    assert md.count("\\|") >= 3
    for t in _table_rows(md):
        assert len({len(r) for r in t}) == 1, t


# P22 empty manifest: zero routes, zero findings, rc 0 ------------------------
def test_p22_empty():
    rep = M.audit_manifest({"routes": []})
    assert rep["routes_seen"] == 0 and rep["assets_seen"] == 0
    assert rep["routes"] == [] and rep["findings"] == []
    assert M._render_md(rep, "e.json").endswith("\n")
    assert "_No findings._" in M._render_md(rep, "e.json")
