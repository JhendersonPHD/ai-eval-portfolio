"""Wave 253 pins — rag_citation_pr_curve.py (rcc:).

17 deterministic offline pins: envelope/census/AUC laws, sort + tie-merge
law, curve prepend law, worst-min + tie law, container codes, field
edges, determinism + hash envelope, a11y structure, SVG geometry law,
envelope recompute, gate inclusive law, rc law, rc-2 via main, CLI
flags, geometry mapping, multi-SVG law, runner child.
"""
from __future__ import annotations

import contextlib
import csv
import hashlib
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import rag_citation_pr_curve as rcc  # noqa: E402

FIXTURE = os.path.join(HERE, "rag_citation_pr_curve_example.csv")
RC2_CODES = ("bad_csv", "bad_row", "bad_model", "bad_claim_id",
             "bad_score", "bad_label", "bad_duplicate", "bad_rows",
             "bad_name", "bad_min_auc")

PERFECT_POINTS = [[0.0, 1.0], [0.25, 1.0], [0.5, 1.0], [0.75, 1.0],
                  [1.0, 1.0], [1.0, 0.8], [1.0, 4 / 6]]
GOOD_POINTS = [[0.0, 1.0], [0.25, 1.0], [0.25, 0.5], [0.5, 2 / 3],
               [0.5, 0.5], [0.75, 0.5], [0.75, 3 / 7], [1.0, 0.5],
               [1.0, 4 / 9]]
GOOD_AUC = 107.0 / 168.0


def _csv(rows, header="model,claim_id,score,label") -> str:
    return header + "\n" + "\n".join(rows) + "\n"


def _env(**over) -> dict:
    rows = over.get("rows")
    if rows is None:
        with open(FIXTURE, encoding="utf-8") as fh:
            text = fh.read()
    elif isinstance(rows, str):
        text = rows
    else:
        text = _csv(rows)
    return rcc.run(text, name=over.get("name"),
                   min_auc=over.get("min_auc"))[0]


def _models(env) -> dict:
    return {m["id"]: m for m in env["models"]}


def test_01_fixture_envelope():
    with open(FIXTURE, encoding="utf-8") as fh:
        env, _ = rcc.run(fh.read())
    assert env["schema"] == "l3-portfolio/rag-citation-pr-curve/v1"
    assert env["prefix"] == "rcc"
    assert env["benchmark"] == "rag-citation-precision-recall"
    assert env["census"] == {"n_models": 2, "n_rows": 15, "n_claims": 15,
                             "n_positives": 8}
    mm = _models(env)
    assert mm["model-perfect"]["auc"] == 1.0
    assert abs(mm["model-good"]["auc"] - GOOD_AUC) < 1e-12
    assert mm["model-perfect"]["n_points"] == 7
    assert mm["model-good"]["n_points"] == 9
    assert env["worst_model"]["id"] == "model-good"
    assert abs(env["worst_model"]["auc"] - GOOD_AUC) < 1e-12
    assert env["thresholds"] == {"min_auc": 0.6}
    assert env["verdict"] == "PASS"
    assert len(env["html_sha256"]) == 64
    assert len(mm["model-good"]["svg_sha256"]) == 64


def test_02_sort_and_tie_merge_laws():
    env = _env()
    mm = _models(env)
    assert mm["model-perfect"]["points"] == PERFECT_POINTS
    # g5/g9 both score 0.5 -> ONE merged threshold point at (0.75, 0.5)
    assert mm["model-good"]["points"] == GOOD_POINTS
    assert [m["id"] for m in env["models"]] == ["model-good",
                                                "model-perfect"]


def test_03_curve_prepend_law():
    env = _env(rows=["m,c1,0.9,unsupported", "m,c2,0.5,unsupported"])
    m = env["models"][0]
    assert m["n_positives"] == 0
    assert m["auc"] == 0.0
    assert m["points"][0] == [0.0, 1.0]
    assert all(r == 0.0 for r, _ in m["points"])
    env = _env(rows=["m,c1,0.9,supported"])
    assert env["models"][0]["auc"] == 1.0


def test_04_worst_min_and_tie_law():
    rows = ["m-a,c1,0.9,supported", "m-a,c2,0.5,unsupported",
            "m-b,c1,0.9,supported", "m-b,c2,0.5,unsupported"]
    env = _env(rows=rows)
    mm = _models(env)
    assert mm["m-a"]["auc"] == mm["m-b"]["auc"]
    assert env["worst_model"]["id"] == "m-a"  # tie -> id-sorted first
    env = _env(rows=["m-a,c1,0.9,supported", "m-a,c2,0.8,unsupported",
                     "m-b,c1,0.9,supported", "m-b,c2,0.2,supported"])
    assert env["worst_model"]["id"] == "m-a"  # m-a has lower AUC


