#!/usr/bin/env python3
"""Pins for ``tools/latency_sla_percentile_card_html.py`` (wave 133).

One pin per load-bearing law: first-appearance endpoint order, rows sorted by
percentile VALUE (not lexicographically), the SLA as a ceiling with ``==``
passing, exact ``Fraction`` headroom with HALF-UP display, duplicate rows
keeping the first occurrence, thin-tail advisory, structural vs finding vs
breach exit codes, zero-JS/zero-CDN inline SVG with an accessible name, and
byte determinism.
"""
from __future__ import annotations

import csv
import importlib.util
import io
import json
import re
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "latency_sla_percentile_card_html.py"
FIXTURE = HERE / "latency_sla_percentile_card_example.csv"
EMPTY_FIXTURE = HERE / "latency_sla_percentile_card_empty_example.csv"

_spec = importlib.util.spec_from_file_location("ls_card", TOOL)
ls = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ls)

# A legal permutation of the canonical header: parse_header maps by NAME, so
# the row builder below and these headers agree. The shipped fixture uses a
# different order and is parsed independently.
HEADER = (list(ls.REQUIRED_COLS) + ["concurrency", "model", "region",
                                    "run_id", "samples"])


def txt(*rows, header=HEADER):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(header)
    for row in rows:
        writer.writerow(row)
    return buf.getvalue()


def row(endpoint="chat-completions", pct="p99", value="1910", sla="1800",
        conc="8", model="m", region="us-east", run="w133", samples=None):
    out = [endpoint, pct, value, sla, conc, model, region, run]
    if samples is not None:
        out.append(samples)
    return out


def built(text, source="pin.csv", title="T", thin_tail=ls.DEFAULT_THIN_TAIL):
    bundle = ls.compute(text, source, title, thin_tail)
    page = ls.render(bundle["state"], bundle["env"], title)
    return page, bundle["env"], ls.rc_of(bundle["env"])


def bar_widths(page):
    return [float(m) for m in re.findall(
        r'class="ls-(?:pass|warn)" x="%d" y="[\d.]+" width="([\d.]+)"'
        % ls.LABEL_W, page)]


def tick_xs(page):
    return [float(m) for m in re.findall(
        r'class="ls-tick" x1="([\d.]+)"', page)]


def fixture_env():
    _, env, rc = built(FIXTURE.read_text(encoding="utf-8"),
                       source="fixture.csv")
    return env, rc


# --------------------------------------------------------------------------
# schema / generator / census
# --------------------------------------------------------------------------

def test_schema_and_generator_are_pinned():
    assert ls.SCHEMA == "l3-portfolio/latency-sla-percentile-card/v1"
    assert ls.GENERATOR == "latency_sla_percentile_card_html"
    assert ls.DEFAULT_THIN_TAIL == 100
    assert ls.THIN_TAIL_ABOVE == 99
    assert ls.MAX_ROWS == 80


def test_fixture_row_census():
    env, rc = fixture_env()
    assert env["total_rows"] == 10          # 9 rendered + 1 duplicate
    assert env["rendered_count"] == 9
    assert len(env["breaches"]) == 2
    assert rc == 1                          # a breach is NOT a structural fail


def test_geometry_constants_are_pinned():
    assert ls.SVG_W == 860 and ls.LABEL_W == 250 and ls.RIGHT_W == 190
    assert ls.BAR_W == 420


def test_endpoints_keep_first_appearance_order():
    env, _ = fixture_env()
    assert env["endpoints"] == ["chat-completions", "embeddings", "rerank"]


def test_endpoint_order_follows_input_not_alphabetical():
    page, env, _ = built(txt(row("rerank", "p50", "35", "80"),
                              row("embeddings", "p50", "10", "20"),
                              row("chat-completions", "p50", "5", "10")))
    assert env["endpoints"] == ["rerank", "embeddings", "chat-completions"]
    assert page.index(">rerank<") < page.index(">embeddings<")


# --------------------------------------------------------------------------
# ordering inside an endpoint
# --------------------------------------------------------------------------

def test_rows_sort_by_percentile_value_not_lexicographically():
    text = txt(row("a", "p100", "300", "400"), row("a", "p5", "1", "400"),
               row("a", "p99", "200", "400"), row("a", "p99.9", "390", "400"))
    _, env, _ = built(text)
    assert [r["percentile"] for r in env["rows"]] == \
        ["p5", "p99", "p99.9", "p100"]       # lexicographic puts p100 first


