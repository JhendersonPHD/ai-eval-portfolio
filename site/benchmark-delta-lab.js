/* benchmark-delta-lab.js — zero-CDN benchmark delta lab.
   Parity with benchmark_delta_lab.py (stdlib) and benchmark_table_sort.py. */
(function () {
  "use strict";

  function isFiniteNumber(v) { return typeof v === "number" && isFinite(v); }

  function relativeImprovement(baseline, current, higherIsBetter) {
    if (!isFiniteNumber(baseline) || !isFiniteNumber(current)) {
      throw new RangeError("scores must be finite numbers");
    }
    if (baseline === 0) return null;
    var raw = (current - baseline) / Math.abs(baseline);
    return higherIsBetter === false ? -raw : raw;
  }

  function rankOf(scores, target, higherIsBetter) {
    var targetScore = scores[target];
    var better = 0;
    Object.keys(scores).forEach(function (name) {
      if (name !== target && (higherIsBetter === false
          ? scores[name] < targetScore : scores[name] > targetScore)) better++;
    });
    return better + 1;
  }

  function parseRun(run, label) {
    if (!run || typeof run !== "object" || !run.scores ||
        typeof run.scores !== "object" || !Object.keys(run.scores).length) {
      throw new Error(label + " run needs a non-empty 'scores' object");
    }
    if (typeof run.run_id !== "string" || !run.run_id.trim()) {
      throw new Error(label + " run needs a non-empty 'run_id'");
    }
    var scores = {};
    Object.keys(run.scores).forEach(function (k) {
      if (!isFiniteNumber(run.scores[k])) throw new Error(label + " score for " + k + " must be a number");
      scores[k] = run.scores[k];
    });
    return { run_id: run.run_id.trim(), scores: scores };
  }

  function buildDeltaTable(baseline, current, lowerIsBetter) {
    var base = parseRun(baseline, "baseline");
    var curr = parseRun(current, "current");
    if (base.run_id === curr.run_id) throw new Error("baseline and current run_id must differ");
    var lower = {};
    (lowerIsBetter || []).forEach(function (n) { lower[n] = true; });
    var names = Object.keys(base.scores).concat(
      Object.keys(curr.scores).filter(function (n) { return !(n in base.scores); }));
    var rows = names.map(function (name) {
      var higher = !lower[name];
      var inBase = name in base.scores, inCurr = name in curr.scores;
      var row = { benchmark: name, baseline_score: inBase ? base.scores[name] : null,
                  current_score: inCurr ? curr.scores[name] : null,
                  absolute_delta: null, relative_pct: null,
                  baseline_rank: inBase ? rankOf(base.scores, name, higher) : null,
                  current_rank: inCurr ? rankOf(curr.scores, name, higher) : null,
                  rank_delta: null };
      if (inBase && inCurr) {
        var rel = relativeImprovement(base.scores[name], curr.scores[name], higher);
        row.absolute_delta = curr.scores[name] - base.scores[name];
        row.relative_pct = rel === null ? null : rel * 100;
        row.status = curr.scores[name] === base.scores[name] ? "unchanged"
          : ((curr.scores[name] > base.scores[name]) === higher ? "improved" : "regressed");
        row.rank_delta = row.baseline_rank - row.current_rank;
      } else {
        row.status = inCurr ? "new" : "dropped";
      }
      return row;
    });
    rows.sort(function (a, b) {
      return ((b.rank_delta || 0) - (a.rank_delta || 0)) ||
             ((b.relative_pct || 0) - (a.relative_pct || 0)) ||
             (a.benchmark < b.benchmark ? -1 : 1);
    });
    return { baseline_run_id: base.run_id, current_run_id: curr.run_id, rows: rows };
  }

  function commandSnippet(lowerIsBetter) {
    var cmd = "python3 benchmark_delta_lab.py --baseline baseline.json --current current.json";
    if (lowerIsBetter && lowerIsBetter.length) {
      cmd += " --lower-is-better " + lowerIsBetter.join(",");
    }
    return cmd;
  }

  function fmt(v) { return v === null || v === undefined ? "n/a" : String(v); }
  function fmtSigned(v) { return v === null || v === undefined ? "n/a" : (v > 0 ? "+" : "") + v.toFixed(2); }

  function renderTable(container, report) {
    var table = document.createElement("table");
    table.className = "bdl-table";
    var thead = document.createElement("thead");
    var hr = document.createElement("tr");
    ["Benchmark", "Status", "Baseline", "Current", "Delta", "Relative %",
     "Baseline rank", "Current rank", "Rank delta"].forEach(function (h) {
      var th = document.createElement("th"); th.textContent = h; hr.appendChild(th);
    });
    thead.appendChild(hr); table.appendChild(thead);
    var tbody = document.createElement("tbody");
    report.rows.forEach(function (r) {
      var tr = document.createElement("tr");
      [r.benchmark, r.status, fmt(r.baseline_score), fmt(r.current_score),
       r.absolute_delta === null ? "n/a" : r.absolute_delta.toFixed(6),
       fmtSigned(r.relative_pct), fmt(r.baseline_rank), fmt(r.current_rank),
       r.rank_delta === null ? "n/a" : String(r.rank_delta)].forEach(function (v) {
        var td = document.createElement("td"); td.textContent = v; tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    container.textContent = "";
    container.appendChild(table);
  }

  function renderChart(container, report) {
    var rows = report.rows.filter(function (r) { return r.relative_pct !== null; });
    container.textContent = "";
    if (!rows.length) { container.textContent = "No shared benchmarks to chart."; return; }
    var maxAbs = Math.max.apply(null, rows.map(function (r) { return Math.abs(r.relative_pct); })) || 1;
    var width = 640, rowH = 26, top = 24, height = top + rows.length * rowH + 12;
    var svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 " + width + " " + height);
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "Diverging bar chart of relative percent change per benchmark");
    var zeroX = width / 2;
    var title = document.createElementNS("http://www.w3.org/2000/svg", "title");
    title.textContent = "Relative % change by benchmark"; svg.appendChild(title);
    rows.forEach(function (r, i) {
      var y = top + i * rowH;
      var barW = Math.abs(r.relative_pct) / maxAbs * (width / 2 - 90);
      var rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
      rect.setAttribute("x", r.relative_pct < 0 ? zeroX - barW : zeroX);
      rect.setAttribute("y", y + 4); rect.setAttribute("width", Math.max(barW, 1));
      rect.setAttribute("height", 16);
      rect.setAttribute("fill", r.relative_pct < 0 ? "#f7b955" : "#3ad6f2");
      svg.appendChild(rect);
      var label = document.createElementNS("http://www.w3.org/2000/svg", "text");
      label.setAttribute("x", 8); label.setAttribute("y", y + 17);
      label.setAttribute("fill", "#e8edf5"); label.textContent = r.benchmark;
      svg.appendChild(label);
      var value = document.createElementNS("http://www.w3.org/2000/svg", "text");
      value.setAttribute("x", zeroX + (r.relative_pct < 0 ? -barW - 6 : barW + 6));
      value.setAttribute("y", y + 17); value.setAttribute("text-anchor", r.relative_pct < 0 ? "end" : "start");
      value.setAttribute("fill", "#c7cede"); value.textContent = fmtSigned(r.relative_pct) + "%";
      svg.appendChild(value);
    });
    var zeroLine = document.createElementNS("http://www.w3.org/2000/svg", "line");
    zeroLine.setAttribute("x1", zeroX); zeroLine.setAttribute("x2", zeroX);
    zeroLine.setAttribute("y1", top - 6); zeroLine.setAttribute("y2", height - 8);
    zeroLine.setAttribute("stroke", "#26304a"); svg.appendChild(zeroLine);
    container.appendChild(svg);
  }

  function runLab() {
    var result = document.getElementById("bdl-result");
    try {
      var baseline = JSON.parse(document.getElementById("bdl-baseline").value);
      var current = JSON.parse(document.getElementById("bdl-current").value);
      var lower = document.getElementById("bdl-lower").value.split(",")
        .map(function (s) { return s.trim(); }).filter(Boolean);
      var report = buildDeltaTable(baseline, current, lower);
      renderTable(document.getElementById("bdl-table"), report);
      renderChart(document.getElementById("bdl-chart"), report);
      document.getElementById("bdl-snippet").textContent = commandSnippet(lower);
      result.textContent = "Compared " + report.baseline_run_id + " -> " +
        report.current_run_id + ": " + report.rows.length + " benchmarks.";
    } catch (err) {
      result.textContent = "Error: " + err.message;
      document.getElementById("bdl-table").textContent = "";
      document.getElementById("bdl-chart").textContent = "";
    }
  }

  if (typeof document !== "undefined") {
    document.getElementById("bdl-run").addEventListener("click", runLab);
    document.getElementById("bdl-copy").addEventListener("click", function () {
      var snippet = document.getElementById("bdl-snippet").textContent;
      if (navigator.clipboard) navigator.clipboard.writeText(snippet);
    });
    runLab();
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { relativeImprovement: relativeImprovement, rankOf: rankOf,
                       buildDeltaTable: buildDeltaTable, commandSnippet: commandSnippet };
  }
})();
