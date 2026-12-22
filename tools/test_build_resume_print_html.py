#!/usr/bin/env python3
"""Targeted pins for build_resume_print_html.py (wave 325).

One fixture-driven suite: law-by-law coverage of the 14 print-CV laws,
plus CLI rc laws, byte parity, determinism, and dogfood parity against
runs/resume-print/cv.html.
"""
import contextlib
import hashlib
import io
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import build_resume_print_html as mod  # noqa: E402

FIXTURE = HERE / "resume_print_example.json"
DOGFOOD = HERE.parent / "runs" / "resume-print" / "cv.html"


def clean_profile(**overrides):
    profile = {
        "schema": mod.SPEC_SCHEMA,
        "name": "Alexandra Rivera",
        "headline": "Senior Data Engineer",
        "contacts": {
            "email": "alex.rivera@example.com",
            "phone": "+1-555-0134",
            "location": "Remote (UTC-7)",
            "url": "https://examplerivera.example.com",
        },
        "summary": "Data engineer with nine years of eval harnesses.",
        "experience": [
            {"role": "Senior Data Engineer", "org": "Northwind Analytics",
             "start": "2021-04",
             "bullets": ["Built the eval platform.", "Cut CI to 9 minutes."]},
            {"role": "Data Engineer", "org": "Contoso Labs",
             "start": "2017-08", "end": "2021-03",
             "bullets": ["Migrated 38 batch jobs."]},
        ],
        "education": [
            {"school": "University of Contoso",
             "credential": "M.Sc. Computer Science",
             "start": "2013", "end": "2015"},
        ],
        "skills": [
            {"name": "Languages", "items": ["Python", "SQL"]},
        ],
    }
    profile.update(overrides)
    return profile


def run_main(args, stdin_text=None):
    out, err = io.StringIO(), io.StringIO()
    old_stdin = sys.stdin
    if stdin_text is not None:
        sys.stdin = io.StringIO(stdin_text)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = mod.main(args)
    finally:
        sys.stdin = old_stdin
    return rc, out.getvalue(), err.getvalue()


def write_profile(tmp_path, profile, name="profile.json"):
    path = tmp_path / name
    path.write_text(json.dumps(profile), encoding="utf-8")
    return str(path)


def fixture_profile():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def fixture_html():
    return mod.render(fixture_profile())["html"]


# ---------------------------------------------------------------- law 1
@pytest.mark.parametrize("bad", [
    {"schema": "wrong/v1"},
    {"schema": None},
    {"schema": "l3-portfolio/resume-print-html/v2"},
])
def test_schema_law(bad):
    profile = clean_profile()
    profile.update(bad)
    payload = mod.render(profile)
    assert payload["counts"]["schema_ok"] is False
    assert payload["findings"] == ["bad_schema"]
    assert payload["html"] == ""


def test_schema_rc2_via_cli(tmp_path):
    path = write_profile(tmp_path, clean_profile(schema="nope/v1"))
    rc, _, _ = run_main([path])
    assert rc == 2


