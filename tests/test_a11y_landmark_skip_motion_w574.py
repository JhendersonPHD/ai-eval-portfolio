"""W574: skip-link robustness + reduced-motion status honesty (JS/HTML/CSS).

Defects fixed over W929 (which only wired the happy path):

1. ``wireSkipLink`` fed ``skip.getAttribute("href")`` straight into
   ``document.querySelector``. An empty, absent, or malformed href makes
   querySelector throw a SyntaxError, so the click handler died before any
   announcement. ``resolveSkipTarget`` now shape-checks the fragment first.
2. Re-pressing the skip link set identical text on an ``aria-live`` region,
   which assistive tech does not re-announce. ``setStatus`` now clears then
   restores identical text on the next tick.
3. ``#alm-main`` had no focus style, so a programmatic ``focus()`` gave
   sighted keyboard users no cue at the landing point.
4. The reduced-motion note was written only to ``fm-status``, which lives in
   the LAB 02 panel and is ``hidden`` unless that tab is active — most users
   never heard it. An always-visible ``#motion-status`` region in the page
   header now carries it.
5. The note claimed "the guard applies" without naming the file, overstated
   the LAB 02 R1 row as live motion, and went stale when the OS preference
   changed at runtime (no ``matchMedia`` change listener).

Behaviour is proven by loading the real data bundle and the real lab script
into a node ``vm`` context with a minimal DOM whose ``querySelector`` throws
on invalid selectors exactly as browsers do.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
JS_PATH = SITE / "a11y-landmark-motion-lab.js"
CSS_PATH = SITE / "a11y-landmark-motion-lab.css"
HTML_PATH = SITE / "a11y-landmark-motion-lab.html"

JS = JS_PATH.read_text(encoding="utf-8")
CSS = CSS_PATH.read_text(encoding="utf-8")
HTML = HTML_PATH.read_text(encoding="utf-8")

RFC1918_RE = re.compile(r"\b(?:10|172|192)\.\d+\.\d+\.\d+")

HARNESS = r"""
const fs = require("fs");
const vm = require("vm");
const path = require("path");

const SITE = process.argv[2];

function makeEl(tag, id) {
  const el = {
    tagName: String(tag).toUpperCase(),
    id: id || "",
    children: [],
    attrs: {},
    value: "",
    listeners: {},
    focused: 0,
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; },
    removeAttribute(k) { delete this.attrs[k]; },
    hasAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k); },
    appendChild(c) { this.children.push(c); return c; },
    removeChild(c) {
      const i = this.children.indexOf(c);
      if (i >= 0) this.children.splice(i, 1);
      return c;
    },
    addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); },
    dispatch(type, ev) { (this.listeners[type] || []).forEach((fn) => fn(ev)); },
    focus() { this.focused += 1; },
    closest() { return null; },
    querySelectorAll() { return []; },
    querySelector() { return null; }
  };
  let text = "";
  let firstChild = null;
  Object.defineProperty(el, "textContent", {
    get() { return text; },
    set(v) { text = String(v); el.children = []; firstChild = null; }
  });
  Object.defineProperty(el, "firstChild", {
    get() { return el.children.length ? el.children[0] : firstChild; },
    set(v) { firstChild = v; }
  });
  return el;
}

const byId = {};
const timers = [];
const mqListeners = [];
const qsaCalls = [];
let mqMatches = false;

const mainEl = makeEl("main", "alm-main");
const skipEl = makeEl("a", "");
skipEl.setAttribute("href", "#alm-main");
skipEl.setAttribute("class", "alm-skip");

// Browser-accurate validity for the simple class/id selectors this page uses.
function validSelector(sel) {
  return typeof sel === "string" && /^(\.[A-Za-z][\w-]*|#[A-Za-z][A-Za-z0-9_:.-]*)$/.test(sel);
}

const document = {
  getElementById(id) { return byId[id] || (byId[id] = makeEl("div", id)); },
  querySelector(sel) {
    qsaCalls.push(String(sel));
    if (!validSelector(sel)) {
      throw new SyntaxError("Failed to execute 'querySelector': '" + sel + "' is not a valid selector.");
    }
    if (sel === ".alm-skip") return skipEl;
    if (sel === "#alm-main") return mainEl;
    if (sel.charAt(0) === "#") return byId[sel.slice(1)] || null;
    return null;
  },
  querySelectorAll() { return []; },
  createElement(t) { return makeEl(t); },
  createElementNS(ns, t) { return makeEl(t); },
  createTextNode(v) { return { nodeValue: String(v), textContent: String(v) }; },
  addEventListener() {},
  body: makeEl("body")
};

const window = {
  setTimeout(fn) { timers.push(fn); return timers.length; },
  matchMedia(q) {
    return {
      media: q,
      get matches() { return mqMatches; },
      addEventListener(type, fn) { if (type === "change") mqListeners.push(fn); }
    };
  }
};

const sandbox = {
  window,
  document,
  navigator: {},
  Blob: function () {},
  URL: { createObjectURL: () => "blob:x", revokeObjectURL() {} },
  console
};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path.join(SITE, "a11y-landmark-motion-lab-data.js"), "utf8"), sandbox);
vm.runInContext(fs.readFileSync(path.join(SITE, "a11y-landmark-motion-lab.js"), "utf8"), sandbox);

