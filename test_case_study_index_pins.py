#!/usr/bin/env python3
"""Wave 88 pins — tools/case_study_index.py.

Root-level convention: importlib unique-spec load, tmp_path fixtures only,
no RNG/clock. Hand-computed anchors:

  page_a: h1 "Guide Title" (2 words) + p "one two three four five" (5)
          + h2 "Sec One" (2) = 9; <script> 6 tokens, <nav> 3, <footer> 3
          — all EXCLUDED. wpm 200 -> max(1, ceil(9/200)) = 1; wpm 3 -> 3.
  page_b: h1 "Ent &amp; Dash" -> 2 words ("&" has no alnum);
          p "&mdash; &amp; 42 alpha beta" -> 3 ("—", "&" excluded;
          42/alpha/beta counted) => total 5.
  real repo: 6 case studies, qwen4 title starts
          "Local 3-Node Qwen4-35B-A3B Inference Pool", its second section is
          {"level": 2, "text": "Pillar 1 — MTP Speculative Decoding on a
          Local 3-Node Pool"} (em dash decoded from &mdash;), 13 sections
          (12 pre-surge headings + PF-4's "Verify this number in 60 seconds"
          h2); census totals words=13930 sections=80.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "case_study_index.py"
_spec = importlib.util.spec_from_file_location("w88_case_study_index", TOOL)
csi = importlib.util.module_from_spec(_spec)
sys.modules["w88_case_study_index"] = csi
_spec.loader.exec_module(csi)

PAGE_A = """<html><head><title>Head Title</title>
<style>.x { color: red }</style></head>
<body>
<h1>Guide Title</h1>
<p>one two three four five</p>
<script>var aaaa bbbb cccc dddd eeee ffff;</script>
<nav>zzz yyy xxx</nav>
<footer>foot words here</footer>
<h2 id="sec-1">Sec One</h2>
</body></html>
"""

PAGE_B = """<html><body>
<h1>Ent &amp; Dash</h1>
<p>&mdash; &amp; 42 alpha beta</p>
</body></html>
"""

PAGE_MULTILINE = """<html><body>
<h1>Pillar 1 &mdash;
  MTP Speculative
  Decoding</h1>
