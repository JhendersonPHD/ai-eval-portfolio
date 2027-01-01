import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from og_card_spec import build_spec, main, render_svg, validate_card, wrap_text  # noqa: E402

GOOD = {"title": "JEPA World-Model Eval: Grounding, Drift & Failure Modes",
        "slug": "jepa-world-model-eval", "summary": "Grounding and drift audit of a JEPA world model.",
        "url": "https://example.test/case-studies/jepa", "site_name": "L3 Portfolio",
        "published": "2026-12-31",
        "metrics": [{"label": "grounding", "value": "0.71"}, "drift: 4.2%"],
        "tags": ["eval", "jepa"]}


def test_validate_good_and_wrapper():
    card, errors, warnings = validate_card(GOOD)
    assert errors == [] and card["metrics"] == ["grounding: 0.71", "drift: 4.2%"]
    assert warnings == []
    card2, errors2, _ = validate_card({"case_study": GOOD})
    assert errors2 == [] and card2["title"] == GOOD["title"]


def test_validate_rejections():
    assert validate_card({})[1] == ["title_missing"]
    assert validate_card({"title": "x" * 101})[1] == ["title_too_long"]
    assert validate_card({"title": "ok", "slug": "Bad Slug!"})[1] == ["slug_invalid"]
    assert validate_card({"title": "ok", "url": "ftp://x"})[1] == ["url_invalid"]
    assert validate_card({"title": "ok", "metrics": []})[1] == ["bad_metric_count"]
    assert "published_invalid" in validate_card({"title": "ok", "published": "31/12/2026"})[2]
    assert validate_card({"title": "ok", "metrics": [{"label": "x"}]})[1] == ["bad_metric"]
    assert validate_card({"title": "ok", "tags": ["t"] * 7})[1] == ["bad_tag_count"]
    assert validate_card([1])[1] == ["top level must be an object"]


def test_render_svg_contract():
    card, _, _ = validate_card(GOOD)
    svg = render_svg(card)
    assert 'width="1200" height="630" viewBox="0 0 1200 630"' in svg
    assert svg.index("<title>") < svg.index("<desc>") < svg.index("<rect")
    assert 'role="img"' in svg and "<script" not in svg
    assert "Grounding, Drift &amp; Failure Modes" in svg  # escaped, wrapped
    assert "grounding: 0.71" in svg and "example.test" in svg
    assert render_svg(card) == svg  # deterministic


def test_wrap_and_truncation():
    lines = wrap_text("one two three four five six seven eight nine ten", 10)
    assert all(len(line) <= 10 for line in lines) and lines[0] == "one two"
    assert wrap_text("supercalifragilistic", 5) == ["super", "calif", "ragil", "istic"]


def _write(tmp_path, payload):
    src = tmp_path / "card.json"
    src.write_text(json.dumps(payload))
    return src


def test_main_exit_codes_and_out(tmp_path):
    src = _write(tmp_path, GOOD)
    dest = tmp_path / "nested" / "card.svg"
    assert main([str(src), "--out", str(dest)]) == 0
    assert dest.read_text().startswith("<svg")
    assert main([str(_write(tmp_path, {"title": "ok"}))]) == 1  # url_missing warning
    assert main([str(_write(tmp_path, {}))]) == 2
    assert main([str(tmp_path / "missing.json")]) == 2


def test_build_spec_hash():
    card, _, _ = validate_card(GOOD)
    spec = build_spec(card, [], [], render_svg(card))
    assert spec["schema"] == "l3-portfolio/og-card-spec/v1"
    assert (spec["width"], spec["height"]) == (1200, 630) and len(spec["svg_sha256"]) == 64
