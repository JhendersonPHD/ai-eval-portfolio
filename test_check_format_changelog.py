"""FT5 W366 — pins P1-P17 for tools/format_changelog.py (JSONL -> MD)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

TOOLS_DIR = Path(__file__).resolve().parent / "tools"
REPO_ROOT = TOOLS_DIR.parent
FIXTURE = TOOLS_DIR / "format_changelog_example.jsonl"


def _load():
    spec = importlib.util.spec_from_file_location(
        "format_changelog", TOOLS_DIR / "format_changelog.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fc = _load()

DUP_TITLE = "Rooftop confetti launcher telemetry dashboard"


def _rec(date="2026-11-04", kind="feature", title="Launch telemetry dashboard",
         body="Live telemetry in one view.", project="case-studies"):
    return {"date": date, "kind": kind, "title": title, "body": body,
            "project": project}


def _jsonl(*records):
    return "\n".join(json.dumps(r) for r in records) + "\n"


def test_p1_clean_records_rc0_census_exact():
    text = _jsonl(_rec(), _rec(date="2026-11-20", kind="fix",
                               title="OG dims backfilled",
                               body="All images 1200x630."))
    res = fc.check(text)
    assert res["rc"] == 0
    assert res["census"] == {
        "records_total": 2, "records_valid": 2, "records_thin": 0,
        "months": 1, "feature": 1, "video": 0, "study": 0, "fix": 1,
        "infra": 0,
    }
    assert res["findings"] == []
    assert res["advisories"] == []
    md = fc.render_md(res, "x.jsonl")
    assert "## November 2026 (2)" in md
    assert ("- **Feature** — Launch telemetry dashboard: "
            "Live telemetry in one view.") in md
    assert "- **Fix** — OG dims backfilled: All images 1200x630." in md


def test_p2_record_missing_date():
    res = fc.check(_jsonl({"kind": "feature", "title": "X", "body": "Y"}))
    assert res["by_law"] == {"record_missing_date": 1, "changelog_empty": 1}
    f = res["findings"][1]
    assert (f["law"], f["line"], f["stat"]) == ("record_missing_date", 1, "")
    assert res["rc"] == 1


def test_p3_record_bad_date():
    res = fc.check(_jsonl(_rec(date="11/04/2026")))
    assert res["by_law"] == {"record_bad_date": 1, "changelog_empty": 1}
    f = res["findings"][1]
    assert (f["law"], f["line"], f["stat"]) == ("record_bad_date", 1,
                                                "11/04/2026")


def test_p4_record_missing_title():
    res = fc.check(_jsonl({"date": "2026-11-04", "kind": "feature",
                           "body": "Y"}))
    assert res["by_law"] == {"record_missing_title": 1, "changelog_empty": 1}
    assert res["findings"][1]["law"] == "record_missing_title"
    assert res["findings"][1]["line"] == 1


def test_p5_record_oversized_title():
    t = "t" * 81
    res = fc.check(_jsonl(_rec(title=t)))
    assert res["by_law"] == {"record_oversized_title": 1}
    f = res["findings"][0]
    assert (f["law"], f["line"], f["stat"]) == ("record_oversized_title", 1, t)
    assert "81" in f["detail"]


def test_p6_record_oversized_body():
    b = "b" * 201
    res = fc.check(_jsonl(_rec(body=b)))
    assert res["by_law"] == {"record_oversized_body": 1}
    f = res["findings"][0]
    assert (f["law"], f["line"], f["stat"]) == ("record_oversized_body", 1, b)
    assert "201" in f["detail"]


def test_p7_record_bad_kind():
    res = fc.check(_jsonl(_rec(kind="chore")))
    assert res["by_law"] == {"record_bad_kind": 1, "changelog_empty": 1}
    f = res["findings"][1]
    assert (f["law"], f["line"], f["stat"]) == ("record_bad_kind", 1, "chore")
    assert "chore" in f["detail"]


def test_p8_record_missing_kind():
    res = fc.check(_jsonl({"date": "2026-11-04", "title": "X", "body": "Y"}))
    assert res["by_law"] == {"record_missing_kind": 1, "changelog_empty": 1}
    assert res["findings"][1]["law"] == "record_missing_kind"
    assert res["findings"][1]["line"] == 1


def test_p9_record_json_invalid():
    text = _jsonl(_rec()) + "{oops\n"
    res = fc.check(text)
    assert res["by_law"] == {"record_json_invalid": 1}
    f = res["findings"][0]
    assert (f["law"], f["line"], f["stat"]) == ("record_json_invalid", 2,
                                                "{oops")
    assert res["census"]["records_total"] == 1
    assert res["census"]["records_valid"] == 1
    assert res["rc"] == 1


def test_p10_changelog_empty():
    res = fc.check("")
    assert res["by_law"] == {"changelog_empty": 1}
    f = res["findings"][0]
    assert (f["law"], f["line"], f["stat"]) == ("changelog_empty", 1, "")
    assert res["census"] == {
        "records_total": 0, "records_valid": 0, "records_thin": 0,
        "months": 0, "feature": 0, "video": 0, "study": 0, "fix": 0,
        "infra": 0,
    }
    assert res["rc"] == 1


def test_p11_months_descending():
    text = _jsonl(
        _rec(date="2026-12-01", title="December milestone"),
        _rec(date="2026-11-15", kind="fix", title="November fix"),
    )
    res = fc.check(text)
    assert res["census"]["months"] == 2
    md = fc.render_md(res, "x.jsonl")
    assert md.index("December 2026") < md.index("November 2026")


def test_p12_kind_order_within_month():
    text = _jsonl(
        _rec(date="2026-11-10", kind="fix", title="Fix first in input"),
        _rec(date="2026-11-10", kind="feature",
             title="Feature second in input"),
    )
    res = fc.check(text)
    md = fc.render_md(res, "x.jsonl")
    assert md.index("**Feature**") < md.index("**Fix**")


def test_p13_record_thin_advisory():
    res = fc.check(_jsonl(_rec(body="")))
    assert res["rc"] == 0
    assert res["by_code"] == {"record_thin": 1}
    a = res["advisories"][0]
    assert (a["law"], a["line"], a["stat"]) == ("record_thin", 1, "")
    assert res["census"]["records_thin"] == 1
    assert res["census"]["records_valid"] == 1


def test_p14_thin_not_fired_on_clean():
    res = fc.check(_jsonl(_rec()))
    assert res["advisories"] == []
    assert res["by_code"] == {}


def test_p15_record_duplicate():
    r = _rec(title=DUP_TITLE)
    text = _jsonl(r, dict(r))
    res = fc.check(text)
    assert res["by_law"] == {"record_duplicate": 1}
    f = res["findings"][0]
    assert (f["law"], f["line"], f["stat"]) == ("record_duplicate", 2,
                                                DUP_TITLE)
    assert res["census"]["records_total"] == 2
    assert res["census"]["records_valid"] == 2
    assert res["census"]["feature"] == 1
    md = fc.render_md(res, "x.jsonl")
    assert md.count("**Feature** — %s" % DUP_TITLE) == 1


def test_p16_fixture_e2e_exact():
    text = FIXTURE.read_text(encoding="utf-8")
    res = fc.check(text)
    assert res["schema"] == "l3-portfolio/changelog/v1"
    assert res["by_law"] == {
        "record_bad_date": 1, "record_duplicate": 1,
        "record_json_invalid": 1,
    }
    assert res["census"] == {
        "records_total": 5, "records_valid": 4, "records_thin": 1,
        "months": 2, "feature": 1, "video": 0, "study": 1, "fix": 1,
        "infra": 0,
    }
    triples = [(f["law"], f["line"], f["stat"]) for f in res["findings"]]
    assert triples == [
        ("record_bad_date", 4, "11/28/2026"),
        ("record_duplicate", 3, DUP_TITLE),
        ("record_json_invalid", 6, "{oops"),
    ]
    adv = [(a["law"], a["line"], a["stat"]) for a in res["advisories"]]
    assert adv == [("record_thin", 5, "")]
    assert res["rc"] == 1
    md = fc.render_md(res, "format_changelog_example.jsonl")
    assert "Verdict: 3 finding(s), 1 advisory(ies) - rc 1" in md
    assert "records_total=5" in md
    assert "## November 2026 (2)" in md
    assert "## December 2026 (1)" in md
    assert md.index("December 2026") < md.index("November 2026")


def test_p17_main_rc2_and_json_and_md(capsys):
    assert fc.main([str(REPO_ROOT / "no-such-file.jsonl")]) == 2
    err = capsys.readouterr().err
    assert "format_changelog" in err
    assert fc.main([str(FIXTURE), "--json", "--quiet"]) == 1
    text = FIXTURE.read_text(encoding="utf-8")
    md = fc.render_md(fc.check(text), "format_changelog_example.jsonl")
    assert "Verdict: 3 finding(s), 1 advisory(ies) - rc 1" in md
    assert "records_total=5" in md