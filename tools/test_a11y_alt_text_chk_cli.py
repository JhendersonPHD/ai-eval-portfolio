"""Tests for tools/a11y_alt_text_chk_cli.py — alt-text law set + rc matrix."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a11y_alt_text_chk_cli as t  # noqa: E402

TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                    "a11y_alt_text_chk_cli.py")


def codes(text, path="page.html", **kw):
    return [f["code"] for f in t.audit_text(text, path, **kw)["findings"]]


def only(text, path="page.html", **kw):
    rec = t.audit_text(text, path, **kw)
    assert len(rec["findings"]) == 1, rec["findings"]
    return rec["findings"][0]


def img(src="a.png", **attrs):
    parts = ['<img src="%s"' % src]
    for k, v in attrs.items():
        parts.append('%s="%s"' % (k, v))
    return " ".join(parts) + ">"


# ---------- M1 / M2 / decorative ----------
def test_html_missing_alt_is_m1():
    f = only("<p>x</p>" + img("a.png"))
    assert f["code"] == "M1" and f["line"] == 1


def test_html_empty_alt_is_decorative_not_a_finding():
    rec = t.audit_text(img("div.png", alt=""), "p.html")
    assert rec["findings"] == []
    assert rec["counts"]["decorative"] == 1 and rec["counts"]["covered"] == 0


def test_html_bare_alt_attribute_is_decorative():
    rec = t.audit_text("<img src='d.png' alt>", "p.html")
    assert rec["findings"] == []
    assert rec["counts"]["decorative"] == 1


def test_html_whitespace_alt_is_m2():
    f = only(img("a.png", alt="   "))
    assert f["code"] == "M2"


def test_aria_hidden_and_role_presentation_are_decorative():
    rec = t.audit_text(img("a.png", **{"aria-hidden": "true"})
                       + img("b.png", role="presentation")
                       + img("c.png", role="none"), "p.html")
    assert rec["findings"] == []
    assert rec["counts"]["decorative"] == 3


def test_data_uri_src_is_decorative():
    rec = t.audit_text(img("data:image/gif;base64,R0lGOD", alt="ignored"),
                       "p.html")
    assert rec["findings"] == [] and rec["counts"]["decorative"] == 1


def test_descriptive_alt_is_covered():
    rec = t.audit_text(img("a.png", alt="Median latency by model, Q4 2026"),
                       "p.html")
    assert rec["findings"] == []
    assert rec["counts"]["covered"] == 1
    assert rec["counts"]["coverage_pct"] == 100.0


def test_coverage_ignores_decorative_denominator():
    text = img("a.png", alt="Median latency by model") + img("d.png", alt="")
    rec = t.audit_text(text, "p.html")
    assert rec["counts"]["images"] == 2
    assert rec["counts"]["coverage_pct"] == 100.0


def test_decorative_only_page_is_fully_covered():
    rec = t.audit_text(img("d.png", alt="") + img("e.png", alt=""), "p.html")
    assert rec["counts"]["coverage_pct"] == 100.0


# ---------- G1 / G2 / V1 / R1 / D1 ----------
@pytest.mark.parametrize("alt", ["photo", "Image", "IMAGE 2", "chart_3",
                                "icon-1", "screenshot.", "  logo  ",
                                "untitled"])
def test_generic_alts_are_g1(alt):
    assert only(img("a.png", alt=alt))["code"] == "G1"


def test_descriptive_alt_containing_generic_word_passes():
    assert codes(img("a.png", alt="latency photo for the eval harness rack")) == []


def test_filename_alt_is_g2():
    f = only(img("hero.png", alt="hero-banner.png"))
    assert f["code"] == "G2"


def test_alt_equal_to_src_basename_is_g2():
    f = only(img("assets/hero.png", alt="Hero.PNG"))
    assert f["code"] == "G2"


def test_oversized_alt_is_v1():
    f = only(img("a.png", alt="x" * 126))
    assert f["code"] == "V1"


def test_alt_at_char_ceiling_passes():
    assert codes(img("a.png", alt="x" * 125)) == []


def test_max_alt_chars_is_configurable():
    assert only(img("a.png", alt="abcdefghij"), max_alt_chars=5)["code"] == "V1"


@pytest.mark.parametrize("alt", ["Image of a cat", "photo showing the rack",
                                "an icon of a lock",
                                "Screenshot depicting the dashboard"])
def test_redundant_prefix_is_r1(alt):
    assert "R1" in codes(img("a.png", alt=alt))


def test_duplicate_alt_for_different_src_is_d1():
    text = img("a.png", alt="Model accuracy by week") + \
        img("b.png", alt="model accuracy by week")
    assert codes(text) == ["D1"]


def test_duplicate_alt_for_same_src_is_not_d1():
    text = img("a.png", alt="Model accuracy by week") + \
        img("a.png", alt="Model accuracy by week")
    assert codes(text) == []


def test_line_numbers_track_source():
    text = "line one\nline two\n" + img("a.png")
    assert only(text)["line"] == 3


def test_findings_sorted_by_line_then_code():
    text = img("a.png") + "\n" + img("b.png", alt="photo")
    rec = t.audit_text(text, "p.html")
    assert [(f["line"], f["code"]) for f in rec["findings"]] == [(1, "M1"),
                                                                 (2, "G1")]


# ---------- HTML parsing robustness ----------
def test_uppercase_tag_and_single_quotes_parse():
    assert only("<IMG SRC='a.png'>")["code"] == "M1"


def test_html_comment_containing_img_is_ignored():
    assert codes("<!-- <img src='a.png'> -->") == []


def test_html_entity_in_alt_is_decoded_before_scoring():
    assert only(img("a.png", alt="Phot&#111;"))["code"] == "G1"


def test_no_images_is_clean():
    rec = t.audit_text("<p>no pictures here</p>", "p.html")
    assert rec["findings"] == [] and rec["counts"]["images"] == 0
    assert rec["counts"]["coverage_pct"] == 100.0


# ---------- Markdown ----------
def test_md_inline_image_missing_alt_is_m2():
    f = only("![](assets/cost.png)", "notes.md")
    assert f["code"] == "M2" and f["src"] == "assets/cost.png"


def test_md_empty_alt_exempt_with_flag():
    rec = t.audit_text("![](a.png)", "notes.md", allow_empty_md=True)
    assert rec["findings"] == [] and rec["counts"]["decorative"] == 1


def test_md_whitespace_alt_is_m2_even_with_flag():
    assert only("![  ](a.png)", "notes.md", allow_empty_md=True)["code"] == "M2"


def test_md_descriptive_alt_is_covered():
    rec = t.audit_text("![Cost per 1k tokens](assets/cost.png)", "n.md")
    assert rec["findings"] == [] and rec["counts"]["covered"] == 1


def test_md_generic_and_filename_alts():
    assert only("![photo](a.png)", "n.md")["code"] == "G1"
    assert only("![chart.png](a.png)", "n.md")["code"] == "G2"


def test_md_title_suffix_does_not_become_alt():
    rec = t.audit_text('![Cost per 1k tokens](a.png "Figure 3")', "n.md")
    assert rec["findings"] == [] and rec["counts"]["covered"] == 1


def test_md_angle_bracket_src_is_parsed():
    rec = t.audit_text("![Median latency by model](<assets/my file.png>)",
                       "n.md")
    assert rec["findings"] == [] and rec["counts"]["images"] == 1


def test_md_reference_image_is_scanned():
    f = only("![][lat]", "n.md")
    assert f["code"] == "M2" and f["src"] == "[lat]"
    rec = t.audit_text("![Median latency by model][lat]", "n.md")
    assert rec["findings"] == [] and rec["counts"]["images"] == 1


def test_md_fenced_code_images_are_ignored():
    text = "```\n![](never.png)\n```\n![Median latency by model](ok.png)"
    rec = t.audit_text(text, "n.md")
    assert rec["counts"]["images"] == 1 and rec["findings"] == []


def test_md_inline_code_images_are_ignored():
    rec = t.audit_text("use `![](x.png)` as the syntax", "n.md")
    assert rec["counts"]["images"] == 0


def test_md_escaped_bang_is_not_an_image():
    assert t.audit_text("\\![not an image](x.png)", "n.md")["counts"]["images"] == 0


def test_md_inline_html_img_is_scanned():
    text = "# notes\n\n<img src=\"a.png\">\n"
    assert only(text, "n.md")["code"] == "M1"


def test_md_line_numbers_survive_fences():
    text = "```\n![](a.png)\n```\n![](b.png)\n"
    assert only(text, "n.md")["line"] == 4


def test_md_duplicate_alt_across_syntaxes_is_d1():
    text = "![Model accuracy by week](a.png)\n<img src=\"b.png\" alt=\"Model accuracy by week\">"
    assert codes(text, "n.md") == ["D1"]


# ---------- scan() + summary ----------
def _page(tmp_path, name, body):
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return str(p)


def test_scan_summary_and_by_code(tmp_path):
    a = _page(tmp_path, "a.html", img("x.png") + img("y.png", alt="photo"))
    b = _page(tmp_path, "b.md", "![Median latency](z.png)")
    records, summary = t.scan([str(tmp_path)])
    assert summary["files"] == 2
    assert summary["images"] == 3 and summary["covered"] == 1
    assert summary["findings"] == 2
    assert summary["by_code"] == {"G1": 1, "M1": 1}
    assert summary["coverage_pct"] == 33.3
    assert [r["file"] for r in records] == sorted([a, b])


def test_scan_extension_filter(tmp_path):
    _page(tmp_path, "a.html", img("x.png"))
    _page(tmp_path, "b.txt", img("y.png"))
    _page(tmp_path, "c.md", "![](z.png)")
    _, summary = t.scan([str(tmp_path)], exts=(".html",))
    assert summary["files"] == 1 and summary["findings"] == 1


def test_scan_exclude_substring(tmp_path):
    _page(tmp_path, "keep.html", img("x.png"))
    _page(tmp_path, "vendor.html", img("y.png"))
    _, summary = t.scan([str(tmp_path)], excludes=("vendor",))
    assert summary["files"] == 1


def test_scan_skips_vendored_dirs(tmp_path):
    (tmp_path / "node_modules").mkdir()
    _page(tmp_path / "node_modules", "x.html", img("x.png"))
    _page(tmp_path, "ok.html", img("y.png", alt="Median latency by model"))
    _, summary = t.scan([str(tmp_path)])
    assert summary["files"] == 1 and summary["findings"] == 0


def test_scan_missing_path_raises_input_error():
    with pytest.raises(t.InputError, match="no such path"):
        t.scan(["/nonexistent/xyz"])


def test_scan_empty_dir_raises_input_error(tmp_path):
    with pytest.raises(t.InputError, match="no files matched"):
        t.scan([str(tmp_path)])


def test_scan_is_deterministic(tmp_path):
    _page(tmp_path, "a.html", img("x.png") + img("y.png", alt="photo"))
    first = t.scan([str(tmp_path)])[1]
    second = t.scan([str(tmp_path)])[1]
    assert first == second


# ---------- renderers ----------
def test_render_text_lists_file_line_code(tmp_path):
    p = _page(tmp_path, "a.html", img("x.png"))
    records, summary = t.scan([p])
    out = t.render_text(records, summary)
    assert "a.html:1: M1" in out and "1 findings" in out


def test_render_markdown_table_has_header_and_escapes_pipes(tmp_path):
    p = _page(tmp_path, "a.html", img("x.png", alt="a|b " + "y" * 130))
    records, summary = t.scan([p])
    out = t.render_markdown(records, summary)
    assert out.startswith("# Alt-text audit")
    assert "a\\|b" in out and "coverage" in out


def test_envelope_schema_and_shape(tmp_path):
    p = _page(tmp_path, "a.html", img("x.png"))
    records, summary = t.scan([p])
    env = t.envelope(records, summary, [p])
    assert env["schema"] == t.SCHEMA and env["version"] == t.VERSION
    assert env["summary"]["findings"] == 1 and env["files"][0]["file"] == p


# ---------- run() rc matrix ----------
def test_run_clean_rc0(capsys, tmp_path):
    p = _page(tmp_path, "a.html", img("x.png", alt="Median latency by model"))
    assert t.run([p]) == 0
    assert "coverage 100.0%" in capsys.readouterr().out


def test_run_findings_rc1(capsys, tmp_path):
    p = _page(tmp_path, "a.html", img("x.png"))
    assert t.run([p]) == 1
    assert "M1" in capsys.readouterr().out


def test_run_quiet_prints_nothing_when_clean(capsys, tmp_path):
    p = _page(tmp_path, "a.html", img("x.png", alt="Median latency by model"))
    assert t.run([p, "--quiet"]) == 0
    assert capsys.readouterr().out == ""


def test_run_quiet_still_reports_findings(capsys, tmp_path):
    p = _page(tmp_path, "a.html", img("x.png"))
    assert t.run([p, "--quiet"]) == 1
    assert "M1" in capsys.readouterr().out


def test_run_min_coverage_gate_rc1(capsys, tmp_path):
    p = _page(tmp_path, "a.html",
              img("x.png", alt="Median latency by model") + img("y.png"))
    assert t.run([p, "--min-coverage", "100"]) == 1
    assert "gate: coverage 50.0%" in capsys.readouterr().err


def test_run_min_coverage_pass_rc0(tmp_path):
    p = _page(tmp_path, "a.html", img("x.png", alt="Median latency by model"))
    assert t.run([p, "--min-coverage", "100"]) == 0


def test_run_json_envelope(capsys, tmp_path):
    p = _page(tmp_path, "a.html", img("x.png"))
    assert t.run([p, "--json"]) == 1
    env = json.loads(capsys.readouterr().out)
    assert env["schema"] == t.SCHEMA
    assert env["summary"]["by_code"] == {"M1": 1}


def test_run_markdown_output(capsys, tmp_path):
    p = _page(tmp_path, "a.html", img("x.png"))
    assert t.run([p, "--markdown"]) == 1
    assert capsys.readouterr().out.startswith("# Alt-text audit")


def test_run_json_and_markdown_exclusive_rc2(capsys, tmp_path):
    p = _page(tmp_path, "a.html", img("x.png"))
    assert t.run([p, "--json", "--markdown"]) == 2
    assert "exclusive" in capsys.readouterr().err


def test_run_no_paths_rc2(capsys):
    assert t.run([]) == 2
    assert "no paths" in capsys.readouterr().err


def test_run_missing_path_rc2(capsys):
    assert t.run(["/nonexistent/xyz"]) == 2
    assert "no such path" in capsys.readouterr().err


def test_run_out_writes_report(tmp_path):
    p = _page(tmp_path, "a.html", img("x.png"))
    out = tmp_path / "report.json"
    assert t.run([p, "--json", "--out", str(out)]) == 1
    assert json.loads(out.read_text())["schema"] == t.SCHEMA


def test_run_out_protected_path_refused_rc2(capsys, tmp_path):
    p = _page(tmp_path, "a.html", img("x.png"))
    assert t.run([p, "--out", "/home/jonathon/ZWork/report.txt"]) == 2
    assert "protected" in capsys.readouterr().err
    assert not Path("/home/jonathon/ZWork/report.txt").exists()


def test_run_version(capsys):
    assert t.run(["--version"]) == 0
    assert t.SCHEMA in capsys.readouterr().out


def test_run_demo_writes_pair(capsys, tmp_path):
    d = tmp_path / "demo"
    assert t.run(["--demo", str(d)]) == 0
    assert (d / "demo.html").exists() and (d / "demo.md").exists()
    assert t.run([str(d)]) == 1


def test_run_demo_protected_path_refused(capsys):
    assert t.run(["--demo", "/home/jonathon/ZWork/nope"]) == 2
    assert "protected" in capsys.readouterr().err
    assert not Path("/home/jonathon/ZWork/nope").exists()


def test_run_demo_pair_findings_are_the_documented_ones(tmp_path):
    d = tmp_path / "demo"
    t.run(["--demo", str(d)])
    records, summary = t.scan([str(d)])
    assert summary["by_code"] == {"G1": 1, "M1": 1, "M2": 1}
    assert summary["decorative"] == 1


def test_cli_subprocess_exit_codes(tmp_path):
    p = _page(tmp_path, "a.html", img("x.png"))
    r = subprocess.run([sys.executable, TOOL, p], capture_output=True,
                       text=True)
    assert r.returncode == 1 and "M1" in r.stdout
    r2 = subprocess.run([sys.executable, TOOL, "--version"],
                        capture_output=True, text=True)
    assert r2.returncode == 0 and t.SCHEMA in r2.stdout
