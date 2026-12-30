"""mm2 wave 400 — two new laws, one file each side of the air-gap.

(1) E1 exec_summary_grade_over_ceiling in scripts/check_case_study_readability.py:
    an exec-summary block whose Flesch-Kincaid grade exceeds --exec-grade (9.0,
    WCAG 2.2 SC 3.1.5) is a finding. The scorer is the SAME module
    scripts/check_readability.py that test_wave544 pins, loaded via
    exec_block_grade, so the CLI and the 6 real case-study pages can never
    drift. Pins: a dense block fires E1, a plain block does not, and a page
    with no exec-summary block has exec_grade=None (no law, no crash).
(2) A3 unbreakable_cell_token in scripts/check_table_scroll_wrap.py: a cell
    holding a token >= --min-token with no break opportunity, while no
    ancestor declares a MIN-CONTENT-SHRINKING break rule. Per CSS Text 3
    overflow-wrap:break-word breaks at render but does NOT count toward
    min-content width (MDN overflow-wrap), so it must NOT exempt; overflow-
    wrap:anywhere must exempt; a hyphenated path is breakable and never a
    token. rc-neutral like A1/A2; --strict-advisories promotes to rc 1.
Real-site pins: readability --root site --glob case-studies/*.html keeps
E1 at 0 (the 6 shipped blocks score 5.3-8.2); scroll-wrap --root site keeps
W1 at 0. tmp_path fixtures only; no site/*.html is written and nothing is
copied.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parent.parent
READ = ROOT / "scripts" / "check_case_study_readability.py"
SCROLL = ROOT / "scripts" / "check_table_scroll_wrap.py"


def _load(path: Path, name: str):
    spec = _ilu.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run(path: Path, name: str, argv: List[str]) -> Tuple[int, str, str]:
    mod = _load(path, name)
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = mod.main(argv)
    return rc, out.getvalue(), err.getvalue()


DENSE = ("Eval methodology quantifies contextual retrieval efficacy via "
         "heterogeneous embedding topologies, operationalizing stratified "
         "adjudication taxonomies for multi-vector corpora, notwithstanding "
         "heteroscedasticity inherent in stochastic paraphrase generation.")
PLAIN = ("We tested how well the search finds the right paragraph. It got it "
         "right most of the time. This page is simple to read. The numbers "
         "are small and clear. We show the whole run here.")
FILLER = " ".join(["The report line holds plain descriptive words."] * 26)


def _exec_page(body: str) -> str:
    return (f"<!doctype html><html><body><main><h1>Study</h1>{body}"
            f"<p>{FILLER}</p></main></body></html>")


def _block(text: str) -> str:
    return ('<section class="exec-summary" aria-label="Executive summary in '
            f'plain language"><p>{text}</p></section>')


# --------------------------------------------------------------- E1 (readability)

def test_e1_dense_exec_block_fires(tmp_path: Path) -> None:
    site = tmp_path / "site"
    (site / "case-studies").mkdir(parents=True)
    (site / "case-studies" / "dense.html").write_text(
        _exec_page(_block(DENSE)), encoding="utf-8")
    j = tmp_path / "r.json"
    rc, out, _ = _run(READ, "w400_read",
                      ["--root", str(site), "--glob", "case-studies/*.html",
                       "--json", str(j), "--quiet"])
    rep = json.loads(j.read_text(encoding="utf-8"))
    laws = [f["law"] for f in rep["findings"]]
    assert rc == 2, out
    assert "E1" in laws, laws
    row = rep["rows"][0]
    assert row["exec_grade"] is not None and row["exec_grade"] > 9.0, row


def test_e1_plain_exec_block_clean(tmp_path: Path) -> None:
    site = tmp_path / "site"
    (site / "case-studies").mkdir(parents=True)
    (site / "case-studies" / "plain.html").write_text(
        _exec_page(_block(PLAIN)), encoding="utf-8")
    j = tmp_path / "r.json"
    _run(READ, "w400_read", ["--root", str(site), "--glob", "case-studies/*.html",
                             "--json", str(j), "--quiet"])
    rep = json.loads(j.read_text(encoding="utf-8"))
    assert [f["law"] for f in rep["findings"]] == [], rep["findings"]
    assert rep["rows"][0]["exec_grade"] <= 9.0


def test_e1_absent_block_is_none(tmp_path: Path) -> None:
    site = tmp_path / "site"
    (site / "case-studies").mkdir(parents=True)
    (site / "case-studies" / "noblk.html").write_text(
        _exec_page(f"<p>{DENSE}</p>"), encoding="utf-8")
    j = tmp_path / "r.json"
    _run(READ, "w400_read", ["--root", str(site), "--glob", "case-studies/*.html",
                             "--json", str(j), "--quiet"])
    rep = json.loads(j.read_text(encoding="utf-8"))
    assert rep["rows"][0]["exec_grade"] is None
    assert not [f for f in rep["findings"] if f["law"] == "E1"]


def test_e1_grade_matches_wave544_scorer(tmp_path: Path) -> None:
    """The CLI's grade equals scripts/check_readability.score_block exactly."""
    read = _load(READ, "w400_read")
    scorer = _load(ROOT / "scripts" / "check_readability.py", "w400_scorer")
    site = tmp_path / "site"
    (site / "case-studies").mkdir(parents=True)
    p = site / "case-studies" / "x.html"
    p.write_text(_exec_page(_block(DENSE)), encoding="utf-8")
    html = p.read_text(encoding="utf-8")
    cli_grade = read.exec_block_grade(html)
    text = scorer.clean_text(read.EXEC_RE.search(html).group(1))
    words = scorer.tokenize_words(text)
    sent = scorer.split_sentences(text) or [text]
    syl = sum(scorer.count_syllables(w) for w in words)
    ref = round(scorer.flesch_kincaid_grade(len(words), len(sent), syl), 2)
    assert cli_grade == ref, (cli_grade, ref)


