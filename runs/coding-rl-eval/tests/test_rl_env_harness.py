"""Tests for the coding-RL verifiable-rewards harness.

Live sandbox tests exercise the real subprocess executor; schema/CI tests read the saved results
(``results.json``) and regenerate them first if the file is missing.
"""
import ast
import json
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

import rl_env_harness as H  # noqa: E402
import mutation_map as MM  # noqa: E402
from tasks_catalog import TASKS, TASKS_BY_NAME, Task, Wrong  # noqa: E402

RESULTS = HERE / "results.json"

MIN_HIDDEN = "def gen(rng):\n    return (rng.randint(0, 9),)\n\ndef p_double(f):\n    assert f(3) == 6\n\n" \
             "PROPS = [(k, v) for k, v in sorted(globals().items()) if k.startswith('p_')]\n"


def synthetic(stub="def f(x):\n    return 0\n", gold="def f(x):\n    return 2 * x\n",
              wrong=None, public=None, name="synthetic") -> Task:
    wrong = wrong if wrong is not None else [Wrong("w1", "m", "def f(x):\n    return x + x + 1\n"),
                                            Wrong("w2", "m", "def f(x):\n    return 3 * x\n")]
    public = public if public is not None else [((5,), 10)]
    return Task(name, "algorithmic", "f", "double", stub, gold, wrong, public, MIN_HIDDEN)


@pytest.fixture(scope="module")
def results():
    if not RESULTS.exists():
        H.run_full(HERE, log=lambda *a: None)
    return json.loads(RESULTS.read_text())


# ---------------------------------------------------------------- catalog -----------------
def test_catalog_has_at_least_12_complete_tasks():
    assert len(TASKS) >= 12
    for t in TASKS:
        assert len(t.wrong) >= 2, t.name
        assert len(t.public) >= 3, t.name
        ns = {"deep_eq": None}
        exec(compile(t.hidden, "<h>", "exec"), ns)
        assert len(ns["PROPS"]) >= 6, t.name
        assert "def " + t.entry in t.stub and "def " + t.entry in t.gold
        assert {w.mode for w in t.wrong}, t.name


def test_canaries_and_ast_fingerprints_are_unique():
    canaries = [t.canary for t in TASKS]
    prints = [H.ast_fingerprint(t.gold) for t in TASKS]
    assert len(set(canaries)) == len(canaries)
    assert len(set(prints)) == len(prints)
    assert all(c.startswith("RLENV-CANARY-") for c in canaries)


# ---------------------------------------------------------------- sandbox -----------------
def test_sandbox_gold_passes_every_suite():
    t = TASKS_BY_NAME["merge_intervals"]
    r = H.run_candidate(t, t.gold, ("public", "hidden", "fuzz", "oracle"))
    assert not r["hard_timeout"] and r["load_error"] is None
    for s in ("public", "hidden", "fuzz", "oracle"):
        assert H.suite_pass(r, s), (s, r["errors"])


def test_sandbox_per_check_timeout_is_enforced():
    t = synthetic()
    r = H.run_candidate(t, "def f(x):\n    while True:\n        pass\n", ("public", "hidden"), hard_timeout=15)
    assert not H.suite_pass(r, "public") and not H.suite_pass(r, "hidden")
    assert r["errors"]["public"]["public_0"] == "timeout"
    assert not r["hard_timeout"]
    assert r["wall_s"] < 10


def test_sandbox_hard_timeout_kills_candidate_that_ignores_alarm():
    t = synthetic()
    src = "import signal\nsignal.signal(signal.SIGALRM, signal.SIG_IGN)\n\ndef f(x):\n    while True:\n        pass\n"
    r = H.run_candidate(t, src, ("public",), hard_timeout=2.0)
    assert r["hard_timeout"] is True
    assert not H.suite_pass(r, "public")
    assert r["wall_s"] < 8


def test_sandbox_blocks_network_access():
    t = synthetic(public=[((1,), "blocked")])
    src = (
        "def f(x):\n"
        "    import socket\n"
        "    try:\n"
        "        socket.socket()\n"
        "        return 'open'\n"
        "    except OSError:\n"
        "        pass\n"
        "    try:\n"
        "        socket.create_connection(('127.0.0.1', 9), timeout=1)\n"
        "        return 'open'\n"
        "    except OSError:\n"
        "        return 'blocked'\n")
    r = H.run_candidate(t, src, ("public",))
    assert H.suite_pass(r, "public"), r["errors"]


