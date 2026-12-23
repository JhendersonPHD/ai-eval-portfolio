#!/usr/bin/env python3
"""test_edb_sim_pins.py — Wave 70 pins for the Eval-Drift & Judge-Bias
Explorer (site/eval-drift-judge-bias-explorer.html + edb.css + edb.js +
edb-sim-data.js + scripts/build_edb_sim_data.py).

Laws pinned (all re-derived from the committed source artifacts, never
frozen copies):
  P1  builder --check exits 0 (data js is current)
  P2  render(build()) is byte-identical to the committed data file
  P3  position-bias laws recomputed from tools/judge_position_bias_example.csv
      (flip_rate, first_share, tie_rate as exact Fractions)
  P4  swap matrix sums to n_pairs; off-diagonal sum == flipped-pair count
  P5  pair table sorted flipped-first then pair_id ascending
  P6  rubric composites + ranks recomputed from the raw CSV match the
      island AND runs/rubric-weight-sensitivity/results.json
  P7  drift(bin) = gap_A - gap_B with None where a bin is empty
  P8  ece_delta = ECE_A - ECE_B
  P9  every class selector in edb.css is .edb-* (depth-aware scan)
  P10 edb.js/page: no fetch, no XHR, no remote asset URLs; page wires
      edb.css + edb.js + edb-sim-data.js
  P11 page theme-bootstrap inline script has balanced braces
  P12 sitemap.xml registers the explorer page
  P13 disagreement summary counts reconcile with the item list
  P14 Wilson overlay bins reconcile with runs/ece-calibration-curve/results.json

Loader name: edb_sim_pins (unique basename/module discipline).
Run: /usr/bin/python3 -m pytest test_edb_sim_pins.py -q
"""
from __future__ import annotations

import csv
import importlib.util
import json
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

REPO = Path(__file__).resolve().parent
BUILDER = REPO / "scripts" / "build_edb_sim_data.py"
DATA_JS = REPO / "site" / "edb-sim-data.js"
CSS = REPO / "site" / "edb.css"
JS = REPO / "site" / "edb.js"
PAGE = REPO / "site" / "eval-drift-judge-bias-explorer.html"
SITEMAP = REPO / "site" / "sitemap.xml"

_spec = importlib.util.spec_from_file_location("edb_sim_pins_mod", BUILDER)
assert _spec is not None and _spec.loader is not None
mod = importlib.util.module_from_spec(_spec)
assert mod is not None
_spec.loader.exec_module(mod)


def _island() -> dict:
    text = DATA_JS.read_text(encoding="utf-8")
    m = re.search(r"window\.__EDB_SIM__ = (.*);\n$", text, re.S)
    assert m, "data island not found in edb-sim-data.js"
    return json.loads(m.group(1))


# ---------------------------------------------------------------- P1, P2

def test_p1_builder_check_exit_zero():
    r = subprocess.run([sys.executable, str(BUILDER), "--check"],
                       capture_output=True, text=True, cwd=REPO)
    assert r.returncode == 0, r.stdout + r.stderr


def test_p2_data_file_is_deterministic_render():
    assert DATA_JS.read_text(encoding="utf-8") == mod.render(mod.build())


# ---------------------------------------------------------------- P3-P5

def _pos_rows():
    with open(REPO / mod.SOURCES["position_bias_csv"], encoding="utf-8-sig",
              newline="") as fh:
        return list(csv.DictReader(fh))


def test_p3_position_laws_recomputed_from_csv():
    d = _island()["position_bias"]
    rows = _pos_rows()
    n = len(rows)
    flips = sum(1 for r in rows if r["verdict_ab"] != r["verdict_ba"])
    first = sum(1 for r in rows if r["verdict_ab"] == "a") + \
        sum(1 for r in rows if r["verdict_ba"] == "b")
    dec = sum(1 for r in rows for v in (r["verdict_ab"], r["verdict_ba"])
              if v != "tie")
    ties = sum(1 for r in rows
               for v in (r["verdict_ab"], r["verdict_ba"]) if v == "tie")
    assert d["flip_rate"] == float(Fraction(flips, n))
    assert d["flip_rate_exact"] == f"{Fraction(flips, n)}"
    assert d["first_share"] == float(Fraction(first, dec))
    assert d["tie_rate"] == float(Fraction(ties, 2 * n))
    assert d["tie_rate_exact"] == f"{Fraction(ties, 2 * n)}"
    assert d["first_wins"] == first and d["second_wins"] == dec - first
    assert d["decisive_votes"] == dec and d["n_pairs"] == n


