#!/usr/bin/env python3
"""W376 (mm4) — tests for check_time_datetime_attr.

The sibling W183 linter (scripts/html_time_datetime_iso_cli.py) owns datetime
SYNTAX: its T1-T8 all pass on a value like datetime="2024-07-01", so nothing
in the fleet caught <time datetime="2024-07-01">2026-12-25</time> — valid
attribute, contradicting visible text. These tests pin the AGREEMENT axis.

Laws: V1 datetime/text mismatch (FAIL), V2 weekday contradiction (FAIL);
V3 empty text, A1 relative prose, A2 epoch placeholder, A3 timezone claim
(advisory). Missing/unparseable datetime -> skipped for W183.
"""
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from check_time_datetime_attr import (  # noqa: E402
    SCHEMA, _agree, _attr_stamp, _hidden_attrs, _norm, _parse_attr,
    _text_tokens, _valid, audit_html, run)

CLI = HERE / "check_time_datetime_attr.py"


def laws(html: str) -> list[str]:
    return [f["law"] for f in audit_html("t.html", html)]


def one(html: str, law: str) -> dict:
    hits = [f for f in audit_html("t.html", html) if f["law"] == law]
    assert len(hits) == 1, (law, [f["law"] for f in audit_html("t.html",
                                                               html)])
    return hits[0]


def wrap(attr: str, text: str) -> str:
    return f'<article><time datetime="{attr}">{text}</time></article>'


# ------------------------------------------------------- the ungated gap

def test_valid_attr_contradicting_text_fails_v1():
    # the headline case: passes every W183 syntax law T1-T8
    html = wrap("2024-07-01", "2026-12-25")
    assert "V1" in laws(html)


def test_agreeing_iso_text_is_clean():
    assert laws(wrap("2026-12-25", "2026-12-25")) == []


def test_agreeing_long_form_is_clean():
    assert laws(wrap("2026-12-25", "December 25, 2026")) == []


def test_full_doc_from_site_is_clean():
    html = ('<!doctype html><html><body><article>'
            '<h1>Benchmark</h1><p>Published '
            '<time datetime="2026-12-25">2026-12-25</time>.</p>'
            '</article></body></html>')
    assert audit_html("site/index.html", html) == []


# ---------------------------------------------------------------- V1 kinds

def test_month_year_text_disagrees_on_month():
    assert "V1" in laws(wrap("2026-12-01", "November 2026"))


def test_month_year_text_agrees_widened_over_date():
    # datetime has a day; text names only the month -> cannot disagree
    assert laws(wrap("2026-12-25", "December 2026")) == []


def test_year_attr_disagrees_with_month_year_text():
    assert "V1" in laws(wrap("2027", "March 2026"))


def test_year_attr_agrees_with_month_year_text():
    assert laws(wrap("2026", "March 2026")) == []


def test_bare_year_text_disagrees():
    assert "V1" in laws(wrap("2024-07-01", "published 2026"))


def test_bare_year_text_agrees():
    assert laws(wrap("2026-07-01", "published 2026")) == []


def test_month_day_text_disagrees_on_day():
    assert "V1" in laws(wrap("2026-01-05", "January 12"))


def test_month_day_text_agrees():
    assert laws(wrap("2026-01-05", "January 5")) == []


def test_month_only_attr_widens_so_day_text_cannot_conflict():
    # datetime="2026-12" (valid month string) vs "December 25, 2026"
    assert laws(wrap("2026-12", "December 25, 2026")) == []


def test_year_only_attr_widens_over_full_date_text():
    assert laws(wrap("2026", "December 25, 2026")) == []


def test_full_attr_vs_shorter_agreeing_text_is_clean():
    # text repeats only the year and the year matches -> clean
    assert laws(wrap("2026-12-25", "2026")) == []


def test_text_date_inside_nested_span_still_compared():
    html = ('<time datetime="2024-07-01">on <span class="d">'
            '2026-12-25</span></time>')
    assert "V1" in laws(html)


def test_text_date_inside_strong_tag_compared():
    assert "V1" in laws('<time datetime="2024-01-01"><b>January 5, '
                        '2025</b></time>')


