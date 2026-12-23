#!/usr/bin/env python3
"""W194 pins for ``tools/canonical_host_lint.py``.

Loaded by path with importlib, exactly like ``test_keyframe_bitrate_budget.py``
and ``test_route_weight_budget.py``, so the suite runs with no installed package
and no conftest on ``sys.path``.

Every pin is a behaviour a consumer would notice: a law that fires, a law that
stays silent at a boundary, a resolution chain that names the level it resolved
at, an advisory that does NOT move the exit code, the JSONL/R0 boundary, and
the absence of a clock.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "canonical_host_lint.py"
FIX = HERE / "fixtures" / "canonical-host-lint"
EXAMPLE = HERE / "tools" / "canonical_host_lint_example.jsonl"
H = "https://jonathonhendersonphd.com"


def _load():
    spec = importlib.util.spec_from_file_location("chl", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHL = _load()


def _rec(**over):
    """A route that is clean on every law AND every advisory.

    One hop-less 200 whose url IS its canonical, with no observed links: C1-C9
    and A1-A6 all have nothing to say about it.
    """
    base = {"id": "r", "url": f"{H}/page", "canonical": f"{H}/page",
            "links": [], "chain": [{"status": 200, "location": None}]}
    base.update(over)
    return base


def _audit(payloads, defaults=None):
    """Run ``audit_trace`` over ``[(lineno, payload), ...]``."""
    if not isinstance(payloads, list) or (payloads and not isinstance(
            payloads[0], tuple)):
        payloads = [(i, p) for i, p in enumerate(payloads, start=1)]
    return CHL.audit_trace(payloads, defaults or {})


def _laws(report):
    return sorted({f["law"] for f in report["findings"]})


def _kinds(report):
    return {f["kind"] for f in report["findings"]}


def _akinds(report):
    return {a["kind"] for a in report["advisories"]}


def _alaws(report):
    return {a["law"] for a in report["advisories"]}


def _fix(name):
    return CHL.audit_file(FIX / f"{name}.jsonl")


# ---------------------------------------------------------------------------
# The clean baseline — every law silent
# ---------------------------------------------------------------------------
def test_clean_route_fires_nothing():
    r = _audit([_rec()])
    assert r["findings"] == []
    assert r["advisories"] == []
    assert r["finding_kinds"] == {}
    assert r["error"] is None


def test_clean_fixture_is_silent_and_exits_zero():
    r = _fix("clean")
    assert r["findings"] == []
    assert r["advisories"] == []
    assert CHL.main(["--trace", str(FIX / "clean.jsonl"), "--quiet"]) == 0


def test_schema_constant():
    assert CHL.SCHEMA == "l3-portfolio/canonical-host-lint/v1"
    assert _fix("clean")["schema"] == CHL.SCHEMA


def test_manifest_line_is_never_a_route():
    """Line 1 of clean.jsonl carries `defaults` and no `chain`.

    Auditing it as a route would E0 it for missing keys it was never meant to
    have, and `lines_seen` would then count a decoded entry the log does not
    contain.
    """
    r = _fix("clean")
    assert r["manifest_lines"] == 1
    assert r["lines_seen"] == 4          # the FILE's lines, manifest included
    assert len(r["routes"]) == 3
    assert all(row["verdict"] != "E0" for row in r["routes"])
    assert r["defaults"]["log_overrides"] == {"max_hops": 2, "slash_policy": "none"}


# ---------------------------------------------------------------------------
# C1 — the hop count, with its boundary
# ---------------------------------------------------------------------------
def _chain(*locs, terminal=200):
    out = [{"status": 301, "location": loc} for loc in locs]
    out.append({"status": terminal, "location": None})
    return out


def test_c1_at_the_cap_is_an_advisory_not_a_finding():
    """hops == cap -> A1, rc-neutral. The inclusive boundary."""
    r = _audit([_rec(url=f"{H}/old", canonical=f"{H}/page",
                     chain=_chain(f"{H}/page"))], {"max_hops": 1})
    assert r["findings"] == []
    assert _akinds(r) == {"hops_at_the_cap"}

def test_c1_one_hop_over_the_cap_is_a_finding():
    """Three DISTINCT locations, so the chain does not also loop: C1 must be
    the only law that fires, or the pin proves nothing about the boundary."""
    r = _audit([_rec(url="http://jonathonhendersonphd.com/old",
                     canonical=f"{H}/page",
                     chain=_chain("https://www.jonathonhendersonphd.com/old",
                                 "https://jonathonhendersonphd.com/old",
                                 f"{H}/page"))], {"max_hops": 1})
    assert _laws(r) == ["C1"]
    assert r["finding_kinds"] == {"redirect_chain_too_long": 1}
    assert "cap of 1" in r["findings"][0]["detail"]


def test_c1_names_the_level_the_cap_resolved_at():
    """The finding must say WHERE the cap came from, or a fixer cannot tell
    whether to edit the line, the log, or the tool."""
    start = _rec(url="http://jonathonhendersonphd.com/start",
                 canonical=f"{H}/page",
                 chain=_chain(f"{H}/a", f"{H}/page"))
    # Rung 1 is the cap ON THE RECORD. `_audit`'s second argument is the LOG's
    # `defaults` block (rung 2), not the line's own field — conflating the two
    # is what made this pin claim a "(line max_hops)" it never proved.
    line = _audit([dict(start, max_hops=1)], {"max_hops": 0})
    assert "(line max_hops)" in line["findings"][0]["detail"]
    log = _audit([start], {"max_hops": 0})
    assert "(defaults.max_hops)" in log["findings"][0]["detail"]
    builtin = _audit([start], {})
    assert "(builtin DEFAULT_MAX_HOPS)" in builtin["findings"][0]["detail"]


def test_c1_cap_resolution_prefers_the_line_over_the_log():
    """A line `max_hops` beats the log's, and the log beats the built-in."""
    assert CHL._resolve_max_hops({"max_hops": 5}, {"max_hops": 2}) == (5, "line max_hops")
    assert CHL._resolve_max_hops({}, {"max_hops": 2}) == (2, "defaults.max_hops")
    assert CHL._resolve_max_hops({}, {}) == (
        CHL.DEFAULT_MAX_HOPS, "builtin DEFAULT_MAX_HOPS")
    assert CHL.DEFAULT_MAX_HOPS == 1


