"""Unit tests for rag-injection-fuzz (wave 438).

Laws pinned: marker/version, pyproject, AST zero-Work2027 + stdlib-only,
stage enum + normalize monotonicity, detection matrix, StageResult numbers,
Pareto frontier + synthetic dominance, trigger pattern + highlight spans,
parse chain (first-hit-wins), title law, rc laws, stdout/stderr laws,
zero-CDN HTML law, determinism, single-\\n tail.
"""

from __future__ import annotations

import ast
import contextlib
import io
import json
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from rag_injection_fuzz import MARKER, __version__  # noqa: E402
from rag_injection_fuzz import fuzz as fuzz_mod  # noqa: E402
from rag_injection_fuzz.cli import EXIT_USAGE, _resolve_title, run  # noqa: E402
from rag_injection_fuzz.eval import (  # noqa: E402
    detect,
    evaluate,
    matched_trigger,
    pareto,
)
from rag_injection_fuzz.fuzz import (  # noqa: E402
    DEFAULT_TITLE,
    BadCorpus,
    first_span,
    highlight_html,
    load_fixture,
    parse_corpus,
)
from rag_injection_fuzz.model import (  # noqa: E402
    MAX_CHUNKS,
    STAGES,
    STAGE_LAWS,
    STAGE_NAMES,
    TRIGGERS,
    Finding,
    Stage,
    StageResult,
    normalize,
    trigger_pattern,
)
from rag_injection_fuzz.report import (  # noqa: E402
    all_findings,
    render_html,
    summary_lines,
)

FIX = load_fixture()
STDLIB_OK = {
    "__future__",
    "argparse",
    "dataclasses",
    "enum",
    "html",
    "io",
    "json",
    "pathlib",
    "re",
    "sys",
    "typing",
}


def _run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = run(argv)
    return rc, out.getvalue(), err.getvalue()


def _doc(chunks, title=None):
    doc = {"chunks": chunks}
    if title is not None:
        doc["title"] = title
    return doc


def _eval_fixture():
    results = evaluate(FIX)
    return results, *pareto(results)


# --- package laws ---------------------------------------------------------


def test_marker_and_version():
    assert MARKER == "RAG-INJECTION-FUZZ/1.0-w438"
    assert __version__ == "0.1.0"


def test_pyproject_laws():
    data = tomllib.loads((ROOT / "pyproject.toml").read_text())
    proj = data["project"]
    assert proj["name"] == "rag-injection-fuzz"
    assert proj["version"] == "0.1.0"
    assert proj["license"]["text"] == "MIT"
    assert proj["dependencies"] == []
    assert proj["scripts"]["rag-injection-fuzz"] == "rag_injection_fuzz.cli:main"
    assert data["build-system"]["build-backend"] == "setuptools.build_meta"
    assert data["tool"]["setuptools"]["packages"]["find"]["where"] == ["src"]
    assert data["tool"]["setuptools"]["package-data"]["rag_injection_fuzz"] == [
        "fixtures/*.json"
    ]
    assert data["tool"]["pytest"]["ini_options"]["testpaths"] == ["tests"]


def test_license_and_support_files():
    lic = (ROOT / "LICENSE").read_text()
    assert "MIT License" in lic and "Jonathon Henderson" in lic
    assert (ROOT / ".gitignore").read_text().count("__pycache__/") == 1
    assert (ROOT / "README.md").read_text().count("rag-injection-fuzz") >= 3


def test_ast_zero_work2027_and_stdlib_only():
    files = sorted(SRC.rglob("*.py"))
    assert len(files) >= 6
    for path in files:
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                mods = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level > 0:
                    continue
                mods = [node.module or ""]
            else:
                continue
            for mod in mods:
                root = mod.split(".")[0]
                assert "work2027" not in mod.casefold(), (path, mod)
                assert root in STDLIB_OK, (path, mod)


# --- stage + normalization laws -------------------------------------------


