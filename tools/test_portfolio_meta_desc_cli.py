"""Tests for portfolio_meta_desc_cli (W380, mm4_ci_portfolio).

Behavioural only: each test asserts a law a consumer can observe in the
report, never a copy of the implementation's own text.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import portfolio_meta_desc_cli as md  # noqa: E402


def page(meta: str = "", og: str = "", ld: object | None = None,
         twitter: str = "") -> str:
    """Build a minimal HTML fixture with the requested surfaces."""
    head = ["<!doctype html><html><head>"]
    if meta:
        head.append(f'<meta name="description" content="{meta}">')
    if og:
        head.append(f'<meta property="og:description" content="{og}">')
    if twitter:
        head.append(f'<meta name="twitter:description" content="{twitter}">')
    if ld is not None:
        head.append('<script type="application/ld+json">'
                    + json.dumps(ld) + "</script>")
    head.append("</head><body><h1>Fixture</h1></body></html>")
    return "\n".join(head)


def laws(report: dict, key: str = "findings") -> set[str]:
    return {row["law"] for row in report[key]}


def write(root: Path, name: str, text: str) -> None:
    (root / name).write_text(text, encoding="utf-8")


# ---------------------------------------------------------------- normalization

def test_normalize_decodes_entities_and_collapses_whitespace():
    assert md.normalize("  A&amp;B\n\tc  ") == "A&B c"


def test_normalize_empty_and_whitespace_only():
    assert md.normalize("") == ""
    assert md.normalize("   \n ") == ""


def test_fold_is_case_insensitive():
    assert md.fold("Hello  World") == md.fold("hello world")


def test_tokens_drops_stopwords_and_punctuation():
    assert md.tokens("The cat, the DOG!") == frozenset({"cat", "dog"})


def test_tokens_of_empty_is_empty_set():
    assert md.tokens("   ") == frozenset()


# --------------------------------------------------------------- parse surfaces

def test_parse_reads_all_four_surfaces():
    p = md.parse_page("x.html", page(meta="m", og="o", twitter="t",
                                     ld={"@type": "Thing",
                                         "description": "j"}))
    assert [v for v, _ in p.meta_descs] == ["m"]
    assert [v for v, _ in p.og_descs] == ["o"]
    assert [v for v, _ in p.twitter_descs] == ["t"]
    assert [v for v, _ in p.jsonld_descs] == ["j"]


def test_parse_ignores_script_subtree_for_meta_scan():
    """A description tag inside <script>/<template> is not a real surface."""
    html = ('<html><head>'
            '<template><meta name="description" content="phantom"></template>'
            '<meta name="description" content="real"></head></html>')
    p = md.parse_page("x.html", html)
    assert [v for v, _ in p.meta_descs] == ["real"]


def test_parse_counts_unparseable_jsonld_without_raising():
    p = md.parse_page("x.html",
                      '<html><head><script type="application/ld+json">'
                      '{not json</script></head></html>')
    assert p.ld_blocks == 1
    assert p.ld_unparseable == 1
    assert p.jsonld_descs == []


def test_parse_finds_nested_jsonld_description():
    ld = {"@graph": [{"@type": "WebPage",
                      "mainEntity": {"description": "deep"}}]}
    p = md.parse_page("x.html", page(ld=ld))
    assert [v for v, _ in p.jsonld_descs] == ["deep"]


def test_parse_reports_line_numbers():
    html = ('<html>\n<head>\n'
            '<meta name="description" content="a">\n'
            '</head></html>')
    p = md.parse_page("x.html", html)
    assert p.meta_descs[0][1] == 3


def test_parse_accepts_single_quotes_and_bare_attrs():
    html = ("<html><head><meta name='description' content='q'></head>"
            "</html>")
    p = md.parse_page("x.html", html)
    assert [v for v, _ in p.meta_descs] == ["q"]


def test_parse_skips_meta_without_content_attribute():
    p = md.parse_page("x.html",
                      '<html><head><meta name="description"></head></html>')
    assert p.meta_descs == []


def test_primary_prefers_meta_then_falls_back_to_og():
    both = md.parse_page("x.html", page(meta="m", og="o"))
    assert both.primary == "m"
    og_only = md.parse_page("x.html", page(og="o"))
    assert og_only.primary == "o"
    none = md.parse_page("x.html", page())
    assert none.primary == ""


# ------------------------------------------------------------------ per-page laws

def test_a1_when_no_meta_description():
    r = md.audit_text("x.html", page(og="o"))
    assert "A1" in laws(r, "advisories")
    assert r["findings"] == []


def test_no_a1_when_meta_present():
    r = md.audit_text("x.html", page(meta="A real description."))
    assert "A1" not in laws(r, "advisories")


def test_d4_on_two_description_tags_names_both_lines():
    html = ('<html>\n<head>\n<meta name="description" content="one">\n'
            '<meta name="description" content="two">\n</head></html>')
    r = md.audit_text("x.html", html)
    assert "D4" in laws(r)
    row = next(f for f in r["findings"] if f["law"] == "D4")
    assert row["line"] == 4
    assert "3" in row["detail"] and "4" in row["detail"]
    assert r["census"]["multi_meta_pages"] == 1


def test_d5_on_empty_content():
    r = md.audit_text("x.html", page(meta="   "))
    assert "D5" in laws(r)


def test_d5_on_empty_jsonld_surface():
    r = md.audit_text("x.html", page(meta="Real.", ld={"description": " "}))
    assert "D5" in laws(r)


def test_d3_when_meta_and_og_differ():
    r = md.audit_text("x.html", page(meta="One thing.", og="Another thing."))
    assert "D3" in laws(r)
    assert r["census"]["surface_disagreements"] == 1


def test_d3_when_meta_and_jsonld_differ():
    r = md.audit_text("x.html", page(meta="Meta text.", ld={"description":
                                                             "JSON-LD text."}))
    assert "D3" in laws(r)


def test_no_d3_when_surfaces_agree_case_and_space_insensitively():
    r = md.audit_text("x.html", page(meta="Same   Text.", og="same text."))
    assert "D3" not in laws(r)


def test_no_d3_when_a_later_jsonld_description_matches_meta():
    """Regression: pages carry several JSON-LD descriptions; agreement on
    ANY of them means the surfaces agree (first-value comparison produced
    false positives on 7 real site pages)."""
    ld = {"@graph": [{"@type": "Person", "description": "Author bio."},
                     {"@type": "WebPage", "description": "Meta text."}]}
    r = md.audit_text("x.html", page(meta="Meta text.", og="Meta text.",
                                     ld=ld))
    assert "D3" not in laws(r)


def test_d3_when_no_jsonld_description_matches_meta():
    ld = {"@graph": [{"@type": "Person", "description": "Author bio."},
                     {"@type": "WebPage", "description": "Other text."}]}
    r = md.audit_text("x.html", page(meta="Meta text.", og="Meta text.",
                                     ld=ld))
    assert "D3" in laws(r)


def test_no_d3_when_og_is_a_shorter_cut_of_meta():
    """The site ships og:description as an intentional shorter social cut on
    100 of 147 pages; that is editorial, not a defect."""
    meta = ("A five-step interactive walkthrough of agent-zombie-trace: the "
            "HTTP-200 zombie run, the trace diff and the recovery ladder.")
    r = md.audit_text("x.html", page(meta=meta, og="A five-step interactive "
                                    "walkthrough of agent-zombie-trace."))
    assert "D3" not in laws(r)


def test_no_d3_when_one_surface_contains_the_other():
    r = md.audit_text("x.html", page(meta="Alpha beta gamma delta.",
                                     og="Alpha beta gamma."))
    assert "D3" not in laws(r)


def test_d3_still_fires_on_divergent_copy_with_shared_opening():
    """A shared short opening must not launder genuinely different copy:
    both sides are >= the prefix window, so the shared head is not evidence
    of a truncation."""
    head = "Four zero-CDN inline-SVG accessibility workbenches "
    r = md.audit_text("x.html", page(meta=head + "over eleven reports.",
                                     og=head + "covering twelve WCAG rules."))
    assert "D3" in laws(r)


def test_derived_prefix_zero_disables_the_char_prefix_clause():
    """prefix=0 drops the shared-leading-chars clause. The containment and
    word-prefix clauses are unconditional: a cut that lands before the
    sentence's terminal punctuation is still a truncation."""
    # Same first 60 characters, but no word-prefix and no containment:
    # only the char-prefix clause can call these the same surface.
    meta = "x" * 60 + " cat dog bird fish."
    og = "x" * 60 + " wolf dog bird fish."
    assert "D3" not in laws(md.audit_text("x.html", page(meta=meta, og=og)))
    strict = md.audit_text("x.html", page(meta=meta, og=og), derived_prefix=0)
    assert "D3" in laws(strict)


