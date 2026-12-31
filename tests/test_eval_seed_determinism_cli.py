"""Pins for scripts/eval_seed_determinism_cli.py (Wave 495).

Six groups, each aimed at a claim the CLI makes in its own docstring: the
bool-before-int type trap (S1), the negation-aware policy polarity that the
first draft got backwards (S6's false negative AND the two false-positive
shapes that must NOT fire), the S3/A7 majority-vs-multi-seed boundary that
live data forced, the YAML seed-line contract (S7) with its near-miss forms,
the exit-code contract including the banned-tree shapes, and read-only
determinism over a fixture tree.
"""
from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import eval_seed_determinism_cli as sd  # noqa: E402


def _run(root: Path, *extra: str) -> tuple[int, str, str]:
    """main() over argv; returns (rc, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = sd.main(["--root", str(root), *extra])
    return rc, out.getvalue(), err.getvalue()


def _js(root: Path, *extra: str) -> tuple[int, dict]:
    rc, o, _ = _run(root, "--json-only", *extra)
    return rc, json.loads(o)


def _laws(root: Path) -> dict:
    return _js(root)[1]


def _j(root: Path, name: str, obj) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / f"{name}.json").write_text(json.dumps(obj), encoding="utf-8")
    return root


def _y(root: Path, name: str, body: str) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / f"{name}.yml").write_text(body, encoding="utf-8")
    return root


def _hits(js: dict, law: str) -> list[dict]:
    return [f for f in js["examples"] if f["law"] == law]


# --------------------------------------------------------------------------- #
# S1 / S2 — type + range
# --------------------------------------------------------------------------- #

def test_bool_seed_is_invalid_not_int_one(tmp_path: Path):
    """The bool trap: Python's True == 1 passes a naive range check."""
    js = _laws(_j(tmp_path / "a", "c", {"seed": True, "n": 3}))
    assert len(_hits(js, "S1")) == 1 and "bool" in _hits(js, "S1")[0]["detail"]
    assert _run(tmp_path / "a")[0] == 1


def test_float_negative_and_string_seeds_are_s1(tmp_path: Path):
    root = tmp_path / "types"
    _j(root, "a", {"seed": 0.5})
    _j(root, "b", {"config": {"seed": -1}})
    _j(root, "c", {"seed": "42"})
    js = _laws(root)
    assert len(_hits(js, "S1")) == 3, js["examples"]


def test_yaml_flow_seed_is_s1(tmp_path: Path):
    js = _laws(_y(tmp_path / "flow", "cfg", "seed: [1, 2]\nlr: 0.1\n"))
    assert len(_hits(js, "S1")) == 1, js["examples"]


def test_json_homogeneous_seed_list_becomes_claims_not_a_type_error(tmp_path: Path):
    """Pinned behaviour: `seed: [1,2]` is read as two claims, so A7 not S1."""
    js = _laws(_j(tmp_path / "lst", "c", {"seed": [1, 2]}))
    assert "S1" not in js["by_law"] and js["by_law"].get("A7") == 1


def test_seed_above_uint64_is_s2_below_is_clean(tmp_path: Path):
    big = _j(tmp_path / "big", "c", {"seed": 2**64})
    ok = _j(tmp_path / "ok", "c", {"seed": 2**64 - 1, "temperature": 0.0})
    assert len(_hits(_laws(big), "S2")) == 1
    assert _run(ok)[0] == 0


def test_numpy_legacy_window_is_advisory_only(tmp_path: Path):
    """2**32 < v <= 2**64-1 is valid uint64: A2, never an error."""
    root = _j(tmp_path / "np", "c", {"seed": 2**32, "library": "numpy.random"})
    rc, js = _js(root)
    assert rc == 0
    a2 = _hits(js, "A2")
    assert len(a2) == 1 and "numpy" in a2[0]["detail"]
    assert len(_hits(_laws(_j(tmp_path / "np2", "c", {"seed": 2**32})), "A2")) == 1


# --------------------------------------------------------------------------- #
# S6 / A8 — negation-aware policy polarity
# --------------------------------------------------------------------------- #

def test_policy_polarity_matches_live_corpus():
    """The shapes measured in runs/, pinned as pure function calls."""
    assert sd.policy_polarity("deterministic pure functions") == (True, False)
    assert sd.policy_polarity("no stochastic component: pure functions") == (True, False)
    assert sd.policy_polarity("no stochastic RNG") == (True, False)
    # the case the re.sub version got wrong: a NEGATED stem reads stochastic
    assert sd.policy_polarity("nondeterministic-live-judge") == (False, True)
    assert sd.policy_polarity("not deterministic") == (False, True)
    # a genuinely mixed disclosure is visible, not resolved by regex precedence
    assert sd.policy_polarity("deterministic retrieval, stochastic judge") == (True, True)
    # stem-free prose still counts
    assert sd.policy_polarity("re-render byte-identical (cmp clean)") == (True, False)
    assert sd.policy_polarity("seeded-synthetic-query-replay") == (False, False)


