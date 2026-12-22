"""Targeted tests for tools/build_case_study_jsonld.py (wave 321).

House convention: importlib UNIQUE-SPEC load, never ``sys.path``. Every test
pins one of the 21 laws in the module docstring; the cross-tool contract with
``check_jsonld.py`` is pinned here rather than asserted in prose.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, TOOLS / filename)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


bj = _load("w321_build_case_study_jsonld", "build_case_study_jsonld.py")
cj = _load("w321_check_jsonld", "check_jsonld.py")

EXAMPLE = TOOLS / "case_study_jsonld_example.json"


def _clean_case() -> dict:
    return {
        "headline": "RAG Retrieval Evaluation",
        "url": "https://example.com/case/rag",
        "date_published": "2026-11-04",
        "date_modified": "2026-12-18",
        "in_language": "en-US",
        "abstract": "A recall@10 harness beats the keyword baseline by 31%.",
        "article_body": "Full narrative.",
        "keywords": ["rag", "recall@10"],
        "author": {"type": "Person", "name": "Jonathon Henderson"},
        "image": "https://example.com/media/card.png",
        "license": "https://example.com/license",
        "about": [{"@type": "Thing", "name": "RAG"}],
        "proficiency_level": "Expert",
        "dependencies": "Python 3.11+ and a GPU lane",
        "word_count": 2410,
        "time_required": "PT35M",
        "is_family_friendly": True,
        "creative_work_status": "Published",
    }


def _desc(*cases: dict) -> dict:
    return {"site_name": "AI Eval Portfolio", "case_studies": list(cases)}


def _kinds(state: dict, index: int = 0) -> set[str]:
    return {f["kind"] for f in state["findings"] if f["case_study"] == index}


def _blocks(doc: str) -> list[str]:
    out = []
    for chunk in doc.split('<script type="application/ld+json">\n')[1:]:
        out.append(chunk.split("\n</script>")[0])
    return out


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOLS / "build_case_study_jsonld.py"), *args],
        capture_output=True, text=True, check=False)


# ---------------------------------------------------------------- laws 1, 20


def test_clean_descriptor_is_rc0_and_emits_techarticle():
    state = bj.compute(_desc(_clean_case()))
    doc = bj.render(state)
    assert state["nodes"], "a clean case study must emit a node"
    node = json.loads(_blocks(doc)[0])
    assert node["@type"] == "TechArticle"
    assert node["@context"] == "https://schema.org"


def test_empty_and_non_object_descriptors_are_rc2(tmp_path):
    for payload in ({}, {"case_studies": []}, "a string", 7, None, []):
        path = tmp_path / "d.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        assert bj.main([str(path)]) == 2, payload


def test_bare_list_descriptor_is_accepted(tmp_path):
    path = tmp_path / "d.json"
    path.write_text(json.dumps([_clean_case()]), encoding="utf-8")
    assert bj.main([str(path)]) == 0


def test_missing_descriptor_file_is_rc2(tmp_path):
    assert bj.main([str(tmp_path / "nope.json")]) == 2
    assert bj.main([]) == 2


def test_violations_give_rc1_and_warnings_do_not(tmp_path):
    good = tmp_path / "good.json"
    good.write_text(json.dumps(_desc(_clean_case())), encoding="utf-8")
    assert bj.main([str(good)]) == 0
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(_desc({"headline": "x"})), encoding="utf-8")
    assert bj.main([str(bad)]) == 1


# ---------------------------------------------------------------- laws 7, 8, 9


def test_script_block_is_raw_text_never_html_escaped():
    case = _clean_case()
    case["abstract"] = "A & B <script> tags must survive literally."
    block = _blocks(bj.render(bj.compute(_desc(case))))[0]
    assert "&amp;" not in block, "entities are NOT decoded in a script element"
    assert "A & B" in block, "the ampersand must stay literal"
    assert "<" not in block.replace("\\u003c", ""), "every < must be \\u003c"


def test_closing_script_in_a_value_cannot_close_the_element_early():
    case = _clean_case()
    case["headline"] = 'Bad </script> "Escaping"'
    case["article_section"] = "x<script>y<!--z"
    doc = bj.render(bj.compute(_desc(case)))
    assert doc.count("<script") == 1, "one open tag per block, nothing more"
    assert doc.count("</script>") == 1, "the value must not close the element"
    assert len(_blocks(doc)) == 1
    assert json.loads(_blocks(doc)[0])["headline"] == 'Bad </script> "Escaping"'


def test_slashes_are_never_backslash_escaped():
    block = _blocks(bj.render(bj.compute(_desc(_clean_case()))))[0]
    assert "\\/" not in block, "w3.org/TR/json-ld-api: escaping / is problematic"
    assert "https://example.com/case/rag" in block


def test_self_audit_roundtrip_every_block():
    state = bj.compute(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    doc = bj.render(state)
    blocks = _blocks(doc)
    assert len(blocks) == len(state["nodes"]) == 3
    for block in blocks:
        assert bj.roundtrip_ok(block, json.loads(block))
    assert "json_roundtrip_failed" not in {f["kind"] for f in state["findings"]}


def test_canonical_key_order_and_unknown_keys_sorted():
    case = _clean_case()
    case["zzz_unknown"] = "last"
    case["aaa_unknown"] = "second-to-last"
    node = json.loads(_blocks(bj.render(bj.compute(_desc(case))))[0])
    keys = list(node)
    assert keys[:3] == ["@context", "@id", "@type"]
    canonical = [k for k in bj.KEY_ORDER if k in node]
    assert keys[: len(canonical)] == canonical
    assert keys[len(canonical):] == ["aaa_unknown", "zzz_unknown"]
    assert list(bj.order_node(node)) == keys


# ---------------------------------------------------------------- law 19


def test_identical_descriptor_bytes_give_identical_html():
    raw = EXAMPLE.read_text(encoding="utf-8")
    a = bj.render(bj.compute(json.loads(raw)))
    b = bj.render(bj.compute(json.loads(raw)))
    assert a == b
    digest = hashlib.sha256(a.encode()).hexdigest()
    assert digest == hashlib.sha256(b.encode()).hexdigest()


def test_findings_are_sorted_by_a_fixed_tuple_key():
    state = bj.compute(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    keys = [(f["case_study"], f["kind"], f["detail"]) for f in state["findings"]]
    assert keys == sorted(keys)


# ---------------------------------------------------------------- laws 2, 3, 4


def test_required_fields_and_blank_equals_missing():
    state = bj.compute(_desc({"headline": "   ", "url": "", "date_published": None}))
    assert _kinds(state) >= {"headline_missing", "url_missing",
                             "date_published_missing", "author_missing"}


def test_url_classifications():
    assert bj.url_finding("https://example.com/a") is None
    assert bj.url_finding("http://example.com/a") is None
    assert bj.url_finding("example.com/a") == "url_relative"
    assert bj.url_finding("/case/rag") == "url_relative"
    assert bj.url_finding("mailto:a@b.com") == "url_scheme_bad"
    assert bj.url_finding("ftp://example.com/a") == "url_scheme_bad"
    assert bj.url_finding("https://") == "url_no_host"
    assert bj.url_finding(None) == "url_missing"
    assert bj.url_finding("") == "url_missing"


def test_display_domain_strips_www_and_is_lowercase():
    assert bj.display_domain("https://www.Example.COM/a") == "example.com"
    assert bj.display_domain("https://example.com/a") == "example.com"


def test_id_is_the_absolute_url_and_main_entity_of_page_is_a_webpage():
    node = json.loads(_blocks(bj.render(bj.compute(_desc(_clean_case()))))[0])
    assert node["@id"] == "https://example.com/case/rag"
    assert node["mainEntityOfPage"] == {
        "@type": "WebPage",
        "@id": "https://example.com/case/rag",
        "url": "https://example.com/case/rag",
    }


def test_relative_url_makes_id_non_absolute():
    case = _clean_case()
    case["url"] = "/case/rag"
    state = bj.compute(_desc(case))
    assert _kinds(state) >= {"url_relative", "id_not_absolute"}
    node = json.loads(_blocks(bj.render(state))[0])
    assert "@id" not in node and "mainEntityOfPage" not in node


def test_date_law_rejects_an_impossible_calendar_date():
    case = _clean_case()
    case["date_published"] = "2026-13-45"
    assert "date_published_invalid" in _kinds(bj.compute(_desc(case)))
    assert bj.is_rfc3339_date("2026-02-29") is False
    assert bj.is_rfc3339_date("2028-02-29") is True
    assert bj.is_rfc3339_date("2026-12-18T09:30:00Z") is True


def test_date_modified_missing_is_a_warning_and_invalid_is_a_violation():
    case = _clean_case()
    del case["date_modified"]
    assert "date_modified_missing" in _kinds(bj.compute(_desc(case)))
    case["date_modified"] = "yesterday"
    assert "date_modified_invalid" in _kinds(bj.compute(_desc(case)))


# ---------------------------------------------------------------- laws 11-14


def test_language_is_superseded_by_in_language():
    case = _clean_case()
    del case["in_language"]
    case["language"] = "en"
    state = bj.compute(_desc(case))
    assert "language_superseded" in _kinds(state)
    node = json.loads(_blocks(bj.render(state))[0])
    assert node["inLanguage"] == "en"
    assert "language" not in node


def test_in_language_wins_over_language():
    case = _clean_case()
    case["language"] = "fr"
    node = json.loads(_blocks(bj.render(bj.compute(_desc(case))))[0])
    assert node["inLanguage"] == "en-US"


def test_proficiency_level_outside_the_expected_values_warns_but_emits():
    case = _clean_case()
    case["proficiency_level"] = "Advanced"
    state = bj.compute(_desc(case))
    assert "proficiency_level_unexpected" in _kinds(state)
    assert json.loads(_blocks(bj.render(state))[0])["proficiencyLevel"] == "Advanced"
    for level in sorted(bj.PROFICIENCY_OK):
        case["proficiency_level"] = level
        assert "proficiency_level_unexpected" not in _kinds(bj.compute(_desc(case)))


def test_dependencies_missing_is_a_warning_and_present_is_emitted():
    case = _clean_case()
    del case["dependencies"]
    assert "dependencies_missing" in _kinds(bj.compute(_desc(case)))
    case["dependencies"] = "Python 3.11+"
    node = json.loads(_blocks(bj.render(bj.compute(_desc(case))))[0])
    assert node["dependencies"] == "Python 3.11+"
    assert "dependencies_missing" not in _kinds(bj.compute(_desc(case)))


def test_techarticle_own_properties_are_present():
    node = json.loads(_blocks(bj.render(bj.compute(_desc(_clean_case()))))[0])
    assert "proficiencyLevel" in node and "dependencies" in node


def test_numeric_laws_omit_rather_than_guess():
    case = _clean_case()
    case["word_count"] = "many"
    case["time_required"] = "25 minutes"
    case["is_family_friendly"] = "yes"
    state = bj.compute(_desc(case))
    assert _kinds(state) >= {"word_count_invalid", "time_required_not_duration",
                             "is_family_friendly_not_bool"}
    node = json.loads(_blocks(bj.render(state))[0])
    assert "wordCount" not in node
    assert "timeRequired" not in node
    assert "isFamilyFriendly" not in node
    assert bj.is_iso_duration("PT25M") and bj.is_iso_duration("P1DT2H")
    assert not bj.is_iso_duration("25 minutes") and not bj.is_iso_duration("P")


def test_language_tag_law():
    assert bj.is_bcp47("en") and bj.is_bcp47("en-US") and bj.is_bcp47("zh-Hans-CN")
    assert not bj.is_bcp47("english") and not bj.is_bcp47("en_GB")


# ---------------------------------------------------------------- author, dup


def test_author_laws():
    case = _clean_case()
    del case["author"]
    assert "author_missing" in _kinds(bj.compute(_desc(case)))
    case["author"] = {"type": "Person", "name": "  "}
    assert "author_name_missing" in _kinds(bj.compute(_desc(case)))
    case["author"] = {"type": "Robot", "name": "R2"}
    assert "author_type_invalid" in _kinds(bj.compute(_desc(case)))
    case["author"] = "Jonathon Henderson"
    node = json.loads(_blocks(bj.render(bj.compute(_desc(case))))[0])
    assert node["author"] == {"@type": "Person", "name": "Jonathon Henderson"}


def test_duplicate_url_is_a_violation_because_json_ld_merges_same_id_nodes():
    state = bj.compute(_desc(_clean_case(), _clean_case()))
    assert "duplicate_id" in _kinds(state, 1)


# ---------------------------------------------------------------- laws 16-18


def test_zero_external_resources():
    doc = bj.render(bj.compute(json.loads(EXAMPLE.read_text(encoding="utf-8"))))
    assert "<link" not in doc
    assert "src=" not in doc
    assert "@import" not in doc
    assert "url(" not in doc
    for chunk in doc.split("<script")[1:]:
        assert chunk.startswith(' type="application/ld+json">')


def test_visible_text_is_html_escaped():
    case = _clean_case()
    case["headline"] = "<b>Bold</b> & <italic>"
    doc = bj.render(bj.compute(_desc(case)))
    assert "&lt;b&gt;Bold&lt;/b&gt; &amp; &lt;italic&gt;" in doc
    assert "<b>Bold</b>" not in doc


def test_a11y_surface():
    doc = bj.render(bj.compute(json.loads(EXAMPLE.read_text(encoding="utf-8"))))
    assert doc.count("<h1") == 1
    assert '<html lang="en">' in doc
    assert '<main role="main">' in doc
    assert 'aria-labelledby="case-0-h"' in doc
    assert '<th scope="row">' in doc
    assert 'role="status"' in doc


# ---------------------------------------------------------------- law 21, CLI


def test_json_payload_shape_and_hashes(tmp_path):
    out = tmp_path / "doc.html"
    proc = _run(str(EXAMPLE), "--out", str(out), "--json")
    assert proc.returncode in (0, 1)
    payload = json.loads(proc.stdout)
    assert payload["schema"] == "l3-portfolio/case-study-jsonld/v1"
    data = out.read_bytes()
    assert payload["html_sha256"] == hashlib.sha256(data).hexdigest()
    assert payload["html_bytes"] == len(data)
    assert payload["case_studies"] == len(payload["records"]) == 3
    for record in payload["records"]:
        assert set(record) == {"index", "headline_chars", "node_key_count",
                               "script_block_chars", "violations", "warnings"}
        assert "headline" not in record, "records carry COUNTS only"


def test_json_stdout_carries_only_the_payload(tmp_path):
    proc = _run(str(EXAMPLE), "--out", str(tmp_path / "d.html"), "--json")
    assert proc.stdout.lstrip().startswith("{")
    assert "<!DOCTYPE html>" not in proc.stdout


def test_root_makes_the_descriptor_path_relative(tmp_path):
    proc = _run(str(EXAMPLE), "--root", str(TOOLS),
                "--out", str(tmp_path / "d.html"), "--json")
    assert json.loads(proc.stdout)["descriptor"] == "case_study_jsonld_example.json"


def test_no_absolute_or_lan_path_reaches_the_artefact():
    doc = bj.render(bj.compute(json.loads(EXAMPLE.read_text(encoding="utf-8"))))
    assert "/home/jonathon" not in doc
    assert "192.168." not in doc


# ------------------------------------------------- cross-tool contract (law 8)


def test_emitted_document_passes_the_sibling_check_jsonld(tmp_path):
    out = tmp_path / "doc.html"
    out.write_text(bj.render(bj.compute(
        json.loads(EXAMPLE.read_text(encoding="utf-8")))), encoding="utf-8")
    payload = cj.scan(tmp_path, ["doc.html"], [])
    assert payload["files"] == 1 and payload["blocks"] == 3, payload
    assert payload["violations"] == [], payload["violations"]