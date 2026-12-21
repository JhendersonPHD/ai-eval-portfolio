"""Wave 82 pins — tools/prompt_regression_diff.py.

Targeted coverage for the prompt-regression diff generator: the input
validation defect laws, the paired-only alignment law (added/removed tasks
never scored), the 2x2 concordance taxonomy, the exact McNemar two-sided
p-value against hand-computed values, the verdict precedence and the tie law,
the CI-gate exit code (which is NOT the verdict), the Markdown cell-escaping
law, the HTML offline self-containment law, deterministic bytes, the tmp_path
roundtrip and the CLI contract.
"""
import importlib.util
import json
import math
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "prompt_regression_diff.py"


def _load():
    spec = importlib.util.spec_from_file_location("prompt_regression_diff",
                                                  TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PRD = _load()
BASE = PRD.validate_run(PRD.SYNTHETIC_BASELINE, "baseline")
CAND = PRD.validate_run(PRD.SYNTHETIC_CANDIDATE, "candidate")
REPORT = PRD.build_report(BASE, CAND, source="synthetic")
MD = PRD.render_markdown(REPORT)
PAGE = PRD.render_html(REPORT)
TASK = {t["id"]: t for t in REPORT["tasks"]}


def _pair(base, cand, alpha=PRD.DEFAULT_ALPHA):
    return PRD.build_report(
        {"run_id": "b", "tasks": [{"id": i, "passed": p} for i, p in base]},
        {"run_id": "c", "tasks": [{"id": i, "passed": p} for i, p in cand]},
        alpha)


# ------------------------------------------------------------------ input


def test_validate_run_accepts_and_defaults_run_id():
    out = PRD.validate_run({"tasks": [{"id": "a", "passed": True}]}, "baseline")
    assert out["run_id"] == "baseline-unnamed"
    assert out["tasks"] == [{"id": "a", "passed": True}]
    assert PRD.validate_run(PRD.SYNTHETIC_BASELINE,
                            "baseline")["run_id"] == "baseline-prompt-v7"


def test_validate_run_rejects_every_defect():
    good = {"run_id": "r", "tasks": [{"id": "a", "passed": True}]}
    with pytest.raises(ValueError, match="payload must be an object"):
        PRD.validate_run([], "baseline")
    with pytest.raises(ValueError, match="missing required key 'tasks'"):
        PRD.validate_run({"run_id": "r"}, "baseline")
    with pytest.raises(ValueError, match="'tasks' must be a non-empty list"):
        PRD.validate_run({"run_id": "r", "tasks": []}, "baseline")
    with pytest.raises(ValueError, match="'run_id' must be a non-empty string"):
        PRD.validate_run({"run_id": "", "tasks": good["tasks"]}, "baseline")
    with pytest.raises(ValueError, match=r"tasks\[0\] must be an object"):
        PRD.validate_run({"run_id": "r", "tasks": [1]}, "baseline")
    with pytest.raises(ValueError, match="missing required key 'passed'"):
        PRD.validate_run({"run_id": "r", "tasks": [{"id": "a"}]}, "baseline")
    with pytest.raises(ValueError, match="id must be a non-empty string"):
        PRD.validate_run({"run_id": "r", "tasks": [{"id": "", "passed": True}]},
                         "baseline")
    with pytest.raises(ValueError, match="duplicate task id 'a'"):
        PRD.validate_run({"run_id": "r", "tasks": [
            {"id": "a", "passed": True}, {"id": "a", "passed": False}]},
            "baseline")
    # label prefixes every message so the caller knows which file is wrong
    with pytest.raises(ValueError, match="^candidate: .*'passed' must be a "
                                         "boolean, got int"):
        PRD.validate_run({"run_id": "r", "tasks": [{"id": "a", "passed": 1}]},
                         "candidate")
    with pytest.raises(ValueError, match="'passed' must be a boolean, got str"):
        PRD.validate_run({"run_id": "r", "tasks": [{"id": "a",
                                                    "passed": "yes"}]},
                         "baseline")
    with pytest.raises(ValueError, match="'score' must be a number, got str"):
        PRD.validate_run({"run_id": "r", "tasks": [
            {"id": "a", "passed": True, "score": "0.5"}]}, "baseline")
    # a bool score is rejected even though bool is a subclass of int
    with pytest.raises(ValueError, match="'score' must be a number, got bool"):
        PRD.validate_run({"run_id": "r", "tasks": [
            {"id": "a", "passed": True, "score": True}]}, "baseline")
    with pytest.raises(ValueError, match="'score' must be finite"):
        PRD.validate_run({"run_id": "r", "tasks": [
            {"id": "a", "passed": True, "score": float("nan")}]}, "baseline")
    with pytest.raises(ValueError, match="'score' must be finite"):
        PRD.validate_run({"run_id": "r", "tasks": [
            {"id": "a", "passed": True, "score": float("inf")}]}, "baseline")
    # an explicit null score is legal and means "no score"
    assert PRD.validate_run({"run_id": "r", "tasks": [
        {"id": "a", "passed": True, "score": None}]}, "baseline")


def test_load_run_reports_unreadable_and_invalid(tmp_path):
    with pytest.raises(ValueError, match="cannot read"):
        PRD.load_run(tmp_path / "missing.json", "baseline")
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError, match="is not valid JSON"):
        PRD.load_run(bad, "candidate")
    wrong = tmp_path / "wrong.json"
    wrong.write_text(json.dumps({"run_id": "r", "tasks": [{"id": "a",
                                                           "passed": 2}]}),
                     encoding="utf-8")
    with pytest.raises(ValueError, match="^candidate: .*must be a boolean"):
        PRD.load_run(wrong, "candidate")


