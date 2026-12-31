#!/usr/bin/env python3
"""Pin suite for tools/agent_trajectory_timeline.py (wave 208).

24 pins: schema + title escape, zero-CDN, determinism, envelope
(census/total/max/n_errors), width_pct law, step count + ids, ol
semantics, kind badge TEXT law, duration text + bar count law (zero
duration -> no bar), exact bar width style strings, a11y aria-label,
escape law, summary law, tokens chip law, detail law, 7 error tokens,
bytes/sha via CLI --json, max-zero mutation law, snippet law, quiet
law, receipt law, dogfood drift, footer law, ORDER law (li index order
== input order).

Run: /usr/bin/python3 -m pytest test_agent_trajectory_timeline_pins.py -q
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import agent_trajectory_timeline as att  # noqa: E402

FIXTURE = os.path.join(
    ROOT, "tools", "agent_trajectory_timeline_example.json"
)
DOGFOOD_HTML = os.path.join(
    ROOT, "runs", "agent-trajectory-timeline", "preview.html"
)
DOGFOOD_JSON = os.path.join(
    ROOT, "runs", "agent-trajectory-timeline", "results.json"
)
TOOL = os.path.join(ROOT, "tools", "agent_trajectory_timeline.py")

WIDTH_LAW = [33.3, 100.0, 6.7, 25.0, 75.0, 0.0]
CENSUS = {
    "tool_call": 2,
    "observation": 1,
    "thought": 1,
    "error": 1,
    "final": 1,
}


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    out = tmp_path_factory.mktemp("att") / "timeline.html"
    rc = att.main(
        ["--in", FIXTURE, "--out", str(out), "--json", "--quiet"]
    )
    assert rc == 0
    return out.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def env(page):
    return att.build_envelope(
        att.parse_doc(att.load_doc(FIXTURE)), page
    )


def mutate(doc, fn):
    import copy

    d = copy.deepcopy(doc)
    fn(d)
    return d


def rc_of(doc, tmp_path):
    inp = tmp_path / "in.json"
    out = tmp_path / "out.html"
    inp.write_text(json.dumps(doc), encoding="utf-8")
    return att.main(["--in", str(inp), "--out", str(out), "--quiet"])


# ---------------------------------------------------------------- pins


def test_pin01_schema_and_title_escape(page):
    assert page.startswith("<!doctype html>")
    assert "<title>Agent Trajectory &lt;demo&gt; &amp; notes</title>" in page
    assert '<h1>Agent Trajectory &lt;demo&gt; &amp; notes</h1>' in page
    assert "Agent Trajectory <demo>" not in page


def test_pin02_zero_cdn(page):
    for bad in ("<link", "src=", "@import", "http", "<img", "url(", "xmlns"):
        assert bad not in page


def test_pin03_determinism(page):
    again = att.render_page(att.parse_doc(att.load_doc(FIXTURE)))
    assert again == page


def test_pin04_envelope(env):
    assert env["schema"] == att.SCHEMA
    assert env["n_steps"] == 6
    assert env["kind_census"] == CENSUS
    assert sum(env["kind_census"].values()) == env["n_steps"]
    assert env["total_duration_ms"] == 2880
    assert env["max_duration_ms"] == 1200
    assert env["n_errors"] == 1


def test_pin05_width_pct_law(env):
    got = [s["width_pct"] for s in env["steps"]]
    assert got == WIDTH_LAW


def test_pin06_step_count_and_ids(page):
    assert page.count('class="att-step"') == 6
    for k in range(6):
        assert 'id="att-step-%d"' % k in page


def test_pin07_ol_semantics(page):
    assert page.count('<ol class="att-tl"') == 1
    assert page.count("<li") == 6


def test_pin08_kind_badge_text_law(page):
    assert page.count('class="att-kd att-k-') == 6
    for kind in att.KINDS:
        assert '<span class="att-kd att-k-%s">%s</span>' % (kind, kind) in page


def test_pin09_duration_text_and_bar_count(page):
    for ms in ("400 ms", "1200 ms", "80 ms", "300 ms", "900 ms", "0 ms"):
        assert ">%s</span>" % ms in page
    # bar only for duration > 0: t6 (0 ms) has none
    assert page.count('class="att-bar"') == 5


def test_pin10_bar_width_styles(page):
    assert 'style="width:33.3%"' in page
    assert 'style="width:100.0%"' in page
    assert 'style="width:6.7%"' in page
    assert 'style="width:25.0%"' in page
    assert 'style="width:75.0%"' in page
    assert 'style="width:0.0%"' not in page


def test_pin11_a11y_aria(page):
    assert '<ol class="att-tl" aria-label="Execution timeline: 6 steps.">' in page
    assert page.count('aria-hidden="true"') == 5


def test_pin12_escape_law(page):
    assert "search_web &lt;query&gt;" in page
    assert "search_web <query>" not in page


def test_pin13_summary_law(page):
    assert '<p class="atts-sum">6 steps · 2880 ms total · 1 error.</p>' in page


def test_pin14_tokens_chip_law(page):
    assert page.count('class="att-tok"') == 2
    assert ">30 tokens</span>" in page
    assert ">12 tokens</span>" in page


def test_pin15_detail_law(page):
    for d in ("Pick sources", "SearXNG", "Top hit: docs", "Retry once", "OK", "Done"):
        assert '<span class="att-detail">%s</span>' % d in page


def test_pin16_error_laws(tmp_path):
    base = att.load_doc(FIXTURE)
    cases = {
        "bad_schema": ["x"],
        "no_steps": {"title": "t", "steps": []},
        "bad_kind": mutate(
            base, lambda d: d["steps"][0].update(kind="weird")
        ),
        "bad_label": mutate(base, lambda d: d["steps"][0].update(label="")),
        "bad_duration": mutate(
            base, lambda d: d["steps"][0].update(duration_ms=-5)
        ),
        "bad_tokens": mutate(
            base, lambda d: d["steps"][0].update(tokens=-1)
        ),
        "dup_step_id": mutate(
            base, lambda d: d["steps"][1].update(id="t1")
        ),
    }
    for token, doc in cases.items():
        assert rc_of(doc, tmp_path) == 3, token
    # and the doc errors themselves carry the token
    doc = cases["bad_kind"]
    with pytest.raises(att.DocError, match="bad_kind"):
        att.parse_doc(doc)


def test_pin17_bytes_and_sha(env, page):
    assert env["html_bytes"] == len(page.encode("utf-8"))
    assert env["html_sha256"] == hashlib.sha256(
        page.encode("utf-8")
    ).hexdigest()


def test_pin18_max_zero_mutation(tmp_path):
    doc = mutate(
        att.load_doc(FIXTURE),
        lambda d: [st.update(duration_ms=0) for st in d["steps"]],
    )
    html = att.render_page(att.parse_doc(doc))
    assert 'class="att-bar"' not in html
    assert "6 steps · 0 ms total · 1 error." in html
    env = att.build_envelope(att.parse_doc(doc), html)
    assert env["max_duration_ms"] == 0
    assert all(s["width_pct"] == 0.0 for s in env["steps"])
    assert rc_of(doc, tmp_path) == 0


def test_pin19_snippet_law(page):
    out = att.render_timeline(att.parse_doc(att.load_doc(FIXTURE)))
    assert out.startswith('<ol class="att-tl"')
    assert out.endswith("</ol>")
    assert "<!doctype" not in out
    assert out.count('class="att-step"') == 6


def test_pin20_quiet_law(tmp_path, capsys):
    out = tmp_path / "o.html"
    rc = att.main(["--in", FIXTURE, "--out", str(out), "--quiet"])
    assert rc == 0
    assert capsys.readouterr().err == ""


def test_pin21_receipt_law(tmp_path, capsys):
    out = tmp_path / "o.html"
    rc = att.main(["--in", FIXTURE, "--out", str(out)])
    assert rc == 0
    err = capsys.readouterr().err
    assert err.startswith("att: wrote ")
    assert str(out) in err


def test_pin22_dogfood_drift():
    got = att.render_page(att.parse_doc(att.load_doc(FIXTURE)))
    disk = open(DOGFOOD_HTML, encoding="utf-8").read()
    assert got == disk
    rec = json.loads(open(DOGFOOD_JSON, encoding="utf-8").read())
    assert rec["n_steps"] == 6
    assert rec["kind_census"] == CENSUS


def test_pin23_footer(page):
    assert "<footer>" in page
    assert "agent-trajectory-timeline v1" in page
    assert "zero-CDN" in page


def test_pin24_order_law(page):
    # li index order must equal input order (timeline of execution sequence)
    i1 = page.index("Plan: search then verify")
    i2 = page.index("search_web &lt;query&gt;")
    i3 = page.index("8 results")
    i4 = page.index("fetch_url 404")
    i5 = page.index("Answer written")
    assert i1 < i2 < i3 < i4 < i5


def test_tool_cli(tmp_path):
    """End-to-end through the real CLI (subprocess)."""
    out = tmp_path / "tl.html"
    res = subprocess.run(
        [sys.executable, TOOL, "--in", FIXTURE, "--out", str(out), "--json"],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0
    env = json.loads(res.stdout)
    assert env["n_steps"] == 6
    assert env["total_duration_ms"] == 2880
    disk = out.read_text(encoding="utf-8")
    assert env["html_sha256"] == hashlib.sha256(
        disk.encode("utf-8")
    ).hexdigest()
    # bad input file -> rc 2
    res2 = subprocess.run(
        [sys.executable, TOOL, "--in", str(tmp_path / "nope.json"),
         "--out", str(out), "--quiet"],
        capture_output=True, text=True,
    )
    assert res2.returncode == 2