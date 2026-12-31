"""Offline contract tests for CI workflows, 30-second landing rigor, and artifact parity."""
from __future__ import annotations

import copy
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
WORKFLOWS = REPO / ".github" / "workflows"
CI_WORKFLOW = WORKFLOWS / "eval-regression-ci.yml"
PAGES_WORKFLOW = WORKFLOWS / "pages.yml"
README = REPO / "README.md"
SITE_INDEX = REPO / "site" / "index.html"
RUNS_DIR = REPO / "runs"


_MASK_RE = re.compile(
    r"(?:\|\|\s*(?:true\b|:(?=\s|$|;))|;\s*(?:true\b|:(?=\s|$|;))|\bset\s+\+e\b)",
    re.IGNORECASE,
)
_GATE_TOKENS = ("run_all_benchmarks.py", "pytest", "git status --porcelain")


def validate_ci_workflow_dict(doc: object) -> list[str]:
    """Validate required triggers, read-only permissions, and deterministic regression steps."""
    errors: list[str] = []
    if not isinstance(doc, dict):
        return ["workflow YAML must deserialize to a mapping"]

    triggers = doc.get("on") if "on" in doc else doc.get(True)
    if not isinstance(triggers, dict):
        errors.append("missing 'on' trigger mapping")
    else:
        for req_trigger in ("push", "pull_request", "workflow_dispatch"):
            if req_trigger not in triggers:
                errors.append(f"missing trigger: {req_trigger}")

    perms = doc.get("permissions")
    if not isinstance(perms, dict) or perms.get("contents") != "read":
        errors.append("permissions.contents must equal 'read'")

    jobs = doc.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        errors.append("missing non-empty 'jobs' mapping")
        return errors

    all_runs: list[str] = []
    for job_id, job in jobs.items():
        if not isinstance(job, dict):
            continue
        if job.get("continue-on-error") is True or str(job.get("continue-on-error", "")).strip().lower() == "true":
            errors.append(f"job '{job_id}' masks failures via continue-on-error: true")
        for idx, step in enumerate(job.get("steps", []) or []):
            if not isinstance(step, dict):
                continue
            run_cmd = step.get("run")
            if isinstance(run_cmd, str):
                all_runs.append(run_cmd)
                if any(tok in run_cmd for tok in _GATE_TOKENS):
                    if step.get("continue-on-error") is True or str(step.get("continue-on-error", "")).strip().lower() == "true":
                        errors.append(
                            f"job '{job_id}' step {idx} masks gate failure via continue-on-error: true"
                        )
                    m_mask = _MASK_RE.search(run_cmd)
                    if m_mask:
                        errors.append(
                            f"job '{job_id}' step {idx} masks gate failure via shell pattern {m_mask.group(0)!r}"
                        )
    combined = "\n".join(all_runs)

    for required_cmd in (
        "run_all_benchmarks.py --summary",
        "pytest -q",
        "git status --porcelain",
    ):
        if required_cmd not in combined:
            errors.append(f"missing CI gate step command: {required_cmd}")

    return errors


def test_eval_regression_ci_workflow_exists_and_is_valid_yaml() -> None:
    assert CI_WORKFLOW.is_file(), f"Missing CI workflow: {CI_WORKFLOW}"
    doc = yaml.safe_load(CI_WORKFLOW.read_text(encoding="utf-8"))
    errors = validate_ci_workflow_dict(doc)
    assert errors == [], f"CI workflow validation failed: {errors}"


def test_ci_runs_the_case_study_jsonld_canonical_audit_step() -> None:
    """Wave 64: the case-study JSON-LD + canonical-URL audit is a named CI step.

    The full `pytest -q` gate already collects the file, but a dedicated step
    makes the contract visible in the CI log and gives it its own failure
    boundary -- a JSON-LD regression fails as *its own* step, not buried in
    an unrelated failure.
    """
    doc = yaml.safe_load(CI_WORKFLOW.read_text(encoding="utf-8"))
    steps = [
        step
        for job in doc["jobs"].values()
        for step in job.get("steps", [])
        if isinstance(step, dict)
    ]
    matching = [
        s
        for s in steps
        if isinstance(s.get("run"), str)
        and "test_wave64_case_study_jsonld_canonical_audit.py" in s["run"]
    ]
    assert matching, "CI workflow has no step running test_wave64_case_study_jsonld_canonical_audit.py"
    for step in matching:
        assert step.get("continue-on-error") is not True, (
            "the JSON-LD audit step must not mask its own failure"
        )
    assert (REPO / "test_wave64_case_study_jsonld_canonical_audit.py").is_file(), (
        "CI references a JSON-LD audit test file that does not exist"
    )


