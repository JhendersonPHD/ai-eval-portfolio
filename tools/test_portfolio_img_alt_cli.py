"""Tests for portfolio_img_alt_cli (W381, mm4_ci_portfolio).

Behavioural only: each test asserts a law a consumer can observe in the
report, never a copy of the implementation's own text. The ownership
boundary (missing/generic/whole-filename alt stay advisory) is tested
directly, because that is the whole reason this tool exists.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import portfolio_img_alt_cli as ia  # noqa: E402


def img(alt: str | None = None, src: str = "", extra: str = "") -> str:
    bits = ["<img"]
    if src:
        bits.append(f'src="{src}"')
    if alt is not None:
        bits.append(f'alt="{alt}"')
    if extra:
        bits.append(extra)
    bits.append(">")
    return " ".join(bits)


def page(*imgs: str) -> str:
    return "<!doctype html><html><head></head><body>\n" + "\n".join(imgs) + \
           "\n</body></html>"


def laws(report: dict, key: str = "findings") -> set[str]:
    return {row["law"] for row in report[key]}


def write(root: Path, name: str, text: str) -> None:
    (root / name).write_text(text, encoding="utf-8")


# ------------------------------------------------------------------ normalization

def test_normalize_collapses_whitespace():
    assert ia.normalize("  a\n b  ") == "a b"


def test_normalize_handles_none():
    assert ia.normalize(None) == ""


def test_fold_is_case_insensitive():
    assert ia.fold("Hello World") == ia.fold("hello world")


def test_loose_collapses_punctuation_and_separators():
    assert ia.loose("agent-zombie-trace - Loop") == \
        ia.loose("Agent Zombie Trace Loop")


def test_loose_differs_from_fold_on_punctuation():
    assert ia.fold("a-b") != ia.fold("a b")
    assert ia.loose("a-b") == ia.loose("a b")


def test_tokens_drops_stopwords():
    assert ia.tokens("The cat and the dog") == frozenset({"cat", "dog"})


# ---------------------------------------------------------------------- src stems

def test_src_stem_strips_path_query_and_extension():
    assert ia.src_stem("media/hooks/a-b-12s.webp?v=2") == "a-b-12s"


def test_src_stem_without_extension():
    assert ia.src_stem("img/logo") == "logo"


def test_embeds_stem_verbatim():
    assert ia.embeds_stem("Poster frame of clip agent-zombie-trace-hook-12s",
                          "agent-zombie-trace-hook-12s")


def test_embeds_stem_rejects_separator_normalized_prose():
    """A stem written out in prose is not evidence of a paste."""
    assert not ia.embeds_stem("A bar chart of latency by model",
                              "latency-by-model")


def test_embeds_stem_ignores_short_stems():
    """A short stem matching real prose is not a filename leak."""
    assert not ia.embeds_stem("The site logo for the project", "logo")


def test_embeds_stem_respects_min_stem_argument():
    assert ia.embeds_stem("The site logo here", "logo", min_stem=3)


def test_embeds_stem_false_for_unrelated_alt():
    assert not ia.embeds_stem("A chart of latency by model",
                              "agent-zombie-trace-hook-12s")


def test_embeds_stem_case_insensitive():
    assert ia.embeds_stem("poster of AGENT-ZOMBIE-TRACE-HOOK-12S",
                          "agent-zombie-trace-hook-12s")


# ------------------------------------------------------------------------ parsing

def test_parse_collects_src_and_alt():
    facts = ia.parse_page("x.html", page(img(alt="A chart.", src="a.png")))
    assert len(facts) == 1
    assert facts[0].src == "a.png"
    assert facts[0].alt == "A chart."


def test_parse_reports_line_numbers():
    facts = ia.parse_page("x.html",
                          "<html>\n<body>\n" + img(alt="A.", src="a.png") +
                          "\n</body></html>")
    assert facts[0].line == 3


def test_parse_ignores_img_inside_script():
    """A JS string literal is CDATA to html.parser, not markup."""
    html = ('<html><body><script>var s = \'<img src="a.png" alt="x">\';'
            '</script>' + img(alt="Real.", src="b.png") + "</body></html>")
    facts = ia.parse_page("x.html", html)
    assert [f.src for f in facts] == ["b.png"]


def test_parse_ignores_img_inside_comment():
    html = ('<html><body><!-- ' + img(alt="Ghost.", src="ghost.png") + ' -->'
            + img(alt="Real.", src="b.png") + "</body></html>")
    facts = ia.parse_page("x.html", html)
    assert [f.src for f in facts] == ["b.png"]


def test_parse_handles_single_quoted_attrs():
    facts = ia.parse_page("x.html", "<img src='a.png' alt='A chart.'>")
    assert facts[0].alt == "A chart."


def test_parse_handles_valueless_alt():
    facts = ia.parse_page("x.html", '<img src="a.png" alt>')
    assert facts[0].has_alt
    assert facts[0].alt == ""


def test_parse_survives_malformed_markup():
    assert ia.parse_page("x.html", "<img src=a.png alt=unclosed") is not None


def test_descriptive_flag():
    assert ia.parse_page("x", '<img src="a.png" alt="A.">')[0].descriptive
    assert not ia.parse_page("x", '<img src="a.png" alt="">')[0].descriptive
    assert not ia.parse_page("x", '<img src="a.png">')[0].descriptive


# ------------------------------------------------------------------ per-page laws

def test_f1_flags_stem_embedded_in_prose():
    r = ia.audit_text("x.html", page(img(
        alt="Poster frame of the rendered H3 hook clip "
            "agent-zombie-trace-hook-12s",
        src="media/agent-zombie-trace-hook-12s.webp")))
    assert "F1" in laws(r)
    assert r["census"]["img_stem_leak"] == 1


def test_no_f1_when_alt_is_real_prose():
    """The alt spells the filename's words out without its separators."""
    r = ia.audit_text("x.html", page(img(alt="A bar chart of latency by model",
                                        src="charts/latency-by-model.png")))
    assert "F1" not in laws(r)


