#!/usr/bin/env python3
"""Pins for tools/inter_rater_agreement_matrix_html.py (wave 120).

Every law in the tool's LAWS list is pinned here against the REAL CLI output
(subprocess) or the loaded module — never against a re-implementation.
Sample literals were measured from the committed example CSV and pinned as
exact values (hand-checked: ana x bruno po = 9/11 = 81.8%, pe = 56/121 =
0.4628, kappa = 0.6615 substantial).
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
TOOL = HERE / "inter_rater_agreement_matrix_html.py"
EXAMPLE = HERE / "inter_rater_agreement_example.csv"

spec = importlib.util.spec_from_file_location("ira_matrix", TOOL)
MOD = importlib.util.module_from_spec(spec)
spec.loader.exec_module(MOD)


def run(*args: str, cwd=None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), *args],
        capture_output=True, text=True, check=False,
        env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"},
        cwd=cwd)


def write(tmp_path: Path, name: str, text: str) -> Path:
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def envelope(tmp_path: Path, text: str, name: str = "in.csv") -> dict:
    p = write(tmp_path, name, text)
    r = run(str(p), "--json")
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


# --- fixtures (hand-computed) ----------------------------------------------

# 2 raters, 5 items: po = 4/5 = 0.8; a P3F2, b P2F3; pe = (3*2+2*3)/25 = 0.48
# kappa = (0.8 - 0.48) / 0.52 = 0.615384... -> 0.6154, band substantial.
HAND2 = """item,evaluator,label
it1,a,P
it2,a,P
it3,a,P
it4,a,F
it5,a,F
it1,b,P
it2,b,P
it3,b,F
it4,b,F
it5,b,F
"""

# a-b share one label -> pe = 1 -> kappa undefined (pe_eq_1), never 0/1.
# a-c: po = 2/3, pe = 2/3 -> kappa exactly 0.0 (slight).
PE1 = """item,evaluator,label
it1,a,pass
it2,a,pass
it3,a,pass
it1,b,pass
it2,b,pass
it3,b,pass
it1,c,pass
it2,c,fail
it3,c,pass
"""

# every pair undefined -> gate rc 3.
ALLUNDEF = """item,evaluator,label
it1,a,pass
it2,a,pass
it1,b,pass
it2,b,pass
"""

# a-b and b-c share no items (no_common_items); a-c n_common = 2 (< SMALL_N)
# with kappa 0.0; evaluator b has NO defined pair -> mean_kappa null, never 0.
MIXED = """item,evaluator,label
it1,a,P
it2,a,P
it3,a,P
it4,b,F
it5,b,F
it6,b,F
it2,c,P
it3,c,F
"""

# perfect disagreement over 6 items: po = 0, pe = 0.5, kappa = -1.0 (poor).
NEG = """item,evaluator,label
it1,a,P
it2,a,F
it3,a,P
it4,a,F
it5,a,P
it6,a,F
it1,b,F
it2,b,P
it3,b,F
it4,b,P
it5,b,F
it6,b,P
"""

# first-appearance order: items it9,it1,it5; evaluators x,y.
# x P2F1, y P2F1 over 3 common: po = 1/3, pe = 5/9, kappa = -0.5 (poor).
ORDER = """item,evaluator,label
it9,x,P
it9,y,F
it1,x,F
it1,y,P
it5,x,P
it5,y,P
"""

# labels are case-sensitive: P != p, F != f. a-b po = 0, pe = 0, kappa 0.0.
# a-c kappa 1.0 (almost perfect); b-c kappa 0.0.
CASE = """item,evaluator,label
it1,a,P
it2,a,F
it1,b,p
it2,b,f
it1,c,P
it2,c,f
"""

# an evaluator name with markup characters must be escaped in the HTML.
ESC = """item,evaluator,label
it1,b&c<x>,P
it2,b&c<x>,P
it1,d,P
it2,d,F
"""


# --- schema / module-level laws ---------------------------------------------

def test_schema_constant():
    assert MOD.SCHEMA == "l3-portfolio/inter-rater-agreement-matrix/v1"


def test_band_law_boundaries():
    assert MOD.band_of(-0.01) == "poor"
    assert MOD.band_of(0.0) == "slight"
    assert MOD.band_of(0.20) == "slight"
    assert MOD.band_of(0.21) == "fair"
    assert MOD.band_of(0.40) == "fair"
    assert MOD.band_of(0.41) == "moderate"
    assert MOD.band_of(0.60) == "moderate"
    assert MOD.band_of(0.61) == "substantial"
    assert MOD.band_of(0.80) == "substantial"
    assert MOD.band_of(0.81) == "almost perfect"
    assert MOD.band_of(1.0) == "almost perfect"


def test_symmetry_law_module():
    items = ["it1", "it2"]
    ra = {"it1": "P", "it2": "F"}
    rb = {"it1": "P", "it2": "P"}
    ab = MOD.pair_stats_for("a", ra, "b", rb, items)
    ba = MOD.pair_stats_for("b", rb, "a", ra, items)
    assert ab["po_pct"] == ba["po_pct"] == 50.0
    assert ab["kappa"] == ba["kappa"]
    assert ab["pe"] == ba["pe"]


def test_contrast_law_grid():
    for t in (0.0, 0.25, 0.5, 0.75, 1.0):
        fill = MOD.ramp(t)
        assert MOD.contrast(MOD.pick_text(fill), fill) >= 4.5, t
    assert MOD.pick_text(MOD.RAMP_HIGH) == MOD.TEXT_LIGHT


def test_no_clock_no_rng_in_source():
    src = TOOL.read_text(encoding="utf-8")
    for banned in ("import time", "import random", "datetime", "uuid"):
        assert banned not in src, banned


def test_laws_disclosure_rendered_in_html():
    page = run(str(EXAMPLE)).stdout
    for law in MOD.LAWS:
        assert MOD.esc(law) in page


# --- CSV law + count law -----------------------------------------------------

def test_hand_computed_pair(tmp_path):
    env = envelope(tmp_path, HAND2)
    p = env["pairs"][0]
    assert (p["a"], p["b"]) == ("a", "b")
    assert p["n_common"] == 5 and p["agreements"] == 4
    assert p["po_pct"] == 80.0
    assert p["pe"] == 0.48
    assert p["kappa"] == 0.6154
    assert p["band"] == "substantial"
    assert p["undefined_reason"] is None


def test_columns_violation(tmp_path):
    p = write(tmp_path, "bad.csv", "item,rater,label\nit1,a,P\nit2,b,P\n")
    r = run(str(p))
    assert r.returncode == 1
    assert r.stderr.startswith("ia:columns")


def test_header_order_any(tmp_path):
    env = envelope(tmp_path, "evaluator,label,item\na,P,it1\na,F,it2\n"
                              "b,P,it1\nb,F,it2\n")
    assert env["n_evaluators"] == 2 and env["n_items"] == 2
    assert env["pairs"][0]["kappa"] == 1.0


def test_duplicate_rating_violation(tmp_path):
    p = write(tmp_path, "dup.csv",
              "item,evaluator,label\nit1,a,P\nit1,a,F\nit2,b,P\n")
    r = run(str(p))
    assert r.returncode == 1
    assert "ia:dup_rating" in r.stderr


def test_empty_field_violation(tmp_path):
    p = write(tmp_path, "empty.csv", "item,evaluator,label\nit1,a,\nit2,b,P\n")
    r = run(str(p))
    assert r.returncode == 1
    assert "ia:empty_field row=2" in r.stderr


def test_single_evaluator_violation(tmp_path):
    p = write(tmp_path, "one.csv", "item,evaluator,label\nit1,a,P\nit2,a,F\n")
    r = run(str(p))
    assert r.returncode == 1
    assert "ia:evaluator_count" in r.stderr


def test_io_violation(tmp_path):
    r = run(str(tmp_path / "missing.csv"))
    assert r.returncode == 1
    assert r.stderr.startswith("ia:io")


def test_header_only_violation(tmp_path):
    p = write(tmp_path, "hdr.csv", "item,evaluator,label\n")
    r = run(str(p))
    assert r.returncode == 1
    assert "ia:evaluator_count" in r.stderr


def test_all_undefined_gate(tmp_path):
    r = run(str(write(tmp_path, "u.csv", ALLUNDEF)))
    assert r.returncode == 3
    assert "ia:all_undefined" in r.stderr


# --- order law ----------------------------------------------------------------

def test_first_appearance_order(tmp_path):
    env = envelope(tmp_path, ORDER)
    assert env["items"] == ["it9", "it1", "it5"]
    assert env["evaluators"] == ["x", "y"]


def test_order_law_kappa_is_minus_half(tmp_path):
    env = envelope(tmp_path, ORDER)
    p = env["pairs"][0]
    assert p["po_pct"] == 33.3
    assert p["pe"] == 0.5556
    assert p["kappa"] == -0.5
    assert p["band"] == "poor"


# --- kappa law: pe == 1 and no common items ----------------------------------

def test_pe_eq_1_undefined(tmp_path):
    env = envelope(tmp_path, PE1)
    p = [q for q in env["pairs"] if {q["a"], q["b"]} == {"a", "b"}][0]
    assert p["po_pct"] == 100.0
    assert p["pe"] == 1.0
    assert p["kappa"] is None
    assert p["band"] is None
    assert p["undefined_reason"] == "pe_eq_1"


def test_no_common_items_reason(tmp_path):
    env = envelope(tmp_path, MIXED)
    p = [q for q in env["pairs"] if {q["a"], q["b"]} == {"a", "b"}][0]
    assert p["n_common"] == 0
    assert p["po_pct"] is None
    assert p["kappa"] is None
    assert p["undefined_reason"] == "no_common_items"


def test_case_sensitive_labels(tmp_path):
    env = envelope(tmp_path, CASE)
    assert env["labels"] == ["P", "F", "p", "f"]
    p = [q for q in env["pairs"] if {q["a"], q["b"]} == {"a", "b"}][0]
    assert p["po_pct"] == 0.0
    assert p["kappa"] == 0.0


def test_em_dash_cell_rendered(tmp_path):
    page = run(str(write(tmp_path, "pe1.csv", PE1))).stdout
    assert "k %s" % MOD.EM_DASH in page


# --- per-evaluator law ---------------------------------------------------------

def test_mean_kappa_excludes_undefined(tmp_path):
    env = envelope(tmp_path, PE1)
    e = {q["evaluator"]: q for q in env["per_evaluator"]}
    assert e["a"]["pairs_defined"] == 1  # a-b undefined, only a-c counts
    assert e["a"]["mean_kappa"] == 0.0
    assert e["c"]["pairs_defined"] == 2


def test_mean_kappa_null_when_no_defined_pair(tmp_path):
    env = envelope(tmp_path, MIXED)
    e = {q["evaluator"]: q for q in env["per_evaluator"]}
    assert e["b"]["pairs_defined"] == 0
    assert e["b"]["mean_kappa"] is None  # never 0
    assert e["b"]["min_kappa"] is None
    assert e["c"]["pairs_defined"] == 1
    assert e["c"]["mean_kappa"] == 0.0


# --- findings law ----------------------------------------------------------------

def test_negative_kappa_finding(tmp_path):
    env = envelope(tmp_path, NEG)
    kinds = [f["kind"] for f in env["findings"]]
    assert "negative_kappa" in kinds
    f = [q for q in env["findings"] if q["kind"] == "negative_kappa"][0]
    assert f["kappa"] == -1.0


def test_small_common_n_finding(tmp_path):
    env = envelope(tmp_path, MIXED)
    f = [q for q in env["findings"] if q["kind"] == "small_common_n"]
    assert len(f) == 1
    assert f[0]["n_common"] == 2


def test_undefined_pair_finding(tmp_path):
    env = envelope(tmp_path, MIXED)
    reasons = sorted(f["reason"] for f in env["findings"]
                     if f["kind"] == "undefined_pair")
    assert reasons == ["no_common_items", "no_common_items"]


def test_clean_fixture_has_no_findings(tmp_path):
    env = envelope(tmp_path, NEG)
    assert [f["kind"] for f in env["findings"]] == ["negative_kappa"]


# --- escaping ---------------------------------------------------------------------

def test_markup_in_names_escaped(tmp_path):
    page = run(str(write(tmp_path, "esc.csv", ESC))).stdout
    assert "b&amp;c&lt;x&gt;" in page
    assert "b&c<x>" not in page


# --- determinism law -----------------------------------------------------------------

def test_two_renders_byte_identical(tmp_path):
    a = tmp_path / "a.html"
    b = tmp_path / "sub" / "b.html"
    b.parent.mkdir()
    r1 = run(str(EXAMPLE), "--out", str(a))
    r2 = run(str(EXAMPLE), "--out", str(b), cwd="/tmp")
    assert r1.returncode == 0 and r2.returncode == 0
    assert a.read_bytes() == b.read_bytes()


# --- zero-CDN law ----------------------------------------------------------------------

def test_zero_external_refs_in_artefact():
    page = run(str(EXAMPLE)).stdout
    for banned in ("://", "<script", "<link", "src=", "xmlns=", "href="):
        assert banned not in page, banned
    assert "@import" not in MOD.CSS


# --- check law + stdout law --------------------------------------------------------------

def test_check_ok_and_drift_leaves_file_untouched(tmp_path):
    out = tmp_path / "page.html"
    assert run(str(EXAMPLE), "--out", str(out)).returncode == 0
    committed = out.read_bytes()
    r = run(str(EXAMPLE), "--out", str(out), "--check", str(out))
    assert r.returncode == 0
    assert "ia:check_ok" in r.stderr
    out.write_bytes(committed + b"x")
    r2 = run(str(EXAMPLE), "--out", str(out), "--check", str(out))
    assert r2.returncode == 1
    assert "ia:check_drift" in r2.stderr
    assert out.read_bytes() == committed + b"x"  # drift did NOT overwrite


def test_stdout_laws():
    r = run(str(EXAMPLE), "--json")
    assert r.stderr == ""
    json.loads(r.stdout)  # pure parseable envelope
    r2 = run(str(EXAMPLE))
    assert r2.stdout.startswith("<!DOCTYPE html>")
    assert r2.stderr == ""


def test_title_override(tmp_path):
    page = run(str(EXAMPLE), "--title", "Custom Caption").stdout
    assert "<title>Custom Caption</title>" in page
    assert "<h1>Custom Caption</h1>" in page


# --- sample dogfood pins (measured literals) ---------------------------------------------

def test_sample_envelope_literals():
    env = json.loads(run(str(EXAMPLE), "--json").stdout)
    assert env["schema"] == MOD.SCHEMA
    assert env["n_items"] == 12
    assert env["n_evaluators"] == 4
    assert env["evaluators"] == ["ana", "bruno", "cira", "dov"]
    assert env["labels"] == ["pass", "fail", "partial"]
    assert len(env["pairs"]) == 6
    assert all(p["kappa"] is not None for p in env["pairs"])
    assert env["findings"] == []
    assert env["contrast_min_text"] == 6.029
    assert len(env["sources"]) == 4


def test_sample_pair_literals():
    env = json.loads(run(str(EXAMPLE), "--json").stdout)
    got = {(p["a"], p["b"]): p for p in env["pairs"]}
    want = {
        ("ana", "bruno"): (11, 9, 81.8, 0.4628, 0.6615, "substantial"),
        ("ana", "cira"): (12, 10, 83.3, 0.3611, 0.7391, "substantial"),
        ("ana", "dov"): (10, 7, 70.0, 0.38, 0.5161, "moderate"),
        ("bruno", "cira"): (11, 7, 63.6, 0.3636, 0.4286, "moderate"),
        ("bruno", "dov"): (9, 6, 66.7, 0.3457, 0.4906, "moderate"),
        ("cira", "dov"): (10, 5, 50.0, 0.38, 0.1935, "slight"),
    }
    assert set(got) == set(want)
    for key, (n, agr, po, pe, k, band) in want.items():
        p = got[key]
        assert (p["n_common"], p["agreements"], p["po_pct"], p["pe"],
                p["kappa"], p["band"]) == (n, agr, po, pe, k, band), key


def test_sample_per_evaluator_literals():
    env = json.loads(run(str(EXAMPLE), "--json").stdout)
    got = {e["evaluator"]: e for e in env["per_evaluator"]}
    want = {
        "ana": (12, 3, 0.6389, 0.5161, 0.7391),
        "bruno": (11, 3, 0.5269, 0.4286, 0.6615),
        "cira": (12, 3, 0.4537, 0.1935, 0.7391),
        "dov": (10, 3, 0.4001, 0.1935, 0.5161),
    }
    for ev, (rated, defined, mean, lo, hi) in want.items():
        e = got[ev]
        assert (e["items_rated"], e["pairs_defined"], e["mean_kappa"],
                e["min_kappa"], e["max_kappa"]) == (rated, defined, mean,
                                                    lo, hi), ev


def test_sample_html_structure():
    page = run(str(EXAMPLE)).stdout
    assert page.count(">self<") == 4  # one bordered self cell per evaluator
    for frag in ("Pair values (screen-reader twin)",
                 "Per-evaluator statistics",
                 "n_common", "81.8", "0.6615", "substantial",
                 "Landis", "@media print"):
        assert frag in page, frag


def test_committed_run_artefacts_match():
    runs = HERE.parent / "runs" / "inter-rater-agreement"
    html = (runs / "agreement.html").read_text(encoding="utf-8")
    res = json.loads((runs / "results.json").read_text(encoding="utf-8"))
    assert html == run(str(EXAMPLE)).stdout
    assert res["n_items"] == 12 and len(res["pairs"]) == 6