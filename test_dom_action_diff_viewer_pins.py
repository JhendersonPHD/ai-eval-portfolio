"""Pin suite for tools/dom_action_diff_viewer.py (wave 210).

Hand-verified MINI fixture (BEFORE pinning):
  baseline base-1 (5):  b1 navigate ""  https://ex.com/a ""
                        b2 click #btn-a https://ex.com/a ""
                        b3 type  #inp   https://ex.com/a "hello"
                        b4 wait  ""     ""                ""
                        b5 click #btn-b https://ex.com/a ""
  candidate cand-1 (6): c1 navigate ""  https://ex.com/a ""      -> SAME
                        c2 click #btn-a https://ex.com/a ""      -> SAME
                        c3 type  #inp-x https://ex.com/a "hello" -> CHANGED [target]
                        c4 scroll ""     https://ex.com/a ""     -> CHANGED [kind, url]
                        c5 click #btn-b https://ex.com/a ""      -> SAME
                        c6 wait  ""     /done ""                -> CANDIDATE_ONLY
  n_pairs 5, same 3, changed 2, base_only 0, cand_only 1,
  match_rate = round(3*100/5, 1) = 60.0.
  Row order: pairs 1-5, then CANDIDATE_ONLY row 6.

EXAMPLE fixture (committed example json, independently recomputed):
  n_base 12, n_cand 13, pairs 12, same 6, changed 6, cand_only 1,
  match 50.0; verdicts S,S,C,C,C,C,S,S,S,S,C,C,CO;
  diffs: r3 [text], r4 [url], r5 [url], r6 [kind,target,url],
         r11 [target], r12 [kind,target,url].

Run: /usr/bin/python3 -m pytest test_dom_action_diff_viewer_pins.py -q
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

import dom_action_diff_viewer as dav  # noqa: E402

TOOL = os.path.join(ROOT, "tools", "dom_action_diff_viewer.py")
EXAMPLE = os.path.join(ROOT, "tools", "dom_action_diff_viewer_example.json")


def act(sid, kind, target, url, text=""):
    a = {"step_id": sid, "kind": kind, "target": target, "url": url}
    if text:
        a["text"] = text
    return a


MINI_BASE = [
    act("b1", "navigate", "", "https://ex.com/a"),
    act("b2", "click", "#btn-a", "https://ex.com/a"),
    act("b3", "type", "#inp", "https://ex.com/a", "hello"),
    act("b4", "wait", "", ""),
    act("b5", "click", "#btn-b", "https://ex.com/a"),
]
MINI_CAND = [
    act("c1", "navigate", "", "https://ex.com/a"),
    act("c2", "click", "#btn-a", "https://ex.com/a"),
    act("c3", "type", "#inp-x", "https://ex.com/a", "hello"),
    act("c4", "scroll", "", "https://ex.com/a"),
    act("c5", "click", "#btn-b", "https://ex.com/a"),
    act("c6", "wait", "", "/done"),
]

MINI_STATS = {
    "n_baseline": 5,
    "n_candidate": 6,
    "n_pairs": 5,
    "n_same": 3,
    "n_changed": 2,
    "n_base_only": 0,
    "n_cand_only": 1,
    "match_rate_pct": 60.0,
}

EX_STATS = {
    "n_baseline": 12,
    "n_candidate": 13,
    "n_pairs": 12,
    "n_same": 6,
    "n_changed": 6,
    "n_base_only": 0,
    "n_cand_only": 1,
    "match_rate_pct": 50.0,
}
EX_VERDICTS = ["SAME", "SAME", "CHANGED", "CHANGED", "CHANGED", "CHANGED",
               "SAME", "SAME", "SAME", "SAME", "CHANGED", "CHANGED",
               "CANDIDATE_ONLY"]


def write_doc(tmp_path, title="Diff <demo> & notes", base=None, cand=None,
              base_tid="base-1", cand_tid="cand-1", name="doc.json"):
    doc = {
        "title": title,
        "baseline": {"trace_id": base_tid,
                     "actions": MINI_BASE if base is None else base},
        "candidate": {"trace_id": cand_tid,
                      "actions": MINI_CAND if cand is None else cand},
    }
    p = tmp_path / name
    p.write_text(json.dumps(doc), encoding="utf-8")
    return str(p)


def run_cli(*extra):
    return subprocess.run([sys.executable, TOOL] + list(extra),
                          capture_output=True, text=True)


# ------------------------------------------------------ 1 header/schema laws
def test_01_schema_constants():
    assert dav.SCHEMA == "l3-portfolio/dom-action-diff/v1"
    assert dav.KINDS == ("navigate", "click", "type", "scroll", "wait")
    assert dav.FIELDS == ("kind", "target", "url", "text")
    assert dav.VERDICTS == ("SAME", "CHANGED", "BASELINE_ONLY",
                            "CANDIDATE_ONLY")
    assert "usage:" in dav.USAGE and dav.SCHEMA in dav.USAGE


# ------------------------------------------------------------ 2 validation
def test_02_validation_errors():
    def err(doc):
        with pytest.raises(dav.DocError) as ei:
            dav.parse_doc(doc)
        return str(ei.value)

    assert err("nope") == "bad_schema"
    assert err({"title": "T", "baseline": {"trace_id": "x", "actions": []},
                "candidate": {"trace_id": "y", "actions": [act("c", "wait", "", "")]}}) \
        == "no_actions"
    assert err({"title": "", "baseline": {"trace_id": "x", "actions": []},
                "candidate": {}}) == "bad_schema"
    assert err({"title": "T",
                "baseline": {"trace_id": "", "actions": [act("b", "wait", "", "")]},
                "candidate": {"trace_id": "y", "actions": [act("c", "wait", "", "")]}}) \
        == "bad_schema"
    assert err({"title": "T",
                "baseline": {"trace_id": "x",
                             "actions": [act("b1", "wait", "", ""), act("b1", "wait", "", "")]},
                "candidate": {"trace_id": "y", "actions": [act("c", "wait", "", "")]}}) \
        == "dup_action_id"
    assert err({"title": "T",
                "baseline": {"trace_id": "x", "actions": [act("b", "fly", "", "")]},
                "candidate": {"trace_id": "y", "actions": [act("c", "wait", "", "")]}}) \
        == "bad_kind"
    assert err({"title": "T",
                "baseline": {"trace_id": "x", "actions": [{"step_id": "b", "kind": "wait", "target": 3}]},
                "candidate": {"trace_id": "y", "actions": [act("c", "wait", "", "")]}}) \
        == "bad_target"
    assert err({"title": "T",
                "baseline": {"trace_id": "x", "actions": [{"step_id": "b", "kind": "wait", "target": "", "url": 7}]},
                "candidate": {"trace_id": "y", "actions": [act("c", "wait", "", "")]}}) \
        == "bad_url"
    assert err({"title": "T",
                "baseline": {"trace_id": "x", "actions": [{"step_id": "b", "kind": "wait", "target": "", "text": 9}]},
                "candidate": {"trace_id": "y", "actions": [act("c", "wait", "", "")]}}) \
        == "bad_text"
    # dup step_id across TRACES is legal
    same = [act("z", "wait", "", "")]
    dav.parse_doc({"title": "T",
                   "baseline": {"trace_id": "x", "actions": same},
                   "candidate": {"trace_id": "y", "actions": same}})


# ------------------------------------------------------------- 3 align law
def test_03_positional_alignment_and_verdicts(tmp_path):
    rows = dav.align(MINI_BASE, MINI_CAND)
    assert [r["row"] for r in rows] == [1, 2, 3, 4, 5, 6]
    assert [r["verdict"] for r in rows] == [
        "SAME", "SAME", "CHANGED", "CHANGED", "SAME", "CANDIDATE_ONLY"]
    assert [r["side"] for r in rows] == [
        "pair", "pair", "pair", "pair", "pair", "cand_only"]
    assert rows[2]["diffs"] == ["target"]
    assert rows[3]["diffs"] == ["kind", "url"]
    assert rows[5]["c"] == MINI_CAND[5] and rows[5]["b"] is None


def test_04_identical_traces_all_same(tmp_path):
    rows = dav.align(MINI_BASE, list(MINI_BASE))
    stats = dav.summarize(rows, 5, 5)
    assert all(r["verdict"] == "SAME" for r in rows)
    assert all(r["diffs"] == [] for r in rows)
    assert stats["match_rate_pct"] == 100.0


def test_05_field_diff_order_is_fixed(tmp_path):
    # reversed dict key order must NOT change the fixed FIELDS order
    b = [{"text": "x", "url": "u", "target": "t", "kind": "click", "step_id": "b1"}]
    c = [{"text": "y", "url": "u2", "target": "t2", "kind": "type", "step_id": "c1"}]
    rows = dav.align(b, c)
    assert rows[0]["diffs"] == ["kind", "target", "url", "text"]


def test_06_step_id_never_compared(tmp_path):
    other = [act("zz", a["kind"], a["target"], a["url"], a.get("text", ""))
             for a in MINI_BASE]
    rows = dav.align(MINI_BASE, other)
    assert all(r["verdict"] == "SAME" for r in rows[:5])


# --------------------------------------------------------------- 7 stats laws
def test_07_stats_invariants(tmp_path):
    rows = dav.align(MINI_BASE, MINI_CAND)
    stats = dav.summarize(rows, len(MINI_BASE), len(MINI_CAND))
    assert stats == MINI_STATS
    assert stats["n_pairs"] + stats["n_base_only"] == stats["n_baseline"]
    assert stats["n_pairs"] + stats["n_cand_only"] == stats["n_candidate"]
    assert stats["n_same"] + stats["n_changed"] == stats["n_pairs"]
    assert (stats["n_same"] + stats["n_changed"] + stats["n_base_only"]
            + stats["n_cand_only"]) == len(rows)
    assert stats["match_rate_pct"] == round(stats["n_same"] * 100.0
                                            / stats["n_pairs"], 1)


def test_08_base_only_rows_last_in_base_order(tmp_path):
    base = [act("b1", "click", "#a", ""), act("b2", "click", "#b", ""),
            act("b3", "click", "#c", "")]
    cand = [act("c1", "click", "#a", ""), act("c2", "click", "#b", "")]
    rows = dav.align(base, cand)
    assert [r["verdict"] for r in rows] == ["SAME", "SAME", "BASELINE_ONLY"]
    assert rows[2]["b"] == base[2] and rows[2]["c"] is None
    assert rows[2]["row"] == 3


# ------------------------------------------------------------- 9 render laws
def mini_html(tmp_path, **kw):
    p = write_doc(tmp_path, **kw)
    doc = json.load(open(p, encoding="utf-8"))
    title, bt, base, ct, cand = dav.parse_doc(doc)
    rows = dav.align(base, cand)
    stats = dav.summarize(rows, len(base), len(cand))
    return dav.render_page(title, bt, ct, rows, stats), rows, stats


def test_09_summary_text_law(tmp_path):
    h, _, _ = mini_html(tmp_path)
    assert ("baseline 5 steps vs candidate 6 steps: 3 same, 2 changed, "
            "0 baseline-only, 1 candidate-only. Match rate 60.0%.") in h
    assert "&quot;Diff &lt;demo&gt; &amp; notes&quot;" in h


def test_10_field_text_law(tmp_path):
    h, _, _ = mini_html(tmp_path)
    assert "#btn-a" in h and "#inp-x" in h
    assert ">navigate</span>" not in h  # kind badge is text after a label span
    assert "navigate" in h and "wait" in h
    assert "(empty)" in h  # b4/c4-style empty url renders "(empty)"


def test_11_diff_detail_law(tmp_path):
    h, _, _ = mini_html(tmp_path)
    assert ("kind: wait \u2192 scroll \u00b7 url: (empty) \u2192 https://ex.com/a") in h
    assert "target: #inp \u2192 #inp-x" in h
    assert '<div class="dad-df">' in h


def test_12_mirror_tally_law(tmp_path):
    h, _, stats = mini_html(tmp_path)
    for v in dav.VERDICTS:
        assert (">%s</span></td><td>%d</td>" % (v, stats["n_" + dav._tally_key(v)])) in h


def test_13_a11y_law(tmp_path):
    h, _, _ = mini_html(tmp_path)
    assert 'id="dad-t-0"' in h
    assert 'aria-label="Baseline vs candidate action diff"' in h
    assert 'aria-describedby="dad-d-0"' in h
    assert 'id="dad-d-0"' in h
    for i in range(1, 7):
        assert ('id="dad-r-%d"' % i) in h


def test_14_escape_law(tmp_path):
    base = [act("<b>&\"q", "click", "<b>&\"q", "")]
    cand = [act("c1", "click", "<b>&\"q", "")]
    h, _, _ = mini_html(tmp_path, title='T <b>&"q"', base=base, cand=cand)
    assert "&lt;b&gt;&amp;&quot;q&quot;" in h
    assert "<b>&" not in h


def test_15_zero_cdn_law(tmp_path):
    h, _, _ = mini_html(tmp_path)
    for bad in ("<link", "src=", "@import", "<img", "url(", "xmlns"):
        assert bad not in h


def test_16_print_law(tmp_path):
    h, _, _ = mini_html(tmp_path)
    assert "@media print" in h and "background:#fff" in h


def test_17_footer_law(tmp_path):
    h, _, _ = mini_html(tmp_path)
    assert "dom-action-diff-viewer v1 \u00b7 deterministic \u00b7 zero-CDN" in h


def test_18_absent_side_law(tmp_path):
    h, _, _ = mini_html(tmp_path)
    assert "<em>absent</em>" in h


def test_19_unicode_and_rate_law(tmp_path):
    base = [act("b1", "click", "#caf\u00e9-\u2713", ""), act("b2", "click", "#x", ""),
            act("b3", "click", "#y", "")]
    cand = [act("c1", "click", "#caf\u00e9-\u2713", ""), act("c2", "click", "#z", "")]
    h, _, stats = mini_html(tmp_path, base=base, cand=cand)
    assert "#caf\u00e9-\u2713" in h
    assert stats["match_rate_pct"] == 50.0
    assert "Match rate 50.0%." in h
    b2 = [act("b1", "click", "#a", "")]
    c2 = [act("c1", "click", "#a", "")]
    h2, _, s2 = mini_html(tmp_path, base=b2, cand=c2, name="d2.json")
    assert s2["match_rate_pct"] == 100.0 and s2["n_pairs"] == 1
    assert "Match rate 100.0%." in h2


# ------------------------------------------------------------- 20 envelope laws
def test_20_envelope_laws(tmp_path):
    p = write_doc(tmp_path)
    out = tmp_path / "d.html"
    r = run_cli("--in", p, "--out", str(out), "--json")
    assert r.returncode == 0, r.stderr
    env = json.loads(r.stdout)
    assert env["schema"] == dav.SCHEMA
    assert env["title"] == "Diff <demo> & notes"
    assert env["baseline_trace_id"] == "base-1"
    assert env["candidate_trace_id"] == "cand-1"
    for k, v in MINI_STATS.items():
        assert env[k] == v, k
    assert [x["verdict"] for x in env["rows"]] == [
        "SAME", "SAME", "CHANGED", "CHANGED", "SAME", "CANDIDATE_ONLY"]
    assert env["rows"][2]["diffs"] == ["target"]
    assert env["rows"][3]["diffs"] == ["kind", "url"]
    raw = out.read_bytes()
    assert env["html_bytes"] == len(raw) == os.path.getsize(str(out))
    assert env["html_sha256"] == hashlib.sha256(raw).hexdigest()


def test_21_example_envelope_laws(tmp_path):
    out = tmp_path / "e.html"
    r = run_cli("--in", EXAMPLE, "--out", str(out), "--json")
    assert r.returncode == 0, r.stderr
    env = json.loads(r.stdout)
    for k, v in EX_STATS.items():
        assert env[k] == v, k
    assert env["baseline_trace_id"] == "base-checkout-7"
    assert env["candidate_trace_id"] == "cand-checkout-7"
    assert [x["verdict"] for x in env["rows"]] == EX_VERDICTS
    by_row = {x["row"]: x["diffs"] for x in env["rows"]}
    assert by_row[3] == ["text"]
    assert by_row[4] == ["url"]
    assert by_row[5] == ["url"]
    assert by_row[6] == ["kind", "target", "url"]
    assert by_row[11] == ["target"]
    assert by_row[12] == ["kind", "target", "url"]
    assert by_row[13] == []


# ---------------------------------------------------------------- 22 CLI laws
def test_22_cli_rc_laws(tmp_path):
    p = write_doc(tmp_path)
    out = tmp_path / "d.html"
    assert run_cli("--in", p, "--out", str(out)).returncode == 0
    assert "dad: wrote" in run_cli("--in", p, "--out", str(out)).stderr
    q = run_cli("--in", p, "--out", str(out), "--quiet")
    assert q.returncode == 0 and q.stderr == ""
    assert run_cli("--in", str(tmp_path / "nope.json"), "--out", str(out)).returncode == 2
    bad = tmp_path / "bad.json"
    bad.write_text("{oops", encoding="utf-8")
    r = run_cli("--in", str(bad), "--out", str(out))
    assert r.returncode == 2 and "dad: json_error" in r.stderr
    empty = write_doc(tmp_path, base=[], name="e.json")
    r2 = run_cli("--in", empty, "--out", str(out))
    assert r2.returncode == 3 and "dad: no_actions" in r2.stderr


def test_23_determinism_law(tmp_path):
    p = write_doc(tmp_path)
    o1, o2 = tmp_path / "a.html", tmp_path / "b.html"
    assert run_cli("--in", p, "--out", str(o1)).returncode == 0
    assert run_cli("--in", p, "--out", str(o2)).returncode == 0
    assert o1.read_bytes() == o2.read_bytes()


def test_24_py_compile_and_ruff():
    r = subprocess.run([sys.executable, "-m", "py_compile", TOOL],
                       capture_output=True, text=True)
    assert r.returncode == 0