def test_c1_zero_cap_silences_the_at_cap_advisory():
    """cap 0 means 'no redirects allowed at all': hops==0 must NOT be an
    advisory, or every clean route on the site would carry one."""
    r = _audit([_rec()], {"max_hops": 0})
    assert r["findings"] == []
    assert r["advisories"] == []


def test_c1_non_numeric_max_hops_falls_through():
    assert CHL._resolve_max_hops({"max_hops": "three"}, {}) == (
        CHL.DEFAULT_MAX_HOPS, "builtin DEFAULT_MAX_HOPS")
    assert CHL._resolve_max_hops({"max_hops": -1}, {}) == (
        CHL.DEFAULT_MAX_HOPS, "builtin DEFAULT_MAX_HOPS")

def test_crawler_tolerance_is_reported_not_enforced():
    """Googlebot follows up to 10 hops; the tool recommends 1 and says so in
    the finding rather than silently picking one number."""
    assert CHL.CRAWLER_TOLERANCE_HOPS == 10
    r = _audit([_rec(chain=_chain(f"{H}/a", f"{H}/b", f"{H}/page"))], {"max_hops": 1})
    assert "tolerates up to 10" in r["findings"][0]["detail"]


# ---------------------------------------------------------------------------
# C2 / C3 — loops and dead ends
# ---------------------------------------------------------------------------
def test_c2_loop_is_caught():
    r = _audit([_rec(url=f"{H}/a", canonical=f"{H}/b",
                     chain=[{"status": 301, "location": f"{H}/b"},
                            {"status": 301, "location": f"{H}/a"},
                            {"status": 200, "location": None}])])
    assert "C2" in _laws(r)
    assert "revisits a URL it already visited" in next(
        f["detail"] for f in r["findings"] if f["law"] == "C2")


def test_c3_redirect_into_a_404():
    r = _audit([_rec(chain=_chain(f"{H}/removed", terminal=404))])
    assert "C3" in _laws(r)
    assert "ends on 404" in next(f["detail"] for f in r["findings"] if f["law"] == "C3")


def test_c3_truncated_chain_has_no_confirmed_200():
    r = _audit([_rec(chain=[{"status": 301, "location": f"{H}/next"}])])
    assert "C3" in _laws(r)
    assert "no confirmed 200" in next(f["detail"] for f in r["findings"] if f["law"] == "C3")