def test_build_report_rejects_bad_alpha_and_empty_overlap():
    for bad in (0.0, 1.0, -0.1, 1.5):
        with pytest.raises(ValueError, match="strictly inside"):
            PRD.build_report(BASE, CAND, bad)
    with pytest.raises(ValueError, match="alpha must be a number"):
        PRD.build_report(BASE, CAND, True)
    with pytest.raises(ValueError, match="share no task ids"):
        PRD.build_report({"run_id": "b", "tasks": [{"id": "x",
                                                    "passed": True}]},
                         {"run_id": "c", "tasks": [{"id": "y",
                                                    "passed": True}]})


# ------------------------------------------------------------------ maths


def test_mcnemar_exact_hand_computed():
    assert PRD.mcnemar_exact(0, 0) == 1.0          # n == 0 -> no evidence
    assert PRD.mcnemar_exact(1, 0) == 1.0
    assert PRD.mcnemar_exact(1, 1) == 1.0
    assert PRD.mcnemar_exact(3, 1) == pytest.approx(0.625)     # 2*(1+4)/16
    assert PRD.mcnemar_exact(5, 1) == pytest.approx(0.21875)   # 2*(1+6)/64
    assert PRD.mcnemar_exact(6, 2) == pytest.approx(0.2890625)
    assert PRD.mcnemar_exact(10, 0) == pytest.approx(2 / 1024)
    assert PRD.mcnemar_exact(2, 8) == pytest.approx(0.109375)
    assert PRD.mcnemar_exact(25, 0) == pytest.approx(2 / 2 ** 25)
    # symmetric in its arguments
    for b, c in ((3, 1), (5, 1), (6, 2), (2, 8)):
        assert PRD.mcnemar_exact(b, c) == PRD.mcnemar_exact(c, b)


def test_mcnemar_matches_the_closed_form_tail():
    for b in range(0, 13):
        for c in range(0, 13):
            n = b + c
            expected = 1.0 if n == 0 else min(
                1.0,
                2.0 * sum(math.comb(n, i) for i in range(min(b, c) + 1))
                / 2 ** n)
            assert PRD.mcnemar_exact(b, c) == pytest.approx(expected)


