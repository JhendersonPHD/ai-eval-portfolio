from og_meta_completeness import check_file, check_html, check_metadata

GOOD_HTML = """<!doctype html><html><head>
<title>Case Study: RAG Faithfulness</title>
<meta name="description" content="A reproducible evaluation of retrieval faithfulness with grounded metrics.">
<link rel="canonical" href="https://example.org/case-studies/rag-faithfulness/">
<meta property="og:title" content="Case Study: RAG Faithfulness">
<meta property="og:description" content="A reproducible evaluation of retrieval faithfulness with grounded metrics.">
<meta property="og:url" content="https://example.org/case-studies/rag-faithfulness/">
<meta property="og:type" content="article">
<meta property="og:image" content="https://example.org/og/rag.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
</head><body></body></html>"""

GOOD_DICT = {
    "title": "Case Study: RAG Faithfulness",
    "description": "A reproducible evaluation of retrieval faithfulness with grounded metrics.",
    "canonical": "https://example.org/case-studies/rag-faithfulness/",
    "og_image": "https://example.org/og/rag.png",
    "image_width": 1200, "image_height": 630,
}


def _codes(report):
    return {i["code"] for i in report["issues"]}


def test_complete_html_passes():
    report = check_html(GOOD_HTML)
    assert report["ok"] is True and report["issues"] == []
    assert report["metadata"]["canonical"].startswith("https://")


def test_complete_dict_passes():
    assert check_metadata(GOOD_DICT)["ok"] is True


def test_missing_everything_reports_all_required():
    report = check_html("<html><head></head></html>")
    codes = _codes(report)
    assert {"missing_title", "missing_description", "missing_canonical",
            "missing_image", "missing_image_width",
            "missing_image_height"} <= codes
    assert report["ok"] is False


def test_relative_canonical_and_image_rejected():
    report = check_metadata({**GOOD_DICT, "canonical": "/case-studies/x/",
                             "og_image": "og/x.png"})
    assert {"canonical_not_absolute", "image_not_absolute"} <= _codes(report)


def test_og_title_and_url_mismatch():
    report = check_metadata({**GOOD_DICT, "og_title": "Other",
                             "og_url": "https://example.org/other/"})
    assert {"og_title_mismatch", "og_url_mismatch"} <= _codes(report)


def test_bad_dims_and_nonstandard_dims():
    report = check_metadata({**GOOD_DICT, "image_width": 0,
                             "image_height": "tall"})
    assert {"missing_image_width", "missing_image_height"} <= _codes(report)
    report = check_metadata({**GOOD_DICT, "image_width": 800,
                             "image_height": 800})
    assert report["ok"] is True  # warning only
    assert "image_dims_not_standard" in _codes(report)


def test_duplicate_meta_and_air_gap():
    html = GOOD_HTML.replace(
        "</head>",
        '<meta property="og:image" content="https://example.org/dup.png"></head>')
    assert "duplicate_meta" in _codes(check_html(html))
    assert "air_gap" in _codes(check_metadata(
        {**GOOD_DICT, "title": "GlassThorn case study"}))


def test_short_description_and_check_file(tmp_path):
    assert "description_too_short" in _codes(
        check_metadata({**GOOD_DICT, "description": "Too short."}))
    path = tmp_path / "case.html"
    path.write_text(GOOD_HTML, encoding="utf-8")
    assert check_file(path)["ok"] is True
