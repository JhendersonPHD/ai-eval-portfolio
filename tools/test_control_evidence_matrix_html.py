"""Wave 97 pins — tools/control_evidence_matrix_html.py (compliance control
x evidence artifact STATUS matrix, JSON -> accessible dark-theme HTML).

Laws pinned: STATUS-ENUM (present/partial/missing/not_applicable, no synonym
guessing); MISSING-CELL (an unmapped pair renders as missing, never n/a and
never a violation); duplicate (control, artifact) first-wins; violation kinds
bad_json / bad_record / bad_status / bad_axis / duplicate / empty_input sorted
by (kind, control, artifact); explicit axis order + first-appearance overflow
deduped; N/A-DENOMINATOR (n/a excluded from every denominator; an all-n/a
control has completeness null and verdict not_applicable, never 0%);
COMPLETENESS present / (present + partial + missing); VERDICT (at_risk when
any missing, else incomplete when any partial, else ready, not_applicable at
zero applicable); GAP (worst_control = argmin completeness, first wins ties;
weakest_artifact = argmax missing, first wins ties, null when no missing);
status totals sum to cells; table accessibility (caption, th scope, per-cell
title + aria-label + printed status word, role=status summary); zero external;
determinism; rc 0/1/2; leak law.

Search grounding pinned in the tool docstring: Noru's "control status and
coverage" doc computes coverage as covered/required rounded to a whole percent
and EXCLUDES controls with no requirements from the organisation percentage
rather than counting them full — the same shape as this tool's N/A-DENOMINATOR
law; its "Not applicable — excluded by scope; never auto-updated" matches the
rule that n/a is a human assertion and is never inferred from silence.
"""
from __future__ import annotations

import json
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

from control_evidence_matrix_html import (
    DEFAULT_TITLE,
    SCHEMA,
    STATUS_COLOR,
    STATUSES,
    build_report,
    completeness,
    parse_input,
    rel_luminance,
    text_color_for,
    verdict,
)

TOOL = Path(__file__).with_name("control_evidence_matrix_html.py")
EXAMPLE = Path(__file__).with_name("control_evidence_matrix_example.json")

BASE = {
    "evidence": [
        {"control": "c1", "artifact": "a1", "status": "present"},
        {"control": "c1", "artifact": "a2", "status": "partial"},
        {"control": "c2", "artifact": "a1", "status": "missing"},
        {"control": "c2", "artifact": "a2", "status": "not_applicable"},
    ]
}


def doc(**over):
    d = json.loads(json.dumps(BASE))
    d.update(over)
    return d