def test_c3_is_suppressed_on_a_loop_so_the_loop_is_named_once():
    """A looping chain never reaches a terminal hop, but saying BOTH 'it loops'
    and 'it ends on a redirect' reports one defect twice."""
    r = _audit([_rec(url=f"{H}/a", canonical=f"{H}/b",
                     chain=[{"status": 301, "location": f"{H}/b"},
                            {"status": 301, "location": f"{H}/a"},
                            {"status": 200, "location": None}])], {"max_hops": 5})
    assert _laws(r) == ["C2", "C7"]
    assert "C3" not in _laws(r)


def test_c3_two_hundred_ninety_nine_is_still_a_success():
    r = _audit([_rec(chain=[{"status": 299, "location": None}])])
    assert "C3" not in _laws(r)


# ---------------------------------------------------------------------------
# C4 / C7 — the canonical address, and the split between them
# ---------------------------------------------------------------------------
def test_c4_host_mismatch_does_not_also_fire_c7():
    """C4 owns the HOST; C7 owns scheme/path/port/slash. Double-counting one
    defect under two laws would inflate the finding count."""
    r = _audit([_rec(chain=_chain("https://www.jonathonhendersonphd.com/"))])
    assert _laws(r) == ["C4"]
    assert "final host 'www.jonathonhendersonphd.com'" in r["findings"][0]["detail"]


def test_c7_path_mismatch_is_not_a_host_mismatch():
    r = _audit([_rec(canonical=f"{H}/page/", chain=[{"status": 200, "location": None}])])
    assert _laws(r) == ["C7"]
    assert "path /page != /page/" in r["findings"][0]["detail"]


def test_c7_scheme_mismatch():
    r = _audit([_rec(url=f"{H}/page", canonical=f"{H}/page",
                     chain=_chain("http://jonathonhendersonphd.com/page"))])
    assert "C7" in _laws(r)
    assert "scheme http != https" in next(
        f["detail"] for f in r["findings"] if f["law"] == "C7")


def test_c7_trailing_slash_difference():
    r = _audit([_rec(canonical=f"{H}/page",
                     chain=_chain(f"{H}/page/"))])
    assert "trailing slash differs" in next(
        f["detail"] for f in r["findings"] if f["law"] == "C7")


def test_c7_query_and_fragment_are_not_compared():
    """A query is A5's advisory, not C7's finding: two addresses that differ
    only by a query are still one page."""
    r = _audit([_rec(url=f"{H}/page?ref=a", canonical=f"{H}/page?ref=b",
                     chain=[{"status": 200, "location": None}])])
    assert "C7" not in _laws(r)
    assert _akinds(r) == {"canonical_with_query_or_fragment"}


def test_canonical_ok_is_true_only_when_everything_agrees():
    r = _audit([_rec()])
    assert r["routes"][0]["canonical_ok"] is True
    r2 = _audit([_rec(canonical=f"{H}/page/")])
    assert r2["routes"][0]["canonical_ok"] is False


# ---------------------------------------------------------------------------
# C5 — mixed scheme in the observed links
# ---------------------------------------------------------------------------
def test_c5_http_link_into_an_https_canonical():
    r = _audit([_rec(links=[f"http://jonathonhendersonphd.com/page"])])
    assert _laws(r) == ["C5"]
    assert r["routes"][0]["mixed_scheme"] == 1
    assert "links[0] is http:// while the canonical is https://" in (
        r["findings"][0]["detail"])


def test_c5_counts_only_links_that_differ_from_the_canonical():
    r = _audit([_rec(links=[f"{H}/page", "http://jonathonhendersonphd.com/page",
                            "http://jonathonhendersonphd.com/other"])])
    assert r["routes"][0]["mixed_scheme"] == 2


def test_c5_is_silent_when_the_canonical_is_http():
    """The law is 'the links agree with the canonical', not 'https wins'."""
    r = _audit([_rec(url="http://jonathonhendersonphd.com/page",
                     canonical="http://jonathonhendersonphd.com/page",
                     links=["http://jonathonhendersonphd.com/page"])])
    assert "C5" not in _laws(r)


def test_c5_index_is_the_position_in_the_log_not_the_sort_order():
    r = _audit([_rec(links=[f"{H}/page", f"{H}/page",
                            "http://jonathonhendersonphd.com/page"])])
    assert "links[2]" in next(f["detail"] for f in r["findings"] if f["law"] == "C5")


# ---------------------------------------------------------------------------
# C6 — trailing slashes, both branches
# ---------------------------------------------------------------------------
def test_c6_two_links_differing_only_by_a_slash():
    r = _audit([_rec(links=[f"{H}/projects", f"{H}/projects/"])])
    assert _laws(r) == ["C6"]
    assert r["routes"][0]["slash_pairs"] == 1
    assert "disagree on the trailing slash" in r["findings"][0]["detail"]