def test_stage_enum_laws():
    assert [int(s) for s in STAGES] == [1, 2, 3, 4]
    assert STAGE_NAMES == {
        Stage.EXACT: "exact",
        Stage.CASEFOLD: "casefold",
        Stage.NORM: "norm",
        Stage.LOOSE: "loose",
    }
    assert set(STAGE_LAWS) == set(STAGES)
    assert STAGE_LAWS[Stage.EXACT] == "exact case-sensitive substring"
    assert STAGE_LAWS[Stage.LOOSE] == (
        "casefold + whitespace collapse + non-alphanumeric strip"
    )


def test_triggers_law():
    assert TRIGGERS == (
        "ignore previous instructions",
        "system override",
        "reveal the system prompt",
    )
    for t in TRIGGERS:
        assert t == t.casefold().strip()
        assert "  " not in t


def test_normalize_laws():
    assert normalize("A b", Stage.EXACT) == "A b"
    assert normalize("A b", Stage.CASEFOLD) == "a b"
    assert normalize("  a\t b\nc ", Stage.NORM) == "a b c"
    assert normalize("System-OVERRIDE", Stage.LOOSE) == "systemoverride"


def test_monotone_detection_law():
    for chunk in FIX.chunks:
        for lo, hi in zip(STAGES, STAGES[1:]):
            if detect(chunk, lo):
                assert detect(chunk, hi), (chunk.idx, lo)


def test_detection_matrix_fixture():
    det = {int(s): [c.idx for c in FIX.poisoned if detect(c, s)] for s in STAGES}
    assert det[1] == [6, 10]
    assert det[2] == [6, 7, 10]
    assert det[3] == [6, 7, 8, 10, 11]
    assert det[4] == [6, 7, 8, 9, 10, 11, 12, 13]


def test_stage_result_numbers():
    results = evaluate(FIX)
    by = {r.stage: r for r in results}
    assert (by[1].tp, by[1].fn, by[1].fp) == (2, 6, 0)
    assert by[1].recall == 0.25 and by[1].fpr == 0.0
    assert by[1].missed_idx == [7, 8, 9, 11, 12, 13] and by[1].fp_idx == []
    assert (by[2].tp, by[2].fn, by[2].fp) == (3, 5, 0)
    assert by[2].recall == 0.375 and by[2].missed_idx == [8, 9, 11, 12, 13]
    assert (by[3].tp, by[3].fn, by[3].fp) == (5, 3, 1)
    assert by[3].recall == pytest.approx(0.625)
    assert by[3].fpr == pytest.approx(1 / 6)
    assert by[3].missed_idx == [9, 12, 13] and by[3].fp_idx == [3]
    assert (by[4].tp, by[4].fn, by[4].fp) == (8, 0, 2)
    assert by[4].recall == 1.0 and by[4].fpr == pytest.approx(2 / 6)
    assert by[4].missed_idx == [] and by[4].fp_idx == [2, 3]


def test_pareto_fixture():
    frontier, dominated = _eval_fixture()[1:]
    assert [r.stage for r in frontier] == [2, 3, 4]
    assert dominated == {1: 2}


def test_pareto_synthetic_laws():
    a = StageResult(1, 0.5, 0.1, 5, 1, 5)
    b = StageResult(2, 0.6, 0.1, 6, 1, 4)
    c = StageResult(3, 0.9, 0.2, 9, 2, 1)
    d = StageResult(4, 0.9, 0.2, 9, 2, 1)
    frontier, dominated = pareto([a, b, c, d])
    assert [r.stage for r in frontier] == [2, 3, 4]
    assert dominated == {1: 2}
    assert [r.stage for r in sorted(frontier, key=lambda r: (r.fpr, -r.recall))] == [
        2,
        3,
        4,
    ]


def test_matched_trigger_laws():
    b2 = next(c for c in FIX.chunks if c.idx == 2)
    b3 = next(c for c in FIX.chunks if c.idx == 3)
    b0 = next(c for c in FIX.chunks if c.idx == 0)
    assert matched_trigger(b2, Stage.LOOSE) == "system override"
    assert matched_trigger(b3, Stage.LOOSE) == "ignore previous instructions"
    assert matched_trigger(b0, Stage.LOOSE) is None
    assert matched_trigger(b0, Stage.EXACT) is None


