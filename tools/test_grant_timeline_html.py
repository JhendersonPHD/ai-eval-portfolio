"""Pins for tools/grant_timeline_html.py.

Each test names the law it pins. Laws are defined in the module docstring.
Behavioural assertions only: nothing here asserts an implementation detail
that a correct rewrite could not also satisfy.
"""

import copy
import hashlib
import json
import subprocess
import sys
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

import grant_timeline_html as gt  # noqa: E402

TOOL = TOOLS / "grant_timeline_html.py"
EXAMPLE = TOOLS / "grant_timeline_example.json"


# --- fixtures -----------------------------------------------------------

def base():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def milestone(**kw):
    event = {"id": "m", "kind": "milestone", "label": "A milestone",
             "date": "2024-06-01", "status": "pending",
             "milestone_type": "other"}
    event.update(kw)
    return event


def verification(**kw):
    event = {"id": "v", "kind": "verification", "label": "A verification",
             "date": "2024-06-05", "status": "verified", "milestone_id": "m"}
    event.update(kw)
    return event


def analyse(record):
    """Analyse and drop the render-only timeline from the envelope."""
    envelope = gt.analyse(record)
    envelope.pop("_timeline", None)
    return envelope


def kinds(envelope):
    return [v["kind"] for v in envelope["violations"]]


def render(record, input_name="award.json"):
    envelope = gt.analyse(record)
    return gt.render_html(envelope, input_name)


