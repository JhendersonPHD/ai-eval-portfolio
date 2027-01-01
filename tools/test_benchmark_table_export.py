import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from benchmark_table_export import (  # noqa: E402
    build_markdown, extract_rows, infer_columns, main, render_table, sort_rows,
)

ROWS = [
    {"model": "b-model", "accuracy": 0.8, "latency_ms": 120, "note": "a|b\nsecond"},
    {"model": "a-model", "accuracy": 0.9, "latency_ms": 100},
    {"model": "c-model", "accuracy": None, "latency_ms": 200, "extra": "x"},
]


def test_extract_rows_shapes():
    assert extract_rows(ROWS)[0] == ROWS
    assert extract_rows({"results": ROWS})[0] == ROWS
    assert extract_rows({"rows": ROWS})[0] == ROWS
    assert extract_rows({"entries": ROWS})[0] == ROWS
    assert extract_rows({"metrics": ROWS})[1]
    assert extract_rows([])[1] and extract_rows([1, 2])[1] and extract_rows("x")[1]


def test_infer_columns_first_seen_union_and_exclude():
    assert infer_columns(ROWS) == ["model", "accuracy", "latency_ms", "note", "extra"]
    assert infer_columns(ROWS, exclude=("extra",)) == ["model", "accuracy", "latency_ms", "note"]


def test_render_alignment_escaping_and_missing():
    md = render_table(ROWS, ["model", "accuracy", "latency_ms", "note"])
    lines = md.splitlines()
    assert lines[0] == "| model | accuracy | latency_ms | note |"
    assert lines[1] == "| --- | ---: | ---: | --- |"  # numeric right-aligned
    assert "| a-model | 0.9 | 100 |  |" in lines  # missing -> empty cell
    assert "| b-model | 0.8 | 120 | a\\|b<br>second |" in lines
    assert "| c-model |  | 200 |  |" in lines


def test_sort_numeric_missing_last_both_directions():
    asc = sort_rows(ROWS, [("accuracy", False)])
    assert [r["model"] for r in asc] == ["b-model", "a-model", "c-model"]
    desc = sort_rows(ROWS, [("accuracy", True)])
    assert [r["model"] for r in desc] == ["a-model", "b-model", "c-model"]
    # string sort, missing last
    assert [r["model"] for r in sort_rows(ROWS, [("note", False)])] == ["b-model", "a-model", "c-model"]

def test_build_markdown_title_caption_and_precision():
    md = build_markdown(ROWS[:1], ["model", "accuracy"], title="Benchmarks",
                        caption="n=1 smoke", precision=2)
    assert md.startswith("## Benchmarks\n\n*n=1 smoke*\n\n| model | accuracy |")
    assert "| b-model | 0.80 |" in md


def _write(tmp_path, payload):
    src = tmp_path / "eval.json"
    src.write_text(json.dumps(payload))
    return src


def test_main_stdout_json_and_out(tmp_path, capsys):
    src = _write(tmp_path, {"benchmarks": ROWS})
    assert main([str(src), "--sort", "accuracy:desc", "--columns", "model,accuracy"]) == 0
    out = capsys.readouterr().out
    assert out.index("a-model") < out.index("b-model")  # sorted desc
    assert main([str(src), "--json"]) == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["row_count"] == 3 and summary["numeric_columns"] == ["accuracy", "latency_ms"]
    dest = tmp_path / "nested" / "table.md"
    assert main([str(src), "--out", str(dest), "--title", "T"]) == 0
    assert dest.read_text().startswith("## T\n")


def test_main_errors(tmp_path, capsys):
    src = _write(tmp_path, {"rows": ROWS})
    assert main([str(src), "--columns", "model,nope"]) == 2
    assert main([str(src), "--sort", "accuracy"]) == 2
    assert main([str(src), "--sort", "accuracy:sideways"]) == 2
    assert main([str(src), "--sort", "extra:asc", "--columns", "model"]) == 2
    assert main([str(tmp_path / "missing.json")]) == 2
    assert main([str(_write(tmp_path, {"rows": []}))]) == 2
    assert "error" in capsys.readouterr().err