def test_ci_runs_the_footnote_scope_truth_live_gate_step() -> None:
    """W594: the collect-scope truth gate runs against LIVE collects in CI.

    scripts/check_footnote_scope_truth_w592.py only compares stamps to real
    `pytest --collect-only` numbers with --live; without --live it is a
    self-consistency check on the page text and cannot catch the W997 defect
    class (a "6,7xx in tests/" stamp that is actually the bare rootdir count).
    Wiring it without --live would be a green step that proves nothing, so this
    pin requires the --live flag, the named script, and no failure masking.
    """
    doc = yaml.safe_load(CI_WORKFLOW.read_text(encoding="utf-8"))
    steps = [
        step
        for job in doc["jobs"].values()
        for step in job.get("steps", [])
        if isinstance(step, dict) and isinstance(step.get("run"), str)
    ]
    matching = [s for s in steps if "check_footnote_scope_truth_w592.py" in s["run"]]
    assert matching, "CI workflow has no step running check_footnote_scope_truth_w592.py"
    for step in matching:
        assert "--live" in step["run"], (
            "the scope-truth step must run --live, else it never compares to real collects"
        )
        assert step.get("continue-on-error") is not True, (
            "the scope-truth step must not mask its own failure"
        )
        assert not _MASK_RE.search(step["run"]), (
            f"the scope-truth step masks failure via {step['run']!r}"
        )
    assert (REPO / "scripts" / "check_footnote_scope_truth_w592.py").is_file(), (
        "CI references a scope-truth gate script that does not exist"
    )


def test_ci_runs_the_mit_oss_tools_suite_step() -> None:
    """W594: the MIT oss-tools pytest suite runs as a dedicated CI step.

    Before this step, the site/oss-tools tests (the subprocess output-contract
    and zero-leak batteries for the MIT CLIs) only ran locally, which is how
    collect_drift.py and audit_oss_tools_readiness.py shipped with real rc/
    traceback defects their own tests would have caught. The step must invoke
    the suite path, not a hand-maintained file list that silently rots.
    """
    doc = yaml.safe_load(CI_WORKFLOW.read_text(encoding="utf-8"))
    steps = [
        step
        for job in doc["jobs"].values()
        for step in job.get("steps", [])
        if isinstance(step, dict) and isinstance(step.get("run"), str)
    ]
    matching = [s for s in steps if re.search(r"pytest\s+-q\s+site/oss-tools\b", s["run"])]
    assert matching, "CI workflow has no step running the site/oss-tools pytest suite"
    for step in matching:
        assert step.get("continue-on-error") is not True, (
            "the oss-tools suite step must not mask its own failure"
        )
        assert not _MASK_RE.search(step["run"]), (
            f"the oss-tools suite step masks failure via {step['run']!r}"
        )
        assert "site/oss-tools" in step["run"]
    assert (REPO / "site" / "oss-tools").is_dir(), (
        "CI references a site/oss-tools suite directory that does not exist"
    )


def test_pages_workflow_exists_and_preserves_nojekyll() -> None:
    assert PAGES_WORKFLOW.is_file(), f"Missing Pages workflow: {PAGES_WORKFLOW}"
    doc = yaml.safe_load(PAGES_WORKFLOW.read_text(encoding="utf-8"))
    assert isinstance(doc, dict)
    steps = doc["jobs"]["deploy"]["steps"]
    upload_steps = [
        s for s in steps if isinstance(s, dict) and str(s.get("uses", "")).startswith("actions/upload-pages-artifact")
    ]
    assert len(upload_steps) == 1, f"Expected 1 upload-pages-artifact step, found {len(upload_steps)}"
    with_cfg = upload_steps[0].get("with", {})
    assert with_cfg.get("path") == "./site"
    assert with_cfg.get("include-hidden-files") is True