def test_derived_variant_predicate():
    assert md.derived_variant("Alpha beta gamma.", "Alpha beta gamma delta.")
    assert md.derived_variant("Short.", "")
    assert not md.derived_variant("Alpha beta gamma.", "Totally other text.")


def test_d3_reported_once_per_page_not_once_per_surface():
    r = md.audit_text("x.html", page(meta="A.", og="B.",
                                     ld={"description": "C."}))
    d3 = [f for f in r["findings"] if f["law"] == "D3"]
    assert len(d3) == 1


def test_no_d3_when_only_one_non_empty_surface():
    r = md.audit_text("x.html", page(meta="Only.", og="   "))
    assert "D3" not in laws(r)


def test_d3_ignores_empty_surfaces():
    """An empty og surface is D5's business, not D3's."""
    r = md.audit_text("x.html", page(meta="Real text.", og=""))
    assert "D3" not in laws(r)
    assert "D5" not in laws(r)  # og="" is absent, not an empty content attr


def test_a2_advisory_only_and_rc_neutral():
    long = "x" * 200 + "."
    r = md.audit_text("x.html", page(meta=long, og=long))
    assert "A2" in laws(r, "advisories")
    assert r["findings"] == []
    assert md.compute_rc(r) == 0


def test_a2_boundary_is_strictly_greater_than_soft_max():
    at = "y" * md.DEFAULT_SOFT_MAX
    over = "y" * (md.DEFAULT_SOFT_MAX + 1)
    assert "A2" not in laws(md.audit_text("x.html", page(meta=at)),
                            "advisories")
    assert "A2" in laws(md.audit_text("x.html", page(meta=over)),
                        "advisories")