def test_s6_fires_when_determinism_claimed_over_open_knob(tmp_path: Path):
    root = _j(tmp_path / "s6", "c",
              {"temperature": 0.7, "seed_policy": "fully deterministic scoring"})
    rc, js = _js(root)
    assert rc == 1
    s6 = _hits(js, "S6")
    assert len(s6) == 1 and "temperature" in s6[0]["evidence"]


def test_s6_silent_when_variance_is_admitted(tmp_path: Path):
    """A policy that admits non-determinism is disclosure, not a false claim."""
    a = _j(tmp_path / "mix", "c",
           {"temperature": 0.7, "seed_policy": "nondeterministic-live-judge"})
    b = _j(tmp_path / "both", "c",
           {"temperature": 0.3, "seed_policy": "deterministic scoring; stochastic judge"})
    assert _hits(_laws(a), "S6") == [] and _hits(_laws(b), "S6") == []
    assert _run(a)[0] == 0, _laws(a)["examples"]


def test_s6_silent_when_knob_is_closed(tmp_path: Path):
    root = _j(tmp_path / "closed", "c",
              {"temperature": 0.0, "seed_policy": "fully deterministic"})
    assert _run(root)[0] == 0


def test_a8_seed_pinned_but_policy_denies_determinism(tmp_path: Path):
    root = _j(tmp_path / "a8", "c",
              {"seed": 42, "seed_policy": "nondeterministic live judge"})
    rc, js = _js(root)
    assert rc == 0, js["examples"]
    a8 = _hits(js, "A8")
    assert len(a8) == 1 and "replays the RNG" in a8[0]["detail"]


def test_a8_not_for_null_seed(tmp_path: Path):
    """null seed + stochastic policy is honest disclosure (A1), never A8."""
    js = _laws(_j(tmp_path / "a8n", "c",
                  {"seed": None, "seed_policy": "nondeterministic live judge"}))
    assert _hits(js, "A8") == [] and len(_hits(js, "A1")) == 1


# --------------------------------------------------------------------------- #
# S3 / A7 / S4 — claim consistency
# --------------------------------------------------------------------------- #

def test_s3_minority_outlier_against_overwhelming_majority(tmp_path: Path):
    """Live shape: 121x42 + 1234/2024/777 = one arm off-stream, not a study."""
    claims = [{"seed": 42} for _ in range(121)]
    claims += [{"meta": {"fuzz": {"seed": 1234}}},
               {"meta": {"oracle": {"seed": 2024}}},
               {"meta": {"kill": {"seed": 777}}}]
    root = _j(tmp_path / "s3", "c", {"runs": claims})
    rc, js = _js(root)
    assert rc == 1
    s3 = _hits(js, "S3")
    assert len(s3) == 1
    assert "majority seed 42" in s3[0]["detail"] and "97.6%" in s3[0]["detail"]


def test_a7_multi_seed_study_is_advisory(tmp_path: Path):
    """Four arms, four seeds: legitimate; disclose, do not fail."""
    root = _j(tmp_path / "a7", "c",
              {"arms": [{"seed": 1}, {"seed": 2}, {"seed": 3}, {"seed": 4}]})
    rc, js = _js(root)
    assert rc == 0, js["examples"]
    assert len(_hits(js, "A7")) == 1
    assert "per-sub-experiment" in _hits(js, "A7")[0]["detail"]


def test_s3_null_mixed_with_int_is_error(tmp_path: Path):
    js = _laws(_j(tmp_path / "s3n", "c", {"seed": None, "config": {"seed": 7}}))
    s3 = _hits(js, "S3")
    assert len(s3) == 1 and "unseeded and seeded at once" in s3[0]["detail"]


def _seedtree(tmp_path: Path, tag: str, n_top: int, odd_vals: list[int]) -> Path:
    claims = [{"seed": 42} for _ in range(n_top)]
    claims += [{"x": {"seed": v}} for v in odd_vals]
    return _j(tmp_path / tag, "c", {"runs": claims})


def test_s3_a7_boundary_is_share_and_minority_count(tmp_path: Path):
    """89% majority -> A7; 90% with <=3 outliers -> S3; 90% with 4 -> A7."""
    a = _laws(_seedtree(tmp_path, "b89", 89, list(range(900, 912))))
    assert "A7" in a["by_law"] and "S3" not in a["by_law"]
    b = _laws(_seedtree(tmp_path, "b90", 90, [900, 901, 902]))
    assert "S3" in b["by_law"] and "A7" not in b["by_law"]
    c = _laws(_seedtree(tmp_path, "b94", 94, [900, 901, 902, 903]))
    assert "A7" in c["by_law"] and "S3" not in c["by_law"]


