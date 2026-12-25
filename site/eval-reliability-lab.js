/* ===========================================================================
   eval-reliability-lab.js — Zero-CDN interactive controllers for
   site/eval-reliability-lab.html (PF-17 / W39-2).
   No external requests, no inline DOM handlers, textContent-only safe DOM/SVG.
   =========================================================================== */
(function () {
  "use strict";

  var DATA = window.EVAL_RELIABILITY_LAB_DATA;
  if (!DATA) {
    return;
  }

  var SVG_NS = "http://www.w3.org/2000/svg";

  var COL = {
    bg: "#07090e",
    panel: "#0e131c",
    panel2: "#131a25",
    grid: "#1d283b",
    axis: "#3a4d6b",
    fg: "#eef2f8",
    fg2: "#c2cbda",
    fg3: "#95a5bd",
    em: "#3ee0a8",
    cy: "#3ad6f2",
    am: "#f7b955",
    pu: "#b794ff",
    rd: "#ff7b89",
    muted: "#596880"
  };

  var TAB_IDS = [
    "flakiness-coverage",
    "ablation-difficulty",
    "radar-changelog",
    "budget-pareto"
  ];

  var RUN_COLORS = {
    "baseline-v1": COL.pu,
    "candidate-v2": COL.cy,
    "judge-repaired": COL.am
  };

  var state = {
    tab: "flakiness-coverage",
    kVal: 3,
    flkFilter: "all",
    selectedCase: "flaky-regex",
    selectedCov: { capability: "tool_use", risk: "critical" },
    ablThreshold: 0.50,
    ablVariant: "all",
    selectedAbl: { variant: "v_cot", category: "c_math" },
    diffMode: "count",
    selectedSuite: "safety",
    radarActive: {
      "baseline-v1": true,
      "candidate-v2": true,
      "judge-repaired": true
    },
    regFilter: "all",
    chgFilter: "all",
    budgetCadence: DATA.eval_budget_widget.defaults.cadence,
    budgetSize: DATA.eval_budget_widget.defaults.suite_size,
    budgetCost: DATA.eval_budget_widget.defaults.cost_per_test_run,
    paretoView: "all",
    selectedPrompt: "prompt-d-rag"
  };

  // ---------- Safe DOM & SVG helpers (createElement / textContent only) ----------
  function clear(node) {
    while (node && node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function h(tag, attrs, text) {
    var node = document.createElement(tag);
    if (attrs) {
      for (var k in attrs) {
        if (Object.prototype.hasOwnProperty.call(attrs, k) && attrs[k] !== null && attrs[k] !== undefined) {
          node.setAttribute(k, String(attrs[k]));
        }
      }
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function s(tag, attrs, text) {
    var node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      for (var k in attrs) {
        if (Object.prototype.hasOwnProperty.call(attrs, k) && attrs[k] !== null && attrs[k] !== undefined) {
          node.setAttribute(k, String(attrs[k]));
        }
      }
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function svgOpen(id, width, height, titleText) {
    var titleId = id + "-title";
    var svg = s("svg", {
      id: id,
      viewBox: "0 0 " + width + " " + height,
      role: "img",
      "aria-labelledby": titleId
    });
    svg.appendChild(s("title", { id: titleId }, titleText));
    return svg;
  }

  function makeKpi(label, value, tone) {
    var wrap = h("div", { class: "erl-kpi" });
    wrap.appendChild(h("span", { class: "erl-kpi-label" }, label));
    wrap.appendChild(h("span", { class: "erl-kpi-val" + (tone ? " erl-kpi-val--" + tone : "") }, value));
    return wrap;
  }

  function makeTable(caption, headers, rows) {
    var table = h("table", { class: "erl-table" });
    table.appendChild(h("caption", null, caption));
    var thead = h("thead");
    var hr = h("tr");
    for (var i = 0; i < headers.length; i++) {
      hr.appendChild(h("th", { scope: "col" }, headers[i]));
    }
    thead.appendChild(hr);
    table.appendChild(thead);

    var tbody = h("tbody");
    for (var r = 0; r < rows.length; r++) {
      var tr = h("tr");
      for (var c = 0; c < rows[r].length; c++) {
        var cell = rows[r][c];
        if (cell && typeof cell === "object" && Object.prototype.hasOwnProperty.call(cell, "text")) {
          tr.appendChild(h("td", cell.cls ? { class: cell.cls } : null, cell.text));
        } else {
          tr.appendChild(h("td", null, cell));
        }
      }
      tbody.appendChild(tr);
    }
    table.appendChild(tbody);
    return table;
  }

  function fmtPct(val, digits) {
    return (Number(val) * 100).toFixed(digits === undefined ? 1 : digits) + "%";
  }

  function fmtUsd(val, digits) {
    return "$" + Number(val).toFixed(digits === undefined ? 2 : digits);
  }

  function setStatus(id, msg) {
    var el = document.getElementById(id);
    if (el) {
      el.textContent = msg;
    }
  }

  function setChipGroup(attr, value) {
    var buttons = document.querySelectorAll("[" + attr + "]");
    for (var i = 0; i < buttons.length; i++) {
      buttons[i].setAttribute("aria-pressed", buttons[i].getAttribute(attr) === String(value) ? "true" : "false");
    }
  }

  // Exact unbiased Codex pass@k estimator: 1 - C(n-c, k)/C(n, k)
  function binom(n, k) {
    if (k < 0 || k > n) {
      return 0;
    }
    if (k === 0 || k === n) {
      return 1;
    }
    var r = Math.min(k, n - k);
    var res = 1;
    for (var i = 1; i <= r; i++) {
      res = (res * (n - r + i)) / i;
    }
    return res;
  }

  function passAtK(n, c, k) {
    if (k > n) {
      return c > 0 ? 1 : 0;
    }
    if (n - c < k) {
      return 1;
    }
    return 1 - binom(n - c, k) / binom(n, k);
  }

  function monthlySpend(size, cadence, cost) {
    return size * cadence * cost;
  }

  // ---------- Tabs & keyboard navigation ----------
  function activateTab(tabId, focusTab) {
    if (TAB_IDS.indexOf(tabId) === -1) {
      return;
    }
    state.tab = tabId;
    for (var i = 0; i < TAB_IDS.length; i++) {
      var id = TAB_IDS[i];
      var tab = document.getElementById("tab-" + id);
      var panel = document.getElementById("panel-" + id);
      var active = id === tabId;
      if (tab) {
        tab.setAttribute("aria-selected", active ? "true" : "false");
        tab.setAttribute("tabindex", active ? "0" : "-1");
        if (active && focusTab) {
          tab.focus();
        }
      }
      if (panel) {
        if (active) {
          panel.removeAttribute("hidden");
        } else {
          panel.setAttribute("hidden", "");
        }
      }
    }
  }

  function initTabs() {
    var tabs = document.querySelectorAll('[role="tab"]');
    for (var i = 0; i < tabs.length; i++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          activateTab(btn.getAttribute("data-tab"), false);
        });
        btn.addEventListener("keydown", function (ev) {
          var idx = TAB_IDS.indexOf(btn.getAttribute("data-tab"));
          var nextIdx = -1;
          if (ev.key === "ArrowRight") {
            nextIdx = (idx + 1) % TAB_IDS.length;
          } else if (ev.key === "ArrowLeft") {
            nextIdx = (idx - 1 + TAB_IDS.length) % TAB_IDS.length;
          } else if (ev.key === "Home") {
            nextIdx = 0;
          } else if (ev.key === "End") {
            nextIdx = TAB_IDS.length - 1;
          }
          if (nextIdx !== -1) {
            ev.preventDefault();
            activateTab(TAB_IDS[nextIdx], true);
          }
        });
      })(tabs[i]);
    }
  }

  // ---------- LAB 01: Flakiness Variance & Coverage Heatmap ----------
  function filteredFlakinessCases() {
    var all = DATA.flakiness_variance.cases;
    if (state.flkFilter === "high_variance") {
      return all.filter(function (c) { return c.high_variance; });
    }
    if (state.flkFilter === "unstable") {
      return all.filter(function (c) { return c.unstable; });
    }
    if (state.flkFilter === "stable") {
      return all.filter(function (c) { return !c.unstable; });
    }
    return all;
  }

  function renderFlakiness() {
    var flk = DATA.flakiness_variance;
    var cases = filteredFlakinessCases();
    var allCases = flk.cases;
    var meanPak = 0;
    for (var i = 0; i < allCases.length; i++) {
      meanPak += passAtK(allCases[i].n, allCases[i].c, state.kVal);
    }
    meanPak = meanPak / allCases.length;

    var kpis = document.getElementById("flk-kpis");
    clear(kpis);
    kpis.appendChild(makeKpi("Mean pass@1", fmtPct(flk.suite.mean_pass_at_1), "cy"));
    kpis.appendChild(makeKpi("Mean pass@" + state.kVal, fmtPct(meanPak), "em"));
    kpis.appendChild(makeKpi("Unstable / Hi-Var", flk.counts.unstable + " / " + flk.counts.high_variance, "am"));
    kpis.appendChild(makeKpi("Run Var (ddof=1)", flk.suite.variance_run_pass_rate.toFixed(4), "pu"));

    var wrap = document.getElementById("flk-grid-chart");
    clear(wrap);
    var W = 560;
    var rowH = 32;
    var topPad = 36;
    var leftPad = 148;
    var cellW = 40;
    var H = topPad + cases.length * rowH + 22;
    var svg = svgOpen("svg-flk-grid", W, H, "Flakiness outcome grid across 6 runs and computed pass at k=" + state.kVal);

    svg.appendChild(s("text", { x: 10, y: 20, fill: COL.fg3, "font-size": 11 }, "CASE"));
    for (var r = 0; r < 6; r++) {
      svg.appendChild(s("text", {
        x: leftPad + r * (cellW + 4) + cellW / 2,
        y: 20,
        fill: COL.fg3,
        "font-size": 11,
        "text-anchor": "middle"
      }, "R" + (r + 1)));
    }
    svg.appendChild(s("text", { x: 432, y: 20, fill: COL.fg3, "font-size": 11, "text-anchor": "middle" }, "FLIPS"));
    svg.appendChild(s("text", { x: 506, y: 20, fill: COL.fg3, "font-size": 11, "text-anchor": "middle" }, "PASS@" + state.kVal));

    for (var ci = 0; ci < cases.length; ci++) {
      (function (item, idx) {
        var y = topPad + idx * rowH;
        var selected = item.name === state.selectedCase;
        var g = s("g", { "data-interactive": "true", tabindex: "0", role: "button", "aria-label": "Inspect " + item.name });
        g.appendChild(s("rect", {
          x: 4,
          y: y - 3,
          width: W - 8,
          height: rowH - 4,
          rx: 6,
          fill: selected ? "rgba(58, 214, 242, 0.14)" : (idx % 2 === 0 ? "rgba(19, 26, 37, 0.55)" : "transparent"),
          stroke: selected ? COL.cy : "none",
          "stroke-width": selected ? 1.5 : 0
        }));
        g.appendChild(s("text", {
          x: 10,
          y: y + 16,
          fill: item.high_variance ? COL.am : COL.fg,
          "font-size": 11.5,
          "font-weight": item.high_variance ? 700 : 400
        }, item.name));

        for (var j = 0; j < item.outcomes.length; j++) {
          var ch = item.outcomes.charAt(j);
          var cx = leftPad + j * (cellW + 4);
          var ok = ch === "P";
          g.appendChild(s("rect", {
            x: cx,
            y: y + 1,
            width: cellW,
            height: 20,
            rx: 4,
            fill: ok ? "rgba(62, 224, 168, 0.24)" : "rgba(255, 123, 137, 0.28)",
            stroke: ok ? COL.em : COL.rd,
            "stroke-width": 1
          }));
          g.appendChild(s("text", {
            x: cx + cellW / 2,
            y: y + 15,
            fill: ok ? COL.em : COL.rd,
            "font-size": 11,
            "font-weight": 700,
            "text-anchor": "middle"
          }, ch));
        }

        g.appendChild(s("text", {
          x: 432,
          y: y + 16,
          fill: item.flips >= 3 ? COL.am : COL.fg2,
          "font-size": 11.5,
          "text-anchor": "middle"
        }, String(item.flips)));

        var pak = passAtK(item.n, item.c, state.kVal);
        g.appendChild(s("text", {
          x: 506,
          y: y + 16,
          fill: pak >= 0.9 ? COL.em : (pak >= 0.5 ? COL.cy : COL.rd),
          "font-size": 11.5,
          "font-weight": 700,
          "text-anchor": "middle"
        }, fmtPct(pak, 1)));

        g.addEventListener("click", function () {
          state.selectedCase = item.name;
          renderFlakiness();
        });
        g.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            state.selectedCase = item.name;
            renderFlakiness();
          }
        });
        svg.appendChild(g);
      })(cases[ci], ci);
    }
    wrap.appendChild(svg);

    var sel = allCases.find(function (c) { return c.name === state.selectedCase; }) || allCases[0];
    var selPak = passAtK(sel.n, sel.c, state.kVal);
    var detail = document.getElementById("flk-detail");
    detail.textContent = "Case: " + sel.name +
      " | outcomes=" + sel.outcomes +
      " (" + sel.c + "/" + sel.n + " pass = " + fmtPct(sel.pass_rate, 1) + ")" +
      " | pass@" + state.kVal + "=" + fmtPct(selPak, 1) +
      " | flips=" + sel.flips +
      " | Bernoulli var=" + sel.bernoulli_variance.toFixed(4) +
      " | status=" + (sel.high_variance ? "HIGH-VARIANCE" : (sel.unstable ? "UNSTABLE" : "STABLE"));

    renderRunSparkline();
  }

  function renderRunSparkline() {
    var rates = DATA.flakiness_variance.suite.run_pass_rates;
    var mean = DATA.flakiness_variance.suite.mean_run_pass_rate;
    var wrap = document.getElementById("flk-run-chart");
    clear(wrap);
    var W = 520;
    var H = 170;
    var pl = 48;
    var pr = 20;
    var pt = 18;
    var pb = 30;
    var iw = W - pl - pr;
    var ih = H - pt - pb;
    var svg = svgOpen("svg-flk-run", W, H, "Per-run suite pass rate across six runs R1 through R6");

    [0.2, 0.4, 0.6, 0.8, 1.0].forEach(function (v) {
      var y = pt + ih * (1 - v);
      svg.appendChild(s("line", { x1: pl, y1: y, x2: W - pr, y2: y, stroke: COL.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: pl - 8, y: y + 4, fill: COL.fg3, "font-size": 10, "text-anchor": "end" }, Math.round(v * 100) + "%"));
    });

    var meanY = pt + ih * (1 - mean);
    svg.appendChild(s("line", {
      x1: pl, y1: meanY, x2: W - pr, y2: meanY,
      stroke: COL.am, "stroke-width": 1.5, "stroke-dasharray": "5 4"
    }));
    svg.appendChild(s("text", { x: W - pr, y: meanY - 5, fill: COL.am, "font-size": 10, "text-anchor": "end" }, "mean " + fmtPct(mean, 1)));

    var pts = [];
    for (var i = 0; i < rates.length; i++) {
      var x = pl + (iw * i) / (rates.length - 1);
      var y = pt + ih * (1 - rates[i]);
      pts.push(x.toFixed(1) + "," + y.toFixed(1));
    }
    svg.appendChild(s("polyline", { points: pts.join(" "), fill: "none", stroke: COL.cy, "stroke-width": 2.5 }));
    for (var j = 0; j < rates.length; j++) {
      var px = pl + (iw * j) / (rates.length - 1);
      var py = pt + ih * (1 - rates[j]);
      var col = rates[j] < 0.5 ? COL.rd : (rates[j] >= 0.75 ? COL.em : COL.cy);
      svg.appendChild(s("circle", { cx: px, cy: py, r: 5, fill: col, stroke: COL.bg, "stroke-width": 1.5 }));
      svg.appendChild(s("text", { x: px, y: py - 9, fill: col, "font-size": 10.5, "font-weight": 700, "text-anchor": "middle" }, Math.round(rates[j] * 100) + "%"));
      svg.appendChild(s("text", { x: px, y: H - 10, fill: COL.fg3, "font-size": 10.5, "text-anchor": "middle" }, "R" + (j + 1)));
    }
    wrap.appendChild(svg);
  }

  function renderCoverageHeatmap() {
    var cov = DATA.eval_coverage_heatmap;
    var wrap = document.getElementById("cov-heatmap-chart");
    clear(wrap);
    var W = 520;
    var H = 268;
    var pl = 104;
    var pt = 38;
    var cw = 90;
    var ch = 44;
    var gap = 6;
    var svg = svgOpen("svg-cov-heatmap", W, H, "4 by 4 eval coverage heatmap across capability and risk tiers");

    for (var c = 0; c < cov.risks.length; c++) {
      svg.appendChild(s("text", {
        x: pl + c * (cw + gap) + cw / 2,
        y: 22,
        fill: COL.fg3,
        "font-size": 11,
        "text-anchor": "middle"
      }, cov.risks[c].toUpperCase()));
    }

    for (var r = 0; r < cov.capabilities.length; r++) {
      var cap = cov.capabilities[r];
      svg.appendChild(s("text", {
        x: pl - 10,
        y: pt + r * (ch + gap) + ch / 2 + 4,
        fill: COL.fg2,
        "font-size": 11.5,
        "text-anchor": "end"
      }, cap));

      for (var c2 = 0; c2 < cov.risks.length; c2++) {
        (function (capability, risk, ri, ci) {
          var cell = cov.cells.find(function (x) {
            return x.capability === capability && x.risk === risk;
          });
          var isSel = state.selectedCov.capability === capability && state.selectedCov.risk === risk;
          var x = pl + ci * (cw + gap);
          var y = pt + ri * (ch + gap);
          var isZero = cell.count === 0;
          var alpha = isZero ? 0.30 : (0.14 + 0.56 * cell.t);
          var fill = isZero ? "rgba(255, 123, 137, " + alpha + ")" : (cell.t >= 0.6 ? "rgba(62, 224, 168, " + alpha + ")" : "rgba(58, 214, 242, " + alpha + ")");
          var g = s("g", {
            "data-interactive": "true",
            tabindex: "0",
            role: "button",
            "aria-label": capability + " by " + risk + ": " + cell.count + " items"
          });
          g.appendChild(s("rect", {
            x: x, y: y, width: cw, height: ch, rx: 7,
            fill: fill,
            stroke: isSel ? COL.am : (isZero ? COL.rd : COL.axis),
            "stroke-width": isSel ? 2.2 : 1
          }));
          g.appendChild(s("text", {
            x: x + cw / 2, y: y + 21,
            fill: isZero ? COL.rd : COL.fg,
            "font-size": 14,
            "font-weight": 700,
            "text-anchor": "middle"
          }, isZero ? "0 (GAP)" : String(cell.count)));
          g.appendChild(s("text", {
            x: x + cw / 2, y: y + 36,
            fill: COL.fg2,
            "font-size": 9.5,
            "text-anchor": "middle"
          }, ((cell.count / cov.grand_total) * 100).toFixed(1) + "%"));
          g.addEventListener("click", function () {
            state.selectedCov = { capability: capability, risk: risk };
            renderCoverageHeatmap();
          });
          g.addEventListener("keydown", function (ev) {
            if (ev.key === "Enter" || ev.key === " ") {
              ev.preventDefault();
              state.selectedCov = { capability: capability, risk: risk };
              renderCoverageHeatmap();
            }
          });
          svg.appendChild(g);
        })(cap, cov.risks[c2], r, c2);
      }

      svg.appendChild(s("text", {
        x: pl + cov.risks.length * (cw + gap) + 6,
        y: pt + r * (ch + gap) + ch / 2 + 4,
        fill: COL.fg3,
        "font-size": 10.5
      }, "Σ " + cov.row_totals[cap]));
    }

    for (var cc = 0; cc < cov.risks.length; cc++) {
      var rk = cov.risks[cc];
      svg.appendChild(s("text", {
        x: pl + cc * (cw + gap) + cw / 2,
        y: pt + cov.capabilities.length * (ch + gap) + 16,
        fill: COL.fg3,
        "font-size": 10.5,
        "text-anchor": "middle"
      }, "Σ " + cov.col_totals[rk]));
    }
    wrap.appendChild(svg);

    var sc = cov.cells.find(function (x) {
      return x.capability === state.selectedCov.capability && x.risk === state.selectedCov.risk;
    });
    document.getElementById("cov-detail").textContent =
      "Cell: " + sc.capability + " × " + sc.risk +
      " | count=" + sc.count + " / " + cov.grand_total +
      " (" + ((sc.count / cov.grand_total) * 100).toFixed(1) + "% share)" +
      " | row total=" + cov.row_totals[sc.capability] +
      " | col total=" + cov.col_totals[sc.risk] +
      (sc.count === 0 ? " | STATUS: ZERO-COVERAGE BLIND SPOT" : " | norm t=" + sc.t.toFixed(3));
  }

  function renderFlkTable() {
    var box = document.getElementById("flk-table");
    clear(box);
    var flkRows = DATA.flakiness_variance.cases.map(function (c) {
      return [
        c.name,
        c.outcomes,
        c.c + "/" + c.n,
        fmtPct(c.pass_rate, 1),
        fmtPct(c.pass_at_k, 1),
        String(c.flips),
        c.bernoulli_variance.toFixed(4),
        { text: c.high_variance ? "HIGH-VAR" : (c.unstable ? "UNSTABLE" : "STABLE"), cls: c.high_variance ? "erl-cell-warn" : (c.unstable ? "erl-cell-pu" : "erl-cell-pass") }
      ];
    });
    box.appendChild(makeTable(
      "Flakiness Variance Cases (N = 10 cases × 6 runs, k = 3 baseline)",
      ["Case", "Outcomes", "Pass", "pass@1", "pass@3", "Flips", "Bernoulli Var", "Status"],
      flkRows
    ));

    var cov = DATA.eval_coverage_heatmap;
    var covRows = cov.cells.map(function (cell) {
      return [
        cell.capability,
        cell.risk,
        String(cell.count),
        ((cell.count / cov.grand_total) * 100).toFixed(1) + "%",
        cell.t.toFixed(4),
        { text: cell.count === 0 ? "GAP" : "COVERED", cls: cell.count === 0 ? "erl-cell-fail" : "erl-cell-pass" }
      ];
    });
    box.appendChild(makeTable(
      "Eval Coverage Heatmap Cells (4 × 4 = 16 cells, grand_total = 270 items)",
      ["Capability", "Risk", "Count", "Share", "Norm t", "Status"],
      covRows
    ));
  }

  // ---------- LAB 02: Prompt-Ablation Interactive Matrix & Difficulty Breakdown ----------
  function renderAblation() {
    var ab = DATA.prompt_ablation_matrix;
    var variants = ["v_base", "v_cot", "v_fewshot"];
    var categories = ["c_code", "c_math", "c_sql"];
    var passCount = ab.cells.filter(function (c) { return c.score >= state.ablThreshold; }).length;

    var kpis = document.getElementById("abl-kpis");
    clear(kpis);
    kpis.appendChild(makeKpi("Best Variant", ab.best_variant, "em"));
    kpis.appendChild(makeKpi("Best Mean", fmtPct(ab.best_variant_mean), "em"));
    kpis.appendChild(makeKpi("Grand Mean", fmtPct(ab.grand_mean), "cy"));
    kpis.appendChild(makeKpi("Cells ≥ Gate", passCount + " / " + ab.cells.length, passCount === ab.cells.length ? "em" : "am"));

    var wrap = document.getElementById("abl-matrix-chart");
    clear(wrap);
    var W = 520;
    var H = 232;
    var pl = 104;
    var pt = 40;
    var cw = 122;
    var ch = 50;
    var gap = 8;
    var svg = svgOpen("svg-abl-matrix", W, H, "Prompt ablation 3 by 3 matrix across variants and categories");

    for (var ci = 0; ci < categories.length; ci++) {
      svg.appendChild(s("text", {
        x: pl + ci * (cw + gap) + cw / 2, y: 24,
        fill: COL.fg3, "font-size": 11.5, "text-anchor": "middle"
      }, categories[ci]));
    }

    for (var vi = 0; vi < variants.length; vi++) {
      var v = variants[vi];
      var dimmed = state.ablVariant !== "all" && state.ablVariant !== v;
      svg.appendChild(s("text", {
        x: pl - 12, y: pt + vi * (ch + gap) + ch / 2 + 4,
        fill: dimmed ? COL.muted : COL.fg2,
        "font-size": 11.5, "font-weight": 600, "text-anchor": "end"
      }, v));

      for (var c2 = 0; c2 < categories.length; c2++) {
        (function (variant, category, ri, coli) {
          var cell = ab.cells.find(function (x) { return x.variant === variant && x.category === category; });
          var base = ab.cells.find(function (x) { return x.variant === "v_base" && x.category === category; });
          var delta = cell.score - base.score;
          var meets = cell.score >= state.ablThreshold;
          var isSel = state.selectedAbl.variant === variant && state.selectedAbl.category === category;
          var x = pl + coli * (cw + gap);
          var y = pt + ri * (ch + gap);
          var g = s("g", {
            "data-interactive": "true",
            tabindex: "0",
            role: "button",
            opacity: dimmed ? "0.35" : "1",
            "aria-label": variant + " on " + category + ": score " + cell.score.toFixed(2)
          });
          g.appendChild(s("rect", {
            x: x, y: y, width: cw, height: ch, rx: 8,
            fill: meets ? "rgba(62, 224, 168, " + (0.14 + 0.36 * (cell.score - 0.45)) + ")" : "rgba(255, 123, 137, 0.25)",
            stroke: isSel ? COL.am : (meets ? COL.em : COL.rd),
            "stroke-width": isSel ? 2.4 : 1.2
          }));
          g.appendChild(s("text", {
            x: x + cw / 2, y: y + 23,
            fill: meets ? COL.fg : COL.rd,
            "font-size": 15, "font-weight": 700, "text-anchor": "middle"
          }, cell.score.toFixed(2)));
          g.appendChild(s("text", {
            x: x + cw / 2, y: y + 39,
            fill: delta > 0 ? COL.em : COL.fg3,
            "font-size": 10, "text-anchor": "middle"
          }, (meets ? "PASS" : "BELOW") + (variant === "v_base" ? " · base" : " · +" + (delta * 100).toFixed(0) + "pp")));
          g.addEventListener("click", function () {
            state.selectedAbl = { variant: variant, category: category };
            renderAblation();
          });
          g.addEventListener("keydown", function (ev) {
            if (ev.key === "Enter" || ev.key === " ") {
              ev.preventDefault();
              state.selectedAbl = { variant: variant, category: category };
              renderAblation();
            }
          });
          svg.appendChild(g);
        })(v, categories[c2], vi, c2);
      }
    }
    wrap.appendChild(svg);

    var sc = ab.cells.find(function (x) {
      return x.variant === state.selectedAbl.variant && x.category === state.selectedAbl.category;
    });
    var baseCell = ab.cells.find(function (x) {
      return x.variant === "v_base" && x.category === sc.category;
    });
    document.getElementById("abl-detail").textContent =
      "Cell: " + sc.variant + " × " + sc.category +
      " | score=" + sc.score.toFixed(2) +
      " | vs v_base=" + ((sc.score - baseCell.score) >= 0 ? "+" : "") + ((sc.score - baseCell.score) * 100).toFixed(1) + " pp" +
      " | vs grand_mean=" + ((sc.score - ab.grand_mean) >= 0 ? "+" : "") + ((sc.score - ab.grand_mean) * 100).toFixed(1) + " pp" +
      " | gate(" + state.ablThreshold.toFixed(2) + ")=" + (sc.score >= state.ablThreshold ? "PASS" : "BELOW");

    renderAblationBars();
  }

  function renderAblationBars() {
    var ab = DATA.prompt_ablation_matrix;
    var items = [
      { label: "v_base", val: ab.variant_means.v_base, col: COL.em },
      { label: "v_fewshot", val: ab.variant_means.v_fewshot, col: COL.em },
      { label: "v_cot (best)", val: ab.variant_means.v_cot, col: COL.em },
      { label: "c_sql", val: ab.category_means.c_sql, col: COL.cy },
      { label: "c_code", val: ab.category_means.c_code, col: COL.cy },
      { label: "c_math", val: ab.category_means.c_math, col: COL.cy }
    ];
    var wrap = document.getElementById("abl-bars-chart");
    clear(wrap);
    var W = 520;
    var H = 266;
    var pl = 108;
    var pr = 60;
    var pt = 22;
    var bw = W - pl - pr;
    var svg = svgOpen("svg-abl-bars", W, H, "Prompt variant and category marginal means comparison bar chart");

    var gx = pl + bw * ab.grand_mean;
    svg.appendChild(s("line", { x1: gx, y1: pt, x2: gx, y2: H - 24, stroke: COL.am, "stroke-width": 1.6, "stroke-dasharray": "5 4" }));
    svg.appendChild(s("text", { x: gx, y: H - 8, fill: COL.am, "font-size": 10, "text-anchor": "middle" }, "grand mean " + fmtPct(ab.grand_mean, 1)));

    for (var i = 0; i < items.length; i++) {
      var y = pt + i * 36 + (i >= 3 ? 10 : 0);
      var w = bw * items[i].val;
      svg.appendChild(s("text", { x: pl - 10, y: y + 17, fill: COL.fg2, "font-size": 11.5, "text-anchor": "end" }, items[i].label));
      svg.appendChild(s("rect", { x: pl, y: y + 3, width: bw, height: 20, rx: 5, fill: COL.panel2 }));
      svg.appendChild(s("rect", { x: pl, y: y + 3, width: w, height: 20, rx: 5, fill: items[i].col, opacity: "0.85" }));
      svg.appendChild(s("text", { x: pl + w + 8, y: y + 17, fill: COL.fg, "font-size": 11, "font-weight": 700 }, fmtPct(items[i].val, 1)));
    }
    wrap.appendChild(svg);
  }

  function renderDifficulty() {
    var df = DATA.eval_difficulty_stacked_bars;
    var kpis = document.getElementById("diff-kpis");
    clear(kpis);
    kpis.appendChild(makeKpi("Total Items", String(df.total_items), "cy"));
    kpis.appendChild(makeKpi("Easy / Med / Hard", df.tier_totals.easy + " / " + df.tier_totals.medium + " / " + df.tier_totals.hard, "em"));
    kpis.appendChild(makeKpi("Largest Suite", df.largest_suite + " (50)", "am"));
    kpis.appendChild(makeKpi("Smallest Suite", df.smallest_suite + " (30)", "rd"));

    var wrap = document.getElementById("diff-bars-chart");
    clear(wrap);
    var W = 900;
    var H = 210;
    var pl = 110;
    var pr = 90;
    var pt = 20;
    var barH = 32;
    var gap = 14;
    var bw = W - pl - pr;
    var svg = svgOpen("svg-diff-bars", W, H, "Eval difficulty stacked horizontal bars across four suites");
    var tierCol = { easy: COL.em, medium: COL.am, hard: COL.rd };

    for (var i = 0; i < df.suite_totals.length; i++) {
      (function (st, idx) {
        var y = pt + idx * (barH + gap);
        var isSel = st.suite === state.selectedSuite;
        var g = s("g", {
          "data-interactive": "true",
          tabindex: "0",
          role: "button",
          "aria-label": "Inspect suite " + st.suite + " total " + st.total
        });
        g.appendChild(s("text", {
          x: pl - 12, y: y + barH / 2 + 4,
          fill: isSel ? COL.cy : COL.fg2,
          "font-size": 12.5, "font-weight": isSel ? 700 : 500, "text-anchor": "end"
        }, st.suite));

        var scale = state.diffMode === "count" ? (st.total / df.max_total) : 1.0;
        var fullW = bw * scale;
        var curX = pl;

        for (var j = 0; j < st.segments.length; j++) {
          var seg = st.segments[j];
          var segW = fullW * (seg.count / st.total);
          g.appendChild(s("rect", {
            x: curX, y: y, width: Math.max(0, segW - 1), height: barH, rx: 4,
            fill: tierCol[seg.tier],
            opacity: isSel ? "0.95" : "0.78"
          }));
          if (segW >= 46) {
            g.appendChild(s("text", {
              x: curX + segW / 2, y: y + barH / 2 + 4,
              fill: COL.bg, "font-size": 11, "font-weight": 700, "text-anchor": "middle"
            }, state.diffMode === "count" ? String(seg.count) : seg.share_pct.toFixed(1) + "%"));
          }
          curX += segW;
        }

        if (isSel) {
          g.appendChild(s("rect", {
            x: pl - 2, y: y - 2, width: fullW + 4, height: barH + 4, rx: 6,
            fill: "none", stroke: COL.cy, "stroke-width": 1.6
          }));
        }

        g.appendChild(s("text", {
          x: pl + fullW + 10, y: y + barH / 2 + 4,
          fill: COL.fg, "font-size": 11.5, "font-weight": 700
        }, "N=" + st.total));

        g.addEventListener("click", function () {
          state.selectedSuite = st.suite;
          renderDifficulty();
        });
        g.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            state.selectedSuite = st.suite;
            renderDifficulty();
          }
        });
        svg.appendChild(g);
      })(df.suite_totals[i], i);
    }
    wrap.appendChild(svg);

    var sel = df.suite_totals.find(function (s2) { return s2.suite === state.selectedSuite; }) || df.suite_totals[0];
    var parts = sel.segments.map(function (seg) {
      return seg.tier + "=" + seg.count + " (" + seg.share_pct.toFixed(1) + "%)";
    });
    document.getElementById("diff-detail").textContent =
      "Suite: " + sel.suite + " (N = " + sel.total + ") | " + parts.join(" | ");
  }

  function renderAblTable() {
    var box = document.getElementById("abl-table");
    clear(box);
    var ab = DATA.prompt_ablation_matrix;
    var ablRows = ab.cells.map(function (c) {
      var base = ab.cells.find(function (x) { return x.variant === "v_base" && x.category === c.category; });
      var d = c.score - base.score;
      return [
        c.variant,
        c.category,
        c.score.toFixed(2),
        (d >= 0 ? "+" : "") + (d * 100).toFixed(1) + " pp",
        { text: c.score >= ab.thresholds.min_mean ? "PASS" : "BELOW", cls: c.score >= ab.thresholds.min_mean ? "erl-cell-pass" : "erl-cell-fail" }
      ];
    });
    box.appendChild(makeTable(
      "Prompt-Ablation Interactive Matrix Cells (3 × 3 = 9 cells, verdict PASS)",
      ["Variant", "Category", "Score", "vs v_base", "Gate (0.50)"],
      ablRows
    ));

    var df = DATA.eval_difficulty_stacked_bars;
    var dfRows = df.suite_totals.map(function (st) {
      var easy = st.segments[0];
      var med = st.segments[1];
      var hard = st.segments[2];
      return [
        st.suite,
        String(st.total),
        easy.count + " (" + easy.share_pct.toFixed(1) + "%)",
        med.count + " (" + med.share_pct.toFixed(1) + "%)",
        hard.count + " (" + hard.share_pct.toFixed(1) + "%)"
      ];
    });
    box.appendChild(makeTable(
      "Eval Difficulty Suite Splits (4 suites, N = 162 items)",
      ["Suite", "Total", "Easy", "Medium", "Hard"],
      dfRows
    ));
  }

  // ---------- LAB 03: Eval Radar & Regression Changelog Diff ----------
  function renderRadar() {
    var rad = DATA.eval_radar;
    var wrap = document.getElementById("radar-svg-chart");
    clear(wrap);
    var W = 520;
    var H = 360;
    var cx = W / 2;
    var cy = H / 2 + 6;
    var R = 122;
    var nAxes = rad.axes.length;
    var svg = svgOpen("svg-eval-radar", W, H, "5-axis normalized eval radar comparing baseline-v1, candidate-v2, and judge-repaired");

    // Rings 0.25, 0.5, 0.75, 1.0
    [0.25, 0.5, 0.75, 1.0].forEach(function (frac) {
      var pts = [];
      for (var i = 0; i < nAxes; i++) {
        var ang = (-Math.PI / 2) + (i * 2 * Math.PI) / nAxes;
        pts.push((cx + R * frac * Math.cos(ang)).toFixed(2) + "," + (cy + R * frac * Math.sin(ang)).toFixed(2));
      }
      svg.appendChild(s("polygon", { points: pts.join(" "), fill: "none", stroke: COL.grid, "stroke-width": frac === 1 ? 1.5 : 1 }));
    });

    // Spokes & labels
    for (var ai = 0; ai < nAxes; ai++) {
      var axis = rad.axes[ai];
      var ang = (-Math.PI / 2) + (ai * 2 * Math.PI) / nAxes;
      var ex = cx + R * Math.cos(ang);
      var ey = cy + R * Math.sin(ang);
      svg.appendChild(s("line", { x1: cx, y1: cy, x2: ex.toFixed(2), y2: ey.toFixed(2), stroke: COL.axis, "stroke-width": 1 }));
      var lx = cx + (R + 28) * Math.cos(ang);
      var ly = cy + (R + 24) * Math.sin(ang);
      svg.appendChild(s("text", {
        x: lx.toFixed(1), y: ly.toFixed(1),
        fill: COL.fg, "font-size": 11, "font-weight": 600, "text-anchor": "middle"
      }, axis.name + (axis.direction === "lower" ? " ↓" : " ↑")));
    }

    // Series polygons
    var activeSummary = [];
    for (var si = 0; si < rad.normalized.length; si++) {
      var norm = rad.normalized[si];
      var rawRun = rad.runs[si];
      if (!state.radarActive[norm.name]) {
        continue;
      }
      var col = RUN_COLORS[norm.name] || COL.cy;
      var polyPts = [];
      for (var k = 0; k < nAxes; k++) {
        var ang2 = (-Math.PI / 2) + (k * 2 * Math.PI) / nAxes;
        var rr = R * norm.normalized[k];
        polyPts.push((cx + rr * Math.cos(ang2)).toFixed(2) + "," + (cy + rr * Math.sin(ang2)).toFixed(2));
      }
      var g = s("g");
      var rawDesc = rad.axes.map(function (a) { return a.name + "=" + rawRun.raw[a.name]; }).join(", ");
      g.appendChild(s("title", null, norm.name + ": " + rawDesc));
      g.appendChild(s("polygon", {
        points: polyPts.join(" "),
        fill: col, "fill-opacity": "0.14",
        stroke: col, "stroke-width": 2.2
      }));
      for (var k2 = 0; k2 < nAxes; k2++) {
        var ang3 = (-Math.PI / 2) + (k2 * 2 * Math.PI) / nAxes;
        var rr2 = R * norm.normalized[k2];
        g.appendChild(s("circle", {
          cx: (cx + rr2 * Math.cos(ang3)).toFixed(2),
          cy: (cy + rr2 * Math.sin(ang3)).toFixed(2),
          r: 4, fill: col, stroke: COL.bg, "stroke-width": 1.2
        }));
      }
      svg.appendChild(g);
      activeSummary.push(norm.name + " [" + rawDesc + "]");
    }
    wrap.appendChild(svg);

    document.getElementById("radar-detail").textContent =
      activeSummary.length ? activeSummary.join("  ||  ") : "All radar series hidden — toggle a run chip above.";
  }

  function renderRegressionMatrix() {
    var reg = DATA.regression_diff_matrix;
    var kpis = document.getElementById("reg-kpis");
    clear(kpis);
    kpis.appendChild(makeKpi("Pass / Fail", reg.n_pass + " / " + reg.n_fail, "cy"));
    kpis.appendChild(makeKpi("Improved", String(reg.n_improved), "em"));
    kpis.appendChild(makeKpi("Regressed", String(reg.n_regressed), "rd"));
    kpis.appendChild(makeKpi("New / Removed", reg.n_new + " / " + reg.n_removed, "am"));

    var rows = reg.rows.filter(function (row) {
      if (state.regFilter === "all") return true;
      if (state.regFilter === "PASSFAIL") return row.verdict === "PASS" || row.verdict === "FAIL";
      if (state.regFilter === "CHURN") return row.verdict === "NEW" || row.verdict === "REMOVED";
      return row.verdict === state.regFilter;
    });

    var wrap = document.getElementById("reg-diff-chart");
    clear(wrap);
    var W = 520;
    var rowH = 30;
    var H = 36 + rows.length * rowH + 14;
    var svg = svgOpen("svg-reg-diff", W, H, "Task-level regression score delta chart");
    var midX = 315;
    var maxAbs = 0.20;
    var halfW = 125;

    svg.appendChild(s("line", { x1: midX, y1: 22, x2: midX, y2: H - 10, stroke: COL.axis, "stroke-width": 1.4 }));
    svg.appendChild(s("text", { x: 10, y: 18, fill: COL.fg3, "font-size": 10.5 }, "TASK"));
    svg.appendChild(s("text", { x: midX, y: 18, fill: COL.fg3, "font-size": 10.5, "text-anchor": "middle" }, "DELTA (0.00)"));
    svg.appendChild(s("text", { x: W - 10, y: 18, fill: COL.fg3, "font-size": 10.5, "text-anchor": "end" }, "VERDICT"));

    for (var i = 0; i < rows.length; i++) {
      var r = rows[i];
      var y = 34 + i * rowH;
      var col = (r.verdict === "REGRESSED" || r.verdict === "FAIL") ? COL.rd :
        ((r.verdict === "IMPROVED" || r.verdict === "PASS") ? COL.em : COL.am);
      svg.appendChild(s("text", { x: 10, y: y + 14, fill: COL.fg2, "font-size": 11 }, r.task));
      if (r.score_delta !== null) {
        var bw = Math.min(halfW, (Math.abs(r.score_delta) / maxAbs) * halfW);
        var x0 = r.score_delta >= 0 ? midX : midX - bw;
        svg.appendChild(s("rect", { x: x0, y: y + 2, width: Math.max(2, bw), height: 15, rx: 3, fill: col, opacity: "0.85" }));
        svg.appendChild(s("text", {
          x: r.score_delta >= 0 ? x0 + bw + 5 : x0 - 5,
          y: y + 14,
          fill: col, "font-size": 10, "font-weight": 700,
          "text-anchor": r.score_delta >= 0 ? "start" : "end"
        }, (r.score_delta >= 0 ? "+" : "") + r.score_delta.toFixed(2)));
      } else {
        svg.appendChild(s("text", { x: midX, y: y + 14, fill: COL.am, "font-size": 10, "text-anchor": "middle" }, "n/a"));
      }
      svg.appendChild(s("text", { x: W - 10, y: y + 14, fill: col, "font-size": 10, "font-weight": 700, "text-anchor": "end" }, r.verdict));
    }
    wrap.appendChild(svg);
  }

  function renderChangelog() {
    var chg = DATA.benchmark_regression_changelog;
    var kpis = document.getElementById("chg-kpis");
    clear(kpis);
    kpis.appendChild(makeKpi("Gate Exit RC", "RC = " + chg.gate_rc, "rd"));
    kpis.appendChild(makeKpi("Gains / Drops", chg.n_gains + " / " + chg.n_drops, "em"));
    kpis.appendChild(makeKpi("Ties", String(chg.n_ties), "cy"));
    kpis.appendChild(makeKpi("Added / Removed", chg.n_added + " / " + chg.n_removed, "am"));

    var rows = chg.rows.filter(function (row) {
      if (state.chgFilter === "all") return true;
      if (state.chgFilter === "churn") return row.verdict === "added" || row.verdict === "removed";
      return row.verdict === state.chgFilter;
    });

    var wrap = document.getElementById("chg-bar-chart");
    clear(wrap);
    var W = 900;
    var rowH = 28;
    var H = 36 + rows.length * rowH + 14;
    var svg = svgOpen("svg-chg-bars", W, H, "Benchmark regression changelog metric delta percentages");
    var midX = 480;
    var halfW = 190;

    svg.appendChild(s("line", { x1: midX, y1: 22, x2: midX, y2: H - 10, stroke: COL.axis, "stroke-width": 1.4 }));
    svg.appendChild(s("text", { x: 14, y: 18, fill: COL.fg3, "font-size": 10.5 }, "METRIC (DIR)"));
    svg.appendChild(s("text", { x: midX, y: 18, fill: COL.fg3, "font-size": 10.5, "text-anchor": "middle" }, "DELTA % (0%)"));
    svg.appendChild(s("text", { x: W - 14, y: 18, fill: COL.fg3, "font-size": 10.5, "text-anchor": "end" }, "BASE → CAND  |  VERDICT"));

    for (var i = 0; i < rows.length; i++) {
      var r = rows[i];
      var y = 34 + i * rowH;
      var col = r.verdict === "gain" ? COL.em : (r.verdict === "drop" ? COL.rd : (r.verdict === "tie" ? COL.cy : COL.am));
      svg.appendChild(s("text", { x: 14, y: y + 14, fill: COL.fg, "font-size": 11.5 }, r.metric + (r.direction === "lower" ? " ↓" : " ↑")));
      if (r.delta_pct !== null) {
        var bw = Math.min(halfW, (Math.abs(r.delta_pct) / 28) * halfW);
        var x0 = r.delta_pct >= 0 ? midX : midX - bw;
        svg.appendChild(s("rect", { x: x0, y: y + 2, width: Math.max(2, bw), height: 15, rx: 3, fill: col, opacity: "0.86" }));
        svg.appendChild(s("text", {
          x: r.delta_pct >= 0 ? x0 + bw + 6 : x0 - 6,
          y: y + 14,
          fill: col, "font-size": 10.5, "font-weight": 700,
          "text-anchor": r.delta_pct >= 0 ? "start" : "end"
        }, (r.delta_pct >= 0 ? "+" : "") + r.delta_pct.toFixed(2) + "%"));
      } else {
        svg.appendChild(s("text", { x: midX, y: y + 14, fill: COL.am, "font-size": 10.5, "text-anchor": "middle" }, "delta_pct = null"));
      }
      var bStr = r.baseline === null ? "—" : String(r.baseline);
      var cStr = r.candidate === null ? "—" : String(r.candidate);
      svg.appendChild(s("text", { x: W - 14, y: y + 14, fill: col, "font-size": 11, "font-weight": 600, "text-anchor": "end" }, bStr + " → " + cStr + "  |  " + r.verdict.toUpperCase()));
    }
    wrap.appendChild(svg);
  }

  function renderRadTable() {
    var box = document.getElementById("rad-table");
    clear(box);
    var rad = DATA.eval_radar;
    var radRows = rad.runs.map(function (run, idx) {
      var n = rad.normalized[idx].normalized;
      return [
        run.name,
        run.raw.accuracy + " (" + n[0].toFixed(2) + ")",
        run.raw.groundedness + " (" + n[1].toFixed(2) + ")",
        run.raw.latency + " ms (" + n[2].toFixed(2) + ")",
        "$" + run.raw.cost + " (" + n[3].toFixed(2) + ")",
        run.raw.safety + " (" + n[4].toFixed(2) + ")"
      ];
    });
    box.appendChild(makeTable(
      "Eval Radar Raw & Normalized Values (3 runs × 5 axes)",
      ["Run", "Accuracy ↑", "Groundedness ↑", "Latency ↓", "Cost ↓", "Safety ↑"],
      radRows
    ));

    var regRows = DATA.regression_diff_matrix.rows.map(function (r) {
      return [
        r.task,
        r.baseline ? r.baseline.score.toFixed(2) + (r.baseline.passed ? " (P)" : " (F)") : "—",
        r.candidate ? r.candidate.score.toFixed(2) + (r.candidate.passed ? " (P)" : " (F)") : "—",
        r.score_delta === null ? "n/a" : (r.score_delta >= 0 ? "+" : "") + r.score_delta.toFixed(2),
        { text: r.verdict, cls: (r.verdict === "REGRESSED" || r.verdict === "FAIL") ? "erl-cell-fail" : ((r.verdict === "IMPROVED" || r.verdict === "PASS") ? "erl-cell-pass" : "erl-cell-warn") }
      ];
    });
    box.appendChild(makeTable(
      "Regression Diff Matrix (N = 9 tasks)",
      ["Task", "Baseline", "Candidate", "Score Δ", "Verdict"],
      regRows
    ));

    var chgRows = DATA.benchmark_regression_changelog.rows.map(function (r) {
      return [
        r.metric,
        r.direction,
        r.baseline === null ? "—" : String(r.baseline),
        r.candidate === null ? "—" : String(r.candidate),
        r.delta_pct === null ? "null" : (r.delta_pct >= 0 ? "+" : "") + r.delta_pct.toFixed(2) + "%",
        { text: r.verdict.toUpperCase(), cls: r.verdict === "gain" ? "erl-cell-pass" : (r.verdict === "drop" ? "erl-cell-fail" : (r.verdict === "tie" ? "erl-cell-pu" : "erl-cell-warn")) }
      ];
    });
    box.appendChild(makeTable(
      "Benchmark Regression Changelog (N = 10 metrics, gate_rc = 3)",
      ["Metric", "Direction", "Baseline", "Candidate", "Delta %", "Verdict"],
      chgRows
    ));
  }

  // ---------- LAB 04: Eval Budget & Prompt Cost-Accuracy Pareto Simulator ----------
  function renderBudget() {
    var bud = DATA.eval_budget_widget;
    var months = bud.defaults.months;
    var moSpend = monthlySpend(state.budgetSize, state.budgetCadence, state.budgetCost);
    var yrSpend = moSpend * months;
    var defMo = monthlySpend(bud.defaults.suite_size, bud.defaults.cadence, bud.defaults.cost_per_test_run);
    var defYr = defMo * months;
    var deltaYr = yrSpend - defYr;

    document.getElementById("budget-cadence-val").textContent = state.budgetCadence + " runs/mo";
    document.getElementById("budget-size-val").textContent = state.budgetSize + " tasks";

    var kpis = document.getElementById("budget-kpis");
    clear(kpis);
    kpis.appendChild(makeKpi("Monthly Spend", fmtUsd(moSpend), moSpend === 0 ? "em" : "cy"));
    kpis.appendChild(makeKpi("12-Month Burn", fmtUsd(yrSpend), yrSpend > defYr ? "am" : "em"));
    kpis.appendChild(makeKpi("Tasks / Month", (state.budgetSize * state.budgetCadence).toLocaleString(), "pu"));
    kpis.appendChild(makeKpi("Δ vs Default / yr", (deltaYr >= 0 ? "+" : "") + fmtUsd(deltaYr), deltaYr > 0 ? "rd" : "em"));

    // 12-month cumulative burn SVG
    var wrap = document.getElementById("budget-curve-chart");
    clear(wrap);
    var W = 520;
    var H = 230;
    var pl = 62;
    var pr = 22;
    var pt = 24;
    var pb = 34;
    var iw = W - pl - pr;
    var ih = H - pt - pb;
    var maxY = Math.max(defYr, yrSpend, 10) * 1.12;
    var svg = svgOpen("svg-budget-curve", W, H, "12-month cumulative eval budget burn curve vs default baseline");

    for (var yi = 0; yi <= 4; yi++) {
      var val = (maxY * yi) / 4;
      var y = pt + ih * (1 - val / maxY);
      svg.appendChild(s("line", { x1: pl, y1: y, x2: W - pr, y2: y, stroke: COL.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: pl - 8, y: y + 4, fill: COL.fg3, "font-size": 10, "text-anchor": "end" }, fmtUsd(val, val >= 100 ? 0 : 1)));
    }

    var simPts = [];
    var defPts = [];
    for (var m = 1; m <= months; m++) {
      var x = pl + (iw * (m - 1)) / (months - 1);
      simPts.push(x.toFixed(1) + "," + (pt + ih * (1 - (moSpend * m) / maxY)).toFixed(1));
      defPts.push(x.toFixed(1) + "," + (pt + ih * (1 - (defMo * m) / maxY)).toFixed(1));
      if (m === 1 || m === 3 || m === 6 || m === 9 || m === 12) {
        svg.appendChild(s("text", { x: x, y: H - 10, fill: COL.fg3, "font-size": 10, "text-anchor": "middle" }, "M" + m));
      }
    }
    svg.appendChild(s("polyline", { points: defPts.join(" "), fill: "none", stroke: COL.am, "stroke-width": 2, "stroke-dasharray": "6 4" }));
    svg.appendChild(s("polyline", { points: simPts.join(" "), fill: "none", stroke: COL.em, "stroke-width": 2.8 }));
    svg.appendChild(s("circle", { cx: pl + iw, cy: pt + ih * (1 - yrSpend / maxY), r: 5, fill: COL.em, stroke: COL.bg, "stroke-width": 1.5 }));
    svg.appendChild(s("text", { x: W - pr, y: 15, fill: COL.em, "font-size": 10.5, "font-weight": 700, "text-anchor": "end" }, "12-mo: " + fmtUsd(yrSpend)));
    wrap.appendChild(svg);

    renderBudgetGrid();
  }

  function renderBudgetGrid() {
    var grid = DATA.eval_budget_widget.grid;
    var wrap = document.getElementById("budget-grid-chart");
    clear(wrap);
    var W = 520;
    var H = 230;
    var pl = 70;
    var pt = 34;
    var cw = 100;
    var ch = 32;
    var gap = 5;
    var svg = svgOpen("svg-budget-grid", W, H, "5 by 4 eval budget grid of monthly spend at 0.015 dollars per test run");

    // Nearest size/cadence highlight
    var bestSize = grid.sizes.reduce(function (a, b) {
      return Math.abs(b - state.budgetSize) < Math.abs(a - state.budgetSize) ? b : a;
    });
    var bestCad = grid.cadences.reduce(function (a, b) {
      return Math.abs(b - state.budgetCadence) < Math.abs(a - state.budgetCadence) ? b : a;
    });

    for (var ci = 0; ci < grid.cadences.length; ci++) {
      svg.appendChild(s("text", {
        x: pl + ci * (cw + gap) + cw / 2, y: 20,
        fill: COL.fg3, "font-size": 10.5, "text-anchor": "middle"
      }, grid.cadences[ci] + "/mo"));
    }

    for (var si = 0; si < grid.sizes.length; si++) {
      var sz = grid.sizes[si];
      svg.appendChild(s("text", {
        x: pl - 8, y: pt + si * (ch + gap) + ch / 2 + 4,
        fill: COL.fg2, "font-size": 10.5, "text-anchor": "end"
      }, sz + " t"));
      for (var c2 = 0; c2 < grid.cadences.length; c2++) {
        var cad = grid.cadences[c2];
        var val = grid.spend[String(sz)][String(cad)];
        var isMatch = sz === bestSize && cad === bestCad;
        var norm = val / 144.0;
        var x = pl + c2 * (cw + gap);
        var y = pt + si * (ch + gap);
        svg.appendChild(s("rect", {
          x: x, y: y, width: cw, height: ch, rx: 5,
          fill: "rgba(58, 214, 242, " + (0.10 + 0.50 * Math.sqrt(norm)).toFixed(2) + ")",
          stroke: isMatch ? COL.em : COL.grid,
          "stroke-width": isMatch ? 2.2 : 1
        }));
        svg.appendChild(s("text", {
          x: x + cw / 2, y: y + ch / 2 + 4,
          fill: COL.fg, "font-size": 11, "font-weight": isMatch ? 700 : 500, "text-anchor": "middle"
        }, fmtUsd(val)));
      }
    }
    wrap.appendChild(svg);
  }

  function renderPareto() {
    var par = DATA.prompt_cost_accuracy_pareto;
    var rows = state.paretoView === "frontier"
      ? par.rows.filter(function (r) { return r.on_frontier; })
      : par.rows;
    var wrap = document.getElementById("pareto-scatter-chart");
    clear(wrap);
    var W = 520;
    var H = 290;
    var pl = 52;
    var pr = 22;
    var pt = 22;
    var pb = 38;
    var iw = W - pl - pr;
    var ih = H - pt - pb;
    var maxX = 1.75;
    var minY = 50;
    var maxY = 95;
    var svg = svgOpen("svg-pareto-scatter", W, H, "Prompt cost versus accuracy Pareto frontier scatter plot");

    [55, 65, 75, 85, 95].forEach(function (yVal) {
      var y = pt + ih * (1 - (yVal - minY) / (maxY - minY));
      svg.appendChild(s("line", { x1: pl, y1: y, x2: W - pr, y2: y, stroke: COL.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: pl - 8, y: y + 4, fill: COL.fg3, "font-size": 10, "text-anchor": "end" }, yVal + "%"));
    });
    [0, 0.4, 0.8, 1.2, 1.6].forEach(function (xVal) {
      var x = pl + (xVal / maxX) * iw;
      svg.appendChild(s("line", { x1: x, y1: pt, x2: x, y2: H - pb, stroke: COL.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: x, y: H - 18, fill: COL.fg3, "font-size": 10, "text-anchor": "middle" }, "$" + xVal.toFixed(1)));
    });
    svg.appendChild(s("text", { x: pl + iw / 2, y: H - 3, fill: COL.fg3, "font-size": 10, "text-anchor": "middle" }, "USD per 1k tokens"));

    // Stepped Pareto frontier polyline
    var groups = par.frontier_groups;
    var fPts = [];
    for (var gi = 0; gi < groups.length; gi++) {
      var gx = pl + (Number(groups[gi].cost_usd_per_1k_tokens) / maxX) * iw;
      var gy = pt + ih * (1 - (Number(groups[gi].accuracy_pct) - minY) / (maxY - minY));
      fPts.push(gx.toFixed(1) + "," + gy.toFixed(1));
    }
    svg.appendChild(s("polyline", { points: fPts.join(" "), fill: "none", stroke: COL.em, "stroke-width": 2.2, "stroke-dasharray": "5 3" }));

    for (var i = 0; i < rows.length; i++) {
      (function (row) {
        var cx = pl + (Number(row.cost_usd_per_1k_tokens) / maxX) * iw;
        var cy = pt + ih * (1 - (Number(row.accuracy_pct) - minY) / (maxY - minY));
        var isTie = row.prompt === "prompt-i-dupe" || row.prompt === "prompt-f-frontier";
        var isSel = row.prompt === state.selectedPrompt;
        if (row.prompt === "prompt-i-dupe") {
          cx += 10; // offset dupe slightly so both remain clickable
        }
        var fill = isTie ? COL.pu : (row.on_frontier ? COL.em : COL.rd);
        var g = s("g", {
          "data-interactive": "true",
          tabindex: "0",
          role: "button",
          "aria-label": row.prompt + ": cost $" + row.cost_usd_per_1k_tokens + ", accuracy " + row.accuracy_pct + "%"
        });
        g.appendChild(s("circle", {
          cx: cx, cy: cy, r: isSel ? 9 : 6.5,
          fill: fill, stroke: isSel ? COL.am : COL.bg, "stroke-width": isSel ? 2.4 : 1.4
        }));
        if (row.on_frontier && row.prompt !== "prompt-i-dupe") {
          g.appendChild(s("text", {
            x: cx, y: cy - 11,
            fill: COL.fg2, "font-size": 9.5, "text-anchor": cx < pl + 60 ? "start" : "middle"
          }, row.prompt.replace("prompt-", "")));
        }
        g.addEventListener("click", function () {
          state.selectedPrompt = row.prompt;
          renderPareto();
        });
        g.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            state.selectedPrompt = row.prompt;
            renderPareto();
          }
        });
        svg.appendChild(g);
      })(rows[i]);
    }
    wrap.appendChild(svg);

    var sel = par.rows.find(function (r) { return r.prompt === state.selectedPrompt; }) || par.rows[0];
    document.getElementById("pareto-detail").textContent =
      "Prompt: " + sel.prompt +
      " | acc=" + sel.accuracy_pct + "%" +
      " | cost=$" + sel.cost_usd_per_1k_tokens + "/1k" +
      " | frontier=" + (sel.on_frontier ? "YES" : "NO (dominated by " + sel.dominator + ")") +
      " | marginal $/1k/pt=" + sel.marginal_usd_per_1k_per_point;
  }

  function renderCostTiers() {
    var ct = DATA.eval_cost_table;
    var kpis = document.getElementById("tier-kpis");
    clear(kpis);
    kpis.appendChild(makeKpi("Cheapest", ct.cheapest, "am"));
    kpis.appendChild(makeKpi("Best Value", ct.best_value, "em"));
    kpis.appendChild(makeKpi("Unrated Tiers", String(ct.totals.unrated_tiers), "pu"));

    var wrap = document.getElementById("tier-bars-chart");
    clear(wrap);
    var W = 520;
    var H = 290;
    var pl = 112;
    var pr = 90;
    var pt = 28;
    var rowH = 48;
    var maxCost = 10.5;
    var bw = W - pl - pr;
    var svg = svgOpen("svg-tier-bars", W, H, "Eval pricing tiers cost per 1k tasks and accuracy comparison");

    for (var i = 0; i < ct.tiers.length; i++) {
      var t = ct.tiers[i];
      var y = pt + i * rowH;
      var col = t.name === ct.best_value ? COL.em : (t.rated ? COL.cy : COL.am);
      var w = (t.cost_usd_per_1k_tasks / maxCost) * bw;
      svg.appendChild(s("text", { x: pl - 10, y: y + 18, fill: COL.fg, "font-size": 11, "font-weight": 600, "text-anchor": "end" }, t.name));
      svg.appendChild(s("rect", { x: pl, y: y + 4, width: bw, height: 18, rx: 4, fill: COL.panel2 }));
      if (w > 0) {
        svg.appendChild(s("rect", { x: pl, y: y + 4, width: Math.max(4, w), height: 18, rx: 4, fill: col, opacity: "0.86" }));
      }
      svg.appendChild(s("text", { x: pl + bw + 8, y: y + 17, fill: col, "font-size": 10.5, "font-weight": 700 }, fmtUsd(t.cost_usd_per_1k_tasks) + "/1k"));
      var sub = t.rated
        ? "acc " + t.accuracy_pct.toFixed(1) + "% · $" + t.cost_per_accuracy_point_usd.toFixed(4) + "/pt"
        : "unrated · $/pt = null";
      svg.appendChild(s("text", { x: pl, y: y + 36, fill: COL.fg3, "font-size": 9.8 }, sub));
    }
    wrap.appendChild(svg);
  }

  function renderBudTable() {
    var box = document.getElementById("bud-table");
    clear(box);
    var grid = DATA.eval_budget_widget.grid;
    var bRows = grid.sizes.map(function (sz) {
      var sp = grid.spend[String(sz)];
      return [
        sz + " tasks",
        fmtUsd(sp["1"]),
        fmtUsd(sp["4"]),
        fmtUsd(sp["12"]),
        fmtUsd(sp["30"])
      ];
    });
    box.appendChild(makeTable(
      "Eval Budget Grid — Monthly Spend at $0.015 / test-run (5 sizes × 4 cadences)",
      ["Suite Size", "1 run/mo", "4 runs/mo", "12 runs/mo", "30 runs/mo"],
      bRows
    ));

    var pRows = DATA.prompt_cost_accuracy_pareto.rows.map(function (r) {
      return [
        r.prompt,
        "$" + r.cost_usd_per_1k_tokens,
        r.accuracy_pct + "%",
        { text: r.on_frontier ? "FRONTIER" : "DOMINATED", cls: r.on_frontier ? "erl-cell-pass" : "erl-cell-fail" },
        r.dominator || "—",
        r.marginal_usd_per_1k_per_point
      ];
    });
    box.appendChild(makeTable(
      "Prompt Cost-Accuracy Pareto Rows (N = 12 prompts, 5 frontier / 7 dominated)",
      ["Prompt", "Cost/1k", "Accuracy", "Status", "Dominator", "Marginal $/pt"],
      pRows
    ));

    var tRows = DATA.eval_cost_table.tiers.map(function (t) {
      return [
        t.name,
        fmtUsd(t.cost_usd_per_1k_tasks),
        t.rated ? t.accuracy_pct.toFixed(1) + "%" : "unrated",
        t.cost_per_accuracy_point_usd === null ? "null" : fmtUsd(t.cost_per_accuracy_point_usd, 4),
        t.context_window_k + "k",
        t.markers.length ? t.markers.join(", ") : "—"
      ];
    });
    box.appendChild(makeTable(
      "Eval Cost Pricing Tiers (N = 5 tiers, cheapest vs best_value divergence)",
      ["Tier", "Cost / 1k", "Accuracy", "Cost / Acc Pt", "Ctx", "Markers"],
      tRows
    ));
  }

  // ---------- Export CSV / JSON (offline Blob download) ----------
  function csvCell(val) {
    var sVal = val === null || val === undefined ? "" : String(val);
    if (/[",\n]/.test(sVal)) {
      return '"' + sVal.replace(/"/g, '""') + '"';
    }
    return sVal;
  }

  function downloadBlob(filename, content, mime) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  function buildExport(lab, fmt) {
    var payload;
    var csvRows = [];
    if (lab === "flakiness-coverage") {
      payload = { flakiness_variance: DATA.flakiness_variance, eval_coverage_heatmap: DATA.eval_coverage_heatmap };
      csvRows.push(["case", "outcomes", "c", "n", "pass_at_1", "pass_at_3", "flips", "bernoulli_variance", "high_variance"]);
      DATA.flakiness_variance.cases.forEach(function (c) {
        csvRows.push([c.name, c.outcomes, c.c, c.n, c.pass_at_1, c.pass_at_k, c.flips, c.bernoulli_variance, c.high_variance]);
      });
    } else if (lab === "ablation-difficulty") {
      payload = { prompt_ablation_matrix: DATA.prompt_ablation_matrix, eval_difficulty_stacked_bars: DATA.eval_difficulty_stacked_bars };
      csvRows.push(["variant", "category", "score"]);
      DATA.prompt_ablation_matrix.cells.forEach(function (c) {
        csvRows.push([c.variant, c.category, c.score]);
      });
    } else if (lab === "radar-changelog") {
      payload = {
        eval_radar: DATA.eval_radar,
        regression_diff_matrix: DATA.regression_diff_matrix,
        benchmark_regression_changelog: DATA.benchmark_regression_changelog
      };
      csvRows.push(["metric", "direction", "baseline", "candidate", "delta", "delta_pct", "verdict"]);
      DATA.benchmark_regression_changelog.rows.forEach(function (r) {
        csvRows.push([r.metric, r.direction, r.baseline, r.candidate, r.delta, r.delta_pct, r.verdict]);
      });
    } else {
      payload = {
        simulated: {
          suite_size: state.budgetSize,
          cadence_runs_per_month: state.budgetCadence,
          cost_per_test_run: state.budgetCost,
          monthly_spend_usd: monthlySpend(state.budgetSize, state.budgetCadence, state.budgetCost)
        },
        eval_budget_widget: DATA.eval_budget_widget,
        prompt_cost_accuracy_pareto: DATA.prompt_cost_accuracy_pareto,
        eval_cost_table: DATA.eval_cost_table
      };
      csvRows.push(["prompt", "cost_usd_per_1k_tokens", "accuracy_pct", "on_frontier", "dominator", "marginal_usd_per_1k_per_point"]);
      DATA.prompt_cost_accuracy_pareto.rows.forEach(function (r) {
        csvRows.push([r.prompt, r.cost_usd_per_1k_tokens, r.accuracy_pct, r.on_frontier, r.dominator, r.marginal_usd_per_1k_per_point]);
      });
    }

    var statusMap = {
      "flakiness-coverage": "flk-status",
      "ablation-difficulty": "abl-status",
      "radar-changelog": "rad-status",
      "budget-pareto": "bud-status"
    };
    if (fmt === "json") {
      downloadBlob("eval-reliability-" + lab + ".json", JSON.stringify(payload, null, 2), "application/json");
      setStatus(statusMap[lab], "Exported eval-reliability-" + lab + ".json");
    } else {
      var csv = csvRows.map(function (r) { return r.map(csvCell).join(","); }).join("\n") + "\n";
      downloadBlob("eval-reliability-" + lab + ".csv", csv, "text/csv;charset=utf-8");
      setStatus(statusMap[lab], "Exported eval-reliability-" + lab + ".csv");
    }
  }

  function initControls() {
    // Lab 01
    document.querySelectorAll("[data-k-val]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.kVal = Number(btn.getAttribute("data-k-val"));
        setChipGroup("data-k-val", state.kVal);
        renderFlakiness();
      });
    });
    document.querySelectorAll("[data-flk-filter]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.flkFilter = btn.getAttribute("data-flk-filter");
        setChipGroup("data-flk-filter", state.flkFilter);
        renderFlakiness();
      });
    });

    // Lab 02
    var ablSlider = document.getElementById("abl-threshold");
    ablSlider.addEventListener("input", function () {
      state.ablThreshold = Number(ablSlider.value);
      document.getElementById("abl-threshold-val").textContent = state.ablThreshold.toFixed(2);
      renderAblation();
    });
    document.querySelectorAll("[data-abl-variant]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.ablVariant = btn.getAttribute("data-abl-variant");
        setChipGroup("data-abl-variant", state.ablVariant);
        renderAblation();
      });
    });
    document.querySelectorAll("[data-diff-mode]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.diffMode = btn.getAttribute("data-diff-mode");
        setChipGroup("data-diff-mode", state.diffMode);
        renderDifficulty();
      });
    });

    // Lab 03
    document.querySelectorAll("[data-radar-run]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var name = btn.getAttribute("data-radar-run");
        state.radarActive[name] = !state.radarActive[name];
        btn.setAttribute("aria-pressed", state.radarActive[name] ? "true" : "false");
        renderRadar();
      });
    });
    document.querySelectorAll("[data-reg-filter]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.regFilter = btn.getAttribute("data-reg-filter");
        setChipGroup("data-reg-filter", state.regFilter);
        renderRegressionMatrix();
      });
    });
    document.querySelectorAll("[data-chg-filter]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.chgFilter = btn.getAttribute("data-chg-filter");
        setChipGroup("data-chg-filter", state.chgFilter);
        renderChangelog();
      });
    });

    // Lab 04
    var cadSlider = document.getElementById("budget-cadence");
    cadSlider.addEventListener("input", function () {
      state.budgetCadence = Number(cadSlider.value);
      renderBudget();
    });
    var sizeSlider = document.getElementById("budget-size");
    sizeSlider.addEventListener("input", function () {
      state.budgetSize = Number(sizeSlider.value);
      renderBudget();
    });
    document.querySelectorAll("[data-cost-rate]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.budgetCost = Number(btn.getAttribute("data-cost-rate"));
        setChipGroup("data-cost-rate", btn.getAttribute("data-cost-rate"));
        renderBudget();
      });
    });
    document.querySelectorAll("[data-pareto-view]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.paretoView = btn.getAttribute("data-pareto-view");
        setChipGroup("data-pareto-view", state.paretoView);
        renderPareto();
      });
    });

    // Exports
    document.querySelectorAll("[data-export]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        buildExport(btn.getAttribute("data-lab"), btn.getAttribute("data-export"));
      });
    });

    // Copy CLI buttons
    document.querySelectorAll("[data-copy-target]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var pre = document.getElementById(btn.getAttribute("data-copy-target"));
        if (!pre) {
          return;
        }
        var txt = pre.textContent;
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(txt).then(function () {
            btn.textContent = "Copied!";
            setTimeout(function () { btn.textContent = "Copy CLI"; }, 1400);
          });
        } else {
          btn.textContent = "Select & Copy";
          setTimeout(function () { btn.textContent = "Copy CLI"; }, 1400);
        }
      });
    });
  }

  // ---------- Init ----------
  initTabs();
  initControls();
  renderFlakiness();
  renderCoverageHeatmap();
  renderFlkTable();
  renderAblation();
  renderDifficulty();
  renderAblTable();
  renderRadar();
  renderRegressionMatrix();
  renderChangelog();
  renderRadTable();
  renderBudget();
  renderPareto();
  renderCostTiers();
  renderBudTable();
})();
