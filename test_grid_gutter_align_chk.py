#!/usr/bin/env python3
"""Wave 545 (mm2) — unit tests for grid_gutter_align_chk.

Targeted run: /usr/bin/python3 -m pytest --noconftest -q
test_grid_gutter_align_chk.py
"""
import copy
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pytest  # noqa: E402

from grid_gutter_align_chk import (  # noqa: E402
    InputError,
    check_grid,
    format_findings,
)

HEALTHY = [
    {"name": "mobile", "viewport": 360, "columns": 4,
     "gutter": "16px", "margin": "16px"},
    {"name": "tablet", "viewport": 768, "columns": 6,
     "gutter": 24, "margin": 24},
    {"name": "desktop", "viewport": 1440, "columns": 8,
     "gutter": "2rem", "margin": "3rem"},
]
HEALTHY_TOKENS = {"space-1": 8, "space-2": 16, "space-3": 24, "space-4": "3rem"}


def _codes(report):
    return {f["code"] for f in report["findings"]}


def _laws(report):
    return {f["law"] for f in report["findings"]}


def _one(**over):
    spec = {"viewport": 1000, "columns": 4, "gutter": 16}
    spec.update(over)
    return [spec]


# ---------------------------------------------------------------- length math

class TestLengthResolution:
    def test_bare_number_is_px(self):
        r = check_grid(_one(gutter=20))
        assert r["matrix"][0]["gutter_px"] == 20.0

    def test_px_string(self):
        r = check_grid(_one(gutter="32px"))
        assert r["matrix"][0]["gutter_px"] == 32.0

    def test_rem_string_default_root(self):
        r = check_grid(_one(gutter="2rem"))
        assert r["matrix"][0]["gutter_px"] == 32.0

    def test_rem_custom_root_px(self):
        r = check_grid(_one(gutter="2rem"), root_px=10)
        assert r["matrix"][0]["gutter_px"] == 20.0

    def test_uppercase_and_whitespace(self):
        r = check_grid(_one(gutter=" 16PX ", margin=" 1rem "))
        m = r["matrix"][0]
        assert m["gutter_px"] == 16.0 and m["margin_px"] == 16.0

    def test_fractional_px_string(self):
        r = check_grid(_one(gutter="15.5px"), base_unit=15.5)
        assert r["matrix"][0]["gutter_px"] == 15.5

    def test_unsupported_units_raise(self):
        for bad in ("2em", "50%", "4vw", "2vh", "12pt", "1vmin", "10vmax"):
            with pytest.raises(InputError):
                check_grid(_one(gutter=bad))

    def test_calc_and_functions_raise(self):
        for bad in ("calc(100% - 2rem)", "min(16px, 2rem)", "16", "wide",
                    "px", "16p", "rem"):
            with pytest.raises(InputError):
                check_grid(_one(gutter=bad))

    def test_non_finite_lengths_raise(self):
        for bad in (float("nan"), float("inf"), "-inf", "nan", "inf"):
            with pytest.raises(InputError):
                check_grid(_one(gutter=bad))

    def test_bool_length_raises(self):
        with pytest.raises(InputError):
            check_grid(_one(gutter=True))
        with pytest.raises(InputError):
            check_grid(_one(margin=False))

    def test_wrong_type_length_raises(self):
        for bad in ([16], {"px": 16}, None):
            with pytest.raises(InputError):
                check_grid(_one(gutter=bad))


# ------------------------------------------------------------------ structure

