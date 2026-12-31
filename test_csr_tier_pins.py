#!/usr/bin/env python3
"""Pins for the CS 30 verifier-tier / failure-mode explorer (ft5 wave).

Derived assertions only: every number is re-read from
runs/coding-rl-eval/results.json and compared against the generated
site/csr-tier-data.js, the page skeleton, and the builder's --check mode.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "runs" / "coding-rl-eval" / "results.json"
DATA_JS = ROOT / "site" / "csr-tier-data.js"
WIDGET_JS = ROOT / "site" / "csr-tier.js"
WIDGET_CSS = ROOT / "site" / "csr-tier.css"
PAGE = ROOT / "site" / "coding-rl-verifiable-rewards-eval.html"
BUILDER = ROOT / "scripts" / "build_csr_tier_data.py"

TIER_IDS = ["V0", "V1", "V2", "V3"]


def _payload() -> dict:
    txt = DATA_JS.read_text()
    m = re.search(r"window\.CSRTierData = (\{.*\});\s*$", txt, re.S)
    assert m, "csr-tier-data.js must assign window.CSRTierData"
    return json.loads(m.group(1))


def test_provenance_sha_matches_results_json():
    raw = SRC.read_bytes()
    p = _payload()
    assert p["provenance"]["sha256"] == hashlib.sha256(raw).hexdigest()
    src = json.loads(raw)
    assert p["provenance"]["n_boot"] == src["tiers"]["V0"]["reward_hacking_pass_rate"]["n_boot"]
    assert p["provenance"]["seed"] == src["tiers"]["V0"]["reward_hacking_pass_rate"]["seed"]


def test_schema_and_population_counts():
    p = _payload()
    assert p["schema"] == "l3-portfolio/csr-tier/v1"
    assert [t["id"] for t in p["tiers"]] == TIER_IDS
    assert len(p["modes"]) == 29
    assert len(p["solutions"]) == 64
    assert sum(m["n"] for m in p["modes"]) == 64


def test_tier_metrics_match_results_json():
    src = json.loads(SRC.read_text())
    p = _payload()
    for t in p["tiers"]:
        s = src["tiers"][t["id"]]
        assert abs(t["rh"]["point"] - s["reward_hacking_pass_rate"]["point"]) < 1e-6
        assert abs(t["mfpHo"]["point"] - s["mutant_false_pass_rate_heldout"]["point"]) < 1e-6
        assert abs(t["auc"]["point"] - s["vs_all_negatives"]["roc_auc"]["point"]) < 1e-6
        assert t["rh"]["lo"] <= t["rh"]["point"] <= t["rh"]["hi"]


def test_mode_kill_counts_match_results_json():
    src = json.loads(SRC.read_text())["failure_taxonomy"]
    p = _payload()
    for m in p["modes"]:
        s = src[m["id"]]
        assert m["n"] == s["n"]
        for tid in TIER_IDS:
            assert m["pass"][tid] == s[f"{tid}_pass"], (m["id"], tid)
        assert m["tasks"] == list(s["tasks"])


def test_solution_records_match_results_json():
    src = json.loads(SRC.read_text())["plausible_wrong_detail"]
    p = {s["task"] + "/" + s["name"]: s for s in _payload()["solutions"]}
    assert len(p) == len(src)
    for s in src:
        got = p[s["task"] + "/" + s["name"]]
        assert got["mode"] == s["mode"]
        assert (got["v0"], got["v1"], got["v2"], got["v3"]) == (s["V0"], s["V1"], s["V2"], s["V3"])
        assert got["hits"] == s["hardcode_hits"]
        assert got["errors"] == list(s["errors_hidden"])


def test_builder_check_mode_is_in_sync():
    r = subprocess.run(
        [sys.executable, str(BUILDER), "--check"], capture_output=True, text=True
    )
    assert r.returncode == 0, r.stderr


def test_page_wires_widget_without_cdn():
    html = PAGE.read_text()
    assert 'href="csr-tier.css"' in html
    assert 'src="csr-tier-data.js" defer' in html
    assert 'src="csr-tier.js" defer' in html
    assert html.index("csr-tier-data.js") < html.index("csr-tier.js")
    for cid in ("csr-root", "csr-chips", "csr-cliff", "csr-detail", "csr-matrix", "csr-status"):
        assert f'id="{cid}"' in html, cid
    assert "<noscript>" in html
    # zero CDN: the three widget assets must not reference remote URLs or fetch
    for f in (WIDGET_JS, WIDGET_CSS, DATA_JS):
        body = f.read_text()
        assert "fetch(" not in body, f.name
        assert not re.search(r"https?://", body), f.name


def test_widget_js_is_an_iife_with_tier_selection():
    body = WIDGET_JS.read_text()
    assert body.lstrip().startswith("/*")
    assert "(function () {" in body
    assert 'aria-pressed' in body
    assert "selectTier" in body
    css = WIDGET_CSS.read_text()
    assert ".csr-chip" in css and ".csr-matrix" in css and ".csr-cell-hl" in css


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except AssertionError as e:
                fails += 1
                print(f"FAIL {name}: {e}")
    raise SystemExit(1 if fails else 0)
