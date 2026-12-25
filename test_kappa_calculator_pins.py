"""PF-3 pins — deterministic Cohen's kappa calculator & paradox lab.

Executes the shipped ``site/kappa-calculator.js`` directly under ``node`` (zero
mirror drift) and pins:
  - Hand-computed fixtures to 3 decimals, including the CS 07 degenerate
    always-yes paradox (p_o = 1.000, p_e = 1.000 => kappa = 0.000).
  - Balanced substantial pair, high-agreement prevalence paradox, worse-than-
    chance negative kappa, and 3x3 multiclass columns.
  - CSV, TSV, and whitespace column parsers with header auto-skip.
  - Seeded bootstrap 95% CI determinism and invalid-input error codes.
  - HTML metadata, privacy copy, zero external origins, and 1200x630 OG PNG.
"""
from __future__ import annotations

import json
import re
import struct
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
HTML = SITE / "kappa-calculator.html"
CSS = SITE / "kappa-calculator.css"
JS = SITE / "kappa-calculator.js"
OG_PNG = SITE / "media" / "social" / "og" / "kappa-calculator.png"

DRIVER = """\
const K = require(process.argv[2]);
const mode = process.argv[3];
const payload = JSON.parse(require('fs').readFileSync(process.argv[4], 'utf8'));
const out = payload.map(item => {
  try {
    if (mode === 'matrix') {
      return { ok: true, result: K.evaluateMatrix(item.matrix, item.labels, item.opts || {}) };
    }
    if (mode === 'columns') {
      return { ok: true, result: K.evaluateColumns(item.text, item.opts || {}) };
    }
    throw new Error('unknown mode: ' + mode);
  } catch (e) {
    return { ok: false, code: e.code || null, message: e.message };
  }
});
process.stdout.write(JSON.stringify(out));
"""


def _run_node(tmp_path: Path, mode: str, items: list) -> list:
    driver = tmp_path / "driver.js"
    driver.write_text(DRIVER, encoding="utf-8")
    data = tmp_path / "payload.json"
    data.write_text(json.dumps(items), encoding="utf-8")
    proc = subprocess.run(
        ["node", str(driver), str(JS), mode, str(data)],
        capture_output=True, text=True, timeout=30,
    )
    assert proc.returncode == 0, f"node failed: {proc.stderr}"
    return json.loads(proc.stdout)


def _png_dims(path: Path) -> tuple[int, int]:
    raw = path.read_bytes()
    assert raw[:8] == b"\x89PNG\r\n\x1a\n"
    assert raw[12:16] == b"IHDR"
    return struct.unpack(">II", raw[16:24])


def test_matrix_math_fixtures_to_three_decimals(tmp_path):
    fixtures = [
        # (name, matrix, labels, po, pe, kappa, degenerate)
        ("cs07_degenerate", [[36, 0], [0, 0]], ["yes", "no"], 1.000, 1.000, 0.000, True),
        ("balanced_substantial", [[24, 4], [2, 20]], ["pass", "fail"], 0.880, 0.502, 0.759, False),
        ("prevalence_paradox", [[45, 2], [2, 1]], ["safe", "unsafe"], 0.920, 0.887, 0.291, False),
        ("perfect_balanced", [[15, 0], [0, 15]], ["yes", "no"], 1.000, 0.500, 1.000, False),
        ("worse_than_chance", [[2, 8], [8, 2]], ["a", "b"], 0.200, 0.500, -0.600, False),
    ]
    out = _run_node(
        tmp_path,
        "matrix",
        [{"matrix": m, "labels": lbls, "opts": {"seed": 42, "resamples": 1000}} for _, m, lbls, *_ in fixtures],
    )
    for (name, _m, _lbls, exp_po, exp_pe, exp_k, exp_deg), entry in zip(fixtures, out):
        assert entry["ok"], (name, entry)
        r = entry["result"]
        assert r["schema"] == "l3-portfolio/kappa-calculator/v1"
        assert round(r["po"], 3) == exp_po, (name, r["po"], exp_po)
        assert round(r["pe"], 3) == exp_pe, (name, r["pe"], exp_pe)
        assert round(r["kappa"], 3) == exp_k, (name, r["kappa"], exp_k)
        assert r["degenerate"] is exp_deg, (name, r["degenerate"], exp_deg)
        if exp_deg:
            assert r["ci"]["low"] == 0 and r["ci"]["high"] == 0
            assert "degenerate" in r["interpretation"]["summary"].lower()
        else:
            assert r["ci"]["low"] <= r["ci"]["high"], (name, r["ci"])