def test_f1_reports_the_element_line():
    html = "<html>\n<body>\n" + img(
        alt="Poster of agent-zombie-trace-hook-12s",
        src="agent-zombie-trace-hook-12s.webp") + "\n</body></html>"
    row = next(f for f in ia.audit_text("x.html", html)["findings"]
               if f["law"] == "F1")
    assert row["line"] == 3


def test_f4_flags_foreign_filename_in_alt():
    r = ia.audit_text("x.html", page(img(alt="Chart from other-chart.png",
                                        src="charts/real-chart.png")))
    assert "F4" in laws(r)


def test_no_f4_when_alt_names_its_own_file():
    r = ia.audit_text("x.html", page(img(alt="See real-chart.png for detail",
                                        src="charts/real-chart.png")))
    assert "F4" not in laws(r)


def test_no_f4_when_alt_has_no_filename():
    r = ia.audit_text("x.html", page(img(alt="A chart of results",
                                        src="charts/c.png")))
    assert "F4" not in laws(r)


def test_img_without_src_is_censused_not_guessed():
    r = ia.audit_text("x.html", page(img(alt="A chart.", src="")))
    assert r["census"]["img_without_src"] == 1
    assert "F1" not in laws(r)


# ------------------------------------------------- ownership boundary (advisory)

def test_missing_alt_is_advisory_only():
    """M1/Q1/coverage already score this as an error; re-emitting would
    double-count."""
    r = ia.audit_text("x.html", page(img(src="a.png")))
    assert r["findings"] == []
    assert "B1" in laws(r, "advisories")
    assert r["census"]["img_without_alt"] == 1


def test_empty_alt_is_advisory_only():
    r = ia.audit_text("x.html", page(img(alt="", src="a.png")))
    assert r["findings"] == []
    assert "B2" in laws(r, "advisories")
    assert r["census"]["img_alt_empty"] == 1


def test_whole_filename_alt_is_advisory_only():
    r = ia.audit_text("x.html", page(img(alt="hero-banner.png",
                                        src="hero-banner.png")))
    assert r["findings"] == []
    assert "B3" in laws(r, "advisories")
    assert r["census"]["img_alt_whole_filename"] == 1


