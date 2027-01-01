import pytest

from ft7_poster_name_audit import (
    PosterNameError,
    audit_directory,
    check_extension_consistency,
    render_markdown,
    validate_batch,
    validate_name,
)


def test_valid_slug_names_pass():
    for name in ("poster-hero.png", "case-study-2027.webp", "eval-poster-01.svg"):
        result = validate_name(name)
        assert result["ok"] is True, result
        assert result["issues"] == []


def test_uppercase_and_spaces_flagged():
    assert {i["code"] for i in validate_name("Poster Hero.PNG")["issues"]} >= {"uppercase", "extension_case"}
    assert "whitespace" in {i["code"] for i in validate_name("my poster.png")["issues"]}


def test_slug_structure_rules():
    assert "double_hyphen" in {i["code"] for i in validate_name("bad--name.png")["issues"]}
    assert "leading_hyphen" in {i["code"] for i in validate_name("-bad.png")["issues"]}
    assert "trailing_hyphen" in {i["code"] for i in validate_name("bad-.png")["issues"]}
    assert "empty_stem" in {i["code"] for i in validate_name(".png")["issues"]}
    assert "missing_extension" in {i["code"] for i in validate_name("poster")["issues"]}
    assert "double_dot" in {i["code"] for i in validate_name("poster..png")["issues"]}


def test_extension_set_enforced():
    assert validate_name("poster.bmp")["ok"] is False
    assert "unexpected_extension" in {i["code"] for i in validate_name("poster.bmp")["issues"]}
    assert validate_name("poster.bmp", allowed_extensions=["bmp"])["ok"] is True
    with pytest.raises(PosterNameError):
        validate_name("poster.png", allowed_extensions=[])
    with pytest.raises(PosterNameError):
        validate_name("poster.png", allowed_extensions=["PNG"])


def test_empty_and_non_string():
    assert validate_name("  ")["issues"][0]["code"] == "empty"
    with pytest.raises(PosterNameError):
        validate_name(42)


def test_batch_and_extension_consistency():
    batch = validate_batch(["good-poster.png", "Bad Name.PNG", "clip.mp4"])
    assert batch["total"] == 3 and batch["ok_count"] == 2 and batch["bad_count"] == 1
    ext = check_extension_consistency(["a.png", "b.png", "c.bmp", "noext"])
    assert ext["by_extension"] == {"png": 2, "bmp": 1, "<none>": 1}
    assert ext["unexpected"] == ["bmp"] and ext["ok"] is False


def test_audit_directory(tmp_path):
    (tmp_path / "good-poster.png").write_bytes(b"x")
    (tmp_path / "Bad Poster.PNG").write_bytes(b"x")
    (tmp_path / "subdir").mkdir()
    report = audit_directory(tmp_path)
    assert report["total"] == 2 and report["ok_count"] == 1 and report["bad_count"] == 1
    assert report["extensions"]["by_extension"] == {"png": 2}
    md = render_markdown(report)
    assert "Bad Poster.PNG" in md and "good-poster.png" in md
    with pytest.raises(PosterNameError):
        audit_directory(tmp_path / "subdir" / "missing")
