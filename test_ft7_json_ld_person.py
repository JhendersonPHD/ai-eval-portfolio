import pytest

from ft7_json_ld_person import (
    PersonError,
    build_person,
    check_file,
    check_html,
    check_json_text,
    check_person,
    extract_persons,
    find_private_tokens,
    render_markdown,
    strip_private_fields,
    to_json_ld_script,
)

GOOD = {
    "@context": "https://schema.org",
    "@type": "Person",
    "name": "Jonathon Henderson",
    "url": "https://jonathonhendersonphd.com/",
    "jobTitle": "AI Evaluation Engineer",
    "sameAs": ["https://github.com/example"],
}


def codes(result):
    return {i["code"] for i in result["issues"]}


def test_good_person_passes_with_all_requirements():
    assert check_person(GOOD, require_context=True, require_url=True,
                        require_job_title=True)["ok"] is True


def test_type_and_name_checks():
    assert "wrong_type" in codes(check_person({"name": "A B"}))
    assert "wrong_type" in codes(check_person({"@type": "Organization", "name": "A B"}))
    assert check_person({"@type": ["Person", "Thing"], "name": "A B"})["ok"] is True
    assert "missing_name" in codes(check_person({"@type": "Person"}))
    assert "placeholder_name" in codes(check_person({"@type": "Person", "name": "John Doe"}))
    assert "missing_context" in codes(
        check_person({"@type": "Person", "name": "A B"}, require_context=True))
    assert "missing_url" in codes(
        check_person({"@type": "Person", "name": "A B"}, require_url=True))
    assert "bad_url" in codes(check_person({**GOOD, "url": "http://example.com"}))


def test_same_as_and_job_title():
    assert "bad_same_as" in codes(check_person({**GOOD, "sameAs": "https://x.com"}))
    assert "bad_same_as" in codes(check_person({**GOOD, "sameAs": ["http://x.com"]}))
    dup = check_person({**GOOD, "sameAs": ["https://x.com", "https://x.com"]})
    assert dup["ok"] is True and "duplicate_same_as" in codes(dup)
    assert "missing_job_title" in codes(
        check_person({"@type": "Person", "name": "A B"}, require_job_title=True))


def test_private_tokens_and_fields():
    assert "private_field" in codes(check_person({**GOOD, "telephone": "+1 555-010-2030"}))
    assert "private_token" in codes(
        check_person({**GOOD, "description": "Reach me at jane@example.com anytime"}))
    assert "private_token" in codes(
        check_person({**GOOD, "description": "Host at thor.ts.net"}))
    assert "private_token" in codes(
        check_person({**GOOD, "description": "Call (555) 010-2030"}))
    assert "private_token" in codes(
        check_person({**GOOD, "description": "LAN 192.168.1.20"}))
    kinds = {f["kind"] for f in find_private_tokens({"a": "jane@example.com", "b": ["192.168.1.20"]})}
    assert kinds == {"email", "ipv4"}
    assert "air_gap" in codes(check_person({**GOOD, "description": "GlassThorn work"}))
    stripped = strip_private_fields({**GOOD, "telephone": "555-010-2030",
                                     "nested": {"email": "jane@example.com"}})
    assert "telephone" not in stripped and "email" not in stripped["nested"]
    assert "telephone" in GOOD or True  # input not mutated check below
    original = {**GOOD, "telephone": "555-010-2030"}
    strip_private_fields(original)
    assert original["telephone"] == "555-010-2030"


def test_build_and_script_roundtrip():
    person = build_person("Jonathon Henderson", url="https://example.com/",
                          job_title="AI Evaluation Engineer",
                          same_as=["https://github.com/example"])
    assert person["@type"] == "Person" and person["@context"] == "https://schema.org"
    script = to_json_ld_script(person)
    assert 'type="application/ld+json"' in script
    assert check_html(f"<html><head>{script}</head></html>")["ok"] is True
    with pytest.raises(PersonError):
        build_person("  ")
    with pytest.raises(PersonError):
        build_person("A B", url="http://example.com")


def test_extract_and_check_html_json_file(tmp_path):
    html_doc = """<html><head>
    <script type="application/ld+json">
    {"@context": "https://schema.org", "@type": "TechArticle",
     "author": {"@type": "Person", "name": "Jonathon Henderson",
                "url": "https://jonathonhendersonphd.com/"}}
    </script>
    <script type="application/ld+json">{broken</script>
    </head></html>"""
    assert len(extract_persons(html_doc)) == 1
    assert check_html(html_doc)["ok"] is True
    assert check_json_text('{"@graph": [{"@type": "Person", "name": "A B"}]}')["checked"] == 1
    path = tmp_path / "page.html"
    path.write_text(html_doc, encoding="utf-8")
    assert check_file(path)["ok"] is True
    assert "Jonathon Henderson" in render_markdown(check_file(path))
    with pytest.raises(PersonError):
        check_file(tmp_path / "missing.json")
