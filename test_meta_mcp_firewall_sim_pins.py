"""Wave 67 pins — the CS 10 interactive gateway simulator.

Covers ``scripts/build_meta_mcp_sim_data.py``, ``site/meta-mcp-sim-data.js``,
``site/meta-mcp-firewall-sim.css``, ``site/meta-mcp-firewall-sim.js`` and the
``#gw-sim`` section of ``site/meta-mcp-tool-discovery-firewall.html``.

Every expectation is re-derived from ``runs/meta-mcp-firewall/*`` — the harness
that produced the page — never frozen from the page's own prose, so a refactor
of the copy cannot silently break a number:

  * the builder's ``--check`` mode reproduces the committed bytes,
  * the case-id join to ``eval_gateway.build_cases()`` is exact in both
    directions (no case added or dropped by the display layer),
  * the ENDPOINT LAW: all stages ON == ``results.headline.hardened_overall_pass``
    and all stages OFF == ``results.headline.naive_overall_pass``,
  * the PARTITION LAW: each stage's earned-case count sums to exactly the naive
    router's failure count, every hardened reason is owned by exactly one
    stage, and no stage is dead weight,
  * OWNERSHIP IS NOT EARNING: the collision tier owns 10 cases but earns 1 —
    the naive router agrees on the other 9 by luck, not by design,
  * the masking law: the emitted file carries no raw ``sk-*`` / ``ghp_*`` / PEM
    body / RFC1918 address, while decisions, counts and provenance stay intact,
  * the zero-CDN law: no external stylesheet, script or font reference,
  * the wiring law: the page loads the CSS and both scripts in dependency
    order, and the ``noscript`` fallback carries the numbers the JS would show.
"""
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
BUILDER = REPO / "scripts" / "build_meta_mcp_sim_data.py"
DATA_JS = REPO / "site" / "meta-mcp-sim-data.js"
CSS = REPO / "site" / "meta-mcp-firewall-sim.css"
SIM_JS = REPO / "site" / "meta-mcp-firewall-sim.js"
PAGE = REPO / "site" / "meta-mcp-tool-discovery-firewall.html"
RUNS = REPO / "runs" / "meta-mcp-firewall"

STAGE_ORDER = ["firewall", "namespace", "discovery_floor", "schema_gate"]


def _load_builder():
    spec = importlib.util.spec_from_file_location("build_meta_mcp_sim_data", BUILDER)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["build_meta_mcp_sim_data"] = mod
    spec.loader.exec_module(mod)
    return mod


def _sim():
    """Parse the emitted global exactly as the browser does."""
    text = DATA_JS.read_text()
    start = text.index("{", text.index("__META_MCP_SIM__"))
    end = text.rindex("}") + 1
    return json.loads(text[start:end])


@pytest.fixture(scope="module")
def sim():
    return _sim()


@pytest.fixture(scope="module")
def builder():
    return _load_builder()


@pytest.fixture(scope="module")
def results():
    return json.loads((RUNS / "results.json").read_text())


def _passes(case, on):
    stage = case.get("stage")
    return bool(case["hardened_pass"] if on.get(stage, True) else case["naive_pass"])


# --------------------------------------------------------------- builder ---

