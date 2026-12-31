#!/usr/bin/env python3
"""W527 mm4: route_spec_slash_dupe_cli — cross-spec duplicate + slash laws.

Offline, tmp_path-only. No network, no clock, no reads outside the fixture.
Every law is exercised through the real ``main()`` entrypoint and read back
out of ``--json-out``, and every negative case asserts the law is ABSENT, not
that the run merely succeeded.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import route_spec_slash_dupe_cli as cli  # noqa: E402

BASE = "https://example.test"


def write_spec(tmp_path: Path, doc, name: str) -> Path:
    path = tmp_path / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(doc, str):
        path.write_text(doc, encoding="utf-8")
    else:
        path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def run(tmp_path: Path, specs: dict, extra=None):
    """Audit a dict of ``{filename: doc}`` through main(); return rc, payload.

    Specs land in a ``corpus`` subdir and the report outside it, so the
    write-gate never fires on the way to the assertion under test.
    """
    corpus = tmp_path / "corpus"
    for name, doc in specs.items():
        write_spec(corpus, doc, name)
    out = tmp_path / "report.json"
    argv: list[str] = ["--root", str(corpus)]
    for name in sorted(specs):
        argv += ["--spec", str(corpus / name)]
    argv += ["--json-out", str(out)] + list(extra or [])
    rc = cli.main(argv)
    if not out.exists():
        return rc, None
    return rc, json.loads(out.read_text(encoding="utf-8"))


def laws(payload) -> set:
    return set(payload["summary"]["findings_by_law"])


def advisories(payload) -> set:
    return set(payload["summary"]["advisories_by_law"])


def details(payload, law: str) -> list:
    return [r["detail"] for r in payload["findings"] if r["law"] == law]


def adv_details(payload, law: str) -> list:
    return [r["detail"] for r in payload["advisories"] if r["law"] == law]


def spec(routes, **extra):
    doc = {"base_url": BASE, "routes": routes}
    doc.update(extra)
    return doc


# --------------------------------------------------------------------------
# clean corpus — nothing fires
# --------------------------------------------------------------------------
CLEAN = spec([{"path": "/index.html"}, {"path": "/case-studies/rag.html"},
              {"path": "/contact"}], slash_policy="none")


def test_clean_spec_is_rc_zero(tmp_path):
    rc, payload = run(tmp_path, {"a.json": CLEAN})
    assert rc == 0
    assert laws(payload) == set()
    assert payload["summary"]["findings_total"] == 0
    assert payload["census"]["specs"] == 1
    assert payload["census"]["routes"] == 3
    # /contact is the only extension-less route; index.html is a file route.
    assert payload["census"]["extless_bare"] == 1
    assert payload["census"]["extless_slash"] == 0


def test_root_slash_is_not_a_bare_form(tmp_path):
    """The root has no trailing-slash alternative, so it cannot make a spec
    look mixed-form when it declares ``/`` plus a trailing-slash route."""
    rc, payload = run(tmp_path, {"a.json": spec([
        {"path": "/"}, {"path": "/about/"}, {"path": "/index.html"}])})
    assert rc == 0, details(payload, "D2")
    assert "D2" not in laws(payload)
    assert payload["census"]["extless_bare"] == 0
    assert payload["census"]["extless_slash"] == 1


def test_declared_policy_suppresses_a1(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec(
        [{"path": "/about"}], slash_policy="none")})
    assert rc == 0
    assert "A1" not in advisories(payload)


# --------------------------------------------------------------------------
# D1 — one route claimed by two spec files
# --------------------------------------------------------------------------
def test_duplicate_across_specs(tmp_path):
    rc, payload = run(tmp_path, {
        "a.json": spec([{"path": "/pricing"}]),
        "b.json": spec([{"path": "/pricing"}]),
    })
    assert rc == 1
    assert "D1" in laws(payload)
    assert payload["census"]["collision_keys"] == 1
    assert "a.json" in details(payload, "D1")[0]
    assert "b.json" in details(payload, "D1")[0]


def test_duplicate_across_specs_survives_slash_form(tmp_path):
    """"/case/" in one spec and "/case" in another are the same route key:
    this is exactly the pair W526 refuses to fold, and cross-file it is a real
    double declaration."""
    rc, payload = run(tmp_path, {
        "a.json": spec([{"path": "/case/"}]),
        "b.json": spec([{"path": "/case"}]),
    })
    assert rc == 1
    assert "D1" in laws(payload)
    assert any("/case/" in d and "/case" in d for d in details(payload, "D1"))


def test_same_spec_twice_is_not_d1(tmp_path):
    """Two rows in ONE file are W526's R3, not this tool's D1 — the law needs
    two distinct spec files."""
    rc, payload = run(tmp_path, {
        "a.json": spec([{"path": "/pricing"}, {"path": "/pricing"}]),
    })
    assert rc == 0, details(payload, "D1")
    assert "D1" not in laws(payload)


def test_different_hosts_are_not_d1(tmp_path):
    rc, payload = run(tmp_path, {
        "a.json": spec([{"path": "/pricing"}]),
        "b.json": spec([{"path": "/pricing"}], base_url="https://other.test"),
    })
    assert rc == 0, details(payload, "D1")
    assert payload["census"]["hosts"] == 2


# --------------------------------------------------------------------------
# D2 — mixed extension-less slash form inside one spec
# --------------------------------------------------------------------------
def test_mixed_slash_form(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec([
        {"path": "/about/"}, {"path": "/pricing"}])})
    assert rc == 1
    assert "D2" in laws(payload)
    assert "1 trailing" in details(payload, "D2")[0]
    assert "1 bare" in details(payload, "D2")[0]
    # A file route's slash form is decided by the filesystem, not the policy.
    assert "A1" not in advisories(payload)


def test_uniform_slash_form_does_not_fire_d2(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec(
        [{"path": "/about/"}, {"path": "/pricing/"}], slash_policy="trailing")})
    assert rc == 0
    assert "D2" not in laws(payload)


def test_file_routes_are_exempt_from_d2(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec(
        [{"path": "/a.html"}, {"path": "/b/"}], slash_policy="trailing")})
    assert rc == 0, details(payload, "D2")


# --------------------------------------------------------------------------
# D3 — mixed anchor forms inside one spec
# --------------------------------------------------------------------------
def test_anchor_form_drift(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec([
        {"path": "/about"}, {"path": "case-studies/rag.html"}])})
    assert rc == 1
    assert "D3" in laws(payload)
    assert "root" in details(payload, "D3")[0]
    assert "relative" in details(payload, "D3")[0]


def test_root_absolute_plus_absolute_url_is_not_d3(tmp_path):
    """Root-absolute and same-host absolute rows resolve identically, so that
    pairing is benign and stays silent."""
    rc, payload = run(tmp_path, {"a.json": spec([
        {"path": "/about"}, {"path": f"{BASE}/pricing"}])})
    assert rc == 0, details(payload, "D3")
    assert "D3" not in laws(payload)


# --------------------------------------------------------------------------
# D4 — specs on one host disagreeing on the dominant slash form
# --------------------------------------------------------------------------
def test_host_form_conflict(tmp_path):
    rc, payload = run(tmp_path, {
        "a.json": spec([{"path": "/about/"}, {"path": "/team/"}]),
        "b.json": spec([{"path": "/pricing"}, {"path": "/contact"}]),
    })
    assert rc == 1
    assert "D4" in laws(payload)
    assert "D1" not in laws(payload)
    offenders = {r["spec"] for r in payload["findings"] if r["law"] == "D4"}
    # "slash" wins the majority tie, so the bare spec is the deviant.
    assert offenders == {"b.json"}


def test_declared_policy_decides_the_deviant(tmp_path):
    """A spec that WRITES DOWN its policy is judged by its own word, not by a
    census of its rows."""
    rc, payload = run(tmp_path, {
        "a.json": spec([{"path": "/about/"}], slash_policy="trailing"),
        "b.json": spec([{"path": "/pricing"}], slash_policy="none"),
    })
    assert rc == 1
    assert "D4" in laws(payload)
    assert {r["spec"] for r in payload["findings"]
            if r["law"] == "D4"} == {"b.json"}


def test_slash_policy_override_clears_d4(tmp_path):
    rc, payload = run(tmp_path, {
        "a.json": spec([{"path": "/about/"}]),
        "b.json": spec([{"path": "/pricing"}]),
    }, extra=["--slash-policy", "none"])
    assert rc == 0, details(payload, "D4")
    assert "D4" not in laws(payload)


def test_two_specs_agreeing_is_clean(tmp_path):
    rc, payload = run(tmp_path, {
        "a.json": spec([{"path": "/about/"}], slash_policy="trailing"),
        "b.json": spec([{"path": "/team/"}], slash_policy="trailing"),
    })
    assert rc == 0, details(payload, "D4")


# --------------------------------------------------------------------------
# D5 — identity that depends on host normalization
# --------------------------------------------------------------------------
def test_adjacent_slashes(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec([{"path": "/a//b"}])})
    assert rc == 1
    assert "D5" in laws(payload)
    assert "adjacent slashes" in details(payload, "D5")[0]
    assert "RFC 3986" in details(payload, "D5")[0]


def test_percent_encoded_slash(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec([{"path": "/a%2Fb"}])})
    assert rc == 1
    assert "percent-encoded slash" in details(payload, "D5")[0]


def test_percent_encoded_space_is_not_unstable(tmp_path):
    """%20 decodes into the SAME path it declares; nothing about it depends on
    host normalization, so D5 must stay silent."""
    rc, payload = run(tmp_path, {"a.json": spec([{"path": "/deep%20down"}])})
    assert rc == 0
    assert "D5" not in laws(payload)


def test_root_escaping_dot_segments(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec(
        [{"path": "https://example.test/a/../../x"}])})
    assert rc == 1
    assert "dot segments resolve above the site root" in \
        details(payload, "D5")[0]


def test_bounded_dot_segments_are_clean(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec(
        [{"path": "/a/b/../c"}], slash_policy="none")})
    assert rc == 0, details(payload, "D5")
    assert payload["rows"][0]["fold"] == "/a/c"


# --------------------------------------------------------------------------
# D6 — a file declared under a trailing slash
# --------------------------------------------------------------------------
def test_file_under_slash(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec([{"path": "/rag.html/"}])})
    assert rc == 1
    assert "D6" in laws(payload)
    assert "never a directory" in details(payload, "D6")[0]


def test_directory_route_with_slash_is_not_d6(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec(
        [{"path": "/case-studies/"}], slash_policy="trailing")})
    assert rc == 0
    assert "D6" not in laws(payload)


# --------------------------------------------------------------------------
# S0 — malformed specs
# --------------------------------------------------------------------------
def test_unparsable_named_spec_is_s0(tmp_path):
    rc, payload = run(tmp_path, {"a.json": "{not json"})
    assert rc == 1
    assert "S0" in laws(payload)
    assert "unparsable" in details(payload, "S0")[0]


def test_routes_not_a_list(tmp_path):
    rc, payload = run(tmp_path, {"a.json": {"base_url": BASE,
                                            "routes": {"x": 1}}})
    assert rc == 1
    assert "not a list" in details(payload, "S0")[0]


def test_routes_empty_list(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec([])})
    assert rc == 1
    assert "empty list" in details(payload, "S0")[0]


def test_row_not_object_and_row_without_path(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec(
        ["just-a-string", {"title": "no path"}, {"path": 42},
         {"path": "  "}, {"path": "/ok"}], slash_policy="none")})
    assert rc == 1
    row_laws = [(r["index"], r["law"]) for r in payload["findings"]
                if r["law"] == "S0" and r["index"] >= 0]
    assert row_laws == [(0, "S0"), (1, "S0"), (2, "S0"), (3, "S0")]
    assert payload["census"]["routes"] == 1


def test_non_string_slash_policy_is_s0(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec(
        [{"path": "/about"}], slash_policy=7)})
    assert rc == 1
    assert "slash_policy is present but not a string" in \
        details(payload, "S0")[0]


def test_scheme_outside_http_is_s0(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec(
        [{"path": "ftp://example.test/x"}])})
    assert rc == 1
    assert "not http/https" in details(payload, "S0")[0]


def test_whitespace_path_is_s0(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec([{"path": "/a b"}])})
    assert rc == 1
    assert "whitespace" in details(payload, "S0")[0]


def test_breadcrumb_shape_is_skipped_not_reported(tmp_path):
    """``tools/breadcrumb_nav_example.json`` ships ``routes`` rows of
    ``{label, chain}``: a walk must skip it, not call it malformed."""
    corpus = tmp_path / "corpus"
    write_spec(corpus, {"routes": [{"label": "Home", "chain": ["Home"]}]},
               "crumbs.json")
    out = tmp_path / "report.json"
    rc = cli.main(["--root", str(corpus), "--json-out", str(out)])
    assert rc == 2  # zero specs -> fail-closed
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["census"]["specs"] == 0
    assert payload["census"]["skipped"] == 1


def test_walk_reports_non_list_routes(tmp_path):
    """A walked file whose ``routes`` is present but not a list DOES get
    reported: it claims the key and got the type wrong."""
    corpus = tmp_path / "corpus"
    write_spec(corpus, {"routes": {"x": 1}}, "broken.json")
    out = tmp_path / "report.json"
    rc = cli.main(["--root", str(corpus), "--json-out", str(out)])
    assert rc == 1
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["census"]["malformed"] == 1
    assert "not a list" in details(payload, "S0")[0]


# --------------------------------------------------------------------------
# A1..A6 — advisories
# --------------------------------------------------------------------------
def test_a1_no_policy_declared(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec([{"path": "/about"}])})
    assert rc == 0
    assert "A1" in advisories(payload)
    assert payload["file_level_advisories"][0]["index"] == -1


def test_a2_malformed_policy_value(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec(
        [{"path": "/about"}], slash_policy="always")})
    assert rc == 0
    assert "A2" in advisories(payload)
    assert "A1" not in advisories(payload)  # a value was declared, wrongly


def test_a3_off_base_host(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec(
        [{"path": "https://cdn.test/x"}], slash_policy="none")})
    assert rc == 0
    assert "A3" in advisories(payload)
    assert payload["rows"][0]["host"] == "cdn.test"


def test_a4_case_only_difference(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec(
        [{"path": "/Case"}, {"path": "/case"}], slash_policy="none")})
    assert rc == 0
    assert "A4" in advisories(payload)
    assert len(adv_details(payload, "A4")) == 2


def test_case_only_difference_does_not_fold_into_d1(tmp_path):
    """Case is host-dependent, so it is an advisory — never a hard
    duplicate."""
    rc, payload = run(tmp_path, {
        "a.json": spec([{"path": "/Case"}]),
        "b.json": spec([{"path": "/case"}]),
    })
    assert "D1" not in laws(payload)
    assert "A4" in advisories(payload)


def test_a5_index_root_alias_within_one_spec(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec(
        [{"path": "/"}, {"path": "/index.html"}], slash_policy="none")})
    assert rc == 0
    assert "A5" in advisories(payload)
    assert payload["census"]["alias_pairs"] == 1


def test_a5_index_root_alias_across_specs(tmp_path):
    rc, payload = run(tmp_path, {
        "a.json": spec([{"path": "/case-studies/"}]),
        "b.json": spec([{"path": "/case-studies/index.html"}]),
    })
    assert rc == 0
    assert "A5" in advisories(payload)
    specs = {r["spec"] for r in payload["advisories"] if r["law"] == "A5"}
    assert specs == {"a.json", "b.json"}


def test_index_html_alone_is_not_an_alias(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec(
        [{"path": "/index.html"}], slash_policy="none")})
    assert rc == 0
    assert "A5" not in advisories(payload)


def test_a6_query_string(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec(
        [{"path": "/search.html?q=eval"}], slash_policy="none")})
    assert rc == 0
    assert "A6" in advisories(payload)
    assert payload["rows"][0]["fold"] == "/search.html"


# --------------------------------------------------------------------------
# fail-closed gates
# --------------------------------------------------------------------------
def test_no_root_and_no_spec(tmp_path):
    assert cli.main([]) == 2


def test_missing_path(tmp_path):
    assert cli.main(["--root", str(tmp_path / "nope")]) == 2


def test_root_is_not_a_directory(tmp_path):
    f = write_spec(tmp_path, CLEAN, "a.json")
    assert cli.main(["--root", str(f)]) == 2


def test_missing_spec(tmp_path):
    assert cli.main(["--spec", str(tmp_path / "gone.json")]) == 2


def test_protected_tree_is_refused(tmp_path):
    write_spec(tmp_path, CLEAN, "ZWork/a.json")
    assert cli.main(["--root", str(tmp_path / "ZWork")]) == 2
    assert cli.main(["--spec", str(tmp_path / "ZWork" / "a.json")]) == 2


def test_no_json_in_root(tmp_path):
    (tmp_path / "empty").mkdir()
    assert cli.main(["--root", str(tmp_path / "empty")]) == 2


def test_output_path_inside_scanned_set(tmp_path):
    f = write_spec(tmp_path, CLEAN, "a.json")
    assert cli.main(["--spec", str(f), "--json-out", str(f)]) == 2
    assert cli.main(["--spec", str(f), "--md-out", str(f)]) == 2


def test_bad_slash_policy_argument(tmp_path):
    f = write_spec(tmp_path, CLEAN, "a.json")
    assert cli.main(["--spec", str(f), "--slash-policy", "sometimes"]) == 2


# --------------------------------------------------------------------------
# strict mode, --base, determinism
# --------------------------------------------------------------------------
def test_strict_advisories_promotes(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec([{"path": "/about"}])})
    assert rc == 0 and payload["advisories"]
    out = tmp_path / "strict.json"
    argv = ["--spec", str(tmp_path / "corpus" / "a.json"),
            "--strict-advisories", "--json-out", str(out)]
    assert cli.main(argv) == 1
    strict = json.loads(out.read_text(encoding="utf-8"))
    assert strict["advisories"] == []
    assert strict["summary"]["advisories_by_law"] == {}
    assert "A1" in strict["summary"]["findings_by_law"]


def test_base_fallback_when_spec_omits_one(tmp_path):
    rc, payload = run(tmp_path, {"a.json": {"routes": [{"path": "/about"}]}},
                      extra=["--base", "https://fallback.test"])
    assert rc == 0
    assert payload["rows"][0]["host"] == "fallback.test"
    assert payload["inputs"]["base"] == "https://fallback.test"


def test_output_is_byte_deterministic(tmp_path):
    specs = {
        "a.json": spec([{"path": "/about/"}, {"path": "/x//y"}]),
        "b.json": spec([{"path": "/about"}, {"path": "/index.html"}]),
    }
    corpus = tmp_path / "corpus"
    for name, doc in specs.items():
        write_spec(corpus, doc, name)
    runs = []
    for tag in ("one", "two"):
        out = tmp_path / f"{tag}.json"
        md = tmp_path / f"{tag}.md"
        rc = cli.main(["--root", str(corpus), "--json-out", str(out),
                       "--md-out", str(md)])
        assert rc == 1
        runs.append((out.read_bytes(), md.read_bytes()))
    assert runs[0] == runs[1]
    # The markdown names every law that fired and counts them in the census.
    text = (tmp_path / "one.md").read_text(encoding="utf-8")
    for label in ("duplicate_across_specs", "mixed_slash_form",
                  "unstable_path_shape"):
        assert label in text, label
    assert "|`files_scanned`|2|" in text


def test_report_written_inside_scanned_root_is_refused(tmp_path):
    """A report in the scanned tree becomes input on the next sweep, so the
    gate refuses descendants of a root, not just an exact filename."""
    corpus = tmp_path / "corpus"
    write_spec(corpus, CLEAN, "a.json")
    assert cli.main(["--root", str(corpus), "--json-out",
                     str(corpus / "out" / "report.json")]) == 2
    assert cli.main(["--root", str(corpus), "--md-out",
                     str(corpus / "report.md")]) == 2
    # A sibling directory outside the root is fine.
    assert cli.main(["--root", str(corpus), "--json-out",
                     str(tmp_path / "report.json")]) == 0



def test_rows_carry_the_form_the_laws_judge(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec(
        [{"path": "/about/"}, {"path": "/pricing"}])})
    rows = {row["index"]: row for row in payload["rows"]}
    assert rows[0]["form"] == "/about/"
    assert rows[0]["fold"] == "/about"
    assert rows[0]["slash_form"] == "slash"
    assert rows[1]["slash_form"] == "bare"
    assert rows[0]["key"] != rows[1]["key"]


def test_per_row_findings_are_attached(tmp_path):
    rc, payload = run(tmp_path, {"a.json": spec([
        {"path": "/rag.html/"}, {"path": "/clean"}], slash_policy="none")})
    rows = {row["index"]: row for row in payload["rows"]}
    assert [f["law"] for f in rows[0]["findings"]] == ["D6"]
    assert rows[1]["findings"] == []
