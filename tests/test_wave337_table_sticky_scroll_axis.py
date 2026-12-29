"""W337 mm2 — offline tests for scripts/table_sticky_scroll_axis_cli.py.

Ten tests, stdlib + tmp_path fixtures only: no network, no repo writes.
Fixture LAN IPs are assembled from octets at runtime so this file never
contains a raw private quad; banned-token boundary tests assemble the
token from halves for the same reason.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "table_sticky_scroll_axis_cli.py"
EXAMPLE = ROOT / "scripts" / "table_sticky_scroll_axis_example.html"

HDR = "".join(f"<th>h{i}</th>" for i in range(7))
ROW = "".join(f"<td>v{i}</td>" for i in range(7))


def table(cls: str = "", wrap_open: str = "", wrap_close: str = "") -> str:
    return (f'{wrap_open}<table{(" class=\"" + cls + "\"") if cls else ""}>'
            f"<tr>{HDR}</tr><tr>{ROW}</tr></table>{wrap_close}")


def page(css: str, body: str) -> str:
    return ("<!DOCTYPE html><html lang=en><head><style>" + css
            + "</style></head><body>" + body + "</body></html>")


def run_dir(tmp_path: Path, html: str, *args: str) -> tuple:
    (tmp_path / "p.html").write_text(html, encoding="utf-8")
    out = tmp_path / "report.json"
    res = subprocess.run(
        [sys.executable, str(CLI), "--root", str(tmp_path),
         "--json-out", str(out), *args],
        capture_output=True, text=True, timeout=120)
    body = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    return res, body


def laws(rep: dict, law: str) -> list:
    return [f for f in rep["findings"] if f["law"] == law]


def test_e1_zero_range_capture_fires_x_wrapper(tmp_path):
    css = ".badx{overflow-x:auto} .badx th{position:sticky;top:0;" \
          "background:#fff}"
    body = '<div class="badx">' + table() + "</div>"
    res, rep = run_dir(tmp_path, page(css, body))
    assert res.returncode == 1
    e1 = laws(rep, "E1")
    assert len(e1) == 7                     # one per sticky th
    assert "zero stick range" in e1[0]["detail"] or "never scrolls" in e1[0]["detail"]
    assert rep["census"]["sticky_axis_vertical"] == 7
    assert rep["census"]["sticky_cells"] == 7


def test_clean_pair_with_size_constraint(tmp_path):
    css = ".good{overflow-y:auto;max-height:300px} .good th{position:sticky;" \
          "top:0;background:#fff}"
    body = '<div class="good">' + table() + "</div>"
    res, rep = run_dir(tmp_path, page(css, body))
    assert res.returncode == 0, rep["findings"]
    assert not laws(rep, "E1") and not laws(rep, "A1")
    assert rep["census"]["sticky_cells"] == 7


def test_clip_never_captures_viewport_census(tmp_path):
    # overflow-x:clip is NOT a scroller and does not pair: sticky resolves
    # to the viewport -> census only, no finding.
    css = ".clip{overflow-x:clip} .clip th{position:sticky;top:0;" \
          "background:#fff}"
    body = '<div class="clip">' + table() + "</div>"
    res, rep = run_dir(tmp_path, page(css, body))
    assert res.returncode == 0, rep["findings"]
    # axis census = cells with a vertical offset (7); capture census = 0:
    # clip is not a scroller, so all 7 resolve to the viewport
    assert rep["census"]["sticky_axis_vertical"] == 7
    assert rep["census"]["sticky_viewport_vertical"] == 7


def test_pairing_hidden_x_makes_y_container(tmp_path):
    # overflow-x:hidden pairs overflow-y to auto (MDN overflow-x): with no
    # height the sticky top offset is captured by a zero-range scrollport.
    css = ".h{overflow-x:hidden} .h th{position:sticky;top:0;" \
          "background:#fff}"
    body = '<div class="h">' + table() + "</div>"
    res, rep = run_dir(tmp_path, page(css, body))
    assert res.returncode == 1
    assert len(laws(rep, "E1")) == 7


def test_e2_invalid_keyword_and_fail_open(tmp_path):
    css = ("a{overflow-x:ellipsis}"              # E2
           "b{overflow:hidden ellipsis clip}"    # E2, 3 tokens
           "c{overflow:var(--x)}"                # fail-open, silent
           "d{text-overflow:ellipsis}"           # different prop, silent
           "e{overflow:auto hidden}")            # valid 2-token, silent
    res, rep = run_dir(tmp_path, page(css, table()))
    assert res.returncode == 1
    e2 = laws(rep, "E2")
    assert len(e2) == 2
    assert "ellipsis" in e2[0]["detail"]
    assert rep["census"]["by_law"]["E2"] == 2


def test_a1_transparent_bg_vs_var(tmp_path):
    css = (".live{overflow-y:auto;max-height:260px}"
           ".live th.plain{position:sticky;top:0}"          # no bg -> A1
           ".live th.vbg{position:sticky;top:0;"
           "background:var(--h)}")                          # var -> silent
    body = ('<div class="live"><table><tr>'
            + '<th class="plain">a</th><th class="plain">b</th>'
            '<th class="vbg">c</th><th class="vbg">d</th>'
            "<th>x</th><th>y</th><th>z</th></tr>"
            + "<tr><td>1</td>" * 7 + "</tr></table></div>")
    res, rep = run_dir(tmp_path, page(css, body))
    assert res.returncode == 0          # A1 is an advisory
    a1 = laws(rep, "A1")
    assert len(a1) == 2                    # only the .plain ths are sticky
    res2, _ = run_dir(tmp_path, page(css, body), "--strict-advisories")
    assert res2.returncode == 1


def test_a2_explicit_visible_pairing_trap(tmp_path):
    css = ".trap{overflow-x:auto;overflow-y:visible}"
    body = '<div class="trap">' + table() + "</div>"
    res, rep = run_dir(tmp_path, page(css, body))
    assert res.returncode == 0
    a2 = laws(rep, "A2")
    assert len(a2) == 1 and a2[0]["line"] > 0
    assert "pairing rule" in a2[0]["detail"]


def test_a3_sticky_without_offsets(tmp_path):
    css = ".nooff th{position:sticky;background:#fff}"
    body = '<div class="nooff">' + table() + "</div>"
    res, rep = run_dir(tmp_path, page(css, body))
    assert res.returncode == 0
    assert len(laws(rep, "A3")) == 7
    assert rep["census"]["sticky_no_offset"] == 7


def test_input_law_matrix(tmp_path):
    missing = subprocess.run(
        [sys.executable, str(CLI), "--root", str(tmp_path / "nope")],
        capture_output=True, text=True, timeout=60)
    assert missing.returncode == 2 and "not a directory" in missing.stderr
    f = tmp_path / "f.txt"
    f.write_text("x")
    notdir = subprocess.run(
        [sys.executable, str(CLI), "--root", str(f)],
        capture_output=True, text=True, timeout=60)
    assert notdir.returncode == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    nohtml = subprocess.run(
        [sys.executable, str(CLI), "--root", str(empty)],
        capture_output=True, text=True, timeout=60)
    assert nohtml.returncode == 2 and "no *.html" in nohtml.stderr
    badknob = subprocess.run(
        [sys.executable, str(CLI), "--root", str(tmp_path),
         "--min-cols", "0"],
        capture_output=True, text=True, timeout=60)
    assert badknob.returncode == 2


def test_sfw_boundary_assembled(tmp_path):
    tok = ("ero", "tic")                  # never a literal in this file
    evil = tmp_path / (tok[0] + tok[1] + "-demo.html")
    evil.write_text(page(".z{overflow-x:ellipsis}", table()),
                    encoding="utf-8")
    res = subprocess.run(
        [sys.executable, str(CLI), "--root", str(tmp_path)],
        capture_output=True, text=True, timeout=60)
    assert res.returncode == 3 and "SfwViolation" in res.stderr
    assert not (tmp_path / "report.json").exists()


def test_determinism(tmp_path):
    css = ".badx{overflow-x:auto} .badx th{position:sticky;top:0}"
    body = '<div class="badx">' + table() + "</div>"
    html = page(css, body)
    (tmp_path / "p.html").write_text(html, encoding="utf-8")
    a = subprocess.run([sys.executable, str(CLI), "--root", str(tmp_path),
                        "--json"], capture_output=True, text=True, timeout=60)
    b = subprocess.run([sys.executable, str(CLI), "--root", str(tmp_path),
                        "--json"], capture_output=True, text=True, timeout=60)
    assert a.stdout == b.stdout and a.returncode == b.returncode == 1


def test_example_fixture_pinned(tmp_path):
    import shutil
    fx = tmp_path / "site"
    fx.mkdir()
    shutil.copy(EXAMPLE, fx / "example.html")
    out = tmp_path / "report.json"
    proc = subprocess.run(
        [sys.executable, str(CLI), "--root", str(fx), "--json-out",
         str(out)], capture_output=True, text=True, timeout=120)
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert proc.returncode == 1
    bl = rep["census"]["by_law"]
    assert bl["E1"] == 6 and bl["E2"] == 1 and bl["A1"] == 6 \
        and bl["A2"] == 1 and bl["A3"] == 6
    assert rep["census"]["sticky_viewport_vertical"] == 12   # clip + orphan