def test_percentile_out_of_range_is_bad_not_silent():
    _, env, _ = built(txt(row("a", "p101", "10", "20"),
                              row("a", "p0", "10", "20")))
    assert [f["kind"] for f in env["findings"]] == ["bad_percentile"] * 2
    assert env["rendered_count"] == 0


def test_rows_are_grouped_per_endpoint():
    text = txt(row("a", "p99", "300", "400"), row("b", "p50", "1", "400"),
               row("a", "p50", "10", "400"), row("b", "p99", "390", "400"))
    _, env, _ = built(text)
    assert [(r["endpoint"], r["percentile"]) for r in env["rows"]] == \
        [("a", "p50"), ("a", "p99"), ("b", "p50"), ("b", "p99")]


# --------------------------------------------------------------------------
# SLA semantics
# --------------------------------------------------------------------------

def test_equal_to_sla_passes_and_headroom_is_zero():
    _, env, _ = built(txt(row("a", "p95", "600", "600")))
    rec = env["rows"][0]
    assert rec["breach"] is False
    assert rec["headroom"] == Fraction(0)
    assert rec["headroom_pct"] == Fraction(0)


def test_breach_headroom_is_negative_exact():
    _, env, _ = built(txt(row("a", "p99", "1910", "1800")))
    rec = env["rows"][0]
    assert rec["breach"] is True
    assert rec["headroom"] == Fraction(-110)
    assert rec["headroom_pct"] == Fraction(-55, 9)      # -6.111...


def test_fractional_measured_is_exact():
    _, env, _ = built(txt(row("a", "p50", "88.5", "150")))
    rec = env["rows"][0]
    assert rec["measured"] == Fraction("88.5")
    assert rec["headroom"] == Fraction("61.5")


def test_headroom_percentage_is_of_sla_not_of_measured():
    # 40 measured against a 200 ceiling: 80% of the SLA. Of the measurement it
    # would be 200%.
    _, env, _ = built(txt(row("a", "p50", "40", "200")))
    assert env["rows"][0]["headroom_pct"] == Fraction(80)


def test_half_up_display_not_bankers():
    # headroom 56.25 of a 100 ceiling -> 56.25% -> HALF-UP 1dp is 56.3;
    # banker's rounding would print 56.2.
    page, env, _ = built(txt(row("a", "p99", "43.75", "100")))
    assert env["rows"][0]["headroom_pct"] == Fraction("56.25")
    assert ">56.3<" in page
    # and 0.1 ms of headroom on an 80 ms ceiling -> 0.125% -> "0.1"
    page2, env2, _ = built(txt(row("a", "p99", "79.9", "80")))
    assert env2["rows"][0]["headroom_pct"] == Fraction(1, 8)
    assert ">0.1<" in page2


def test_integral_values_render_without_a_decimal():
    page, _, _ = built(txt(row("a", "p50", "412", "600")))
    assert ">412<" in page and ">188<" in page
    assert ">31.3<" in page                    # 31.333... HALF-UP


def test_worst_row_is_the_largest_overrun():
    _, env, _ = built(txt(row("a", "p99", "1910", "1800"),      # -110
                              row("a", "p99.9", "240", "200")))  # -40
    assert env["worst"]["row"] == 1
    assert env["worst"]["headroom"] == Fraction(-110)
    assert ls.json_payload(env, "T")["worst"]["row"] == 1


def test_worst_is_none_when_clean():
    _, env, _ = built(txt(row("a", "p50", "10", "20")))
    assert env["worst"] is None
    assert ls.json_payload(env, "T")["worst"] is None


def test_verdict_text_names_the_worst_breach():
    page, _, _ = built(txt(row("chat-completions", "p99", "1910", "1800"),
                              row("embeddings", "p99", "240", "200")))
    assert "2 of 2 measured rows exceed their SLA ceiling" in page
    assert "worst is chat-completions·p99 110 ms over" in page


# --------------------------------------------------------------------------
# findings
# --------------------------------------------------------------------------

def test_duplicate_row_keeps_first_and_reports():
    env, _ = fixture_env()
    assert ("duplicate_row", 10) in {(f["kind"], f["row"])
                                     for f in env["findings"]}
    emb95 = [r for r in env["rows"]
             if r["endpoint"] == "embeddings"
             and r["percentile"] == "p95"][0]
    assert emb95["measured"] == Fraction(140)     # NOT 141


def test_duplicate_row_is_disclosed_in_the_page():
    page, _, _ = built(FIXTURE.read_text(encoding="utf-8"))
    assert "row 10: <code>duplicate_row</code>" in page