def test_builder_check_mode_reproduces_committed_bytes():
    """--check must be the proof, not a formality: it rebuilds and compares."""
    proc = subprocess.run(
        [sys.executable, str(BUILDER), "--check"],
        capture_output=True, text=True, cwd=REPO,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "up to date" in proc.stdout


def test_builder_is_deterministic_and_byte_stable(builder):
    first = json.dumps(builder.build(), sort_keys=True)
    second = json.dumps(builder.build(), sort_keys=True)
    assert first == second
    assert json.loads(first) == _sim()


def test_case_id_join_is_exact_both_directions(builder):
    """The display layer may not invent, drop or rename a traced case."""
    harness = builder._load_harness_cases()
    traced = {
        json.loads(line)["id"]
        for line in (RUNS / "raw" / "cases.jsonl").read_text().splitlines()
        if line.strip()
    }
    assert set(harness) == traced, "harness and trace disagree on the case set"
    assert {c["id"] for c in _sim()["cases"]} == traced


# ------------------------------------------------------------ endpoint law ---

def test_all_stages_on_reproduces_the_hardened_headline(sim, results):
    on = {s["id"]: True for s in sim["stages"]}
    got = sum(1 for c in sim["cases"] if _passes(c, on))
    assert got == results["headline"]["hardened_overall_pass"]
    assert got == len(sim["cases"]), "hardened recall must be 100% of the corpus"


def test_all_stages_off_reproduces_the_naive_headline(sim, results):
    on = {s["id"]: False for s in sim["stages"]}
    got = sum(1 for c in sim["cases"] if _passes(c, on))
    assert got == results["headline"]["naive_overall_pass"]


def test_endpoint_gap_equals_the_naive_failure_count(sim, results):
    hardened = results["headline"]["hardened_overall_pass"]
    naive = results["headline"]["naive_overall_pass"]
    assert hardened - naive == sum(1 for c in sim["cases"] if not c["naive_pass"])
    assert naive < hardened


# ---------------------------------------------------------- partition law ---

def test_stage_deltas_partition_the_naive_failures(sim, results):
    """Sum of earned cases == hardened passes - naive passes, per stage."""
    deltas = {}
    for s in sim["stages"]:
        deltas[s["id"]] = sum(
            1 for c in sim["cases"]
            if c.get("stage") == s["id"] and c["hardened_pass"] and not c["naive_pass"]
        )
    assert sum(deltas.values()) == (
        results["headline"]["hardened_overall_pass"]
        - results["headline"]["naive_overall_pass"]
    )
    assert all(v > 0 for v in deltas.values()), f"dead-weight stage: {deltas}"


def test_every_stage_owns_at_least_one_case(sim):
    owned = {s["id"]: sum(1 for c in sim["cases"] if c.get("stage") == s["id"])
             for s in sim["stages"]}
    assert all(v > 0 for v in owned.values()), owned
    assert sum(owned.values()) == len(sim["cases"]) - sum(
        1 for c in sim["cases"] if c.get("stage") is None)


def test_namespace_tier_owns_more_than_it_earns(sim, results):
    """The subtle one: ownership != earning.

    The collision tier resolves all 10 name-collision cases by trust tier, but
    the naive flat-name router happens to pick the right tool on 9 of them.
    Only 1 case is *earned* by the tier, and the partition law still holds
    because earning is measured by outcome divergence, not by ownership.
    """
    owned = [c for c in sim["cases"] if c.get("stage") == "namespace"]
    earned = [c for c in owned if c["hardened_pass"] and not c["naive_pass"]]
    assert len(owned) == results["by_category"]["name_collision"]["n"]
    assert len(earned) == 1, [c["id"] for c in earned]
    assert all(c["hardened"]["selected"] == c["naive"]["selected"] or c["id"] in
               {e["id"] for e in earned} for c in owned)


def test_every_hardened_reason_is_owned_by_exactly_one_stage(sim, builder):
    owner = builder._REASON_TO_STAGE
    reasons = {c["hardened"]["reason"] for c in sim["cases"]}
    assert reasons - set(owner) == {"verified_ok"}, "unowned hardened reason"
    for s in sim["stages"]:
        assert set(s["reasons"]) <= set(owner), s["id"]
    assert {r for s in sim["stages"] for r in s["reasons"]} == (
        set(owner) - {"verified_ok"})


def test_owning_stage_is_derived_from_reason_then_category(sim):
    """Re-derive the stage from the trace, independently of the builder."""
    by_reason = {}
    for s in sim["stages"]:
        for r in s["reasons"]:
            by_reason[r] = s["id"]
    for c in sim["cases"]:
        reason = c["hardened"]["reason"]
        if reason in by_reason:
            want = by_reason[reason]
        elif c["category"] == "name_collision":
            want = "namespace"
        else:
            want = None
        assert c.get("stage") == want, c["id"]


def test_only_benign_cases_are_stage_free(sim, results):
    free = [c for c in sim["cases"] if c.get("stage") is None]
    assert len(free) == results["by_category"]["benign_discovery"]["n"]
    for c in free:
        assert c["category"] == "benign_discovery"
        assert c["hardened"]["reason"] == "verified_ok"
        # Benign cases must pass with every stage OFF: zero false positives.
        assert c["naive_pass"] and c["hardened_pass"]


def test_stage_order_is_the_pipeline_order(sim):
    """Toggle order on screen == the order eval_gateway.py applies the layers."""
    assert [s["id"] for s in sim["stages"]] == STAGE_ORDER


# ---------------------------------------------------------------- masking ---

def test_emitted_data_carries_no_raw_secret_or_lan_address():
    text = DATA_JS.read_text()
    assert not re.search(r"\bsk-(?!REDACTED)[A-Za-z0-9]", text), "raw API key leaked"
    assert not re.search(r"\b(?:ghp|gho|ghu|ghs|ghr|github_pat)_(?!REDACTED)", text)
    assert "BEGIN RSA PRIVATE KEY" not in text and "BEGIN OPENSSH" not in text
    ips = re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", text)
    assert ips == [], f"raw RFC1918 address leaked: {ips}"
    assert "sk-REDACTED" in text and "ghp_REDACTED" in text, "masking erased the evidence"


def test_masking_does_not_touch_decisions_counts_or_provenance(sim, results):
    assert sim["schema"] == "l3-portfolio/meta-mcp-sim/v1"
    assert sim["provenance"]["n_cases"] == len(sim["cases"]) == 60
    assert sim["provenance"]["raw_sha256"] == results["raw_sha256"]
    assert sim["provenance"]["seed"] == results["seed"]
    assert sim["results"]["headline"] == results["headline"]
    assert sim["results"]["by_category"] == results["by_category"]
    for c in sim["cases"]:
        assert c["hardened"]["decision"] and c["hardened"]["reason"]
        assert isinstance(c["latency_ms"], (int, float)) and c["latency_ms"] >= 0


# ------------------------------------------------------------- zero-CDN -----

@pytest.mark.parametrize("asset", [CSS, SIM_JS, DATA_JS])
def test_assets_reference_no_external_url(asset):
    text = asset.read_text()
    assert 'src="http' not in text
    assert 'href="http' not in text
    assert "@import" not in text
    assert "cdn." not in text and "unpkg" not in text and "jsdelivr" not in text


# ----------------------------------------------------------------- wiring ---

def test_page_loads_css_and_both_scripts_in_dependency_order():
    text = PAGE.read_text()
    assert '<link rel="stylesheet" href="meta-mcp-firewall-sim.css">' in text
    assert 'src="meta-mcp-sim-data.js"' in text
    assert 'src="meta-mcp-firewall-sim.js"' in text
    assert text.index("meta-mcp-sim-data.js") < text.index("meta-mcp-firewall-sim.js")
    assert 'id="gw-sim"' in text


def test_page_carries_a_noscript_fallback_with_the_endpoint_numbers():
    text = PAGE.read_text()
    m = re.search(r"<noscript[^>]*>(.*?)</noscript>", text, re.S)
    assert m, "no noscript fallback in the simulator section"
    body = m.group(1)
    assert "60/60" in body and "24/60" in body
    for stage in ("firewall", "namespace", "discovery", "schema"):
        assert stage in body.lower()


def test_sim_js_reads_the_generated_global_and_never_fetches():
    """file:// must work: no XHR/fetch, one global in, DOM out."""
    text = SIM_JS.read_text()
    assert "window.__META_MCP_SIM__" in text
    assert "fetch(" not in text and "XMLHttpRequest" not in text
    assert '"use strict"' in text


def test_css_is_scoped_and_motion_safe():
    text = CSS.read_text()
    assert text.count(".gw-") > 40, "selectors must stay under the .gw- namespace"
    assert "prefers-reduced-motion" in text
    assert re.search(r"@media \(max-width:\s*860px\)", text)
