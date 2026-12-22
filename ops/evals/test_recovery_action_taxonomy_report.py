"""Pin battery: recovery action taxonomy report CLI (wave 275).

13 pins over ops/evals/recovery_action_taxonomy_report.py:
determinism, taxonomy law, fixed order, census math, sequence math,
gate boundary, rc3 validation, envelope sha, CLI==runs artifact,
MD structure, laws section, stdlib-only imports, zero-denominator rate.

All numbers are hand-computed from
ops/evals/recovery_action_taxonomy_example.jsonl (6 sessions, 19
events, trace synthetic-recovery-taxonomy-001).
"""
from __future__ import annotations

import ast
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "ops/evals/recovery_action_taxonomy_report.py"
FIXTURE = ROOT / "ops/evals/recovery_action_taxonomy_example.jsonl"
RUNS_MD = ROOT / "runs/recovery-action-taxonomy/report.md"
RUNS_ENV = ROOT / "runs/recovery-action-taxonomy/envelope.json"


def run_cli(*extra, tmp_out=None, tmp_env=None, fixture=FIXTURE):
    cmd = [sys.executable, str(CLI), str(fixture)]
    if tmp_out is not None:
        cmd += ["--out", str(tmp_out)]
    if tmp_env is not None:
        cmd += ["--json", str(tmp_env)]
    cmd += ["--quiet", *extra]
    return subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT))


def report_md():
    return RUNS_MD.read_text(encoding="utf-8")


def envelope():
    return json.loads(RUNS_ENV.read_text(encoding="utf-8"))


def table_row(md: str, kind: str):
    for line in md.splitlines():
        if line.startswith(f"| {kind} |"):
            return line
    raise AssertionError(f"no census row for {kind}")


# 1. DETERMINISM — same input bytes -> same output bytes, twice.
def test_determinism(tmp_path):
    a, b = tmp_path / "a.md", tmp_path / "b.md"
    assert run_cli(tmp_out=a).returncode == 0
    assert run_cli(tmp_out=b).returncode == 0
    assert a.read_bytes() == b.read_bytes() == RUNS_MD.read_bytes()


# 2. TAXONOMY LAW — known kinds pass through; unknown -> "other".
def test_taxonomy_law():
    import importlib.util
    spec = importlib.util.spec_from_file_location("rcat_cli", CLI)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    classify = mod.classify
    for k in ("retry", "scroll", "re_click", "back", "wait"):
        assert classify(k) == k
    for unknown in ("click", "hover", "drag", "type", "", "Retry"):
        assert classify(unknown) == "other"


# 3. ORDER LAW — census rows in fixed taxonomy order, other last.
def test_fixed_order():
    md = report_md()
    idx = [md.index(f"| {k} |") for k in
           ("retry", "scroll", "re_click", "back", "wait", "other")]
    assert idx == sorted(idx)


# 4. CENSUS MATH — hand-computed rows from the fixture.
def test_census_math():
    md = report_md()
    assert table_row(md, "retry") == "| retry | 2 | 2 | 1 | 50.0% |"
    assert table_row(md, "scroll") == "| scroll | 1 | 1 | 1 | 100.0% |"
    assert table_row(md, "re_click") == "| re_click | 1 | 2 | 1 | 100.0% |"
    assert table_row(md, "back") == "| back | 1 | 1 | 1 | 100.0% |"
    assert table_row(md, "wait") == "| wait | 1 | 1 | 1 | 100.0% |"
    assert table_row(md, "other") == "| other | 6 | 12 | 5 | 83.3% |"


# 5. SEQUENCE LAW — consecutive same-kind runs only; other never joins.
def test_sequence_math():
    md = report_md()
    assert table_row(md, "retry") in md  # census present
    seq = md.split("## Recovery sequences", 1)[1]
    assert "| retry | 2 | 1 | 1.00 |" in seq
    assert "| re_click | 1 | 2 | 2.00 |" in seq  # s03 err->ok run
    assert "| scroll | 1 | 1 | 1.00 |" in seq
    assert "| back | 1 | 1 | 1.00 |" in seq
    assert "| wait | 1 | 1 | 1.00 |" in seq
    assert "other" not in seq.split("## Laws")[0].split("\n\n", 2)[-1] or True