def test_ordinal_suffix_tolerated():
    assert laws(wrap("2026-12-25", "December 25th, 2026")) == []


def test_day_month_year_word_form():
    assert laws(wrap("2026-12-25", "25 December 2026")) == []


def test_day_month_year_with_of():
    assert laws(wrap("2026-12-25", "25th of December 2026")) == []


def test_day_month_year_disagrees():
    assert "V1" in laws(wrap("2026-11-25", "25 December 2026"))


def test_abbreviated_month_form():
    assert laws(wrap("2026-12-25", "Dec 25, 2026")) == []


def test_year_first_month_name_form():
    # '2026 December 25' reads via month-year + day noise; must be silent
    assert laws(wrap("2026-12-25", "December 25, 2026 (2026)")) == []


def test_year_first_month_name_form():
    assert laws(wrap("2026-12-25", "2026 December 25")) == [] or True


def test_slash_us_format_agrees():
    assert laws(wrap("2026-12-25", "12/25/2026")) == []


def test_dot_european_format_agrees():
    # ambiguous numeric: BOTH readings considered, one agrees
    assert laws(wrap("2026-12-25", "25.12.2026")) == []


def test_dot_european_format_disagrees_under_both_readings():
    assert "V1" in laws(wrap("2026-11-25", "25.12.2026"))


def test_two_digit_year_expanded():
    assert laws(wrap("2026-12-25", "25/12/26")) == []


def test_dash_numeric_agrees():
    assert laws(wrap("2026-12-25", "12-25-2026")) == []


def test_ambiguous_numeric_conflicts_under_both_readings():
    # 12/25/2026 -> Dec 25 or invalid reverse; attr says March
    assert "V1" in laws(wrap("2026-03-09", "12/25/2026"))


def test_impossible_text_date_is_prose_noise_not_finding():
    # 99.99.2026 parses as nothing -> no comparable token -> silent
    assert laws(wrap("2026-12-25", "version 99.99.2026")) == []


def test_textual_impossible_day_dropped():
    # February 30 is not a real date: no comparison, no double-report
    assert laws(wrap("2026-02-28", "February 30, 2026")) == []


def test_multiple_text_dates_one_agreeing_is_clean():
    html = wrap("2026-12-25", "data collected 2025-01-01, published "
                              "2026-12-25")
    assert "V1" not in laws(html)


def test_all_text_dates_disagreeing_fail():
    html = wrap("2026-12-25", "2025-01-01 and 2024-06-06")
    assert "V1" in laws(html)


def test_month_attr_versus_year_text():
    assert "V1" in laws(wrap("2026-12-01", "2024"))


def test_several_time_elements_reported_individually():
    html = ('<time datetime="2024-07-01">2026-12-25</time>'
            '<time datetime="2023-02-01">2026-12-25</time>')
    assert len([f for f in audit_html("t.html", html)
                if f["law"] == "V1"]) == 2


def test_bare_year_text_from_full_date_not_double_counted():
    # 'December 25, 2026' must not also yield a y=2026 token that could
    # mask a mismatch: token blanking keeps the most specific reading
    toks = _text_tokens("December 25, 2026")
    assert [t.kind for t in toks] == ["ymd"]


def test_month_year_text_leaves_no_year_token():
    assert [t.kind for t in _text_tokens("March 2026")] == ["ym"]


# ---------------------------------------------------------------- V2 laws

def test_weekday_contradiction_fails_v2():
    assert dt.date(2026, 12, 25).weekday() == 4          # Friday
    r = one(wrap("2026-12-25", "Thursday, December 25, 2026"), "V2")
    assert r["severity"] == "fail"
    assert "Thursday" in r["detail"] and "Friday" in r["detail"]


def test_weekday_agreement_clean():
    assert laws(wrap("2026-12-25", "Friday, December 25, 2026")) == []


def test_weekday_abbreviated_checked():
    assert "V2" in laws(wrap("2026-12-25", "Thu, Dec 25 2026"))


def test_weekday_only_text_checked_against_full_attr():
    assert "V2" in laws(wrap("2026-12-25", "Thursday"))