# --------------------------------------------------------------- A3 (scroll-wrap)

LONG = "model_cost_quality_frontier_coverage_matrix_2026"      # 46 chars
HYPH = "model-cost-quality-frontier-coverage-matrix-2026"      # breakable
NARROW = ("<table><tr><th>Metric</th><th>Value</th></tr>"
          f"<tr><td>{LONG}</td><td>7</td></tr></table>")


def test_a3_unbreakable_token_fires_and_is_advisory(tmp_path: Path) -> None:
    site = tmp_path / "site"
    _p = site / "p.html"
    site.mkdir(parents=True)
    _p.write_text(f"<!doctype html><html><body>{NARROW}</body></html>",
                  encoding="utf-8")
    j = tmp_path / "r.json"
    rc, out, _ = _run(SCROLL, "w400_scroll",
                      ["--root", str(site), "--json-out", str(j)])
    laws = [f["law"] for f in json.loads(j.read_text())["findings"]]
    assert rc == 0, out            # advisory is rc-neutral by default
    assert laws == ["A3"], laws    # narrow table: no W1
    assert LONG[:24] in json.loads(j.read_text())["findings"][0]["detail"]
    rc2, _, _ = _run(SCROLL, "w400_scroll",
                     ["--root", str(site), "--json-out", str(j),
                      "--strict-advisories"])
    assert rc2 == 1, rc2           # strict promotes A3


def test_a3_anywhere_wrapper_exempts(tmp_path: Path) -> None:
    site = tmp_path / "site"
    site.mkdir(parents=True)
    (site / "p.html").write_text(
        f'<!doctype html><html><body><div style="overflow-wrap:anywhere">'
        f"{NARROW}</div></body></html>", encoding="utf-8")
    j = tmp_path / "r.json"
    rc, out, _ = _run(SCROLL, "w400_scroll", ["--root", str(site),
                                              "--json-out", str(j)])
    laws = [f["law"] for f in json.loads(j.read_text())["findings"]]
    assert rc == 0 and laws == [], (rc, laws, out)


def test_a3_break_word_does_NOT_exempt(tmp_path: Path) -> None:
    """CSS Text 3: overflow-wrap:break-word leaves min-content unchanged, so
    a phone still overflows — A3 MUST fire (the spec-correct distinction)."""
    site = tmp_path / "site"
    site.mkdir(parents=True)
    (site / "p.html").write_text(
        f'<!doctype html><html><body><div style="overflow-wrap:break-word">'
        f"{NARROW}</div></body></html>", encoding="utf-8")
    j = tmp_path / "r.json"
    _run(SCROLL, "w400_scroll", ["--root", str(site), "--json-out", str(j)])
    laws = [f["law"] for f in json.loads(j.read_text())["findings"]]
    assert laws == ["A3"], laws


