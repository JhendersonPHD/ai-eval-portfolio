#!/usr/bin/env python3
"""W252 pins for check_case_study_word_budget.py.

Pure-stdlib, tmp_path fixtures only, no network, no clock. Pins the zone
priority model, the word tokenizer, half-up band math, every claim-parser
positive AND the two live prose false-positive shapes, all four laws
(B1-B4), all six advisories (A1-A6), corpus median, determinism, JSON/MD
report envelopes and the rc 0/1/2 contract.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_case_study_word_budget as wb  # noqa: E402

RATES = {"scan": 200.0, "avg": 238.0, "technical": 175.0}


def page(tmp: Path, name: str, body: str) -> Path:
    p = tmp / name
    p.write_text("<!doctype html><html><head><title>t</title></head><body>"
                 + body + "</body></html>", encoding="utf-8")
    return p


def run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "scripts"
                                                 / "check_case_study_word_budget.py")]
                          + args, capture_output=True, text=True)


# ---------------------------------------------------------------- zone model

def test_zone_priority_code_beats_main(tmp_path):
    p = page(tmp_path, "a.html",
             "<main><p>prose one two.</p>"
             "<pre><code>alpha beta gamma delta</code></pre></main>")
    r = wb.audit_page(p, 2500, 25.0, RATES)
    assert r["zone_words"]["code"] == 4
    assert r["zone_words"]["main"] == 3
    assert r["prose_words"] == 3  # code excluded from prose


def test_zone_priority_chrome_beats_main_when_nested(tmp_path):
    p = page(tmp_path, "a.html",
             "<main><nav>home about contact</nav><p>real body text here.</p></main>")
    r = wb.audit_page(p, 2500, 25.0, RATES)
    assert r["zone_words"]["chrome"] == 3
    assert r["zone_words"]["main"] == 4


def test_outer_chrome_contains_main_text(tmp_path):
    """Stack priority: <nav> wrapping <main> makes the main text chrome."""
    p = page(tmp_path, "a.html", "<nav><main>deep nested prose</main></nav>")
    r = wb.audit_page(p, 2500, 25.0, RATES)
    assert r["zone_words"]["chrome"] == 3
    assert r["zone_words"]["main"] == 0
    assert r["had_main"] is False  # falls back to A1 path


def test_head_script_style_svg_excluded(tmp_path):
    p = page(tmp_path, "a.html",
             "<head><style>.x{content:'ghost words here'}</style></head>"
             "<main><p>one two three.</p><script>var secretfour = 'word';</script>"
             "<svg><text>vector words</text></svg>"
             "<noscript>noscript words</noscript></main>")
    r = wb.audit_page(p, 2500, 25.0, RATES)
    assert r["total_visible_words"] == 3
    assert "ghost words here" not in json.dumps(r)


def test_button_and_meta_not_visible(tmp_path):
    p = page(tmp_path, "a.html", "<main><p>keep keep.</p><button>click me</button>"
                                 "<meta name='x' content='invisible'></main>")
    r = wb.audit_page(p, 2500, 25.0, RATES)
    assert r["prose_words"] == 2


def test_void_tags_do_not_swallow_zone(tmp_path):
    p = page(tmp_path, "a.html",
             "<main><img src='x.png'><p>after image words.</p></main>")
    r = wb.audit_page(p, 2500, 25.0, RATES)
    assert r["zone_words"]["main"] == 3


def test_article_counts_as_main(tmp_path):
    p = page(tmp_path, "a.html", "<article><p>article prose words.</p></article>")
    r = wb.audit_page(p, 2500, 25.0, RATES)
    assert r["zone_words"]["main"] == 3


def test_unbalanced_closer_ignored(tmp_path):
    p = page(tmp_path, "a.html", "<main></div></span><p>still prose here.</p></main>")
    r = wb.audit_page(p, 2500, 25.0, RATES)
    assert r["prose_words"] == 3  # closer junk must not crash or eat text


def test_entities_decoded_before_wording(tmp_path):
    p = page(tmp_path, "a.html",
             "<main><p>alpha&nbsp;beta &amp; caf&eacute;.</p></main>")
    r = wb.audit_page(p, 2500, 25.0, RATES)
    assert r["prose_words"] == 3  # nbsp splits tokens; bare & has no letter


# ------------------------------------------------------------- word tokens

def test_punctuation_only_not_words(tmp_path):
    p = page(tmp_path, "a.html", "<main><p>... --- *** real word</p></main>")
    r = wb.audit_page(p, 2500, 25.0, RATES)
    assert r["prose_words"] == 2


def test_hyphenated_and_slash_count_one(tmp_path):
    p = page(tmp_path, "a.html", "<main><p>vLLM-style run/through 42ms</p></main>")
    r = wb.audit_page(p, 2500, 25.0, RATES)
    assert r["prose_words"] == 3


# ------------------------------------------------------------- band math

def test_half_up_rounding():
    assert wb.half_up(3.5) == 4
    assert wb.half_up(3.49) == 3
    assert wb.half_up(0.5) == 1
    assert wb.half_up(0.49) == 0


def test_band_minutes_models():
    # scan/avg price prose only; technical prices prose + half code
    m = wb.band_minutes(1000, 0, RATES)
    assert m == {"scan": 5, "avg": 4, "technical": 6}  # 1000/175=5.71→6
    m2 = wb.band_minutes(476, 500, RATES)
    assert m2["avg"] == 2 and m2["technical"] == 4  # (476+250)/175=4.15
    assert wb.band_minutes(0, 999, RATES) == {"scan": 0, "avg": 0, "technical": 3}


def test_custom_rates_change_bands(tmp_path):
    p = page(tmp_path, "a.html", "<main><p>" + " ".join(
        f"w{i}." for i in range(500)) + "</p></main>")
    fast = wb.audit_page(p, 100000, 25.0, {"scan": 1000.0, "avg": 1000.0,
                                           "technical": 1000.0})
    assert fast["minutes"]["avg"] == 1  # 500w/1000wpm=0.5→1 half-up


# ---------------------------------------------------------------- claim rx

def test_claim_variants():
    def cl(s):
        p = wb.ZoneText()
        p.feed("<main><p>" + s + "</p></main>")
        return wb.find_claims(p.parts)
    assert cl("6 min read")[0]["minutes"] == 6.0
    assert cl("— 4 mins read")[0]["minutes"] == 4.0
    assert cl("a 10-minute read")[0]["minutes"] == 10.0
    assert cl("Reading time: 8 minutes")[0]["minutes"] == 8.0
    assert cl("2.5 min read")[0]["minutes"] == 2.5
    assert len(cl("8 min read. The rest")) == 1


def test_claim_negatives_live_shapes():
    def cl(s):
        p = wb.ZoneText()
        p.feed("<main><p>" + s + "</p></main>")
        return wb.find_claims(p.parts)
    assert cl("Prioritized Fix Roadmap + 30-min Readout") == []
    assert cl("kick off with a 10-minute read-only repo handoff") == []
    assert cl("the reader reads 5 minutes of prose") == []


def test_claims_ignore_code_and_chrome(tmp_path):
    p = page(tmp_path, "a.html",
             "<main><pre>// 6 min read badge</pre><p>prose only here.</p></main>"
             "<footer>9 min read</footer>")
    r = wb.audit_page(p, 2500, 25.0, RATES)
    assert r["claims"] == []
    assert any(a["law"] == "A2_no_reading_time_claim" for a in r["advisories"])


# ------------------------------------------------------------------- laws

def test_b1_claim_mismatch(tmp_path):
    body = "<main><p>7 min read</p><p>" + " ".join(
        f"w{i}." for i in range(238 * 3)) + "</p></main>"
    p = page(tmp_path, "a.html", body)
    r = wb.audit_page(p, 100000, 25.0, RATES)
    laws = [f["law"] for f in r["findings"]]
    assert "B1_claim_mismatch" in laws  # claims 7, computes 3
    f = next(f for f in r["findings"] if f["law"] == "B1_claim_mismatch")
    assert f["claim_min"] == 7.0 and f["computed_avg_min"] == 3


def test_b1_within_tolerance_is_advisory(tmp_path):
    body = "<main><p>3 min read</p><p>" + " ".join(
        f"w{i}." for i in range(238 * 3)) + "</p></main>"
    p = page(tmp_path, "a.html", body)
    r = wb.audit_page(p, 100000, 25.0, RATES)
    assert not [f for f in r["findings"] if f["law"] == "B1_claim_mismatch"]
    assert any(a["law"] == "A3_claim_present" for a in r["advisories"])


def test_b2_over_word_budget(tmp_path):
    p = page(tmp_path, "a.html", "<main><p>" + " ".join(
        f"w{i}." for i in range(30)) + "</p></main>")
    r = wb.audit_page(p, 25, 25.0, RATES)
    assert any(f["law"] == "B2_over_word_budget" for f in r["findings"])
    r2 = wb.audit_page(p, 31, 25.0, RATES)
    assert not any(f["law"] == "B2_over_word_budget" for f in r2["findings"])


def test_b3_code_dominance(tmp_path):
    p = page(tmp_path, "a.html",
             "<main><p>short prose.</p><pre>" + " ".join(
                 f"tok{i}" for i in range(50)) + "</pre></main>")
    r = wb.audit_page(p, 2500, 25.0, RATES)
    assert any(f["law"] == "B3_code_dominance" for f in r["findings"])
    # prose-heavy page: no B3
    p2 = page(tmp_path, "b.html",
              "<main><p>" + " ".join(f"w{i}." for i in range(60)) + "</p>"
              "<pre>" + " ".join(f"tok{i}" for i in range(50)) + "</pre></main>")
    assert not any(f["law"] == "B3_code_dominance"
                   for f in wb.audit_page(p2, 2500, 25.0, RATES)["findings"])


def test_b4_no_visible_prose(tmp_path):
    p = page(tmp_path, "a.html", "<main><pre>only code</pre><nav>links</nav></main>")
    r = wb.audit_page(p, 2500, 25.0, RATES)
    assert any(f["law"] == "B4_no_visible_prose" for f in r["findings"])


def test_clean_page_zero_findings(tmp_path):
    p = page(tmp_path, "a.html", "<main><h1>Title</h1><p>" + " ".join(
        f"w{i}." for i in range(300)) + "</p></main><footer>foot</footer>")
    r = wb.audit_page(p, 2500, 25.0, RATES)
    assert r["findings"] == []


# ------------------------------------------------------------ advisories

def test_a1_no_main_landmark(tmp_path):
    p = page(tmp_path, "a.html", "<div><p>no landmark here.</p></div>")
    r = wb.audit_page(p, 2500, 25.0, RATES)
    assert any(a["law"] == "A1_no_main_landmark" for a in r["advisories"])
    assert r["zone_words"]["other"] == 3


def test_a5_outlier_vs_median(tmp_path):
    small = "<main><p>" + " ".join(f"w{i}." for i in range(250)) + "</p></main>"
    for n in ("a.html", "b.html", "c.html"):
        page(tmp_path, n, small)
    page(tmp_path, "big.html", "<main><p>" + " ".join(
        f"w{i}." for i in range(900)) + "</p></main>")
    rep = wb.audit(tmp_path, ["*.html"], [], 5000, 25.0, RATES)
    out = [a for a in rep["advisories"] if a["law"] == "A5_outlier_vs_median"]
    assert len(out) == 1 and out[0]["page"].endswith("big.html")
    assert rep["prose_median"] == 250.0


def test_a5_needs_three_pages(tmp_path):
    page(tmp_path, "a.html", "<main><p>" + " ".join(
        f"w{i}." for i in range(250)) + "</p></main>")
    page(tmp_path, "b.html", "<main><p>" + " ".join(
        f"q{i}." for i in range(1200)) + "</p></main>")
    rep = wb.audit(tmp_path, ["*.html"], [], 99999, 25.0, RATES)
    assert not [a for a in rep["advisories"] if a["law"] == "A5_outlier_vs_median"]


def test_a6_band_spread(tmp_path):
    p = page(tmp_path, "a.html", "<main><p>" + " ".join(
        f"w{i}." for i in range(238 * 10)) + "</p><pre>" + " ".join(
        f"c{i}" for i in range(2000)) + "</pre></main>")
    r = wb.audit_page(p, 99999, 25.0, RATES)
    spread = abs(r["minutes"]["technical"] - r["minutes"]["scan"])
    assert spread >= 5
    assert any(a["law"] == "A6_band_spread" for a in r["advisories"])


def test_a4_under_200_not_double_punished(tmp_path):
    """W177 C1 owns the <200 finding; here it's advisory, prose>0."""
    p = page(tmp_path, "a.html", "<main><p>" + " ".join(
        f"w{i}." for i in range(50)) + "</p></main>")
    r = wb.audit_page(p, 2500, 25.0, RATES)
    assert r["findings"] == []
    assert any(a["law"] == "A4_under_200_words" for a in r["advisories"])


