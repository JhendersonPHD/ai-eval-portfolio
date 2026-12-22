"""Pins for tools/calibration_abstention_explorer.py (wave 54, mm2_visual_media_qa).

Behavioral laws, not snapshots: determinism, corpus + risk-coverage laws,
hand-derived anchors (computed independently of the module), bin-stat
consistency, SVG accessibility (role/title/desc/aria ids, shape-coded
markers), dark-mode WCAG contrast, the offline law, the disclosure law,
threshold monotonicity, --check/--json CLI laws, and the schema law.

Run from the portfolio root::

    python3 -m pytest -q test_calibration_abstention_explorer.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "calibration_abstention_explorer.py"

_spec = importlib.util.spec_from_file_location("calibration_abstention_explorer", TOOL)
assert _spec is not None and _spec.loader is not None
cae = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cae)


def _run(tmp_path: Path) -> dict[str, str]:
    """Render into tmp_path via the CLI; return name -> bytes-as-text."""
    rc = cae.main(["--out", str(tmp_path)])
    assert rc == 0
    return {n: (tmp_path / n).read_text(encoding="utf-8")
            for n in ("chart.svg", "index.html", "results.json")}


def _results(files: dict[str, str]) -> dict:
    return json.loads(files["results.json"])


def _lum(hexrgb: str) -> float:
    r, g, b = (int(hexrgb[i:i + 2], 16) / 255 for i in (1, 3, 5))

    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def _contrast(fg: str, bg: str) -> float:
    hi, lo = sorted((_lum(fg), _lum(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


# --------------------------------------------------------------------------
# 1. generation law
# --------------------------------------------------------------------------
def test_generator_writes_three_artifacts(tmp_path):
    files = _run(tmp_path)
    assert sorted(files) == ["chart.svg", "index.html", "results.json"]
    assert all(len(t) > 1000 for t in files.values())


# --------------------------------------------------------------------------
# 2. determinism law (byte-identical across renders)
# --------------------------------------------------------------------------
def test_determinism_sha256_identical(tmp_path):
    a = _run(tmp_path / "a")
    b = _run(tmp_path / "b")
    for name in a:
        assert hashlib.sha256(a[name].encode()).hexdigest() == \
            hashlib.sha256(b[name].encode()).hexdigest(), name


# --------------------------------------------------------------------------
# 3. corpus law + risk-coverage law
# --------------------------------------------------------------------------
def test_corpus_and_risk_coverage_law(tmp_path):
    res = _results(_run(tmp_path))
    corpus = res["corpus"]
    assert corpus["n_items"] == 240
    assert corpus["n_levels"] == 10 and corpus["items_per_level"] == 24
    assert sum(corpus["correct_counts"]) == 120
    assert corpus["base_rate"] == pytest.approx(0.5, abs=1e-12)

    rc = res["risk_coverage"]
    pts = rc["points"]
    assert [p["k"] for p in pts] == [24 * i for i in range(1, 11)]
    cov = [p["coverage"] for p in pts]
    err = [p["selective_error"] for p in pts]
    assert all(cov[i] < cov[i + 1] for i in range(9))
    assert all(err[i] < err[i + 1] for i in range(9)), "risk must rise with coverage"
    # first decile: level 9 (23/24 correct); full coverage: base rate
    assert err[0] == pytest.approx(1 / 24, abs=1e-6)
    assert err[-1] == pytest.approx(0.5, abs=1e-6)
    # rank-preserving affine transforms share the curve; blind has none
    assert rc["rank_preserving_affine"] is True
    assert rc["aurc_by_system"]["calibrated"] == rc["aurc_by_system"]["overconfident"]
    assert rc["aurc_by_system"]["blind"] is None
    assert "no discriminating ranking" in rc["blind_reason"]


# --------------------------------------------------------------------------
# 4. hand-derived anchors (computed independently of the module)
# --------------------------------------------------------------------------
def test_hand_anchors(tmp_path):
    res = _results(_run(tmp_path))
    sys = res["systems"]
    a = res["anchors"]
    counts = [1, 4, 6, 8, 11, 13, 16, 18, 20, 23]
    p = [(k + 0.5) / 10 for k in range(10)]
    n = 24
    # calibrated: 10 single-level bins -> mean |acc - p|
    ece_cal = sum(abs(counts[k] / n - p[k]) for k in range(10)) / 10
    assert ece_cal == pytest.approx(0.01, abs=1e-9)
    # overconfident: pairs of levels merge into 5 bins (weight 0.2)
    gaps_over = []
    for j in (0, 2, 4, 6, 8):
        acc = (counts[j] + counts[j + 1]) / 48
        conf = 0.5 + 0.5 * (p[j] + p[j + 1]) / 2
        gaps_over.append(abs(acc - conf))
    assert sum(0.2 * g for g in gaps_over) == pytest.approx(0.25, abs=1e-9)
    assert sys["overconfident"]["ece"] == pytest.approx(0.25, abs=1e-9)
    assert sys["blind"]["ece"] == pytest.approx(0.40, abs=1e-9)
    assert sys["calibrated"]["ece"] == pytest.approx(0.01, abs=1e-9)

    def brier_of(conf_fn) -> float:
        tot = 0.0
        for k in range(10):
            c = conf_fn(p[k])
            tot += counts[k] * (c - 1) ** 2 + (n - counts[k]) * c ** 2
        return tot / 240

    assert brier_of(lambda x: x) == pytest.approx(0.1675, abs=1e-9)
    assert brier_of(lambda x: 0.5 + 0.5 * x) == pytest.approx(0.250625, abs=1e-9)
    assert sys["calibrated"]["brier"] == pytest.approx(0.1675, abs=1e-9)
    assert sys["overconfident"]["brier"] == pytest.approx(0.250625, abs=1e-9)
    assert sys["blind"]["brier"] == pytest.approx(0.41, abs=1e-9)
    assert a["ece_calibrated"] == pytest.approx(0.01, abs=1e-9)
    assert a["brier_overconfident"] == pytest.approx(0.250625, abs=1e-9)
    assert a["base_rate"] == pytest.approx(0.5, abs=1e-12)


# --------------------------------------------------------------------------
# 5. bin-stat consistency law + independent AURC recomputation
# --------------------------------------------------------------------------
def test_bins_and_aurc_consistency(tmp_path):
    res = _results(_run(tmp_path))
    for name in ("calibrated", "overconfident", "blind"):
        s = res["systems"][name]
        bins = s["bins"]
        assert sum(b["n"] for b in bins) == 240
        assert all(0 <= b["lower"] <= b["mean_confidence"] < b["upper"] <= 1
                   for b in bins)
        ece = sum(b["n"] / 240 * abs(b["accuracy"] - b["mean_confidence"])
                  for b in bins)
        mce = max(abs(b["accuracy"] - b["mean_confidence"]) for b in bins)
        assert s["ece"] == pytest.approx(ece, abs=1e-6)
        assert s["mce"] == pytest.approx(mce, abs=1e-6)
    assert [b["n"] for b in res["systems"]["calibrated"]["bins"]] == [24] * 10
    assert [b["n"] for b in res["systems"]["overconfident"]["bins"]] == [48] * 5
    assert res["systems"]["blind"]["bins"][0]["n"] == 240
    # AURC recomputed independently from the disclosed ordering rule
    counts = [1, 4, 6, 8, 11, 13, 16, 18, 20, 23]
    order = []
    for k in reversed(range(10)):
        order += [1] * counts[k] + [0] * (24 - counts[k])
    cum, risks = 0, []
    for i, y in enumerate(order, 1):
        cum += y
        risks.append(1 - cum / i)
    assert res["risk_coverage"]["aurc"] == pytest.approx(sum(risks) / 240, abs=1e-6)


# --------------------------------------------------------------------------
# 6. SVG accessibility law
# --------------------------------------------------------------------------
def test_svg_accessibility(tmp_path):
    svg = _run(tmp_path)["chart.svg"]
    assert 'role="img"' in svg
    assert '<title id="cae-title">' in svg
    assert '<desc id="cae-desc">' in svg
    labelled = re.search(r'aria-labelledby="([^"]+)"', svg)
    assert labelled
    ids = set(re.findall(r'\bid="([^"]+)"', svg))
    for ref in labelled.group(1).split():
        assert ref in ids, f"aria-labelledby references missing id {ref}"
    # shape-coded, not colour-only
    assert svg.count('data-series="rel-cal"') == 10   # circles
    assert svg.count('data-series="rel-over"') == 5   # squares
    assert svg.count('data-series="rel-blind"') == 1  # diamond
    assert svg.count('data-series="rc-pt"') == 10     # circles
    assert svg.count('data-series="rc-blind"') == 1   # diamond
    assert 'data-series="rc-line"' in svg
    for word in ("circle markers", "square markers", "diamond markers"):
        assert word in svg


# --------------------------------------------------------------------------
# 7. dark-mode contrast law (WCAG AA >= 4.5 for every text fill)
# --------------------------------------------------------------------------
def test_dark_mode_contrast(tmp_path):
    svg = _run(tmp_path)["chart.svg"]
    bg = re.search(r'<rect x="0" y="0"[^>]*fill="(#[0-9a-fA-F]{6})"', svg)
    assert bg, "no background rect found"
    fills = set(re.findall(r'<text[^>]*fill="(#[0-9a-fA-F]{6})"', svg))
    assert fills, "no text elements found"
    for fill in fills:
        assert _contrast(fill, bg.group(1)) >= 4.5, f"{fill} fails AA on {bg.group(1)}"


# --------------------------------------------------------------------------
# 8. offline law (zero external resources anywhere)
# --------------------------------------------------------------------------
def test_offline_law(tmp_path):
    files = _run(tmp_path)
    html, svg = files["index.html"], files["chart.svg"]
    assert "<script src" not in html
    assert "<link " not in html
    assert "url(" not in html
    assert "@import" not in html
    assert "<script" not in html
    assert "xlink:href" not in svg
    assert "<image" not in svg
    assert "<script" not in svg


# --------------------------------------------------------------------------
# 9. disclosure law (formulas, anchors, synthetic nature, citations)
# --------------------------------------------------------------------------
def test_disclosure_law(tmp_path):
    files = _run(tmp_path)
    html = files["index.html"]
    assert "synthetic" in html.lower()
    assert "0.5 + 0.5 * p" in html
    assert "0.90" in html
    for token in ("240", "CORRECT_COUNTS", "ECE = sum_b", "Brier = mean",
                  "abstain when", "calibrated", "overconfident", "blind"):
        assert token in html, f"undisclosed token {token}"
    cites = re.findall(r'href="(https://[^"]+)"', html)
    assert len(cites) >= 4
    assert any("arxiv.org" in u for u in cites)
    res = _results(files)
    assert res["nature"].startswith("SYNTHETIC")
    assert len(res["citations"]) >= 4
    # the chart's real text alternative = its tables
    assert html.count("<table>") >= 4
    assert html.count("<figure>") == 1


# --------------------------------------------------------------------------
# 10. threshold / abstention law (monotone coverage, anchor coverages)
# --------------------------------------------------------------------------
def test_threshold_law(tmp_path):
    res = _results(_run(tmp_path))
    sweeps = res["threshold_sweep"]
    for name in ("calibrated", "overconfident", "blind"):
        cov = [r["coverage"] for r in sweeps[name]]
        assert len(cov) == 21
        assert all(cov[i] >= cov[i + 1] for i in range(20)), \
            f"{name} coverage must be non-increasing in tau"
        assert cov[0] == 1.0 and cov[-1] == 0.0
    by = {n: {r["tau"]: r for r in sweeps[n]} for n in sweeps}
    assert by["calibrated"][0.90]["coverage"] == pytest.approx(0.10, abs=1e-9)
    assert by["overconfident"][0.90]["coverage"] == pytest.approx(0.20, abs=1e-9)
    assert by["blind"][0.90]["coverage"] == pytest.approx(1.0, abs=1e-9)
    assert by["calibrated"][0.90]["selective_error"] == pytest.approx(1 / 24, abs=1e-6)
    assert by["blind"][0.90]["selective_error"] == pytest.approx(0.5, abs=1e-9)
    assert res["anchors"]["tau_0_90_coverage_blind"] == 1.0


# --------------------------------------------------------------------------
# 11. --check law (rc 0 clean, rc 1 tampered)
# --------------------------------------------------------------------------
def test_check_mode(tmp_path):
    out = tmp_path / "out"
    assert cae.main(["--out", str(out)]) == 0
    assert cae.main(["--check", str(out)]) == 0
    victim = out / "chart.svg"
    victim.write_text(victim.read_text(encoding="utf-8").replace(
        'role="img"', 'role="presentation"', 1), encoding="utf-8")
    assert cae.main(["--check", str(out)]) == 1


# --------------------------------------------------------------------------
# 12. schema law + --json CLI law
# --------------------------------------------------------------------------
def test_schema_and_json_flag(tmp_path, capsys):
    out = tmp_path / "out"
    files = _run(out)
    res = _results(files)
    assert res["schema"] == "l3-portfolio/calibration-abstention-explorer/v1"
    for key in ("nature", "corpus", "binning", "systems", "risk_coverage",
                "threshold_grid", "threshold_sweep", "anchors", "citations"):
        assert key in res, f"missing results.json key {key}"
    for name in ("calibrated", "overconfident", "blind"):
        s = res["systems"][name]
        assert set(s) == {"label", "formula", "confidence_levels", "ece",
                          "mce", "brier", "n_nonempty_bins", "bins"}
        assert len(s["confidence_levels"]) == 10
    assert set(res["systems"]["calibrated"]["bins"][0]) == {
        "bin", "lower", "upper", "n", "mean_confidence", "accuracy"}
    assert set(res["risk_coverage"]["points"][0]) == {
        "coverage", "k", "answered", "selective_accuracy", "selective_error",
        "hallucination_rate"}
    assert set(res["threshold_sweep"]["calibrated"][0]) == {
        "tau", "coverage", "answered", "selective_accuracy",
        "selective_error", "abstention_rate"}
    capsys.readouterr()  # drain the "wrote ..." line from the earlier run
    assert cae.main(["--out", str(tmp_path / "j"), "--json"]) == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["schema"] == res["schema"]
    assert summary["metrics"]["calibrated"]["ece"] == res["systems"]["calibrated"]["ece"]
    assert summary["anchors"]["base_rate"] == res["anchors"]["base_rate"]
    assert set(summary["files"]) == {"chart.svg", "index.html", "results.json"}