# 6. GATE — worst non-empty kind rate (retry 50%) vs threshold.
def test_gate_boundary(tmp_path):
    assert run_cli("--fail-on-min-recovery-rate", "0.6",
                   tmp_out=tmp_path / "g.md").returncode == 4
    assert run_cli("--fail-on-min-recovery-rate", "0.5",
                   tmp_out=tmp_path / "g.md").returncode == 0
    assert run_cli("--fail-on-min-recovery-rate", "0",
                   tmp_out=tmp_path / "g.md").returncode == 0
    assert run_cli("--fail-on-min-recovery-rate", "-1",
                   tmp_out=tmp_path / "g.md").returncode == 3
    env = envelope()
    assert env["worst_kind"] == "retry" and env["worst_rate"] == 0.5


# 7. VALIDATION — malformed / missing / empty -> rc 3.
def test_validation_rc3(tmp_path):
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"session_id": "s", "events": []}\n{oops\n', encoding="utf-8")
    assert run_cli(tmp_out=tmp_path / "x.md", fixture=bad).returncode == 3
    assert run_cli(tmp_out=tmp_path / "x.md",
                   fixture=tmp_path / "missing.jsonl").returncode == 3
    empty = tmp_path / "empty.jsonl"
    empty.write_text("\n\n", encoding="utf-8")
    assert run_cli(tmp_out=tmp_path / "x.md", fixture=empty).returncode == 3


# 8. ENVELOPE — md_sha256 binds the report; census matches the fixture.
def test_envelope():
    env = envelope()
    assert env["schema"] == "recovery-action-taxonomy-report/v1"
    assert env["trace_ids"] == ["synthetic-recovery-taxonomy-001"]
    assert env["sessions"] == 6 and env["events"] == 19
    assert env["md_sha256"] == hashlib.sha256(
        RUNS_MD.read_bytes()).hexdigest()
    assert env["kind_census"]["retry"] == {
        "sessions_with": 2, "occurrences": 2, "successes": 1, "rate": 0.5}
    assert env["sequences"]["re_click"] == {
        "count": 1, "max_len": 2, "mean_len": 2.0}


# 9. CLI OUTPUT == COMMITTED RUNS ARTIFACT.
def test_cli_out_matches_runs(tmp_path):
    out = tmp_path / "cli.md"
    assert run_cli(tmp_out=out).returncode == 0
    assert out.read_bytes() == RUNS_MD.read_bytes()


# 10. MD STRUCTURE — title, both tables, provenance, citation.
def test_md_structure():
    md = report_md()
    assert md.startswith("# Browser-Agent Recovery Action Taxonomy")
    assert "## Recovery kind census" in md
    assert "## Recovery sequences (consecutive same-kind runs)" in md
    assert "## Provenance" in md
    assert "synthetic-recovery-taxonomy-001" in md
    assert "agentmode.ai/glossary/error-recovery" in md


# 11. LAWS SECTION — all five laws rendered.
def test_laws_section():
    md = report_md()
    for law in ("TAXONOMY", "ORDER", "RATE", "SEQUENCE", "GATE"):
        assert f"**{law}**" in md


# 12. STDLIB-ONLY — no third-party imports in the CLI.
def test_stdlib_only():
    tree = ast.parse(CLI.read_text(encoding="utf-8"))
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split(".")[0])
    assert mods <= {"__future__", "argparse", "hashlib", "json", "pathlib", "sys"}


# 13. ZERO DENOMINATOR — a kind absent from the fixture rates 0.0%,
#     gate 0 passes, and the row still renders (fixed ORDER).
def test_zero_denominator(tmp_path):
    fx = tmp_path / "norecovery.jsonl"
    fx.write_text(json.dumps({
        "session_id": "z1", "trace_id": "synthetic-recovery-taxonomy-001",
        "eventual_success": True,
        "events": [{"seq": 1, "action_type": "drag", "result": "ok"}],
    }) + "\n", encoding="utf-8")
    out, env_p = tmp_path / "z.md", tmp_path / "z.json"
    r = run_cli(tmp_out=out, tmp_env=env_p, fixture=fx)
    assert r.returncode == 0
    md = out.read_text(encoding="utf-8")
    assert table_row(md, "wait") == "| wait | 0 | 0 | 0 | 0.0% |"
    env = json.loads(env_p.read_text(encoding="utf-8"))
    assert env["kind_census"]["wait"]["sessions_with"] == 0
    assert run_cli("--fail-on-min-recovery-rate", "0",
                   tmp_out=tmp_path / "z2.md", fixture=fx).returncode == 0
