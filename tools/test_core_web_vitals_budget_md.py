#!/usr/bin/env python3
"""Pins for tools/core_web_vitals_budget_md.py (schema l3-portfolio/cwv-budget-audit/v1).

16 law pins + 10 parametrized fail-closed kinds = 26 items.
"""

import importlib.util
import json
import pathlib

import pytest

_HERE = pathlib.Path(__file__).parent
_spec = importlib.util.spec_from_file_location(
    "core_web_vitals_budget_md", _HERE / "core_web_vitals_budget_md.py"
)
cwv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cwv)

EX_PATH = _HERE / "core_web_vitals_budget_example.json"


def example_spec():
    return json.loads(EX_PATH.read_text(encoding="utf-8"))


def audit(spec, title=None):
    return cwv.audit(spec, title)


def base(lcp=2400, cls=0.04, inp=180, budgets=None, origin=None, title="T"):
    s = {
        "schema": cwv.SCHEMA,
        "title": title,
        "metrics": {"lcp": lcp, "cls": cls, "inp": inp},
    }
    if origin is not None:
        s["origin"] = origin
    if budgets is not None:
        s["budgets"] = budgets
    return s


# --- laws -------------------------------------------------------------------


def test_band_boundaries_lcp():
    assert cwv.band_for("lcp", 2500) == "GOOD"
    assert cwv.band_for("lcp", 2500.1) == "NEEDS-WORK"
    assert cwv.band_for("lcp", 4000) == "NEEDS-WORK"
    assert cwv.band_for("lcp", 4000.1) == "POOR"


def test_band_boundaries_cls():
    assert cwv.band_for("cls", 0.1) == "GOOD"
    assert cwv.band_for("cls", 0.11) == "NEEDS-WORK"
    assert cwv.band_for("cls", 0.25) == "NEEDS-WORK"
    assert cwv.band_for("cls", 0.251) == "POOR"


def test_band_boundaries_inp():
    assert cwv.band_for("inp", 200) == "GOOD"
    assert cwv.band_for("inp", 200.1) == "NEEDS-WORK"
    assert cwv.band_for("inp", 500) == "NEEDS-WORK"
    assert cwv.band_for("inp", 500.1) == "POOR"


def test_metric_order_law():
    md, payload = audit(base())
    assert md.index("| LCP |") < md.index("| CLS |") < md.index("| INP |")
    assert list(payload["metrics"]) == ["lcp", "cls", "inp"]


def test_overall_on_budget_law():
    md, payload = audit(example_spec())
    assert payload["overall"] == {"verdict": "ON-BUDGET", "good": 3, "poor": 0, "over": 0}
    assert "**Overall: ON-BUDGET** — 3/3 good, 0 over budget." in md


def test_overall_at_risk_law():
    md, payload = audit(base(lcp=3000))
    assert payload["overall"]["verdict"] == "AT-RISK"
    assert "**Overall: AT-RISK** — 2/3 good, 0 over budget." in md


def test_overall_blocked_law():
    md, payload = audit(base(inp=600))
    assert payload["overall"]["verdict"] == "BLOCKED"
    assert payload["overall"]["poor"] == 1


def test_budget_over_law():
    md, payload = audit(base(budgets={"lcp": 2000}))
    m = payload["metrics"]["lcp"]
    assert m["status"] == "OVER"
    assert m["over_pct"] == pytest.approx(20.0)
    assert "| LCP | 2400 ms | GOOD | 2000 ms | OVER |" in md
    assert payload["overall"]["verdict"] == "AT-RISK"
    assert "**Overall: AT-RISK** — 3/3 good, 1 over budget." in md


def test_budget_boundary_within_law():
    md, payload = audit(base(budgets={"lcp": 2400}))
    assert payload["metrics"]["lcp"]["status"] == "WITHIN"
    assert payload["metrics"]["lcp"]["over_pct"] is None
    assert "| LCP | 2400 ms | GOOD | 2400 ms | WITHIN |" in md


def test_no_budget_dashes_law():
    md, payload = audit(base())
    assert "| LCP | 2400 ms | GOOD | — | — |" in md
    assert payload["metrics"]["lcp"]["budget"] is None
    assert payload["overall"]["verdict"] == "ON-BUDGET"


