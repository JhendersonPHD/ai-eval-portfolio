#!/usr/bin/env python3
"""Behavior tests for tools/check_meta_completeness.py (wave 303).

tmp_path fixture-driven tests of the meta QUALITY contract: canonical URL
(missing / whitespace-empty / relative / host mismatch / custom --base),
description length law (missing / empty / whitespace / too short / too long /
inclusive boundaries / entity+whitespace-collapsed measurement), og:title and
og:description non-empty, twitter:card allowed-value law (missing / empty /
unknown / all four documented types), attribute-order agnosticism, tag-case
insensitivity, deterministic (file, line, kind) sorting, 1-based tag line
accuracy, --include/--exclude scoping, hidden-dir skip, read_error, rc law
0/2/1, and the --json payload shape. Importlib unique-spec convention per
test_check_open_graph_meta.py; no sys.path binding. NO live-census pin — the
live corpus is verified via the CLI (anti-busywork gate).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "check_meta_completeness_wave303",
    HERE / "tools" / "check_meta_completeness.py",
)
mod = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(mod)

scan = mod.scan
scan_text = mod.scan_text
main = mod.main

BASE = "https://jonathonhendersonphd.com"
# 83 chars after normalization — inside [50, 165].
DESC = ("A reasonably long portfolio description that comfortably clears "
        "the fifty-character floor and the SERP cut.")

CLEAN = f"""<!doctype html>
<html><head>
<link rel="canonical" href="{BASE}/page.html">
<meta name="description" content="{DESC}">
<meta property="og:title" content="Fixture Page">
<meta property="og:description" content="A fixture.">
<meta name="twitter:card" content="summary_large_image">
</head><body><h1>Fixture</h1></body></html>
"""


def kinds(violations):
    return [v["kind"] for v in violations]


def _write(root: Path, name: str, text: str) -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


# ---------------------------------------------------------------- M0 clean


def test_clean_page_yields_no_violations():
    assert scan_text(CLEAN, "page.html") == []


def test_clean_corpus_scan_is_clean_rc0(tmp_path, capsys):
    _write(tmp_path, "page.html", CLEAN)
    rc = main(["--root", str(tmp_path)])
    assert rc == 0
    assert "0 violations" in capsys.readouterr().out


# ------------------------------------------------- M1 canonical URL laws


def test_canonical_missing():
    text = CLEAN.replace(
        f'<link rel="canonical" href="{BASE}/page.html">', "")
    v = scan_text(text, "page.html")
    assert kinds(v) == ["canonical_missing"]
    assert v[0]["line"] == 0


def test_canonical_whitespace_only_is_empty():
    text = CLEAN.replace(
        f'href="{BASE}/page.html"', 'href="   "')
    v = scan_text(text, "page.html")
    assert kinds(v) == ["canonical_empty"]


def test_canonical_relative_no_scheme():
    text = CLEAN.replace(f'href="{BASE}/page.html"', 'href="page.html"')
    v = scan_text(text, "page.html")
    assert kinds(v) == ["canonical_relative"]
    assert "no scheme://" in v[0]["detail"]


def test_canonical_host_mismatch():
    text = CLEAN.replace(BASE, "https://evil.example")
    v = scan_text(text, "page.html")
    assert kinds(v) == ["canonical_host_mismatch"]
    assert "evil.example" in v[0]["detail"]


def test_canonical_host_match_under_custom_base():
    text = CLEAN.replace(BASE, "https://other.example")
    assert scan_text(text, "page.html", base="https://other.example") == []


def test_canonical_host_case_insensitive():
    text = CLEAN.replace(BASE, "https://JONATHONHENDERSONPHD.COM")
    assert scan_text(text, "page.html") == []

# ------------------------------------------------ M2 description length


def test_description_missing():
    text = CLEAN.replace(f'<meta name="description" content="{DESC}">', "")
    v = scan_text(text, "page.html")
    assert kinds(v) == ["description_missing"]
    assert v[0]["line"] == 0


def test_description_empty_string():
    text = CLEAN.replace(f'content="{DESC}"', 'content=""')
    v = scan_text(text, "page.html")
    assert kinds(v) == ["description_empty"]


def test_description_whitespace_only_is_empty():
    text = CLEAN.replace(f'content="{DESC}"', 'content="  \n "')
    v = scan_text(text, "page.html")
    assert kinds(v) == ["description_empty"]


def test_description_too_short_reports_measured_length():
    text = CLEAN.replace(f'content="{DESC}"', 'content="too short"')
    v = scan_text(text, "page.html")
    assert kinds(v) == ["description_too_short"]
    assert "9 < --min-desc 50" in v[0]["detail"]


def test_description_too_long():
    text = CLEAN.replace(f'content="{DESC}"', f'content="{"x" * 166}"')
    v = scan_text(text, "page.html")
    assert kinds(v) == ["description_too_long"]
    assert "166 > --max-desc 165" in v[0]["detail"]


def test_description_boundaries_are_inclusive():
    lo = CLEAN.replace(f'content="{DESC}"', 'content="{}"'.format("y" * 50))
    hi = CLEAN.replace(f'content="{DESC}"', 'content="{}"'.format("z" * 165))
    assert scan_text(lo, "lo.html") == []
    assert scan_text(hi, "hi.html") == []


def test_description_length_measured_after_entity_and_whitespace_norm():
    # raw length 90, normalized 42 ("&amp;" x12 -> 12 chars, plus 30 x)
    raw = "&amp;" * 12 + "x" * 30
    assert len(raw) == 90
    text = CLEAN.replace(f'content="{DESC}"', f'content="{raw}"')
    v = scan_text(text, "page.html")
    assert kinds(v) == ["description_too_short"]
    assert "42 < --min-desc 50" in v[0]["detail"]


def test_description_length_custom_min_max_flags():
    text = CLEAN.replace(f'content="{DESC}"', 'content="{}"'.format("w" * 20))
    assert scan_text(text, "page.html", min_desc=10, max_desc=25) == []
    assert kinds(scan_text(text, "page.html")) == ["description_too_short"]


# ------------------------------------------------------- M3 og:title laws


def test_og_title_missing():
    text = CLEAN.replace('<meta property="og:title" content="Fixture Page">', "")
    v = scan_text(text, "page.html")
    assert kinds(v) == ["og_title_missing"]
    assert v[0]["line"] == 0


def test_og_title_whitespace_only_is_empty():
    text = CLEAN.replace('content="Fixture Page"', 'content="   "')
    v = scan_text(text, "page.html")
    assert kinds(v) == ["og_title_empty"]


def test_og_description_missing():
    text = CLEAN.replace('<meta property="og:description" content="A fixture.">', "")
    v = scan_text(text, "page.html")
    assert kinds(v) == ["og_description_missing"]


# --------------------------------------------------- M4 twitter:card laws


def test_twitter_card_missing():
    text = CLEAN.replace(
        '<meta name="twitter:card" content="summary_large_image">', "")
    v = scan_text(text, "page.html")
    assert kinds(v) == ["twitter_card_missing"]
    assert v[0]["line"] == 0


def test_twitter_card_whitespace_only_is_empty():
    text = CLEAN.replace('content="summary_large_image"', 'content="  "')
    v = scan_text(text, "page.html")
    assert kinds(v) == ["twitter_card_empty"]


def test_twitter_card_unknown_value():
    text = CLEAN.replace('content="summary_large_image"',
                         'content="summary_big"')
    v = scan_text(text, "page.html")
    assert kinds(v) == ["twitter_card_unknown"]
    assert "summary_big" in v[0]["detail"]


@pytest.mark.parametrize("card", ["summary", "summary_large_image",
                                  "app", "player"])
def test_twitter_card_all_four_documented_types_allowed(card):
    text = CLEAN.replace('content="summary_large_image"', f'content="{card}"')
    assert scan_text(text, "page.html") == []


# ------------------------------------------- parser laws & determinism


def test_attribute_order_agnostic_both_orders_clean():
    swapped = (
        '<link href="{}" rel="canonical">\n'
        '<meta content="{}" name="description">\n'
        '<meta content="Fixture Page" property="og:title">\n'
        '<meta content="A fixture." property="og:description">\n'
        '<meta content="summary" name="twitter:card">\n'
    ).format(BASE, DESC)
    assert scan_text(swapped, "swapped.html") == []


def test_tag_and_attribute_case_insensitive():
    upper = (
        '<LINK REL="canonical" HREF="%s/page.html">\n'
        '<META NAME="description" CONTENT="%s">\n'
        '<META PROPERTY="og:title" CONTENT="Fixture Page">\n'
        '<META PROPERTY="og:description" CONTENT="A fixture.">\n'
        '<META NAME="twitter:card" CONTENT="summary">\n'
    ) % (BASE, DESC)
    assert scan_text(upper, "upper.html") == []


def test_violations_sorted_by_file_line_kind():
    bare = "<!doctype html>\n<html><head></head><body></body></html>\n"
    v = scan_text(bare, "bare.html")
    assert kinds(v) == sorted(kinds(v))
    assert kinds(v) == [
        "canonical_missing", "description_missing", "og_description_missing",
        "og_title_missing", "twitter_card_missing",
    ]


def test_violation_line_is_1_based_tag_line():
    # canonical tag sits on line 3 of this fixture.
    text = ('<html>\n<head>\n'
            f'<link rel="canonical" href="{BASE}/p.html">\n'
            f'<meta name="description" content="{DESC}">\n'
            '<meta property="og:title" content="T">\n'
            '</head><body></body></html>\n')
    v = scan_text(text, "p.html")
    canon = next(x for x in v if x["kind"] == "canonical_host_mismatch" or
                 x["kind"] == "canonical_relative") if any(
        x["kind"].startswith("canonical_") and x["kind"] not in
        ("canonical_missing", "canonical_empty") for x in v) else None
    assert canon is None  # valid canonical on line 3, no canonical violation
    # now break it: relative canonical keeps the line number
    text = text.replace(f'href="{BASE}/p.html"', 'href="p.html"')
    v = scan_text(text, "p.html")
    rel = next(x for x in v if x["kind"] == "canonical_relative")
    assert rel["line"] == 3


# ------------------------------------------------- corpus scoping & IO


def test_include_exclude_globs_scope_the_scan(tmp_path):
    _write(tmp_path, "a.html", CLEAN)
    _write(tmp_path, "b.html", "<html><head></head><body></body></html>")
    p = scan(tmp_path, includes=["a*.html"])
    assert p["files"] == 1
    p = scan(tmp_path, excludes=["a.html"])
    assert p["files"] == 1
    assert scan(tmp_path)["files"] == 2


def test_hidden_directory_skipped(tmp_path):
    _write(tmp_path, "page.html", CLEAN)
    _write(tmp_path, ".hidden/secret.html",
           "<html><head></head><body></body></html>")
    p = scan(tmp_path)
    assert p["files"] == 1


def test_read_error_kind_for_unreadable_target(tmp_path):
    _write(tmp_path, "page.html", CLEAN)
    (tmp_path / "adir.html").mkdir()  # a DIRECTORY named *.html
    p = scan(tmp_path)
    assert p["files"] == 2
    err = [v for v in p["violations"] if v["kind"] == "read_error"]
    assert len(err) == 1
    assert err[0]["file"] == "adir.html"
    assert err[0]["line"] == 0


def test_rc2_on_violations_rc1_on_bad_root(tmp_path, capsys):
    _write(tmp_path, "bare.html",
           "<html><head></head><body></body></html>")
    assert main(["--root", str(tmp_path)]) == 2
    assert main(["--root", str(tmp_path / "nope")]) == 1
    assert main(["--root", str(tmp_path), "--min-desc", "200",
                 "--max-desc", "10"]) == 1


def test_json_payload_shape(tmp_path, capsys):
    _write(tmp_path, "page.html", CLEAN)
    _write(tmp_path, "bare.html",
           "<html><head></head><body></body></html>")
    assert main(["--root", str(tmp_path), "--json"]) == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["files"] == 2
    assert payload["base"] == BASE
    assert payload["min_desc"] == 50 and payload["max_desc"] == 165
    assert payload["by_kind"]["description_missing"] == 1
    assert payload["by_kind"]["og_title_missing"] == 1
    for v in payload["violations"]:
        assert set(v) == {"file", "line", "kind", "detail"}