def test_05_container_codes():
    got = set()
    cases = {
        "bad_csv": "model,claim_id\nm,c\n",
        "bad_row": _csv(["m,c,0.5"]),
        "bad_model": _csv([",c,0.5,supported"]),
        "bad_claim_id": _csv(["m,,0.5,supported"]),
        "bad_score": _csv(["m,c,abc,supported"]),
        "bad_label": _csv(["m,c,0.5,maybe"]),
        "bad_duplicate": _csv(["m,c1,0.5,supported", "m,c1,0.9,supported"]),
        "bad_rows": "model,claim_id,score,label\n",
    }
    for code, text in cases.items():
        try:
            rcc.run(text)
        except rcc.RccError as exc:
            assert exc.code == code, (code, exc.code)
            got.add(exc.code)
    for bad in ("x", 1.5, float("nan"), -0.1):
        try:
            rcc.run(_csv(["m,c,0.5,supported"]), min_auc=bad)
        except rcc.RccError as exc:
            assert exc.code == "bad_min_auc"
        else:
            raise AssertionError("no bad_min_auc for %r" % (bad,))
    got.add("bad_min_auc")
    try:
        rcc.run(_csv(["m,c,0.5,supported"]), name="  ")
    except rcc.RccError as exc:
        assert exc.code == "bad_name"
        got.add("bad_name")
    assert got == set(RC2_CODES), got


def test_06_field_edges():
    hit = None
    for bad in ("1.5", "-0.2", "nan", "inf", ""):
        try:
            rcc.run(_csv(["m,c,%s,supported" % bad]))
        except rcc.RccError as exc:
            hit = exc.code
    assert hit == "bad_score"
    try:
        rcc.run(_csv(["m,c,0.5,supported,extra"]))
    except rcc.RccError as exc:
        assert exc.code == "bad_row"
    # reordered header still parses (order-free law)
    env = rcc.run("score,model,label,claim_id\n0.9,m,supported,c1\n")[0]
    assert env["census"]["n_claims"] == 1


def test_07_deterministic():
    with open(FIXTURE, encoding="utf-8") as fh:
        text = fh.read()
    env_a, html_a = rcc.run(text)
    env_b, html_b = rcc.run(text)
    assert html_a == html_b
    assert env_a == env_b
    assert hashlib.sha256(html_a.encode("utf-8")).hexdigest() \
        == env_a["html_sha256"]
    for i, m in enumerate(env_a["models"]):
        svg = rcc.render_svg(m, i)
        assert hashlib.sha256(svg.encode("utf-8")).hexdigest() \
            == m["svg_sha256"]
        assert svg in html_a
        assert m["svg_sha256"][:12] in html_a  # figcaption prefix


def test_08_html_a11y_law():
    html = _env_rows_html()
    assert html.count('role="img"') == 2
    assert html.count('<title id="rcc-t') == 2
    assert html.count('<desc id="rcc-d') == 2
    assert html.count("aria-labelledby=") == 2
    assert html.count("<figure>") == 2
    assert html.count("<figcaption>") == 2
    assert "<script" not in html and "<link" not in html
    assert "<img" not in html and "url(" not in html


def _env_rows_html() -> str:
    with open(FIXTURE, encoding="utf-8") as fh:
        return rcc.run(fh.read())[1]


def test_09_svg_geometry_law():
    html = _env_rows_html()
    polys = re.findall(r'<polyline points="([^"]+)"', html)
    assert len(polys) == 2
    env = _env()
    mm = _models(env)
    for poly, m in zip(polys, env["models"]):
        toks = poly.split(" ")
        assert len(toks) == mm[m["id"]]["n_points"]
        for tok in toks:
            for coord in tok.split(","):
                assert re.fullmatch(r"\d+\.\d", coord), coord  # 1dp law
    assert 'stroke="#58a6ff"' in html  # curve color


