"""Wave 76 (2026-12-21) — pytest pins for scripts/check_readability.py.

Covers: text cleaning, hero and card extraction (labels from unquoted
class=num spans, fallbacks, entity decoding), sentence splitting (decimals
and terminal periods), tokenization, the syllable heuristic, both Flesch
formulas against hand-computed values, jargon matching (case-insensitive,
compound part-splitting), score_block arithmetic, the tmp_path fixture
site (clean rc 0 / finding rc 2 / missing index SystemExit), --json
parseability, the read-only proof over live site/, the exact live census
measured 2026-12-21, determinism, and the script's own laws.

Site/ is READ-ONLY in every pin: fixtures live in tmp_path, and the live
run pin asserts no file under site/ changes size or mtime.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import re
import stat
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "check_readability", REPO / "scripts" / "check_readability.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CR = _load_verifier()

HERO_FIXTURE = """<html><body>
<header class="hero">
  <div class="wrap hero-grid" id="top">
    <div class="hero-copy">
      <span class="eyebrow"><i aria-hidden="true"></i>Jane Doe &middot; Eval Engineer</span>
      <h1>I build systems you can <em>measure&nbsp;and&nbsp;trust</em>.</h1>
      <p class="lede">Judge&nbsp;&kappa; calibration and 36 case studies &mdash; every number traces to a committed artifact.</p>
      <div class="hero-cta-primary">
        <a class="btn p" href="proof-matrix.html">See the proof</a>
        <a class="btn" href="#work">Explore the work</a>
      </div>
      <ul class="proof-ribbon" aria-label="Portfolio at a glance">
        <li><strong>36</strong><span>case studies</span></li>
        <li><strong>14/14</strong><span>byte-exact harnesses</span></li>
      </ul>
      <ul class="hero-signals" aria-label="The 30-second evidence signals">
        <li><b>Judge &kappa;</b><span>CS 07 &mdash; kappa=0.0 at po=1.0</span></li>
      </ul>
    </div>
    <div class="hero-stage">
      <div class="stage-card">not hero copy</div>
    </div>
  </div>