def test_column_parsers_csv_tsv_whitespace_and_multiclass(tmp_path):
    csv_text = "rater_a,rater_b\n" + "\n".join(["yes,yes"] * 36)
    tsv_text = "human\tjudge\n" + "\n".join(
        ["pass\tpass"] * 24 + ["pass\tfail"] * 4 + ["fail\tpass"] * 2 + ["fail\tfail"] * 20
    )
    ws_text = "\n".join(
        ["safe safe"] * 45 + ["safe unsafe"] * 2 + ["unsafe safe"] * 2 + ["unsafe unsafe"] * 1
    )
    multi_text = "\n".join(["a,a", "b,b", "c,c", "a,b", "b,c", "c,a"])
    out = _run_node(
        tmp_path,
        "columns",
        [
            {"text": csv_text, "opts": {"seed": 42, "resamples": 500}},
            {"text": tsv_text, "opts": {"seed": 42, "resamples": 500}},
            {"text": ws_text, "opts": {"seed": 42, "resamples": 500}},
            {"text": multi_text, "opts": {"seed": 42, "resamples": 500}},
        ],
    )
    assert out[0]["ok"] and out[0]["result"]["headerSkipped"] is True
    assert round(out[0]["result"]["po"], 3) == 1.000
    assert round(out[0]["result"]["pe"], 3) == 1.000
    assert round(out[0]["result"]["kappa"], 3) == 0.000
    assert out[0]["result"]["degenerate"] is True

    assert out[1]["ok"] and out[1]["result"]["headerSkipped"] is True
    assert round(out[1]["result"]["po"], 3) == 0.880
    assert round(out[1]["result"]["kappa"], 3) == 0.759

    assert out[2]["ok"] and out[2]["result"]["headerSkipped"] is False
    assert round(out[2]["result"]["po"], 3) == 0.920
    assert round(out[2]["result"]["kappa"], 3) == 0.291

    # 3x3 multiclass: po = 3/6 = 0.500, pe = 3*(2/6)*(2/6) = 0.333, kappa = 0.250
    assert out[3]["ok"] and out[3]["result"]["k"] == 3
    assert round(out[3]["result"]["po"], 3) == 0.500
    assert round(out[3]["result"]["pe"], 3) == 0.333
    assert round(out[3]["result"]["kappa"], 3) == 0.250


def test_bootstrap_ci_determinism(tmp_path):
    scenario = {"matrix": [[24, 4], [2, 20]], "labels": ["pass", "fail"], "opts": {"seed": 42, "resamples": 2000}}
    first = _run_node(tmp_path, "matrix", [scenario])[0]["result"]["ci"]
    second = _run_node(tmp_path, "matrix", [scenario])[0]["result"]["ci"]
    assert first == second
    assert first["seed"] == 42 and first["resamples"] == 2000
    assert 0.45 < first["low"] < 0.759 < first["high"] < 0.98


def test_invalid_inputs_rejected(tmp_path):
    bad_matrices = [
        {"matrix": [[0, 0], [0, 0]]},
        {"matrix": [[-1, 2], [0, 3]]},
        {"matrix": [[1.5, 0], [0, 2]]},
        {"matrix": [[1, 2]]},
    ]
    bad_cols = [
        {"text": ""},
        {"text": "only_one_column\n"},
        {"text": "a,b,c\n"},
    ]
    m_out = _run_node(tmp_path, "matrix", bad_matrices)
    c_out = _run_node(tmp_path, "columns", bad_cols)
    assert all((not e["ok"] and e["code"] == "INVALID_INPUT") for e in m_out)
    assert all((not e["ok"] and e["code"] in {"INVALID_INPUT", "PARSE_ERROR"}) for e in c_out)


def test_html_css_og_contract():
    html = HTML.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")

    # Privacy statement explicitly required
    assert "100% client-side" in html
    assert "your labels never leave the browser" in html

    # Favicons, canonical, OG, Twitter meta pointing to 1200x630 PNG
    assert 'rel="icon" href="favicon.ico"' in html
    assert 'rel="icon" href="favicon.svg"' in html
    assert '<link rel="canonical" href="https://jonathonhendersonphd.com/kappa-calculator.html">' in html
    og_url = "https://jonathonhendersonphd.com/media/social/og/kappa-calculator.png"
    assert f'property="og:image" content="{og_url}"' in html
    assert 'property="og:image:width" content="1200"' in html
    assert 'property="og:image:height" content="630"' in html
    assert f'name="twitter:image" content="{og_url}"' in html
    assert OG_PNG.is_file()
    assert _png_dims(OG_PNG) == (1200, 630)

    # Zero external network URLs (canonical/og/twitter metadata URLs are not fetches)
    asset_urls = re.findall(r'(?:src|href)="(https?://[^"]+)"', html)
    assert asset_urls == ["https://jonathonhendersonphd.com/kappa-calculator.html"], asset_urls

    # Accessibility + reduced motion
    assert ":focus-visible" in css
    assert "prefers-reduced-motion" in css
    assert 'aria-live="polite"' in html
    assert 'role="status"' in html