def test_p4_matrix_sums_and_flip_cells():
    d = _island()["position_bias"]
    rows = _pos_rows()
    total = sum(v for col in d["matrix"].values() for v in col.values())
    assert total == d["n_pairs"] == len(rows)
    offdiag = sum(v for a, col in d["matrix"].items()
                  for b, v in col.items() if a != b)
    assert offdiag == len(d["flipped_pairs"])


def test_p5_table_order_flipped_first_then_pair_id():
    d = _island()["position_bias"]
    table = d["table"]
    keys = [(r["verdict_ab"] == r["verdict_ba"], r["pair_id"]) for r in table]
    assert keys == sorted(keys)
    assert [r["pair_id"] for r in table if r["verdict_ab"] != r["verdict_ba"]] \
        == d["flipped_pairs"]


# ---------------------------------------------------------------- P6

def test_p6_rubric_composites_and_ranks_from_raw_csv():
    d = _island()["rubric"]
    scores: dict = {}
    with open(REPO / mod.SOURCES["rubric_csv"], encoding="utf-8-sig",
              newline="") as fh:
        for r in csv.DictReader(fh):
            scores.setdefault(r["model"], {})[r["criterion"]] = float(r["score"])
    crit = d["criteria"]
    assert crit == ["accuracy", "latency", "cost", "format"]
    for scen, key in (("baseline", "composites_baseline"),
                      ("alternative", "composites_alt")):
        w = d["weights"][scen]
        for m, sm in scores.items():
            tot = sum(w.values())
            comp = sum(w[c] * sm[c] for c in crit) / tot
            assert abs(comp - d[key][m]) < 1e-6, (scen, m)
    # ranks: 1 = highest composite, name tiebreak
    for key, rk in (("composites_baseline", "ranks_baseline"),
                    ("composites_alt", "ranks_alt")):
        order = sorted(d[key], key=lambda m: (-d[key][m], m))
        assert {m: i + 1 for i, m in enumerate(order)} == d[rk]
    # published results.json reconciliation is inside the builder asserts,
    # but re-check the shifts law here
    for m in d["models"]:
        assert d["shifts"][m] == d["ranks_baseline"][m] - d["ranks_alt"][m]
    pub = json.loads((REPO / mod.SOURCES["rubric_results"]).read_text())
    assert {mm["model"]: mm["rank_baseline"] for mm in pub["models"]} \
        == d["ranks_baseline"]


# ---------------------------------------------------------------- P7, P8

def test_p7_drift_is_gap_a_minus_gap_b():
    cal = _island()["calibration"]
    a = {b["bin"]: b["gap"] for b in cal["snapshot_a"]["bins"]}
    b = {b["bin"]: b["gap"] for b in cal["snapshot_b"]["bins"]}
    for row in cal["drift"]:
        i = row["bin"]
        assert row["gap_a"] == a[i] and row["gap_b"] == b[i]
        if row["gap_a"] is None or row["gap_b"] is None:
            assert row["drift"] is None
        else:
            assert abs(row["drift"] - (row["gap_a"] - row["gap_b"])) < 1e-6
    assert sum(1 for r in cal["drift"] if r["drift"] is not None) == 7


def test_p8_ece_delta():
    cal = _island()["calibration"]
    jc = json.loads((REPO / mod.SOURCES["cal_judge_roster"]).read_text())
    rel = json.loads((REPO / mod.SOURCES["cal_reliability"]).read_text())
    raw_a, raw_b = jc["summary"]["ece"], rel["ece"]
    assert cal["ece_delta"] == round(raw_a - raw_b, 6)
    assert cal["snapshot_a"]["ece"] == round(raw_a, 6)
    assert cal["snapshot_b"]["ece"] == round(raw_b, 6)
    assert cal["snapshot_a"]["n"] == 15 and cal["snapshot_b"]["n"] == 204