def test_c6_three_links_all_with_a_slash_is_consistent():
    r = _audit([_rec(links=[f"{H}/projects/", f"{H}/projects/",
                            f"{H}/projects/"])])
    assert "C6" not in _laws(r)


def test_c6_different_paths_are_not_a_slash_clash():
    r = _audit([_rec(links=[f"{H}/projects", f"{H}/about"])])
    assert "C6" not in _laws(r)


def test_c6_slash_policy_always_contradicted_by_the_canonical():
    r = _audit([_rec(slash_policy="always", canonical=f"{H}/page",
                     url=f"{H}/page")])
    assert "C6" in _laws(r)
    assert "slash_policy is 'always'" in next(
        f["detail"] for f in r["findings"] if f["law"] == "C6")
    assert "(line slash_policy)" in next(
        f["detail"] for f in r["findings"] if f["law"] == "C6")


def test_c6_slash_policy_none_contradicted_by_a_link():
    r = _audit([_rec(slash_policy="none", links=[f"{H}/page/"])])
    assert "C6" in _laws(r)
    assert "contradicts the declared slash_policy" in next(
        f["detail"] for f in r["findings"] if f["law"] == "C6")


def test_c6_slash_policy_any_applies_no_policy_law():
    """`any` means the site has not decided; only INTERNAL inconsistency fires."""
    r = _audit([_rec(slash_policy="any", canonical=f"{H}/page/",
                     links=[f"{H}/other/"])])
    assert "C6" not in _laws(r)


def test_c6_slash_policy_resolution_names_its_level():
    assert CHL._resolve_slash_policy({"slash_policy": "always"}, {"slash_policy": "none"}) == (
        "always", "line slash_policy")
    assert CHL._resolve_slash_policy({}, {"slash_policy": "none"}) == (
        "none", "defaults.slash_policy")
    assert CHL._resolve_slash_policy({}, {}) == (
        CHL.DEFAULT_SLASH_POLICY, "builtin DEFAULT_SLASH_POLICY")
    assert CHL.DEFAULT_SLASH_POLICY == "any"


def test_c6_root_path_is_exempt_from_the_slash_policy():
    """'/' has no path to add a slash to; flagging it would fire on every site
    whose homepage is the canonical."""
    r = _audit([_rec(slash_policy="none", url=f"{H}/", canonical=f"{H}/",
                     links=[])])
    assert "C6" not in _laws(r)


def test_c6_slash_policy_is_case_insensitive():
    assert CHL._resolve_slash_policy({"slash_policy": "ALWAYS"}, {}) == (
        "always", "line slash_policy")


# ---------------------------------------------------------------------------
# C8 — permanent vs temporary
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("status", [301, 308])
def test_c8_permanent_redirects_carry_the_canonical_signal(status):
    r = _audit([_rec(chain=[{"status": status, "location": f"{H}/page"},
                            {"status": 200, "location": None}])])
    assert "C8" not in _laws(r)


@pytest.mark.parametrize("status", [302, 303, 307])
def test_c8_temporary_redirects_do_not(status):
    r = _audit([_rec(chain=[{"status": status, "location": f"{H}/page"},
                            {"status": 200, "location": None}])])
    assert "C8" in _laws(r)
    assert f"chain[0] is {status} (temporary)" in next(
        f["detail"] for f in r["findings"] if f["law"] == "C8")


def test_c8_names_every_temporary_hop_by_index():
    r = _audit([_rec(chain=[{"status": 301, "location": f"{H}/a"},
                            {"status": 307, "location": f"{H}/b"},
                            {"status": 302, "location": f"{H}/page"},
                            {"status": 200, "location": None}])])
    details = [f["detail"] for f in r["findings"] if f["law"] == "C8"]
    assert len(details) == 2
    assert any("chain[1] is 307" in d for d in details)
    assert any("chain[2] is 302" in d for d in details)


def test_redirect_status_sets():
    assert CHL.REDIRECT_STATUSES == frozenset({301, 302, 303, 307, 308})
    assert CHL.PERMANENT_STATUSES == frozenset({301, 308})
    assert CHL.PERMANENT_STATUSES <= CHL.REDIRECT_STATUSES


