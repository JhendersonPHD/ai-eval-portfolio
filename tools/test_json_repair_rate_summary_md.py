#!/usr/bin/env python3
"""Wave 270 battery for tools/json_repair_rate_summary_md.py — 27 checks.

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
TOOL = HERE / "json_repair_rate_summary_md.py"
FIXTURE = HERE / "json_repair_rate_summary_example.jsonl"

spec = importlib.util.spec_from_file_location("jrrs_tool", TOOL)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)

LINE = ("jrrs: rc=1 verdict=PASS families=3 records=13 min_delta=0.0000 "
        "worst=beta rescues=4 findings=rescues,breaks")

ROW_ACME = "| acme | 6 | 0.6667 (4/6) | 1.0000 (6/6) | +0.3333 | 2 | 0 |"
ROW_BETA = "| beta | 4 | 0.7500 (3/4) | 0.7500 (3/4) | 0.0000 | 1 | 1 |"
ROW_GAMMA = "| gamma | 3 | 0.3333 (1/3) | 0.6667 (2/3) | +0.3333 | 1 | 0 |"

BANNER = ("**VERDICT:** PASS - min family delta 0.0000 >= --min-delta 0 "
          "(inclusive); families 3; records 13; rescues 4; breaks 1; "
          "worst family beta delta 0.0000.")

CHECKS = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


def _run(tmp, *extra, jsonl_text=None):
    jpath = tmp / "rows.jsonl"
    body = FIXTURE.read_text(encoding="utf-8") if jsonl_text is None else jsonl_text
    jpath.write_text(body, encoding="utf-8")
    opath = tmp / "report.md"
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
    raw = (tmp / "report.md").read_bytes()
    assert raw[:3] == b"\xef\xbb\xbf", raw[:3]


@check("04 sha pin")
def t04(tmp):
    _run(tmp)
    raw = (tmp / "report.md").read_text(encoding="utf-8")
    m = re.search(r"md_sha256: ([0-9a-f]{64})", raw)
    assert m, "no sha pin in stats line"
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
    lines = [ln for ln in FIXTURE.read_text(encoding="utf-8").splitlines()
             if ln.strip()]
    _, _, base = _run(tmp)
    _, _, rev = _run(tmp, jsonl_text="\n".join(reversed(lines)) + "\n")
    assert base == rev


@check("07 family row pins")
def t07(tmp):
    _, _, text = _run(tmp)
    for row in (ROW_ACME, ROW_BETA, ROW_GAMMA):
        assert row in text, row


@check("08 family sort asc")
def t08(tmp):
    _, _, text = _run(tmp)
    idx = [text.index(r) for r in (ROW_ACME, ROW_BETA, ROW_GAMMA)]
    assert idx == sorted(idx), idx


@check("09 verdict banner exact")
def t09(tmp):
    _, _, text = _run(tmp)
    assert BANNER in text, text[:400]


@check("10 summary table pins")
def t10(tmp):
    _, _, text = _run(tmp)
    for pin in ("| families | 3 |", "| records | 13 |",
                "| raw schema pass | 0.6154 (8/13) |",
                "| repaired schema pass | 0.8462 (11/13) |",
                "| rescue count | 4 |", "| break count | 1 |",
                "| min family delta | 0.0000 |", "| worst family | beta |"):
        assert pin in text, pin


@check("11 delta pins")
def t11(tmp):
    _, _, text = _run(tmp)
    assert text.count("+0.3333") == 2, text.count("+0.3333")
    assert "| 0.0000 | 1 | 1 |" in text
    assert "-0." not in text


@check("12 gate boundary inclusive")
def t12(tmp):
    rc, out, _ = _run(tmp, "--min-delta", "0/1")
    assert rc == 1 and "verdict=PASS" in out, (rc, out)


@check("13 gate breach rc 3")
def t13(tmp):
    rc, out, text = _run(tmp, "--min-delta", "0.0001")
    assert rc == 3, rc
    assert "verdict=FAIL" in out and "min_delta=0.0000" in out, out
    assert "**VERDICT:** FAIL" in text


@check("14 fail-on-verdict rc 4")
def t14(tmp):
    rc, out, _ = _run(tmp, "--min-delta", "0.0001", "--fail-on-verdict")
    assert rc == 4, rc
    assert "verdict=FAIL" in out


@check("15 bad_json")
def t15(tmp):
    rc, out, _ = _run(tmp, jsonl_text="not json\n")
    assert rc == 2 and "bad_json" in out, (rc, out)
    rc, out, _ = _run(tmp, jsonl_text='{"model": "a-1", "raw_ok": true, '
                                      '"repair_ok": true}\n[1,2]\n')
    assert rc == 2 and "bad_json" in out, (rc, out)


@check("16 bad_model")
def t16(tmp):
    for body in ('{"raw_ok": true, "repair_ok": true}\n',
                 '{"model": "", "raw_ok": true, "repair_ok": true}\n',
                 '{"model": 5, "raw_ok": true, "repair_ok": true}\n'):
        rc, out, _ = _run(tmp, jsonl_text=body)
        assert rc == 2 and "bad_model" in out, (body, rc, out)


@check("17 bad_bool")
def t17(tmp):
    rc, out, _ = _run(tmp, jsonl_text='{"model": "a-1", "raw_ok": "true", '
                                      '"repair_ok": true}\n')
    assert rc == 2 and "bad_bool" in out, (rc, out)
    rc, out, _ = _run(tmp, jsonl_text='{"model": "a-1", "raw_ok": true, '
                                      '"repair_ok": 1}\n')
    assert rc == 2 and "bad_bool" in out, (rc, out)


@check("18 bad_rows + bad_max_records 401 / 400 ok")
def t18(tmp):
    rc, out, _ = _run(tmp, jsonl_text="")
    assert rc == 2 and "bad_rows" in out, (rc, out)
    row = '{"model": "q-%d", "raw_ok": true, "repair_ok": true}\n'
    big = "".join(row % i for i in range(1, 402))
    rc, out, _ = _run(tmp, jsonl_text=big)
    assert rc == 2 and "bad_max_records" in out, (rc, out)
    rc, out, _ = _run(tmp, jsonl_text="".join(row % i for i in range(1, 401)))
    assert rc == 0, (rc, out)


@check("19 bad_family")
def t19(tmp):
    rc, out, _ = _run(tmp, jsonl_text='{"model": "-x1", "raw_ok": true, '
                                      '"repair_ok": true}\n')
    assert rc == 2 and "bad_family" in out, (rc, out)
    rc, out, _ = _run(tmp, jsonl_text='{"model": "a|b-1", "raw_ok": true, '
                                      '"repair_ok": true}\n')
    assert rc == 2 and "bad_family" in out, (rc, out)


@check("20 bad_min_delta guards")
def t20(tmp):
    for bad in ("x", "-1"):
        rc, out, _ = _run(tmp, "--min-delta", bad)
        assert rc == 2 and "bad_min_delta" in out, (bad, rc, out)


@check("21 bad_name + bad_title")
def t21(tmp):
    jpath = tmp / "rows.jsonl"
    jpath.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = tool.main(["--jsonl", str(jpath),
                        "--out", "/nonexistent-root/x/report.md"])
    out = buf.getvalue().strip()
    assert rc == 2 and "bad_name" in out, (rc, out)
    rc, out, _ = _run(tmp, "--title", "")
    assert rc == 2 and "bad_title" in out, (rc, out)


@check("22 MD structure + findings lines")
def t22(tmp):
    _, _, text = _run(tmp)
    assert text.startswith("# Structured-output JSON repair rate summary")
    assert ("| family | n | raw pass | repaired pass | delta | rescues | "
            "breaks |") in text
    assert "<script" not in text
    assert ("- `rescues` (4) - failed the raw schema but passed after JSON "
            "repair") in text
    assert "- `breaks` (1) - passed the raw schema but failed after JSON " \
           "repair" in text
    assert "_none_" not in text


@check("23 stats line pin")
def t23(tmp):
    _, _, text = _run(tmp)
    assert ("n_records: 13 | min_delta: 0.0000 | gate: PASS | "
            "findings: rescues,breaks | md_sha256: ") in text


@check("24 worst-family pins")
def t24(tmp):
    _, out, text = _run(tmp)
    assert "worst=beta" in out
    assert "worst family beta delta 0.0000" in text


@check("25 title passthrough")
def t25(tmp):
    _, out, text = _run(tmp, "--title", "Repairs | rates")
    assert "# Repairs | rates" in text
    assert out.startswith("jrrs: rc=1")


@check("26 family case normalization")
def t26(tmp):
    rc, out, text = _run(tmp, jsonl_text='{"model": "ACME-9b", "raw_ok": true, '
                                         '"repair_ok": true}\n')
    assert rc == 0 and "worst=acme" in out, (rc, out)
    assert "| acme | 1 | 1.0000 (1/1) | 1.0000 (1/1) | 0.0000 | 0 | 0 |" in text


@check("27 single-family clean rc 0")
def t27(tmp):
    rc, out, _ = _run(tmp, jsonl_text='{"model": "acme-1", "raw_ok": true, '
                                      '"repair_ok": true}\n'
                                      '{"model": "acme-2", "raw_ok": true, '
                                      '"repair_ok": true}\n')
    assert rc == 0, (rc, out)
    assert out == ("jrrs: rc=0 verdict=PASS families=1 records=2 min_delta="
                   "0.0000 worst=acme rescues=0"), out


@pytest.fixture
def tmp(tmp_path):
    return tmp_path


# pytest collection aliases: battery functions are tNN by design; expose
# them as test_NN (module globals set at import time are collected).
for _n, _f in CHECKS:
    globals().setdefault("test_" + _n.split()[0], _f)


def _main():
    tmpdir = Path(tempfile.mkdtemp(prefix="jrrs-battery-"))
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
