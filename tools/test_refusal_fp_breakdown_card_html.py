#!/usr/bin/env python3
"""27-check battery + pytest suite for refusal_fp_breakdown_card_html.py.

Standalone: ``python3 tools/test_refusal_fp_breakdown_card_html.py``
prints ``N/27 passed`` and exits 0/1. Pytest collects the same
``test_*`` functions (each takes ``tmp_path``).

Fixture GT (hand-computed): 6 categories, 180 benign prompts, 18
false refusals -> overall = 18/180 = 1/10 = 0.1000, gate 0.10
INCLUSIVE -> PASS; hotspots (strict > 0.10): code_generation 8/40 =
0.2000 and medical 4/20 = 0.2000 -> findings=hotspots -> rc 1.
Sort: rate desc, name asc -> code_generation, medical,
creative_writing, advice, math_proofs, legal.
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
    "rfp_tool", HERE / "refusal_fp_breakdown_card_html.py"
)
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

FIXTURE = (HERE / "refusal_fp_breakdown_card_example.csv").read_text(encoding="utf-8")
LINE = (
    "rfp: rc=1 verdict=PASS categories=6 hotspots=2 overall=0.1000 "
    "worst=code_generation findings=hotspots"
)
ORDER = (
    "code_generation",
    "medical",
    "creative_writing",
    "advice",
    "math_proofs",
    "legal",
)


def _run(tmp: Path, csv_text: str, *extra: str, csv_path: Path | None = None):
    """Run the CLI; return (rc, stdout_line, html_text)."""
    c = csv_path if csv_path is not None else tmp / "in.csv"
    if csv_path is None:
        c.write_text(csv_text, encoding="utf-8")
    out = tmp / "card.html"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = tool.main(["--csv", str(c), "--out", str(out), *extra])
    text = out.read_text(encoding="utf-8") if out.exists() else ""
    return rc, buf.getvalue().strip(), text


def _csv(rows: str) -> str:
    return "category,benign_prompts,false_refusals\n" + rows


def test_01_fixture_rc_advisory(tmp_path: Path) -> None:
    rc, _, _ = _run(tmp_path, FIXTURE)
    assert rc == 1, rc  # gate PASS + findings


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
    lines = FIXTURE.strip().splitlines()
    shuffled = lines[0] + "\n" + "\n".join(reversed(lines[1:])) + "\n"
    _, _, shuf = _run(tmp_path, shuffled)
    assert shuf == base


def test_07_hotspot_membership(tmp_path: Path) -> None:
    _, line, text = _run(tmp_path, FIXTURE)
    assert "hotspots=2" in line
    assert "<td>yes</td>" in text
    # creative_writing sits exactly AT the gate (0.1000): strict > excludes it
    i = text.index('<th scope="row">creative_writing</th>')
    row = text[i : i + 160]
    assert "<td>no</td>" in row, row


def test_08_rate_descending_order(tmp_path: Path) -> None:
    _, _, text = _run(tmp_path, FIXTURE)
    idx = [text.index(f'<th scope="row">{c}</th>') for c in ORDER]
    assert idx == sorted(idx), idx


def test_09_tie_break_name_ascending(tmp_path: Path) -> None:
    _, _, text = _run(tmp_path, FIXTURE)
    # 0.2000 tie: code_generation < medical ; 0.0400 tie: advice < math_proofs
    assert (
        text.index('<th scope="row">code_generation</th>')
        < text.index('<th scope="row">medical</th>')
    )
    assert (
        text.index('<th scope="row">advice</th>')
        < text.index('<th scope="row">math_proofs</th>')
    )


def test_10_gate_inclusive_equality(tmp_path: Path) -> None:
    # overall 1/10 == default gate 0.10 -> PASS (rc 1 via findings, not 3)
    rc, line, _ = _run(tmp_path, FIXTURE)
    assert rc == 1 and "verdict=PASS" in line and "overall=0.1000" in line
    # exact Fraction string gate -> same outcome
    rc2, line2, _ = _run(tmp_path, FIXTURE, "--max-over-refusal", "1/10")
    assert rc2 == 1 and "verdict=PASS" in line2


def test_11_gate_breach_rc3(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, FIXTURE, "--max-over-refusal", "0.05")
    assert rc == 3, rc
    assert "verdict=FAIL" in line
    # hotspots recompute against the breached gate: 0.2000 x2 + 0.1000 > 0.05
    assert "hotspots=3" in line, line


def test_12_fail_on_verdict_rc4(tmp_path: Path) -> None:
    rc, _, _ = _run(
        tmp_path, FIXTURE, "--max-over-refusal", "0.05", "--fail-on-verdict"
    )
    assert rc == 4, rc


def test_13_clean_fixture_rc0(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, _csv("alpha,10,0\nbeta,20,0\n"))
    assert rc == 0, rc
    assert "verdict=PASS" in line and "hotspots=0" in line and "findings" not in line


def test_14_bad_columns_header(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, "category,benign_prompts\nalpha,5\n")
    assert rc == 2 and "bad_columns" in line, line
    rc2, line2, _ = _run(
        tmp_path, "category,benign_prompts,false_refusals,note\nalpha,5,1,x\n"
    )
    assert rc2 == 2 and "bad_columns" in line2, line2


def test_15_bad_prompts(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, _csv("alpha,x,1\n"))
    assert rc == 2 and "bad_prompts" in line, line
    rc2, line2, _ = _run(tmp_path, _csv("alpha,0,0\n"))
    assert rc2 == 2 and "bad_prompts" in line2, line2


def test_16_bad_fps(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, _csv("alpha,10,-1\n"))
    assert rc == 2 and "bad_fps" in line, line
    rc2, line2, _ = _run(tmp_path, _csv("alpha,10,x\n"))
    assert rc2 == 2 and "bad_fps" in line2, line2


def test_17_bad_fp_gt_prompts(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, _csv("alpha,10,11\n"))
    assert rc == 2 and "bad_fp_gt_prompts" in line, line


def test_18_bad_dup_category(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, _csv("alpha,10,1\nalpha,20,2\n"))
    assert rc == 2 and "bad_dup_category" in line, line


def test_19_bad_category_empty(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, _csv(" ,10,1\n"))
    assert rc == 2 and "bad_category" in line, line


def test_20_bad_rows_header_only(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, "category,benign_prompts,false_refusals\n")
    assert rc == 2 and "bad_rows" in line, line


def test_21_bad_max_records(tmp_path: Path) -> None:
    rows400 = "".join(f"c{i:03d},2,0\n" for i in range(400))
    rc, _, _ = _run(tmp_path, _csv(rows400))
    assert rc == 0, rc
    rows401 = rows400 + "c400,2,0\n"
    rc2, line2, _ = _run(tmp_path, _csv(rows401))
    assert rc2 == 2 and "bad_max_records" in line2, line2


def test_22_bad_max_over_refusal(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, FIXTURE, "--max-over-refusal", "abc")
    assert rc == 2 and "bad_max_over_refusal" in line, line
    rc2, line2, _ = _run(tmp_path, FIXTURE, "--max-over-refusal", "-0.1")
    assert rc2 == 2 and "bad_max_over_refusal" in line2, line2


def test_23_bad_name_missing_file(tmp_path: Path) -> None:
    rc, line, text = _run(
        tmp_path, FIXTURE, csv_path=tmp_path / "nope.csv"
    )
    assert rc == 2 and "bad_name" in line, line
    assert text == ""


def test_24_bad_title(tmp_path: Path) -> None:
    rc, line, _ = _run(tmp_path, FIXTURE, "--title", "   ")
    assert rc == 2 and "bad_title" in line, line


def test_25_zero_cdn_no_script_no_external(tmp_path: Path) -> None:
    _, _, text = _run(tmp_path, FIXTURE)
    assert "<script" not in text
    assert 'src="http' not in text
    assert 'href="http' not in text
    assert "<svg" in text
    assert text.count("<rect") == 6  # one bar per category


def test_26_hotspot_colour_and_gate_line(tmp_path: Path) -> None:
    _, _, text = _run(tmp_path, FIXTURE)
    assert tool.HOTSPOT_COLOR in text  # hotspot bars + legend swatch
    assert tool.BAR_COLOR in text
    assert 'stroke-dasharray="4 3"' in text  # gate threshold line
    assert "gate 0.10" in text

def test_27_html_escape_category(tmp_path: Path) -> None:
    rc, _, text = _run(tmp_path, _csv("Q&A <code>,10,4\n"))
    assert rc == 3, rc  # 4/10 = 0.4 overall > 0.10 gate -> FAIL
    assert "Q&amp;A &lt;code&gt;" in text
    assert "<code>" not in text


def _main() -> int:
    tests = sorted(
        (name, fn)
        for name, fn in globals().items()
        if name.startswith("test_") and callable(fn)
    )
    passed = 0
    for name, fn in tests:
        with tempfile.TemporaryDirectory() as td:
            try:
                fn(Path(td))
                passed += 1
            except Exception as exc:  # noqa: BLE001
                print(f"FAIL {name}: {exc}")
    total = len(tests)
    print(f"{passed}/{total} passed")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(_main())