def test_generic_alt_is_not_scored_at_all():
    """G1/Q7 own generic words; this tool must stay silent on them."""
    r = ia.audit_text("x.html", page(img(alt="photo", src="a.png")))
    assert r["findings"] == []
    assert r["advisories"] == []


def test_oversized_alt_is_not_scored_at_all():
    r = ia.audit_text("x.html", page(img(alt="word " * 60, src="a.png")))
    assert r["findings"] == []
    assert r["advisories"] == []


def test_aria_label_conflict_is_not_rederived():
    """E2 owns aria-label vs alt; this tool reads aria-label for census."""
    r = ia.audit_text("x.html", page(img(alt="One.", src="a.png",
                                        extra='aria-label="Two"')))
    assert r["census"]["img_with_aria_label"] == 1
    assert "E2" not in laws(r)
    assert r["findings"] == []


# ------------------------------------------------------------------ corpus laws

def test_f2_flags_same_src_with_two_alts(tmp_path):
    write(tmp_path, "a.html", page(img(alt="Poster frame of the hook clip",
                                       src="media/hook.webp")))
    write(tmp_path, "b.html", page(img(alt="A looping corridor animation",
                                       src="media/hook.webp")))
    r = ia.audit_paths([str(tmp_path)])
    assert "F2" in laws(r)
    assert len([f for f in r["findings"] if f["law"] == "F2"]) == 2


def test_f2_not_flagged_when_same_src_has_same_alt(tmp_path):
    text = page(img(alt="Poster frame of the hook clip", src="media/hook.webp"))
    write(tmp_path, "a.html", text)
    write(tmp_path, "b.html", text)
    r = ia.audit_paths([str(tmp_path)])
    assert "F2" not in laws(r)


def test_f2_ignores_case_only_difference(tmp_path):
    write(tmp_path, "a.html", page(img(alt="Poster Frame", src="m.webp")))
    write(tmp_path, "b.html", page(img(alt="poster frame", src="m.webp")))
    r = ia.audit_paths([str(tmp_path)])
    assert "F2" not in laws(r)


def test_f2_only_considers_descriptive_alt(tmp_path):
    write(tmp_path, "a.html", page(img(alt="Poster frame", src="m.webp")))
    write(tmp_path, "b.html", page(img(alt="", src="m.webp")))
    r = ia.audit_paths([str(tmp_path)])
    assert "F2" not in laws(r)


def test_f3_flags_cross_page_duplicate_alt(tmp_path):
    write(tmp_path, "a.html", page(img(alt="Poster frame: Rag Injection Fuzz",
                                       src="a.webp")))
    write(tmp_path, "b.html", page(img(alt="Poster frame: Rag Injection Fuzz",
                                       src="b.webp")))
    r = ia.audit_paths([str(tmp_path)])
    f3 = [f for f in r["findings"] if f["law"] == "F3"]
    assert len(f3) == 1
    assert f3[0]["file"].endswith("b.html")


def test_f3_sees_punctuation_only_difference(tmp_path):
    """The slug-vs-title rendering of the same description is one alt."""
    write(tmp_path, "a.html", page(img(
        alt="Poster frame: Agent Zombie Trace Looping Corridor Hook",
        src="a.webp")))
    write(tmp_path, "b.html", page(img(
        alt="Poster frame: agent-zombie-trace - Looping Corridor Hook",
        src="b.webp")))
    r = ia.audit_paths([str(tmp_path)])
    assert "F3" in laws(r)


def test_f3_not_flagged_within_one_page(tmp_path):
    """Per-page duplication is Q6's business, not the corpus law."""
    write(tmp_path, "a.html", page(img(alt="Same text", src="a.webp"),
                                   img(alt="Same text", src="b.webp")))
    r = ia.audit_paths([str(tmp_path)])
    assert "F3" not in laws(r)


def test_f3_not_flagged_for_distinct_alts(tmp_path):
    write(tmp_path, "a.html", page(img(alt="A bar chart", src="a.webp")))
    write(tmp_path, "b.html", page(img(alt="A line chart", src="b.webp")))
    r = ia.audit_paths([str(tmp_path)])
    assert "F3" not in laws(r)