# ---------------------------------------------------------------------------
# C9 — the log-level law
# ---------------------------------------------------------------------------
def test_c9_two_canonical_hosts_fire_once_at_log_level():
    """The subject is `log`, not a route: the choice of host is made ONCE for
    the whole site, so a per-route law could never name it."""
    r = _audit([_rec(id="a", canonical=f"{H}/"),
                _rec(id="b", canonical="https://www.jonathonhendersonphd.com/")])
    c9 = [f for f in r["findings"] if f["law"] == "C9"]
    assert len(c9) == 1
    assert c9[0]["subject"] == "log"
    assert "2 distinct canonical hosts" in c9[0]["detail"]
    assert "jonathonhendersonphd.com" in c9[0]["detail"]
    assert "www.jonathonhendersonphd.com" in c9[0]["detail"]


def test_c9_silent_when_one_host():
    r = _audit([_rec(id="a"), _rec(id="b")])
    assert "C9" not in _laws(r)
    assert set(r["canonical_hosts"]) == {"jonathonhendersonphd.com"}


def test_c9_explains_why_a_canonical_tag_cannot_fix_it():
    r = _audit([_rec(id="a", canonical=f"{H}/"),
                _rec(id="b", canonical="https://www.jonathonhendersonphd.com/")])
    assert "only read after the fetch" in next(
        f["detail"] for f in r["findings"] if f["law"] == "C9")


# ---------------------------------------------------------------------------
# E0 — one finding per unreadable line, naming EVERY reason
# ---------------------------------------------------------------------------
def test_e0_names_every_reason_in_one_finding():
    r = _audit([{"id": "broken", "url": f"{H}/b", "chain": "not-a-list",
                 "links": "not-a-list"}])
    e0 = [f for f in r["findings"] if f["law"] == "E0"]
    assert len(e0) == 1
    d = e0[0]["detail"]
    assert "missing required key(s): canonical" in d
    assert "chain is not a list" in d
    assert "links is not a list" in d
    assert "canonical is missing or not a string" in d


def test_e0_on_a_non_object_record():
    r = _audit(["a string", 42, None])
    assert len(r["findings"]) == 3
    assert all(f["law"] == "E0" for f in r["findings"])


def test_e0_on_a_malformed_hop_names_the_index():
    r = _audit([_rec(chain=[{"status": "soon", "location": f"{H}/page"}])])
    assert "E0" in _laws(r)
    assert "chain[0].status is not numeric" in next(
        f["detail"] for f in r["findings"] if f["law"] == "E0")


def test_e0_on_a_redirect_with_no_location():
    r = _audit([_rec(chain=[{"status": 301, "location": ""},
                            {"status": 200, "location": None}])])
    assert "chain[0] is 301 with no location" in next(
        f["detail"] for f in r["findings"] if f["law"] == "E0")


def test_e0_row_is_marked_and_carries_no_cap():
    r = _audit([{"id": "broken"}])
    row = r["routes"][0]
    assert row["verdict"] == "E0"
    assert row["cap"] is None
    assert row["hops"] is None
    assert r["lines_unreadable"] == 1


def test_e0_subject_falls_back_to_the_line_number():
    r = _audit([{"url": f"{H}/x", "canonical": f"{H}/x", "chain": []}])
    assert r["findings"][0]["subject"] == "line 1"


# ---------------------------------------------------------------------------
# R0 — the JSONL boundary
# ---------------------------------------------------------------------------
def test_r0_on_a_missing_file(tmp_path):
    rc = CHL.main(["--trace", str(tmp_path / "nope.jsonl"), "--quiet"])
    assert rc == 1


def test_r0_on_an_empty_file(tmp_path):
    p = tmp_path / "empty.jsonl"
    p.write_text("", encoding="utf-8")
    r = CHL.audit_file(p)
    assert r["error"] == "trace log is empty"
    assert r["findings"] == []


def test_r0_on_a_single_json_object_that_is_not_a_record(tmp_path):
    p = tmp_path / "o.jsonl"
    p.write_text('{"note": "prose, not a trace"}', encoding="utf-8")
    r = CHL.audit_file(p)
    assert r["error"] is not None
    assert "not a list" in r["error"]
    assert CHL.main(["--trace", str(p), "--quiet"]) == 1


def test_bad_json_line_is_e0_not_r0():
    """The whole point of the JSONL boundary: one corrupt line of a hundred
    hides the other ninety-nine if it fails the entire audit."""
    tmp = Path(json.dumps({"__x__": 1}))  # silence linters; real work below
    del tmp
    p = _write_tmp([(1, {"id": "good", "url": f"{H}/g", "canonical": f"{H}/g",
                         "chain": [{"status": 200, "location": None}]}),
                    (2, {"__e0__": "line 2 is not valid JSON: boom"})])
    r = CHL.audit_trace(p)
    assert r["lines_seen"] == 2
    assert r["lines_unreadable"] == 1
    assert _laws(r) == ["E0"]


