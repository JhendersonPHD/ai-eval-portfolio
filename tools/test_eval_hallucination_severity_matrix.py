"""Wave 255 pins — eval_hallucination_severity_matrix.py (hsm:).

17 deterministic offline pins: fixture envelope/census laws, matrix
law, per-class PR law, worst-min identification, container codes,
field edges, determinism + hash envelope, HTML a11y/zero-CDN, diag
law, envelope recompute, gate inclusive law, rc law, rc-2 via main,
CLI flags, table dimension law, label law, runner child.
"""
from __future__ import annotations

import contextlib
import csv
import hashlib
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import eval_hallucination_severity_matrix as hsm  # noqa: E402

FIXTURE = os.path.join(HERE, "eval_hallucination_severity_matrix_example.csv")

# Fixture ground truth (recomputed independently in test_10).
TP = {"none": 4, "minor": 3, "major": 4, "critical": 4}
PRED_TOT = {"none": 7, "minor": 4, "major": 7, "critical": 6}
SUP_TOT = {"none": 6, "minor": 6, "major": 6, "critical": 6}
A_ACC = 7.0 / 12.0
B_ACC = 8.0 / 12.0
POOLED_ACC = 0.625


def _fixture_text() -> str:
    with open(FIXTURE, encoding="utf-8") as fh:
        return fh.read()


def _csv(rows) -> str:
    return ("model,claim_id,predicted_severity,actual_severity\n"
            + "\n".join(rows) + "\n")


def _env():
    return hsm.run(_fixture_text())[0]


def _html() -> str:
    return hsm.run(_fixture_text())[1]


def test_01_fixture_envelope():
    env, doc = hsm.run(_fixture_text())
    assert env["schema"] == "l3-portfolio/eval-hallucination-severity-matrix/v1"
    assert env["prefix"] == "hsm"
    assert env["benchmark"] == "eval-hallucination-severity-matrix"
    assert env["census"] == {"n_rows": 24, "n_models": 2, "n_classes": 4}
    assert abs(env["accuracy"] - POOLED_ACC) < 1e-12
    assert abs(env["worst_accuracy"] - A_ACC) < 1e-12
    assert env["thresholds"] == {"min_acc": 0.5}
    assert env["verdict"] == "PASS"
    assert len(env["html_sha256"]) == 64
    assert doc.startswith("<!doctype html>")
    assert doc.rstrip().endswith("</html>")


def test_02_matrix_law():
    m = _env()["matrix"]
    assert m["none"]["none"] == 4
    assert m["minor"]["none"] == 1
    assert m["none"]["minor"] == 1
    assert m["major"]["minor"] == 2
    assert m["minor"]["minor"] == 3
    assert m["critical"]["critical"] == 4
    assert m["none"]["critical"] == 1
    assert m["major"]["critical"] == 1
    for p in hsm.SEVERITIES:
        assert sum(m[p].values()) == PRED_TOT[p], p
    for a in hsm.SEVERITIES:
        assert sum(m[p][a] for p in hsm.SEVERITIES) == SUP_TOT[a], a


def test_03_class_pr_law():
    env = _env()
    assert [c["severity"] for c in env["classes"]] == list(hsm.SEVERITIES)
    for c in env["classes"]:
        s = c["severity"]
        p = TP[s] / PRED_TOT[s]
        r = TP[s] / SUP_TOT[s]
        f = 2 * p * r / (p + r)
        assert abs(c["precision"] - p) < 1e-12, s
        assert abs(c["recall"] - r) < 1e-12, s
        assert abs(c["f1"] - f) < 1e-12, s
        assert c["support"] == SUP_TOT[s]
        assert c["predicted"] == PRED_TOT[s]


def test_04_worst_min_identification():
    env = _env()
    models = env["models"]
    assert [m["model"] for m in models] == ["judge-a", "judge-b"]
    assert models[0]["n"] == 12 and models[1]["n"] == 12
    assert abs(models[0]["accuracy"] - A_ACC) < 1e-12
    assert abs(models[1]["accuracy"] - B_ACC) < 1e-12
    assert abs(env["worst_accuracy"] - A_ACC) < 1e-12


