#!/usr/bin/env python3
"""24-check battery + pytest suite for eval_cost_pareto_frontier_html.py.

Standalone: ``python3 tools/test_eval_cost_pareto_frontier_html.py``
prints ``N/24 passed`` and exits 0/1. Pytest collects the same
``test_*`` functions (each takes ``tmp_path``).
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "pcf_tool", HERE / "eval_cost_pareto_frontier_html.py"
)
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

FIXTURE = (HERE / "eval_cost_pareto_frontier_example.jsonl").read_text(encoding="utf-8")
LINE = (
    "pcf: rc=0 verdict=PASS runs=8 frontier=5 best=r1/model-A "
    "acc=0.9500 cost=30"
)


def _run(tmp: Path, jsonl_text: str, *extra: str, jsonl_path: Path | None = None):
    """Run the CLI; return (rc, stdout_line, html_text)."""
    jl = jsonl_path if jsonl_path is not None else tmp / "in.jsonl"
    if jsonl_path is None:
        jl.write_text(jsonl_text, encoding="utf-8")
    out = tmp / "card.html"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = tool.main(["--jsonl", str(jl), "--out", str(out), *extra])
    text = out.read_text(encoding="utf-8") if out.exists() else ""
    return rc, buf.getvalue().strip(), text


def test_01_fixture_rc_pass(tmp_path: Path) -> None:
    rc, _, _ = _run(tmp_path, FIXTURE)
    assert rc == 0, rc  # gate 5 pass, no findings


def test_02_report_line_exact(tmp_path: Path) -> None:
    _, line, _ = _run(tmp_path, FIXTURE)
    assert line == LINE, line


def test_03_bom_prefix(tmp_path: Path) -> None:
    _, _, text = _run(tmp_path, FIXTURE)
    assert text.startswith("\ufeff")


def test_04_html_sha256_pins_body(tmp_path: Path) -> None:
    _, _, text = _run(tmp_path, FIXTURE)
    marker = "html_sha256: "
    sha = text.split(marker, 1)[1].split("<", 1)[0].strip()
    assert len(sha) == 64
    assert hashlib.sha256(text.replace(sha, "", 1).encode("utf-8")).hexdigest() == sha


def test_05_determinism_two_runs(tmp_path: Path) -> None:
    _, _, a = _run(tmp_path, FIXTURE)
    _, _, b = _run(tmp_path, FIXTURE)
    assert a == b


def test_06_record_order_invariance(tmp_path: Path) -> None:
    _, _, base = _run(tmp_path, FIXTURE)
    lines = FIXTURE.splitlines()
    _, _, shuf = _run(tmp_path, "\n".join(reversed(lines)) + "\n")
    assert shuf == base


def test_07_frontier_membership(tmp_path: Path) -> None:
    _, line, text = _run(tmp_path, FIXTURE)
    assert "frontier=5" in line
    par = text.split('class="par"', 1)[1].split("</tr>", 1)[0]
    ids = [f">{r}<" for r in ("r1", "r2", "r3", "r5", "r6")]
    body = par.split(">", 1)[1]
    for rid in ("r1", "r2", "r3", "r5", "r6"):
        assert rid in body, rid
    for rid in ("r4", "r7", "r8"):
        assert rid not in body, rid


def test_08_on_frontier_marks(tmp_path: Path) -> None:
    _, _, text = _run(tmp_path, FIXTURE)
    for rid in ("r1", "r2", "r3", "r5", "r6"):
        assert f'<th scope="row">{rid}</th>' in text
    # yes/no cells: 5 yes, 3 no
    assert text.count("<td>yes</td>") == 5
    assert text.count("<td>no</td>") == 3


def test_09_gate_breach_rc3(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, FIXTURE, "--min-frontier", "6")
    assert rc == 3
    assert "verdict=FAIL" in line


def test_10_gate_breach_fail_on_verdict_rc4(tmp_path: Path) -> None:
    rc, _, _ = _run(tmp_path, FIXTURE, "--min-frontier", "6", "--fail-on-verdict")
    assert rc == 4


def test_11_gate_inclusive_at_frontier_size(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, FIXTURE, "--min-frontier", "5")
    assert rc == 0
    assert "verdict=PASS" in line


def test_12_bad_rows_empty(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, "\n")
    assert rc == 2 and "bad_rows" in line


def test_13_bad_name_missing_file(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, "", jsonl_path=tmp_path / "nope.jsonl")
    assert rc == 2 and "bad_name" in line


def test_14_bad_json(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, "not json\n")
    assert rc == 2 and "bad_json" in line


def test_15_bad_record(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, "[1, 2]\n")
    assert rc == 2 and "bad_record" in line


def test_16_bad_run_id(tmp_path: Path) -> None:
    rc, line, _ = _run(
        tmp_path, '{"model": "m", "accuracy": 0.5, "cost_per_1k": 1}\n'
    )
    assert rc == 2 and "bad_run_id" in line
    dup = FIXTURE + '{"run": "r1", "model": "m", "accuracy": 0.5, "cost_per_1k": 1}\n'
    rc, line, _ = _run(tmp_path, dup)
    assert rc == 2 and "bad_run_id" in line


def test_17_bad_accuracy(tmp_path: Path) -> None:
    rc, line, _ = _run(
        tmp_path, '{"run": "a", "model": "m", "accuracy": "abc", "cost_per_1k": 1}\n'
    )
    assert rc == 2 and "bad_accuracy" in line
    rc, line, _ = _run(
        tmp_path, '{"run": "a", "model": "m", "accuracy": 1.5, "cost_per_1k": 1}\n'
    )
    assert rc == 2 and "bad_accuracy" in line


def test_18_bad_cost(tmp_path: Path) -> None:
    rc, line, _ = _run(
        tmp_path, '{"run": "a", "model": "m", "accuracy": 0.5, "cost_per_1k": -1}\n'
    )
    assert rc == 2 and "bad_cost" in line


def test_19_bad_max_records(tmp_path: Path) -> None:
    rows = [
        f'{{"run": "r{i:03d}", "model": "m", "accuracy": {i / 401}, '
        f'"cost_per_1k": {i}}}'
        for i in range(401)
    ]
    rc, line, _ = _run(tmp_path, "\n".join(rows) + "\n")
    assert rc == 2 and "bad_max_records" in line


def test_20_single_run_finding(tmp_path: Path) -> None:
    rc, line, _ = _run(
        tmp_path,
        '{"run": "solo", "model": "m", "accuracy": 0.9, "cost_per_1k": 2}\n',
        "--min-frontier",
        "1",
    )
    assert rc == 1
    assert "single_run" in line
    assert "frontier=1" in line


def test_21_all_pareto_finding(tmp_path: Path) -> None:
    rc, line, _ = _run(
        tmp_path,
        '{"run": "p", "model": "m", "accuracy": 1.0, "cost_per_1k": 5}\n'
        '{"run": "q", "model": "n", "accuracy": 0.5, "cost_per_1k": 1}\n',
        "--min-frontier",
        "2",
    )
    assert rc == 1
    assert "all_pareto" in line
    assert "frontier=2" in line


def test_22_flat_accuracy_finding(tmp_path: Path) -> None:
    rc, line, _ = _run(
        tmp_path,
        '{"run": "p", "model": "m", "accuracy": 0.7, "cost_per_1k": 5}\n'
        '{"run": "q", "model": "n", "accuracy": 0.7, "cost_per_1k": 2}\n',
        "--min-frontier",
        "1",
    )
    assert rc == 1
    assert "flat_accuracy" in line
    assert "frontier=1" in line  # cheaper run dominates the pricier one


def test_23_svg_structure(tmp_path: Path) -> None:
    _, _, text = _run(tmp_path, FIXTURE)
    assert 'role="img"' in text
    assert 'aria-labelledby="pcf-t pcf-d"' in text
    assert '<title id="pcf-t">' in text
    assert '<desc id="pcf-d">' in text
    assert text.count("<polyline") == 1  # frontier line only
    assert text.count("<circle") == 9  # 8 run dots + 1 legend dot
    assert ">r1<" in text and ">r6<" in text  # frontier labels


def test_24_table_twin(tmp_path: Path) -> None:
    _, _, text = _run(tmp_path, FIXTURE)
    assert text.count("<caption>") == 1
    assert text.count('scope="col"') == 5
    assert text.count('scope="row"') == 8
    assert 'class="par"' in text
    assert 'colspan="4"' in text
    assert "<thead>" in text and "<tbody>" in text and "</table>" in text


def battery() -> int:
    tests = sorted(
        (n, f) for n, f in globals().items() if n.startswith("test_") and callable(f)
    )
    fails: list[str] = []
    for name, fn in tests:
        try:
            with tempfile.TemporaryDirectory() as td:
                fn(Path(td))
        except AssertionError as exc:
            fails.append(f"{name}: {exc}")
    total = len(tests)
    for f in fails:
        print(f"FAIL {f}")
    print(f"{total - len(fails)}/{total} passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(battery())