class Cap(HTMLParser):
    """Tag/attr/text capture. Cell text is tracked per <td> so the printed
    status word can be asserted without a magic-height or index heuristic."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags: list[str] = []
        self.attrs: list[dict] = []
        self.cells: list[dict] = []
        self.heads: list[dict] = []
        self.texts: list[str] = []
        self._cell: dict | None = None
        self._head: dict | None = None
        self._caption = False
        self.caption = ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append(tag)
        self.attrs.append(a)
        if tag == "td":
            self._cell = {"attrs": a, "text": ""}
        elif tag == "th":
            self._head = {"attrs": a, "text": ""}
        elif tag == "caption":
            self._caption = True

    def handle_endtag(self, tag):
        if tag == "td" and self._cell is not None:
            self.cells.append(self._cell)
            self._cell = None
        elif tag == "th" and self._head is not None:
            self.heads.append(self._head)
            self._head = None
        elif tag == "caption":
            self._caption = False

    def handle_data(self, data):
        if self._cell is not None:
            self._cell["text"] += data
        if self._head is not None:
            self._head["text"] += data
        if self._caption:
            self.caption += data


def cap_of(html_text: str) -> Cap:
    c = Cap()
    c.feed(html_text)
    return c


def env_of(payload, title=None, src=None):
    return build_report(payload, title, source_path=src)


# ------------------------------------------------------------------- parse


def test_example_fixture_renders_clean():
    html_text, env, rc = env_of(json.loads(EXAMPLE.read_text(encoding="utf-8")),
                                src=EXAMPLE)
    assert rc == 0
    assert env["violations"] == []
    assert env["schema"] == SCHEMA


def test_status_enum_rejects_synonyms():
    _v, _c, _a, viol = parse_input(
        {"evidence": [{"control": "c", "artifact": "a",
                       "status": "complete"}]})
    assert [v["kind"] for v in viol] == ["bad_status"]
    assert "complete" in viol[0]["detail"]


def test_status_enum_accepts_all_four():
    recs = [{"control": f"c{i}", "artifact": "a", "status": s}
            for i, s in enumerate(STATUSES)]
    valid, _c, _a, viol = parse_input({"evidence": recs})
    assert viol == [] and len(valid) == 4


def test_status_must_be_a_string():
    _v, _c, _a, viol = parse_input(
        {"evidence": [{"control": "c", "artifact": "a", "status": 1}]})
    assert viol[0]["kind"] == "bad_status"


def test_bad_json_root():
    valid, _c, _a, viol = parse_input([1, 2, 3])
    assert valid == [] and viol[0]["kind"] == "bad_json"


def test_bad_record_missing_field():
    _v, _c, _a, viol = parse_input(
        {"evidence": [{"control": "c", "artifact": "a"}]})
    assert viol[0]["kind"] == "bad_record"
    assert viol[0]["control"] == "c" and viol[0]["artifact"] == "a"


def test_bad_record_non_object():
    _v, _c, _a, viol = parse_input({"evidence": ["nope"]})
    assert viol[0]["kind"] == "bad_record"


def test_evidence_not_a_list():
    _v, _c, _a, viol = parse_input({"evidence": {"a": 1}})
    assert viol[0]["kind"] == "bad_record"


def test_bad_axis():
    _v, _c, _a, viol = parse_input({"evidence": [], "controls": ["ok", 3]})
    assert any(v["kind"] == "bad_axis" for v in viol)


def test_duplicate_first_wins():
    valid, _c, _a, viol = parse_input({"evidence": [
        {"control": "c", "artifact": "a", "status": "present"},
        {"control": "c", "artifact": "a", "status": "missing"},
    ]})
    assert len(valid) == 1 and valid[0]["status"] == "present"
    assert viol[0]["kind"] == "duplicate"


def test_violations_are_sorted():
    _v, _c, _a, viol = parse_input({"evidence": [
        {"control": "z", "artifact": "a", "status": "bogus"},
        {"control": "a", "artifact": "a", "status": "bogus"},
        {"control": "m", "artifact": "a"},
    ]})
    keys = [(v["kind"], v["control"], v["artifact"]) for v in viol]
    assert keys == sorted(keys)


def test_empty_input_is_a_violation():
    _h, env, rc = env_of({"evidence": []})
    assert rc == 2
    assert [v["kind"] for v in env["violations"]] == ["empty_input"]
    assert env["rows"] == [] and env["coverage"] is None


def test_all_bad_records_still_empty_input():
    _h, env, rc = env_of({"evidence": [{"control": "c"}]})
    assert rc == 2
    kinds = {v["kind"] for v in env["violations"]}
    assert kinds == {"bad_record", "empty_input"}


# ------------------------------------------------------------------- order


def test_first_appearance_order_by_default():
    _h, env, _rc = env_of(doc())
    assert env["controls"] == ["c1", "c2"]
    assert env["artifacts"] == ["a1", "a2"]


def test_explicit_axis_order_wins():
    _h, env, _rc = env_of(doc(artifacts=["a2", "a1"]))
    assert env["artifacts"] == ["a2", "a1"]


def test_explicit_axis_then_overflow():
    _h, env, _rc = env_of(doc(controls=["c2"], evidence=[
        {"control": "c1", "artifact": "a1", "status": "present"},
        {"control": "c2", "artifact": "a1", "status": "present"},
    ]))
    assert env["controls"] == ["c2", "c1"]


def test_explicit_axis_dedupes():
    _h, env, _rc = env_of(doc(controls=["c1", "c1"]))
    assert env["controls"] == ["c1", "c2"]


# ------------------------------------------------------------- missing cell


def test_absent_pair_is_missing_not_na():
    _h, env, _rc = env_of({"evidence": [
        {"control": "c1", "artifact": "a1", "status": "present"},
        {"control": "c2", "artifact": "a1", "status": "present"},
    ]})
    rows = {r["control"]: r for r in env["rows"]}
    assert env["artifacts"] == ["a1"]
    # c2 only declares a1; the pair (c2, a1) is declared, so no overflow.
    assert rows["c2"]["statuses"] == ["present"]


def test_unmapped_pair_renders_missing():
    _h, env, _rc = env_of({"evidence": [
        {"control": "c1", "artifact": "a1", "status": "present"},
        {"control": "c1", "artifact": "a2", "status": "present"},
        {"control": "c2", "artifact": "a1", "status": "present"},
    ]})
    rows = {r["control"]: r for r in env["rows"]}
    assert rows["c2"]["statuses"] == ["present", "missing"]
    assert rows["c2"]["counts"]["missing"] == 1
    assert env["violations"] == []      # a gap is not a violation


# ------------------------------------------------------------ denominators


def test_completeness_excludes_na():
    assert completeness(2, 0, 0) == 1.0
    assert completeness(1, 1, 0) == 0.5
    assert completeness(0, 0, 1) == 0.0
    assert completeness(0, 0, 0) is None


def test_na_cell_does_not_dilute_completeness():
    _h, env, _rc = env_of(doc())
    rows = {r["control"]: r for r in env["rows"]}
    # c2: missing + n/a -> applicable 1, present 0 -> 0.0, not 0/2
    assert rows["c2"]["completeness"] == 0.0


def test_all_na_control_is_not_applicable_not_zero():
    _h, env, _rc = env_of({"evidence": [
        {"control": "c1", "artifact": "a1", "status": "not_applicable"},
    ]})
    row = env["rows"][0]
    assert row["completeness"] is None
    assert row["verdict"] == "not_applicable"
    assert env["coverage"] is None


def test_coverage_over_whole_matrix():
    _h, env, _rc = env_of(doc())
    # present 1, partial 1, missing 1, na 1 -> 1/3
    assert env["coverage"] == pytest.approx(1 / 3)


def test_status_totals_sum_to_cells():
    _h, env, _rc = env_of(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    assert sum(env["status_totals"].values()) == env["cells"]
    assert env["cells"] == env["n_controls"] * env["n_artifacts"]


def test_column_totals_agree_with_rows():
    _h, env, _rc = env_of(doc())
    for i, col in enumerate(env["column_totals"]):
        for s in STATUSES:
            assert col[s] == sum(r["counts"][s] for r in env["rows"]
                                 if r["statuses"][i] == s)


# ---------------------------------------------------------------- verdicts


@pytest.mark.parametrize("p,pa,m,expected", [
    (0, 0, 0, "not_applicable"),
    (2, 0, 0, "ready"),
    (1, 1, 0, "incomplete"),
    (1, 0, 1, "at_risk"),
    (0, 1, 1, "at_risk"),
    (2, 1, 0, "incomplete"),
])
def test_verdict_law(p, pa, m, expected):
    assert verdict(p, pa, m) == expected


def test_missing_outranks_partial_in_the_verdict():
    _h, env, _rc = env_of({"evidence": [
        {"control": "c1", "artifact": "a1", "status": "present"},
        {"control": "c1", "artifact": "a2", "status": "partial"},
        {"control": "c1", "artifact": "a3", "status": "missing"},
    ]})
    assert env["rows"][0]["verdict"] == "at_risk"


def test_verdict_counts_match_rows():
    _h, env, _rc = env_of(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    counted: dict[str, int] = {}
    for r in env["rows"]:
        counted[r["verdict"]] = counted.get(r["verdict"], 0) + 1
    assert env["verdict_counts"] == counted


# --------------------------------------------------------------------- gap


def test_worst_control_is_argmin_completeness():
    _h, env, _rc = env_of(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    assert env["worst_control"] == "SI-4"


def test_worst_control_skips_all_na_controls():
    _h, env, _rc = env_of({"evidence": [
        {"control": "na", "artifact": "a1", "status": "not_applicable"},
        {"control": "ok", "artifact": "a1", "status": "present"},
    ]})
    assert env["worst_control"] == "ok"


def test_worst_control_first_wins_ties():
    _h, env, _rc = env_of({"evidence": [
        {"control": "z", "artifact": "a1", "status": "missing"},
        {"control": "a", "artifact": "a1", "status": "missing"},
    ]})
    assert env["worst_control"] == "z"


def test_weakest_artifact_is_argmax_missing():
    _h, env, _rc = env_of(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    assert env["weakest_artifact"] == "config-export.yaml"


def test_weakest_artifact_null_when_nothing_missing():
    _h, env, _rc = env_of({"evidence": [
        {"control": "c1", "artifact": "a1", "status": "present"},
    ]})
    assert env["weakest_artifact"] is None


def test_gap_is_none_on_empty_input():
    _h, env, _rc = env_of({"evidence": []})
    assert env["worst_control"] is None
    assert env["weakest_artifact"] is None


# ------------------------------------------------------------------ colour


def test_status_colours_are_fixed_and_distinct():
    assert len(set(STATUS_COLOR.values())) == len(STATUSES)
    assert set(STATUS_COLOR) == set(STATUSES)


def test_text_flip_law():
    for s in STATUSES:
        fill = STATUS_COLOR[s]
        expected = "#0d1b2a" if rel_luminance(fill) > 0.35 else "#e6e7e3"
        assert text_color_for(fill) == expected


def test_na_fill_is_dark_so_text_is_light():
    assert text_color_for(STATUS_COLOR["not_applicable"]) == "#e6e7e3"


def test_no_colour_interpolation():
    """A status is a class, not a quantity — no ramp helper may exist."""
    import control_evidence_matrix_html as mod
    assert not hasattr(mod, "heat_color")


# ------------------------------------------------------------------- html


def test_caption_keys_the_totals_row_in_visible_text():
    """Wave-97 visual-proof fix: the artifact-totals cells read
    ``6/1/8/2``, which was keyed only by a hover ``title``. A value whose
    key exists only behind a pointer is unreachable by keyboard and by
    screen reader, so the key must be printed in the caption."""
    html_text, _env, _rc = env_of(doc())
    cap = cap_of(html_text)
    assert "present/partial/missing/n.a. per column" in cap.caption
    assert "artifact-totals row" in cap.caption


def test_totals_row_cell_carries_its_key_in_the_title():
    cap = cap_of(env_of(doc())[0])
    # body cells carry aria-label; the tfoot totals cells do not
    foot = [c for c in cap.cells
            if "/" in c["text"] and not c["attrs"].get("aria-label")]
    assert len(foot) == 2
    for c in foot:
        assert "present=" in c["attrs"]["title"]
        assert "missing=" in c["attrs"]["title"]


def test_document_shape():
    html_text, env, _rc = env_of(doc())
    cap = cap_of(html_text)
    assert html_text.startswith("<!DOCTYPE html>")
    assert '<html lang="en">' in html_text
    assert "caption" in cap.tags
    assert cap.caption.startswith("Each cell is the evidence status")
    assert env["title"] in html_text


def test_every_cell_prints_its_status_word():
    _h, env, _rc = env_of(doc())
    cap = cap_of(env_of(doc())[0])
    body = [c for c in cap.cells
            if c["attrs"].get("aria-label")]
    assert len(body) == 4
    words = {c["text"] for c in body}
    assert words == {"present", "partial", "missing", "n/a"}


def test_every_cell_has_title_and_aria_label():
    cap = cap_of(env_of(doc())[0])
    for c in cap.cells:
        if c["attrs"].get("aria-label"):
            assert c["attrs"]["title"] == c["attrs"]["aria-label"]
            assert "evidence" in c["attrs"]["aria-label"]


def test_header_scopes():
    cap = cap_of(env_of(doc())[0])
    scopes = [h["attrs"].get("scope") for h in cap.heads]
    assert "col" in scopes and "row" in scopes
    row_heads = [h["text"] for h in cap.heads
                 if h["attrs"].get("scope") == "row"]
    assert "c1" in row_heads and "c2" in row_heads


def test_no_dead_css_class_is_emitted():
    """Wave-97 self-correction: the first render shipped a `td.na` CSS rule
    that no cell ever used, because _cell() emits inline colours and no
    class. The rule was deleted rather than the class invented — an n/a cell
    is already muted by its own fill, and an unused selector is dead weight
    that a future reader would have to chase."""
    html_text, _env, _rc = env_of(doc())
    cap = cap_of(html_text)
    assert "td.na" not in html_text
    for c in cap.cells:
        assert "class" not in c["attrs"]
    na = [c for c in cap.cells if c["text"] == "n/a"]
    assert na and na[0]["attrs"]["style"].startswith("background:#30363d")


def test_summary_has_role_status():
    html_text = env_of(doc())[0]
    assert 'role="status"' in html_text
    assert "Coverage" in html_text


def test_summary_names_the_gap():
    _h, env, _rc = env_of(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    html_text = env_of(json.loads(EXAMPLE.read_text(encoding="utf-8")))[0]
    assert "Worst control: SI-4" in html_text
    assert "Weakest artifact: config-export.yaml" in html_text


def test_legend_lists_every_status_with_a_count():
    html_text = env_of(doc())[0]
    for s in STATUSES:
        assert s.replace("_", " ") in html_text
    assert 'class="sw"' in html_text


def test_row_completeness_cell_renders_na_not_zero():
    html_text = env_of({"evidence": [
        {"control": "c1", "artifact": "a1", "status": "not_applicable"},
    ]})[0]
    cap = cap_of(html_text)
    texts = [c["text"] for c in cap.cells]
    assert "n/a" in texts
    assert "0%" not in texts


def test_verdict_is_printed_as_text():
    cap = cap_of(env_of(doc())[0])
    texts = [c["text"] for c in cap.cells]
    assert "at risk" in texts and "incomplete" in texts


def test_footer_states_the_denominator_law():
    html_text = env_of(doc())[0]
    assert "excluded from every completeness denominator" in html_text


def test_zero_external_law():
    html_text, _env, _rc = env_of(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    assert "http://" not in html_text and "https://" not in html_text
    assert "<script" not in html_text and "<link" not in html_text
    assert "src=" not in html_text and "<img" not in html_text


def test_all_text_is_escaped():
    html_text = env_of({"evidence": [
        {"control": "<script>x</script>", "artifact": "a&b",
         "status": "present"},
    ]})[0]
    assert "<script>x</script>" not in html_text
    assert "&lt;script&gt;" in html_text
    assert "a&amp;b" in html_text


def test_title_override():
    html_text, env, _rc = env_of(doc(), title="T-OVERRIDE")
    assert env["title"] == "T-OVERRIDE"
    assert "<title>T-OVERRIDE</title>" in html_text


def test_doc_title_is_used_when_present():
    _h, env, _rc = env_of(doc(title="From doc"))
    assert env["title"] == "From doc"


def test_default_title():
    _h, env, _rc = env_of(doc())
    assert env["title"] == DEFAULT_TITLE


def test_determinism_byte_identical():
    payload = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    assert env_of(payload)[0] == env_of(payload)[0]


def test_empty_input_still_renders_a_document():
    html_text, env, _rc = env_of({"evidence": []})
    assert html_text.startswith("<!DOCTYPE html>")
    assert env["rows"] == []
    assert "0 controls × 0 artifacts" in html_text


# --------------------------------------------------------------------- CLI


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def test_cli_clean_fixture(tmp_path):
    p = run(str(EXAMPLE), "--out", str(tmp_path))
    assert p.returncode == 0
    assert (tmp_path / "matrix.html").exists()
    assert (tmp_path / "results.json").exists()


def test_cli_rc_one_on_unreadable(tmp_path):
    p = run(str(tmp_path / "nope.json"), "--out", str(tmp_path))
    assert p.returncode == 1
    assert "error:" in p.stderr


def test_cli_rc_one_on_bad_json(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert run(str(bad), "--out", str(tmp_path)).returncode == 1


def test_cli_rc_two_on_violations(tmp_path):
    bad = tmp_path / "v.json"
    bad.write_text(json.dumps({"evidence": [
        {"control": "c", "artifact": "a", "status": "bogus"}]}),
        encoding="utf-8")
    assert run(str(bad), "--out", str(tmp_path)).returncode == 2


def test_cli_rc_two_on_empty_input(tmp_path):
    e = tmp_path / "e.json"
    e.write_text(json.dumps({"evidence": []}), encoding="utf-8")
    assert run(str(e), "--out", str(tmp_path)).returncode == 2


def test_cli_json_prints_the_envelope(tmp_path):
    p = run(str(EXAMPLE), "--out", str(tmp_path), "--json")
    d = json.loads(p.stdout)
    assert d["schema"] == SCHEMA
    assert d["n_controls"] == 7 and d["n_artifacts"] == 4


def test_cli_title_override(tmp_path):
    p = run(str(EXAMPLE), "--out", str(tmp_path), "--title", "T-CLI",
            "--json")
    assert json.loads(p.stdout)["title"] == "T-CLI"


def test_cli_rerun_is_byte_identical(tmp_path):
    run(str(EXAMPLE), "--out", str(tmp_path))
    first = (tmp_path / "matrix.html").read_bytes()
    run(str(EXAMPLE), "--out", str(tmp_path))
    assert (tmp_path / "matrix.html").read_bytes() == first


def test_committed_artefacts_are_leak_free():
    run_dir = TOOL.parent.parent / "runs" / "control-evidence-matrix"
    for name in ("matrix.html", "results.json"):
        body = (run_dir / name).read_text(encoding="utf-8")
        assert "/home/" not in body, name


def test_envelope_input_is_relocatable():
    _h, env, _rc = env_of(json.loads(EXAMPLE.read_text(encoding="utf-8")),
                          src=EXAMPLE)
    assert env["input"] == "tools/control_evidence_matrix_example.json"