def test_tie_can_never_be_significant():
    for k in range(1, 12):
        assert PRD.mcnemar_exact(k, k) == 1.0
    report = _pair([("a", True), ("b", True), ("c", False), ("d", False)],
                   [("a", False), ("b", False), ("c", True), ("d", True)])
    assert report["regressions"] == report["fixes"] == 2
    assert report["mcnemar_exact_p"] == 1.0
    assert report["significant"] is False
    assert report["verdict"] == "unresolved"


def test_verdict_precedence():
    stable = _pair([("a", True), ("b", False)],
                   [("a", True), ("b", False)])
    assert stable["discordant"] == 0
    assert stable["verdict"] == "stable"
    assert stable["significant"] is False

    unresolved = _pair([("a", True), ("b", True), ("c", True)],
                       [("a", False), ("b", True), ("c", True)])
    assert unresolved["verdict"] == "unresolved"   # n=1 cannot be significant
    assert unresolved["mcnemar_exact_p"] == 1.0

    regressed = _pair([(f"t{i}", True) for i in range(6)],
                      [(f"t{i}", False) for i in range(6)])
    assert regressed["verdict"] == "regressed"
    assert regressed["significant"] is True

    improved = _pair([(f"t{i}", False) for i in range(6)],
                     [(f"t{i}", True) for i in range(6)])
    assert improved["verdict"] == "improved"
    assert improved["significant"] is True


def test_alpha_is_a_declared_input_not_a_tuned_one():
    report = _pair([(f"t{i}", True) for i in range(6)],
                   [(f"t{i}", False) for i in range(6)])
    assert report["mcnemar_exact_p"] == pytest.approx(2 / 64)
    assert report["verdict"] == "regressed"          # p < 0.05
    loose = _pair([(f"t{i}", True) for i in range(6)],
                  [(f"t{i}", False) for i in range(6)], alpha=0.01)
    assert loose["verdict"] == "unresolved"           # same p, stricter alpha
    assert loose["mcnemar_exact_p"] == report["mcnemar_exact_p"]
    assert REPORT["alpha"] == 0.05


def test_concordance_taxonomy_on_the_fixed_pair():
    c = REPORT["concordance"]
    assert c == {"pass_pass": 6, "pass_fail": 3, "fail_pass": 1,
                 "fail_fail": 2}
    assert REPORT["paired"] == 12
    assert sum(c.values()) == REPORT["paired"]
    assert REPORT["regressions"] == c["pass_fail"] == 3
    assert REPORT["fixes"] == c["fail_pass"] == 1
    assert REPORT["discordant"] == 4 == c["pass_fail"] + c["fail_pass"]
    assert REPORT["net_delta"] == -2 == REPORT["fixes"] - REPORT["regressions"]
    assert REPORT["mcnemar_exact_p"] == pytest.approx(0.625)
    assert REPORT["significant"] is False
    assert REPORT["verdict"] == "unresolved"
    assert REPORT["regression_ids"] == ["t02", "t07", "t10"]
    assert REPORT["fix_ids"] == ["t05"]


def test_cell_and_direction_per_task():
    assert TASK["t01"]["cell"] == "pass_pass"
    assert TASK["t01"]["direction"] is None
    assert TASK["t01"]["flipped"] is False
    assert TASK["t02"]["cell"] == "pass_fail"
    assert TASK["t02"]["direction"] == "regression"
    assert TASK["t02"]["flipped"] is True
    assert TASK["t05"]["cell"] == "fail_pass"
    assert TASK["t05"]["direction"] == "fix"
    assert TASK["t04"]["cell"] == "fail_fail"
    assert TASK["t04"]["direction"] is None
    # flip counts derive from the cells, not from a second source of truth
    assert sum(1 for t in REPORT["tasks"] if t["flipped"]) \
        == REPORT["discordant"]


