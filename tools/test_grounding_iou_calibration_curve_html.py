#!/usr/bin/env python3
"""test_grounding_iou_calibration_curve_html — 24-pin battery (wave 263).

Standalone: `python3 test_grounding_iou_calibration_curve_html.py` -> prints one
line per pin, exit 0 iff all pass. pytest: parametrized over the same registry.
Ground truth is exact-Fraction hand computation (Guo et al. 2017 ECE/MCE laws):
fixture ECE = 263/480 -> "0.5479", MCE = 19/20 -> "0.9500".
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import shutil
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "grounding_iou_calibration_curve_html.py")
FIXTURE = os.path.join(HERE, "grounding_iou_calibration_curve_example.json")

_spec = importlib.util.spec_from_file_location("gbc_tool", TOOL)
gbc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gbc)

from fractions import Fraction  # noqa: E402  (after importlib load, deliberate order)

REPORT_RE = r"^gbc: rc=3 verdict=CALIBRATION FAIL records=48 bins=10 ece=0\.5479\n$"


def _run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = gbc.main(argv)
    return rc, out.getvalue(), err.getvalue()


def _write(tmp, name, text):
    p = os.path.join(tmp, name)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(text)
    return p


def _recs(*triples):
    return {"records": [{"id": f"r{i:02d}", "confidence": c, "iou": v}
                        for i, (c, v) in enumerate(triples)]}


# Width-0.5 pass set: bin0 {0.0,0.1} mean 0.05 acc 0 gap 0.05; bin1 {0.9,1.0}
# mean 0.95 acc 1 gap 0.05 -> ECE = 0.05 exactly == max-ece 0.05 -> INCLUSIVE pass.
PASS4 = _recs(("0.9", "0.9"), ("1.0", "1.0"), ("0.0", "0.0"), ("0.1", "0.0"))


def _env_fixture(tmp):
    rc, out, err = _run([FIXTURE, "--out", os.path.join(tmp, "curve.html"), "--format", "json"])
    return rc, json.loads(out), err


def check_fixture_identity(tmp):
    rc, env, _ = _env_fixture(tmp)
    assert rc == 3, rc
    assert env["n_records"] == 48
    assert env["bin_width"] == "0.1000"
    assert env["n_bins"] == 10
    assert env["iou_threshold"] == "0.5000"
    assert env["correct_rule"] == "iou >= 0.5000"
    assert env["schema"] == "l3-portfolio/grounding-iou-calibration/v1"
    assert env["generator"] == "grounding_iou_calibration_curve_html"


def check_fixture_ece_mce(tmp):
    _, env, _ = _env_fixture(tmp)
    assert env["ece"] == "0.5479", env["ece"]  # 263/480 HALF-UP
    assert env["mce"] == "0.9500", env["mce"]


def check_fixture_bins(tmp):
    _, env, _ = _env_fixture(tmp)
    by_idx = {b["bin_index"]: b for b in env["bins"]}
    assert len(env["bins"]) == 10
    assert by_idx[2] == {"bin_index": 2, "lo": "0.2000", "hi": "0.3000", "n": 10,
                         "correct": 10, "mean_confidence": "0.2500", "accuracy": "1.0000",
                         "weight": "0.2083", "gap": "0.7500"}, by_idx[2]
    assert by_idx[5] == {"bin_index": 5, "lo": "0.5000", "hi": "0.6000", "n": 10,
                         "correct": 10, "mean_confidence": "0.5000", "accuracy": "1.0000",
                         "weight": "0.2083", "gap": "0.5000"}, by_idx[5]
    assert by_idx[8] == {"bin_index": 8, "lo": "0.8000", "hi": "0.9000", "n": 16,
                         "correct": 16, "mean_confidence": "0.8500", "accuracy": "1.0000",
                         "weight": "0.3333", "gap": "0.1500"}, by_idx[8]
    assert by_idx[9] == {"bin_index": 9, "lo": "0.9000", "hi": "1.0000", "n": 12,
                         "correct": 0, "mean_confidence": "0.9500", "accuracy": "0.0000",
                         "weight": "0.2500", "gap": "0.9500"}, by_idx[9]


def check_fixture_empty_bins(tmp):
    _, env, _ = _env_fixture(tmp)
    empties = [b for b in env["bins"] if b["n"] == 0]
    assert len(empties) == 6
    assert empties[0]["lo"] == "0.0000" and empties[0]["hi"] == "0.1000"
    for b in empties:
        for k in ("mean_confidence", "accuracy", "weight", "gap"):
            assert b[k] == "0.0000", (b["bin_index"], k, b[k])
        assert b["correct"] == 0


def check_fixture_verdict(tmp):
    _, env, _ = _env_fixture(tmp)
    assert env["verdict"] == "CALIBRATION FAIL"
    assert env["gate"] == {"max_ece": "0.0500", "passed": False}
    assert env["findings"] == ["boundary_iou"]


def check_report_line(tmp):
    rc, out, err = _run([FIXTURE, "--out", os.path.join(tmp, "curve.html")])
    assert rc == 3
    assert out == "", repr(out)
    import re
    assert re.match(REPORT_RE, err), repr(err)


def check_pass_rc0(tmp):
    p = _write(tmp, "pass4.json", json.dumps(PASS4))
    rc, out, err = _run([p, "--out", os.path.join(tmp, "p.html"), "--format", "json",
                         "--bin-width", "0.5"])
    env = json.loads(out)
    assert rc == 0, (rc, err)
    assert env["ece"] == "0.0500" and env["verdict"] == "CALIBRATION PASS"
    assert env["findings"] == [] and env["gate"]["passed"] is True


def check_gate_strict_breach(tmp):
    p = _write(tmp, "pass4.json", json.dumps(PASS4))
    rc, out, _ = _run([p, "--out", os.path.join(tmp, "p.html"), "--format", "json",
                       "--bin-width", "0.5", "--max-ece", "0.04"])
    env = json.loads(out)
    assert rc == 3 and env["verdict"] == "CALIBRATION FAIL" and env["gate"]["passed"] is False


def check_fail_on_verdict(tmp):
    rc, _, _ = _run([FIXTURE, "--out", os.path.join(tmp, "f.html"), "--fail-on-verdict"])
    assert rc == 4, rc
    p = _write(tmp, "pass4.json", json.dumps(PASS4))
    rc2, _, _ = _run([p, "--out", os.path.join(tmp, "p.html"), "--bin-width", "0.5",
                      "--fail-on-verdict"])
    assert rc2 == 0, rc2  # flag bites only on a failing gate


def check_rc1_boundary(tmp):
    recs = {"records": PASS4["records"] + [{"id": "r04", "confidence": "0.95", "iou": "0.5"}]}
    p = _write(tmp, "b.json", json.dumps(recs))
    rc, out, _ = _run([p, "--out", os.path.join(tmp, "b.html"), "--format", "json",
                       "--bin-width", "0.5"])
    env = json.loads(out)
    assert rc == 1, (rc, env["findings"])
    assert env["verdict"] == "CALIBRATION PASS"
    assert env["findings"] == ["boundary_iou"]
    assert env["ece"] == "0.0500"  # bin1 now n=3 mean 0.95 acc 1 gap 0.05; ECE unchanged


def check_rc1_single_bin(tmp):
    p = _write(tmp, "s.json", json.dumps(_recs(("0.95", "0.95"), ("0.92", "0.92"))))
    rc, out, _ = _run([p, "--out", os.path.join(tmp, "s.html"), "--format", "json",
                       "--bin-width", "0.5", "--max-ece", "0.99"])
    env = json.loads(out)
    assert rc == 1 and env["findings"] == ["single_bin"], (rc, env["findings"])
    assert env["verdict"] == "CALIBRATION PASS"


def check_bin_index_law(tmp):
    w10 = Fraction(1, 10)
    assert gbc._bin_of(Fraction(0), w10, 10) == 0
    assert gbc._bin_of(Fraction(999, 10000), w10, 10) == 0
    assert gbc._bin_of(Fraction(1, 10), w10, 10) == 1  # half-open: 0.1 -> bin 1
    assert gbc._bin_of(Fraction(999, 1000), w10, 10) == 9
    assert gbc._bin_of(Fraction(1), w10, 10) == 9  # clamp: 1.0 lands in last bin
    w2 = Fraction(1, 2)
    assert gbc._bin_of(Fraction(1, 2), w2, 2) == 1
    assert gbc._bin_of(Fraction(1), w2, 2) == 1
    assert gbc._bin_of(Fraction(3, 4), Fraction(1, 4), 4) == 3
    assert gbc._bin_of(Fraction(1), Fraction(3, 20), 7) == 6  # clamp under 0.15 width


def check_n_bins_law(tmp):
    assert gbc._n_bins(Fraction(1, 10)) == 10
    assert gbc._n_bins(Fraction(1, 4)) == 4
    assert gbc._n_bins(Fraction(3, 20)) == 7  # ceil(1/0.15) = ceil(6.667)
    assert gbc._n_bins(Fraction(1)) == 1
    assert gbc._n_bins(Fraction(1, 3)) == 3


def check_threshold_inclusive(tmp):
    p = _write(tmp, "t.json", json.dumps(_recs(("0.5", "0.5"))))
    rc, out, _ = _run([p, "--out", os.path.join(tmp, "t.html"), "--format", "json"])
    env = json.loads(out)
    assert env["bins"][5]["correct"] == 1 and env["bins"][5]["accuracy"] == "1.0000"
    p2 = _write(tmp, "t2.json", json.dumps(_recs(("0.5", "0.4999"))))
    rc2, out2, _ = _run([p2, "--out", os.path.join(tmp, "t2.html"), "--format", "json"])
    assert json.loads(out2)["bins"][5]["correct"] == 0


def check_structural_name(tmp):
    rc, _, err = _run([os.path.join(tmp, "missing.json"), "--out", os.path.join(tmp, "x.html")])
    assert rc == 2 and "code=bad_name" in err, (rc, err)
    p = _write(tmp, "x.txt", "{}")
    rc2, _, err2 = _run([p, "--out", os.path.join(tmp, "x.html")])
    assert rc2 == 2 and "code=bad_name" in err2, (rc2, err2)


def check_structural_json_records(tmp):
    cases = [("[{", "bad_json"), ("[1,2]", "bad_records"), ("5", "bad_records"),
             ('{"records": 3}', "bad_records"), ('{"records": ["x"]}', "bad_record")]
    for i, (text, code) in enumerate(cases):
        p = _write(tmp, f"j{i}.json", text)
        rc, _, err = _run([p, "--out", os.path.join(tmp, "x.html")])
        assert rc == 2 and f"code={code}" in err, (text, rc, err)


def check_structural_id(tmp):
    cases = ['{"records": [{"id": "", "confidence": "0.5", "iou": "0.5"}]}',
             '{"records": [{"id": "  ", "confidence": "0.5", "iou": "0.5"}]}',
             '{"records": [{"id": "a", "confidence": "0.5", "iou": "0.5"}, {"id": "a", "confidence": "0.5", "iou": "0.5"}]}',
             '{"records": [{"id": 7, "confidence": "0.5", "iou": "0.5"}]}']
    for i, text in enumerate(cases):
        p = _write(tmp, f"i{i}.json", text)
        rc, _, err = _run([p, "--out", os.path.join(tmp, "x.html")])
        assert rc == 2 and "code=bad_id" in err, (text, rc, err)


def check_structural_conf_iou(tmp):
    bad_conf = [None, "abc", "1.5", "-0.1", "1e-2", True, 7]
    for i, v in enumerate(bad_conf):
        rec = {"id": "a", "iou": "0.5"}
        if v is not None:
            rec["confidence"] = v
        p = _write(tmp, f"c{i}.json", json.dumps({"records": [rec]}))
        rc, _, err = _run([p, "--out", os.path.join(tmp, "x.html")])
        assert rc == 2 and "code=bad_confidence" in err, (v, rc, err)
    for i, v in enumerate(["1.2", "abc", None]):
        rec = {"id": "a", "confidence": "0.5"}
        if v is not None:
            rec["iou"] = v
        p = _write(tmp, f"v{i}.json", json.dumps({"records": [rec]}))
        rc, _, err = _run([p, "--out", os.path.join(tmp, "x.html")])
        assert rc == 2 and "code=bad_iou" in err, (v, rc, err)


def check_structural_opts(tmp):
    rec = json.dumps(_recs(("0.5", "0.5")))
    for i, bw in enumerate(["0", "-0.1", "1.5", "abc", "1e-1"]):
        p = _write(tmp, f"bw{i}.json", rec)
        rc, _, err = _run([p, "--out", os.path.join(tmp, "x.html"), "--bin-width", bw])
        assert rc == 2 and "code=bad_bin_width" in err, (bw, rc, err)
    p = _write(tmp, "r1.json", rec)
    rc, _, err = _run([p, "--out", os.path.join(tmp, "x.html"), "--iou-threshold", "1.5"])
    assert rc == 2 and "code=bad_range" in err, (rc, err)
    rc, _, err = _run([p, "--out", os.path.join(tmp, "x.html"), "--max-ece", "abc"])
    assert rc == 2 and "code=bad_max_ece" in err, (rc, err)
    rc, _, err = _run([p, "--out", os.path.join(tmp, "x.html"), "--max-ece", "1.5"])
    assert rc == 2 and "code=bad_range" in err, (rc, err)
    rc, _, err = _run([p, "--out", os.path.join(tmp, "x.html"), "--title", "   "])
    assert rc == 2 and "code=bad_title" in err, (rc, err)

def check_structural_empty_cap(tmp):
    p = _write(tmp, "e.json", '{"records": []}')
    rc, _, err = _run([p, "--out", os.path.join(tmp, "x.html")])
    assert rc == 2 and "code=empty" in err, (rc, err)
    big = _recs(*[(f"0.{i:02d}", "0.6") for i in range(401)])
    p2 = _write(tmp, "big.json", json.dumps(big))
    rc2, _, err2 = _run([p2, "--out", os.path.join(tmp, "x.html")])
    assert rc2 == 2 and "code=bad_max_records" in err2, (rc2, err2)


def check_bom_and_order_invariance(tmp):
    bom = "\ufeff" + json.dumps(_recs(("0.5", "0.5")))
    p = _write(tmp, "bom.json", bom)
    rc, out, _ = _run([p, "--out", os.path.join(tmp, "bom.html"), "--format", "json"])
    assert rc == 3 and json.loads(out)["ece"] == "0.5000"  # single bin: acc 1 vs conf 0.5
    raw = json.load(open(FIXTURE, encoding="utf-8"))
    rev = {"records": list(reversed(raw["records"]))}
    p1 = _write(tmp, "f1.json", json.dumps(raw))
    p2 = _write(tmp, "f2.json", json.dumps(rev))
    rc1, out1, _ = _run([p1, "--out", os.path.join(tmp, "h1.html"), "--format", "json"])
    rc2, out2, _ = _run([p2, "--out", os.path.join(tmp, "h2.html"), "--format", "json"])
    assert (rc1, out1) == (rc2, out2)
    b1 = open(os.path.join(tmp, "h1.html"), "rb").read()
    b2 = open(os.path.join(tmp, "h2.html"), "rb").read()
    assert b1 == b2


def check_html_a11y_and_geometry(tmp):
    _, env, _ = _env_fixture(tmp)
    page = open(os.path.join(tmp, "curve.html"), encoding="utf-8").read()
    assert page.count("<caption>") == 1
    assert page.count('scope="col"') == 8
    assert page.count('scope="row"') == 11  # 10 bin rows + TOTAL
    assert '<title id="gbc-title">' in page and '<desc id="gbc-desc">' in page
    assert 'role="img"' in page and 'aria-labelledby="gbc-title gbc-desc"' in page
    assert "perfect calibration" in page
    assert 'points="204.0,24.0 344.0,24.0 540.0,24.0 596.0,372.0"' in page
    assert '<line x1="64.0" y1="372.0" x2="624.0" y2="24.0"' in page
    assert page.count("<circle") == 4
    assert page.count('class="zero"') == 42  # 6 empty bins x 7 tds
    for banned in ("<script", "<link", "@import", "url("):
        assert banned not in page, banned
    assert "2026" not in page


def check_sha_keys_and_totals(tmp):
    _, env, _ = _env_fixture(tmp)
    raw = open(os.path.join(tmp, "curve.html"), "rb").read()
    assert env["html_sha256"] == hashlib.sha256(raw).hexdigest()
    assert set(env) == {"schema", "generator", "title", "rc", "verdict", "n_records",
                        "bin_width", "n_bins", "iou_threshold", "correct_rule", "bins",
                        "ece", "mce", "gate", "findings", "html_sha256"}, set(env)
    page = raw.decode("utf-8")
    assert ('<th scope="row">TOTAL</th><td>&mdash;</td><td>48</td><td>36</td>'
            '<td>&mdash;</td><td>0.7500</td><td>1.0000</td><td>0.5479</td>') in page


def check_formats(tmp):
    out_html = os.path.join(tmp, "d.html")
    rc, out, _ = _run([FIXTURE, "--out", out_html])
    assert rc == 3 and out == "" and os.path.exists(out_html)
    rc2, out2, _ = _run([FIXTURE, "--out", out_html, "--format", "json"])
    assert json.loads(out2)["n_records"] == 48
    rc3, out3, _ = _run([FIXTURE, "--out", out_html, "--format", "both"])
    assert json.loads(out3)["n_records"] == 48 and rc3 == 3


CHECKS = [
    ("fixture_identity", check_fixture_identity),
    ("fixture_ece_mce", check_fixture_ece_mce),
    ("fixture_bins", check_fixture_bins),
    ("fixture_empty_bins", check_fixture_empty_bins),
    ("fixture_verdict", check_fixture_verdict),
    ("report_line", check_report_line),
    ("pass_rc0", check_pass_rc0),
    ("gate_strict_breach", check_gate_strict_breach),
    ("fail_on_verdict", check_fail_on_verdict),
    ("rc1_boundary", check_rc1_boundary),
    ("rc1_single_bin", check_rc1_single_bin),
    ("bin_index_law", check_bin_index_law),
    ("n_bins_law", check_n_bins_law),
    ("threshold_inclusive", check_threshold_inclusive),
    ("structural_name", check_structural_name),
    ("structural_json_records", check_structural_json_records),
    ("structural_id", check_structural_id),
    ("structural_conf_iou", check_structural_conf_iou),
    ("structural_opts", check_structural_opts),
    ("structural_empty_cap", check_structural_empty_cap),
    ("bom_and_order_invariance", check_bom_and_order_invariance),
    ("html_a11y_and_geometry", check_html_a11y_and_geometry),
    ("sha_keys_and_totals", check_sha_keys_and_totals),
    ("formats", check_formats),
]


def main():
    fails = 0
    for name, fn in CHECKS:
        tmp = tempfile.mkdtemp(prefix="gbc-test-")
        try:
            fn(tmp)
            print(f"PIN {name} OK")
        except AssertionError as exc:
            fails += 1
            print(f"PIN {name} FAIL: {exc}")
        finally:
            shutil.rmtree(tmp)
    print(f"{len(CHECKS) - fails}/{len(CHECKS)} passed")
    return 0 if fails == 0 else 1


try:
    import pytest
except ImportError:  # standalone battery does not need pytest
    pytest = None

if pytest is not None:

    @pytest.mark.parametrize("name,fn", [(n, f) for n, f in CHECKS])
    def test_pin(name, fn, tmp_path):
        fn(str(tmp_path))


if __name__ == "__main__":
    raise SystemExit(main())