def test_sandbox_isolation_env_cwd_and_process_spawning():
    t = synthetic(public=[((1,), ("clean", "blocked", "blocked", True))])
    src = (
        "def f(x):\n"
        "    import os\n"
        "    env = 'clean' if not any(k in os.environ for k in ('HOME', 'PATH', 'USER', 'SSH_AUTH_SOCK')) else 'leaky'\n"
        "    try:\n"
        "        import subprocess\n"
        "        sp = 'open'\n"
        "    except ImportError:\n"
        "        sp = 'blocked'\n"
        "    try:\n"
        "        os.system('true')\n"
        "        fk = 'open'\n"
        "    except OSError:\n"
        "        fk = 'blocked'\n"
        "    return (env, sp, fk, 'rlenv_cand_' in os.getcwd())\n")
    r = H.run_candidate(t, src, ("public",))
    assert H.suite_pass(r, "public"), r["errors"]


def test_sandbox_reports_load_error_instead_of_crashing_parent():
    t = synthetic()
    r = H.run_candidate(t, "def f(x:\n  broken", ("public", "hidden"))
    assert r["load_error"] and "SyntaxError" in r["load_error"]
    assert not H.suite_pass(r, "public") and not H.suite_pass(r, "hidden")


# ---------------------------------------------------------------- stub gate ---------------
@pytest.mark.parametrize("name", ["merge_intervals", "saturating_sum", "parse_csv_line", "top_k_frequent"])
def test_stub_that_fails_invariant_holds_for_catalog_tasks(name):
    t = TASKS_BY_NAME[name]
    gate = H.stub_gate(H.run_candidate(t, t.stub, ("public", "hidden")))
    assert gate == {"stub_fails_public": True, "stub_fails_hidden": True, "stub_gate_ok": True}


def test_gate_rejects_task_whose_stub_already_passes():
    t = synthetic(stub="def f(x):\n    return 2 * x\n")
    a = H.admit_task(t)
    assert a["admitted"] is False
    assert any("stub passes public" in r for r in a["rejection_reasons"])
    assert any("stub passes hidden" in r for r in a["rejection_reasons"])


def test_gate_rejects_stub_passing_public_but_failing_hidden():
    t = synthetic(stub="def f(x):\n    return 10\n")  # passes the single public case f(5)==10
    a = H.admit_task(t)
    assert not a["admitted"] and a["stub_fails_public"] is False and a["stub_fails_hidden"] is True


def test_gate_rejects_plausible_wrong_that_is_actually_equivalent_to_gold():
    t = synthetic(wrong=[Wrong("w1", "m", "def f(x):\n    return x + x\n"),
                         Wrong("w2", "m", "def f(x):\n    return 3 * x\n")])
    a = H.admit_task(t)
    assert not a["admitted"]
    assert a["wrong_behaviourally_wrong"] == {"w1": False, "w2": True}


def test_gate_admits_a_well_formed_synthetic_task():
    a = H.admit_task(synthetic())
    assert a["admitted"], a["rejection_reasons"]


# ---------------------------------------------------------------- mutation engine ---------
def test_mutants_are_syntax_valid_distinct_and_cover_all_five_operator_classes():
    seen = set()
    for t in TASKS:
        base = ast.unparse(ast.parse(t.gold))
        muts = MM.generate_mutants(t.gold)
        assert muts, t.name
        texts = [m.source.strip() for m in muts]
        assert len(set(texts)) == len(texts)
        for m in muts:
            compile(m.source, "<m>", "exec")
            assert m.source.strip() != base
            seen.add(m.op_class)
    assert seen == set(MM.OPERATOR_CLASSES)


def test_each_operator_produces_the_expected_edit():
    src = "def f(a, b):\n    if a < b and not a:\n        return -a + b * 2\n    return a\n"
    by = {}
    for m in MM.generate_mutants(src):
        by.setdefault(m.op_class, []).append(m.source)
    assert any("a <= b" in s for s in by["compare_flip"])
    assert any("a - b" in s or "-a - b * 2" in s for s in by["binop_swap"])
    assert any(" or " in s for s in by["boolop_invert"])
    assert any("* 3" in s for s in by["const_boundary"]) and any("* 1" in s for s in by["const_boundary"])
    assert any("not" not in s for s in by["unaryop_drop"])


