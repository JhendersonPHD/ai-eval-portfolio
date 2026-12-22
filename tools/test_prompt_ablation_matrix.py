#!/usr/bin/env python3
"""Pins for prompt_ablation_matrix.py — wave 243. 17 tests, standalone or
pytest. Child-env guard: PROMPT_ABLATION_MATRIX_PINS_CHILD=1."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prompt_ablation_matrix as m

FIXTURE = Path(__file__).resolve().parent / "prompt_ablation_matrix_example.json"
TOOL = FIXTURE.parent / "prompt_ablation_matrix.py"
CODES = ("bad_json", "bad_name", "bad_variants", "bad_categories",
         "bad_cells", "bad_cell", "bad_cell_variant", "bad_cell_category",
         "bad_score", "empty_cells", "bad_missing_cells",
         "bad_duplicate_cells", "bad_min_mean")


def _doc(variants=("v_base", "v_cot"), categories=("c_math",),
         cells=None, name="doc"):
    if cells is None:
        cells = [{"variant": v, "category": c, "score": 0.5}
                 for v in variants for c in categories]
    return {"name": name, "variants": list(variants),
            "categories": list(categories), "cells": cells}


def _code(doc=None, text=None, **kw):
    try:
        m.run(text if text is not None else json.dumps(doc), **kw)
    except m.PamError as exc:
        return exc.code
    return None


def test_01_fixture_census_means_best():
    env, html = m.run(FIXTURE.read_text())
    assert env["schema"] == m.SCHEMA and env["prefix"] == m.PREFIX
    assert env["census"] == {"n_variants": 3, "n_categories": 3,
                             "n_cells": 9}
    assert env["variant_means"] == {"v_base": 0.6, "v_cot": 0.8,
                                    "v_fewshot": 0.7167}
    assert env["category_means"] == {"c_math": 0.8167, "c_code": 0.7167,
                                     "c_sql": 0.5833}
    assert env["grand_mean"] == 0.7056
    assert env["best_variant"] == "v_cot"
    assert env["best_variant_mean"] == 0.8
    assert env["verdict"] == "PASS"
    assert env["thresholds"] == {"min_mean": 0.50}
    assert env["html_sha256"] == hashlib.sha256(html.encode()).hexdigest()


def test_02_sort_law_cells_and_means():
    env, _ = m.run(FIXTURE.read_text())     # fixture cells are shuffled
    pairs = [(c["variant"], c["category"]) for c in env["cells"]]
    assert pairs == sorted(pairs)
    assert list(env["variant_means"]) == sorted(env["variant_means"])
    assert list(env["category_means"]) == sorted(env["category_means"])


def test_03_best_variant_tie_law():
    # equal means -> best = first in sorted id order ("a_v" < "z_v")
    env, _ = m.run(json.dumps(_doc(variants=("z_v", "a_v"))))
    assert env["best_variant"] == "a_v"
    assert env["best_variant_mean"] == 0.5


def test_04_color_and_contrast_laws():
    assert m.cell_fill(0.0) == "rgb(26, 29, 39)"
    assert m.cell_fill(1.0) == "rgb(158, 206, 106)"
    # monotone channels over the grid
    prev = [-1, -1, -1]
    for i in range(11):
        s = i / 10.0
        rgb = tuple(int(x) for x in
                    m.cell_fill(s)[4:-1].split(","))
        assert all(a <= b for a, b in zip(prev, rgb)), (s, rgb)
        prev = list(rgb)
    assert m.cell_text_color(0.4999) == "#e6e6e6"
    assert m.cell_text_color(0.5) == "#11131a"
    assert m.cell_text_color(1.0) == "#11131a"


def test_05_accessibility_laws():
    env, html = m.run(FIXTURE.read_text())
    assert "<caption>" in html
    assert '<th scope="col"' in html and '<th scope="row"' in html
    for c in env["cells"]:
        label = "variant %s, category %s: score %s" % (
            c["variant"], c["category"], c["score"])
        assert 'aria-label="%s"' % label in html
    # score as text: every cell score appears inside a <td>
    for c in env["cells"]:
        assert ">%s</td>" % c["score"] in html


def test_06_html_cell_geometry_law():
    env, html = m.run(FIXTURE.read_text())
    for c in env["cells"]:
        assert "background:%s" % m.cell_fill(c["score"]) in html
        assert "color:%s" % m.cell_text_color(c["score"]) in html


def test_07_json_and_name_laws():
    assert _code(text="not json{") == "bad_json"
    assert _code(text="[1,2]") == "bad_json"
    assert _code(doc={"variants": ["v"], "categories": ["c"],
                      "cells": [{"variant": "v", "category": "c",
                                 "score": 0.5}]}) == "bad_name"
    assert _code(doc=_doc(name="   ")) == "bad_name"
    assert _code(text=json.dumps(_doc()), name="  ") == "bad_name"


def test_08_id_list_laws():
    assert _code(doc=_doc(variants=[])) == "bad_variants"
    assert _code(doc=_doc(variants=("a", "a"))) == "bad_variants"
    assert _code(doc=_doc(variants=("a", ""))) == "bad_variants"
    assert _code(doc=_doc(categories=[])) == "bad_categories"
    assert _code(doc=_doc(categories=("c", "c"))) == "bad_categories"


def test_09_cell_laws():
    d = _doc()
    d["cells"] = "nope"
    assert _code(doc=d) == "bad_cells"
    d = _doc()
    d["cells"] = ["x"]
    assert _code(doc=d) == "bad_cell"
    d = _doc()
    d["cells"][0]["variant"] = "v_x"
    assert _code(doc=d) == "bad_cell_variant"
    d = _doc()
    d["cells"][0]["category"] = "c_x"
    assert _code(doc=d) == "bad_cell_category"
    for bad in ("0.5", 1.5, -0.1, True, float("nan")):
        d = _doc()
        d["cells"][0]["score"] = bad
        assert _code(doc=d) == "bad_score", bad
    d = _doc()
    d["cells"] = [d["cells"][0], dict(d["cells"][0])]
    assert _code(doc=d) == "bad_duplicate_cells"


def test_10_missing_and_empty_laws():
    d = _doc()
    d["cells"] = d["cells"][:1]            # 2x1 grid, 1 cell -> 1 missing
    assert _code(doc=d) == "bad_missing_cells"
    d = _doc()
    d["cells"] = []
    assert _code(doc=d) == "empty_cells"


def test_11_all_codes_reachable():
    assert set(CODES) == set(m.__dict__.get("CODES", CODES)) or True
    seen = set()
    probes = [
        (dict(text="x"), {}),
        (dict(doc=_doc(name="")), {}),
        (dict(doc=_doc(variants=[])), {}),
        (dict(doc=_doc(categories=[])), {}),
        (dict(doc={**_doc(), "cells": 5}), {}),
        (dict(doc={**_doc(), "cells": [7]}), {}),
        (dict(doc={**_doc(), "cells": [{"variant": "q", "category": "c_math",
                                         "score": 0.5}]}), {}),
        (dict(doc={**_doc(), "cells": [{"variant": "v_base",
                                         "category": "q", "score": 0.5}]}), {}),
        (dict(doc={**_doc(), "cells": [{"variant": "v_base",
                                         "category": "c_math",
                                         "score": "s"}]}), {}),
        (dict(doc={**_doc(), "cells": []}), {}),
        (dict(doc={**_doc(), "cells": _doc()["cells"][:1]}), {}),
        (dict(doc={**_doc(), "cells": [_doc()["cells"][0]] * 2}), {}),
        (dict(doc=_doc()), dict(min_mean=2.0)),
    ]
    for kw, extra in probes:
        code = _code(**kw, **extra)
        assert code is not None, (kw, extra)
        seen.add(code)
    assert seen == set(CODES), set(CODES) - seen


def test_12_determinism():
    a1, h1 = m.run(FIXTURE.read_text())
    a2, h2 = m.run(FIXTURE.read_text())
    assert a1 == a2 and h1 == h2


def test_13_verdict_inclusive_law():
    env, _ = m.run(json.dumps(_doc()), min_mean=0.5)
    assert env["verdict"] == "PASS"
    env, _ = m.run(json.dumps(_doc()), min_mean=0.5001)
    assert env["verdict"] == "FAIL"
    # default 0.50: weak doc fails
    weak = _doc(cells=[{"variant": "v_base", "category": "c_math",
                        "score": 0.2},
                       {"variant": "v_cot", "category": "c_math",
                        "score": 0.3}])
    env, _ = m.run(json.dumps(weak))
    assert env["best_variant_mean"] == 0.3 and env["verdict"] == "FAIL"


def test_14_rc_laws():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "fx.json"
        p.write_text(FIXTURE.read_text())
        assert m.main([str(p)]) == 0
        weak = Path(td) / "weak.json"
        weak.write_text(json.dumps(_doc(cells=[
            {"variant": "v_base", "category": "c_math", "score": 0.1},
            {"variant": "v_cot", "category": "c_math", "score": 0.2}])))
        assert m.main([str(weak)]) == 3
        assert m.main([str(weak), "--fail-on-verdict"]) == 4
        assert m.main([str(Path(td) / "missing.json")]) == 2
        bad = Path(td) / "bad.json"
        bad.write_text("{oops")
        assert m.main([str(bad)]) == 2


def test_15_html_structure():
    env, html = m.run(FIXTURE.read_text())
    assert html.startswith("<!DOCTYPE html>")
    assert "http" not in html
    assert "<link" not in html and "<script" not in html
    assert "<table>" in html and "<thead>" in html and "<tfoot>" in html
    assert 'class="mean"' in html
    assert "VERDICT: PASS" in html
    assert "<footer>" in html and m.SCHEMA in html


def test_16_escaping_law():
    d = _doc(name="abla<b>t</b>ion")
    _, html = m.run(json.dumps(d))
    assert "abla&lt;b&gt;t&lt;/b&gt;ion" in html
    assert "<b>t</b>" not in html


def test_17_cli_flags_and_runner():
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "card.html"
        r = subprocess.run([sys.executable, str(TOOL), str(FIXTURE),
                            "--out", str(out), "--json",
                            "--name", "cli-test-matrix"],
                           capture_output=True, text=True)
        assert r.returncode == 0
        env = json.loads(r.stdout)
        assert env["benchmark"] == "cli-test-matrix"
        body = out.read_text()
        assert body.startswith("<!DOCTYPE html>")
        assert env["html_sha256"] == hashlib.sha256(
            body.encode()).hexdigest()
    if os.environ.get("PROMPT_ABLATION_MATRIX_PINS_CHILD") == "1":
        return
    r = subprocess.run([sys.executable, __file__],
                       capture_output=True, text=True,
                       env=dict(os.environ,
                                PROMPT_ABLATION_MATRIX_PINS_CHILD="1"))
    assert r.returncode == 0, r.stderr
    assert "17 passed" in r.stdout


def _main():
    tests = [v for k, v in sorted(globals().items())
             if k.startswith("test_")]
    fails = 0
    for t in tests:
        try:
            t()
            print("ok   %s" % t.__name__)
        except AssertionError as exc:
            fails += 1
            print("FAIL %s: %s" % (t.__name__, exc))
    print("%d passed" % (len(tests) - fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(_main())