class TestSpecStructure:
    def test_empty_specs_raise(self):
        with pytest.raises(InputError):
            check_grid([])

    def test_specs_wrong_container_raise(self):
        for bad in ("specs", 42, None, [16], [{"viewport": 1}]):
            with pytest.raises(InputError):
                check_grid(bad)

    def test_dict_form_specs(self):
        r = check_grid({"mobile": {"viewport": 360, "columns": 4,
                                   "gutter": 16}})
        assert r["matrix"][0]["name"] == "mobile"

    def test_missing_fields_raise(self):
        for missing in ("viewport", "columns", "gutter"):
            spec = {"viewport": 360, "columns": 4, "gutter": 16}
            del spec[missing]
            with pytest.raises(InputError):
                check_grid([spec])

    def test_duplicate_names_raise(self):
        with pytest.raises(InputError):
            check_grid([
                {"name": "a", "viewport": 360, "columns": 4, "gutter": 16},
                {"name": "a", "viewport": 768, "columns": 8, "gutter": 16},
            ])

    def test_bad_name_raises(self):
        with pytest.raises(InputError):
            check_grid([{**HEALTHY[0], "name": 7}])
        with pytest.raises(InputError):
            check_grid([{**HEALTHY[0], "name": ""}])

    def test_viewport_validation(self):
        for bad in (True, "360", None, 0, -400, float("nan"), float("inf")):
            with pytest.raises(InputError):
                check_grid(_one(viewport=bad))

    def test_columns_validation(self):
        for bad in (True, 0, -3, 4.0, "4", None):
            with pytest.raises(InputError):
                check_grid(_one(columns=bad))

    def test_gutter_must_be_positive(self):
        for bad in (0, -8, "0px"):
            with pytest.raises(InputError):
                check_grid(_one(gutter=bad))

    def test_margin_negative_raises(self):
        with pytest.raises(InputError):
            check_grid(_one(margin=-8))

    def test_margin_zero_allowed(self):
        r = check_grid(_one(margin=0))
        assert r["matrix"][0]["margin_px"] == 0.0

    def test_container_validation(self):
        for bad in (0, -100, "wide"):
            with pytest.raises(InputError):
                check_grid(_one(container=bad))

    def test_column_width_validation(self):
        for bad in (0, -16, "12em"):
            with pytest.raises(InputError):
                check_grid(_one(column_width=bad))

    def test_unknown_spec_key_raises(self):
        with pytest.raises(InputError, match="unknown key"):
            check_grid([{"viewport": 1000, "columns": 4, "gutter": 16,
                         "gutters": 16}])
        with pytest.raises(InputError, match="unknown key"):
            check_grid({"bp1": {"viewport": 1000, "columns": 4,
                               "gutter": 16, "base_unit": 4}})


class TestKnobValidation:
    def test_knob_types(self):
        for kw in ("base_unit", "root_px", "tolerance", "min_column_px",
                   "max_gutter_ratio"):
            with pytest.raises(InputError):
                check_grid(_one(), **{kw: "8"})
            with pytest.raises(InputError):
                check_grid(_one(), **{kw: True})

    def test_negative_knobs(self):
        for kw in ("tolerance", "min_column_px", "max_gutter_ratio",
                   "base_unit", "root_px"):
            with pytest.raises(InputError):
                check_grid(_one(), **{kw: -1})

    def test_zero_base_or_root(self):
        with pytest.raises(InputError):
            check_grid(_one(), base_unit=0)
        with pytest.raises(InputError):
            check_grid(_one(), root_px=0)


# --------------------------------------------------------------------- clean

class TestCleanGrid:
    def test_healthy_zero_findings(self):
        r = check_grid(HEALTHY, tokens=HEALTHY_TOKENS)
        assert r["ok"] is True
        assert r["counts"] == {"errors": 0, "warnings": 0}
        assert r["findings"] == []

    def test_matrix_math_exact(self):
        r = check_grid(HEALTHY)
        mobile, tablet, desktop = r["matrix"]
        assert mobile["container_px"] == 360.0
        assert mobile["column_px"] == 70.0     # (360-32-48)/4
        assert mobile["content_px"] == 360.0
        assert tablet["column_px"] == 100.0    # (768-48-120)/6
        assert desktop["column_px"] == 140.0   # (1440-96-224)/8
        assert desktop["gutter_px"] == 32.0
        assert desktop["margin_px"] == 48.0

    def test_gutter_ratio_recorded(self):
        r = check_grid(HEALTHY)
        assert r["matrix"][0]["gutter_ratio"] == round(16.0 / 70.0, 3)

    def test_on_base_flag(self):
        r = check_grid(HEALTHY)
        assert all(m["on_base"] for m in r["matrix"])

    def test_custom_container(self):
        r = check_grid(_one(viewport=1600, container=1200, columns=4,
                            gutter=24, margin=48))
        m = r["matrix"][0]
        assert m["container_px"] == 1200.0
        assert m["column_px"] == 258.0  # (1200-96-72)/4
        assert r["counts"]["warnings"] == 0

    def test_base_unit_custom(self):
        r = check_grid(_one(gutter=12), base_unit=4)
        assert _codes(r) == set()
        r8 = check_grid(_one(gutter=12), base_unit=8)
        assert _codes(r8) == {"GGA001"}

    def test_tolerance_slack(self):
        ok = check_grid(_one(gutter=8.005), tolerance=0.01)
        assert _codes(ok) == set()
        bad = check_grid(_one(gutter=8.02), tolerance=0.01)
        assert "GGA001" in _codes(bad)

    def test_min_column_knob(self):
        spec = _one(viewport=300, columns=6, gutter=8)  # col ~ (300-40)/6
        strict = check_grid(spec, min_column_px=44)
        assert "GGA005" in _codes(strict)
        off = check_grid(spec, min_column_px=40)
        assert "GGA005" not in _codes(off)

    def test_gutter_ratio_knob(self):
        spec = _one(viewport=800, columns=4, gutter=40)  # col 170, ratio .235
        off = check_grid(spec, max_gutter_ratio=0.35)
        assert "GGA006" not in _codes(off)
        strict = check_grid(spec, max_gutter_ratio=0.2)
        assert "GGA006" in _codes(strict)

    def test_declared_column_integer_skips_fractional(self):
        r = check_grid(_one(viewport=1000, columns=3, gutter=10,
                            column_width=326))
        assert "GGA007" in _codes(r)      # 326 != 326.67
        assert "GGA002" not in _codes(r)  # fractional law skipped