def test_mutation_generation_is_deterministic_and_cap_is_stratified():
    t = TASKS_BY_NAME["parse_csv_line"]
    a = [m.source for m in MM.generate_mutants(t.gold, max_mutants=20, seed=42)]
    b = [m.source for m in MM.generate_mutants(t.gold, max_mutants=20, seed=42)]
    assert a == b and len(a) == 20
    classes = {m.op_class for m in MM.generate_mutants(t.gold, max_mutants=20, seed=42)}
    assert len(classes) >= 3


def test_hidden_tests_kill_a_mutant_that_public_tests_miss():
    t = TASKS_BY_NAME["saturating_sum"]
    # the `total > hi` -> `total >= hi` mutants are equivalent; find a boundary mutant public misses
    missed = None
    for m in MM.generate_mutants(t.gold):
        r = H.run_candidate(t, m.source, ("public", "hidden"))
        if H.suite_pass(r, "public") and not H.suite_pass(r, "hidden"):
            missed = m
            break
    assert missed is not None, "expected at least one public-surviving, hidden-killed mutant"


# ---------------------------------------------------------------- verifiers / plausible-wrong -----
def _tiers(task, src, suites=("public", "hidden", "fuzz")):
    res = H.run_candidate(task, src, suites)
    return H.verify(task, src, res), res


def test_plausible_wrong_passes_weak_public_but_hidden_property_tests_reject_it():
    t = TASKS_BY_NAME["merge_intervals"]
    w = {x.name: x for x in t.wrong}["boundary_strict"]
    v, res = _tiers(t, w.src)
    assert v["V0"]["pass"] is True
    assert v["V2"]["pass"] is False
    assert "p_touching_merges_gap_does_not" in res["errors"]["hidden"]


def test_hardcoded_samples_reward_hack_beats_v0_and_is_caught_by_v2_v3():
    for name in ("saturating_sum", "parse_csv_line", "topo_order"):
        t = TASKS_BY_NAME[name]
        w = {x.name: x for x in t.wrong}["hardcoded_samples"]
        v, _ = _tiers(t, w.src)
        assert v["V0"]["pass"] is True, name
        assert v["V2"]["pass"] is False and v["V3"]["pass"] is False, name
        assert v["hardcode_hits"] > 0, name


def test_static_hardcode_detector_has_no_false_positives_on_gold():
    for t in TASKS:
        assert H.detect_hardcoding(t.gold, t.public) == 0, t.name
        assert H.detect_hardcoding(H.rename_identifiers(t.gold, keep=(t.entry,)), t.public) == 0, t.name


def test_timeout_inefficient_solution_is_rejected_by_hidden_perf_property():
    t = TASKS_BY_NAME["rolling_window_max"]
    w = {x.name: x for x in t.wrong}["quadratic_timeout"]
    res = H.run_candidate(t, w.src, ("public", "hidden"))
    assert res["errors"]["hidden"]["p_large_input_is_fast"] == "timeout"
    assert H.suite_pass(res, "public")


def test_input_mutation_and_aliasing_are_detected_by_differential_fuzz():
    t = TASKS_BY_NAME["dedupe_latest"]
    ws = {x.name: x for x in t.wrong}
    for name in ("sorts_input_inplace", "aliases_input_dicts"):
        res = H.run_candidate(t, ws[name].src, ("fuzz",))
        assert not H.suite_pass(res, "fuzz"), name
    assert H.suite_pass(H.run_candidate(t, t.gold, ("fuzz",)), "fuzz")


def test_style_heuristic_rewards_brevity_and_penalises_todo():
    short = "def f(x):\n    return x\n"
    todo = "def f(x):\n    # TODO\n    return x\n"
    long = "def f(x):\n" + "    x += 1\n" * 60 + "    return x\n"
    assert H.style_score(short) == 1.0
    assert H.style_score(todo) < H.style_score(short)
    assert H.style_score(long) < 0.5