const idOf = (id) => document.getElementById(id);
const lm = idOf("lm-status");
const motion = idOf("motion-status");
const fm = idOf("fm-status");
const out = { errors: [] };

function clickSkip() {
  const ev = { target: skipEl, defaultPrevented: false, preventDefault() { this.defaultPrevented = true; } };
  try {
    skipEl.dispatch("click", ev);
  } catch (e) {
    out.errors.push("click threw: " + e.name + ": " + e.message);
  }
  return ev;
}
function drainTimers() { while (timers.length) timers.shift()(); }

// 1. valid href: focus moves, tabindex set, status announced, default prevented
let ev = clickSkip();
out.valid = {
  focused: mainEl.focused === 1,
  tabindex: mainEl.getAttribute("tabindex") === "-1",
  prevented: ev.defaultPrevented === true,
  status: lm.textContent.indexOf("Skipped to accessibility workbenches") === 0
};

// 2. repeat activation re-announces (cleared now, restored on next tick)
clickSkip();
out.repeat = {
  clearedImmediately: lm.textContent === "",
  focusMovedAgain: mainEl.focused === 2
};
drainTimers();
out.repeat.restoredAfterTick = lm.textContent.indexOf("Skipped to accessibility workbenches") === 0;

// 3. malformed / absent hrefs must not throw and must announce SKIP_MISSING_TEXT
const badHrefs = ["", "#", "#1bad", "alm-main", "javascript:void(0)", "##alm-main"];
out.malformed = {};
badHrefs.forEach((href) => {
  const before = qsaCalls.length;
  skipEl.setAttribute("href", href);
  const e = clickSkip();
  drainTimers();
  out.malformed[href === "" ? "(empty)" : href] = {
    noThrow: out.errors.length === 0,
    noQuerySelectorCall: qsaCalls.length === before,
    missingAnnounced: lm.textContent.indexOf("Skip link target not found") === 0,
    prevented: e.defaultPrevented === true,
    focusUnchanged: mainEl.focused === 2
  };
});
skipEl.removeAttribute("href");
const beforeNull = qsaCalls.length;
const eNull = clickSkip();
drainTimers();
out.malformed["(absent)"] = {
  noThrow: out.errors.length === 0,
  noQuerySelectorCall: qsaCalls.length === beforeNull,
  missingAnnounced: lm.textContent.indexOf("Skip link target not found") === 0,
  prevented: eNull.defaultPrevented === true,
  focusUnchanged: mainEl.focused === 2
};

// 4. well-formed href whose target is absent -> SKIP_MISSING_TEXT, no focus move
skipEl.setAttribute("href", "#alm-missing");
clickSkip();
drainTimers();
out.absentTarget = {
  noThrow: out.errors.length === 0,
  missingAnnounced: lm.textContent.indexOf("Skip link target not found") === 0,
  focusUnchanged: mainEl.focused === 2
};
skipEl.setAttribute("href", "#alm-main");

// 5. reduced-motion init state (preference off at load)
out.motionInit = {
  listeners: mqListeners.length,
  headerStatusPresent: !!motion,
  headerOffNote: motion.textContent.indexOf("Reduced motion is off") === 0,
  fmEmpty: fm.textContent === ""
};

// 6. runtime preference change -> both regions update, no stale claim
mqMatches = true;
mqListeners.forEach((fn) => fn({ matches: true }));
out.motionOn = {
  headerNamesFile: motion.textContent.indexOf("a11y-landmark-motion-lab.css") > -1,
  headerWcag: motion.textContent.indexOf("WCAG 2.3.3") > -1,
  headerFixtureCaveat: motion.textContent.indexOf("static audit fixture") > -1,
  fmMatchesHeader: fm.textContent === motion.textContent
};
mqMatches = false;
mqListeners.forEach((fn) => fn({ matches: false }));
out.motionOffAgain = {
  headerOffNote: motion.textContent.indexOf("Reduced motion is off") === 0,
  noStaleOnClaim: motion.textContent.indexOf("Reduced motion is on") === -1,
  fmMatchesHeader: fm.textContent === motion.textContent
};

