"""W361 — test suite for tools/check_landmark_skip.py (semantic landmark &
skip-link checker; basename/module discipline)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "check_landmark_skip.py"
EXAMPLE = HERE / "tools" / "check_landmark_skip_example.html"


def _load():
    spec = importlib.util.spec_from_file_location("check_landmark_skip_w361",
                                                  TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


LS = _load()

BASE = '''<!doctype html>
<html lang="en">
<head><title>t</title></head>
<body>
%s
</body>
</html>
'''


def a(href, text="x", cls=None):
    # None = attribute absent
    c = ' class="%s"' % cls if cls else ""
    return '<a href="%s"%s>%s</a>\n' % (href, c, text)


def nav(label=None, labelledby=None, text='<a href="/x">X</a>'):
    extra = ""
    if label is not None:
        extra += ' aria-label="%s"' % label
    if labelledby is not None:
        extra += ' aria-labelledby="%s"' % labelledby
    return "<nav%s>%s</nav>\n" % (extra, text)


def main_el(id_=None, text="<p>m</p>"):
    i = ' id="%s"' % id_ if id_ else ""
    return "<main%s>%s</main>\n" % (i, text)


def page(*parts: str) -> str:
    return BASE % "".join(parts)


def line_of(txt: str, needle: str) -> int:
    return 1 + txt[:txt.index(needle)].count("\n")


CLEAN = [a("#content", "Skip to content"),
         nav(label="Primary"),
         main_el(id_="content")]


# P1 ----------------------------------------------------------------------
def test_clean_base_silent():
    r = LS.check(page(*CLEAN))
    assert r["findings"] == []
    assert r["advisories"] == []
    assert r["rc"] == 0


# P2 ----------------------------------------------------------------------
def test_m1_main_missing_fires():
    txt = page(a("#content", "Skip"), nav(label="Primary"))
    r = LS.check(txt)
    laws = [f["law"] for f in r["findings"]]
    assert "main_missing" in laws
    f = next(f for f in r["findings"] if f["law"] == "main_missing")
    assert f["line"] == 0
    assert r["rc"] == 1


# P3 ----------------------------------------------------------------------
def test_m1_silent_with_main():
    r = LS.check(page(*CLEAN))
    assert "main_missing" not in [f["law"] for f in r["findings"]]
    assert r["census"]["main_elements"] == 1


# P4 ----------------------------------------------------------------------
def test_m2_main_multiple_fires_on_second():
    txt = page(a("#content", "Skip"), nav(label="Primary"),
               main_el(id_="content"), main_el(text="<p>second</p>"))
    r = LS.check(txt)
    m2 = [f for f in r["findings"] if f["law"] == "main_multiple"]
    assert len(m2) == 1
    assert m2[0]["line"] == line_of(txt, "<main><p>second</p></main>")


# P5 ----------------------------------------------------------------------
def test_m2_silent_with_single_main():
    r = LS.check(page(*CLEAN))
    assert "main_multiple" not in [f["law"] for f in r["findings"]]


# P6 ----------------------------------------------------------------------
def test_n1_nav_missing_fires():
    txt = page(a("#content", "Skip"), main_el(id_="content"))
    r = LS.check(txt)
    f = next(f for f in r["findings"] if f["law"] == "nav_missing")
    assert f["line"] == 0
    assert "bypassable" in f["detail"]


# P7 ----------------------------------------------------------------------
def test_n2_nav_unlabeled_fires():
    txt = page(a("#content", "Skip"), nav(), main_el(id_="content"))
    r = LS.check(txt)
    f = next(f for f in r["findings"] if f["law"] == "nav_unlabeled")
    assert "aria-label" in f["detail"]
    assert f["line"] == line_of(txt, "<nav><a")


# P8 ----------------------------------------------------------------------
def test_n2_silent_with_label_or_labelledby():
    for kw in ({"label": "Primary"}, {"labelledby": "nav-title"}):
        r = LS.check(page(a("#content", "Skip"), nav(**kw),
                          main_el(id_="content")))
        assert "nav_unlabeled" not in [f["law"] for f in r["findings"]]
        assert r["rc"] == 0
        assert r["census"]["labelled_navs"] == 1


# P9 ----------------------------------------------------------------------
def test_s1_skip_link_missing_fires():
    txt = page(nav(label="Primary"), main_el(id_="content"))
    r = LS.check(txt)
    f = next(f for f in r["findings"] if f["law"] == "skip_link_missing")
    assert f["line"] == 0
    assert "2.4.1" in f["detail"]


# P10 ---------------------------------------------------------------------
def test_s2_skip_dead_target_fires():
    txt = page(a("#nope", "Skip"), nav(label="Primary"),
               main_el(id_="content"))
    r = LS.check(txt)
    f = next(f for f in r["findings"] if f["law"] == "skip_dead_target")
    assert 'href="#nope"' in f["detail"]


# P11 ---------------------------------------------------------------------
def test_s2_silent_when_target_exists():
    r = LS.check(page(*CLEAN))
    assert "skip_dead_target" not in [f["law"] for f in r["findings"]]
    assert r["census"]["skip_links"] == 1

# P12 ---------------------------------------------------------------------
def test_a1_skip_link_not_first_rc_neutral(tmp_path):
    txt = page(a("/home", "Home"), a("#content", "Skip"),
               nav(label="Primary"), main_el(id_="content"))
    r = LS.check(txt)
    assert r["findings"] == []
    codes = [ad["law"] for ad in r["advisories"]]
    assert "skip_link_not_first" in codes
    p = tmp_path / "a1.html"
    p.write_text(txt, encoding="utf-8")
    assert LS.main([str(p), "--quiet"]) == 0


# P13 ---------------------------------------------------------------------
def test_census_exact():
    txt = page(a("#content", "Skip"), nav(label="Primary"),
               main_el(id_="content"), nav(), main_el())
    r = LS.check(txt)
    assert r["census"] == {"main_elements": 2, "nav_elements": 2,
                           "labelled_navs": 1, "skip_links": 1}


# P14 ---------------------------------------------------------------------
def test_by_law_and_rc_paths(tmp_path):
    txt = page(a("/home", "Home"), nav(), main_el(), main_el())
    r = LS.check(txt)
    assert r["by_law"] == {"main_multiple": 1, "nav_unlabeled": 1,
                          "skip_link_missing": 1}
    assert r["rc"] == 1
    assert LS.main([str(tmp_path / "missing.html"), "--quiet"]) == 2
    p = tmp_path / "clean.html"
    p.write_text(page(*CLEAN), encoding="utf-8")
    assert LS.main([str(p), "--quiet"]) == 0


# P15 ---------------------------------------------------------------------
def test_md_and_json_artifacts(tmp_path, monkeypatch):
    monkeypatch.setattr(LS, "REPORTS_DIR", tmp_path / "reports")
    assert LS.main([str(EXAMPLE), "--md", "--quiet"]) == 1
    md = (tmp_path / "reports" / "landmark-skip-audit.md").read_text(
        encoding="utf-8")
    js = json.loads((tmp_path / "reports" / "landmark-skip-audit.json")
                    .read_text(encoding="utf-8"))
    assert "Landmark & skip-link audit" in md
    assert "Verdict: 3 finding(s), 1 advisory(ies) - rc 1" in md
    assert js["schema"] == "l3-portfolio/landmark-skip/v1"


# P16 ---------------------------------------------------------------------
def test_example_census_and_findings_exact():
    r = LS.check(EXAMPLE.read_text(encoding="utf-8"))
    assert r["census"] == {"main_elements": 2, "nav_elements": 2,
                           "labelled_navs": 1, "skip_links": 2}
    assert [(f["law"], f["line"]) for f in r["findings"]] == [
        ("main_multiple", 16), ("nav_unlabeled", 19), ("skip_dead_target", 22)]
    assert [(ad["law"], ad["line"]) for ad in r["advisories"]] == [
        ("skip_link_not_first", 22)]
    assert r["by_law"] == {"main_multiple": 1, "nav_unlabeled": 1,
                           "skip_dead_target": 1}
    assert r["by_code"] == {"skip_link_not_first": 1}
    assert r["rc"] == 1


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
