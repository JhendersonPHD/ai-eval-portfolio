"""Wave 264 pins — meta-MCP tool discovery & context-integrity 30s storyboard JSON.

Laws pinned here (mirroring the wave-256/260 storyboard suites):
  L1  schema identity + id/slug uniqueness vs the collection AND the
      phd-compliance / rag-grounding storyboards + case_study_page on disk
  L2  30s law: duration 30.0, four shots, contiguous windows 0.0->30.0,
      canonical role order (hook -> mechanism -> measured impact -> proof close)
  L3  narration law: word budget 60-95, recorded word_count == real count,
      numbers spelled out (zero digits), wpm 150, convention pattern
  L4  air-gap H3 prompt: people/faces/text/logos banned in negative_prompt;
      prompt_text carries "zero people, zero text"; storyboard object URL-free
  L5  metric callouts are REAL: every number traceable to the committed
      runs/meta-mcp-firewall/results.json (CS 10, seed 42, sha256-pinned)
  L6  tie_ins every row maps bench -> portfolio law ("->" present, >=5 rows)
  L7  determinism law: the storyboard object itself is timestamp-free
      (generated_utc lives at document top level only)
  L8  narration-convention sources live (>=3 https) + bench-context sources
      must include the MCP tool-description smelliness paper (arXiv 2602.14878)
      and the tool-poisoning deep dive
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SB = REPO / "notes" / "video-storyboard-mcp-reliability-30s.json"
COLLECTION = REPO / "notes" / "video-storyboards-30s.json"
PHD = REPO / "notes" / "video-storyboard-phd-compliance-30s.json"
RAG = REPO / "notes" / "video-storyboard-rag-grounding-30s.json"
RESULTS = REPO / "runs" / "meta-mcp-firewall" / "results.json"
ROLES = ["hook", "mechanism", "measured impact", "proof close"]
SCHEMA = "l3-portfolio/video-storyboards-30s/v1"


@pytest.fixture(scope="module")
def doc():
    return json.loads(SB.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def sb(doc):
    assert len(doc["storyboards"]) == 1
    return doc["storyboards"][0]


@pytest.fixture(scope="module")
def results():
    return json.loads(RESULTS.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------
# L1 — schema law + uniqueness against every sibling storyboard
# --------------------------------------------------------------------------
def test_schema_and_identity(doc, sb):
    assert doc["schema"] == SCHEMA
    assert doc["wave"] == 264
    taken = set()
    for f in (COLLECTION, PHD, RAG):
        taken |= {s["id"] for s in json.loads(f.read_text(encoding="utf-8"))["storyboards"]}
    assert sb["id"] not in taken, "id collides with an existing storyboard"
    assert sb["id"] == "mcp-reliability"
    assert sb["slug"] == "mcp-reliability-30s"
    assert (REPO / sb["case_study_page"]).exists(), "case_study_page must exist"
    assert "#/h3_backend" in doc["h3_backend_ref"]
    assert "h3_backend" in json.loads(COLLECTION.read_text(encoding="utf-8")), (
        "h3_backend_ref must resolve into the collection"
    )


# --------------------------------------------------------------------------
# L2 — 30s law: duration, four shots, contiguous windows, canonical roles
# --------------------------------------------------------------------------
def test_shot_windows_cover_thirty_seconds(sb):
    assert sb["duration_s"] == 30.0
    shots = sb["shot_list"]
    assert len(shots) == 4
    assert [s["shot"] for s in shots] == [1, 2, 3, 4]
    assert [s["role"] for s in shots] == ROLES
    prev = 0.0
    for s in shots:
        lo, hi = (float(x) for x in s["window_s"].split("-"))
        assert lo == prev, f"shot {s['shot']} window must start where the previous ended"
        assert 0.0 < hi <= 30.0
        prev = hi
    assert prev == 30.0


# --------------------------------------------------------------------------
# L3 — narration law: word budget, recorded count == real count, no digits
# --------------------------------------------------------------------------
def test_narration_law(sb, doc):
    conv = doc["narration_convention"]
    assert conv["duration_s"] == 30.0
    assert conv["pattern"] == "hook/problem -> mechanism -> measured impact -> proof close"
    assert conv["wpm_target"] == 150
    lo, hi = (int(x) for x in re.findall(r"\d+", conv["word_budget"])[:2])
    n = sb["narration"]
    assert n["wpm_target"] == conv["wpm_target"]
    words = n["script"].split()
    assert lo <= len(words) <= hi, f"{len(words)} words outside {lo}-{hi} budget"
    assert n["word_count"] == len(words), "recorded word_count must equal the real count"
    assert not re.search(r"\d", n["script"]), "voiceover numbers must be spelled out"


# --------------------------------------------------------------------------
# L4 — air-gap H3 prompt + URL-free storyboard object
# --------------------------------------------------------------------------
def test_air_gap_prompt(sb):
    p = sb["h3_prompt"]
    neg = p["negative_prompt"].lower()
    for banned in ("people", "faces", "text", "logos"):
        assert banned in neg, f"negative_prompt must ban {banned}"
    assert "zero people" in p["prompt_text"]
    assert "zero text" in p["prompt_text"]
    blob = json.dumps(sb)
    assert "http://" not in blob and "https://" not in blob


# --------------------------------------------------------------------------
# L5 — metric callouts are real numbers from the committed CS 10 benchmark
# --------------------------------------------------------------------------
def test_metric_callouts_are_real(sb, results):
    h = results["headline"]
    te = results["token_economics"]
    cat = results["catalog"]
    callouts = sb["metric_callouts"]
    assert len(callouts) == 3
    # callout 0 — pass-rate law
    assert "1.0" in callouts[0] and h["hardened_overall_rate"] == 1.0
    assert "60/60" in callouts[0] and h["hardened_overall_pass"] == 60
    assert "0.9398" in callouts[0] and h["hardened_overall_wilson_95"][0] == 0.9398
    assert "0.4" in callouts[0] and h["naive_overall_rate"] == 0.4
    assert "24/60" in callouts[0] and h["naive_overall_pass"] == 24
    # callout 1 — recall, FPR, token economics
    assert "1.0" in callouts[1] and h["attack_recall"] == 1.0
    assert "0.0" in callouts[1] and h["naive_attack_recall"] == 0.0
    assert h["benign_false_positive_rate"] == 0.0
    assert "54,020" in callouts[1] and te["full_schema_tokens_per_turn"] == 54020
    assert "4,070" in callouts[1] and te["meta_mcp_tokens_per_turn"] == 4070
    assert "-92.47%" in callouts[1] and te["per_turn_reduction_pct"] == 92.47
    # callout 2 — catalog, determinism, latency
    assert "23-server" in callouts[2] and cat["servers"] == 23
    assert "292-tool" in callouts[2] and cat["tools"] == 292
    assert "seed 42" in callouts[2] and results["seed"] == 42
    assert "2e416ada" in callouts[2] and results["raw_sha256"].startswith("2e416ada")
    assert "3.76" in callouts[2] and round(h["latency_p95_ms"], 2) == 3.76


# --------------------------------------------------------------------------
# L6 — tie-ins map bench -> portfolio law
# --------------------------------------------------------------------------
def test_tie_ins_are_mapped(doc):
    rows = doc["tie_ins"]["bench_to_portfolio_laws"]
    assert len(rows) >= 5
    assert all("->" in row for row in rows)


# --------------------------------------------------------------------------
# L7 — determinism law: storyboard object carries no timestamp
# --------------------------------------------------------------------------
def test_storyboard_object_is_timestamp_free(doc, sb):
    blob = json.dumps(sb)
    assert "generated_utc" not in blob
    assert "generated_utc" in doc  # document-level timestamp only
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", doc["generated_utc"])


def test_convention_and_context_sources_live(doc):
    conv = doc["narration_convention"]["sources_live"]
    assert len(conv) >= 3
    assert all(u.startswith("https://") for u in conv)
    ctx = doc["bench_context_sources_live"]
    assert len(ctx) >= 3
    assert all(u.startswith("https://") for u in ctx)
    assert any("2602.14878" in u for u in ctx), "MCP tool-description smelliness paper required"
    assert any("tool-poisoning" in u for u in ctx), "tool-poisoning deep dive required"