def test_30_second_landing_signals_present_in_readme_and_index() -> None:
    readme_text = README.read_text(encoding="utf-8")
    assert "## Demo reel (pinned)" in readme_text
    intro = readme_text.split("## Demo reel (pinned)", 1)[0]

    html_text = SITE_INDEX.read_text(encoding="utf-8")
    # LEVER G (attribute-quote unquoting) may ship `class=hero` unquoted;
    # match either spelling so the contract tracks semantics, not quoting.
    hero_match = re.search(r'<header class=["\']?hero["\']?>.*?</header>', html_text, re.S)
    assert hero_match, "site/index.html missing <header class=hero> block"
    hero = hero_match.group(0)

    for label, surface in (("README intro", intro), ("site/index.html hero", hero)):
        low = surface.lower()
        # 1. Judge calibration & Cohen's kappa
        assert ("cs 07" in low or "cs 08" in low or "cs 09" in low), f"{label} missing judge calibration CS ref"
        assert ("kappa" in low or "κ" in surface or "&kappa;" in surface), f"{label} missing kappa signal"
        # 2. Determinism & regression CI
        assert "run_all_benchmarks.py" in surface, f"{label} missing run_all_benchmarks.py"
        assert ("14/14" in surface or "14 reproduced" in surface), f"{label} missing 14/14 determinism count"
        assert "eval-regression-ci.yml" in surface, f"{label} missing eval-regression-ci.yml"
        # 3. CS 14 9-pool quota routing
        assert "cs 14" in low and ("9-pool" in low or "9 pools" in low), f"{label} missing CS 14 9-pool signal"
        assert "63/63" in surface and "18" in surface, f"{label} missing CS 14 63/63 & 18 burned rungs"
        # 4. CS 16 CUA grounding & ROI perceptual gate
        assert "cs 16" in low and "98.3%" in surface and "0%" in surface, f"{label} missing CS 16 grounding/FPR signal"
        # 5. Failure taxonomies & negative-enriched golden sets
        assert "failure taxonomy" in low, f"{label} missing failure taxonomy signal"
        assert ("golden set" in low or "negative-control" in low or "negative-enriched" in low), (
            f"{label} missing negative-enriched golden set signal"
        )


def test_cs14_nine_pool_and_cs16_cua_raw_hashes_match_readme() -> None:
    cs14 = json.loads((RUNS_DIR / "provider-routing-eval" / "results.json").read_text(encoding="utf-8"))
    assert cs14["scope"]["ladder_drift"]["drifted"] is False
    assert cs14["corpus"]["pools"] == 9
    cs14_sha_prefix = cs14["raw_sha256"][:12]
    assert cs14_sha_prefix == "4e875e668ffc"

    cs16 = json.loads((RUNS_DIR / "coordinate-ruler-perceptual-gate" / "results.json").read_text(encoding="utf-8"))
    assert cs16["headline"]["ruler_plus_som_hit_rate"] == 0.9833
    assert cs16["headline"]["ambient_noise_fpr_roi_primary"] == 0.0
    cs16_sha_prefix = cs16["raw_sha256"][:12]
    assert cs16_sha_prefix == "7df7f5b3f382"

    readme_text = README.read_text(encoding="utf-8")
    assert cs14_sha_prefix in readme_text, f"README missing CS 14 raw_sha256 prefix {cs14_sha_prefix}"
    assert cs16_sha_prefix in readme_text, f"README missing CS 16 raw_sha256 prefix {cs16_sha_prefix}"


def test_all_run_directories_accounted_for_in_readme_raw_table() -> None:
    import run_all_benchmarks as runner
    run_dirs = {
        d.name for d in sorted(RUNS_DIR.iterdir()) if d.is_dir() and not d.name.startswith(".")
    }
    assert len(run_dirs) >= 45, f"Expected >= 45 run directories, found {len(run_dirs)}"
    readme_text = README.read_text(encoding="utf-8")
    core_dirs = sorted({
        Path(str(spec["run"])).name
        for spec in (runner.BENCHMARKS + runner.ANALYSIS_BENCHMARKS)
        if spec.get("run")
    })
    missing = [name for name in core_dirs if f"runs/{name}/" not in readme_text]
    assert missing == [], f"README missing core benchmark runs/ coverage for: {missing}"
    assert len(core_dirs) == 14


def test_ci_contract_guard_is_non_vacuous() -> None:
    mutated_yaml = """
name: Broken CI
on:
  push:
    branches: ["main"]
permissions:
  contents: read
jobs:
  broken:
    runs-on: ubuntu-latest
    steps:
      - run: python3 -m pytest -q
"""
    mutated_doc = yaml.safe_load(mutated_yaml)
    errors = validate_ci_workflow_dict(mutated_doc)
    assert errors, "Expected non-empty errors for mutated CI workflow"
    joined = "\n".join(errors)
    assert "run_all_benchmarks.py --summary" in joined
    assert "git status --porcelain" in joined
    assert "pull_request" in joined