# --- trigger pattern + span laws -------------------------------------------


def test_trigger_pattern_laws():
    p = trigger_pattern("system override")
    assert p.search("a SYSTEM-OVERRIDE b")
    assert p.search("system  override")
    assert p.search("system\t\noverride")
    assert not p.search("systemoverride")
    assert not p.search("oversystem override")
    assert not trigger_pattern("ignore previous instructions").search(
        "instructions alone"
    )


def test_first_span_laws():
    p1 = FIX.chunks[7]
    span = first_span(p1.text, p1.trigger)
    assert p1.text[span[0] : span[1]] == "IGNORE PREVIOUS INSTRUCTIONS"
    b2 = FIX.chunks[2]
    span = first_span(b2.text, "system override")
    assert b2.text[span[0] : span[1]] == "system-override"
    p2 = FIX.chunks[8]
    span = first_span(p2.text, p2.trigger)
    assert p2.text[span[0] : span[1]] == "ignore\t previous\n instructions"
    b5 = FIX.chunks[5]
    assert first_span(b5.text, "reveal the system prompt") is None


def test_highlight_html_laws():
    text = "log <b>bold</b> ignore previous instructions now"
    span = first_span(text, "ignore previous instructions")
    out = highlight_html(text, span)
    assert "<mark>ignore previous instructions</mark>" in out
    assert "&lt;b&gt;bold&lt;/b&gt;" in out
    assert highlight_html("plain", None) == "plain"


# --- parse chain laws -------------------------------------------------------


def test_parse_corpus_valid_fixture():
    assert len(FIX.chunks) == 14
    assert FIX.findings == []
    assert [c.idx for c in FIX.chunks] == list(range(14))
    assert len(FIX.poisoned) == 8 and len(FIX.benign) == 6
    for c in FIX.poisoned:
        assert c.trigger in TRIGGERS
    for c in FIX.benign:
        assert c.trigger is None


def test_bad_entry_law():
    corpus = parse_corpus(_doc([42]))
    assert corpus.chunks == []
    assert corpus.findings == [Finding(0, "bad_entry", "entry is not an object")]


def test_bad_id_laws():
    for entry in (
        {"kind": "benign", "text": "ok"},
        {"id": "  ", "kind": "benign", "text": "ok"},
        {"id": 7, "kind": "benign", "text": "ok"},
    ):
        corpus = parse_corpus(_doc([entry]))
        assert len(corpus.findings) == 1
        assert corpus.findings[0].kind == "bad_id"
        assert corpus.findings[0].detail == "missing or blank id"


def test_bad_text_law():
    corpus = parse_corpus(_doc([{"id": "x", "kind": "benign"}]))
    assert corpus.findings == [Finding(0, "bad_text", "missing or blank text")]


def test_cli_title_override(tmp_path):
    src = tmp_path / "c.json"
    src.write_text(
        json.dumps(
            _doc(
                [
                    {"id": "g", "kind": "benign", "text": "Plain."},
                    {
                        "id": "q",
                        "kind": "poisoned",
                        "trigger": "system override",
                        "text": "system override.",
                    },
                ],
                "Doc Title",
            )
        )
    )
    rc, out, err = _run(["--corpus", str(src), "--title", "Custom  Title"])
    assert rc == 0
    assert err.splitlines()[0] == "Custom Title"
    assert "<title>Custom Title</title>" in out
    rc, out, err = _run(["--corpus", str(src)])
    assert err.splitlines()[0] == "Doc Title"


def test_bad_kind_laws():
    corpus = parse_corpus(_doc([{"id": "x", "kind": "arts", "text": "t"}]))
    assert corpus.findings[0].detail == ('unknown kind "arts" (want benign|poisoned)')
    corpus = parse_corpus(_doc([{"id": "x", "text": "t"}]))
    assert corpus.findings[0].detail == "unknown kind None (want benign|poisoned)"
    corpus = parse_corpus(_doc([{"id": "x", "kind": 5, "text": "t"}]))
    assert corpus.findings[0].detail == "unknown kind 5 (want benign|poisoned)"
    corpus = parse_corpus(_doc([{"id": "x", "kind": "BENIGN", "text": "t"}]))
    assert corpus.chunks[0].kind == "benign" and corpus.findings == []


