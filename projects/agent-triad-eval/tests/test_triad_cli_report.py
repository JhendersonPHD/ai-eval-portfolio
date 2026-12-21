"""CLI + report tests: artifacts, exit codes, byte-identical re-render."""
import json

import pytest

from agent_triad_eval.cli import main


# --------------------------------------------------------------------------
# list-axes
# --------------------------------------------------------------------------


def test_list_axes_prints_all_three(capsys):
    assert main(["list-axes"]) == 0
    out = capsys.readouterr().out
    for axis in ("completion", "faithfulness", "tool_reliability"):
        assert axis in out


# --------------------------------------------------------------------------
# run
# --------------------------------------------------------------------------


def test_run_writes_artifacts_and_prints_scores(tmp_path, capsys):
    out = tmp_path / "runs" / "oracle"
    assert main(["run", "--agent", "oracle", "--out", str(out)]) == 0
    printed = capsys.readouterr().out
    assert "composite" in printed
    results_path = out / "results.json"
    report_path = out / "report.html"
    assert results_path.exists() and report_path.exists()
    res = json.loads(results_path.read_text(encoding="utf-8"))
    assert res["agent"] == "oracle"
    assert res["composite"] == 1.0
    html = report_path.read_text(encoding="utf-8")
    assert html.startswith("<!DOCTYPE html>")
    assert "oracle" in html and "tool_reliability" in html


def test_run_axis_subset(tmp_path, capsys):
    out = tmp_path / "faith-only"
    assert main(["run", "--agent", "baseline", "--out", str(out), "--axes", "faithfulness"]) == 0
    res = json.loads((out / "results.json").read_text(encoding="utf-8"))
    assert res["axes_requested"] == ["faithfulness"]
    assert len(res["axes"]) == 1


def test_run_unknown_agent_exits_2(tmp_path, capsys):
    assert main(["run", "--agent", "nope", "--out", str(tmp_path / "x")]) == 2
    assert "unknown agent" in capsys.readouterr().err


def test_run_unknown_axis_exits_2(tmp_path, capsys):
    assert main(["run", "--agent", "oracle", "--out", str(tmp_path / "x"), "--axes", "bogus"]) == 2
    assert "unknown axis" in capsys.readouterr().err


def test_missing_required_args_exit_2():
    with pytest.raises(SystemExit) as ei:
        main(["run", "--out", "/tmp/whatever"])  # no --agent
    assert ei.value.code == 2
    with pytest.raises(SystemExit) as ei2:
        main([])  # no subcommand
    assert ei2.value.code == 2


# --------------------------------------------------------------------------
# report: byte-identical re-render from saved results
# --------------------------------------------------------------------------


def test_report_roundtrip_is_byte_identical(tmp_path):
    out = tmp_path / "run"
    assert main(["run", "--agent", "baseline", "--out", str(out)]) == 0
    original = (out / "report.html").read_bytes()
    rerendered = tmp_path / "again" / "report.html"
    assert main(["report", "--results", str(out / "results.json"), "--out", str(rerendered)]) == 0
    assert rerendered.read_bytes() == original


def test_report_renders_claim_chips_and_census(tmp_path):
    out = tmp_path / "faith"
    assert main(
        ["run", "--agent", "baseline", "--out", str(out), "--axes", "faithfulness"]
    ) == 0
    html = (out / "report.html").read_text(encoding="utf-8")
    assert "chip-supported" in html and "chip-contradicted" in html
    assert "Census" in html
    # escaping: fixture text contains no raw '<' but the renderer must escape anyway
    assert "&lt;script&gt;" not in html


def test_report_missing_results_exits_2(tmp_path, capsys):
    assert main(["report", "--results", str(tmp_path / "missing.json"), "--out", str(tmp_path / "r.html")]) == 2
    assert "cannot read" in capsys.readouterr().err