def test_score_delta_only_when_both_sides_are_numeric():
    assert TASK["t02"]["score_delta"] == pytest.approx(0.41 - 0.88)
    assert TASK["t01"]["score_delta"] == pytest.approx(0.93 - 0.91)
    # t07 carries no score on either side
    assert TASK["t07"]["baseline_score"] is None
    assert TASK["t07"]["candidate_score"] is None
    assert TASK["t07"]["score_delta"] is None
    # one side only -> still no delta
    report = PRD.build_report(
        {"run_id": "b", "tasks": [{"id": "a", "passed": True, "score": 0.5}]},
        {"run_id": "c", "tasks": [{"id": "a", "passed": False}]})
    assert report["tasks"][0]["baseline_score"] == 0.5
    assert report["tasks"][0]["candidate_score"] is None
    assert report["tasks"][0]["score_delta"] is None


def test_scope_changes_never_enter_any_rate():
    assert [r["id"] for r in REPORT["added"]] == ["t13"]
    assert [r["id"] for r in REPORT["removed"]] == ["t14"]
    assert REPORT["scope_changes"] == 2
    scored = {t["id"] for t in REPORT["tasks"]}
    assert scored.isdisjoint({"t13", "t14"})
    assert len(scored) == REPORT["paired"] == 12
    # t13 (candidate pass) and t14 (baseline pass) must not move the rates
    assert REPORT["baseline_pass_rate"] == pytest.approx(9 / 12)
    assert REPORT["candidate_pass_rate"] == pytest.approx(7 / 12)
    assert REPORT["pass_rate_delta"] == pytest.approx(-2 / 12)
    assert REPORT["pass_rate_delta"] == pytest.approx(
        REPORT["net_delta"] / REPORT["paired"])
    # an all-added candidate cannot change a single rate
    same = _pair([("a", True)], [("a", True), ("z", True)])
    assert same["paired"] == 1 and same["scope_changes"] == 1
    assert same["baseline_pass_rate"] == same["candidate_pass_rate"] == 1.0


def test_envelope_schema_and_determinism():
    assert REPORT["schema"] == PRD.SCHEMA
    assert set(REPORT) >= {
        "schema", "source", "alpha", "baseline_run_id", "candidate_run_id",
        "paired", "concordance", "discordant", "regressions", "fixes",
        "net_delta", "mcnemar_exact_p", "significant", "verdict",
        "baseline_pass_rate", "candidate_pass_rate", "pass_rate_delta",
        "added", "removed", "scope_changes", "regression_ids", "fix_ids",
        "tasks", "laws"}
    assert REPORT["source"] == "synthetic"
    assert len(REPORT["laws"]) == 8
    assert PRD.build_report(BASE, CAND, source="synthetic") == REPORT
    assert PRD.render_markdown(REPORT) == MD
    assert PRD.render_html(REPORT) == PAGE
    a = json.dumps(PRD.build_report(BASE, CAND, source="synthetic"),
                   indent=2, sort_keys=True, ensure_ascii=False)
    b = json.dumps(PRD.build_report(BASE, CAND, source="synthetic"),
                   indent=2, sort_keys=True, ensure_ascii=False)
    assert a == b


# --------------------------------------------------------------- markdown


def test_markdown_sections_and_tables():
    assert MD.startswith("# Prompt-regression diff")
    for heading in ("## Concordance (paired tasks only)",
                    "## Regressions (pass → fail)",
                    "## Fixes (fail → pass)",
                    "## Scope changes (never scored)",
                    "## Laws"):
        assert heading in MD
    conc = MD.split("## Concordance")[1].split("## Regressions")[0]
    assert "| baseline pass | 6 | 3 |" in conc
    assert "| baseline fail | 1 | 2 |" in conc
    reg = MD.split("## Regressions")[1].split("## Fixes")[0]
    for tid in ("t02", "t07", "t10"):
        assert f"| {tid} | pass | fail |" in reg
    assert "t05" not in reg
    fix = MD.split("## Fixes")[1].split("## Scope changes")[0]
    assert "| t05 | fail | pass |" in fix
    assert "t02" not in fix
    scope = MD.split("## Scope changes")[1].split("## Laws")[0]
    assert "| t13 | added | pass |" in scope
    assert "| t14 | removed | pass |" in scope
    assert MD.count("\n|---") >= 3               # 3 header separator rows
    assert "McNemar exact two-sided p = **0.6250**" in MD
    assert "**unresolved**" in MD
    assert PRD.SCHEMA in MD


