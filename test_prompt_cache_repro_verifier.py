#!/usr/bin/env python3
"""Contract tests for verify_prompt_cache_repro.py — the prompt-cache
artifact reproducibility gate.

WHAT THIS GATE EXISTS FOR
-------------------------
Two of the committed benchmark artifacts record prompt-cache accounting:
the meta-MCP firewall run (cache hits / cache hit rate from the gateway
telemetry snapshot) and the judge-consistency run (cached prompt tokens
reported by the judge endpoint for every call). A reader who sees a cache
number in a published artifact has no way to tell whether the artifact was
produced by a pinned configuration or whether the provenance was stripped
by a later hand edit.

So every prompt-cache artifact must record, at the top level:

    seed          the RNG seed (null when the run is not seeded)
    seed_policy   how the seed was chosen
    config        the benchmark configuration the run used
    config_sha256 the SHA-256 of that configuration, canonically encoded

and the verifier re-derives all four from the HARNESS that produced the
artifact, then compares. The harness is the source of truth: the artifact
is evidence of a run, and the harness is the runnable definition of that
run.

These tests are OFFLINE and use FAKE repositories built in tmp_path with
the same relative layout as the real repo, plus an integration pass over
the two REAL committed artifacts. Nothing here touches the network, and
nothing here mutates the repository.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import verify_prompt_cache_repro as verifier  # noqa: E402

VERIFIER = REPO / "verify_prompt_cache_repro.py"

META_ARTIFACT = "runs/meta-mcp-firewall/results.json"
JUDGE_ARTIFACT = "runs/judge-consistency/results.json"
MOE_ARTIFACT = "runs/moe-kv-slo-eval/results.json"
CAPTURE_ARTIFACT = "runs/moe-kv-slo-eval/telemetry/live-capture-2026-12-18.json"
OTEL_ARTIFACT = "runs/otel-genai-trace-eval/results.json"
JEPA_ARTIFACT = "runs/jepa-real-weights-eval/results.json"
CITATION_ARTIFACT = "runs/citation-entailment-pareto/results.json"
GUARDRAIL_RAG_ARTIFACT = "runs/adversarial-guardrail-rag-eval/results.json"
TTC_MEMORY_ARTIFACT = "runs/test-time-compute-memory-eval/results.json"
TTC_FIXTURE_ARTIFACT = "runs/test-time-compute-memory-eval/ci_replay_fixture.json"
CONTEXT_CACHE_ARTIFACT = "runs/context-cache-explorer/results.json"
EVAL_COST_SAVINGS_ARTIFACT = "runs/eval-cost-savings-card/results.json"
PROMPT_CACHE_SAVINGS_ARTIFACT = "runs/prompt-cache-savings-card/result.json"
MOBILE_390_ARTIFACT = "runs/mobile-390-playwright/results.json"
VISUAL_QA_ARTIFACT = "runs/visual-qa-playwright/results.json"

# --- fake harnesses -------------------------------------------------------
# They expose exactly the API the verifier requires, so the fake repo is
# a faithful stand-in for the real one without shipping a second copy of
# the real logic (which would drift).

META_HARNESS = '''"""Fake meta-style harness for the prompt-cache repro verifier tests."""
import hashlib
import json

SEED = 42
SEED_POLICY = "deterministic-fixed-seed"
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")


def benchmark_config():
    return {
        "seed": SEED,
        "case_count": 3,
        "telemetry_snapshot_date": "2026-12-03",
    }


def _canonical_json(value):
    def ordered(node):
        if isinstance(node, dict):
            return {k: ordered(v) for k, v in sorted(
                node.items(), key=lambda kv: kv[0].encode("utf-16-be"))}
        if isinstance(node, list):
            return [ordered(item) for item in node]
        return node

    return json.dumps(
        ordered(value), sort_keys=False, separators=(",", ":"), ensure_ascii=False)


def config_sha256():
    payload = _canonical_json(benchmark_config())
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
'''

JUDGE_HARNESS = '''"""Fake judge-style harness for the prompt-cache repro verifier tests."""
import hashlib
import json

SEED = None
SEED_POLICY = "nondeterministic-live-judge"
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")
FRAME_STRATEGY = "3 frames per clip"


def benchmark_config():
    return {
        "runs_per_video": 3,
        "frame_strategy": FRAME_STRATEGY,
        "rubric_sha256": hashlib.sha256(b"fake rubric").hexdigest(),
    }


def _canonical_json(value):
    def ordered(node):
        if isinstance(node, dict):
            return {k: ordered(v) for k, v in sorted(
                node.items(), key=lambda kv: kv[0].encode("utf-16-be"))}
        if isinstance(node, list):
            return [ordered(item) for item in node]
        return node

    return json.dumps(
        ordered(value), sort_keys=False, separators=(",", ":"), ensure_ascii=False)


def config_sha256():
    payload = _canonical_json(benchmark_config())
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
'''


# The moe-kv pair mirrors the REAL CS 31 harnesses: an unseeded replay
# profiler whose config carries integral-float SLO thresholds (the
# ECMAScript normalization case the gate accepts) and a read-only
# telemetry capture harness.
MOE_HARNESS = '''"""Fake profiler-style harness (unseeded input replay)."""
import hashlib
import json

SEED = None
SEED_POLICY = "deterministic-input-replay"
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")


def benchmark_config():
    return {
        "seed": SEED,
        "toads": ["node-a", "node-b", "node-c"],
        "slo_threshold_ms": 3000.0,
        "tpot_p95_ms": 30.0,
    }


def _canonical_json(value):
    def ordered(node):
        if isinstance(node, dict):
            return {k: ordered(v) for k, v in sorted(
                node.items(), key=lambda kv: kv[0].encode("utf-16-be"))}
        if isinstance(node, list):
            return [ordered(item) for item in node]
        if isinstance(node, float) and node.is_integer():
            return int(node)
        return node

    return json.dumps(
        ordered(value), sort_keys=False, separators=(",", ":"), ensure_ascii=False)


def config_sha256():
    payload = _canonical_json(benchmark_config())
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
'''


CAPTURE_HARNESS = '''"""Fake telemetry-capture harness (read-only scrape)."""
import hashlib
import json

SEED = None
SEED_POLICY = "deterministic-input-replay"
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")


def benchmark_config():
    return {
        "seed": SEED,
        "toads": ["node-a", "node-b", "node-c"],
        "metrics_port": 8082,
        "transport": "ssh+curl",
        "read_only": True,
    }


def _canonical_json(value):
    def ordered(node):
        if isinstance(node, dict):
            return {k: ordered(v) for k, v in sorted(
                node.items(), key=lambda kv: kv[0].encode("utf-16-be"))}
        if isinstance(node, list):
            return [ordered(item) for item in node]
        return node

    return json.dumps(
        ordered(value), sort_keys=False, separators=(",", ":"), ensure_ascii=False)


def config_sha256():
    payload = _canonical_json(benchmark_config())
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
'''

# The OTel GenAI pair mirrors the REAL CS 32 harnesses: a seeded replay
# profiler over a captured telemetry artifact (integer seed + canonical
# JSON config hash).
OTEL_HARNESS = '''"""Fake OTel-span profiler-style harness (seeded replay)."""
import hashlib
import json

SEED = 20261219
SEED_POLICY = "deterministic-seeded-replay"
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")


def benchmark_config():
    return {
        "seed": SEED,
        "capture": "runs/otel-genai-trace-eval/telemetry/fleet-capture-2026-12-19.json",
        "slo_gen_p95_ms": 22350.0,
        "slo_tpot_p95_ms": 12.5,
        "stall_ratio": 1.5,
    }


def _canonical_json(value):
    def ordered(node):
        if isinstance(node, dict):
            return {k: ordered(v) for k, v in sorted(
                node.items(), key=lambda kv: kv[0].encode("utf-16-be"))}
        if isinstance(node, list):
            return [ordered(item) for item in node]
        if isinstance(node, float) and node.is_integer():
            return int(node)
        return node

    return json.dumps(
        ordered(value), sort_keys=False, separators=(",", ":"), ensure_ascii=False)


def config_sha256():
    payload = _canonical_json(benchmark_config())
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
'''


# The JEPA real-weights artifact mirrors the REAL CS 29 harness: a seeded
# deterministic benchmark over frozen model weights with an RFC 8785
# canonical config hash.
JEPA_HARNESS = '''"""Fake JEPA real-weights-style harness (seeded frozen-weights benchmark)."""
import hashlib
import json

SEED = 42
SEED_POLICY = "seeded-deterministic-benchmark-over-frozen-model-weights"
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")


def benchmark_config():
    return {
        "n_inst": 12,
        "n_real_per_video": 24,
        "n_boot": 1000,
        "n_splits": 4,
        "k_white": 16,
        "seed": SEED,
        "batch": 4,
        "dtype": "fp32",
        "smoke": False,
        "n_tok_keep": 64,
    }


def _canonical_json(value):
    def ordered(node):
        if isinstance(node, dict):
            return {k: ordered(v) for k, v in sorted(
                node.items(), key=lambda kv: kv[0].encode("utf-16-be"))}
        if isinstance(node, list):
            return [ordered(item) for item in node]
        return node

    return json.dumps(
        ordered(value), sort_keys=False, separators=(",", ":"), ensure_ascii=False)


def config_sha256():
    payload = _canonical_json(benchmark_config())
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
'''

# The citation-entailment artifact mirrors the REAL CS 34 harness: a seeded
# deterministic entailment benchmark over a committed fixture snapshot with
# an RFC 8785 canonical config hash.
CITATION_HARNESS = '''"""Fake citation-entailment-style harness (seeded fixture-snapshot benchmark)."""
import hashlib
import json

SEED = 42
SEED_POLICY = "no stochastic component: scorers are pure functions over a committed fixture snapshot; SEED recorded for census continuity; N_BOOT=0; no wall-clock fields"
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")


def benchmark_config():
    return {
        "study": "citation-entailment-pareto",
        "schema_version": "citation-entailment-pareto/1",
        "seed": SEED,
        "n_boot": 0,
        "cite_min": 0.30,
        "entail_min": 0.999,
        "depths": [1, 2, 3, 4, 5, 6, 7, 8],
        "cost_model": {"ttft_ms": 80, "tpot_ms": 9},
    }


def _canonical_json(value):
    def ordered(node):
        if isinstance(node, dict):
            return {k: ordered(v) for k, v in sorted(
                node.items(), key=lambda kv: kv[0].encode("utf-16-be"))}
        if isinstance(node, list):
            return [ordered(item) for item in node]
        return node

    return json.dumps(
        ordered(value), sort_keys=False, separators=(",", ":"), ensure_ascii=False)


def config_sha256():
    payload = _canonical_json(benchmark_config())
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
'''

# A harness whose hash function uses a different canonical encoding: the
# verifier must notice that the harness does not hash the way the
# canonical form requires, instead of trusting it.
BAD_HASH_HARNESS = '''"""Fake harness with a non-canonical config hash."""
import hashlib
import json

SEED = 42
SEED_POLICY = "deterministic-fixed-seed"
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")


def benchmark_config():
    return {"seed": SEED, "case_count": 3, "telemetry_snapshot_date": "2026-12-03"}


def config_sha256():
    payload = json.dumps(benchmark_config(), sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
'''

# A harness that never grew the provenance API at all.
NO_API_HARNESS = '''"""Fake harness that never grew the provenance API."""
SEED = 42
'''

# A harness that sorts property names by Unicode CODE POINT, the way
# `json.dumps(sort_keys=True)` does. For an ASCII-only configuration
# that is indistinguishable from RFC 8785 — so the only way to notice
# the difference is a configuration whose property name holds an astral
# character. This harness is that case.
CODE_POINT_SORT_HARNESS = '''"""Fake harness that sorts property names by code point, not UTF-16."""
import hashlib
import json

SEED = 42
SEED_POLICY = "deterministic-fixed-seed"
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")


def benchmark_config():
    return {"seed": SEED, "case_count": 3, "telemetry_snapshot_date": "2026-12-03"}


def config_sha256():
    payload = json.dumps(
        benchmark_config(), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
'''

# A harness whose configuration carries property names outside the BMP,
# so the UTF-16 vs code-point orderings actually differ. This one sorts
# by CODE POINT — the way `json.dumps(sort_keys=True)` does — so its
# hash disagrees with RFC 8785.
UNICODE_CODE_POINT_HARNESS = '''"""Fake harness with non-BMP property names, sorted by code point."""
import hashlib
import json

SEED = 42
SEED_POLICY = "deterministic-fixed-seed"
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")


def benchmark_config():
    return {
        "seed": SEED,
        "\\ufb33": "dagesh",
        "\\U0001F600": "grinning face",
    }


def config_sha256():
    payload = json.dumps(
        benchmark_config(), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
'''

# The same configuration, hashed the RFC 8785 way.
UNICODE_UTF16_HARNESS = '''"""Fake harness with non-BMP property names, sorted by UTF-16 code unit."""
import hashlib
import json

SEED = 42
SEED_POLICY = "deterministic-fixed-seed"
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")


def benchmark_config():
    return {
        "seed": SEED,
        "\\ufb33": "dagesh",
        "\\U0001F600": "grinning face",
    }


def _canonical_json(value):
    def ordered(node):
        if isinstance(node, dict):
            return {k: ordered(v) for k, v in sorted(
                node.items(), key=lambda kv: kv[0].encode("utf-16-be"))}
        if isinstance(node, list):
            return [ordered(item) for item in node]
        return node

    return json.dumps(
        ordered(value), sort_keys=False, separators=(",", ":"), ensure_ascii=False)


def config_sha256():
    payload = _canonical_json(benchmark_config())
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
'''


def _canon(config: dict) -> str:
    """The canonical hash, computed the way the gate computes it.

    RFC 8785 s3.2.3 orders property names by their UTF-16 code units.
    """
    payload = json.dumps(
        _ordered(config), sort_keys=False, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _ordered(value):
    """Rebuild a value with object properties in UTF-16 code-unit order."""
    if isinstance(value, dict):
        return {k: _ordered(v) for k, v in sorted(
            value.items(), key=lambda kv: kv[0].encode("utf-16-be"))}
    if isinstance(value, list):
        return [_ordered(item) for item in value]
    if isinstance(value, float) and value.is_integer():
        # The gate normalizes integral floats to int (ECMAScript prints
        # 3000.0 as "3000"); _canon must hash the same bytes.
        return int(value)
    return value


def _canon_code_point(config: dict) -> str:
    """The hash a harness gets by sorting property names by CODE POINT.

    This is what `json.dumps(sort_keys=True)` produces, and it is NOT
    RFC 8785: the two differ for any property name holding an astral
    character.
    """
    payload = json.dumps(config, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _meta_config() -> dict:
    return {"seed": 42, "case_count": 3, "telemetry_snapshot_date": "2026-12-03"}


def _judge_config() -> dict:
    return {
        "runs_per_video": 3,
        "frame_strategy": "3 frames per clip",
        "rubric_sha256": hashlib.sha256(b"fake rubric").hexdigest(),
    }


def _moe_config() -> dict:
    return {
        "seed": None,
        "toads": ["node-a", "node-b", "node-c"],
        "slo_threshold_ms": 3000.0,
        "tpot_p95_ms": 30.0,
    }


def _capture_config() -> dict:
    return {
        "seed": None,
        "toads": ["node-a", "node-b", "node-c"],
        "metrics_port": 8082,
        "transport": "ssh+curl",
        "read_only": True,
    }

def _otel_config() -> dict:
    return {
        "seed": 20261219,
        "capture": "runs/otel-genai-trace-eval/telemetry/fleet-capture-2026-12-19.json",
        "slo_gen_p95_ms": 22350.0,
        "slo_tpot_p95_ms": 12.5,
        "stall_ratio": 1.5,
    }


def _jepa_config() -> dict:
    return {
        "n_inst": 12,
        "n_real_per_video": 24,
        "n_boot": 1000,
        "n_splits": 4,
        "k_white": 16,
        "seed": 42,
        "batch": 4,
        "dtype": "fp32",
        "smoke": False,
        "n_tok_keep": 64,
    }


def _citation_config() -> dict:
    return {
        "study": "citation-entailment-pareto",
        "schema_version": "citation-entailment-pareto/1",
        "seed": 42,
        "n_boot": 0,
        "cite_min": 0.30,
        "entail_min": 0.999,
        "depths": [1, 2, 3, 4, 5, 6, 7, 8],
        "cost_model": {"ttft_ms": 80, "tpot_ms": 9},
    }


GUARDRAIL_RAG_HARNESS = '''"""Fake guardrail-rag harness for the prompt-cache repro verifier tests."""
import hashlib
import json

SEED = 42
SEED_POLICY = "deterministic-offline-replay"
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")


def benchmark_config():
    return {
        "study": "adversarial-guardrail-rag-eval",
        "schema_version": "adversarial-guardrail-rag-eval/1",
        "seed": SEED,
        "n_boot": 0,
    }


def _canonical_json(value):
    def ordered(node):
        if isinstance(node, dict):
            return {k: ordered(v) for k, v in sorted(
                node.items(), key=lambda kv: kv[0].encode("utf-16-be"))}
        if isinstance(node, list):
            return [ordered(item) for item in node]
        return node

    return json.dumps(
        ordered(value), sort_keys=False, separators=(",", ":"), ensure_ascii=False)


def config_sha256():
    payload = _canonical_json(benchmark_config())
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
'''


TTC_MEMORY_HARNESS = '''"""Fake ttc-memory harness for the prompt-cache repro verifier tests."""
import hashlib
import json

SEED = 20261218
SEED_POLICY = "deterministic-live-replay"
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")


def benchmark_config():
    return {
        "study": "test-time-compute-memory-eval",
        "schema_version": "test-time-compute-memory-eval/1",
        "seed": SEED,
        "n_boot": 2000,
    }


def _canonical_json(value):
    def ordered(node):
        if isinstance(node, dict):
            return {k: ordered(v) for k, v in sorted(
                node.items(), key=lambda kv: kv[0].encode("utf-16-be"))}
        if isinstance(node, list):
            return [ordered(item) for item in node]
        return node

    return json.dumps(
        ordered(value), sort_keys=False, separators=(",", ":"), ensure_ascii=False)


def config_sha256():
    payload = _canonical_json(benchmark_config())
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
'''


def _guardrail_rag_config() -> dict:
    return {
        "study": "adversarial-guardrail-rag-eval",
        "schema_version": "adversarial-guardrail-rag-eval/1",
        "seed": 42,
        "n_boot": 0,
    }


def _ttc_memory_config() -> dict:
    return {
        "study": "test-time-compute-memory-eval",
        "schema_version": "test-time-compute-memory-eval/1",
        "seed": 20261218,
        "n_boot": 2000,
    }


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


CONTEXT_CACHE_CONFIG = {"tool": "context_cache_explorer", "deterministic": True}
EVAL_COST_SAVINGS_CONFIG = {"tool": "eval_cost_savings_card_html", "composition_order": "cache_then_route"}
PROMPT_CACHE_SAVINGS_CONFIG = {"tool": "prompt_cache_savings_card", "default_min_reduction": 30}
MOBILE_390_CONFIG = {"tool": "mobile_390_playwright", "viewport": [390, 844]}
VISUAL_QA_CONFIG = {"tool": "visual_qa_playwright", "contrast_min": 4.5}
TOOL_POLICIES = {
    CONTEXT_CACHE_ARTIFACT: "fake-unseeded-deterministic-sweep",
    EVAL_COST_SAVINGS_ARTIFACT: "fake-unseeded-deterministic-savings",
    PROMPT_CACHE_SAVINGS_ARTIFACT: "fake-unseeded-deterministic-pcsc",
    MOBILE_390_ARTIFACT: "fake-unseeded-deterministic-audit",
    VISUAL_QA_ARTIFACT: "fake-unseeded-deterministic-qa",
}
TOOL_HARNESSES = {
    CONTEXT_CACHE_ARTIFACT: ("tools/context_cache_explorer.py", CONTEXT_CACHE_CONFIG),
    EVAL_COST_SAVINGS_ARTIFACT: ("tools/eval_cost_savings_card_html.py", EVAL_COST_SAVINGS_CONFIG),
    PROMPT_CACHE_SAVINGS_ARTIFACT: ("tools/prompt_cache_savings_card.py", PROMPT_CACHE_SAVINGS_CONFIG),
    MOBILE_390_ARTIFACT: ("tools/mobile_390_playwright.py", MOBILE_390_CONFIG),
    VISUAL_QA_ARTIFACT: ("tools/visual_qa_playwright.py", VISUAL_QA_CONFIG),
}


def _tool_harness(config: dict, policy: str) -> str:
    return (
        "import json\n\n"
        "SEED = None\n\n"
        f"SEED_POLICY = {policy!r}\n\n"
        'ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")\n\n'
        f"CONFIG = {config!r}\n\n\n"
        "def benchmark_config():\n"
        "    return CONFIG\n\n\n"
        "def config_sha256():\n"
        "    import hashlib\n"
        '    return hashlib.sha256(json.dumps(CONFIG, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()\n'
    )


def _fake_repo(root: Path) -> Path:
    """Build a fake repo with the SAME relative layout as the real one."""
    _write(root / "runs" / "meta-mcp-firewall" / "eval_gateway.py", META_HARNESS)
    _write(root / "runs" / "judge-consistency" / "judge_run.py", JUDGE_HARNESS)
    _write(root / META_ARTIFACT, json.dumps({
        "study": "fake-meta",
        "seed": 42,
        "seed_policy": "deterministic-fixed-seed",
        "config": _meta_config(),
        "config_sha256": _canon(_meta_config()),
        "production_telemetry": {"cache_hits": 128, "cache_hit_rate": 0.409},
    }, indent=2) + "\n")
    _write(root / JUDGE_ARTIFACT, json.dumps({
        "model": "fake-judge",
        "runs": 3,
        "seed": None,
        "seed_policy": "nondeterministic-live-judge",
        "config": _judge_config(),
        "config_sha256": _canon(_judge_config()),
        "per_video": {"A1": {"runs": [
            {"_usage": {"prompt_tokens_details": {"cached_tokens": 12}}},
        ]}},
    }, indent=2))
    _write(root / "runs" / "moe-kv-slo-eval" / "moe_kv_slo_profiler.py", MOE_HARNESS)
    _write(root / "runs" / "moe-kv-slo-eval" / "capture_live_telemetry.py",
           CAPTURE_HARNESS)
    _write(root / MOE_ARTIFACT, json.dumps({
        "study": "fake-moe-kv-slo",
        "seed": None,
        "seed_policy": "deterministic-input-replay",
        "config": _moe_config(),
        "config_sha256": _canon(_moe_config()),
        "kv_cache": {"prefix_hit_ratio": 0.6},
    }, indent=2) + "\n")
    _write(root / CAPTURE_ARTIFACT, json.dumps({
        "study": "fake-moe-kv-capture",
        "seed": None,
        "seed_policy": "deterministic-input-replay",
        "config": _capture_config(),
        "config_sha256": _canon(_capture_config()),
        "prefix_cache_hits": 7,
    }, indent=2) + "\n")
    _write(root / "runs" / "otel-genai-trace-eval" / "otel_span_profiler.py", OTEL_HARNESS)
    _write(root / OTEL_ARTIFACT, json.dumps({
        "study": "fake-otel-genai-trace",
        "seed": 20261219,
        "seed_policy": "deterministic-seeded-replay",
        "config": _otel_config(),
        "config_sha256": _canon(_otel_config()),
        "telemetry": {"root_spans": 295, "children": 309},
    }, indent=2) + "\n")
    _write(root / "runs" / "jepa-real-weights-eval" / "run_jepa_real_eval.py", JEPA_HARNESS)
    _write(root / JEPA_ARTIFACT, json.dumps({
        "study": "fake-jepa-real-weights",
        "seed": 42,
        "seed_policy": "seeded-deterministic-benchmark-over-frozen-model-weights",
        "config": _jepa_config(),
        "config_sha256": _canon(_jepa_config()),
        "runtime": {"extract_wall_s_cached_run": 1.5},
    }, indent=2) + "\n")
    _write(root / "runs" / "citation-entailment-pareto" / "citation_entailment_bench.py",
           CITATION_HARNESS)
    _write(root / CITATION_ARTIFACT, json.dumps({
        "study": "citation-entailment-pareto",
        "seed": 42,
        "seed_policy": ("no stochastic component: scorers are pure functions over a "
                        "committed fixture snapshot; SEED recorded for census "
                        "continuity; N_BOOT=0; no wall-clock fields"),
        "config": _citation_config(),
        "config_sha256": _canon(_citation_config()),
        "fixture_cache": {"cached_at": "2026-12-18T00:00:00Z", "passages": 32},
    }, indent=2) + "\n")
    _write(root / "runs" / "adversarial-guardrail-rag-eval" / "guardrail_rag_bench.py",
           GUARDRAIL_RAG_HARNESS)
    _write(root / GUARDRAIL_RAG_ARTIFACT, json.dumps({
        "study": "adversarial-guardrail-rag-eval",
        "seed": 42,
        "seed_policy": "deterministic-offline-replay",
        "config": _guardrail_rag_config(),
        "config_sha256": _canon(_guardrail_rag_config()),
        "live_replay_cache_meta": {"n_cached_live_prompts": 12},
    }, indent=2) + "\n")
    _write(root / "runs" / "test-time-compute-memory-eval" / "ttc_memory_bench.py",
           TTC_MEMORY_HARNESS)
    _write(root / TTC_MEMORY_ARTIFACT, json.dumps({
        "study": "test-time-compute-memory-eval",
        "seed": 20261218,
        "seed_policy": "deterministic-live-replay",
        "config": _ttc_memory_config(),
        "config_sha256": _canon(_ttc_memory_config()),
        "replay_cache_summary": {"total_cached_tokens": 0},
    }, indent=2) + "\n")
    _write(root / TTC_FIXTURE_ARTIFACT, json.dumps({
        "seed": 20261218,
        "seed_policy": "deterministic-live-replay",
        "config": _ttc_memory_config(),
        "config_sha256": _canon(_ttc_memory_config()),
        "records": {"k1": {"cached_tokens": 0}},
    }, indent=2) + "\n")
    for _art, (_hrel, _cfg) in TOOL_HARNESSES.items():
        _write(root / _hrel, _tool_harness(_cfg, TOOL_POLICIES[_art]))
        _write(root / _art, json.dumps({
            "study": "fake-tool",
            "seed": None,
            "seed_policy": TOOL_POLICIES[_art],
            "config": _cfg,
            "config_sha256": _canon(_cfg),
            "cache_probe": True,
        }, indent=2) + "\n")
    return root


def _codes(report: dict, artifact: str | None = None) -> set[str]:
    out = set()
    for f in report["findings"]:
        if artifact is None or f["artifact"] == artifact:
            out.add(f["code"])
    return out


def _load(root: Path, rel: str) -> dict:
    return json.loads((root / rel).read_text(encoding="utf-8"))


def _store(root: Path, rel: str, data: dict) -> None:
    (root / rel).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


# --- the canonical form itself --------------------------------------------

def test_canonical_json_matches_the_rfc8785_string_vector() -> None:
    """The canonical form must be RFC 8785, not a lookalike.

    RFC 8785 s3.2.2 gives the string "\\u20ac$\\u000F\\u000aA'\\u0042\\u0022\\u005c\\\\\\"\\/"
    and its canonical serialization: the euro sign RAW (not \\u20ac), the
    control characters as \\u000f and \\n, and the quote/backslash pair
    escaped. A canonicalizer that escapes non-ASCII (Python's
    ensure_ascii=True) produces different bytes and therefore a different
    digest, so this pins the exact behavior rather than "some sorted
    JSON".
    """
    value = "€$\x0f\nA'B" + '"' + "\\" + "\\" + '"' + "/"
    expected = '"€$\\u000f\\nA\'B\\"\\\\\\\\\\"/"'
    assert verifier.canonical_json(value) == expected, (
        verifier.canonical_json(value))


def test_canonical_json_sorts_keys_and_omits_whitespace() -> None:
    assert verifier.canonical_json({"b": 1, "a": 2}) == '{"a":2,"b":1}'
    # ECMAScript number serialization (RFC 8785): integral floats lose
    # the trailing ".0" (3000.0 prints as "3000"); fractional floats
    # serialize identically through Python's json module.
    assert verifier.canonical_json({"t": 3000.0, "r": 0.9}) == '{"r":0.9,"t":3000}'
    with pytest.raises(verifier.CanonicalizationError):
        verifier.canonical_json({"f": float("inf")})
    with pytest.raises(verifier.CanonicalizationError):
        verifier.canonical_json({"f": 1e-7})


# --- RFC 8785 s3.2.3: property names sort by UTF-16 code units -----------

# The RFC's own sorting test data, verbatim. It is kept as JSON TEXT
# because a JSON escape pair like "\ud83d\ude00" denotes ONE code point
# (U+1F600); writing the same characters as a Python literal would
# produce two lone surrogates instead, which is a different input.
RFC_8785_SORT_VECTOR = r"""{
  "\u20ac": "Euro Sign",
  "\r": "Carriage Return",
  "\ufb33": "Hebrew Letter Dalet With Dagesh",
  "1": "One",
  "\ud83d\ude00": "Emoji: Grinning Face",
  "\u0080": "Control",
  "\u00f6": "Latin Small Letter O With Diaeresis"
}"""

# The RFC's "Expected argument order after sorting property strings".
RFC_8785_EXPECTED_VALUES = [
    "Carriage Return",
    "One",
    "Control",
    "Latin Small Letter O With Diaeresis",
    "Euro Sign",
    "Emoji: Grinning Face",
    "Hebrew Letter Dalet With Dagesh",
]


def test_canonical_json_orders_properties_by_utf16_code_units() -> None:
    """RFC 8785 s3.2.3 orders property names by UTF-16 code unit.

    This is the RFC's own test vector. Python's `json.dumps(sort_keys=True)`
    sorts by Unicode CODE POINT instead, which puts the astral name
    (U+1F600, surrogate pair D83D DE00) AFTER U+FB33 — while RFC 8785
    puts it BEFORE, because the first code unit D83D is lower than FB33.
    The two orderings disagree, so the gate must order by code unit.
    """
    vector = json.loads(RFC_8785_SORT_VECTOR)
    canonical = verifier.canonical_json(vector)
    assert list(json.loads(canonical).values()) == RFC_8785_EXPECTED_VALUES, canonical


def test_the_rfc8785_vector_is_sorted_differently_by_code_point() -> None:
    """Non-vacuity: the vector actually distinguishes the two orderings.

    If a future edit made the code-point and UTF-16 orders agree, this
    vector would stop testing anything, and the test above would pass
    for the wrong reason.
    """
    vector = json.loads(RFC_8785_SORT_VECTOR)
    by_code_point = list(json.loads(
        json.dumps(vector, sort_keys=True, separators=(",", ":"),
                   ensure_ascii=False)).keys())
    by_utf16 = list(json.loads(verifier.canonical_json(vector)).keys())
    assert by_code_point != by_utf16, (
        "the RFC vector no longer distinguishes code-point order from "
        "UTF-16 code-unit order")
    # The astral property is the one that moves. U+FB33 is the RFC's
    # precomposed Hebrew letter; U+1F600 is the astral emoji.
    assert by_utf16.index("\U0001F600") < by_utf16.index("\ufb33")
    assert by_code_point.index("\U0001F600") > by_code_point.index("\ufb33")


def test_canonical_json_of_the_rfc8785_vector_has_the_jcs_digest() -> None:
    """The canonical bytes of the RFC vector have a fixed digest.

    The digest was cross-checked against Node.js — ECMAScript, the
    reference implementation RFC 8785 Appendix A names — which produced
    the identical value. A change to the digest means the canonical
    form no longer agrees with a conforming reader.
    """
    vector = json.loads(RFC_8785_SORT_VECTOR)
    canonical = verifier.canonical_json(vector)
    assert hashlib.sha256(canonical.encode("utf-8")).hexdigest() == (
        "5e321556d22018a9656991a9e94f77ec175fa193e52a2429d312f8419ec8b08c")


def test_canonical_json_orders_nested_objects_by_utf16_code_units() -> None:
    """Ordering applies at every level, not only to the top object."""
    value = {"outer": {"\ufb33": 1, "\U0001F600": 2},
             "list": [{"\ufb33": 1, "\U0001F600": 2}]}
    canonical = verifier.canonical_json(value)
    # U+FB33 (64307) sorts AFTER U+1F600 by code point, but BEFORE it by
    # UTF-16 code unit, because U+1F600's first code unit is D83D (55357).
    assert canonical == (
        '{"list":[{"\U0001F600":2,"\ufb33":1}],"outer":{"\U0001F600":2,"\ufb33":1}}'
    ), canonical


def test_a_lone_surrogate_is_rejected_rather_than_hashed() -> None:
    """RFC 8785 s3.2.2: invalid Unicode must terminate with an error.

    A lone surrogate has no UTF-8 encoding, so no conforming reader
    could reproduce a digest over it. The gate must refuse to hash it
    instead of emitting a digest nobody else can reproduce.
    """
    with pytest.raises(verifier.CanonicalizationError):
        verifier.canonical_json({"\ud83d": 1})
    with pytest.raises(verifier.CanonicalizationError):
        verifier.canonical_json({"key": "\ud83d"})


def test_an_ascii_only_harness_is_not_flagged_for_property_ordering(
        tmp_path: Path) -> None:
    """The gate must not flag a harness it cannot distinguish.

    The fake meta harness is swapped for one that hashes the way
    `json.dumps(sort_keys=True)` does. Its configuration is ASCII-only,
    where the UTF-16 and code-point orderings agree, so the harness
    hash still matches and the gate must stay quiet. The Unicode
    harness below is the one that IS flagged.
    """
    root = _fake_repo(tmp_path / "fake")
    _write(root / "runs" / "meta-mcp-firewall" / "eval_gateway.py",
           CODE_POINT_SORT_HARNESS)
    report = verifier.verify(root)
    assert "HARNESS_HASH_MISMATCH" not in _codes(report, META_ARTIFACT), (
        "an ASCII-only configuration must not trip the UTF-16 ordering")


def test_a_harness_with_non_bmp_property_names_is_flagged(tmp_path: Path) -> None:
    """A harness that sorts by code point is caught on a Unicode config.

    The harness's own configuration holds an astral property name, so
    its code-point ordering differs from RFC 8785's UTF-16 ordering and
    its `config_sha256()` no longer equals the canonical hash. The gate
    recomputes rather than trusting the harness, so the disagreement
    surfaces as a finding instead of a silently divergent digest.
    """
    root = _fake_repo(tmp_path / "fake")
    _write(root / "runs" / "meta-mcp-firewall" / "eval_gateway.py",
           UNICODE_CODE_POINT_HARNESS)
    report = verifier.verify(root)
    assert "HARNESS_HASH_MISMATCH" in _codes(report, META_ARTIFACT), (
        report["findings"])


def test_a_harness_with_non_bmp_property_names_is_accepted_when_canonical(
        tmp_path: Path) -> None:
    """The same Unicode configuration, hashed the RFC way, is accepted.

    Together with the test above this pins both directions: the gate
    flags a harness that sorts by code point, and does NOT flag one
    that sorts by UTF-16 code unit. A gate that flagged both would be
    just as wrong as one that flagged neither.
    """
    root = _fake_repo(tmp_path / "fake")
    _write(root / "runs" / "meta-mcp-firewall" / "eval_gateway.py",
           UNICODE_UTF16_HARNESS)
    report = verifier.verify(root)
    assert "HARNESS_HASH_MISMATCH" not in _codes(report, META_ARTIFACT), (
        report["findings"])


def test_the_real_harnesses_hash_the_canonical_way() -> None:
    """Both REAL harnesses agree with the canonical form.

    Their configurations are ASCII-only, so the UTF-16 and code-point
    orderings coincide — this test pins that the shipped harnesses and
    the verifier agree on the digest, and that the committed artifact
    digests are unchanged by the UTF-16 ordering work.
    """
    for harness_rel, artifact_rel in (
        ("runs/meta-mcp-firewall/eval_gateway.py", META_ARTIFACT),
        ("runs/judge-consistency/judge_run.py", JUDGE_ARTIFACT),
    ):
        harness = verifier._load_harness(REPO, harness_rel)
        canonical = verifier.canonical_config_hash(harness.benchmark_config())
        assert harness.config_sha256() == canonical, harness_rel
        recorded = json.loads(
            (REPO / artifact_rel).read_text(encoding="utf-8"))["config_sha256"]
        assert recorded == canonical, artifact_rel


def test_canonical_config_hash_is_the_digest_of_the_canonical_bytes() -> None:
    config = {"seed": 42, "case_count": 3}
    digest = verifier.canonical_config_hash(config)
    expected = hashlib.sha256(
        b'{"case_count":3,"seed":42}').hexdigest()
    assert digest == expected


def test_a_config_outside_the_safe_integer_range_is_rejected() -> None:
    """RFC 8785 serializes numbers as ECMAScript doubles.

    An integer past 2**53-1 has no ECMAScript representation, so two
    conforming readers could disagree about its canonical bytes. The gate
    must refuse to hash it rather than emit a digest nobody else can
    reproduce.
    """
    with pytest.raises(verifier.CanonicalizationError):
        verifier.canonical_config_hash({"seed": 2 ** 53})
    with pytest.raises(verifier.CanonicalizationError):
        # 1e-7 sits below the decimal-notation band: ECMAScript prints
        # "1e-7" but Python prints "1e-07", so the bytes would diverge.
        verifier.canonical_config_hash({"seed": 1e-7})
    with pytest.raises(verifier.CanonicalizationError):
        # NaN and Infinity are ECMAScript extensions, not JSON numbers.
        verifier.canonical_config_hash({"seed": float("inf")})
    with pytest.raises(verifier.CanonicalizationError):
        verifier.canonical_config_hash({1: "non-string key"})


def test_an_unsafe_config_in_an_artifact_is_flagged(tmp_path: Path) -> None:
    """An artifact carrying an unhashable config is a finding."""
    root = _fake_repo(tmp_path / "fake")
    data = _load(root, META_ARTIFACT)
    data["config"] = dict(data["config"], huge=2 ** 60)
    _store(root, META_ARTIFACT, data)
    report = verifier.verify(root)
    assert "MALFORMED_CONFIG" in _codes(report, META_ARTIFACT), report["findings"]


# --- the gate -------------------------------------------------------------

def test_fake_repo_with_complete_metadata_passes(tmp_path: Path) -> None:
    """The happy path: all thirteen fake artifacts carry complete provenance."""
    root = _fake_repo(tmp_path / "fake")
    report = verifier.verify(root)
    assert report["findings"] == [], f"unexpected findings: {report['findings']}"
    assert report["artifacts"] == sorted([CITATION_ARTIFACT, GUARDRAIL_RAG_ARTIFACT,
                                          TTC_MEMORY_ARTIFACT, TTC_FIXTURE_ARTIFACT,
                                          META_ARTIFACT, JUDGE_ARTIFACT, MOE_ARTIFACT,
                                          CAPTURE_ARTIFACT, OTEL_ARTIFACT,
                                          JEPA_ARTIFACT,
                                          CONTEXT_CACHE_ARTIFACT, EVAL_COST_SAVINGS_ARTIFACT,
                                          PROMPT_CACHE_SAVINGS_ARTIFACT, MOBILE_390_ARTIFACT,
                                          VISUAL_QA_ARTIFACT])
    assert report["checked"] == 15


def test_stripped_seed_is_flagged(tmp_path: Path) -> None:
    """An artifact whose seed was stripped must be flagged, not ignored."""
    root = _fake_repo(tmp_path / "fake")
    data = _load(root, META_ARTIFACT)
    del data["seed"]
    _store(root, META_ARTIFACT, data)
    report = verifier.verify(root)
    assert "MISSING_SEED" in _codes(report, META_ARTIFACT), report["findings"]


def test_stripped_seed_policy_is_flagged(tmp_path: Path) -> None:
    root = _fake_repo(tmp_path / "fake")
    data = _load(root, JUDGE_ARTIFACT)
    del data["seed_policy"]
    _store(root, JUDGE_ARTIFACT, data)
    report = verifier.verify(root)
    assert "MISSING_SEED_POLICY" in _codes(report, JUDGE_ARTIFACT), report["findings"]


def test_stripped_config_is_flagged(tmp_path: Path) -> None:
    root = _fake_repo(tmp_path / "fake")
    data = _load(root, META_ARTIFACT)
    del data["config"]
    _store(root, META_ARTIFACT, data)
    report = verifier.verify(root)
    assert "MISSING_CONFIG" in _codes(report, META_ARTIFACT), report["findings"]


def test_stripped_config_hash_is_flagged(tmp_path: Path) -> None:
    """The headline case: an artifact with no config hash at all."""
    root = _fake_repo(tmp_path / "fake")
    data = _load(root, META_ARTIFACT)
    del data["config_sha256"]
    _store(root, META_ARTIFACT, data)
    report = verifier.verify(root)
    assert "MISSING_CONFIG_HASH" in _codes(report, META_ARTIFACT), report["findings"]


def test_wrong_seed_value_is_flagged(tmp_path: Path) -> None:
    root = _fake_repo(tmp_path / "fake")
    data = _load(root, META_ARTIFACT)
    data["seed"] = 7
    _store(root, META_ARTIFACT, data)
    report = verifier.verify(root)
    assert "SEED_MISMATCH" in _codes(report, META_ARTIFACT), report["findings"]


def test_non_numeric_seed_is_flagged(tmp_path: Path) -> None:
    root = _fake_repo(tmp_path / "fake")
    data = _load(root, META_ARTIFACT)
    data["seed"] = "42"
    _store(root, META_ARTIFACT, data)
    report = verifier.verify(root)
    assert "INVALID_SEED" in _codes(report, META_ARTIFACT), report["findings"]


def test_boolean_seed_is_not_accepted_as_an_integer(tmp_path: Path) -> None:
    """bool is a subclass of int in Python; a seed of True is not a seed."""
    root = _fake_repo(tmp_path / "fake")
    data = _load(root, META_ARTIFACT)
    data["seed"] = True
    _store(root, META_ARTIFACT, data)
    report = verifier.verify(root)
    assert "INVALID_SEED" in _codes(report, META_ARTIFACT), report["findings"]


def test_seed_must_be_null_for_an_unseeded_harness(tmp_path: Path) -> None:
    root = _fake_repo(tmp_path / "fake")
    data = _load(root, JUDGE_ARTIFACT)
    data["seed"] = 42
    _store(root, JUDGE_ARTIFACT, data)
    report = verifier.verify(root)
    assert "INVALID_SEED" in _codes(report, JUDGE_ARTIFACT), report["findings"]


def test_mutated_config_is_flagged(tmp_path: Path) -> None:
    """A config that no longer matches the harness is configuration drift."""
    root = _fake_repo(tmp_path / "fake")
    data = _load(root, META_ARTIFACT)
    data["config"] = dict(data["config"], case_count=4)
    data["config_sha256"] = _canon(data["config"])
    _store(root, META_ARTIFACT, data)
    report = verifier.verify(root)
    assert "CONFIG_DRIFT" in _codes(report, META_ARTIFACT), report["findings"]


def test_tampered_config_hash_is_flagged(tmp_path: Path) -> None:
    root = _fake_repo(tmp_path / "fake")
    data = _load(root, META_ARTIFACT)
    data["config_sha256"] = "0" * 64
    _store(root, META_ARTIFACT, data)
    report = verifier.verify(root)
    assert "CONFIG_HASH_MISMATCH" in _codes(report, META_ARTIFACT), report["findings"]


def test_malformed_config_hash_is_flagged(tmp_path: Path) -> None:
    root = _fake_repo(tmp_path / "fake")
    data = _load(root, META_ARTIFACT)
    data["config_sha256"] = "not-a-hash"
    _store(root, META_ARTIFACT, data)
    report = verifier.verify(root)
    assert "MALFORMED_CONFIG_HASH" in _codes(report, META_ARTIFACT), report["findings"]


def test_harness_with_non_canonical_hash_is_flagged(tmp_path: Path) -> None:
    """Non-vacuity: the verifier does not simply trust the harness hash."""
    root = _fake_repo(tmp_path / "fake")
    _write(root / "runs" / "meta-mcp-firewall" / "eval_gateway.py", BAD_HASH_HARNESS)
    report = verifier.verify(root)
    assert "HARNESS_HASH_MISMATCH" in _codes(report, META_ARTIFACT), report["findings"]


def test_harness_without_the_provenance_api_is_flagged(tmp_path: Path) -> None:
    root = _fake_repo(tmp_path / "fake")
    _write(root / "runs" / "meta-mcp-firewall" / "eval_gateway.py", NO_API_HARNESS)
    report = verifier.verify(root)
    assert "HARNESS_API_MISSING" in _codes(report, META_ARTIFACT), report["findings"]


def test_missing_harness_file_is_flagged(tmp_path: Path) -> None:
    root = _fake_repo(tmp_path / "fake")
    (root / "runs" / "meta-mcp-firewall" / "eval_gateway.py").unlink()
    report = verifier.verify(root)
    assert "HARNESS_IMPORT_FAILED" in _codes(report, META_ARTIFACT), report["findings"]


def test_unregistered_cache_artifact_is_flagged(tmp_path: Path) -> None:
    """A NEW prompt-cache artifact with no registered harness is a hole."""
    root = _fake_repo(tmp_path / "fake")
    _write(root / "runs" / "other-run" / "results.json", json.dumps({
        "seed": 42,
        "production_telemetry": {"cache_hits": 5},
    }, indent=2) + "\n")
    report = verifier.verify(root)
    assert "UNREGISTERED_CACHE_ARTIFACT" in _codes(report), report["findings"]


def test_repo_without_any_cache_artifact_is_flagged(tmp_path: Path) -> None:
    """Zero discovered artifacts is a broken gate, not a clean bill."""
    root = tmp_path / "empty"
    _write(root / "runs" / "quiet" / "results.json", json.dumps({"seed": 1}) + "\n")
    report = verifier.verify(root)
    assert "NO_CACHE_ARTIFACTS_FOUND" in _codes(report), report["findings"]


def test_malformed_artifact_json_is_flagged(tmp_path: Path) -> None:
    root = _fake_repo(tmp_path / "fake")
    _write(root / "runs" / "broken" / "results.json", "{not json")
    report = verifier.verify(root)
    assert "MALFORMED_ARTIFACT" in _codes(report), report["findings"]


def test_cli_exit_code_is_zero_for_a_clean_repo(tmp_path: Path) -> None:
    root = _fake_repo(tmp_path / "fake")
    proc = subprocess.run(
        [sys.executable, str(VERIFIER), "--root", str(root)],
        capture_output=True, text=True, timeout=120,
        cwd=str(tmp_path),
        env={"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"},
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_cli_exit_code_is_nonzero_when_metadata_is_stripped(tmp_path: Path) -> None:
    root = _fake_repo(tmp_path / "fake")
    data = _load(root, META_ARTIFACT)
    del data["config_sha256"]
    _store(root, META_ARTIFACT, data)
    proc = subprocess.run(
        [sys.executable, str(VERIFIER), "--root", str(root)],
        capture_output=True, text=True, timeout=120,
        cwd=str(tmp_path),
        env={"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"},
    )
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "MISSING_CONFIG_HASH" in proc.stdout + proc.stderr


def test_cli_json_output_is_machine_readable(tmp_path: Path) -> None:
    root = _fake_repo(tmp_path / "fake")
    proc = subprocess.run(
        [sys.executable, str(VERIFIER), "--root", str(root), "--json"],
        capture_output=True, text=True, timeout=120,
        cwd=str(tmp_path),
        env={"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"},
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["checked"] == 15
    assert payload["findings"] == []


# --- integration over the REAL committed artifacts ------------------------

def test_real_committed_artifacts_pass_the_gate() -> None:
    """The thirteen REAL prompt-cache artifacts carry complete provenance."""
    report = verifier.verify(REPO)
    assert report["findings"] == [], f"real artifacts failed the gate: {report['findings']}"
    assert report["checked"] == 15, report["artifacts"]
    assert META_ARTIFACT in report["artifacts"]
    assert JUDGE_ARTIFACT in report["artifacts"]
    assert MOE_ARTIFACT in report["artifacts"]
    assert CAPTURE_ARTIFACT in report["artifacts"]
    assert OTEL_ARTIFACT in report["artifacts"]
    assert JEPA_ARTIFACT in report["artifacts"]
    assert CITATION_ARTIFACT in report["artifacts"]
    assert GUARDRAIL_RAG_ARTIFACT in report["artifacts"]
    assert TTC_MEMORY_ARTIFACT in report["artifacts"]
    assert TTC_FIXTURE_ARTIFACT in report["artifacts"]


def test_real_artifacts_stripped_of_metadata_are_flagged(tmp_path: Path) -> None:
    """Non-vacuity on the REAL artifacts: strip the provenance, get red."""
    root = tmp_path / "real"
    for rel in (META_ARTIFACT, JUDGE_ARTIFACT):
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text((REPO / rel).read_text(encoding="utf-8"), encoding="utf-8")
        data = json.loads(dest.read_text(encoding="utf-8"))
        for key in ("seed", "seed_policy", "config", "config_sha256"):
            data.pop(key, None)
        dest.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    # The harnesses are imported from the fake repo, so they must be on
    # disk there too — copied byte-identically from the real repo.
    for rel in ("runs/meta-mcp-firewall/eval_gateway.py",
                "runs/judge-consistency/judge_run.py"):
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text((REPO / rel).read_text(encoding="utf-8"), encoding="utf-8")
    report = verifier.verify(root)
    codes = _codes(report)
    assert "MISSING_SEED" in codes, report["findings"]
    assert "MISSING_CONFIG" in codes, report["findings"]
    assert "MISSING_CONFIG_HASH" in codes, report["findings"]


def test_gate_creates_no_files_in_the_repository() -> None:
    """The CI tree-cleanliness gate depends on the verifier writing nothing."""
    before = sorted(p.as_posix() for p in REPO.rglob("__pycache__"))
    verifier.verify(REPO)
    after = sorted(p.as_posix() for p in REPO.rglob("__pycache__"))
    assert before == after, f"the verifier created bytecode caches: {set(after) - set(before)}"