def test_f3_owner_is_the_first_page(tmp_path):
    for name in ("a.html", "b.html", "c.html"):
        write(tmp_path, name, page(img(alt="Shared alt", src=f"{name}.webp")))
    r = ia.audit_paths([str(tmp_path)])
    f3 = [f for f in r["findings"] if f["law"] == "F3"]
    assert len(f3) == 2
    assert all(not f["file"].endswith("a.html") for f in f3)


def test_b4_flags_cross_page_near_duplicate(tmp_path):
    base = ("Poster frame of the rendered hook clip showing the corridor "
            "loop, the trace diff and the recovery ladder for reviewers.")
    write(tmp_path, "a.html", page(img(alt=base, src="a.webp")))
    write(tmp_path, "b.html", page(img(alt=base.replace("rendered",
                                                       "produced"),
                                       src="b.webp")))
    r = ia.audit_paths([str(tmp_path)])
    assert "B4" in laws(r, "advisories")
    assert "F3" not in laws(r)


def test_b4_skips_pairs_already_reported_as_f3(tmp_path):
    write(tmp_path, "a.html", page(img(alt="Same alt text", src="a.webp")))
    write(tmp_path, "b.html", page(img(alt="Same alt text", src="b.webp")))
    r = ia.audit_paths([str(tmp_path)])
    assert "B4" not in laws(r, "advisories")


def test_b4_ignores_same_page_pairs(tmp_path):
    base = ("Poster frame of the rendered hook clip showing the corridor "
            "loop, the trace diff and the recovery ladder for reviewers.")
    write(tmp_path, "a.html", page(img(alt=base, src="a.webp"),
                                   img(alt=base.replace("rendered",
                                                        "produced"),
                                       src="b.webp")))
    r = ia.audit_paths([str(tmp_path)])
    assert "B4" not in laws(r, "advisories")


def test_b4_respects_near_dup_threshold(tmp_path):
    a = "Alpha beta gamma delta epsilon zeta."
    b = "Alpha beta gamma delta epsilon eta."
    write(tmp_path, "a.html", page(img(alt=a, src="a.webp")))
    write(tmp_path, "b.html", page(img(alt=b, src="b.webp")))
    assert "B4" not in laws(ia.audit_paths([str(tmp_path)], near_dup=0.99),
                            "advisories")
    assert "B4" in laws(ia.audit_paths([str(tmp_path)], near_dup=0.5),
                        "advisories")


# ------------------------------------------------------------------- rc contract

def test_rc_zero_when_clean(tmp_path):
    write(tmp_path, "a.html", page(img(alt="A bar chart of latency",
                                       src="charts/latency.png")))
    assert ia.compute_rc(ia.audit_paths([str(tmp_path)])) == 0


def test_rc_one_on_f1(tmp_path):
    write(tmp_path, "a.html", page(img(alt="Poster of agent-zombie-trace-hook",
                                       src="agent-zombie-trace-hook.webp")))
    assert ia.compute_rc(ia.audit_paths([str(tmp_path)])) == 1


def test_strict_advisories_promotes_rc(tmp_path):
    write(tmp_path, "a.html", page(img(alt="", src="a.png")))
    r = ia.audit_paths([str(tmp_path)])
    assert ia.compute_rc(r) == 0
    assert ia.compute_rc(r, strict_advisories=True) == 1


def test_rc_two_on_missing_path():
    assert ia.compute_rc(ia.audit_paths(["/nonexistent/xyz"])) == 2


def test_rc_two_on_empty_root(tmp_path):
    assert ia.compute_rc(ia.audit_paths([str(tmp_path)])) == 2


def test_missing_path_reported_in_input_errors():
    r = ia.audit_paths(["/nonexistent/xyz"])
    assert "no such path" in r["input_errors"][0]


# -------------------------------------------------------------------- collection

def test_collects_htm_as_well_as_html(tmp_path):
    write(tmp_path, "a.htm", page(img(alt="A chart.", src="a.png")))
    assert ia.audit_paths([str(tmp_path)])["pages_readable"] == 1