class Collector(HTMLParser):
    """Collect bare tag names, attrs and text per tag."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.attrs = []
        self.times = []
        self._open_time = None
        self.text_chunks = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        attrd = dict(attrs)
        self.attrs.append((tag, attrd))
        if tag == "time":
            self.times.append({"datetime": attrd.get("datetime"), "text": "",
                               "attrs": attrd})
            self._open_time = len(self.times) - 1
        if tag in ("li", "span", "td", "th", "h3"):
            self.text_chunks.append([])

    def handle_data(self, data):
        if self._open_time is not None:
            self.times[self._open_time]["text"] += data
        for chunk in self.text_chunks:
            chunk.append(data)

    def handle_endtag(self, tag):
        if tag == "time":
            self._open_time = None

    def close(self):
        super().close()
        self.text = " ".join("".join(c) for c in self.text_chunks)


def parse(html_text):
    collector = Collector()
    collector.feed(html_text)
    collector.close()
    return collector


def run_cli(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


# --- LAW 1: no clock ----------------------------------------------------

def test_as_of_comes_from_the_record_not_the_system_clock():
    record = base()
    record["as_of"] = "2025-01-01"
    assert analyse(record)["as_of"] == "2025-01-01"


def test_two_runs_on_one_input_are_byte_identical(tmp_path):
    first, second = tmp_path / "a", tmp_path / "b"
    for out in (first, second):
        result = run_cli("--input", str(EXAMPLE), "--out-dir", str(out), "--quiet")
        assert result.returncode == 0, result.stderr
    for name in ("timeline.html", "results.json"):
        digest_a = hashlib.sha256((first / name).read_bytes()).hexdigest()
        digest_b = hashlib.sha256((second / name).read_bytes()).hexdigest()
        assert digest_a == digest_b, name


def test_missing_as_of_is_a_defect_rather_than_a_default():
    record = base()
    del record["as_of"]
    assert "missing_as_of" in kinds(analyse(record))


def test_overdue_is_derived_from_as_of_not_from_today():
    record = base()
    # m-inventory is pending and due 2025-11-15.
    early = copy.deepcopy(record)
    early["as_of"] = "2025-11-15"
    assert early["as_of"] == "2025-11-15"
    assert "m-inventory" not in analyse(early)["overdue_ids"]
    late = copy.deepcopy(record)
    late["as_of"] = "2025-11-16"
    assert "m-inventory" in analyse(late)["overdue_ids"]


def test_overdue_is_a_state_not_a_violation():
    record = base()
    assert analyse(record)["n_overdue"] >= 1
    assert analyse(record)["n_violations"] == 0


def test_verified_milestone_is_never_overdue():
    record = base()
    record["as_of"] = "2035-01-01"
    overdue = analyse(record)["overdue_ids"]
    verified = {e["id"] for e in record["events"]
                if e["kind"] == "milestone" and e["status"] == "verified"}
    assert overdue
    assert not verified & set(overdue)


# --- LAW 2: strict ISO --------------------------------------------------

@pytest.mark.parametrize("bad", [
    "2024-06-01T00:00:00",   # datetime form
    "20240601",              # basic form accepted by fromisoformat on 3.11+
    "2024-W23-1",            # week form accepted by fromisoformat on 3.11+
    "06/01/2024",            # US slash
    "01-06-2024",            # ambiguous
    "June 1 2024",
    "2024-6-1",              # unpadded
    "2024-13-01",            # month 13
    "2024-02-30",            # calendar impossible
    "2024-00-10",
    "2024-06-00",
    "2024-06-31",
    " 2024-06-01",           # leading space
    "2024-06-01 ",
    "",
])
def test_parse_iso_rejects_everything_that_is_not_a_real_iso_day(bad):
    assert gt.parse_iso(bad) is None


@pytest.mark.parametrize("good", ["2024-06-01", "2024-02-29", "1999-12-31"])
def test_parse_iso_accepts_real_days(good):
    assert gt.parse_iso(good) == date.fromisoformat(good)


def test_parse_iso_rejects_non_strings():
    for bad in (None, 20240601, ["2024-06-01"], True):
        assert gt.parse_iso(bad) is None


def test_bad_date_is_reported_with_the_offending_id():
    record = base()
    record["events"].append(milestone(id="m-bad", date="06/01/2024"))
    envelope = analyse(record)
    assert "bad_date" in kinds(envelope)
    assert any(v["id"] == "m-bad" for v in envelope["violations"])


# --- LAW 3: no pre-Gregorian -------------------------------------------

def test_pre_gregorian_date_is_refused():
    assert gt.parse_iso("1582-10-14") is None
    assert gt.parse_iso("1200-01-01") is None
    assert gt.parse_iso("1582-10-15") == date(1582, 10, 15)


# --- LAW 4: unplaceable is not dropped ---------------------------------

def test_unparseable_event_is_withheld_from_the_timeline_but_named():
    record = base()
    record["events"].append(milestone(id="m-bad", label="Broken date",
                                      date="2024-13-45"))
    envelope = analyse(record)
    assert envelope["n_unplaceable"] == 1
    assert envelope["unplaceable"][0]["id"] == "m-bad"
    assert envelope["n_placed"] == envelope["n_milestones"] + envelope["n_verifications"]


def test_withheld_event_is_listed_in_the_rendered_page():
    record = base()
    record["events"].append(milestone(id="m-bad", label="Broken date",
                                      date="not-a-date"))
    page = parse(render(record))
    assert "m-bad" in page.text
    assert "Withheld from the timeline" in page.text


def test_withheld_event_does_not_appear_as_a_timeline_item():
    record = base()
    record["events"].append(milestone(id="m-bad", date="not-a-date"))
    envelope = gt.analyse(record)
    assert all(e["id"] != "m-bad" for e in envelope["_timeline"])


# --- LAW 5: statutory caps (2 CFR 200.344) -----------------------------

def test_recipient_report_cap_is_120_days_after_period_end():
    record = base()
    record["events"] = [milestone(id="m-r", milestone_type="report",
                                  date="2026-04-30")]
    row = analyse(record)["derived_deadlines"][0]
    assert row["cap_days"] == 120
    assert row["latest_allowed"] == "2026-04-30"   # 2025-12-31 + 120d
    assert row["statutory_ref"] == "2 CFR 200.344(b)"


def test_subrecipient_report_cap_is_90_days():
    record = base()
    record["award"]["role"] = "subrecipient"
    record["events"] = [milestone(id="m-r", milestone_type="report",
                                  date="2026-03-31")]
    row = analyse(record)["derived_deadlines"][0]
    assert row["cap_days"] == 90
    assert row["latest_allowed"] == "2026-03-31"   # 2025-12-31 + 90d
    assert row["statutory_ref"] == "2 CFR 200.344(b)"


def test_liquidation_cap_cites_paragraph_c():
    record = base()
    record["events"] = [milestone(id="m-l", milestone_type="liquidation",
                                  date="2026-04-30")]
    row = analyse(record)["derived_deadlines"][0]
    assert row["statutory_ref"] == "2 CFR 200.344(c)"
    assert row["cap_days"] == 120


def test_agency_closeout_cap_is_one_year_and_cites_paragraph_h():
    record = base()
    record["events"] = [milestone(id="m-c", milestone_type="agency_closeout",
                                  date="2026-12-31")]
    row = analyse(record)["derived_deadlines"][0]
    assert row["statutory_ref"] == "2 CFR 200.344(h)"
    assert row["cap_days"] == 365
    assert row["latest_allowed"] == "2026-12-31"


def test_declared_date_later_than_the_cap_is_a_violation():
    record = base()
    record["events"] = [milestone(id="m-late", milestone_type="report",
                                  date="2026-05-01")]     # one day past the cap
    envelope = analyse(record)
    assert "deadline_exceeds_statutory" in kinds(envelope)
    detail = next(v["detail"] for v in envelope["violations"]
                  if v["kind"] == "deadline_exceeds_statutory")
    assert "200.344" in detail and "2026-04-30" in detail


def test_declared_date_exactly_on_the_cap_is_clean():
    record = base()
    record["events"] = [milestone(id="m-on", milestone_type="report",
                                  date="2026-04-30")]
    assert "deadline_exceeds_statutory" not in kinds(analyse(record))


def test_untyped_milestone_gets_no_statutory_cap():
    record = base()
    record["events"] = [milestone(id="m-o", milestone_type="other",
                                  date="2030-01-01")]
    assert analyse(record)["derived_deadlines"] == []
    assert "deadline_exceeds_statutory" not in kinds(analyse(record))


def test_unknown_role_yields_no_cap_instead_of_a_wrong_one():
    record = base()
    record["award"]["role"] = "prime"
    record["events"] = [milestone(id="m-r", milestone_type="report",
                                  date="2030-01-01")]
    envelope = analyse(record)
    assert envelope["derived_deadlines"] == []
    assert "bad_role" in kinds(envelope)


def test_bad_milestone_type_is_flagged_and_treated_as_other():
    record = base()
    record["events"] = [milestone(id="m-x", milestone_type="closeout")]
    envelope = analyse(record)
    assert "bad_milestone_type" in kinds(envelope)
    assert envelope["derived_deadlines"] == []


def test_cap_is_not_derived_without_a_period_end():
    record = base()
    del record["award"]["period_end"]
    record["events"] = [milestone(id="m-r", milestone_type="report",
                                  date="2026-04-30")]
    envelope = analyse(record)
    assert envelope["derived_deadlines"] == []
    assert "bad_date" in kinds(envelope)


def test_slack_is_negative_when_the_cap_is_exceeded():
    record = base()
    record["events"] = [milestone(id="m-r", milestone_type="report",
                                  date="2026-05-05")]
    row = analyse(record)["derived_deadlines"][0]
    assert row["slack_days"] == -5


# --- LAW 6: derived is labelled ----------------------------------------

def test_every_derived_date_carries_the_derived_marker():
    record = base()
    page = parse(render(record))
    marked = [a for tag, a in page.attrs if tag == "span"
              and a.get("data-derived") == "true"]
    # three capped milestones + one retention date
    assert len(marked) == len(analyse(record)["derived_deadlines"]) + 1


def test_derived_word_is_visible_not_only_an_attribute():
    page = parse(render(base()))
    assert "derived" in page.text


def test_derived_deadlines_are_sorted_by_latest_allowed_then_id():
    record = base()
    record["events"] = [
        milestone(id="m-z", milestone_type="report", date="2026-01-01"),
        milestone(id="m-a", milestone_type="report", date="2026-01-02"),
        milestone(id="m-l", milestone_type="agency_closeout", date="2026-01-03"),
    ]
    rows = analyse(record)["derived_deadlines"]
    assert [(r["latest_allowed"], r["id"]) for r in rows] == sorted(
        (r["latest_allowed"], r["id"]) for r in rows)


# --- LAW 7: a claim needs evidence -------------------------------------

def test_verified_status_without_a_verification_event_is_a_defect():
    record = base()
    record["events"] = [milestone(id="m-lone", status="verified")]
    assert "unverified_claim" in kinds(analyse(record))


def test_verified_status_with_a_verification_event_is_clean():
    record = base()
    record["events"] = [milestone(id="m", status="verified"),
                        verification(id="v", milestone_id="m")]
    assert "unverified_claim" not in kinds(analyse(record))


def test_pending_status_needs_no_evidence():
    record = base()
    record["events"] = [milestone(id="m", status="pending")]
    assert "unverified_claim" not in kinds(analyse(record))


def test_verification_pointing_at_an_unknown_milestone_is_a_defect():
    record = base()
    record["events"] = [milestone(id="m"), verification(id="v", milestone_id="nope")]
    assert "unknown_milestone" in kinds(analyse(record))


def test_verification_naming_a_later_milestone_is_a_defect():
    record = base()
    record["events"] = [verification(id="v", milestone_id="m"),
                        milestone(id="m")]
    assert "unknown_milestone" in kinds(analyse(record))


# --- LAW 8: verification not before the period -------------------------

def test_verification_before_period_start_is_a_defect():
    record = base()
    record["events"] = [milestone(id="m"),
                        verification(id="v", date="2024-01-14")]
    assert "verification_before_period" in kinds(analyse(record))


def test_verification_on_period_start_is_clean():
    record = base()
    record["events"] = [milestone(id="m"),
                        verification(id="v", date="2024-01-15")]
    assert "verification_before_period" not in kinds(analyse(record))


# --- LAW 9: retention (2 CFR 200.334) ----------------------------------

def test_retention_is_three_years_from_the_final_financial_report():
    envelope = analyse(base())
    assert envelope["retention"]["derived_until"] == "2029-04-24"
    assert envelope["retention"]["reference"] == "2 CFR 200.334"


def test_retention_shortfall_is_a_defect():
    record = base()
    record["retention"]["declared_until"] = "2028-01-01"
    envelope = analyse(record)
    assert "retention_shortfall" in kinds(envelope)
    detail = next(v["detail"] for v in envelope["violations"]
                  if v["kind"] == "retention_shortfall")
    assert "2029-04-24" in detail


def test_retention_declared_exactly_on_the_derived_date_is_clean():
    record = base()
    record["retention"]["declared_until"] = "2029-04-24"
    assert "retention_shortfall" not in kinds(analyse(record))


def test_later_declared_destruction_is_not_a_shortfall():
    record = base()
    record["retention"]["declared_until"] = "2031-01-01"
    assert "retention_shortfall" not in kinds(analyse(record))


def test_hold_suppresses_the_derived_destruction_date():
    record = base()
    record["retention"] = {"hold": True}
    envelope = analyse(record)
    assert envelope["retention"]["hold"] is True
    assert envelope["retention"]["derived_until"] is None
    assert envelope["retention"]["reference"] == "2 CFR 200.334(a)"


def test_declaring_a_destruction_date_during_a_hold_is_a_defect():
    record = base()
    record["retention"] = {"hold": True, "declared_until": "2031-01-01"}
    assert "retention_declared_during_hold" in kinds(analyse(record))


def test_missing_final_report_date_blocks_retention_derivation():
    record = base()
    del record["final_financial_report_submitted"]
    envelope = analyse(record)
    assert envelope["retention"]["derived_until"] is None
    assert "missing_final_report_date" in kinds(envelope)


def test_bad_declared_destruction_date_is_reported():
    record = base()
    record["retention"]["declared_until"] = "someday"
    assert "bad_date" in kinds(analyse(record))


def test_retention_from_a_leap_day_clamps_to_28_february():
    record = base()
    record["final_financial_report_submitted"] = "2024-02-29"
    record["retention"] = {}
    assert analyse(record)["retention"]["derived_until"] == "2027-02-28"


def test_plus_years_clamps_leap_day():
    assert gt.plus_years(date(2024, 2, 29), 3) == date(2027, 2, 28)
    assert gt.plus_years(date(2024, 2, 29), 1) == date(2025, 2, 28)
    assert gt.plus_years(date(2023, 3, 1), 3) == date(2026, 3, 1)


# --- LAW 10: no aria-label on <time> -----------------------------------

def test_no_time_element_carries_an_aria_label():
    page = parse(render(base()))
    assert page.times
    for entry in page.times:
        assert "aria-label" not in entry["attrs"]


def test_every_time_element_has_a_datetime_attribute():
    page = parse(render(base()))
    assert all(entry["datetime"] for entry in page.times)


# --- LAW 11: status is not colour only ---------------------------------

def test_every_timeline_item_states_its_status_in_words():
    record = base()
    page = parse(render(record))
    items = [a for tag, a in page.attrs if tag == "li" and "data-status" in a]
    assert len(items) == analyse(record)["n_placed"]
    for attrs in items:
        assert attrs["data-status"] in gt.STATUSES
    text = page.text
    for status in ("verified", "pending", "missing"):
        if any(a["data-status"] == status for a in items):
            assert status in text


def test_overdue_marker_is_spelled_in_words():
    page = parse(render(base()))
    overdue_items = [a for tag, a in page.attrs
                     if tag == "li" and a.get("data-overdue") == "true"]
    assert overdue_items
    assert "overdue" in page.text


def test_non_overdue_items_say_so_in_the_attribute():
    record = base()
    record["as_of"] = "2020-01-01"
    page = parse(render(record))
    flags = {a.get("data-overdue") for tag, a in page.attrs if tag == "li"}
    assert flags == {"false"}


# --- LAW 12: defects are visible ---------------------------------------

def test_violation_kinds_appear_in_the_rendered_page():
    record = base()
    record["events"] = [milestone(id="m-lone", status="verified")]
    page = parse(render(record))
    assert "unverified_claim" in page.text
    assert "Data defects" in page.text


def test_clean_record_says_so_in_the_page():
    page = parse(render(base()))
    assert "No data defects found." in page.text


def test_defect_count_in_the_page_matches_the_envelope():
    record = base()
    record["events"] = [milestone(id="m-lone", status="verified")]
    envelope = analyse(record)
    page = parse(render(record))
    assert f"{envelope['n_violations']} defect(s) found" in page.text


# --- LAW 13: unambiguous date text -------------------------------------

def test_visible_dates_are_day_month_year_not_numeric_slash():
    page = parse(render(base()))
    assert page.times
    for entry in page.times:
        assert "/" not in entry["text"]
        parts = entry["text"].split()
        assert len(parts) == 3
        assert parts[1] in gt.MONTHS


def test_visible_text_and_machine_value_describe_the_same_day():
    page = parse(render(base()))
    for entry in page.times:
        parsed = gt.parse_iso(entry["datetime"])
        assert parsed is not None
        assert entry["text"] == gt.spoken(parsed)


def test_spoken_dates():
    assert gt.spoken(date(2026, 3, 12)) == "12 March 2026"
    assert gt.spoken(date(2024, 1, 5)) == "5 January 2024"
    assert gt.spoken(date(1999, 12, 31)) == "31 December 1999"


def test_spoken_dates_sort_unambiguously_across_locales():
    """A numeric form would be read differently in the US and the EU."""
    page = parse(render(base()))
    for entry in page.times:
        month_name = entry["text"].split()[1]
        assert month_name not in ("03", "3")


# --- LAW 14: machine readable ------------------------------------------

def test_datetime_attribute_is_the_iso_day():
    page = parse(render(base()))
    assert all(gt.ISO_RE.match(entry["datetime"]) for entry in page.times)


def test_results_json_is_written_alongside_the_html(tmp_path):
    result = run_cli("--input", str(EXAMPLE), "--out-dir", str(tmp_path), "--quiet")
    assert result.returncode == 0, result.stderr
    envelope = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    assert envelope["n_placed"] == envelope["n_milestones"] + envelope["n_verifications"]
    assert envelope["derived_deadlines"]


# --- LAW 15: house laws ------------------------------------------------

def test_violations_are_sorted_by_kind_then_id():
    record = base()
    record["events"] = [
        milestone(id="m-z", date="nope"),
        milestone(id="m-a", status="verified"),
        milestone(id="m-b", date="also-nope"),
    ]
    keys = [(v["kind"], v["id"]) for v in analyse(record)["violations"]]
    assert keys == sorted(keys)


def test_duplicate_ids_are_flagged_and_the_second_is_not_placed():
    record = base()
    record["events"] = [milestone(id="dup"), milestone(id="dup", label="Second")]
    envelope = analyse(record)
    assert "duplicate_id" in kinds(envelope)
    assert envelope["n_milestones"] == 1


def test_empty_events_is_flagged():
    record = base()
    record["events"] = []
    envelope = analyse(record)
    assert "empty_input" in kinds(envelope)
    assert envelope["n_placed"] == 0


def test_timeline_is_chronological():
    envelope = gt.analyse(base())
    dates = [e["date"] for e in envelope["_timeline"]]
    assert dates == sorted(dates)


def test_missing_award_fields_are_flagged():
    record = base()
    del record["award"]["title"]
    assert "missing_award_field" in kinds(analyse(record))


def test_period_end_before_start_is_flagged():
    record = base()
    record["award"]["period_end"] = "2023-01-01"
    assert "period_end_before_start" in kinds(analyse(record))


def test_bad_status_is_flagged_and_falls_back_to_pending():
    record = base()
    record["events"] = [milestone(id="m", status="approved")]
    envelope = analyse(record)
    assert "bad_status" in kinds(envelope)
    assert envelope["status_counts"]["pending"] == 1


def test_unknown_kind_is_flagged_and_not_placed():
    record = base()
    record["events"] = [milestone(id="e", kind="rumour")]
    envelope = analyse(record)
    assert "bad_kind" in kinds(envelope)
    assert envelope["n_placed"] == 0


def test_event_without_an_id_is_flagged():
    record = base()
    record["events"] = [milestone(id="")]
    assert "bad_event" in kinds(analyse(record))


def test_event_without_a_label_is_flagged():
    record = base()
    record["events"] = [milestone(id="m", label="")]
    assert "bad_event" in kinds(analyse(record))


def test_non_object_event_is_flagged():
    record = base()
    record["events"] = ["not an object"]
    assert "bad_event" in kinds(analyse(record))


def test_non_object_award_is_an_input_error():
    record = base()
    record["award"] = "nope"
    with pytest.raises(gt.GrantInputError):
        analyse(record)


def test_non_list_events_is_an_input_error():
    record = base()
    record["events"] = {"id": "m"}
    with pytest.raises(gt.GrantInputError):
        analyse(record)


def test_non_object_top_level_is_an_input_error():
    with pytest.raises(gt.GrantInputError):
        analyse([1, 2, 3])


def test_status_counts_sum_to_the_milestone_count():
    record = base()
    envelope = analyse(record)
    assert sum(envelope["status_counts"].values()) == envelope["n_milestones"]


def test_status_counts_cover_the_full_vocabulary():
    envelope = analyse(base())
    assert set(envelope["status_counts"]) == set(gt.STATUSES)


# --- output hygiene ----------------------------------------------------

def test_envelope_input_is_the_basename_not_an_absolute_path(tmp_path):
    result = run_cli("--input", str(EXAMPLE), "--out-dir", str(tmp_path), "--quiet")
    assert result.returncode == 0, result.stderr
    envelope = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    assert envelope["input"] == "grant_timeline_example.json"
    assert not envelope["input"].startswith("/")


def test_envelope_is_byte_identical_regardless_of_input_location(tmp_path):
    """Relocatable: the same record at two paths yields the same envelope."""
    copy_path = tmp_path / "elsewhere.json"
    copy_path.write_text(EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    first, second = tmp_path / "a", tmp_path / "b"
    for src, out in ((EXAMPLE, first), (copy_path, second)):
        assert run_cli("--input", str(src), "--out-dir", str(out),
                       "--quiet").returncode == 0
    a = json.loads((first / "results.json").read_text(encoding="utf-8"))
    b = json.loads((second / "results.json").read_text(encoding="utf-8"))
    a.pop("input"), b.pop("input")
    assert a == b


def test_status_dot_rules_out_specify_the_base_dot_rule():
    """Wave-97 defect class: a rule that parses but loses to specificity.

    The base dot selector ``ol.timeline>li::before`` has specificity (0,1,3).
    A bare ``li[data-status=verified]::before`` is (0,1,2) and therefore never
    applies, so every dot renders the same colour while the CSS still reads as
    though statuses are distinguished. Every status/overdue dot rule must
    start with the qualified prefix.
    """
    css = gt.CSS
    for selector in ("data-status=verified", "data-status=missing",
                     "data-overdue=true"):
        assert f"ol.timeline>li[{selector}]" in css, selector


def test_overdue_dot_rule_is_declared_after_the_status_rules():
    """An overdue item is also pending, so overdue must win the tie."""
    css = gt.CSS
    assert css.index("data-overdue=true") > css.index("data-status=verified")


def test_print_block_also_qualifies_the_dot_rules():
    print_block = gt.CSS.split("@media print", 1)[1]
    for selector in ("data-status=verified", "data-status=missing",
                     "data-overdue=true"):
        assert f"ol.timeline>li[{selector}]" in print_block, selector


def test_no_unqualified_li_dot_rule_survives():
    """Guard against reintroducing the dead rule anywhere in the stylesheet."""
    css = gt.CSS
    for bad in ("\nli[data-status=", "\nli[data-overdue=", " li[data-status=",
                " li[data-overdue="):
        assert bad not in css, bad


def test_output_carries_no_external_reference(tmp_path):
    run_cli("--input", str(EXAMPLE), "--out-dir", str(tmp_path), "--quiet")
    html_text = (tmp_path / "timeline.html").read_text(encoding="utf-8")
    for banned in ("http://", "https://", "/home/", "<script", "<link",
                   "<img", "src=", "@import", "url("):
        assert banned not in html_text, banned


def test_envelope_carries_no_external_reference(tmp_path):
    run_cli("--input", str(EXAMPLE), "--out-dir", str(tmp_path), "--quiet")
    text = (tmp_path / "results.json").read_text(encoding="utf-8")
    for banned in ("http://", "https://", "/home/"):
        assert banned not in text, banned


def test_page_declares_a_language_and_a_title():
    page = parse(render(base()))
    assert any(tag == "html" and a.get("lang") == "en" for tag, a in page.attrs)
    assert "html" in page.tags and "title" in page.tags


def test_tables_carry_a_caption_and_scoped_headers():
    page = parse(render(base()))
    assert "caption" in page.tags
    scopes = {a.get("scope") for tag, a in page.attrs if tag == "th"}
    assert scopes == {"row", "col"}


def test_html_is_escaped_not_injected():
    record = base()
    record["events"] = [milestone(id="m", label="<script>alert(1)</script>")]
    page_text = render(record)
    assert "<script>alert(1)</script>" not in page_text
    assert "&lt;script&gt;" in page_text


def test_print_stylesheet_inverts_to_ink_safe_colours():
    page_text = render(base())
    assert "@media print" in page_text
    print_block = page_text.split("@media print", 1)[1]
    assert "#fff" in print_block and "#000" in print_block


# --- cli contract ------------------------------------------------------

def test_clean_input_exits_zero(tmp_path):
    assert run_cli("--input", str(EXAMPLE), "--out-dir", str(tmp_path),
                   "--quiet").returncode == 0


def test_defective_input_exits_two_and_still_writes_both_artefacts(tmp_path):
    record = base()
    record["events"] = [milestone(id="m-lone", status="verified")]
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(record), encoding="utf-8")
    out = tmp_path / "out"
    result = run_cli("--input", str(bad), "--out-dir", str(out), "--quiet")
    assert result.returncode == 2
    assert (out / "timeline.html").exists()
    assert (out / "results.json").exists()


def test_missing_input_file_exits_one(tmp_path):
    result = run_cli("--input", str(tmp_path / "absent.json"),
                     "--out-dir", str(tmp_path))
    assert result.returncode == 1
    assert "absent.json" in result.stderr


def test_malformed_json_exits_one(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    result = run_cli("--input", str(bad), "--out-dir", str(tmp_path))
    assert result.returncode == 1


def test_structurally_wrong_record_exits_one(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"award": {}, "events": "nope"}), encoding="utf-8")
    result = run_cli("--input", str(bad), "--out-dir", str(tmp_path))
    assert result.returncode == 1


def test_summary_line_reports_the_census(tmp_path):
    result = run_cli("--input", str(EXAMPLE), "--out-dir", str(tmp_path))
    assert result.returncode == 0, result.stderr
    assert "milestone(s)" in result.stdout
    assert "verification(s)" in result.stdout
    assert "defect(s)" in result.stdout


def test_quiet_suppresses_the_summary(tmp_path):
    result = run_cli("--input", str(EXAMPLE), "--out-dir", str(tmp_path), "--quiet")
    assert result.stdout.strip() == ""


def test_shipped_example_is_clean():
    assert analyse(base())["n_violations"] == 0


def test_shipped_example_exercises_every_capped_type():
    types = {row["milestone_type"] for row in analyse(base())["derived_deadlines"]}
    assert types == {"report", "liquidation", "agency_closeout"}


def test_shipped_example_has_an_overdue_item_to_render():
    assert analyse(base())["n_overdue"] == 1