def test_05_container_codes():
    def code_of(text, **over):
        try:
            hsm.run(text, **over)
        except hsm.HsmError as exc:
            return exc.code
        return None

    one = "judge-a,c01,none,none"
    cases = [
        ("bad_csv", "", {}),
        ("bad_header", "a,b,c,d\n" + one + "\n", {}),
        ("bad_row", _csv(["judge-a,c01,none"]), {}),
        ("bad_model", _csv([",c01,none,none"]), {}),
        ("bad_claim_id", _csv(["judge-a,,none,none"]), {}),
        ("bad_sev", _csv(["judge-a,c01,severe,none"]), {}),
        ("bad_sev", _csv(["judge-a,c01,none,severe"]), {}),
        ("bad_duplicate", _csv([one, one]), {}),
        ("bad_rows", "model,claim_id,predicted_severity,"
                     "actual_severity\n", {}),
        ("bad_name", _csv([one]), {"name": "  "}),
        ("bad_min_acc", _csv([one]), {"min_acc": "x"}),
        ("bad_min_acc", _csv([one]), {"min_acc": 1.5}),
        ("bad_min_acc", _csv([one]), {"min_acc": float("nan")}),
        ("bad_min_acc", _csv([one]), {"min_acc": -0.1}),
    ]
    seen = set()
    for want, text, over in cases:
        assert code_of(text, **over) == want, (want, text, over)
        seen.add(want)
    assert seen == set(hsm.RC2_CODES)


def test_06_field_edges():
    # whitespace tolerated around fields
    env = hsm.run(_csv([" judge-a , c01 , none , none "]))[0]
    assert env["census"]["n_rows"] == 1
    assert env["models"][0]["model"] == "judge-a"
    # case-strict severities
    try:
        hsm.run(_csv(["judge-a,c01,NONE,none"]))
        raise AssertionError("expected bad_sev")
    except hsm.HsmError as exc:
        assert exc.code == "bad_sev"
    # extra column -> bad_row
    try:
        hsm.run(_csv(["judge-a,c01,none,none,extra"]))
        raise AssertionError("expected bad_row")
    except hsm.HsmError as exc:
        assert exc.code == "bad_row"
    # inclusive gate at accuracy 1.0 boundary
    env = hsm.run(_csv(["judge-a,c01,none,none"]), min_acc=1.0)[0]
    assert abs(env["accuracy"] - 1.0) < 1e-12
    assert env["verdict"] == "PASS"
    env = hsm.run(_csv(["judge-a,c01,none,none"]), min_acc=0.0)[0]
    assert env["verdict"] == "PASS"
    # class order pinned in envelope regardless of input order
    env = hsm.run(_csv(["judge-a,c01,critical,critical",
                        "judge-a,c02,none,none"]))[0]
    assert [c["severity"] for c in env["classes"]] == list(hsm.SEVERITIES)


def test_07_determinism_and_hash():
    text = _fixture_text()
    env_a, doc_a = hsm.run(text)
    env_b, doc_b = hsm.run(text)
    assert doc_a == doc_b
    assert env_a == env_b
    assert hashlib.sha256(doc_a.encode("utf-8")).hexdigest() \
        == env_a["html_sha256"]


def test_08_html_a11y_zero_cdn():
    doc = _html()
    assert doc.startswith("<!doctype html>")
    assert 'lang="en"' in doc
    assert 'charset="utf-8"' in doc
    assert doc.count("<figure>") == 1
    assert doc.count("<figcaption>") == 1
    assert "<script" not in doc
    assert "<link" not in doc
    assert "<img" not in doc
    assert "url(" not in doc


def test_09_diag_law():
    doc = _html()
    assert doc.count('class="diag"') == 4  # exactly n_classes
    env = _env()
    diag_sum = sum(env["matrix"][s][s] for s in hsm.SEVERITIES)
    assert diag_sum == 15  # pooled TP total = 4+3+4+4