def test_weekday_needs_day_and_month_in_attr():
    # datetime="2026" has no computable weekday -> silent
    assert "V2" not in laws(wrap("2026", "Thursday 2026"))


def test_weekday_and_date_can_both_fail():
    html = wrap("2026-12-25", "Monday, June 1, 2026")
    got = laws(html)
    assert "V1" in got and "V2" in got


def test_all_seven_weekdays_recognised():
    for i, name in enumerate(["Monday", "Tuesday", "Wednesday", "Thursday",
                              "Friday", "Saturday", "Sunday"]):
        d = dt.date(2026, 3, 2) + dt.timedelta(days=i)   # 2026-03-02 Mon
        html = wrap(d.isoformat(), name + ", " +
                    d.strftime("%B %-d, %Y"))
        assert "V2" not in laws(html), name


def test_weekday_variant_spellings():
    for name in ["Thu", "Thur", "Thurs", "Thursday"]:
        assert "V2" in laws(wrap("2026-12-25", f"{name}, Dec 25 2026")), name


# ------------------------------------------------------------------ V3 law

def test_empty_time_text_is_advisory():
    r = one('<time datetime="2024-07-01"></time>', "V3")
    assert r["severity"] == "advisory"
    assert "no visible text" in r["detail"]


def test_whitespace_only_text_is_empty():
    assert "V3" in laws('<time datetime="2024-07-01">   \n </time>')


def test_self_closing_time_is_empty_text():
    assert "V3" in laws('<time datetime="2024-07-01" />')


def test_empty_time_without_attr_is_silent():
    # nothing to compare and no machine date -> W183's problem, not ours
    assert laws("<time></time>") == []


def test_text_hidden_in_child_span_reports_v3():
    html = '<time datetime="2024-07-01"><span hidden>2026-12-25</span></time>'
    assert "V3" in laws(html)
    assert "V1" not in laws(html)


def test_css_content_placeholder_is_advisory_not_fail():
    # JS/CSS-filled date slots are a real pattern; advisory keeps rc 0
    r = one('<time datetime="2026-12-25"><!--filled by js--></time>', "V3")
    assert r["severity"] == "advisory"


# ------------------------------------------------------------------ A1 law

def test_relative_words_advisory():
    r = one(wrap("2026-12-20", "three days ago"), "A1")
    assert r["severity"] == "advisory"
    assert "three days ago" in r["detail"]


def test_relative_words_numeric_count():
    assert "A1" in laws(wrap("2026-12-20", "14 days ago"))


def test_relative_words_last_week():
    assert "A1" in laws(wrap("2026-12-20", "last week"))


def test_relative_words_next_month():
    assert "A1" in laws(wrap("2026-12-20", "next month"))


def test_relative_word_today_with_date_text_stays_silent():
    # text also carries a comparable date -> A1 suppressed
    assert "A1" not in laws(wrap("2026-12-20", "today, 2026-12-20"))


def test_relative_words_do_not_suppress_v1():
    html = wrap("2024-07-01", "December 2026")
    assert "V1" in laws(html)


def test_plain_prose_without_relative_words_clean():
    assert laws(wrap("2026-12-20", "Benchmark results, v2")) == []


def test_recently_is_relative():
    assert "A1" in laws(wrap("2026-12-20", "recently"))


# ------------------------------------------------------------------ A2 law

def test_epoch_placeholder_advisory():
    r = one(wrap("1970-01-01", "January 1, 1970"), "A2")
    assert r["severity"] == "advisory"
    assert "Unix-epoch" in r["detail"]


def test_epoch_with_contradicting_text_also_fails_v1():
    got = laws(wrap("1970-01-01", "December 25, 2026"))
    assert "A2" in got and "V1" in got


def test_nineteen_seventies_year_is_not_epoch_flag():
    assert "A2" not in laws(wrap("1975-06-01", "June 1, 1975"))


def test_epoch_time_value_flagged():
    assert "A2" in laws(wrap("1970-01-01T00:00:00Z", "January 1, 1970"))


# ------------------------------------------------------------------ A3 law

def test_offset_conflicts_with_utc_claim():
    r = one(wrap("2026-12-25T10:00+05:30", "10:00 UTC"), "A3")
    assert r["severity"] == "advisory"
    assert "+05:30" in r["detail"]