# ---------------------------------------------------------------------- laws

class TestOffBase:
    def test_gutter_off_base(self):
        r = check_grid(_one(gutter=15))
        assert _codes(r) >= {"GGA001"}
        f = next(f for f in r["findings"] if f["code"] == "GGA001")
        assert f["severity"] == "warning"
        assert "15.0px" in f["detail"]

    def test_margin_off_base(self):
        r = check_grid(_one(margin=12))
        assert any(f["code"] == "GGA001" and "margin" in f["detail"]
                   for f in r["findings"])

    def test_declared_column_off_base(self):
        r = check_grid(_one(viewport=1000, columns=4, gutter=16,
                            margin=32, column_width=221))
        assert any(f["code"] == "GGA001" and "column_width" in f["detail"]
                   for f in r["findings"])

    def test_token_off_base(self):
        r = check_grid(HEALTHY, tokens={"x": 12})
        f = next(f for f in r["findings"] if f["code"] == "GGA001")
        assert f["spec"] == "token:x" and f["viewport"] is None


class TestFractionalColumn:
    def test_fractional_flagged(self):
        r = check_grid(_one(viewport=1000, columns=3, gutter=10))
        assert "GGA002" in _codes(r)
        assert _laws(r) >= {"fractional_column"}

    def test_whole_not_flagged(self):
        r = check_grid(_one(viewport=1000, columns=4, gutter=20))  # col 220
        assert "GGA002" not in _codes(r)

    def test_rem_can_be_integral(self):
        r = check_grid(_one(viewport=1000, columns=4, gutter="1.25rem"))
        assert r["matrix"][0]["gutter_px"] == 20.0
        assert "GGA002" not in _codes(r)


class TestNonPositiveColumn:
    def test_error_and_not_ok(self):
        r = check_grid(_one(viewport=320, columns=4, gutter=90, margin=40))
        f = next(f for f in r["findings"] if f["code"] == "GGA003")
        assert f["severity"] == "error"
        assert r["ok"] is False

    def test_exactly_zero_column(self):
        r = check_grid(_one(viewport=200, columns=2, gutter=200, margin=0))
        assert "GGA003" in _codes(r)

    def test_negative_narrow_check_skipped(self):
        r = check_grid(_one(viewport=320, columns=4, gutter=90, margin=40))
        assert "GGA005" not in _codes(r)  # narrow law needs positive width


class TestContentOverflow:
    def test_declared_columns_exceed_container(self):
        r = check_grid(_one(viewport=1000, container=720, columns=4,
                             gutter=16, margin=32, column_width=260))
        f = next(f for f in r["findings"] if f["code"] == "GGA004")
        assert f["severity"] == "error"
        assert r["ok"] is False

    def test_within_slack_not_flagged(self):
        r = check_grid(_one(viewport=1000, container=720, columns=4,
                             gutter=16, margin=32, column_width=146))
        # 4*146 + 48 + 64 = 696 < 720: no overflow (GGA007 will fire)
        assert "GGA004" not in _codes(r)


class TestGutterRatioAndNarrow:
    def test_mostly_gap(self):
        r = check_grid(_one(viewport=400, columns=6, gutter=24))
        assert "GGA006" in _codes(r)

    def test_zero_width_skips_ratio(self):
        r = check_grid(_one(viewport=200, columns=2, gutter=200, margin=0))
        assert r["matrix"][0]["gutter_ratio"] is None