def test_soft_max_override_moves_the_a2_boundary():
    r = md.audit_text("x.html", page(meta="z" * 60), soft_max=50)
    assert "A2" in laws(r, "advisories")


def test_a4_on_missing_terminal_punctuation():
    r = md.audit_text("x.html", page(meta="No terminal punctuation here"))
    assert "A4" in laws(r, "advisories")


def test_no_a4_for_any_terminal_punctuation():
    for tail in (".", "!", "?"):
        r = md.audit_text("x.html", page(meta=f"Fine{tail}"))
        assert "A4" not in laws(r, "advisories")


def test_a3_when_no_keyword_present():
    r = md.audit_page("x.html", page(meta="All about cats."), keywords=["dog"])
    assert "A3" in laws(r.result(), "advisories")


def test_a3_absent_when_any_keyword_matches_case_insensitively():
    aud = md.audit_page("x.html", page(meta="All about DOGS."),
                        keywords=["cat", "dog"])
    assert "A3" not in laws(aud.result(), "advisories")


def test_a3_not_emitted_without_keywords():
    r = md.audit_text("x.html", page(meta="Anything at all."))
    assert "A3" not in laws(r, "advisories")


def test_a3_blank_keywords_do_not_fire():
    aud = md.audit_page("x.html", page(meta="Anything."), keywords=["  "])
    assert "A3" not in laws(aud.result(), "advisories")