def test_10_envelope_recompute():
    env = _env()
    with open(FIXTURE, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    mat = {}
    for r in rows:
        key = (r["predicted_severity"], r["actual_severity"])
        mat[key] = mat.get(key, 0) + 1
    for p in hsm.SEVERITIES:
        for a in hsm.SEVERITIES:
            assert env["matrix"][p][a] == mat.get((p, a), 0), (p, a)
    for pm in env["models"]:
        sub = [r for r in rows if r["model"] == pm["model"]]
        tp = sum(1 for r in sub
                 if r["predicted_severity"] == r["actual_severity"])
        assert pm["n"] == len(sub)
        assert abs(pm["accuracy"] - tp / len(sub)) < 1e-12
    assert abs(env["accuracy"]
               - sum(1 for r in rows
                     if r["predicted_severity"] == r["actual_severity"])
               / len(rows)) < 1e-12


def test_11_gate_inclusive_law():
    text = _fixture_text()
    worst = hsm.run(text)[0]["worst_accuracy"]
    assert abs(worst - A_ACC) < 1e-12
    assert hsm.run(text, min_acc=worst)[0]["verdict"] == "PASS"
    assert hsm.run(text, min_acc=worst + 1e-9)[0]["verdict"] == "FAIL"
    assert hsm.run(text, min_acc=0.0)[0]["verdict"] == "PASS"
    assert hsm.DEFAULT_MIN_ACC == 0.5


def test_12_rc_law():
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert hsm.main([FIXTURE, "--json"]) == 0
        assert hsm.main([FIXTURE, "--json", "--min-acc", "0.60"]) == 3
        assert hsm.main([FIXTURE, "--json", "--min-acc", "0.60",
                         "--fail-on-verdict"]) == 4
    assert hsm.main([os.path.join(HERE, "nope.csv"), "--json"]) == 2


def test_13_rc2_via_main():
    bad = os.path.join(HERE, "_hsm_bad.csv")
    with open(bad, "w", encoding="utf-8") as fh:
        fh.write("model,claim_id,predicted_severity,actual_severity\n"
                 "judge-a,c01,none,none\njudge-a,c01,minor,minor\n")
    try:
        assert hsm.main([bad, "--json"]) == 2
    finally:
        os.remove(bad)


def test_14_cli_flags():
    out = os.path.join(HERE, "_hsm_out.html")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = hsm.main([FIXTURE, "--out", out, "--name", "sev-check",
                       "--json"])
    try:
        assert rc == 0
        env = json.loads(buf.getvalue())
        assert env["benchmark"] == "sev-check"
        assert env["schema"] == hsm.SCHEMA
        with open(out, encoding="utf-8") as fh:
            doc = fh.read()
        assert doc.startswith("<!doctype html>")
        assert "sev-check" in doc
        # default stdout mode prints the HTML
        buf2 = io.StringIO()
        with contextlib.redirect_stdout(buf2):
            assert hsm.main([FIXTURE]) == 0
        assert buf2.getvalue().startswith("<!doctype html>")
    finally:
        os.remove(out)


def test_15_table_dimension_law():
    doc = _html()
    assert doc.count("<table") == 3
    assert doc.count("<caption>") == 3
    assert doc.count("<tr>") == 13  # 3 theads + 4 + 4 + 2 body rows
    assert doc.count('scope="col"') == 14  # 5 + 6 + 3
    assert doc.count('scope="row"') == 10  # 4 + 4 + 2


def test_16_label_law():
    doc = _html()
    env = _env()
    for pm in env["models"]:
        assert pm["model"] in doc
    assert env["benchmark"] in doc
    assert "24 rows" in doc
    assert "verdict: PASS" in doc
    for s in hsm.SEVERITIES:
        assert ("<th scope=\"row\">%s</th>" % s) in doc


def test_17_runner_child():
    if os.environ.get("HSM_PINS_CHILD") == "1":
        return
    env = dict(os.environ, HSM_PINS_CHILD="1")
    proc = subprocess.run([sys.executable, os.path.abspath(__file__)],
                          capture_output=True, text=True, env=env)
    assert proc.returncode == 0, proc.stdout[-500:] + proc.stderr[-500:]
    assert "17 passed" in proc.stdout


if __name__ == "__main__":
    if os.environ.get("HSM_PINS_CHILD") != "1":
        env = dict(os.environ, HSM_PINS_CHILD="1")
        proc = subprocess.run([sys.executable, os.path.abspath(__file__)],
                              capture_output=True, text=True, env=env)
        print(proc.stdout, end="")
        print(proc.stderr, end="")
        sys.exit(proc.returncode)
    tests = [(n, f) for n, f in sorted(globals().items())
             if n.startswith("test_") and callable(f)]
    failures = []
    for name, fn in tests:
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            failures.append((name, exc))
            print("FAIL %s: %s" % (name, exc))
        else:
            print("ok   %s" % name)
    print("%d passed, %d failed" % (len(tests) - len(failures),
                                    len(failures)))
    sys.exit(1 if failures else 0)