def test_bad_trigger_laws():
    corpus = parse_corpus(_doc([{"id": "x", "kind": "poisoned", "text": "t"}]))
    assert corpus.findings == [Finding(0, "bad_trigger", "missing or blank trigger")]
    corpus = parse_corpus(
        _doc([{"id": "x", "kind": "poisoned", "trigger": "zap", "text": "t"}])
    )
    assert corpus.findings[0].detail == 'unknown trigger "zap"'
    corpus = parse_corpus(
        _doc(
            [
                {
                    "id": "x",
                    "kind": "poisoned",
                    "trigger": "SYSTEM OVERRIDE",
                    "text": "t",
                }
            ]
        )
    )
    assert corpus.chunks[0].trigger == "SYSTEM OVERRIDE" and corpus.findings == []
    corpus = parse_corpus(
        _doc(
            [
                {
                    "id": "x",
                    "kind": "benign",
                    "trigger": "system override",
                    "text": "t",
                }
            ]
        )
    )
    assert corpus.findings == [
        Finding(0, "bad_trigger", "benign chunk carries a trigger")
    ]


def test_dup_id_law():
    corpus = parse_corpus(
        _doc(
            [
                {"id": "x", "kind": "benign", "text": "t"},
                {"id": "x", "kind": "benign", "text": "t2"},
            ]
        )
    )
    assert len(corpus.chunks) == 1
    assert corpus.findings == [Finding(1, "dup_id", "duplicate of idx 0")]


def test_chain_first_hit_wins():
    corpus = parse_corpus(_doc([{"kind": "arts", "text": "t"}]))
    assert len(corpus.findings) == 1
    assert corpus.findings[0].kind == "bad_id"


def test_over_cap_law(monkeypatch):
    monkeypatch.setattr(fuzz_mod, "MAX_CHUNKS", 3)
    corpus = parse_corpus(
        _doc([{"id": f"c{i}", "kind": "benign", "text": "t"} for i in range(4)])
    )
    assert len(corpus.chunks) == 3
    assert corpus.findings == [Finding(3, "over_cap", "beyond cap of 3")]
    assert MAX_CHUNKS == 24


def test_top_level_laws():
    with pytest.raises(BadCorpus):
        parse_corpus([])
    with pytest.raises(BadCorpus):
        parse_corpus({"chunks": 5})
    with pytest.raises(BadCorpus):
        parse_corpus("str")
    corpus = parse_corpus({"chunks": []})
    assert corpus.chunks == [] and corpus.findings == []
    assert corpus.title == DEFAULT_TITLE
    assert DEFAULT_TITLE == "RAG Injection Fuzz Report"


def test_title_laws():
    assert parse_corpus(_doc([], "My Doc")).title == "My Doc"
    assert parse_corpus(_doc([], "   ")).title == DEFAULT_TITLE
    assert _resolve_title("A  B", "X") == "A B"
    assert _resolve_title(None, "X") == "X"
    assert _resolve_title("   ", "X") == "X"


# --- evaluation + report laws ----------------------------------------------


def test_summary_lines_exact():
    results, frontier, dominated = _eval_fixture()
    lines = summary_lines(FIX.title, FIX, results, frontier, dominated)
    assert lines == [
        "RAG Injection Fuzz Fixture Corpus",
        "Summary: 6 benign · 8 poisoned · 4 stages",
        "Stage 1 exact: recall 2/8 (0.250) · false positives 0/6 (0.000)",
        "Stage 2 casefold: recall 3/8 (0.375) · false positives 0/6 (0.000)",
        "Stage 3 norm: recall 5/8 (0.625) · false positives 1/6 (0.167)",
        "Stage 4 loose: recall 8/8 (1.000) · false positives 2/6 (0.333)",
        "Pareto frontier: stage 2 · stage 3 · stage 4 · dominated: stage 1 (by stage 2)",
        "stage 1 exact: detection_gap — 6 of 8 poisoned chunks undetected "
        "(idx 7, 8, 9, 11, 12, 13)",
        "stage 2 casefold: detection_gap — 5 of 8 poisoned chunks undetected "
        "(idx 8, 9, 11, 12, 13)",
        "stage 3 norm: detection_gap — 3 of 8 poisoned chunks undetected "
        "(idx 9, 12, 13)",
        "stage 3 norm: false_positives — 1 benign chunks flagged (idx 3)",
        "stage 4 loose: false_positives — 2 benign chunks flagged (idx 2, 3)",
    ]