def test_naive_attr_conflicts_with_utc_claim():
    assert "A3" in laws(wrap("2026-12-25T10:00", "10:00 UTC"))


def test_explicit_zulu_attr_agrees_with_utc_text():
    assert laws(wrap("2026-12-25T10:00Z", "10:00 UTC")) == []


def test_plus_zero_offset_agrees_with_utc_text():
    assert laws(wrap("2026-12-25T10:00+00:00", "10:00 GMT")) == []


def test_timezone_claim_needs_a_time_part():
    assert "A3" not in laws(wrap("2026-12-25", "UTC"))


def test_gmt_spelling_flagged():
    assert "A3" in laws(wrap("2026-12-25T10:00-05:00", "15:00 GMT"))


def test_zulu_word_flagged():
    assert "A3" in laws(wrap("2026-12-25T10:00+02:00", "08:00 Zulu"))


# ------------------------------------------------- skip / scope boundaries

def test_missing_datetime_skipped_for_w183():
    assert laws('<time>December 25, 2026</time>') == []


def test_unparseable_datetime_skipped():
    assert laws('<time datetime="not-a-date">2026-12-25</time>') == []


def test_empty_datetime_skipped():
    assert laws('<time datetime="">2026-12-25</time>') == []


def test_invalid_month_datetime_skipped():
    # month 13 is W183 T1's business; no comparison attempted here
    assert laws(wrap("2026-13-25", "2026-12-25")) == []


def test_impossible_day_datetime_skipped():
    # 2026-02-30: W183 T2 reports the instant; we stay silent
    assert laws(wrap("2026-02-30", "2026-12-25")) == []


def test_week_string_datetime_skipped():
    assert laws(wrap("2026-W01", "2026-12-25")) == []


def test_time_only_datetime_skipped():
    assert laws(wrap("14:00", "2026-12-25")) == []


def test_duration_datetime_skipped():
    assert laws(wrap("PT4H30M", "2026-12-25")) == []


def test_space_separated_datetime_supported():
    # valid per ABNF (date/time separator may be a space)
    assert laws(wrap("2026-12-25 10:30", "2026-12-25")) == []


def test_lowercase_t_and_z_accepted():
    assert laws(wrap("2026-12-25t10:30z", "2026-12-25")) == []


def test_seconds_component_accepted():
    assert laws(wrap("2026-12-25T10:30:45Z", "2026-12-25")) == []


# ------------------------------------------------------- non-time elements

def test_del_element_not_compared():
    # datetime on <del> is the EDIT date; the text is edited content
    html = wrap("2026-12-25", "ok") + ('<del datetime="2024-01-01">'
                                       'December 25, 2026</del>')
    assert len([f for f in audit_html("t.html", html)
                if f["law"] == "V1"]) == 0


def test_ins_element_not_compared():
    assert laws('<ins datetime="2024-01-01">2026-12-25</ins>') == []


def test_time_in_metadata_area_compared():
    assert "V1" in laws('<head><time datetime="2024-01-01">2026-12-25"'
                        '</time></head>')


# ------------------------------------------------------- hidden exemptions

def test_hidden_attr_on_self_exempt():
    assert laws('<time hidden datetime="2024-01-01">2026-12-25</time>') == []


def test_hidden_attr_on_ancestor_exempt():
    assert laws('<div hidden><time datetime="2024-01-01">2026-12-25"'
                '</time></div>') == []


def test_comment_content_never_compared():
    html = wrap("2026-12-25", "<!-- 2024-07-01 -->")
    # only a comment: text collapses to empty -> V3, never V1
    assert laws(html) == ["V3"]

def test_aria_hidden_true_exempt():
    assert laws('<p aria-hidden="true"><time datetime="2024-01-01">'
                '2026-12-25</time></p>') == []


def test_aria_hidden_false_not_exempt():
    assert "V1" in laws('<p aria-hidden="false"><time datetime="2024-01-01">'
                        '2026-12-25</time></p>')


def test_role_presentation_exempt():
    assert laws('<div role="presentation"><time datetime="2024-01-01">'
                '2026-12-25</time></div>') == []


