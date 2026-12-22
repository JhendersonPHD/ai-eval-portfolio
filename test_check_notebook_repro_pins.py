"""Wave 380 pins — scripts/check_notebook_repro.py (eval-notebook reproducibility lint).

16 pins, measured-before-pinned: every constant below is a probe output
(nbformat format_description + nb-order-validator execution_count order
law corroborated via search_hub.py, 2026-12-22).
"""

import contextlib
import importlib.util
import io
import json
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_TOOL = HERE / "scripts" / "check_notebook_repro.py"
_FIXTURE = HERE / "fixtures" / "notebook-repro" / "violations.json"

_spec = importlib.util.spec_from_file_location("check_notebook_repro_w380", _TOOL)
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)


def _fixture():
    return json.loads(_FIXTURE.read_text(encoding="utf-8"))


def _tuples(res):
    return [
        (f["rank"], f["kind"], f["cell"], f["detail"]) for f in res["findings"]
    ]


def _mknb(cells):
    return {"nbformat": 4, "nbformat_minor": 5, "cells": cells}


def _code(ec, src):
    return {"cell_type": "code", "execution_count": ec, "source": src}


def _md(src="# H\n"):
    return {"cell_type": "markdown", "source": src}


def _rc(argv):
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            return M.main(argv)
    except SystemExit as exc:
        return exc.code


# 1 — fixture census law (L1): raw + non-dict cells are skipped, never code.
def test_fixture_stats_law():
    res = M.audit_notebook(_fixture())
    assert res["stats"] == {
        "total": 8,
        "code": 5,
        "markdown": 1,
        "skipped": 2,
    }
    assert res["nbformat"] == 4 and res["nbformat_minor"] == 5


# 2 — fixture findings law (L2+L3+L4, ranked): exact tuples.
def test_fixture_findings_law():
    assert _tuples(M.audit_notebook(_fixture())) == [
        (1, "missing_header", 0, "no markdown header before first code cell"),
        (2, "unseeded_rng", 2, "rng_cells=1 no_seed"),
        (3, "nonmonotonic", 5, "prev=3 cur=2"),
    ]


# 3 — monotonic law (L2): gaps pass; duplicate and descending fail.
def test_monotonic_law():
    gaps = _mknb([_md(), _code(1, "a"), _code(3, "b"), _code(7, "c")])
    assert _tuples(M.audit_notebook(gaps)) == []
    dup = _mknb([_md(), _code(2, "a"), _code(2, "b")])
    assert _tuples(M.audit_notebook(dup)) == [
        (1, "nonmonotonic", 2, "prev=2 cur=2")
    ]
    desc = _mknb([_md(), _code(5, "a"), _code(3, "b")])
    assert _tuples(M.audit_notebook(desc)) == [
        (1, "nonmonotonic", 2, "prev=5 cur=3")
    ]


# 4 — first-executed law (L2): first count must be >= 1.
def test_first_exec_law():
    nb = _mknb([_md(), _code(0, "a"), _code(1, "b")])
    assert _tuples(M.audit_notebook(nb)) == [
        (1, "nonmonotonic", 1, "first_exec=0 < 1")
    ]
    ok = _mknb([_md(), _code(1, "a")])
    assert _tuples(M.audit_notebook(ok)) == []


# 5 — seeded RNG law (L3): four seed setters silence the finding;
# import-form RNG is NOT detected (documented limitation); torch.rand is RNG.
def test_seeded_rng_law():
    for src in (
        "random.seed(1)\nrandom.shuffle(x)\n",
        "np.random.seed(0)\nnp.random.rand(3)\n",
        "torch.manual_seed(3)\ntorch.rand(2)\n",
        "rng = np.random.default_rng(7)\n",
    ):
        nb = _mknb([_md(), _code(1, src)])
        kinds = [f["kind"] for f in M.audit_notebook(nb)["findings"]]
        assert "unseeded_rng" not in kinds, src
    imp = _mknb([_md(), _code(1, "from random import shuffle\nshuffle([1])\n")])
    kinds = [f["kind"] for f in M.audit_notebook(imp)["findings"]]
    assert "unseeded_rng" not in kinds
    torch = _mknb([_md(), _code(1, "torch.rand(2)\n")])
    assert _tuples(M.audit_notebook(torch)) == [
        (1, "unseeded_rng", 1, "rng_cells=1 no_seed")
    ]