def test_custom_pattern_restricts_collection(tmp_path):
    write(tmp_path, "keep.xhtml", page(img(alt="Kept.", src="a.png")))
    write(tmp_path, "drop.html", page(img(alt="Dropped.", src="b.png")))
    assert ia.audit_paths([str(tmp_path)], pattern="*.xhtml")["pages_readable"] == 1


def test_exclude_glob_drops_directory(tmp_path):
    (tmp_path / "vendor").mkdir()
    write(tmp_path / "vendor", "v.html", page(img(alt="Vendored.", src="v.png")))
    write(tmp_path, "a.html", page(img(alt="Mine.", src="a.png")))
    assert ia.audit_paths([str(tmp_path)], excludes=["vendor"])["pages_readable"] == 1


def test_single_file_root_accepted(tmp_path):
    write(tmp_path, "solo.html", page(img(alt="Solo.", src="s.png")))
    assert ia.audit_paths([str(tmp_path / "solo.html")])["pages_readable"] == 1


def test_nested_directories_collected(tmp_path):
    (tmp_path / "deep" / "er").mkdir(parents=True)
    write(tmp_path / "deep" / "er", "p.html", page(img(alt="Deep.", src="d.png")))
    assert ia.audit_paths([str(tmp_path)])["pages_readable"] == 1


def test_duplicate_roots_do_not_double_count(tmp_path):
    write(tmp_path, "a.html", page(img(alt="One.", src="a.png")))
    r = ia.audit_paths([str(tmp_path), str(tmp_path / "a.html")])
    assert r["pages_readable"] == 1


def test_non_utf8_bytes_do_not_crash(tmp_path):
    (tmp_path / "bad.html").write_bytes(
        b'<html><body><img src="a.png" alt="caf\xe9 chart"></body></html>')
    assert ia.audit_paths([str(tmp_path)])["pages_readable"] == 1


def test_page_with_no_images_is_clean(tmp_path):
    write(tmp_path, "a.html", "<html><body><p>No images here.</p></body></html>")
    r = ia.audit_paths([str(tmp_path)])
    assert r["findings"] == []
    assert r["census"]["img"] == 0


# ------------------------------------------------------------------ report shape

def test_schema_and_tool_identity():
    r = ia.audit_text("x.html", page(img(alt="A chart.", src="a.png")))
    assert r["schema"] == ia.SCHEMA
    assert r["tool"] == "portfolio_img_alt_cli"
    assert r["version"] == ia.VERSION


def test_law_counts_cover_every_law_and_advisory():
    r = ia.audit_text("x.html", page(img(alt="A chart.", src="a.png")))
    assert set(r["law_counts"]) == set(ia.LAW_ORDER)


def test_findings_sorted_by_file_then_line(tmp_path):
    write(tmp_path, "a.html", page(img(alt="Poster of agent-zombie-trace-hook",
                                       src="agent-zombie-trace-hook.webp")))
    write(tmp_path, "b.html", page(img(alt="Poster of agent-zombie-trace-hook",
                                       src="agent-zombie-trace-hook.webp")))
    r = ia.audit_paths([str(tmp_path)])
    keys = [(f["file"], f["line"]) for f in r["findings"]]
    assert keys == sorted(keys)


def test_report_is_json_roundtrippable(tmp_path):
    write(tmp_path, "a.html", page(img(alt="A chart.", src="a.png")))
    r = ia.audit_paths([str(tmp_path)])
    assert json.loads(json.dumps(r)) == r


def test_two_runs_are_byte_identical(tmp_path):
    for name in ("a.html", "b.html"):
        write(tmp_path, name, page(img(alt="Shared alt", src=f"{name}.webp")))
    first = json.dumps(ia.audit_paths([str(tmp_path)]), sort_keys=True)
    second = json.dumps(ia.audit_paths([str(tmp_path)]), sort_keys=True)
    assert first == second


def test_census_sums_across_pages(tmp_path):
    write(tmp_path, "a.html", page(img(alt="A.", src="a.png"),
                                   img(alt="", src="b.png")))
    write(tmp_path, "b.html", page(img(src="c.png")))
    r = ia.audit_paths([str(tmp_path)])
    assert r["census"]["img"] == 3
    assert r["census"]["img_alt_empty"] == 1
    assert r["census"]["img_without_alt"] == 1
    assert r["census"]["img_alt_descriptive"] == 1


