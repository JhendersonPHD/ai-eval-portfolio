/* OTel token-burn comparison island (ztb) — zero-CDN, no deps, no innerHTML.
   Reads window.__ZTB__ (emitted by scripts/build_ztb_data.py from the
   verified agent-zombie-trace fixture report) and renders a comparable
   burn breakdown with two independent toggles:
     view  — which traces to compare (all / zombie-vs-clean / retry-vs-clean)
     scale — absolute tokens or share of each trace's own token budget
   Every number shown is derived from __ZTB__ at render time; nothing is
   hard-coded. DOM is built with createElement/textContent so the data file
   can never inject markup. */
(function () {
  "use strict";
  var root = document.getElementById("ztb-root");
  if (!root) return;
  var data = window.__ZTB__;
  if (!data || !data.traces || !data.traces.length) {
    var miss = document.createElement("p");
    miss.className = "ztb-prov";
    miss.textContent = "Token-burn data unavailable (site/ztb-data.js failed to load).";
    root.appendChild(miss);
    return;
  }

  var VIEWS = [
    { id: "all", label: "All three traces", traces: null },
    { id: "zombie", label: "Zombie vs clean", traces: ["zombie", "clean"] },
    { id: "retry", label: "Retry vs clean", traces: ["retry", "clean"] }
  ];
  var SCALES = [
    { id: "tokens", label: "Tokens" },
    { id: "percent", label: "Share of trace" }
  ];
  var state = { view: "all", scale: "tokens" };

  function byVerdict(v) {
    for (var i = 0; i < data.traces.length; i++) {
      if (data.traces[i].verdict === v) return data.traces[i];
    }
    return null;
  }
  function fmt(n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ","); }
  function pct(part, whole) { return whole > 0 ? (part / whole) * 100 : 0; }
  function visible() {
    var v = VIEWS.filter(function (x) { return x.id === state.view; })[0];
    if (!v.traces) return data.traces.slice();
    var out = [];
    v.traces.forEach(function (verdict) {
      var t = byVerdict(verdict);
      if (t) out.push(t);
    });
    return out;
  }

  /* ---- static skeleton (built once) ---------------------------------- */
  var panel = document.createElement("div");
  panel.className = "ztb-panel";

  var stats = document.createElement("ul");
  stats.className = "ztb-stats";
  stats.setAttribute("aria-label", "Token-burn totals across the fixture traces");
  [
    ["spans", "spans"],
    ["tokens_in", "tokens in"],
    ["tokens_out", "tokens out"],
    ["tokens", "tokens"],
    ["burn", "burned in loops"]
  ].forEach(function (pair) {
    var li = document.createElement("li");
    var b = document.createElement("b");
    b.textContent = fmt(data.totals[pair[0]]);
    li.appendChild(b);
    li.appendChild(document.createTextNode(" " + pair[1]));
    stats.appendChild(li);
  });
  panel.appendChild(stats);

  function segmented(name, options, onPick) {
    var group = document.createElement("div");
    group.className = "ztb-group";
    var label = document.createElement("span");
    label.className = "ztb-group-label";
    label.id = "ztb-lbl-" + name;
    label.textContent = name;
    group.appendChild(label);
    var seg = document.createElement("div");
    seg.className = "ztb-seg";
    seg.setAttribute("role", "group");
    seg.setAttribute("aria-labelledby", label.id);
    var buttons = [];
    options.forEach(function (opt) {
      var b = document.createElement("button");
      b.type = "button";
      b.textContent = opt.label;
      b.setAttribute("data-ztb-" + name, opt.id);
      b.setAttribute("aria-pressed", "false");
      b.addEventListener("click", function () { onPick(opt.id); });
      buttons.push(b);
      seg.appendChild(b);
    });
    group.appendChild(seg);
    return { group: group, buttons: buttons };
  }

  var viewSeg = segmented("view", VIEWS, function (id) { state.view = id; render(); });
  var scaleSeg = segmented("scale", SCALES, function (id) { state.scale = id; render(); });
  var controls = document.createElement("div");
  controls.className = "ztb-controls";
  controls.appendChild(viewSeg.group);
  controls.appendChild(scaleSeg.group);
  panel.appendChild(controls);

  var rows = document.createElement("ul");
  rows.className = "ztb-rows";
  panel.appendChild(rows);

  var legend = document.createElement("ul");
  legend.className = "ztb-legend";
  legend.setAttribute("aria-label", "Bar segment legend");
  [["ztb-seg-useful", "useful tokens (produced output or outside a loop)"],
   ["ztb-seg-burn", "burned in a loop with zero output"]].forEach(function (pair) {
    var li = document.createElement("li");
    var sw = document.createElement("span");
    sw.className = "ztb-swatch " + pair[0];
    li.appendChild(sw);
    li.appendChild(document.createTextNode(pair[1]));
    legend.appendChild(li);
  });
  panel.appendChild(legend);

  var readout = document.createElement("p");
  readout.className = "ztb-readout";
  readout.setAttribute("aria-live", "polite");
  panel.appendChild(readout);

  var prov = document.createElement("p");
  prov.className = "ztb-prov";
  prov.appendChild(document.createTextNode("Spans re-parsed from the verified fixture report "));
  var src = document.createElement("a");
  src.href = data.source.replace(/^site\//, "");
  src.textContent = data.source;
  prov.appendChild(src);
  prov.appendChild(document.createTextNode(" by scripts/build_ztb_data.py. Rule: " + data.rule + ". Loop floor: " + data.loop_floor + "."));
  panel.appendChild(prov);
  root.appendChild(panel);

  /* ---- render (re-run on every toggle) ------------------------------- */
  function render() {
    viewSeg.buttons.forEach(function (b) {
      b.setAttribute("aria-pressed", b.getAttribute("data-ztb-view") === state.view ? "true" : "false");
    });
    scaleSeg.buttons.forEach(function (b) {
      b.setAttribute("aria-pressed", b.getAttribute("data-ztb-scale") === state.scale ? "true" : "false");
    });

    while (rows.firstChild) rows.removeChild(rows.firstChild);
    var shown = visible();
    var perToken = state.scale === "tokens";

    shown.forEach(function (t) {
      var useful = t.tokens - t.burn;
      var li = document.createElement("li");
      li.className = "ztb-row";
      li.setAttribute("data-verdict", t.verdict);
      li.setAttribute("data-trace", t.id);

      var head = document.createElement("div");
      head.className = "ztb-rowhead";
      var v = document.createElement("span");
      v.className = "ztb-verdict";
      v.textContent = t.verdict;
      var n = document.createElement("span");
      n.className = "ztb-name";
      n.textContent = t.id + " · " + t.spans + " spans";
      var f = document.createElement("span");
      f.className = "ztb-figures";
      f.textContent = perToken
        ? fmt(t.burn) + " burned / " + fmt(t.tokens) + " tokens"
        : pct(t.burn, t.tokens).toFixed(1) + "% burned of " + fmt(t.tokens) + " tokens";
      head.appendChild(v);
      head.appendChild(n);
      head.appendChild(f);
      li.appendChild(head);

      var bar = document.createElement("div");
      bar.className = "ztb-bar";
      bar.setAttribute("role", "img");
      bar.setAttribute(
        "aria-label",
        t.id + ": " + fmt(useful) + " useful tokens, " + fmt(t.burn) + " burned tokens"
      );
      var su = document.createElement("span");
      su.className = "ztb-seg-useful";
      su.style.width = (perToken ? pct(useful, data.totals.tokens) : pct(useful, t.tokens)) + "%";
      var sb = document.createElement("span");
      sb.className = "ztb-seg-burn";
      sb.style.width = (perToken ? pct(t.burn, data.totals.tokens) : pct(t.burn, t.tokens)) + "%";
      bar.appendChild(su);
      bar.appendChild(sb);
      li.appendChild(bar);
      rows.appendChild(li);
    });

    while (readout.firstChild) readout.removeChild(readout.firstChild);
    var worst = byVerdict("zombie");
    var clean = byVerdict("clean");
    if (worst && clean) {
      var ratio = clean.tokens > 0 ? worst.burn / clean.tokens : 0;
      readout.appendChild(document.createTextNode("The zombie trace burned "));
      var b1 = document.createElement("b");
      b1.textContent = fmt(worst.burn) + " tokens";
      readout.appendChild(b1);
      readout.appendChild(document.createTextNode(" with zero output — "));
      var b2 = document.createElement("b");
      b2.textContent = ratio.toFixed(2) + "×";
      readout.appendChild(b2);
      readout.appendChild(document.createTextNode(
        " the clean trace's entire " + fmt(clean.tokens) + "-token budget. Showing " +
        shown.length + " of " + data.traces.length + " traces on the " +
        (perToken ? "absolute-token" : "per-trace share") + " scale."
      ));
    }
  }

  render();
})();