# ------------------------------------------------------------------ audit

def test_determinism_two_runs(tmp_path):
    for n in ("a.html", "b.html"):
        page(tmp_path, n, "<main><p>" + " ".join(
            f"w{i}." for i in range(300)) + "</p></main>")
    r1 = wb.audit(tmp_path, ["*.html"], [], 2500, 25.0, RATES)
    r2 = wb.audit(tmp_path, ["*.html"], [], 2500, 25.0, RATES)
    assert json.dumps(r1, sort_keys=True) == json.dumps(r2, sort_keys=True)


def test_pages_sorted_and_globs(tmp_path):
    page(tmp_path, "z.html", "<main><p>one two three.</p></main>")
    page(tmp_path, "a.html", "<main><p>one two three.</p></main>")
    sub = tmp_path / "cases"
    sub.mkdir()
    (sub / "c.html").write_text("<main><p>x y z.</p></main>", encoding="utf-8")
    rep = wb.audit(tmp_path, ["*.html", "cases/*.html"], [], 2500, 25.0, RATES)
    names = [Path(p["path"]).name for p in rep["per_page"]]
    assert names == ["a.html", "c.html", "z.html"]


def test_positional_files_included(tmp_path):
    p = page(tmp_path, "solo.html", "<main><p>one two three.</p></main>")
    empty = tmp_path / "nomatch"
    empty.mkdir()
    rep = wb.audit(empty, ["*.html"], [p], 2500, 25.0, RATES)
    assert rep["pages"] == 1


