import json, subprocess, sys
from pathlib import Path
from tools.eval_leaderboard_html_cli import InputError, load_results, rank, render_html

CLI = Path(__file__).with_name("eval_leaderboard_html_cli.py")
DATA = [{"model": "weak", "accuracy": 0.5, "latency_ms": 10},
        {"model": "strong", "accuracy": 0.9, "latency_ms": 200},
        {"model": "mid", "accuracy": 0.7, "latency_ms": 50},
        {"model": "no-metric", "latency_ms": 5}]


def test_ranking_and_missing_last():
    ranked = rank(load_results(DATA))
    assert [r["model"] for r in ranked] == ["strong", "mid", "weak", "no-metric"]
    assert ranked[0]["rank"] == 1 and ranked[-1]["rank"] is None and ranked[-1]["missing"] is True
    assert [r["model"] for r in rank(load_results(DATA), "latency_ms", "lower")] == [
        "no-metric", "weak", "mid", "strong"]


def test_render_escapes_and_highlights_top():
    page = render_html(rank(load_results(
        [{"model": "<script>alert(1)</script>", "accuracy": 0.99},
         {"model": "plain", "accuracy": 0.1}])), "accuracy", "higher")
    assert "<script>alert(1)</script>" not in page and "&lt;script&gt;" in page
    assert '<tr class="top">' in page and "<table>" in page and "<caption>" in page
    assert "http://" not in page and "<link" not in page and "src=" not in page


def test_validation():
    for bad in (42, [], {"results": []}, [{"accuracy": 0.5}], [{"model": "m", "accuracy": True}]):
        try:
            rank(load_results(bad))
            assert bad == [{"model": "m", "accuracy": True}]  # bool metric -> missing, not error
        except InputError:
            pass
    assert rank(load_results([{"model": "m", "accuracy": True}]))[0]["missing"] is True


def test_cli_out_and_stdin(tmp_path):
    f = tmp_path / "results.json"; f.write_text(json.dumps({"results": DATA}))
    out = tmp_path / "board.html"
    r = subprocess.run([sys.executable, str(CLI), str(f), "--out", str(out)], capture_output=True, text=True)
    assert r.returncode == 0 and out.read_text().index("strong") < out.read_text().index("weak")
    r = subprocess.run([sys.executable, str(CLI), "-"], input=json.dumps(DATA), capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.startswith("<!DOCTYPE html>")
    r = subprocess.run([sys.executable, str(CLI), "-"], input="[]", capture_output=True, text=True)
    assert r.returncode == 2
