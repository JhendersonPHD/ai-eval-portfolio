/* benchmark-card-lab.js — zero-CDN Wilson CI / pass@k lab.
   Parity with tools/benchmark_card_lab.py and site/oss-tools gates. */
(function () {
  "use strict";

  function wilsonCi(correct, total, z) {
    z = z || 1.96;
    if (!Number.isInteger(correct) || !Number.isInteger(total) || total < 1 ||
        correct < 0 || correct > total || !(z > 0) || !isFinite(z)) {
      throw new RangeError("need integers 0 <= correct <= total, total >= 1, z > 0");
    }
    var p = correct / total;
    var denom = 1 + z * z / total;
    var centre = (p + z * z / (2 * total)) / denom;
    var half = z * Math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denom;
    return { correct: correct, total: total, proportion: p, z: z,
             lower: Math.max(0, centre - half), upper: Math.min(1, centre + half) };
  }

  function comb(n, k) {
    if (k < 0 || k > n) return 0;
    k = Math.min(k, n - k);
    var r = 1;
    for (var i = 0; i < k; i++) r = r * (n - i) / (i + 1);
    return r;
  }

  function passAtK(numSuccesses, n, k) {
    if (![numSuccesses, n, k].every(Number.isInteger) || n < 1 || k < 1 || k > n ||
        numSuccesses < 0 || numSuccesses > n) {
      throw new RangeError("need integers 0 <= successes <= n, 1 <= k <= n");
    }
    if (k > n - numSuccesses) return 1.0;
    return 1 - comb(n - numSuccesses, k) / comb(n, k);
  }

  function deltaCi(correct1, total1, correct2, total2, z) {
    z = z || 1.96;
    var a1 = wilsonCi(correct1, total1, z);
    var a2 = wilsonCi(correct2, total2, z);
    var diff = a1.proportion - a2.proportion;
    var lower = diff - Math.sqrt(Math.pow(a1.proportion - a1.lower, 2) +
                                 Math.pow(a2.upper - a2.proportion, 2));
    var upper = diff + Math.sqrt(Math.pow(a1.upper - a1.proportion, 2) +
                                 Math.pow(a2.proportion - a2.lower, 2));
    return { correct1: correct1, total1: total1, correct2: correct2,
             total2: total2, difference: diff, z: z,
             lower: Math.max(-1, lower), upper: Math.min(1, upper),
             significant: lower > 0 };
  }

  function commandSnippet(kind, v) {
    if (kind === "wilson") {
      return "printf '{\"correct\": " + v.correct + ", \"total\": " + v.total + "}\\n' > /tmp/wilson-input.json\n" +
             "python3 site/oss-tools/wilson_ci_gate.py --input /tmp/wilson-input.json";
    }
    return "printf '{\"problems\": [{\"n\": " + v.n + ", \"c\": " + v.successes + "}]}' > /tmp/pass-at-k-input.json\n" +
           "python3 site/oss-tools/pass_at_k_gate.py --input /tmp/pass-at-k-input.json --k " + v.k;
    if (kind === "delta") {
      return "printf '{\"correct1\": " + v.correct1 + ", \"total1\": " + v.total1 +
             ", \"correct2\": " + v.correct2 + ", \"total2\": " + v.total2 +
             "}\\n' > /tmp/delta-input.json\n" +
             "python3 tools/benchmark_card_lab.py --delta /tmp/delta-input.json";
    }
  }

  function fmt(x) { return (x * 100).toFixed(2) + "%"; }

  function appendCell(row, tag, text) {
    var cell = document.createElement(tag);
    cell.textContent = text;
    row.appendChild(cell);
  }

  function renderSummaryTable(container, headers, values) {
    var table = document.createElement("table");
    table.className = "bcl-a11y-table";
    var thead = document.createElement("thead");
    var hr = document.createElement("tr");
    headers.forEach(function (h) { appendCell(hr, "th", h); });
    thead.appendChild(hr);
    var tbody = document.createElement("tbody");
    var br = document.createElement("tr");
    values.forEach(function (v) { appendCell(br, "td", v); });
    tbody.appendChild(br);
    table.appendChild(thead);
    table.appendChild(tbody);
    container.appendChild(table);
  }

  function renderChart(container, result) {
    var NS = "http://www.w3.org/2000/svg";
    var svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 560 170");
    svg.setAttribute("role", "img");
    var gate = 0.70;
    var verdict = result.lower >= gate ? "PASS" : "FAIL";
    svg.setAttribute("aria-label", "Wilson bullet chart: point estimate " + fmt(result.proportion) +
      ", 95% interval " + fmt(result.lower) + " to " + fmt(result.upper) +
      ", lower-bound gate 70.00% (" + verdict + ")");
    var x = function (v) { return 40 + v * 480; };

    // Qualitative bullet bands (low / mid / pass)
    [[0, 0.5, "#232a3a"], [0.5, 0.7, "#2e3649"], [0.7, 1.0, "#1d3b37"]].forEach(function (b) {
      var band = document.createElementNS(NS, "rect");
      band.setAttribute("x", x(b[0])); band.setAttribute("width", x(b[1]) - x(b[0]));
      band.setAttribute("y", 56); band.setAttribute("height", 44);
      band.setAttribute("fill", b[2]);
      svg.appendChild(band);
    });
    // Axis baseline
    var axis = document.createElementNS(NS, "line");
    axis.setAttribute("x1", 40); axis.setAttribute("x2", 520);
    axis.setAttribute("y1", 78); axis.setAttribute("y2", 78);
    axis.setAttribute("stroke", "#8a93a6"); svg.appendChild(axis);
    // Gate target marker (3px vertical rule + visible text)
    var target = document.createElementNS(NS, "line");
    target.setAttribute("x1", x(gate)); target.setAttribute("x2", x(gate));
    target.setAttribute("y1", 48); target.setAttribute("y2", 108);
    target.setAttribute("stroke", "#e8edf5"); target.setAttribute("stroke-width", "3");
    svg.appendChild(target);
    var tLabel = document.createElementNS(NS, "text");
    tLabel.setAttribute("x", x(gate)); tLabel.setAttribute("y", 40);
    tLabel.setAttribute("text-anchor", "middle"); tLabel.setAttribute("fill", "#e8edf5");
    tLabel.setAttribute("font-size", "12");
    tLabel.textContent = "Gate 70%"; svg.appendChild(tLabel);

    // Focusable data group (keyboard access mirrors hover detail)
    var grp = document.createElementNS(NS, "g");
    grp.setAttribute("tabindex", "0");
    grp.setAttribute("role", "group");
    grp.setAttribute("aria-label", "Point " + fmt(result.proportion) + ", CI " + fmt(result.lower) + " to " + fmt(result.upper) + ", " + verdict);
    var titleEl = document.createElementNS(NS, "title");
    titleEl.textContent = "Point: " + fmt(result.proportion) + " | 95% CI: [" + fmt(result.lower) + ", " + fmt(result.upper) + "] | Gate 70%: " + verdict;
    grp.appendChild(titleEl);
    var bar = document.createElementNS(NS, "rect");
    bar.setAttribute("x", x(result.lower)); bar.setAttribute("width", Math.max(2, x(result.upper) - x(result.lower)));
    bar.setAttribute("y", 68); bar.setAttribute("height", 20); bar.setAttribute("fill", "#3ad6f2");
    grp.appendChild(bar);
    var dot = document.createElementNS(NS, "circle");
    dot.setAttribute("cx", x(result.proportion)); dot.setAttribute("cy", 78);
    dot.setAttribute("r", 7); dot.setAttribute("fill", "#f7b955");
    grp.appendChild(dot);
    svg.appendChild(grp);

    // Scale labels
    [["0%", 40], ["50%", 280], ["70%", x(gate)], ["100%", 520]].forEach(function (t) {
      var el = document.createElementNS(NS, "text");
      el.setAttribute("x", t[1]); el.setAttribute("y", 128);
      el.setAttribute("text-anchor", "middle"); el.setAttribute("fill", "#c7cede");
      el.setAttribute("font-size", "12");
      el.textContent = t[0]; svg.appendChild(el);
    });
    container.textContent = "";
    container.appendChild(svg);
    renderSummaryTable(
      container,
      ["Point Estimate", "95% CI Lower", "95% CI Upper", "Gate Target", "Verdict"],
      [fmt(result.proportion), fmt(result.lower), fmt(result.upper), "70.00%", verdict]
    );
  }

  function renderPassAtKChart(container, val, n, successes, k) {
    var NS = "http://www.w3.org/2000/svg";
    var svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 560 96");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "pass@" + k + " bullet bar: " + fmt(val) + " (n=" + n + ", successes=" + successes + ")");
    var x = function (v) { return 40 + v * 480; };
    var bg = document.createElementNS(NS, "rect");
    bg.setAttribute("x", 40); bg.setAttribute("width", 480); bg.setAttribute("y", 28); bg.setAttribute("height", 22); bg.setAttribute("fill", "#232a3a");
    svg.appendChild(bg);
    var fill = document.createElementNS(NS, "rect");
    fill.setAttribute("x", 40); fill.setAttribute("width", Math.max(2, val * 480)); fill.setAttribute("y", 28); fill.setAttribute("height", 22); fill.setAttribute("fill", "#3ad6f2");
    svg.appendChild(fill);
    [["0%", 40], ["50%", 280], ["100%", 520]].forEach(function (t) {
      var el = document.createElementNS(NS, "text");
      el.setAttribute("x", t[1]); el.setAttribute("y", 72);
      el.setAttribute("text-anchor", "middle"); el.setAttribute("fill", "#c7cede");
      el.setAttribute("font-size", "12");
      el.textContent = t[0]; svg.appendChild(el);
    });
    container.textContent = "";
    container.appendChild(svg);
    renderSummaryTable(
      container,
      ["Metric", "Value", "Trials (n)", "Successes (c)", "k"],
      ["pass@" + k, val.toFixed(4), String(n), String(successes), String(k)]
    );
  }

  function renderDeltaChart(container, result) {
    var NS = "http://www.w3.org/2000/svg";
    var svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 560 96");
    svg.setAttribute("role", "img");
    var x = function (v) { return 40 + (v + 1) * 240; }; // [-1, 1] -> [40, 520]
    svg.setAttribute("aria-label", "Difference bullet chart: " +
      (result.difference * 100).toFixed(2) + "%, 95% CI " +
      (result.lower * 100).toFixed(2) + "% to " + (result.upper * 100).toFixed(2) + "%");
    var bg = document.createElementNS(NS, "rect");
    bg.setAttribute("x", 40); bg.setAttribute("width", 480);
    bg.setAttribute("y", 28); bg.setAttribute("height", 22); bg.setAttribute("fill", "#232a3a");
    svg.appendChild(bg);
    var bar = document.createElementNS(NS, "rect");
    bar.setAttribute("x", x(result.lower));
    bar.setAttribute("width", Math.max(2, x(result.upper) - x(result.lower)));
    bar.setAttribute("y", 28); bar.setAttribute("height", 22); bar.setAttribute("fill", "#3ad6f2");
    svg.appendChild(bar);
    var zero = document.createElementNS(NS, "line");
    zero.setAttribute("x1", x(0)); zero.setAttribute("x2", x(0));
    zero.setAttribute("y1", 20); zero.setAttribute("y2", 58);
    zero.setAttribute("stroke", "#e8edf5"); zero.setAttribute("stroke-width", "3");
    svg.appendChild(zero);
    var dot = document.createElementNS(NS, "circle");
    dot.setAttribute("cx", x(result.difference)); dot.setAttribute("cy", 39);
    dot.setAttribute("r", 7); dot.setAttribute("fill", "#f7b955");
    svg.appendChild(dot);
    [["-100%", 40], ["0%", 280], ["100%", 520]].forEach(function (t) {
      var el = document.createElementNS(NS, "text");
      el.setAttribute("x", t[1]); el.setAttribute("y", 72);
      el.setAttribute("text-anchor", "middle"); el.setAttribute("fill", "#c7cede");
      el.setAttribute("font-size", "12"); el.textContent = t[0]; svg.appendChild(el);
    });
    container.textContent = "";
    container.appendChild(svg);
    renderSummaryTable(container,
      ["Metric", "Difference", "95% CI Lower", "95% CI Upper", "Significant"],
      ["p1 - p2", (result.difference * 100).toFixed(2) + "%",
       (result.lower * 100).toFixed(2) + "%", (result.upper * 100).toFixed(2) + "%",
       result.significant ? "YES" : "NO"]);
  }

  function update() {
    var mode = document.getElementById("bcl-mode").value;
    var out = document.getElementById("bcl-result");
    var chart = document.getElementById("bcl-chart");
    var snippetEl = document.getElementById("bcl-snippet");
    try {
      if (mode === "wilson") {
        var correct = parseInt(document.getElementById("bcl-correct").value, 10);
        var total = parseInt(document.getElementById("bcl-total").value, 10);
        var r = wilsonCi(correct, total);
        out.textContent = "Proportion " + fmt(r.proportion) + "  |  95% Wilson CI [" +
          fmt(r.lower) + ", " + fmt(r.upper) + "]  |  lower-bound gate 0.70: " +
          (r.lower >= 0.7 ? "PASS" : "FAIL");
        renderChart(chart, r);
        snippetEl.textContent = commandSnippet("wilson", { correct: correct, total: total });
      } else if (mode === "delta") {
        var c1 = parseInt(document.getElementById("bcl-correct1").value, 10);
        var t1 = parseInt(document.getElementById("bcl-total1").value, 10);
        var c2 = parseInt(document.getElementById("bcl-correct2").value, 10);
        var t2 = parseInt(document.getElementById("bcl-total2").value, 10);
        var d = deltaCi(c1, t1, c2, t2);
        out.textContent = "Difference " + (d.difference * 100).toFixed(2) + "%  |  95% Newcombe CI [" +
          (d.lower * 100).toFixed(2) + "%, " + (d.upper * 100).toFixed(2) +
          "%]  |  significant (lower > 0): " + (d.significant ? "YES" : "NO");
        renderDeltaChart(chart, d);
        snippetEl.textContent = commandSnippet("delta",
          { correct1: c1, total1: t1, correct2: c2, total2: t2 });
      } else {
        var successes = parseInt(document.getElementById("bcl-successes").value, 10);
        var n = parseInt(document.getElementById("bcl-n").value, 10);
        var k = parseInt(document.getElementById("bcl-k").value, 10);
        var v = passAtK(successes, n, k);
        out.textContent = "pass@" + k + " = " + v.toFixed(4) + "  (n=" + n +
          ", successes=" + successes + ")";
        renderPassAtKChart(chart, v, n, successes, k);
        snippetEl.textContent = commandSnippet("pass_at_k", { n: n, k: k, successes: successes });
      }
    } catch (e) {
      out.textContent = "Invalid input: " + e.message;
      chart.textContent = "";
      snippetEl.textContent = "";
    }
  }

  if (typeof document !== "undefined") document.addEventListener("DOMContentLoaded", function () {
    ["bcl-mode", "bcl-correct", "bcl-total", "bcl-successes", "bcl-n", "bcl-k",
     "bcl-correct1", "bcl-total1", "bcl-correct2", "bcl-total2"]
      .forEach(function (id) {
        var el = document.getElementById(id);
        if (el) el.addEventListener("input", update);
        if (el) el.addEventListener("change", update);
      });
    var copyBtn = document.getElementById("bcl-copy");
    if (copyBtn) copyBtn.addEventListener("click", function () {
      var text = document.getElementById("bcl-snippet").textContent;
      if (navigator.clipboard) navigator.clipboard.writeText(text);
    });
    update();
  });

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { wilsonCi: wilsonCi, passAtK: passAtK, deltaCi: deltaCi, commandSnippet: commandSnippet };
  }
})();
