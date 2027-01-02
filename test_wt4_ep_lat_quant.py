import pytest

from wt4_ep_lat_quant import (episode_latency_report,
                              episode_latency_summary, latency_percentiles,
                              percentile, step_latencies)


def test_percentile_linear_interpolation():
    assert percentile([10, 20, 30, 40], 50) == 25.0
    assert percentile([10, 20, 30, 40], 95) == 38.5
    assert percentile([10, 20, 30, 40], 0) == 10.0
    assert percentile([10, 20, 30, 40], 100) == 40.0
    assert percentile([7], 95) == 7.0
    assert latency_percentiles([10, 20, 30, 40]) == {"p50": 25.0, "p95": 38.5}
    assert latency_percentiles(list(range(1, 101)))["p95"] == 95.05


def test_percentile_validation():
    with pytest.raises(ValueError):
        percentile([], 50)
    with pytest.raises(ValueError):
        percentile([1], 101)
    with pytest.raises(ValueError):
        percentile([-1], 50)
    with pytest.raises(ValueError):
        percentile([float("nan")], 50)


def test_step_latency_extraction():
    trace = [{"latency_ms": 12}, {"duration_s": 0.5}, 30,
             {"elapsed_ms": 4}]
    assert step_latencies(trace) == [12.0, 500.0, 30.0, 4.0]
    assert step_latencies({"steps": [{"dt_ms": 9}]}) == [9.0]
    with pytest.raises(ValueError):
        step_latencies([{"action": "click"}])
    with pytest.raises(ValueError):
        step_latencies({"no_steps": []})


def test_episode_report_pools_across_episodes():
    episodes = [[{"latency_ms": 10}, {"latency_ms": 20}],
                [{"latency_ms": 30}, {"latency_ms": 40}]]
    report = episode_latency_report(episodes)
    assert report["schema"] == "l3-portfolio/wt4-ep-lat-quant/v1"
    assert report["episodes"] == 2
    assert report["overall"] == {"count": 4, "p50": 25.0, "p95": 38.5,
                                 "mean": 25.0, "min": 10.0, "max": 40.0}
    assert report["episodes_detail"][0]["p50"] == 15.0
    assert episode_latency_summary([])["p50"] is None
    assert episode_latency_report([])["overall"]["count"] == 0
