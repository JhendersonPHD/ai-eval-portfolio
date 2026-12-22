#!/usr/bin/env python3
"""test_build_case_study_og_card_html.py — 72 pins for the wave-326
case-study OG/Twitter meta + preview-card mockup builder.

House conventions: importlib spec load (unique module name), self-contained
clean-document builder, capsys + tmp_path for CLI pins, no network, no clock.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path


TOOL = Path(__file__).resolve().parent / "build_case_study_og_card_html.py"
FIXTURE = Path(__file__).resolve().parent / "case_study_og_card_example.json"

_spec = importlib.util.spec_from_file_location(
    "build_case_study_og_card_html_under_test", TOOL)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def clean_document():
    return {
        "schema": "l3-portfolio/case-study-og-card-html/v1",
        "site_name": "VexPivot",
        "case_study": {
            "slug": "eval-harness-platform",
            "title": "Building an eval-harness platform that gates every deploy",
            "summary": "How VexPivot replaced ad-hoc release checks with a "
                       "rubric-scored eval platform: 214 guarded tables.",
            "url": "https://vexpivot.com/site/case-studies/eval-harness-platform.html",
            "image": "https://vexpivot.com/assets/og/eval-harness-platform.png",
            "image_alt": "Eval harness dashboard with rubric scores",
            "image_width": 1200,
            "image_height": 630,
            "metrics": ["47 -> 9 min nightly regression", "214 guarded tables"],
            "tags": ["evals", "ci"],
            "published": "2026-11-04",
        },
    }


def doc(**top_overrides):
    document = clean_document()
    document.update(top_overrides)
    return document


def case_doc(**case_overrides):
    document = clean_document()
    document["case_study"].update(case_overrides)
    return document


def fixture_document():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def render(document):
    return mod.compute(document)


# ---------------------------------------------------------------- law 1: schema

def test_clean_fixture_rc0(tmp_path, capsys):
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(fixture_document()), encoding="utf-8")
    assert mod.main([str(path)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("<!DOCTYPE html>")


def test_clean_document_no_violations():
    state = render(clean_document())
    assert state["violations"] == []
    assert state["warnings"] == []


def test_non_dict_document_rc2(tmp_path):
    path = tmp_path / "m.json"
    path.write_text("[1, 2]", encoding="utf-8")
    assert mod.main([str(path)]) == 2


def test_non_dict_state_violation():
    state = render([1, 2])
    assert state["violations"] == ["schema_type"]
    assert state["html"] == ""


def test_schema_mismatch_rc2(tmp_path):
    path = tmp_path / "m.json"
    path.write_text(json.dumps({"schema": "other/v1"}), encoding="utf-8")
    assert mod.main([str(path)]) == 2


def test_schema_mismatch_state():
    state = render({"schema": "wrong/v2"})
    assert state["violations"] == ["schema_mismatch"]


def test_case_study_missing_rc2(tmp_path):
    path = tmp_path / "m.json"
    path.write_text(json.dumps({"schema": mod.SCHEMA}), encoding="utf-8")
    assert mod.main([str(path)]) == 2


def test_case_study_missing_state():
    state = render({"schema": mod.SCHEMA})
    assert state["violations"] == ["case_study_missing"]


def test_unreadable_manifest_rc2(tmp_path):
    assert mod.main([str(tmp_path / "nope.json")]) == 2


def test_bad_json_manifest_rc2(tmp_path):
    path = tmp_path / "m.json"
    path.write_text("{not json", encoding="utf-8")
    assert mod.main([str(path)]) == 2


# ---------------------------------------------------------------- law 10: order

def test_meta_row_order():
    state = render(clean_document())
    keys = [row["key"] for row in state["rows"]]
    expected = [
        "og:title", "og:description", "og:type", "og:url", "og:image",
        "og:image:alt", "og:image:width", "og:image:height", "og:site_name",
        "article:published_time", "twitter:card", "twitter:title",
        "twitter:description", "twitter:image",
    ]
    assert keys == expected


def test_attr_law():
    state = render(clean_document())
    for row in state["rows"]:
        if row["key"].startswith("twitter:"):
            assert row["attr"] == "name"
        else:
            assert row["attr"] == "property"


def test_og_type_constant_article():
    state = render(clean_document())
    row = next(r for r in state["rows"] if r["key"] == "og:type")
    assert row["content"] == "article"


def test_site_name_omitted_when_absent():
    state = render(doc(site_name=None))
    assert all(r["key"] != "og:site_name" for r in state["rows"])
    assert state["violations"] == []


def test_bad_site_name():
    state = render(doc(site_name="x" * 201))
    assert "bad_site_name" in state["violations"]


def test_published_row_only_when_valid():
    state = render(case_doc(published="2026-13-99"))
    assert "bad_published" in state["warnings"]
    assert all(r["key"] != "article:published_time" for r in state["rows"])


def test_published_row_present_when_valid():
    state = render(clean_document())
    row = next(r for r in state["rows"]
               if r["key"] == "article:published_time")
    assert row["content"] == "2026-11-04"


def test_is_iso_date_helpers():
    assert mod.is_iso_date("2026-02-28") is True
    assert mod.is_iso_date("2026-02-30") is False
    assert mod.is_iso_date("28-02-2026") is False
    assert mod.is_iso_date(2026) is False


# ---------------------------------------------------------------- head + escape

def test_head_skeleton():
    html_text = render(clean_document())["html"]
    assert html_text.startswith("<!DOCTYPE html>\n<html lang=\"en\">")
    assert '<meta charset="utf-8">' in html_text


def test_title_tag_present_and_escaped():
    state = render(case_doc(title='Q3 "evals" & <gates>'))
    html_text = state["html"]
    assert "<title>" in html_text
    assert "&quot;evals&quot;" in html_text
    assert "&amp;" in html_text
    assert "&lt;gates&gt;" in html_text


def test_escape_law_in_meta_and_card():
    state = render(case_doc(title='A & B "C" <D>', summary="s & t 'u'"))
    html_text = state["html"]
    assert 'content="A &amp; B &quot;C&quot; &lt;D&gt;"' in html_text
    assert "s &amp; t &#x27;u&#x27;" in html_text


def test_meta_rows_match_count():
    state = render(clean_document())
    html_text = state["html"]
    for row in state["rows"]:
        snippet = '<meta {}="{}" content="{}">'.format(
            row["attr"], row["key"], row["content"])
        assert snippet in html_text
    assert state["counts"]["meta_rows"] == len(state["rows"])


# ---------------------------------------------------------------- law 9: twitter

def test_twitter_derivation_with_image():
    state = render(clean_document())
    row = next(r for r in state["rows"] if r["key"] == "twitter:card")
    assert row["content"] == "summary_large_image"


def test_twitter_derivation_without_image():
    state = render(case_doc(image=None))
    row = next(r for r in state["rows"] if r["key"] == "twitter:card")
    assert row["content"] == "summary"
    assert "image_missing" in state["warnings"]


def test_twitter_explicit_wins():
    state = render(doc(twitter_card="summary"))
    row = next(r for r in state["rows"] if r["key"] == "twitter:card")
    assert row["content"] == "summary"


def test_twitter_explicit_invalid_falls_back():
    state = render(doc(twitter_card="player"))
    assert "twitter_card_invalid" in state["violations"]
    row = next(r for r in state["rows"] if r["key"] == "twitter:card")
    assert row["content"] == "summary_large_image"


def test_twitter_mirrors_og_rows():
    state = render(clean_document())
    rows = {r["key"]: r["content"] for r in state["rows"]}
    assert rows["twitter:title"] == rows["og:title"]
    assert rows["twitter:description"] == rows["og:description"]
    assert rows["twitter:image"] == rows["og:image"]


def test_twitter_image_omitted_without_og_image():
    state = render(case_doc(image=None))
    assert all(r["key"] != "twitter:image" for r in state["rows"])


# ---------------------------------------------------------------- laws 2, 3, 4

def test_slug_law():
    assert render(case_doc(slug="ok-slug-9"))["violations"] == []
    assert "slug_invalid" in render(case_doc(slug="Upper"))["violations"]
    assert "slug_invalid" in render(case_doc(slug="-lead"))["violations"]
    assert "slug_invalid" in render(case_doc(slug="x" * 81))["violations"]
    assert render(case_doc(slug="x" * 80))["violations"] == []


def test_title_laws():
    assert "title_missing" in render(case_doc(title=None))["violations"]
    assert "title_invalid" in render(case_doc(title="   "))["violations"]
    assert "title_invalid" in render(case_doc(title="t" * 101))["violations"]
    assert render(case_doc(title="t" * 100))["violations"] == []


def test_summary_laws():
    assert "summary_missing" in render(case_doc(summary=None))["violations"]
    assert "summary_invalid" in render(case_doc(summary="s" * 201))["violations"]
    assert render(case_doc(summary="s" * 200))["violations"] == []


def test_url_laws():
    assert "url_missing" in render(case_doc(url=None))["violations"]
    assert "url_invalid" in render(case_doc(url="ftp://x.com/a"))["violations"]
    assert "url_invalid" in render(case_doc(url="https://"))["violations"]
    assert render(case_doc(url="http://a.example/x"))["violations"] == []


def test_image_laws():
    assert "bad_image" in render(case_doc(image="ftp://x.com/i.png"))["violations"]
    assert render(case_doc(image="https://x.com/i.png"))["violations"] == []


def test_domain_display_www_stripped():
    state = render(case_doc(url="https://www.vexpivot.com/case/x.html"))
    assert state["domain"] == "vexpivot.com"


# ---------------------------------------------------------------- laws 5-6: dims

def test_dim_helpers():
    assert mod._dim(1200) is True
    assert mod._dim(0) is False
    assert mod._dim(4097) is False
    assert mod._dim(True) is False
    assert mod._dim("1200") is False


def test_bad_dimensions():
    assert "bad_dimensions" in render(case_doc(image_width=0))["violations"]
    assert "bad_dimensions" in render(case_doc(image_height=5000))["violations"]
    assert "bad_dimensions" in render(case_doc(image_width=True))["violations"]


def test_bad_dimensions_drops_dims():
    state = render(case_doc(image_width=0))
    keys = {r["key"] for r in state["rows"]}
    assert "og:image:width" not in keys
    assert "og:image:height" not in keys


def test_ratio_band_ok():
    assert "ratio_out_of_band" not in render(case_doc())["warnings"]


def test_ratio_band_wide():
    assert "ratio_out_of_band" in render(
        case_doc(image_width=1200, image_height=400))["warnings"]


def test_ratio_band_square():
    assert "ratio_out_of_band" in render(
        case_doc(image_width=800, image_height=800))["warnings"]


def test_ratio_band_edges_ok():
    assert "ratio_out_of_band" not in render(
        case_doc(image_width=150, image_height=100))["warnings"]
    assert "ratio_out_of_band" not in render(
        case_doc(image_width=110, image_height=50))["warnings"]


def test_dims_without_image_warning():
    state = render(case_doc(image=None))
    assert "dims_without_image" in state["warnings"]


def test_alt_without_image_warning():
    state = render(case_doc(image=None, image_alt="orphan alt"))
    assert "alt_without_image" in state["warnings"]


def test_bad_image_alt():
    assert "bad_image_alt" in render(case_doc(image_alt="a" * 201))["violations"]


def test_og_image_rows_present_with_image():
    keys = {r["key"] for r in render(clean_document())["rows"]}
    assert {"og:image", "og:image:alt", "og:image:width",
            "og:image:height"} <= keys


# ---------------------------------------------------------------- law 7: lists

def test_metric_laws():
    assert "bad_metrics" in render(case_doc(metrics="47->9"))["violations"]
    assert "bad_metric_count" in render(
        case_doc(metrics=["a"] * 5))["violations"]
    assert "bad_metric_count" in render(case_doc(metrics=[]))["violations"]
    assert "bad_metric" in render(case_doc(metrics=["  "]))["violations"]
    assert "bad_metric" in render(case_doc(metrics=["m" * 61]))["violations"]
    assert render(case_doc(metrics=["m" * 60]))["violations"] == []


def test_tag_laws():
    assert "bad_tags" in render(case_doc(tags=7))["violations"]
    assert "bad_tag_count" in render(case_doc(tags=["a"] * 7))["violations"]
    assert "bad_tag_count" in render(case_doc(tags=[]))["violations"]
    assert "bad_tag" in render(case_doc(tags=["t" * 25]))["violations"]
    assert render(case_doc(tags=["t" * 24]))["violations"] == []


def test_optional_lists_absent_clean():
    state = render(case_doc(metrics=None, tags=None))
    assert state["violations"] == []
    assert state["counts"]["metrics"] == 0


# ---------------------------------------------------------------- card mockup

def test_card_mock_content():
    html_text = render(clean_document())["html"]
    assert '<section class="card-mock"' in html_text
    assert "eval-harness-platform" in html_text
    assert "vexpivot.com" in html_text
    assert "Building an eval-harness platform" in html_text


def test_metric_and_tag_chips():
    html_text = render(clean_document())["html"]
    assert "<li>47 -&gt; 9 min nightly regression</li>" in html_text
    assert "<li>#evals</li>" in html_text
    assert html_text.count("<li>#") == 2


def test_aspect_ratio_placeholder():
    html_text = render(clean_document())["html"]
    assert 'style="aspect-ratio: 1200 / 630;"' in html_text


def test_aspect_ratio_default_placeholder():
    html_text = render(case_doc(image=None))["html"]
    assert 'style="aspect-ratio: 1200 / 630;"' in html_text


def test_zero_cdn_law():
    html_text = render(clean_document())["html"]
    for banned in ("<script", "<link", "<img", "@import", "url("):
        assert banned not in html_text


def test_meta_table_lists_rows():
    html_text = render(clean_document())["html"]
    assert '<td>property="og:title"</td>' in html_text
    assert '<td>name="twitter:card"</td>' in html_text


def test_findings_section_when_dirty():
    html_text = render(case_doc(title=None))["html"]
    assert '<section class="findings">' in html_text
    assert "<strong>violation</strong> title_missing" in html_text


def test_no_findings_section_when_clean():
    html_text = render(clean_document())["html"]
    assert '<section class="findings">' not in html_text


def test_card_foot_omitted_when_empty():
    document = clean_document()
    document["site_name"] = None
    document["case_study"]["published"] = None
    state = render(document)
    assert '<p class="card-foot">' not in state["html"]


def test_card_foot_with_site_and_date():
    state = render(clean_document())
    assert '<p class="card-foot">VexPivot' in state["html"]
    assert '<time datetime="2026-11-04">2026-11-04</time>' in state["html"]


# ---------------------------------------------------------------- rc + payload

def test_rc_law_live():
    assert render(clean_document())["violations"] == []
    dirty = render(case_doc(title=None))
    assert dirty["violations"] == ["title_missing"]
    assert dirty["html"] != ""


def test_rc1_via_main(tmp_path, capsys):
    path = tmp_path / "m.json"
    document = case_doc(title=None)
    path.write_text(json.dumps(document), encoding="utf-8")
    assert mod.main([str(path)]) == 1
    assert "<!DOCTYPE html>" in capsys.readouterr().out


def test_determinism_law():
    a = render(clean_document())
    b = render(clean_document())
    assert a["html"] == b["html"]
    assert a["html_sha256"] == b["html_sha256"]
    assert a["html_sha256"] == hashlib.sha256(
        a["html"].encode("utf-8")).hexdigest()


def test_out_byte_parity(tmp_path, capsys):
    path = tmp_path / "m.json"
    path.write_text(json.dumps(clean_document()), encoding="utf-8")
    out = tmp_path / "card.html"
    rc = mod.main([str(path), "--out", str(out)])
    assert rc == 0
    assert out.read_text(encoding="utf-8") == capsys.readouterr().out


def test_out_creates_parent_dirs(tmp_path):
    path = tmp_path / "m.json"
    path.write_text(json.dumps(clean_document()), encoding="utf-8")
    out = tmp_path / "nested" / "dir" / "card.html"
    assert mod.main([str(path), "--out", str(out)]) == 0
    assert out.exists()


def test_json_format_payload(tmp_path, capsys):
    path = tmp_path / "m.json"
    path.write_text(json.dumps(clean_document()), encoding="utf-8")
    assert mod.main([str(path), "--format", "json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"] == mod.SCHEMA
    assert payload["counts"]["meta_rows"] == 14
    assert len(payload["meta_rows"]) == 14
    assert payload["html"].startswith("<!DOCTYPE html>")
    assert payload["html_sha256"] == hashlib.sha256(
        payload["html"].encode("utf-8")).hexdigest()


def test_report_stderr(tmp_path, capsys):
    path = tmp_path / "m.json"
    path.write_text(json.dumps(clean_document()), encoding="utf-8")
    assert mod.main([str(path), "--report"]) == 0
    captured = capsys.readouterr()
    report = json.loads(captured.err)
    assert report["schema"] == mod.SCHEMA
    assert report["counts"]["violations"] == 0
    assert report["warnings"] == []
    assert "<!DOCTYPE" in captured.out


def test_both_format(tmp_path, capsys):
    path = tmp_path / "m.json"
    path.write_text(json.dumps(clean_document()), encoding="utf-8")
    assert mod.main([str(path), "--format", "both"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("<!DOCTYPE html>")
    tail = json.loads(out[out.index('{\n  "schema"'):])
    assert tail["schema"] == mod.SCHEMA


def test_no_clock_two_runs_identical(tmp_path, capsys):
    path = tmp_path / "m.json"
    path.write_text(json.dumps(clean_document()), encoding="utf-8")
    mod.main([str(path)])
    first = capsys.readouterr().out
    mod.main([str(path)])
    second = capsys.readouterr().out
    assert first == second


# ---------------------------------------------------------------- fixture parity

def test_fixture_matches_clean_document():
    state = render(fixture_document())
    assert state["violations"] == []
    assert state["warnings"] == []
    assert state["counts"]["meta_rows"] == 14


def test_fixture_html_starts_with_doctype():
    assert render(fixture_document())["html"].startswith("<!DOCTYPE html>")