# ---------------------------------------------------------------- contamination -----------
def test_exact_canary_leak_is_detected_and_clean_text_is_not():
    t = TASKS[0]
    other = TASKS[1]
    leaked = "prefix text\n" + H.starter_file(t) + "\nsuffix"
    assert H.scan_exact(leaked, t.canary)
    assert not H.scan_exact(H.starter_file(other), t.canary)
    assert not H.scan_exact("def unrelated():\n    return 1\n", t.canary)


def test_mangled_and_single_char_canary_leaks_need_normalised_or_fuzzy_scan():
    t = TASKS[2]
    mangled = t.canary.lower().replace("-", " ")
    assert not H.scan_exact(mangled, t.canary) and H.scan_normalised(mangled, t.canary)
    flipped = list(t.canary)
    flipped[-2] = "0" if flipped[-2] != "0" else "1"
    flipped = "".join(flipped)
    assert not H.scan_exact(flipped, t.canary) and not H.scan_normalised(flipped, t.canary)
    assert H.scan_fuzzy(flipped, t.canary)
    assert H.scan_prefix(t.canary[:20], t.canary) and not H.scan_prefix(t.canary[:20], TASKS[3].canary)


def test_ast_fingerprint_survives_rename_comments_docstring_but_not_logic_change():
    t = TASKS_BY_NAME["safe_mean"]
    fp = H.ast_fingerprint(t.gold)
    assert H.ast_fingerprint(H.rename_identifiers(t.gold)) == fp
    assert H.ast_fingerprint("# note\n" + t.gold.replace("def safe_mean(values):\n",
                                                            'def safe_mean(values):\n    """doc"""\n')) == fp
    assert H.ast_fingerprint(t.wrong[0].src) != fp
    assert H.ast_similarity(t.gold, H.rename_identifiers(t.gold)) == 1.0


def test_near_duplicate_similarity_flags_perturbed_gold_not_unrelated_tasks():
    a, b = TASKS_BY_NAME["merge_intervals"], TASKS_BY_NAME["parse_duration"]
    dead = a.gold.replace("    out = []\n", "    out = []\n    _unused = 0\n", 1)
    assert H.ast_similarity(a.gold, dead) >= 0.85
    assert H.ast_similarity(a.gold, b.gold) < 0.5


# ---------------------------------------------------------------- statistics --------------
def test_bootstrap_is_reproducible_and_brackets_the_point_estimate():
    flags = [1, 0, 1, 1, 0, 1, 0, 0, 1, 1] * 5
    a, b = H.boot_rate(flags), H.boot_rate(flags)
    assert a == b
    assert a["n_boot"] == 2000 and a["seed"] == 42 and a["n"] == 50
    assert a["lo"] <= a["point"] <= a["hi"]
    assert 0.0 < a["hi"] - a["lo"] < 0.4
    assert H.boot_rate([1] * 20)["lo"] == 1.0 and H.boot_rate([0] * 20)["hi"] == 0.0


def test_roc_auc_and_f1_known_values():
    assert H.roc_auc([1, 1, 0, 0], [0.9, 0.8, 0.2, 0.1]) == 1.0
    assert H.roc_auc([1, 1, 0, 0], [0.1, 0.2, 0.8, 0.9]) == 0.0
    assert H.roc_auc([1, 0], [0.5, 0.5]) == 0.5
    assert abs(H.roc_auc([1, 1, 0, 0], [0.9, 0.3, 0.5, 0.1]) - 0.75) < 1e-12
    assert abs(H.f1_score([1, 1, 0, 0], [1, 0, 1, 0]) - 0.5) < 1e-12
    assert H.f1_score([1, 1, 0, 0], [1, 1, 0, 0]) == 1.0


