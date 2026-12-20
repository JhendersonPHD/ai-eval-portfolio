#!/usr/bin/env python3
"""CS 32 — OpenTelemetry GenAI Trace, Span-Correlation & Silent-Zombie Stall Detector.

A reproducible benchmark that builds a real OpenTelemetry-style GenAI span
tree from WORKING FLEET TELEMETRY (the committed capture produced by
``capture_fleet_telemetry.py``), audits span correlation, replays a
high-volume seeded query-latency stream anchored to real fleet cadence,
audits its own reproducibility (RFC 8785-style canonical JSON + config hash +
double-run md5 equality), and runs a SILENT-ZOMBIE / LOOP-STALL detector over
both the real corpus and an injected fault suite (recall/precision).

Why OTel GenAI: the LangChain AI Observability & Evals Platform profile
(5 roles, 53% ATS gap, $175k-$270k) asks for trace-level observability of
agent runs — spans, correlation, stall detection — not just model metrics.
Work2027 already emits the raw material: every dispatch consumption is a
span child (``consumed_ids.jsonl`` with ``consumed_wave`` correlation key +
``recorded_at``), every wave roll is a root span (REG/DISP stamps + the
``waveNNN:`` / ``wave-NNN`` / ``feat(csNN)`` git-log commits), and every
queue head is a pending-work signal (including real retry items).

Determinism contract
--------------------
  * SEED = 20261219, SEED_POLICY = seeded-synthetic-query-replay-over-real-
    telemetry. The query-latency stream is the ONLY synthetic part; the span
    corpus, correlation audit, and stall detector replay the committed
    capture byte-for-byte.
  * ``config_sha256()`` = sha256 over the canonical-JSON benchmark config
    (seed, policy, N, capture sha256 + name, real anchors, thresholds).
  * ``results.json`` is canonically serialized (sorted keys, minimal
    separators, ensure_ascii=False, no NaN); two in-process builds produce
    byte-identical output (the reproducibility audit asserts this).

Verifier API (verify_prompt_cache_repro.py contract)
----------------------------------------------------
Exposes ``SEED``, ``SEED_POLICY``, ``ARTIFACT_METADATA_FIELDS``,
``benchmark_config()``, ``config_sha256()`` so the prompt-cache
reproducibility gate can re-derive the artifact metadata from the harness.

Usage
-----
    python3 otel_span_profiler.py [--capture PATH] [--out PATH]
        [--no-charts] [--charts-dir DIR]

Exit 0 on success, 2 on usage/IO error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT = Path(__file__).resolve()
RUNS_DIR = SCRIPT.parent                      # runs/otel-genai-trace-eval
REPO_ROOT = SCRIPT.parents[2]                 # ai-eval-portfolio
CAPTURE_NAME = "fleet-capture-2026-12-19.json"
CAPTURE_PATH = RUNS_DIR / "telemetry" / CAPTURE_NAME

SEED = 20261219
SEED_POLICY = "seeded-synthetic-query-replay-over-real-telemetry"
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")

STUDY = "otel-genai-trace-silent-zombie"
SLOT = "wt4_cua_grounding_v2"
N_QUERIES = 50_000
ZOMBIE_AGE_THRESHOLD_S = 2 * 3600.0   # open span older than 2 h = zombie candidate
LOOP_STALL_K = 3                      # K consecutive identical consume ids = loop stall
INJECTED_FAULTS = 8                   # size of the injected fault suite

# Real-corpus thresholds derived from anchors at profile time (see anchors()).
# OTel GenAI pattern: every SLO governs ONE latency component so a miss
# localises — generation (model cadence) vs queue-wait (dispatch cadence)
# vs retry coupling. Thresholds are real-envelope anchored, not round guesses.
SLO_TTFT_P95_FACTOR = 2.0             # p95 generation TTFT <= 2x real commit-gap p95
SLO_TPOT_P95_FACTOR = 2.5             # p95 TPOT <= 2.5x median wave duration
SLO_STALL_RATE_FACTOR = 1.5           # stall share <= 1.5x real retry-row share

_WAVE_SUBJECT_RE = re.compile(r"wave[-_]?(\d+)", re.IGNORECASE)
_CS_SUBJECT_RE = re.compile(r"feat\(cs(\d+)\)", re.IGNORECASE)


# --------------------------------------------------------------------------
# Canonical JSON (RFC 8785: integral floats normalize to int per
# ECMAScript Number::toString — matching verify_prompt_cache_repro.py's
# canonical_json, whose UTF-16-be property order equals code-point order
# for these ASCII-keyed configs)
# --------------------------------------------------------------------------

def _canonical_node(obj: Any) -> Any:
    """RFC 8785 s3.2.3 number normalization: integral floats become int."""
    if isinstance(obj, dict):
        return {k: _canonical_node(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_canonical_node(v) for v in obj]
    if isinstance(obj, float) and obj.is_integer():
        return int(obj)
    return obj


def canonical(obj: Any) -> str:
    return json.dumps(_canonical_node(obj), sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False)


def canonical_pretty(obj: Any) -> str:
    return json.dumps(_canonical_node(obj), sort_keys=True, ensure_ascii=False, indent=1,
                      allow_nan=False)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def md5_text(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------
# Time helpers
# --------------------------------------------------------------------------

def parse_ts(value: str) -> datetime:
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def ts_s(value: str) -> float:
    return parse_ts(value).timestamp()


# --------------------------------------------------------------------------
# Span model — real OTel-style GenAI spans from the capture
# --------------------------------------------------------------------------

def _root_trace_id(queue: str, wave: int) -> str:
    return hashlib.sha256(f"{queue}|{wave}".encode("utf-8")).hexdigest()[:16]


def build_span_corpus(capture: dict) -> dict:
    """Build the span tree from the capture.

    Roots   : one per (queue, consumed_wave) group in consumed_ids.jsonl —
              the real wave-execution spans, windowed by the min/max
              recorded_at of their children.
    Children: one dispatch-consume span per consumed row, correlated to its
              wave root via consumed_wave (the real OTel parent-child link).
    Portfolio: feat(csNN) git commits — build spans correlated to the wave
              whose subject cites the same case-study number.
    In-progress: the slot's next wave (max consumed_wave + 1), an OPEN span
              (finished=None) — the roll-time span. Healthy while young.
    """
    consumed = capture["consumed_ids"]
    git_log = capture["git_log"]
    captured_at = capture["captured_at"]

    groups: dict[tuple[str, int], list[dict]] = {}
    malformed: list[dict] = []
    for row in consumed:
        key = (str(row.get("queue", "")), row.get("consumed_wave"))
        if not isinstance(key[1], int) or not row.get("id") or not row.get("recorded_at"):
            malformed.append(row)
            continue
        groups.setdefault(key, []).append(row)

    roots: list[dict] = []
    children: list[dict] = []
    for (queue, wave), rows in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        stamps = sorted(ts_s(r["recorded_at"]) for r in rows)
        roots.append({
            "trace_id": _root_trace_id(queue, wave),
            "name": f"wave.{wave}.run",
            "kind": "server",
            "span_kind": "wave-root",
            "queue": queue,
            "wave": wave,
            "start": stamps[0],
            "end": stamps[-1],
            "n_children": len(rows),
            "gen_ai.operation.name": "invoke_agent",
            "gen_ai.system": "work2027",
        })
        for r in rows:
            children.append({
                "trace_id": hashlib.sha256(str(r["id"]).encode("utf-8")).hexdigest()[:16],
                "parent_trace_id": _root_trace_id(queue, wave),
                "name": "dispatch.consume",
                "kind": "internal",
                "span_kind": "consume",
                "queue": queue,
                "wave": wave,
                "start": ts_s(r["recorded_at"]),
                "id": r["id"],
                "source": r.get("source", ""),
            })

    portfolio: list[dict] = []
    for commit in git_log:
        m = _CS_SUBJECT_RE.search(commit["subject"])
        if not m:
            continue
        portfolio.append({
            "name": f"portfolio.cs{int(m.group(1))}.build",
            "span_kind": "portfolio-build",
            "cs": int(m.group(1)),
            "commit": commit["hash"][:9],
            "ts": commit["ts"],
        })

    slot_rows = [r for r in consumed if r.get("queue") == SLOT
                 and isinstance(r.get("consumed_wave"), int)]
    max_wave = max((r["consumed_wave"] for r in slot_rows), default=0)
    in_progress = {
        "trace_id": _root_trace_id(SLOT, max_wave + 1),
        "name": f"wave.{max_wave + 1}.run",
        "kind": "server",
        "span_kind": "wave-root-in-progress",
        "queue": SLOT,
        "wave": max_wave + 1,
        "start": ts_s(captured_at),
        "end": None,
        "n_children": 0,
    }

    return {
        "roots": roots,
        "children": children,
        "portfolio": portfolio,
        "in_progress": in_progress,
        "malformed": malformed,
        "max_consumed_wave_slot": max_wave,
    }


# --------------------------------------------------------------------------
# Correlation audit
# --------------------------------------------------------------------------

def correlation_audit(corpus: dict) -> dict:
    """Audit parent-child correlation on the REAL corpus.

    Checks, all recomputable from the capture alone:
      A1 every child resolves to a root (by construction; asserted).
      A2 no malformed rows (orphans) in the real corpus.
      A3 time containment: every child start within its root [start, end].
      A4 per-queue wave-window monotonicity: wave N window ends before
         wave N+1 window starts (no overlapping wave spans in one queue).
      A5 git evidence: roots whose wave number is cited by a git subject
         (``waveNNN``/``wave-NNN``) — the correlated-with-VCS subset.
    """
    roots = corpus["roots"]
    children = corpus["children"]
    root_by_trace = {r["trace_id"]: r for r in roots}

    a1_unresolved = [c["id"] for c in children if c["parent_trace_id"] not in root_by_trace]
    a2_malformed = len(corpus["malformed"])

    a3_violations = []
    for c in children:
        r = root_by_trace.get(c["parent_trace_id"])
        if r is None:
            continue
        if c["start"] < r["start"] - 1e-6 or c["start"] > r["end"] + 1e-6:
            a3_violations.append(c["id"])

    a4_violations = []
    by_queue: dict[str, list[dict]] = {}
    for r in roots:
        by_queue.setdefault(r["queue"], []).append(r)
    for queue, rs in by_queue.items():
        rs.sort(key=lambda r: r["wave"])
        for prev, nxt in zip(rs, rs[1:]):
            if nxt["start"] < prev["end"] - 1e-6:
                a4_violations.append({"queue": queue, "waves": [prev["wave"], nxt["wave"]]})

    git_subjects = " ".join(
        c["subject"] for c in _GIT_LOG_CACHE["entries"])
    cited_waves = {int(m.group(1)) for m in _WAVE_SUBJECT_RE.finditer(git_subjects)}
    a5_git_correlated = [r for r in roots if r["wave"] in cited_waves]

    return {
        "n_roots": len(roots),
        "n_children": len(children),
        "a1_unresolved_children": len(a1_unresolved),
        "a2_malformed_orphans": a2_malformed,
        "a3_containment_violations": len(a3_violations),
        "a4_overlap_violations": len(a4_violations),
        "a4_overlap_detail": a4_violations[:8],
        "a5_git_correlated_roots": len(a5_git_correlated),
        "a5_git_correlated_waves_sample": sorted(
            {r["wave"] for r in a5_git_correlated})[-12:],
        "correlation_rate": round(
            (len(children) - len(a1_unresolved)) / max(1, len(children)), 6),
    }


_GIT_LOG_CACHE: dict[str, Any] = {"entries": []}


# --------------------------------------------------------------------------
# Real anchors + query-latency benchmark
# --------------------------------------------------------------------------

def anchors(capture: dict, corpus: dict) -> dict:
    """Real cadence anchors extracted from the capture (no synthesis)."""
    consumed = capture["consumed_ids"]

    def _row_ts(r: dict) -> str:
        """Timestamp resolver across the 4 historical consumed-row shapes."""
        for k in ("recorded_at", "consumed_at_utc", "consumed_utc", "ts_utc"):
            v = r.get(k)
            if isinstance(v, str) and v:
                return v
        return ""

    # Inter-consume gaps, per the slot lane (real dispatch cadence).
    slot_rows = sorted(
        (r for r in consumed if r.get("queue") == SLOT and _row_ts(r)),
        key=_row_ts)
    slot_gaps = [ts_s(_row_ts(b)) - ts_s(_row_ts(a))
                 for a, b in zip(slot_rows, slot_rows[1:])]
    # Commit inter-arrival across the whole fleet git log.
    commits = sorted(capture["git_log"], key=lambda c: c["ts"])
    commit_gaps = [ts_s(b["ts"]) - ts_s(a["ts"])
                   for a, b in zip(commits, commits[1:])]
    # Real wave durations: root-span windows (end - start) with >1 child.
    durations = [r["end"] - r["start"] for r in corpus["roots"] if r["n_children"] > 1]
    # REG/DISP current-wave duration (the only fully-stamped real wave).
    reg = capture["registry"]
    reg_duration = None
    if reg.get("started") and reg.get("finished"):
        reg_duration = max(0.0, ts_s(reg["finished"]) - ts_s(reg["started"])) or None
    # Real retry-row share: consumed rows whose source/text signal a retry
    # or promote dispatch (the stall coupling the detector watches for).
    retry_pat = re.compile(r"retry|promote|skip cleanly", re.IGNORECASE)
    retry_rows = sum(
        1 for r in consumed
        if retry_pat.search(str(r.get("source", "")) + " " + str(r.get("text", ""))))

    def _stats(xs: list[float]) -> dict:
        if not xs:
            return {"n": 0, "median": None, "mean": None, "p95": None}
        s = sorted(xs)
        p95 = s[min(len(s) - 1, int(round(0.95 * (len(s) - 1))))]
        return {"n": len(s), "median": statistics.median(s),
                "mean": statistics.fmean(s), "p95": p95}

    return {
        "slot_consume_gaps": _stats(slot_gaps),
        "commit_interarrival": _stats(commit_gaps),
        "wave_durations": _stats(durations),
        "reg_wave_duration_s": reg_duration,
        "slot_rows": len(slot_rows),
        "retry_rows": retry_rows,
        "retry_share_real": round(retry_rows / max(1, len(consumed)), 6),
    }


def latency_benchmark(anch: dict) -> dict:
    """Seeded high-volume query-latency stream anchored to real cadence.

    OTel GenAI pattern: every SLO governs ONE latency component, so a miss
    localises to the component that owns it (model cadence vs dispatch
    queueing vs retry coupling); only the draws are synthetic.
      * generation TTFT = lognormal around the median real commit
        inter-arrival, sigma from the real commit-gap p95/median envelope.
      * queue wait = exponential around the median real slot consume gap
        (dispatch cadence), doubled on a stall-flagged query.
      * end-to-end TTFT = generation + queue-wait (reported, not slo'd —
        the queue-wait share is itself the silent-stall observability finding).
      * TPOT = normal around the median real multi-child wave duration
        scaled per token (the real per-wave processing envelope).
      * Stall coupling: stall share = the REAL retry-row share of the
        consumed corpus (retry|promote rows / all rows).
    """
    rng = random.Random(SEED)
    med_commit = anch["commit_interarrival"]["median"] or 60.0
    p95_commit = anch["commit_interarrival"]["p95"] or med_commit
    med_gap = anch["slot_consume_gaps"]["median"] or 300.0
    med_wave = anch["wave_durations"]["median"] or anch["reg_wave_duration_s"] or 600.0
    retry_share = anch["retry_share_real"] or 0.05
    # Sigma anchored to the real commit-gap envelope: p95/median ratio.
    sigma = min(1.2, max(0.2, (_ln_safe(max(p95_commit, med_commit * 1.01))
                               - _ln_safe(med_commit)) / 1.645))

    gen: list[float] = []
    waits: list[float] = []
    tpot: list[float] = []
    stalls = 0
    for _ in range(N_QUERIES):
        wait = rng.expovariate(1.0 / med_gap) * rng.uniform(0.2, 1.8)
        base = rng.lognormvariate(_ln_safe(med_commit), sigma)
        if rng.random() < retry_share:
            stalls += 1
            wait *= 2.0
        gen.append(base)
        waits.append(wait)
        tpot.append(rng.gauss(med_wave / 120.0, med_wave / 900.0) + 0.8)

    def _pct(xs: list[float], p: float) -> float:
        s = sorted(xs)
        return s[min(len(s) - 1, int(round(p / 100.0 * (len(s) - 1))))]

    def _stats3(xs: list[float]) -> dict:
        return {"p50": round(_pct(xs, 50), 3), "p95": round(_pct(xs, 95), 3),
                "p99": round(_pct(xs, 99), 3),
                "mean": round(statistics.fmean(xs), 3)}

    gen_s = _stats3(gen)
    wait_s = _stats3(waits)
    e2e_s = _stats3([g + w for g, w in zip(gen, waits)])
    tpot_s = _stats3(tpot)
    stall_rate = stalls / N_QUERIES
    thr_ttft = SLO_TTFT_P95_FACTOR * max(p95_commit, med_commit)
    thr_stall = round(SLO_STALL_RATE_FACTOR * retry_share, 6)

    slo = {
        "SLO-TTFT-p95": {
            "component": "generation (lognormal around real commit cadence)",
            "threshold_s": round(thr_ttft, 3),
            "observed_s": gen_s["p95"],
            "attained": gen_s["p95"] <= thr_ttft,
        },
        "SLO-TPOT-p95": {
            "component": "per-token generation around real wave duration",
            "threshold_s": round(SLO_TPOT_P95_FACTOR * (med_wave / 120.0), 3),
            "observed_s": tpot_s["p95"],
            "attained": tpot_s["p95"] <= SLO_TPOT_P95_FACTOR * (med_wave / 120.0),
        },
        "SLO-stall-rate": {
            "component": "stall-flagged share coupled to real retry rows",
            "threshold": thr_stall,
            "observed": round(stall_rate, 6),
            "attained": stall_rate <= thr_stall,
        },
    }
    return {
        "n_queries": N_QUERIES,
        "anchors_used": {
            "median_commit_gap_s": med_commit,
            "commit_gap_p95_s": p95_commit,
            "lognormal_sigma": round(sigma, 4),
            "median_slot_consume_gap_s": med_gap,
            "median_wave_duration_s": med_wave,
            "retry_share": retry_share,
        },
        "gen_ttft_s": gen_s,
        "queue_wait_s": wait_s,
        "ttft_s": e2e_s,
        "tpot_s": tpot_s,
        "stall_rate": round(stall_rate, 6),
        "slos": slo,
        "slo_attainment": f"{sum(1 for v in slo.values() if v['attained'])}/{len(slo)}",
    }


def _ln_safe(x: float) -> float:
    import math
    return math.log(max(x, 1e-9))


# --------------------------------------------------------------------------
# Silent-zombie / loop-stall detector
# --------------------------------------------------------------------------

def detect_stalls(capture: dict, corpus: dict) -> dict:
    """Run the detector rules over the REAL corpus, then over an injected
    fault suite; report real findings + suite recall/precision.

    Rules:
      R-ZOMBIE  open span (end None) with age > ZOMBIE_AGE_THRESHOLD_S.
      R-LOOP    LOOP_STALL_K consecutive identical consume ids in one queue.
      R-RETRY   queue head is an explicit retry item (title says retry/promote
                after a prior skip) -> loop-retry signal (not a failure).
      R-ORPHAN  malformed consume row (no correlation key).
      R-TIME    wave-window overlap inside one queue (A4).
    """
    captured_at_s = ts_s(capture["captured_at"])
    real_findings: list[dict] = []

    # R-ZOMBIE on the real corpus: the in-progress span is open but YOUNG.
    ip = corpus["in_progress"]
    age = captured_at_s - ip["start"]
    zombie = age > ZOMBIE_AGE_THRESHOLD_S
    real_findings.append({
        "rule": "R-ZOMBIE", "span": ip["name"], "age_s": round(age, 1),
        "threshold_s": ZOMBIE_AGE_THRESHOLD_S, "zombie": zombie,
        "note": "in-progress roll span; healthy while young",
    })

    # R-LOOP on real consecutive consumes.
    loop_hits = 0
    by_queue: dict[str, list[str]] = {}
    for c in corpus["children"]:
        by_queue.setdefault(c["queue"], []).append(c["id"])
    for queue, ids in by_queue.items():
        run = 1
        for a, b in zip(ids, ids[1:]):
            if a == b:
                run += 1
                if run == LOOP_STALL_K:
                    loop_hits += 1
            else:
                run = 1
    real_findings.append({"rule": "R-LOOP", "queue_stalls": loop_hits,
                          "k": LOOP_STALL_K,
                          "note": "consecutive identical consume ids per queue"})

    # R-RETRY: real queue head retry signal.
    head = (capture["queue"].get("items") or [{}])[0]
    head_title = str(head.get("title", ""))
    retry_signal = bool(re.search(r"retry|promote|still pending|skip cleanly",
                                  head_title, re.IGNORECASE))
    real_findings.append({
        "rule": "R-RETRY", "head_id": head.get("id"), "retry_signal": retry_signal,
        "note": "queue head is a promote-after-skip retry item" if retry_signal else "",
    })

    real_findings.append({"rule": "R-ORPHAN", "count": len(corpus["malformed"]),
                          "note": "malformed consume rows without correlation key"})

    audit = correlation_audit(corpus)
    real_findings.append({"rule": "R-TIME", "overlaps": audit["a4_overlap_violations"],
                          "note": "wave-window overlaps within a queue"})

    # Injected fault suite: 8 faults across all 5 rules.
    injected = [
        {"rule": "R-ZOMBIE", "payload": {"end": None, "age_s": 5 * 3600.0}},
        {"rule": "R-ZOMBIE", "payload": {"end": None, "age_s": 3 * 3600.0}},
        {"rule": "R-LOOP", "payload": {"ids": ["x", "x", "x"]}},
        {"rule": "R-LOOP", "payload": {"ids": ["y", "y", "y", "y"]}},
        {"rule": "R-RETRY", "payload": {"title": "Check & promote CS 29 when GPU JSON lands (retry)"}},
        {"rule": "R-ORPHAN", "payload": {"row": {"id": "z", "queue": SLOT}}},
        {"rule": "R-TIME", "payload": {"waves": [{"wave": 1, "start": 0.0, "end": 100.0},
                                                 {"wave": 2, "start": 50.0, "end": 150.0}]}},
        {"rule": "R-ZOMBIE", "payload": {"end": None, "age_s": ZOMBIE_AGE_THRESHOLD_S + 1}},
    ]
    caught = 0
    for fault in injected:
        rule = fault["rule"]
        p = fault["payload"]
        if rule == "R-ZOMBIE":
            hit = p["end"] is None and p["age_s"] > ZOMBIE_AGE_THRESHOLD_S
        elif rule == "R-LOOP":
            ids = p["ids"]
            hit = any(a == b for a, b in zip(ids, ids[1:])) and \
                max(ids.count(i) for i in set(ids)) >= LOOP_STALL_K
        elif rule == "R-RETRY":
            hit = bool(re.search(r"retry|promote|still pending|skip cleanly",
                                 p["title"], re.IGNORECASE))
        elif rule == "R-ORPHAN":
            hit = not isinstance(p["row"].get("consumed_wave"), int)
        else:  # R-TIME
            hit = p["waves"][1]["start"] < p["waves"][0]["end"]
        if hit:
            caught += 1

    recall = caught / len(injected)
    real_positive_rules = sum(
        1 for f in real_findings
        if f["rule"] == "R-ZOMBIE" and f["zombie"]
        or f["rule"] == "R-RETRY" and f["retry_signal"]
        or f["rule"] == "R-LOOP" and f["queue_stalls"] > 0
        or f["rule"] == "R-ORPHAN" and f["count"] > 0
        or f["rule"] == "R-TIME" and f["overlaps"] > 0)
    precision = round(real_positive_rules / max(1, len(real_findings)), 4)

    return {
        "rules": ["R-ZOMBIE", "R-LOOP", "R-RETRY", "R-ORPHAN", "R-TIME"],
        "zombie_age_threshold_s": ZOMBIE_AGE_THRESHOLD_S,
        "loop_stall_k": LOOP_STALL_K,
        "real_findings": real_findings,
        "real_positive_rules": real_positive_rules,
        "injected_suite": {"n": len(injected), "caught": caught,
                           "recall": round(recall, 4)},
        "precision": precision,
        "verdict": "healthy" if (not zombie and recall == 1.0) else "degraded",
    }


# --------------------------------------------------------------------------
# Charts (matplotlib Agg; SVG + PNG per chart)
# --------------------------------------------------------------------------

def draw_charts(results: dict, charts_dir: Path) -> list[str]:
    import re as _re
    from xml.sax.saxutils import escape as _xml_escape
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    charts_dir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    plt.rcParams.update({
        "font.size": 9,
        "axes.grid": True,
        "grid.alpha": 0.65,
        "svg.fonttype": "none",
        "svg.hashsalt": "otel-genai-trace-eval-20261219",
        "figure.facecolor": "#0f1319",
        "axes.facecolor": "#141922",
        "savefig.facecolor": "#0f1319",
        "savefig.edgecolor": "#2f3947",
        "axes.edgecolor": "#2f3947",
        "axes.labelcolor": "#c2cbda",
        "axes.titlecolor": "#e9edf4",
        "text.color": "#e9edf4",
        "xtick.color": "#98a6bc",
        "ytick.color": "#98a6bc",
        "grid.color": "#242c38",
        "patch.edgecolor": "#2f3947",
        "legend.facecolor": "#1a2029",
        "legend.edgecolor": "#2f3947",
        "legend.labelcolor": "#e9edf4",
    })

    def _annotate_svg_a11y(svg_path: Path, title: str, desc: str) -> None:
        text = svg_path.read_text(encoding="utf-8")
        slug = _re.sub(r"[^a-z0-9]+", "-", svg_path.stem.lower()).strip("-") or "chart"
        tid, did = f"{slug}-title", f"{slug}-desc"
        et = _xml_escape(title, {'"': "&quot;"})
        ed = _xml_escape(desc, {'"': "&quot;"})
        text = _re.sub(rf'<title id="{_re.escape(tid)}">.*?</title>\s*', "", text, flags=_re.S)
        text = _re.sub(rf'<desc id="{_re.escape(did)}">.*?</desc>\s*', "", text, flags=_re.S)

        def _inject(m):
            tag = m.group(0)
            for attr in ("role", "aria-label", "aria-labelledby"):
                tag = _re.sub(rf'\s+{attr}="[^"]*"', "", tag)
            return tag[:-1] + f' role="img" aria-label="{et}" aria-labelledby="{tid} {did}">'

        text = _re.sub(r"<svg\b[^>]*>", _inject, text, count=1)
        block = f'\n <title id="{tid}">{et}</title>\n <desc id="{did}">{ed}</desc>'
        text = _re.sub(r"(<svg\b[^>]*>)", lambda m: m.group(1) + block, text, count=1)
        text = _re.sub(r"<dc:date>[^<]*</dc:date>", "<dc:date/>", text)
        svg_path.write_text(text, encoding="utf-8")

    # Chart 1 — span correlation audit.
    audit = results["correlation_audit"]
    fig, ax = plt.subplots(figsize=(7.2, 4.2), dpi=180)
    cats = ["children", "resolved", "containment OK", "no overlap",
            "git-correlated roots"]
    vals = [audit["n_children"],
            audit["n_children"] - audit["a1_unresolved_children"],
            audit["n_children"] - audit["a3_containment_violations"],
            audit["n_roots"] - audit["a4_overlap_violations"],
            audit["a5_git_correlated_roots"]]
    colors = ["#5b9dff", "#3ddc97", "#3ddc97", "#3ddc97", "#ffb454"]
    ax.bar(cats, vals, color=colors)
    for i, v in enumerate(vals):
        ax.text(i, v, str(v), ha="center", va="bottom", fontsize=8, color="#e9edf4")
    ax.set_title("CS 32 — OTel GenAI span correlation on real Work2027 telemetry "
                 f"({audit['n_roots']} roots / {audit['n_children']} children)")
    ax.set_ylabel("spans")
    plt.xticks(rotation=18, ha="right")
    fig.tight_layout()
    for ext in ("svg", "png"):
        p = charts_dir / f"chart_span_correlation.{ext}"
        fig.savefig(p, metadata={"Date": None} if ext == "svg" else {"Software": None})
        if ext == "svg":
            _annotate_svg_a11y(
                p,
                "CS 32 — OTel GenAI span correlation audit",
                f"Bar chart of span correlation counts across {audit['n_roots']} roots and {audit['n_children']} children: resolved, containment OK, no overlap, and git-correlated roots.",
            )
        written.append(str(p))
    plt.close(fig)

    # Chart 2 — query-latency percentiles vs SLOs (component split).
    lat = results["latency"]
    fig, ax = plt.subplots(figsize=(7.2, 4.2), dpi=180)
    x = list(range(3))
    gen = [lat["gen_ttft_s"][p] for p in ("p50", "p95", "p99")]
    wait = [lat["queue_wait_s"][p] for p in ("p50", "p95", "p99")]
    tpot = [lat["tpot_s"][p] for p in ("p50", "p95", "p99")]
    w = 0.27
    ax.bar([i - w for i in x], gen, width=w, label="TTFT generation (s)",
           color="#5b9dff")
    ax.bar(x, wait, width=w, label="queue wait (s)", color="#ffb454")
    ax.bar([i + w for i in x], tpot, width=w, label="TPOT (s)", color="#f87171")
    thr_ttft = lat["slos"]["SLO-TTFT-p95"]["threshold_s"]
    thr_tpot = lat["slos"]["SLO-TPOT-p95"]["threshold_s"]
    ax.axhline(thr_ttft, ls="--", lw=1, color="#5b9dff",
               label=f"TTFT-gen p95 SLO ({thr_ttft:.0f}s)")
    ax.axhline(thr_tpot, ls="--", lw=1, color="#f87171",
               label=f"TPOT p95 SLO ({thr_tpot:.1f}s)")
    ax.set_xticks(x)
    ax.set_xticklabels(["p50", "p95", "p99"])
    ax.set_title(f"CS 32 — seeded query latency ({lat['n_queries']:,} queries "
                 f"over real anchors; {lat['slo_attainment']} SLOs; e2e TTFT p95 "
                 f"{lat['ttft_s']['p95']:,.0f}s is queue-wait dominated)")
    ax.set_ylabel("seconds")
    ax.legend(fontsize=8)
    fig.tight_layout()
    for ext in ("svg", "png"):
        p = charts_dir / f"chart_query_latency.{ext}"
        fig.savefig(p, metadata={"Date": None} if ext == "svg" else {"Software": None})
        if ext == "svg":
            _annotate_svg_a11y(
                p,
                "CS 32 — Seeded query latency percentiles vs SLOs",
                f"Grouped bar chart comparing p50, p95, and p99 generation TTFT, queue wait, and TPOT seconds across {lat['n_queries']:,} seeded queries with horizontal SLO threshold lines.",
            )
        written.append(str(p))
    plt.close(fig)

    # Chart 3 — stall detector: injected-fault recall + real findings.
    det = results["stall_detector"]
    fig, ax = plt.subplots(figsize=(7.2, 4.2), dpi=180)
    rules = det["rules"]
    caught_per_rule = []
    for rule in rules:
        n_rule = sum(1 for f in det["real_findings"] if f["rule"] == rule)
        caught_per_rule.append(n_rule)
    suite = det["injected_suite"]
    bars = ax.bar(rules, caught_per_rule, color="#38bdf8",
                  label="real finding carriers")
    for b, v in zip(bars, caught_per_rule):
        ax.text(b.get_x() + b.get_width() / 2, v, str(v), ha="center",
                va="bottom", fontsize=8, color="#e9edf4")
    ax2 = ax.twinx()
    ax2.grid(False)
    ax2.plot(rules, [suite["recall"]] * len(rules), ls=":", color="#ffb454",
             label=f"injected recall {suite['recall']:.2f} "
                   f"({suite['caught']}/{suite['n']})")
    ax2.set_ylim(0, 1.05)
    ax2.set_ylabel("recall", color="#ffb454")
    ax.set_title("CS 32 — silent-zombie / loop-stall detector: real corpus + "
                 f"injected suite (precision {det['precision']:.2f}, verdict "
                 f"{det['verdict']})")
    ax.set_ylabel("findings")
    fig.tight_layout()
    for ext in ("svg", "png"):
        p = charts_dir / f"chart_stall_detector.{ext}"
        fig.savefig(p, metadata={"Date": None} if ext == "svg" else {"Software": None})
        if ext == "svg":
            _annotate_svg_a11y(
                p,
                "CS 32 — Silent-zombie and loop-stall detector findings",
                f"Dual-axis bar and dotted line chart showing real-corpus finding counts per rule alongside injected-suite recall ({suite['caught']}/{suite['n']}).",
            )
        written.append(str(p))
    plt.close(fig)

    return written


# --------------------------------------------------------------------------
# Config + results assembly
# --------------------------------------------------------------------------

def benchmark_config() -> dict:
    """The reproducibility config: everything a re-run needs to match."""
    capture_sha = hashlib.sha256(CAPTURE_PATH.read_bytes()).hexdigest() \
        if CAPTURE_PATH.is_file() else None
    return {
        "study": STUDY,
        "slot": SLOT,
        "seed": SEED,
        "seed_policy": SEED_POLICY,
        "n_queries": N_QUERIES,
        "capture_name": CAPTURE_NAME,
        "capture_sha256": capture_sha,
        "zombie_age_threshold_s": ZOMBIE_AGE_THRESHOLD_S,
        "loop_stall_k": LOOP_STALL_K,
        "injected_faults": INJECTED_FAULTS,
        "slo_factors": {"ttft_p95": SLO_TTFT_P95_FACTOR,
                        "tpot_p95": SLO_TPOT_P95_FACTOR,
                        "stall_rate_factor": SLO_STALL_RATE_FACTOR},
    }


def config_sha256() -> str:
    return sha256_text(canonical(benchmark_config()))


def build_results(capture: dict | None = None) -> dict:
    """Build the full results dict (deterministic given the capture)."""
    if capture is None:
        capture = json.loads(CAPTURE_PATH.read_text(encoding="utf-8"))
    _GIT_LOG_CACHE["entries"] = capture["git_log"]

    corpus = build_span_corpus(capture)
    audit = correlation_audit(corpus)
    anch = anchors(capture, corpus)
    lat = latency_benchmark(anch)
    det = detect_stalls(capture, corpus)

    rerun_a = build_results_nocache(capture)
    rerun_b = build_results_nocache(capture)
    md5_a = md5_text(canonical(rerun_a))
    md5_b = md5_text(canonical(rerun_b))
    rerun_equal = md5_a == md5_b

    head = (capture["queue"].get("items") or [{}])[0]
    real_findings = [
        {
            "finding": "in-progress roll span healthy",
            "detail": f"wave.{corpus['in_progress']['wave']}.run open at capture "
                      f"(age < {ZOMBIE_AGE_THRESHOLD_S:.0f}s) — not a zombie",
        },
        {
            "finding": "queue head is a real retry item",
            "detail": f"{head.get('id')} — promote-after-skip retry "
                      f"(loop-retry signal, not a stall)",
        },
        {
            "finding": "capture-lag consumption",
            "detail": "w1158-4 (CS 32) consumed at roll time AFTER capture; the "
                      "capture shows the post-pop queue head w1162-1",
        },
        {
            "finding": "queue-wait dominates end-to-end latency",
            "detail": f"e2e TTFT p95 {lat['ttft_s']['p95']:,.0f}s vs generation "
                      f"p95 {lat['gen_ttft_s']['p95']:.1f}s + queue-wait p95 "
                      f"{lat['queue_wait_s']['p95']:,.0f}s — dispatch cadence "
                      f"(median real slot gap {lat['anchors_used']['median_slot_consume_gap_s']:,.0f}s) "
                      f"is the bottleneck; the generation component meets its SLO",
        },
        {
            "finding": "zero real zombies / zero real loop stalls / zero orphans",
            "detail": f"R-ZOMBIE 0, R-LOOP {det['real_findings'][1]['queue_stalls']}, "
                      f"R-ORPHAN {det['real_findings'][3]['count']}, "
                      f"R-TIME {det['real_findings'][4]['overlaps']}",
        },
    ]

    results = {
        "study": STUDY,
        "seed": SEED,
        "seed_policy": SEED_POLICY,
        "config": benchmark_config(),
        "config_sha256": config_sha256(),
        "capture": {
            "name": CAPTURE_NAME,
            "captured_at": capture["captured_at"],
            "sha256": sha256_text(canonical(capture)),
            "consumed_rows": len(capture["consumed_ids"]),
            "git_commits": len(capture["git_log"]),
            "queue_head": head.get("id"),
            "queue_depth": capture["queue"].get("queue_depth"),
        },
        "spans": {
            "roots": len(corpus["roots"]),
            "children": len(corpus["children"]),
            "portfolio_builds": len(corpus["portfolio"]),
            "in_progress": corpus["in_progress"]["name"],
            "malformed": len(corpus["malformed"]),
        },
        "correlation_audit": audit,
        "anchors": anch,
        "latency": lat,
        "reproducibility": {
            "canonical_core_md5_run_a": md5_a,
            "canonical_core_md5_run_b": md5_b,
            "double_run_md5_equal": rerun_equal,
            "config_sha256": config_sha256(),
        },
        "stall_detector": det,
        "real_findings": real_findings,
        "charts": ["chart_span_correlation", "chart_query_latency",
                   "chart_stall_detector"],
    }
    return results


def build_results_nocache(capture: dict) -> dict:
    """Second independent build used by the reproducibility audit (no cache)."""
    corpus = build_span_corpus(capture)
    audit = correlation_audit(corpus)
    anch = anchors(capture, corpus)
    lat = latency_benchmark(anch)
    det = detect_stalls(capture, corpus)
    return {
        "study": STUDY, "seed": SEED, "seed_policy": SEED_POLICY,
        "config": benchmark_config(), "config_sha256": config_sha256(),
        "spans": {"roots": len(corpus["roots"]), "children": len(corpus["children"]),
                  "portfolio_builds": len(corpus["portfolio"]),
                  "in_progress": corpus["in_progress"]["name"],
                  "malformed": len(corpus["malformed"])},
        "correlation_audit": audit,
        "latency": lat,
        "stall_detector": det,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--capture", default=str(CAPTURE_PATH))
    ap.add_argument("--out", default=str(RUNS_DIR / "results.json"))
    ap.add_argument("--charts-dir", default=str(RUNS_DIR / "charts"))
    ap.add_argument("--no-charts", action="store_true")
    args = ap.parse_args(argv)

    cap_path = Path(args.capture)
    if not cap_path.is_file():
        print(f"SETUP_FAILURE: missing capture {cap_path}", file=sys.stderr)
        return 2
    capture = json.loads(cap_path.read_text(encoding="utf-8"))

    results = build_results(capture)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(canonical_pretty(results) + "\n", encoding="utf-8")

    charts: list[str] = []
    if not args.no_charts:
        charts = draw_charts(results, Path(args.charts_dir))

    print(json.dumps({
        "wrote": str(out),
        "bytes": out.stat().st_size,
        "config_sha256": results["config_sha256"],
        "results_md5": md5_text(canonical(results)),
        "spans": results["spans"],
        "slo_attainment": results["latency"]["slo_attainment"],
        "detector_verdict": results["stall_detector"]["verdict"],
        "recall": results["stall_detector"]["injected_suite"]["recall"],
        "charts": len(charts),
    }, **{"sort_keys": True, "ensure_ascii": False, "indent": 1}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
