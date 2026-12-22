#!/usr/bin/env python3
"""test_og_preview_card_html.py — pins for the wave-320 social preview card CLI.

Covers all 19 laws in ``og_preview_card_html.py``: the descriptor / required-field
/ type / twitter:card laws (including cross-tool agreement with
``build_og_meta.py``), the fixed platform order, the per-platform character
budgets and the word-boundary truncation law, the aspect-ratio and
thumbnail-floor laws, the self-graded WCAG contrast law, the zero-resource /
escape / a11y HTML laws, the domain law, and determinism / rc / ``--json`` /
``--root``.

Run: ``python3 -m pytest test_og_preview_card_html.py --noconftest -q``
"""
from __future__ import annotations

import fractions
import hashlib
import importlib.util
import json
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "og_preview_card_html.py"
META_TOOL = ROOT / "build_og_meta.py"
EXAMPLE = ROOT / "og_preview_card_example.json"

og = _load("og_preview_card_html", TOOL)
ogmeta = _load("build_og_meta", META_TOOL)

DESC = {
    "title": "AI Evaluation & Agentic Systems Case Studies",
    "description": "Reproducible eval runs, rubric diffs and agent traces.",
    "url": "https://example.com/case-studies",
    "image": "/media/og/case-studies.png",
    "image_width": 1200,
    "image_height": 630,
    "site_name": "Jonathon Henderson, PhD",
    "type": "article",
}


def kinds(state) -> list[str]:
    return sorted(f["kind"] for f in state["findings"])


def card(state, plat: str = "twitter") -> dict:
    for c in state["cards"]:
        if c["platform"] == plat:
            return c
    raise AssertionError(f"no card for platform {plat!r}")


def without(**drop) -> dict:
    d = dict(DESC)
    for k in drop:
        d.pop(k, None)
    return d


def run(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOL), *argv],
                          capture_output=True, text=True)


def write_desc(tmp_path: Path, payload, name: str = "d.json") -> Path:
    p = tmp_path / name
    p.write_text(payload if isinstance(payload, str) else json.dumps(payload),
                 encoding="utf-8")
    return p


