"""Wave 105 pins — tools/citation_grounding_report.py.

Behavioural laws only: spec validation, span classification, coverage maths,
status transitions, USR, union coverage, repeat counting, Markdown escaping,
determinism, rc codes and the CLI's write/no-write behaviour.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import citation_grounding_report as cg  # noqa: E402

TOOL = Path(__file__).resolve().parent / "citation_grounding_report.py"
EXAMPLE = Path(__file__).resolve().parent / "citation_grounding_example.json"


def spec(sources=None, claims=None, title="T", schema=cg.SCHEMA):
    return {
        "schema": schema,
        "title": title,
        "sources": sources if sources is not None else [
            {"id": "S1", "text": "alpha beta gamma delta"},
        ],
        "claims": claims if claims is not None else [
            {"id": "C1", "sentence": "alpha beta",
             "citations": [{"source_id": "S1", "start": 0, "end": 10}]},
        ],
    }


def build(doc, title=None):
    return cg.build_report(doc, title)


def one_claim_env(doc):
    md, env = build(doc)
    assert md is not None, env["violations"]
    return md, env


# ------------------------------------------------------------- clean render


def test_example_renders_clean():
    md, env = build(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    assert env["rc"] == 0 and env["findings"] == []
    assert md is not None
    assert env["summary"]["supported"] == 5
    assert env["summary"]["unsupported"] == 0
    assert env["summary"]["usr_pct"] == 0.0
    assert env["summary"]["mean_sentence_coverage_pct"] == 100.0
    # every example citation reproduces its span byte-for-byte
    assert env["n_valid_citations"] == env["n_citations"] == 5


def test_clean_spec_renders_and_reports_rc_zero():
    md, env = one_claim_env(spec())
    assert env["rc"] == 0
    assert env["claims"][0]["status"] == cg.STATUS_SUPPORTED
    assert env["claims"][0]["coverage_pct"] == 100.0
    assert "## Findings" in md and "_none —" in md


def test_envelope_carries_no_clock_or_rng():
    _md, env = one_claim_env(spec())
    blob = json.dumps(env).lower()
    for banned in ("generated_at", "timestamp", "hostname", "uuid", "now"):
        assert banned not in blob


# ------------------------------------------------------------ spec violations


@pytest.mark.parametrize("doc", [
    {},
    [],
    "string",
    None,
    7,
])
def test_non_object_or_schema_mismatch_is_fatal(doc):
    md, env = build(doc)
    assert md is None and env["rc"] == 2
    assert any(v["kind"] == "schema" for v in env["violations"])


def test_wrong_schema_string_is_fatal():
    md, env = build(spec(schema="l3-portfolio/other/v9"))
    assert md is None and env["rc"] == 2


def test_missing_title_is_fatal_but_cli_override_rescues():
    doc = spec()
    del doc["title"]
    md, env = build(doc)
    assert md is None and any(v["kind"] == "title" for v in env["violations"])
    md2, env2 = build(doc, title="From the flag")
    assert md2 is not None and env2["title"] == "From the flag"


def test_blank_title_is_fatal():
    md, env = build(spec(title="   "))
    assert md is None and env["rc"] == 2


def test_sources_must_be_a_nonempty_list():
    for bad in ([], "S1", None, {}):
        md, env = build(spec(sources=bad if isinstance(bad, list) else None)
                        if bad == [] else {**spec(), "sources": bad})
        assert md is None
        assert any(v["kind"] == "sources" for v in env["violations"])


def test_source_must_be_an_object_with_id_and_text():
    doc = {**spec(), "sources": ["S1", {"id": "S2"}, {"text": "x"},
                                      {"id": " ", "text": "y"},
                                      {"id": "S3", "text": "  "}]}
    md, env = build(doc)
    assert md is None
    kinds = {v["kind"] for v in env["violations"]}
    assert {"source", "source_id", "source_text"} <= kinds


def test_duplicate_source_id_is_fatal_not_first_wins():
    doc = {**spec(), "sources": [{"id": "S1", "text": "alpha"},
                                 {"id": "S1", "text": "beta"}]}
    md, env = build(doc)
    assert md is None
    assert any(v["kind"] == "duplicate_source_id" for v in env["violations"])


def test_source_url_must_be_a_string_when_present():
    doc = {**spec(), "sources": [{"id": "S1", "text": "alpha beta",
                                  "url": 7}]}
    md, env = build(doc)
    assert md is None
    assert any(v["kind"] == "source_url" for v in env["violations"])
    doc2 = {**spec(), "sources": [{"id": "S1", "text": "alpha beta",
                                   "url": "https://example.org"}]}
    md2, env2 = one_claim_env(doc2)
    assert env2["rc"] == 0


def test_claims_must_be_a_nonempty_list_of_objects():
    for bad in ([], "C1", None):
        md, env = build({**spec(), "claims": bad})
        assert md is None
        assert any(v["kind"] == "claims" for v in env["violations"])
    md, env = build({**spec(), "claims": ["C1"]})
    assert md is None
    assert any(v["kind"] == "claim" for v in env["violations"])


def test_duplicate_claim_id_is_fatal():
    doc = {**spec(), "claims": [{"id": "C1", "sentence": "alpha"},
                                {"id": "C1", "sentence": "beta"}]}
    md, env = build(doc)
    assert md is None
    assert any(v["kind"] == "duplicate_claim_id" for v in env["violations"])


def test_blank_sentence_is_fatal():
    doc = {**spec(), "claims": [{"id": "C1", "sentence": "  ",
                                 "citations": []}]}
    md, env = build(doc)
    assert md is None
    assert any(v["kind"] == "sentence" for v in env["violations"])


def test_citations_must_be_a_list():
    doc = {**spec(), "claims": [{"id": "C1", "sentence": "alpha",
                                 "citations": "S1"}]}
    md, env = build(doc)
    assert md is None
    assert any(v["kind"] == "citations" for v in env["violations"])


def test_violations_win_over_findings():
    doc = {**spec(), "claims": [{"id": "C1", "sentence": "alpha",
                                 "citations": [{"source_id": "GHOST",
                                                "start": 0, "end": 1}]}]}
    doc["sources"] = []
    md, env = build(doc)
    assert md is None and env["rc"] == 2
    assert "findings" not in env


# ------------------------------------------------------------ span classification


def _env_with_citation(cit):
    doc = spec(claims=[{"id": "C1", "sentence": "alpha beta",
                        "citations": [cit]}])
    md, env = one_claim_env(doc)
    return md, env


def span_kinds(env):
    """Span-classification findings only (sentence findings are separate)."""
    return [f["kind"] for f in env["findings"]
            if f["kind"].startswith("span_")]


def test_unknown_source_is_a_finding_not_a_crash():
    md, env = _env_with_citation({"source_id": "GHOST", "start": 0, "end": 5})
    kinds = span_kinds(env)
    assert kinds == ["span_unknown_source"]
    assert env["rc"] == 1
    assert env["n_broken_citations"] == 1 and env["n_valid_citations"] == 0
    assert env["claims"][0]["status"] == cg.STATUS_UNSUPPORTED
    assert "GHOST" in md


def test_missing_source_id_is_unknown_source():
    _md, env = _env_with_citation({"start": 0, "end": 5})
    assert span_kinds(env) == ["span_unknown_source"]


@pytest.mark.parametrize("cit", [
    {"source_id": "S1", "start": 0.0, "end": 5},
    {"source_id": "S1", "start": 0, "end": 5.5},
    {"source_id": "S1", "start": "0", "end": 5},
    {"source_id": "S1", "start": True, "end": 5},
    {"source_id": "S1", "start": 0},
    {"source_id": "S1", "end": 5},
])
def test_non_integer_indices_are_one_finding_each(cit):
    _md, env = _env_with_citation(cit)
    assert span_kinds(env) == ["span_not_integer"]
    assert env["claims"][0]["n_broken_citations"] == 1


def test_bool_is_not_an_int_even_though_python_says_so():
    _md, env = _env_with_citation({"source_id": "S1", "start": False, "end": True})
    assert span_kinds(env) == ["span_not_integer"]


@pytest.mark.parametrize("start,end,kind", [
    (-1, 5, "span_negative_index"),
    (0, -3, "span_negative_index"),
    (5, 5, "span_inverted"),
    (7, 3, "span_inverted"),
    (0, 99, "span_out_of_range"),
    (18, 25, "span_out_of_range"),
])
def test_broken_index_kinds_are_distinct_and_precedenced(start, end, kind):
    _md, env = _env_with_citation({"source_id": "S1", "start": start,
                                   "end": end})
    kinds = span_kinds(env)
    assert kinds == [kind]
    # a negative index is reported as negative, never as inverted/out-of-range
    assert env["n_broken_citations"] == 1


def test_first_failure_blames_once():
    _md, env = _env_with_citation({"source_id": "GHOST", "start": -1, "end": 99,
                                   "quote": "nope"})
    assert len(span_kinds(env)) == 1
    assert span_kinds(env)[0] == "span_unknown_source"


def test_whitespace_only_span_is_empty_text():
    doc = {**spec(), "sources": [{"id": "S1", "text": "alpha    beta"}]}
    md, env = one_claim_env({**doc, "claims": [
        {"id": "C1", "sentence": "alpha beta",
         "citations": [{"source_id": "S1", "start": 5, "end": 9}]}]})
    assert span_kinds(env) == ["span_empty_text"]
    assert md is not None


def test_quote_must_reproduce_the_span_byte_for_byte():
    _md, env = _env_with_citation({"source_id": "S1", "start": 0, "end": 5,
                                   "quote": "Alpha"})
    assert span_kinds(env) == ["span_quote_mismatch"]
    _md2, env2 = _env_with_citation({"source_id": "S1", "start": 0, "end": 5,
                                     "quote": "alpha"})
    assert span_kinds(env2) == []
    assert env2["claims"][0]["status"] == cg.STATUS_PARTIAL
    _md3, env3 = _env_with_citation({"source_id": "S1", "start": 0, "end": 5,
                                     "quote": 7})
    assert span_kinds(env3) == ["span_quote_not_string"]


def test_citation_must_be_an_object():
    _md, env = _env_with_citation("S1:0-5")
    assert span_kinds(env) == ["span_not_object"]


def test_broken_citation_still_renders_a_report():
    md, env = _env_with_citation({"source_id": "S1", "start": 0, "end": 99})
    assert md is not None and env["rc"] == 1
    assert "## Findings" in md and "span_out_of_range" in md
    assert env["claims"][0]["status"] == cg.STATUS_UNSUPPORTED


# --------------------------------------------------------------- coverage maths


def test_partial_coverage_is_reported_with_exact_counts():
    doc = spec(claims=[{"id": "C1", "sentence": "alpha zeta beta",
                        "citations": [{"source_id": "S1", "start": 0,
                                       "end": 10}]}])
    md, env = one_claim_env(doc)
    row = env["claims"][0]
    assert row["total_tokens"] == 3 and row["supported_tokens"] == 2
    assert row["coverage_pct"] == 66.67
    assert row["status"] == cg.STATUS_PARTIAL


def test_unsupported_when_a_valid_citation_covers_no_token():
    doc = spec(claims=[{"id": "C1", "sentence": "omega psi",
                        "citations": [{"source_id": "S1", "start": 0,
                                       "end": 5}]}])
    _md, env = one_claim_env(doc)
    row = env["claims"][0]
    assert row["coverage_pct"] == 0.0 and row["n_valid_citations"] == 1
    assert row["status"] == cg.STATUS_UNSUPPORTED
    assert env["summary"]["usr_pct"] == 100.0


def test_uncited_claim_is_unsupported_and_counts_toward_usr():
    doc = spec(claims=[
        {"id": "C1", "sentence": "alpha beta",
         "citations": [{"source_id": "S1", "start": 0, "end": 10}]},
        {"id": "C2", "sentence": "gamma delta"},
    ])
    md, env = one_claim_env(doc)
    assert env["summary"] == {"supported": 1, "partial": 0, "unsupported": 1,
                              "usr_pct": 50.0,
                              "mean_sentence_coverage_pct": 50.0,
                              "corpus_coverage_pct": 45.45}
    assert [f["kind"] for f in env["findings"]] == ["unsupported_sentence"]
    assert env["rc"] == 1


def test_unsupported_finding_names_the_claim_and_reason():
    doc = spec(claims=[{"id": "nope", "sentence": "alpha", "citations": []}])
    md, env = one_claim_env(doc)
    f = env["findings"][0]
    assert f["kind"] == "unsupported_sentence"
    assert "nope" in f["detail"] and "zero" in f["detail"]
    assert "nope" in md


def test_coverage_rounding_is_half_even_two_dp():
    assert cg.pct(1, 3) == 33.33
    assert cg.pct(2, 3) == 66.67
    assert cg.pct(0, 5) == 0.0
    assert cg.pct(5, 5) == 100.0
    assert cg.pct(1, 0) == 0.0
    assert cg.pct(0, 0) == 0.0


def test_tokeniser_law_apostrophes_digits_case_punctuation():
    assert cg.tokens("Don't SHIP 42 v2.1!") == ["don't", "ship", "42", "v2", "1"]
    assert cg.tokens("") == []


def test_zero_token_sentence_is_unsupported_not_a_division_error():
    doc = spec(claims=[{"id": "C1", "sentence": "!!! ...",
                        "citations": [{"source_id": "S1", "start": 0,
                                       "end": 5}]}])
    md, env = one_claim_env(doc)
    row = env["claims"][0]
    assert row["total_tokens"] == 0 and row["status"] == cg.STATUS_UNSUPPORTED
    assert md is not None


def test_repeated_claim_token_counts_per_occurrence():
    doc = spec(claims=[{"id": "C1", "sentence": "alpha alpha beta",
                        "citations": [{"source_id": "S1", "start": 0,
                                       "end": 10}]}])
    _md, env = one_claim_env(doc)
    row = env["claims"][0]
    assert row["total_tokens"] == 3 and row["supported_tokens"] == 3
    assert row["coverage_pct"] == 100.0


# ------------------------------------------------------------- union coverage


@pytest.mark.parametrize("spans,expected", [
    ([], 0),
    ([(0, 4)], 4),
    ([(0, 4), (2, 6)], 6),          # overlap counted once
    ([(0, 4), (4, 8)], 8),          # adjacent counted once
    ([(2, 6), (0, 4)], 6),          # order independent
    ([(0, 10), (3, 5)], 10),        # nested
    ([(0, 3), (7, 9)], 5),          # disjoint sums
])
def test_union_chars_law(spans, expected):
    assert cg.union_chars(spans) == expected


def test_overlapping_citations_cover_each_character_once():
    doc = {**spec(), "sources": [{"id": "S1", "text": "aaaa bbbb cccc"}],
           "claims": [{"id": "C1", "sentence": "aaaa bbbb",
                       "citations": [{"source_id": "S1", "start": 0, "end": 5},
                                     {"source_id": "S1", "start": 3, "end": 9}]}]}
    md, env = one_claim_env(doc)
    src = env["sources"][0]
    assert src["covered_chars"] == 9 and src["chars"] == 14
    assert src["coverage_pct"] == 64.29
    assert env["summary"]["corpus_coverage_pct"] == 64.29
    assert src["claims_citing"] == 1


def test_repeat_citation_is_counted_once_and_reported():
    doc = {**spec(), "claims": [{"id": "C1", "sentence": "alpha beta",
                                 "citations": [
                                     {"source_id": "S1", "start": 0, "end": 5},
                                     {"source_id": "S1", "start": 0, "end": 5}]}]}
    md, env = one_claim_env(doc)
    assert env["n_repeat_citations"] == 1
    assert env["sources"][0]["covered_chars"] == 5
    assert "repeat citations" in md


def test_claims_citing_counts_distinct_claims():
    doc = {**spec(), "claims": [
        {"id": "C1", "sentence": "alpha",
         "citations": [{"source_id": "S1", "start": 0, "end": 5}]},
        {"id": "C2", "sentence": "beta",
         "citations": [{"source_id": "S1", "start": 6, "end": 10}]},
    ]}
    md, env = one_claim_env(doc)
    assert env["sources"][0]["claims_citing"] == 2
    assert env["sources"][0]["covered_chars"] == 9


def test_corpus_coverage_is_weighted_by_source_length():
    doc = {**spec(),
           "sources": [{"id": "S1", "text": "aaaa"},
                       {"id": "S2", "text": "bbbb cccc dddd"}],
           "claims": [
               {"id": "C1", "sentence": "aaaa",
                "citations": [{"source_id": "S1", "start": 0, "end": 4}]},
               {"id": "C2", "sentence": "bbbb",
                "citations": [{"source_id": "S2", "start": 0, "end": 4}]},
           ]}
    md, env = one_claim_env(doc)
    assert env["summary"]["corpus_coverage_pct"] == 44.44  # 8 / 18 chars


# ------------------------------------------------------------- markdown law


def test_markdown_table_cells_escape_pipes_and_newlines():
    doc = {**spec(),
           "sources": [{"id": "S|1", "text": "alpha beta\ngamma"}],
           "claims": [{"id": "C|1", "sentence": "alpha beta",
                       "citations": [{"source_id": "S|1", "start": 0,
                                      "end": 5}]}]}
    md, env = one_claim_env(doc)
    assert "S\\|1" in md and "C\\|1" in md
    for line in md.splitlines():
        if line.startswith("|"):
            body = line.replace("\\|", "")
            assert body.count("|") >= 2


def test_findings_table_lists_every_finding_in_input_order():
    doc = {**spec(), "claims": [
        {"id": "C1", "sentence": "alpha",
         "citations": [{"source_id": "S1", "start": 0, "end": 99}]},
        {"id": "C2", "sentence": "beta"},
    ]}
    md, env = one_claim_env(doc)
    rows = [ln for ln in md.splitlines()
            if ln.startswith("| `span_") or ln.startswith("| `unsupported")]
    assert len(rows) == len(env["findings"]) == 3
    assert env["findings"] == sorted(env["findings"],
                                     key=lambda f: (f["kind"], f["where"],
                                                    f["detail"]))


def test_claims_and_sources_tables_have_one_row_per_entry():
    md, env = one_claim_env(spec())
    claim_rows = [ln for ln in md.splitlines() if ln.startswith("| `C")]
    source_rows = [ln for ln in md.splitlines() if ln.startswith("| `S")]
    assert len(claim_rows) == env["n_claims"] == 1
    assert len(source_rows) == env["n_sources"] == 1


def test_method_footer_discloses_the_lexical_limit():
    md, _env = one_claim_env(spec())
    assert "## Method (the honest limits)" in md
    assert "LEXICAL" in md and "not entailment" in md


def test_determinism_same_input_same_bytes():
    doc = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    a = build(doc)[0]
    b = build(doc)[0]
    assert a == b
    assert cg.render_markdown(build(doc)[1]) == a


def test_input_order_is_never_sorted():
    doc = spec(claims=[
        {"id": "Z", "sentence": "delta",
         "citations": [{"source_id": "S1", "start": 17, "end": 22}]},
        {"id": "A", "sentence": "alpha",
         "citations": [{"source_id": "S1", "start": 0, "end": 5}]},
    ])
    md, env = one_claim_env(doc)
    assert [r["id"] for r in env["claims"]] == ["Z", "A"]
    assert md.index("`Z`") < md.index("`A`")


# ------------------------------------------------------------------ the CLI


def test_cli_writes_report_and_envelope_and_returns_rc():
    out = Path("/tmp/cgr-cli-clean")
    rc = cg.main([str(EXAMPLE), "--out", str(out)])
    assert rc == 0
    assert (out / cg.MD_NAME).exists() and (out / cg.JSON_NAME).exists()
    env = json.loads((out / cg.JSON_NAME).read_text(encoding="utf-8"))
    assert env["rc"] == 0 and env["n_claims"] == 5
    assert env["input"] == "tools/citation_grounding_example.json"


def test_cli_returns_one_and_still_writes_when_findings_exist(tmp_path):
    bad = spec(claims=[{"id": "C1", "sentence": "alpha", "citations": []}])
    src = tmp_path / "bad.json"
    src.write_text(json.dumps(bad), encoding="utf-8")
    out = tmp_path / "out"
    assert cg.main([str(src), "--out", str(out)]) == 1
    assert (out / cg.MD_NAME).exists()


def test_cli_returns_two_and_writes_nothing_for_an_unusable_spec(tmp_path):
    bad = spec(schema="nope")
    src = tmp_path / "bad.json"
    src.write_text(json.dumps(bad), encoding="utf-8")
    out = tmp_path / "out"
    assert cg.main([str(src), "--out", str(out)]) == 2
    assert not out.exists()


def test_cli_returns_one_for_an_unreadable_input(tmp_path):
    missing = tmp_path / "ghost.json"
    assert cg.main([str(missing), "--out", str(tmp_path / "o")]) == 1
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    assert cg.main([str(broken), "--out", str(tmp_path / "o")]) == 1


def test_cli_json_flag_prints_the_envelope(capsys, tmp_path):
    out = tmp_path / "out"
    cg.main([str(EXAMPLE), "--out", str(out), "--json"])
    printed = capsys.readouterr().out
    env = json.loads(printed)
    assert env["schema"] == cg.SCHEMA and env["rc"] == 0


def test_cli_title_override_lands_in_the_report(tmp_path, capsys):
    out = tmp_path / "out"
    doc = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    src = tmp_path / "spec.json"
    src.write_text(json.dumps(doc), encoding="utf-8")
    cg.main([str(src), "--out", str(out), "--title", "Owner review copy"])
    md = (out / cg.MD_NAME).read_text(encoding="utf-8")
    assert md.startswith("# Owner review copy")


def test_cli_is_executable_and_runs_as_a_script():
    proc = subprocess.run(
        [sys.executable, str(TOOL), str(EXAMPLE), "--out",
         "/tmp/cgr-subprocess", "--json"],
        capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    env = json.loads(proc.stdout)
    assert env["rc"] == 0


def test_relocatable_is_none_outside_the_repo(tmp_path):
    assert cg.relocatable(tmp_path / "x.json") is None
    assert cg.relocatable(EXAMPLE) == "tools/citation_grounding_example.json"
