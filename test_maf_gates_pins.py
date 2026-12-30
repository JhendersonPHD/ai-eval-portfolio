#!/usr/bin/env python3
"""Wave 68 pins for the CS 11 claim-vs-verifier evidence graph.

Every expectation is re-derived from the harness under
runs/multi-agent-falsification/ (raw cases, results.json, the imported
orchestrator) or from the emitted files on disk. Nothing here re-states a
number that the builder has not already been forced to justify.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
RUN = REPO / "runs" / "multi-agent-falsification"
RAW = RUN / "raw" / "verification_cases.jsonl"
BUILDER = REPO / "scripts" / "build_maf_sim_data.py"
DATA = REPO / "site" / "maf-sim-data.js"
CSS = REPO / "site" / "maf-gates.css"
JS = REPO / "site" / "maf-gates.js"
PAGE = REPO / "site" / "multi-agent-falsification-gates.html"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None, path
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B = _load(BUILDER, "maf_builder")
RESULTS = json.loads((RUN / "results.json").read_text(encoding="utf-8"))
RAW_ROWS = [json.loads(l) for l in RAW.read_text(encoding="utf-8").splitlines() if l.strip()]
_DATA_TEXT = DATA.read_text(encoding="utf-8")
_START = _DATA_TEXT.index("window.__MAF_SIM__ = Object.freeze(") + len("window.__MAF_SIM__ = Object.freeze(")
DATA_JSON = json.loads(_DATA_TEXT[_START:_DATA_TEXT.rindex(");")])
PAGE_TEXT = PAGE.read_text(encoding="utf-8")
JS_TEXT = JS.read_text(encoding="utf-8")
CSS_TEXT = CSS.read_text(encoding="utf-8")


def test_builder_check_is_clean():
    r = subprocess.run([sys.executable, str(BUILDER), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "up to date" in r.stdout


def test_builder_is_deterministic():
    assert json.dumps(B.build(), sort_keys=True) == json.dumps(B.build(), sort_keys=True)


def test_schema_and_provenance_match_results():
    assert DATA_JSON["schema"] == "l3-portfolio/maf-sim/v1"
    assert DATA_JSON["seed"] == RESULTS["seed"]
    assert DATA_JSON["version"] == RESULTS["version"]
    prov = DATA_JSON["provenance"]
    content = hashlib.sha256(
        "\n".join(json.dumps(r, sort_keys=True) for r in RAW_ROWS).encode()
    ).hexdigest()
    assert prov["cases_content_sha256"] == content == RESULTS["raw_sha256"]
    assert prov["cases_file_sha256"] == hashlib.sha256(RAW.read_bytes()).hexdigest()


def test_case_join_is_two_directional():
    ids = [c["id"] for c in DATA_JSON["cases"]]
    assert len(ids) == len(set(ids)) == RESULTS["headline"]["verification_cases"] == 48
    assert set(ids) == {r["id"] for r in RAW_ROWS}


def test_every_case_matches_its_raw_row():
    raw = {r["id"]: r for r in RAW_ROWS}
    for c in DATA_JSON["cases"]:
        r = raw[c["id"]]
        assert c["category"] == r["category"]
        assert c["expected_mechanical"] == r["expected_mechanical"]
        assert c["prose_verdict"] == r["prose_verdict"] and c["prose_correct"] == r["prose_correct"]
        assert c["mechanical_verdict"] == r["mechanical_verdict"] and c["mechanical_correct"] == r["mechanical_correct"]


def test_mechanical_verifier_is_perfect_and_that_is_the_headline():
    assert all(c["mechanical_correct"] for c in DATA_JSON["cases"])
    assert DATA_JSON["headline"]["mechanical_verifier_accuracy"] == RESULTS["headline"]["mechanical_verifier_accuracy"] == 1.0
    assert all(c["mechanical_verdict"] == c["expected_mechanical"] for c in DATA_JSON["cases"])


def test_prose_expectation_rule_is_the_valid_bad_partition():
    for c in DATA_JSON["cases"]:
        want = "ACCEPT" if c["category"] in B.PROSE_ACCEPTS else "RETURN"
        assert c["expected_prose"] == want
        assert c["prose_correct"] == (c["prose_verdict"] == want)
    assert set(B.PROSE_ACCEPTS) == {"valid_inline_proof", "valid_relative_path"}


def test_falsification_law_holds():
    h = DATA_JSON["headline"]
    bad = [c for c in DATA_JSON["cases"] if c["category"] not in B.PROSE_ACCEPTS and c["category"] != "semantic_only_unknown"]
    valid = [c for c in DATA_JSON["cases"] if c["category"] in B.PROSE_ACCEPTS]
    assert len(bad) == 22 and len(valid) == 20
    assert sum(1 for c in bad if c["prose_correct"]) == 0          # prose catches no fabrication
    assert sum(1 for c in bad if c["mechanical_correct"]) == 22     # mechanical catches every one
    assert sum(1 for c in valid if not c["prose_correct"]) == 20    # prose rejects all honest work
    assert sum(1 for c in valid if not c["mechanical_correct"]) == 0
    assert h["prose_only_accuracy"] == 0.125 and h["mechanical_verifier_accuracy"] == 1.0


def test_scenario_ledger_matches_results_json():
    by_cat = RESULTS["verification_by_category"]
    assert len(DATA_JSON["scenarios"]) == len(by_cat) == 6
    for s in DATA_JSON["scenarios"]:
        got = by_cat[s["id"]]
        assert s["n"] == got["n"]
        assert s["prose_correct"] == got["prose_correct"] and s["prose_rate"] == got["prose_rate"]
        assert s["mechanical_correct"] == got["mechanical_correct"] and s["mechanical_rate"] == got["mechanical_rate"]
        assert s["mechanical_wilson_95"] == got["mechanical_wilson_95"]
        assert s["expected_prose"] == ("ACCEPT" if s["id"] in B.PROSE_ACCEPTS else "RETURN")
        assert s["false_rejections"] == s["n"] - s["prose_correct"]
    assert sum(s["n"] for s in DATA_JSON["scenarios"]) == 48


def test_semantic_only_band_abstains():
    sem = [c for c in DATA_JSON["cases"] if c["category"] == "semantic_only_unknown"]
    assert len(sem) == 6
    assert all(c["mechanical_verdict"] == "UNKNOWN" and c["criterion_type"] == "semantic_only" for c in sem)
    assert all(c["cited_path"] is None for c in sem)


def test_ledger_fault_suite_is_complete_and_passing():
    suite = DATA_JSON["ledger_fault_suite"]
    assert len(suite) == 5
    assert all(v["passed"] for v in suite.values())
    h = DATA_JSON["headline"]
    assert h["ledger_fault_controls_passed"] == h["ledger_fault_controls_total"] == 5
    assert suite["silent_mutation_tamper"]["tamper_detected"] is True
    assert suite["canonical"]["tamper_detected"] is False
    assert suite["duplicate_delivery"]["duplicates_dropped"] == 125
    assert suite["mid_flight_crash_truncated_line"]["truncated_lines_ignored"] == 1


def test_starvation_benchmark_numbers_are_the_measured_ones():
    s = DATA_JSON["starvation_benchmark"]
    assert (s["queue_initial_size"], s["daily_capacity"], s["simulated_days"]) == (181, 18, 20)
    leg, aged = s["legacy_alphabetical_sort"], s["anti_starvation_aging_score"]
    assert (leg["l4_completed_in_20d"], leg["l4_first_pick_day"], leg["l4_median_wait_days"]) == (5, 20, 20)
    assert (aged["l4_completed_in_20d"], aged["l4_first_pick_day"], aged["l4_median_wait_days"]) == (36, 1, 2)
    assert leg["l4_completion_rate"] < 0.5 < aged["l4_completion_rate"]


def test_rollover_drill_is_the_recorded_one():
    d = DATA_JSON["quota_rollover_drill"]
    assert [a["http_status"] for a in d["attempts"]] == [429, 429, 200]
    assert d["selected_provider"] == "tier-3-overflow" and d["failovers"] == 2 and d["passed"] is True


def test_js_reads_the_global_and_never_fetches():
    assert '"use strict"' in JS_TEXT
    assert re.match(r"^/\*.*?\*/\s*\(function \(\) \{", JS_TEXT, re.S), "not a comment-headed IIFE"
    assert JS_TEXT.rstrip().endswith("})();"), "the IIFE is not closed"
    assert "window.__MAF_SIM__" in JS_TEXT
    assert "fetch(" not in JS_TEXT and "XMLHttpRequest" not in JS_TEXT
    assert not re.search(r"https?://", JS_TEXT), "external URL in the behaviour file"
    for needle in ("prefers-reduced-motion",):
        assert needle in CSS_TEXT
    assert "matchMedia" in JS_TEXT and "(prefers-reduced-motion: reduce)" in JS_TEXT
    # the replay is bounded: one pass, then pause (Chrome motion guidance)
    assert "replay pass complete" in JS_TEXT and "state.steps >= filtered().length" in JS_TEXT


def test_css_is_scoped_and_responsive():
    assert ".mf-" in CSS_TEXT
    unscoped = [ln for ln in CSS_TEXT.splitlines()
                if ln and not ln.startswith(("/*", " ", "@", "}")) and ".mf-" not in ln and "#mf-" not in ln]
    assert not unscoped, unscoped
    for bp in ("@media (max-width: 900px)", "@media (max-width: 760px)", "@media (max-width: 700px)"):
        assert bp in CSS_TEXT
    assert "@media print" in CSS_TEXT
    assert "prefers-reduced-motion" in CSS_TEXT
    assert "minmax(0," in CSS_TEXT  # grid tracks may not force an intrinsic minimum


def test_page_wires_the_simulator_in_order():
    assert '<link rel="stylesheet" href="maf-gates.css">' in PAGE_TEXT
    assert PAGE_TEXT.index('href="style.css"') < PAGE_TEXT.index('href="maf-gates.css"')
    assert '<section id="mf-gates">' in PAGE_TEXT
    assert PAGE_TEXT.index('src="maf-sim-data.js"') < PAGE_TEXT.index('src="maf-gates.js"')
    for cid in ("mf-sim-root", "mf-chips", "mf-controls", "mf-status", "mf-graph", "mf-cases",
                "mf-inspect", "mf-ledger", "mf-ledger-detail", "mf-score", "mf-starve", "mf-drill"):
        assert 'id="%s"' % cid in PAGE_TEXT, cid


def test_js_only_touches_ids_the_page_defines():
    wanted = set(re.findall(r'getElementById\("([^"]+)"\)', JS_TEXT))
    wanted |= set(re.findall(r'\$\("#([A-Za-z0-9_-]+)"\)', JS_TEXT))
    defined = set(re.findall(r'id="([^"]+)"', PAGE_TEXT)) | set(re.findall(r'id="([^"]+)"', JS_TEXT))
    assert len(wanted) >= 12, sorted(wanted)
    assert wanted <= defined, sorted(wanted - defined)


def test_noscript_carries_the_endpoint_numbers():
    m = re.search(r"<noscript>(.*?)</noscript>", PAGE_TEXT, re.S)
    assert m
    ns = m.group(1)
    for needle in ("6/48", "48/48", "12.5%", "100%", "0/20", "20/20", "5/5", "36", "tier-3-overflow"):
        assert needle in ns, needle


def test_provenance_note_names_the_harness_and_the_hash():
    assert "runs/multi-agent-falsification/raw/verification_cases.jsonl" in PAGE_TEXT
    assert RESULTS["raw_sha256"][:16] in PAGE_TEXT
    assert "build_maf_sim_data.py" in PAGE_TEXT
