#!/usr/bin/env python3
"""24-check battery + pytest suite for rag_chunk_overlap_recall_curve_html.py.

Standalone: ``python3 tools/test_rag_chunk_overlap_recall_curve_html.py``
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
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "rcc_tool", HERE / "rag_chunk_overlap_recall_curve_html.py"
)
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

FIXTURE = (HERE / "rag_chunk_overlap_recall_curve_example.csv").read_text(encoding="utf-8")
LINE = (
    "rcc: rc=1 verdict=PASS configs=12 best=512/64 recall=0.8600 cost=1664 "
    "findings=zero_overlap"
)


def _run(tmp: Path, csv_text: str, *extra: str, csv_path: Path | None = None):
    """Run the CLI; return (rc, stdout_line, html_text)."""
    csv_file = csv_path if csv_path is not None else tmp / "in.csv"
    if csv_path is None:
        csv_file.write_text(csv_text, encoding="utf-8")
    out = tmp / "card.html"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = tool.main(["--csv", str(csv_file), "--out", str(out), *extra])
    text = out.read_text(encoding="utf-8") if out.exists() else ""
    return rc, buf.getvalue().strip(), text


def test_01_fixture_rc_is_advisory(tmp_path: Path) -> None:
    rc, _, _ = _run(tmp_path, FIXTURE)
    assert rc == 1, rc  # gate passes; zero_overlap finding -> advisory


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
    shuffled = "\n".join([lines[0], *reversed(lines[1:])]) + "\n"
    _, _, shuf = _run(tmp_path, shuffled)
    assert shuf == base


def test_07_best_config_and_display(tmp_path: Path) -> None:
    _, line, text = _run(tmp_path, FIXTURE)
    assert "best=512/64" in line
    assert "recall=0.8600" in line
    assert "cost=1664" in line
    assert "0.8600" in text and "1664" in text


def test_08_efficiency_exact_fraction(tmp_path: Path) -> None:
    # best eff = (86/100 * 1000) / 1664 = 860/1664 = 0.5168... -> 0.5168 HALF-UP
    _, _, text = _run(tmp_path, FIXTURE)
    assert "0.5168" in text
    assert tool.eff_of({"recall_at_k": Fraction(43, 50), "token_cost": Fraction(1664)}) == Fraction(43, 50) * 1000 / 1664


def test_09_gate_breach_rc3(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, FIXTURE, "--min-recall", "0.90")
    assert rc == 3
    assert "verdict=FAIL" in line


def test_10_gate_breach_fail_on_verdict_rc4(tmp_path: Path) -> None:
    rc, _, _ = _run(tmp_path, FIXTURE, "--min-recall", "0.90", "--fail-on-verdict")
    assert rc == 4


def test_11_gate_inclusive_at_best(tmp_path: Path) -> None:
    # min-recall == best recall 0.86 -> inclusive pass (still rc 1: zero_overlap)
    rc, line, _ = _run(tmp_path, FIXTURE, "--min-recall", "0.86")
    assert rc == 1
    assert "verdict=PASS" in line


def test_12_bad_rows_empty(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, "chunk_size,overlap,recall_at_k,token_cost\n")
    assert rc == 2 and "bad_rows" in line


def test_13_bad_name_missing_file(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, "", csv_path=tmp_path / "nope.csv")
    assert rc == 2 and "bad_name" in line


def test_14_bad_header(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, "a,b,c\n1,2,3\n")
    assert rc == 2 and "bad_header" in line


def test_15_bad_chunk_size(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, "chunk_size,overlap,recall_at_k,token_cost\nabc,32,0.5,100\n")
    assert rc == 2 and "bad_chunk_size" in line


def test_16_bad_overlap(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, "chunk_size,overlap,recall_at_k,token_cost\n256,x,0.5,100\n")
    assert rc == 2 and "bad_overlap" in line


def test_17_bad_overlap_range(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, "chunk_size,overlap,recall_at_k,token_cost\n256,256,0.5,100\n")
    assert rc == 2 and "bad_overlap_range" in line


def test_18_bad_recall(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, "chunk_size,overlap,recall_at_k,token_cost\n256,32,1.5,100\n")
    assert rc == 2 and "bad_recall" in line
    rc, line, _ = _run(tmp_path, "chunk_size,overlap,recall_at_k,token_cost\n256,32,-0.1,100\n")
    assert rc == 2 and "bad_recall" in line


def test_19_bad_cost(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, "chunk_size,overlap,recall_at_k,token_cost\n256,32,0.5,-5\n")
    assert rc == 2 and "bad_cost" in line


def test_20_bad_max_rows(tmp_path: Path) -> None:
    rows = ["chunk_size,overlap,recall_at_k,token_cost"]
    for i in range(401):
        rows.append(f"256,{i % 256},0.5,100")
    rc, line, _ = _run(tmp_path, "\n".join(rows) + "\n")
    assert rc == 2 and "bad_max_rows" in line


def test_21_duplicate_config_finding(tmp_path: Path) -> None:
    csv_text = FIXTURE + "512,64,0.86,1664\n"
    rc, line, _ = _run(tmp_path, csv_text)
    assert rc == 1
    assert "duplicate_config" in line
    assert "configs=13" in line


def test_22_flat_recall_and_degenerate_x(tmp_path: Path) -> None:
    csv_text = (
        "chunk_size,overlap,recall_at_k,token_cost\n"
        "256,0,0.5,768\n"
        "512,0,0.5,1408\n"
    )
    rc, line, text = _run(tmp_path, csv_text, "--min-recall", "0.5")
    assert rc == 1  # gate passes at 0.5; findings -> advisory
    assert "flat_recall" in line and "zero_overlap" in line
    assert "best=256/0" in line  # tie-break: min token_cost
    assert text.count("<circle") == 2  # degenerate x: all points at mid-plot


def test_23_svg_structure(tmp_path: Path) -> None:
    _, _, text = _run(tmp_path, FIXTURE)
    assert 'role="img"' in text
    assert 'aria-labelledby="rcc-t rcc-d"' in text
    assert '<title id="rcc-t">' in text
    assert '<desc id="rcc-d">' in text
    assert text.count("<polyline") == 3  # one per chunk_size group
    assert text.count("<circle") == 12  # one per config


def test_24_table_twin(tmp_path: Path) -> None:
    _, _, text = _run(tmp_path, FIXTURE)
    assert text.count("<caption>") == 1
    assert text.count('scope="col"') == 5
    assert text.count('scope="row"') == 12  # one per config row
    assert 'class="best"' in text  # BEST summary row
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