process.stdout.write(JSON.stringify(out, null, 2) + "\n");
"""


def _run_harness(tmp_path: Path) -> dict:
    node = shutil.which("node")
    if not node:
        return {}
    harness = tmp_path / "w574_harness.js"
    harness.write_text(HARNESS, encoding="utf-8")
    r = subprocess.run([node, str(harness), str(SITE)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_skip_target_lookup_is_shape_guarded():
    assert "function resolveSkipTarget(skip)" in JS
    assert 'skip.getAttribute("href")' in JS
    # Fragment shape is validated before querySelector sees it.
    guard = JS[JS.index("function resolveSkipTarget(skip)"):JS.index("function wireSkipLink()")]
    assert "document.querySelector(href)" in guard
    assert "return null;" in guard and "/^#[A-Za-z][A-Za-z0-9_:.-]*$/.test(href)" in guard
    # Default is suppressed for every activation, including the missing-target path.
    handler = JS[JS.index("function wireSkipLink()"):JS.index("function announceMotionPreference()")]
    assert handler.index("ev.preventDefault();") < handler.index('setStatus("lm-status", SKIP_MISSING_TEXT)')


def test_identical_status_text_is_reannounced():
    body = JS[JS.index("function setStatus(id, msg)"):JS.index("/* ---------- W929")]
    assert "if (el.textContent === msg)" in body
    assert "window.setTimeout" in body
    assert body.index('el.textContent = "";') < body.index("window.setTimeout")


def test_motion_note_is_honest_and_names_its_scope():
    note = JS[JS.index("var REDUCED_MOTION_NOTE ="):JS.index("function reducedMotionPreferred()")]
    assert "a11y-landmark-motion-lab.css" in note
    assert "static audit fixture, not live motion" in note
    assert "REDUCED_MOTION_OFF_NOTE" in note
    # No unscoped claim left behind.
    assert "the @media (prefers-reduced-motion: reduce) guard applies" not in JS


def test_motion_status_is_always_visible_and_change_tracked():
    assert 'id="motion-status" role="status" aria-live="polite"' in HTML
    assert HTML.index('id="motion-status"') < HTML.index('id="alm-main"')
    assert "function announceMotionPreference()" in JS
    assert 'setStatus("motion-status", note || REDUCED_MOTION_OFF_NOTE);' in JS
    assert "function wireMotionPreferenceChanges()" in JS
    assert 'mq.addEventListener("change", announceMotionPreference);' in JS
    init = JS[JS.index("/* ---------- Initial Render ---------- */"):]
    assert 'setStatus("motion-status", motionNote || REDUCED_MOTION_OFF_NOTE);' in init
    assert "wireMotionPreferenceChanges();" in init


def test_skip_landing_point_has_visible_focus_cue():
    rule = re.search(r"#alm-main:focus\s*\{[^}]*\}", CSS)
    assert rule, "missing #alm-main focus rule"
    assert "outline" in rule.group(0)


def test_air_gap_and_js_syntax():
    for path, content in ((JS_PATH, JS), (CSS_PATH, CSS), (HTML_PATH, HTML)):
        assert "GlassThorn" not in content, path.name
        assert not RFC1918_RE.search(content), path.name
        assert "/home/" not in content and "/dev/shm/" not in content, path.name
    for url in re.findall(r"https?://[^\"'\s<>)]+", CSS):
        raise AssertionError(f"External URL in CSS: {url}")
    for url in re.findall(r"https?://[^\"'\s<>)]+", HTML):
        assert url.startswith("https://jonathonhendersonphd.com") or url.startswith("https://schema.org"), url
    assert "innerHTML" not in JS and "outerHTML" not in JS and "insertAdjacentHTML" not in JS
    node = shutil.which("node")
    if node:
        r = subprocess.run([node, "--check", str(JS_PATH)], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr


def test_behaviour_under_stub_dom(tmp_path):
    out = _run_harness(tmp_path)
    if not out:
        return  # node unavailable; syntax/text pins above still apply
    assert out["errors"] == []

    assert out["valid"] == {
        "focused": True, "tabindex": True, "prevented": True, "status": True
    }
    assert out["repeat"] == {
        "clearedImmediately": True, "focusMovedAgain": True, "restoredAfterTick": True
    }
    for href, flags in out["malformed"].items():
        assert flags == {
            "noThrow": True,
            "noQuerySelectorCall": True,
            "missingAnnounced": True,
            "prevented": True,
            "focusUnchanged": True,
        }, href
    assert out["absentTarget"] == {
        "noThrow": True, "missingAnnounced": True, "focusUnchanged": True
    }
    assert out["motionInit"] == {
        "listeners": 1,
        "headerStatusPresent": True,
        "headerOffNote": True,
        "fmEmpty": True,
    }
    assert out["motionOn"] == {
        "headerNamesFile": True,
        "headerWcag": True,
        "headerFixtureCaveat": True,
        "fmMatchesHeader": True,
    }
    assert out["motionOffAgain"] == {
        "headerOffNote": True, "noStaleOnClaim": True, "fmMatchesHeader": True
    }