class TestColumnWidthMismatch:
    def test_mismatch_is_error(self):
        r = check_grid(_one(viewport=1000, columns=4, gutter=16,
                             column_width=200))
        f = next(f for f in r["findings"] if f["code"] == "GGA007")
        assert f["severity"] == "error" and r["ok"] is False

    def test_match_within_tolerance_ok(self):
        r = check_grid(_one(viewport=1040, columns=4, gutter=16,
                             margin=40, column_width=228),
                       base_unit=4)
        assert r["ok"] is True and r["counts"]["warnings"] == 0

    def test_declared_replaces_derived_in_matrix(self):
        r = check_grid(_one(viewport=1000, columns=4, gutter=16,
                             column_width=210))
        assert r["matrix"][0]["column_px"] == 210.0


class TestDuplicateTokens:
    def test_duplicate_by_px(self):
        r = check_grid(HEALTHY, tokens={"a": 16, "b": "1rem", "c": 24})
        f = next(f for f in r["findings"] if f["code"] == "GGA008")
        assert f["severity"] == "error"
        assert "['a', 'b']" in f["detail"] or '["a", "b"]' in f["detail"]
        assert r["ok"] is False

    def test_no_false_positive(self):
        r = check_grid(HEALTHY, tokens={"a": 8, "b": 16, "c": 24})
        assert "GGA008" not in _codes(r)

    def test_tokens_none_gives_empty_rows(self):
        r = check_grid(HEALTHY)
        assert r["tokens"] == []

    def test_tokens_empty_dict(self):
        r = check_grid(HEALTHY, tokens={})
        assert r["counts"] == {"errors": 0, "warnings": 0}

    def test_tokens_bad_container(self):
        for bad in ([("a", 8)], "tokens", 5):
            with pytest.raises(InputError):
                check_grid(HEALTHY, tokens=bad)

    def test_token_value_validation(self):
        for bad in (0, -8, "2em", True, None, [8]):
            with pytest.raises(InputError):
                check_grid(HEALTHY, tokens={"a": bad})

    def test_token_name_validation(self):
        with pytest.raises(InputError):
            check_grid(HEALTHY, tokens={5: 8})
        with pytest.raises(InputError):
            check_grid(HEALTHY, tokens={"": 8})


class TestCrossBreakpoint:
    def test_columns_decrease_is_error(self):
        r = check_grid([
            {"viewport": 360, "columns": 3, "gutter": 16},
            {"viewport": 768, "columns": 2, "gutter": 16},
        ])
        f = next(f for f in r["findings"] if f["code"] == "GGA009")
        assert f["severity"] == "error" and r["ok"] is False

    def test_input_order_irrelevant(self):
        a = check_grid([
            {"viewport": 360, "columns": 3, "gutter": 16},
            {"viewport": 768, "columns": 2, "gutter": 16},
        ])
        b = check_grid([
            {"viewport": 768, "columns": 2, "gutter": 16},
            {"viewport": 360, "columns": 3, "gutter": 16},
        ])
        assert a["findings"] == b["findings"]

    def test_gutter_shrink_is_warning(self):
        r = check_grid([
            {"viewport": 360, "columns": 4, "gutter": 32},
            {"viewport": 768, "columns": 4, "gutter": 16},
        ])
        f = next(f for f in r["findings"] if f["code"] == "GGA010")
        assert f["severity"] == "warning"
        assert r["ok"] is True

    def test_equal_viewports_not_compared(self):
        r = check_grid([
            {"name": "a", "viewport": 768, "columns": 8, "gutter": 24},
            {"name": "b", "viewport": 768, "columns": 4, "gutter": 16},
        ])
        assert "GGA009" not in _codes(r)
        assert "GGA010" not in _codes(r)

    def test_healthy_monotonic(self):
        r = check_grid(HEALTHY)
        assert _codes(r) & {"GGA009", "GGA010"} == set()


# ------------------------------------------------------------- report shape

