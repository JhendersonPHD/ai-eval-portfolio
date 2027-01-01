import pytest

from ft7_og_meta_checker import (
    OgMetaCheckerError,
    check_og_meta,
    inspect_head,
    is_og_meta_ok,
    render_markdown,
)

GOOD = """<!doctype html><html><head>
<title>Eval Monitor Studio: grounded case study</title>
<meta name="description" content="A grounded case study of eval monitoring with reproducible benchmarks, charts, and verified metrics for reviewers.">
<link rel="canonical" href="https://example.com/eval-monitor-studio">
<meta property="og:image" content="https://example.com/og/eval-monitor-studio.png">
</head></html>"""


def test_good_head_passes():
    assert is_og_meta_ok(GOOD)
    fields = inspect_head(GOOD)
    assert fields["title"].startswith("Eval Monitor Studio")
    assert fields["canonical"] == "https://example.com/eval-monitor-studio"
    assert fields["og_image"].endswith(".png")
    assert fields["duplicates"] == {"canonical": 1, "og_image": 1}


def test_missing_and_relative_tags_fail():
    report = check_og_meta("<html><head><title>Short</title></head></html>")
    assert not report["ok"]
    assert any("missing meta description" in e for e in report["errors"])
    assert any("missing canonical" in e for e in report["errors"])
    assert any("missing og_image" in e for e in report["errors"])
    assert any("title short" in w for w in report["warnings"])
    relative = GOOD.replace('href="https://example.com/eval-monitor-studio"',
                            'href="/eval-monitor-studio"')
    assert any("canonical must be an absolute https" in e
               for e in check_og_meta(relative)["errors"])
    http_img = GOOD.replace('content="https://example.com/og/',
                            'content="http://example.com/og/')
    assert any("og_image must be an absolute https" in e
               for e in check_og_meta(http_img)["errors"])


def test_length_bounds_and_duplicates():
    long_title = GOOD.replace(
        "<title>Eval Monitor Studio: grounded case study</title>",
        f"<title>{'x' * 61}</title>")
    assert any("title too long" in e for e in check_og_meta(long_title)["errors"])
    dup = GOOD.replace("</head>", '<link rel="canonical" href="https://example.com/dup"></head>')
    report = check_og_meta(dup)
    assert report["ok"] and any("duplicate canonical" in w for w in report["warnings"])
    short_desc = GOOD.replace(
        'content="A grounded case study of eval monitoring with reproducible benchmarks, charts, and verified metrics for reviewers."',
        'content="Too short."')
    assert any("description short" in w for w in check_og_meta(short_desc)["warnings"])


def test_case_insensitive_and_render():
    upper = GOOD.replace('name="description"', 'NAME="Description"').replace(
        'property="og:image"', 'PROPERTY="OG:IMAGE"')
    assert is_og_meta_ok(upper)
    assert "OK: title, description" in render_markdown(check_og_meta(GOOD))
    assert "ERROR:" in render_markdown(check_og_meta("<html><head></head></html>"))
    with pytest.raises(OgMetaCheckerError):
        inspect_head("   ")
