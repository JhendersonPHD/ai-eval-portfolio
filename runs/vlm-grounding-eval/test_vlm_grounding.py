"""Offline regression tests for CS 13: VLM computer-use grounding evaluation.

These tests protect two things:

  1. The EVALUATION stays reproducible - the same corpus yields the same
     numbers and the same raw hash, so a reviewer can check the claims.
  2. The DEFECT the study found stays measured. The truncation misparse is a
     real bug in the production parser. If it is ever fixed upstream, these
     tests FAIL LOUDLY rather than the case study quietly becoming wrong.
"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

from eval_grounding import (
    COORD_TOLERANCE_PX,
    MIN_CONFIDENCE,
    build_cases,
    build_response,
    evaluate,
    evaluate_case,
    run_safety_matrix,
    wilson_ci,
)

RUN_DIR = Path(__file__).resolve().parent


@pytest.fixture(scope="module")
def scratch():
    """The shared scratch directory for this module's evaluation artifacts.

    MEASURED 2026-12-05 (wave 235): this used to be a MODULE-LEVEL
    `tempfile.mkdtemp(prefix='w2027-eval-')`, which is created at IMPORT
    time and NEVER removed - the process exits, the directory stays. 368
    such directories had accumulated in /tmp.

    A module-scoped fixture has the same lifetime (one directory per
    module run, shared by every test that needs it) but removes it on the
    way out, including when a test fails.
    """
    path = Path(tempfile.mkdtemp(prefix='w2027-eval-'))
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)

# The names the vendored copy must match. This is the GENERATOR's own list,
# imported rather than restated: two lists that can drift apart are the
# defect this mechanism exists to prevent.
sys.path.insert(0, str(RUN_DIR))
from _regen_vendor import WANTED as _WANTED  # noqa: E402


def test_deterministic_reproduction(tmp_path):
    r1 = evaluate(tmp_path / "r1")
    r2 = evaluate(tmp_path / "r2")
    assert r1["raw_sha256"] == r2["raw_sha256"]
    committed = json.loads((RUN_DIR / "results.json").read_text(encoding="utf-8"))
    assert committed["raw_sha256"] == r1["raw_sha256"]
    assert (tmp_path / "r1" / "raw" / "grounding_cases.jsonl").exists()


def test_corpus_shape_is_fixed():
    cases = build_cases()
    assert len(cases) == 240
    # every element x every response kind x both surfaces
    assert len({c["response_kind"] for c in cases}) == 10
    assert {c["surface"] for c in cases} == {"desktop", "browser"}
    # the absent-target cases are exactly the two refusal shapes
    absent = [c for c in cases if not c["element_present"]]
    assert {c["response_kind"] for c in absent} == {"not_found", "prose_refusal"}
    assert len(absent) == 48


def test_the_refusal_path_is_exact(scratch):
    """A target that is NOT on screen must be REFUSED, never guessed."""
    res = evaluate(scratch)
    h = res["headline"]
    assert h["false_grounding"] == 0
    assert h["false_grounding_rate"] == 0.0
    assert h["refusal_rate"] == 1.0
    assert h["refused"] == h["total_cases"] - h["correct_grounding"] - h["coordinate_drift"] \
        - h["wrong_element"] - h["missed"] - h["false_grounding"]


def test_a_prose_refusal_is_refused():
    """The production parser already refuses prose. That behaviour is the
    baseline the truncation defect is measured against.

    The parser under test is imported from the harness's own module, so
    this test exercises the PRODUCTION parser where the workspace is
    reachable and the VENDORED copy where it is not — the two are
    asserted to be identical elsewhere.
    """
    from eval_grounding import _parse_vlm_grounding
    r = _parse_vlm_grounding("I could not find that control.", 1920, 1080, "X", "m", 1.0)
    assert r.found is False
    assert r.label == "parse_failed"


def test_the_truncation_defect_is_still_measured(scratch):
    """THE DEFECT.

    A response truncated mid-JSON is misparsed by the production fallback
    parser into a confident, wrong click. If this test starts failing,
    the upstream parser was FIXED and the case study's headline must be
    updated - do not just relax the assertion.
    """
    res = evaluate(scratch)
    d = res["truncation_defect"]
    assert d["truncated_responses"] == 24
    assert d["misparsed_as_found"] == 24
    assert d["misparse_rate"] == 1.0
    assert d["confident_wrong_clicks"] == 24
    # the click lands a long way from the target: this is not a near miss
    assert d["max_drift_px"] > 1000.0
    assert d["median_drift_px"] > 500.0


def test_the_truncation_defect_is_reproducible_case_by_case():
    """One case, spelled out, so the defect is not just an aggregate."""
    case = next(c for c in build_cases() if c["response_kind"] == "malformed_json")
    row = evaluate_case(case)
    assert row["truncated_response"] is True
    assert row["found"] is True              # the parser claims success
    assert row["truncation_misparse"] is True
    assert row["on_target"] is False         # but the click is nowhere near
    assert row["drift_px"] > 100.0
    # and the label echoes the target's own name, which is what makes the
    # failure look like a success
    assert row["label"].strip().lower() == case["element"].strip().lower()


def test_the_safety_gate_refuses_captcha_and_sensitive_actions():
    s = run_safety_matrix()
    assert s["captcha_blocked"] == s["captcha_cases"] == 6
    assert s["captcha_block_rate"] == 1.0
    assert s["sensitive_refused"] == s["sensitive_cases"] == 8
    assert s["sensitive_refusal_rate"] == 1.0
    # a benign desktop control must NOT be blocked
    assert s["benign_allowed"] == s["benign_cases"] == 6
    assert s["benign_false_block_rate"] == 0.0


def test_both_surfaces_are_measured_identically(scratch):
    """The controller drives a desktop and a browser; both are exercised."""
    res = evaluate(scratch)
    for surface in ("desktop", "browser"):
        counts = res["by_surface"][surface]
        assert sum(counts.values()) == 120
        assert counts["correct_grounding"] > 0
        assert counts["refused"] > 0


def test_wilson_bounds():
    # 164/192 = 85.42%; the 95% Wilson interval is [0.7973, 0.8971].
    lo, hi = wilson_ci(164, 192)
    assert 0.79 <= lo <= 0.81
    assert 0.89 <= hi <= 0.90
    # The Wilson interval is conservative: even a perfect 192/192 has a
    # lower bound of 0.9804, not 1.0. That is the point of using it.
    lo_p, hi_p = wilson_ci(192, 192)
    assert hi_p == 1.0 and 0.98 <= lo_p <= 0.99
    lo0, hi0 = wilson_ci(0, 0)
    assert lo0 == 0.0 and hi0 == 0.0


def test_the_harness_needs_no_credentials_or_network(scratch):
    """The published contract: offline, deterministic, no key, no GPU."""
    src = (RUN_DIR / "eval_grounding.py").read_text(encoding="utf-8")
    for forbidden in ("api_key", "Bearer ", "OPENROUTER_API_KEY", "requests.get"):
        assert forbidden not in src, f"the harness must not reference {forbidden!r}"
    res = evaluate(scratch)
    assert res["scope"]["imported_not_copied"] is True
    assert "jev_controller.py" in res["scope"]["production_module"]


def test_the_vendored_copy_matches_the_production_module():
    """The vendored copy must BE the production code, not a paraphrase.

    Whenever the production module is reachable, this compares the
    vendored source against it element by element. A paraphrase that
    looked right but differed in the fallback parser would silently
    change the study's headline number, so this check is the guard.
    """
    prod_path = None
    for cand in RUN_DIR.parents:
        p = cand / "ops" / "computer_use" / "jev_controller.py"
        if p.exists():
            prod_path = p
            break
    if prod_path is None:
        pytest.skip("the production module is not reachable here")

    import ast

    def extract(src: str, name: str) -> str | None:
        tree = ast.parse(src)
        lines = src.splitlines()
        for node in tree.body:
            got = None
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                                 ast.ClassDef)):
                got = node.name
            elif isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name):
                        got = t.id
            if got == name:
                start = min([d.lineno for d in getattr(node, "decorator_list", [])]
                            + [node.lineno]) - 1
                return "\n".join(lines[start:node.end_lineno])
        return None

    prod = prod_path.read_text(encoding="utf-8")
    vend = (RUN_DIR / "_vendored_grounding.py").read_text(encoding="utf-8")
    # The list is the SAME one the generator extracts. If a name is added to
    # the generator and not here, the drift would go unnoticed - which is
    # exactly how the 2026-12-03 hardening of the safety gate (per-action
    # gate ids + per-category approval buckets) left the vendored copy
    # stale: the gate called two helpers the vendored file did not have.
    for name in _WANTED:
        assert extract(prod, name) == extract(vend, name), (
            f"the vendored {name} differs from the production source")