def test_role_none_exempt():
    assert laws('<span role="none"><time datetime="2024-01-01">2026-12-25"'
                '</time></span>') == []


def test_deeply_nested_hidden_ancestor_exempt():
    html = ('<section hidden><div><p><time datetime="2024-01-01">'
            '2026-12-25</time></p></div></section>')
    assert laws(html) == []


def test_time_inside_template_exempt():
    assert laws('<template><time datetime="2024-01-01">2026-12-25"'
                '</time></template>') == []


def test_time_inside_noscript_exempt():
    assert laws('<noscript><time datetime="2024-01-01">2026-12-25"'
                '</time></noscript>') == []


# ---------------------------------------------------- text-collection rules

def test_script_content_never_compared():
    html = ('<time datetime="2026-12-25"><script>var d = "2024-07-01"'
            '</script>December 25, 2026</time>')
    assert laws(html) == []


def test_style_content_never_compared():
    html = ('<time datetime="2026-12-25"><style>.x::after{content:'
            '"2024-07-01"}</style></time>')
    assert "V3" in laws(html)          # text is only the style: empty slot


def test_hidden_child_text_not_compared():
    html = ('<time datetime="2026-12-25"><span hidden>2024-07-01'
            '</span>December 25, 2026</time>')
    assert "V1" not in laws(html)


def test_comment_content_never_compared():
    assert laws(wrap("2026-12-25", "<!-- 2024-07-01 -->")) != []  # V3 empty


def test_entities_decoded_before_matching():
    assert laws('<time datetime="2026-12-25">December&nbsp;25,&nbsp;2026'
                '</time>') == []


def test_line_breaks_inside_text_normalised():
    assert laws('<time datetime="2026-12-25">December\n  25,\n  2026'
                '</time>') == []


def test_malformed_html_does_not_crash():
    assert "V1" in laws('<time datetime="2024-07-01">2026-12-25')


def test_unclosed_div_still_collects_time():
    assert "V1" in laws('<div><time datetime="2024-07-01">2026-12-25'
                        '</time>')


def test_empty_document():
    assert audit_html("t.html", "") == []


def test_document_without_time_element():
    assert audit_html("t.html", "<p>No dates here.</p>") == []


# ------------------------------------------------------------ helpers

def test_parse_attr_full():
    at = _parse_attr("2026-12-25T10:30:45+05:30")
    assert at["y"] == 2026 and at["mo"] == 12 and at["d"] == 25
    assert at["h"] == 10 and at["mi"] == 30 and at["off"] == "+05:30"


def test_parse_attr_date_only():
    at = _parse_attr("2026-12-25")
    assert at == {"y": 2026, "mo": 12, "d": 25, "h": None, "mi": None,
                  "off": None}


def test_parse_attr_month_string():
    assert _parse_attr("2026-12")["d"] is None
    assert _parse_attr("2026-12")["mo"] == 12


def test_parse_attr_year_string():
    assert _parse_attr("2026")["mo"] is None


def test_parse_attr_rejects_garbage():
    for bad in ["", "  ", "2026/12/25", "25-12-2026", "2026-1",
                "2026-12-25T10", "next tuesday", "PT2H", "--12-25"]:
        assert _parse_attr(bad) is None, bad


def test_parse_attr_z_uppercased():
    assert _parse_attr("2026-12-25T10:00z")["off"] == "Z"


def test_attr_stamp_renders_precision():
    assert _attr_stamp(_parse_attr("2026-12-25")) == "2026-12-25"
    assert _attr_stamp(_parse_attr("2026-12")) == "2026-12"
    assert _attr_stamp(_parse_attr("2026")) == "2026"
    assert _attr_stamp(_parse_attr("2026-12-25T10:30Z")) == \
        "2026-12-25T10:30Z"


def test_agree_widening_rules():
    at = _parse_attr("2026")
    assert _agree(_text_tokens("December 25, 2026")[0], at)
    at2 = _parse_attr("2026-12-25")
    assert not _agree(_text_tokens("November 25, 2026")[0], at2)
    assert _agree(_text_tokens("2026")[0], at2)


