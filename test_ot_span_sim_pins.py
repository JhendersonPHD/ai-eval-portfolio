#!/usr/bin/env python3
"""Wave 69 pins for the CS 32 interactive span-waterfall anomaly explorer.

Every expectation is re-derived from the committed artifacts under
runs/otel-genai-trace-eval/ (capture, results.json, the imported profiler) or
from the emitted site files and the published Markdown case study. Nothing
here restates a number the builder has not already been forced to justify.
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
RUN = REPO / "runs" / "otel-genai-trace-eval"
BUILDER = REPO / "scripts" / "build_ot_span_sim_data.py"
DATA = REPO / "site" / "ot-span-sim-data.js"
CSS = REPO / "site" / "ot-span.css"
JS = REPO / "site" / "ot-span.js"
PAGE = REPO / "site" / "otel-genai-trace-silent-zombie.html"
MD = REPO / "case-studies" / "case-study-32-otel-genai-trace-silent-zombie.md"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None, path
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B = _load(BUILDER, "ot_span_builder")
RESULTS = json.loads((RUN / "results.json").read_text(encoding="utf-8"))
_DATA_TEXT = DATA.read_text(encoding="utf-8")
_START = _DATA_TEXT.index("window.__OT_SPAN_SIM__ = Object.freeze(") + len(
    "window.__OT_SPAN_SIM__ = Object.freeze(")
D = json.loads(_DATA_TEXT[_START:_DATA_TEXT.rindex(");")])
PAGE_TEXT = PAGE.read_text(encoding="utf-8")
PAGE_HEAD, PAGE_BODY = PAGE_TEXT.split("</head>", 1)
JS_TEXT = JS.read_text(encoding="utf-8")
CSS_TEXT = CSS.read_text(encoding="utf-8")
MD_TEXT = MD.read_text(encoding="utf-8")


# --------------------------------------------------------------------------
# 1. the emitted dataset is a deterministic function of the committed artifacts
# --------------------------------------------------------------------------

def test_emitted_data_equals_a_fresh_build():
    fresh = B.build()
    assert json.dumps(fresh, sort_keys=True) == json.dumps(D, sort_keys=True)


def test_builder_check_passes_on_disk():
    proc = subprocess.run([sys.executable, str(BUILDER), "--check"], cwd=REPO,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "up to date" in proc.stdout


def test_provenance_pins_the_committed_artifacts():
    prov = D["provenance"]
    assert prov["results_sha256"] == hashlib.sha256(
        (RUN / "results.json").read_bytes()).hexdigest()
    assert prov["capture_sha256"] == RESULTS["capture"]["sha256"]
    assert prov["config_sha256"] == RESULTS["reproducibility"]["config_sha256"]
    assert prov["git_commits"] == RESULTS["capture"]["git_commits"] == 571
    assert prov["capture_rows"] == RESULTS["capture"]["consumed_rows"] == 364
    assert prov["orchestrator"] == "runs/otel-genai-trace-eval/otel_span_profiler.py"


# --------------------------------------------------------------------------
# 2. corpus, audit and detector laws
# --------------------------------------------------------------------------

def test_corpus_counts_are_internally_consistent():
    w, h = D["waterfall"], D["headline"]
    assert h["roots"] == 303 and len(w["roots"]) == h["roots"]
    assert h["children"] == 317 and len(w["children"]) == h["children"]
    assert h["portfolio_builds"] == 8 and len(w["portfolio"]) == 8
    assert h["malformed"] == 47
    assert h["correlation_rate"] == 1.0
    assert h["queues_with_roots"] == 11 and len(w["queues"]) == 11
    assert sum(q["roots"] for q in w["queues"]) == h["roots"]
    assert w["in_progress"]["queue"] in {q["queue"] for q in w["queues"]}
    assert all(q["roots"] >= 1 for q in w["queues"])
    assert all(1 <= r["n_children"] <= 3 for r in w["roots"])


def test_audit_reports_every_cell_rather_than_cleaning_them():
    a = D["detector"]["audit"]
    assert a["a1_unresolved_children"] == 0
    assert a["a3_containment_violations"] == 0
    assert a["a2_malformed_orphans"] == 47
    assert a["a4_overlap_violations"] == 6
    assert a["a5_git_correlated_roots"] == 0
    assert a["n_roots"] == 303 and a["n_children"] == 317


def test_detector_verdict_and_recall():
    det = D["detector"]
    assert det["verdict"] == "healthy"
    assert det["precision"] == 0.4
    assert det["injected_suite"] == {"caught": 8, "n": 8, "recall": 1.0}
    assert det["loop_stall_k"] == 3
    assert det["zombie_age_threshold_s"] == 7200
    assert det["real_positive_rules"] == 2
    assert det["rules"] == ["R-ZOMBIE", "R-LOOP", "R-RETRY", "R-ORPHAN", "R-TIME"]


def test_zombie_law_flips_at_the_published_threshold():
    z = D["zombie_law"]
    assert z["rule"] == "R-ZOMBIE"
    assert z["threshold_s"] == 7200.0
    assert z["flip_at_s"] == z["threshold_s"]
    assert z["slider_max_s"] == 3 * z["threshold_s"] == 21600.0
    assert z["age_at_capture_s"] == 0.0
    assert z["healthy_at_capture"] is True
    assert z["verdict_healthy"] == "healthy"
    assert z["verdict_zombie"] == "silent zombie"
    assert "end is None" in z["predicate"]
    assert D["headline"]["zombie_at_capture"] is False


def test_fault_law_reproduces_the_harness_verdicts():
    fl = D["fault_law"]
    assert len(D["faults"]) == 7
    assert fl["derived_injected_n"] == 2 and fl["derived_injected_caught"] == 2
    assert fl["harness_injected_n"] == 8 and fl["harness_injected_caught"] == 8
    assert fl["harness_recall"] == 1.0
    assert fl["derived_real_n"] == 5 and fl["derived_real_hit"] >= 1
    sources = [f["source"] for f in D["faults"]]
    assert sources.count("injected") == 2 and sources.count("real") == 5
    for f in D["faults"]:
        assert f["rule"] in {"R-ZOMBIE", "R-LOOP", "R-RETRY", "R-ORPHAN", "R-TIME"}
        assert f["span"] and f["detail"] and f["label"]
        assert isinstance(f["hit"], bool)


# --------------------------------------------------------------------------
# 3. the derived token law (the capture carries no usage attributes)
# --------------------------------------------------------------------------

def test_token_law_is_derived_and_self_reconstructing():
    tok = D["diagnostics"]["tokens"]
    slos = D["diagnostics"]["slos"]
    anch = D["diagnostics"]["anchors_used"]
    assert tok["tpot_threshold_s"] == slos["SLO-TPOT-p95"]["threshold_s"] == 25
    assert tok["s_per_token_at_threshold"] == 10.0
    assert (tok["tokens_per_wave_envelope"] * tok["s_per_token_at_threshold"]
            == anch["median_wave_duration_s"] == 1200.0)
    assert tok["total_stream_tokens"] == (
        tok["tokens_per_wave_envelope"] * D["diagnostics"]["n_queries"])
    assert tok["total_stream_tokens"] == 6_000_000
    assert tok["implied_tokens_at_p50_tpot"] == 111
    assert tok["tpot_attained"] is True
    assert "derived" in tok["note"]


def test_latency_component_split_and_queue_wait_dominance():
    c = D["diagnostics"]["components"]
    qws = D["diagnostics"]["queue_wait_share"]
    assert c["generation_ttft_s"]["p95"] <= c["queue_wait_s"]["p95"]
    assert c["queue_wait_s"]["p95"] <= c["end_to_end_ttft_s"]["p95"]
    assert qws["queue_wait_share_of_e2e_p95"] == round(
        c["queue_wait_s"]["p95"] / c["end_to_end_ttft_s"]["p95"], 3) == 0.996
    assert qws["queue_wait_share_of_e2e_p95"] >= 0.99
    assert c["tpot_s"]["p95"] <= D["diagnostics"]["slos"]["SLO-TPOT-p95"]["threshold_s"]
    assert D["diagnostics"]["stall_rate"] <= D["diagnostics"]["slos"]["SLO-stall-rate"]["threshold"]
    assert D["diagnostics"]["slo_attainment"] == "3/3"
    assert D["diagnostics"]["n_queries"] == 50000


# --------------------------------------------------------------------------
# 4. the waterfall axis covers the open span, and the zooms cover the corpus
# --------------------------------------------------------------------------

def test_axis_covers_the_open_in_progress_span():
    w = D["waterfall"]
    ip = w["in_progress"]
    assert ip["open"] is True
    assert ip["dur_s"] is None
    assert ip["age_at_capture_s"] == 0.0
    assert ip["name"] == "wave.162.run"
    assert w["t0_rel_s"] <= ip["start_rel_s"] <= w["t1_rel_s"]
    assert w["span_days"] == round((w["t1_rel_s"] - w["t0_rel_s"]) / 86400.0, 3)
    # wave 162 is dispatched but not yet consumed, so the ledger's newest slot is 161
    assert w["max_consumed_wave_slot"] == ip["wave"] - 1 == 161


def test_zoom_windows_cover_the_corpus_and_stop_at_the_open_span():
    w = D["waterfall"]
    zooms = {z["id"]: z["window_s"] for z in w["zooms"]}
    assert set(zooms) == {"24h", "7d", "full"}
    assert zooms["24h"] == 86400.0 and zooms["7d"] == 604800.0
    assert zooms["full"] == w["t1_rel_s"] - w["t0_rel_s"] == 559116.0
    # the corpus is 6.471 d, so the 7-day window already covers all of it
    assert zooms["24h"] < zooms["full"] <= zooms["7d"]


# --------------------------------------------------------------------------
# 5. live artifact vs the published Markdown case study
# --------------------------------------------------------------------------

def test_reconciliation_table_is_pinned_to_the_markdown():
    rec = D["reconciliation"]
    assert len(rec["rows"]) == 24
    assert rec["precision_published"] == "0.6"
    assert rec["precision_live"] == 0.4
    assert rec["git_commits"] == RESULTS["capture"]["git_commits"]
    assert rec["consumed_rows"] == RESULTS["capture"]["consumed_rows"]
    assert rec["capture_sha"] == RESULTS["capture"]["sha256"][:8] + "…"
    for row in rec["rows"]:
        assert row["published"] in MD_TEXT, row
        assert str(row["live"]) != ""


# --------------------------------------------------------------------------
# 6. zero-CDN, zero-fetch and the .ot- namespace
# --------------------------------------------------------------------------

def test_javascript_never_reaches_the_network():
    assert "fetch(" not in JS_TEXT
    assert "XMLHttpRequest" not in JS_TEXT
    assert "import(" not in JS_TEXT
    assert not re.search(r"https?://[^\"']*\.(?:js|css|woff2?|png|jpe?g|svg|webp)", JS_TEXT)
    assert "window.__OT_SPAN_SIM__" in JS_TEXT
    assert "__OT_SPAN_UI__" in JS_TEXT
    assert "aria-current" in JS_TEXT


def test_css_stays_inside_the_ot_namespace():
    assert "@import" not in CSS_TEXT
    assert not re.search(r"url\(\s*['\"]?https?:", CSS_TEXT)
    bare = re.sub(r"/\*.*?\*/", "", CSS_TEXT, flags=re.S)
    buf = ""
    bad = []
    for ch in bare:
        if ch == "{":
            sel = " ".join(buf.split())
            buf = ""
            if sel and not sel.startswith("@") and ".ot-" not in sel:
                bad.append(sel)
        elif ch == "}":
            buf = ""
        else:
            buf += ch
    assert not bad, bad


# --------------------------------------------------------------------------
# 7. the page is wired to the explorer and carries the live numbers
# --------------------------------------------------------------------------

def test_page_loads_the_explorer_in_the_right_order():
    assert '<link rel="stylesheet" href="style.css">' in PAGE_HEAD
    assert '<link rel="stylesheet" href="ot-span.css">' in PAGE_HEAD
    assert PAGE_HEAD.index("ot-span.css") > PAGE_HEAD.index("style.css")
    scripts = re.findall(r'<script src="([^"]+)"', PAGE_HEAD + PAGE_BODY)
    assert scripts[:3] == ["ot-span-sim-data.js", "ot-span.js", "app.js"], scripts
    assert set(scripts[3:]) <= {"chapter-ticks.js", "video-chapters.js"}, scripts
    assert '<section id="ot-sim"' in PAGE_BODY
    assert 'aria-label=' in PAGE_BODY.split('<section id="ot-sim"', 1)[1].split(">", 1)[0]
    assert "<noscript>" in PAGE_BODY


def test_page_body_carries_live_numbers_and_not_first_capture_pins():
    for live in ("303 roots / 317 children", "185.786", "12.995", "0.03022",
                 "99.6%", "0.4 reported", "0 of 303", "1,200 s", "08:13:36Z",
                 "8ec594af", "07f7e7ab", "955ccd83", "10.0 s", "6,000,000"):
        assert live in PAGE_BODY, live
    for stale in ("0.03068", "6.897", "99.5%", "18,359.5", "w1162-1", "600.0 s",
                  "00:24:04Z", "46.0 s", "11/357", "of 295", "282.3 s"):
        assert stale not in PAGE_BODY, stale
    # the first-capture pins are labelled as such, never presented as live
    for first_capture in ("7e12cc1b", "0ee5333d", "a216b68b", "296 wave roots"):
        assert first_capture in PAGE_TEXT
    assert "first-capture" in PAGE_BODY