def test_bad_percentile_is_a_finding_not_a_row():
    _, env, _ = built(txt(row("a", "median", "10", "20"),
                              row("a", "p99", "20", "20")))
    assert [f["kind"] for f in env["findings"]] == ["bad_percentile"]
    assert env["rows"][0]["row"] == 2
    assert env["rendered_count"] == 1


def test_bad_endpoint_is_flagged_but_still_renders():
    _, env, _ = built(txt(row("Chat Completions!", "p50", "10", "20")))
    assert [f["kind"] for f in env["findings"]] == ["bad_endpoint"]
    assert env["rows"][0]["endpoint"] == "chat completions!"


def test_unparseable_measured_renders_without_a_bar():
    page, env, _ = built(txt(row("a", "p50", "n/a", "20")))
    rec = env["rows"][0]
    assert [f["kind"] for f in env["findings"]] == ["bad_measured"]
    assert rec["measured"] is None
    assert rec["headroom"] is None
    assert rec["breach"] is None
    assert bar_widths(page) == [0.0]
    assert ls.EM_DASH in page


def test_bad_sla_puts_the_tick_on_the_axis():
    page, env, _ = built(txt(row("a", "p50", "10", "0")))
    assert [f["kind"] for f in env["findings"]] == ["bad_sla"]
    assert env["rows"][0]["sla"] == Fraction(0)
    assert env["rows"][0]["headroom"] is None
    assert env["breaches"] == []                  # no usable ceiling
    assert tick_xs(page) == [float(ls.LABEL_W)]   # a zero ceiling sits on axis


def test_bad_optional_number_is_a_finding_not_a_kill():
    _, env, _ = built(txt(row("a", "p99", "10", "20", samples="x")))
    assert [f["kind"] for f in env["findings"]] == ["bad_samples"]
    assert "samples" not in env["rows"][0]["context"]
    assert env["thin_tail_rows"] == []


def test_findings_are_sorted_row_then_kind():
    text = txt(row("Chat A!", "p99", "30", "20"),      # row 1 bad_endpoint
               row("Chat A!", "p99", "30", "20"),      # row 2 duplicate
               row("a", "median", "5", "20"))          # row 3 bad_percentile
    _, env, _ = built(text)
    assert [(f["row"], f["kind"]) for f in env["findings"]] == \
        [(1, "bad_endpoint"), (2, "bad_endpoint"), (2, "duplicate_row"),
         (3, "bad_percentile")]


def test_thin_tail_advisory_never_changes_the_verdict():
    page, env, rc = built(txt(row("a", "p99", "10", "20", samples="3")))
    assert rc == 0
    assert env["thin_tail_rows"] and env["rows"][0]["thin_tail"] is True
    assert ("Thin-tail advisory: 1 row(s) sit at p99 or above with fewer "
            "than 100 samples") in page
    assert "ls-badge-pass" in page and "PASS" in page


def test_thin_tail_needs_a_tiny_sample_at_a_tiny_percentile():
    _, env, _ = built(txt(row("a", "p99", "10", "20", samples="100"),
                              row("b", "p99", "10", "20", samples="3"),
                              row("c", "p95", "10", "20", samples="1")))
    assert [r["row"] for r in env["thin_tail_rows"]] == [2]


def test_thin_tail_zero_disables_the_advisory():
    _, env, _ = built(txt(row("a", "p99", "10", "20", samples="1")),
                         thin_tail=0)
    assert env["thin_tail_rows"] == []
    assert env["thin_tail"] == 0


# --------------------------------------------------------------------------
# structural failures
# --------------------------------------------------------------------------

def test_structural_missing_column():
    header = [c for c in HEADER if c != "sla_ms"]
    _, env, rc = built(txt(row("a", "p50", "10", "20"), header=header))
    assert env["structural"] == "missing:sla_ms"
    assert rc == 2


def test_structural_duplicate_column():
    _, env, rc = built(txt(row("a", "p50", "10", "20"),
                             header=HEADER + ["endpoint"]))
    assert env["structural"] == "duplicate_column:endpoint"
    assert rc == 2


def test_structural_empty_header_cell():
    header = HEADER[:2] + [""] + HEADER[3:]
    _, env, rc = built(txt(row("a", "p50", "10", "20"), header=header))
    assert env["structural"] == "empty_header_cell"
    assert rc == 2


def test_structural_row_count_ceiling():
    _, env, rc = built(txt(*[row(f"ep{i}", "p50", "1", "2")
                             for i in range(81)]))
    assert env["structural"] == "row_count"
    assert rc == 2
    _, env80, rc80 = built(txt(*[row(f"ep{i}", "p50", "1", "2")
                                 for i in range(80)]))
    assert env80["structural"] is None and rc80 == 0


