#!/usr/bin/env python3
"""check_heading_skip_order.py unit tests (W368).

Pins the content layer the regex siblings cannot see: G1 skip (h1->h3,
h2->h4 rises vs the PREVIOUS VISIBLE heading; descent + same-level legal;
first heading never a skip), G2 empty (no_content / whitespace_only /
zero_width_only / decorative_only kinds; aria-label + aria-labelledby +
img[alt] name rescue per accNAME precedence), A1 hidden (excluded from the
skip chain — a hidden h3 does NOT bridge an h1->h4 skip — rc-neutral),
script/style CDATA never text, flat-heading implicit close, comments and
<header> never match, unclosed-heading EOF flush, rc ladder 0/1/2, JSON
schema + byte-determinism, directory expansion. tmp_path fixtures only;
site/ is read-only dogfood, never written.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

TOOL = ROOT / "check_heading_skip_order.py"

import check_heading_skip_order as mod  # noqa: E402


def laws_of(text: str) -> list[tuple[str, str]]:
    return [(f["law"], f["kind"]) for f in mod.audit_text(text)]


def kinds_of(text: str) -> list[str]:
    return [f["kind"] for f in mod.audit_text(text) if f["law"] == "G2"]


# --- G1 skip law ---------------------------------------------------------

def test_g1_h1_to_h3_and_h2_to_h4_flagged():
    f = laws_of("<h1>A</h1>\n<h3>B</h3>\n<h2>C</h2>\n<h4>D</h4>\n")
    assert ("G1", "level_skip") in f
    skips = [x for x in mod.audit_text(
        "<h1>A</h1>\n<h3>B</h3>\n<h2>C</h2>\n<h4>D</h4>\n")
        if x["law"] == "G1"]
    assert len(skips) == 2
    assert skips[0]["detail"] == "h1 -> h3 skips a level"
    assert skips[1]["detail"] == "h2 -> h4 skips a level"
    assert skips[0]["line"] == 2 and skips[1]["line"] == 4


def test_g1_descent_same_level_and_adjacent_rise_legal():
    f = laws_of("<h4>A</h4>\n<h1>B</h1>\n<h2>C</h2>\n<h2>D</h2>\n"
                "<h3>E</h3>\n<h4>F</h4>\n")
    assert f == []


def test_first_heading_never_a_skip():
    # No predecessor -> never flagged (W346/W348 convention).
    assert laws_of("<h3>Only</h3>\n<h1>After</h1>\n") == []


# --- G2 empty law --------------------------------------------------------

def test_g2_kinds_no_content_whitespace_zero_width():
    assert kinds_of("<h2></h2>") == ["no_content"]
    assert kinds_of("<h2>   </h2>") == ["whitespace_only"]
    assert kinds_of("<h2>&nbsp;</h2>") == ["whitespace_only"]
    assert kinds_of("<h2>\u200b\u200d</h2>") == ["zero_width_only"]


def test_g2_decorative_only_alt_empty_media():
    assert kinds_of('<h2><img src="a.png" alt=""></h2>') == ["decorative_only"]
    assert kinds_of('<h2><img src="a.png"></h2>') == ["decorative_only"]


def test_g2_name_rescue_label_labelledby_alt():
    # accNAME precedence: aria-label > labelledby > content.
    assert kinds_of('<h2 aria-label="Real name"></h2>') == []
    assert kinds_of('<h2 aria-labelledby="t">x</h2><span id="t">Target</span>'
                    ) == []
    # labelledby resolving to EMPTY text does not rescue.
    assert kinds_of('<h2 aria-labelledby="t"></h2><span id="t"></span>'
                    ) == ["no_content"]
    assert kinds_of('<h2><img src="a.png" alt="Chart"></h2>') == []


def test_g2_script_cdata_is_not_text():
    assert kinds_of("<h2><script>var x = 1;</script></h2>") == ["no_content"]
    assert kinds_of("<h2><style>h2{}</style></h2>") == ["no_content"]


# --- A1 hidden law -------------------------------------------------------

def test_a1_hidden_excluded_from_skip_chain_and_rc_neutral():
    text = ('<h1>A</h1>\n<h3 hidden>B</h3>\n<h4>C</h4>\n')
    f = mod.audit_text(text)
    kinds = {(x["law"], x["kind"]) for x in f}
    assert ("A1", "hidden_heading") in kinds
    # hidden h3 does NOT bridge: h1 -> h4 still a skip.
    assert ("G1", "level_skip") in kinds
    assert [x["detail"] for x in f if x["law"] == "G1"] == \
        ["h1 -> h4 skips a level"]


def test_a1_triggers_aria_hidden_and_display_none():
    assert ("A1", "hidden_heading") in laws_of(
        '<h2 aria-hidden="true">A</h2>')
    assert ("A1", "hidden_heading") in laws_of(
        '<h2 style="DISPLAY:NONE">A</h2>')
    # hidden="false" is exempt (boolean-attribute escape hatch).
    assert ("A1", "hidden_heading") not in laws_of('<h2 hidden="false">A</h2>')


# --- parse laws ----------------------------------------------------------

def test_flat_heading_implicit_close():
    # <h3> STARTTAG while <h2> is open closes it (browser parity):
    # both headings audited separately; h2->h3 adjacent => no G1.
    assert laws_of("<h2>Real<h3>Next</h3>\n") == []
    # the closed h2 keeps its OWN text (not merged into h3).
    f = mod.audit_text("<h2>Real<h5>Deep</h5>\n")
    assert f and f[0]["law"] == "G1"
    assert f[0]["detail"] == "h2 -> h5 skips a level"


def test_comments_and_header_tag_never_match():
    text = "<!-- <h3>ghost</h3> -->\n<h2>Real</h2>\n<header>nav</header>\n"
    assert laws_of(text) == []


def test_unclosed_heading_flushed_at_eof():
    f = mod.audit_text("<h1>A</h1>\n<h5>B")  # no close tag at all
    assert ("G1", "level_skip") in [(x["law"], x["kind"]) for x in f]


# --- CLI: rc ladder, schema, determinism, expansion ----------------------

def site(root: Path, files: dict) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return root

def run(root: Path, *argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), str(root), *argv],
        capture_output=True, text=True, timeout=60)

def test_cli_rc_ladder_and_json_schema(tmp_path):
    clean = site(tmp_path / "clean", {"a.html": "<h1>OK</h1>\n<h2>Sub</h2>\n"})
    r = run(clean)
    assert r.returncode == 0, r.stderr
    assert "No findings" in r.stdout

    dirty = site(tmp_path / "dirty", {"a.html": "<h1>OK</h1>\n<h4>Skip</h4>\n"})
    r = run(dirty)
    assert r.returncode == 1
    r = run(dirty, "--format", "json")
    assert r.returncode == 1
    doc = json.loads(r.stdout)
    assert doc["schema"] == "l3-portfolio/check-heading-skip-order/v1"
    assert doc["census"]["skips"] == 1
    assert doc["findings"][0]["law"] == "G1"

    # Advisory-only page: A1 alone is rc-neutral (0), not a fail.
    adv = site(tmp_path / "adv", {"a.html": '<h1>OK</h1>\n<h2 hidden>x</h2>\n'})
    assert run(adv).returncode == 0

    missing = tmp_path / "nope"
    r = run(missing)
    assert r.returncode == 2
    assert "no such file" in r.stderr


def test_cli_determinism_and_out_file(tmp_path):
    root = site(tmp_path, {"a.html": "<h1>A</h1>\n<h3>B</h3>\n",
                           "b.html": "<h2></h2>\n"})
    r1 = run(root, "--format", "json")
    r2 = run(root, "--format", "json")
    assert r1.stdout == r2.stdout
    m1 = run(root).stdout
    m2 = run(root).stdout
    assert m1 == m2
    out = tmp_path / "report.md"
    r = run(root, "--out", str(out), "--quiet")
    assert r.returncode == 1 and r.stdout == ""
    assert out.exists() and "skip" in out.read_text().lower()


def test_cli_directory_expansion_sorted_html_and_htm(tmp_path):
    root = tmp_path / "corpus"
    (root / "z").mkdir(parents=True)
    (root / "a.html").write_text("<h1>A</h1>\n<h3>B</h3>\n")
    (root / "z" / "b.htm").write_text("<h1>C</h1>\n<h4>D</h4>\n")
    (root / "skip.txt").write_text("<h9>ignored</h9>\n")
    r = run(root, "--format", "json")
    doc = json.loads(r.stdout)
    files = [f["file"] for f in doc["findings"]]
    # findings sorted cross-file; both html and htm expanded, txt not scanned
    assert any(f.endswith("a.html") for f in files)
    assert any(f.endswith("b.htm") for f in files)
    assert doc["census"]["files_total"] == 2
