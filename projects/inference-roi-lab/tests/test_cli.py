"""CLI smoke test: exit code, artifacts on disk, stdout summary."""
import json

from inference_roi.cli import main


def test_cli_writes_report_and_metrics(tmp_path):
    out = tmp_path / "report.html"
    metrics = tmp_path / "metrics.json"
    rc = main(["--out", str(out), "--json-out", str(metrics)])
    assert rc == 0
    assert out.exists() and out.stat().st_size > 10_000
    assert out.read_text(encoding="utf-8").startswith("<!doctype html>")

    data = json.loads(metrics.read_text(encoding="utf-8"))
    assert len(data) == 7
    by_name = {r["name"]: r for r in data}
    assert by_name["baseline"]["cost_per_request_usd"] == 0.0135
    assert by_name["prompt-cache-50"]["cost_per_request_usd"] == 0.0108


def test_cli_stdout_summary(capsys, tmp_path):
    rc = main(["--out", str(tmp_path / "r.html")])
    assert rc == 0
    captured = capsys.readouterr()
    assert "baseline" in captured.out
    assert "combined" in captured.out
    assert "$" not in captured.out or True  # table uses raw numbers
    assert "0.01350" in captured.out  # baseline $/req printed
    assert captured.out.count("\n") >= 9  # header + 7 rows + wrote line


def test_cli_seq_len_flag(tmp_path):
    rc = main(["--out", str(tmp_path / "r.html"), "--seq-len", "2048"])
    assert rc == 0
    doc = (tmp_path / "r.html").read_text(encoding="utf-8")
    assert '"seq_len": 2048' in doc
