#!/usr/bin/env python3
"""test_port_table_a11y_audit_cli.py — W467 table-contract gate (offline).

Five tests, tmp_path fixtures only, zero network, zero repo reads. Run from
the repo root:  python3 -m pytest scripts/test_port_table_a11y_audit_cli.py -q
"""
from __future__ import annotations

import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import port_table_a11y_audit_cli as m  # noqa: E402


def page(tmp_path: Path, name: str, html: str) -> Path:
    p = tmp_path / name
    p.write_text(html, encoding="utf-8")
    return p


def run(args: list) -> tuple:
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = m.main(args)
    return rc, buf.getvalue()


def laws(out_json: str, key: str = "findings"):
    return [f["law"] for f in json.loads(out_json)[key]]


def test_grid_widths_rowspan_colspan_clamp():
    tb = m.TreeBuilder()
    tb.feed("<table><tr><th colspan=2>h</th><td>a</td></tr>"
            "<tr><td rowspan=2>t</td><td>b</td><td>c</td></tr>"
            "<tr><td>d</td><td>e</td></tr></table>")
    tbl = next(e for e in m.walk(tb.root) if e.tag == "table")
    assert m.grid_widths(m.rows_of(tbl)) == [3, 3, 3]
    assert m.cell_span("x") == 1 and m.cell_span("0") == 1
    assert m.cell_span("99") == 50           # WHATWG clamp
    assert m.col_span(None) == (1, False)
    assert m.col_span("-3") == (1, True)      # invalid -> 1 flagged


# ---------------------------------------------------------------- K1/K2/K3
def test_contract_laws_fire_and_clean_passes(tmp_path):
    bad = page(tmp_path, "bad.html", """<!doctype html><html><body>
<table><tr><th>Metric</th><th>Value</th></tr>
<tr><td>Recall</td><td>0.91</td></tr></table></body></html>""")
    clean = page(tmp_path, "clean.html", """<!doctype html><html><body>
<table aria-labelledby="cap"><caption id="cap">Eval metrics</caption>
<thead><tr><th scope="col">Metric</th><th scope="col">Value</th></tr></thead>
<tbody><tr><td>Recall</td><td>0.91</td></tr></tbody></table>
</body></html>""")
    layout = page(tmp_path, "layout.html", """<!doctype html><html><body>
<table role="presentation"><tr><td>x</td><td>nav</td></tr>
</table></body></html>""")
    rc, out = run(["--page", str(bad), "--repo", str(tmp_path), "--json"])
    assert rc == 1
    assert {"K1 table_unlabelled_data", "K2 no_header_section",
            "K3 headers_unbound"} <= set(laws(out))
    rc2, out2 = run(["--page", str(clean), "--repo", str(tmp_path),
                     "--json"])
    assert rc2 == 0, out2
    assert json.loads(out2)["findings"] == []
    rc3, out3 = run(["--page", str(layout), "--repo", str(tmp_path),
                     "--json"])
    assert rc3 == 0, out3  # A1 advisory never rc-affecting
    assert "A1 layout_exempt" in laws(out3, "advisories")


# ---------------------------------------------------------------- K4 ragged
def test_ragged_grid_error_and_rowspan_agreement(tmp_path):
    rag = page(tmp_path, "ragged.html", """<!doctype html><html><body>
<table><caption>x</caption>
<tr><th>a</th><td>1</td><td>2</td></tr>
<tr><th>b</th><td>1</td></tr>
<tr><th>c</th></tr></table></body></html>""")
    rc, out = run(["--page", str(rag), "--repo", str(tmp_path), "--json"])
    assert rc == 1
    k4 = [f for f in json.loads(out)["findings"]
          if f["law"] == "K4 ragged_grid"]
    assert k4 and "widths 3,2,1" in k4[0]["message"]
    # rowspan filler: r1 has ONE td + colspan=2 below r0; grid stays square
    sp = page(tmp_path, "span.html", """<!doctype html><html><body>
<table><caption>x</caption>
<thead><tr><th scope="col">a</th><th scope="col">b</th></tr></thead>
<tbody><tr><td colspan="2">wide</td></tr>
<tr><td rowspan="2">tall</td><td>v</td></tr>
<tr><td>w</td></tr></tbody></table></body></html>""")
    rc2, out2 = run(["--page", str(sp), "--repo", str(tmp_path), "--json"])
    assert rc2 == 0, out2  # widths all 2 — rowspan honored, no false K4
    assert "K4 ragged_grid" not in laws(out2)
    # colspan lies: declared 3 but only 2 cells -> row 1 width 2, row 2 width 2
    # (grid square, but colgroup test covers the declared-count axis)