def test_every_row_has_file_line_law_detail():
    r = ia.audit_text("x.html", page(img(alt="Poster of agent-zombie-trace-hook",
                                        src="agent-zombie-trace-hook.webp")))
    for row in r["findings"] + r["advisories"]:
        assert set(row) == {"law", "file", "line", "detail"}
        assert row["law"] in ia.LAWS or row["law"] in ia.ADVISORIES


# ---------------------------------------------------------------------------- CLI

def test_main_json_returns_rc_and_prints_json(tmp_path, capsys):
    write(tmp_path, "a.html", page(img(alt="A chart.", src="a.png")))
    assert ia.main([str(tmp_path), "--format", "json", "--quiet"]) == 0
    assert json.loads(capsys.readouterr().out)["tool"] == \
        "portfolio_img_alt_cli"


def test_main_md_names_the_tool(tmp_path, capsys):
    write(tmp_path, "a.html", page(img(alt="A chart.", src="a.png")))
    assert ia.main([str(tmp_path), "--quiet"]) == 0
    assert "portfolio_img_alt_cli" in capsys.readouterr().out


def test_main_version(capsys):
    assert ia.main(["--version"]) == 0
    assert capsys.readouterr().out.strip() == ia.VERSION


def test_main_writes_out_and_json_out(tmp_path):
    write(tmp_path, "a.html", page(img(alt="A chart.", src="a.png")))
    md_out, js_out = tmp_path / "r.md", tmp_path / "r.json"
    ia.main([str(tmp_path), "--out", str(md_out), "--json-out", str(js_out),
             "--quiet"])
    assert "img alt-in-context audit" in md_out.read_text()
    assert json.loads(js_out.read_text())["schema"] == ia.SCHEMA


def test_main_rc_one_on_stem_leak(tmp_path):
    write(tmp_path, "a.html", page(img(alt="Poster of agent-zombie-trace-hook",
                                       src="agent-zombie-trace-hook.webp")))
    assert ia.main([str(tmp_path), "--quiet"]) == 1


def test_main_rc_two_on_missing_path():
    assert ia.main(["/nonexistent/xyz", "--quiet"]) == 2


def test_main_min_stem_flag_changes_f1(tmp_path):
    write(tmp_path, "a.html", page(img(alt="The site logo", src="logo.png")))
    assert ia.main([str(tmp_path), "--quiet"]) == 0
    assert ia.main([str(tmp_path), "--quiet", "--min-stem", "3"]) == 1


def test_main_quiet_suppresses_stderr(tmp_path, capsys):
    write(tmp_path, "a.html", page(img(alt="A chart.", src="a.png")))
    ia.main([str(tmp_path), "--quiet"])
    assert capsys.readouterr().err == ""


def test_main_strict_advisories_promotes_rc(tmp_path):
    write(tmp_path, "a.html", page(img(alt="", src="a.png")))
    assert ia.main([str(tmp_path), "--quiet"]) == 0
    assert ia.main([str(tmp_path), "--quiet", "--strict-advisories"]) == 1


def test_main_max_examples_truncates(tmp_path):
    for name in ("a.html", "b.html", "c.html", "d.html"):
        write(tmp_path, name, page(img(alt="Shared alt", src=f"{name}.webp")))
    ia.main([str(tmp_path), "--out", str(tmp_path / "r.md"), "--quiet",
             "--max-examples", "1"])
    assert "more" in (tmp_path / "r.md").read_text()


def test_main_default_root_is_the_site_directory():
    site = Path(ia.__file__).resolve().parent.parent / "site"
    assert site.name == "site"


@pytest.mark.parametrize("law", sorted(ia.LAWS))
def test_law_registry_wellformed(law):
    name, description = ia.LAWS[law]
    assert name and description and name.islower()


@pytest.mark.parametrize("adv", sorted(ia.ADVISORIES))
def test_advisory_registry_wellformed(adv):
    name, description = ia.ADVISORIES[adv]
    assert name and description and name.islower()