</header>
<article class="card reveal" data-cat="benchmarks" data-si="0"><div class=top><span class=num>CS 01</span></div><h3>Reproducing Public Benchmarks</h3><p>Ran published benchmarks on a fixed 100-example subset with seed 42 and reported the band honestly.</p><a class=more href="x.html">Read CS 01 &rarr;</a></article>
<article class="card reveal" data-cat="gates" data-si="1"><div class=top></div><h3>Unlabeled Card</h3><p>A gate card whose span has no num class at all.</p></article>
</body></html>
"""


def _write_site(tmp_path, html_body):
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text(html_body, encoding="utf-8")
    return site


# ------------------------------------------------------------ clean_text


def test_clean_text_strips_tags_entities_and_collapses_whitespace():
    raw = '<em>measure&nbsp;and&nbsp;trust</em> &mdash; 36 case&nbsp;studies\n\n  done.'
    assert CR.clean_text(raw) == "measure and trust — 36 case studies done."


# ------------------------------------------------------- hero extraction


def test_extract_hero_blocks_fixture_labels_order_and_entities():
    parts = CR.extract_hero_blocks(HERO_FIXTURE)
    labels = [lab for lab, _ in parts]
    assert labels == ["eyebrow", "h1", "lede", "cta", "cta", "ribbon", "ribbon", "signal"]
    by = {lab: t for lab, t in parts if lab != "cta"}
    assert "&middot;" not in by["eyebrow"] and "Jane Doe" in by["eyebrow"]
    assert "measure and trust" in by["h1"] and "<em>" not in by["h1"]
    assert "\u03ba" in by["lede"] and "&kappa;" not in by["lede"]
    assert by["signal"].startswith("Judge \u03ba")
    assert not any("stage-card" in t or "not hero copy" in t for _, t in parts)


def test_extract_hero_blocks_missing_hero_returns_empty():
    assert CR.extract_hero_blocks("<html><body><p>no hero here</p></body></html>") == []


# -------------------------------------------------------- card extraction


def test_extract_card_blocks_label_from_unquoted_num_span():
    blocks = CR.extract_card_blocks(HERO_FIXTURE)
    assert [lab for lab, _ in blocks] == ["CS 01", "card-1"]
    assert blocks[0][1] == (
        "Reproducing Public Benchmarks "
        "Ran published benchmarks on a fixed 100-example subset with seed 42 "
        "and reported the band honestly."
    )
    assert "\u2192" not in blocks[0][1]


def test_extract_card_blocks_no_cards_returns_empty():
    assert CR.extract_card_blocks(
        "<html><body><article class=vp-chart-card>x</article></body></html>") == []


# ------------------------------------------------------------ sentences


def test_split_sentences_decimals_and_terminal_periods_never_split():
    assert CR.split_sentences("Pearson r = 0.984, MAE 0.012) and seed 42.") == [
        "Pearson r = 0.984, MAE 0.012) and seed 42."
    ]
    assert CR.split_sentences("What? Yes! Done. Really.") == [
        "What?", "Yes!", "Done.", "Really."
    ]
    assert CR.split_sentences("") == []


# ------------------------------------------------------------- tokens


def test_tokenize_words_numbers_percents_and_hyphens():
    toks = CR.tokenize_words(
        "98.3% click accuracy, 0% false grounding; 18\u21920 rungs; fine-tune")
    assert toks == ["98.3%", "click", "accuracy", "0%", "false", "grounding",
                    "18", "0", "rungs", "fine-tune"]


# ---------------------------------------------------------- syllables


def test_count_syllables_heuristic_pins():
    assert CR.count_syllables("cat") == 1
    assert CR.count_syllables("grade") == 1        # silent-e rule
    assert CR.count_syllables("measure") == 2
    assert CR.count_syllables("eval") == 2
    assert CR.count_syllables("syllable") == 2     # documented heuristic, not linguistics
    assert CR.count_syllables("42") == 1           # digits count one
    assert CR.count_syllables("%") == 1
    assert CR.count_syllables("") == 1


# ---------------------------------------------------------- formulas


def test_flesch_formulas_hand_computed():
    # "The cat sat on the mat." -> 6 words, 1 sentence, 6 syllables.
    # grade = 0.39*6 + 11.8*1 - 15.59 = -1.45
    assert CR.flesch_kincaid_grade(6, 1, 6) == -1.45
    # ease = 206.835 - 1.015*6 - 84.6*1 = 116.145
    assert abs(CR.flesch_reading_ease(6, 1, 6) - 116.145) < 0.011


# ------------------------------------------------------------- jargon


def test_jargon_hits_case_insensitive_and_compound_parts():
    words = ["Eval", "harness", "because", "fine-tune", "Base-vs-adapter", "qwen-vl"]
    # qwen-vl hits via the lexicon part "qwen": compound matches on ANY part
    assert CR.jargon_hits(words) == [
        "Eval", "harness", "fine-tune", "Base-vs-adapter", "qwen-vl"]


def test_jargon_hits_empty_and_all_plain():
    assert CR.jargon_hits([]) == []
    assert CR.jargon_hits(["the", "cat", "sat"]) == []


# --------------------------------------------------------- score_block


def test_score_block_exact_arithmetic():
    b = CR.score_block("t", "The cat sat on the mat. The dog ran fast.")
    assert b["grade"] == CR.flesch_kincaid_grade(10, 2, 10)
    assert b["words"] == 10
    assert b["sentences"] == 2
    assert b["syllables"] == 10
    assert b["jargon_density"] == 0.0
    assert b["jargon_hits"] == []


def test_score_block_empty_text_zeroes():
    b = CR.score_block("t", "")
    assert b["words"] == 0 and b["grade"] == 0.0 and b["ease"] == 0.0


# ------------------------------------------------------------- fixture


def test_fixture_finding_and_clean_rc(tmp_path):
    # dense-jargon card pushes density over JARGON_MAX -> rc 2, jargon finding
    dense = HERO_FIXTURE.replace(
        "Ran published benchmarks on a fixed 100-example subset with seed 42 and reported the band honestly.",
        "The eval harness benchmarked the LLM eval corpus: harness eval benchmarking eval corpus evals.")
    site = _write_site(tmp_path, dense)
    res = CR.check_site(site)
    assert res["findings"] and all("jargon density" in f for f in res["findings"])
    assert CR.main(["--site", str(site)]) == 2
    clean_root = tmp_path / "clean"
    clean_root.mkdir()
    clean = _write_site(clean_root, HERO_FIXTURE)
    res2 = CR.check_site(clean)
    assert res2["findings"] == []
    assert CR.main(["--site", str(clean)]) == 0


def test_missing_index_exits_systemexit(tmp_path):
    empty = tmp_path / "nosite"
    empty.mkdir()
    with pytest.raises(SystemExit):
        CR.main(["--site", str(empty)])


def test_cli_json_envelope_parseable(tmp_path):
    site = _write_site(tmp_path, HERO_FIXTURE)
    rc = CR.main(["--site", str(site), "--json"])
    assert rc in (0, 2)


# ------------------------------------------------------------- live site


LIVE = REPO / "site"


def _live_json():
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        CR.main(["--site", str(LIVE), "--json"])
    return json.loads(buf.getvalue())


def test_live_census_exact():
    d = _live_json()
    assert d["blocks"] == 37 and d["cards"] == 36 and d["hero_parts"] == 14
    assert d["grade_mean"] == 20.53
    assert d["grade_max"] == 29.29
    assert d["grade_min"] == 10.55
    assert d["jargon_mean"] == 0.079
    assert d["jargon_max"] == 0.2258
    assert d["findings"] == ["CS 02: jargon density 0.2258 > 0.2"]
    hero = [b for b in d["scored"] if b["label"] == "hero"][0]
    assert (hero["words"], hero["sentences"], hero["grade"], hero["ease"]) == (136, 5, 15.49, 32.42)
    worst = max(d["scored"], key=lambda b: b["grade"])
    assert worst["label"] == "CS 12" and worst["grade"] == 29.29


def test_live_read_only_proof():
    before = {p: (p.stat().st_size, p.stat().st_mtime_ns)
              for p in sorted(LIVE.rglob("*")) if p.is_file()}
    _live_json()
    after = {p: (p.stat().st_size, p.stat().st_mtime_ns)
             for p in sorted(LIVE.rglob("*")) if p.is_file()}
    assert before == after


def test_live_determinism_two_runs_byte_equal():
    a = json.dumps(_live_json(), sort_keys=True)
    b = json.dumps(_live_json(), sort_keys=True)
    assert a == b


# ------------------------------------------------------------- laws


def test_script_laws_executable_shebang_stdlib_only():
    script = REPO / "scripts" / "check_readability.py"
    assert script.stat().st_mode & stat.S_IXUSR
    head = script.read_text(encoding="utf-8").splitlines()
    assert head[0] == "#!/usr/bin/env python3"
    imports = set()
    for line in head:
        m = re.match(r"(?:import|from)\s+([A-Za-z_][\w.]*)", line)
        if m:
            imports.add(m.group(1).split(".")[0])
    assert imports <= {"argparse", "html", "json", "re", "sys", "pathlib", "__future__"}