def test_structural_bad_thin_tail_flag():
    _, env, rc = built(txt(row("a", "p50", "1", "2")), thin_tail=-1)
    assert env["structural"] == "bad_thin_tail"
    assert rc == 2


def test_valid_empty_input_renders_and_passes():
    page, env, rc = built(EMPTY_FIXTURE.read_text(encoding="utf-8"),
                          source="empty.csv")
    assert rc == 0 and env["structural"] is None
    assert env["rendered_count"] == 0
    assert '<td colspan="8">no measured rows</td>' in page
    assert "ls-badge-pass" in page


def test_structural_page_says_why():
    header = [c for c in HEADER if c != "sla_ms"]
    page, _, _ = built(txt(row("a", "p50", "10", "20"), header=header))
    assert "STRUCTURAL" in page
    assert "structural finding: missing:sla_ms" in page
    assert '<td colspan="8">no measured rows</td>' in page


def test_unreadable_source_is_rc_2():
    with tempfile.TemporaryDirectory() as d:
        assert ls.main([str(Path(d) / "nope.csv"),
                        "--out", str(Path(d) / "x.html")]) == 2


def test_blank_title_is_rc_2():
    assert ls.main([str(FIXTURE), "--title", "   "]) == 2


# --------------------------------------------------------------------------
# optional-column disclosure
# --------------------------------------------------------------------------

def test_optional_columns_disclosed_present_and_absent():
    header = list(ls.REQUIRED_COLS) + ["concurrency", "model", "region",
                                       "run_id"]     # drops samples
    _, env, _ = built(txt(row("a", "p50", "10", "20"), header=header))
    assert env["present_optional"] == ["concurrency", "region", "model",
                                       "run_id"]     # canonical OPTIONAL order
    assert env["absent_optional"] == ["samples"]
    page, _, _ = built(txt(row("a", "p50", "10", "20"), header=header))
    assert "Absent: <code>samples</code>" in page


def test_extra_columns_are_ignored_and_named():
    text = txt(*[list(r) + ["3"] for r in
                 [row("chat-completions", "p50", "412", "600")]],
               header=HEADER + ["queue_depth"])
    page, env, _ = built(text)
    assert env["ignored_columns"] == ["queue_depth"]
    assert "Ignored columns: <code>queue_depth</code>" in page


def test_no_extra_columns_reports_none():
    text = txt(row("a", "p50", "10", "20"))
    _, env, _ = built(text)
    page, _, _ = built(text)
    assert env["ignored_columns"] == []
    assert "Ignored columns: <em>none</em>" in page


# --------------------------------------------------------------------------
# markup safety / zero JS / zero CDN
# --------------------------------------------------------------------------

def test_no_script_no_cdn_no_external_url():
    page, _, _ = built(FIXTURE.read_text(encoding="utf-8"))
    assert "<script" not in page
    assert "<link" not in page
    assert "@import" not in page
    assert "url(" not in page
    assert "src=" not in page and "href=" not in page
    assert page.count("<svg") == 1 and page.count("</svg>") == 1


def test_markup_in_values_is_escaped():
    page, _, _ = built(txt(row("a", "p50", "10", "20",
                               model='<b>&"m"</b>')),
                        title="A & B <c>")
    assert "&lt;b&gt;&amp;" in page
    assert "<b>" not in page
    assert "<title>A &amp; B &lt;c&gt;</title>" in page


def test_svg_has_an_accessible_name():
    page, env, _ = built(FIXTURE.read_text(encoding="utf-8"))
    assert 'role="img"' in page
    assert 'aria-labelledby="ls-t ls-d"' in page
    assert '<title id="ls-t">' in page
    assert '<desc id="ls-d">' in page
    assert page.count("<g>") == env["rendered_count"] == 9
    assert page.count("</g>") == 9


def test_every_chart_bar_has_its_own_title():
    page, env, _ = built(FIXTURE.read_text(encoding="utf-8"))
    titles = re.findall(r"<title>([^<]*)</title>", page)
    # one document <title> plus one accessible name per rendered bar
    assert len(titles) == env["rendered_count"] + 1
    bars = [t for t in titles if ": measured " in t]
    assert len(bars) == 9
    assert any(b.startswith("chat-completions·p50: measured 412 ms, "
                            "SLA 600 ms") for b in bars)


def test_table_headers_are_scoped():
    page, _, _ = built(FIXTURE.read_text(encoding="utf-8"))
    assert page.count('<th scope="col">') == 8
    assert "<caption>" in page