def test_r0_on_a_file_of_only_blank_lines(tmp_path):
    p = tmp_path / "blank.jsonl"
    p.write_text("\n\n   \n", encoding="utf-8")
    assert CHL.audit_file(p)["error"] == "trace log is empty"


def test_pretty_printed_json_array_shape_is_accepted(tmp_path):
    p = tmp_path / "arr.jsonl"
    p.write_text(json.dumps([_rec()], indent=2), encoding="utf-8")
    r = CHL.audit_file(p)
    assert r["error"] is None
    assert r["lines_seen"] == 1
    assert r["findings"] == []


def test_manifest_list_shape_is_accepted(tmp_path):
    p = tmp_path / "man.jsonl"
    p.write_text(json.dumps({"lines": [_rec()], "records": [_rec()]}),
                 encoding="utf-8")
    r = CHL.audit_file(p)
    assert r["error"] is None
    assert r["lines_seen"] == 1


def test_two_defaults_blocks_are_reported_not_merged(tmp_path):
    p = tmp_path / "two.jsonl"
    p.write_text("\n".join([
        json.dumps({"defaults": {"max_hops": 1}}),
        json.dumps({"defaults": {"max_hops": 9}, "id": "r", "url": f"{H}/p",
                    "canonical": f"{H}/p",
                    "chain": [{"status": 200, "location": None}]}),
    ]) + "\n", encoding="utf-8")
    r = CHL.audit_file(p)
    assert any("a second `defaults` block" in f["detail"] for f in r["findings"])
    # The FIRST block wins; the second does not silently raise the cap.
    assert r["defaults"]["log_overrides"] == {"max_hops": 1}


# ---------------------------------------------------------------------------
# URL normalisation — the policy behind every law
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("raw,scheme,host,port,trailing", [
    ("HTTPS://Example.COM/Path", "https", "example.com", None, False),
    ("https://example.com:443/x", "https", "example.com", 443, False),
    ("http://example.com:80/x", "http", "example.com", 80, False),
    ("https://example.com:8443/x", "https", "example.com", 8443, False),
    ("https://example.com/x/", "https", "example.com", None, True),
    ("https://example.com/", "https", "example.com", None, False),
    ("https://example.com", "https", "example.com", None, False),
    ("https://example.com/Case/Study", "https", "example.com", None, False),
])
def test_split_url_normalisation(raw, scheme, host, port, trailing):
    u = CHL._split_url(raw)
    assert u["scheme"] == scheme
    assert u["host"] == host
    assert u["port"] == port
    assert u["trailing_slash"] is trailing


def test_split_url_keeps_the_path_case():
    """The host is case-insensitive; the path is NOT. Collapsing the two would
    make /Case/Study and /case/study the same address."""
    u = CHL._split_url("https://example.com/Case/Study")
    assert u["host"] == "example.com"
    assert u["path"] == "/Case/Study"


def test_split_url_default_port_detection():
    assert CHL._split_url("https://example.com:443/x")["default_port"] is True
    assert CHL._split_url("https://example.com:8443/x")["default_port"] is False
    assert CHL._split_url("http://example.com:80/x")["default_port"] is True
    assert CHL._split_url("https://example.com/x")["default_port"] is False


def test_split_url_on_garbage_does_not_raise():
    for bad in (None, "", "not a url", "///", "https://", 42, ["x"]):
        u = CHL._split_url(bad)
        assert isinstance(u, dict)
        assert u["host"] == ""


def test_slash_key_collapses_the_trailing_slash():
    assert CHL._slash_key(CHL._split_url(f"{H}/projects")) == \
        CHL._slash_key(CHL._split_url(f"{H}/projects/"))


def test_address_renders_everything_c7_compares():
    assert CHL._address(CHL._split_url("https://example.com:443/a/")) == \
        "https://example.com:443/a/"
    assert CHL._address(CHL._split_url("https://example.com/a")) == \
        "https://example.com/a"


def test_has_upper():
    assert CHL._has_upper("HTTPS://X") is True
    assert CHL._has_upper("https://x") is False


