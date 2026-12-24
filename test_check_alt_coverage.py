"""MM2 W99 — pins for scripts/check_alt_coverage.py.

Strict SFW alt-text coverage + width/height gate. Synthetic tmp_path
fixtures only (NO dogfood paths), stdlib + pytest, no network.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent


def _load():
    spec = importlib.util.spec_from_file_location(
        "check_alt_coverage_w99", REPO / "scripts" / "check_alt_coverage.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


AC = _load()


def _page(tmp_path: Path, name: str, body: str) -> Path:
    site = tmp_path / "site"
    site.mkdir(exist_ok=True)
    (site / name).write_text(
        "<!doctype html><html><body>" + body + "</body></html>",
        encoding="utf-8")
    return site


# ---------------------------------------------------------------- judge_img

def test_c1_alt_missing():
    laws = AC.judge_img({"src": "a.png", "width": "10", "height": "10"},
                        allow_decorative=False, min_alt_chars=12,
                        min_alt_words=2)
    assert "alt_missing" in laws and "missing_dimensions" not in laws


def test_c2_alt_empty_strict_mode():
    laws = AC.judge_img({"src": "a.png", "alt": "", "width": "10",
                         "height": "10"}, allow_decorative=False,
                        min_alt_chars=12, min_alt_words=2)
    assert laws == ["alt_empty"]


def test_c2_alt_whitespace_is_empty():
    laws = AC.judge_img({"alt": "   ", "width": "5", "height": "5"},
                        allow_decorative=False, min_alt_chars=12,
                        min_alt_words=2)
    assert "alt_empty" in laws


def test_decorative_exempt_needs_role_declaration():
    bare = AC.judge_img({"alt": "", "width": "5", "height": "5"},
                        allow_decorative=True, min_alt_chars=12,
                        min_alt_words=2)
    assert bare == ["alt_empty"], "alt='' alone is not exempt"
    declared = AC.judge_img({"alt": "", "role": "presentation",
                             "width": "5", "height": "5"},
                            allow_decorative=True, min_alt_chars=12,
                            min_alt_words=2)
    assert declared == []
    aria = AC.judge_img({"alt": "", "aria-hidden": "true", "width": "5",
                         "height": "5"}, allow_decorative=True,
                        min_alt_chars=12, min_alt_words=2)
    assert aria == []


def test_decorative_exempt_still_requires_dimensions():
    laws = AC.judge_img({"alt": "", "role": "none"},
                        allow_decorative=True, min_alt_chars=12,
                        min_alt_words=2)
    assert laws == ["missing_dimensions"]


def test_c3_short_alt():
    laws = AC.judge_img({"alt": "bars", "width": "5", "height": "5"},
                        allow_decorative=False, min_alt_chars=12,
                        min_alt_words=2)
    assert "alt_not_descriptive" in laws


def test_c3_one_word_long_alt_still_flagged():
    laws = AC.judge_img({"alt": "chartchartchart", "width": "5",
                         "height": "5"}, allow_decorative=False,
                        min_alt_chars=12, min_alt_words=2)
    assert "alt_not_descriptive" in laws


def test_c3_placeholder_token():
    laws = AC.judge_img({"alt": "Logo", "width": "5", "height": "5"},
                        allow_decorative=False, min_alt_chars=12,
                        min_alt_words=2)
    assert "alt_not_descriptive" in laws


def test_c4_width_height_required():
    assert "missing_dimensions" in AC.judge_img(
        {"alt": "Latency curve across token budgets", "width": "640"},
        allow_decorative=False, min_alt_chars=12, min_alt_words=2)


def test_c4_rejects_zero_and_nonnumeric():
    for dims in ({"width": "0", "height": "10"},
                 {"width": "auto", "height": "10"},
                 {"width": "10", "height": ""}):
        laws = AC.judge_img(dict(alt="Latency curve across token budgets",
                                 **dims), allow_decorative=False,
                            min_alt_chars=12, min_alt_words=2)
        assert "missing_dimensions" in laws, dims


def test_clean_image_passes():
    laws = AC.judge_img(
        {"alt": "Reward hacking rate by verifier tier", "width": "760",
         "height": "440"}, allow_decorative=False, min_alt_chars=12,
        min_alt_words=2)
    assert laws == []


# ---------------------------------------------------------------- sfw_scan

def test_sfw_scan_hits_alt_words():
    assert AC.sfw_scan("an erotic render of a robot", "a.png") == "erotic"


def test_sfw_scan_case_insensitive_and_word_bounded():
    assert AC.sfw_scan("NUDE tones in the palette", "a.png") == "nude"
    # substring inside a legit word must NOT fire
    assert AC.sfw_scan("pipeline throughput analysis chart", "a.png") is None


def test_sfw_scan_hits_path_segments():
    assert AC.sfw_scan("chart of scores", "media/porn/x.png") == "porn"


# ---------------------------------------------------------------- audit_site

def test_audit_counts_and_sorts(tmp_path):
    site = _page(tmp_path, "b.html",
                 '<img src="x.png" alt="ok alt here words" width="4" height="4">'
                 '<img src="y.png">')
    _page(tmp_path, "a.html", '<img src="z.png" alt="too">')
    payload = AC.audit_site(site)
    assert payload["pages"] == 2 and payload["imgs"] == 3
    assert payload["clean"] is False
    assert [f["page"] for f in payload["findings"]] == sorted(
        f["page"] for f in payload["findings"])
    assert payload["summary"]["by_law"]["C1 alt_missing"] == 1


def test_audit_byte_identical_twice(tmp_path):
    site = _page(tmp_path, "p.html", '<img src="x.png" alt="hello">')
    a = json.dumps(AC.audit_site(site), indent=1)
    b = json.dumps(AC.audit_site(site), indent=1)
    assert a == b


def test_audit_relative_posix_paths(tmp_path):
    site = _page(tmp_path, "top.html", '<img src="x.png" alt="hi">')
    (site / "sub").mkdir()
    (site / "sub" / "deep.html").write_text(
        "<img src='a.png'>", encoding="utf-8")
    payload = AC.audit_site(site)
    assert payload["findings"][0]["page"] == "sub/deep.html"
    assert str(tmp_path) not in json.dumps(payload)


def test_audit_sfw_raises_before_payload(tmp_path):
    site = _page(tmp_path, "p.html",
                 '<img src="x.png" alt="an erotic chart of results" '
                 'width="4" height="4">')
    with pytest.raises(AC.SfwViolation):
        AC.audit_site(site)


# ---------------------------------------------------------------- main / rc

def test_main_rc0_clean(tmp_path):
    site = _page(tmp_path, "p.html",
                 '<img src="x.png" alt="Throughput curve for the fleet" '
                 'width="640" height="360">')
    rc = AC.main(["--site", str(site)])
    assert rc == 0


def test_main_rc1_findings(tmp_path):
    site = _page(tmp_path, "p.html", '<img src="x.png">')
    rc = AC.main(["--site", str(site)])
    assert rc == 1


def test_main_rc2_missing_site(tmp_path):
    assert AC.main(["--site", str(tmp_path / "nope")]) == 2


def test_main_rc3_sfw_and_no_files_written(tmp_path):
    site = _page(tmp_path, "p.html",
                 '<img src="x.png" alt="a porn grade rubric chart" '
                 'width="4" height="4">')
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    rc = AC.main(["--site", str(site), "--md-out", str(md),
                  "--json-out", str(js)])
    assert rc == 3
    assert not md.exists() and not js.exists()


def test_main_json_out_and_md_out_roundtrip(tmp_path):
    site = _page(tmp_path, "p.html", '<img src="x.png" alt="hi">')
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    rc = AC.main(["--site", str(site), "--json-out", str(js),
                  "--md-out", str(md)])
    assert rc == 1
    payload = json.loads(js.read_text(encoding="utf-8"))
    assert payload["schema"] == AC.SCHEMA
    assert md.read_text(encoding="utf-8").startswith("# Portfolio alt-text")


def test_main_single_page(tmp_path):
    site = _page(tmp_path, "p.html", '<img src="x.png">')
    (site / "q.html").write_text("<p>no imgs</p>", encoding="utf-8")
    rc = AC.main(["--site", str(site), "--page", "q.html"])
    assert rc == 0