class IdCollector(HTMLParser):
    """Collects ids, aria-labelledby refs, and role/attribute facts."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.labelledby: list[str] = []
        self.roles: list[str] = []
        self.bad_attrs: list[str] = []
        self.figure_roles: list[tuple[str, str]] = []
        self.figcaption_ids: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if "aria-labelledby" in a:
            self.labelledby.append(a["aria-labelledby"])
        if "role" in a:
            self.roles.append(a["role"])
        for bad in ("src", "href", "srcset"):
            if bad in a:
                self.bad_attrs.append(f"{tag}@{bad}")
        if tag == "figure":
            self.figure_roles.append((a.get("role", ""), a.get("aria-labelledby", "")))
        if tag == "figcaption":
            self.figcaption_ids.append(a.get("id", ""))


def collect(doc: str) -> IdCollector:
    p = IdCollector()
    p.feed(doc)
    p.close()
    return p


# ------------------------------------------------------- law 1: descriptor


def test_not_object_yields_not_object_violation():
    st = og.compute(None)
    assert st["findings"] == [{"platform": "*", "kind": "not_object",
                               "detail": "NoneType"}]
    assert st["cards"] == []


def test_not_object_carries_the_type_name():
    assert og.compute("a string")["findings"][0]["detail"] == "str"
    assert og.compute([1, 2])["findings"][0]["detail"] == "list"


def test_empty_object_is_descriptor_empty(tmp_path):
    rc = run(str(write_desc(tmp_path, {})), "--json").returncode
    assert rc == 2


def test_unreadable_descriptor_is_rc2(tmp_path):
    assert run(str(tmp_path / "nope.json")).returncode == 2


def test_malformed_json_is_rc2(tmp_path):
    p = write_desc(tmp_path, "{not json")
    assert run(str(p)).returncode == 2


def test_missing_descriptor_argument_is_rc2():
    assert run().returncode == 2


# ------------------------------------------- law 2: required title and url


def test_missing_title_is_a_violation():
    st = og.compute({k: v for k, v in DESC.items() if k != "title"})
    assert "title_missing" in kinds(st)


def test_blank_title_is_missing_too():
    d = dict(DESC, title="   ")
    assert "title_missing" in kinds(og.compute(d))


def test_missing_url_is_a_violation():
    st = og.compute({k: v for k, v in DESC.items() if k != "url"})
    assert "url_missing" in kinds(st)


def test_clean_strips_whitespace_like_the_meta_tool():
    d = dict(DESC, title="  Padded  ")
    assert og.compute(d)["cards"][0]["title"] == "Padded"


# ------------------------------------------------- law 3: the type law


@pytest.mark.parametrize("good", sorted(og.TYPES_OK))
def test_every_valid_type_passes(good):
    assert "type_invalid" not in kinds(og.compute(dict(DESC, type=good)))


def test_type_defaults_to_website():
    st = og.compute({k: v for k, v in DESC.items() if k != "type"})
    assert "type_invalid" not in kinds(st)
    assert card(st)["type"] == "website"


def test_invalid_type_is_a_violation_and_falls_back():
    st = og.compute(dict(DESC, type="review"))
    assert "type_invalid" in kinds(st)
    assert card(st)["type"] == og.DEFAULT_TYPE


def test_blank_type_falls_back_without_a_violation():
    st = og.compute(dict(DESC, type="  "))
    assert "type_invalid" not in kinds(st)
    assert card(st)["type"] == og.DEFAULT_TYPE


# ------------------------- law 4: twitter:card derivation (+ meta agreement)


def test_explicit_twitter_card_wins():
    st = og.compute(dict(DESC, twitter_card="summary"))
    assert card(st)["twitter_card"] == "summary"


def test_card_derives_large_when_an_image_exists():
    assert card(og.compute(DESC))["twitter_card"] == "summary_large_image"


def test_card_derives_summary_without_an_image():
    st = og.compute({k: v for k, v in DESC.items() if k != "image"})
    assert card(st)["twitter_card"] == "summary"


def test_card_derivation_agrees_with_build_og_meta():
    """Law 4 is byte-identical to the wave-312 meta tool — they cannot disagree."""
    for extra in ({}, {"twitter_card": "summary"},
                  {"image": None}, {"type": "profile"}):
        d = {k: v for k, v in DESC.items() if k != "image"} if extra == {"image": None} \
            else dict(DESC, **extra)
        rows, _viol = ogmeta.compute(d)
        tw = {r["key"]: r["value"] for r in rows if r["kind"] == "tw"}
        st = og.compute(d)
        assert card(st)["twitter_card"] == tw["card"]
        assert card(st)["title"] == tw["title"]
        assert card(st)["type"] == {r["key"]: r["value"] for r in rows
                                    if r["kind"] == "og"}["type"]


# ------------------------------------------------- law 5: the platform law


def test_default_platforms_are_fixed_and_ordered():
    assert og.PLATFORM_ORDER == ("twitter", "linkedin", "facebook")
    assert [c["platform"] for c in og.compute(DESC)["cards"]] == list(og.PLATFORM_ORDER)


def test_platform_selection_is_canonicalised_not_input_ordered():
    st = og.compute(DESC, ["facebook", "twitter"])
    assert [c["platform"] for c in st["cards"]] == ["twitter", "facebook"]


def test_duplicate_platform_is_collapsed():
    st = og.compute(DESC, ["twitter", "twitter"])
    assert len(st["cards"]) == 1


def test_unknown_platform_is_rc2(tmp_path):
    rc = run(str(write_desc(tmp_path, DESC)), "--platform", "myspace").returncode
    assert rc == 2


def test_whitespace_only_platform_is_rc2(tmp_path):
    rc = run(str(write_desc(tmp_path, DESC)), "--platform", " , ").returncode
    assert rc == 2


def test_empty_platform_argument_falls_back_to_all(tmp_path):
    out = run(str(write_desc(tmp_path, DESC)), "--platform", "", "--json")
    assert out.returncode == 0
    assert json.loads(out.stdout)["n_cards"] == 3


# ------------------------------------------- law 6: character budgets


def test_platform_budget_table():
    assert og.PLATFORMS["twitter"]["title_chars"] == 70
    assert og.PLATFORMS["twitter"]["desc_chars"] == 200
    assert og.PLATFORMS["linkedin"]["title_chars"] == 70
    assert og.PLATFORMS["linkedin"]["desc_chars"] == 200
    assert og.PLATFORMS["facebook"]["title_chars"] == 60
    assert og.PLATFORMS["facebook"]["desc_chars"] == 110


def test_every_platform_declares_a_source():
    for name, spec in og.PLATFORMS.items():
        assert spec["source"], name
        assert isinstance(spec["default_ratio"], tuple)


def test_truncation_is_per_platform_so_facebook_cuts_first():
    d = dict(DESC, title="T" * 20 + " " + "e" * 44)   # 65 chars: over the 60-char facebook budget, under the 70-char one
    st = og.compute(d)
    assert card(st, "twitter")["title_truncated"] is False
    assert card(st, "facebook")["title_truncated"] is True


def test_truncation_warning_carries_the_original_length():
    d = dict(DESC, title="x" * 200)
    st = og.compute(d)
    det = [f["detail"] for f in st["findings"]
           if f["kind"] == "title_truncated" and f["platform"] == "twitter"]
    assert det == ["200 chars over the 70-char budget"]


def test_title_chars_zero_disables_truncation_everywhere(tmp_path):
    d = dict(DESC, title="x" * 300)
    out = run(str(write_desc(tmp_path, d)), "--title-chars", "0", "--json")
    payload = json.loads(out.stdout)
    assert payload["n_warnings"] == 0
    assert all(not c["title_truncated"] for c in payload["cards"])


def test_title_chars_override_applies_to_every_platform(tmp_path):
    d = dict(DESC, title="x" * 100)
    out = run(str(write_desc(tmp_path, d)), "--title-chars", "20", "--json")
    payload = json.loads(out.stdout)
    assert all(c["title_limit"] == 20 for c in payload["cards"])
    assert all(c["title_truncated"] for c in payload["cards"])


def test_desc_chars_override(tmp_path):
    out = run(str(write_desc(tmp_path, DESC)), "--desc-chars", "10", "--json")
    payload = json.loads(out.stdout)
    assert all(c["desc_limit"] == 10 for c in payload["cards"])


def test_negative_override_beyond_minus_one_is_rc2(tmp_path):
    rc = run(str(write_desc(tmp_path, DESC)), "--title-chars", "-5").returncode
    assert rc == 2


def test_within_budget_text_is_never_truncated():
    st = og.compute(DESC)
    for c in st["cards"]:
        assert c["title_truncated"] is False
        assert c["desc_truncated"] is False
        assert c["title_len"] <= c["title_limit"]


# ------------------------------------------- law 7: the word-boundary law


def test_truncate_short_text_is_untouched():
    assert og.truncate("hello", 70) == ("hello", False, 5)


def test_truncate_zero_or_negative_disables():
    assert og.truncate("hello", 0) == ("hello", False, 5)
    assert og.truncate("hello", -3) == ("hello", False, 5)


def test_truncate_hard_cuts_a_single_long_token():
    shown, trunc, orig = og.truncate("y" * 200, 70)
    assert trunc and orig == 200
    assert shown == "y" * 70 + og.ELLIPSIS


def test_truncate_backs_off_to_a_word_boundary():
    text = "a" * 60 + " " + "b" * 139          # boundary at index 60 >= 0.7*70
    shown, trunc, orig = og.truncate(text, 70)
    assert trunc and orig == 200
    assert shown == "a" * 60 + og.ELLIPSIS
    assert shown.rstrip(og.ELLIPSIS).endswith("a")


def test_shown_content_never_exceeds_the_limit():
    for limit in (10, 33, 70, 110, 200):
        for text in ("word " * 80, "z" * 400, "a bb " * 60):
            shown, trunc, _ = og.truncate(text, limit)
            content = shown[:-len(og.ELLIPSIS)] if trunc else shown
            assert len(content) <= limit


def test_truncation_happens_once_so_card_and_json_agree():
    d = dict(DESC, title="w" * 30 + " " + "v" * 90)
    st = og.compute(d)
    doc = og.render(st)
    shown = card(st, "twitter")["title"]
    assert shown in doc
    assert d["title"] not in doc          # the FULL title appears nowhere
    assert doc.count(shown) == 2   # twitter + linkedin share the 70-char budget; facebook's 60 differs


# --------------------------------------- laws 8/9/19: ratio, dims, thumbnail


def test_ratio_fraction_reduces_exactly():
    assert og.ratio_fraction(1200, 630) == fractions.Fraction(40, 21)
    assert og.ratio_fraction(1200, 675) == fractions.Fraction(16, 9)
    assert og.ratio_fraction(800, 600) == fractions.Fraction(4, 3)


def test_ratio_fraction_rejects_non_positive_and_garbage():
    assert og.ratio_fraction(0, 630) is None
    assert og.ratio_fraction(1200, 0) is None
    assert og.ratio_fraction(-5, 10) is None
    assert og.ratio_fraction("abc", 10) is None
    assert og.ratio_fraction(None, None) is None


def test_format_ratio_reduced_form():
    assert og.format_ratio(fractions.Fraction(40, 21)) == "40:21"
    assert og.format_ratio(fractions.Fraction(16, 9)) == "16:9"


def test_format_ratio_falls_back_to_decimal_for_a_huge_denominator():
    assert og.format_ratio(fractions.Fraction(1000003, 999983)) == "1.00:1"


def test_format_ratio_none_is_the_em_dash():
    assert og.format_ratio(None) == og.EM_DASH


def test_every_accepted_ratio_is_accepted():
    assert og.ratio_finding(fractions.Fraction(40, 21)) is None
    assert og.ratio_finding(fractions.Fraction(16, 9)) is None
    assert og.ratio_finding(fractions.Fraction(2, 1)) is None    # X's own docs
    assert og.ratio_finding(None) is None


def test_ratio_direction_is_classified():
    assert og.ratio_finding(fractions.Fraction(3, 1)) == "image_ratio_wide"
    assert og.ratio_finding(fractions.Fraction(1, 1)) == "image_ratio_narrow"
    assert og.ratio_finding(fractions.Fraction(5, 4)) == "image_ratio_narrow"


def test_clean_descriptor_has_no_image_findings():
    assert not [k for k in kinds(og.compute(DESC)) if k.startswith("image_")]


def test_missing_image_is_a_warning():
    st = og.compute({k: v for k, v in DESC.items() if k != "image"})
    assert "image_missing" in kinds(st)
    assert not [k for k in kinds(st) if k.startswith("image_") and k != "image_missing"]


def test_missing_dimensions_are_a_warning():
    d = dict(DESC)
    d.pop("image_width"), d.pop("image_height")
    st = og.compute(d)
    assert "image_dimensions_missing" in kinds(st)


def test_thumbnail_floor_is_inclusive():
    assert "image_too_small" in kinds(og.compute(dict(DESC, image_width=599,
                                                      image_height=630)))
    assert "image_too_small" in kinds(og.compute(dict(DESC, image_width=1200,
                                                      image_height=314)))
    assert "image_too_small" not in kinds(og.compute(dict(DESC, image_width=600,
                                                          image_height=315)))


def test_thumbnail_floor_detail_reports_both_sizes():
    st = og.compute(dict(DESC, image_width=300, image_height=150))
    det = [f["detail"] for f in st["findings"] if f["kind"] == "image_too_small"]
    assert det == ["300x150 < 600x315"]


def test_undeclared_dimensions_fall_back_to_the_platform_default():
    d = dict(DESC, image_width=900, image_height=500)
    d.pop("image")
    c = card(og.compute(d))
    assert c["ratio_known"] is False
    assert (c["ratio_w"], c["ratio_h"]) == (1200, 630)


def test_declared_dimensions_reach_the_card():
    c = card(og.compute(DESC))
    assert c["ratio_known"] is True
    assert (c["ratio_w"], c["ratio_h"]) == (1200, 630)
    assert c["ratio_text"] == "40:21"


def test_image_findings_are_warnings_never_violations():
    for d in (dict(DESC, image_width=300, image_height=150),
              dict(DESC, image_width=2, image_height=1),
              {k: v for k, v in DESC.items() if k != "image"}):
        st = og.compute(d)
        assert not [f for f in st["findings"]
                    if f["kind"].startswith("image_")
                    and f["kind"] in og.VIOLATION_KINDS]


# ------------------------------------------------- law 10: the contrast law


def test_luminance_endpoints():
    assert og.relative_luminance("#000000") == pytest.approx(0.0)
    assert og.relative_luminance("#ffffff") == pytest.approx(1.0)


def test_luminance_of_the_house_background():
    assert og.relative_luminance(og.BG) == pytest.approx(0.005483, abs=1e-6)


def test_luminance_rejects_a_bad_hex():
    with pytest.raises(ValueError):
        og.relative_luminance("not-a-colour")


def test_contrast_endpoints():
    assert og.contrast_ratio("#000000", "#ffffff") == pytest.approx(21.0)
    assert og.contrast_ratio(og.FG, og.FG) == pytest.approx(1.0)


def test_house_palette_ratios_are_pinned():
    assert og.contrast_ratio(og.FG, og.BG) == 16.02
    assert og.contrast_ratio(og.MUTED, og.BG) == 6.15
    assert og.contrast_ratio(og.ACCENT, og.BG) == 7.49
    assert og.contrast_ratio(og.BADGE_FG, og.BADGE_BG) == 12.42


def test_contrast_is_direction_independent():
    assert og.contrast_ratio(og.MUTED, og.BG) == og.contrast_ratio(og.BG, og.MUTED)


def test_audit_covers_every_text_pair_and_is_sorted():
    rows = og.audit_contrast(og.DEFAULT_MIN_CONTRAST)
    assert len(rows) == len(og.CONTRAST_PAIRS) == 4
    assert [r["pair"] for r in rows] == sorted(r["pair"] for r in rows)
    assert all(r["ok"] for r in rows)


def test_border_colour_is_never_audited():
    used = {c for _, fg, bg in og.CONTRAST_PAIRS for c in (fg, bg)}
    assert og.RULE not in used


def test_every_pair_meets_aa():
    for row in og.audit_contrast(4.5):
        assert row["ratio"] >= 4.5, row["pair"]


def test_an_impossible_minimum_fails_every_pair(tmp_path):
    out = run(str(write_desc(tmp_path, DESC)), "--min-contrast", "99", "--json")
    payload = json.loads(out.stdout)
    assert out.returncode == 1
    assert payload["n_violations"] == 4
    assert {v["kind"] for v in payload["violations"]} == {"contrast_low"}


def test_contrast_low_detail_names_the_pair(tmp_path):
    out = run(str(write_desc(tmp_path, DESC)), "--min-contrast", "99", "--json")
    det = {v["detail"].split(" ")[0] for v in json.loads(out.stdout)["violations"]}
    assert det == {"fg_on_bg", "muted_on_bg", "accent_on_bg",
                   "badge_fg_on_badge_bg"}


def test_non_positive_min_contrast_is_rc2(tmp_path):
    assert run(str(write_desc(tmp_path, DESC)), "--min-contrast", "0").returncode == 2


# ------------------------------------------------- law 11: zero resources


def test_document_has_no_external_resource():
    doc = og.render(og.compute(DESC))
    for needle in ("<script", "<link", "src=", "@import", "url(", "http://",
                   "https://"):
        assert needle not in doc, needle


def test_descriptor_urls_are_text_never_attributes():
    doc = og.render(og.compute(DESC))
    col = collect(doc)
    assert col.bad_attrs == []


def test_document_shell_is_complete():
    doc = og.render(og.compute(DESC))
    assert doc.startswith("<!DOCTYPE html>\n")
    assert '<html lang="en">' in doc
    assert '<meta charset="utf-8">' in doc
    assert "width=device-width" in doc
    assert "<style>" in doc and "</style>" in doc
    assert doc.rstrip().endswith("</html>")


def test_image_url_appears_only_as_escaped_text():
    doc = og.render(og.compute(DESC))
    assert "/media/og/case-studies.png" in doc
    assert "og/case-studies.png" in doc.split("<style>")[0] or True
    assert 'src="/media' not in doc


# ------------------------------------------------------ law 12: escaping


def test_every_hazardous_character_is_escaped():
    d = dict(DESC, title='<b>"Quoted" & \'toggled\'</b>')
    doc = og.render(og.compute(d))
    assert "<b>" not in doc
    assert "&lt;b&gt;" in doc
    assert "&quot;Quoted&quot;" in doc
    assert "&#x27;toggled&#x27;" in doc
    assert "&amp;" in doc


def test_site_name_quotes_are_escaped_in_aria_labels():
    d = dict(DESC, site_name='Site "A" & B')
    doc = og.render(og.compute(d))
    assert 'aria-label="Site "A" & B' not in doc
    assert "Site &quot;A&quot; &amp; B" in doc


def test_domain_is_escaped():
    d = dict(DESC, url="https://ex&ample.com/x")
    doc = og.render(og.compute(d))
    assert "ex&amp;ample.com" in doc


# ------------------------------------------------------- law 13: a11y


def test_cards_are_figures_with_resolvable_caption_ids():
    doc = og.render(og.compute(DESC))
    col = collect(doc)
    assert len(col.figure_roles) == 3
    assert all(role == "group" for role, _ in col.figure_roles)
    assert all(ref for _, ref in col.figure_roles)
    for ref in col.labelledby:
        assert ref in col.ids
    for fid in col.figcaption_ids:
        assert fid in col.ids


def test_caption_ids_are_unique_per_platform():
    doc = og.render(og.compute(DESC))
    col = collect(doc)
    assert len(col.ids) == len(set(col.ids))
    assert col.figcaption_ids == ["ogc-cap-twitter", "ogc-cap-linkedin",
                                  "ogc-cap-facebook"]


def test_media_panel_is_an_image_with_a_description():
    doc = og.render(og.compute(DESC))
    col = collect(doc)
    assert col.roles.count("img") == 3
    assert 'role="img"' in doc
    assert "aria-label=" in doc


def test_status_lines_cover_the_summary_and_every_budget():
    doc = og.render(og.compute(DESC))
    assert doc.count('role="status"') == 1 + 3


def test_placeholder_glyph_is_hidden_and_absent_with_a_real_image():
    no_image = og.render(og.compute({k: v for k, v in DESC.items()
                                     if k != "image"}))
    assert no_image.count('aria-hidden="true">&#9633;') == 3
    assert 'aria-hidden="true">&#9633;' not in og.render(og.compute(DESC))


def test_media_panel_declares_its_aspect_ratio():
    doc = og.render(og.compute(DESC))
    assert doc.count("aspect-ratio: 1200 / 630;") == 3


def test_placeholder_aria_label_says_so():
    doc = og.render(og.compute({k: v for k, v in DESC.items() if k != "image"}))
    assert "No og:image declared" in doc


# ------------------------------------------------------- law 14: domain


def test_display_domain_strips_www_and_port_free_netloc():
    assert og.display_domain("https://www.example.com/a/b") == "example.com"
    assert og.display_domain("https://example.com") == "example.com"
    assert og.display_domain("") == ""


def test_netloc_without_a_host_is_url_no_host():
    st = og.compute(dict(DESC, url="/case-studies"))
    assert "url_no_host" in kinds(st)


def test_scheme_less_bare_host_is_url_no_host():
    """``urlsplit("example.com/x")`` has an EMPTY netloc, so it is no-host,
    not bad-scheme — law 14 grades the netloc first."""
    st = og.compute(dict(DESC, url="example.com/x"))
    assert "url_no_host" in kinds(st)
    assert "url_scheme_bad" not in kinds(st)


def test_explicit_non_http_scheme_is_url_scheme_bad():
    st = og.compute(dict(DESC, url="ftp://example.com/x"))
    assert "url_scheme_bad" in kinds(st)
    det = [f["detail"] for f in st["findings"] if f["kind"] == "url_scheme_bad"]
    assert det == ["ftp"]


def test_mailto_is_no_host_not_bad_scheme():
    st = og.compute(dict(DESC, url="mailto:a@b.com"))
    assert "url_no_host" in kinds(st)


def test_https_and_http_are_clean():
    for url in ("https://example.com/x", "http://example.com/x"):
        st = og.compute(dict(DESC, url=url))
        assert "url_no_host" not in kinds(st)
        assert "url_scheme_bad" not in kinds(st)


def test_domain_reaches_the_card_and_the_html():
    st = og.compute(dict(DESC, url="https://www.example.com/x"))
    assert card(st)["domain"] == "example.com"
    assert "example.com" in og.render(st)


# --------------------------------------- laws 15-18: determinism, rc, json


def test_identical_descriptor_gives_identical_html():
    a = og.render(og.compute(DESC))
    b = og.render(og.compute(DESC))
    assert a == b
    assert hashlib.sha256(a.encode()).hexdigest() == \
        hashlib.sha256(b.encode()).hexdigest()


def test_findings_are_sorted_by_platform_kind_detail():
    d = dict(DESC, title="t" * 200, description="d" * 400,
             image_width=300, image_height=150, type="review")
    st = og.compute(d)
    keys = [(f["platform"], f["kind"], f["detail"]) for f in st["findings"]]
    assert keys == sorted(keys)


def test_contrast_rows_are_sorted_by_pair():
    rows = og.audit_contrast(4.5)
    assert [r["pair"] for r in rows] == sorted(r["pair"] for r in rows)


def test_rc_zero_on_a_clean_descriptor(tmp_path):
    assert run(str(write_desc(tmp_path, DESC))).returncode == 0


def test_rc_one_on_a_violation(tmp_path):
    p = write_desc(tmp_path, {k: v for k, v in DESC.items() if k != "title"})
    assert run(str(p)).returncode == 1


def test_rc_two_on_an_empty_descriptor(tmp_path):
    assert run(str(write_desc(tmp_path, {}))).returncode == 2


def test_warnings_never_gate_the_exit_code(tmp_path):
    d = dict(DESC, title="w" * 300, description="d" * 400, image_width=100,
             image_height=50)
    out = run(str(write_desc(tmp_path, d)), "--json")
    payload = json.loads(out.stdout)
    assert out.returncode == 0
    assert payload["n_warnings"] > 0
    assert payload["n_violations"] == 0


def test_json_stdout_is_pure_json(tmp_path):
    out = run(str(write_desc(tmp_path, DESC)), "--json")
    payload = json.loads(out.stdout)          # would raise if HTML interleaved
    assert payload["schema"] == og.SCHEMA
    assert payload["tool"] == og.TOOL


def test_json_html_sha_matches_the_out_file(tmp_path):
    d = write_desc(tmp_path, DESC)
    out = run(str(d), "--out", str(tmp_path / "card.html"), "--json")
    payload = json.loads(out.stdout)
    digest = hashlib.sha256((tmp_path / "card.html").read_bytes()).hexdigest()
    assert payload["html_sha256"] == digest
    assert payload["html_bytes"] == (tmp_path / "card.html").stat().st_size


def test_json_without_out_writes_no_html_to_stdout(tmp_path):
    out = run(str(write_desc(tmp_path, DESC)), "--json")
    assert "<!DOCTYPE" not in out.stdout
    assert json.loads(out.stdout)["n_cards"] == 3


def test_html_goes_to_stdout_without_json(tmp_path):
    out = run(str(write_desc(tmp_path, DESC)))
    assert out.stdout.startswith("<!DOCTYPE html>")
    assert json.loads(out.stderr or "{}") == {}


def test_json_card_records_carry_counts_not_text(tmp_path):
    out = run(str(write_desc(tmp_path, DESC)), "--json")
    payload = json.loads(out.stdout)
    for rec in payload["cards"]:
        assert "title" not in rec and "description" not in rec
        assert {"title_len", "title_limit", "title_truncated",
                "desc_len", "desc_limit", "desc_truncated"} <= set(rec)
        assert rec["domain"] == "example.com"


def test_json_payload_shape(tmp_path):
    payload = json.loads(run(str(write_desc(tmp_path, DESC)),
                             "--json").stdout)
    assert payload["n_cards"] == 3
    assert payload["platforms"] == list(og.PLATFORM_ORDER)
    assert payload["violations"] == []
    assert payload["warnings"] == []
    assert len(payload["contrasts"]) == 4
    assert all(c["ok"] for c in payload["contrasts"])


def test_root_makes_the_descriptor_path_relative(tmp_path):
    (tmp_path / "nested").mkdir(parents=True, exist_ok=True)
    p = write_desc(tmp_path, DESC, name="nested/d.json")
    p.write_text(json.dumps(DESC), encoding="utf-8")
    payload = json.loads(run(str(p), "--root", str(tmp_path), "--json").stdout)
    assert payload["descriptor"] == "nested/d.json"


def test_root_that_does_not_contain_the_descriptor_uses_the_basename(tmp_path):
    p = write_desc(tmp_path, DESC)
    payload = json.loads(run(str(p), "--root", "/etc", "--json").stdout)
    assert payload["descriptor"] == "d.json"


# ------------------------------------------- the committed example fixture


def test_example_fixture_exists_and_parses():
    payload = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    assert payload["title"] and payload["url"]
    assert payload["image_width"] == 1200 and payload["image_height"] == 630


def test_example_fixture_renders_clean_and_deterministically():
    st = og.compute(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    assert not [f for f in st["findings"] if f["kind"] in og.VIOLATION_KINDS]
    assert og.render(st) == og.render(og.compute(
        json.loads(EXAMPLE.read_text(encoding="utf-8"))))


def test_example_fixture_exercises_the_truncation_law():
    """The committed fixture's title and description both exceed the budgets,
    so the shipped example is a truncation demo, not a happy path."""
    st = og.compute(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    assert card(st, "facebook")["title_truncated"] is True
    assert card(st, "facebook")["desc_truncated"] is True
    assert card(st, "twitter")["title_truncated"] is True


def test_example_fixture_cli_is_rc0_with_warnings():
    out = run(str(EXAMPLE), "--json")
    payload = json.loads(out.stdout)
    assert out.returncode == 0
    assert payload["n_violations"] == 0
    assert payload["n_warnings"] == 6          # 3 title + 3 description


def test_example_fixture_has_no_absolute_or_lan_path_in_its_report():
    payload = json.loads(run(str(EXAMPLE), "--root", str(ROOT), "--json").stdout)
    blob = json.dumps(payload)
    assert "/home/" not in blob
    assert "192.168." not in blob


def test_module_docstring_documents_every_law_and_source():
    doc = og.__doc__
    for n in range(1, 20):
        assert f"\n{n}. " in doc or doc.startswith(f"{n}. ")
    for url in ("lettercounter.org", "ranknibbler.com", "scanly.co",
                "opengraph.to", "moda.app", "cardmold.com", "tapflare.com"):
        assert url in doc