def test_markdown_escapes_pipes_and_newlines_in_cells():
    nasty = PRD.build_report(
        {"run_id": "b|pipe", "tasks": [{"id": "a|b\nc", "passed": True}]},
        {"run_id": "c", "tasks": [{"id": "a|b\nc", "passed": False}]})
    md = PRD.render_markdown(nasty)
    row = [ln for ln in md.splitlines() if "a\\|b c" in ln]
    assert row, md
    # every table row must keep exactly the same UNESCAPED pipe count as its
    # header; an escaped `\|` lives inside a cell and never splits one
    reg = md.split("## Regressions")[1].split("## Fixes")[0]
    rows = [ln for ln in reg.splitlines() if ln.startswith("|")]
    unescaped = {len(re.findall(r"(?<!\\)\|", r)) for r in rows}
    assert unescaped == {7}, rows
    # run_id only ever lands in a bullet inside an inline-code span, where a
    # pipe cannot split a cell, so it is carried verbatim
    assert "- baseline: `b|pipe`" in md


def test_markdown_empty_flip_tables_say_so():
    none = _pair([("a", True), ("b", False)],
                 [("a", True), ("b", False)])
    md = PRD.render_markdown(none)
    assert "None — no regressions." in md
    assert "None — no fixes." in md
    assert "None — both files cover exactly the same task ids." in md


# -------------------------------------------------------------------- HTML


def test_html_is_offline_self_contained():
    assert PAGE.startswith("<!doctype html>")
    assert '<html lang="en">' in PAGE
    assert '<meta charset="utf-8">' in PAGE
    assert 'name="viewport"' in PAGE
    assert 'name="description"' in PAGE
    assert "http://" not in PAGE and "https://" not in PAGE
    assert "<script" not in PAGE
    assert "src=" not in PAGE
    assert "<link" not in PAGE
    assert "@import" not in PAGE
    assert "url(" not in PAGE
    assert PRD.render_html(REPORT) == PAGE


def test_html_tables_are_the_text_alternative():
    blocks = re.findall(r"<tbody>(.*?)</tbody>", PAGE, re.S)
    assert len(blocks) == 4                      # concordance, reg, fix, scope
    assert [b.count("<tr>") for b in blocks] == [2, 3, 1, 2]
    assert PAGE.count("<tbody>") == 4
    for header in ("Task", "Baseline", "Candidate"):
        assert f"<th>{header}</th>" in PAGE
    for tid in ("t02", "t07", "t10", "t05", "t13", "t14"):
        assert f"<code>{tid}</code>" in PAGE
    assert "candidate pass" in PAGE and "baseline fail" in PAGE
    # pass/fail carry a class AND the word, never colour alone
    assert PAGE.count('<span class="pass">pass</span>') >= 3
    assert PAGE.count('<span class="fail">fail</span>') >= 3


def test_html_readouts_and_disclosures():
    assert "McNemar exact p" in PAGE and "0.6250" in PAGE
    assert "unresolved" in PAGE
    assert "significant false" in PAGE
    assert PAGE.count("<li>") == 8
    assert "zero external resources" in PAGE.lower()
    assert "prompt_regression_diff.py" in PAGE
    assert "CI gate" in PAGE
    empty = PRD.render_html(_pair([("a", True)], [("a", True)]))
    assert "None - no regressions." in empty
    assert "None - no fixes." in empty
    assert "exactly the same task ids" in empty


# -------------------------------------------------------------- artifacts