def test_schema_unparseable_rc2(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    rc, _, _ = run_main([str(path)])
    assert rc == 2


def test_schema_missing_file_rc2():
    rc, _, err = run_main(["/nonexistent/profile.json"])
    assert rc == 2
    assert "unreadable" in err


def test_schema_non_dict_profile():
    payload = mod.render(["not", "a", "dict"])
    assert payload["counts"]["schema_ok"] is False


# ---------------------------------------------------------------- law 2
@pytest.mark.parametrize("bad_name", ["", "   ", "x" * 121, 42, None, True])
def test_name_law(bad_name):
    payload = mod.render(clean_profile(name=bad_name))
    assert "bad_name" in payload["findings"]


def test_name_120_ok():
    payload = mod.render(clean_profile(name="x" * 120))
    assert payload["counts"]["violations"] == 0


def test_name_in_title_and_h1():
    html_text = fixture_html()
    assert "<title>Alexandra Rivera - CV</title>" in html_text
    assert "<h1>Alexandra Rivera</h1>" in html_text


@pytest.mark.parametrize("bad_headline", ["", "   ", "x" * 161, 7])
def test_headline_law(bad_headline):
    payload = mod.render(clean_profile(headline=bad_headline))
    assert "bad_headline" in payload["findings"]


def test_headline_ok_and_omitted_when_absent():
    assert mod.render(clean_profile(headline="x" * 160))["counts"]["violations"] == 0
    profile = clean_profile()
    del profile["headline"]
    payload = mod.render(profile)
    assert payload["counts"]["violations"] == 0
    assert '<p class="headline">' not in payload["html"]


# ---------------------------------------------------------------- law 3
@pytest.mark.parametrize("key", ["email", "phone", "location", "url"])
def test_contact_keys_accepted(key):
    payload = mod.render(clean_profile())
    assert payload["counts"]["violations"] == 0


def test_unknown_contact_key():
    profile = clean_profile()
    profile["contacts"]["github"] = "https://github.com/example"
    payload = mod.render(profile)
    assert "bad_contact_key" in payload["findings"]


@pytest.mark.parametrize("email", ["no-at-sign", "a@b", "a b@c.com", 5, ""])
def test_email_law(email):
    payload = mod.render(clean_profile(contacts={"email": email}))
    assert "bad_email" in payload["findings"] or "bad_contact_value" in payload["findings"]


def test_email_ok():
    payload = mod.render(clean_profile(contacts={"email": "a.b+c@sub.example.co.uk"}))
    assert payload["counts"]["violations"] == 0


@pytest.mark.parametrize("url", ["ftp://x.example.com", "example.com", "/local", 3])
def test_url_law(url):
    payload = mod.render(clean_profile(contacts={"url": url}))
    assert "bad_url" in payload["findings"] or "bad_contact_value" in payload["findings"]


def test_url_ok_and_anchor():
    payload = mod.render(clean_profile(
        contacts={"url": "https://examplerivera.example.com/cv"}))
    assert payload["counts"]["violations"] == 0
    assert '<a href="https://examplerivera.example.com/cv">' in payload["html"]


def test_contacts_non_dict():
    payload = mod.render(clean_profile(contacts=["email"]))
    assert "bad_contacts" in payload["findings"]


def test_no_contacts_warning_does_not_move_rc():
    profile = clean_profile(contacts={})
    payload = mod.render(profile)
    assert payload["warnings"] == ["no_contacts"]
    assert payload["counts"]["violations"] == 0
    rc, _, _ = run_main(["-"], stdin_text=json.dumps(profile))
    assert rc == 0


def test_contacts_fixed_key_order():
    html_text = fixture_html()
    i_email = html_text.index("alex.rivera@example.com")
    i_phone = html_text.index("+1-555-0134")
    i_loc = html_text.index("Remote (UTC-7)")
    i_url = html_text.index("https://examplerivera.example.com")
    assert i_email < i_phone < i_loc < i_url


# ---------------------------------------------------------------- law 4
def test_experience_not_list():
    payload = mod.render(clean_profile(experience="nope"))
    assert "bad_experience" in payload["findings"]


def test_experience_empty():
    payload = mod.render(clean_profile(experience=[]))
    assert "bad_experience_empty" in payload["findings"]


def test_experience_too_many():
    entries = [{"role": "R", "org": "O", "start": "2020"}] * 21
    payload = mod.render(clean_profile(experience=entries))
    assert "bad_experience_count" in payload["findings"]


@pytest.mark.parametrize("field,bad", [
    ("role", ""), ("role", "x" * 161), ("role", None),
    ("org", "  "), ("org", 9),
])
def test_experience_text_laws(field, bad):
    entry = {"role": "Data Engineer", "org": "Contoso", "start": "2020"}
    entry[field] = bad
    payload = mod.render(clean_profile(experience=[entry]))
    assert "bad_role" in payload["findings"] or "bad_org" in payload["findings"]


@pytest.mark.parametrize("date", ["20-06", "2020-13", "2020-00", "June", 2020, ""])
def test_experience_date_laws(date):
    entry = {"role": "R", "org": "O", "start": date, "end": "2024"}
    payload = mod.render(clean_profile(experience=[entry]))
    assert "bad_date" in payload["findings"] or "bad_month" in payload["findings"]


def test_experience_dates_ok():
    entry = {"role": "R", "org": "O", "start": "2020", "end": "2024-06"}
    payload = mod.render(clean_profile(experience=[entry]))
    assert payload["counts"]["violations"] == 0


def test_experience_bad_range():
    entry = {"role": "R", "org": "O", "start": "2021-05", "end": "2020-12"}
    payload = mod.render(clean_profile(experience=[entry]))
    assert "bad_range" in payload["findings"]


def test_experience_missing_end_renders_present():
    entry = {"role": "R", "org": "O", "start": "2021-05"}
    payload = mod.render(clean_profile(experience=[entry]))
    assert "&ndash; present</p>" in payload["html"]


def test_experience_bullet_laws():
    entry = {"role": "R", "org": "O", "start": "2020",
             "bullets": ["ok"] * 13}
    payload = mod.render(clean_profile(experience=[entry]))
    assert "bad_bullets_count" in payload["findings"]
    entry2 = {"role": "R", "org": "O", "start": "2020",
              "bullets": ["x" * 301, "", None]}
    payload2 = mod.render(clean_profile(experience=[entry2]))
    assert "bad_bullet" in payload2["findings"]
    entry3 = {"role": "R", "org": "O", "start": "2020", "bullets": "str"}
    payload3 = mod.render(clean_profile(experience=[entry3]))
    assert "bad_bullets" in payload3["findings"]


def test_excluded_entry_recorded_and_absent():
    good = {"role": "Good", "org": "G", "start": "2020"}
    bad = {"role": "", "org": "B", "start": "2021"}
    payload = mod.render(clean_profile(experience=[good, bad]))
    assert payload["counts"]["entries_excluded"] == 1
    rec = [e for e in payload["entries"]
           if e["section"] == "experience" and e["index"] == 1][0]
    assert rec["emitted"] is False
    assert rec["codes"] == ["bad_role"]
    assert "<h3>Good</h3>" in payload["html"]
    assert "<h3></h3>" not in payload["html"]


def test_experience_article_markup():
    html_text = mod.render(clean_profile())["html"]
    assert '<article class="entry">' in html_text
    assert "<h3>Senior Data Engineer</h3>" in html_text
    assert '<time datetime="2021-04">2021-04</time>' in html_text
    assert '<ul class="bullets">' in html_text
    assert "<li>Built the eval platform.</li>" in html_text


def test_non_dict_entry():
    payload = mod.render(clean_profile(experience=["nope"]))
    assert "bad_entry" in payload["findings"]


# ---------------------------------------------------------------- law 5
def test_education_optional_and_omitted():
    profile = clean_profile()
    del profile["education"]
    payload = mod.render(profile)
    assert payload["counts"]["violations"] == 0
    assert 'id="education"' not in payload["html"]


def test_education_count_and_text_laws():
    entries = [{"school": "S", "credential": "C"}] * 11
    payload = mod.render(clean_profile(education=entries))
    assert "bad_education_count" in payload["findings"]
    entry = {"school": "", "credential": 5, "start": "2020-13"}
    payload2 = mod.render(clean_profile(education=[entry]))
    assert {"bad_school", "bad_credential", "bad_month"} <= set(payload2["findings"])


def test_education_not_list():
    payload = mod.render(clean_profile(education={}))
    assert "bad_education" in payload["findings"]


def test_education_article():
    html_text = fixture_html()
    assert "<h3>M.Sc. Computer Science</h3>" in html_text
    assert "University of Contoso" in html_text


# ---------------------------------------------------------------- law 6
def test_skills_optional_and_omitted():
    profile = clean_profile()
    del profile["skills"]
    payload = mod.render(profile)
    assert payload["counts"]["violations"] == 0
    assert 'id="skills"' not in payload["html"]


def test_skills_laws():
    groups = [{"name": "G", "items": ["i"]}] * 21
    payload = mod.render(clean_profile(skills=groups))
    assert "bad_skills_count" in payload["findings"]
    bad_group = {"name": "", "items": []}
    payload2 = mod.render(clean_profile(skills=[bad_group]))
    assert {"bad_skill_name", "bad_skill_items"} <= set(payload2["findings"])
    long_items = {"name": "G", "items": ["x" * 81]}
    payload3 = mod.render(clean_profile(skills=[long_items]))
    assert "bad_skill_item" in payload3["findings"]
    many = {"name": "G", "items": ["i"] * 25}
    payload4 = mod.render(clean_profile(skills=[many]))
    assert "bad_skill_items_count" in payload4["findings"]
    payload5 = mod.render(clean_profile(skills="nope"))
    assert "bad_skills" in payload5["findings"]


def test_skills_markup():
    html_text = mod.render(clean_profile())["html"]
    assert '<article class="skill-group">' in html_text
    assert "<h3>Languages</h3>" in html_text
    assert '<ul class="skills"><li>Python</li><li>SQL</li></ul>' in html_text


# ---------------------------------------------------------------- law 7
def test_summary_law():
    payload = mod.render(clean_profile(summary="x" * 1201))
    assert "bad_summary" in payload["findings"]
    payload2 = mod.render(clean_profile(summary=5))
    assert "bad_summary" in payload2["findings"]


def test_summary_empty_omits_section():
    payload = mod.render(clean_profile(summary=""))
    assert payload["counts"]["violations"] == 0
    assert 'id="summary"' not in payload["html"]


def test_summary_markup():
    html_text = fixture_html()
    assert '<section id="summary">' in html_text
    assert "<h2>Summary</h2>" in html_text


# ---------------------------------------------------------------- law 8
def test_escape_amp_first():
    profile = clean_profile(name='A & B <c> "Q" \'s\'')
    payload = mod.render(profile)
    html_text = payload["html"]
    assert "&amp;" in html_text
    assert "<h1>A &amp; B &lt;c&gt; &quot;Q&quot; &#x27;s&#x27;</h1>" in html_text


def test_escape_bullet_script_text():
    entry = {"role": "R", "org": "O", "start": "2020",
             "bullets": ["<script>alert(1)</script> & more"]}
    payload = mod.render(clean_profile(experience=[entry]))
    assert "&lt;script&gt;alert(1)&lt;/script&gt; &amp; more" in payload["html"]


def test_escape_url_attribute():
    payload = mod.render(clean_profile(
        contacts={"url": 'https://x.example.com/a"b'}))
    assert 'href="https://x.example.com/a&quot;b"' in payload["html"]


# ---------------------------------------------------------------- law 9
def test_skeleton():
    html_text = fixture_html()
    assert html_text.startswith("<!DOCTYPE html>\n")
    assert '<html lang="en">' in html_text
    assert '<meta charset="utf-8">' in html_text
    assert "<main" in html_text and "<header>" in html_text
    assert "<h1>" in html_text and "<h2>" in html_text and "<h3>" in html_text
    assert "<article" in html_text and "<time" in html_text
    assert html_text.rstrip().endswith("</html>")
    assert html_text.count("<style>") == 1


# ---------------------------------------------------------------- law 10
def test_print_css():
    html_text = fixture_html()
    assert "@page { size: A4; margin: 18mm 16mm; }" in html_text
    assert "@media print {" in html_text
    assert "break-inside: avoid" in html_text
    assert "break-after: avoid" in html_text
    assert "ui-serif" in html_text


# ---------------------------------------------------------------- law 11
def test_zero_cdn():
    html_text = fixture_html()
    assert "<script" not in html_text
    assert "<link" not in html_text
    assert "<img" not in html_text
    assert "@import" not in html_text
    assert "url(" not in html_text


# ---------------------------------------------------------------- law 12
def test_section_order():
    html_text = fixture_html()
    i_sum = html_text.index('id="summary"')
    i_exp = html_text.index('id="experience"')
    i_edu = html_text.index('id="education"')
    i_skills = html_text.index('id="skills"')
    assert i_sum < i_exp < i_edu < i_skills


def test_empty_sections_omitted():
    profile = clean_profile(experience=[{"role": "R", "org": "O", "start": "2020"}])
    del profile["education"]
    del profile["skills"]
    html_text = mod.render(profile)["html"]
    assert 'id="experience"' in html_text
    assert 'id="education"' not in html_text
    assert 'id="skills"' not in html_text


# ---------------------------------------------------------------- law 13
def test_rc_laws(tmp_path):
    clean = write_profile(tmp_path, clean_profile(), name="clean.json")
    assert run_main([clean])[0] == 0
    dirty = clean_profile()
    dirty["name"] = ""
    rc, _, _ = run_main([write_profile(tmp_path, dirty, name="dirty.json")])
    assert rc == 1
    bad = write_profile(tmp_path, clean_profile(schema="x/y"), name="bad.json")
    assert run_main([bad])[0] == 2


# ---------------------------------------------------------------- law 14
def test_out_byte_parity(tmp_path):
    path = write_profile(tmp_path, clean_profile())
    out = tmp_path / "deep" / "cv.html"
    rc, stdout, _ = run_main([path, "--out", str(out)])
    assert rc == 0
    assert out.read_text(encoding="utf-8") == stdout


def test_stdin_mode():
    rc, stdout, _ = run_main(["-", "--format", "json"],
                             stdin_text=json.dumps(clean_profile()))
    assert rc == 0
    payload = json.loads(stdout)
    assert payload["schema"] == mod.PAYLOAD_SCHEMA


def test_json_payload_counts():
    payload = mod.render(fixture_profile())
    counts = payload["counts"]
    assert counts["entries_total"] == counts["entries_emitted"] + counts["entries_excluded"]
    assert counts["entries_emitted"] == 9  # 3 exp + 2 edu + 4 skill groups
    assert counts["violations"] == 0
    assert counts["warnings"] == 0


# ---------------------------------------------------------------- determinism
def test_determinism_identical_bytes():
    a = mod.render(fixture_profile())["html"]
    b = mod.render(fixture_profile())["html"]
    assert a == b
    assert hashlib.sha256(a.encode()).hexdigest() == \
        hashlib.sha256(b.encode()).hexdigest()


# ---------------------------------------------------------------- fixture
def test_fixture_is_clean():
    payload = mod.render(fixture_profile())
    assert payload["counts"]["violations"] == 0
    assert payload["counts"]["warnings"] == 0
    assert payload["counts"]["entries_excluded"] == 0


def test_fixture_dogfood_matches_render():
    assert DOGFOOD.read_text(encoding="utf-8") == fixture_html()
