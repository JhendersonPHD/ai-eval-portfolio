#!/usr/bin/env python3
"""Tests for tools/portfolio_lazy_img_cli.py (Wave 387).

Pure tmp_path fixtures, offline, no clock, no network, no site/ writes.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parent
CLI = TOOLS / "portfolio_lazy_img_cli.py"
sys.path.insert(0, str(TOOLS))
import portfolio_lazy_img_cli as cli  # noqa: E402

HEAD = "<!doctype html><html><head><title>t</title></head><body>"
TAIL = "</body></html>"


def page(tmp_path: Path, body: str, name: str = "p.html") -> Path:
    p = tmp_path / name
    p.write_text(HEAD + "\n" + body + "\n" + TAIL, encoding="utf-8")
    return p


def laws(findings):
    from collections import Counter
    return Counter(f["law"] for f in findings)


# ---------------------------------------------------------------- L1


def test_l1_fires_when_high_hints_exceed_one(tmp_path):
    p = page(tmp_path, '<img src="a.webp" loading="lazy" fetchpriority="high">'
                       '<img src="b.webp" fetchpriority="high">')
    res = cli.run([str(p)], [], 1)
    assert res["by_law"]["L1"] == 1
    assert "2 <img fetchpriority" in res["findings"][0]["detail"]
    assert res["findings"][0]["line"] == 2  # first offender's line


def test_l1_case_insensitive_high_keyword(tmp_path):
    p = page(tmp_path, '<img src="a.webp" fetchpriority="HIGH">'
                       '<img src="b.webp" fetchpriority="High">')
    assert cli.run([str(p)], [], 1)["by_law"]["L1"] == 1


def test_l1_quoted_and_unquoted_values_both_counted(tmp_path):
    p = page(tmp_path, '<img src="a.webp" fetchpriority=high>'
                       '<img src="b.webp" fetchpriority="high">')
    assert cli.run([str(p)], [], 1)["by_law"]["L1"] == 1


def test_l1_silent_at_threshold_and_below(tmp_path):
    one = page(tmp_path, '<img src="a.webp" fetchpriority="high">', "one.html")
    assert cli.run([str(one)], [], 1)["by_law"]["L1"] == 0
    two = page(tmp_path, '<img src="a.webp" fetchpriority="high">'
                         '<img src="b.webp" fetchpriority="high">', "two.html")
    assert cli.run([str(two)], [], 2)["by_law"]["L1"] == 0  # --max-high 2


def test_l1_ignores_low_and_auto(tmp_path):
    p = page(tmp_path, '<img src="a.webp" fetchpriority="low">'
                       '<img src="b.webp" fetchpriority="auto">'
                       '<img src="c.webp" fetchpriority="high">')
    assert cli.run([str(p)], [], 1)["by_law"]["L1"] == 0


def test_l1_counts_per_page_not_globally(tmp_path):
    body = '<img src="a.webp" fetchpriority="high">'
    a = page(tmp_path, body, "a.html")
    b = page(tmp_path, body, "b.html")
    assert cli.run([str(a), str(b)], [], 1)["by_law"]["L1"] == 0


def test_l1_source_high_does_not_dilute_img_count(tmp_path):
    # fetchpriority on <source> is inert (L2) — it must NOT also dilute L1.
    p = page(tmp_path, '<picture><source srcset="x.avif" fetchpriority="high">'
                       '<img src="a.webp" fetchpriority="high"></picture>')
    res = cli.run([str(p)], [], 1)
    assert res["by_law"]["L1"] == 0
    assert res["by_law"]["L2"] == 1


# ---------------------------------------------------------------- L2


def test_l2_fires_on_source_and_picture(tmp_path):
    p = page(tmp_path, '<source srcset="a.avif" loading="lazy" decoding="async">'
                       '<picture fetchpriority="high"><img src="a.webp"></picture>')
    res = cli.run([str(p)], [], 1)
    assert res["by_law"]["L2"] == 3
    for f in res["findings"]:
        assert "no such attribute exists" in f["detail"]


def test_l2_img_hints_never_fire_l2(tmp_path):
    p = page(tmp_path, '<img src="a.webp" loading="lazy" decoding="async" '
                       'fetchpriority="high">')
    assert cli.run([str(p)], [], 1)["by_law"]["L2"] == 0


def test_l2_reports_value_verbatim(tmp_path):
    p = page(tmp_path, '<source srcset="a.avif" fetchpriority="HIGH">')
    d = cli.run([str(p)], [], 1)["findings"][0]["detail"]
    assert 'fetchpriority="HIGH"' in d  # evidence keeps the file's spelling


# ---------------------------------------------------------------- L3


def test_l3_fail_open_direction(tmp_path):
    p = page(tmp_path, '<img src="a.webp" loading="eager" loading="lazy">')
    f = cli.run([str(p)], [], 1)["findings"][0]
    assert f["law"] == "L3"
    assert "effective=eager" in f["detail"]
    assert "fail-open" in f["detail"]
    assert "silently" not in f["detail"]  # no double-labeling


def test_l3_false_positive_direction(tmp_path):
    p = page(tmp_path, '<img src="a.webp" loading="lazy" loading="eager">')
    f = cli.run([str(p)], [], 1)["findings"][0]
    assert "effective=lazy" in f["detail"]
    assert "false positive" in f["detail"]


def test_l3_threeway_dup_detail(tmp_path):
    p = page(tmp_path, '<img src="a.webp" fetchpriority="low" fetchpriority="high" '
                       'fetchpriority="auto">')
    f = cli.run([str(p)], [], 1)["findings"][0]
    assert "3 times" in f["detail"]
    assert "('low', 'high', 'auto')" in f["detail"]
    assert "effective=low" in f["detail"]
    assert "dict(attrs) read sees auto" in f["detail"]


def test_l3_identical_duplicates_fire_without_direction_note(tmp_path):
    p = page(tmp_path, '<img src="a.webp" loading="lazy" loading="lazy">')
    f = cli.run([str(p)], [], 1)["findings"][0]
    assert "fail-open" not in f["detail"] and "effective=" not in f["detail"]


def test_first_value_is_browsers_not_dicts(tmp_path):
    # The regression this law exists for: html.parser keeps duplicate pairs in
    # ORDER, so dict(attrs) silently keeps the LAST one while the browser keeps
    # the FIRST. Pin both readings.
    from html.parser import HTMLParser

    class Grab(HTMLParser):
        def handle_starttag(self, tag, attrs):
            self.pairs = attrs

    g = Grab()
    g.feed('<img src="a.webp" loading="eager" loading="lazy">')
    loadings = [pr for pr in g.pairs if pr[0] == "loading"]
    assert loadings == [("loading", "eager"), ("loading", "lazy")]
    assert dict(g.pairs)["loading"] == "lazy"      # what incumbents read
    t = cli.parse_html('<img loading="eager" loading="lazy">')[0]
    assert t.first("loading") == "eager"           # what the browser applies
    assert t.all_of("loading")[-1] == "lazy"


# ---------------------------------------------------------------- L4


def test_l4_data_uri_and_empty(tmp_path):
    p = page(tmp_path, '<img src="data:image/svg+xml;base64,PHN2" loading="lazy">'
                       '<img src="" loading="lazy">')
    res = cli.run([str(p)], [], 1)
    assert res["by_law"]["L4"] == 2
    joined = " ".join(f["detail"] for f in res["findings"])
    assert "PHN2" in joined and "<empty>" in joined  # base64 case preserved


def test_l4_about_blank(tmp_path):
    p = page(tmp_path, '<img src="about:blank" loading="lazy">')
    assert cli.run([str(p)], [], 1)["by_law"]["L4"] == 1


def test_l4_missing_src_not_counted(tmp_path):
    p = page(tmp_path, '<img loading="lazy">')
    assert cli.run([str(p)], [], 1)["by_law"]["L4"] == 0


def test_l4_eager_data_uri_not_counted(tmp_path):
    p = page(tmp_path, '<img src="data:image/png;base64,AA" loading="eager">')
    assert cli.run([str(p)], [], 1)["by_law"]["L4"] == 0


# ---------------------------------------------------------------- parser / masking


def test_script_body_markup_is_invisible(tmp_path):
    p = page(tmp_path, '<script>var x = \'<img src="data:," loading="lazy" '
                       'fetchpriority="high" fetchpriority="high">\';</script>'
                       '<img src="a.webp" fetchpriority="high">')
    res = cli.run([str(p)], [], 1)
    assert res["findings"] == []
    assert res["census"]["imgs"] == 1


def test_self_closing_img_collected(tmp_path):
    p = page(tmp_path, '<img src="a.webp" fetchpriority="high"/>'
                       '<img src="b.webp" fetchpriority="high"/>')
    assert cli.run([str(p)], [], 1)["by_law"]["L1"] == 1


# ---------------------------------------------------------------- CLI surface


def test_clean_dirty_fixtures_pinned():
    ex = TOOLS / "portfolio_lazy_img_examples"
    clean = cli.run([str(ex / "clean.html")], [], 1)
    assert clean["findings"] == [] and clean["census"]["imgs"] == 5
    dirty = cli.run([str(ex / "dirty.html")], [], 1)
    assert dirty["by_law"] == {"L1": 1, "L2": 3, "L3": 2, "L4": 2}


def test_determinism_byte_equal(tmp_path):
    ex = TOOLS / "portfolio_lazy_img_examples"
    args = [str(ex / "dirty.html"), str(ex / "clean.html")]
    outs = []
    for _ in range(3):
        res = cli.run(args, [], 1)
        outs.append(json.dumps({"findings": res["findings"], "by_law": res["by_law"],
                                "census": res["census"]}, sort_keys=True, indent=2))
    assert outs[0] == outs[1] == outs[2]


def test_root_scan_sorted_and_only_html(tmp_path):
    (tmp_path / "z.html").write_text(HEAD + '<img src="a.webp" fetchpriority="high">'
                                     '<img src="b.webp" fetchpriority="high">' + TAIL)
    (tmp_path / "a.htm").write_text(HEAD + '<img src="c.webp" fetchpriority="high">'
                                    '<img src="d.webp" fetchpriority="high">' + TAIL)
    (tmp_path / "notes.txt").write_text("fetchpriority=high fetchpriority=high")
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "deep.html").write_text(HEAD + "<img src='e.webp'>" + TAIL)
    res = cli.run([], [str(tmp_path)], 1)
    assert res["census"]["pages_scanned"] == 3          # .html,.htm,sub/deep; no .txt
    assert res["by_law"]["L1"] == 2
    pages = [f["page"] for f in res["findings"]]
    assert pages == sorted(pages)


def test_fixture_and_root_dedupe(tmp_path):
    p = page(tmp_path, '<img src="a.webp" fetchpriority="high">'
                       '<img src="b.webp" fetchpriority="high">')
    res = cli.run([str(p)], [str(tmp_path)], 1)
    assert res["census"]["pages_scanned"] == 1  # root skips the fixture file


def test_json_out_file(tmp_path):
    p = page(tmp_path, '<img src="a.webp" fetchpriority="high">'
                       '<img src="b.webp" fetchpriority="high">')
    out = tmp_path / "res.json"
    rc = subprocess.run([sys.executable, str(CLI), "--fixture", str(p),
                         "--json-out", str(out)],
                        capture_output=True, text=True).returncode
    assert rc == 1
    doc = json.loads(out.read_text())
    assert doc["schema_version"] == "l3-portfolio/lazy-img-policy/v1"
    assert doc["by_law"]["L1"] == 1


def test_rc0_on_clean_page():
    ex = TOOLS / "portfolio_lazy_img_examples"
    r = subprocess.run([sys.executable, str(CLI), "--fixture", str(ex / "clean.html")],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "none" in r.stdout


def test_input_law_rc2(tmp_path):
    assert subprocess.run([sys.executable, str(CLI)], capture_output=True).returncode == 2
    bad = tmp_path / "f.txt"
    bad.write_text("x")
    assert subprocess.run([sys.executable, str(CLI), "--fixture", str(bad)],
                          capture_output=True).returncode == 2
    assert subprocess.run([sys.executable, str(CLI),
                           "--fixture", str(tmp_path / "nope.html")],
                          capture_output=True).returncode == 2
    assert subprocess.run([sys.executable, str(CLI), "--root", str(tmp_path / "nodir")],
                          capture_output=True).returncode == 2
    p = page(tmp_path, '<img src="a.webp">')
    assert subprocess.run([sys.executable, str(CLI), "--fixture", str(p),
                           "--max-high", "0"], capture_output=True).returncode == 2


def test_max_high_override_via_cli(tmp_path):
    p = page(tmp_path, '<img src="a.webp" fetchpriority="high">'
                       '<img src="b.webp" fetchpriority="high">')
    assert subprocess.run([sys.executable, str(CLI), "--fixture", str(p),
                           "--max-high", "2"], capture_output=True).returncode == 0


def test_md_output_contains_table_and_census(tmp_path):
    p = page(tmp_path, '<img src="a.webp" fetchpriority="high">'
                       '<img src="b.webp" fetchpriority="high">')
    r = subprocess.run([sys.executable, str(CLI), "--fixture", str(p)],
                       capture_output=True, text=True)
    assert "| L1 | priority_dilution |" in r.stdout
    assert "by_law: L1=1, L2=0, L3=0, L4=0" in r.stdout
