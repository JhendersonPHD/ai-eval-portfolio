"""W177 pins for scripts/check_case_study_readability.py — tmp_path fixtures only."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "scripts"))

import check_case_study_readability as m  # noqa: E402


def _page(tmp_path: Path, body: str, name: str = "cs01.html") -> Path:
    root = tmp_path / "site" / "case-studies"
    root.mkdir(parents=True, exist_ok=True)
    (root / name).write_text(
        f"<html><head><title>T</title><style>p{{color:red}}</style></head>"
        f"<body>{body}</body></html>",
        encoding="utf-8",
    )
    return tmp_path / "site"


def _audit(root: Path, **kw) -> dict:
    return m.audit(root, kw.get("glob", "case-studies/*.html"), kw.get("wpm", 200),
                   kw.get("long_words", 40), kw.get("cap_min", 15))


# --- sentence splitting ---------------------------------------------------

def test_decimal_and_abbreviation_do_not_split():
    sents = m.split_sentences("Latency fell from 6.5s to 2.1s. The fleet, e.g. mario, recovered. Done.")
    assert sents == ["Latency fell from 6.5s to 2.1s.",
                     "The fleet, e.g. mario, recovered.",
                     "Done."]


def test_bang_question_run_is_one_split():
    sents = m.split_sentences("Really?! Yes.")
    assert sents == ["Really?!", "Yes."]


def test_uppercase_digit_and_quote_after_period_start_new_sentence():
    sents = m.split_sentences("First. 42 more. \"Quoted here.\"")
    assert sents == ["First.", "42 more.", "\"Quoted here.\""]


# --- laws -----------------------------------------------------------------

def test_long_sentence_flags_r1_with_preview_and_words(tmp_path):
    long_sent = " ".join(["Word"] * 45) + "."
    root = _page(tmp_path, f"<p>Intro sentence here.</p><p>{long_sent}</p>")
    r = _audit(root)
    r1 = [f for f in r["findings"] if f["law"] == "R1"]
    assert len(r1) == 1
    assert r1[0]["words"] == 45 and r1[0]["preview"].startswith("Word Word")
    assert r["by_law"]["R1"] == 1


def test_threshold_boundary_40_not_flagged_41_flagged(tmp_path):
    s40 = " ".join(["W"] * 40) + "."
    s41 = " ".join(["W"] * 41) + "."
    root = _page(tmp_path, f"<p>{s40}</p><p>{s41}</p>")
    r = _audit(root)
    r1 = [f for f in r["findings"] if f["law"] == "R1"]
    assert len(r1) == 1 and r1[0]["words"] == 41


def test_custom_threshold(tmp_path):
    s = " ".join(["W"] * 25) + "."
    root = _page(tmp_path, f"<p>{s}</p>")
    assert [f for f in _audit(root, long_words=20)["findings"] if f["law"] == "R1"]
    assert [f for f in _audit(root, long_words=30)["findings"] if f["law"] == "R1"] == []


def test_under_200_words_flags_c1(tmp_path):
    root = _page(tmp_path, "<p>Only a few words here.</p>")
    r = _audit(root)
    c1 = [f for f in r["findings"] if f["law"] == "C1"]
    assert len(c1) == 1 and c1[0]["words"] == 5
    assert m.main(["--root", str(root), "--quiet"]) == 2


def test_over_cap_advisory_a1_does_not_drive_rc(tmp_path):
    body = " ".join(" ".join(["Word"] * 10) + "." for _ in range(301))  # 3010 words → 16 min
    root = _page(tmp_path, f"<p>{body}</p>")
    r = _audit(root)
    a1 = [a for a in r["advisories"] if a["law"] == "A1"]
    assert len(a1) == 1 and a1[0]["reading_time_min"] == 16
    assert r["findings"] == []
    assert m.main(["--root", str(root), "--quiet"]) == 0


# --- text extraction ------------------------------------------------------

def test_script_style_svg_text_excluded(tmp_path):
    root = _page(
        tmp_path,
        "<p>Real prose counts.</p>"
        "<script>var hidden='words in script';</script>"
        "<svg><text>svg words</text></svg>"
        "<template><p>template words</p></template>",
    )
    r = _audit(root)
    assert r["rows"][0]["word_count"] == 3  # Real prose counts.


def test_entities_decoded(tmp_path):
    root = _page(tmp_path, "<p>a &amp; b &lt;c&gt;</p>")
    r = _audit(root)
    # "a & b <c>" → words: a, &, b, <c> = 4 tokens
    assert r["rows"][0]["word_count"] == 4


def test_heading_counts_and_section_total(tmp_path):
    root = _page(tmp_path, "<h1>T</h1><h2>A</h2><h2>B</h2><h3>C</h3><p>text</p>")
    row = _audit(root)["rows"][0]
    assert (row["h1"], row["h2"], row["h3"], row["section_total"]) == (1, 2, 1, 4)


def test_reading_time_ceil_and_custom_wpm(tmp_path):
    body = " ".join(["word"] * 401) + "."
    root = _page(tmp_path, f"<p>{body}</p>")
    row = _audit(root)["rows"][0]
    assert row["reading_time_min"] == 3  # ceil(401/200)
    assert _audit(root, wpm=100)["rows"][0]["reading_time_min"] == 5  # ceil(401/100)


# --- CLI surface ----------------------------------------------------------

def test_bad_root_rc1(tmp_path):
    assert m.main(["--root", str(tmp_path / "nope"), "--quiet"]) == 1


def test_bad_wpm_rc1(tmp_path):
    root = _page(tmp_path, "<p>x</p>")
    assert m.main(["--root", str(root), "--wpm", "0", "--quiet"]) == 1


def test_default_glob_ignores_root_pages(tmp_path):
    root = tmp_path / "site"
    (root / "case-studies").mkdir(parents=True)
    (root / "index.html").write_text("<html><body>" + " ".join(["w"] * 500) + "</body></html>")
    (root / "case-studies" / "cs.html").write_text("<html><body>tiny</body></html>")
    r = _audit(root)
    assert r["pages_scanned"] == 1
    assert r["rows"][0]["page"] == "case-studies/cs.html"


def test_json_and_md_written_and_deterministic(tmp_path):
    body = " ".join(["Word"] * 350) + "."  # 350 words → 2 min, under cap
    long_sent = " ".join(["Word"] * 44) + "."
    root = _page(tmp_path, f"<p>{body}</p><p>{long_sent}</p>")
    j1, j2 = tmp_path / "a.json", tmp_path / "b.json"
    md = tmp_path / "a.md"
    assert m.main(["--root", str(root), "--json", str(j1), "--md", str(md), "--quiet"]) == 2
    assert m.main(["--root", str(root), "--json", str(j2), "--md", str(md), "--quiet"]) == 2
    assert j1.read_bytes() == j2.read_bytes()
    report = json.loads(j1.read_text())
    assert report["schema"] == "l3-portfolio/case-study-readability/v1"
    assert report["pages_scanned"] == 1
    text = md.read_text()
    assert "| page | words | read |" in text and "R1 `case-studies/cs01.html`" in text