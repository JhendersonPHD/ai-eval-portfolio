from demo_embed_policy import parse_aspect, validate_embed, validate_html


def _embed(**overrides):
    embed = {"src": "https://example.com/demo", "title": "Demo",
             "sandbox": "allow-scripts allow-same-origin",
             "aspect_ratio": "16:9"}
    embed.update(overrides)
    return embed


def test_valid_embed_with_warning():
    result = validate_embed(_embed())
    assert result["ok"] is True
    assert result["issues"][0]["code"] == "scripts_same_origin"
    assert result["normalized"]["aspect_ratio"] == "16:9"


def test_missing_title_sandbox_and_aspect():
    result = validate_embed({"src": "https://example.com/demo"})
    codes = {i["code"] for i in result["issues"]}
    assert {"missing_title", "missing_sandbox", "missing_aspect"} <= codes
    assert result["ok"] is False


def test_unknown_flag_and_bad_src():
    result = validate_embed(_embed(sandbox="allow-scripts allow-magic",
                                   src="http://example.com/demo"))
    codes = {i["code"] for i in result["issues"]}
    assert "unknown_sandbox_flag" in codes and "bad_src" in codes


def test_aspect_from_dimensions_and_mismatch():
    result = validate_embed(_embed(aspect_ratio=None, width=1280, height=720))
    assert result["ok"] is True
    assert result["normalized"]["aspect_ratio"] == "16:9"
    result = validate_embed(_embed(width=800, height=600))
    assert "aspect_mismatch" in {i["code"] for i in result["issues"]}


def test_parse_aspect_and_allowed_aspects():
    assert parse_aspect("16:9") == (16, 9)
    assert parse_aspect("0:9") is None and parse_aspect("wide") is None
    result = validate_embed(_embed(aspect_ratio="3:2"),
                            allowed_aspects={"16:9"})
    assert "aspect_not_allowed" in {i["code"] for i in result["issues"]}


def test_validate_html_extracts_iframes():
    html = ('<iframe src="https://example.com/demo" title="Demo" '
            'sandbox="allow-scripts" width="1280" height="720"></iframe>')
    report = validate_html(html)
    assert report["checked"] == 1 and report["ok"] is True
    assert report["embeds"][0]["normalized"]["aspect_ratio"] == "16:9"
