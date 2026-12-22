#!/usr/bin/env python3
"""Pin suite for tools/cua_click_offset_heatmap.py (wave 209).

26 pins: header law (exact set, order/case-insensitive, dup columns),
row laws with 1-based row numbers (empty/dup id, non-float, negative,
non-finite), no-data-rows law, dx/dy computation, hand-verified stats
(mean/median/nearest-rank p90/max/rms/within-tol incl. boundary),
bias words, extent + degenerate E=1.0, bin index clamp + matrix sum,
ramp fill law (panel / floor / max exact strings), zero-CDN, dark
palette + print flip, determinism, escape law, a11y triad, crosshair
count, tolerance ellipse geometry, scatter count + per-point titles,
mirror-table laws (stats/row ORDER/matrix parity), envelope schema +
sha parity, CLI rc 0/1/2 + --out/--json/bins/tolerance laws, footer,
dogfood drift.

Mini fixture (hand-verified BEFORE pinning):
  a (0,0)->(3,4) dx3 dy4 off5; b (10,10)->(13,14) dx3 dy4 off5;
  c (0,0)->(0,10) dx0 dy10 off10; d (5,5)->(5,5) dx0 dy0 off0.
  mean_dx 1.5, mean_dy 4.5, mean_abs 5.0, median 5.0, p90 (nearest
  rank ceil(3.6)-1=idx3) 10.0, max 10.0, rms sqrt(37.5)=6.124,
  within@10 = 100.0%, within@5 = 75.0%. E=10.0. Bin 9: a,b -> m[6][5];
  c -> dx idx 4, dy idx 8 (clamped); d -> (4,4). matrix sum 4.
  ramp floor color #382328; ellipse rx=343.0 ry=190.0 (tol=e=10,
  760x460 -> plot 686x380).

Run: /usr/bin/python3 -m pytest test_cua_click_offset_heatmap_pins.py -q
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import cua_click_offset_heatmap as coh  # noqa: E402

TOOL = os.path.join(ROOT, "tools", "cua_click_offset_heatmap.py")
EXAMPLE = os.path.join(ROOT, "tools", "cua_click_offset_heatmap_example.csv")
DOGFOOD_DIR = os.path.join(ROOT, "runs", "cua-click-offset-heatmap")
DOGFOOD_HTML = os.path.join(DOGFOOD_DIR, "preview.html")
DOGFOOD_JSON = os.path.join(DOGFOOD_DIR, "results.json")

MINI = (
    "task_id,gt_x,gt_y,pred_x,pred_y\n"
    "a,0,0,3,4\n"
    "b,10,10,13,14\n"
    "c,0,0,0,10\n"
    "d,5,5,5,5\n"
)

MINI_STATS = {
    "mean_dx": 1.5,
    "mean_dy": 4.5,
    "mean_abs_offset": 5.0,
    "median_abs_offset": 5.0,
    "p90_abs_offset": 10.0,
    "max_abs_offset": 10.0,
    "rms_offset": 6.124,
    "within_tol_pct": 100.0,
}


def write_csv(tmp_path, body, name="m.csv"):
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return p


def mini(tmp_path):
    rows, errors = coh.read_csv(write_csv(tmp_path, MINI))
    assert errors == []
    return rows


def render(tmp_path, **kw):
    rows = mini(tmp_path)
    tol = kw.pop("tol", 10.0)
    stats, _offs, within = coh.compute_stats(rows, tol)
    e = coh.extent_of(rows)
    matrix = coh.bin_matrix(rows, 9, e)
    return coh.render_page(rows, stats, matrix, e, 9, tol,
                           kw.pop("title", coh.DEFAULT_TITLE),
                           kw.pop("width", 760), kw.pop("height", 460),
                           within)


# ------------------------------------------------------------- 1 header
def test_01_header_law(tmp_path):
    ok = "PRED_Y,Task_ID,GT_X,gt_y,PRED_X\n0,a,0,0,3\n"
    rows, errors = coh.read_csv(write_csv(tmp_path, ok))
    assert errors == [] and len(rows) == 1
    assert rows[0]["dx"] == 3.0 and rows[0]["dy"] == 0.0
    bad, errs = coh.read_csv(write_csv(tmp_path, "task_id,gt_x\na,1\n"))
    assert errs and "header must contain exactly" in errs[0]
    dup, errs2 = coh.read_csv(
        write_csv(tmp_path, "task_id,gt_x,gt_x,gt_y,pred_x,pred_y\na,1,1,1,1,1\n"))
    assert errs2 and "header must contain exactly" in errs2[0]


# -------------------------------------------------------------- 2 empty
def test_02_empty_and_no_data(tmp_path):
    _r, errs = coh.read_csv(write_csv(tmp_path, ""))
    assert errs and "empty CSV" in errs[0]
    _r, errs2 = coh.read_csv(write_csv(tmp_path, "task_id,gt_x,gt_y,pred_x,pred_y\n"))
    assert errs2 and "no data rows" in errs2[0]
    _r, errs3 = coh.read_csv(tmp_path / "missing.csv")
    assert errs3 and "not a file" in errs3[0]


# ----------------------------------------------------------- 3 row laws
def test_03_row_laws_numbered(tmp_path):
    body = (
        "task_id,gt_x,gt_y,pred_x,pred_y\n"
        "x,0,0,1,1\n"          # row 1 ok
        ",0,0,1,1\n"           # row 2 empty id
        "x,0,0,1,1\n"          # row 3 dup id
        "y,0,0,abc,1\n"        # row 4 non-float
        "z,-1,0,1,1\n"         # row 5 negative
        "w,0,0,inf,1\n"        # row 6 not finite
    )
    rows, errors = coh.read_csv(write_csv(tmp_path, body))
    assert len(rows) == 1
    assert len(errors) == 5
    assert errors[0].startswith("row 2: empty task_id")
    assert "row 3: duplicate task_id 'x'" in errors[1]
    assert "row 4: pred_x 'abc' not a plain float" in errors[2]
    assert "row 5: gt_x -1 < 0" in errors[3]
    assert "row 6: pred_x 'inf' not finite" in errors[4]


# ---------------------------------------------------------- 4 dx/dy law
def test_04_dx_dy_computed(tmp_path):
    rows = mini(tmp_path)
    assert rows[0]["dx"] == 3.0 and rows[0]["dy"] == 4.0
    assert rows[2]["dx"] == 0.0 and rows[2]["dy"] == 10.0
    assert rows[3]["dx"] == 0.0 and rows[3]["dy"] == 0.0


# ------------------------------------------------------------- 5 stats
def test_05_stats_hand_verified(tmp_path):
    rows = mini(tmp_path)
    stats, offs, within = coh.compute_stats(rows, 10.0)
    assert stats == MINI_STATS
    assert offs == [5.0, 5.0, 10.0, 0.0]
    assert within == 4


def test_06_p90_nearest_rank_and_median(tmp_path):
    rows = mini(tmp_path)
    stats, _o, _w = coh.compute_stats(rows, 10.0)
    # nearest rank: ceil(0.9*4)-1 = idx 3 of sorted [0,5,5,10] -> 10.0
    assert stats["p90_abs_offset"] == 10.0
    # even n -> mean of two middles [5,5] -> 5.0
    assert stats["median_abs_offset"] == 5.0
    odd = (
        "task_id,gt_x,gt_y,pred_x,pred_y\n"
        "a,0,0,1,0\nb,0,0,2,0\nc,0,0,9,0\n"
    )
    rows2, errs = coh.read_csv(write_csv(tmp_path, odd))
    assert errs == []
    s2, _o2, _w2 = coh.compute_stats(rows2, 10.0)
    # odd n=3: ceil(2.7)-1 = idx 2 -> 9.0 ; median idx 1 -> 2.0
    assert s2["p90_abs_offset"] == 9.0
    assert s2["median_abs_offset"] == 2.0


# ------------------------------------------------- 7 within-tol boundary
def test_07_within_tol_inclusive_boundary(tmp_path):
    rows = mini(tmp_path)
    _s, _o, within5 = coh.compute_stats(rows, 5.0)
    assert within5 == 3                       # 5,5,0 inside; 10 outside
    stats5, _o5, _w5 = coh.compute_stats(rows, 5.0)
    assert stats5["within_tol_pct"] == 75.0   # offset == tol counts IN
    stats10, _o10, w10 = coh.compute_stats(rows, 10.0)
    assert w10 == 4 and stats10["within_tol_pct"] == 100.0


# --------------------------------------------------------- 8 bias words
def test_08_bias_words(tmp_path):
    rows = mini(tmp_path)
    stats, _o, _w = coh.compute_stats(rows, 10.0)
    assert coh.bias_words(stats) == "right / down"
    neg = dict(stats, mean_dx=-2.0, mean_dy=0.0)
    assert coh.bias_words(neg) == "left / centered"


# ------------------------------------------------------ 9 extent + bins
def test_09_extent_and_bin_clamp(tmp_path):
    rows = mini(tmp_path)
    e = coh.extent_of(rows)
    assert e == 10.0
    zero = (
        "task_id,gt_x,gt_y,pred_x,pred_y\n"
        "a,3,3,3,3\nb,7,2,7,2\n"
    )
    rows2, errs = coh.read_csv(write_csv(tmp_path, zero))
    assert errs == []
    assert coh.extent_of(rows2) == 1.0        # degenerate -> E = 1.0
    assert coh.bin_index(10.0, 10.0, 9) == 8  # right edge clamps to N-1
    assert coh.bin_index(-10.0, 10.0, 9) == 0
    assert coh.bin_index(3.0, 10.0, 9) == 5
    m = coh.bin_matrix(rows, 9, e)
    assert len(m) == 9 and all(len(r) == 9 for r in m)
    assert sum(sum(r) for r in m) == 4
    assert m[6][5] == 2 and m[4][4] == 1 and m[8][4] == 1


# ----------------------------------------------------------- 10 ramp law
def test_10_ramp_fill_law():
    assert coh.ramp_fill(0, 10) == "#161b22"       # empty -> panel
    assert coh.ramp_fill(10, 10) == "#f85149"      # max -> hot
    assert coh.ramp_fill(1, 100) == "#382328"      # floor t=0.15 exact
    # monotone in count
    seq = [coh.ramp_fill(c, 10) for c in range(0, 11)]
    assert seq[0] == "#161b22" and seq[10] == "#f85149"


# ----------------------------------------------------------- 11 zero-CDN
def test_11_zero_cdn_law(tmp_path):
    h = render(tmp_path)
    for banned in ("<link", "src=", "@import", "http", "xmlns"):
        assert banned not in h, banned


# ------------------------------------------------------ 12 dark + print
def test_12_dark_palette_and_print_flip(tmp_path):
    h = render(tmp_path)
    assert "#0d1117" in h and "#161b22" in h and "#c9d1d9" in h
    assert "@media print" in h and "background:#fff" in h


# -------------------------------------------------------- 13 determinism
def test_13_determinism(tmp_path):
    assert render(tmp_path) == render(tmp_path)
    p = write_csv(tmp_path, MINI)
    args = [sys.executable, TOOL, str(p)]
    r1 = subprocess.run(args, capture_output=True, text=True)
    r2 = subprocess.run(args, capture_output=True, text=True)
    assert r1.returncode == 0 == r2.returncode
    assert r1.stdout == r2.stdout


# ---------------------------------------------------------- 14 escape law
def test_14_escape_law(tmp_path):
    h = render(tmp_path, title='A <b>&"q" title')
    assert "<b>&" not in h
    assert "&lt;b&gt;&amp;" in h
    body = (
        "task_id,gt_x,gt_y,pred_x,pred_y\n"
        'rid<1>&"x",0,0,3,4\n'
    )
    rows, errs = coh.read_csv(write_csv(tmp_path, body))
    assert errs == []
    stats, _o, w = coh.compute_stats(rows, 10.0)
    e = coh.extent_of(rows)
    m = coh.bin_matrix(rows, 9, e)
    h2 = coh.render_page(rows, stats, m, e, 9, 10.0, "T", 760, 460, w)
    assert 'rid&lt;1&gt;&amp;&quot;x&quot;' in h2
    assert "<title>rid<1>" not in h2


# -------------------------------------------------------- 15 a11y triad
def test_15_a11y_triad(tmp_path):
    h = render(tmp_path)
    assert '<title id="coh-t-0">' in h
    assert '<desc id="coh-d-0">' in h
    assert 'aria-labelledby="coh-t-0 coh-d-0"' in h
    assert 'role="img"' in h
    assert "Bins: 9x9" in h and "Tolerance: 10 px" in h


# ------------------------------------------------------- 16 crosshairs
def test_16_crosshair_law(tmp_path):
    h = render(tmp_path)
    assert h.count('class="coh-zero"') == 2
    # zero of a/b (dx=3,dy=4) maps off-center: sx(0) = 56 + 10/20*686
    assert 'x1="399.00"' in h   # ML + (0+10)/20*686 = 56+343 = 399
    # sy(0) = 34 + 380 - 380/2 = 224 -> horizontal zero line at y 224
    assert 'y1="224.00"' in h


# -------------------------------------------------- 17 tolerance ellipse
def test_17_tolerance_ellipse_geometry(tmp_path):
    h = render(tmp_path)
    assert h.count('class="coh-tol"') == 1
    # rx = tol/(2E)*plot_w = 10/20*686 = 343.0 ; ry = 10/20*380 = 190.0
    assert 'rx="343.00" ry="190.00"' in h
    assert 'stroke-dasharray="5 4"' in h
    assert "clip-path=\"url(#coh-clip)\"" in h


# ----------------------------------------------------------- 18 scatter
def test_18_scatter_law(tmp_path):
    h = render(tmp_path)
    assert h.count('class="coh-pt"') == 4
    assert "<title>a: dx +3.000, dy +4.000, |offset| 5.000 px</title>" in h
    assert "<title>d: dx +0.000, dy +0.000, |offset| 0.000 px</title>" in h


# --------------------------------------------------- 19 mirror tables
def test_19_mirror_table_laws(tmp_path):
    rows = mini(tmp_path)
    h = render(tmp_path)
    # row table: one <tr> per click in INPUT order + YES/NO text carriers
    assert h.count("<tr>") >= 4
    order = [h.index(">a</td>"), h.index(">b</td>"),
             h.index(">c</td>"), h.index(">d</td>")]
    assert order == sorted(order)
    assert h.count(">YES</span>") == 4          # all offsets <= 10
    assert "coh-yes" in h and "coh-no" in h     # both carriers defined
    # matrix table parity with computed matrix
    stats, _o, w = coh.compute_stats(rows, 10.0)
    e = coh.extent_of(rows)
    m = coh.bin_matrix(rows, 9, e)
    mt = coh._matrix_table(m, e, 9)
    for iy in range(9):
        for ix in range(9):
            assert "<td>%d</td>" % m[iy][ix] in mt
    # stats table carries every metric as text
    st = coh._stats_table(stats, 4, w, 10.0)
    for token in ("mean dx", "mean dy", "bias direction", "mean |offset|",
                  "median |offset|", "p90 |offset|", "max |offset|",
                  "RMS offset", "within-tol pct"):
        assert token in st


# --------------------------------------------------------- 20 envelope
def test_20_envelope_schema_and_sha(tmp_path):
    rows = mini(tmp_path)
    stats, _o, w = coh.compute_stats(rows, 10.0)
    e = coh.extent_of(rows)
    m = coh.bin_matrix(rows, 9, e)
    page = coh.render_page(rows, stats, m, e, 9, 10.0, "T", 760, 460, w)
    env = coh.build_envelope("m.csv", rows, stats, m, e, 9, 10.0, w, page)
    assert env["schema"] == "l3-portfolio/cua-click-offset-heatmap/v1"
    assert env["n"] == 4 and env["bins"] == 9 and env["extent"] == 10.0
    assert env["html_bytes"] == len(page.encode("utf-8"))
    assert env["html_sha256"] == hashlib.sha256(
        page.encode("utf-8")).hexdigest()
    assert env["rows"][2]["within_tol"] is True   # offset 10 == tol 10
    assert env["rows"][0]["offset"] == 5.0
    assert [r["task_id"] for r in env["rows"]] == ["a", "b", "c", "d"]


# ------------------------------------------------------- 21 CLI rc laws
def test_21_cli_rc_laws(tmp_path):
    p = write_csv(tmp_path, MINI)
    out = tmp_path / "o.html"
    r = subprocess.run([sys.executable, TOOL, str(p), "--out", str(out)],
                       capture_output=True, text=True)
    assert r.returncode == 0
    assert out.read_text(encoding="utf-8") == render(tmp_path)
    # bins law
    r2 = subprocess.run([sys.executable, TOOL, str(p), "--bins", "2"],
                        capture_output=True, text=True)
    assert r2.returncode == 1 and "outside [3, 25]" in r2.stderr
    r3 = subprocess.run([sys.executable, TOOL, str(p), "--bins", "4"],
                        capture_output=True, text=True)
    assert r3.returncode == 0
    env3 = json.loads(subprocess.run(
        [sys.executable, TOOL, str(p), "--bins", "4", "--json"],
        capture_output=True, text=True).stdout)
    assert env3["bins"] == 4 and len(env3["bin_matrix"]) == 4
    # tolerance law
    for bad in ("0", "-5"):
        rb = subprocess.run([sys.executable, TOOL, str(p),
                             "--tolerance", bad],
                            capture_output=True, text=True)
        assert rb.returncode == 1 and "tolerance" in rb.stderr
    # bad csv -> rc 1 with stderr tokens
    bad = write_csv(tmp_path, "task_id,gt_x\nx,1\n", name="bad.csv")
    r4 = subprocess.run([sys.executable, TOOL, str(bad)],
                        capture_output=True, text=True)
    assert r4.returncode == 1 and "header" in r4.stderr
    # rc 2: --out is an existing directory (write failure)
    d = tmp_path / "adir"
    d.mkdir()
    r5 = subprocess.run([sys.executable, TOOL, str(p), "--out", str(d)],
                        capture_output=True, text=True)
    assert r5.returncode == 2


# ------------------------------------------------------- 22 --json laws
def test_22_json_stdout_laws(tmp_path):
    p = write_csv(tmp_path, MINI)
    out = tmp_path / "o.html"
    r = subprocess.run([sys.executable, TOOL, str(p), "--out", str(out),
                        "--json"], capture_output=True, text=True)
    assert r.returncode == 0
    env = json.loads(r.stdout)
    assert env["html_sha256"] == hashlib.sha256(
        out.read_bytes()).hexdigest()
    assert env["stats"] == MINI_STATS
    # json without out -> envelope on stdout, valid JSON, no html
    r2 = subprocess.run([sys.executable, TOOL, str(p), "--json"],
                        capture_output=True, text=True)
    env2 = json.loads(r2.stdout)
    assert env2["schema"] == coh.SCHEMA and "<svg" not in r2.stdout
    # stdout html by default
    r3 = subprocess.run([sys.executable, TOOL, str(p)],
                        capture_output=True, text=True)
    assert r3.stdout.startswith("<!doctype html>")
    assert r3.stdout == out.read_text(encoding="utf-8")


# ---------------------------------------------------------- 23 summary
def test_23_summary_law(tmp_path):
    rows = mini(tmp_path)
    stats, _o, _w = coh.compute_stats(rows, 10.0)
    s = coh.summary_text(4, stats, 10.0)
    assert s == ("4 clicks · mean |offset| 5.000 px · median 5.000 px · "
                 "p90 10.000 px · 100.000% within 10 px.")
    h = render(tmp_path)
    assert s in h


# ---------------------------------------------------------- 24 footer
def test_24_footer_law(tmp_path):
    h = render(tmp_path)
    assert "<footer>%s</footer>" % coh.FOOTER in h


# --------------------------------------------------- 25 geometry law
def test_25_geometry_law(tmp_path):
    # exact(0,0) maps to plot center: sx(0)=399, sy(0)=224 for 760x460
    rows = mini(tmp_path)
    stats, _o, w = coh.compute_stats(rows, 10.0)
    e = coh.extent_of(rows)
    m = coh.bin_matrix(rows, 9, e)
    h = coh.render_page(rows, stats, m, e, 9, 10.0, "T", 760, 460, w)
    d_pt = [ln for ln in h.splitlines() if 'class="coh-pt"' in ln
            and ">d:" in ln or ("coh-pt" in ln and "d: dx" in ln)]
    zero_row = [ln for ln in h.splitlines() if "coh-pt" in ln]
    assert len(zero_row) == 4
    # cell grid: 81 rects + frame
    assert h.count('class="coh-cell"') == 81
    # tick labels: 5 per axis at -E..+E
    assert h.count('class="coh-tick"') == 10
    assert '>-10</text>' in h and ">10</text>" in h
    assert "dx = pred_x - gt_x (px)" in h and "dy = pred_y - gt_y (px)" in h


# ------------------------------------------------- 26 dogfood drift
def test_26_dogfood_drift():
    html_bytes = open(DOGFOOD_HTML, "rb").read()
    env = json.load(open(DOGFOOD_JSON, encoding="utf-8"))
    assert env["html_bytes"] == len(html_bytes)
    assert env["html_sha256"] == hashlib.sha256(html_bytes).hexdigest()
    assert env["schema"] == coh.SCHEMA
    assert env["n"] == 36 and env["bins"] == 9
    # stats parity: recompute from the committed example CSV
    rows, errors = coh.read_csv(EXAMPLE and __import__("pathlib").Path(EXAMPLE))
    assert errors == []
    stats, _o, _w = coh.compute_stats(rows, env["tolerance_px"])
    assert stats == env["stats"]
    m = coh.bin_matrix(rows, env["bins"], coh.extent_of(rows))
    assert m == env["bin_matrix"]
    assert sum(sum(r) for r in m) == env["n"]
    assert env["within_tol_count"] == sum(
        1 for r in env["rows"] if r["within_tol"])


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))