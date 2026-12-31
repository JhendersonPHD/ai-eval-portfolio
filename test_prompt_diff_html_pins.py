"""Pins for tools/prompt_diff_html.py — eval prompt-diff side-by-side HTML CLI."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).parent
TOOL = REPO / "tools" / "prompt_diff_html.py"


def _load():
    spec = importlib.util.spec_from_file_location("pdh", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pdh = _load()


def _rep(records, title="Eval prompt diff report"):
    return pdh.build_report(records, title)


def _rec(name="r1", prompt="What is 2+2?", baseline="it is 4",
         candidate="it is 4", **kw):
    return {"name": name, "prompt": prompt, "baseline": baseline,
            "candidate": candidate, **kw}


# ---------------------------------------------------------------- golden

def test_pin01_golden_structure():
    html, viol, out, rc = _rep([_rec(name="math-01")])
    assert rc == 0 and viol == []
    assert html.startswith("<!doctype html>")
    assert '<html lang="en">' in html
    assert "<main>" in html and "</main>" in html
    assert "<h1>Eval prompt diff report</h1>" in html
    assert "<h2>math-01</h2>" in html
    assert "<caption>Baseline vs candidate outputs for math-01</caption>" in html
    assert out[0]["name"] == "math-01" and out[0]["verdict"] == "identical"


# ---------------------------------------------------------------- diff law

def test_pin02_word_diff_law():
    html, _, out, _ = _rep([_rec(baseline="the quick brown fox",
                                 candidate="the quick red fox")])
    assert "<del>brown</del>" in html and "<ins>red</ins>" in html
    # del lives in the baseline column, ins in the candidate column
    base_cell = html.split('<td class="base">')[1].split("</td>")[0]
    cand_cell = html.split('<td class="cand">')[1].split("</td>")[0]
    assert "<del>brown</del>" in base_cell and "<ins>" not in base_cell
    assert "<ins>red</ins>" in cand_cell and "<del>" not in cand_cell
    assert out[0]["n_removed"] == 1 and out[0]["n_added"] == 1


def test_pin03_identical_law():
    html, _, out, _ = _rep([_rec(baseline="same words", candidate="same words")])
    assert out[0]["verdict"] == "identical"
    assert out[0]["n_removed"] == 0 and out[0]["n_added"] == 0
    assert "<del>" not in html and "<ins>" not in html


# ---------------------------------------------------------------- verdicts

def test_pin04_score_verdict_laws():
    _, _, out, _ = _rep([
        _rec(name="up", baseline="a", candidate="b",
             baseline_score=0.4, candidate_score=0.85),
        _rec(name="down", baseline="a", candidate="b",
             baseline_score=0.9, candidate_score=0.1),
        _rec(name="same", baseline="a", candidate="b",
             baseline_score=0.5, candidate_score=0.5),
    ])
    assert [r["verdict"] for r in out] == ["improved", "regressed", "unchanged"]
    assert out[0]["delta"] == 0.45 and out[1]["delta"] == -0.8


def test_pin05_unscored_and_partial_law():
    _, v1, out1, rc1 = _rep([_rec(name="noscores", baseline="a",
                                  candidate="b")])
    assert out1[0]["verdict"] == "unscored" and v1 == [] and rc1 == 0
    _, v2, out2, rc2 = _rep([_rec(name="partial", baseline="a",
                                  candidate="b", baseline_score=0.5)])
    assert out2[0]["verdict"] == "unscored"
    assert [(x["kind"], x["name"]) for x in v2] == [("non_numeric_score",
                                                     "partial")]
    assert rc2 == 2


def test_pin06_score_range_law():
    _, v, out, _ = _rep([_rec(name="oob", baseline="a", candidate="b",
                              baseline_score=1.5, candidate_score=0.5)])
    assert out[0]["verdict"] == "unscored"
    assert [x["kind"] for x in v] == ["non_numeric_score"]
    _, v2, out2, _ = _rep([_rec(name="edge", baseline="a", candidate="b",
                                baseline_score=0.0, candidate_score=1.0)])
    assert v2 == [] and out2[0]["verdict"] == "improved"


def test_pin07_delta_format_law():
    _, _, out, _ = _rep([_rec(name="d", baseline="a", candidate="b",
                              baseline_score=0.4, candidate_score=0.85)])
    assert out[0]["delta"] == 0.45
    # rendered law: "%+.4f"
    assert "(delta +0.4500)" in json.dumps(_rep([_rec(
        name="d", baseline="a", candidate="b", baseline_score=0.4,
        candidate_score=0.85)])[0])


# ---------------------------------------------------------------- violations

def test_pin08_violation_order_law():
    recs = [
        {"name": "zzz", "prompt": "", "baseline": "a", "candidate": "b"},
        {"name": "aaa", "prompt": "p", "baseline": "a", "candidate": "b",
         "baseline_score": 9},
        {"name": "mmm", "prompt": "p"},
    ]
    _, v, _, rc = _rep(recs)
    assert [(x["kind"], x["name"]) for x in v] == [
        ("bad_record", "mmm"), ("empty_prompt", "zzz"),
        ("non_numeric_score", "aaa")]
    assert rc == 2


def test_pin09_bad_json_line_index():
    path = Path("/tmp/pdh_bad_json.jsonl")
    path.write_text('{"name":"ok","prompt":"p","baseline":"a",'
                    '"candidate":"b"}\nnot json\n')
    records, viol = pdh.load_jsonl(str(path))
    assert viol == [{"kind": "bad_json", "name": "1"}]
    assert len(records) == 1


def test_pin10_escape_law():
    html, _, _, _ = _rep([_rec(name="a<b>&\"c",
                               prompt="<script>x</script>")])
    assert "<script>x</script>" not in html  # escaped everywhere
    assert "&lt;script&gt;" in html
    assert html.count("<script") == 0        # zero script tags in output


# ---------------------------------------------------------------- html laws

def test_pin11_zero_external_law():
    html, _, _, _ = _rep([_rec(name="ext")])
    assert "<link" not in html
    assert "<img" not in html
    assert "src=" not in html
    assert 'href="http' not in html
    assert "<style>" in html  # inline CSS only


def test_pin12_determinism():
    recs = [_rec(name=f"r{i}", prompt=f"p{i}", baseline=f"a b{i}",
                 candidate=f"c b{i}", baseline_score=i / 10,
                 candidate_score=(i + 1) / 10) for i in range(4)]
    html1, _, out1, _ = _rep(recs)
    html2, _, out2, _ = _rep(json.loads(json.dumps(recs)))
    assert html1 == html2 and out1 == out2


# ---------------------------------------------------------------- json + rc

def test_pin13_json_schema_law():
    schema = pdh.SCHEMA
    assert schema == "l3-portfolio/prompt-diff-html/v1"
    _, _, out, _ = _rep([_rec(name="js", baseline_score=0.1,
                              candidate_score=0.9)])
    r = out[0]
    assert r["delta"] == 0.8
    for k in ("name", "verdict", "baseline_score", "candidate_score",
              "delta", "n_removed", "n_added"):
        assert k in r


def test_pin14_rc_laws(tmp_path):
    good = tmp_path / "good.jsonl"
    good.write_text(json.dumps(_rec(name="g")) + "\n")
    r1 = pdh.main([str(good), "--out", str(tmp_path / "o1.html"), "--json"])
    bad = tmp_path / "bad.jsonl"
    bad.write_text(json.dumps({"name": "b", "prompt": ""}) + "\n")
    r2 = pdh.main([str(bad), "--json"])
    r3 = pdh.main([str(tmp_path / "missing.jsonl")])
    assert (r1, r2, r3) == (0, 2, 1)


def test_pin15_summary_counts_law():
    recs = [
        _rec(name="i", baseline="a", candidate="b",
             baseline_score=0.1, candidate_score=0.9),          # improved
        _rec(name="r", baseline="a", candidate="b",
             baseline_score=0.9, candidate_score=0.2),          # regressed
        _rec(name="s"),                                          # identical
    ]
    html, _, out, rc = _rep(recs)
    assert rc == 0
    assert "improved 1, regressed 1, unchanged 0, identical 1, unscored 0" \
        in html
    counts = {k: sum(1 for x in out if x["verdict"] == k)
              for k in ("improved", "regressed", "identical")}
    assert counts == {"improved": 1, "regressed": 1, "identical": 1}


# ---------------------------------------------------------------- CLI

@pytest.mark.parametrize("mode", ["json", "out"])
def test_cli_flag_laws(tmp_path, mode):
    src = REPO / "tools" / "prompt_diff_html_example.jsonl"
    if mode == "json":
        res = subprocess.run([sys.executable, str(TOOL), str(src), "--json"],
                             capture_output=True, text=True)
        assert res.returncode == 0
        d = json.loads(res.stdout)
        assert d["schema"] == pdh.SCHEMA
        assert d["summary"]["improved"] == 1
        assert d["summary"]["regressed"] == 1
        assert d["summary"]["identical"] == 2
    else:
        out = tmp_path / "report.html"
        res = subprocess.run([sys.executable, str(TOOL), str(src),
                              "--out", str(out)],
                             capture_output=True, text=True)
        assert res.returncode == 0
        assert out.exists() and "<!doctype html>" in out.read_text()
