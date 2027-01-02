from wt4_err_tax_q48 import classify_episode, taxonomize_episodes


def test_each_category():
    assert classify_episode([{"action": "click", "hit": False}])["category"] == "grounding_miss"
    assert classify_episode([{"latency_ms": 30001}])["category"] == "timeout"
    assert classify_episode([{"latency_s": 31}])["category"] == "timeout"
    assert classify_episode([{"status": "parse_error"}])["category"] == "parse_error"
    assert classify_episode([{"parse_ok": False}])["category"] == "parse_error"
    loop = [{"action": "click", "target": "btn"}] * 3
    assert classify_episode(loop)["category"] == "nav_loop"
    assert classify_episode({"success": True, "steps": []})["category"] == "success"
    assert classify_episode([{"action": "click"}])["category"] == "unknown"


def test_earliest_signal_and_precedence():
    # grounding at step 0 beats timeout at step 1
    result = classify_episode([{"hit": False}, {"latency_ms": 99999}])
    assert result["category"] == "grounding_miss" and result["step_index"] == 0
    # same step: parse beats timeout (latency also over threshold)
    result = classify_episode([{"status": "parse_error", "latency_ms": 99999}])
    assert result["category"] == "parse_error"
    # two repeats is not a loop; three is
    assert classify_episode([{"action": "click", "target": "btn"}] * 2)["category"] == "unknown"
    assert classify_episode([{"action": "click", "target": "btn"}] * 3,
                            min_loop_run=2)["category"] == "nav_loop"


def test_batch_report():
    entries, report = taxonomize_episodes([
        {"id": "a", "success": True, "steps": []},
        {"id": "b", "steps": [{"hit": False}]},
        {"id": "c", "steps": [{"latency_ms": 40000}]},
        {"id": "d", "steps": [{"status": "parse_error"}]},
    ])
    assert report["episodes"] == 4 and report["counts"]["success"] == 1
    assert report["counts"]["grounding_miss"] == 1
    assert report["shares"]["success"] == 0.25
    assert report["failed_shares"]["timeout"] == round(1 / 3, 4)
    assert report["dominant"] in ("grounding_miss", "timeout", "parse_error")
    assert entries[1]["id"] == "b"
    assert taxonomize_episodes([])[1]["dominant"] is None
