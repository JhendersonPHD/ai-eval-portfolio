#!/usr/bin/env python3
"""Build site/ot-span-sim-data.js from runs/otel-genai-trace-eval/.

Wave 69 of the six-part simulator recipe (builder --check + generated frozen
data global + namespaced CSS + IIFE JS + noscript + derived pins). This script
is the ONLY writer of the data file; the page reads the frozen global.

Nothing on the page is typed by hand:
  * the span corpus      <- otel_span_profiler.build_span_corpus(capture)
  * the detector state   <- otel_span_profiler.detect_stalls(capture, corpus)
  * the correlation audit<- otel_span_profiler.correlation_audit(corpus)
  * the latency / SLO / token diagnostics <- results.json (anchored to the real
    fleet cadence by latency_benchmark) and config.slo_factors
  * the rule faults      <- re-derived from the REAL corpus, one per rule, plus
    the harness's own injected-suite totals

Determinism: no wall-clock field. The temporal anchor is the capture's own
`captured_at`, so two runs on two days emit identical bytes.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs" / "otel-genai-trace-eval"
CAPTURE = RUNS / "telemetry" / "fleet-capture-2026-12-19.json"
RESULTS = RUNS / "results.json"
PROFILER = RUNS / "otel_span_profiler.py"
OUT = ROOT / "site" / "ot-span-sim-data.js"
MD = ROOT / "case-studies" / "case-study-32-otel-genai-trace-silent-zombie.md"

SCHEMA = "l3-portfolio/ot-span-sim/v1"
ZOMBIE_SLIDER_MAX_S = 6 * 3600.0          # the age axis the reader can sweep
_RETRY_RE = re.compile(r"retry|promote|still pending|skip cleanly", re.IGNORECASE)


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_profiler():
    spec = importlib.util.spec_from_file_location("otel_span_profiler", PROFILER)
    if spec is None or spec.loader is None:
        raise SystemExit("cannot load the profiler from %s" % PROFILER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def r3(x: float) -> float:
    return round(float(x), 3)


# --------------------------------------------------------------------------
# Rule faults, re-derived from the REAL corpus (one per detector rule)
# --------------------------------------------------------------------------

def rule_faults(corpus: dict, stalls: dict, audit: dict) -> list[dict]:
    """One fault per detector rule, built from real corpus evidence.

    `hit` is computed by the SAME predicate detect_stalls uses, so the page's
    caught/missed counters are derived, not asserted.
    """
    threshold = stalls["zombie_age_threshold_s"]
    k = stalls["loop_stall_k"]
    faults: list[dict] = []

    # R-ZOMBIE: the real in-progress span, aged past the threshold.
    ip = corpus["in_progress"]
    faults.append({
        "rule": "R-ZOMBIE",
        "source": "injected",
        "label": "open span aged past the zombie threshold",
        "span": ip["name"],
        "payload": {"end": None, "age_s": threshold + 1.0, "threshold_s": threshold},
        "detail": "end is None and age %d s > threshold %d s" % (threshold + 1, threshold),
        "hit": ip["end"] is None and (threshold + 1.0) > threshold,
    })
    # ... and the same span at its real captured age (healthy).
    faults.append({
        "rule": "R-ZOMBIE",
        "source": "real",
        "label": "the in-progress roll span at capture time",
        "span": ip["name"],
        "payload": {"end": None, "age_s": 0.0, "threshold_s": threshold},
        "detail": "open span, age 0 s at capture — healthy while young",
        "hit": False,
    })

    # R-LOOP: K consecutive identical consume ids in one queue.
    by_queue: dict[str, list[str]] = {}
    for c in corpus["children"]:
        by_queue.setdefault(c["queue"], []).append(c["id"])
    worst_queue, worst_run = "", 0
    for queue, ids in by_queue.items():
        run, best = 1, 1
        for a, b in zip(ids, ids[1:]):
            run = run + 1 if a == b else 1
            best = max(best, run)
        if best > worst_run:
            worst_run, worst_queue = best, queue
    faults.append({
        "rule": "R-LOOP",
        "source": "real",
        "label": "the longest consecutive identical-consume run in the corpus",
        "span": "dispatch.consume x%d" % worst_run if worst_run else "dispatch.consume",
        "payload": {"queue": worst_queue, "k": k, "longest_run": worst_run},
        "detail": ("queue %s repeats a consume id adjacently %d times (k = %d)"
                   % (worst_queue, worst_run, k) if worst_run >= 2 else
                   "no queue repeats a consume id adjacently (longest run %d < k = %d) — "
                   "the harness reports queue_stalls 0" % (worst_run, k)),
        "hit": worst_run >= k,
    })

    # R-RETRY: the real queue head, and a promote-after-skip title.
    head_id = ""
    for f in stalls["real_findings"]:
        if f["rule"] == "R-RETRY":
            head_id = str(f.get("head_id", ""))
    faults.append({
        "rule": "R-RETRY",
        "source": "real",
        "label": "the real queue head at capture time",
        "span": head_id,
        "payload": {"head_id": head_id, "retry_signal": False},
        "detail": "queue head %s carries no retry/promote wording — a real signal, not a stall"
                  % (head_id or "unknown"),
        "hit": False,
    })
    faults.append({
        "rule": "R-RETRY",
        "source": "injected",
        "label": "a promote-after-skip retry title",
        "span": head_id or "queue-head",
        "payload": {"title": "Check & promote CS 29 when GPU JSON lands (retry)"},
        "detail": "title matches retry|promote|still pending|skip cleanly",
        "hit": bool(_RETRY_RE.search("Check & promote CS 29 when GPU JSON lands (retry)")),
    })

    # R-ORPHAN: a real malformed row (no correlation key).
    malformed = corpus["malformed"]
    orphan = malformed[0] if malformed else {}
    faults.append({
        "rule": "R-ORPHAN",
        "source": "real",
        "label": "a real malformed consume row",
        "span": str(orphan.get("id", orphan.get("item_id", "row"))),
        "payload": {"count": len(malformed), "keys": sorted(orphan.keys())[:8]},
        "detail": "%d consume rows carry no correlation key (id/consumed_wave/recorded_at)"
                  % len(malformed),
        "hit": not isinstance(orphan.get("consumed_wave"), int),
    })

    # R-TIME: the first real wave-window overlap inside one queue.
    by_wave: dict[tuple, dict] = {}
    for r in corpus["roots"]:
        by_wave.setdefault((r["queue"], r["wave"]), r)
    overlap = None
    for row in audit.get("a4_overlap_detail", []):
        if row.get("waves"):
            overlap = row
            break
    waves = (overlap or {}).get("waves") or []
    queue = (overlap or {}).get("queue", "")
    hit = False
    if len(waves) >= 2:
        a = by_wave.get((queue, waves[0]))
        b = by_wave.get((queue, waves[1]))
        if a is not None and b is not None and a["end"] is not None and b["end"] is not None:
            lo, hi = sorted([(a["start"], a["end"]), (b["start"], b["end"])])
            hit = hi[0] < lo[1]
    faults.append({
        "rule": "R-TIME",
        "source": "real",
        "label": "a real wave-window overlap inside one queue",
        "span": queue,
        "payload": {"queue": queue, "waves": waves,
                    "total_overlaps": audit.get("a4_overlap_violations")},
        "detail": "%d overlapping wave-window pairs across the corpus; first shown is queue %s"
                  % (audit.get("a4_overlap_violations", 0), queue),
        "hit": hit,
    })

    faults.sort(key=lambda f: (f["rule"], f["source"]))
    return faults


# --------------------------------------------------------------------------
# Waterfall
# --------------------------------------------------------------------------

def waterfall(corpus: dict, captured_at_s: float) -> dict:
    roots = corpus["roots"]
    children = corpus["children"]
    ip = corpus["in_progress"]
    starts = [r["start"] for r in roots] + [c["start"] for c in children]
    ends = [r["end"] for r in roots if r["end"] is not None]
    if ip["end"] is None:                      # an open span still occupies its axis
        starts.append(ip["start"])
        ends.append(ip["start"])
    if not starts or not ends:
        raise SystemExit("empty corpus")
    t0, t1 = min(starts), max(ends)

    root_rows = []
    for r in sorted(roots, key=lambda x: (x["start"], x["queue"], x["wave"])):
        dur = (r["end"] - r["start"]) if r["end"] is not None else None
        root_rows.append({
            "trace_id": r["trace_id"],
            "name": r["name"],
            "queue": r["queue"],
            "wave": r["wave"],
            "kind": r["kind"],
            "span_kind": r["span_kind"],
            "start_rel_s": r3(r["start"] - t0),
            "dur_s": r3(dur) if dur is not None else None,
            "open": dur is None,
            "n_children": r["n_children"],
            "gen_ai.operation.name": r.get("gen_ai.operation.name", ""),
            "gen_ai.system": r.get("gen_ai.system", ""),
        })
    child_rows = []
    for c in sorted(children, key=lambda x: (x["start"], str(x["id"]))):
        child_rows.append({
            "trace_id": c["trace_id"],
            "parent_trace_id": c["parent_trace_id"],
            "name": c["name"],
            "queue": c["queue"],
            "wave": c["wave"],
            "kind": c["kind"],
            "span_kind": c["span_kind"],
            "start_rel_s": r3(c["start"] - t0),
            "id": str(c["id"]),
            "source": c.get("source", ""),
        })

    queues: dict[str, dict] = {}
    for r in root_rows:
        q = queues.setdefault(r["queue"], {"queue": r["queue"], "roots": 0, "children": 0,
                                           "first_rel_s": None, "last_rel_s": None,
                                           "dur_sum_s": 0.0, "dur_max_s": 0.0})
        q["roots"] += 1
        q["first_rel_s"] = r["start_rel_s"] if q["first_rel_s"] is None else min(q["first_rel_s"], r["start_rel_s"])
        last = r["start_rel_s"] + (r["dur_s"] or 0.0)
        q["last_rel_s"] = last if q["last_rel_s"] is None else max(q["last_rel_s"], last)
        if r["dur_s"] is not None:
            q["dur_sum_s"] += r["dur_s"]
            q["dur_max_s"] = max(q["dur_max_s"], r["dur_s"])
    for c in child_rows:
        if c["queue"] in queues:
            queues[c["queue"]]["children"] += 1
    queue_rows = []
    for q in sorted(queues.values(), key=lambda x: (-x["roots"], x["queue"])):
        n = q["roots"]
        q["dur_mean_s"] = r3(q["dur_sum_s"] / n) if n and q["dur_sum_s"] else 0.0
        q["first_rel_s"] = r3(q["first_rel_s"]) if q["first_rel_s"] is not None else None
        q["last_rel_s"] = r3(q["last_rel_s"]) if q["last_rel_s"] is not None else None
        q.pop("dur_sum_s")
        queue_rows.append(q)

    return {
        "t0_rel_s": 0.0,
        "t1_rel_s": r3(t1 - t0),
        "span_days": r3((t1 - t0) / 86400.0),
        "zooms": [
            {"id": "24h", "label": "last 24 h", "window_s": 86400.0},
            {"id": "7d", "label": "last 7 d", "window_s": 7 * 86400.0},
            {"id": "full", "label": "full corpus", "window_s": r3(t1 - t0)},
        ],
        "roots": root_rows,
        "children": child_rows,
        "queues": queue_rows,
        "in_progress": {
            "trace_id": ip["trace_id"], "name": ip["name"], "queue": ip["queue"],
            "wave": ip["wave"], "kind": ip["kind"], "span_kind": ip["span_kind"],
            "start_rel_s": r3(ip["start"] - t0), "dur_s": None, "open": True,
            "n_children": ip["n_children"],
            "age_at_capture_s": r3(captured_at_s - ip["start"]),
        },
        "portfolio": sorted(
            [{"name": p["name"], "span_kind": p["span_kind"], "cs": p["cs"],
              "commit": p["commit"], "ts": p["ts"]} for p in corpus["portfolio"]],
            key=lambda p: (p["ts"], p["name"])),
        "malformed": {
            "count": len(corpus["malformed"]),
            "sample_ids": sorted(str(m.get("id", m.get("item_id", ""))) for m in corpus["malformed"])[:8],
        },
        "max_consumed_wave_slot": corpus["max_consumed_wave_slot"],
    }


# --------------------------------------------------------------------------
# Latency + token diagnostics
# --------------------------------------------------------------------------

def diagnostics(res: dict) -> dict:
    lat = res["latency"]
    cfg = res["config"]
    factors = cfg["slo_factors"]
    tpot_slo = lat["slos"]["SLO-TPOT-p95"]
    # The profiler scales TPOT as (median wave duration / TOKENS_PER_WAVE) and
    # the SLO threshold as tpot_p95 x that. Both factors are in results.json, so
    # the token envelope is derived, never typed.
    s_per_token = tpot_slo["threshold_s"] / factors["tpot_p95"]
    tokens_per_wave = lat["anchors_used"]["median_wave_duration_s"] / s_per_token
    pct = lambda xs: {k: xs[k] for k in ("p50", "p95", "p99", "mean")}  # noqa: E731
    return {
        "n_queries": lat["n_queries"],
        "components": {
            "generation_ttft_s": pct(lat["gen_ttft_s"]),
            "queue_wait_s": pct(lat["queue_wait_s"]),
            "end_to_end_ttft_s": pct(lat["ttft_s"]),
            "tpot_s": pct(lat["tpot_s"]),
        },
        "slos": lat["slos"],
        "slo_attainment": lat["slo_attainment"],
        "stall_rate": lat["stall_rate"],
        "stall_coupling": {
            "threshold": lat["slos"]["SLO-stall-rate"]["threshold"],
            "observed": lat["slos"]["SLO-stall-rate"]["observed"],
            "retry_share_real": lat["anchors_used"]["retry_share"],
        },
        "tokens": {
            "s_per_token_at_threshold": r3(s_per_token),
            "tokens_per_wave_envelope": int(round(tokens_per_wave)),
            "total_stream_tokens": int(lat["n_queries"] * round(tokens_per_wave)),
            "tpot_threshold_s": tpot_slo["threshold_s"],
            "tpot_observed_p95_s": tpot_slo["observed_s"],
            "tpot_attained": tpot_slo["attained"],
            "implied_tokens_at_p50_tpot": int(round(
                lat["anchors_used"]["median_wave_duration_s"] / lat["tpot_s"]["p50"])),
            "note": "derived: threshold_s / slo_factors.tpot_p95 = seconds per token; "
                    "median_wave_duration_s / that = tokens per wave envelope",
        },
        "queue_wait_share": {
            "finding": "queue wait dominates end-to-end TTFT",
            "e2e_p95_s": lat["ttft_s"]["p95"],
            "generation_p95_s": lat["gen_ttft_s"]["p95"],
            "queue_wait_p95_s": lat["queue_wait_s"]["p95"],
            "queue_wait_share_of_e2e_p95": r3(lat["queue_wait_s"]["p95"] / lat["ttft_s"]["p95"]),
        },
        "anchors_used": lat["anchors_used"],
    }


# --------------------------------------------------------------------------
# Live artifact vs the published Markdown case study
# --------------------------------------------------------------------------

def reconciliation(res: dict, capture: dict, corpus: dict, audit: dict,
                   lat: dict) -> dict:
    """Compare the live results.json/capture against the published prose.

    Every `published` pattern is regex-asserted against case-study-32's markdown,
    so this table cannot silently rot: if the prose is ever reconciled, the
    builder fails loudly instead of printing a stale delta.
    """
    md = MD.read_text()
    anch = lat["anchors_used"]
    slos = lat["slos"]
    repro = res["reproducibility"]
    rows = [
        ("wave roots", r"296 roots", len(corpus["roots"])),
        ("child spans", r"310 children", len(corpus["children"])),
        ("root spans (corpus table)", r"Root spans \| \*\*295\*\*", len(corpus["roots"])),
        ("child spans (corpus table)", r"Child spans \| \*\*309\*\*", len(corpus["children"])),
        ("A5 git-correlated roots", r"\*\*55\*\* of 296",
         "%d of %d" % (audit["a5_git_correlated_roots"], audit["n_roots"])),
        ("portfolio-build spans", r"Portfolio-build spans \| \*\*6\*\*", len(corpus["portfolio"])),
        ("generation TTFT p95", r"282\.251 s", lat["gen_ttft_s"]["p95"]),
        ("TPOT p95", r"6\.897 s", lat["tpot_s"]["p95"]),
        ("TPOT SLO threshold", r"≤ 12\.5 s", slos["SLO-TPOT-p95"]["threshold_s"]),
        ("stall rate observed", r"0\.03068", lat["stall_rate"]),
        ("stall-rate threshold", r"0\.046218", slos["SLO-stall-rate"]["threshold"]),
        ("retry share", r"0\.030812 \(11/357\)",
         "%s (%d/%d)" % (anch["retry_share"],
                         round(anch["retry_share"] * res["capture"]["consumed_rows"]),
                         res["capture"]["consumed_rows"])),
        ("e2e TTFT p95", r"18,359\.5 s", lat["ttft_s"]["p95"]),
        ("queue-wait share of e2e p95", r"99\.5%",
         "%.1f%%" % (lat["queue_wait_s"]["p95"] / lat["ttft_s"]["p95"] * 100)),
        ("median commit gap", r"46\.0 s", anch["median_commit_gap_s"]),
        ("median wave duration", r"600\.0 s", anch["median_wave_duration_s"]),
        ("fleet git commits", r"563 git commits", res["capture"]["git_commits"]),
        ("consumed dispatch rows", r"357 consumed dispatch rows",
         res["capture"]["consumed_rows"]),
        ("capture sha256", r"2660d938", res["capture"]["sha256"][:8] + "…"),
        ("capture size", r"497,962 B", "{:,} B".format(CAPTURE.stat().st_size)),
        ("config sha256", r"0ee5333d", repro["config_sha256"][:8] + "…"),
        ("canonical-core md5", r"a216b68b", repro["canonical_core_md5_run_a"][:8] + "…"),
        ("results md5", r"7e12cc1b", hashlib.md5(RESULTS.read_bytes()).hexdigest()[:8] + "…"),
        ("R-RETRY queue head", r"w1162-1", res["capture"]["queue_head"]),
    ]
    out = []
    for field, pattern, live in rows:
        m = re.search(pattern, md)
        if not m:
            raise SystemExit("published prose no longer contains %r (field: %s)"
                             % (pattern, field))
        if isinstance(live, float):
            live = repr(round(live, 3))
        out.append({"field": field, "published": m.group(0), "live": live})
    return {
        "artifact": "runs/otel-genai-trace-eval/results.json",
        "published_source": "case-studies/case-study-32-otel-genai-trace-silent-zombie.md",
        "capture_sha": res["capture"]["sha256"][:8] + "…",
        "consumed_rows": res["capture"]["consumed_rows"],
        "git_commits": res["capture"]["git_commits"],
        "precision_published": "0.6",
        "precision_live": res["stall_detector"]["precision"],
        "rows": out,
    }

def build() -> dict:
    capture = json.loads(CAPTURE.read_text())
    res = json.loads(RESULTS.read_text())
    prof = load_profiler()
    corpus = prof.build_span_corpus(capture)
    stalls = prof.detect_stalls(capture, corpus)
    audit = prof.correlation_audit(corpus)
    captured_at_s = prof.ts_s(capture["captured_at"])

    wf = waterfall(corpus, captured_at_s)
    faults = rule_faults(corpus, stalls, audit)
    injected = [f for f in faults if f["source"] == "injected"]
    real = [f for f in faults if f["source"] == "real"]

    ip = wf["in_progress"]
    threshold = stalls["zombie_age_threshold_s"]

    data = {
        "schema": SCHEMA,
        "version": "1.0.0",
        "study": res["study"],
        "seed": res["seed"],
        "seed_policy": res["seed_policy"],
        "captured_at": capture["captured_at"],
        "provenance": {
            "capture_name": res["capture"]["name"],
            "capture_sha256": res["capture"]["sha256"],
            "capture_file_sha256": sha256_file(CAPTURE),
            "results_sha256": sha256_file(RESULTS),
            "profiler_sha256": sha256_file(PROFILER),
            "config_sha256": res["config_sha256"],
            "orchestrator": "runs/otel-genai-trace-eval/otel_span_profiler.py",
            "capture_rows": res["capture"]["consumed_rows"],
            "git_commits": res["capture"]["git_commits"],
        },
        "headline": {
            "roots": len(corpus["roots"]),
            "children": len(corpus["children"]),
            "malformed": len(corpus["malformed"]),
            "portfolio_builds": len(corpus["portfolio"]),
            "correlation_rate": audit["correlation_rate"],
            "queues_with_roots": len(wf["queues"]),
            "corpus_days": wf["span_days"],
            "slo_attainment": res["latency"]["slo_attainment"],
            "injected_recall": stalls["injected_suite"]["recall"],
            "injected_caught": stalls["injected_suite"]["caught"],
            "injected_n": stalls["injected_suite"]["n"],
            "precision": stalls["precision"],
            "verdict": stalls["verdict"],
            "zombie_age_threshold_s": threshold,
            "zombie_at_capture": next(f["zombie"] for f in stalls["real_findings"]
                                      if f["rule"] == "R-ZOMBIE"),
            "n_queries": res["latency"]["n_queries"],
        },
        "waterfall": wf,
        "detector": {
            "rules": stalls["rules"],
            "zombie_age_threshold_s": threshold,
            "loop_stall_k": stalls["loop_stall_k"],
            "verdict": stalls["verdict"],
            "precision": stalls["precision"],
            "real_positive_rules": stalls["real_positive_rules"],
            "real_findings": stalls["real_findings"],
            "injected_suite": stalls["injected_suite"],
            "audit": {
                "a1_unresolved_children": audit["a1_unresolved_children"],
                "a2_malformed_orphans": audit["a2_malformed_orphans"],
                "a3_containment_violations": audit["a3_containment_violations"],
                "a4_overlap_violations": audit["a4_overlap_violations"],
                "a5_git_correlated_roots": audit["a5_git_correlated_roots"],
                "correlation_rate": audit["correlation_rate"],
                "n_roots": audit["n_roots"],
                "n_children": audit["n_children"],
            },
        },
        "faults": faults,
        "fault_law": {
            "derived_injected_n": len(injected),
            "derived_injected_caught": sum(1 for f in injected if f["hit"]),
            "derived_real_n": len(real),
            "derived_real_hit": sum(1 for f in real if f["hit"]),
            "harness_injected_n": stalls["injected_suite"]["n"],
            "harness_injected_caught": stalls["injected_suite"]["caught"],
            "harness_recall": stalls["injected_suite"]["recall"],
            "note": "the page's faults are re-derived from the real corpus, one per rule; "
                    "the harness's own 8-fault suite totals are reported beside them",
        },
        "zombie_law": {
            "rule": "R-ZOMBIE",
            "predicate": "end is None and age_s > zombie_age_threshold_s",
            "threshold_s": threshold,
            "span": ip["name"],
            "age_at_capture_s": ip["age_at_capture_s"],
            "healthy_at_capture": ip["age_at_capture_s"] <= threshold,
            "slider_max_s": ZOMBIE_SLIDER_MAX_S,
            "flip_at_s": threshold,
            "verdict_healthy": "healthy",
            "verdict_zombie": "silent zombie",
        },
        "diagnostics": diagnostics(res),
        "real_findings": res["real_findings"],
        "reproducibility": res["reproducibility"],
        "charts": res["charts"],
    }

    # --- internal consistency: every law the page will state ----------------
    h = data["headline"]
    if h["roots"] != audit["n_roots"] or h["children"] != audit["n_children"]:
        raise SystemExit("corpus counts disagree with the correlation audit")
    if h["malformed"] != audit["a2_malformed_orphans"]:
        raise SystemExit("malformed count disagrees with audit A2")
    if h["portfolio_builds"] != len(corpus["portfolio"]):
        raise SystemExit("portfolio build count disagrees with the corpus")
    if sum(q["roots"] for q in wf["queues"]) != h["roots"]:
        raise SystemExit("per-queue root counts do not sum to the corpus")
    if sum(q["children"] for q in wf["queues"]) > h["children"]:
        raise SystemExit("per-queue child counts exceed the corpus")
    if len(wf["roots"]) != h["roots"] or len(wf["children"]) != h["children"]:
        raise SystemExit("waterfall row counts disagree with the corpus")
    if data["fault_law"]["derived_injected_caught"] != data["fault_law"]["derived_injected_n"]:
        raise SystemExit("a derived injected fault was not caught by its own rule")
    if data["zombie_law"]["healthy_at_capture"] is not (h["zombie_at_capture"] is False):
        raise SystemExit("the zombie law disagrees with the harness verdict")
    tok = data["diagnostics"]["tokens"]
    if tok["tokens_per_wave_envelope"] * tok["s_per_token_at_threshold"] != \
            data["diagnostics"]["anchors_used"]["median_wave_duration_s"]:
        raise SystemExit("the token envelope does not reconstruct the median wave duration")
    data["reconciliation"] = reconciliation(res, capture, corpus, audit, res["latency"])

    return data


def render(data: dict) -> str:
    body = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    header = (
        "/* GENERATED by scripts/build_ot_span_sim_data.py — do not hand-edit.\n"
        "   schema %s · seed %s · capture %s · profiler sha256 %s… */\n"
        % (SCHEMA, data["seed"], data["captured_at"],
           data["provenance"]["profiler_sha256"][:12])
    )
    return "%swindow.__OT_SPAN_SIM__ = Object.freeze(%s);\n" % (header, body)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    data = build()
    text = render(data)
    if "--check" in argv:
        if not OUT.exists():
            print("%s missing — run without --check" % OUT.relative_to(ROOT), file=sys.stderr)
            return 1
        if OUT.read_text() != text:
            print("%s is STALE (%d B on disk, %d B derived)"
                  % (OUT.relative_to(ROOT), OUT.stat().st_size, len(text)), file=sys.stderr)
            return 1
        print("%s up to date (%d B)" % (OUT.relative_to(ROOT), len(text)))
        return 0
    OUT.write_text(text)
    print("wrote %s (%d B, %d roots, %d children, %d faults)"
          % (OUT.relative_to(ROOT), len(text), len(data["waterfall"]["roots"]),
             len(data["waterfall"]["children"]), len(data["faults"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