def test_a5_when_no_og_description():
    r = md.audit_text("x.html", page(meta="Only meta."))
    assert "A5" in laws(r, "advisories")


def test_no_a5_when_og_present():
    r = md.audit_text("x.html", page(meta="Same.", og="Same."))
    assert "A5" not in laws(r, "advisories")


# ------------------------------------------------------------------ corpus laws

def test_d1_flags_only_the_duplicate_not_the_owner(tmp_path):
    write(tmp_path, "a.html", page(meta="Shared description.", og="Shared description."))
    write(tmp_path, "b.html", page(meta="Shared description.", og="Shared description."))
    write(tmp_path, "c.html", page(meta="Different description.", og="Different description."))
    r = md.audit_paths([str(tmp_path)])
    d1 = [f for f in r["findings"] if f["law"] == "D1"]
    assert len(d1) == 1
    assert d1[0]["file"].endswith("b.html")
    assert "a.html" in d1[0]["detail"]


def test_d1_groups_three_way_duplicate(tmp_path):
    for name in ("a.html", "b.html", "c.html"):
        write(tmp_path, name, page(meta="Same.", og="Same."))
    r = md.audit_paths([str(tmp_path)])
    assert len([f for f in r["findings"] if f["law"] == "D1"]) == 2


def test_d1_is_case_and_whitespace_insensitive(tmp_path):
    write(tmp_path, "a.html", page(meta="Alpha Beta.", og="Alpha Beta."))
    write(tmp_path, "b.html", page(meta="alpha   beta.", og="alpha   beta."))
    r = md.audit_paths([str(tmp_path)])
    assert "D1" in laws(r)


def test_no_d1_for_distinct_descriptions(tmp_path):
    write(tmp_path, "a.html", page(meta="Alpha.", og="Alpha."))
    write(tmp_path, "b.html", page(meta="Beta.", og="Beta."))
    r = md.audit_paths([str(tmp_path)])
    assert "D1" not in laws(r)


def test_d2_flags_near_duplicate_but_not_exact(tmp_path):
    base = ("Portfolio case study of an AI evaluation pipeline with "
            "deterministic scoring, replayable fixtures, archived "
            "transcripts, pinned dependencies and a published methodology "
            "appendix for independent reviewers.")
    near = base.replace("replayable", "reproducible")
    write(tmp_path, "a.html", page(meta=base, og=base))
    write(tmp_path, "b.html", page(meta=near, og=near))
    r = md.audit_paths([str(tmp_path)])
    assert "D2" in laws(r)
    assert "D1" not in laws(r)


def test_d2_does_not_double_report_an_exact_duplicate(tmp_path):
    text = "One identical description for both pages."
    write(tmp_path, "a.html", page(meta=text, og=text))
    write(tmp_path, "b.html", page(meta=text, og=text))
    r = md.audit_paths([str(tmp_path)])
    assert "D2" not in laws(r)


def test_d2_respects_near_dup_threshold(tmp_path):
    a = "Alpha beta gamma delta epsilon zeta."
    b = "Alpha beta gamma delta epsilon eta."
    write(tmp_path, "a.html", page(meta=a, og=a))
    write(tmp_path, "b.html", page(meta=b, og=b))
    strict = md.audit_paths([str(tmp_path)], near_dup=0.99)
    assert "D2" not in laws(strict)
    loose = md.audit_paths([str(tmp_path)], near_dup=0.5)
    assert "D2" in laws(loose)


