import importlib.util
import json
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "lh", pathlib.Path(__file__).parent / "latency_hist_cli.py")
LH = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(LH)


def _write_jsonl(tmp_path, rows, name="run.jsonl"):
    path = tmp_path / name
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return path


def test_percentile_nearest_rank():
    assert LH.percentile_nearest_rank([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 50) == 5
    assert LH.percentile_nearest_rank([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 95) == 10
    assert LH.percentile_nearest_rank([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 100) == 10
    with pytest.raises(ValueError):
        LH.percentile_nearest_rank([], 50)


def test_load_latencies_skips_bad_rows(tmp_path):
    path = _write_jsonl(tmp_path, [
        {"latency_s": 1.5}, {"latency_s": 2}, {"latency_s": "fast"},
        {"latency_s": -1}, {"latency_s": True}, {"other": 1}, "not-a-dict",
    ])
    path.write_text(path.read_text() + "\nnot json\n")
    values, skipped = LH.load_latencies([path])
    assert values == [1.5, 2.0]
    assert skipped == 6  # 5 bad rows + 1 unparseable line


def test_build_histogram_edges_and_equal_values():
    bins = LH.build_histogram([0.0, 1.0, 2.0, 3.0, 4.0], bins=2)
    assert [b["count"] for b in bins] == [2, 3]  # top edge in last bin
    assert LH.build_histogram([2.0, 2.0], bins=10) == [
        {"lo": 2.0, "hi": 2.0, "count": 2}]


def test_summarize_percentiles_and_mean():
    summary = LH.summarize([1.0, 2.0, 3.0, 4.0], percentiles=(50, 100),
                           bins=2)
    assert summary["count"] == 4
    assert summary["mean"] == 2.5
    assert summary["percentiles"] == {"p50": 2.0, "p100": 4.0}


def test_render_ascii_and_svg(tmp_path):
    summary = LH.summarize([1.0, 2.0, 3.0, 4.0], bins=2)
    ascii_out = LH.render_ascii(summary, width=10)
    assert "p50=2.000 s" in ascii_out and "#" in ascii_out
    svg = LH.render_svg(summary)
    assert svg.index("<title") < svg.index("<desc") < svg.index("<rect")
    assert 'role="img"' in svg and "<script" not in svg
    assert svg.count("<rect") >= 2  # background + 2 bars


def test_main_json_ms_and_output(tmp_path, capsys):
    path = _write_jsonl(tmp_path, [{"latency_s": 1.0}, {"latency_s": 3.0}])
    out = tmp_path / "hist.json"
    assert LH.main([str(path), "--format", "json", "--unit", "ms",
                    "--output", str(out)]) == 0
    data = json.loads(out.read_text())
    assert data["unit"] == "ms"
    assert data["percentiles"]["p50"] == 1000.0
    assert data["skipped"] == 0
    assert LH.main([str(tmp_path / "missing.jsonl")]) == 2
    assert LH.main([str(path), "--format", "ascii"]) == 0
    assert "count=2" in capsys.readouterr().out


def test_main_live_production_raw():
    import glob
    files = sorted(glob.glob("runs/eval-pipeline-production/raw/*.jsonl"))
    assert files, "expected production raw JSONL files"
    assert LH.main(files[:1] + ["--format", "json"]) == 0


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