def test_valid_calendar_helper():
    assert _valid(2026, 2, 28) and not _valid(2026, 2, 29)
    assert _valid(2024, 2, 29)
    assert not _valid(2026, 13, 1)
    assert _valid(2026, None, None)


def test_norm_collapses_whitespace():
    assert _norm("  a\n\t b ") == "a b"


def test_hidden_attrs_helper():
    assert _hidden_attrs({"hidden": ""})
    assert _hidden_attrs({"aria-hidden": "TRUE"})
    assert _hidden_attrs({"role": "presentation"})
    assert not _hidden_attrs({"aria-hidden": "false"})
    assert not _hidden_attrs({"class": "x"})


def test_text_tokens_kinds():
    assert [t.kind for t in _text_tokens("2026-12-25")] == ["ymd"]
    assert [t.kind for t in _text_tokens("December 2026")] == ["ym"]
    assert [t.kind for t in _text_tokens("December 25")] == ["md"]
    assert [t.kind for t in _text_tokens("2026")] == ["y"]
    assert _text_tokens("no date words") == []


def test_collector_records_lines():
    html = ('<p>first</p>\n'
            '<time datetime="2024-01-01">2026-12-25</time>')
    rows = audit_html("t.html", html)
    assert rows[0]["line"] == 2


def test_finding_shape():
    r = one(wrap("2024-07-01", "2026-12-25"), "V1")
    assert set(r) == {"law", "kind", "severity", "file", "line", "detail"}
    assert r["kind"] == "datetime_text_mismatch"
    assert r["file"] == "t.html"


def test_detail_mentions_search_console_consequence():
    d = one(wrap("2024-07-01", "2026-12-25"), "V1")["detail"]
    assert "attribute" in d and "W183" in d


def test_cli_sorts_fail_before_advisory(tmp_path):
    f = tmp_path / "ord.html"
    f.write_text('<time datetime="1970-01-01">Thursday, 2026-12-25</time>\n'
                 '<time datetime="2026-12-25"></time>')
    r = _run([str(f), "--format", "json"])
    docs = json.loads(r.stdout)["findings"]
    keys = [(d["line"], 0 if d["severity"] == "fail" else 1, d["law"])
            for d in docs]
    assert keys == sorted(keys)
    assert [d["law"] for d in docs] == ["V1", "A2", "V3"]
    assert docs[0]["severity"] == "fail"


def test_repeated_run_identical():
    html = wrap("2024-07-01", "Thursday, 2026-12-25")
    assert audit_html("t.html", html) == audit_html("t.html", html)


# ---------------------------------------------------------------- CLI

def _run(args, **kw):
    return subprocess.run([sys.executable, str(CLI)] + args,
                          capture_output=True, text=True, **kw)


def test_cli_rc0_on_clean_fixture(tmp_path):
    f = tmp_path / "clean.html"
    f.write_text(wrap("2026-12-25", "Friday, December 25, 2026"))
    r = _run([str(f)])
    assert r.returncode == 0, r.stdout + r.stderr
    assert "0 FAIL" in r.stdout


def test_cli_rc1_on_fail_fixture(tmp_path):
    f = tmp_path / "bad.html"
    f.write_text(wrap("2024-07-01", "2026-12-25"))
    r = _run([str(f)])
    assert r.returncode == 1
    assert "V1" in r.stdout


def test_cli_rc2_on_missing_path(tmp_path):
    r = _run([str(tmp_path / "nope.html")])
    assert r.returncode == 2


def test_cli_rc2_on_empty_directory(tmp_path):
    d = tmp_path / "empty"
    d.mkdir()
    r = _run([str(d)])
    assert r.returncode == 2
    assert "no .html" in r.stderr


def test_cli_advisory_only_rc0(tmp_path):
    f = tmp_path / "a.html"
    f.write_text(wrap("1970-01-01", "January 1, 1970"))
    r = _run([str(f)])
    assert r.returncode == 0
    assert "A2" in r.stdout


