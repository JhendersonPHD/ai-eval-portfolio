import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from link_rot_lint import (  # noqa: E402
    build_report, check_text, check_url, collect_files, extract_links, main,
)


def test_clean_urls():
    assert check_url("https://jonathonhendersonphd.com/case-studies/x.html") == []
    assert check_url("https://sub.jonathonhendersonphd.com/path") == []  # dotted host, not placeholder
    assert check_url("#section", "Section") == []


def test_bare_and_fragment_anchors():
    assert check_url("#") == ["bare anchor '#'"]
    assert any("empty text" in i for i in check_url("#frag", ""))
    assert check_url("#frag", "Section") == []


def test_placeholder_hosts():
    assert any("placeholder host" in i for i in check_url("https://example.com/x"))
    assert any("placeholder host" in i for i in check_url("http://localhost:8080/"))
    assert any("placeholder host" in i for i in check_url("https://yourdomain.com/"))


def test_malformed_urls():
    assert check_url("") == ["empty link target"]
    assert any("double scheme" in i for i in check_url("https://https://x.test/"))
    assert any("bare scheme" in i for i in check_url("https://"))
    assert any("space" in i for i in check_url("https://x.test/a b"))
    assert any("host without dot" in i for i in check_url("https://intranet/page"))
    assert any("malformed scheme" in i for i in check_url("https//x.test/"))


def test_extract_and_check_text():
    text = ("[good](https://jonathonhendersonphd.com/x.html)\n"
            "[bad](https://example.com/)\n"
            "[anchor](#)\n"
            "bare https://example.org/page here\n"
            "<https://example.net/auto>\n")
    links = list(extract_links(text))
    assert len(links) == 5
    issues = check_text(text, "doc.md")
    assert len(issues) == 4
    assert all(i.startswith("doc.md:") for i in issues)


def test_unbalanced_parens():
    assert any("unbalanced" in i for i in check_text("[x](https://x.test/a(b)", "d.md"))


def test_collect_files(tmp_path):
    (tmp_path / "a.md").write_text("# A")
    (tmp_path / "b.txt").write_text("x")
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.md").write_text("# C")
    assert collect_files(tmp_path) == [tmp_path / "a.md", sub / "c.md"]
    assert collect_files(tmp_path / "a.md") == [tmp_path / "a.md"]
    assert collect_files(tmp_path / "b.txt") == []
    assert collect_files(tmp_path / "missing") is None


def test_main_json_out_and_exit_codes(tmp_path, capsys):
    doc = tmp_path / "doc.md"
    doc.write_text("[ok](https://jonathonhendersonphd.com/x.html)\n")
    assert main([str(doc)]) == 0
    capsys.readouterr()  # drain human output from the first run
    assert main([str(doc), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["schema"] == "l3-portfolio/link-rot/v1"
    assert report["file_count"] == 1 and report["issue_count"] == 0
    dest = tmp_path / "nested" / "report.json"
    assert main([str(doc), "--out", str(dest)]) == 0
    assert json.loads(dest.read_text())["file_count"] == 1
    assert main([str(tmp_path / "missing")]) == 2
    doc.write_text("[bad](https://example.com/)\n")
    assert main([str(doc)]) == 1


def test_build_report_counts(tmp_path):
    (tmp_path / "a.md").write_text("[bad](https://example.com/)\n")
    report = build_report([tmp_path / "a.md"])
    assert report["file_count"] == 1 and report["issue_count"] == 1