def test_ci_workflow_rejects_benchmark_failure_masking() -> None:
    """ET3 §2.2 pin: eval-regression-ci.yml must fail closed and reject failure masking."""
    base_doc = yaml.safe_load(CI_WORKFLOW.read_text(encoding="utf-8"))
    assert validate_ci_workflow_dict(base_doc) == []

    # Real workflow must not set continue-on-error: true anywhere
    for job in (base_doc.get("jobs") or {}).values():
        if isinstance(job, dict):
            assert job.get("continue-on-error") is not True
            for step in job.get("steps", []) or []:
                if isinstance(step, dict):
                    assert step.get("continue-on-error") is not True

    def _mutate_bench_step(mutator) -> dict:
        cloned = copy.deepcopy(base_doc)
        for job in cloned["jobs"].values():
            for step in job["steps"]:
                if isinstance(step, dict) and "run_all_benchmarks.py" in str(step.get("run", "")):
                    mutator(step)
                    return cloned
        raise AssertionError("run_all_benchmarks.py step missing from workflow")

    mutants = [
        ("continue-on-error", lambda s: s.__setitem__("continue-on-error", True)),
        ("or-true", lambda s: s.__setitem__("run", f"{s['run']} || true")),
        ("or-colon", lambda s: s.__setitem__("run", f"{s['run']} || :")),
        ("semi-true", lambda s: s.__setitem__("run", f"{s['run']}; true")),
        ("set-plus-e", lambda s: s.__setitem__("run", f"set +e\n{s['run']}")),
    ]
    for label, fn in mutants:
        errs = validate_ci_workflow_dict(_mutate_bench_step(fn))
        assert errs, f"validate_ci_workflow_dict failed to reject {label} masking mutant"


def test_run_all_benchmarks_exits_nonzero_if_any_of_14_reproducible_harnesses_differs(
    monkeypatch, tmp_path: Path
) -> None:
    """ET3 §2.2 pin: every one of the 14 reproducible harnesses forces non-zero exit on 'differs'."""
    import run_all_benchmarks as runner

    repro_specs = runner.BENCHMARKS + runner.ANALYSIS_BENCHMARKS
    assert len(repro_specs) == 14, f"Expected 14 reproducible specs, got {len(repro_specs)}"
    assert len(runner.BENCHMARKS) == 11 and len(runner.ANALYSIS_BENCHMARKS) == 3

    for target_spec in repro_specs:
        target_id = target_spec["id"]

        def _fake_runner(spec, _tid=target_id):
            if spec["id"] == _tid:
                return {
                    "status": "differs",
                    "note": "injected regression diff",
                    "diffs": [".headline.metric (1.0 vs 0.0)"],
                }
            return {"status": "reproduced", "note": "", "diffs": []}

        monkeypatch.setattr(runner, "run_harness", _fake_runner)
        monkeypatch.setattr(runner, "run_analysis", _fake_runner)
        monkeypatch.setattr(sys, "argv", ["run_all_benchmarks.py", "--summary"])
        rc = runner.main()
        assert rc == 1, f"Expected exit 1 when {target_id} returns differs, got {rc}"

    # End-to-end isolated subprocess mutation check on cs10 (zero mutation of real repo)
    shutil.copy2(REPO / "run_all_benchmarks.py", tmp_path / "run_all_benchmarks.py")
    src_cs10 = REPO / "runs" / "meta-mcp-firewall"
    dst_cs10 = tmp_path / "runs" / "meta-mcp-firewall"
    dst_cs10.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src_cs10, dst_cs10, ignore=shutil.ignore_patterns("__pycache__", ".deepeval"))

    results_path = dst_cs10 / "results.json"
    doc = json.loads(results_path.read_text(encoding="utf-8"))
    doc["headline"]["attack_recall"] = 0.0
    results_path.write_text(json.dumps(doc, indent=2), encoding="utf-8")

    proc = subprocess.run(
        [sys.executable, "run_all_benchmarks.py", "--only", "cs10"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 1, f"Expected subprocess rc=1 on mutated cs10, got {proc.returncode}"
    assert "DIFFERS" in proc.stdout, proc.stdout
    assert "FAIL: 1 benchmark(s) did not reproduce" in proc.stdout, proc.stdout