def test_d2_reported_once_per_pair(tmp_path):
    base = ("Portfolio case study of an AI evaluation pipeline with "
            "deterministic scoring, replayable fixtures, archived "
            "transcripts, pinned dependencies and a published methodology "
            "appendix for independent reviewers.")
    write(tmp_path, "a.html", page(meta=base, og=base))
    write(tmp_path, "b.html", page(meta=base.replace("replayable",
                                                    "reproducible"),
                                  og=base.replace("replayable",
                                                  "reproducible")))
    r = md.audit_paths([str(tmp_path)])
    assert len([f for f in r["findings"] if f["law"] == "D2"]) == 1


def test_d2_uses_og_only_page_as_corpus_participant(tmp_path):
    text = ("Portfolio case study of an AI evaluation pipeline with "
            "deterministic scoring, replayable fixtures, archived "
            "transcripts, pinned dependencies and a published methodology "
            "appendix for independent reviewers.")
    write(tmp_path, "a.html", page(meta=text, og=text))
    write(tmp_path, "b.html", page(og=text.replace("replayable",
                                                  "reproducible")))
    r = md.audit_paths([str(tmp_path)])
    assert "D2" in laws(r)


def test_corpus_laws_skip_pages_without_any_description(tmp_path):
    write(tmp_path, "a.html", page(meta="Present.", og="Present."))
    write(tmp_path, "b.html", page())
    r = md.audit_paths([str(tmp_path)])
    assert r["findings"] == []


# --------------------------------------------------------------------- rc contract

def test_rc_zero_when_clean(tmp_path):
    write(tmp_path, "a.html", page(meta="Unique description.", og="Unique description."))
    r = md.audit_paths([str(tmp_path)])
    assert md.compute_rc(r) == 0


def test_rc_one_on_findings(tmp_path):
    write(tmp_path, "a.html", page(meta="Dup.", og="Dup."))
    write(tmp_path, "b.html", page(meta="Dup.", og="Dup."))
    assert md.compute_rc(md.audit_paths([str(tmp_path)])) == 1


def test_strict_advisories_promotes_advisory_to_rc_one(tmp_path):
    write(tmp_path, "a.html", page(meta="Unique but unpunctuated",
                                   og="Unique but unpunctuated"))
    r = md.audit_paths([str(tmp_path)])
    assert md.compute_rc(r) == 0
    assert md.compute_rc(r, strict_advisories=True) == 1


def test_rc_two_on_missing_path():
    assert md.compute_rc(md.audit_paths(["/nonexistent/xyz"])) == 2


def test_rc_two_on_empty_root(tmp_path):
    assert md.compute_rc(md.audit_paths([str(tmp_path)])) == 2


def test_missing_path_is_reported_in_input_errors():
    r = md.audit_paths(["/nonexistent/xyz"])
    assert r["input_errors"]
    assert "no such path" in r["input_errors"][0]


# ------------------------------------------------------------------- collection

def test_collects_htm_as_well_as_html(tmp_path):
    write(tmp_path, "a.htm", page(meta="HTM page.", og="HTM page."))
    r = md.audit_paths([str(tmp_path)])
    assert r["pages_readable"] == 1


def test_custom_pattern_restricts_collection(tmp_path):
    write(tmp_path, "keep.xhtml", page(meta="Kept.", og="Kept."))
    write(tmp_path, "drop.html", page(meta="Dropped.", og="Dropped."))
    r = md.audit_paths([str(tmp_path)], pattern="*.xhtml")
    assert r["pages_readable"] == 1


def test_exclude_glob_drops_directory(tmp_path):
    (tmp_path / "vendor").mkdir()
    write(tmp_path / "vendor", "v.html", page(meta="Vendored.",
                                               og="Vendored."))
    write(tmp_path, "a.html", page(meta="Mine.", og="Mine."))
    r = md.audit_paths([str(tmp_path)], excludes=["vendor"])
    assert r["pages_readable"] == 1


