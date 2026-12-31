"""Wave 1028: per-tool retry latency percentiles in mcp_recovery_scorer."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "mcp_recovery_scorer", Path(__file__).with_name("mcp_recovery_scorer.py"))
mrs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mrs)


def _ep(tool, latencies):
    attempts = [{"ok": False, "error_kind": "timeout", "latency_ms": 999}]
    attempts += [{"ok": True, "latency_ms": lat} for lat in latencies]
    ep = {"attempts": attempts}
    if tool is not None:
        ep["tool"] = tool
    return ep


    r = mrs.score_episodes([_ep("search", list(range(10, 101, 10)))], max_attempts=11)
    # 10 retry latencies 10..100 -> p50=50 (rank 5), p90=90, p99=100
    s = r["per_tool_retry_latency"]["search"]
    assert s == {"count": 10, "mean": 55.0, "min": 10.0, "max": 100.0,
                 "p50": 50.0, "p90": 90.0, "p99": 100.0}


def test_first_attempt_latency_excluded():
    r = mrs.score_episodes([_ep("t", [42])])
    assert r["per_tool_retry_latency"]["t"]["count"] == 1
    assert r["per_tool_retry_latency"]["t"]["p50"] == 42.0


def test_tool_less_groups_as_unknown_and_missing_latency_skipped():
    ep = {"attempts": [{"ok": False, "error_kind": "server"},
                       {"ok": True},  # no latency_ms
                       {"ok": True, "latency_ms": 7}]}
    r = mrs.score_episodes([ep])
    assert r["per_tool_retry_latency"] == {
        "unknown": {"count": 1, "mean": 7.0, "min": 7.0, "max": 7.0,
                    "p50": 7.0, "p90": 7.0, "p99": 7.0}}


def test_no_retries_empty_latency_map():
    r = mrs.score_episodes([{"tool": "t", "attempts": [{"ok": True, "latency_ms": 5}]}])
    assert r["per_tool_retry_latency"] == {}


def test_latency_and_tool_validation():
    for bad in ([{"tool": "  ", "attempts": [{"ok": True}]}],
                [{"tool": "t", "attempts": [{"ok": True, "latency_ms": -1}]}],
                [{"tool": "t", "attempts": [{"ok": True, "latency_ms": True}]}]):
        try:
            mrs.score_episodes(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")


def test_demo_still_scores():
    r = mrs.score_episodes(mrs.DEMO_EPISODES)
    assert r["total"] == 5 and r["per_tool_retry_latency"] == {}
