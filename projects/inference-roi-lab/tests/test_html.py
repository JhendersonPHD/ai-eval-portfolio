"""HTML export: structure, self-containment, data roundtrip, determinism."""
import json
import re

from inference_roi import build_html, evaluate_suite

DATA_RE = re.compile(
    r'<script id="roi-data" type="application/json">(.*?)</script>', re.S
)


def _doc():
    return build_html(evaluate_suite())


def test_doctype_and_tail():
    doc = _doc()
    assert doc.startswith("<!doctype html>")
    assert doc.rstrip().endswith("</html>")


def test_self_contained_no_external_assets():
    doc = _doc()
    assert 'src="http' not in doc
    assert "href=\"http" not in doc
    assert "<link" not in doc
    # JS and data are inline
    assert "<script>" in doc


def test_payload_roundtrip():
    doc = _doc()
    m = DATA_RE.search(doc)
    assert m, "roi-data script tag missing"
    payload = json.loads(m.group(1))
    assert payload["seq_len"] == 4096
    assert len(payload["scenarios"]) == 7
    names = [s["name"] for s in payload["scenarios"]]
    assert names[0] == "baseline" and names[-1] == "combined"
    for s in payload["scenarios"]:
        assert s["monthly_cost_usd"] > 0
        assert s["max_concurrent"] >= 1
    assert payload["model"]["name"] == "llm-judge-7b-gqa"
    assert payload["prices"]["input_usd_per_mtok"] == 3.0


def test_every_scenario_named_in_html():
    doc = _doc()
    for r in evaluate_suite():
        assert r.name in doc


def test_dark_palette_embedded():
    doc = _doc()
    assert "#0d1117" in doc
    assert "color-scheme: dark" in doc


def test_determinism():
    a = _doc()
    b = _doc()
    assert a == b
    assert len(a) > 10_000  # actually rendered content


def test_interactive_hooks_present():
    doc = _doc()
    for hook in ("addEventListener", "mousemove", "tooltip", "btn-cost", "btn-conc"):
        assert hook in doc
