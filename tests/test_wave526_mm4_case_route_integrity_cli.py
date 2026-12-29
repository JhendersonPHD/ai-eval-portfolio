#!/usr/bin/env python3
"""W526 mm4: case_route_integrity_cli — build route-table laws.

Offline, tmp_path-only. No network, no clock, no disk reads outside the
fixture. Every law is exercised through the real ``main()`` entrypoint, and
every negative case asserts the law is ABSENT, not that the run merely
succeeded.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import case_route_integrity_cli as cli  # noqa: E402

BASE = "https://example.test"


def write_table(tmp_path: Path, doc, name: str = "routes.json") -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def audit(tmp_path: Path, doc, name: str = "routes.json"):
    """Run through main() and read the payload back off --json-out."""
    table = write_table(tmp_path, doc, name)
    out = tmp_path / f"payload-{table.stem}.json"
    rc = cli.main(["--table", str(table), "--json-out", str(out)])
    return rc, json.loads(out.read_text(encoding="utf-8"))


def laws(payload) -> set:
    return set(payload["summary"]["findings_by_law"])


def advisories(payload) -> set:
    return set(payload["summary"]["advisories_by_law"])


def clean_table() -> dict:
    return {
        "base_url": BASE,
        "routes": [
            {"path": "/index.html",
             "deep_dive": "case-studies/rag.html#results"},
            {"path": "/case-studies/rag.html",
             "canonical": f"{BASE}/case-studies/rag.html",
             "anchors": ["results"]},
        ],
    }


# --------------------------------------------------------------------------
# clean table — the absence of every finding law
# --------------------------------------------------------------------------
def test_clean_table_has_no_findings(tmp_path):
    rc, payload = audit(tmp_path, clean_table())
    assert rc == 0
    assert laws(payload) == set()
    assert payload["summary"]["findings_total"] == 0
    assert payload["census"]["tables"] == 1
    assert payload["census"]["routes"] == 2
    assert payload["census"]["deep_dive_links"] == 1


def test_clean_table_advisories_are_only_the_expected(tmp_path):
    _, payload = audit(tmp_path, clean_table())
    # index is the root and is never A6; rag is targeted.
    assert "A6" not in advisories(payload)
    assert "A8" not in advisories(payload)


# --------------------------------------------------------------------------
# R1 broken deep-dive link
# --------------------------------------------------------------------------
def test_deep_dive_to_undeclared_route_is_r1(tmp_path):
    doc = clean_table()
    doc["routes"][0]["deep_dive"] = "case-studies/ghost.html"
    rc, payload = audit(tmp_path, doc)
    assert rc == 1
    assert laws(payload) == {"R1"}
    assert "ghost.html" in payload["findings"][0]["detail"]


def test_deep_dive_relative_parent_resolves(tmp_path):
    doc = {
        "base_url": BASE,
        "routes": [
            {"path": "/case-studies/index.html",
             "deep_dive": "../flagship/agent.html"},
            {"path": "/flagship/agent.html"},
        ],
    }
    rc, payload = audit(tmp_path, doc)
    assert rc == 0
    assert laws(payload) == set()


def test_query_and_fragment_do_not_split_route_identity(tmp_path):
    doc = {
        "base_url": BASE,
        "routes": [
            {"path": "/index.html",
             "deep_dive": ["playground.html?case=cs01#deep-dive"]},
            {"path": "/playground.html", "anchors": ["deep-dive"]},
        ],
    }
    rc, payload = audit(tmp_path, doc)
    assert rc == 0
    assert laws(payload) == set()
    assert payload["entries"][0]["deep_dive"][0]["query"] == "case=cs01"


def test_deep_dive_list_may_hold_several_hrefs(tmp_path):
    doc = clean_table()
    doc["routes"][0]["deep_dive"] = ["case-studies/rag.html#results",
                                     "case-studies/ghost.html"]
    rc, payload = audit(tmp_path, doc)
    assert rc == 1
    assert laws(payload) == {"R1"}
    assert payload["census"]["deep_dive_links"] == 2


def test_ascent_above_root_is_r6_not_a_false_r1(tmp_path):
    doc = {
        "base_url": BASE,
        "routes": [
            {"path": "/index.html", "deep_dive": "../../elsewhere.html"},
            {"path": "/elsewhere.html"},
        ],
    }
    rc, payload = audit(tmp_path, doc)
    assert rc == 1
    assert laws(payload) == {"R6"}
    assert "R1" not in laws(payload)


# --------------------------------------------------------------------------
# R2 duplicate canonical — only when the group holds >= 2 deep-dive targets
# --------------------------------------------------------------------------
def consolidate_table() -> dict:
    """Two deep-dive-targeted routes that claim ONE canonical."""
    return {
        "base_url": BASE,
        "routes": [
            {"path": "/index.html",
             "deep_dive": ["case-studies/rag.html", "case-studies/rag-v2.html"]},
            {"path": "/case-studies/rag.html",
             "canonical": f"{BASE}/case-studies/rag.html"},
            {"path": "/case-studies/rag-v2.html",
             "canonical": f"{BASE}/case-studies/rag.html"},
        ],
    }


def test_consolidation_alone_is_not_a_finding(tmp_path):
    # Google asks duplicates to point at a winner; that is not an error.
    doc = clean_table()
    doc["routes"][0]["canonical"] = f"{BASE}/case-studies/rag.html"
    rc, payload = audit(tmp_path, doc)
    assert rc == 0
    assert laws(payload) == set()
    assert "A1" in advisories(payload)


def test_two_deep_dive_targets_one_canonical_is_r2(tmp_path):
    rc, payload = audit(tmp_path, consolidate_table())
    assert rc == 1
    assert laws(payload) == {"R2"}
    dup = [f for f in payload["findings"] if f["law"] == "R2"]
    assert {f["index"] for f in dup} == {1, 2}


def test_percent_encoding_folds_into_r2(tmp_path):
    doc = consolidate_table()
    doc["routes"][2]["canonical"] = f"{BASE}/case-studies/rag%2Ehtml"
    rc, payload = audit(tmp_path, doc)
    assert rc == 1
    assert laws(payload) == {"R2"}


def test_host_case_and_default_port_fold_into_r2(tmp_path):
    doc = consolidate_table()
    doc["routes"][2]["canonical"] = "https://EXAMPLE.test:443/case-studies/rag.html"
    rc, payload = audit(tmp_path, doc)
    assert rc == 1
    assert laws(payload) == {"R2"}


def test_one_targeted_member_of_a_canonical_group_is_not_r2(tmp_path):
    doc = consolidate_table()
    doc["routes"][0]["deep_dive"] = ["case-studies/rag.html"]
    rc, payload = audit(tmp_path, doc)
    assert rc == 0
    assert laws(payload) == set()
    assert "A1" in advisories(payload)


def test_trailing_slash_does_not_fold_so_r2_absent(tmp_path):
    # /a.html and /a/ are DISTINCT keys here; form equivalence is W477's law.
    doc = {
        "base_url": BASE,
        "routes": [
            {"path": "/a.html", "canonical": f"{BASE}/a/"},
            {"path": "/a/"},
        ],
    }
    rc, payload = audit(tmp_path, doc)
    assert laws(payload) == set()
    assert rc == 0


def test_duplicate_route_path_is_r3(tmp_path):
    doc = {
        "base_url": BASE,
        "routes": [
            {"path": "/index.html", "deep_dive": "/case-studies/rag.html"},
            {"path": "/index.html"},
            {"path": "/case-studies/rag.html"},
        ],
    }
    rc, payload = audit(tmp_path, doc)
    assert rc == 1
    assert laws(payload) == {"R3"}


def test_distinct_paths_with_distinct_canonicals_are_clean(tmp_path):
    doc = {
        "base_url": BASE,
        "routes": [
            {"path": "/index.html", "deep_dive": "/case-studies/rag.html"},
            {"path": "/case-studies/rag.html"},
            {"path": "/case-studies/eval.html"},
        ],
    }
    rc, payload = audit(tmp_path, doc)
    assert rc == 0
    assert laws(payload) == set()


# --------------------------------------------------------------------------
# R4 canonical target unknown
# --------------------------------------------------------------------------
def test_same_host_canonical_to_undeclared_route_is_r4(tmp_path):
    doc = clean_table()
    doc["routes"][0]["canonical"] = f"{BASE}/moved/elsewhere.html"
    rc, payload = audit(tmp_path, doc)
    assert rc == 1
    assert laws(payload) == {"R4"}


def test_off_host_canonical_is_a5_not_r4(tmp_path):
    doc = clean_table()
    doc["routes"][0]["canonical"] = "https://other.example/landing.html"
    rc, payload = audit(tmp_path, doc)
    assert rc == 0
    assert laws(payload) == set()
    assert "A5" in advisories(payload)


# --------------------------------------------------------------------------
# R5 fragment vs declared anchors
# --------------------------------------------------------------------------
def test_fragment_absent_from_declared_anchors_is_r5(tmp_path):
    doc = clean_table()
    doc["routes"][0]["deep_dive"] = "case-studies/rag.html#missing"
    rc, payload = audit(tmp_path, doc)
    assert rc == 1
    assert laws(payload) == {"R5"}
    assert "missing" in payload["findings"][0]["detail"]


def test_fragment_when_target_declares_no_anchors_is_a2(tmp_path):
    doc = clean_table()
    doc["routes"][1].pop("anchors")
    rc, payload = audit(tmp_path, doc)
    assert rc == 0
    assert laws(payload) == set()
    assert "A2" in advisories(payload)


def test_fragmentless_deep_dive_never_touches_r5(tmp_path):
    doc = clean_table()
    doc["routes"][1].pop("anchors")
    doc["routes"][0]["deep_dive"] = "case-studies/rag.html"
    rc, payload = audit(tmp_path, doc)
    assert rc == 0
    assert laws(payload) == set()
    assert "A2" not in advisories(payload)


# --------------------------------------------------------------------------
# R6 unusable URL / R7 self link
# --------------------------------------------------------------------------
def test_non_http_scheme_is_r6(tmp_path):
    doc = clean_table()
    doc["routes"][0]["deep_dive"] = "javascript:void(0)"
    rc, payload = audit(tmp_path, doc)
    assert rc == 1
    assert laws(payload) == {"R6"}


def test_whitespace_in_path_is_r6(tmp_path):
    doc = clean_table()
    doc["routes"][1]["path"] = "/case studies/rag.html"
    rc, payload = audit(tmp_path, doc)
    assert rc == 1
    # R6 on the row, and R1 on the link that now points at a route the table
    # does not declare: two independent declarations of the same missing page.
    assert laws(payload) == {"R1", "R6"}


def test_deep_dive_to_self_is_r7(tmp_path):
    doc = clean_table()
    doc["routes"][0]["deep_dive"] = "/index.html#top"
    rc, payload = audit(tmp_path, doc)
    assert rc == 1
    assert laws(payload) == {"R7"}


# --------------------------------------------------------------------------
# S0 malformed table
# --------------------------------------------------------------------------
def test_routes_not_a_list_is_s0(tmp_path):
    rc, payload = audit(tmp_path, {"base_url": BASE, "routes": {}})
    assert rc == 1
    assert laws(payload) == {"S0"}
    assert payload["census"]["malformed"] == 1


def test_route_row_without_path_is_s0(tmp_path):
    doc = {"base_url": BASE, "routes": [{"canonical": "/x.html"}, {"path": "/y.html"}]}
    rc, payload = audit(tmp_path, doc)
    assert rc == 1
    assert laws(payload) == {"S0"}


def test_empty_routes_list_is_s0(tmp_path):
    rc, payload = audit(tmp_path, {"base_url": BASE, "routes": []})
    assert rc == 1
    assert laws(payload) == {"S0"}


def test_unparsable_json_is_s0(tmp_path):
    bad = tmp_path / "broken.json"
    bad.write_text("{not json", encoding="utf-8")
    out = tmp_path / "p.json"
    rc = cli.main(["--table", str(bad), "--json-out", str(out)])
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert rc == 1
    assert set(payload["summary"]["findings_by_law"]) == {"S0"}


# --------------------------------------------------------------------------
# advisories
# --------------------------------------------------------------------------
def test_canonical_pointing_at_another_declared_route_is_a1(tmp_path):
    doc = {
        "base_url": BASE,
        "routes": [
            {"path": "/index.html", "deep_dive": "/case-studies/rag.html"},
            {"path": "/case-studies/rag.html"},
            {"path": "/case-studies/rag-legacy.html",
             "canonical": f"{BASE}/case-studies/rag.html"},
        ],
    }
    rc, payload = audit(tmp_path, doc)
    assert rc == 0
    assert laws(payload) == set()
    assert "A1" in advisories(payload)


def test_canonical_fragment_query_and_relative_are_advisories(tmp_path):
    doc = clean_table()
    doc["routes"][0]["canonical"] = "index.html?v=2#top"
    rc, payload = audit(tmp_path, doc)
    assert rc == 0
    assert {"A3", "A4", "A7"} <= advisories(payload)
    assert laws(payload) == set()


def test_untargeted_route_is_a6_when_links_exist(tmp_path):
    doc = clean_table()
    doc["routes"].append({"path": "/case-studies/orphan.html"})
    rc, payload = audit(tmp_path, doc)
    assert rc == 0
    assert "A6" in advisories(payload)


def test_table_without_any_deep_dive_is_a8(tmp_path):
    doc = {"base_url": BASE, "routes": [{"path": "/index.html"},
                                        {"path": "/about.html"}]}
    rc, payload = audit(tmp_path, doc)
    assert rc == 0
    assert advisories(payload) == {"A8"}
    assert "A6" not in advisories(payload)


def test_strict_advisories_promotes_a8_to_exit_1(tmp_path):
    doc = {"base_url": BASE, "routes": [{"path": "/index.html"}]}
    table = write_table(tmp_path, doc)
    out = tmp_path / "p.json"
    rc = cli.main(["--table", str(table), "--json-out", str(out),
                   "--strict-advisories"])
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert rc == 1
    assert payload["summary"]["advisories_total"] == 0
    assert "A8" in payload["summary"]["findings_by_law"]


# --------------------------------------------------------------------------
# discovery, determinism, fail-closed
# --------------------------------------------------------------------------
def test_non_table_json_is_skipped_not_a_finding(tmp_path):
    (tmp_path / "notes.json").write_text('{"hello": "world"}', encoding="utf-8")
    write_table(tmp_path, clean_table(), "routes.json")
    out = tmp_path / "p.json"
    rc = cli.main(["--root", str(tmp_path), "--json-out", str(out)])
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert rc == 0
    assert payload["census"]["skipped"] == 1
    assert payload["census"]["tables"] == 1
    assert laws(payload) == set()


def test_foreign_routes_schema_is_skipped_by_root_walk(tmp_path):
    # tools/breadcrumb_nav_example.json shape: routes are {label, chain}.
    foreign = {"schema": "l3-portfolio/breadcrumb-nav/v1",
               "routes": [{"label": "Case studies",
                           "chain": [{"name": "Cases", "url": "/cases/"}]}]}
    write_table(tmp_path, foreign, "breadcrumb.json")
    write_table(tmp_path, clean_table(), "routes.json")
    out = tmp_path / "p.json"
    rc = cli.main(["--root", str(tmp_path), "--json-out", str(out)])
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert rc == 0
    assert payload["census"]["skipped"] == 1
    assert payload["census"]["tables"] == 1
    assert laws(payload) == set()


def test_non_list_routes_is_reported_even_in_a_root_walk(tmp_path):
    write_table(tmp_path, {"routes": {"a": 1}}, "broken.json")
    out = tmp_path / "p.json"
    rc = cli.main(["--root", str(tmp_path), "--json-out", str(out)])
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert rc == 1
    assert set(payload["summary"]["findings_by_law"]) == {"S0"}


def test_payload_is_byte_deterministic_across_runs(tmp_path):
    doc = clean_table()
    doc["routes"].append({"path": "/case-studies/orphan.html"})
    first = tmp_path / "a.json"
    second = tmp_path / "b.json"
    for out in (first, second):
        table = write_table(tmp_path, doc)
        cli.main(["--table", str(table), "--json-out", str(out)])
    assert first.read_bytes() == second.read_bytes()


def test_markdown_out_names_the_laws(tmp_path):
    doc = clean_table()
    doc["routes"][0]["deep_dive"] = "case-studies/ghost.html"
    table = write_table(tmp_path, doc)
    md = tmp_path / "r.md"
    rc = cli.main(["--table", str(table), "--md-out", str(md)])
    text = md.read_text(encoding="utf-8")
    assert rc == 1
    assert "Case route-table integrity audit" in text
    assert "R1" in text


def test_no_arguments_is_fail_closed_2(tmp_path):
    assert cli.main([]) == 2


def test_missing_table_is_fail_closed_2(tmp_path):
    assert cli.main(["--table", str(tmp_path / "nope.json")]) == 2


def test_root_that_is_a_file_is_fail_closed_2(tmp_path):
    table = write_table(tmp_path, clean_table())
    assert cli.main(["--root", str(table)]) == 2


def test_protected_tree_is_fail_closed_2(tmp_path):
    protected = tmp_path / "ZWork"
    protected.mkdir()
    assert cli.main(["--root", str(protected)]) == 2


def test_zero_tables_is_fail_closed_2(tmp_path):
    (tmp_path / "notes.json").write_text("{}", encoding="utf-8")
    assert cli.main(["--root", str(tmp_path)]) == 2


def test_output_inside_scanned_set_is_fail_closed_2(tmp_path):
    table = write_table(tmp_path, clean_table())
    assert cli.main(["--table", str(table), "--json-out", str(table)]) == 2


def test_base_url_default_used_when_table_omits_it(tmp_path):
    doc = {"routes": [{"path": "index.html"}, {"path": "about.html"}]}
    rc, payload = audit(tmp_path, doc)
    assert rc == 0
    keys = {e["key"] for e in payload["entries"]}
    assert keys == {
        "https://jonathonhendersonphd.com/index.html",
        "https://jonathonhendersonphd.com/about.html",
    }


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        failures = 0
        for name, fn in sorted(globals().items()):
            if not name.startswith("test_"):
                continue
            case = Path(tmp) / name
            case.mkdir()
            try:
                fn(case)
            except AssertionError as exc:
                failures += 1
                print(f"FAIL {name}: {exc}")
        print(f"{'FAILED' if failures else 'OK'}: {failures} failing")
        sys.exit(1 if failures else 0)