def test_no_pages_raises(tmp_path):
    try:
        wb.audit(tmp_path, ["*.html"], [], 2500, 25.0, RATES)
        raise AssertionError("expected FileNotFoundError")
    except FileNotFoundError as e:
        assert "no pages matched" in str(e)


def test_sentences_reuse_w177_quirk(tmp_path):
    p = page(tmp_path, "a.html",
             "<main><p>took 6.5s e.g. for vLLM-style recovery."
             " The next ran.</p></main>")
    r = wb.audit_page(p, 2500, 25.0, RATES)
    assert r["sentence_count"] == 2  # decimals/abbrevs do not split
    assert r["avg_sentence_words"] > 0


# -------------------------------------------------------------------- CLI

def test_cli_rc2_on_findings(tmp_path):
    page(tmp_path, "a.html", "<main><p>" + " ".join(
        f"w{i}." for i in range(2600)) + "</p></main>")
    r = run(["--root", str(tmp_path), "--glob", "*.html"])
    assert r.returncode == 2
    assert "B2_over_word_budget" in r.stdout
    assert r.stdout.startswith("# Case-study")


def test_cli_rc0_clean(tmp_path):
    page(tmp_path, "a.html", "<main><p>" + " ".join(
        f"w{i}." for i in range(400)) + "</p></main>")
    r = run(["--root", str(tmp_path), "--glob", "*.html"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert "## Findings" not in r.stdout


def test_cli_rc1_bad_root(tmp_path):
    r = run(["--root", str(tmp_path / "nope")])
    assert r.returncode == 1
    assert "root not a directory" in r.stderr


def test_cli_rc1_no_match(tmp_path):
    tmp_path.mkdir() if not tmp_path.exists() else None
    r = run(["--root", str(tmp_path), "--glob", "*.html"])
    assert r.returncode == 1
    assert "no pages matched" in r.stderr


def test_cli_quiet_empty_stdout(tmp_path):
    page(tmp_path, "a.html", "<main><p>one two three.</p></main>")
    r = run(["--root", str(tmp_path), "--glob", "*.html", "--quiet"])
    assert r.returncode == 0
    assert r.stdout == ""


def test_cli_json_envelope(tmp_path):
    page(tmp_path, "a.html", "<main><p>one two three.</p></main>")
    r = run(["--root", str(tmp_path), "--glob", "*.html", "--json"])
    d = json.loads(r.stdout)
    assert d["schema"] == "l3-portfolio/word-budget-reading-time/v1"
    assert d["pages"] == 1
    assert set(d["law_counts"]) <= {"B1_claim_mismatch", "B2_over_word_budget",
                                    "B3_code_dominance", "B4_no_visible_prose"}
    assert sorted(d["rates_wpm"]) == ["avg", "scan", "technical"]


def test_cli_md_reports_written(tmp_path):
    page(tmp_path, "a.html", "<main><p>one two three four five.</p></main>")
    r = run(["--root", str(tmp_path), "--glob", "*.html", "--md", "--quiet"])
    assert r.returncode == 0
    md = tmp_path / "reports" / "word-budget-reading-time-audit.md"
    js = tmp_path / "reports" / "word-budget-reading-time-audit.json"
    assert md.is_file() and js.is_file()
    text = md.read_text(encoding="utf-8")
    assert "|page|prose|code|chrome|scan 200|avg 238|tech 175|claim|" in text
    assert "|a|5|0|0|" in text
    d = json.loads(js.read_text(encoding="utf-8"))
    assert d["schema"] == wb.SCHEMA


def test_cli_bad_rates_rc1(tmp_path):
    page(tmp_path, "a.html", "<main><p>one two three.</p></main>")
    r = run(["--root", str(tmp_path), "--glob", "*.html", "--wpm-avg", "0"])
    assert r.returncode == 1
    assert "positive" in r.stderr


def test_cli_positional_file(tmp_path):
    p = page(tmp_path, "solo.html", "<main><p>one two three.</p></main>")
    r = run(["--root", str(tmp_path), str(p)])
    assert r.returncode == 0
    assert "solo" in r.stdout


def test_cli_max_words_override(tmp_path):
    page(tmp_path, "a.html", "<main><p>" + " ".join(
        f"w{i}." for i in range(400)) + "</p></main>")
    assert run(["--root", str(tmp_path), "--glob", "*.html",
                "--max-words", "300"]).returncode == 2
    assert run(["--root", str(tmp_path), "--glob", "*.html",
                "--max-words", "500"]).returncode == 0
