"""W339 — check_table_grid_semantics_cli.py pins (5)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import check_table_grid_semantics_cli as g  # noqa: E402


def _site(tmp_path: Path, html: str) -> Path:
    root = tmp_path / "site"
    root.mkdir(parents=True, exist_ok=True)
    (root / "page1.html").write_text(
        "<html><body>" + html + "</body></html>", encoding="utf-8")
    return root


def pairs(payload, kind="findings"):
    return sorted((d["table"], d["law"]) for d in payload[kind])


def test_g1_orphan_col_header_clean_sibling(tmp_path):
    # W285 H3/W267 T6 pass both tables; only the grid sees that column 0
    # has no data cell below its header once the short row is padded.
    root = _site(tmp_path, (
        '<table><tr><th scope="col">A</th><th scope="col">B</th></tr>'
        '<tr><td>x</td></tr></table>'
        '<table><tr><th scope="col">A</th><th scope="col">B</th></tr>'
        '<tr><td>x</td><td>y</td></tr></table>'))
    payload = g.summarize(root)
    assert pairs(payload) == [(0, "th_no_data_cells")]
    d = payload["findings"][0]
    assert d["table"] == 0 and "EMPTY range" in d["detail"]
    assert payload["summary"]["tables"] == 2
    assert payload["summary"]["td_cells"] == 3


def test_rowspan_shift_orphans_and_overrun(tmp_path):
    # W285 A2 sums colspan per row and is rowspan-blind: row 0 has 2 cells,
    # row 1 has 2 cells — "consistent" — yet the rowspan shifts d1/d2 right
    root = _site(tmp_path, (
        '<table>'
        '<tr><th rowspan="2">R</th><th>C</th></tr>'
        '<tr><td>d1</td><td>d2</td></tr>'
        '</table>'))
    payload = g.summarize(root)
    # R's rows are consumed by its own rowspan; no td sits below column 0
    assert pairs(payload) == [(0, "th_no_data_cells")]
    assert payload["pages"][0]["tables"] == 1
    assert [d for d in payload["advisories"]
            if d["law"] == "span_census"][0]["table"] == 0
    root2 = tmp_path / "site2"
    root2.mkdir()
    (root2 / "p.html").write_text(
        '<table><tr><th rowspan="4">R</th></tr><tr><td>d</td></tr></table>',
        encoding="utf-8")
    p2 = g.summarize(root2)
    assert pairs(p2) == [(0, "rowspan_overrun"), (0, "th_no_data_cells")]
    assert any("clamped" in d["detail"] for d in p2["findings"])


def test_span_clamp_and_grid_collision(tmp_path):
    root = _site(tmp_path, (
        '<table>'
        '<tr><th colspan="0">A</th><th>B</th></tr>'
        '<tr><td>x</td><td>y</td></tr>'
        '</table>'
        '<table>'
        '<tr><th>A</th><th>B</th><th>C</th><th>D</th></tr>'
        '<tr><td>v</td><td rowspan="2">w</td><td>x</td><td>y</td></tr>'
        '<tr><td colspan="3">t</td></tr>'
        '</table>'))
    payload = g.summarize(root)
    inv = [d for d in payload["findings"] if d["law"] == "span_invalid"]
    assert sorted(d["table"] for d in inv) == [0, 1]
    assert any("colspan='0'" in d["detail"] for d in inv)   # table 0 clamp
    assert any("occupied" in d["detail"] for d in inv)      # table 1 overlap
    assert pairs(payload) == [(0, "span_invalid"), (1, "span_invalid")]


def test_headers_cross_table_and_w285_boundary(tmp_path):
    # hA exists as a th (W285 H6 satisfied) but lives in table 0 -> G4.
    # hZ is missing entirely: H6's job; this tool stays silent on it.
    root = _site(tmp_path, (
        '<table><tr><th id="hA">A</th></tr><tr><td>d1</td></tr></table>'
        '<table><tr><td headers="hA hZ">d2</td></tr></table>'))
    payload = g.summarize(root)
    assert pairs(payload) == [(1, "headers_cross_table")]
    assert "hA" in payload["findings"][0]["detail"]
    assert "hZ" not in json.dumps(payload["findings"])


def test_exemptions_and_byte_determinism(tmp_path):
    root = _site(tmp_path, (
        '<table role="presentation"><tr><th scope="col">A</th>'
        '<th scope="col">B</th></tr><tr><td>x</td></tr></table>'
        '<table><tr><th>A</th><th>B</th></tr></table>'
        '<table><tr><th></th><th>Tool</th></tr>'
        '<tr><th>Row</th><td>v</td></tr></table>'))
    payload = g.summarize(root)
    assert payload["findings"] == []
    # A4: the corner/row-label matrix pattern binds th only -> advisory, not
    # a finding (W3C H63 sanctions it; html.spec 4.9.11 binds the labels)
    a4 = [d for d in payload["advisories"]
          if d["law"] == "th_binds_only_headers"]
    assert [d["table"] for d in a4] == [2]
    assert set(d["law"] for d in payload["advisories"]) == {
        "presentational_exempt", "all_header_table",
        "th_binds_only_headers"}
    md1 = g.render_md(payload)
    js1 = json.dumps(payload, indent=2, sort_keys=True)
    again = g.summarize(root)
    assert g.render_md(again) == md1
    assert json.dumps(again, indent=2, sort_keys=True) == js1
    assert "G1 th_no_data_cells" in md1