def test_no_clock_in_the_output():
    page, _, _ = built(FIXTURE.read_text(encoding="utf-8"))
    assert not re.search(r"\d{4}-\d{2}-\d{2}", page)
    assert not re.search(r"\b\d{2}:\d{2}:\d{2}\b", page)


# --------------------------------------------------------------------------
# scale / geometry
# --------------------------------------------------------------------------

def test_scale_covers_every_sla_ceiling():
    page, _, _ = built(txt(row("a", "p50", "10", "20"),
                              row("b", "p50", "10", "4000")))
    xs = tick_xs(page)
    assert len(xs) == 2
    assert max(xs) <= ls.LABEL_W + ls.BAR_W      # inside the plot area
    assert min(xs) < max(xs)                     # a real scale, not flat


def test_bar_widths_are_proportional_to_measured():
    small = bar_widths(built(txt(row("a", "p50", "50", "200")))[0])[0]
    large = bar_widths(built(txt(row("a", "p50", "150", "200")))[0])[0]
    assert 0 < small < large
    assert large == pytest.approx(315.0, abs=0.05)   # 150/200 * BAR_W


def test_zero_and_missing_measured_render_zero_width():
    assert bar_widths(built(txt(row("a", "p50", "0", "200")))[0]) == [0.0]
    assert bar_widths(built(txt(row("a", "p50", "n/a", "200")))[0]) == [0.0]


def test_scale_is_shared_across_endpoints():
    page, _, _ = built(txt(row("a", "p50", "10", "2000"),
                              row("b", "p50", "1000", "2000")))
    widths = bar_widths(page)
    assert widths[0] == pytest.approx(2.1, abs=0.01)
    assert widths[1] == pytest.approx(210.0, abs=0.01)


def test_breach_bar_is_red_and_pass_bar_is_blue():
    page, _, _ = built(txt(row("a", "p50", "300", "200"),
                              row("b", "p50", "100", "200")))
    assert 'class="ls-warn"' in page and 'class="ls-pass"' in page


# --------------------------------------------------------------------------
# json payload / CLI
# --------------------------------------------------------------------------

def test_json_payload_is_serialisable_and_faithful():
    env, _ = fixture_env()
    payload = ls.json_payload(env, "T")
    blob = json.dumps(payload, sort_keys=True)
    assert json.loads(blob) == payload
    assert payload["schema"] == ls.SCHEMA
    assert payload["generator"] == ls.GENERATOR
    assert payload["breach_count"] == 2
    assert payload["rows"][0]["headroom_ms"] == 188.0
    assert payload["rows"][0]["headroom_pct"] == pytest.approx(31.3333,
                                                               abs=1e-3)
    assert payload["rows"][0]["context"]["model"] == "qwen4-35b-a3b"


def test_json_payload_is_deterministic():
    env, _ = fixture_env()
    assert json.dumps(ls.json_payload(env, "T"), sort_keys=True) == \
        json.dumps(ls.json_payload(env, "T"), sort_keys=True)


def test_cli_out_and_page_parity():
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "card.html"
        assert ls.main([str(FIXTURE), "--out", str(out), "--report"]) == 1
        text = FIXTURE.read_text(encoding="utf-8")
        page, _, _ = built(text, source=str(FIXTURE),
                           title="Eval latency percentile SLA card")
        assert out.read_text(encoding="utf-8") == page
        out2 = Path(d) / "card2.html"
        ls.main([str(FIXTURE), "--out", str(out2)])
        assert out2.read_bytes() == out.read_bytes()


def test_cli_json_format_writes_json():
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "card.json"
        assert ls.main([str(FIXTURE), "--format", "json",
                        "--out", str(out)]) == 1
        payload = json.loads(out.read_text(encoding="utf-8"))
        assert payload["verdict"] == "BREACH"
        assert payload["rendered_count"] == 9


def test_cli_both_format_is_page_then_json():
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "card.both"
        ls.main([str(FIXTURE), "--format", "both", "--out", str(out)])
        text = out.read_text(encoding="utf-8")
        head, _, tail = text.partition("\n{")
        assert head.startswith("<!DOCTYPE html>")
        assert json.loads("{" + tail)["rendered_count"] == 9


def test_cli_subprocess_exit_codes():
    breach = subprocess.run([sys.executable, str(TOOL), str(FIXTURE)],
                            capture_output=True, text=True)
    assert breach.returncode == 1
    assert breach.stdout.startswith("<!DOCTYPE html>")
    clean = subprocess.run([sys.executable, str(TOOL), str(EMPTY_FIXTURE)],
                           capture_output=True, text=True)
    assert clean.returncode == 0
    assert "no measured rows" in clean.stdout