#!/usr/bin/env python3
"""Wave 268 battery for tools/cua_action_loop_card_html.py — 27 checks.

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
TOOL = HERE / "cua_action_loop_card_html.py"
FIXTURE = HERE / "cua_action_loop_card_example.jsonl"

spec = importlib.util.spec_from_file_location("aal_tool", TOOL)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)

LINE = ("aal: rc=1 verdict=PASS trajectories=5 cyclic=2 max_ratio=1.0000 "
        "worst=t1 findings=cycles")

ROW_T1 = '<tr><th scope="row">t1</th><td>6</td><td>2</td><td>1.0000</td><td>4</td><td>yes</td></tr>'
ROW_T2 = '<tr><th scope="row">t2</th><td>6</td><td>3</td><td>0.6667</td><td>2</td><td>no</td></tr>'
ROW_T3 = '<tr><th scope="row">t3</th><td>6</td><td>1</td><td>0.0000</td><td>0</td><td>no</td></tr>'
ROW_T4 = '<tr><th scope="row">t4</th><td>7</td><td>3</td><td>1.0000</td><td>4</td><td>yes</td></tr>'
ROW_T5 = '<tr><th scope="row">t5</th><td>1</td><td>&mdash;</td><td>0.0000</td><td>0</td><td>no</td></tr>'

CHECKS = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


def _run(tmp, *extra, jsonl=None):
    jpath = tmp / "recs.jsonl"
    body = FIXTURE.read_text(encoding="utf-8") if jsonl is None else jsonl
    jpath.write_text(body, encoding="utf-8")
    opath = tmp / "card.html"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = tool.main(["--jsonl", str(jpath), "--out", str(opath), *extra])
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


@check("06 record-order invariant")
def t06(tmp):
    lines = [ln for ln in FIXTURE.read_text(encoding="utf-8").splitlines() if ln.strip()]
    _, _, base = _run(tmp)
    _, _, rev = _run(tmp, jsonl="\n".join(reversed(lines)) + "\n")
    assert base == rev


@check("07 cyclic membership")
def t07(tmp):
    _, _, text = _run(tmp)
    assert text.count("<td>yes</td>") == 2
    assert ROW_T1 in text and ROW_T4 in text
    assert ROW_T2 in text and ROW_T3 in text and ROW_T5 in text


@check("08 table sort order (ratio desc, name asc)")
def t08(tmp):
    _, _, text = _run(tmp)
    idx = [text.index(r) for r in (ROW_T1, ROW_T4, ROW_T2, ROW_T3, ROW_T5)]
    assert idx == sorted(idx), idx


@check("09 tie-break name asc")
def t09(tmp):
    _, _, text = _run(tmp)
    assert text.index(ROW_T1) < text.index(ROW_T4)
    assert text.index(ROW_T3) < text.index(ROW_T5)


@check("10 ratio decimals exact")
def t10(tmp):
    _, out, text = _run(tmp)
    assert "max_ratio=1.0000" in out
    assert "<td>0.6667</td>" in text
    assert "<td>1.0000</td>" in text


@check("11 per-trajectory row pins")
def t11(tmp):
    _, _, text = _run(tmp)
    for row in (ROW_T1, ROW_T2, ROW_T3, ROW_T4, ROW_T5):
        assert row in text, row


@check("12 gate boundary inclusive")
def t12(tmp):
    rc, out, text = _run(tmp, "--max-cycle-rate", "2/5")
    assert rc == 1 and "verdict=PASS" in out, (rc, out)
    assert "0.4000" in text


@check("13 gate breach rc 3")
def t13(tmp):
    rc, out, _ = _run(tmp, "--max-cycle-rate", "0.39")
    assert rc == 3, rc
    assert "verdict=FAIL" in out and "cyclic=2" in out, out


@check("14 fail-on-verdict rc 4")
def t14(tmp):
    rc, out, _ = _run(tmp, "--max-cycle-rate", "0.39", "--fail-on-verdict")
    assert rc == 4, rc
    assert "verdict=FAIL" in out


@check("15 min-cycle-ratio inclusive")
def t15(tmp):
    rc, out, text = _run(tmp, "--min-cycle-ratio", "2/3")
    assert rc == 3, rc
    assert "cyclic=3" in out, out
    assert ROW_T2.replace("<td>no</td>", "<td>yes</td>") in text


@check("16 bad_json")
def t16(tmp):
    rc, out, _ = _run(tmp, jsonl='{"traj": "t", "step": 1, "action": "click", "target": "#a"}\nnot json\n')
    assert rc == 2 and "bad_json" in out, (rc, out)


@check("17 bad_record + bad_traj")
def t17(tmp):
    rc, out, _ = _run(tmp, jsonl="[1, 2]\n")
    assert rc == 2 and "bad_record" in out, (rc, out)
    rc, out, _ = _run(tmp, jsonl='{"traj": "  ", "step": 1, "action": "click", "target": "#a"}\n')
    assert rc == 2 and "bad_traj" in out, (rc, out)
    rc, out, _ = _run(tmp, jsonl='{"step": 1, "action": "click", "target": "#a"}\n')
    assert rc == 2 and "bad_traj" in out, (rc, out)


@check("18 bad_step variants")
def t18(tmp):
    one = '{"traj": "t", "step": %s, "action": "click", "target": "#a"}'
    for bad in ('"x"', "0", "true", "-3"):
        rc, out, _ = _run(tmp, jsonl=(one % bad) + "\n")
        assert rc == 2 and "bad_step" in out, (bad, rc, out)
    rc, out, _ = _run(tmp, jsonl="\n".join([one % 1, one % 2, one % 2]) + "\n")
    assert rc == 2 and "bad_step" in out, (rc, out)
    rc, out, _ = _run(tmp, jsonl="\n".join([one % 1, one % 2, one % 4]) + "\n")
    assert rc == 2 and "bad_step" in out, (rc, out)


@check("19 bad_action + bad_target")
def t19(tmp):
    rc, out, _ = _run(tmp, jsonl='{"traj": "t", "step": 1, "action": "", "target": "#a"}\n')
    assert rc == 2 and "bad_action" in out, (rc, out)
    rc, out, _ = _run(tmp, jsonl='{"traj": "t", "step": 1, "action": "click", "target": ""}\n')
    assert rc == 2 and "bad_target" in out, (rc, out)


@check("20 bad_rows")
def t20(tmp):
    rc, out, _ = _run(tmp, jsonl="")
    assert rc == 2 and "bad_rows" in out, (rc, out)
    rc, out, _ = _run(tmp, jsonl="\n\n")
    assert rc == 2 and "bad_rows" in out, (rc, out)


@check("21 bad_max_records 401 / 400 ok")
def t21(tmp):
    rows = ['{"traj": "big", "step": %d, "action": "click", "target": "x%d"}' % (i, i)
            for i in range(1, 402)]
    rc, out, _ = _run(tmp, jsonl="\n".join(rows) + "\n")
    assert rc == 2 and "bad_max_records" in out, (rc, out)
    rc, out, _ = _run(tmp, jsonl="\n".join(rows[:400]) + "\n")
    assert rc == 0, (rc, out)


@check("22 period + ratio arg guards")
def t22(tmp):
    for bad in ("0", "abc"):
        rc, out, _ = _run(tmp, "--max-period", bad)
        assert rc == 2 and "bad_max_period" in out, (bad, rc, out)
    rc, out, _ = _run(tmp, "--min-cycle-ratio", "x")
    assert rc == 2 and "bad_min_cycle_ratio" in out, (rc, out)
    rc, out, _ = _run(tmp, "--max-cycle-rate", "-1")
    assert rc == 2 and "bad_max_cycle_rate" in out, (rc, out)


@check("23 bad_name + bad_title")
def t23(tmp):
    jpath = tmp / "recs.jsonl"
    jpath.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = tool.main(["--jsonl", str(jpath), "--out", "/nonexistent-root/x/card.html"])
    out = buf.getvalue().strip()
    assert rc == 2 and "bad_name" in out, (rc, out)
    rc, out, _ = _run(tmp, "--title", "")
    assert rc == 2 and "bad_title" in out, (rc, out)


@check("24 zero-CDN + svg + one bar per trajectory")
def t24(tmp):
    _, _, text = _run(tmp)
    assert "<script" not in text and "src=" not in text and 'href="http' not in text
    assert "<svg" in text
    assert text.count('<rect x="170.0"') == 5


@check("25 hotspot + gate line")
def t25(tmp):
    _, _, text = _run(tmp)
    assert text.count(tool.HOTSPOT_COLOR) >= 2
    assert tool.BAR_COLOR in text
    assert 'stroke-dasharray="4 3"' in text
    assert "min 0.75" in text


@check("26 single-step trajectory safe")
def t26(tmp):
    rc, out, text = _run(tmp)
    assert rc == 1 and "max_ratio=1.0000" in out and "worst=t1" in out, out
    assert ROW_T5 in text


@check("27 html escape")
def t27(tmp):
    j = ('{"traj": "a&b", "step": 1, "action": "click", "target": "<x>"}\n'
         '{"traj": "a&b", "step": 2, "action": "click", "target": "<x>"}\n')
    rc, out, text = _run(tmp, jsonl=j)
    assert rc == 3 and "worst=a&b" in out, (rc, out)
    assert "a&amp;b" in text
    assert "a&b<" not in text


@pytest.fixture
def tmp(tmp_path):
    return tmp_path


# pytest collection aliases: battery functions are tNN by design; expose
# them as test_NN (module globals set at import time are collected).
for _n, _f in CHECKS:
    globals().setdefault("test_" + _n.split()[0], _f)


def _main():
    tmpdir = Path(tempfile.mkdtemp(prefix="aal-battery-"))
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
