#!/usr/bin/env python3
"""Prompt-cache artifact reproducibility gate.

THE PROBLEM
-----------
Two committed benchmark artifacts report prompt-cache accounting: the
meta-MCP firewall run (cache hits / cache hit rate from a sanitized
gateway telemetry snapshot) and the judge-consistency run (cached prompt
tokens reported by the judge endpoint on every call). A reader who sees a
cache number in a published artifact cannot tell whether the artifact was
produced by a pinned configuration, or whether its provenance was stripped
by a later hand edit — and a stripped artifact reproduces nothing, it just
still looks like evidence.

THE CONTRACT
------------
Every prompt-cache artifact must record, at the top level:

    seed           the RNG seed of the run (null when the run is unseeded)
    seed_policy    how that seed was chosen
    config         the benchmark configuration the run used
    config_sha256  the SHA-256 of that configuration

and this gate RE-DERIVES all four from the harness that produced the
artifact, then compares. The harness is the source of truth: the artifact
is evidence of a run, and the harness is the runnable definition of that
run. So the gate is a real cross-check, not a restatement of the
artifact's own claims.

The canonical configuration hash is

    sha256(canonical_json(config).encode("utf-8"))

where canonical_json is RFC 8785 (JSON Canonicalization Scheme) over the
subset benchmark configurations are allowed to use: strings, integers
inside the I-JSON safe range, booleans, null, arrays, and objects with
string keys. Numbers outside the safe range are rejected (MALFORMED_
CONFIG) rather than hashed, because ECMAScript's number serialization —
which RFC 8785 mandates — differs from Python's for some magnitudes, so
such a config would not hash identically under a conforming reader.

RFC 8785 s3.2.3 also fixes HOW properties are ordered: by the UTF-16
code units of the property name, not by Unicode code points. Python's
`json.dumps(sort_keys=True)` sorts by code point, which disagrees with
RFC 8785 for any property name outside the BMP (a name holding an
astral character sorts AFTER a higher BMP name under code points, but
BEFORE it under UTF-16 code units). This gate therefore orders
properties itself, by UTF-16 code unit, and lets the JSON encoder
preserve that order.

A harness whose own `config_sha256()` disagrees with that canonical form
is itself a finding (HARNESS_HASH_MISMATCH) — the gate recomputes rather
than trusting.

OFFLINE BY CONSTRUCTION
------------------------
stdlib only, no subprocess, no network. The harnesses are imported in
process (bytecode writing disabled so the CI tree stays clean) and only
their module-level constants and pure functions are used. Nothing here
runs a benchmark; it only reads the committed artifacts and asks the
harnesses what they would have written.

EXIT CODES
----------
    0  every prompt-cache artifact carries matching provenance
    1  at least one finding
    2  usage error
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

# The prompt-cache artifacts, and the harness that produced each one.
# A NEW prompt-cache artifact MUST be registered here: an unregistered one
# is a hole in the reproducibility claim, not a nuisance.
CACHE_ARTIFACT_REGISTRY: dict[str, str] = {
    "runs/meta-mcp-firewall/results.json": "runs/meta-mcp-firewall/eval_gateway.py",
    "runs/judge-consistency/results.json": "runs/judge-consistency/judge_run.py",
    "runs/moe-kv-slo-eval/results.json": "runs/moe-kv-slo-eval/moe_kv_slo_profiler.py",
    "runs/moe-kv-slo-eval/telemetry/live-capture-2026-12-18.json": "runs/moe-kv-slo-eval/capture_live_telemetry.py",
    "runs/otel-genai-trace-eval/results.json": "runs/otel-genai-trace-eval/otel_span_profiler.py",
    "runs/jepa-real-weights-eval/results.json": "runs/jepa-real-weights-eval/run_jepa_real_eval.py",
    "runs/citation-entailment-pareto/results.json": "runs/citation-entailment-pareto/citation_entailment_bench.py",
    "runs/adversarial-guardrail-rag-eval/results.json": "runs/adversarial-guardrail-rag-eval/guardrail_rag_bench.py",
    "runs/test-time-compute-memory-eval/results.json": "runs/test-time-compute-memory-eval/ttc_memory_bench.py",
    "runs/test-time-compute-memory-eval/ci_replay_fixture.json": "runs/test-time-compute-memory-eval/ttc_memory_bench.py",
    "runs/context-cache-explorer/results.json": "tools/context_cache_explorer.py",
    "runs/eval-cost-savings-card/results.json": "tools/eval_cost_savings_card_html.py",
    "runs/prompt-cache-savings-card/result.json": "tools/prompt_cache_savings_card.py",
    "runs/mobile-390-playwright/results.json": "tools/mobile_390_playwright.py",
    "runs/visual-qa-playwright/results.json": "tools/visual_qa_playwright.py",
}

# The metadata every registered artifact must carry.
REQUIRED_METADATA_FIELDS: tuple[str, ...] = (
    "seed", "seed_policy", "config", "config_sha256",
)

# The harness API this gate needs in order to re-derive the metadata.
HARNESS_API: tuple[str, ...] = (
    "SEED", "SEED_POLICY", "ARTIFACT_METADATA_FIELDS",
    "benchmark_config", "config_sha256",
)

# Any JSON key that mentions "cache" marks an artifact as reporting
# prompt-cache accounting, and therefore as subject to this gate.
CACHE_MARKER_SUBSTRING = "cache"

# Finding codes. Stable strings: CI logs and lane reports cite them.
MISSING_ARTIFACT = "MISSING_ARTIFACT"
MALFORMED_ARTIFACT = "MALFORMED_ARTIFACT"
HARNESS_IMPORT_FAILED = "HARNESS_IMPORT_FAILED"
HARNESS_API_MISSING = "HARNESS_API_MISSING"
HARNESS_HASH_MISMATCH = "HARNESS_HASH_MISMATCH"
MISSING_SEED = "MISSING_SEED"
INVALID_SEED = "INVALID_SEED"
SEED_MISMATCH = "SEED_MISMATCH"
MISSING_SEED_POLICY = "MISSING_SEED_POLICY"
SEED_POLICY_MISMATCH = "SEED_POLICY_MISMATCH"
MISSING_CONFIG = "MISSING_CONFIG"
MALFORMED_CONFIG = "MALFORMED_CONFIG"
CONFIG_DRIFT = "CONFIG_DRIFT"
MISSING_CONFIG_HASH = "MISSING_CONFIG_HASH"
MALFORMED_CONFIG_HASH = "MALFORMED_CONFIG_HASH"
CONFIG_HASH_MISMATCH = "CONFIG_HASH_MISMATCH"
UNREGISTERED_CACHE_ARTIFACT = "UNREGISTERED_CACHE_ARTIFACT"
NO_CACHE_ARTIFACTS_FOUND = "NO_CACHE_ARTIFACTS_FOUND"

_HEX = frozenset("0123456789abcdef")

# RFC 7493 (I-JSON) safe integer range. RFC 8785 serializes numbers the
# way ECMAScript does — as IEEE-754 doubles — so an integer outside this
# range cannot be canonicalized identically by Python and by a conforming
# reader. Such a config is rejected rather than hashed.
MAX_SAFE_INTEGER = 2 ** 53 - 1


class CanonicalizationError(ValueError):
    """A configuration cannot be canonicalized unambiguously."""


def canonical_json(value: Any) -> str:
    """Serialize `value` in RFC 8785 canonical form.

    RFC 8785 (JSON Canonicalization Scheme) requires: no insignificant
    whitespace, object properties sorted, strings emitted as raw UTF-8
    rather than \\uXXXX-escaped, and numbers serialized per ECMAScript.
    For the value types a benchmark configuration is allowed to hold
    (strings, safe-range integers, finite floats, booleans, null, arrays,
    and objects with string keys), Python's json module produces the RFC
    8785 bytes — with two exceptions checked here: numbers outside the
    I-JSON safe range, and floats whose ECMAScript serialization Python
    does not reproduce (integral floats, which ECMAScript prints without
    the trailing ".0", are normalized to int; fractional floats must lie
    in the decimal-notation band where both forms agree).

    The property ORDER is the exception Python does NOT get right.
    RFC 8785 s3.2.3 orders property names by their UTF-16 code units;
    `json.dumps(sort_keys=True)` orders them by Unicode code points.
    The two agree for names in the BMP but disagree as soon as a name
    holds an astral character: take U+1F600 (grinning face) and U+FB33
    (Hebrew letter dalet with dagesh). Under code points U+1F600 sorts
    AFTER U+FB33; under UTF-16 code units its surrogate pair D83D DE00
    sorts BEFORE FB33. So the property order is computed here, by UTF-16
    code unit, and the JSON encoder is told to preserve that order.

    Raises CanonicalizationError for anything outside the allowed subset,
    so an unhashable configuration is a finding rather than a silently
    divergent digest.
    """
    _check_canonicalizable(value)
    return json.dumps(
        _canonical_order(value),
        sort_keys=False, separators=(",", ":"), ensure_ascii=False)


def _canonical_order(value: Any) -> Any:
    """Rebuild `value` with object properties in RFC 8785 s3.2.3 order.

    Property names are compared as arrays of UTF-16 code units, which
    for a Python string is exactly `key.encode("utf-16-be")`: the
    big-endian byte order of the UTF-16 encoding is the numeric order of
    the code units. A name that is not encodable as UTF-16 (a lone
    surrogate) is invalid Unicode and is rejected rather than guessed
    at — RFC 8785 s3.2.2 requires a conforming implementation to
    terminate with an error on such data.
    """
    if isinstance(value, dict):
        ordered = sorted(value.items(), key=lambda kv: _utf16_sort_key(kv[0]))
        return {k: _canonical_order(v) for k, v in ordered}
    if isinstance(value, list):
        return [_canonical_order(item) for item in value]
    if isinstance(value, float) and value.is_integer():
        # RFC 8785 s3.2.3 serializes numbers per ECMAScript: 3000.0 is
        # the number 3000 and prints as "3000". Python's json module
        # would print "3000.0", so integral floats normalize to int,
        # which serializes identically to ECMAScript Number::toString.
        return int(value)
    return value


def _utf16_sort_key(name: str) -> bytes:
    """The UTF-16 code units of a property name, as a sort key."""
    try:
        return name.encode("utf-16-be")
    except UnicodeEncodeError as exc:
        raise CanonicalizationError(
            f"object key {name!r} is not valid Unicode and cannot be "
            f"canonicalized: {exc}") from exc


def _check_canonicalizable(value: Any) -> None:
    if value is None or isinstance(value, bool):
        return
    if isinstance(value, str):
        _check_encodable(value)
        return
    if isinstance(value, int):
        if abs(value) > MAX_SAFE_INTEGER:
            raise CanonicalizationError(
                f"integer {value} is outside the I-JSON safe range "
                f"(±{MAX_SAFE_INTEGER}); it cannot be canonicalized to a "
                f"digest every RFC 8785 reader reproduces")
        return
    if isinstance(value, float):
        if not abs(value) < float("inf"):
            raise CanonicalizationError(
                f"float {value!r} is not finite; RFC 8785 admits NaN and "
                f"Infinity only through ECMAScript extensions, not as "
                f"JSON numbers")
        if value.is_integer():
            if abs(value) > MAX_SAFE_INTEGER:
                raise CanonicalizationError(
                    f"integer-valued float {value!r} normalizes to an "
                    f"integer outside the I-JSON safe range "
                    f"(±{MAX_SAFE_INTEGER})")
            return
        if not 1e-4 <= abs(value) < 1e21:
            raise CanonicalizationError(
                f"float {value!r} is outside [1e-4, 1e21): Python's json "
                f"module prints magnitudes below 1e-4 in exponential "
                f"notation (\"1e-05\") where ECMAScript prints \"0.00001\", "
                f"and below 1e-6 the exponent padding differs "
                f"(\"1e-07\" vs \"1e-7\"), so the bytes would diverge")
        return
    if isinstance(value, list):
        for item in value:
            _check_canonicalizable(item)
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise CanonicalizationError(
                    f"object key {key!r} is not a string; RFC 8785 requires "
                    f"string property names")
            _check_encodable(key)
            _check_canonicalizable(item)
        return
    raise CanonicalizationError(
        f"value of type {type(value).__name__} is not allowed in a "
        f"benchmark configuration")


def _check_encodable(text: str) -> None:
    """Reject text that is not valid Unicode.

    A lone surrogate (e.g. U+D83D with no pair) cannot be encoded as
    UTF-8, and RFC 8785 s3.2.2 requires a conforming implementation to
    terminate with an error on such data rather than emit bytes that no
    other reader reproduces.
    """
    try:
        text.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise CanonicalizationError(
            f"text {text!r} is not valid Unicode (lone surrogate) and "
            f"cannot be canonicalized: {exc}") from exc


def canonical_config_hash(config: dict[str, Any]) -> str:
    """The canonical SHA-256 of a benchmark configuration.

    Raises CanonicalizationError if the configuration is outside the
    subset that canonicalizes unambiguously.
    """
    payload = canonical_json(config)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _finding(code: str, artifact: str, message: str) -> dict[str, str]:
    return {"code": code, "artifact": artifact, "message": message}


def _is_hex64(value: Any) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(ch in _HEX for ch in value)
    )


def _load_harness(root: Path, rel: str) -> Any:
    """Import a harness module in process, without writing bytecode.

    The module is registered in sys.modules BEFORE execution because the
    harnesses use dataclasses, whose string annotations resolve through
    sys.modules at class-creation time.
    """
    path = root / rel
    if not path.is_file():
        raise FileNotFoundError(f"harness not found: {rel}")
    digest = hashlib.sha256(rel.encode("utf-8")).hexdigest()[:16]
    mod_name = f"_prompt_cache_repro_harness_{digest}"
    spec = importlib.util.spec_from_file_location(mod_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load harness: {rel}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def _has_cache_marker(obj: Any) -> bool:
    """Does this JSON document report prompt-cache accounting anywhere?"""
    if isinstance(obj, dict):
        for key, value in obj.items():
            if isinstance(key, str) and CACHE_MARKER_SUBSTRING in key.lower():
                if not key.lower().endswith(".html"):
                    return True
            if _has_cache_marker(value):
                return True
    elif isinstance(obj, list):
        return any(_has_cache_marker(v) for v in obj)
    return False


def _discover_cache_artifacts(root: Path) -> tuple[list[str], list[dict[str, str]]]:
    """Every runs/**/*.json that reports prompt-cache accounting.

    Returns (relative paths, malformed findings). The scan is deliberately
    broader than the registry: a NEW prompt-cache artifact that nobody
    registered has to be visible here, otherwise the registry would be the
    only thing deciding which artifacts need provenance.
    """
    found: list[str] = []
    malformed: list[dict[str, str]] = []
    runs_dir = root / "runs"
    if not runs_dir.is_dir():
        return found, malformed
    for path in sorted(runs_dir.rglob("*.json")):
        rel = path.relative_to(root).as_posix()
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError) as exc:
            malformed.append(_finding(
                MALFORMED_ARTIFACT, rel,
                f"artifact is not readable JSON: {exc}"))
            continue
        if _has_cache_marker(doc):
            found.append(rel)
    return found, malformed


def _check_artifact(root: Path, rel: str, harness_rel: str) -> list[dict[str, str]]:
    """Re-derive the provenance of one artifact from its harness."""
    findings: list[dict[str, str]] = []
    art_path = root / rel
    if not art_path.is_file():
        return [_finding(MISSING_ARTIFACT, rel,
                         f"registered prompt-cache artifact is missing: {rel}")]

    try:
        artifact = json.loads(art_path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        return [_finding(MALFORMED_ARTIFACT, rel,
                         f"artifact is not readable JSON: {exc}")]
    if not isinstance(artifact, dict):
        return [_finding(MALFORMED_ARTIFACT, rel,
                         "artifact is not a JSON object")]

    try:
        harness = _load_harness(root, harness_rel)
    except Exception as exc:  # noqa: BLE001 — any import failure is a finding
        return [_finding(HARNESS_IMPORT_FAILED, rel,
                         f"could not import harness {harness_rel}: {exc}")]

    missing_api = [name for name in HARNESS_API if not hasattr(harness, name)]
    if missing_api:
        return [_finding(
            HARNESS_API_MISSING, rel,
            f"harness {harness_rel} does not expose: {', '.join(missing_api)}")]

    harness_seed = harness.SEED
    harness_policy = harness.SEED_POLICY

    # --- the harness must hash the canonical way -----------------------
    try:
        harness_config = harness.benchmark_config()
        harness_hash = harness.config_sha256()
    except Exception as exc:  # noqa: BLE001
        return [_finding(HARNESS_API_MISSING, rel,
                         f"harness {harness_rel} provenance call failed: {exc}")]
    if not isinstance(harness_config, dict):
        return [_finding(HARNESS_API_MISSING, rel,
                         f"harness {harness_rel} benchmark_config() is not a mapping")]
    canonical: str | None
    try:
        canonical = canonical_config_hash(harness_config)
    except CanonicalizationError as exc:
        return [_finding(
            MALFORMED_CONFIG, rel,
            f"harness {harness_rel} configuration cannot be canonicalized: {exc}")]
    if harness_hash != canonical:
        findings.append(_finding(
            HARNESS_HASH_MISMATCH, rel,
            f"harness {harness_rel} config_sha256() is {harness_hash} but the "
            f"canonical hash of its own config is {canonical}"))

    # --- seed -----------------------------------------------------------
    if "seed" not in artifact:
        findings.append(_finding(MISSING_SEED, rel,
                                 "artifact records no seed"))
    else:
        seed = artifact["seed"]
        if harness_seed is None:
            if seed is not None:
                findings.append(_finding(
                    INVALID_SEED, rel,
                    f"harness {harness_rel} is unseeded, so the artifact seed "
                    f"must be null, not {seed!r}"))
        elif isinstance(seed, bool) or not isinstance(seed, int):
            findings.append(_finding(
                INVALID_SEED, rel,
                f"artifact seed must be an integer, got {seed!r}"))
        elif seed != harness_seed:
            findings.append(_finding(
                SEED_MISMATCH, rel,
                f"artifact seed {seed} does not match the harness seed {harness_seed}"))

    # --- seed policy ----------------------------------------------------
    if "seed_policy" not in artifact:
        findings.append(_finding(MISSING_SEED_POLICY, rel,
                                 "artifact records no seed policy"))
    elif artifact["seed_policy"] != harness_policy:
        findings.append(_finding(
            SEED_POLICY_MISMATCH, rel,
            f"artifact seed policy {artifact['seed_policy']!r} does not match "
            f"the harness policy {harness_policy!r}"))

    # --- config ---------------------------------------------------------
    if "config" not in artifact:
        findings.append(_finding(MISSING_CONFIG, rel,
                                 "artifact records no benchmark configuration"))
        artifact_config = None
    else:
        artifact_config = artifact["config"]
        if not isinstance(artifact_config, dict):
            findings.append(_finding(
                MALFORMED_CONFIG, rel,
                f"artifact config is not a mapping: {type(artifact_config).__name__}"))
            artifact_config = None
        elif artifact_config != harness_config:
            findings.append(_finding(
                CONFIG_DRIFT, rel,
                "artifact configuration does not match the harness configuration"))

    # --- config hash ----------------------------------------------------
    if "config_sha256" not in artifact:
        findings.append(_finding(MISSING_CONFIG_HASH, rel,
                                 "artifact records no configuration hash"))
    else:
        recorded = artifact["config_sha256"]
        if not _is_hex64(recorded):
            findings.append(_finding(
                MALFORMED_CONFIG_HASH, rel,
                f"config hash is not a 64-character lowercase hex digest: {recorded!r}"))
        elif recorded != canonical:
            findings.append(_finding(
                CONFIG_HASH_MISMATCH, rel,
                f"config hash {recorded} does not match the canonical hash "
                f"of the harness configuration {canonical}"))
        elif artifact_config is not None:
            # The artifact's recorded hash must also be the hash of the
            # artifact's OWN configuration: a hand-edited config with a
            # stale hash is caught even if the config still matches the
            # harness by other means.
            try:
                own = canonical_config_hash(artifact_config)
            except CanonicalizationError as exc:
                findings.append(_finding(
                    MALFORMED_CONFIG, rel,
                    f"artifact configuration cannot be canonicalized: {exc}"))
            else:
                if recorded != own:
                    findings.append(_finding(
                        CONFIG_HASH_MISMATCH, rel,
                        "config hash does not match the hash of the artifact's "
                        "own configuration"))

    return findings


def verify(root: Path) -> dict[str, Any]:
    """Run the gate over `root` and return the report."""
    root = Path(root)
    findings: list[dict[str, str]] = []

    discovered, malformed = _discover_cache_artifacts(root)
    findings.extend(malformed)

    registered = set(CACHE_ARTIFACT_REGISTRY)
    for rel in discovered:
        if rel not in registered:
            findings.append(_finding(
                UNREGISTERED_CACHE_ARTIFACT, rel,
                f"{rel} reports prompt-cache accounting but no harness is "
                f"registered for it"))

    if not discovered:
        findings.append(_finding(
            NO_CACHE_ARTIFACTS_FOUND, "",
            "no artifact under runs/ reports prompt-cache accounting — the "
            "gate would be checking nothing"))

    checked: list[str] = []
    for rel in sorted(registered):
        harness_rel = CACHE_ARTIFACT_REGISTRY[rel]
        checked.append(rel)
        findings.extend(_check_artifact(root, rel, harness_rel))

    return {
        "root": str(root),
        "checked": len(checked),
        "artifacts": checked,
        "findings": findings,
        "ok": not findings,
    }


def _format_report(report: dict[str, Any]) -> str:
    lines = []
    status = "OK" if report["ok"] else "FAIL"
    lines.append(
        f"{status}: prompt-cache artifact reproducibility — "
        f"{report['checked']} artifact(s) checked")
    for finding in report["findings"]:
        where = finding["artifact"] or "(gate)"
        lines.append(f"  [{finding['code']}] {where}: {finding['message']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify that every prompt-cache benchmark artifact "
                    "records its seed and configuration hash.")
    parser.add_argument(
        "--root", default=str(Path(__file__).resolve().parent),
        help="repository root to check (default: this script's directory)")
    parser.add_argument(
        "--json", action="store_true",
        help="emit the report as JSON instead of text")
    args = parser.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 2

    report = verify(root)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(_format_report(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