def test_a3_css_class_and_style_block_exempt(tmp_path: Path) -> None:
    site = tmp_path / "site"
    site.mkdir(parents=True)
    (site / "style.css").write_text(
        ".wr{word-break:break-all}\n", encoding="utf-8")
    (site / "p.html").write_text(
        f'<!doctype html><html><head><link rel="stylesheet" href="style.css">'
        f'</head><body><div class="wr">{NARROW}</div></body></html>',
        encoding="utf-8")
    j = tmp_path / "r.json"
    rc, out, _ = _run(SCROLL, "w400_scroll", ["--root", str(site),
                                              "--json-out", str(j)])
    laws = [f["law"] for f in json.loads(j.read_text())["findings"]]
    assert rc == 0 and laws == [], (rc, laws, out)


def test_a3_hyphenated_path_is_breakable(tmp_path: Path) -> None:
    site = tmp_path / "site"
    site.mkdir(parents=True)
    (site / "p.html").write_text(
        f"<!doctype html><html><body><table><tr><th>M</th><th>V</th></tr>"
        f"<tr><td>{HYPH}</td><td>7</td></tr></table></body></html>",
        encoding="utf-8")
    j = tmp_path / "r.json"
    rc, out, _ = _run(SCROLL, "w400_scroll", ["--root", str(site),
                                              "--json-out", str(j)])
    laws = [f["law"] for f in json.loads(j.read_text())["findings"]]
    assert rc == 0 and laws == [], (rc, laws, out)


def test_a3_below_min_token_is_clean(tmp_path: Path) -> None:
    site = tmp_path / "site"
    site.mkdir(parents=True)
    short = "cost_quality_matrix_2026"  # 24 chars, > regex floor 20 < default 40
    (site / "p.html").write_text(
        f"<!doctype html><html><body><table><tr><th>M</th><th>V</th></tr>"
        f"<tr><td>{short}</td><td>7</td></tr></table></body></html>",
        encoding="utf-8")
    j = tmp_path / "r.json"
    _run(SCROLL, "w400_scroll", ["--root", str(site), "--json-out", str(j)])
    assert [f["law"] for f in json.loads(j.read_text())["findings"]] == []
    _run(SCROLL, "w400_scroll", ["--root", str(site), "--json-out", str(j),
                                 "--min-token", "24"])
    assert [f["law"] for f in json.loads(j.read_text())["findings"]] == ["A3"]


# --------------------------------------------------------------- real site (read-only)

def test_real_site_readability_keeps_e1_zero() -> None:
    j = Path("/tmp") / "w400_site_read.json"
    rc, _, _ = _run(READ, "w400_read",
                      ["--root", str(ROOT / "site"), "--glob",
                       "case-studies/*.html", "--json", str(j), "--quiet"])
    rep = json.loads(j.read_text(encoding="utf-8"))
    grades = [r["exec_grade"] for r in rep["rows"]]
    assert len(grades) == 6, grades
    assert all(g is not None and g <= 9.0 for g in grades), grades
    assert not [f for f in rep["findings"] if f["law"] == "E1"]
    assert rc == 2  # R1 long-sentence findings still present


def test_real_site_scroll_w1_zero_a3_zero_since_w410() -> None:
    j = Path("/tmp") / "w400_site_scroll.json"
    rc, out, _ = _run(SCROLL, "w400_scroll",
                      ["--root", str(ROOT / "site"), "--json-out", str(j)])
    rep = json.loads(j.read_text(encoding="utf-8"))
    assert rc == 0, out
    assert rep["census"]["by_law"].get("W1", 0) == 0
    assert rep["census"]["tables_wide"] == rep["census"]["tables_wrapped"]
    # W416 UPDATE: this pin demanded A3 >= 1 ("long-ID lab tables"). That was
    # true at wave 400. Wave 410 commit 2e839dbe added
    # `.tw{overflow-wrap:anywhere}` to site/style.css (line 415), and
    # overflow-wrap:anywhere IS a min-content-shrinking break rule, so every
    # long-token cell inside a .tw wrapper is now correctly EXEMPT. The law is
    # satisfied site-wide, no longer violated — asserting A3 >= 1 would demand
    # a regression. The A3 law itself stays pinned by the tmp_path fixtures
    # above (fires at --min-token 24, clean at 40, break-word does NOT exempt,
    # anywhere DOES).
    assert rep["census"]["by_law"].get("A3", 0) == 0
    assert rep["knobs"]["min_token"] == 40
    # the exemption is real, not an extraction failure: the break rule is on
    # the wrapper, and long tokens still exist inside wrapped cells.
    css = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
    assert "overflow-wrap:anywhere" in css.split(".tw{", 1)[1].split("}", 1)[0]
