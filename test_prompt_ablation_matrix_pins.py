#!/usr/bin/env python3
"""Wave 179/243 pins — tools/prompt_ablation_matrix.py.

15 behavioral pins over the prompt-ablation matrix HTML report CLI:
row/column/grand means, best-variant tie determinism, validation error
taxonomy, empty/invalid input rejection, duplicate cell rejection, color
ramp endpoints + contrast luminance flip, HTML a11y laws (caption, th
scope, aria-labels, score text), zero-external-CDN & dark-theme laws,
HTML escaping, CLI exit-code & JSON envelope contract, --out writing,
byte determinism, and sorted id ordering.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "prompt_ablation_matrix.py"

_spec = importlib.util.spec_from_file_location("prompt_ablation_matrix", TOOL)
pam = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pam)

EXAMPLE = REPO / "tools" / "prompt_ablation_matrix_example.json"

BASE_DOC = {
    "name": "T",
    "variants": ["a", "b"],
    "categories": ["math", "code"],
    "cells": [
        {"variant": "a", "category": "math", "score": 1.0},
        {"variant": "a", "category": "code", "score": 0.0},
        {"variant": "b", "category": "math", "score": 0.5},
        {"variant": "b", "category": "code", "score": 0.5},
    ],
}


def _render(doc=None, **kw):
    payload = dict(BASE_DOC if doc is None else doc)
    payload.update(kw)
    env, html_text = pam.run(json.dumps(payload), name=payload.get("name"))
    rc = pam.RC_PASS if env["verdict"] == "PASS" else pam.RC_FAIL
    return html_text, env, rc


def test_pin01_row_col_global_means_and_spread():
    html_text, env, rc = _render()
    assert rc == pam.RC_PASS
    assert env["variant_means"]["a"] == pytest.approx(0.5)
    assert env["variant_means"]["b"] == pytest.approx(0.5)
    assert env["category_means"]["math"] == pytest.approx(0.75)
    assert env["category_means"]["code"] == pytest.approx(0.25)
    assert env["grand_mean"] == pytest.approx(0.5)
    assert env["best_variant_mean"] == pytest.approx(0.5)


def test_pin02_best_variant_and_tie_determinism():
    _, env, _ = _render()
    assert env["best_variant"] == "a"  # tie 0.5 == 0.5 -> first in sorted order
    doc = {
        "name": "ties",
        "variants": ["y", "x"],
        "categories": ["c1", "c2"],
        "cells": [
            {"variant": "x", "category": "c1", "score": 0.9},
            {"variant": "x", "category": "c2", "score": 0.5},
            {"variant": "y", "category": "c1", "score": 0.9},
            {"variant": "y", "category": "c2", "score": 0.5},
        ],
    }
    _, env2, _ = _render(doc)
    assert env2["best_variant"] == "x"
    assert env2["best_variant_mean"] == pytest.approx(0.7)


def test_pin03_violation_taxonomy_codes():
    with pytest.raises(pam.PamError) as e1:
        pam.parse_doc({**BASE_DOC, "cells": ["not-an-object"]})
    assert e1.value.code == "bad_cell"
    with pytest.raises(pam.PamError) as e2:
        pam.parse_doc({**BASE_DOC, "cells": [
            {"variant": "a", "category": "math", "score": True},
        ]})
    assert e2.value.code == "bad_score"
    with pytest.raises(pam.PamError) as e3:
        pam.parse_doc({**BASE_DOC, "cells": [
            {"variant": "a", "category": "math", "score": "0.7"},
        ]})
    assert e3.value.code == "bad_score"
    with pytest.raises(pam.PamError) as e4:
        pam.parse_doc({**BASE_DOC, "cells": BASE_DOC["cells"][:3]})
    assert e4.value.code == "bad_missing_cells"


def test_pin04_empty_input_and_bad_order_list():
    with pytest.raises(pam.PamError) as e1:
        pam.parse_doc({**BASE_DOC, "cells": []})
    assert e1.value.code == "empty_cells"
    with pytest.raises(pam.PamError) as e2:
        pam.parse_doc({**BASE_DOC, "variants": "a"})
    assert e2.value.code == "bad_variants"


def test_pin05_duplicate_cell_rejected():
    dup = {
        "name": "dup",
        "variants": ["a"],
        "categories": ["c1"],
        "cells": [
            {"variant": "a", "category": "c1", "score": 0.2},
            {"variant": "a", "category": "c1", "score": 0.8},
        ],
    }
    with pytest.raises(pam.PamError) as e:
        pam.parse_doc(dup)
    assert e.value.code == "bad_duplicate_cells"


def test_pin06_ramp_endpoints_and_clamping():
    assert pam.cell_fill(0.0) == "rgb(26, 29, 39)"
    assert pam.cell_fill(1.0) == "rgb(158, 206, 106)"
    assert pam.cell_fill(-1.0) == "rgb(26, 29, 39)"
    assert pam.cell_fill(2.0) == "rgb(158, 206, 106)"


def test_pin07_text_color_luminance_flip():
    assert pam.cell_text_color(0.0) == "#e6e6e6"
    assert pam.cell_text_color(0.49) == "#e6e6e6"
    assert pam.cell_text_color(0.5) == "#11131a"
    assert pam.cell_text_color(1.0) == "#11131a"


def test_pin08_html_carries_both_text_colors_and_all_values():
    html_text, _, rc = _render()
    assert rc == pam.RC_PASS
    assert "#11131a" in html_text
    assert "#e6e6e6" in html_text
    for val in (">1.0<", ">0.5<", ">0.0<"):
        assert val in html_text


def test_pin09_a11y_laws_caption_scope_aria_labels():
    html_text, _, rc = _render()
    assert rc == pam.RC_PASS
    assert "<table>" in html_text
    assert "<caption>" in html_text
    assert 'scope="col"' in html_text
    assert 'scope="row"' in html_text
    assert "aria-label=" in html_text
    assert '<html lang="en">' in html_text


def test_pin10_zero_external_law_and_dark_theme():
    html_text, _, _ = _render()
    assert "http://" not in html_text
    assert "https://" not in html_text
    assert "<script src=" not in html_text
    assert "<link " not in html_text
    assert "background:#11131a" in html_text


def test_pin11_html_escape_law():
    nasty = {
        "name": "esc",
        "variants": ["<b>x</b>"],
        "categories": ["c&d"],
        "cells": [{"variant": "<b>x</b>", "category": "c&d", "score": 0.6}],
    }
    bad_html, _, rc = _render(nasty)
    assert rc == pam.RC_PASS
    assert "<b>x</b>" not in bad_html
    assert "&lt;b&gt;x&lt;/b&gt;" in bad_html
    assert "c&amp;d" in bad_html


def test_pin12_rc_law_and_json_reporter(tmp_path, capsys):
    assert pam.main([str(EXAMPLE), "--out", str(tmp_path / "ok.html")]) == pam.RC_PASS
    capsys.readouterr()
    assert pam.main([str(EXAMPLE), "--out", str(tmp_path / "ok2.html"), "--json"]) == pam.RC_PASS
    doc = json.loads(capsys.readouterr().out)
    assert doc["schema"] == pam.SCHEMA == "l3-portfolio/prompt-ablation-matrix/v1"
    assert doc["best_variant"]
    assert pam.main([str(tmp_path / "no_such_file.json")]) == pam.RC_INVALID
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"cells": [{"variant": "a"}]}), encoding="utf-8")
    assert pam.main([str(bad)]) == pam.RC_INVALID


def test_pin13_verdict_threshold_and_out_file(tmp_path):
    low = {
        "name": "low",
        "variants": ["a"],
        "categories": ["c1"],
        "cells": [{"variant": "a", "category": "c1", "score": 0.2}],
    }
    _, env, rc = _render(low)
    assert rc == pam.RC_FAIL and env["verdict"] == "FAIL"
    out = tmp_path / "matrix.html"
    assert pam.main([str(EXAMPLE), "--out", str(out)]) == pam.RC_PASS
    assert out.exists() and "<!doctype html>" in out.read_text(encoding="utf-8").lower()


def test_pin14_byte_determinism_two_runs():
    raw = EXAMPLE.read_text(encoding="utf-8")
    e1, h1 = pam.run(raw)
    e2, h2 = pam.run(raw)
    assert h1 == h2 and e1 == e2


def test_pin15_sorted_id_order_determinism():
    doc = {
        "name": "order",
        "variants": ["z-variant", "a-variant"],
        "categories": ["m2", "m1"],
        "cells": [
            {"variant": "z-variant", "category": "m2", "score": 0.1},
            {"variant": "a-variant", "category": "m1", "score": 0.9},
            {"variant": "z-variant", "category": "m1", "score": 0.2},
            {"variant": "a-variant", "category": "m2", "score": 0.8},
        ],
    }
    html_text, env, rc = _render(doc)
    assert rc == pam.RC_PASS
    assert list(env["variant_means"]) == ["a-variant", "z-variant"]
    assert list(env["category_means"]) == ["m1", "m2"]
    assert html_text.index(">a-variant<") < html_text.index(">z-variant<")
    assert html_text.index(">m1<") < html_text.index(">m2<")