# ---------------------------------------------------------------- P9

def _css_class_selectors(text: str):
    """Depth-aware scan: yield the class names used in selectors.
    Comments are stripped first so filenames in header comments
    (``edb.css``) are not mistaken for class selectors."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    depth = 0
    buf = []
    classes = []
    for ch in text:
        if ch == "{":
            selector = "".join(buf)
            buf = []
            classes.extend(re.findall(r"\.(edb-[A-Za-z0-9_-]+|[A-Za-z][\w-]*)",
                                      selector))
            depth += 1
        elif ch == "}":
            depth -= 1
            buf = []
        elif ch in ";:" and depth == 0:
            buf = []
        else:
            buf.append(ch)
    return classes


def test_p9_css_namespace_is_edb():
    text = CSS.read_text(encoding="utf-8")
    classes = _css_class_selectors(text)
    assert classes, "no class selectors found in edb.css"
    bad = [c for c in classes if not c.startswith("edb-")]
    assert not bad, f"non-.edb- class selectors: {sorted(set(bad))}"


# ---------------------------------------------------------------- P10

def test_p10_no_remote_assets_and_page_wiring():
    js = JS.read_text(encoding="utf-8")
    assert "fetch(" not in js and "XMLHttpRequest" not in js
    assert not re.search(r"(src|href)\s*=\s*[\"']https?://", js)
    page = PAGE.read_text(encoding="utf-8")
    for ref in ("edb.css", "edb.js", "edb-sim-data.js"):
        assert ref in page, f"page does not wire {ref}"
    remote_scripts = re.findall(r"<script[^>]+src=\"(https?://[^\"]+)\"", page)
    remote_links = re.findall(
        r"<link[^>]+rel=\"(?:stylesheet|icon|alternate|preload)\""
        r"[^>]+href=\"(https?://[^\"]+)\"", page)
    remote = remote_scripts + remote_links
    assert not remote, f"remote asset tags in page: {remote}"


# ---------------------------------------------------------------- P11

def test_p11_theme_bootstrap_braces_balanced():
    page = PAGE.read_text(encoding="utf-8")
    m = re.search(r"<script>\(function\(\)\{var d=document\.documentElement.*?\}\)\(\);</script>",
                  page, re.S)
    assert m, "theme bootstrap script not found"
    body = m.group(0)
    assert body.count("{") == body.count("}"), "unbalanced braces"


# ---------------------------------------------------------------- P12

def test_p12_sitemap_registers_page():
    sm = SITEMAP.read_text(encoding="utf-8")
    assert "eval-drift-judge-bias-explorer.html</loc>" in sm
    assert sm.count("<url>") == 60


# ---------------------------------------------------------------- P13

def test_p13_disagreement_summary_reconciles():
    d = _island()["rubric"]["disagreement"]
    items = d["items"]
    assert len(items) == d["summary"]["n_items"]
    flagged = sum(1 for it in items if it["flagged"])
    assert flagged == d["summary"]["n_flagged"]
    sev = {"severe": 0, "moderate": 0, "minor": 0}
    for it in items:
        if it["severity"] is not None:   # source nulls on unscored items
            sev[it["severity"]] += 1
    assert sev["severe"] == d["summary"]["n_severe"]
    assert sev["moderate"] == d["summary"]["n_moderate"]
    assert sum(sev.values()) <= d["summary"]["n_items"]


# ---------------------------------------------------------------- P14

def test_p14_wilson_overlay_reconciles_with_source():
    src = json.loads((REPO / mod.SOURCES["ece_curve"]).read_text())
    ov = _island()["calibration"]["wilson_overlay"]
    assert ov["n_items"] == src["n_items"]
    assert len(ov["bins"]) == len(src["bin_rows"])
    for got, want in zip(ov["bins"], src["bin_rows"]):
        assert got["bin"] == want["bin"]
        assert got["wilson_lo"] == round(want["wilson_lo"], 6)
        assert got["covers_diagonal"] == want["interval_covers_diagonal"]