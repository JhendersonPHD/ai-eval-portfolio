import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import retry_latency_budget as rlb  # noqa: E402


def _ep(tool, retry_latencies, task="t1"):
    attempts = [{"ok": False, "latency_ms": 10}]
    attempts += [{"ok": True, "latency_ms": v} for v in retry_latencies]
    return {"task_id": task, "tool": tool, "attempts": attempts}


def test_default_p90_unchanged():
    r = rlb.score_budgets(rlb.demo_episodes())
    assert r["percentile"] == 90
    assert r["tools"]["search"]["p90_ms"] == 500.0
    assert r["tools"]["fetch"]["p90_ms"] == 4500.0


def test_percentile_nearest_rank():
    eps = [_ep("search", [100, 200, 300, 400])]
    assert rlb.score_budgets(eps, percentile=50)["tools"]["search"]["p50_ms"] == 200.0
    assert rlb.score_budgets(eps, percentile=99)["tools"]["search"]["p99_ms"] == 400.0
    assert rlb.score_budgets(eps, percentile=1)["tools"]["search"]["p1_ms"] == 100.0
    assert "p90_ms" not in rlb.score_budgets(eps, percentile=50)["tools"]["search"]


def test_percentile_bounds():
    for bad in (0, 100, -1, 90.5, True, "90"):
        try:
            rlb.score_budgets([_ep("search", [100])], percentile=bad)
        except ValueError:
            continue
        raise AssertionError(f"percentile {bad!r} accepted")


def test_cli_percentile_text_and_json(capsys):
    rc = rlb.main(["--demo", "--percentile", "50"])
    out = capsys.readouterr().out
    assert rc == 1 and "p50=300.0ms" in out and "p50=4500.0ms" in out
    rc = rlb.main(["--demo", "--percentile", "50", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 1 and payload["percentile"] == 50
    assert payload["tools"]["search"]["p50_ms"] == 300.0
    assert rlb.main(["--demo", "--percentile", "100"]) == 2
    assert rlb.main(["--demo"]) == 1  # default still p90, demo over budget
