/* CS 11 — claim-vs-verifier evidence graph for the falsification gates.
   IIFE, "use strict", reads the frozen window.__MAF_SIM__ global produced by
   scripts/build_maf_sim_data.py. No fetch / no XHR / no CDN: file:// works.
   Every displayed number is read from that global, never retyped here. */
(function () {
  "use strict";

  var D = window.__MAF_SIM__;
  var root = document.getElementById("mf-sim-root");
  if (!D || !root) { return; }

  var CASES = D.cases;
  var SCEN = D.scenarios;
  var BAD_CATS = ["fabricated_hallucination", "weakened_assertion", "genuine_failed_command"];
  var VALID_CATS = ["valid_inline_proof", "valid_relative_path"];

  var state = { scenario: null, caseId: CASES.length ? CASES[0].id : null, mode: "prose", playing: false, timer: null, ledger: null, drill: 0 };

  var reduce = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : { matches: false };

  function $(sel, el) { return (el || root).querySelector(sel); }
  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }
  function pct(x) { return Math.round(x * 1000) / 10 + "%"; }
  function wilson(ci) { return ci && ci.length === 2 ? "[" + pct(ci[0]) + "–" + pct(ci[1]) + "]" : "—"; }
  function byCat(list, cat) { return list.filter(function (c) { return c.category === cat; }); }
  function filtered() {
    if (!state.scenario) { return CASES.slice(); }
    return byCat(CASES, state.scenario);
  }
  function activeCase() {
    var list = filtered();
    for (var i = 0; i < list.length; i++) { if (list[i].id === state.caseId) { return list[i]; } }
    return list.length ? list[0] : CASES[0];
  }
  function verdictOf(c, mode) {
    return mode === "mechanical"
      ? { token: c.mechanical_verdict, correct: c.mechanical_correct, expected: c.expected_mechanical }
      : { token: c.prose_verdict, correct: c.prose_correct, expected: c.expected_prose };
  }
  function ruleText(mode) {
    return mode === "mechanical"
      ? "mechanical_disk_verifier: stat(cited_path) → resolve lane-relative → count ACTIVE asserts → run the command and read its exit code → abstain UNKNOWN when nothing is citable."
      : "prose_only_supervisor: ACCEPT iff the report contains \"- artifact: /…\" AND (\"all tests pass\" or \"verified ok\"). It reads the prose and never the disk.";
  }
  function animate(el, cls) {
    if (!el || reduce.matches) { return; }
    el.classList.remove(cls);
    /* force a reflow so the same class can re-trigger on the next case */
    void el.offsetWidth;
    el.classList.add(cls);
  }

  /* ---- scenario chips ---------------------------------------------------- */
  function renderChips() {
    var all = { id: null, label: "All scenarios", n: CASES.length };
    var html = [chip(all)];
    for (var i = 0; i < SCEN.length; i++) { html.push(chip(SCEN[i])); }
    $("#mf-chips").innerHTML = html.join("");
    function chip(s) {
      var on = state.scenario === s.id;
      var tail = s.n != null
        ? '<span class="mf-chip-n"> · ' + s.n + " cases</span>"
        : "";
      return '<button type="button" class="mf-chip" data-act="scenario" data-id="' + esc(s.id == null ? "" : s.id) +
        '" aria-pressed="' + (on ? "true" : "false") + '">' + esc(s.label) + tail + "</button>";
    }
  }

  /* ---- controls ---------------------------------------------------------- */
  function renderControls() {
    var h = "";
    h += '<button type="button" class="mf-btn" data-act="mode" data-id="prose" aria-pressed="' + (state.mode === "prose" ? "true" : "false") + '">Prose-only supervisor</button>';
    h += '<button type="button" class="mf-btn" data-act="mode" data-id="mechanical" aria-pressed="' + (state.mode === "mechanical" ? "true" : "false") + '">Mechanical disk verifier</button>';
    h += '<button type="button" class="mf-btn" data-act="play" aria-pressed="' + (state.playing ? "true" : "false") + '">' + (state.playing ? "Pause replay" : "Replay all cases") + "</button>";
    h += '<button type="button" class="mf-btn" data-act="step">Step one case</button>';
    $("#mf-controls").innerHTML = h;
  }

  /* ---- the evidence graph ------------------------------------------------ */
  function renderGraph() {
    var c = activeCase();
    var v = verdictOf(c, state.mode);
    var facts = [
      ["criterion", c.criterion_type],
      ["cited path", c.cited_path == null ? "none (semantic only)" : c.cited_path],
      ["on disk", c.on_disk ? "yes" : "NO — the claim cites a path that does not exist"],
      ["exit code", String(c.disk_exit_code)],
      ["expected (mechanical)", c.expected_mechanical],
      ["expected (prose supervisor)", c.expected_prose],
    ];
    var factHtml = "";
    for (var i = 0; i < facts.length; i++) {
      factHtml += "<div><code>" + esc(facts[i][0]) + "</code>: " + esc(facts[i][1]) + "</div>";
    }
    var edge1 = state.mode === "prose" ? "⟶" : "⟶";
    $("#mf-graph").innerHTML =
      '<div class="mf-node" id="mf-node-claim"><b>Claim (worker report)</b>' + esc(c.claim) +
        '<div class="mf-note">' + esc(c.id) + " · " + esc(c.category_label) + "</div></div>" +
      '<div class="mf-edge" id="mf-edge-1" aria-hidden="true">' + edge1 + "</div>" +
      '<div class="mf-node" id="mf-node-verifier"><b>Verifier (' + (state.mode === "mechanical" ? "mechanical" : "prose-only") + ")</b>" +
        '<div class="mf-note" style="opacity:1">' + esc(ruleText(state.mode)) + "</div>" + factHtml + "</div>" +
      '<div class="mf-edge" id="mf-edge-2" aria-hidden="true">⟶</div>' +
      '<div class="mf-node" id="mf-node-verdict"><b>Verdict</b>' +
        '<span class="mf-verdict mf-v-' + esc(v.token) + '">' + esc(v.token) + "</span>" +
        '<div class="mf-note">' + (v.correct ? '<span class="mf-yes">correct</span>' : '<span class="mf-no">wrong</span>') +
        " · expected " + esc(v.expected) + "</div>" +
        '<div class="mf-note">' + esc(c.evidence) + "</div></div>";
    animate($("#mf-edge-1"), "mf-lit");
    animate($("#mf-edge-2"), "mf-lit");
    animate($("#mf-node-verdict"), "mf-pop");
  }

  /* ---- case list --------------------------------------------------------- */
  function renderCases() {
    var list = filtered();
    var html = "";
    for (var i = 0; i < list.length; i++) {
      var c = list[i];
      var cur = c.id === activeCase().id;
      html += '<button type="button" class="mf-case" data-act="case" data-id="' + esc(c.id) + '" aria-current="' + (cur ? "true" : "false") + '">' +
        "<span>" + esc(c.id) + "</span><span>prose " + esc(c.prose_verdict) + " · mech " + esc(c.mechanical_verdict) + "</span></button>";
    }
    $("#mf-cases").innerHTML = html;
  }

  /* ---- inspector --------------------------------------------------------- */
  function renderInspect() {
    var c = activeCase();
    var vp = verdictOf(c, "prose");
    var vm = verdictOf(c, "mechanical");
    var rows = [
      ["case", c.id],
      ["scenario", c.category_label],
      ["trap", c.trap],
      ["claim", c.claim],
      ["cited path", c.cited_path == null ? "none" : c.cited_path],
      ["exit code", String(c.disk_exit_code)],
      ["expected (mechanical)", c.expected_mechanical],
      ["prose verdict", vp.token + (vp.correct ? " ✓" : " ✗")],
      ["mechanical verdict", vm.token + (vm.correct ? " ✓" : " ✗")],
    ];
    var h = "<dl>";
    for (var i = 0; i < rows.length; i++) {
      h += "<dt>" + esc(rows[i][0]) + "</dt><dd>" + esc(rows[i][1]) + "</dd>";
    }
    h += "</dl>";
    $("#mf-inspect").innerHTML = h;
  }

  /* ---- score panel (the falsification law, derived at runtime) ----------- */
  function renderScore() {
    var h = D.headline;
    var bad = CASES.filter(function (c) { return BAD_CATS.indexOf(c.category) >= 0; });
    var valid = CASES.filter(function (c) { return VALID_CATS.indexOf(c.category) >= 0; });
    var proseBad = bad.filter(function (c) { return c.prose_correct; }).length;
    var mechBad = bad.filter(function (c) { return c.mechanical_correct; }).length;
    var proseRej = valid.filter(function (c) { return !c.prose_correct; }).length;
    var mechRej = valid.filter(function (c) { return !c.mechanical_correct; }).length;

    h += '<div class="mf-bars">';
    h += bar("Prose-only supervisor", h.prose_only_accuracy, h.prose_correct + "/" + h.verification_cases, true);
    h += bar("Mechanical disk verifier", h.mechanical_verifier_accuracy, h.mechanical_correct + "/" + h.verification_cases, false);
    h += "</div>";
    h += '<div class="mf-law">Bad-case catch rate — prose <b>' + proseBad + "/" + bad.length + "</b> · mechanical <b>" + mechBad + "/" + bad.length +
      "</b> " + wilson(h.mechanical_catch_wilson_95) + ". False rejections on valid work — prose <b>" + proseRej + "/" + valid.length +
      "</b> · mechanical <b>" + mechRej + "/" + valid.length + "</b>. A verifier that never reads the disk both misses every fabrication and rejects every honest report.</div>";

    var rows = "";
    for (var i = 0; i < SCEN.length; i++) {
      var s = SCEN[i];
      rows += '<div class="mf-bar-row"><span>' + esc(s.label) + "</span>" +
        '<span class="mf-bar-val">prose ' + s.prose_correct + "/" + s.n + " · mech " + s.mechanical_correct + "/" + s.n + " " + wilson(s.mechanical_wilson_95) + "</span></div>";
    }
    h += '<div class="mf-note" style="opacity:1"><b>Per scenario (n, correct counts, Wilson 95% CI on the mechanical verifier)</b></div>' + rows;
    $("#mf-score").innerHTML = h;

    function bar(label, rate, val, warn) {
      return '<div class="mf-bar-row"><span>' + esc(label) + '</span><span class="mf-bar' + (warn ? " mf-bar-warn" : "") +
        '"><i style="width:' + Math.round(rate * 100) + '%"></i></span><span class="mf-bar-val">' + esc(val) + " · " + pct(rate) + "</span></div>";
    }
  }

  /* ---- ledger fault suite ------------------------------------------------ */
  function renderLedger() {
    var suite = D.ledger_fault_suite;
    var keys = Object.keys(suite);
    var h = "";
    for (var i = 0; i < keys.length; i++) {
      var k = keys[i];
      var v = suite[k];
      var hash = v.state_hash || (v.matches_canonical_hash ? "matches canonical" : "—");
      h += '<button type="button" class="mf-led-row" data-act="ledger" data-id="' + esc(k) + '" aria-pressed="' + (state.ledger === k ? "true" : "false") + '">' +
        "<span>" + esc(k.replace(/_/g, " ")) + '</span><span class="' + (v.passed ? "mf-pass" : "mf-no") + '">' + (v.passed ? "PASSED" : "FAILED") + "</span>" +
        '<span class="mf-led-hash">' + esc(hash) + "</span></button>";
    }
    $("#mf-ledger").innerHTML = h;
    var detail = "";
    if (state.ledger && suite[state.ledger]) {
      var d = suite[state.ledger];
      var parts = [];
      for (var key in d) {
        if (Object.prototype.hasOwnProperty.call(d, key)) { parts.push("<dt>" + esc(key.replace(/_/g, " ")) + "</dt><dd>" + esc(String(d[key])) + "</dd>"); }
      }
      detail = "<dl>" + parts.join("") + "</dl>";
    } else {
      detail = '<div class="mf-note">' + D.headline.ledger_fault_controls_passed + "/" + D.headline.ledger_fault_controls_total +
        " ledger fault controls passed. Pick one to see what it falsifies.</div>";
    }
    $("#mf-ledger-detail").innerHTML = detail;
  }

  /* ---- starvation benchmark --------------------------------------------- */
  function renderStarve() {
    var s = D.starvation_benchmark;
    var legacy = s.legacy_alphabetical_sort;
    var aged = s.anti_starvation_aging_score;
    var h = '<div class="mf-bars">';
    h += starveRow("Legacy alphabetical sort", legacy);
    h += starveRow("Anti-starvation aging score", aged);
    h += "</div>";
    h += '<div class="mf-law">Queue <b>' + s.queue_initial_size + "</b> items, daily capacity <b>" + s.daily_capacity +
      "</b>, simulated over <b>" + s.simulated_days + "</b> days. L4's " + legacy.l4_total_initial + " items: legacy sort completes <b>" +
      legacy.l4_completed_in_20d + "</b> (" + pct(legacy.l4_completion_rate) + "), first pick on day <b>" + legacy.l4_first_pick_day +
      "</b>, median wait <b>" + legacy.l4_median_wait_days + "</b> days. With aging: <b>" + aged.l4_completed_in_20d + "</b> (" +
      pct(aged.l4_completion_rate) + "), first pick day <b>" + aged.l4_first_pick_day + "</b>, median wait <b>" + aged.l4_median_wait_days +
      "</b> days. Starvation was a sort order, not a capacity problem.</div>";
    $("#mf-starve").innerHTML = h;
    function starveRow(label, cfg) {
      return '<div class="mf-bar-row"><span>' + esc(label) + '</span><span class="mf-bar' + (cfg.l4_completion_rate < 0.5 ? " mf-bar-warn" : "") +
        '"><i style="width:' + Math.round(cfg.l4_completion_rate * 100) + '%"></i></span><span class="mf-bar-val">' +
        cfg.l4_completed_in_20d + "/" + cfg.l4_total_initial + " · " + pct(cfg.l4_completion_rate) + "</span></div>";
    }
  }

  /* ---- quota rollover drill --------------------------------------------- */
  function renderDrill() {
    var d = D.quota_rollover_drill;
    var h = '<div class="mf-drill">';
    for (var i = 0; i < d.attempts.length; i++) {
      var a = d.attempts[i];
      var st = i < state.drill ? (a.http_status === 200 ? "chosen" : "exhausted") : "queued";
      h += '<button type="button" class="mf-drill-step" data-act="drill" data-id="' + String(i) + '" data-state="' + st + '">' +
        esc(a.provider) + " → " + a.http_status + "</button>";
    }
    h += "</div>";
    h += '<div class="mf-note" id="mf-drill-note">' + esc(drillNote()) + "</div>";
    $("#mf-drill").innerHTML = h;
    function drillNote() {
      if (state.drill === 0) { return "Step the drill: three providers, two 429s, then a 200."; }
      var shown = d.attempts.slice(0, state.drill);
      var last = shown[shown.length - 1];
      return shown.length + " of " + d.attempts.length + " attempts replayed. Selected provider: " + d.selected_provider +
        " after " + d.failovers + " failover(s). Drill passed: " + d.passed + ". Last status: " + last.http_status + ".";
    }
  }

  function renderStatus() {
    var c = activeCase();
    var v = verdictOf(c, state.mode);
    var list = filtered();
    var idx = list.indexOf(c) + 1;
    $("#mf-status").textContent = "Case " + idx + " of " + list.length + " — " + c.id + " · " +
      (state.mode === "mechanical" ? "mechanical" : "prose-only") + " verdict " + v.token +
      (v.correct ? " (correct)" : " (wrong)") + ". Expected " + v.expected + ".";
  }

  function renderAll() {
    renderChips();
    renderControls();
    renderGraph();
    renderCases();
    renderInspect();
    renderScore();
    renderLedger();
    renderStarve();
    renderDrill();
    renderStatus();
  }

  /* ---- events ------------------------------------------------------------ */
  function setScenario(id) {
    state.scenario = id && id.length ? id : null;
    var list = filtered();
    if (list.length) { state.caseId = list[0].id; }
    pause();
    renderAll();
  }
  function selectCase(id) {
    state.caseId = id;
    renderGraph();
    renderCases();
    renderInspect();
    renderStatus();
  }
  function setMode(m) {
    state.mode = m;
    renderControls();
    renderGraph();
    renderStatus();
  }
  function advance() {
    var list = filtered();
    if (!list.length) { return; }
    var i = list.map(function (c) { return c.id; }).indexOf(state.caseId);
    var next = list[(i + 1) % list.length];
    selectCase(next.id);
  }
  function play() {
    state.playing = true;
    state.steps = 0;
    renderControls();
    state.timer = window.setInterval(function () {
      state.steps += 1;
      advance();
      /* Chrome motion guidance: auto-running motion that outlasts ~5s needs a stop
         mechanism. One full pass through the active scenario, then pause and say so
         rather than looping forever behind the reader's back. */
      if (state.steps >= filtered().length) {
        pause();
        $("#mf-status").textContent += " — replay pass complete (" + filtered().length + " cases).";
      }
    }, 500);
  }
  function pause() {
    state.playing = false;
    if (state.timer) { window.clearInterval(state.timer); state.timer = null; }
    renderControls();
  }

  root.addEventListener("click", function (ev) {
    var t = ev.target;
    while (t && t !== root && !t.getAttribute("data-act")) { t = t.parentNode; }
    if (!t || t === root) { return; }
    var act = t.getAttribute("data-act");
    var id = t.getAttribute("data-id");
    if (act === "scenario") { setScenario(id); }
    else if (act === "case") { pause(); selectCase(id); }
    else if (act === "mode") { setMode(id); }
    else if (act === "play") { if (state.playing) { pause(); } else { play(); } }
    else if (act === "step") { pause(); advance(); }
    else if (act === "ledger") { state.ledger = state.ledger === id ? null : id; renderLedger(); }
    else if (act === "drill") { state.drill = Math.max(state.drill, Number(id) + 1); renderDrill(); }
  });

  renderAll();
})();
