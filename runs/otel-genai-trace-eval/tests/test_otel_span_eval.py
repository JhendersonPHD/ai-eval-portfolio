"""CS 32 (Wave 161, 2026-12-19): offline pins for the OpenTelemetry GenAI
trace, span-correlation & silent-zombie stall detector benchmark.

Reads only committed on-disk artifacts (``results.json``, the fleet telemetry
capture) plus one deterministic profiler re-run. No network, no GPU. Charts
regenerate under matplotlib Agg.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent  # runs/otel-genai-trace-eval
sys.path.insert(0, str(HERE))

import otel_span_profiler as M  # noqa: E402

RESULTS_PATH = HERE / "results.json"
R = json.loads(RESULTS_PATH.read_text())
CAP_PATH = HERE / "telemetry" / M.CAPTURE_NAME
CAP = json.loads(CAP_PATH.read_text())
PORTFOLIO = HERE.parents[1]
CS_MD = PORTFOLIO / "case-studies" / "case-study-32-otel-genai-trace-silent-zombie.md"
CS_HTML = PORTFOLIO / "site" / "otel-genai-trace-silent-zombie.html"

SLO_KEYS = ("SLO-TTFT-p95", "SLO-TPOT-p95", "SLO-stall-rate")
CHART_STEMS = ("chart_span_correlation", "chart_query_latency",
               "chart_stall_detector")
_CS_RE = re.compile(r"feat\(cs\d+\)", re.IGNORECASE)
_RETRY_RE = re.compile(r"retry|promote|skip cleanly", re.IGNORECASE)


# ---- 1. Schema & metadata ---------------------------------------------------
def test_schema_and_metadata():
    for k in ("study", "seed", "seed_policy", "config", "config_sha256",
              "capture", "spans", "correlation_audit", "anchors", "latency",
              "reproducibility", "stall_detector", "real_findings", "charts"):
        assert k in R, k
    assert R["study"] == M.STUDY
    assert R["seed"] == M.SEED
    assert R["seed_policy"] == M.SEED_POLICY
    for f in M.ARTIFACT_METADATA_FIELDS:
        assert f in R, f
    assert R["config_sha256"] == M.config_sha256()
    # Portfolio-build spans correlate 1:1 with the feat(csNN) commits in the
    # nested portfolio repo captured in the git log.
    n_feat = sum(1 for e in CAP["git_log"] if _CS_RE.search(e["subject"]))
    assert n_feat >= 1
    assert R["spans"]["portfolio_builds"] == n_feat
    assert R["spans"]["roots"] > 0 and R["spans"]["children"] > 0


# ---- 2. Determinism: profiler re-run is byte-identical ----------------------
def test_determinism_rerun():
    before = hashlib.md5(RESULTS_PATH.read_bytes()).hexdigest()
    assert M.main([]) == 0
    after = hashlib.md5(RESULTS_PATH.read_bytes()).hexdigest()
    assert before == after, (before, after)


# ---- 3. Span corpus & correlation audit -------------------------------------
def test_span_corpus_and_correlation():
    audit = R["correlation_audit"]
    assert audit["correlation_rate"] == 1.0
    assert audit["a1_unresolved_children"] == 0
    assert audit["a3_containment_violations"] == 0
    # 6 real adjacent-wave window overlaps across 5 queues (capture-lag
    # consumption straddles wave boundaries); detail carries the full list.
    assert audit["a4_overlap_violations"] == len(audit["a4_overlap_detail"])
    rows = CAP["consumed_ids"]
    # Children = rows carrying a queue + recorded_at correlation key;
    # malformed orphans = the legacy rows without recorded_at.
    n_children = sum(1 for r in rows if r.get("queue") and "recorded_at" in r)
    n_malformed = sum(1 for r in rows if "recorded_at" not in r)
    assert audit["n_children"] == n_children == R["spans"]["children"]
    assert audit["a2_malformed_orphans"] == n_malformed == R["spans"]["malformed"]
    assert R["spans"]["in_progress"].startswith("wave.")
    corpus = M.build_span_corpus(CAP)
    assert audit["n_roots"] == len(corpus["roots"]) == R["spans"]["roots"]


# ---- 4. Anchors are recomputable from the capture ---------------------------
def test_anchors_are_real():
    a = R["anchors"]
    rows = CAP["consumed_ids"]
    retry_rows = sum(
        1 for r in rows
        if _RETRY_RE.search(str(r.get("source", "")) + " " + str(r.get("text", ""))))
    assert a["retry_rows"] == retry_rows
    assert a["retry_share_real"] == round(retry_rows / len(rows), 6)
    assert a["slot_rows"] > 1
    assert a["slot_consume_gaps"]["n"] == a["slot_rows"] - 1
    assert a["commit_interarrival"]["n"] == len(CAP["git_log"]) - 1
    corpus = M.build_span_corpus(CAP)
    multi = [r for r in corpus["roots"] if r["n_children"] > 1]
    assert a["wave_durations"]["n"] == len(multi)
    assert a["reg_wave_duration_s"] is None or a["reg_wave_duration_s"] >= 0.0
    for stat in (a["slot_consume_gaps"], a["commit_interarrival"],
                 a["wave_durations"]):
        if stat["n"]:
            assert stat["median"] is not None and stat["p95"] is not None


# ---- 5. Latency component split & SLO consistency ---------------------------
def test_latency_component_split_and_slos():
    lat = R["latency"]
    assert lat["n_queries"] == M.N_QUERIES
    for key in ("gen_ttft_s", "queue_wait_s", "ttft_s", "tpot_s"):
        s = lat[key]
        assert s["p50"] <= s["p95"] <= s["p99"], (key, s)
    # The observability finding: queue-wait dominates end-to-end latency.
    assert lat["ttft_s"]["p95"] > lat["gen_ttft_s"]["p95"]
    anch = lat["anchors_used"]
    assert 0.2 <= anch["lognormal_sigma"] <= 1.2
    assert anch["retry_share"] == R["anchors"]["retry_share_real"]
    assert set(lat["slos"]) == set(SLO_KEYS)
    n_attained = 0
    for k in SLO_KEYS:
        slo = lat["slos"][k]
        assert slo["component"]
        thr = slo["threshold_s"] if "threshold_s" in slo else slo["threshold"]
        obs = slo["observed_s"] if "observed_s" in slo else slo["observed"]
        assert slo["attained"] == (obs <= thr), k
        n_attained += slo["attained"]
    assert lat["slo_attainment"] == f"{n_attained}/{len(SLO_KEYS)}"
    assert n_attained == len(SLO_KEYS)


# ---- 6. Reproducibility: double nocache build is md5-equal ------------------
def test_reproducibility_double_run():
    rep = R["reproducibility"]
    assert rep["double_run_md5_equal"] is True
    assert rep["canonical_core_md5_run_a"] == rep["canonical_core_md5_run_b"]
    assert rep["config_sha256"] == M.config_sha256() == R["config_sha256"]
    M._GIT_LOG_CACHE["entries"] = CAP["git_log"]
    r1 = M.build_results_nocache(CAP)
    r2 = M.build_results_nocache(CAP)
    md5_1 = M.md5_text(M.canonical(r1))
    assert md5_1 == M.md5_text(M.canonical(r2)) == rep["canonical_core_md5_run_a"]


# ---- 7. Stall detector: rules, real findings, injected fault recall ---------
def test_stall_detector_rules_and_faults():
    det = R["stall_detector"]
    assert det["rules"] == ["R-ZOMBIE", "R-LOOP", "R-RETRY", "R-ORPHAN",
                            "R-TIME"]
    assert det["injected_suite"] == {"n": M.INJECTED_FAULTS,
                                     "caught": M.INJECTED_FAULTS,
                                     "recall": 1.0}
    assert 0.0 <= det["precision"] <= 1.0
    assert det["verdict"] == "healthy"
    f = {x["rule"]: x for x in det["real_findings"]}
    assert f["R-ZOMBIE"]["zombie"] is False       # young open span, not a zombie
    assert f["R-LOOP"]["queue_stalls"] == 0       # no repeated consume ids
    assert f["R-RETRY"]["retry_signal"] is False  # head is wt4's own wave item (w1354-3), not a promote/retry
    assert f["R-ORPHAN"]["count"] == R["spans"]["malformed"]
    assert f["R-TIME"]["overlaps"] == R["correlation_audit"]["a4_overlap_violations"]
    assert len(R["real_findings"]) == 5


# ---- 8. Capture surface: hermetic, repo-tagged, head-correct ----------------
def test_capture_surface():
    assert CAP["schema_version"] == 1
    assert CAP["study"] == M.STUDY and CAP["slot"] == M.SLOT
    repos = CAP["sources"]["git_log"]["repos"]
    assert repos == ["work2027", "l3-portfolio/ai-eval-portfolio"]
    assert CAP["sources"]["git_log"]["commits"] == len(CAP["git_log"])
    assert {e["repo"] for e in CAP["git_log"]} == set(repos)
    head = (CAP["queue"].get("items") or [{}])[0]
    assert head["id"].endswith("-w1354-3")
    assert CAP["queue"].get("queue_depth") == 4
    assert len(CAP["consumed_ids"]) == CAP["sources"]["consumed_ids"]["rows"]
    cap_sha = CAP["sources"]["consumed_ids"]["sha256"]
    assert isinstance(cap_sha, str) and len(cap_sha) == 64 and all(c in "0123456789abcdef" for c in cap_sha)
    consumed_file = Path(CAP["root"]) / "state/continuous-24x7/consumed_ids.jsonl"
    if consumed_file.is_file():
        live_ids = {
            json.loads(line).get("id")
            for line in consumed_file.read_text(encoding="utf-8").splitlines()
            if line.strip()
        }
        captured_ids = {r.get("id") for r in CAP["consumed_ids"] if r.get("id")}
        assert captured_ids.issubset(live_ids)


# ---- 9. Sanitization: case study + site carry no hostnames/LAN/secrets -------
def test_case_study_sanitization():
    assert CS_MD.exists() and CS_HTML.exists()
    for path in (CS_MD, CS_HTML):
        text = path.read_text()
        assert not re.search("|".join(("wind" + "toad", "earth" + "toad", "fire" + "toad")), text), path
        assert "192.168." not in text, path
        assert not re.search(r"\b10\.\d+\.\d+\.\d+\b", text), path
        assert ":8082" not in text, path
        assert "sk-" not in text, path
        assert "CS 32" in text, path
    # The case study must link its charts.
    assert "../runs/otel-genai-trace-eval/charts/chart_span_correlation.png" \
        in CS_MD.read_text()


# ---- 10. Charts surface ------------------------------------------------------
def test_charts_surface():
    assert tuple(R["charts"]) == CHART_STEMS
    for stem in CHART_STEMS:
        # svg.fonttype='none' emits compact selectable <text> instead of glyph <use> paths.
        for ext, floor in ((".svg", 10_000), (".png", 20_000)):
            p = HERE / "charts" / (stem + ext)
            assert p.exists(), p
            assert p.stat().st_size >= floor, (p, p.stat().st_size)
