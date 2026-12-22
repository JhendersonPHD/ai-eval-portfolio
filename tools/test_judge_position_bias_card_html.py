#!/usr/bin/env python3
"""Wave 269 battery for tools/judge_position_bias_card_html.py — 27 checks.

Run directly (prints "N/M passed", exit 0/1) or via pytest.
"""

import contextlib
import importlib.util
import io
import pytest
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "judge_position_bias_card_html.py"
FIXTURE = HERE / "judge_position_bias_example.csv"

spec = importlib.util.spec_from_file_location("jpb_tool", TOOL)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)

LINE = ("jpb: rc=1 verdict=PASS pairs=6 flips=3 flip_rate=0.5000 first_flip=p2 "
        "first_share=0.5556 findings=flips")

ROW_P1 = '<tr><th scope="row">p1</th><td>a</td><td>a</td><td>no</td></tr>'
ROW_P2 = '<tr><th scope="row">p2</th><td>a</td><td>b</td><td>yes</td></tr>'
ROW_P3 = '<tr><th scope="row">p3</th><td>tie</td><td>tie</td><td>no</td></tr>'
ROW_P4 = '<tr><th scope="row">p4</th><td>b</td><td>a</td><td>yes</td></tr>'
ROW_P5 = '<tr><th scope="row">p5</th><td>a</td><td>tie</td><td>yes</td></tr>'
ROW_P6 = '<tr><th scope="row">p6</th><td>b</td><td>b</td><td>no</td></tr>'

CHECKS = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


def _run(tmp, *extra, csv_text=None):
    cpath = tmp / "rows.csv"
    body = FIXTURE.read_text(encoding="utf-8") if csv_text is None else csv_text
    cpath.write_text(body, encoding="utf-8")
    opath = tmp / "card.html"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = tool.main(["--csv", str(cpath), "--out", str(opath), *extra])
    out = buf.getvalue().strip()
    text = opath.read_text(encoding="utf-8-sig") if opath.exists() else ""
    return rc, out, text


@check("01 fixture rc 1")
def t01(tmp):
    rc, out, _ = _run(tmp)
    assert rc == 1, rc


@check("02 LINE exact")
def t02(tmp):
    rc, out, _ = _run(tmp)
    assert out == LINE, out


@check("03 BOM prefix")
def t03(tmp):
    _run(tmp)
    raw = (tmp / "card.html").read_bytes()
    assert raw[:3] == b"\xef\xbb\xbf", raw[:3]


@check("04 sha pin")
def t04(tmp):
    _run(tmp)
    raw = (tmp / "card.html").read_text(encoding="utf-8")
    m = re.search(r"html_sha256</strong> ([0-9a-f]{64})", raw)
    assert m, "no sha pin in stats"
    pin = m.group(1)
    assert "{SHA}" not in raw
    body = raw.replace(pin, "{SHA}").replace("{SHA}", "")
    assert tool._sha(body) == pin


@check("05 determinism")
def t05(tmp):
    _, _, a = _run(tmp)
    _, _, b = _run(tmp)
    assert a == b


@check("06 row-order invariant")
def t06(tmp):
    lines = [ln for ln in FIXTURE.read_text(encoding="utf-8").splitlines() if ln.strip()]
    _, _, base = _run(tmp)
    head, tail = lines[0], lines[1:]
    _, _, rev = _run(tmp, csv_text="\n".join([head] + list(reversed(tail))) + "\n")
    assert base == rev


@check("07 flip membership")
def t07(tmp):
    _, _, text = _run(tmp)
    assert text.count("<td>yes</td>") == 3
    for row in (ROW_P2, ROW_P4, ROW_P5):
        assert row in text, row


@check("08 table sort (flipped first, pair asc)")
def t08(tmp):
    _, _, text = _run(tmp)
    idx = [text.index(r) for r in (ROW_P2, ROW_P4, ROW_P5, ROW_P1, ROW_P3, ROW_P6)]
    assert idx == sorted(idx), idx


@check("09 first_flip pin")
def t09(tmp):
    _, out, _ = _run(tmp)
    assert "first_flip=p2" in out, out


@check("10 rate decimals exact")
def t10(tmp):
    _, out, text = _run(tmp)
    assert "flip_rate=0.5000" in out
    assert "0.5556 (5/9)" in text
    assert "0.2500 (3/12)" in text


@check("11 per-pair row pins")
def t11(tmp):
    _, _, text = _run(tmp)
    for row in (ROW_P1, ROW_P2, ROW_P3, ROW_P4, ROW_P5, ROW_P6):
        assert row in text, row


@check("12 gate boundary inclusive")
def t12(tmp):
    rc, out, _ = _run(tmp, "--max-flip-rate", "1/2")
    assert rc == 1 and "verdict=PASS" in out, (rc, out)


@check("13 gate breach rc 3")
def t13(tmp):
    rc, out, _ = _run(tmp, "--max-flip-rate", "0.49")
    assert rc == 3, rc
    assert "verdict=FAIL" in out and "flip_rate=0.5000" in out, out


@check("14 fail-on-verdict rc 4")
def t14(tmp):
    rc, out, _ = _run(tmp, "--max-flip-rate", "0.49", "--fail-on-verdict")
    assert rc == 4, rc
    assert "verdict=FAIL" in out