def test_write_artifacts_roundtrip(tmp_path):
    paths = PRD.write_artifacts(tmp_path / "run", REPORT, MD, PAGE)
    assert paths["json"].exists() and paths["md"].exists()
    assert paths["html"].exists()
    payload = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert payload["schema"] == PRD.SCHEMA
    assert paths["md"].read_text(encoding="utf-8") == MD
    assert paths["html"].read_text(encoding="utf-8") == PAGE
    again = PRD.write_artifacts(tmp_path / "run", REPORT, MD, PAGE)
    for key in ("json", "md", "html"):
        assert again[key].read_bytes() == paths[key].read_bytes()


def test_write_inputs_roundtrip(tmp_path):
    paths = PRD.write_inputs(tmp_path / "in", BASE, CAND)
    assert json.loads(paths["baseline"].read_text(encoding="utf-8")) \
        == PRD.SYNTHETIC_BASELINE
    assert json.loads(paths["candidate"].read_text(encoding="utf-8")) \
        == PRD.SYNTHETIC_CANDIDATE


def test_main_cli_contract(tmp_path, capsys):
    out = tmp_path / "cli"
    rc = PRD.main(["--out-dir", str(out)])
    assert rc == 2                                   # 3 regressions -> gate
    for name in ("regression_report.md", "index.html",
                 "regression_summary.json", "baseline.json",
                 "candidate.json"):
        assert (out / name).exists()
    line = capsys.readouterr().out
    assert "PROMPT-REGRESSION: baseline-prompt-v7 -> candidate-prompt-v8" \
        in line
    assert "paired=12 regressions=3 fixes=1 discordant=4" in line
    assert "p=0.6250 alpha=0.05 verdict=unresolved" in line
    assert "pass rate 75.0% -> 58.3%" in line

    rc = PRD.main(["--out-dir", str(out), "--json"])
    assert rc == 2
    printed = json.loads(capsys.readouterr().out)
    assert printed["schema"] == PRD.SCHEMA
    assert printed["source"] == "synthetic"
    assert printed["regressions"] == 3

    # a clean candidate passes the gate even though nothing is significant
    base = tmp_path / "b.json"
    cand = tmp_path / "c.json"
    base.write_text(json.dumps({"run_id": "b", "tasks": [
        {"id": "a", "passed": True}, {"id": "b", "passed": False}]}),
        encoding="utf-8")
    cand.write_text(json.dumps({"run_id": "c", "tasks": [
        {"id": "a", "passed": True}, {"id": "b", "passed": True}]}),
        encoding="utf-8")
    rc = PRD.main(["--baseline", str(base), "--candidate", str(cand),
                   "--out-dir", str(out)])
    assert rc == 0                                   # fixes only -> rc 0
    out_line = capsys.readouterr().out
    assert "verdict=unresolved" in out_line          # n=1 is never significant
    payload = json.loads((out / "regression_summary.json")
                         .read_text(encoding="utf-8"))
    assert payload["source"] == "files"
    assert payload["regressions"] == 0
    assert payload["fixes"] == 1

    # --baseline without --candidate is a usage defect, not a silent default
    rc = PRD.main(["--baseline", str(base), "--out-dir", str(out)])
    assert rc == 1
    assert "must be given together" in capsys.readouterr().err

    # rc 1 with the defect named on stderr
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"run_id": "x", "tasks": [
        {"id": "a", "passed": "yes"}]}), encoding="utf-8")
    rc = PRD.main(["--baseline", str(bad), "--candidate", str(cand),
                   "--out-dir", str(out)])
    assert rc == 1
    assert "baseline:" in capsys.readouterr().err

    # an out-of-range alpha is a validation defect
    rc = PRD.main(["--out-dir", str(out), "--alpha", "1.5"])
    assert rc == 1
    assert "strictly inside" in capsys.readouterr().err
    assert PRD.RUN_DIR == REPO / "runs" / "prompt-regression-diff"