def test_10_envelope_recomputes():
    with open(FIXTURE, encoding="utf-8") as fh:
        doc = list(csv.DictReader(fh))
    env = _env()
    mm = _models(env)
    for mid in ("model-good", "model-perfect"):
        rows = sorted((r for r in doc if r["model"] == mid),
                      key=lambda r: (-float(r["score"]), r["claim_id"]))
        pos = sum(1 for r in rows if r["label"] == "supported")
        pts = [[0.0, 1.0]]
        tp = 0
        cum_k = 0
        i = 0
        while i < len(rows):
            j = i
            while j < len(rows) and float(rows[j]["score"]) == float(
                    rows[i]["score"]):
                j += 1
            grp = rows[i:j]
            tp += sum(1 for r in grp if r["label"] == "supported")
            cum_k += len(grp)
            pts.append([tp / pos, tp / cum_k])
            i = j
        assert pts == mm[mid]["points"], mid
        assert abs(rcc.auc_of(pts) - mm[mid]["auc"]) < 1e-12
    assert mm["model-perfect"]["n_claims"] == 6
    assert mm["model-good"]["n_claims"] == 9


def test_11_gate_inclusive_law():
    with open(FIXTURE, encoding="utf-8") as fh:
        text = fh.read()
    worst = rcc.run(text)[0]["worst_model"]["auc"]
    env = rcc.run(text, min_auc=worst)[0]
    assert env["verdict"] == "PASS"  # boundary inclusive
    env = rcc.run(text, min_auc=worst + 1e-9)[0]
    assert env["verdict"] == "FAIL"
    assert rcc.DEFAULT_MIN_AUC == 0.6


def test_12_rc_law():
    assert rcc.main([FIXTURE, "--json"]) == 0
    assert rcc.main([FIXTURE, "--json", "--min-auc", "0.70"]) == 3
    assert rcc.main([FIXTURE, "--json", "--min-auc", "0.70",
                     "--fail-on-verdict"]) == 4
    assert rcc.main([os.path.join(HERE, "nope.csv"), "--json"]) == 2
    bp = os.path.join(HERE, "_bad_rc2_rcc.csv")
    with open(bp, "w", encoding="utf-8") as fh:
        fh.write("model,claim_id\nm,c\n")
    try:
        assert rcc.main([bp, "--json"]) == 2
    finally:
        os.remove(bp)


def test_13_rc2_code_via_main():
    bp = os.path.join(HERE, "_bad_code_rcc.csv")
    with open(bp, "w", encoding="utf-8") as fh:
        fh.write(_csv(["m,c,0.5,maybe"]))
    try:
        assert rcc.main([bp, "--json"]) == 2
    finally:
        os.remove(bp)


def test_14_cli_flags():
    out = os.path.join(HERE, "_out_rcc_wave253.html")
    buf0 = io.StringIO()
    with contextlib.redirect_stdout(buf0):
        rc = rcc.main([FIXTURE, "--out", out, "--name", "cli-check",
                       "--min-auc", "0.5"])
    assert rc == 0
    with open(out, encoding="utf-8") as fh:
        html = fh.read()
    try:
        assert "<h1>cli-check</h1>" in html and "<figure>" in html
        assert 'role="img"' in html
    finally:
        os.remove(out)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = rcc.main([FIXTURE, "--json"])
    assert rc == 0
    env = json.loads(buf.getvalue())
    assert env["schema"] == "l3-portfolio/rag-citation-pr-curve/v1"
    assert env["benchmark"] == "rag-citation-precision-recall"


def test_15_geometry_mapping_law():
    assert rcc.x_of(0.0) == 48.0
    assert rcc.x_of(1.0) == 456.0
    assert rcc.x_of(0.25) == 150.0
    assert rcc.y_of(0.0) == 312.0
    assert rcc.y_of(1.0) == 24.0
    assert rcc.y_of(0.5) == 168.0


def test_16_multi_svg_law():
    html = _env_rows_html()
    assert html.count("<svg ") == 2
    assert html.count("</svg>") == 2
    env = _env()
    shas = [m["svg_sha256"] for m in env["models"]]
    assert len(set(shas)) == 2
    for sha in shas:
        assert sha[:12] in html


def test_17_runner_child():
    if os.environ.get("RCC_PINS_CHILD") == "1":
        return
    proc = subprocess.run(
        [sys.executable, os.path.abspath(__file__)],
        capture_output=True, text=True,
        env=dict(os.environ, RCC_PINS_CHILD="1"))
    assert proc.returncode == 0, proc.stdout[-500:] + proc.stderr[-500:]
    assert "17 passed" in proc.stdout


if __name__ == "__main__":
    if os.environ.get("RCC_PINS_CHILD") != "1":
        env = dict(os.environ, RCC_PINS_CHILD="1")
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