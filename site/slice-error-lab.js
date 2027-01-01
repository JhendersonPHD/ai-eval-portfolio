/* slice-error-lab.js — zero-CDN slice error analysis lab.
   Parity with tools/slice_error_metrics.py and site/oss-tools/confusion_matrix_gate.py. */
(function () {
  "use strict";

  function ratio(num, den) { return den ? Math.round(num / den * 10000) / 10000 : 0; }

  function metricsFromCounts(tp, fp, tn, fn) {
    var counts = { tp: tp, fp: fp, tn: tn, fn: fn };
    Object.keys(counts).forEach(function (k) {
      if (!Number.isInteger(counts[k]) || counts[k] < 0) {
        throw new RangeError(k + " must be a non-negative integer");
      }
    });
    if (tp + fp + tn + fn === 0) throw new RangeError("total must be at least 1");
    var precision = ratio(tp, tp + fp);
    var recall = ratio(tp, tp + fn);
    var specificity = ratio(tn, tn + fp);
    var f1 = precision + recall ? Math.round(2 * precision * recall / (precision + recall) * 10000) / 10000 : 0;
    return { tp: tp, fp: fp, tn: tn, fn: fn, total: tp + fp + tn + fn,
             accuracy: ratio(tp + tn, tp + fp + tn + fn),
             precision: precision, recall: recall, specificity: specificity,
             f1: f1, balanced_accuracy: Math.round((recall + specificity) / 2 * 10000) / 10000 };
  }

  function commandSnippet(m) {
    return "printf '%s\\n' '{\"tp\": " + m.tp + ", \"fp\": " + m.fp +
           ", \"tn\": " + m.tn + ", \"fn\": " + m.fn + "}' > /tmp/slice-error-input.json\n" +
           "python3 site/oss-tools/confusion_matrix_gate.py --input /tmp/slice-error-input.json --json";
  }

  var EXAMPLES = [
    { slice: "worked-example: clean slice", tp: 90, fp: 5, tn: 90, fn: 5 },
    { slice: "worked-example: recall-starved slice", tp: 40, fp: 5, tn: 90, fn: 35 },
    { slice: "worked-example: precision-starved slice", tp: 40, fp: 35, tn: 90, fn: 5 }
  ];

  function fmt(x) { return (x * 100).toFixed(2) + "%"; }

  function renderChart(svg, m) {
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    var bars = [["accuracy", m.accuracy], ["precision", m.precision],
                ["recall", m.recall], ["specificity", m.specificity],
                ["f1", m.f1], ["balanced_accuracy", m.balanced_accuracy]];
    var W = 560, H = 260, top = 16, bottom = 36, left = 8, right = 8;
    var plotW = W - left - right, plotH = H - top - bottom;
    var slot = plotW / bars.length;
    bars.forEach(function (b, i) {
      var h = b[1] * plotH;
      var rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
      rect.setAttribute("x", left + i * slot + slot * 0.2);
      rect.setAttribute("y", top + plotH - h);
      rect.setAttribute("width", slot * 0.6);
      rect.setAttribute("height", h);
      rect.setAttribute("class", "sel-bar");
      svg.appendChild(rect);
      var label = document.createElementNS("http://www.w3.org/2000/svg", "text");
      label.setAttribute("x", left + i * slot + slot / 2);
      label.setAttribute("y", H - 18);
      label.setAttribute("text-anchor", "middle");
      label.setAttribute("class", "sel-axis");
      label.textContent = b[0].replace("_", " ");
      svg.appendChild(label);
      var val = document.createElementNS("http://www.w3.org/2000/svg", "text");
      val.setAttribute("x", left + i * slot + slot / 2);
      val.setAttribute("y", top + plotH - h - 6);
      val.setAttribute("text-anchor", "middle");
      val.setAttribute("class", "sel-val");
      val.textContent = fmt(b[1]);
      svg.appendChild(val);
    });
  }

  function renderResults(m) {
    var tbody = document.getElementById("sel-results-body");
    tbody.textContent = "";
    [["accuracy", m.accuracy], ["precision", m.precision], ["recall", m.recall],
     ["specificity", m.specificity], ["f1", m.f1],
     ["balanced_accuracy", m.balanced_accuracy]].forEach(function (row) {
      var tr = document.createElement("tr");
      var th = document.createElement("th"); th.scope = "row"; th.textContent = row[0];
      var td = document.createElement("td"); td.textContent = fmt(row[1]);
      tr.appendChild(th); tr.appendChild(td); tbody.appendChild(tr);
    });
    document.getElementById("sel-total").textContent = String(m.total);
    document.getElementById("sel-snippet").textContent = commandSnippet(m);
    renderChart(document.getElementById("sel-chart"), m);
  }

  function readForm() {
    return {
      tp: Number(document.getElementById("sel-tp").value),
      fp: Number(document.getElementById("sel-fp").value),
      tn: Number(document.getElementById("sel-tn").value),
      fn: Number(document.getElementById("sel-fn").value)
    };
  }

  function init() {
    var form = document.getElementById("sel-form");
    var error = document.getElementById("sel-error");
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      try {
        renderResults(metricsFromCounts(readForm().tp, readForm().fp,
                                        readForm().tn, readForm().fn));
        error.textContent = "";
      } catch (e) { error.textContent = e.message; }
    });
    document.querySelectorAll("[data-example]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var ex = EXAMPLES[Number(btn.getAttribute("data-example"))];
        ["tp", "fp", "tn", "fn"].forEach(function (k) {
          document.getElementById("sel-" + k).value = String(ex[k]);
        });
        renderResults(metricsFromCounts(ex.tp, ex.fp, ex.tn, ex.fn));
      });
    });
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { metricsFromCounts: metricsFromCounts, commandSnippet: commandSnippet, EXAMPLES: EXAMPLES };
  }
  if (typeof document !== "undefined") document.addEventListener("DOMContentLoaded", init);
})();
