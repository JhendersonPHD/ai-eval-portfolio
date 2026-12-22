#!/usr/bin/env python3
"""27-check battery + pytest suite for retry_backoff_stability_report.py.

Fixture GT (hand-computed): 8 bursts over 4 tools; storms b2 (6
attempts) + b4 (5 attempts, default --storm-attempts 5 inclusive) ->
storm rate 2/8 = 0.2500 (gate 0.25 inclusive -> PASS); 28 total
attempts; capped (delay >= 30000 ms): b4@5 (30000) + b8@1 (60000) ->
cap saturation 2/28 = 0.0714; delay on capped attempts 90000; 6
successful bursts holding 19 attempts -> mean 19/6 = 3.1667; b8 delay
60000 > cap -> overshoot finding -> rc 1 (advisory).

LINE = "rbs: rc=1 verdict=PASS bursts=8 storms=2 storm_rate=0.2500
cap_sat=0.0714 mean_attempts=3.1667 findings=overshoot".
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import random
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "rbs_tool", HERE / "retry_backoff_stability_report.py"
)
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

FIXTURE = (HERE / "retry_backoff_storm_example.jsonl").read_text(encoding="utf-8")
LINE = (
    "rbs: rc=1 verdict=PASS bursts=8 storms=2 storm_rate=0.2500 "
    "cap_sat=0.0714 mean_attempts=3.1667 findings=overshoot"
)


def _run(tmp: Path, jsonl_text: str, *extra: str, jsonl_path: Path | None = None):
    """Run the CLI; return (rc, stdout_line, md_text)."""
    jl = jsonl_path if jsonl_path is not None else tmp / "in.jsonl"
    if jsonl_path is None:
        jl.write_text(jsonl_text, encoding="utf-8")
    out = tmp / "report.md"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = tool.main(["--jsonl", str(jl), "--out", str(out), *extra])
    text = out.read_text(encoding="utf-8") if out.exists() else ""
    return rc, buf.getvalue().strip(), text


def _line(burst: str, run: str, tname: str, attempt: int, delay: int, outcome: str) -> str:
    return (
        f'{{"burst": "{burst}", "run": "{run}", "tool": "{tname}", '
        f'"attempt": {attempt}, "delay_ms": {delay}, "outcome": "{outcome}"}}'
    )


def test_01_fixture_rc_advisory(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, FIXTURE)
    assert rc == 1, rc  # gate PASS, overshoot finding -> advisory
    assert "verdict=PASS" in line


def test_02_report_line_exact(tmp_path: Path) -> None:
    _, line, _ = _run(tmp_path, FIXTURE)
    assert line == LINE, line


def test_03_bom_prefix(tmp_path: Path) -> None:
    _, _, text = _run(tmp_path, FIXTURE)
    assert text.startswith("\ufeff")


def test_04_md_sha256_pins_body(tmp_path: Path) -> None:
    _, _, text = _run(tmp_path, FIXTURE)
    sha = text.split("md_sha256: ")[1].strip()
    assert hashlib.sha256(text.replace(sha, "", 1).encode("utf-8")).hexdigest() == sha


def test_05_determinism_two_runs(tmp_path: Path) -> None:
    _, _, a = _run(tmp_path, FIXTURE)
    _, _, b = _run(tmp_path, FIXTURE)
    assert a == b


def test_06_record_order_invariance(tmp_path: Path) -> None:
    _, _, base = _run(tmp_path, FIXTURE)
    rows = [ln for ln in FIXTURE.splitlines() if ln.strip()]
    random.Random(7).shuffle(rows)
    _, _, shuffled = _run(tmp_path, "\n".join(rows) + "\n")
    assert shuffled == base


def test_07_burst_rows_exact(tmp_path: Path) -> None:
    _, _, text = _run(tmp_path, FIXTURE)
    assert "| r1 | b1 | web_search | 3 | success | 700 | 0 | no |" in text
    assert "| r1 | b2 | web_search | 6 | success | 6300 | 0 | yes |" in text
    assert "| r2 | b4 | fetch_url | 5 | exhausted | 37500 | 1 | yes |" in text
    assert "| r4 | b8 | git_search | 4 | success | 60700 | 1 | no |" in text


def test_08_tool_rows_exact(tmp_path: Path) -> None:
    _, _, text = _run(tmp_path, FIXTURE)
    assert "| comfy_queue | 2 | 0 | 0.0000 | 2.5000 |" in text
    assert "| fetch_url | 2 | 1 | 0.5000 | 3.0000 |" in text
    assert "| git_search | 2 | 0 | 0.0000 | 4.0000 |" in text
    assert "| web_search | 2 | 1 | 0.5000 | 4.5000 |" in text


def test_09_gate_boundary_inclusive(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, FIXTURE, "--max-storm-rate", "0.25")
    assert rc == 1 and "verdict=PASS" in line  # equality passes (findings keep rc 1)
    rc2, line2, _ = _run(tmp_path, FIXTURE, "--max-storm-rate", "0.24")
    assert rc2 == 3 and "verdict=FAIL" in line2


def test_10_gate_breach_fail_on_verdict_rc4(tmp_path: Path) -> None:
    rc, _, _ = _run(tmp_path, FIXTURE, "--max-storm-rate", "0.24", "--fail-on-verdict")
    assert rc == 4


def test_11_bad_rows_empty(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, "\n")
    assert rc == 2 and "bad_rows" in line


def test_12_bad_name_missing_file(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, "", jsonl_path=tmp_path / "nope.jsonl")
    assert rc == 2 and "bad_name" in line


def test_13_bad_json(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, "not json\n")
    assert rc == 2 and "bad_json" in line


def test_14_bad_record(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, "[1, 2]\n")
    assert rc == 2 and "bad_record" in line


def test_15_bad_burst(tmp_path: Path) -> None:
    rc, line, _ = _run(
        tmp_path, '{"run": "r1", "tool": "t", "attempt": 1, "delay_ms": 0, "outcome": "success"}\n'
    )
    assert rc == 2 and "bad_burst" in line


def test_16_bad_attempt_duplicate_and_gap(tmp_path: Path) -> None:
    dup = "\n".join(
        [_line("b1", "r1", "t", 1, 0, "fail"), _line("b1", "r1", "t", 1, 0, "success")]
    )
    rc, line, _ = _run(tmp_path, dup + "\n")
    assert rc == 2 and "bad_attempt" in line
    gap = "\n".join(
        [_line("b1", "r1", "t", 1, 0, "fail"), _line("b1", "r1", "t", 3, 0, "success")]
    )
    rc2, line2, _ = _run(tmp_path, gap + "\n")
    assert rc2 == 2 and "bad_attempt" in line2


def test_17_bad_delay(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, _line("b1", "r1", "t", 1, -5, "success") + "\n")
    assert rc == 2 and "bad_delay" in line


def test_18_bad_outcome(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, _line("b1", "r1", "t", 1, 0, "retry") + "\n")
    assert rc == 2 and "bad_outcome" in line


def test_19_bad_terminal(tmp_path: Path) -> None:
    mid = "\n".join(
        [_line("b1", "r1", "t", 1, 0, "success"), _line("b1", "r1", "t", 2, 0, "fail")]
    )
    rc, line, _ = _run(tmp_path, mid + "\n")
    assert rc == 2 and "bad_terminal" in line
    lastfail = "\n".join(
        [_line("b1", "r1", "t", 1, 0, "fail"), _line("b1", "r1", "t", 2, 0, "fail")]
    )
    rc2, line2, _ = _run(tmp_path, lastfail + "\n")
    assert rc2 == 2 and "bad_terminal" in line2


def test_20_bad_cap(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, FIXTURE, "--cap-ms", "0")
    assert rc == 2 and "bad_cap" in line
    rc2, line2, _ = _run(tmp_path, FIXTURE, "--cap-ms", "abc")
    assert rc2 == 2 and "bad_cap" in line2


def test_21_bad_storm(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, FIXTURE, "--storm-attempts", "1")
    assert rc == 2 and "bad_storm" in line


def test_22_bad_storm_rate(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, FIXTURE, "--max-storm-rate", "high")
    assert rc == 2 and "bad_storm_rate" in line
    rc2, line2, _ = _run(tmp_path, FIXTURE, "--max-storm-rate", "-0.5")
    assert rc2 == 2 and "bad_storm_rate" in line2


def test_23_bad_max_records(tmp_path: Path) -> None:
    rows = [
        _line("b1", "r1", "t", i, 0, "fail" if i < 401 else "success")
        for i in range(1, 402)
    ]
    rc, line, _ = _run(tmp_path, "\n".join(rows) + "\n")
    assert rc == 2 and "bad_max_records" in line


def test_24_bad_title(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, FIXTURE, "--title", "  ")
    assert rc == 2 and "bad_title" in line


def test_25_single_burst_finding(tmp_path: Path) -> None:
    rows = [
        _line("b1", "r1", "t", 1, 100, "fail"),
        _line("b1", "r1", "t", 2, 200, "fail"),
        _line("b1", "r1", "t", 3, 400, "success"),
    ]
    rc, line, _ = _run(tmp_path, "\n".join(rows) + "\n")
    assert rc == 1 and "findings=cap_never_binds,single_burst" in line
    assert "mean_attempts=3.0000" in line


def test_26_all_storms_flat_cap_findings(tmp_path: Path) -> None:
    rows = [
        _line("b1", "r1", "t", 1, 100, "fail"),
        _line("b1", "r1", "t", 2, 100, "success"),
        _line("b2", "r1", "t", 1, 100, "fail"),
        _line("b2", "r1", "t", 2, 100, "success"),
    ]
    rc, line, _ = _run(
        tmp_path,
        "\n".join(rows) + "\n",
        "--storm-attempts",
        "2",
        "--max-storm-rate",
        "1",
    )
    assert rc == 1, rc
    assert "findings=all_storms,cap_never_binds,flat_delays" in line
    assert "storms=2 storm_rate=1.0000" in line


def test_27_md_structure_and_stats(tmp_path: Path) -> None:
    _, _, text = _run(tmp_path, FIXTURE)
    for heading in ("## Summary", "## Bursts", "## Tools", "## Findings"):
        assert heading in text, heading
    assert "| delay on capped attempts (ms) | 90000 |" in text
    assert "| mean attempts to success | 3.1667 |" in text
    assert "| storm rate | 0.2500 |" in text
    assert "| cap saturation (delay >= 30000 ms) | 0.0714 |" in text
    assert "- `overshoot` - a delay exceeded --cap-ms" in text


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
