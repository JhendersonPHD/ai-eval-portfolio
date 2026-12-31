"""Wave 441: shareable URL state + zero-XSS escaping in the forensics lab.

Static contract tests plus a Node harness that loads the real
agent-eval-forensics-lab.js against a minimal DOM stub and exercises
stateToQuery/queryToState roundtrips, validation fallbacks, and esc().
"""

import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
JS = (REPO / "site" / "agent-eval-forensics-lab.js").read_text(encoding="utf-8")
HTML = (REPO / "site" / "agent-eval-forensics-lab.html").read_text(encoding="utf-8")

NODE_HARNESS = r"""
"use strict";
const fs = require("fs");
function makeEl() {
  return {
    innerHTML: "", textContent: "", value: "", href: "", download: "",
    listeners: {},
    addEventListener(n, f) { (this.listeners[n] = this.listeners[n] || []).push(f); },
    setAttribute() {}, getAttribute() { return null; },
    querySelectorAll() { return []; },
    appendChild() {}, removeChild() {}, click() {}, focus() {}
  };
}
Object.defineProperty(global, "navigator", { value: {}, configurable: true });
const cache = {};
global.window = global;
window.location = { search: process.argv[2] || "", pathname: "/agent-eval-forensics-lab.html", href: "https://example.test/agent-eval-forensics-lab.html" };
let lastUrl = null;
window.history = { replaceState(_a, _b, url) { lastUrl = url; } };
global.document = {
  readyState: "complete",
  getElementById(id) { return cache[id] || (cache[id] = makeEl()); },
  querySelectorAll() { return []; },
  addEventListener() {},
  createElement() { return makeEl(); },
  body: makeEl()
};
eval(fs.readFileSync(process.argv[3], "utf8"));
const api = window.AgentForensicsLab;
const assert = require("assert");
const FIRST = "forensics-01-atem-xml-leak";

// Default state serializes to the bare URL (no query string).
assert.strictEqual(api.stateToQuery({ filterClass: "all", searchQuery: "", selectedId: FIRST }), "");

// Roundtrip: class + special-char query + non-default case survives.
const st = { filterClass: "fp8_scale_drift", searchQuery: "scale & <drift>", selectedId: "forensics-03-fp8-split-round-drift" };
const q = api.stateToQuery(st);
assert.ok(q.includes("class=fp8_scale_drift"), q);
assert.deepStrictEqual(api.queryToState("?" + q), st);

// Validation fallbacks.
assert.strictEqual(api.queryToState("?class=bogus").filterClass, "all");
assert.strictEqual(api.queryToState("?case=nope").selectedId, FIRST);
assert.strictEqual(api.queryToState("?q=" + "x".repeat(250)).searchQuery.length, 200);
assert.deepStrictEqual(api.queryToState(""), { filterClass: "all", searchQuery: "", selectedId: FIRST });

// esc(): all five metacharacters, no raw angle brackets survive.
assert.strictEqual(api.esc('<img src=x onerror="a&b">'), "&lt;img src=x onerror=&quot;a&amp;b&quot;&gt;");
assert.strictEqual(api.esc("it's"), "it&#39;s");
assert.ok(!/[<>]/.test(api.esc("<script>alert(1)</script>")));

// Boot from a shared URL applies state and re-syncs the address bar.
if (process.argv[2]) {
  const s = api.getState();
  assert.strictEqual(s.filterClass, "goodhart_busywork", JSON.stringify(s));
  assert.strictEqual(s.selectedId, "forensics-06-goodhart-ledger-churn");
  assert.strictEqual(s.searchQuery, "churn");
  assert.ok(lastUrl && lastUrl.includes("class=goodhart_busywork"), lastUrl);
}
console.log("node harness ok");
"""


def test_url_state_functions_wired_into_render_and_init():
    assert "function stateToQuery(st)" in JS
    assert "function queryToState(search)" in JS
    assert "function syncUrl()" in JS
    assert "function applyUrlState()" in JS
    assert "window.AgentForensicsLab" in JS
    # renderAll ends with syncUrl(); init starts with applyUrlState().
    assert JS.index("syncUrl();\n  }") < JS.index("function downloadFile")
    assert JS.index("function init()") < JS.index("applyUrlState();") < JS.index("function init()") + 80
    assert "history.replaceState" in JS
    assert 'id="af-copy-link"' in HTML
    assert 'getElementById("af-copy-link")' in JS


def test_esc_covers_all_five_metacharacters_and_templates_use_it():
    for replacement in ("&amp;", "&lt;", "&gt;", "&quot;", "&#39;"):
        assert replacement in JS
    assert "esc(c.id)" in JS and "esc(c.title)" in JS and "esc(c.symptom)" in JS
    assert 'return "<li>" + esc(r) + "</li>"' in JS
    assert "esc(selected.code)" in JS and "esc(selected.agentRole)" in JS


def test_node_roundtrip_and_xss_harness():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not on PATH")
    tmp = Path(__file__).resolve().parent / "_w441_harness.js"
    tmp.write_text(NODE_HARNESS, encoding="utf-8")
    try:
        for search in ("", "?class=goodhart_busywork&case=forensics-06-goodhart-ledger-churn&q=churn"):
            proc = subprocess.run(
                [node, str(tmp), search, str(REPO / "site" / "agent-eval-forensics-lab.js")],
                capture_output=True, text=True, timeout=30,
            )
            assert proc.returncode == 0, proc.stdout + proc.stderr
            assert "node harness ok" in proc.stdout
    finally:
        tmp.unlink(missing_ok=True)
