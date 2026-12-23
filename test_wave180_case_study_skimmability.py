"""W180 pins — scripts/check_case_study_skimmability.py (synthetic Markdown only)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent / "scripts" / "check_case_study_skimmability.py"
_spec = importlib.util.spec_from_file_location("skim", SCRIPT)
skim = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(skim)


def para(n: int, word: str = "word") -> str:
    return " ".join([word] * n)


def write(tmp_path: Path, name: str, body: str) -> Path:
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return p


def run(tmp_path: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(tmp_path), *extra],
        capture_output=True, text=True,
    )


def card(tmp_path: Path, body: str, **kw):
    p = write(tmp_path, "a.md", body)
    return skim.analyse(p, body, kw.get("mp", 120), kw.get("wph", 250), kw.get("gap", 300))


def laws(c: dict) -> list[str]:
    return sorted(f["law"] for f in c["findings"])


# ---------- primitives ----------

def test_count_words_ignores_pure_punctuation_tokens():
    assert skim.count_words("alpha -- beta | gamma * delta") == 4


def test_count_words_strips_link_target_and_keeps_label():
    assert skim.count_words("see [the doc](https://x.example/a/b) now") == 4


def test_count_words_drops_inline_code_content():
    assert skim.count_words("run `make test --fast` twice") == 2


def test_count_words_ignores_image_markup_entirely():
    assert skim.count_words("before ![alt text](img/p.png) after") == 2


def test_scan_blocks_classifies_kinds_in_document_order():
    body = "# H\n\ntext here\n\n- item one\n\n> quoted\n\n| a | b |\n\n```\ncode\n```\n"
    kinds = [b["kind"] for b in skim.scan_blocks(body)]
    assert kinds == ["heading", "paragraph", "list", "quote", "table", "code"]


def test_scan_blocks_fenced_code_is_not_a_paragraph_even_with_prose_inside():
    blocks = skim.scan_blocks("```\n" + para(300) + "\n```\n")
    assert [b["kind"] for b in blocks] == ["code"]
    assert blocks[0]["visual"] is True


def test_scan_blocks_atx_trailing_hashes_stripped():
    blocks = skim.scan_blocks("## Title here ##\n")
    assert blocks[0]["kind"] == "heading" and blocks[0]["preview"] == "Title here"
    assert blocks[0]["level"] == 2


def test_scan_blocks_setext_underline_promotes_prior_line():
    blocks = skim.scan_blocks("Setext title\n=============\n\nbody\n")
    assert [b["kind"] for b in blocks] == ["heading", "paragraph"]
    assert blocks[0]["level"] == 1


def test_scan_blocks_multiline_paragraph_joins_and_keeps_first_line():
    blocks = skim.scan_blocks("first line\nsecond line\n\nnext\n")
    paras = [b for b in blocks if b["kind"] == "paragraph"]
    assert [p["line"] for p in paras] == [1, 4]
    assert paras[0]["words"] == 4


def test_scan_blocks_html_video_is_a_visual():
    blocks = skim.scan_blocks("<video src=\"a.mp4\"></video>\n")
    assert blocks[0]["visual"] is True and blocks[0]["kind"] == "video"


# ---------- P1 ----------

def test_p1_fires_above_threshold_with_line_and_preview():
    c = card(Path("/tmp"), "# H\n\n" + para(121) + "\n")
    assert laws(c) == ["P1"]
    f = c["findings"][0]
    assert f["line"] == 3 and f["words"] == 121 and len(f["detail"]) == 60


def test_p1_boundary_exactly_at_threshold_is_clean():
    c = card(Path("/tmp"), "# H\n\n" + para(120) + "\n", mp=120, gap=10_000, wph=10_000)
    assert c["findings"] == []


def test_p1_threshold_is_overridable():
    c = card(Path("/tmp"), "# H\n\n" + para(31) + "\n", mp=30, gap=10_000, wph=10_000)
    assert laws(c) == ["P1"]


def test_p1_does_not_fire_on_list_items_or_quotes():
    c = card(Path("/tmp"), "# H\n\n- " + para(400) + "\n\n> " + para(400) + "\n",
             gap=10_000, wph=10_000)
    assert [f for f in c["findings"] if f["law"] == "P1"] == []
    assert c["paragraph_count"] == 0


def test_p1_fires_per_offending_paragraph():
    body = "# H\n\n" + para(150) + "\n\n" + para(160) + "\n\n" + para(10) + "\n"
    c = card(Path("/tmp"), body, gap=10_000, wph=10_000)
    assert [f["line"] for f in c["findings"] if f["law"] == "P1"] == [3, 5]


# ---------- H1 ----------

def test_h1_fires_when_words_per_heading_exceeds_threshold():
    body = "# One\n\n" + para(300) + "\n"
    c = card(Path("/tmp"), body, gap=10_000, mp=10_000)
    assert laws(c) == ["H1"]
    assert c["words_per_heading"] == 300.0


def test_h1_clean_when_headings_are_dense_enough():
    body = "# One\n\n" + para(120) + "\n\n## Two\n\n" + para(120) + "\n"
    c = card(Path("/tmp"), body, gap=10_000)
    assert c["findings"] == []
    assert c["heading_count"] == 2 and c["words_per_heading"] == 120.0


def test_h1_heading_words_are_not_counted_as_prose():
    c = card(Path("/tmp"), "# " + para(50) + "\n\n" + para(100) + "\n", gap=10_000)
    assert c["prose_words"] == 100 and c["word_count"] == 150


def test_h1_zero_headings_is_a_finding_with_none_density():
    c = card(Path("/tmp"), para(50) + "\n", gap=10_000)
    assert laws(c) == ["H1"]
    assert c["words_per_heading"] is None
    assert "no headings" in c["findings"][0]["detail"]


# ---------- V1 ----------

def test_v1_fires_on_leading_run_before_first_visual():
    body = "# H\n\n" + para(400) + "\n\n![x](a.png)\n"
    c = card(Path("/tmp"), body, wph=10_000)
    vs = [f for f in c["findings"] if f["law"] == "V1"]
    assert len(vs) == 1 and "before line 5" in vs[0]["detail"]


def test_v1_fires_on_gap_between_two_visuals():
    body = "![a](1.png)\n\n" + para(350) + "\n\n![b](2.png)\n"
    c = card(Path("/tmp"), body, wph=10_000)
    vs = [f for f in c["findings"] if f["law"] == "V1"]
    assert len(vs) == 1 and vs[0]["line"] == 3 and vs[0]["words"] == 350


def test_v1_fires_on_trailing_run_after_last_visual():
    body = "![a](1.png)\n\n" + para(400) + "\n"
    c = card(Path("/tmp"), body, wph=10_000)
    vs = [f for f in c["findings"] if f["law"] == "V1"]
    assert len(vs) == 1 and "trailing run" in vs[0]["detail"]


def test_v1_gap_exactly_at_threshold_is_clean():
    body = "![a](1.png)\n\n" + para(300) + "\n\n![b](2.png)\n"
    c = card(Path("/tmp"), body, wph=10_000)
    assert [f for f in c["findings"] if f["law"] == "V1"] == []
    assert c["worst_gap_words"] == 300


def test_v1_heading_words_do_not_inflate_the_gap():
    body = "![a](1.png)\n\n## " + para(200) + "\n\n" + para(200) + "\n"
    c = card(Path("/tmp"), body, wph=10_000)
    assert [f for f in c["findings"] if f["law"] == "V1"] == []
    assert c["gaps"][0]["words"] == 200


def test_v1_tables_and_code_fences_reset_the_gap():
    body = "![a](1.png)\n\n" + para(200) + "\n\n| a | b |\n\n" + para(200) + "\n"
    c = card(Path("/tmp"), body, wph=10_000)
    assert [g["words"] for g in c["gaps"]] == [200, 200]
    assert c["visual_count"] == 2


# ---------- A1 ----------

def test_a1_advisory_when_no_visuals_and_never_moves_rc():
    c = card(Path("/tmp"), "# H\n\n" + para(10) + "\n", wph=10_000)
    assert [a["law"] for a in c["advisories"]] == ["A1"]
    assert c["findings"] == []


def test_a1_absent_once_a_visual_exists():
    c = card(Path("/tmp"), "# H\n\n![x](a.png)\n\n" + para(10) + "\n", wph=10_000)
    assert c["advisories"] == []


# ---------- report / cli ----------

def test_build_report_sorts_findings_and_tallies_by_law():
    cards = [
        {"file": "b.md", "findings": [{"law": "V1", "line": 9, "words": 1, "detail": "d"}],
         "advisories": []},
        {"file": "a.md", "findings": [{"law": "P1", "line": 5, "words": 1, "detail": "d"},
                                     {"law": "H1", "line": 1, "words": 1, "detail": "d"}],
         "advisories": []},
    ]
    r = skim.build_report(cards, 120, 250, 300)
    assert [(f["file"], f["law"]) for f in r["findings"]] == [
        ("a.md", "H1"), ("a.md", "P1"), ("b.md", "V1")]
    assert r["by_law"] == {"H1": 1, "P1": 1, "V1": 1}
    assert r["findings_total"] == 3


def test_render_md_lists_card_row_and_findings():
    c = card(Path("/tmp"), "# H\n\n" + para(400) + "\n")
    md = skim.render_md(skim.build_report([c], 120, 250, 300))
    assert "| a.md |" in md and "## Findings" in md and "`P1`" in md


def test_cli_clean_exits_zero(tmp_path):
    write(tmp_path, "clean.md", "# H\n\n![x](a.png)\n\n" + para(10) + "\n")
    r = run(tmp_path, "--quiet", "--words-per-heading", "10000")
    assert r.returncode == 0, r.stderr


def test_cli_findings_exit_two_and_write_json_and_md(tmp_path):
    write(tmp_path, "bad.md", para(400) + "\n")
    j = tmp_path / "r.json"
    m = tmp_path / "r.md"
    r = run(tmp_path, "--quiet", "--json", str(j), "--md", str(m))
    assert r.returncode == 2
    payload = json.loads(j.read_text())
    assert payload["schema"] == skim.SCHEMA
    assert payload["by_law"] == {"H1": 1, "P1": 1, "V1": 1}
    assert payload["advisories_total"] == 1
    assert m.read_text().startswith("# Case-study skimmability")


def test_cli_bad_root_exits_one(tmp_path):
    r = run(tmp_path / "missing", "--quiet")
    assert r.returncode == 1 and "--root" in r.stderr


def test_cli_rejects_non_positive_thresholds(tmp_path):
    write(tmp_path, "a.md", "# H\n")
    r = run(tmp_path, "--quiet", "--max-gap-words", "0")
    assert r.returncode == 1


def test_cli_glob_selects_subset(tmp_path):
    write(tmp_path, "a.md", "# H\n\n" + para(10) + "\n")
    write(tmp_path, "b.markdown", para(400) + "\n")
    j = tmp_path / "r.json"
    r = run(tmp_path, "--quiet", "--json", str(j), "--words-per-heading", "10000")
    assert r.returncode == 0
    assert json.loads(j.read_text())["files"] == 1


def test_cli_output_is_deterministic_across_runs(tmp_path):
    write(tmp_path, "b.md", para(400) + "\n")
    write(tmp_path, "a.md", "# H\n\n" + para(400) + "\n")
    outs = []
    for _ in range(2):
        j = tmp_path / "r.json"
        run(tmp_path, "--quiet", "--json", str(j))
        outs.append(j.read_text())
    assert outs[0] == outs[1]
    assert json.loads(outs[0])["files"] == 2


def test_live_corpus_census_is_stable():
    root = Path(__file__).resolve().parent / "case-studies"
    if not root.is_dir():
        pytest.skip("case-studies/ absent")
    cards = [
        skim.analyse(p, p.read_text(encoding="utf-8", errors="replace"), 120, 250, 300)
        for p in sorted(root.glob("*.md"))
    ]
    r = skim.build_report(cards, 120, 250, 300)
    assert r["files"] == len(cards) > 0
    assert r["findings_total"] == sum(len(c["findings"]) for c in cards)
