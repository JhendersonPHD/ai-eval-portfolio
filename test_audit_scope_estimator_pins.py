"""Wave 270 pins — interactive audit-scope estimator widget
(site/audit-scope-estimator.html, schema l3-portfolio/audit-scope-estimator/v1).

The estimator core lives INSIDE the shipped HTML (single self-contained file,
offline, zero CDN) as ``<script id="ase-core">``. These pins extract that block,
write it plus a tiny driver to tmp_path, and drive it under node — the SAME code
the browser runs, so there is no mirror to drift (w2210 roi-calculator
convention). One harness subprocess serves all scenarios; whole file < 2 s.

Anchors hand-computed from the documented laws (core header comment):
    price law: raw = base + perPage * max(0, pages - capPages)
               depthMult = 1 + 0.10 * (depthCount - 1)
               price = round10(raw * depthMult), round10 = round(x/10)*10
  A (6 pages, [ux], once)         -> starter:    400 + 25*6      = 550  -> 550
  B (12 pages, [ux,perf,a11y], monthly) -> production: (1200+480)*1.2 = 2016 -> 2020
  C (40 pages, [ux], continuous)  -> retainer:   950 + 15*20     = 1250 -> 1250/mo
  D (9 pages, [ux], once)         -> production: 1200 + 40*9     = 1560 -> 1560
  E (8 pages, [ux,perf], once)    -> starter:    (400+200)*1.1   = 660  -> 660
  F (8 pages, 5 tracks, once)     -> production: (1200+320)*1.4  = 2128 -> 2130
  G retainer cap law: 20 pages -> 950; 21 pages -> round10(965) = 970
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
HTML = REPO / "site" / "audit-scope-estimator.html"

EXPECTED_SCHEMA = "l3-portfolio/audit-scope-estimator/v1"
EXPECTED_TIERS = ["starter", "production", "retainer"]
EXPECTED_TRACKS = ["surface", "ux", "perf", "a11y", "seo"]
EXPECTED_CADENCES = ["once", "monthly", "continuous"]

DRIVER = """\
const core = require(process.argv[2]);
const scenarios = JSON.parse(require('fs').readFileSync(process.argv[3], 'utf8'));
const out = scenarios.map(s => {
  try { return { ok: true, result: core.estimateScope(s) }; }
  catch (e) { return { ok: false, code: e.code || null, message: e.message }; }
});
process.stdout.write(JSON.stringify(out));
"""

# (label, input, expected tierId, expected price, expected period)
ANCHORS = [
    ("A", {"pages": 6, "depth": ["ux"], "cadence": "once"}, "starter", 550, "one-off"),
    ("B", {"pages": 12, "depth": ["ux", "perf", "a11y"], "cadence": "monthly"}, "production", 2020, "one-off"),
    ("C", {"pages": 40, "depth": ["ux"], "cadence": "continuous"}, "retainer", 1250, "per-month"),
    ("D", {"pages": 9, "depth": ["ux"], "cadence": "once"}, "production", 1560, "one-off"),
    ("E", {"pages": 8, "depth": ["ux", "perf"], "cadence": "once"}, "starter", 660, "one-off"),
    ("F", {"pages": 8, "depth": EXPECTED_TRACKS, "cadence": "once"}, "production", 2130, "one-off"),
    ("G1", {"pages": 20, "depth": ["ux"], "cadence": "continuous"}, "retainer", 950, "per-month"),
    ("G2", {"pages": 21, "depth": ["ux"], "cadence": "continuous"}, "retainer", 970, "per-month"),
]

INVALID_INPUTS = [
    {"pages": 0, "depth": ["ux"], "cadence": "once"},
    {"pages": 201, "depth": ["ux"], "cadence": "once"},
    {"pages": 2.5, "depth": ["ux"], "cadence": "once"},
    {"pages": "six", "depth": ["ux"], "cadence": "once"},
    {"pages": 6, "depth": [], "cadence": "once"},
    {"pages": 6, "depth": ["nope"], "cadence": "once"},
    {"pages": 6, "depth": ["ux", "ux"], "cadence": "once"},
    {"pages": 6, "depth": ["ux"], "cadence": "weekly"},
    None,
]


def _core_text() -> str:
    m = re.search(
        r'<script id="ase-core">([\s\S]*?)</script>', HTML.read_text(encoding="utf-8")
    )
    assert m, "ase-core script block missing from the shipped HTML"
    return m.group(1)


def _run_node(tmp_path: Path, scenarios: list) -> list:
    core = tmp_path / "ase-core.js"
    core.write_text(_core_text(), encoding="utf-8")
    driver = tmp_path / "driver.js"
    driver.write_text(DRIVER, encoding="utf-8")
    sc = tmp_path / "scenarios.json"
    sc.write_text(json.dumps(scenarios), encoding="utf-8")
    proc = subprocess.run(
        ["node", str(driver), str(core), str(sc)],
        capture_output=True, text=True, timeout=30,
    )
    assert proc.returncode == 0, f"node harness failed: {proc.stderr}"
    return json.loads(proc.stdout)


@pytest.fixture(scope="module")
def anchor_results(tmp_path_factory) -> list:
    tmp = tmp_path_factory.mktemp("ase")
    return _run_node(tmp, [s for (_, s, _, _, _) in ANCHORS])


@pytest.fixture(scope="module")
def invalid_results(tmp_path_factory) -> list:
    tmp = tmp_path_factory.mktemp("ase-invalid")
    return _run_node(tmp, INVALID_INPUTS)


def test_harness_smoke_and_schema(anchor_results):
    assert len(anchor_results) == len(ANCHORS)
    for entry in anchor_results:
        assert entry["ok"], entry
        assert entry["result"]["schema"] == EXPECTED_SCHEMA


def test_tier_recommendation_law(anchor_results):
    for (label, _inp, tier, _price, _period), entry in zip(ANCHORS, anchor_results):
        assert entry["result"]["tierId"] == tier, f"anchor {label} tier law"


def test_price_and_period_anchors(anchor_results):
    for (label, _inp, _tier, price, period), entry in zip(ANCHORS, anchor_results):
        r = entry["result"]
        assert r["price"] == price, f"anchor {label} price law: got {r['price']} want {price}"
        assert r["period"] == period, f"anchor {label} period law"


def test_cadence_laws(tmp_path):
    out = _run_node(tmp_path, [
        {"pages": 1, "depth": ["surface"], "cadence": "continuous"},
        {"pages": 200, "depth": EXPECTED_TRACKS, "cadence": "continuous"},
        {"pages": 200, "depth": EXPECTED_TRACKS, "cadence": "monthly"},
        {"pages": 1, "depth": ["surface"], "cadence": "monthly"},
    ])
    assert all(e["ok"] for e in out)
    assert out[0]["result"]["tierId"] == "retainer"
    assert out[1]["result"]["tierId"] == "retainer"
    assert out[2]["result"]["tierId"] == "production"
    assert out[3]["result"]["tierId"] == "production"


def test_starter_envelope_boundary(tmp_path):
    out = _run_node(tmp_path, [
        {"pages": 8, "depth": ["surface", "ux"], "cadence": "once"},
        {"pages": 8, "depth": ["surface", "ux", "perf"], "cadence": "once"},
        {"pages": 7, "depth": EXPECTED_TRACKS, "cadence": "once"},
    ])
    assert out[0]["result"]["tierId"] == "starter"
    assert out[1]["result"]["tierId"] == "production"  # depthCount 3 > 2
    assert out[2]["result"]["tierId"] == "production"  # 5 tracks > 2


def test_depth_multiplier_monotonic(tmp_path):
    out = _run_node(tmp_path, [
        {"pages": 10, "depth": ["ux"], "cadence": "once"},
        {"pages": 10, "depth": ["ux", "perf"], "cadence": "once"},
        {"pages": 10, "depth": ["ux", "perf", "a11y"], "cadence": "once"},
    ])
    prices = [e["result"]["price"] for e in out]
    assert prices == sorted(prices) and len(set(prices)) == 3, prices
    # 1600 -> 1760 -> 1920 (round10 of 1600*1.2=1920, 1600*1.1=1760)
    assert prices == [1600, 1760, 1920]


def test_validation_law(invalid_results):
    assert len(invalid_results) == len(INVALID_INPUTS)
    for entry in invalid_results:
        assert not entry["ok"], entry
        assert entry["code"] == "INVALID_INPUT", entry
        assert entry["message"]


def test_determinism(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("ase-det")
    scenarios = [s for (_, s, _, _, _) in ANCHORS]
    first = _run_node(tmp, scenarios)
    second = _run_node(tmp, scenarios)
    assert first == second


def test_included_lists_law(anchor_results):
    seen = {}
    for entry in anchor_results:
        r = entry["result"]
        inc = r["included"]
        assert isinstance(inc, list) and len(inc) == 4, r
        assert all(isinstance(s, str) and s.strip() for s in inc)
        assert len(set(inc)) == len(inc)
        assert len(r["rationale"]) >= 1
        seen.setdefault(r["tierId"], inc)
    assert set(seen) == {"starter", "production", "retainer"}


def test_html_contract():
    text = HTML.read_text(encoding="utf-8")
    assert '<script id="ase-core">' in text
    assert '<script id="ase-ui">' in text
    # zero external CDN / network references (the canonical link is the one
    # allowed absolute href — SEO contract, not a fetch)
    external = [u for u in re.findall(r'(?:src|href)="(https?://[^"]+)"', text)
                if u != "https://jonathonhendersonphd.com/audit-scope-estimator.html"]
    assert external == [], f"external references found: {external}"
    # a11y: live result region + labeled controls
    assert 'aria-live="polite"' in text
    assert 'role="status"' in text
    for field in ("ase-pages", "ase-d-surface", "ase-c-once"):
        assert f'id="{field}"' in text
    assert '<label for="ase-pages">' in text
    # meta completeness: canonical + description + og
    assert '<link rel="canonical" href="https://jonathonhendersonphd.com/audit-scope-estimator.html">' in text
    assert '<meta name="description"' in text
    assert 'property="og:title"' in text and 'property="og:description"' in text
    # Obsidian palette variables present
    for token in ("#07090e", "#0e131c", "#3ee0a8", "#3ad6f2", "#b9c5d8"):
        assert token in text, token