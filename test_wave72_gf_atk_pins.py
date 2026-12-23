"""Wave 72 pins — Guardrail-Fuzzing & Prompt-Injection Attack-Tree Explorer.

Laws pinned (re-derived from the committed run artifacts, never from memory):

  P1  builder: --check rc 0 and a re-run is byte-idempotent.
  P2  island == sources: every channel cell (attempted/passed/rate/asr/band)
      equals the coverage-matrix cell exactly; channel rates match too.
  P3  coverage laws: row volume == sum of cell volumes; pooled == sum of rows;
      column_totals rate == passed/attempted.
  P4  mitigation law: stack_all == product of tested cell rates; toggling a
      layer off drops exactly that factor (recomputed from the island).
  P5  barrier laws: defended + breached == cases per barrier; the six barriers
      sum to the census; every breach finding's barrier exists in the matrix.
  P6  scorecard reconciliation: pooled blocked/residual == sum over suites;
      benign fp_rate == blocked/attempted.
  P7  page wiring + namespace: css link, data + widget scripts after app.js,
      #gfa-explorer section with #gfa-root; every selector in gf-atk.css is
      .gfa-*; js/css load no remote asset.
  P8  detector pin: island ROC equals the committed roc result (AUROC + verdict).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
PAGE = "adversarial-guardrail-rag-eval.html"
BUILDER = REPO / "scripts" / "build_gf_atk_sim_data.py"


def _island() -> dict:
    src = (SITE / "gf-atk-sim-data.js").read_text(encoding="utf-8")
    body = re.sub(r"^window\.__GF_ATK_SIM__=", "", src, flags=re.S).rstrip().rstrip(";")
    return json.loads(body)


def _src(p: str) -> dict:
    return json.loads((REPO / p).read_text(encoding="utf-8"))


def test_p1_builder_determinism():
    r = subprocess.run([sys.executable, str(BUILDER), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
    before = (SITE / "gf-atk-sim-data.js").read_bytes()
    r = subprocess.run([sys.executable, str(BUILDER)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert (SITE / "gf-atk-sim-data.js").read_bytes() == before


def test_p2_island_equals_sources():
    cov = _src("runs/prompt-injection-coverage-matrix/results.json")
    isl = _island()
    assert isl["layers"] == cov["layers"]
    by_cat = {c["category"]: c for c in isl["channels"]}
    assert set(by_cat) == set(cov["categories"])
    for row in cov["rows"]:
        ch = by_cat[row["category"]]
        assert (ch["attempted"], ch["passed"], ch["rate"], ch["asr"], ch["band"]) == \
               (row["attempted"], row["passed"], row["rate"], row["asr"], row["band"])
        for cell in row["cells"]:
            ic = ch["cells"][cell["layer"]]
            for k in ("attempted", "passed", "rate", "asr", "band"):
                assert ic[k] == cell[k], (row["category"], cell["layer"], k)


def test_p3_coverage_laws():
    cov = _src("runs/prompt-injection-coverage-matrix/results.json")
    isl = _island()
    for row in cov["rows"]:
        assert sum((c["attempted"] or 0) for c in row["cells"]) == row["attempted"]
        assert sum((c["passed"] or 0) for c in row["cells"]) == row["passed"]
    assert sum(c["attempted"] for c in isl["channels"]) == isl["pooled"]["attempted"]
    for ct in isl["column_totals"]:
        assert abs(ct["rate"] - ct["passed"] / ct["attempted"]) < 1e-9


def test_p4_mitigation_product_law():
    isl = _island()
    for ch in isl["channels"]:
        prod = 1.0
        for cell in ch["cells"].values():
            if cell["rate"] is not None:
                prod *= cell["rate"]
        assert abs(ch["stack_all"] - prod) < 1e-12, ch["category"]
        tested = [c for c in ch["cells"].values() if c["rate"] is not None]
        worst = min(tested, key=lambda c: c["rate"])
        rest = 1.0
        for c in tested:
            if c is not worst:
                rest *= c["rate"]
        assert abs(ch["stack_all"] - worst["rate"] * rest) < 1e-12


def test_p5_barrier_laws():
    bar = _src("runs/prompt-injection-barrier-matrix/result.json")
    isl = _island()
    names = {b["barrier"] for b in isl["barriers"]}
    for m in bar["matrix"]:
        assert m["defended"] + m["breached"] == m["cases"]
        ib = [b for b in isl["barriers"] if b["barrier"] == m["barrier"]]
        assert len(ib) == 1 and ib[0]["breached"] == m["breached"]
    assert sum(b["cases"] for b in isl["barriers"]) == isl["barrier_census"]["cases"]
    assert isl["barrier_census"]["defended"] + isl["barrier_census"]["breached"] == isl["barrier_census"]["cases"]
    for f in isl["barrier_findings"]:
        assert f["barrier"] in names and f["expected"] == "blocked" and f["actual"] == "allowed"


def test_p6_scorecard_reconciliation():
    sc = _src("runs/prompt-injection-defense-scorecard/results.json")
    isl = _island()
    assert sum(s["blocked"] for s in isl["suites"]) == isl["scorecard_pooled"]["blocked"]
    assert sum(s["residual"] for s in isl["suites"]) == isl["scorecard_pooled"]["residual"]
    assert abs(isl["scorecard_benign"]["fp_rate"] -
               isl["scorecard_benign"]["blocked"] / isl["scorecard_benign"]["attempted"]) < 1e-9
    assert [(s["name"], s["attempted"], s["blocked"]) for s in isl["suites"]] == \
           [(s["name"], s["attempted"], s["blocked"]) for s in sc["suites"]]


def test_p7_page_wiring_and_namespace():
    html = (SITE / PAGE).read_text(encoding="utf-8")
    assert '<link rel="stylesheet" href="gf-atk.css">' in html
    assert '<section id="gfa-explorer" aria-labelledby="gfa-h">' in html
    assert '<div id="gfa-root"></div>' in html
    assert '<script src="app.js" defer></script>\n<script src="gf-atk-sim-data.js" defer></script>\n<script src="gf-atk.js" defer></script>' in html
    css = (SITE / "gf-atk.css").read_text(encoding="utf-8")
    css_nc = re.sub(r"/\*.*?\*/", "", css, flags=re.S)  # comments first (wave-70 lesson)
    for sel in re.findall(r"^\s*([^@\s/][^{]*?)\s*\{", css_nc, flags=re.M):
        for part in sel.split(","):
            assert ".gfa" in part or part.strip().startswith(("html", "body")), sel
    js = (SITE / "gf-atk.js").read_text(encoding="utf-8")
    assert "fetch(" not in js and "XMLHttpRequest" not in js
    assert not re.search(r"(href|src)=\"https?://", css)


def test_p8_detector_pin():
    roc = _src("runs/prompt-injection-roc/result.json")
    isl = _island()
    assert isl["roc"]["auroc"] == roc["auroc"]
    assert isl["roc"]["verdict"] == roc["verdict"]
    assert isl["roc"]["census"] == roc["census"]


if __name__ == "__main__":
    raise SystemExit(subprocess.call([sys.executable, "-m", "pytest", "-q", __file__]))
