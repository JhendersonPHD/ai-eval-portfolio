#!/usr/bin/env python3
"""test_eval_rubric_agreement_matrix_html — 24-pin battery (standalone + pytest).

Pins the shipped laws of eval_rubric_agreement_matrix_html.py: fixture GT
(kappa 57/113, po 17/24, pe 79/192, moderate band, rc 3 at the 0.60 gate),
gate inclusivity, rc ladder, degenerate pe==1 law, _fixed4/_band math,
structural codes, a11y pins, order invariance, no-timestamps, BOM tolerance.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "eval_rubric_agreement_matrix_html.py"
FIXTURE = HERE / "eval_rubric_agreement_matrix_example.jsonl"

_spec = importlib.util.spec_from_file_location("eam_tool", TOOL)
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

FIXTURE_GT = {
    "po": Fraction(17, 24),
    "pe": Fraction(79, 192),
    "kappa": Fraction(57, 113),
    "band": "moderate",
    "agree": 34,
    "disagree": 14,
    "n": 48,
}

CHECKS: list[tuple[str, object]] = []


def check(name: str):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


def run(*args: str) -> tuple[int, str, str]:
    proc = subprocess.run(
        [sys.executable, str(TOOL), *args], capture_output=True, text=True
    )
    return proc.returncode, proc.stdout, proc.stderr


def env_of(*args: str) -> dict:
    rc, out, _ = run(str(FIXTURE), "--format", "json", *args)
    assert rc in (0, 1, 3, 4), rc
    return json.loads(out)


def tmp_jsonl(lines: list[str]) -> str:
    fh = tempfile.NamedTemporaryFile(
        "w", suffix=".jsonl", delete=False, encoding="utf-8"
    )
    fh.write("\n".join(lines) + ("\n" if lines else ""))
    fh.close()
    return fh.name


# ---------------------------------------------------------------- GT pins


@check("fixture GT: po/pe/kappa exact fractions + band + counts")
def _gt():
    d = env_of()
    assert round(d["po"], 12) == round(float(FIXTURE_GT["po"]), 12), d["po"]
    assert round(d["pe"], 12) == round(float(FIXTURE_GT["pe"]), 12), d["pe"]
    assert round(d["kappa"], 12) == round(float(FIXTURE_GT["kappa"]), 12), d["kappa"]
    assert d["band"] == "moderate"
    assert d["agree_count"] == 34 and d["disagree_count"] == 14
    assert d["n_items"] == 48
    assert d["labels"] == ["fail", "partial", "pass"]


@check("largest disagreement cell pass->partial count 8")
def _largest():
    d = env_of()
    assert d["largest_disagreement_cell"] == {
        "label_a": "pass", "label_b": "partial", "count": 8,
    }


@check("disagreement list sorted by item_id; first is it-007 partial/pass")
def _dis_sorted():
    d = env_of()
    ids = [x["item_id"] for x in d["disagreements"]]
    assert ids == sorted(ids)
    assert d["disagreements"][0] == {
        "item_id": "it-007", "rater_a": "partial", "rater_b": "pass",
    }


@check("confusion matrix counts: rows a / cols b, diagonal sums to agree_count")
def _confusion():
    d = env_of()
    c = d["confusion"]["counts"]
    assert d["confusion"]["rows_rater_a"] == ["fail", "partial", "pass"]
    assert c[2][1] == 8 and c[1][2] == 4 and c[0][2] == 2  # planted cells
    diag = sum(c[i][i] for i in range(3))
    assert diag == d["agree_count"] == 34


@check("gate default 0.60: FAIL rc 3 + verdict")
def _gate_fail():
    d = env_of()
    assert d["gate"] == {"min_kappa": 0.6, "passed": False}
    assert d["verdict"] == "KAPPA FAIL" and d["rc"] == 3


@check("gate --min-kappa 0.50: PASS rc 0")
def _gate_pass():
    d = env_of("--min-kappa", "0.50")
    assert d["gate"]["passed"] is True and d["rc"] == 0
    assert d["verdict"] == "KAPPA PASS"


@check("gate inclusivity: kappa 57/113 >= 0.5044 passes, >= 0.5045 fails")
def _gate_inclusive():
    assert env_of("--min-kappa", "0.5044")["rc"] == 0
    assert env_of("--min-kappa", "0.5045")["rc"] == 3


@check("--fail-on-verdict turns breach into rc 4")
def _rc4():
    d = env_of("--fail-on-verdict")
    assert d["rc"] == 4 and d["verdict"] == "KAPPA FAIL"


@check("degenerate single-category: pe==1 -> kappa 1 + finding + rc 1")
def _degenerate():
    p = tmp_jsonl([json.dumps({"item_id": f"d{i}", "rater_a": "pass", "rater_b": "pass"})
                   for i in range(5)])
    rc, out, _ = run(p, "--format", "json")
    d = json.loads(out)
    assert rc == 1
    assert d["po"] == 1.0 and d["pe"] == 1.0 and d["kappa"] == 1.0
    assert d["band"] == "almost perfect"
    assert len(d["findings"]) == 1 and "degenerate_marginals" in d["findings"][0]


# ---------------------------------------------------------------- math pins


@check("_fixed4 HALF-UP 4dp pins incl. negatives and 0.00005 boundary")
def _fixed4():
    assert tool._fixed4(Fraction(57, 113)) == "0.5044"
    assert tool._fixed4(Fraction(17, 24)) == "0.7083"
    assert tool._fixed4(Fraction(79, 192)) == "0.4115"
    assert tool._fixed4(Fraction(-1, 3)) == "-0.3333"
    assert tool._fixed4(Fraction(1, 20000)) == "0.0001"   # 0.00005 HALF-UP up
    assert tool._fixed4(Fraction(-1, 20000)) == "-0.0001"
    assert tool._fixed4(Fraction(0)) == "0.0000"
    assert tool._fixed4(Fraction(1)) == "1.0000"


@check("_band Landis-Koch pins (inclusive upper bounds)")
def _bands():
    b = tool._band
    assert b(Fraction(0)) == "poor"
    assert b(Fraction(-1, 10)) == "poor"
    assert b(Fraction(1, 5)) == "slight"                # 0.20 inclusive
    assert b(Fraction(2001, 10000)) == "fair"
    assert b(Fraction(2, 5)) == "fair"                  # 0.40 inclusive
    assert b(Fraction(4001, 10000)) == "moderate"
    assert b(Fraction(3, 5)) == "moderate"              # 0.60 inclusive
    assert b(Fraction(6001, 10000)) == "substantial"
    assert b(Fraction(4, 5)) == "substantial"           # 0.80 inclusive
    assert b(Fraction(8001, 10000)) == "almost perfect"
    assert b(Fraction(1)) == "almost perfect"


# ---------------------------------------------------------------- rc-2 pins


@check("structural: missing file / bad json / bad record / empty / dup id")
def _structural_basic():
    assert run("/nonexistent/x.jsonl")[0] == 2
    p = tmp_jsonl(['{"item_id": "a", "rater_a": "x",'])
    rc, _, err = run(p)
    assert rc == 2 and "bad_json" in err
    p = tmp_jsonl(['{"item_id": "a", "rater_a": "x"}'])
    rc, _, err = run(p)
    assert rc == 2 and "bad_label" in err
    p = tmp_jsonl(["   "])
    rc, _, err = run(p)
    assert rc == 2 and "empty" in err
    p = tmp_jsonl(['{"item_id": "a", "rater_a": "x", "rater_b": "y"}',
                   '{"item_id": "a", "rater_a": "x", "rater_b": "z"}'])
    rc, _, err = run(p)
    assert rc == 2 and "bad_item_id" in err


@check("structural: MAX_RECORDS boundary 400 ok / 401 bad_max_records")
def _structural_rows():
    rows = [json.dumps({"item_id": f"r{i}", "rater_a": "x", "rater_b": "x"})
            for i in range(400)]
    p = tmp_jsonl(rows)
    assert run(p, "--format", "json")[0] in (0, 1)
    rows.append(json.dumps({"item_id": "r400", "rater_a": "x", "rater_b": "x"}))
    p = tmp_jsonl(rows)
    rc, _, err = run(p)
    assert rc == 2 and "bad_max_records" in err


@check("structural: blank title bad_title / bad min-kappa bad_min_kappa")
def _structural_flags():
    rc, _, err = run(str(FIXTURE), "--title", "  ")
    assert rc == 2 and "bad_title" in err
    rc, _, err = run(str(FIXTURE), "--min-kappa", "abc")
    assert rc == 2 and "bad_min_kappa" in err


# ---------------------------------------------------------------- HTML pins


@check("html a11y: 3 captions, 11 scope=col, 3 scope=row")
def _a11y():
    _, out, _ = run(str(FIXTURE))
    assert out.count("<caption>") == 3
    assert out.count('scope="col"') == 11
    assert out.count('scope="row"') == 3
    assert out.count("<h2>") == 3


@check("html zero-CDN: no script/link/@import/url(/src=http; no /home leak")
def _zero_cdn():
    _, out, _ = run(str(FIXTURE))
    for bad in ("<script", "<link", "@import", "url(", 'src="http', "/home/"):
        assert bad not in out, bad


@check("html shows verdict banner, kappa 0.5044, share 0.1667, band moderate")
def _html_content():
    _, out, _ = run(str(FIXTURE))
    assert "KAPPA FAIL" in out and "moderate" in out
    assert ">0.5044<" in out and ">0.7083<" in out and ">0.4115<" in out
    assert ">0.1667<" in out  # 8/48 share of the largest disagreement cell


@check("html_sha256 equals sha256 of --out file; --out == stdout page")
def _sha_out():
    with tempfile.TemporaryDirectory() as td:
        out_path = os.path.join(td, "card.html")
        rc, out, _ = run(str(FIXTURE), "--out", out_path)
        assert rc == 3
        disk = open(out_path, encoding="utf-8").read()
        assert disk == out
        d = env_of()
        assert d["html_sha256"] == hashlib.sha256(disk.encode("utf-8")).hexdigest()


@check("no timestamps + order invariance: reversed lines -> same html_sha256")
def _invariance():
    d1 = env_of()
    lines = FIXTURE.read_text(encoding="utf-8").splitlines()
    p = tmp_jsonl(list(reversed(lines)))
    rc, out, _ = run(p, "--format", "json")
    d2 = json.loads(out)
    assert d1["html_sha256"] == d2["html_sha256"]
    assert d1["disagreements"] == d2["disagreements"]


@check("--report stderr line exact format")
def _report_line():
    _, _, err = run(str(FIXTURE), "--report")
    assert err.strip() == (
        "eam: rc=3 verdict=KAPPA FAIL items=48 kappa=0.5044 disagree=14"
    )


@check("BOM tolerance: utf-8-sig copy -> identical sha")
def _bom():
    p = tmp_jsonl([])
    with open(p, "w", encoding="utf-8-sig") as fh:
        fh.write(FIXTURE.read_text(encoding="utf-8"))
    rc, out, _ = run(p, "--format", "json")
    assert rc == 3
    assert json.loads(out)["html_sha256"] == env_of()["html_sha256"]


@check("--format json/both: stdout parses as JSON / contains both surfaces")
def _formats():
    rc, out, _ = run(str(FIXTURE), "--format", "json")
    assert rc == 3 and json.loads(out)["schema"] == tool.SCHEMA
    rc, out, _ = run(str(FIXTURE), "--format", "both")
    assert "<!doctype html>" in out and '"schema"' in out


@check("envelope deterministic: two runs byte-identical json (sort_keys)")
def _env_determinism():
    _, a, _ = run(str(FIXTURE), "--format", "json")
    _, b, _ = run(str(FIXTURE), "--format", "json")
    assert a == b


def run_checks() -> int:
    fails = 0
    for name, fn in CHECKS:
        try:
            fn()
            print(f"  ok  {name}")
        except AssertionError as exc:
            fails += 1
            print(f"  FAIL {name}: {exc}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"  ERR  {name}: {type(exc).__name__}: {exc}")
    total = len(CHECKS)
    print(f"{total - fails}/{total} passed")
    return 1 if fails else 0


import pytest  # noqa: E402


@pytest.mark.parametrize("name,fn", CHECKS, ids=[n for n, _ in CHECKS])
def test_pin(name, fn):
    fn()


if __name__ == "__main__":
    sys.exit(run_checks())
