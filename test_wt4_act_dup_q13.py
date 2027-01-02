from wt4_act_dup_q13 import dedupe_trace, dedupe_traces, is_redundant


def test_collapse_consecutive_waits_merges_duration():
    steps = [{"action": "click", "target": "btn"},
             {"action": "wait", "duration_ms": 100},
             {"action": "Wait", "duration_ms": 200},
             {"action": "noop"},
             {"action": "type", "text": "hi"}]
    deduped, report = dedupe_trace(steps)
    assert [s["action"] for s in deduped] == ["click", "wait", "type"]
    assert deduped[1]["merged_count"] == 3
    assert deduped[1]["merged_duration_ms"] == 300.0
    assert report["removed"] == 2 and report["runs_collapsed"] == 1
    assert "merged_count" not in steps[1]  # input not mutated


def test_non_consecutive_and_real_actions_untouched():
    steps = [{"action": "wait"}, {"action": "click"}, {"action": "wait"},
             {"action": "click"}, {"action": "click"}]
    deduped, report = dedupe_trace(steps)
    assert len(deduped) == 5 and report["removed"] == 0
    assert deduped[0] is steps[0]  # single waits pass through as-is


def test_string_tuple_steps_and_custom_set():
    deduped, report = dedupe_trace(["wait", "sleep", ("click", 1, 2)])
    assert deduped == ["wait", ("click", 1, 2)] and report["removed"] == 1
    assert is_redundant({"type": "no-op"}) and not is_redundant({"action": "click"})
    deduped, _ = dedupe_trace([{"action": "think"}, {"action": "think"}],
                              redundant_actions={"think"})
    assert len(deduped) == 1


def test_batch_report_and_empty():
    entries, report = dedupe_traces([
        {"id": "t1", "steps": [{"action": "wait"}, {"action": "wait"}]},
        [{"action": "click"}],
    ])
    assert report["traces"] == 2 and report["removed"] == 1
    assert entries[0]["id"] == "t1" and entries[1]["id"] is None
    assert dedupe_trace([])[1]["original_steps"] == 0