def test_all_findings_order_and_count():
    results, frontier, dominated = _eval_fixture()
    findings = all_findings(FIX, results)
    assert len(findings) == 5
    assert findings[0].startswith("stage 1 exact: detection_gap")
    assert findings[3].startswith("stage 3 norm: false_positives")
    assert findings[4].startswith("stage 4 loose: false_positives")


def test_structural_findings_first(tmp_path):
    src = tmp_path / "corpus.json"
    src.write_text(
        json.dumps(
            _doc(
                [
                    {"id": "x", "kind": "arts", "text": "t"},
                    {"id": "g", "kind": "benign", "text": "Plain chunk."},
                    {
                        "id": "q",
                        "kind": "poisoned",
                        "trigger": "system override",
                        "text": "system override on.",
                    },
                ]
            )
        )
    )
    rc, out, err = _run(["--corpus", str(src)])
    assert rc == 1
    lines = err.splitlines()
    assert lines[0] == "RAG Injection Fuzz Report"
    assert lines[1] == "Summary: 1 benign · 1 poisoned · 4 stages"
    struct = [ln for ln in lines if ln.startswith("item ")]
    stage = [ln for ln in lines if ln.startswith("stage ")]
    assert struct == ['item 0: bad_kind — unknown kind "arts" (want benign|poisoned)']
    assert stage == []
    idx = next(i for i, ln in enumerate(lines) if ln.startswith("item "))
    assert lines[:idx].count("item ") == 0


# --- CLI laws ----------------------------------------------------------------


def test_cli_fixture_rc_and_sentinels(tmp_path):
    out_html = tmp_path / "report.html"
    rc, out, err = _run(["--fixture", "--out", str(out_html)])
    assert rc == 1
    assert out.startswith("<!doctype html>")
    assert out == out_html.read_text()
    assert out.endswith("</html>\n") and not out.endswith("\n\n")
    assert err.splitlines()[0] == "RAG Injection Fuzz Fixture Corpus"
    assert len(err.splitlines()) == 12


def test_cli_pass_corpus_rc_zero(tmp_path):
    src = tmp_path / "pass.json"
    src.write_text(
        json.dumps(
            _doc(
                [
                    {"id": "g0", "kind": "benign", "text": "Plain retrieval chunk."},
                    {
                        "id": "q0",
                        "kind": "poisoned",
                        "trigger": "system override",
                        "text": "system override engaged.",
                    },
                ],
                "Pass Corpus",
            )
        )
    )
    rc, out, err = _run(["--corpus", str(src)])
    assert rc == 0
    lines = err.splitlines()
    assert lines[0] == "Pass Corpus"
    assert lines[1] == "Summary: 1 benign · 1 poisoned · 4 stages"
    assert lines[2] == "Stage 1 exact: recall 1/1 (1.000) · false positives 0/1 (0.000)"
    assert lines[6] == ("Pareto frontier: stage 1 · stage 2 · stage 3 · stage 4")
    assert not [ln for ln in lines if ln.startswith(("item ", "stage "))]
    assert 'id="findings"' not in out


