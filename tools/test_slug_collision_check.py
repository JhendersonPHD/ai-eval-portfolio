import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from slug_collision_check import (  # noqa: E402
    build_report, check_entries, extract_entries, main, resolve_slug,
)


def test_resolve_slug_precedence_and_normalization():
    assert resolve_slug({"slug": "My-Slug", "url": "https://x.test/other.html"}) == ("my-slug", "slug")
    assert resolve_slug({"url": "https://x.test/case-studies/Foo_Bar.HTML"}) == ("foo_bar", "url")
    assert resolve_slug({"path": "site/case-studies/Case-Study-1.md"}) == ("case-study-1", "path")
    assert resolve_slug({"id": "entry-9"}) == ("entry-9", "id")
    assert resolve_slug({"title": "no locator"}) == (None, None)


def test_duplicate_and_invalid_slugs():
    issues, slugs = check_entries([
        {"id": "a", "slug": "dup-slug"},
        {"id": "b", "url": "https://x.test/dup-slug.html"},
        {"id": "c", "slug": "Bad Slug!"},
        {"title": "no locator"},
    ])
    assert slugs == {"dup-slug": "a", "bad slug!": "c"}
    assert any("duplicate slug" in i for i in issues)
    assert any("invalid slug" in i for i in issues)
    assert any("missing slug locator" in i for i in issues)


def test_duplicate_url():
    issues, _ = check_entries([
        {"id": "a", "url": "https://x.test/a.html"},
        {"id": "b", "url": "https://x.test/a.html"},
    ])
    assert any("duplicate url" in i for i in issues)


def test_redirect_alias_checks():
    issues, _ = check_entries([
        {"id": "a", "slug": "new-page", "redirect": "old-page"},
        {"id": "b", "slug": "old-page", "aliases": ["legacy"]},
        {"id": "c", "slug": "other", "aliases": ["legacy", "new-page"]},
        {"id": "d", "slug": "dangling", "redirect_to": "nowhere"},
    ])
    assert any("duplicate alias" in i for i in issues)
    assert any("shadows canonical slug" in i for i in issues)
    assert any("redirect target 'nowhere'" in i for i in issues)


def test_redirect_chain_and_loop():
    issues, _ = check_entries([
        {"id": "a", "slug": "a", "redirect_to": "b"},
        {"id": "b", "slug": "b", "redirect_to": "c"},
        {"id": "c", "slug": "c"},
    ])
    assert any("redirect chain" in i for i in issues)
    issues, _ = check_entries([
        {"id": "x", "slug": "x", "redirect_to": "y"},
        {"id": "y", "slug": "y", "redirect_to": "x"},
    ])
    assert any("redirect loop" in i for i in issues)


def test_extract_entries_shapes():
    assert extract_entries([{"id": "a"}])[0] == [{"id": "a"}]
    assert extract_entries({"studies": [{"id": "a"}]})[0] == [{"id": "a"}]
    assert extract_entries({"items": [{"id": "a"}]})[0] == [{"id": "a"}]
    assert extract_entries({"url": "x"})[1] and extract_entries([])[1]
    assert extract_entries([1])[1]


def _write(tmp_path, payload):
    src = tmp_path / "meta.json"
    src.write_text(json.dumps(payload))
    return src


def test_main_json_out_and_exit_codes(tmp_path, capsys):
    src = _write(tmp_path, {"entries": [
        {"id": "a", "url": "https://example.test/case-studies/a.html"},
        {"id": "b", "url": "https://example.test/case-studies/b.html"}]})
    assert main([str(src)]) == 0
    capsys.readouterr()  # drain human output from the first run
    assert main([str(src), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["schema"] == "l3-portfolio/slug-collision/v1"
    assert report["slugs"] == ["a", "b"] and report["issues"] == []
    dest = tmp_path / "nested" / "report.json"
    assert main([str(src), "--out", str(dest)]) == 0
    assert json.loads(dest.read_text())["slug_count"] == 2
    assert main([str(tmp_path / "missing.json")]) == 2
    assert main([str(_write(tmp_path, {"entries": [{"id": "a", "slug": "dup"},
                                                  {"id": "b", "slug": "dup"}]}))]) == 1


def test_build_report_counts():
    report = build_report([{"id": "a", "slug": "a"}, {"id": "b", "slug": "a"}])
    assert report["entry_count"] == 2 and report["slug_count"] == 1
    assert len(report["issues"]) == 1
