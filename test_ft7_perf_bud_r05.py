import pytest

from ft7_perf_bud_r05 import (
    PerfBudError, check_assets, check_bundle, classify_kind, render_markdown,
)

ASSETS = [
    {"path": "index.html", "bytes": 50_000},
    {"path": "app.js", "bytes": 120_000},
    {"path": "poster.png", "bytes": 400_000},
]


def test_classify_and_defaults_flag_overages():
    assert classify_kind("x.webp") == "image"
    assert classify_kind("x.bin") == "other"
    report = check_assets("/demos/eval", ASSETS)
    assert report["ok"] is False
    kinds = {v["kind"] for v in report["violations"]}
    assert {"js", "image", "total"} <= kinds
    assert report["total_bytes"] == sum(a["bytes"] for a in ASSETS)
    assert "FAIL" in render_markdown(report)


def test_route_override_and_bundle():
    report = check_assets("/demos/eval", ASSETS,
                          budgets={"routes": {"/demos/eval": {"js": 200_000,
                                                              "image": 500_000,
                                                              "total": 1_000_000}}})
    assert report["ok"] is True
    bundle = check_bundle({"/demos/eval": ASSETS, "/demos/ok": [
        {"path": "index.html", "bytes": 10}]})
    assert bundle["ok"] is False and bundle["routes"]["/demos/ok"]["ok"] is True
    with pytest.raises(PerfBudError):
        check_assets("/demos/eval", [{"path": "a.js", "bytes": -1}])