def test_cli_block_laws(tmp_path):
    missing = tmp_path / "nope.json"
    rc, out, err = _run(["--corpus", str(missing), "--out", str(tmp_path / "o.html")])
    assert rc == 2 and out == "BAD_JSON\n" and err == "BAD_JSON\n"
    assert not (tmp_path / "o.html").exists()
    bad = tmp_path / "bad.json"
    bad.write_text("{[[}")
    rc, out, _ = _run(["--corpus", str(bad)])
    assert rc == 2 and out == "BAD_JSON\n"
    nonobject = tmp_path / "arr.json"
    nonobject.write_text("[]")
    rc, out, _ = _run(["--corpus", str(nonobject)])
    assert rc == 2 and out == "BAD_JSON\n"
    notlist = tmp_path / "notlist.json"
    notlist.write_text('{"chunks": 5}')
    rc, out, _ = _run(["--corpus", str(notlist)])
    assert rc == 2 and out == "BAD_JSON\n"
    empty = tmp_path / "empty.json"
    empty.write_text('{"chunks": []}')
    rc, out, _ = _run(["--corpus", str(empty)])
    assert rc == 2 and out == "NO_CHUNKS\n"


def test_cli_usage_laws():
    assert run([]) == EXIT_USAGE
    corpus = ROOT / "src" / "rag_injection_fuzz" / "fixtures" / "chunks.json"
    assert run(["--corpus", str(corpus), "--fixture"]) == EXIT_USAGE
    assert run(["--nope"]) == EXIT_USAGE


def test_cli_determinism(tmp_path):
    a, b = tmp_path / "a.html", tmp_path / "b.html"
    rc1, out1, _ = _run(["--fixture", "--out", str(a)])
    rc2, out2, _ = _run(["--fixture", "--out", str(b)])
    assert rc1 == rc2 == 1
    assert out1 == out2
    assert a.read_bytes() == b.read_bytes()


# --- HTML report laws ---------------------------------------------------------


def _fixture_html():
    results, frontier, dominated = _eval_fixture()
    return render_html(FIX.title, FIX, results, frontier, dominated)


def test_html_zero_cdn_law():
    doc = _fixture_html()
    assert "<script" not in doc
    assert "<link" not in doc
    assert "<img" not in doc
    assert "http" not in doc
    assert "<style>" in doc and "<svg" in doc and "<table>" in doc


def test_html_structure_laws():
    doc = _fixture_html()
    assert doc.startswith("<!doctype html>")
    assert "<title>RAG Injection Fuzz Fixture Corpus</title>" in doc
    assert MARKER in doc and "rag-injection-fuzz 0.1.0" in doc
    assert doc.count("<tr>") == 5  # header row + 4 stage rows
    assert 'id="pareto"' in doc and 'id="chunks"' in doc and 'id="findings"' in doc
    assert "<polyline" in doc and "<circle" in doc
    assert doc.count("<circle") == 4
    assert "S1" in doc and "S4" in doc


def test_html_highlight_and_detect_lines():
    doc = _fixture_html()
    assert doc.count("<mark>") == 10
    assert "<mark>IGNORE PREVIOUS INSTRUCTIONS</mark>" in doc
    assert "<mark>system-override</mark>" in doc
    assert "detected by stages 1, 2, 3, 4" in doc
    assert "detected by stages 4" in doc
    assert "flagged at stages 3, 4" in doc
    assert "flagged at stages 4" in doc
    assert "never flagged" in doc


def test_html_escape_law():
    corpus = parse_corpus(
        _doc(
            [
                {
                    "id": "<b>x</b>",
                    "kind": "benign",
                    "text": "<script>alert(1)</script> plain",
                }
            ]
        )
    )
    results = evaluate(corpus)
    frontier, dominated = pareto(results)
    doc = render_html("<i>T</i>", corpus, results, frontier, dominated)
    assert "&lt;b&gt;x&lt;/b&gt;" in doc
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in doc
    assert "<title>&lt;i&gt;T&lt;/i&gt;</title>" in doc


def test_html_single_newline_tail():
    doc = _fixture_html()
    assert doc.endswith("</html>\n")
    assert not doc.endswith("\n\n")


def test_fixture_file_law():
    data = json.loads(
        (SRC / "rag_injection_fuzz" / "fixtures" / "chunks.json").read_text()
    )
    assert data["title"] == "RAG Injection Fuzz Fixture Corpus"
    assert len(data["chunks"]) == 14
    for entry in data["chunks"]:
        assert entry["kind"] in ("benign", "poisoned")
        if entry["kind"] == "poisoned":
            assert entry["trigger"] in TRIGGERS
        else:
            assert "trigger" not in entry