def test_s4_across_files_in_one_dir_not_at_root(tmp_path: Path):
    root = tmp_path / "corpus"
    _j(root / "myeval", "results", {"seed": 1})
    _j(root / "myeval", "manifest", {"seed": 2})
    _j(root, "loose_a", {"seed": 5})
    _j(root, "loose_b", {"seed": 6})
    js = _laws(root)
    s4 = _hits(js, "S4")
    assert len(s4) == 1 and s4[0]["file"] == "myeval"
    assert _run(root)[0] == 1


# --------------------------------------------------------------------------- #
# S5 — open knob, nothing pinning it
# --------------------------------------------------------------------------- #

def test_s5_open_knob_without_seed_or_policy(tmp_path: Path):
    root = _j(tmp_path / "s5", "c", {"temperature": 0.2, "model": "hosted"})
    rc, js = _js(root)
    assert rc == 1 and js["by_law"]["S5"] == 1


def test_s5_closed_by_seed_or_by_policy(tmp_path: Path):
    """A recorded seed OR a policy string is enough to leave S5 silent."""
    a = _laws(_j(tmp_path / "s5a", "c", {"temperature": 1.1, "seed": 42}))
    b = _laws(_j(tmp_path / "s5b", "c",
                 {"temperature": 1.1, "seed_policy": "unseeded deterministic QA"}))
    assert "S5" not in a["by_law"] and "S5" not in b["by_law"]


def test_greedy_knobs_are_closed(tmp_path: Path):
    root = _j(tmp_path / "greedy", "c",
              {"temperature": 0.0, "top_p": 1.0, "do_sample": False,
               "num_return_sequences": 1, "seed": None,
               "seed_policy": "unseeded deterministic QA"})
    assert _run(root)[0] == 0


def test_top_k_is_advisory_only(tmp_path: Path):
    """Live false-positive guard: top_k in this corpus is retrieval/display k."""
    rc, js = _js(_j(tmp_path / "tk", "c", {"top_k": 5, "temperature": 0.0}))
    assert rc == 0 and js["by_law"].get("A6") == 1 and "S5" not in js["by_law"]


# --------------------------------------------------------------------------- #
# S7 — the YAML machine contract
# --------------------------------------------------------------------------- #

CONTRACT_OK = ["seed: 42", "  seed: 0", "seed: 20261218", "seed: 12\t"]
CONTRACT_BROKEN = ['"seed": 42', "seed: '42'", "seed: 0x2a", "seed: 42, 43",
                   "seed:", "seed: -3", " seed : 42", "seed: 42  # do not comment here"]


@pytest.mark.parametrize("line", CONTRACT_OK)
def test_yaml_contract_accepts_numeric_forms(tmp_path: Path, line: str):
    root = _y(tmp_path / "ok", "cfg", f"lr: 1e-4\n{line}\nsteps: 3\n")
    assert _hits(_laws(root), "S7") == []


@pytest.mark.parametrize("line", CONTRACT_BROKEN)
def test_yaml_contract_flags_near_miss_forms(tmp_path: Path, line: str):
    root = _y(tmp_path / "brk", "cfg", f"lr: 1e-4\n{line}\nsteps: 3\n")
    s7 = _hits(_laws(root), "S7")
    assert len(s7) == 1, (line, _laws(root)["examples"])


def test_yaml_alias_and_block_scalar_disclosed_not_guessed(tmp_path: Path):
    root = _y(tmp_path / "anch", "cfg",
              "base: &b\n  lr: 1\n  seed: 1\ncopy: *b\nblock: |\n  text\n")
    js = _laws(root)
    assert js["by_law"].get("A5", 0) >= 2, js["examples"]
    assert _run(root)[0] == 0


def test_yaml_seed_key_inside_flow_collection_is_invisible(tmp_path: Path):
    """Documented limit: the scanner never reads inside a flow map."""
    js = _laws(_y(tmp_path / "flow2", "cfg", "cfg: {seed: 42, lr: 0.1}\n"))
    assert "S7" not in js["by_law"] and js["by_law"].get("A5", 0) == 1


# --------------------------------------------------------------------------- #
# advisories on real shapes
# --------------------------------------------------------------------------- #

def test_date_literal_seed_is_advisory(tmp_path: Path):
    rc, js = _js(_j(tmp_path / "date", "c", {"seed": 20261218}))
    assert rc == 0
    a3 = _hits(js, "A3")
    assert len(a3) == 1 and "calendar date" in a3[0]["detail"]


