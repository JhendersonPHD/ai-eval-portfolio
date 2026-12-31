import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from retry_latency_budget import demo_episodes, main, score_budgets  # noqa: E402


def _ep(tool, latencies, task="t1"):
    attempts = [{"ok": False, "latency_ms": 50}]
    attempts += [{"ok": True, "latency_ms": v} for v in latencies]
    return {"task_id": task, "tool": tool, "attempts": attempts}


def test_demo_scores_fetch_over_budget():
    r = score_budgets(demo_episodes())
    assert r["tools"]["search"]["p90_ms"] == 500.0
    assert r["tools"]["search"]["over_budget"] is False
    assert r["tools"]["fetch"]["p90_ms"] == 4500.0
    assert r["tools"]["fetch"]["over_budget"] is True
    assert r["all_within_budget"] is False


def test_first_attempt_latency_excluded_and_zero_leak():
    r = score_budgets([_ep("search", [100], task="SECRET-TASK-42")])
    assert r["tools"]["search"]["count"] == 1
    assert "SECRET-TASK-42" not in json.dumps(r)


def test_tool_less_groups_unknown_and_bad_input_raises():
    ep = _ep(None, [100])
    del ep["tool"]
    assert score_budgets([ep])["tools"]["unknown"]["count"] == 1
    for bad in ([{"a": 1}], [{"tool": "x", "attempts": []}],
                [{"tool": "x", "attempts": [{"ok": False}, {"ok": True, "latency_ms": "fast"}]}]):
        try:
            score_budgets(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")


def test_cli_demo_exit_and_json(tmp_path, capsys):
    assert main(["--demo", "--json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["tools"]["fetch"]["p90_ms"] == 4500.0
    p = tmp_path / "episodes.json"
    p.write_text(json.dumps([_ep("search", [100])]))
    assert main(["--input", str(p)]) == 0
    assert "ALL WITHIN BUDGET" in capsys.readouterr().out