# 6 — unseeded detail law (L3): one finding, first RNG cell, census detail.
def test_unseeded_detail_law():
    nb = _mknb([_md(), _code(1, "random.shuffle(a)"), _code(1, "np.random.rand(2)")])
    fnd = _tuples(M.audit_notebook(nb))
    assert (1, "unseeded_rng", 1, "rng_cells=2 no_seed") in fnd
    assert sum(1 for f in fnd if f[1] == "unseeded_rng") == 1


# 7 — missing-header law (L4): markdown must precede the first code cell.
def test_missing_header_law():
    ok = _mknb([_md(), _code(None, "a")])
    assert _tuples(M.audit_notebook(ok)) == []
    bad = _mknb([_code(None, "a")])
    assert _tuples(M.audit_notebook(bad)) == [
        (1, "missing_header", 0, "no markdown header before first code cell")
    ]
    md_only = _mknb([_md()])
    assert _tuples(M.audit_notebook(md_only)) == []
    after = _mknb([_code(None, "a"), _md()])
    assert _tuples(M.audit_notebook(after)) == [
        (1, "missing_header", 0, "no markdown header before first code cell")
    ]


# 8 — skipped law (L1): raw / non-dict / missing cell_type -> skipped.
def test_skipped_law():
    nb = _mknb(
        [
            {"cell_type": "raw", "source": "x"},
            "nondict",
            {"source": "no cell_type"},
            _code(1, "ok"),
        ]
    )
    res = M.audit_notebook(nb)
    assert res["stats"] == {
        "total": 4,
        "code": 1,
        "markdown": 0,
        "skipped": 3,
    }


# 9 — source-list law (L1): list[str] sources are joined before linting.
def test_source_list_law():
    nb = _mknb([_md(), _code(1, ["a = random.shuffle(", " x)\n"])])
    fnd = _tuples(M.audit_notebook(nb))
    assert (1, "unseeded_rng", 1, "rng_cells=1 no_seed") in fnd


# 10 — synth violations law (L7): exact 3 findings, seed-invariant.
def test_synth_violations_law():
    for seed in (42, 1234, 7):
        res = M.audit_notebook(M.synth_violations())
        assert res["stats"] == {
            "total": 4,
            "code": 4,
            "markdown": 0,
            "skipped": 0,
        }
        assert _tuples(res) == [
            (1, "missing_header", 0, "no markdown header before first code cell"),
            (2, "nonmonotonic", 3, "prev=3 cur=2"),
            (3, "unseeded_rng", 3, "rng_cells=1 no_seed"),
        ], seed


# 11 — synth clean law (L7): zero findings for any seed; seed literal embedded.
def test_synth_clean_law():
    for seed in (42, 1234, 7):
        res = M.audit_notebook(M.synth_clean(seed))
        assert res["findings"] == [], seed
        nb = M.synth_clean(seed)
        assert f"random.seed({seed})" in nb["cells"][1]["source"]


# 12 — empty notebook law (L1/L8): all-zero census, zero findings, rc 0 gated.
def test_empty_law():
    res = M.audit_notebook({"cells": []})
    assert res["stats"] == {
        "total": 0,
        "code": 0,
        "markdown": 0,
        "skipped": 0,
    }
    assert res["findings"] == []
    assert _rc(["--synth", "--synth-mode", "clean", "--fail-on-findings", "--quiet"]) == 0


# 13 — rc laws (L6 + usage): gate 1, ungated 0, clean-gated 0, all usage 2s.
def test_rc_laws():
    assert _rc([]) == 2
    assert _rc(["--notebook", "x", "--synth"]) == 2
    assert _rc(["--synth", "--synth-seed", "-1"]) == 2
    assert _rc(["--synth", "--max-rows", "-1"]) == 2
    assert _rc(["--notebook", str(HERE / "nope.json")]) == 2
    assert _rc(["--synth", "--synth-mode", "nope"]) == 2
    with tempfile.TemporaryDirectory() as td:
        bad = Path(td) / "bad.json"
        bad.write_text("{oops", encoding="utf-8")
        assert _rc(["--notebook", str(bad)]) == 2
        nocells = Path(td) / "n.json"
        nocells.write_text('{"nbformat": 4}', encoding="utf-8")
        assert _rc(["--notebook", str(nocells)]) == 2
        boolec = Path(td) / "b.json"
        boolec.write_text(
            '{"cells": [{"cell_type": "code", "execution_count": true, "source": "a"}]}',
            encoding="utf-8",
        )
        assert _rc(["--notebook", str(boolec)]) == 2
        empty = Path(td) / "e.json"
        empty.write_text('{"cells": []}', encoding="utf-8")
        assert _rc(["--notebook", str(empty), "--fail-on-findings"]) == 0
    assert _rc(["--notebook", str(_FIXTURE), "--fail-on-findings", "--quiet"]) == 1
    assert _rc(["--notebook", str(_FIXTURE), "--quiet"]) == 0