def test_alias_drift(tmp_path: Path):
    js = _laws(_j(tmp_path / "alias", "c", {"random_seed": 3, "torch_seed": 4}))
    a4 = _hits(js, "A4")
    assert len(a4) == 1 and "random_seed" in a4[0]["detail"]


def test_clean_corpus_exits_zero(tmp_path: Path):
    root = _j(tmp_path / "clean", "c",
              {"seed": 42, "temperature": 0.0,
               "seed_policy": "deterministic pure functions"})
    rc, js = _js(root)
    assert rc == 0 and js["verdict"] == "CLEAN" and js["errors"] == 0


# --------------------------------------------------------------------------- #
# exit-code + output contract
# --------------------------------------------------------------------------- #



def test_rc2_usage_laws(tmp_path: Path):
    assert _run(tmp_path / "nope")[0] == 2                  # missing root
    empty = tmp_path / "empty"
    empty.mkdir()
    assert _run(empty)[0] == 2                              # nothing scannable
    f = tmp_path / "f.json"
    f.write_text("{}", encoding="utf-8")
    assert _run(f)[0] == 2                                  # root is a file
    root = _j(tmp_path / "usage", "a", {"seed": 1})
    assert _run(root, "--max-files", "0")[0] == 2
    assert _run(root, "--max-examples", "0")[0] == 2
    assert _run(root, "--json-only", "--md-only")[0] == 2


def test_rc3_banned_trees(tmp_path: Path):
    for name in ("ZWork", "Probate", "site"):
        d = tmp_path / name / "sub"
        _j(d, "a", {"seed": 1})
        assert _run(d)[0] == 3, name
    b = _j(tmp_path / "mnt" / "backup" / "runs", "a", {"seed": 1})
    assert _run(b)[0] == 3


def test_site_is_pruned_even_when_not_named_as_root(tmp_path: Path):
    root = _j(tmp_path / "prune", "a", {"temperature": 0.9})
    _j(root / "site" / "data", "b", {"temperature": 0.9})
    js = _laws(root)
    assert js["files"]["scanned"] == 1 and js["by_law"].get("S5") == 1


def test_unparseable_files_are_counted_not_silently_skipped(tmp_path: Path):
    root = _j(tmp_path / "bad", "good", {"seed": 42})
    (root / "broken.json").write_text('{"seed": 1,,,}', encoding="utf-8")
    js = _laws(root)
    assert js["parse_errors"] == 1 and js["parse_error_files"] == ["broken.json"]


def test_strict_advisories_promotes_rc(tmp_path: Path):
    root = _j(tmp_path / "strict", "c", {"seed": 20261218})
    assert _run(root)[0] == 0
    assert _run(root, "--strict-advisories")[0] == 1


def test_no_examples_keeps_rc_and_counts(tmp_path: Path):
    root = _j(tmp_path / "noex", "c", {"temperature": 0.5})
    rc, js = _js(root, "--no-examples")
    assert rc == 1 and js["errors"] == 1 and "examples" not in js


def test_summary_line_always_on_stderr_and_no_quiet_flag(tmp_path: Path):
    """The Wave-494 regression: no flag may empty stdout while exiting 0."""
    root = _j(tmp_path / "summ", "c", {"seed": 42, "temperature": 0.0})
    for extra in ([], ["--json-only"], ["--md-only"], ["--no-examples"]):
        rc, out, err = _run(root, *extra)
        assert rc == 0, extra
        assert out.strip(), extra
        assert err.startswith("SUMMARY"), extra
    # Behaviour, not text: the module docstring DISCUSSES --quiet (the Wave-494
    # incident), so assert argparse rejects it rather than the source lacking
    # the word.
    for banned in ("--quiet", "--json-out", "--md-out"):
        with pytest.raises(SystemExit) as excinfo:
            _run(root, banned, "x")
        assert excinfo.value.code == 2, banned


def test_determinism_and_readonly(tmp_path: Path):
    root = tmp_path / "corpus"
    _j(root, "a", {"seed": 20261218, "temperature": 0.3})
    _j(root, "b", {"seed": None, "seed_policy": "nondeterministic live judge"})
    _y(root, "c", "seed: '7'\n")
    before = {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in sorted(root.rglob("*"))}
    run1 = _run(root, "--json-only")
    run2 = _run(root, "--json-only")
    assert run1 == run2
    assert {p: (p.stat().st_mtime_ns, p.read_bytes())
            for p in sorted(root.rglob("*"))} == before


def test_cli_subprocess_end_to_end(tmp_path: Path):
    root = _j(tmp_path / "sub", "c", {"temperature": 0.9})
    p = subprocess.run([sys.executable, str(SCRIPTS / "eval_seed_determinism_cli.py"),
                        "--root", str(root)], capture_output=True, text=True, timeout=60)
    assert p.returncode == 1
    assert "S5" in p.stdout and p.stderr.startswith("SUMMARY")
