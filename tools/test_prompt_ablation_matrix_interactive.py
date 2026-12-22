#!/usr/bin/env python3
"""Pins for prompt_ablation_matrix_interactive.py — wave 247. 17 tests,
standalone or pytest. Child-env guard: PAI_PINS_CHILD=1."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prompt_ablation_matrix_interactive as m

FIXTURE = Path(__file__).resolve().parent / "prompt_ablation_matrix_interactive_example.json"
TOOL = FIXTURE.parent / "prompt_ablation_matrix_interactive.py"


def _doc(name="fx", variants=None, categories=None, cells=None):
    if variants is None:
        variants = ["v_a", "v_b"]
    if categories is None:
        categories = ["c_1", "c_2"]
    if cells is None:
        cells = [{"variant": v, "category": c, "score": 0.5}
                 for v in variants for c in categories]
    return {"name": name, "variants": variants, "categories": categories,
            "cells": cells}


def _text(**kw):
    return json.dumps(_doc(**kw))


def _code(exc_text):
    try:
        m.run(exc_text)
        return None
    except m.PaiError as exc:
        return exc.code


def test_01_fixture_envelope():
    env, html = m.run(FIXTURE.read_text())
    assert env["schema"] == m.SCHEMA and env["prefix"] == m.PREFIX
    assert env["benchmark"] == "synthetic-prompt-ablation-interactive"
    assert env["census"] == {"n_variants": 3, "n_categories": 3,
                             "n_cells": 9}
    assert env["variant_means"] == {"v_base": 0.6, "v_cot": 0.8,
                                    "v_fewshot": 0.7167}
    assert env["category_means"] == {"c_code": 0.7167, "c_math": 0.8167,
                                     "c_sql": 0.5833}
    assert env["grand_mean"] == 0.7056
    assert env["best_variant"] == "v_cot" and env["best_variant_mean"] == 0.8
    assert env["verdict"] == "PASS"
    assert env["html_sha256"] == hashlib.sha256(html.encode()).hexdigest()


def test_02_sort_law():
    env, _ = m.run(FIXTURE.read_text())     # fixture cells ship shuffled
    keys = [(c["variant"], c["category"]) for c in env["cells"]]
    assert keys == sorted(keys)
    assert list(env["variant_means"]) == sorted(env["variant_means"])
    assert list(env["category_means"]) == sorted(env["category_means"])


def test_03_mean_law():
    env, _ = m.run(_text())
    cells = {(c["variant"], c["category"]): c["score"] for c in env["cells"]}
    for v, mean in env["variant_means"].items():
        row = [cells[(v, c)] for c in env["category_means"]]
        assert mean == round(sum(row) / len(row), 4)
    for c, mean in env["category_means"].items():
        col = [cells[(v, c)] for v in env["variant_means"]]
        assert mean == round(sum(col) / len(col), 4)
    assert env["grand_mean"] == round(sum(cells.values()) / len(cells), 4)


def test_04_best_variant_tie_law():
    env, _ = m.run(_text(variants=["v_z", "v_a"],
                         cells=[{"variant": "v_z", "category": "c_1",
                                 "score": 0.7},
                                {"variant": "v_z", "category": "c_2",
                                 "score": 0.7},
                                {"variant": "v_a", "category": "c_1",
                                 "score": 0.7},
                                {"variant": "v_a", "category": "c_2",
                                 "score": 0.7}]))
    assert env["best_variant"] == "v_a" and env["best_variant_mean"] == 0.7


def test_05_fill_contrast_laws():
    assert m.cell_fill(0.0) == "rgb(26, 29, 39)"
    assert m.cell_fill(1.0) == "rgb(158, 206, 106)"
    assert m.cell_fill(1.5) == m.cell_fill(1.0)       # clamp law
    assert m.cell_fill(-0.25) == m.cell_fill(0.0)
    assert m.cell_text_color(0.49) == "#e6e6e6"
    assert m.cell_text_color(0.5) == "#11131a"


def test_06_verdict_inclusive_law():
    env, _ = m.run(_text(), min_mean=0.5)   # best mean 0.5 == min -> PASS
    assert env["verdict"] == "PASS"
    env, _ = m.run(_text(), min_mean=0.5001)
    assert env["verdict"] == "FAIL"


def test_07_container_laws():
    assert _code("{oops") == "bad_json"
    assert _code("[1]") == "bad_json"
    assert _code(json.dumps({**_doc(), "name": "  "})) == "bad_name"
    assert _code(json.dumps({**_doc(), "variants": []})) == "bad_variants"
    assert _code(json.dumps({**_doc(), "variants": ["v_a", "v_a"]})) == \
        "bad_variants"
    assert _code(json.dumps({**_doc(), "categories": "x"})) == "bad_categories"
    assert _code(json.dumps({**_doc(), "cells": {}})) == "bad_cells"
    assert _code(json.dumps({**_doc(),
                             "cells": ["nope"]})) == "bad_cell"
    assert _code(json.dumps({**_doc(),
                             "cells": [{"variant": "v_ghost",
                                        "category": "c_1", "score": 0.5},
                                       {"variant": "v_a", "category": "c_2",
                                        "score": 0.5},
                                       {"variant": "v_b", "category": "c_1",
                                        "score": 0.5},
                                       {"variant": "v_b", "category": "c_2",
                                        "score": 0.5}]})) == \
        "bad_cell_variant"
    assert _code(json.dumps({**_doc(),
                             "cells": [{"variant": "v_a",
                                        "category": "c_ghost", "score": 0.5},
                                       {"variant": "v_a", "category": "c_2",
                                        "score": 0.5},
                                       {"variant": "v_b", "category": "c_1",
                                        "score": 0.5},
                                       {"variant": "v_b", "category": "c_2",
                                        "score": 0.5}]})) == \
        "bad_cell_category"
    assert _code(json.dumps({**_doc(),
                             "cells": [{"variant": "v_a", "category": "c_1",
                                        "score": True},
                                       {"variant": "v_a", "category": "c_2",
                                        "score": 0.5},
                                       {"variant": "v_b", "category": "c_1",
                                        "score": 0.5},
                                       {"variant": "v_b", "category": "c_2",
                                        "score": 0.5}]})) == "bad_score"
    dup = [{"variant": "v_a", "category": "c_1", "score": 0.5}] * 2 + \
        [{"variant": "v_a", "category": "c_2", "score": 0.5},
         {"variant": "v_b", "category": "c_1", "score": 0.5},
         {"variant": "v_b", "category": "c_2", "score": 0.5}]
    assert _code(json.dumps({**_doc(), "cells": dup})) == \
        "bad_duplicate_cells"
    assert _code(json.dumps({**_doc(), "cells": []})) == "empty_cells"
    miss = [{"variant": "v_a", "category": "c_1", "score": 0.5},
            {"variant": "v_a", "category": "c_2", "score": 0.5},
            {"variant": "v_b", "category": "c_1", "score": 0.5}]
    assert _code(json.dumps({**_doc(), "cells": miss})) == "bad_missing_cells"
    for kw in ({"min_mean": -0.1}, {"min_mean": 1.5}):
        try:
            m.run(_text(), **kw)
            assert False, kw
        except m.PaiError as exc:
            assert exc.code == "bad_min_mean"


def test_08_all_codes_reachable():
    seen = set()
    docs = ["{oops", "[1]", json.dumps({**_doc(), "name": " "}),
            json.dumps({**_doc(), "variants": []}),
            json.dumps({**_doc(), "categories": "x"}),
            json.dumps({**_doc(), "cells": {}}),
            json.dumps({**_doc(), "cells": ["nope"]}),
            json.dumps({**_doc(), "cells": []}),
            json.dumps({**_doc(),
                        "cells": [{"variant": "v_a", "category": "c_1",
                                   "score": 0.5},
                                  {"variant": "v_a", "category": "c_2",
                                   "score": 0.5},
                                  {"variant": "v_b", "category": "c_1",
                                   "score": 0.5}]})]
    for d in docs:
        c = _code(d)
        if c:
            seen.add(c)
    try:
        m.run(_text(), min_mean=2.0)
    except m.PaiError as exc:
        seen.add(exc.code)
    assert {"bad_json", "bad_name", "bad_variants", "bad_categories",
            "bad_cells", "bad_cell", "empty_cells", "bad_missing_cells",
            "bad_min_mean"} <= seen


def test_09_determinism():
    a1, s1 = m.run(FIXTURE.read_text())
    a2, s2 = m.run(FIXTURE.read_text())
    assert a1 == a2 and s1 == s2


def test_10_interactive_laws():
    _, html = m.run(FIXTURE.read_text())
    assert html.count("<script") == 1              # exactly one block
    assert "<link" not in html                     # zero external refs
    assert 'src="http' not in html and "href=" not in html
    assert html.count('tabindex="0"') == 9
    assert html.count("data-score=") == 9
    assert 'id="pai-detail"' in html
    assert 'role="status"' in html and 'aria-live="polite"' in html
    assert m.NO_SELECTION in html                  # pre-selection text


def test_11_cell_attribute_law():
    env, html = m.run(FIXTURE.read_text())
    for cell in env["cells"]:
        frag = ('data-variant="%s" data-category="%s" data-score="%s"'
                % (cell["variant"], cell["category"], cell["score"]))
        assert frag in html
        assert (">%s</td>" % cell["score"]) in html   # score as text


def test_12_script_content_law():
    _, html = m.run(FIXTURE.read_text())
    assert 'addEventListener("click"' in html
    assert 'e.key==="Enter"' in html and 'e.key===" "' in html
    assert 'removeAttribute("data-selected")' in html
    assert 'document.getElementById("pai-detail")' in html
    assert 'panel.textContent="variant="' in html


def test_13_rc_laws():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "fx.json"
        p.write_text(FIXTURE.read_text())
        assert m.main([str(p)]) == 0
        assert m.main([str(p), "--min-mean", "0.9"]) == 3
        assert m.main([str(p), "--min-mean", "0.9",
                       "--fail-on-verdict"]) == 4
        bad = Path(td) / "bad.json"
        bad.write_text("{oops")
        assert m.main([str(bad)]) == 2
        assert m.main([str(Path(td) / "missing.json")]) == 2


def test_14_envelope_recompute_law():
    env, html = m.run(FIXTURE.read_text())
    assert env["html_sha256"] == hashlib.sha256(html.encode()).hexdigest()
    assert env["census"]["n_cells"] == len(env["cells"])
    assert env["census"]["n_variants"] == len(env["variant_means"])
    assert env["census"]["n_categories"] == len(env["category_means"])
    best = max(env["variant_means"].items(), key=lambda kv: kv[1])
    assert env["best_variant_mean"] == best[1]


def test_15_escaping_law():
    _, html = m.run(_text(name="a<b>&c\"d"))
    assert "a&lt;b&gt;&amp;c&quot;d" in html
    assert "<b>" not in html


def test_16_cli_flags():
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "matrix.html"
        r = subprocess.run([sys.executable, str(TOOL), str(FIXTURE),
                            "--out", str(out), "--json",
                            "--name", "cli-test-pai", "--min-mean", "0.9"],
                           capture_output=True, text=True)
        assert r.returncode == 3, r.stderr
        env = json.loads(r.stdout)
        assert env["benchmark"] == "cli-test-pai"
        assert env["verdict"] == "FAIL"
        body = out.read_text()
        assert body.startswith("<!DOCTYPE html>")
        assert env["html_sha256"] == hashlib.sha256(
            body.encode()).hexdigest()
        r2 = subprocess.run([sys.executable, str(TOOL), str(FIXTURE)],
                            capture_output=True, text=True)
        assert r2.returncode == 0 and r2.stdout.startswith("<!DOCTYPE html>")


def test_17_cli_and_runner():
    if os.environ.get("PAI_PINS_CHILD") == "1":
        return
    r = subprocess.run([sys.executable, __file__],
                       capture_output=True, text=True,
                       env=dict(os.environ, PAI_PINS_CHILD="1"))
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
