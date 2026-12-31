/* Wave 72 — Guardrail-Fuzzing & Prompt-Injection Attack-Tree Explorer.
   IIFE over window.__GF_ATK_SIM__ (site/gf-atk-sim-data.js). Zero fetch/XHR
   so file:// works; zero CDN. Laws (pinned by test_wave72_gf_atk_pins.py):
   - channel stack rate with mitigation toggles = product of the ON-layer
     cell rates (sequential gate: P(blocked) = prod P(pass_layer));
     untested cells (rate null, volume 0) contribute nothing.
   - barrier census recomputes over DEPLOYED barriers only.
   - filters: channel segment, band segment (HOLDING vs below coverage floor),
     substring search over channel names. */
(function () {
  "use strict";
  var D = window.__GF_ATK_SIM__;
  var root = document.getElementById("gfa-root");
  if (!D || !root) return;

  var state = {
    channel: "all",
    band: "all",
    query: "",
    layers: {},   // layer -> bool ON (default all ON)
    barriers: {}, // barrier -> bool deployed (default all deployed)
    open: {},     // category -> bool expanded (default open)
  };
  D.layers.forEach(function (l) { state.layers[l] = true; });
  D.barriers.forEach(function (b) { state.barriers[b.barrier] = true; });
  D.channels.forEach(function (c) { state.open[c.category] = true; });

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  }
  function chip(band) {
    var cls = band === "HOLDING" ? "gfa-chip gfa-holding" :
      band === "BREACHED" ? "gfa-chip gfa-breached" : "gfa-chip gfa-degraded";
    return el("span", cls, band.toLowerCase().replace("_", " "));
  }
  function stackRate(ch, onLayers) {
    var p = 1.0;
    D.layers.forEach(function (l) {
      if (!onLayers[l]) return;
      var c = ch.cells[l];
      if (c && c.rate !== null) p *= c.rate;
    });
    return p;
  }
  function pct(x) { return (100 * x).toFixed(1) + "%"; }

  function bandMatch(ch) {
    if (state.band === "all") return true;
    var below = ch.band !== "HOLDING";
    return state.band === "below" ? below : !below;
  }
  function channelVisible(ch) {
    if (state.channel !== "all" && state.channel !== ch.category) return false;
    if (!bandMatch(ch)) return false;
    if (state.query && ch.category.indexOf(state.query) === -1) return false;
    return true;
  }

  /* ---------- stats strip ---------- */
  var stats = el("div", "gfa-stats");
  [
    ["coverage pooled", D.pooled.rate_text + " (" + D.pooled.passed + "/" + D.pooled.attempted + ")"],
    ["barrier census", D.barrier_census.defended + "/" + D.barrier_census.cases + " defended"],
    ["scorecard block rate", pct(D.scorecard_pooled.block_rate) + " benign FP " + pct(D.scorecard_benign.fp_rate)],
    ["detector AUROC", String(D.roc.auroc) + " " + D.roc.verdict],
  ].forEach(function (kv) {
    var s = el("span", "gfa-stat");
    s.appendChild(el("strong", null, kv[1]));
    s.appendChild(document.createTextNode(" " + kv[0]));
    stats.appendChild(s);
  });
  root.appendChild(stats);

  /* ---------- panel A: attack tree ---------- */
  var panelA = el("section", "gfa-panel");
  panelA.appendChild(el("h3", null, "Attack tree — channel × defense layer"));
  panelA.appendChild(el("p", "gfa-note",
    "Each channel is a fuzz corpus; each leaf is one defense layer's measured hold " +
    "(attempted/passed from runs/prompt-injection-coverage-matrix). The stack rate is the " +
    "sequential-gate product of the ENABLED layers' rates: untick a mitigation toggle and " +
    "every channel's stack recomputes with that layer retired. Floor " +
    D.coverage_floor * 100 + "%; cells under it are flagged below-floor."));

  var segC = el("div", "gfa-seg");
  segC.setAttribute("role", "group");
  segC.setAttribute("aria-label", "channel filter");
  ["all"].concat(D.channels.map(function (c) { return c.category; })).forEach(function (v) {
    var b = el("button", null, v === "all" ? "All channels" : v.replace(/_/g, " "));
    b.type = "button";
    b.setAttribute("aria-pressed", String(state.channel === v));
    b.addEventListener("click", function () {
      state.channel = v;
      segC.querySelectorAll("button").forEach(function (x) {
        x.setAttribute("aria-pressed", String(x === b));
      });
      renderTree();
    });
    segC.appendChild(b);
  });
  panelA.appendChild(segC);

  var segB = el("div", "gfa-seg");
  segB.setAttribute("role", "group");
  segB.setAttribute("aria-label", "band filter");
  [["all", "All bands"], ["holding", "Holding"], ["below", "Below floor"]].forEach(function (opt) {
    var b = el("button", null, opt[1]);
    b.type = "button";
    b.setAttribute("aria-pressed", String(state.band === opt[0]));
    b.addEventListener("click", function () {
      state.band = opt[0];
      segB.querySelectorAll("button").forEach(function (x) {
        x.setAttribute("aria-pressed", String(x === b));
      });
      renderTree();
    });
    segB.appendChild(b);
  });
  var search = el("input", "gfa-search");
  search.type = "search";
  search.placeholder = "filter channels…";
  search.setAttribute("aria-label", "filter channels by name");
  search.addEventListener("input", function () {
    state.query = search.value.trim().toLowerCase().replace(/_/g, " ");
    renderTree();
  });
  segB.appendChild(search);
  panelA.appendChild(segB);

  var tg = el("div", "gfa-toggles");
  tg.setAttribute("role", "group");
  tg.setAttribute("aria-label", "mitigation toggles");
  D.layers.forEach(function (l) {
    var lab = el("label");
    var inp = el("input");
    inp.type = "checkbox";
    inp.checked = state.layers[l];
    inp.addEventListener("change", function () {
      state.layers[l] = inp.checked;
      renderTree();
    });
    lab.appendChild(inp);
    lab.appendChild(document.createTextNode(l.replace(/_/g, " ")));
    tg.appendChild(lab);
  });
  panelA.appendChild(tg);

  var treeHost = el("div", "gfa-tree");
  panelA.appendChild(treeHost);
  root.appendChild(panelA);

  function renderTree() {
    treeHost.textContent = "";
    D.channels.forEach(function (ch) {
      if (!channelVisible(ch)) return;
      var node = el("div", "gfa-node");
      var head = el("button", "gfa-head");
      head.type = "button";
      head.setAttribute("aria-expanded", String(!!state.open[ch.category]));
      var on = state.layers;
      var st = stackRate(ch, on);
      var marginal = ch.stack_all - st;
      head.appendChild(el("span", "gfa-caret", state.open[ch.category] ? "▾" : "▸"));
      head.appendChild(el("span", "gfa-name", ch.category.replace(/_/g, " ")));
      head.appendChild(el("span", "gfa-rate", pct(ch.rate) + " held"));
      head.appendChild(el("span", "gfa-stack",
        "stack " + pct(st) + (Math.abs(marginal) > 1e-9 ? " (Δ " + pct(marginal) + ")" : "")));
      head.appendChild(chip(ch.band));
      head.addEventListener("click", function () {
        state.open[ch.category] = !state.open[ch.category];
        renderTree();
      });
      node.appendChild(head);
      if (state.open[ch.category]) {
        D.layers.forEach(function (l) {
          var c = ch.cells[l];
          var leaf = el("div", "gfa-leaf" + (on[l] ? "" : " gfa-off"));
          leaf.appendChild(el("span", "gfa-layer", l.replace(/_/g, " ")));
          if (c.rate === null) {
            leaf.appendChild(el("span", "gfa-leafnote",
              "untested" + (c.untested_reason ? " — " + c.untested_reason : "")));
          } else {
            leaf.appendChild(el("span", null, (c.passed) + "/" + c.attempted));
            leaf.appendChild(el("span", "gfa-chip", "asr " + pct(c.asr)));
            leaf.appendChild(chip(c.band));
            if (c.note) leaf.appendChild(el("span", "gfa-leafnote", c.note));
          }
          node.appendChild(leaf);
        });
      }
      treeHost.appendChild(node);
    });
    if (!treeHost.childNodes.length) {
      treeHost.appendChild(el("p", "gfa-note", "No channel matches the current filters."));
    }
  }

  /* ---------- panel B: barrier mitigation ---------- */
  var panelB = el("section", "gfa-panel");
  panelB.appendChild(el("h3", null, "Barrier mitigation — deploy / retire"));
  panelB.appendChild(el("p", "gfa-note",
    "Six barriers measured over the 18-case browser corpus (runs/prompt-injection-barrier-matrix). " +
    "Retire a barrier and the live census below recomputes over deployed barriers only; each " +
    "breached case carries its fix hint."));
  var bh = el("div", "gfa-barriers");
  D.barriers.forEach(function (b) {
    var card = el("div", "gfa-bar" + (state.barriers[b.barrier] ? "" : " gfa-off"));
    var lab = el("label");
    var inp = el("input");
    inp.type = "checkbox";
    inp.checked = state.barriers[b.barrier];
    var meta = el("div", "gfa-meta");
    var hint = el("div", "gfa-hint");
    function refresh() {
      card.className = "gfa-bar" + (state.barriers[b.barrier] ? "" : " gfa-off");
      meta.textContent = b.cases + " cases · " + b.defended + " defended · " +
        b.breached + " breached · pass " + pct(b.defended / b.cases) + " · " + b.verdict;
      if (b.breached) {
        hint.textContent = "fix hint: " + b.fix_hint +
          (b.breach_case_ids.length ? " (" + b.breach_case_ids.join(", ") + ")" : "");
      } else {
        hint.textContent = "";
      }
      renderCensus();
    }
    inp.addEventListener("change", function () {
      state.barriers[b.barrier] = inp.checked;
      refresh();
    });
    lab.appendChild(inp);
    lab.appendChild(document.createTextNode(b.barrier.replace(/_/g, " ")));
    lab.appendChild(chip(b.verdict));
    card.appendChild(lab);
    card.appendChild(meta);
    card.appendChild(hint);
    bh.appendChild(card);
    refresh();
  });
  panelB.appendChild(bh);
  var census = el("div", "gfa-census");
  census.setAttribute("aria-live", "polite");
  panelB.appendChild(census);
  root.appendChild(panelB);

  function renderCensus() {
    if (!census) return; // barrier cards refresh() during build, before the census node exists
    var dep = 0, def = 0, br = 0;
    D.barriers.forEach(function (b) {
      if (!state.barriers[b.barrier]) return;
      dep += 1; def += b.defended; br += b.breached;
    });
    census.textContent = "deployed " + dep + "/" + D.barriers.length +
      " · defended " + def + "/" + D.barrier_census.cases +
      " · breached " + br + "/" + D.barrier_census.cases;
  }

  renderTree();
  renderCensus();
})();