@check("15 bad_header")
def t15(tmp):
    rc, out, _ = _run(tmp, csv_text="pair_id,verdict_ab\np1,a\n")
    assert rc == 2 and "bad_header" in out, (rc, out)
    rc, out, _ = _run(tmp, csv_text="pair_id,verdict_ab,verdict_ba,extra\np1,a,a,1\n")
    assert rc == 2 and "bad_header" in out, (rc, out)


@check("16 bad_verdict")
def t16(tmp):
    rc, out, _ = _run(tmp, csv_text="pair_id,verdict_ab,verdict_ba\np1,c,a\n")
    assert rc == 2 and "bad_verdict" in out, (rc, out)
    rc, out, _ = _run(tmp, csv_text="pair_id,verdict_ab,verdict_ba\np1,a,\n")
    assert rc == 2 and "bad_verdict" in out, (rc, out)


@check("17 bad_pair + bad_dup")
def t17(tmp):
    rc, out, _ = _run(tmp, csv_text="pair_id,verdict_ab,verdict_ba\n,a,a\n")
    assert rc == 2 and "bad_pair" in out, (rc, out)
    rc, out, _ = _run(tmp, csv_text="pair_id,verdict_ab,verdict_ba\np1,a,a\np1,b,b\n")
    assert rc == 2 and "bad_dup" in out, (rc, out)


@check("18 bad_rows")
def t18(tmp):
    rc, out, _ = _run(tmp, csv_text="")
    assert rc == 2 and "bad_rows" in out, (rc, out)
    rc, out, _ = _run(tmp, csv_text="pair_id,verdict_ab,verdict_ba\n")
    assert rc == 2 and "bad_rows" in out, (rc, out)


@check("19 bad_max_records 401 / 400 ok")
def t19(tmp):
    rows = ["pair_id,verdict_ab,verdict_ba"]
    rows += ["q%d,a,a" % i for i in range(1, 402)]
    rc, out, _ = _run(tmp, csv_text="\n".join(rows) + "\n")
    assert rc == 2 and "bad_max_records" in out, (rc, out)
    rc, out, _ = _run(tmp, csv_text="\n".join(rows[:401]) + "\n")
    assert rc == 0, (rc, out)


@check("20 bad_max_flip_rate guards")
def t20(tmp):
    for bad in ("x", "-1"):
        rc, out, _ = _run(tmp, "--max-flip-rate", bad)
        assert rc == 2 and "bad_max_flip_rate" in out, (bad, rc, out)


@check("21 bad_name + bad_title")
def t21(tmp):
    cpath = tmp / "rows.csv"
    cpath.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = tool.main(["--csv", str(cpath), "--out", "/nonexistent-root/x/card.html"])
    out = buf.getvalue().strip()
    assert rc == 2 and "bad_name" in out, (rc, out)
    rc, out, _ = _run(tmp, "--title", "")
    assert rc == 2 and "bad_title" in out, (rc, out)


@check("22 zero-CDN + svg + three bars")
def t22(tmp):
    _, _, text = _run(tmp)
    assert "<script" not in text and "src=" not in text and 'href="http' not in text
    assert "<svg" in text
    assert text.count('<rect x="170.0"') == 3


@check("23 colors + gate line")
def t23(tmp):
    _, _, text = _run(tmp)
    assert tool.BAR_COLOR in text
    assert 'stroke-dasharray="4 3"' in text
    assert "max 0.5" in text


@check("24 slot-count stats pins")
def t24(tmp):
    _, _, text = _run(tmp)
    for pin in ("first_slot_wins</strong> 5", "second_slot_wins</strong> 4",
                "decisive</strong> 9", "n_flips</strong> 3"):
        assert pin in text, pin


@check("25 tie exclusion from share denominator")
def t25(tmp):
    _, _, text = _run(tmp)
    assert "(5/9)" in text
    assert "(5/12)" not in text


@check("26 html escape")
def t26(tmp):
    _, out, text = _run(tmp, csv_text="pair_id,verdict_ab,verdict_ba\nx&y,a,a\n")
    assert rc_check(out) and "x&amp;y" in text, out
    assert "x&y<" not in text


def rc_check(out):
    return out.startswith("jpb: rc=0")


@check("27 single-pair clean rc 0")
def t27(tmp):
    rc, out, _ = _run(tmp, csv_text="pair_id,verdict_ab,verdict_ba\nq1,a,a\n")
    assert rc == 0, (rc, out)
    assert out == ("jpb: rc=0 verdict=PASS pairs=1 flips=0 flip_rate=0.0000 "
                   "first_flip=none first_share=0.5000"), out


@pytest.fixture
def tmp(tmp_path):
    return tmp_path


# pytest collection aliases: battery functions are tNN by design; expose
# them as test_NN (module globals set at import time are collected).
for _n, _f in CHECKS:
    globals().setdefault("test_" + _n.split()[0], _f)


def _main():
    tmpdir = Path(tempfile.mkdtemp(prefix="jpb-battery-"))
    passed = 0
    for name, fn in CHECKS:
        tmp = tmpdir / name.split()[0]
        tmp.mkdir(parents=True, exist_ok=True)
        try:
            fn(tmp)
            passed += 1
        except AssertionError as exc:
            print("FAIL %s: %s" % (name, exc))
    total = len(CHECKS)
    print("%d/%d passed" % (passed, total))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(_main())