<p>x y</p>
</body></html>
"""

PAGE_NO_H1 = """<html><body><h2>Only h2</h2><p>x y z</p></body></html>"""

PAGE_EMPTY = """<html><body><p>no headings at all</p></body></html>"""

PAGE_NAV_HEAD = """<html><body>
<nav><h2>Nav Head</h2></nav>
<h1>Real Title</h1><p>a b c</p>
</body></html>
"""

CASE_STUDIES = REPO / "site" / "case-studies"


@pytest.fixture()
def page_a(tmp_path):
    p = tmp_path / "page-a.html"
    p.write_text(PAGE_A, encoding="utf-8")
    return p


@pytest.fixture()
def page_b(tmp_path):
    p = tmp_path / "page-b.html"
    p.write_text(PAGE_B, encoding="utf-8")
    return p


def _entries(files, wpm=200):
    return csi.build_index(files, wpm)


def test_word_count_law(page_a):
    # h1 (2) + p (5) + h2 "Sec One" (2) = 9; script/nav/footer excluded
    entry = _entries([page_a])[0]
    assert entry["word_count"] == 9
    assert entry["id"] == "page-a"


def test_entity_and_punctuation_law(page_b):
    entry = _entries([page_b])[0]
    assert entry["word_count"] == 5  # "&mdash;" and "&" never count
    assert entry["title"] == "Ent & Dash"  # convert_charrefs decoded


def test_reading_time_law(page_a):
    assert _entries([page_a])[0]["reading_time_minutes"] == 1  # ceil(7/200)
    assert _entries([page_a], wpm=3)[0]["reading_time_minutes"] == 3
    assert csi.reading_time(0, 200) == 1  # never zero
    assert csi.reading_time(400, 200) == 2
    assert csi.reading_time(401, 200) == 3


def test_multiline_heading_normalization(page_a, tmp_path):
    p = tmp_path / "page-m.html"
    p.write_text(PAGE_MULTILINE, encoding="utf-8")
    entry = _entries([p])[0]
    assert entry["title"] == "Pillar 1 — MTP Speculative Decoding"
    # single internal spaces, no lost words
    assert "  " not in entry["title"]


def test_heading_order_levels_ids(page_a):
    entry = _entries([page_a])[0]
    assert entry["title"] == entry["sections"][0]["text"] == "Guide Title"
    assert entry["sections"][1] == {"level": 2, "text": "Sec One",
                                    "id": "sec-1"}
    assert entry["section_count"] == 2


def test_heading_inside_skip_subtree_excluded(page_a, tmp_path):
    p = tmp_path / "page-n.html"
    p.write_text(PAGE_NAV_HEAD, encoding="utf-8")
    entry = _entries([p])[0]
    assert [s["text"] for s in entry["sections"]] == ["Real Title"]


def test_fail_closed(tmp_path, page_a):
    no_h1 = tmp_path / "no-h1.html"
    no_h1.write_text(PAGE_NO_H1, encoding="utf-8")
    with pytest.raises(ValueError, match="not h1"):
        csi.build_index([no_h1])
    empty = tmp_path / "empty.html"
    empty.write_text(PAGE_EMPTY, encoding="utf-8")
    with pytest.raises(ValueError, match="no headings"):
        csi.build_index([empty])
    for bad_wpm in (0, -5, 2.5, True):
        with pytest.raises(ValueError, match="wpm"):
            csi.build_index([page_a], wpm=bad_wpm)


def test_determinism_and_order(page_a, page_b):
    first = csi.build_summary([page_b, page_a])
    second = csi.build_summary([page_a, page_b])
    assert first == second  # input order irrelevant
    paths = [e["path"] for e in first["entries"]]
    assert paths == sorted(paths)  # ordered by path


def test_envelope_schema_and_laws(page_a):
    s = csi.build_summary([page_a])
    assert s["schema"] == "l3-portfolio/case-study-index/v1"
    assert s["wpm"] == 200
    assert s["census"]["files"] == 1
    assert s["census"]["total_words"] == 9
    assert any("ceil" in law for law in s["laws"])
    assert any("convert_charrefs" in law for law in s["laws"])


def test_markdown_render(page_a, tmp_path):
    s = csi.build_summary([page_a])
    md = csi.render_markdown(s)
    assert "| 9 | 1 | 2 |" in md  # summary table row (path col is the file)
    assert "## Guide Title" in md
    assert "  - Sec One `#sec-1`" in md  # h2 -> 2-space indent + anchor
    assert "- Guide Title" in md  # h1 at zero indent


def test_write_artifacts_roundtrip(page_a, tmp_path):
    out = tmp_path / "out"
    paths = csi.write_artifacts(out, [page_a])
    assert set(paths) == {"json", "md"}
    envelope = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert envelope == csi.build_summary([page_a])
    assert paths["md"].read_text(encoding="utf-8") == csi.render_markdown(
        envelope)


def test_main_rc0_json_parity_and_census(tmp_path, capsys):
    out = tmp_path / "out"
    rc = csi.main(["--files", str(REPO / "site/case-studies/"
                               "qwen4-3toad-mtp-cache-agent914.html"),
                   "--out-dir", str(out)])
    assert rc == 0
    line = capsys.readouterr().out
    assert line.startswith("CASE-STUDY-INDEX: files=1 words=")
    assert "wrote case_study_index.{json,md}" in line
    rc = csi.main(["--files", str(REPO / "site/case-studies/"
                               "qwen4-3toad-mtp-cache-agent914.html"),
                   "--out-dir", str(out), "--json"])
    stdout = capsys.readouterr().out
    assert json.loads(stdout) == json.loads(
        (out / "case_study_index.json").read_text(encoding="utf-8"))


def test_main_rc2_paths(tmp_path, capsys):
    # fail-closed page -> rc 2 with a named error on stderr
    bad = tmp_path / "no-h1.html"
    bad.write_text(PAGE_NO_H1, encoding="utf-8")
    assert csi.main(["--files", str(bad),
                     "--out-dir", str(tmp_path / "o1")]) == 2
    assert "no-h1.html" in capsys.readouterr().err
    # empty dir -> rc 2
    empty = tmp_path / "empty-dir"
    empty.mkdir()
    assert csi.main(["--case-studies", str(empty),
                     "--out-dir", str(tmp_path / "o2")]) == 2


def test_real_repo_integration():
    files = sorted(CASE_STUDIES.glob("*.html"))
    assert len(files) == 6
    entries = _entries(files)
    assert [e["path"] for e in entries] == sorted(e["path"] for e in entries)
    q = next(e for e in entries if "qwen4" in e["path"])
    assert q["path"] == ("site/case-studies/"
                         "qwen4-3toad-mtp-cache-agent914.html")
    assert q["title"].startswith("Local 3-Node Qwen4-35B-A3B Inference Pool")
    assert q["sections"][1] == {
        "level": 2,
        "text": "Pillar 1 — MTP Speculative Decoding on a Local 3-Node Pool",
        "id": q["sections"][1]["id"],
    }
    # 12 pre-surge headings (1 h1 + 10 h2 + 1 h3) + PF-4's "Verify this number in 60 seconds" h2
    assert q["section_count"] == 13
    s = csi.build_summary(files)
    assert s["census"]["total_words"] == 13930
    assert s["census"]["total_sections"] == 80
    assert all(e["word_count"] > 0 and e["reading_time_minutes"] >= 1
               for e in entries)


def test_repo_relative_path_law_outside_root(tmp_path):
    p = tmp_path / "stray.html"
    p.write_text(PAGE_A, encoding="utf-8")
    entry = _entries([p])[0]
    assert entry["path"] == str(p)  # not under repo root -> verbatim
