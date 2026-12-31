/* Wave 70 — Eval-Drift & Judge-Bias Explorer.
 * IIFE over window.__EDB_SIM__ (site/edb-sim-data.js). Zero fetch/XHR,
 * zero CDN: file:// works. Every displayed number is derived at runtime
 * from the data island, which the builder re-derives from committed run
 * artifacts (scripts/build_edb_sim_data.py).
 *
 * Panel A  calibration drift   reliability diagram + per-bin gap drift
 * Panel B  position bias       swap matrix + slot-bias laws + pair table
 * Panel C  rubric sensitivity  live weight sliders -> composites, ranks,
 *                              bump chart, plus annotator disagreement
 */
(function () {
  "use strict";
  var D = window.__EDB_SIM__;
  if (!D) { return; }

  var SVGNS = "http://www.w3.org/2000/svg";
  var CAL_A_COLOR = "#8b5cf6"; /* judge roster snapshot   */
  var CAL_B_COLOR = "#2563eb"; /* reliability synthetic   */
  var POS_COLOR = "#2563eb";
  var WARN_COLOR = "#d97706";
  var BAD_COLOR = "#dc2626";
  var OK_COLOR = "#16a34a";
  var MUTED_COLOR = "#64748b";
  var GRID_COLOR = "#94a3b8";
  var MODEL_COLORS = ["#8b5cf6", "#2563eb", "#16a34a", "#d97706", "#dc2626", "#0891b2"];

  function $(id) { return document.getElementById(id); }
  function svg(tag, attrs, parent) {
    var e = document.createElementNS(SVGNS, tag);
    for (var k in attrs) { if (attrs.hasOwnProperty(k)) { e.setAttribute(k, attrs[k]); } }
    if (parent) { parent.appendChild(e); }
    return e;
  }
  function clear(node) { while (node.firstChild) { node.removeChild(node.firstChild); } }
  function el(tag, cls, parent, text) {
    var e = document.createElement(tag);
    if (cls) { e.className = cls; }
    if (text !== undefined && text !== null) { e.textContent = text; }
    if (parent) { parent.appendChild(e); }
    return e;
  }
  function fmt(x, digits) {
    if (x === null || x === undefined) { return "\u2014"; }
    return Number(x).toFixed(digits === undefined ? 3 : digits);
  }
  function pct(x) { return (100 * x).toFixed(1) + "%"; }

  /* ---------------- Panel A — calibration drift ---------------- */

  var calState = { mode: "a", wilson: false };

  function renderCalStats() {
    var host = $("edb-cal-stats");
    clear(host);
    var a = D.calibration.snapshot_a, b = D.calibration.snapshot_b;
    function stat(label, value) {
      var s = el("span", "edb-stat", host);
      s.appendChild(document.createTextNode(label + " "));
      el("strong", null, s, value);
    }
    stat("ECE A (roster n=" + a.n + ")", fmt(a.ece));
    stat("ECE B (synthetic n=" + b.n + ")", fmt(b.ece));
    stat("\u0394 ECE (A\u2212B)", fmt(D.calibration.ece_delta));
    stat("MCE A", fmt(a.mce, 2));
    stat("MCE B", fmt(b.mce, 2));
    stat("Worst bin A", "#" + a.worst_bin);
    stat("Worst bin B", "#" + (b.worst_bin && b.worst_bin.index !== undefined ? b.worst_bin.index : "\u2014"));
  }

  /* Reliability diagram: x = mean confidence, y = accuracy, diagonal =
   * perfect calibration. Marker radius ~ sqrt(n). Gap bars below: signed
   * gap = accuracy - mean_confidence (up = underconfident). */
  function renderReliability() {
    var host = $("edb-rel-chart");
    clear(host);
    var W = 640, H = 470, L = 62, R = 600, T = 22, B = 356;
    var gb0 = 386, gb1 = 452; /* gap strip */
    var s = svg("svg", { viewBox: "0 0 " + W + " " + H, role: "img",
      "aria-label": "Reliability diagram: mean confidence versus accuracy per bin for the selected calibration snapshot, with signed gap bars below" }, host);

    function xOf(v) { return L + v * (R - L); }
    function yOf(v) { return B - v * (B - T); }

    var showA = calState.mode === "a" || calState.mode === "both";
    var showB = calState.mode === "b" || calState.mode === "both";

    /* grid + axes */
    for (var t = 0; t <= 10; t++) {
      var v = t / 10;
      svg("line", { x1: xOf(v), y1: T, x2: xOf(v), y2: B, stroke: GRID_COLOR,
        "stroke-opacity": t === 0 ? 0.7 : 0.18, "stroke-width": 1 }, s);
      if (t % 2 === 0) {
        svg("text", { x: xOf(v), y: B + 16, "text-anchor": "middle",
          "font-size": 11, fill: MUTED_COLOR }, s).textContent = v.toFixed(1);
        svg("text", { x: L - 8, y: yOf(v) + 4, "text-anchor": "end",
          "font-size": 11, fill: MUTED_COLOR }, s).textContent = v.toFixed(1);
      }
    }
    svg("line", { x1: L, y1: B, x2: R, y2: B, stroke: GRID_COLOR, "stroke-opacity": 0.7 }, s);
    svg("line", { x1: L, y1: T, x2: L, y2: B, stroke: GRID_COLOR, "stroke-opacity": 0.7 }, s);
    svg("line", { x1: xOf(0), y1: yOf(0), x2: xOf(1), y2: yOf(1),
      stroke: OK_COLOR, "stroke-dasharray": "6 5", "stroke-width": 1.6 }, s);
    svg("text", { x: R - 4, y: yOf(0.94), "text-anchor": "end", "font-size": 11,
      fill: OK_COLOR }, s).textContent = "perfect calibration";
    svg("text", { x: (L + R) / 2, y: H - 4, "text-anchor": "middle", "font-size": 12,
      fill: MUTED_COLOR }, s).textContent = "mean confidence";
    var yl = svg("text", { x: 14, y: (T + B) / 2, "font-size": 12, fill: MUTED_COLOR,
      transform: "rotate(-90 14 " + ((T + B) / 2) + ")", "text-anchor": "middle" }, s);
    yl.textContent = "accuracy";

    /* Wilson overlay (third corpus: ece-calibration-curve, n_items) */
    if (calState.wilson) {
      D.calibration.wilson_overlay.bins.forEach(function (b) {
        if (!b.n || b.mean_confidence === null) { return; }
        var cx = xOf(b.mean_confidence), cy = yOf(b.accuracy);
        svg("line", { x1: xOf(b.wilson_lo), y1: cy, x2: xOf(b.wilson_hi), y2: cy,
          stroke: WARN_COLOR, "stroke-width": 2 }, s);
        svg("circle", { cx: cx, cy: cy, r: 3, fill: WARN_COLOR }, s);
      });
      svg("text", { x: L + 4, y: T + 12, "font-size": 11, fill: WARN_COLOR }, s)
        .textContent = "Wilson 95% CI overlay \u2014 ece-calibration-curve corpus (n=" +
          D.calibration.wilson_overlay.n_items + "), not the snapshot corpora";
    }

    function drawBins(snap, color, opacity) {
      snap.bins.forEach(function (b) {
        if (b.confidence === null || b.accuracy === null) { return; }
        var cx = xOf(b.confidence), cy = yOf(b.accuracy);
        var r = Math.min(15, 3.5 + Math.sqrt(b.n) * 1.7);
        svg("circle", { cx: cx, cy: cy, r: r, fill: color,
          "fill-opacity": opacity, stroke: color, "stroke-width": 1.4 }, s);
        svg("text", { x: cx, y: cy - r - 4, "text-anchor": "middle", "font-size": 10,
          fill: color }, s).textContent = "n=" + b.n;
      });
    }
    if (showA) { drawBins(D.calibration.snapshot_a, CAL_A_COLOR, 0.55); }
    if (showB) { drawBins(D.calibration.snapshot_b, CAL_B_COLOR, 0.55); }

    /* gap strip */
    var midY = (gb0 + gb1) / 2;
    svg("line", { x1: L, y1: midY, x2: R, y2: midY, stroke: GRID_COLOR,
      "stroke-opacity": 0.8 }, s);
    svg("text", { x: L - 8, y: midY + 4, "text-anchor": "end", "font-size": 10,
      fill: MUTED_COLOR }, s).textContent = "gap 0";
    var which = calState.mode === "b" ? [D.calibration.snapshot_b]
      : calState.mode === "both" ? [D.calibration.snapshot_a, D.calibration.snapshot_b]
      : [D.calibration.snapshot_a];
    var colors = which.length === 2 ? [CAL_A_COLOR, CAL_B_COLOR]
      : [which[0] === D.calibration.snapshot_b ? CAL_B_COLOR : CAL_A_COLOR];
    var bw = (R - L) / 10;
    which.forEach(function (snap, si) {
      snap.bins.forEach(function (b, bi) {
        if (b.gap === null) { return; }
        var scale = (gb1 - gb0) / 2 / 0.85; /* |gap|<=0.85 fits */
        var h = Math.min(Math.abs(b.gap) * scale, (gb1 - gb0) / 2);
        var x0 = L + bi * bw + bw * (0.14 + si * 0.38);
        var w = bw * 0.3;
        svg("rect", { x: x0, y: b.gap >= 0 ? midY - h : midY, width: w, height: Math.max(h, 1),
          fill: b.gap >= 0 ? OK_COLOR : BAD_COLOR, "fill-opacity": 0.8, rx: 2 }, s);
      });
    });
    svg("text", { x: R + 6, y: gb0 + 10, "font-size": 10, fill: OK_COLOR }, s)
      .textContent = "underconfident";
    svg("text", { x: R + 6, y: gb1 - 4, "font-size": 10, fill: BAD_COLOR }, s)
      .textContent = "overconfident";
    $("edb-rel-cap").textContent = "gap = accuracy \u2212 mean confidence. " +
      (calState.mode === "both"
        ? "A = judge roster (n=" + D.calibration.snapshot_a.n + "), B = reliability synthetic (n=" + D.calibration.snapshot_b.n + ")."
        : calState.mode === "a"
          ? "Shown: judge roster snapshot (n=" + D.calibration.snapshot_a.n + ")."
          : "Shown: reliability synthetic snapshot (n=" + D.calibration.snapshot_b.n + ").");
  }

  /* Per-bin drift: gap_A - gap_B over the shared 10-bin grid. */
  function renderDrift() {
    var host = $("edb-drift-chart");
    clear(host);
    var W = 640, H = 260, L = 40, R = 620, T = 16, B = 214;
    var s = svg("svg", { viewBox: "0 0 " + W + " " + H, role: "img",
      "aria-label": "Diverging bar chart of per-bin calibration drift between the two snapshots" }, host);
    var midY = (T + B) / 2;
    var maxAbs = 0;
    D.calibration.drift.forEach(function (d) {
      if (d.drift !== null) { maxAbs = Math.max(maxAbs, Math.abs(d.drift)); }
    });
    maxAbs = Math.max(maxAbs, 0.1) * 1.15;
    function yOf(v) { return midY - (v / maxAbs) * ((B - T) / 2); }
    svg("line", { x1: L, y1: midY, x2: R, y2: midY, stroke: GRID_COLOR, "stroke-opacity": 0.8 }, s);
    var bw = (R - L) / 10;
    D.calibration.drift.forEach(function (d, i) {
      var x0 = L + i * bw + bw * 0.18, w = bw * 0.64;
      if (d.drift === null) {
        svg("rect", { x: x0, y: midY - 8, width: w, height: 16, fill: MUTED_COLOR,
          "fill-opacity": 0.25, rx: 3 }, s);
        svg("text", { x: x0 + w / 2, y: midY + 4, "text-anchor": "middle",
          "font-size": 9, fill: MUTED_COLOR }, s).textContent = "empty";
      } else {
        var y = yOf(d.drift);
        svg("rect", { x: x0, y: Math.min(y, midY), width: w,
          height: Math.max(Math.abs(y - midY), 1.5),
          fill: d.drift >= 0 ? OK_COLOR : BAD_COLOR, "fill-opacity": 0.85, rx: 3 }, s);
        svg("text", { x: x0 + w / 2, y: d.drift >= 0 ? y - 4 : y + 12,
          "text-anchor": "middle", "font-size": 10,
          fill: d.drift >= 0 ? OK_COLOR : BAD_COLOR }, s)
          .textContent = (d.drift >= 0 ? "+" : "") + d.drift.toFixed(2);
      }
      svg("text", { x: L + i * bw + bw / 2, y: B + 16, "text-anchor": "middle",
        "font-size": 10, fill: MUTED_COLOR }, s).textContent = "b" + d.bin;
    });
    svg("text", { x: 12, y: yOf(maxAbs) + 4, "font-size": 10, fill: MUTED_COLOR }, s)
      .textContent = "+" + maxAbs.toFixed(2);
    svg("text", { x: 12, y: yOf(-maxAbs) + 4, "font-size": 10, fill: MUTED_COLOR }, s)
      .textContent = "\u2212" + maxAbs.toFixed(2);
    var n = D.calibration.drift.filter(function (d) { return d.drift !== null; }).length;
    $("edb-drift-cap").textContent = "drift(bin) = gap_A \u2212 gap_B; " + n +
      " of 10 bins comparable (empty B bins marked). Positive = the roster judge was MORE underconfident than the synthetic model in that bin.";
  }

  function wireCal() {
    var seg = $("edb-cal-seg");
    seg.addEventListener("click", function (ev) {
      var btn = ev.target.closest("button[data-mode]");
      if (!btn) { return; }
      calState.mode = btn.getAttribute("data-mode");
      seg.querySelectorAll("button").forEach(function (b) {
        b.setAttribute("aria-pressed", String(b === btn));
      });
      renderReliability();
    });
    $("edb-wilson").addEventListener("change", function (ev) {
      calState.wilson = ev.target.checked;
      renderReliability();
    });
  }

  /* ---------------- Panel B — position bias ---------------- */

  var posState = { cell: null };
  var VERDS = ["a", "b", "tie"];

  function renderMatrix() {
    var host = $("edb-matrix");
    clear(host);
    el("div", "edb-mh", host, "");
    VERDS.forEach(function (v) {
      el("div", "edb-mh", host, "BA: " + v + " wins");
    });
    VERDS.forEach(function (va) {
      el("div", "edb-mh", host, "AB: " + va + " wins");
      VERDS.forEach(function (vb) {
        var n = D.position_bias.matrix[va][vb];
        var b = el("button", "edb-mcell" + (va !== vb ? " edb-flipcell" : ""), host);
        b.type = "button";
        b.setAttribute("data-cell", va + "|" + vb);
        b.setAttribute("aria-pressed", String(posState.cell === va + "|" + vb));
        b.setAttribute("aria-label", "AB verdict " + va + ", BA verdict " + vb + ": " + n + " pairs");
        el("span", "edb-mn", b, String(n));
        el("span", null, b, va !== vb ? "flip" : "stable");
      });
    });
    host.addEventListener("click", onMatrixClick);
  }
  function onMatrixClick(ev) {
    var b = ev.target.closest("button[data-cell]");
    if (!b) { return; }
    var cell = b.getAttribute("data-cell");
    posState.cell = posState.cell === cell ? null : cell;
    $("edb-matrix").querySelectorAll("button[data-cell]").forEach(function (x) {
      x.setAttribute("aria-pressed", String(x.getAttribute("data-cell") === posState.cell));
    });
    renderPairTable();
  }

  function renderSlotBars() {
    var host = $("edb-slot-bars");
    clear(host);
    var p = D.position_bias;
    function bar(label, num, den, color, caption) {
      var row = el("div", "edb-barrow", host);
      el("span", null, row, label);
      var track = el("span", "edb-track", row);
      var fill = el("span", "edb-fill", track);
      fill.style.width = (den ? 100 * num / den : 0) + "%";
      fill.style.background = color;
      el("span", "edb-num", row, num + "/" + den);
      if (caption) { el("span", "edb-s", row, caption); }
    }
    var cap = el("div", "edb-cap", host);
    bar("first slot wins", p.first_wins, p.decisive_votes, POS_COLOR,
      "share " + pct(p.first_share) + " (exact " + p.first_share_exact + ")");
    bar("second slot wins", p.second_wins, p.decisive_votes, WARN_COLOR,
      "share " + pct(1 - p.first_share));
    bar("tie votes", Math.round(p.tie_rate * 2 * p.n_pairs), 2 * p.n_pairs,
      MUTED_COLOR, "tie rate " + pct(p.tie_rate) + " (exact " + p.tie_rate_exact + ")");
    cap.textContent = "flip rate " + pct(p.flip_rate) + " (exact " +
      p.flip_rate_exact + ") \u2014 " + p.flipped_pairs.length + " of " +
      p.n_pairs + " pairs flipped when the order swapped: " +
      p.flipped_pairs.join(", ") + ". A pair flips when verdict_ab \u2260 verdict_ba.";
  }

  function renderPairTable() {
    var host = $("edb-pair-table");
    clear(host);
    var wrap = el("div", "edb-scroll", host);
    var table = el("table", "edb-table", wrap);
    var cap = el("caption", null, table, "A/B swap pairs (flipped first, pair_id ascending)");
    cap.style.cssText = "caption-side:top;text-align:left;font-size:12px;color:var(--muted);padding:4px 0";
    var thead = el("thead", null, table);
    var hr = el("tr", null, thead);
    ["pair_id", "verdict_ab", "verdict_ba", "state"].forEach(function (h) {
      el("th", null, hr, h);
    });
    var tbody = el("tbody", null, table);
    D.position_bias.table.forEach(function (r) {
      var flipped = r.verdict_ab !== r.verdict_ba;
      var tr = el("tr", null, tbody);
      tr.setAttribute("data-pair", r.pair_id);
      if (posState.cell) {
        var parts = posState.cell.split("|");
        if (r.verdict_ab === parts[0] && r.verdict_ba === parts[1]) {
          tr.className = "edb-hl";
        }
      }
      el("td", null, tr, r.pair_id);
      el("td", null, tr, r.verdict_ab);
      el("td", null, tr, r.verdict_ba);
      var td = el("td", null, tr);
      el("span", "edb-badge " + (flipped ? "edb-bad" : "edb-ok"), td,
        flipped ? "flipped" : "stable");
    });
    var cap2 = $("edb-matrix-cap");
    cap2.textContent = posState.cell
      ? "Matrix cell AB=" + posState.cell.split("|")[0] + " / BA=" + posState.cell.split("|")[1] +
        " highlighted in the table below (" +
        $("edb-pair-table").querySelectorAll("tr.edb-hl").length + " rows)."
      : "Click a matrix cell to highlight the pairs that produced it. Off-diagonal cells are order-sensitive (flips).";
  }

  /* ---------------- Panel C — rubric sensitivity ---------------- */

  var rubState = { weights: null, sel: null };

  function resetWeightsToBaseline() {
    rubState.weights = {};
    D.rubric.criteria.forEach(function (c) {
      rubState.weights[c] = D.rubric.weights.baseline[c];
    });
  }

  function composites(w) {
    var tot = 0;
    D.rubric.criteria.forEach(function (c) { tot += w[c]; });
    if (tot <= 0) { return null; }
    var out = {};
    D.rubric.models.forEach(function (m) {
      var v = 0;
      D.rubric.criteria.forEach(function (c) { v += w[c] * D.rubric.scores[m][c]; });
      out[m] = v / tot;
    });
    return out;
  }
  function ranksOf(comp) {
    var arr = D.rubric.models.map(function (m) { return [m, comp[m]]; });
    arr.sort(function (x, y) { return y[1] - x[1] || (x[0] < y[0] ? -1 : 1); });
    var out = {};
    arr.forEach(function (p, i) { out[p[0]] = i + 1; });
    return out;
  }

  function renderWeightCtl() {
    var host = $("edb-weight-ctl");
    clear(host);
    D.rubric.criteria.forEach(function (c) {
      var d = el("div", null, host);
      var lab = el("label", null, d, c);
      lab.setAttribute("for", "edb-w-" + c);
      var row = el("div", null, d);
      var inp = el("input", null, row);
      inp.type = "range"; inp.min = "0"; inp.max = "3"; inp.step = "0.25";
      inp.id = "edb-w-" + c;
      inp.value = String(rubState.weights[c]);
      inp.setAttribute("aria-label", "Weight for criterion " + c);
      var out = el("span", "edb-out", row, fmt(rubState.weights[c], 2));
      inp.addEventListener("input", function () {
        rubState.weights[c] = parseFloat(inp.value);
        out.textContent = fmt(rubState.weights[c], 2);
        renderRubric();
      });
    });
  }

  function syncWeightCtl() {
    D.rubric.criteria.forEach(function (c) {
      var inp = $("edb-w-" + c);
      if (inp) {
        inp.value = String(rubState.weights[c]);
        var out = inp.parentNode.querySelector(".edb-out");
        if (out) { out.textContent = fmt(rubState.weights[c], 2); }
      }
    });
  }

  function renderRubric() {
    var comp = composites(rubState.weights);
    var barsHost = $("edb-comp-bars");
    clear(barsHost);
    var cap = $("edb-rubric-cap");
    if (!comp) {
      el("p", "edb-note", barsHost, "All weights are zero \u2014 composite undefined. Raise at least one criterion weight.");
      cap.textContent = "sum(w) = 0";
      renderBump(null, null);
      return;
    }
    var ranks = ranksOf(comp);
    D.rubric.models.forEach(function (m, i) {
      var row = el("div", "edb-barrow", barsHost);
      var lab = el("span", null, row, m);
      lab.style.fontWeight = rubState.sel === m ? "700" : "400";
      var track = el("span", "edb-track", row);
      var fill = el("span", "edb-fill", track);
      fill.style.width = (100 * comp[m]).toFixed(1) + "%";
      fill.style.background = MODEL_COLORS[i % MODEL_COLORS.length];
      var shift = D.rubric.ranks_baseline[m] - ranks[m];
      var num = el("span", "edb-num", row);
      num.appendChild(document.createTextNode(fmt(comp[m]) + " "));
      var rk = el("span", "edb-rank " + (shift > 0 ? "edb-up" : shift < 0 ? "edb-dn" : "edb-eq"), num);
      rk.textContent = "#" + ranks[m] + (shift > 0 ? " \u25b2" + shift : shift < 0 ? " \u25bc" + (-shift) : " =");
      row.style.cursor = "pointer";
      row.addEventListener("click", function () {
        rubState.sel = rubState.sel === m ? null : m;
        renderRubric();
      });
    });
    cap.textContent = "composite = \u03a3(w\u00b7s)/\u03a3w over the 4 raw criterion scores in tools/rubric_weight_sensitivity_example.csv. Rank #1 = highest composite; \u25b2/\u25bc = movement vs the baseline-rubric rank. Click a model bar to trace it in the bump chart.";
    renderBump(comp, ranks);
  }

  function renderBump(comp, ranks) {
    var host = $("edb-bump-chart");
    clear(host);
    var W = 640, H = 300, L = 120, R = 540, T = 26, B = 264;
    var s = svg("svg", { viewBox: "0 0 " + W + " " + H, role: "img",
      "aria-label": "Bump chart of model ranks under the baseline rubric versus the live slider weights" }, host);
    var yBase = {}, yLive = {};
    for (var r = 1; r <= D.rubric.models.length; r++) {
      yBase[r] = T + (r - 0.5) * ((B - T) / D.rubric.models.length);
      yLive[r] = yBase[r];
    }
    function col(x, label) {
      svg("text", { x: x, y: T - 10, "text-anchor": "middle", "font-size": 12,
        fill: MUTED_COLOR }, s).textContent = label;
      for (var rr = 1; rr <= D.rubric.models.length; rr++) {
        svg("text", { x: x - 14, y: yBase[rr] + 4, "text-anchor": "end",
          "font-size": 10, fill: GRID_COLOR }, s).textContent = "#" + rr;
      }
    }
    col(L, "baseline ranks");
    col(R, "live weights");
    D.rubric.models.forEach(function (m, i) {
      var rb = D.rubric.ranks_baseline[m];
      var rl = ranks ? ranks[m] : rb;
      var color = MODEL_COLORS[i % MODEL_COLORS.length];
      var dim = rubState.sel && rubState.sel !== m;
      var y1 = yBase[rb], y2 = yLive[rl];
      svg("line", { x1: L + 16, y1: y1, x2: R - 16, y2: y2, stroke: color,
        "stroke-width": rubState.sel === m ? 3.4 : 2,
        "stroke-opacity": dim ? 0.25 : 0.9 }, s);
      [[L + 16, y1], [R - 16, y2]].forEach(function (p) {
        svg("circle", { cx: p[0], cy: p[1], r: rubState.sel === m ? 6 : 4.5,
          fill: color, "fill-opacity": dim ? 0.3 : 1 }, s);
      });
      svg("text", { x: L + 22, y: y1 - 8, "font-size": 11, fill: color,
        "fill-opacity": dim ? 0.35 : 1 }, s).textContent = m;
      svg("text", { x: R - 22, y: y2 - 8, "text-anchor": "end", "font-size": 11,
        fill: color, "fill-opacity": dim ? 0.35 : 1 }, s)
        .textContent = comp ? fmt(comp[m]) : "";
    });
  }

  function renderDisagreement() {
    var host = $("edb-dis-strip");
    clear(host);
    var items = D.rubric.disagreement.items;
    var maxSpread = 0;
    items.forEach(function (it) { maxSpread = Math.max(maxSpread, it.spread); });
    var sevColor = { severe: BAD_COLOR, moderate: WARN_COLOR, minor: MUTED_COLOR };
    items.forEach(function (it) {
      var row = el("div", "edb-barrow", host);
      el("span", null, row, it.item);
      var track = el("span", "edb-track", row);
      var fill = el("span", "edb-fill", track);
      fill.style.width = (100 * it.spread / maxSpread).toFixed(1) + "%";
      fill.style.background = sevColor[it.severity] || MUTED_COLOR;
      var num = el("span", "edb-num", row);
      num.appendChild(document.createTextNode(fmt(it.spread, 1) + " "));
      el("span", "edb-badge " + (it.flagged ? "edb-bad" : ""), num,
        it.severity + (it.flagged ? " \u00b7 flagged" : ""));
    });
    var sum = D.rubric.disagreement.summary;
    var cap = el("div", "edb-cap", host);
    cap.textContent = sum.n_items + " rubric items scored by up to 3 annotators: " +
      sum.n_flagged + " flagged (spread \u2265 " + sum.threshold + "), " +
      sum.n_severe + " severe, " + sum.n_moderate + " moderate. Bar length = annotator score spread (max-" +
      fmt(maxSpread, 1) + " scaled). Source: runs/rubric-score-disagreement/results.json.";
  }

  function wireRubric() {
    var seg = $("edb-preset-seg");
    seg.addEventListener("click", function (ev) {
      var btn = ev.target.closest("button[data-preset]");
      if (!btn) { return; }
      var name = btn.getAttribute("data-preset");
      resetWeightsToBaseline();
      if (name === "alternative") {
        /* normalized weights x 4 = raw weights (both scenarios sum to 4 raw) */
        D.rubric.criteria.forEach(function (c) {
          rubState.weights[c] = D.rubric.weights.alternative[c] * 4;
        });
      }
      seg.querySelectorAll("button").forEach(function (b) {
        b.setAttribute("aria-pressed", String(b === btn));
      });
      syncWeightCtl();
      renderRubric();
    });
  }

  /* ---------------- boot ---------------- */

  function boot() {
    renderCalStats();
    renderReliability();
    renderDrift();
    wireCal();
    renderMatrix();
    renderSlotBars();
    renderPairTable();
    resetWeightsToBaseline();
    renderWeightCtl();
    renderRubric();
    renderDisagreement();
    wireRubric();
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else { boot(); }
})();