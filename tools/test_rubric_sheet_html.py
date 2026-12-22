"""Wave 104 pins — tools/rubric_sheet_html.py.

Behavioural laws only: weight/level validation, point totals, pass mark,
radio-group accessibility, print law, no-JS, zero-CDN, determinism, rc codes.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rubric_sheet_html as rs  # noqa: E402

TOOL = Path(__file__).resolve().parent / "rubric_sheet_html.py"
EXAMPLE = Path(__file__).resolve().parent / "rubric_sheet_example.json"

SMALL = {
    "title": "T",
    "threshold": 0.5,
    "criteria": [
        {"id": "a", "label": "Alpha", "weight": 2.0,
         "levels": [{"score": 0, "label": "bad"}, {"score": 2, "label": "ok"},
                    {"score": 4, "label": "good"}]},
        {"id": "b", "label": "Beta", "weight": 1.0,
         "levels": [{"score": 1, "label": "bad"}, {"score": 3, "label": "good"}]},
    ],
}


def run(payload, **kw):
    return rs.build_report(payload, None, **kw)


def crit(payload, cid):
    return next(c for c in payload["criteria"] if c["id"] == cid)


# ------------------------------------------------------------- clean render


def test_example_renders_clean():
    html, env, rc = run(json.loads(EXAMPLE.read_text()))
    assert rc == 0 and html
    assert env["n_criteria"] == 4 and env["n_levels"] == 12
    assert env["rendered"] is True and env["violations"] == []


def test_point_totals_are_weighted():
    _, env, _ = run(SMALL)
    # a: 2.0 * (0..4) = 0..8 ; b: 1.0 * (1..3) = 1..3
    assert env["min_total"] == pytest.approx(1.0)
    assert env["max_total"] == pytest.approx(11.0)
    assert crit(env, "a")["points_max"] == pytest.approx(8.0)
    assert crit(env, "b")["points_min"] == pytest.approx(1.0)


def test_pass_mark_is_threshold_of_the_span():
    _, env, _ = run(SMALL)
    # 1 + 0.5 * (11 - 1) = 6
    assert env["threshold_points"] == pytest.approx(6.0)
    assert "≥ 6.00 points" in run(SMALL)[0]


def test_default_threshold_is_0_7():
    payload = {k: v for k, v in SMALL.items() if k != "threshold"}
    _, env, _ = run(payload)
    assert env["threshold"] == pytest.approx(0.7)
    assert env["threshold_points"] == pytest.approx(1 + 0.7 * 10)


def test_weight_defaults_to_one():
    payload = {"criteria": [
        {"id": "a", "label": "A", "levels": [{"score": 0, "label": "x"},
                                             {"score": 5, "label": "y"}]}]}
    _, env, rc = run(payload)
    assert rc == 0 and crit(env, "a")["weight"] == pytest.approx(1.0)
    assert env["max_total"] == pytest.approx(5.0)


def test_levels_keep_input_order():
    _, env, _ = run(SMALL)
    assert [lv["score"] for lv in crit(env, "a")["levels"]] == [0.0, 2.0, 4.0]


def test_criteria_keep_input_order():
    _, env, _ = run(SMALL)
    assert [c["id"] for c in env["criteria"]] == ["a", "b"]


# ---------------------------------------------------------------- violations


@pytest.mark.parametrize("weight", [0, -1, True, "2", None])
def test_non_positive_or_non_numeric_weight_rejected(weight):
    payload = dict(SMALL, criteria=[
        dict(SMALL["criteria"][0], weight=weight), SMALL["criteria"][1]])
    html, env, rc = run(payload)
    assert rc == 2 and html is None and env["rendered"] is False
    assert [v["kind"] for v in env["violations"]] == ["bad_weight"]


def test_descending_scale_is_refused():
    payload = dict(SMALL, criteria=[
        dict(SMALL["criteria"][0], levels=[
            {"score": 4, "label": "good"}, {"score": 0, "label": "bad"}]),
        SMALL["criteria"][1]])
    _, env, rc = run(payload)
    assert rc == 2
    assert [v["kind"] for v in env["violations"]] == ["non_increasing_scores"]


def test_repeated_score_is_refused():
    payload = dict(SMALL, criteria=[
        dict(SMALL["criteria"][0], levels=[
            {"score": 2, "label": "x"}, {"score": 2, "label": "y"}]),
        SMALL["criteria"][1]])
    _, env, rc = run(payload)
    assert rc == 2 and [v["kind"] for v in env["violations"]] == ["duplicate_score"]


def test_degenerate_scale_is_refused():
    """One level only: every choice scores the same, so the sheet grades nothing."""
    _, env, rc = run({"criteria": [
        {"id": "a", "label": "A", "weight": 1.0,
         "levels": [{"score": 1, "label": "only"}]}]})
    assert rc == 2
    assert [v["kind"] for v in env["violations"]] == ["degenerate_scale"]


def test_duplicate_id_is_refused():
    payload = dict(SMALL, criteria=[SMALL["criteria"][0],
                                    dict(SMALL["criteria"][1], id="a")])
    _, env, rc = run(payload)
    assert rc == 2 and [v["kind"] for v in env["violations"]] == ["duplicate_id"]


@pytest.mark.parametrize("cid", ["", "has space", "-lead", "a/b", "é"])
def test_unusable_id_rejected(cid):
    payload = dict(SMALL, criteria=[
        dict(SMALL["criteria"][0], id=cid), SMALL["criteria"][1]])
    _, env, rc = run(payload)
    assert rc == 2
    assert [v["kind"] for v in env["violations"]] == ["bad_id"]


def test_bad_id_names_the_1_based_index():
    payload = {"criteria": [{"label": "no id", "weight": 1.0,
                             "levels": [{"score": 0, "label": "x"},
                                        {"score": 1, "label": "y"}]}]}
    _, env, rc = run(payload)
    assert rc == 2 and env["violations"][0]["criterion"] == "#1"


def test_empty_levels_is_a_violation():
    payload = dict(SMALL, criteria=[dict(SMALL["criteria"][0], levels=[]),
                                    SMALL["criteria"][1]])
    _, env, rc = run(payload)
    assert rc == 2 and [v["kind"] for v in env["violations"]] == ["bad_levels"]


def test_empty_criteria_list_is_a_violation():
    _, env, rc = run({"criteria": []})
    assert rc == 2 and [v["kind"] for v in env["violations"]] == ["empty_criteria"]


@pytest.mark.parametrize("thr", [1.5, -0.1, True, "0.7", None])
def test_bad_threshold_rejected(thr):
    _, env, rc = run(dict(SMALL, threshold=thr))
    assert rc == 2 and [v["kind"] for v in env["violations"]] == ["bad_threshold"]


def test_all_violations_reported_not_just_the_first():
    payload = {"criteria": [
        {"id": "a", "label": "A", "weight": 0.0,
         "levels": [{"score": 0, "label": "x"}, {"score": 1, "label": "y"}]},
        {"id": "b", "label": "B", "weight": 1.0, "levels": []},
    ]}
    _, env, rc = run(payload)
    assert rc == 2
    assert [(v["kind"], v["criterion"]) for v in env["violations"]] == [
        ("bad_levels", "b"), ("bad_weight", "a")]


# -------------------------------------------------------------- html laws


@pytest.fixture(scope="module")
def html():
    return run(json.loads(EXAMPLE.read_text()))[0]


def test_one_fieldset_per_criterion_with_legend(html):
    assert html.count("<fieldset class=\"rs-crit\">") == 4
    assert html.count("<legend class=\"rs-legend\">") == 4
    assert "Factual accuracy" in html and "up to 12.00 points" in html


def test_radio_groups_are_named_per_criterion(html):
    for cid, n in (("accuracy", 3), ("completeness", 3), ("citation", 3),
                   ("tone", 3)):
        assert html.count(f'name="rs-{cid}"') == n
    assert html.count("<input type=\"radio\"") == 12


def test_every_input_has_a_matching_label(html):
    ids = [ln.split('id="', 1)[1].split('"', 1)[0]
           for ln in html.splitlines() if "<input" in ln]
    assert len(ids) == 12 and len(set(ids)) == 12
    for i in ids:
        assert f'<label for="{i}">' in html
    assert all(i.startswith("rs-") for i in ids)


def test_labels_carry_score_and_level_word(html):
    assert "0.00 — contradicts the source" in html
    assert "4.00 — every claim grounded" in html


def test_totals_block_states_pass_mark_in_points(html):
    assert "Weighted total (Σ weight × score)" in html
    # max total 3*4 + 2*2 + 2*4 + 1*2 = 26 ; pass = 0 + 0.7 * 26 = 18.20
    assert "/ 26.00 points" in html
    assert "≥ 18.20 points" in html
    assert "PASS" in html and "FAIL" in html


def test_notes_field_is_labelled(html):
    assert '<label for="rs-notes">' in html
    assert '<textarea id="rs-notes"' in html


def test_no_script_and_zero_cdn(html):
    for banned in ("http", "xmlns", "<script", "<link", "<img", "@import",
                   "xlink", "src="):
        assert banned not in html, banned
    assert 'id="rs-' in html and 'class="rs-' in html


def test_print_law(html):
    assert "@media print{" in html
    assert "break-inside:avoid" in html
    assert "color:#000!important" in html
    assert "background:none!important" in html
    assert ".rs-printcap{display:none}" in html       # screen hides caption
    assert ".rs-printcap{display:block" in html       # print reveals it
    assert "pass at 18.20 points" in html
    # print replaces the screen summary rather than printing it twice
    assert ".rs-sum{display:none}" in html


def test_escaped_labels():
    payload = {"criteria": [
        {"id": "a", "label": "<b>A</b>", "weight": 1.0,
         "levels": [{"score": 0, "label": "<i>x</i>"},
                    {"score": 1, "label": "y"}]}]}
    text, _, rc = run(payload)
    assert rc == 0
    assert "<b>A</b>" not in text and "&lt;b&gt;A&lt;/b&gt;" in text
    assert "<i>x</i>" not in text and "&lt;i&gt;x&lt;/i&gt;" in text


def test_deterministic():
    doc = json.loads(EXAMPLE.read_text())
    assert run(doc)[0] == run(doc)[0]


# -------------------------------------------------------------------- cli


def _cli(payload, tmp_path, *extra):
    src = tmp_path / "in.json"
    src.write_text(json.dumps(payload), encoding="utf-8")
    out = tmp_path / "out"
    p = subprocess.run([sys.executable, str(TOOL), str(src), "--out", str(out),
                        "--json", *extra], capture_output=True, text=True)
    return p, out


def test_cli_clean_writes_both_artefacts(tmp_path):
    p, out = _cli(SMALL, tmp_path)
    assert p.returncode == 0
    assert (out / "sheet.html").exists() and (out / "results.json").exists()
    assert json.loads(p.stdout)["max_total"] == pytest.approx(11.0)


def test_cli_violation_writes_envelope_only(tmp_path):
    bad = dict(SMALL, criteria=[dict(SMALL["criteria"][0], levels=[]),
                                SMALL["criteria"][1]])
    p, out = _cli(bad, tmp_path)
    assert p.returncode == 2
    assert (out / "results.json").exists()
    assert not (out / "sheet.html").exists()


def test_cli_title_override(tmp_path):
    p, out = _cli(SMALL, tmp_path, "--title", "Overridden")
    assert p.returncode == 0
    assert "<h2 class=\"rs-title\" id=\"rs-title\">Overridden</h2>" in \
        (out / "sheet.html").read_text()


def test_cli_unreadable_input_is_rc1(tmp_path):
    p = subprocess.run([sys.executable, str(TOOL), str(tmp_path / "nope.json")],
                       capture_output=True, text=True)
    assert p.returncode == 1 and "error:" in p.stderr


def test_committed_example_is_relocatable():
    _, env, _ = run(json.loads(EXAMPLE.read_text()), source_path=EXAMPLE)
    assert env["input"] == "tools/rubric_sheet_example.json"