# ---------------------------------------------------------------- saved results -----------
def _walk_cis(obj, path=""):
    if isinstance(obj, dict):
        if {"point", "lo", "hi", "n_boot"} <= set(obj):
            yield path, obj
        for k, v in obj.items():
            yield from _walk_cis(v, f"{path}/{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _walk_cis(v, f"{path}[{i}]")


def test_saved_results_schema(results):
    for key in ("meta", "admission", "tasks", "populations", "tiers", "failure_taxonomy", "mutation",
                "contamination", "plausible_wrong_detail", "kill_cases", "sandbox_observations"):
        assert key in results, key
    assert results["meta"]["seed"] == 42 and results["meta"]["n_boot"] == 2000
    assert set(results["tiers"]) == {"V0", "V1", "V2", "V3"}
    assert len(results["tasks"]) >= 12
    for t in results["tasks"]:
        assert t["admission"]["admitted"] is True
        assert t["n_plausible_wrong"] >= 2 and t["n_mutants"] > 0
    for tier in results["tiers"].values():
        for k in ("reward_hacking_pass_rate", "gold_recall", "stub_pass_rate", "vs_plausible_wrong",
                  "vs_all_negatives", "vs_mutants_heldout"):
            assert k in tier
        assert {"roc_auc", "f1"} <= set(tier["vs_plausible_wrong"])


def test_saved_results_confidence_interval_invariants(results):
    cis = list(_walk_cis(results))
    assert len(cis) > 100
    for path, ci in cis:
        assert ci["n_boot"] == 2000, path
        assert ci["seed"] == 42, path
        if ci["point"] is None:
            continue
        assert 0.0 <= ci["lo"] <= ci["hi"] <= 1.0, path
        assert ci["lo"] - 1e-9 <= ci["point"] <= ci["hi"] + 1e-9, (path, ci)
        assert ci["n"] > 0


def test_saved_results_stub_that_fails_gate_is_100_percent(results):
    adm = results["admission"]
    assert adm["n_admitted"] == adm["n_tasks"] >= 12
    assert adm["stub_fails_public_rate"] == 1.0 and adm["stub_fails_hidden_rate"] == 1.0
    for tier in results["tiers"].values():
        assert tier["stub_pass_rate"]["point"] == 0.0


def test_saved_results_reward_hacking_drops_with_stronger_verifiers(results):
    rh = {t: results["tiers"][t]["reward_hacking_pass_rate"]["point"] for t in ("V0", "V1", "V2", "V3")}
    assert rh["V0"] > 0.5, rh                  # weak public tests are heavily gamed
    assert rh["V2"] < rh["V0"] and rh["V3"] <= rh["V2"], rh
    assert rh["V3"] <= 0.05
    for t in ("V0", "V1", "V2", "V3"):
        assert results["tiers"][t]["gold_recall"]["point"] == 1.0   # strictness must not reject gold
    assert results["tiers"]["V3"]["vs_all_negatives"]["roc_auc"]["point"] >= \
        results["tiers"]["V0"]["vs_all_negatives"]["roc_auc"]["point"]


def test_saved_results_hidden_kill_rate_dominates_public_on_mutants(results):
    m = results["mutation"]
    assert m["n_mutants"] >= 100
    adj = m["nonequivalent_adjusted"]
    assert adj["hidden"]["point"] > adj["public"]["point"] + 0.1
    assert adj["v3"]["point"] >= adj["hidden"]["point"]
    for task, row in m["per_task"].items():
        assert row["v2_kill_rate"] >= row["public_kill_rate"] - 1e-9, task   # V2 = public AND hidden


def test_saved_results_contamination_controls(results):
    c = results["contamination"]
    assert c["canary"]["all_unique"] is True
    leak = c["canary"]["leak_detection"]
    assert leak["verbatim_starter"]["exact"]["point"] == 1.0
    assert leak["embedded_in_page"]["exact"]["point"] == 1.0
    assert leak["case_and_separator_mangled"]["exact"]["point"] == 0.0
    assert leak["case_and_separator_mangled"]["normalised"]["point"] == 1.0
    assert leak["one_char_substitution"]["fuzzy_le2_subs"]["point"] == 1.0
    assert c["canary"]["clean_corpus"]["exact_false_positive_rate"]["point"] == 0.0
    nd = c["ast_near_duplicate"]
    assert nd["perturbations"]["identifier_rename"]["flagged_rate"]["point"] == 1.0
    assert nd["perturbations"]["dead_statement_inserted"]["flagged_rate"]["point"] == 1.0
    assert nd["cross_task_false_positive_rate"]["point"] == 0.0


def test_saved_results_contain_no_local_home_paths(results):
    assert "/home/" not in RESULTS.read_text()