def test_md_table_format_law():
    md, _ = audit(example_spec())
    lines = md.splitlines()
    assert lines[0] == "# jonathonhendersonphd.com — Core Web Vitals budget audit"
    assert lines[2] == "Origin: jonathonhendersonphd.com"
    assert lines[4] == "| Metric | Value | Band | Budget | Status |"
    assert lines[5] == "|---|---|---|---|---|"
    assert lines[6] == "| LCP | 2400 ms | GOOD | 2500 ms | WITHIN |"
    assert lines[7] == "| CLS | 0.04 | GOOD | 0.1 | WITHIN |"
    assert lines[8] == "| INP | 180 ms | GOOD | 200 ms | WITHIN |"
    assert lines[10] == "**Overall: ON-BUDGET** — 3/3 good, 0 over budget."


def test_origin_line_law():
    md, _ = audit(base())
    assert "Origin:" not in md
    md, _ = audit(base(origin=""))
    assert "Origin:" not in md
    md, _ = audit(base(origin="x.ts.net"))
    assert "Origin: x.ts.net" in md


def test_title_and_override_law(capsys):
    md, payload = audit(base(title="Orig"), "OVR")
    assert md.startswith("# OVR\n")
    assert payload["title"] == "OVR"
    rc = cwv.main([str(EX_PATH), "--title", "OVR2"])
    out = capsys.readouterr().out
    assert rc == 0 and out.startswith("# OVR2\n")


def test_json_payload_law():
    md, payload = audit(example_spec())
    assert payload["schema"] == cwv.SCHEMA
    assert payload["metrics"]["cls"] == {
        "value": 0.04,
        "band": "GOOD",
        "budget": 0.1,
        "status": "WITHIN",
        "over_pct": None,
    }
    assert payload["bytes"] == len(md.encode("utf-8"))


def test_determinism_and_rc0_law(capsys):
    spec = example_spec()
    a, _ = audit(spec)
    b, _ = audit(spec)
    assert a == b
    rc = cwv.main([str(EX_PATH)])
    out = capsys.readouterr().out
    assert rc == 0 and out.startswith("#")


# --- fail-closed kinds -------------------------------------------------------

KIND_CASES = [
    ({"schema": "wrong", "title": "T", "metrics": {}}, "bad-schema"),
    ({"schema": cwv.SCHEMA, "title": "", "metrics": {}}, "bad-title"),
    ({"schema": cwv.SCHEMA, "title": "T", "metrics": 5}, "bad-metrics"),
    ({"schema": cwv.SCHEMA, "title": "T", "metrics": {"cls": 1, "inp": 2}}, "missing-lcp"),
    ({"schema": cwv.SCHEMA, "title": "T", "metrics": {"lcp": 1, "inp": 2}}, "missing-cls"),
    ({"schema": cwv.SCHEMA, "title": "T", "metrics": {"lcp": 1, "cls": 2}}, "missing-inp"),
    ({"schema": cwv.SCHEMA, "title": "T", "metrics": {"lcp": -1, "cls": 0, "inp": 0}}, "bad-value"),
    ({"schema": cwv.SCHEMA, "title": "T", "metrics": {"lcp": True, "cls": 0, "inp": 0}}, "bad-value"),
    (
        {
            "schema": cwv.SCHEMA,
            "title": "T",
            "metrics": {"lcp": 1, "cls": 0, "inp": 0},
            "budgets": {"lcp": 0},
        },
        "bad-budget",
    ),
    (
        {
            "schema": cwv.SCHEMA,
            "title": "T",
            "metrics": {"lcp": 1, "cls": 0, "inp": 0},
            "budgets": {"lcp": "x"},
        },
        "bad-budget",
    ),
]


@pytest.mark.parametrize(("spec_obj", "kind"), KIND_CASES)
def test_fail_closed_kinds(spec_obj, kind):
    with pytest.raises(cwv.Fail) as ei:
        audit(spec_obj)
    assert ei.value.kind == kind


def test_bad_spec_json_and_usage(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{oops", encoding="utf-8")
    assert cwv.main([str(bad)]) == 2
    assert "bad-spec-json" in capsys.readouterr().err
    assert cwv.main([]) == 2
    assert "usage" in capsys.readouterr().err