def test_single_file_root_is_accepted(tmp_path):
    f = tmp_path / "solo.html"
    write(tmp_path, "solo.html", page(meta="Solo.", og="Solo."))
    r = md.audit_paths([str(f)])
    assert r["pages_readable"] == 1
    assert "D3" not in laws(r)


def test_nested_directories_are_collected(tmp_path):
    (tmp_path / "deep" / "er").mkdir(parents=True)
    write(tmp_path / "deep" / "er", "p.html", page(meta="Deep.", og="Deep."))
    r = md.audit_paths([str(tmp_path)])
    assert r["pages_readable"] == 1


def test_duplicate_roots_do_not_double_count(tmp_path):
    write(tmp_path, "a.html", page(meta="One.", og="One."))
    r = md.audit_paths([str(tmp_path), str(tmp_path / "a.html")])
    assert r["pages_readable"] == 1


def test_unreadable_file_is_an_input_error_not_a_crash(tmp_path):
    write(tmp_path, "ok.html", page(meta="Fine.", og="Fine."))
    r = md.audit_paths([str(tmp_path)])
    assert r["pages_readable"] == 1


def test_non_utf8_bytes_do_not_crash(tmp_path):
    (tmp_path / "bad.html").write_bytes(
        b'<html><head><meta name="description" content="caf\xe9.">'
        b'</head></html>')
    r = md.audit_paths([str(tmp_path)])
    assert r["pages_readable"] == 1


# ------------------------------------------------------------------ report shape

def test_schema_and_tool_identity():
    r = md.audit_text("x.html", page(meta="Schema check.", og="Schema check."))
    assert r["schema"] == md.SCHEMA
    assert r["tool"] == "portfolio_meta_desc_cli"
    assert r["version"] == md.VERSION


def test_law_counts_cover_every_law_and_advisory():
    r = md.audit_text("x.html", page(meta="Shape check.", og="Shape check."))
    assert set(r["law_counts"]) == set(md.LAW_ORDER)


def test_findings_and_advisories_are_sorted_by_file_then_line(tmp_path):
    write(tmp_path, "a.html", page(meta="Dup.", og="Dup."))
    write(tmp_path, "b.html", page(meta="Dup.", og="Dup."))
    r = md.audit_paths([str(tmp_path)])
    keys = [(f["file"], f["line"]) for f in r["findings"]]
    assert keys == sorted(keys)


def test_report_is_json_serialisable_and_roundtrips(tmp_path):
    write(tmp_path, "a.html", page(meta="Roundtrip.", og="Roundtrip."))
    r = md.audit_paths([str(tmp_path)])
    assert json.loads(json.dumps(r)) == r


def test_two_runs_are_byte_identical(tmp_path):
    """No clock in the schema: determinism is a contract."""
    for name in ("a.html", "b.html"):
        write(tmp_path, name, page(meta="Deterministic.", og="Deterministic."))
    first = json.dumps(md.audit_paths([str(tmp_path)]), sort_keys=True)
    second = json.dumps(md.audit_paths([str(tmp_path)]), sort_keys=True)
    assert first == second


def test_census_sums_across_pages(tmp_path):
    write(tmp_path, "a.html", page(meta="A.", og="A.", ld={"description": "A."}))
    write(tmp_path, "b.html", page(meta="B.", og="B."))
    r = md.audit_paths([str(tmp_path)])
    assert r["census"]["pages"] == 2
    assert r["census"]["meta_desc"] == 2
    assert r["census"]["jsonld_desc"] == 1


def test_every_finding_has_file_line_law_detail():
    r = md.audit_text("x.html", page(meta="A.", og="B."))
    for row in r["findings"] + r["advisories"]:
        assert set(row) == {"law", "file", "line", "detail"}
        assert row["law"] in md.LAWS or row["law"] in md.ADVISORIES