# ---------------------------------------------------------------- K5/K6
def test_empty_table_and_colgroup_contract(tmp_path):
    dead = page(tmp_path, "dead.html", """<!doctype html><html><body>
<table id="results"></table>
<script>document.querySelector('#results')</script>
<table id="orphan"></table></body></html>""")
    rc, out = run(["--page", str(dead), "--repo", str(tmp_path), "--json"])
    assert "A3 dynamic_population" in laws(out, "advisories")
    assert "K5 empty_table" in laws(out)      # orphan -> finding
    assert rc == 1
    cg = page(tmp_path, "cg.html", """<!doctype html><html><body>
<table><caption>x</caption>
<colgroup><col span="3"><col></colgroup>
<thead><tr><th scope="col">a</th><th scope="col">b</th></tr></thead>
<tbody><tr><td>1</td><td>2</td></tr></tbody></table></body></html>""")
    rc2, out2 = run(["--page", str(cg), "--repo", str(tmp_path), "--json"])
    assert rc2 == 1
    k6 = [f for f in json.loads(out2)["findings"]
          if f["law"] == "K6 colgroup_span_mismatch"]
    assert k6 and "declared column count 4 != grid width 2" in k6[0]["message"]
    bad = page(tmp_path, "bad-cg.html", """<!doctype html><html><body>
<table><caption>x</caption><colgroup><col span="0"></colgroup>
<thead><tr><th scope="col">a</th></tr></thead>
<tbody><tr><td>1</td></tr></tbody></table></body></html>""")
    rc3, out3 = run(["--page", str(bad), "--repo", str(tmp_path), "--json"])
    assert "K6 colgroup_span_mismatch" in laws(out3)
    assert "non-negative-integer" in out3


# ------------------------------------------------- determinism/strict/input
def test_determinism_strict_page_modes_and_rc2(tmp_path):
    html = """<!doctype html><html><body>
<table><tr><th>h</th><td>d</td></tr><tr><th>h2</th></tr></table>
<table role="presentation"><tr><td>x</td></tr></table>
</body></html>"""
    for n in ("a.html", "b.html"):
        page(tmp_path, n, html)
    a = run(["--root", str(tmp_path), "--json"])
    b = run(["--root", str(tmp_path), "--json"])
    assert a == b  # byte-identical, no clock
    payload = json.loads(a[1])
    assert payload["pages"] == 2 and payload["tables"] == 4
    assert payload["rc"] == 1
    assert {"K1 table_unlabelled_data", "K2 no_header_section",
            "K3 headers_unbound", "K4 ragged_grid"} <= set(laws(a[1]))
    assert payload["counts"]["advisory"] >= 2  # A1 x2, A4 x2
    s = run(["--root", str(tmp_path), "--strict", "--json"])
    sp = json.loads(s[1])
    assert sp["advisories"] == []
    assert sp["counts"]["error"] >= (len(payload["findings"])
                                     + payload["counts"]["advisory"])
    _, q = run(["--root", str(tmp_path), "--quiet"])
    assert q.strip().startswith("pages=2")
    assert m.main(["--root", str(tmp_path / "nope")]) == 2
    assert m.main(["--page", str(tmp_path / "nope.html")]) == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert m.main(["--root", str(empty)]) == 2