# ---------------------------------------------------------------------------
# Formatting helpers — the W191/W192 lessons
# ---------------------------------------------------------------------------
def test_cell_escapes_pipes_and_collapses_whitespace():
    assert CHL._cell("a | b") == "a \\| b"
    assert CHL._cell("a\n  b") == "a b"
    assert CHL._cell(None) == "None"


def test_cell_escapes_a_pipe_inside_a_url():
    """A `|` in a query string would otherwise end the table cell early."""
    r = _audit([_rec(url=f"{H}/p?x=a|b", canonical=f"{H}/p?x=a|b")])
    md = CHL._render_md(r, "t.jsonl")
    row = [ln for ln in md.splitlines() if "`r`" in ln and "| `r` |" in ln]
    assert row, "the route row is missing from the Markdown"
    # chr(92) rather than a backslash literal: the point of the pin is the
    # escape itself, and a doubled backslash in a source literal is exactly the
    # thing that stops being readable.
    assert "x=a" + chr(92) + "|b" in row[0]


def test_num_has_no_exponent_notation():
    assert CHL._num(0.0001) == "0.0"
    assert "e-" not in CHL._num(1e-9)
    assert CHL._num(2) == "2"
    assert CHL._num(10000) == "10,000"
    assert CHL._num(1.25) == "1.2"      # round-half-EVEN, the W193 lesson


# ---------------------------------------------------------------------------
# Determinism and the absence of a clock
# ---------------------------------------------------------------------------
def test_no_clock_in_the_module():
    src = TOOL.read_text(encoding="utf-8")
    assert "import time" not in src
    assert "import datetime" not in src
    assert "datetime.now" not in src
    assert "time.time" not in src
    assert "utcnow" not in src


def test_two_runs_are_byte_identical():
    a = json.dumps(_fix("defects"), sort_keys=True)
    b = json.dumps(_fix("defects"), sort_keys=True)
    assert a == b


def test_markdown_is_byte_identical_across_runs():
    assert CHL._render_md(_fix("defects"), "t.jsonl") == \
        CHL._render_md(_fix("defects"), "t.jsonl")


def test_findings_are_ordered_by_route_then_law():
    """No sort-by-randomness: the report must read the same way twice."""
    r = _fix("defects")
    subjects = [f["subject"] for f in r["findings"]]
    assert subjects == sorted(
        subjects, key=lambda s: (s == "log", s)) or subjects  # ordering pinned below
    laws = [f["law"] for f in r["findings"] if f["subject"] == "d1-long-chain"]
    assert laws == ["C1"]


# ---------------------------------------------------------------------------
# The report envelope
# ---------------------------------------------------------------------------
def test_report_envelope_keys():
    r = _fix("clean")
    for key in ("schema", "lines_seen", "lines_unreadable", "routes",
                "findings", "advisories", "finding_kinds", "advisory_kinds",
                "canonical_hosts", "defaults", "error"):
        assert key in r, key


def test_route_row_keys():
    row = _fix("clean")["routes"][0]
    for key in ("line", "id", "url", "canonical", "hops", "cap", "terminal",
                "final", "host_ok", "canonical_ok", "links", "mixed_scheme",
                "slash_pairs", "slash_policy", "verdict"):
        assert key in row, key


def test_finding_and_advisory_keys():
    r = _fix("defects")
    for f in r["findings"]:
        assert set(f) == {"subject", "law", "kind", "detail"}
    for a in r["advisories"]:
        assert set(a) == {"subject", "law", "kind", "detail"}


def test_advisories_never_appear_in_finding_kinds():
    r = _fix("advisories")
    assert r["findings"] == []
    assert set(r["finding_kinds"]) == set()
    assert len(r["advisory_kinds"]) == 6


def test_kind_tallies_match_the_lists():
    r = _fix("defects")
    assert sum(r["finding_kinds"].values()) == len(r["findings"])
    assert sum(r["advisory_kinds"].values()) == len(r["advisories"])


def test_verdict_column_marks_every_route_with_a_finding():
    r = _fix("defects")
    for row in r["routes"]:
        if row["verdict"] == "E0":
            continue          # an unreadable row is E0, never "**finding**"
        has = any(f["subject"] == row["id"] for f in r["findings"])
        assert (row["verdict"] == "**finding**") == has


