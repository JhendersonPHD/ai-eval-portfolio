"""Targeted unit tests for error_taxonomy_matrix.py (wave 223).

Laws pinned: CENSUS/ORDER (first-appearance rows), CELL (independent
recount + shares), CANON-OUTCOME (3 columns always rendered), RECOVERY
(rate law + worst-category tie -> first), TOTAL ROW (sums, bold, last),
JSON error codes, ZERO-CDN, PRINT/DARK-THEME, HTML structure,
DETERMINISM (subprocess byte-compare + sha), envelope + CLI rc.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import error_taxonomy_matrix as etm  # noqa: E402

CLI = HERE / "error_taxonomy_matrix.py"
EXAMPLE = HERE / "error_taxonomy_example.json"
OUTCOMES = ("recovered", "escalated", "failed")


def load_example():
    return EXAMPLE.read_text(encoding="utf-8")


def _log(*recs):
    return json.dumps({"schema": "x", "errors": list(recs)})


def _rec(cat, outcome, tool="t"):
    return {"tool": tool, "category": cat, "outcome": outcome}


def _code(text):
    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err):
            etm.parse(text)
        return None
    except SystemExit as exc:
        assert exc.code == 3
        return err.getvalue().strip().removeprefix("etm: ")


# ------------------------------------------------------------ census laws


def test_census_order_laws():
    env, _ = etm.run(load_example())
    assert env["census"] == {"records": 21, "categories": 5, "tools": 9}
    assert [c["category"] for c in env["matrix"]] == [
        "stale_selector", "timeout", "permission_denied",
        "malformed_args", "rate_limited",
    ]


def test_cell_counts_laws():
    records = etm.parse(load_example())
    env, md = etm.run(load_example())
    # independent recount
    exp = {"stale_selector": {"recovered": 5, "escalated": 1, "failed": 0},
           "timeout": {"recovered": 2, "escalated": 2, "failed": 1},
           "permission_denied": {"recovered": 0, "escalated": 2, "failed": 2},
           "malformed_args": {"recovered": 4, "escalated": 0, "failed": 0},
           "rate_limited": {"recovered": 1, "escalated": 1, "failed": 0}}
    for cat in env["matrix"]:
        assert cat["counts"] == exp[cat["category"]]
        assert cat["total"] == sum(exp[cat["category"]].values())
        for o in OUTCOMES:
            c = cat["counts"][o]
            share = round(c / cat["total"] * 100, 1)
            assert f"{c} ({share}%)" in md
    # cross-check against raw records
    for cat_name, row in exp.items():
        raw = {o: sum(1 for r in records if r["category"] == cat_name
                      and r["outcome"] == o) for o in OUTCOMES}
        assert raw == row


# ------------------------------------------------------------ outcome laws


def test_canon_outcome_law():
    # single category, only recovered -> all three columns still rendered
    env, md = etm.run(_log(_rec("solo", "recovered")))
    assert [c["category"] for c in env["matrix"]] == ["solo"]
    assert env["matrix"][0]["counts"] == {
        "recovered": 1, "escalated": 0, "failed": 0}
    for o in OUTCOMES:
        assert f"<th>{o}</th>" in md
    assert "0 (0.0%)" in md


def test_recovery_rate_laws():
    env, _ = etm.run(load_example())
    rates = {c["category"]: c["recovery_rate_pct"] for c in env["matrix"]}
    assert rates == {"stale_selector": 83.3, "timeout": 40.0,
                     "permission_denied": 0.0, "malformed_args": 100.0,
                     "rate_limited": 50.0}
    s = env["summary"]
    assert s["overall_recovery_pct"] == round(12 / 21 * 100, 1) == 57.1
    assert s["worst_category"] == "permission_denied"
    assert s["worst_recovery_pct"] == 0.0


def test_worst_tie_law():
    # two categories tied at the lowest rate -> first appearance wins
    env, _ = etm.run(_log(
        _rec("alpha", "failed"), _rec("alpha", "failed"),
        _rec("beta", "failed"), _rec("beta", "failed"),
        _rec("gamma", "recovered"),
    ))
    assert env["summary"]["worst_category"] == "alpha"
    assert env["summary"]["worst_recovery_pct"] == 0.0


# ------------------------------------------------------------ total row


def test_total_row_law():
    env, md = etm.run(load_example())
    sums = {o: sum(c["counts"][o] for c in env["matrix"]) for o in OUTCOMES}
    assert sums == {"recovered": 12, "escalated": 6, "failed": 3}
    assert '<tr class="total">' in md
    assert md.index('<tr class="total">') > md.rindex("<tr><td")


# ------------------------------------------------------------ json codes


def test_json_error_codes():
    assert _code("not json{") == "bad_json"
    assert _code("[]") == "bad_envelope"
    assert _code('{"errors": {}}') == "bad_envelope"
    assert _code('{"errors": [{"tool": "t", "category": "c"}]}') == \
        "bad_record_1"
    assert _code('{"errors": ["x"]}') == "bad_record_1"
    assert _code(_log(_rec("c", "recovered"), _rec("c", "weird"))) == \
        "bad_outcome_rec_2"
    assert _code('{"errors": []}') == "empty"


# ------------------------------------------------------------ theme laws


def test_zero_http_law():
    _, md = etm.run(load_example())
    assert "http" not in md


def test_print_theme_laws():
    _, md = etm.run(load_example())
    for color in ("#0d1117", "#161b22", "#e6edf3", "#58a6ff", "#f85149",
                  "#3fb950"):
        assert color in md
    assert "@media print" in md
    assert "border-collapse:collapse" in md


# ------------------------------------------------------------ html structure


def test_html_structure_laws():
    _, md = etm.run(load_example())
    assert md.startswith("<!doctype html>")
    assert "<h1>Synthetic tool-call error taxonomy</h1>" in md
    assert md.count("<th>") == 6  # category + 3 outcomes + total + recovery
    assert md.count("<tr>") == 6  # thead row + 5 category rows
    assert '<tr class="total">' in md
    # worst category flagged; 100% recovery flagged ok
    assert '<td class="worst">permission_denied</td>' in md
    assert '<td class="num ok">100.0%</td>' in md
    assert md.rstrip().endswith("</html>")


# ------------------------------------------------------------ determinism


def test_determinism_subprocess_and_sha(tmp_path):
    outs = []
    for i in (1, 2):
        p = tmp_path / f"etm{i}.html"
        rc = subprocess.run(
            [sys.executable, str(CLI), str(EXAMPLE), "--out", str(p),
             "--json", "--quiet"],
            capture_output=True, text=True,
        )
        assert rc.returncode == 0, rc.stderr
        outs.append(p.read_bytes())
        env = json.loads(rc.stdout)
        assert env["html_sha256"] == \
            hashlib.sha256(outs[-1]).hexdigest()
    assert outs[0] == outs[1]


def test_envelope_and_cli_laws(tmp_path):
    env, md = etm.run(load_example())
    assert env["schema"] == "l3-portfolio/error-taxonomy-matrix/v1"
    assert env["title"] == etm.DEFAULT_TITLE
    assert env["html_sha256"] == \
        hashlib.sha256(md.encode("utf-8")).hexdigest()
    assert json.loads(json.dumps(env, sort_keys=True)) == env
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE)],
                       capture_output=True, text=True)
    assert p.returncode == 0 and p.stdout.startswith("<!doctype html>")
    missing = subprocess.run(
        [sys.executable, str(CLI), str(tmp_path / "no.json")],
        capture_output=True, text=True)
    assert missing.returncode == 3 and missing.stderr.startswith("etm: bad_input")
    bad = tmp_path / "bad.json"
    bad.write_text('{"errors": [{"tool": "t", "category": "c", '
                   '"outcome": "nope"}]}', encoding="utf-8")
    badrun = subprocess.run([sys.executable, str(CLI), str(bad)],
                            capture_output=True, text=True)
    assert badrun.returncode == 3 and "etm: bad_outcome_rec_1" in badrun.stderr
    titled = subprocess.run(
        [sys.executable, str(CLI), str(EXAMPLE), "--title", "T", "--json",
         "--quiet"],
        capture_output=True, text=True)
    assert json.loads(titled.stdout)["title"] == "T"