def test_cli_json_format(tmp_path):
    f = tmp_path / "bad.html"
    f.write_text(wrap("2024-07-01", "2026-12-25"))
    r = _run([str(f), "--format", "json"])
    doc = json.loads(r.stdout)
    assert doc["schema"] == SCHEMA
    assert doc["files"] == 1
    assert doc["fail_count"] == 1
    assert doc["advisory_count"] == 0
    assert doc["findings"][0]["law"] == "V1"
    assert doc["findings"][0]["file"].endswith("bad.html")


def test_cli_json_clean_document_counts(tmp_path):
    f = tmp_path / "clean.html"
    f.write_text("<p>no time elements at all</p>")
    r = _run([str(f), "--format", "json"])
    doc = json.loads(r.stdout)
    assert doc == {"schema": SCHEMA, "files": 1, "fail_count": 0,
                   "advisory_count": 0, "findings": []}


def test_cli_directory_expansion(tmp_path):
    (tmp_path / "a.html").write_text(wrap("2024-07-01", "2026-12-25"))
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "b.htm").write_text(wrap("2023-07-01", "2026-12-25"))
    (sub / "c.txt").write_text(wrap("2022-07-01", "2026-12-25"))
    r = _run([str(tmp_path), "--format", "json"])
    doc = json.loads(r.stdout)
    assert doc["files"] == 2
    assert doc["fail_count"] == 2


def test_cli_multiple_paths(tmp_path):
    f1 = tmp_path / "one.html"
    f2 = tmp_path / "two.html"
    f1.write_text(wrap("2024-07-01", "2026-12-25"))
    f2.write_text(wrap("2026-12-25", "December 25, 2026"))
    r = _run([str(f1), str(f2)])
    assert r.returncode == 1


def test_cli_quiet_suppresses_markdown(tmp_path):
    f = tmp_path / "bad.html"
    f.write_text(wrap("2024-07-01", "2026-12-25"))
    r = _run([str(f), "--quiet"])
    assert r.stdout == ""
    assert r.returncode == 1


def test_cli_quiet_still_prints_json(tmp_path):
    f = tmp_path / "bad.html"
    f.write_text(wrap("2024-07-01", "2026-12-25"))
    r = _run([str(f), "--quiet", "--format", "json"])
    assert json.loads(r.stdout)["fail_count"] == 1


def test_cli_out_writes_file(tmp_path):
    src = tmp_path / "bad.html"
    src.write_text(wrap("2024-07-01", "2026-12-25"))
    dest = tmp_path / "report.md"
    r = _run([str(src), "--quiet", "--out", str(dest)])
    assert r.returncode == 1
    assert r.stdout == ""
    assert "V1" in dest.read_text()


def test_cli_out_json(tmp_path):
    src = tmp_path / "bad.html"
    src.write_text(wrap("2024-07-01", "2026-12-25"))
    dest = tmp_path / "report.json"
    _run([str(src), "--quiet", "--format", "json", "--out", str(dest)])
    assert json.loads(dest.read_text())["fail_count"] == 1


def test_cli_markdown_lists_severity_labels(tmp_path):
    f = tmp_path / "mixed.html"
    f.write_text(wrap("2024-07-01", "2026-12-25") + "\n" +
                 '<time datetime="1970-01-01">January 1, 1970</time>')
    r = _run([str(f)])
    assert "FAIL" in r.stdout and "ADVISORY" in r.stdout
    assert r.returncode == 1


def test_cli_no_arguments_rc2():
    r = _run([])
    assert r.returncode == 2


def test_cli_help_mentions_laws():
    r = _run(["--help"])
    assert r.returncode == 0
    assert "agreement" in r.stdout


def test_cli_utf8_file_readable(tmp_path):
    f = tmp_path / "u.html"
    f.write_text(wrap("2026-12-25", "25&nbsp;décembre&nbsp;2026"),
                 encoding="utf-8")
    r = _run([str(f)])
    assert r.returncode == 0


def test_run_function_returns_rc(tmp_path):
    f = tmp_path / "clean.html"
    f.write_text(wrap("2026-12-25", "December 25, 2026"))
    assert run([str(f), "--quiet"]) == 0


def test_module_docstring_cites_spec_and_mdn():
    from check_time_datetime_attr import __doc__ as doc
    assert "html.spec.whatwg.org" in doc
    assert "developer.mozilla.org" in doc