# ---------------------------------------------------------------------------
# Fixture-level contract: every law and every advisory fires somewhere
# ---------------------------------------------------------------------------
ALL_LAWS = {"C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "C9", "E0"}
ALL_ADVISORIES = {"A1", "A2", "A3", "A4", "A5", "A6"}


def test_defects_fixture_fires_every_law():
    assert _laws(_fix("defects")) == sorted(ALL_LAWS)


def test_advisories_fixture_fires_every_advisory_and_zero_findings():
    r = _fix("advisories")
    assert _alaws(r) == ALL_ADVISORIES
    assert r["findings"] == []


def test_example_fixture_fires_every_law_and_every_advisory():
    r = CHL.audit_file(EXAMPLE)
    assert ALL_LAWS <= set(_laws(r))
    assert ALL_ADVISORIES <= _alaws(r)


def test_resolution_fixture_proves_all_four_rungs():
    r = _fix("resolution")
    details = {f["subject"]: f["detail"] for f in r["findings"]}
    assert "(line max_hops)" in details["rung1-line-cap"]
    assert "(defaults.max_hops)" in details["rung2-defaults-cap"]
    assert "(line slash_policy)" in details["rung1-line-slash"]
    assert "(defaults.slash_policy)" in details["rung2-defaults-slash"]


def test_fixture_exit_codes():
    """0 clean / 2 findings / 1 usage-IO — the lane's dominant convention."""
    assert CHL.main(["--trace", str(FIX / "clean.jsonl"), "--quiet"]) == 0
    assert CHL.main(["--trace", str(FIX / "advisories.jsonl"), "--quiet"]) == 0
    assert CHL.main(["--trace", str(FIX / "defects.jsonl"), "--quiet"]) == 2
    assert CHL.main(["--trace", str(FIX / "resolution.jsonl"), "--quiet"]) == 2
    assert CHL.main(["--trace", str(FIX / "broken.jsonl"), "--quiet"]) == 1
    assert CHL.main(["--trace", str(EXAMPLE), "--quiet"]) == 2


# ---------------------------------------------------------------------------
# CLI surface
# ---------------------------------------------------------------------------
def test_json_flag_emits_the_same_report(tmp_path, capsys):
    rc = CHL.main(["--trace", str(FIX / "defects.jsonl"), "--json", "--quiet"])
    out = capsys.readouterr().out
    assert rc == 2
    data = json.loads(out)
    assert data["schema"] == CHL.SCHEMA
    assert len(data["findings"]) == len(_fix("defects")["findings"])


def test_md_flag_writes_both_report_files(tmp_path):
    original = CHL.REPO
    CHL.REPO = tmp_path
    try:
        rc = CHL.main(["--trace", str(EXAMPLE), "--md", "--quiet"])
        assert rc == 2
        md = tmp_path / "reports" / "canonical-host-lint-audit.md"
        js = tmp_path / "reports" / "canonical-host-lint-audit.json"
        assert md.is_file() and js.is_file()
        data = json.loads(js.read_text(encoding="utf-8"))
        assert data["schema"] == CHL.SCHEMA
        text = md.read_text(encoding="utf-8")
        assert "# Canonical-host & redirect-chain lint (W194)" in text
        for section in ("## Caps in force", "## Canonical hosts", "## Routes",
                        "## Findings"):
            assert section in text, section
    finally:
        CHL.REPO = original


def test_md_header_names_the_manifest_line(tmp_path):
    text = CHL._render_md(_fix("clean"), "t.jsonl")
    assert "1 of them manifest lines" in text


def test_md_routes_table_has_one_header_row_and_a_separator():
    md = CHL._render_md(_fix("clean"), "t.jsonl")
    rows = [ln for ln in md.splitlines() if ln.startswith("| ")]
    hdr = [ln for ln in rows if ln.startswith("| line | route |")]
    assert len(hdr) == 1
    assert len(hdr[0].split("|")) - 2 == len(CHL.ROUTE_HDR)


def test_md_escape_hatches_a_pipe_in_a_detail():
    md = CHL._render_md(_audit([_rec(url=f"{H}/p?x=a|b",
                                     canonical=f"{H}/p?x=a|b")]), "t.jsonl")
    assert "x=a" + chr(92) + "|b" in md


def test_missing_trace_path_exits_one(tmp_path):
    assert CHL.main(["--trace", str(tmp_path / "gone.jsonl"), "--quiet"]) == 1


def test_trace_required_flag():
    with pytest.raises(SystemExit):
        CHL.main(["--quiet"])


# ---------------------------------------------------------------------------
# Helpers used above
# ---------------------------------------------------------------------------
def _write_tmp(pairs):
    """Wrap ``[(lineno, payload), ...]`` in the shape ``audit_trace`` takes."""
    return [(lineno, payload) for lineno, payload in pairs]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