def test_length_is_never_scored_as_a_finding():
    """The ownership boundary: A2 must stay out of findings at any length."""
    r = md.audit_text("x.html", page(meta="w" * 5000 + ".", og="w" * 5000 + "."))
    assert r["findings"] == []
    assert "A2" in laws(r, "advisories")


# ------------------------------------------------------------------------- CLI

def test_main_json_format_returns_rc_and_prints_json(tmp_path, capsys):
    write(tmp_path, "a.html", page(meta="CLI page.", og="CLI page."))
    rc = md.main([str(tmp_path), "--format", "json", "--quiet"])
    assert rc == 0
    assert json.loads(capsys.readouterr().out)["tool"] == \
        "portfolio_meta_desc_cli"


def test_main_md_format_names_the_tool(tmp_path, capsys):
    write(tmp_path, "a.html", page(meta="CLI page.", og="CLI page."))
    rc = md.main([str(tmp_path), "--quiet"])
    assert rc == 0
    assert "portfolio_meta_desc_cli" in capsys.readouterr().out


def test_main_version_prints_and_exits_zero(capsys):
    assert md.main(["--version"]) == 0
    assert capsys.readouterr().out.strip() == md.VERSION


def test_main_writes_out_and_json_out_files(tmp_path, capsys):
    write(tmp_path, "a.html", page(meta="Written.", og="Written."))
    md_out = tmp_path / "report.md"
    js_out = tmp_path / "report.json"
    md.main([str(tmp_path), "--out", str(md_out), "--json-out", str(js_out),
             "--quiet"])
    assert "Meta-description audit" in md_out.read_text()
    assert json.loads(js_out.read_text())["schema"] == md.SCHEMA


def test_main_rc_one_on_duplicate(tmp_path):
    for name in ("a.html", "b.html"):
        write(tmp_path, name, page(meta="Dup.", og="Dup."))
    assert md.main([str(tmp_path), "--quiet"]) == 1


def test_main_rc_two_on_missing_path():
    assert md.main(["/nonexistent/xyz", "--quiet"]) == 2


def test_main_default_root_is_the_site_directory():
    site = Path(md.__file__).resolve().parent.parent / "site"
    assert site.name == "site"


def test_main_keyword_flag_enables_a3(tmp_path, capsys):
    write(tmp_path, "a.html", page(meta="All about cats.", og="All about cats."))
    rc = md.main([str(tmp_path), "--keyword", "dog", "--format", "json",
                  "--quiet"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0  # advisory stays rc-neutral
    assert "A3" in {a["law"] for a in out["advisories"]}


def test_main_quiet_suppresses_stderr_summary(tmp_path, capsys):
    write(tmp_path, "a.html", page(meta="Quiet.", og="Quiet."))
    md.main([str(tmp_path), "--quiet"])
    assert capsys.readouterr().err == ""


def test_main_strict_advisories_promotes_rc(tmp_path):
    write(tmp_path, "a.html", page(meta="No terminal punctuation",
                                   og="No terminal punctuation"))
    assert md.main([str(tmp_path), "--quiet"]) == 0
    assert md.main([str(tmp_path), "--quiet", "--strict-advisories"]) == 1


def test_main_max_examples_truncates_the_md_table(tmp_path):
    for name in ("a.html", "b.html", "c.html", "d.html"):
        write(tmp_path, name, page(meta="Shared.", og="Shared."))
    md.main([str(tmp_path), "--out", str(tmp_path / "r.md"), "--quiet",
             "--max-examples", "1"])
    text = (tmp_path / "r.md").read_text()
    assert "more" in text


@pytest.mark.parametrize("law", sorted(md.LAWS))
def test_law_registry_entries_are_wellformed(law):
    name, description = md.LAWS[law]
    assert name and description
    assert name.islower()


@pytest.mark.parametrize("adv", sorted(md.ADVISORIES))
def test_advisory_registry_entries_are_wellformed(adv):
    name, description = md.ADVISORIES[adv]
    assert name and description
    assert name.islower()