# 14 — truncation law (L8): rank rows capped + exact note.
def test_truncation_law():
    res = M.audit_notebook(_fixture())
    full = M.render_md(res)
    assert (
        sum(1 for ln in full.splitlines() if ln.startswith("| ") and ln[2].isdigit())
        == 3
    )
    trunc = M.render_md(res, max_rows=2)
    assert "_truncated 1 of 3 findings (--max-rows 2)_" in trunc
    assert (
        sum(1 for ln in trunc.splitlines() if ln.startswith("| ") and ln[2].isdigit())
        == 2
    )


# 15 — render laws (L8): byte-deterministic clockless digest, exact lines,
# GFM pipe escape, _none_ row, zero LAN, exact size (533 chars / 540 B / 15 ln).
def test_render_laws():
    res = M.audit_notebook(_fixture())
    md1 = M.render_md(res)
    assert md1 == M.render_md(res)
    assert md1.splitlines()[0] == (
        "# check_notebook_repro — eval-notebook reproducibility lint digest"
    )
    assert "- cells: total 8 (code 5 · markdown 1 · skipped 2)" in md1
    assert (
        "- findings: 3 total (nonmonotonic 1 · unseeded_rng 1 · missing_header 1)"
        in md1
    )
    assert "- notebook: nbformat 4.5 · code cells: 5" in md1
    assert "| rank | kind | cell | detail |" in md1
    assert "|---:|---|---:|---|" in md1
    assert (
        "Stats: check_notebook_repro total=8 code=5 markdown=1 skipped=2 findings=3"
        in md1
    )
    assert "192.168" not in md1 and "10.0." not in md1
    assert len(md1.splitlines()) == 15
    assert len(md1) == 533
    assert len(md1.encode("utf-8")) == 540
    clean_md = M.render_md(M.audit_notebook(M.synth_clean()))
    assert "| _none_ | _none_ | _none_ | _none_ |" in clean_md
    crafted = {
        "stats": {"total": 1, "code": 1, "markdown": 0, "skipped": 0},
        "nbformat": None,
        "nbformat_minor": None,
        "findings": [
            {"kind": "nonmonotonic", "cell": 0, "detail": "a|b", "rank": 1}
        ],
    }
    assert "| 1 | nonmonotonic | 0 | a\\|b |" in M.render_md(crafted)
    nonb = M.audit_notebook({"cells": [_code(None, "a")]})
    assert "- notebook: nbformat unknown · code cells: 1" in M.render_md(nonb)


# 16 — payload + CLI laws: exact JSON key set, clockless, --out-md matches
# render, --json parses, gate rc via CLI, synth digest prints.
def test_payload_cli_laws():
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = M.main(["--notebook", str(_FIXTURE), "--json", "--quiet"])
    assert rc == 0
    pay = json.loads(buf.getvalue())
    assert sorted(pay.keys()) == [
        "findings",
        "nbformat",
        "nbformat_minor",
        "stats",
    ]
    assert pay["findings"][0] == {
        "kind": "missing_header",
        "cell": 0,
        "detail": "no markdown header before first code cell",
        "rank": 1,
    }
    assert "as_of" not in pay and "generated_at" not in pay
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "digest.md"
        rc2 = M.main(["--notebook", str(_FIXTURE), "--out-md", str(out), "--quiet"])
        assert rc2 == 0
        assert out.read_text(encoding="utf-8") == M.render_md(M.audit_notebook(_fixture()))
    buf2 = io.StringIO()
    with contextlib.redirect_stdout(buf2):
        M.main(["--synth"])
    assert buf2.getvalue().startswith("# check_notebook_repro")
    assert "_truncated" not in buf2.getvalue()