class TestReportShape:
    def test_schema_and_keys(self):
        r = check_grid(HEALTHY)
        assert r["schema"] == "l3-portfolio/grid-gutter-align/v1"
        assert set(r) == {"schema", "base_unit", "ok", "counts",
                          "findings", "matrix", "tokens"}

    def test_finding_fields(self):
        r = check_grid(_one(gutter=15))
        for f in r["findings"]:
            assert set(f) == {"code", "law", "severity", "spec",
                              "viewport", "detail"}
            assert re.fullmatch(r"GGA0(0[1-9]|10)", f["code"])
            assert f["severity"] in ("error", "warning")

    def test_sorted_findings(self):
        r = check_grid([
            {"viewport": 768, "columns": 4, "gutter": 15},
            {"viewport": 360, "columns": 4, "gutter": 17},
        ], tokens={"t": 9})
        keys = [(f["viewport"] if f["viewport"] is not None else -1,
                 f["code"]) for f in r["findings"]]
        assert keys == sorted(keys)

    def test_determinism(self):
        assert check_grid(HEALTHY, tokens=HEALTHY_TOKENS) == \
               check_grid(HEALTHY, tokens=HEALTHY_TOKENS)

    def test_json_serializable(self):
        blob = json.dumps(check_grid(HEALTHY, tokens=HEALTHY_TOKENS),
                          sort_keys=True)
        assert "GGA" not in blob  # clean grid has no findings

    def test_input_never_mutated(self):
        specs = copy.deepcopy(HEALTHY)
        tokens = dict(HEALTHY_TOKENS)
        check_grid(specs, tokens=tokens)
        assert specs == HEALTHY
        for s in specs:
            assert set(s) <= {"name", "viewport", "columns", "gutter",
                              "margin"}
        assert tokens == HEALTHY_TOKENS

    def test_dict_form_not_mutated(self):
        src = {"mobile": {"viewport": 360, "columns": 4, "gutter": 16}}
        before = copy.deepcopy(src)
        check_grid(src)
        assert src == before


class TestFormatter:
    def test_header_line(self):
        r = check_grid(HEALTHY, base_unit=8)
        first = format_findings(r).splitlines()[0]
        assert first.startswith("grid-gutter-align base=8.0px ok=True")
        assert "errors=0" in first and "warnings=0" in first

    def test_finding_lines(self):
        r = check_grid(_one(gutter=15))
        text = format_findings(r)
        assert "[GGA001 warning] spec1 @1000.0px:" in text

    def test_clean_text(self):
        r = check_grid(HEALTHY, tokens=HEALTHY_TOKENS)
        assert "no findings" in format_findings(r)

    def test_token_line_has_dash_viewport(self):
        r = check_grid(HEALTHY, tokens={"x": 12})
        assert "@-:" in format_findings(r)


# ------------------------------------------------------------- realism / laws

class TestRealisticSystems:
    def test_uswds_like_grid_clean(self):
        # USWDS layout-grid flavor: 12-col desktop, 4-col mobile, 8pt tokens
        specs = [
            {"name": "mobile", "viewport": 320, "columns": 4, "gutter": 16,
             "margin": 16},
            {"name": "tablet", "viewport": 640, "columns": 6, "gutter": 32,
             "margin": 32},
            {"name": "desktop", "viewport": 1024, "columns": 12, "gutter": 32,
             "margin": 40, "container": 1024},
        ]
        r = check_grid(specs, min_column_px=40, max_gutter_ratio=0.5)
        assert _codes(r) & {"GGA003", "GGA004", "GGA007", "GGA008", "GGA009"} \
            == set()

    def test_drifted_pair_detected(self):
        # two teams: 16px gutter vs 15px gutter — off_base + drift visible
        r = check_grid([
            {"name": "team-a", "viewport": 1200, "columns": 12, "gutter": 16},
            {"name": "team-b", "viewport": 1200, "columns": 12, "gutter": 15},
        ])
        assert any(f["code"] == "GGA001" and "team-b" in f["spec"]
                   for f in r["findings"])

    def test_float_viewport_ok(self):
        r = check_grid(_one(viewport=999.5, columns=4, gutter=16,
                             container=992, margin=24))
        assert r["matrix"][0]["column_px"] == 224.0

    def test_nan_columns_via_token_side(self):
        with pytest.raises(InputError):
            check_grid(HEALTHY, tokens={"bad": float("nan")})

    def test_severity_table(self):
        import grid_gutter_align_chk as g
        assert len(g._LAWS) == 10
        errors = {code for code, sev in g._LAWS.values() if sev == "error"}
        assert errors == {"GGA003", "GGA004", "GGA007", "GGA008", "GGA009"}
        warnings = {code for code, sev in g._LAWS.values()
                    if sev == "warning"}
        assert warnings == {"GGA001", "GGA002", "GGA005", "GGA006", "GGA010"}
