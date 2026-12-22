"""Pins for viewport_hitbox_margin_card.py (waves 226 + 228, wt4_cua_grounding_v2).

Harness law (wave-225 lessons): the CLI takes a FILE PATH, so every JSON
string is materialized into tmp_path before the subprocess runs; stdout is
captured verbatim (``print(html, end="")`` -> no trailing-newline drift).
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
CLI = str(HERE / "viewport_hitbox_margin_card.py")
EXAMPLE = HERE / "viewport_hitbox_margin_example.json"
SCHEMA = "l3-portfolio/viewport-hitbox-margin-card/v2"


def _run_path(path, *flags):
    return subprocess.run(
        [sys.executable, CLI, str(path), *flags],
        capture_output=True, text=True, timeout=60,
    )


def _run(tmp_path, text, *flags):
    doc = tmp_path / "doc.json"
    doc.write_text(text, encoding="utf-8")
    return _run_path(doc, *flags)


def _doc(targets=None, vw=320, vh=240, vid="v1"):
    if targets is None:
        targets = [{"target_id": "t1", "x": 0, "y": 0,
                    "width": 44, "height": 44}]
    return json.dumps({
        "viewport_id": vid,
        "viewport": {"width": vw, "height": vh},
        "targets": targets,
    })


def _env(tmp_path, text):
    proc = _run(tmp_path, text, "--json", "--quiet")
    assert proc.returncode in (0, 3), proc.stderr
    return json.loads(proc.stdout), proc


def test_pass_verdict_and_schema(tmp_path):
    env, proc = _env(tmp_path, _doc())
    assert proc.returncode == 0
    assert env["verdict"] == "PASS"
    assert env["schema"] == SCHEMA
    assert env["census"] == {"targets": 1, "aaa": 1, "aa": 0,
                             "fail": 0, "spacing_exception": 0, "bleed": 0}


def test_bad_json_code(tmp_path):
    proc = _run(tmp_path, "{oops")
    assert proc.returncode == 3
    assert proc.stderr.startswith("vhmc: bad_json")


@pytest.mark.parametrize("text,code", [
    ("[]", "bad_doc"),
    (_doc(vid=5), "bad_viewport_id"),
    (json.dumps({"viewport_id": "v", "targets": [
        {"target_id": "t", "x": 0, "y": 0, "width": 1, "height": 1}]}),
     "bad_viewport"),
    (_doc(vw=0), "bad_viewport_width"),
    (_doc(vh="h"), "bad_viewport_height"),
    (_doc(targets=[]), "bad_targets"),
    (_doc(targets=[{"target_id": "a", "x": 0, "y": 0, "width": 44,
                    "height": 44}, 5]), "bad_target_2"),
    (_doc(targets=[{"target_id": "", "x": 0, "y": 0, "width": 44,
                    "height": 44}]), "bad_target_id_1"),
    (_doc(targets=[{"target_id": "a", "x": 0, "y": 0, "width": 44,
                    "height": 44},
                   {"target_id": "a", "x": 0, "y": 0, "width": 44,
                    "height": 44}]), "dup_target_id_2"),
    (_doc(targets=[{"target_id": "a", "x": 1.5, "y": 0, "width": 44,
                    "height": 44}]), "bad_x_1"),
    (_doc(targets=[{"target_id": "a", "x": 0, "y": 0, "width": -1,
                    "height": 44}]), "bad_width_1"),
    (_doc(targets=[{"target_id": "a", "x": 0, "y": 0, "width": 44,
                    "height": -3}]), "bad_height_1"),
    (_doc(targets=[{"target_id": "a", "x": 0, "y": 0, "width": 44,
                    "height": 44, "label": 5}]), "bad_label_1"),
])
def test_schema_code_pins(tmp_path, text, code):
    proc = _run(tmp_path, text)
    assert proc.returncode == 3
    assert code in proc.stderr
    assert proc.stderr.startswith("vhmc:")


def test_margin_law(tmp_path):
    env, _ = _env(tmp_path, _doc(targets=[
        {"target_id": "m30", "x": 0, "y": 0, "width": 30, "height": 30},
        {"target_id": "m18", "x": 0, "y": 0, "width": 18, "height": 22},
    ]))
    f30, f18 = env["findings"]
    assert (f30["min_dim"], f30["margin_vs_24"], f30["margin_vs_44"],
            f30["klass"]) == (30, 6, -14, "aa")
    assert (f18["min_dim"], f18["margin_vs_24"], f18["margin_vs_44"],
            f18["klass"]) == (18, -6, -26, "fail")


@pytest.mark.parametrize("dim,klass", [
    (23, "fail"), (24, "aa"), (43, "aa"), (44, "aaa"),
])
def test_class_boundaries(tmp_path, dim, klass):
    env, _ = _env(tmp_path, _doc(targets=[
        {"target_id": "t", "x": 0, "y": 0, "width": dim, "height": dim},
    ]))
    assert env["findings"][0]["klass"] == klass
    assert env["findings"][0]["margin_vs_24"] == dim - 24


@pytest.mark.parametrize("target,bleed", [
    ({"target_id": "in", "x": 10, "y": 10, "width": 44, "height": 44}, False),
    ({"target_id": "left", "x": -1, "y": 0, "width": 44, "height": 44}, True),
    ({"target_id": "top", "x": 0, "y": -5, "width": 44, "height": 44}, True),
    ({"target_id": "right", "x": 290, "y": 0, "width": 44, "height": 44}, True),
    ({"target_id": "bottom", "x": 0, "y": 210, "width": 44, "height": 44}, True),
])
def test_bleed_law(tmp_path, target, bleed):
    env, _ = _env(tmp_path, _doc(targets=[target]))
    f = env["findings"][0]
    assert f["bleed"] is bleed
    if target["x"] < 0:  # negative coordinates are valid input, not errors
        assert f["x"] == -1


def test_verdict_and_rc_law(tmp_path):
    fail_doc = _doc(targets=[
        {"target_id": "ok", "x": 0, "y": 0, "width": 44, "height": 44},
        {"target_id": "small", "x": 0, "y": 0, "width": 10, "height": 10},
    ])
    env, proc = _env(tmp_path, fail_doc)
    assert (env["verdict"], proc.returncode) == ("FAIL", 3)
    bleed_doc = _doc(targets=[
        {"target_id": "b", "x": 300, "y": 0, "width": 44, "height": 44},
    ])
    env, proc = _env(tmp_path, bleed_doc)
    assert (env["verdict"], proc.returncode) == ("FAIL", 3)
    aa_doc = _doc(targets=[
        {"target_id": "a", "x": 0, "y": 0, "width": 30, "height": 30},
    ])
    env, proc = _env(tmp_path, aa_doc)
    assert (env["verdict"], proc.returncode) == ("PASS", 0)  # aa is advisory


def test_findings_order_law(tmp_path):
    env, _ = _env(tmp_path, _doc(targets=[
        {"target_id": "c", "x": 0, "y": 0, "width": 44, "height": 44},
        {"target_id": "a", "x": 0, "y": 0, "width": 44, "height": 44},
        {"target_id": "b", "x": 0, "y": 0, "width": 44, "height": 44},
    ]))
    assert [f["target_id"] for f in env["findings"]] == ["c", "a", "b"]
    assert [f["order"] for f in env["findings"]] == [1, 2, 3]


def test_zero_http_law(tmp_path):
    proc = _run(tmp_path, _doc())
    assert proc.returncode == 0
    assert "http" not in proc.stdout
    assert "xmlns" not in proc.stdout


def test_determinism_and_sha(tmp_path):
    text = _doc(targets=[
        {"target_id": "t", "x": 20, "y": 20, "width": 120, "height": 60,
         "label": "hero"},
    ])
    p1 = _run(tmp_path, text)
    p2 = _run(tmp_path, text)
    assert p1.stdout == p2.stdout
    env, _ = _env(tmp_path, text)
    assert env["html_sha256"] == hashlib.sha256(p1.stdout.encode()).hexdigest()
    out = tmp_path / "card.html"
    doc = tmp_path / "doc.json"
    doc.write_text(text, encoding="utf-8")
    p3 = _run_path(doc, "--out", str(out))
    assert p3.stdout == p1.stdout
    assert out.read_bytes() == p1.stdout.encode("utf-8")
    assert env["html_sha256"][:12] in p3.stderr


def test_svg_geometry_and_text_law(tmp_path):
    # scale = min(560/320, 420/240) = 1.75 -> 44px = 77 scaled px.
    env, _ = _env(tmp_path, _doc(targets=[
        {"target_id": "t1", "x": 0, "y": 0, "width": 44, "height": 44},
        {"target_id": "t2", "x": 20, "y": 20, "width": 120, "height": 60},
    ]))
    html = _run(tmp_path, _doc(targets=[
        {"target_id": "t1", "x": 0, "y": 0, "width": 44, "height": 44},
        {"target_id": "t2", "x": 20, "y": 20, "width": 120, "height": 60},
    ])).stdout
    assert 'viewBox="0 0 560 420"' in html
    assert '<rect x="0" y="0" width="77" height="77"' in html
    assert '<rect x="35" y="35" width="210" height="105"' in html
    # TEXT LABEL LAW: ry 0 < 14 -> label BELOW (y = 0 + 77 + 12 = 89);
    # ry 35 >= 14 -> label ABOVE (y = 35 - 4 = 31).
    assert '<text x="0" y="89" fill="#e6edf3" font-size="11">t1 44&times;44</text>' in html
    assert '<text x="35" y="31" fill="#e6edf3" font-size="11">t2 120&times;60</text>' in html
    assert env["census"]["aaa"] == 2


def test_bleed_dash_and_aria(tmp_path):
    text = _doc(targets=[
        {"target_id": "ok", "x": 0, "y": 0, "width": 44, "height": 44},
        {"target_id": "bleeder", "x": 300, "y": 0, "width": 44, "height": 44},
    ])
    html = _run(tmp_path, text).stdout
    env, _ = _env(tmp_path, text)
    assert 'stroke-dasharray="4 3"' in html
    assert html.count('stroke-dasharray="4 3"') == 1
    aria = [f for f in env["findings"] if f["target_id"] == "ok"][0]
    assert "margin vs 24px +20; vs 44px +0; class aaa" in html
    assert "bleeds viewport" in html
    assert aria["klass"] == "aaa" and aria["bleed"] is False


def test_label_law(tmp_path):
    env, _ = _env(tmp_path, _doc(targets=[
        {"target_id": "t1", "x": 0, "y": 0, "width": 44, "height": 44,
         "label": "Hero CTA"},
        {"target_id": "t2", "x": 0, "y": 0, "width": 44, "height": 44},
    ]))
    assert env["findings"][0]["label"] == "Hero CTA"
    assert env["findings"][1]["label"] == "t2"  # missing label -> target_id
    html = _run(tmp_path, _doc(targets=[
        {"target_id": "t1", "x": 0, "y": 0, "width": 44, "height": 44,
         "label": "Hero CTA"},
    ])).stdout
    assert "Hero CTA" in html


def test_bool_numbers_rejected(tmp_path):
    for text, code in [
        (_doc(targets=[{"target_id": "a", "x": 0, "y": 0,
                        "width": True, "height": 44}]), "bad_width_1"),
        (_doc(targets=[{"target_id": "a", "x": True, "y": 0,
                        "width": 44, "height": 44}]), "bad_x_1"),
        (json.dumps({"viewport_id": "v", "viewport": {"width": True,
                                                      "height": 2},
                     "targets": [{"target_id": "a", "x": 0, "y": 0,
                                  "width": 44, "height": 44}]}),
         "bad_viewport_width"),
    ]:
        proc = _run(tmp_path, text)
        assert proc.returncode == 3
        assert code in proc.stderr


def test_table_survives_without_graphic(tmp_path):
    text = _doc(targets=[
        {"target_id": "a", "x": 0, "y": 0, "width": 44, "height": 44},
        {"target_id": "b", "x": 0, "y": 0, "width": 30, "height": 30},
        {"target_id": "c", "x": 315, "y": 0, "width": 10, "height": 10},
    ])
    html = _run(tmp_path, text).stdout
    assert html.count('<th scope="row"') == 3  # data rows only, no header drift
    assert html.count('<th scope="col"') == 13
    for klass in ("aaa", "aa", "fail"):
        assert f"<td>{klass}</td>" in html
    assert "<td>yes</td>" in html and "<td>no</td>" in html


def test_example_file_census():
    proc = _run_path(EXAMPLE, "--json", "--quiet")
    assert proc.returncode == 3  # FAIL verdict
    env = json.loads(proc.stdout)
    assert env["viewport_id"] == "synthetic-mobile-320x240"
    assert env["census"] == {"targets": 9, "aaa": 2, "aa": 3,
                             "fail": 4, "spacing_exception": 2, "bleed": 2}
    by_id = {f["target_id"]: f for f in env["findings"]}
    assert by_id["t-tiny"]["spacing_exception"] is True
    assert by_id["t-zero"]["spacing_exception"] is True
    assert by_id["t-dense-a"]["spacing_exception"] is False
    assert by_id["t-dense-b"]["spacing_exception"] is False
    assert env["verdict"] == "FAIL"
    assert env["schema"] == SCHEMA


def test_spacing_exception_passes_law(tmp_path):
    # Isolated undersized targets: circles intersect nothing -> exempt,
    # advisory, verdict PASS (SC 2.5.8 spacing exception).
    env, proc = _env(tmp_path, _doc(targets=[
        {"target_id": "s1", "x": 10, "y": 10, "width": 16, "height": 16},
        {"target_id": "s2", "x": 200, "y": 150, "width": 12, "height": 12},
    ]))
    assert proc.returncode == 0
    assert env["verdict"] == "PASS"
    assert all(f["spacing_exception"] is True for f in env["findings"])
    assert all(f["spacing_margin"] >= 0 for f in env["findings"])
    assert env["census"]["spacing_exception"] == 2


def test_spacing_dense_pair_fails_law(tmp_path):
    # Centres 16px apart (< 24): circles intersect -> no exception.
    env, proc = _env(tmp_path, _doc(targets=[
        {"target_id": "a", "x": 150, "y": 150, "width": 16, "height": 16},
        {"target_id": "b", "x": 166, "y": 150, "width": 16, "height": 16},
    ]))
    assert (env["verdict"], proc.returncode) == ("FAIL", 3)
    assert all(f["spacing_exception"] is False for f in env["findings"])
    assert all(f["spacing_margin"] == -8.0 for f in env["findings"])
    assert env["census"]["fail"] == 2
    assert env["census"]["spacing_exception"] == 0


def test_spacing_boundary_24_law(tmp_path):
    # Tangent circles (centres exactly 24px apart) pass; 23px apart fail.
    b1 = {"target_id": "b1", "x": 0, "y": 80, "width": 16, "height": 16}
    tangent = _doc(targets=[b1, {"target_id": "b2", "x": 24, "y": 80,
                                 "width": 16, "height": 16}])
    env, proc = _env(tmp_path, tangent)
    assert (env["verdict"], proc.returncode) == ("PASS", 0)
    f = [x for x in env["findings"] if x["target_id"] == "b2"][0]
    assert f["spacing_exception"] is True and f["spacing_margin"] == 0.0
    near = _doc(targets=[b1, {"target_id": "b2", "x": 23, "y": 80,
                              "width": 16, "height": 16}])
    env, proc = _env(tmp_path, near)
    assert (env["verdict"], proc.returncode) == ("FAIL", 3)
    f = [x for x in env["findings"] if x["target_id"] == "b2"][0]
    assert f["spacing_exception"] is False and f["spacing_margin"] == -1.0


def test_spacing_vs_large_rect_law(tmp_path):
    # Circle vs a SIZED target's rect: 4px gap tangent -> exempt;
    # abutting (0px gap) -> circle clips the rect -> no exception.
    s = {"target_id": "s", "x": 0, "y": 100, "width": 16, "height": 16}
    gap = _doc(targets=[s, {"target_id": "b", "x": 20, "y": 50,
                            "width": 120, "height": 120}])
    env, _ = _env(tmp_path, gap)
    f = env["findings"][0]
    assert f["spacing_exception"] is True and f["spacing_margin"] == 0.0
    touch = _doc(targets=[s, {"target_id": "b", "x": 16, "y": 50,
                              "width": 120, "height": 120}])
    env, _ = _env(tmp_path, touch)
    f = env["findings"][0]
    assert f["spacing_exception"] is False and f["spacing_margin"] == -4.0


def test_spacing_nonundersized_never_exempt(tmp_path):
    # The exception applies to undersized targets only.
    env, _ = _env(tmp_path, _doc(targets=[
        {"target_id": "t", "x": 0, "y": 0, "width": 30, "height": 30},
    ]))
    f = env["findings"][0]
    assert f["klass"] == "aa"
    assert f["spacing_exception"] is False and f["spacing_margin"] is None
    assert env["census"]["spacing_exception"] == 0


def test_spacing_single_target_vacuous_exempt(tmp_path):
    # One undersized target, nothing to intersect -> vacuously exempt.
    env, proc = _env(tmp_path, _doc(targets=[
        {"target_id": "solo", "x": 5, "y": 5, "width": 10, "height": 10},
    ]))
    assert proc.returncode == 0
    f = env["findings"][0]
    assert f["spacing_exception"] is True and f["spacing_margin"] is None
    assert env["census"] == {"targets": 1, "aaa": 0, "aa": 0, "fail": 1,
                             "spacing_exception": 1, "bleed": 0}


def test_spacing_table_and_aria(tmp_path):
    text = _doc(targets=[
        {"target_id": "iso", "x": 10, "y": 10, "width": 16, "height": 16},
        {"target_id": "d1", "x": 200, "y": 100, "width": 16, "height": 16},
        {"target_id": "d2", "x": 208, "y": 100, "width": 16, "height": 16},
    ])
    html = _run(tmp_path, text).stdout
    env, proc = _env(tmp_path, text)
    assert proc.returncode == 3  # dense pair fails
    assert html.count('<th scope="col"') == 13
    assert html.count("<td>yes</td>") == 1  # iso spacing-yes; bleeds all no
    assert "spacing exc: 1" in html  # totals strip + legend chip
    assert "; class fail; spacing exception" in html  # iso aria-label
    assert env["census"]["spacing_exception"] == 1


def test_fail_on_verdict_gate(tmp_path):
    fail_doc = _doc(targets=[
        {"target_id": "ok", "x": 0, "y": 0, "width": 44, "height": 44},
        {"target_id": "small", "x": 0, "y": 0, "width": 10, "height": 10},
    ])
    proc = _run(tmp_path, fail_doc, "--fail-on-verdict")
    assert proc.returncode == 4
    assert "VERDICT: FAIL" in proc.stdout  # card still emitted
    proc2 = _run(tmp_path, fail_doc, "--fail-on-verdict", "--json", "--quiet")
    assert proc2.returncode == 4
    proc3 = _run(tmp_path, _doc(), "--fail-on-verdict")
    assert proc3.returncode == 0  # PASS stays 0
    proc4 = _run(tmp_path, "{oops", "--fail-on-verdict")
    assert proc4.returncode == 3  # validation stays 3
