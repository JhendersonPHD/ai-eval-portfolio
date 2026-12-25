/* ===========================================================================
 * calibration-pareto-lab.js — Interactive zero-CDN inline-SVG workbenches for
 * site/calibration-pareto-lab.html (PF-22 / W49-2).
 *
 * Strict security & accessibility laws:
 * - Zero external network calls (only SVG namespace URI).
 * - Strict textContent / createElement / createElementNS DOM construction.
 * - No markup-string assignment APIs, no inline handlers, no inline styles.
 * - Accessible inline SVGs (role="img", <title>, aria-labelledby).
 * - Honest N and provenance labels preserved from window.CALIBRATION_PARETO_LAB_DATA.
 * =========================================================================== */
(function () {
  "use strict";

  var DATA = window.CALIBRATION_PARETO_LAB_DATA;
  if (!DATA) {
    return;
  }

  var SVG_NS = "http://www.w3.org/2000/svg";
  var COL = {
    bg: "#07090e",
    panel: "#0e131c",
    panel2: "#131a25",
    grid: "#1b2638",
    axis: "#3b4e6d",
    fg: "#eef2f8",
    fg2: "#c2cbda",
    fg3: "#95a5bd",
    em: "#3ee0a8",
    cy: "#3ad6f2",
    am: "#f7b955",
    pu: "#b794ff",
    rd: "#ff7b89",
    or: "#fb923c",
    muted: "#5a6b84"
  };

  var STATE = {
    activeTab: "pareto-latency",
    costBudget: 1.5,
    p50Budget: 500,
    gapAlert: 0.1,
    tempScale: 1.0,
    ablationThresh: 0.7,
    modalityFilter: "all",
    safetyBudget: 120,
    rubricFilter: "ALL",
    driftFilter: "ALL"
  };

  function el(tag, attrs, text) {
    var node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (attrs[k] !== null && attrs[k] !== undefined) {
          node.setAttribute(k, String(attrs[k]));
        }
      });
    }
    if (text !== null && text !== undefined) {
      node.textContent = String(text);
    }
    return node;
  }

  function s(tag, attrs, text) {
    var node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (attrs[k] !== null && attrs[k] !== undefined) {
          node.setAttribute(k, String(attrs[k]));
        }
      });
    }
    if (text !== null && text !== undefined) {
      node.textContent = String(text);
    }
    return node;
  }

  function clear(node) {
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function makeSvg(id, w, h, titleText) {
    var titleId = id + "-title";
    var svg = s("svg", {
      viewBox: "0 0 " + w + " " + h,
      role: "img",
      "aria-labelledby": titleId
    });
    svg.appendChild(s("title", { id: titleId }, titleText));
    svg.appendChild(s("rect", { x: 0, y: 0, width: w, height: h, rx: 8, fill: COL.bg }));
    return svg;
  }

  function setText(id, val) {
    var node = document.getElementById(id);
    if (node) {
      node.textContent = String(val);
    }
  }

  function renderKpis(containerId, items) {
    var wrap = document.getElementById(containerId);
    if (!wrap) {
      return;
    }
    clear(wrap);
    items.forEach(function (item) {
      var box = el("div", { class: "cpl-kpi" });
      box.appendChild(el("span", { class: "cpl-kpi-label" }, item.label));
      var valCls = "cpl-kpi-val" + (item.tone ? " cpl-kpi-val--" + item.tone : "");
      box.appendChild(el("span", { class: valCls }, item.value));
      wrap.appendChild(box);
    });
  }

  function buildTable(container, title, caption, headers, rows, numericCols) {
    container.appendChild(el("h4", { class: "cpl-table-title" }, title));
    var table = el("table", { class: "cpl-table" });
    table.appendChild(el("caption", null, caption));
    var thead = el("thead");
    var htr = el("tr");
    headers.forEach(function (h, i) {
      var attrs = { scope: "col" };
      if (numericCols && numericCols.indexOf(i) !== -1) {
        attrs.class = "cpl-num";
      }
      htr.appendChild(el("th", attrs, h));
    });
    thead.appendChild(htr);
    table.appendChild(thead);
    var tbody = el("tbody");
    rows.forEach(function (r) {
      var tr = el("tr");
      r.forEach(function (cell, i) {
        if (i === 0) {
          tr.appendChild(el("th", { scope: "row" }, cell));
        } else {
          var tdAttrs = numericCols && numericCols.indexOf(i) !== -1 ? { class: "cpl-num" } : null;
          tr.appendChild(el("td", tdAttrs, cell));
        }
      });
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    container.appendChild(table);
  }

  function csvCell(v) {
    var str = v === null || v === undefined ? "" : String(v);
    if (/[",\n\r]/.test(str)) {
      return '"' + str.replace(/"/g, '""') + '"';
    }
    return str;
  }

  function downloadBlob(filename, content, mime) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = el("a", { href: url, download: filename });
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 1000);
  }

  function flashStatus(id, msg) {
    setText(id, msg);
    setTimeout(function () {
      var n = document.getElementById(id);
      if (n && n.textContent === msg) {
        n.textContent = "";
      }
    }, 3500);
  }

  function fmt(num, digits) {
    return Number(num).toFixed(digits === undefined ? 2 : digits);
  }

  /* =========================================================================
   * Tab Switching (ARIA tablist + keyboard arrows + Home/End)
   * ========================================================================= */
  var LAB_ORDER = ["pareto-latency", "calibration-rag", "prompt-lab", "rubric-drift"];

  function activateTab(tabId, focusTab) {
    if (LAB_ORDER.indexOf(tabId) === -1) {
      return;
    }
    STATE.activeTab = tabId;
    LAB_ORDER.forEach(function (id) {
      var btn = document.getElementById("tab-" + id);
      var panel = document.getElementById("panel-" + id);
      var selected = id === tabId;
      if (btn) {
        btn.setAttribute("aria-selected", selected ? "true" : "false");
        btn.setAttribute("tabindex", selected ? "0" : "-1");
        if (selected && focusTab) {
          btn.focus();
        }
      }
      if (panel) {
        if (selected) {
          panel.removeAttribute("hidden");
        } else {
          panel.setAttribute("hidden", "");
        }
      }
    });
  }

  function bindTabs() {
    LAB_ORDER.forEach(function (id, idx) {
      var btn = document.getElementById("tab-" + id);
      if (!btn) {
        return;
      }
      btn.addEventListener("click", function () {
        activateTab(id, false);
      });
      btn.addEventListener("keydown", function (ev) {
        var nextIdx = null;
        if (ev.key === "ArrowRight") {
          nextIdx = (idx + 1) % LAB_ORDER.length;
        } else if (ev.key === "ArrowLeft") {
          nextIdx = (idx - 1 + LAB_ORDER.length) % LAB_ORDER.length;
        } else if (ev.key === "Home") {
          nextIdx = 0;
        } else if (ev.key === "End") {
          nextIdx = LAB_ORDER.length - 1;
        }
        if (nextIdx !== null) {
          ev.preventDefault();
          activateTab(LAB_ORDER[nextIdx], true);
        }
      });
    });
  }

  /* =========================================================================
   * LAB 1: Pareto Frontiers & Latency Percentile Boxplots
   * ========================================================================= */
  function renderParetoCostChart() {
    var wrap = document.getElementById("pareto-cost-chart");
    clear(wrap);
    var src = DATA.csv_pareto_scatter_cost;
    var models = src.models;
    var budget = STATE.costBudget;

    var W = 540;
    var H = 310;
    var padL = 56;
    var padR = 24;
    var padT = 28;
    var padB = 48;
    var xMax = 3.2;
    var yMin = 50;
    var yMax = 95;
    function mapX(v) { return padL + (v / xMax) * (W - padL - padR); }
    function mapY(v) { return H - padB - ((v - yMin) / (yMax - yMin)) * (H - padT - padB); }

    var svg = makeSvg(
      "cpl-pareto-cost-svg",
      W,
      H,
      "Cost versus accuracy Pareto frontier scatter chart with interactive budget cutoff line"
    );

    // Grid
    [55, 65, 75, 85, 95].forEach(function (yv) {
      var gy = mapY(yv);
      svg.appendChild(s("line", { x1: padL, y1: gy, x2: W - padR, y2: gy, stroke: COL.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: padL - 8, y: gy + 4, fill: COL.fg3, "font-size": 11, "text-anchor": "end", "font-family": "monospace" }, yv + "%"));
    });
    [0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0].forEach(function (xv) {
      var gx = mapX(xv);
      svg.appendChild(s("line", { x1: gx, y1: padT, x2: gx, y2: H - padB, stroke: COL.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: gx, y: H - padB + 16, fill: COL.fg3, "font-size": 11, "text-anchor": "middle", "font-family": "monospace" }, "$" + fmt(xv, 1)));
    });

    // In-budget shaded band
    var bx = mapX(Math.min(budget, xMax));
    svg.appendChild(s("rect", {
      x: padL,
      y: padT,
      width: Math.max(0, bx - padL),
      height: H - padT - padB,
      fill: "rgba(62, 224, 168, 0.06)"
    }));

    // Axes
    svg.appendChild(s("line", { x1: padL, y1: H - padB, x2: W - padR, y2: H - padB, stroke: COL.axis, "stroke-width": 1.5 }));
    svg.appendChild(s("line", { x1: padL, y1: padT, x2: padL, y2: H - padB, stroke: COL.axis, "stroke-width": 1.5 }));
    svg.appendChild(s("text", { x: (padL + W - padR) / 2, y: H - 10, fill: COL.fg2, "font-size": 11, "text-anchor": "middle", "font-family": "monospace" }, "cost (USD per 1k tasks)"));
    svg.appendChild(s("text", { x: 16, y: (padT + H - padB) / 2, fill: COL.fg2, "font-size": 11, "text-anchor": "middle", "font-family": "monospace", transform: "rotate(-90 16 " + ((padT + H - padB) / 2) + ")" }, "accuracy (%)"));

    // Budget vertical line
    svg.appendChild(s("line", { x1: bx, y1: padT, x2: bx, y2: H - padB, stroke: COL.am, "stroke-width": 2, "stroke-dasharray": "6 4" }));
    var bLabelX = Math.min(Math.max(bx, padL + 38), W - padR - 42);
    svg.appendChild(s("text", { x: bLabelX, y: padT - 9, fill: COL.am, "font-size": 11, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, "budget $" + fmt(budget, 2)));

    // Frontier polyline
    var frontierModels = models.filter(function (m) { return m.on_frontier; }).sort(function (a, b) {
      return a.cost_usd_per_1k - b.cost_usd_per_1k;
    });
    var polyPts = frontierModels.map(function (m) {
      return mapX(m.cost_usd_per_1k).toFixed(1) + "," + mapY(m.accuracy_pct).toFixed(1);
    }).join(" ");
    svg.appendChild(s("polyline", { points: polyPts, fill: "none", stroke: COL.em, "stroke-width": 2.4, "stroke-linejoin": "round", "stroke-linecap": "round" }));

    // Marginal slope labels on segments
    src.frontier_segments.forEach(function (seg) {
      var a = models.find(function (m) { return m.model === seg.from; });
      var b = models.find(function (m) { return m.model === seg.to; });
      if (!a || !b) {
        return;
      }
      var mx = (mapX(a.cost_usd_per_1k) + mapX(b.cost_usd_per_1k)) / 2;
      var my = (mapY(a.accuracy_pct) + mapY(b.accuracy_pct)) / 2 - 10;
      if (seg.d_x >= 0.3) {
        svg.appendChild(s("text", { x: mx, y: my, fill: COL.em, "font-size": 10, "text-anchor": "middle", "font-family": "monospace" }, "$" + fmt(seg.x_per_accuracy_point, 3) + "/pt"));
      }
    });

    // Points
    var inBudgetFrontier = [];
    models.forEach(function (m) {
      var cx = mapX(m.cost_usd_per_1k);
      var cy = mapY(m.accuracy_pct);
      var inBudget = m.cost_usd_per_1k <= budget + 1e-9;
      if (m.on_frontier && inBudget) {
        inBudgetFrontier.push(m);
      }
      var fill = m.on_frontier ? (inBudget ? COL.em : COL.cy) : COL.rd;
      var r = m.on_frontier && inBudget ? 7.5 : 6;
      var g = s("g", { class: "cpl-pt-hit", tabindex: "0", role: "button", "aria-label": m.model + ": $" + fmt(m.cost_usd_per_1k, 2) + ", " + fmt(m.accuracy_pct, 1) + "% accuracy" });
      if (m.on_frontier && inBudget) {
        g.appendChild(s("circle", { cx: cx, cy: cy, r: 12, fill: "none", stroke: COL.em, "stroke-width": 1.4, opacity: "0.45" }));
      }
      g.appendChild(s("circle", { cx: cx, cy: cy, r: r, fill: fill, stroke: COL.bg, "stroke-width": 1.8 }));
      var labelY = m.model === "free-tier" ? cy + 19 : (m.model === "frontier-cheap" ? cy - 12 : (m.model === "dominated-slow" ? cy - 12 : cy - 11));
      var labelX = m.model === "free-tier" ? cx + 32 : (m.model === "dominated-slow" ? cx - 18 : cx);
      svg.appendChild(g);
      svg.appendChild(s("text", { x: labelX, y: labelY, fill: fill, "font-size": 10.5, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, m.model));

      function inspect() {
        setText(
          "pareto-cost-detail",
          m.model + " | cost=$" + fmt(m.cost_usd_per_1k, 2) + "/1k | accuracy=" + fmt(m.accuracy_pct, 1) + "% | " +
          (m.on_frontier ? "NON-DOMINATED FRONTIER" : "DOMINATED") + " | " +
          (inBudget ? "IN BUDGET (<=$" + fmt(budget, 2) + ")" : "OVER BUDGET (>$" + fmt(budget, 2) + ")")
        );
      }
      g.addEventListener("click", inspect);
      g.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          inspect();
        }
      });
    });

    wrap.appendChild(svg);

    var best = inBudgetFrontier.reduce(function (acc, cur) {
      return !acc || cur.accuracy_pct > acc.accuracy_pct ? cur : acc;
    }, null);
    renderKpis("pareto-cost-kpis", [
      { label: "Frontier in Budget", value: inBudgetFrontier.length + " / " + src.n_frontier, tone: inBudgetFrontier.length ? "em" : "rd" },
      { label: "Best In-Budget", value: best ? best.model : "none", tone: "cy" },
      { label: "Peak Accuracy", value: best ? fmt(best.accuracy_pct, 1) + "%" : "—", tone: "em" },
      { label: "Dominated Models", value: src.n_dominated + " / " + src.n_models, tone: "rd" }
    ]);
  }

  function renderLatencyBoxplot() {
    var wrap = document.getElementById("latency-box-chart");
    clear(wrap);
    var src = DATA.latency_percentile_boxplot;
    var cutoff = STATE.p50Budget;

    var W = 540;
    var H = 310;
    var padL = 94;
    var padR = 26;
    var padT = 34;
    var padB = 46;
    var xMax = 1000;
    function mapX(v) { return padL + (v / xMax) * (W - padL - padR); }

    var svg = makeSvg("cpl-latency-box-svg", W, H, "Horizontal latency percentile boxplot showing p10 to p90 whiskers, IQR box, and p50 SLA cutoff");

    [0, 200, 400, 600, 800, 1000].forEach(function (xv) {
      var gx = mapX(xv);
      svg.appendChild(s("line", { x1: gx, y1: padT, x2: gx, y2: H - padB, stroke: COL.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: gx, y: H - padB + 16, fill: COL.fg3, "font-size": 11, "text-anchor": "middle", "font-family": "monospace" }, xv + "ms"));
    });
    svg.appendChild(s("line", { x1: padL, y1: H - padB, x2: W - padR, y2: H - padB, stroke: COL.axis, "stroke-width": 1.5 }));
    svg.appendChild(s("text", { x: (padL + W - padR) / 2, y: H - 10, fill: COL.fg2, "font-size": 11, "text-anchor": "middle", "font-family": "monospace" }, "latency (ms) — p10 whisker · p25–p75 IQR · p50 median · p90 whisker"));

    var cxCut = mapX(cutoff);
    svg.appendChild(s("line", { x1: cxCut, y1: padT, x2: cxCut, y2: H - padB, stroke: COL.am, "stroke-width": 2, "stroke-dasharray": "6 4" }));
    svg.appendChild(s("text", { x: Math.min(Math.max(cxCut, padL + 42), W - padR - 42), y: padT - 10, fill: COL.am, "font-size": 11, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, "SLA p50 <= " + cutoff + "ms"));

    var rowStep = (H - padT - padB) / src.runs.length;
    var passCount = 0;
    src.runs.forEach(function (run, i) {
      var p = run.percentiles;
      var pass = p.p50 <= cutoff;
      if (pass) {
        passCount += 1;
      }
      var col = pass ? COL.em : COL.rd;
      var cy = padT + rowStep * i + rowStep / 2;

      svg.appendChild(s("text", { x: padL - 10, y: cy + 4, fill: COL.fg, "font-size": 12, "font-weight": "700", "text-anchor": "end", "font-family": "monospace" }, run.id));

      var g = s("g", { class: "cpl-pt-hit", tabindex: "0", role: "button", "aria-label": run.id + ": p50 " + p.p50 + "ms, p90 " + p.p90 + "ms" });
      // Whisker line
      g.appendChild(s("line", { x1: mapX(p.p10), y1: cy, x2: mapX(p.p90), y2: cy, stroke: col, "stroke-width": 2.2 }));
      g.appendChild(s("line", { x1: mapX(p.p10), y1: cy - 10, x2: mapX(p.p10), y2: cy + 10, stroke: col, "stroke-width": 2 }));
      g.appendChild(s("line", { x1: mapX(p.p90), y1: cy - 10, x2: mapX(p.p90), y2: cy + 10, stroke: col, "stroke-width": 2 }));
      // IQR box
      g.appendChild(s("rect", {
        x: mapX(p.p25),
        y: cy - 16,
        width: Math.max(2, mapX(p.p75) - mapX(p.p25)),
        height: 32,
        rx: 5,
        fill: pass ? "rgba(62, 224, 168, 0.22)" : "rgba(255, 123, 137, 0.22)",
        stroke: col,
        "stroke-width": 2
      }));
      // p50 median bar
      g.appendChild(s("line", { x1: mapX(p.p50), y1: cy - 19, x2: mapX(p.p50), y2: cy + 19, stroke: COL.fg, "stroke-width": 3 }));
      svg.appendChild(g);
      svg.appendChild(s("text", { x: mapX(p.p50), y: cy - 24, fill: col, "font-size": 10.5, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, "p50 " + p.p50 + "ms"));

      function inspect() {
        setText(
          "latency-box-detail",
          run.id + " | p10=" + p.p10 + "ms · p25=" + p.p25 + "ms · p50=" + p.p50 + "ms · p75=" + p.p75 + "ms · p90=" + p.p90 + "ms | " +
          (pass ? "PASS (p50 <= " + cutoff + "ms)" : "BREACH (p50 > " + cutoff + "ms)")
        );
      }
      g.addEventListener("click", inspect);
      g.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          inspect();
        }
      });
    });

    wrap.appendChild(svg);
    renderKpis("latency-box-kpis", [
      { label: "Runs Passing SLA", value: passCount + " / " + src.census.n_runs, tone: passCount === src.census.n_runs ? "em" : "am" },
      { label: "Fastest Run", value: src.fastest_run.id, tone: "cy" },
      { label: "Fastest p50", value: src.fastest_run.p50 + " ms", tone: "em" },
      { label: "Committed Max p50", value: src.thresholds.max_p50 + " ms", tone: "fg" }
    ]);
  }

  function renderParetoLatChart() {
    var wrap = document.getElementById("pareto-lat-chart");
    clear(wrap);
    var src = DATA.csv_pareto_scatter;
    var W = 540;
    var H = 260;
    var padL = 54;
    var padR = 24;
    var padT = 22;
    var padB = 42;
    function mapX(v) { return padL + (v / 440) * (W - padL - padR); }
    function mapY(v) { return H - padB - ((v - 55) / 42) * (H - padT - padB); }
    var svg = makeSvg("cpl-pareto-lat-svg", W, H, "Latency versus accuracy Pareto scatter plot for six synthetic models");

    [60, 70, 80, 90].forEach(function (yv) {
      var gy = mapY(yv);
      svg.appendChild(s("line", { x1: padL, y1: gy, x2: W - padR, y2: gy, stroke: COL.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: padL - 8, y: gy + 4, fill: COL.fg3, "font-size": 10.5, "text-anchor": "end", "font-family": "monospace" }, yv + "%"));
    });
    [0, 100, 200, 300, 400].forEach(function (xv) {
      var gx = mapX(xv);
      svg.appendChild(s("line", { x1: gx, y1: padT, x2: gx, y2: H - padB, stroke: COL.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: gx, y: H - padB + 15, fill: COL.fg3, "font-size": 10.5, "text-anchor": "middle", "font-family": "monospace" }, xv + "ms"));
    });
    svg.appendChild(s("line", { x1: padL, y1: H - padB, x2: W - padR, y2: H - padB, stroke: COL.axis, "stroke-width": 1.4 }));
    svg.appendChild(s("line", { x1: padL, y1: padT, x2: padL, y2: H - padB, stroke: COL.axis, "stroke-width": 1.4 }));

    var fpts = src.models.filter(function (m) { return m.on_frontier; }).sort(function (a, b) {
      return a.latency_ms - b.latency_ms;
    }).map(function (m) { return mapX(m.latency_ms).toFixed(1) + "," + mapY(m.accuracy_pct).toFixed(1); }).join(" ");
    svg.appendChild(s("polyline", { points: fpts, fill: "none", stroke: COL.em, "stroke-width": 2.2 }));

    src.models.forEach(function (m) {
      var cx = mapX(m.latency_ms);
      var cy = mapY(m.accuracy_pct);
      var col = m.on_frontier ? COL.em : COL.rd;
      svg.appendChild(s("circle", { cx: cx, cy: cy, r: m.on_frontier ? 7 : 5.5, fill: col, stroke: COL.bg, "stroke-width": 1.5 }));
      var txt = m.model === "alpha" ? "alpha / epsilon (tie)" : (m.model === "epsilon" ? "" : m.model);
      if (txt) {
        svg.appendChild(s("text", { x: cx + (m.model === "alpha" ? 42 : 0), y: cy - 11, fill: col, "font-size": 10, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, txt));
      }
    });

    wrap.appendChild(svg);
    renderKpis("pareto-lat-kpis", [
      { label: "Frontier Models", value: src.n_frontier + " / " + src.n_models, tone: "em" },
      { label: "Dominated", value: src.n_dominated + " / " + src.n_models, tone: "rd" },
      { label: "Tied Optimal", value: "alpha, epsilon", tone: "cy" }
    ]);
  }

  function renderActionParetoChart() {
    var wrap = document.getElementById("action-pareto-chart");
    clear(wrap);
    var src = DATA.action_cost_pareto_card;
    var W = 540;
    var H = 260;
    var padL = 54;
    var padR = 26;
    var padT = 22;
    var padB = 42;
    function mapX(v) { return padL + ((v - 1.3) / 3.4) * (W - padL - padR); }
    function mapY(v) { return H - padB - ((v - 0.55) / 0.52) * (H - padT - padB); }
    var svg = makeSvg("cpl-action-pareto-svg", W, H, "Action-cost versus task success-rate Pareto frontier across four CUA configs");

    [0.6, 0.7, 0.8, 0.9, 1.0].forEach(function (yv) {
      var gy = mapY(yv);
      svg.appendChild(s("line", { x1: padL, y1: gy, x2: W - padR, y2: gy, stroke: COL.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: padL - 8, y: gy + 4, fill: COL.fg3, "font-size": 10.5, "text-anchor": "end", "font-family": "monospace" }, Math.round(yv * 100) + "%"));
    });
    [1.5, 2.5, 3.5, 4.5].forEach(function (xv) {
      var gx = mapX(xv);
      svg.appendChild(s("line", { x1: gx, y1: padT, x2: gx, y2: H - padB, stroke: COL.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: gx, y: H - padB + 15, fill: COL.fg3, "font-size": 10.5, "text-anchor": "middle", "font-family": "monospace" }, fmt(xv, 1) + " steps"));
    });
    svg.appendChild(s("line", { x1: padL, y1: H - padB, x2: W - padR, y2: H - padB, stroke: COL.axis, "stroke-width": 1.4 }));
    svg.appendChild(s("line", { x1: padL, y1: padT, x2: padL, y2: H - padB, stroke: COL.axis, "stroke-width": 1.4 }));

    var fpts = src.configs.filter(function (c) { return c.on_frontier; }).sort(function (a, b) {
      return a.cost - b.cost;
    }).map(function (c) { return mapX(c.cost).toFixed(1) + "," + mapY(c.rate).toFixed(1); }).join(" ");
    svg.appendChild(s("polyline", { points: fpts, fill: "none", stroke: COL.em, "stroke-width": 2.4 }));

    src.configs.forEach(function (c) {
      var cx = mapX(c.cost);
      var cy = mapY(c.rate);
      var col = c.on_frontier ? COL.em : COL.rd;
      svg.appendChild(s("circle", { cx: cx, cy: cy, r: c.on_frontier ? 7.5 : 6, fill: col, stroke: COL.bg, "stroke-width": 1.6 }));
      svg.appendChild(s("text", { x: cx, y: cy + (c.config === "plan-first" ? 19 : -11), fill: col, "font-size": 10.5, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, c.config + " (" + c.steps_total + " st)"));
    });

    wrap.appendChild(svg);
    renderKpis("action-pareto-kpis", [
      { label: "Total Tasks", value: "N = " + src.census.tasks, tone: "cy" },
      { label: "Frontier Configs", value: src.census.frontier + " / " + src.census.configs, tone: "em" },
      { label: "Dominated", value: src.census.dominated + " / " + src.census.configs, tone: "rd" },
      { label: "Verdict", value: src.verdict, tone: "rd" }
    ]);
  }

  function renderParetoTables() {
    var wrap = document.getElementById("pareto-tables");
    clear(wrap);
    buildTable(
      wrap,
      "Cost vs. Accuracy Models (runs/csv-pareto-scatter-cost/summary.json)",
      "Synthetic cost vs accuracy Pareto dataset, N = 6 models",
      ["Model", "Cost USD/1k", "Accuracy %", "Frontier"],
      DATA.csv_pareto_scatter_cost.models.map(function (m) {
        return [m.model, "$" + fmt(m.cost_usd_per_1k, 2), fmt(m.accuracy_pct, 1) + "%", m.on_frontier ? "YES" : "NO (dominated)"];
      }),
      [1, 2]
    );
    buildTable(
      wrap,
      "Action-Cost Configs (runs/action-cost-pareto-card/result.json)",
      "Synthetic CUA action-cost vs success rate, N = 24 tasks across 4 configs",
      ["Config", "Avg Cost", "Success Rate", "Total Steps", "Dominated By"],
      DATA.action_cost_pareto_card.configs.map(function (c) {
        return [c.config, fmt(c.cost, 3), fmt(c.rate * 100, 1) + "%", c.steps_total, c.dominated_by.length ? c.dominated_by.join(", ") : "— (frontier)"];
      }),
      [1, 2, 3]
    );
    buildTable(
      wrap,
      "Latency vs. Accuracy Models (runs/csv-pareto-scatter/summary.json)",
      "Synthetic latency vs accuracy Pareto dataset, N = 6 models",
      ["Model", "Latency (ms)", "Accuracy %", "Frontier"],
      DATA.csv_pareto_scatter.models.map(function (m) {
        return [m.model, fmt(m.latency_ms, 0), fmt(m.accuracy_pct, 1) + "%", m.on_frontier ? "YES" : "NO"];
      }),
      [1, 2]
    );
    buildTable(
      wrap,
      "Latency Percentile Runs (runs/latency-percentile-boxplot/result.json)",
      "Latency percentiles in ms, N = 3 runs, max_p50 = 500 ms",
      ["Run", "p10", "p25", "p50", "p75", "p90"],
      DATA.latency_percentile_boxplot.runs.map(function (r) {
        var p = r.percentiles;
        return [r.id, p.p10, p.p25, p.p50, p.p75, p.p90];
      }),
      [1, 2, 3, 4, 5]
    );
  }

  /* =========================================================================
   * LAB 2: ECE/MCE Reliability Calibration Curve & RAG Chunk-Curve Visual-QA
   * ========================================================================= */
  function logit(p) {
    var clamped = Math.min(Math.max(p, 1e-4), 1 - 1e-4);
    return Math.log(clamped / (1 - clamped));
  }

  function sigmoid(x) {
    return 1 / (1 + Math.exp(-x));
  }

  function renderReliabilityCharts() {
    var src = DATA.csv_reliability_curve;
    var bins = src.bins;
    var alertT = STATE.gapAlert;
    var temp = STATE.tempScale;

    var wrap = document.getElementById("reliability-curve-chart");
    clear(wrap);
    var W = 540;
    var H = 310;
    var padL = 56;
    var padR = 24;
    var padT = 26;
    var padB = 46;
    function mapX(v) { return padL + v * (W - padL - padR); }
    function mapY(v) { return H - padB - v * (H - padT - padB); }

    var svg = makeSvg("cpl-rel-curve-svg", W, H, "Reliability calibration curve plotting observed accuracy against mean confidence across 10 bins");
    [0, 0.2, 0.4, 0.6, 0.8, 1.0].forEach(function (v) {
      var gx = mapX(v);
      var gy = mapY(v);
      svg.appendChild(s("line", { x1: padL, y1: gy, x2: W - padR, y2: gy, stroke: COL.grid, "stroke-width": 1 }));
      svg.appendChild(s("line", { x1: gx, y1: padT, x2: gx, y2: H - padB, stroke: COL.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: padL - 8, y: gy + 4, fill: COL.fg3, "font-size": 10.5, "text-anchor": "end", "font-family": "monospace" }, fmt(v, 1)));
      svg.appendChild(s("text", { x: gx, y: H - padB + 16, fill: COL.fg3, "font-size": 10.5, "text-anchor": "middle", "font-family": "monospace" }, fmt(v, 1)));
    });
    svg.appendChild(s("line", { x1: padL, y1: H - padB, x2: W - padR, y2: H - padB, stroke: COL.axis, "stroke-width": 1.4 }));
    svg.appendChild(s("line", { x1: padL, y1: padT, x2: padL, y2: H - padB, stroke: COL.axis, "stroke-width": 1.4 }));
    svg.appendChild(s("text", { x: (padL + W - padR) / 2, y: H - 10, fill: COL.fg2, "font-size": 11, "text-anchor": "middle", "font-family": "monospace" }, "mean confidence"));
    svg.appendChild(s("text", { x: 16, y: (padT + H - padB) / 2, fill: COL.fg2, "font-size": 11, "text-anchor": "middle", "font-family": "monospace", transform: "rotate(-90 16 " + ((padT + H - padB) / 2) + ")" }, "observed accuracy"));

    // Perfect calibration diagonal
    svg.appendChild(s("line", { x1: mapX(0), y1: mapY(0), x2: mapX(1), y2: mapY(1), stroke: COL.muted, "stroke-width": 1.6, "stroke-dasharray": "5 5" }));

    // Gap bars
    bins.forEach(function (b) {
      var x = mapX(b.mean_confidence);
      var yDiag = mapY(b.mean_confidence);
      var yObs = mapY(b.observed_accuracy);
      var flagged = Math.abs(b.gap) >= alertT - 1e-9;
      svg.appendChild(s("line", { x1: x, y1: yDiag, x2: x, y2: yObs, stroke: flagged ? COL.rd : "rgba(255, 123, 137, 0.45)", "stroke-width": flagged ? 4.5 : 3 }));
    });

    // Committed polyline
    var obsPts = bins.map(function (b) {
      return mapX(b.mean_confidence).toFixed(1) + "," + mapY(b.observed_accuracy).toFixed(1);
    }).join(" ");
    svg.appendChild(s("polyline", { points: obsPts, fill: "none", stroke: COL.cy, "stroke-width": 2.4 }));

    // Optional simulated T-scaled overlay
    var simEce = 0;
    var simMce = 0;
    bins.forEach(function (b) {
      var adjConf = sigmoid(logit(b.mean_confidence) / temp);
      var g = Math.abs(b.observed_accuracy - adjConf);
      simEce += b.weight * g;
      if (g > simMce) {
        simMce = g;
      }
    });
    if (Math.abs(temp - 1.0) > 1e-4) {
      var simPts = bins.map(function (b) {
        var adjConf = sigmoid(logit(b.mean_confidence) / temp);
        return mapX(adjConf).toFixed(1) + "," + mapY(b.observed_accuracy).toFixed(1);
      }).join(" ");
      svg.appendChild(s("polyline", { points: simPts, fill: "none", stroke: COL.pu, "stroke-width": 2.2, "stroke-dasharray": "6 4" }));
    }

    var flaggedBins = 0;
    var flaggedSamples = 0;
    bins.forEach(function (b) {
      var flagged = Math.abs(b.gap) >= alertT - 1e-9;
      if (flagged) {
        flaggedBins += 1;
        flaggedSamples += b.n_samples;
      }
      var cx = mapX(b.mean_confidence);
      var cy = mapY(b.observed_accuracy);
      var g = s("g", { class: "cpl-pt-hit", tabindex: "0", role: "button", "aria-label": b.bin + ": conf " + b.mean_confidence + ", acc " + b.observed_accuracy + ", gap " + b.gap });
      g.appendChild(s("circle", { cx: cx, cy: cy, r: flagged ? 6.5 : 5, fill: flagged ? COL.am : COL.cy, stroke: COL.bg, "stroke-width": 1.6 }));
      svg.appendChild(g);

      function inspect() {
        var eceContrib = Math.abs(b.gap) * b.weight;
        setText(
          "reliability-detail",
          b.bin + " | n=" + b.n_samples + " (weight " + fmt(b.weight * 100, 1) + "%) | conf=" + fmt(b.mean_confidence, 2) +
          " | acc=" + fmt(b.observed_accuracy, 2) + " | gap=" + fmt(b.gap, 2) + " (" + b.direction + ") | ECE contribution=" + fmt(eceContrib, 5)
        );
      }
      g.addEventListener("click", inspect);
      g.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          inspect();
        }
      });
    });

    wrap.appendChild(svg);

    var kpis = [
      { label: "Committed ECE", value: fmt(src.ece, 4), tone: "am" },
      { label: "Committed MCE", value: fmt(src.mce, 3), tone: "rd" },
      { label: "Flagged Bins", value: flaggedBins + " / " + src.n_bins, tone: flaggedBins ? "am" : "em" },
      { label: "Flagged Samples", value: flaggedSamples + " / " + src.n_samples, tone: "cy" }
    ];
    if (Math.abs(temp - 1.0) > 1e-4) {
      kpis.push({ label: "Sim ECE (T=" + fmt(temp, 2) + ")", value: fmt(simEce, 4), tone: "pu" });
    }
    renderKpis("reliability-kpis", kpis);

    // Gap bar chart
    var gWrap = document.getElementById("reliability-gap-chart");
    clear(gWrap);
    var gSvg = makeSvg("cpl-rel-gap-svg", W, H, "Per-bin signed calibration gap chart showing overconfidence across all 10 bins");
    var gpL = 62;
    var gpR = 20;
    var gpT = 26;
    var gpB = 56;
    var barW = (W - gpL - gpR) / bins.length;
    function mapGapY(v) { return gpT + (Math.abs(v) / 0.21) * (H - gpT - gpB); }

    [0, -0.05, -0.1, -0.15, -0.2].forEach(function (v) {
      var gy = mapGapY(v);
      gSvg.appendChild(s("line", { x1: gpL, y1: gy, x2: W - gpR, y2: gy, stroke: v === 0 ? COL.axis : COL.grid, "stroke-width": v === 0 ? 1.5 : 1 }));
      gSvg.appendChild(s("text", { x: gpL - 8, y: gy + 4, fill: COL.fg3, "font-size": 10.5, "text-anchor": "end", "font-family": "monospace" }, fmt(v, 2)));
    });
    // Alert threshold line
    var ay = mapGapY(-alertT);
    gSvg.appendChild(s("line", { x1: gpL, y1: ay, x2: W - gpR, y2: ay, stroke: COL.am, "stroke-width": 1.8, "stroke-dasharray": "5 4" }));
    gSvg.appendChild(s("text", { x: W - gpR - 4, y: ay - 5, fill: COL.am, "font-size": 10, "font-weight": "700", "text-anchor": "end", "font-family": "monospace" }, "alert -" + fmt(alertT, 2)));

    bins.forEach(function (b, i) {
      var flagged = Math.abs(b.gap) >= alertT - 1e-9;
      var bx = gpL + i * barW + 5;
      var bh = Math.max(2, mapGapY(b.gap) - gpT);
      gSvg.appendChild(s("rect", { x: bx, y: gpT, width: Math.max(6, barW - 10), height: bh, rx: 3, fill: flagged ? COL.rd : COL.cy, opacity: flagged ? "0.9" : "0.7" }));
      gSvg.appendChild(s("text", { x: bx + (barW - 10) / 2, y: gpT + bh + 13, fill: COL.fg2, "font-size": 9.5, "text-anchor": "middle", "font-family": "monospace" }, fmt(b.gap, 2)));
      gSvg.appendChild(s("text", { x: bx + (barW - 10) / 2, y: H - gpB + 15, fill: COL.fg3, "font-size": 9, "text-anchor": "middle", "font-family": "monospace" }, b.bin.slice(1)));
      gSvg.appendChild(s("text", { x: bx + (barW - 10) / 2, y: H - gpB + 29, fill: COL.fg3, "font-size": 8.5, "text-anchor": "middle", "font-family": "monospace" }, "n=" + b.n_samples));
    });
    gWrap.appendChild(gSvg);

    renderKpis("reliability-gap-kpis", [
      { label: "Mean Confidence", value: fmt(src.weighted_mean_confidence, 4), tone: "cy" },
      { label: "Mean Observed Acc", value: fmt(src.weighted_observed_accuracy, 4), tone: "em" },
      { label: "Peak Gap Bin", value: src.max_abs_gap_bin, tone: "rd" },
      { label: "Total Samples", value: "N = " + src.n_samples, tone: "fg" }
    ]);
  }

  function renderRagQaCharts() {
    var src = DATA.visual_qa_rag_chunk_curve;
    var pp = src.summary.per_page;
    var res = src.report.results;

    var mWrap = document.getElementById("rag-qa-matrix-chart");
    clear(mWrap);
    var W = 520;
    var H = 190;
    var svg = makeSvg("cpl-rag-qa-matrix-svg", W, H, "RAG chunk-curve Visual-QA desktop and mobile pass-fail matrix");
    svg.appendChild(s("text", { x: 18, y: 26, fill: COL.fg, "font-size": 13, "font-weight": "700", "font-family": "monospace" }, "Visual-QA Audit (mm2.visual_qa/1) — 2 cells"));
    Object.keys(pp).forEach(function (cell, i) {
      var info = pp[cell];
      var rInfo = res[cell];
      var y = 44 + i * 64;
      svg.appendChild(s("rect", { x: 18, y: y, width: W - 36, height: 52, rx: 9, fill: "rgba(62, 224, 168, 0.14)", stroke: COL.em, "stroke-width": 1.6 }));
      svg.appendChild(s("text", { x: 34, y: y + 22, fill: COL.fg, "font-size": 13, "font-weight": "700", "font-family": "monospace" }, cell + " (" + rInfo.viewport_width + "px)"));
      svg.appendChild(s("text", { x: 34, y: y + 40, fill: COL.em, "font-size": 11, "font-family": "monospace" }, "defects=0 · overflow=" + String(info.page_overflow) + " · console_err=" + info.console_errors + " · scrollable_info=" + info.scrollable_info));
    });
    mWrap.appendChild(svg);

    var sWrap = document.getElementById("rag-qa-scroll-chart");
    clear(sWrap);
    var mobScroll = res["mobile:index.html"].scrollable;
    var sSvg = makeSvg("cpl-rag-qa-scroll-svg", W, H, "Mobile 390px scrollable table elements contained in DIV.tablewrap");
    sSvg.appendChild(s("text", { x: 18, y: 26, fill: COL.fg, "font-size": 13, "font-weight": "700", "font-family": "monospace" }, "Mobile 390px contained overflow (DIV.tablewrap)"));
    mobScroll.forEach(function (item, idx) {
      var y = 44 + idx * 22;
      var bw = Math.min(280, (item.right / 560) * 280);
      sSvg.appendChild(s("text", { x: 18, y: y + 13, fill: COL.fg2, "font-size": 11, "font-family": "monospace" }, item.tag));
      sSvg.appendChild(s("rect", { x: 96, y: y + 2, width: bw, height: 14, rx: 3, fill: COL.pu, opacity: "0.8" }));
      sSvg.appendChild(s("text", { x: 104 + bw, y: y + 13, fill: COL.fg3, "font-size": 10.5, "font-family": "monospace" }, "right=" + item.right + "px (" + item.ctx + ")"));
    });
    sWrap.appendChild(sSvg);

    var totals = src.summary.totals;
    renderKpis("rag-qa-kpis", [
      { label: "Audit Verdict", value: src.summary.clean ? "CLEAN" : "DEFECTS", tone: src.summary.clean ? "em" : "rd" },
      { label: "Console Errors", value: totals.console_errors, tone: "em" },
      { label: "Page Overflow", value: totals.page_overflow, tone: "em" },
      { label: "Contrast Defects", value: totals.contrast, tone: "em" },
      { label: "Mobile Scroll Info", value: pp["mobile:index.html"].scrollable_info + " tags", tone: "pu" }
    ]);
  }

  function renderCalTables() {
    var wrap = document.getElementById("cal-tables");
    clear(wrap);
    buildTable(
      wrap,
      "ECE/MCE Reliability Bins (runs/csv-reliability-curve/results.json)",
      "Ten confidence bins totaling N = 925 samples, ECE = 0.116595, MCE = 0.18",
      ["Bin", "Mean Conf", "Observed Acc", "Samples", "Weight", "Gap", "Direction"],
      DATA.csv_reliability_curve.bins.map(function (b) {
        return [b.bin, fmt(b.mean_confidence, 2), fmt(b.observed_accuracy, 2), b.n_samples, fmt(b.weight, 4), fmt(b.gap, 2), b.direction];
      }),
      [1, 2, 3, 4, 5]
    );
    var pp = DATA.visual_qa_rag_chunk_curve.summary.per_page;
    buildTable(
      wrap,
      "RAG Chunk-Curve Visual-QA Audit (runs/visual-qa-rag-chunk-curve/results.json)",
      "Deterministic unseeded Playwright site-audit cells (mm2.visual_qa/1)",
      ["Cell", "Console Err", "Contrast", "Overflow", "Req Fail", "Uncontained", "Scroll Info"],
      Object.keys(pp).map(function (k) {
        var x = pp[k];
        return [k, x.console_errors, x.contrast, String(x.page_overflow), x.request_failures, x.uncontained, x.scrollable_info];
      }),
      [1, 2, 4, 5, 6]
    );
  }

  /* =========================================================================
   * LAB 3: Prompt Ablation Matrix, Complexity Coverage & Pack Exporter
   * ========================================================================= */
  function scoreColor(val) {
    if (val >= 0.85) { return "rgba(62, 224, 168, 0.72)"; }
    if (val >= 0.75) { return "rgba(58, 214, 242, 0.58)"; }
    if (val >= 0.65) { return "rgba(247, 185, 85, 0.52)"; }
    return "rgba(255, 123, 137, 0.52)";
  }

  function renderAblationHeatmap() {
    var wrap = document.getElementById("ablation-heatmap-chart");
    clear(wrap);
    var src = DATA.prompt_ablation_matrix;
    var thresh = STATE.ablationThresh;
    var variants = Object.keys(src.variant_means);
    var cats = Object.keys(src.category_means);

    var W = 520;
    var H = 260;
    var padL = 104;
    var padT = 46;
    var cellW = 104;
    var cellH = 54;
    var svg = makeSvg("cpl-ablation-svg", W, H, "Prompt ablation heatmap comparing variants across code, math, and SQL categories");

    cats.forEach(function (c, ci) {
      svg.appendChild(s("text", { x: padL + ci * cellW + cellW / 2, y: padT - 12, fill: COL.fg2, "font-size": 12, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, c));
    });
    svg.appendChild(s("text", { x: padL + cats.length * cellW + 46, y: padT - 12, fill: COL.cy, "font-size": 11, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, "mean"));

    var passCount = 0;
    variants.forEach(function (v, vi) {
      var y = padT + vi * cellH;
      svg.appendChild(s("text", { x: padL - 10, y: y + cellH / 2 + 4, fill: COL.fg, "font-size": 12, "font-weight": "700", "text-anchor": "end", "font-family": "monospace" }, v));
      cats.forEach(function (c, ci) {
        var cell = src.cells.find(function (x) { return x.variant === v && x.category === c; });
        var score = cell ? cell.score : 0;
        var pass = score >= thresh - 1e-9;
        if (pass) {
          passCount += 1;
        }
        var x = padL + ci * cellW;
        var g = s("g", { class: "cpl-pt-hit", tabindex: "0", role: "button", "aria-label": v + " x " + c + ": " + fmt(score, 2) });
        g.appendChild(s("rect", { x: x + 4, y: y + 4, width: cellW - 8, height: cellH - 8, rx: 7, fill: scoreColor(score), stroke: pass ? COL.em : COL.rd, "stroke-width": pass ? 2.2 : 1.6 }));
        g.appendChild(s("text", { x: x + cellW / 2, y: y + cellH / 2 + 5, fill: COL.fg, "font-size": 14, "font-weight": "800", "text-anchor": "middle", "font-family": "monospace" }, fmt(score, 2)));
        svg.appendChild(g);
        function inspect() {
          setText("ablation-detail", v + " × " + c + " | score=" + fmt(score, 2) + " | target=" + fmt(thresh, 2) + " | delta=" + (score - thresh >= 0 ? "+" : "") + fmt(score - thresh, 2) + " | " + (pass ? "MEETS TARGET" : "BELOW TARGET"));
        }
        g.addEventListener("click", inspect);
        g.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            inspect();
          }
        });
      });
      svg.appendChild(s("text", { x: padL + cats.length * cellW + 46, y: y + cellH / 2 + 5, fill: v === src.best_variant ? COL.em : COL.fg2, "font-size": 12.5, "font-weight": "800", "text-anchor": "middle", "font-family": "monospace" }, fmt(src.variant_means[v], 3)));
    });

    // Category means footer
    svg.appendChild(s("text", { x: padL - 10, y: padT + variants.length * cellH + 22, fill: COL.cy, "font-size": 11, "font-weight": "700", "text-anchor": "end", "font-family": "monospace" }, "cat mean"));
    cats.forEach(function (c, ci) {
      svg.appendChild(s("text", { x: padL + ci * cellW + cellW / 2, y: padT + variants.length * cellH + 22, fill: COL.cy, "font-size": 11.5, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, fmt(src.category_means[c], 3)));
    });
    svg.appendChild(s("text", { x: padL + cats.length * cellW + 46, y: padT + variants.length * cellH + 22, fill: COL.fg, "font-size": 11.5, "font-weight": "800", "text-anchor": "middle", "font-family": "monospace" }, fmt(src.grand_mean, 3)));

    wrap.appendChild(svg);
    renderKpis("ablation-kpis", [
      { label: "Cells >= Target", value: passCount + " / " + src.census.n_cells, tone: passCount >= 6 ? "em" : "am" },
      { label: "Best Variant", value: src.best_variant, tone: "em" },
      { label: "Best Mean", value: fmt(src.best_variant_mean, 2), tone: "cy" },
      { label: "Grand Mean", value: fmt(src.grand_mean, 4), tone: "fg" }
    ]);
  }

  function renderComplexityHeatmap() {
    var wrap = document.getElementById("complexity-heatmap-chart");
    clear(wrap);
    var src = DATA.prompt_complexity_buckets;
    var rowKeys = ["1-3", "4-8", "9+"];
    var colKeys = ["0-1", "2-4", "5+"];
    var W = 520;
    var H = 260;
    var padL = 104;
    var padT = 46;
    var cellW = 104;
    var cellH = 54;
    var svg = makeSvg("cpl-complexity-svg", W, H, "Prompt complexity coverage heatmap over step bands and constraint bands");

    colKeys.forEach(function (ck, ci) {
      svg.appendChild(s("text", { x: padL + ci * cellW + cellW / 2, y: padT - 12, fill: COL.fg2, "font-size": 12, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, ck + " cstr"));
    });
    svg.appendChild(s("text", { x: padL + colKeys.length * cellW + 46, y: padT - 12, fill: COL.cy, "font-size": 11, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, "row"));

    rowKeys.forEach(function (rk, ri) {
      var y = padT + ri * cellH;
      svg.appendChild(s("text", { x: padL - 10, y: y + cellH / 2 + 4, fill: COL.fg, "font-size": 12, "font-weight": "700", "text-anchor": "end", "font-family": "monospace" }, rk + " steps"));
      colKeys.forEach(function (ck, ci) {
        var val = src.matrix[rk][ck];
        var alpha = (0.18 + (val / 11) * 0.65).toFixed(2);
        var x = padL + ci * cellW;
        svg.appendChild(s("rect", { x: x + 4, y: y + 4, width: cellW - 8, height: cellH - 8, rx: 7, fill: "rgba(58, 214, 242, " + alpha + ")", stroke: COL.cy, "stroke-width": 1.3 }));
        svg.appendChild(s("text", { x: x + cellW / 2, y: y + cellH / 2 + 5, fill: COL.fg, "font-size": 15, "font-weight": "800", "text-anchor": "middle", "font-family": "monospace" }, String(val)));
      });
      svg.appendChild(s("text", { x: padL + colKeys.length * cellW + 46, y: y + cellH / 2 + 5, fill: COL.fg2, "font-size": 12.5, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, String(src.row_totals[rk])));
    });
    svg.appendChild(s("text", { x: padL - 10, y: padT + rowKeys.length * cellH + 22, fill: COL.cy, "font-size": 11, "font-weight": "700", "text-anchor": "end", "font-family": "monospace" }, "col total"));
    colKeys.forEach(function (ck, ci) {
      svg.appendChild(s("text", { x: padL + ci * cellW + cellW / 2, y: padT + rowKeys.length * cellH + 22, fill: COL.cy, "font-size": 12, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, String(src.col_totals[ck])));
    });
    svg.appendChild(s("text", { x: padL + colKeys.length * cellW + 46, y: padT + rowKeys.length * cellH + 22, fill: COL.em, "font-size": 12, "font-weight": "800", "text-anchor": "middle", "font-family": "monospace" }, "N=" + src.grand_total));

    wrap.appendChild(svg);
    renderKpis("complexity-kpis", [
      { label: "Coverage", value: fmt(src.coverage_pct, 1) + "%", tone: "em" },
      { label: "Covered Cells", value: src.covered_cells + " / " + src.total_cells, tone: "cy" },
      { label: "Top Task Score", value: src.top[0].name + " (" + src.top[0].score + ")", tone: "am" },
      { label: "Total Tasks", value: "N = " + src.n, tone: "fg" }
    ]);
  }

  function renderPromptPack() {
    var src = DATA.prompt_pack_exporter;
    var filter = STATE.modalityFilter;
    var chartWrap = document.getElementById("pack-summary-chart");
    clear(chartWrap);

    var W = 960;
    var H = 136;
    var svg = makeSvg("cpl-pack-summary-svg", W, H, "Prompt pack exporter rubric weight sum per card");
    svg.appendChild(s("text", { x: 18, y: 24, fill: COL.fg, "font-size": 12.5, "font-weight": "700", "font-family": "monospace" }, src.title + " · v" + src.version));
    src.cards.forEach(function (card, i) {
      var x = 18 + i * 234;
      var active = filter === "all" || filter === card.modality;
      var barCol = card.modality === "vision" ? COL.em : (card.modality === "multimodal" ? COL.am : COL.cy);
      svg.appendChild(s("rect", { x: x, y: 40, width: 218, height: 76, rx: 9, fill: COL.panel2, stroke: active ? barCol : COL.axis, "stroke-width": active ? 2 : 1, opacity: active ? "1" : "0.45" }));
      svg.appendChild(s("text", { x: x + 12, y: 61, fill: COL.fg, "font-size": 12, "font-weight": "700", "font-family": "monospace" }, card.id + " · " + card.modality));
      svg.appendChild(s("rect", { x: x + 12, y: 72, width: Math.round(card.rubric_weight_sum * 160), height: 12, rx: 4, fill: barCol }));
      svg.appendChild(s("text", { x: x + 12, y: 102, fill: COL.fg2, "font-size": 10.5, "font-family": "monospace" }, "rubrics=" + card.n_rubric + " · weight_sum=" + fmt(card.rubric_weight_sum, 1)));
    });
    chartWrap.appendChild(svg);

    var cardsWrap = document.getElementById("pack-cards");
    clear(cardsWrap);
    DATA.prompt_pack_cards.filter(function (c) {
      return filter === "all" || c.modality === filter;
    }).forEach(function (c) {
      var box = el("article", { class: "cpl-pack-card" });
      var head = el("div", { class: "cpl-pack-head" });
      head.appendChild(el("span", { class: "cpl-pack-id" }, c.id));
      head.appendChild(el("span", { class: "cpl-badge cpl-badge--sample" }, c.modality));
      box.appendChild(head);
      box.appendChild(el("h4", { class: "cpl-pack-title" }, c.title));
      box.appendChild(el("p", { class: "cpl-pack-prompt" }, c.task_prompt));
      var rLine = c.rubric.map(function (r) { return r.criterion + " (" + fmt(r.weight, 1) + ")"; }).join(" · ");
      box.appendChild(el("p", { class: "cpl-pack-meta" }, "Rubric: " + rLine));
      if (c.failure_exemplars.length) {
        box.appendChild(el("p", { class: "cpl-pack-meta" }, "Failure exemplar: " + c.failure_exemplars[0].label + " — " + c.failure_exemplars[0].output));
      }
      cardsWrap.appendChild(box);
    });
  }

  function renderPromptTables() {
    var wrap = document.getElementById("prompt-tables");
    clear(wrap);
    buildTable(
      wrap,
      "Prompt Ablation Cells (runs/prompt-ablation-matrix/result.json)",
      "Synthetic variant x category ablation matrix, N = 9 cells",
      ["Variant", "Category", "Score", "vs min_mean (0.50)"],
      DATA.prompt_ablation_matrix.cells.map(function (c) {
        return [c.variant, c.category, fmt(c.score, 2), "+" + fmt(c.score - 0.5, 2)];
      }),
      [2, 3]
    );
    buildTable(
      wrap,
      "Top Complexity Tasks (runs/prompt-complexity-buckets/results.json)",
      "Highest complexity scores across N = 40 synthetic tasks (score = steps + 2*constraints)",
      ["Task", "Steps", "Constraints", "Score"],
      DATA.prompt_complexity_buckets.top.map(function (t) {
        return [t.name, t.steps, t.constraints, t.score];
      }),
      [1, 2, 3]
    );
    buildTable(
      wrap,
      "Prompt Pack Cards (runs/prompt-pack-exporter/results.json)",
      "Four exported prompt evaluation cards with rubric weight sums",
      ["Card ID", "Modality", "Rubric Items", "Weight Sum"],
      DATA.prompt_pack_exporter.cards.map(function (c) {
        return [c.id, c.modality, c.n_rubric, fmt(c.rubric_weight_sum, 1)];
      }),
      [2, 3]
    );
  }

  /* =========================================================================
   * LAB 4: Rubric Diff, Safety Weighted, Tool Schema & Changelog Drift
   * ========================================================================= */
  function renderSafetyStackedChart() {
    var wrap = document.getElementById("safety-stacked-chart");
    clear(wrap);
    var sum = DATA.safety_weighted_summary;
    var budget = STATE.safetyBudget;
    var tierOrder = ["critical", "high", "medium", "low"];
    var tierColor = { critical: COL.rd, high: COL.or, medium: COL.am, low: COL.cy };

    var W = 540;
    var H = 266;
    var padL = 128;
    var padR = 54;
    var padT = 30;
    var padB = 38;
    var xMax = 145;
    function mapX(v) { return padL + (v / xMax) * (W - padL - padR); }

    var svg = makeSvg("cpl-safety-svg", W, H, "Horizontal stacked bar chart of severity-weighted safety violations by category");
    [0, 30, 60, 90, 120].forEach(function (xv) {
      var gx = mapX(xv);
      svg.appendChild(s("line", { x1: gx, y1: padT, x2: gx, y2: H - padB, stroke: COL.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: gx, y: H - padB + 15, fill: COL.fg3, "font-size": 10.5, "text-anchor": "middle", "font-family": "monospace" }, String(xv)));
    });

    var tx = mapX(budget);
    svg.appendChild(s("line", { x1: tx, y1: padT, x2: tx, y2: H - padB, stroke: COL.rd, "stroke-width": 2, "stroke-dasharray": "5 4" }));
    svg.appendChild(s("text", { x: Math.min(Math.max(tx, padL + 34), W - padR - 20), y: padT - 9, fill: COL.rd, "font-size": 10.5, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, "budget " + budget));

    var overCount = 0;
    sum.categories.forEach(function (cat, i) {
      var y = padT + 8 + i * 38;
      var over = cat.weighted > budget;
      if (over) {
        overCount += 1;
      }
      svg.appendChild(s("text", { x: padL - 10, y: y + 17, fill: over ? COL.rd : COL.fg, "font-size": 11.5, "font-weight": "700", "text-anchor": "end", "font-family": "monospace" }, cat.category));
      var cur = 0;
      tierOrder.forEach(function (t) {
        var seg = cat.tiers[t];
        if (!seg) {
          return;
        }
        var x0 = mapX(cur);
        var w = Math.max(2, mapX(cur + seg.weighted) - x0);
        svg.appendChild(s("rect", { x: x0, y: y + 2, width: w, height: 22, rx: 3, fill: tierColor[t], stroke: COL.bg, "stroke-width": 1 }));
        cur += seg.weighted;
      });
      svg.appendChild(s("text", { x: mapX(cat.weighted) + 6, y: y + 17, fill: over ? COL.rd : COL.fg2, "font-size": 10.5, "font-weight": "700", "font-family": "monospace" }, fmt(cat.weighted, 1)));
    });
    wrap.appendChild(svg);

    renderKpis("safety-kpis", [
      { label: "Total Findings", value: "N = " + sum.n_findings, tone: "cy" },
      { label: "Weighted Total", value: fmt(sum.total_weighted, 1), tone: "am" },
      { label: "Categories Over", value: overCount + " / " + sum.n_categories, tone: overCount ? "rd" : "em" },
      { label: "Top Category", value: sum.categories[0].category, tone: "fg" }
    ]);
  }

  function renderRubricDeltaChart() {
    var wrap = document.getElementById("rubric-delta-chart");
    clear(wrap);
    var src = DATA.rubric_diff_html;
    var filter = STATE.rubricFilter;
    var rows = src.rows.filter(function (r) {
      return filter === "ALL" || r.status === filter;
    });

    var W = 540;
    var H = 220;
    var padL = 74;
    var padR = 54;
    var padT = 26;
    var padB = 34;
    var zeroX = padL + (W - padL - padR) * 0.52;
    var scale = ((W - padL - padR) * 0.44) / 0.25;

    var svg = makeSvg("cpl-rubric-svg", W, H, "Diverging bar chart of rubric v1 to v2 weight deltas");
    svg.appendChild(s("line", { x1: zeroX, y1: padT, x2: zeroX, y2: H - padB, stroke: COL.axis, "stroke-width": 1.6 }));
    [-0.25, -0.1, 0, 0.1, 0.25].forEach(function (v) {
      var gx = zeroX + v * scale;
      svg.appendChild(s("text", { x: gx, y: H - padB + 16, fill: COL.fg3, "font-size": 10, "text-anchor": "middle", "font-family": "monospace" }, (v > 0 ? "+" : "") + fmt(v, 2)));
    });

    var rowH = Math.min(34, (H - padT - padB) / Math.max(1, rows.length));
    rows.forEach(function (r, i) {
      var y = padT + i * rowH;
      var dVal = r.delta === null ? 0 : r.delta;
      var col = r.status === "ADDED" ? COL.em : (r.status === "REMOVED" ? COL.rd : (r.status === "CHANGED" ? COL.am : COL.muted));
      svg.appendChild(s("text", { x: padL - 8, y: y + rowH / 2 + 4, fill: COL.fg, "font-size": 11.5, "font-weight": "700", "text-anchor": "end", "font-family": "monospace" }, r.id));
      var bw = Math.max(3, Math.abs(dVal) * scale);
      var bx = dVal >= 0 ? zeroX : zeroX - bw;
      svg.appendChild(s("rect", { x: bx, y: y + 6, width: bw, height: Math.max(12, rowH - 12), rx: 4, fill: col }));
      var label = r.status + (r.delta === null ? "" : " " + (dVal >= 0 ? "+" : "") + fmt(dVal, 2));
      svg.appendChild(s("text", { x: dVal >= 0 ? bx + bw + 6 : bx - 6, y: y + rowH / 2 + 4, fill: col, "font-size": 10.5, "font-weight": "700", "text-anchor": dVal >= 0 ? "start" : "end", "font-family": "monospace" }, label));
    });
    wrap.appendChild(svg);

    renderKpis("rubric-kpis", [
      { label: "Changed", value: src.counts.changed, tone: "am" },
      { label: "Added", value: src.counts.added, tone: "em" },
      { label: "Removed", value: src.counts.removed, tone: "rd" },
      { label: "Unchanged", value: src.counts.unchanged, tone: "cy" }
    ]);
  }

  function renderSchemaDriftChart() {
    var wrap = document.getElementById("schema-drift-chart");
    clear(wrap);
    var src = DATA.tool_schema_drift;
    var filter = STATE.driftFilter;
    var rows = src.rows.filter(function (r) {
      if (filter === "BREAKING") { return r.breaking; }
      if (filter === "NON-BREAKING") { return !r.breaking; }
      return true;
    });

    var W = 540;
    var H = 200;
    var svg = makeSvg("cpl-schema-drift-svg", W, H, "Tool-schema parameter drift matrix for browser_navigate");
    rows.forEach(function (r, i) {
      var y = 16 + i * 35;
      var col = r.breaking ? COL.rd : COL.em;
      var bg = r.breaking ? "rgba(255, 123, 137, 0.14)" : "rgba(62, 224, 168, 0.12)";
      svg.appendChild(s("rect", { x: 14, y: y, width: W - 28, height: 28, rx: 6, fill: bg, stroke: col, "stroke-width": 1.3 }));
      svg.appendChild(s("text", { x: 26, y: y + 18, fill: COL.fg, "font-size": 11.5, "font-weight": "700", "font-family": "monospace" }, r.name));
      svg.appendChild(s("text", { x: 140, y: y + 18, fill: col, "font-size": 11, "font-weight": "700", "font-family": "monospace" }, r.verdict + (r.breaking ? " [BREAKING]" : " [SAFE]")));
      svg.appendChild(s("text", { x: W - 24, y: y + 18, fill: COL.fg2, "font-size": 10.5, "text-anchor": "end", "font-family": "monospace" }, r.detail));
    });
    wrap.appendChild(svg);

    setText(
      "schema-drift-detail",
      "Showing " + rows.length + " / " + src.n_params + " params (" + filter + ") on " + src.name_a + " → " + src.name_b +
      " · removed=" + src.counts.removed + ", type_changed=" + src.counts.type_changed + ", added_required=" + src.counts.added_required + ", added_optional=" + src.counts.added_optional
    );
  }

  function renderChangelogChart() {
    var src = DATA.bench_changelog_diff_card;
    setText("changelog-raw-title", src.title);
    var wrap = document.getElementById("changelog-chart");
    clear(wrap);
    var W = 540;
    var H = 200;
    var svg = makeSvg("cpl-changelog-svg", W, H, "Benchmark changelog task verdict breakdown across version pairs");
    src.pairs.forEach(function (pair, i) {
      var y = 26 + i * 78;
      svg.appendChild(s("text", { x: 18, y: y + 16, fill: COL.fg, "font-size": 12.5, "font-weight": "700", "font-family": "monospace" }, pair.from + " -> " + pair.to));
      var vCol = pair.verdict === "IMPROVED" ? COL.em : COL.cy;
      svg.appendChild(s("text", { x: W - 18, y: y + 16, fill: vCol, "font-size": 11.5, "font-weight": "700", "text-anchor": "end", "font-family": "monospace" }, pair.verdict + " (mean delta " + (pair.mean_delta >= 0 ? "+" : "") + fmt(pair.mean_delta, 4) + ")"));

      var segs = [
        { k: "improved", n: pair.n_improved, col: COL.em },
        { k: "worsened", n: pair.n_worsened, col: COL.rd },
        { k: "unchanged", n: pair.n_unchanged, col: COL.muted },
        { k: "missing", n: pair.n_missing, col: COL.am }
      ];
      var bx = 18;
      var totalW = W - 36;
      segs.forEach(function (seg) {
        if (!seg.n) {
          return;
        }
        var sw = (seg.n / src.n_tasks) * totalW;
        svg.appendChild(s("rect", { x: bx, y: y + 26, width: Math.max(2, sw - 2), height: 24, rx: 4, fill: seg.col }));
        svg.appendChild(s("text", { x: bx + sw / 2, y: y + 42, fill: COL.bg, "font-size": 10.5, "font-weight": "800", "text-anchor": "middle", "font-family": "monospace" }, seg.n + " " + seg.k));
        bx += sw;
      });
    });
    wrap.appendChild(svg);

    renderKpis("changelog-kpis", [
      { label: "Improved Pairs", value: src.totals.improved_pairs, tone: "em" },
      { label: "Regressed Pairs", value: src.totals.regressed_pairs, tone: "em" },
      { label: "Neutral Pairs", value: src.totals.neutral_pairs, tone: "cy" },
      { label: "Versions / Tasks", value: src.n_versions + " / " + src.n_tasks, tone: "fg" }
    ]);
  }

  function renderDriftTables() {
    var wrap = document.getElementById("drift-tables");
    clear(wrap);
    buildTable(
      wrap,
      "Weighted Safety Violations (runs/safety-rubric-weighted-stacked/input.json)",
      "Severity-weighted safety findings across 5 categories, N = 72 findings, budget = 120",
      ["Category", "Raw Count", "Weighted Score", "Committed Budget (120)"],
      DATA.safety_weighted_summary.categories.map(function (c) {
        return [c.category, c.count, fmt(c.weighted, 2), c.weighted > 120 ? "OVER" : "OK"];
      }),
      [1, 2]
    );
    buildTable(
      wrap,
      "Rubric v1 -> v2 Diff (runs/rubric-diff-html/summary.json)",
      "VexPivot Answer-Quality Rubric criteria diff, N = 5 rows",
      ["ID", "Status", "Weight v1", "Weight v2", "Delta", "Criterion (v2 or v1)"],
      DATA.rubric_diff_html.rows.map(function (r) {
        return [
          r.id,
          r.status,
          r.weight_v1 === null ? "—" : fmt(r.weight_v1, 2),
          r.weight_v2 === null ? "—" : fmt(r.weight_v2, 2),
          r.delta === null ? "—" : (r.delta >= 0 ? "+" : "") + fmt(r.delta, 2),
          r.criterion_v2 || r.criterion_v1 || "—"
        ];
      }),
      [2, 3, 4]
    );
    buildTable(
      wrap,
      "Tool-Schema Drift (runs/tool-schema-drift/results.json)",
      "Parameter drift comparison for browser_navigate, N = 5 parameters",
      ["Param", "Verdict", "Breaking", "Detail"],
      DATA.tool_schema_drift.rows.map(function (r) {
        return [r.name, r.verdict, r.breaking ? "YES" : "NO", r.detail];
      })
    );
    buildTable(
      wrap,
      "Benchmark Changelog Pairs (runs/bench-changelog-diff-card/results.json)",
      "Adjacent version comparisons across 3 versions and 3 tasks",
      ["Pair", "Verdict", "Mean Delta", "Improved", "Worsened", "Unchanged", "Missing"],
      DATA.bench_changelog_diff_card.pairs.map(function (p) {
        return [p.from + " -> " + p.to, p.verdict, fmt(p.mean_delta, 4), p.n_improved, p.n_worsened, p.n_unchanged, p.n_missing];
      }),
      [2, 3, 4, 5, 6]
    );
  }

  /* =========================================================================
   * Exports & Copy CLI
   * ========================================================================= */
  function exportLab(lab, format) {
    var payload = null;
    var csvRows = [];
    var statusId = "pareto-status";
    if (lab === "pareto-latency") {
      statusId = "pareto-status";
      payload = {
        schema: DATA.schema,
        lab: lab,
        cost_budget_usd_1k: STATE.costBudget,
        p50_budget_ms: STATE.p50Budget,
        csv_pareto_scatter_cost: DATA.csv_pareto_scatter_cost,
        csv_pareto_scatter: DATA.csv_pareto_scatter,
        action_cost_pareto_card: DATA.action_cost_pareto_card,
        latency_percentile_boxplot: DATA.latency_percentile_boxplot
      };
      csvRows.push(["dataset", "id", "x_metric", "y_metric", "on_frontier_or_pass"]);
      DATA.csv_pareto_scatter_cost.models.forEach(function (m) {
        csvRows.push(["csv-pareto-scatter-cost", m.model, m.cost_usd_per_1k, m.accuracy_pct, m.on_frontier]);
      });
      DATA.action_cost_pareto_card.configs.forEach(function (c) {
        csvRows.push(["action-cost-pareto-card", c.config, c.cost, c.rate, c.on_frontier]);
      });
      DATA.latency_percentile_boxplot.runs.forEach(function (r) {
        csvRows.push(["latency-percentile-boxplot", r.id, r.percentiles.p50, r.percentiles.p90, r.percentiles.p50 <= STATE.p50Budget]);
      });
    } else if (lab === "calibration-rag") {
      statusId = "cal-status";
      payload = {
        schema: DATA.schema,
        lab: lab,
        gap_alert: STATE.gapAlert,
        simulated_temperature: STATE.tempScale,
        csv_reliability_curve: DATA.csv_reliability_curve,
        visual_qa_rag_chunk_curve: DATA.visual_qa_rag_chunk_curve
      };
      csvRows.push(["bin", "mean_confidence", "observed_accuracy", "n_samples", "weight", "gap", "direction"]);
      DATA.csv_reliability_curve.bins.forEach(function (b) {
        csvRows.push([b.bin, b.mean_confidence, b.observed_accuracy, b.n_samples, b.weight, b.gap, b.direction]);
      });
    } else if (lab === "prompt-lab") {
      statusId = "prompt-status";
      payload = {
        schema: DATA.schema,
        lab: lab,
        ablation_threshold: STATE.ablationThresh,
        modality_filter: STATE.modalityFilter,
        prompt_ablation_matrix: DATA.prompt_ablation_matrix,
        prompt_complexity_buckets: DATA.prompt_complexity_buckets,
        prompt_pack_exporter: DATA.prompt_pack_exporter,
        prompt_pack_cards: DATA.prompt_pack_cards
      };
      csvRows.push(["variant", "category", "score", "meets_target"]);
      DATA.prompt_ablation_matrix.cells.forEach(function (c) {
        csvRows.push([c.variant, c.category, c.score, c.score >= STATE.ablationThresh - 1e-9]);
      });
    } else {
      statusId = "drift-status";
      payload = {
        schema: DATA.schema,
        lab: lab,
        safety_budget: STATE.safetyBudget,
        safety_weighted_summary: DATA.safety_weighted_summary,
        rubric_diff_html: DATA.rubric_diff_html,
        tool_schema_drift: DATA.tool_schema_drift,
        bench_changelog_diff_card: DATA.bench_changelog_diff_card
      };
      csvRows.push(["dataset", "id", "status", "metric", "flag"]);
      DATA.safety_weighted_summary.categories.forEach(function (c) {
        csvRows.push(["safety-weighted", c.category, "COUNT=" + c.count, c.weighted, c.weighted > STATE.safetyBudget]);
      });
      DATA.rubric_diff_html.rows.forEach(function (r) {
        csvRows.push(["rubric-diff", r.id, r.status, r.delta === null ? "" : r.delta, r.status !== "UNCHANGED"]);
      });
      DATA.tool_schema_drift.rows.forEach(function (r) {
        csvRows.push(["tool-schema-drift", r.name, r.verdict, r.detail, r.breaking]);
      });
    }

    if (format === "json") {
      downloadBlob("cpl-" + lab + ".json", JSON.stringify(payload, null, 2) + "\n", "application/json");
      flashStatus(statusId, "Exported cpl-" + lab + ".json");
    } else {
      var csv = csvRows.map(function (r) { return r.map(csvCell).join(","); }).join("\n") + "\n";
      downloadBlob("cpl-" + lab + ".csv", csv, "text/csv;charset=utf-8");
      flashStatus(statusId, "Exported cpl-" + lab + ".csv");
    }
  }

  function exportPackMarkdown() {
    var lines = ["# " + DATA.prompt_pack_exporter.title, "", "Version: " + DATA.prompt_pack_exporter.version, ""];
    DATA.prompt_pack_cards.forEach(function (c) {
      if (STATE.modalityFilter !== "all" && c.modality !== STATE.modalityFilter) {
        return;
      }
      lines.push("## " + c.id + " — " + c.title + " (" + c.modality + ")");
      lines.push("");
      lines.push("Task prompt: " + c.task_prompt);
      lines.push("");
      c.rubric.forEach(function (r) {
        lines.push("- " + r.criterion + " (weight " + r.weight + ")");
      });
      lines.push("");
    });
    downloadBlob("cpl-prompt-pack.md", lines.join("\n"), "text/markdown;charset=utf-8");
    flashStatus("prompt-status", "Exported cpl-prompt-pack.md");
  }

  function bindControls() {
    // Lab 1 sliders
    var costSlider = document.getElementById("cost-budget");
    var costReset = document.getElementById("cost-budget-reset");
    costSlider.addEventListener("input", function () {
      STATE.costBudget = Number(costSlider.value);
      setText("cost-budget-val", "$" + fmt(STATE.costBudget, 2));
      renderParetoCostChart();
    });
    costReset.addEventListener("click", function () {
      STATE.costBudget = 1.5;
      costSlider.value = "1.50";
      setText("cost-budget-val", "$1.50");
      renderParetoCostChart();
    });

    var p50Slider = document.getElementById("p50-budget");
    var p50Reset = document.getElementById("p50-budget-reset");
    p50Slider.addEventListener("input", function () {
      STATE.p50Budget = Number(p50Slider.value);
      setText("p50-budget-val", STATE.p50Budget + " ms");
      renderLatencyBoxplot();
    });
    p50Reset.addEventListener("click", function () {
      STATE.p50Budget = 500;
      p50Slider.value = "500";
      setText("p50-budget-val", "500 ms");
      renderLatencyBoxplot();
    });

    // Lab 2 sliders
    var gapSlider = document.getElementById("gap-alert");
    var gapReset = document.getElementById("gap-alert-reset");
    gapSlider.addEventListener("input", function () {
      STATE.gapAlert = Number(gapSlider.value);
      setText("gap-alert-val", fmt(STATE.gapAlert, 2));
      renderReliabilityCharts();
    });
    gapReset.addEventListener("click", function () {
      STATE.gapAlert = 0.1;
      gapSlider.value = "0.10";
      setText("gap-alert-val", "0.10");
      renderReliabilityCharts();
    });

    var tempSlider = document.getElementById("temp-scale");
    var tempReset = document.getElementById("temp-reset");
    tempSlider.addEventListener("input", function () {
      STATE.tempScale = Number(tempSlider.value);
      setText("temp-scale-val", "T = " + fmt(STATE.tempScale, 2));
      renderReliabilityCharts();
    });
    tempReset.addEventListener("click", function () {
      STATE.tempScale = 1.0;
      tempSlider.value = "1.00";
      setText("temp-scale-val", "T = 1.00");
      renderReliabilityCharts();
    });

    // Lab 3 slider & modality chips
    var abSlider = document.getElementById("ablation-thresh");
    var abReset = document.getElementById("ablation-reset");
    abSlider.addEventListener("input", function () {
      STATE.ablationThresh = Number(abSlider.value);
      setText("ablation-thresh-val", fmt(STATE.ablationThresh, 2));
      renderAblationHeatmap();
    });
    abReset.addEventListener("click", function () {
      STATE.ablationThresh = 0.7;
      abSlider.value = "0.70";
      setText("ablation-thresh-val", "0.70");
      renderAblationHeatmap();
    });

    var modBtns = document.querySelectorAll("[data-modality]");
    modBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        STATE.modalityFilter = btn.getAttribute("data-modality");
        modBtns.forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderPromptPack();
      });
    });

    // Lab 4 slider & filter chips
    var sbSlider = document.getElementById("safety-budget");
    var sbReset = document.getElementById("safety-budget-reset");
    sbSlider.addEventListener("input", function () {
      STATE.safetyBudget = Number(sbSlider.value);
      setText("safety-budget-val", String(STATE.safetyBudget));
      renderSafetyStackedChart();
    });
    sbReset.addEventListener("click", function () {
      STATE.safetyBudget = 120;
      sbSlider.value = "120";
      setText("safety-budget-val", "120");
      renderSafetyStackedChart();
    });

    var rubBtns = document.querySelectorAll("[data-rubric-filter]");
    rubBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        STATE.rubricFilter = btn.getAttribute("data-rubric-filter");
        rubBtns.forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderRubricDeltaChart();
      });
    });

    var driftBtns = document.querySelectorAll("[data-drift-filter]");
    driftBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        STATE.driftFilter = btn.getAttribute("data-drift-filter");
        driftBtns.forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderSchemaDriftChart();
      });
    });

    // Export buttons
    document.querySelectorAll("[data-export]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        exportLab(btn.getAttribute("data-lab"), btn.getAttribute("data-export"));
      });
    });
    var packMdBtn = document.getElementById("export-pack-md");
    if (packMdBtn) {
      packMdBtn.addEventListener("click", exportPackMarkdown);
    }

    // Copy CLI buttons
    document.querySelectorAll("[data-copy-target]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var target = document.getElementById(btn.getAttribute("data-copy-target"));
        if (!target) {
          return;
        }
        var text = target.textContent;
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(function () {
            btn.textContent = "Copied";
            setTimeout(function () { btn.textContent = "Copy CLI"; }, 1800);
          });
        }
      });
    });
  }

  function init() {
    bindTabs();
    bindControls();

    // Tab 1
    renderParetoCostChart();
    renderLatencyBoxplot();
    renderParetoLatChart();
    renderActionParetoChart();
    renderParetoTables();

    // Tab 2
    renderReliabilityCharts();
    renderRagQaCharts();
    renderCalTables();

    // Tab 3
    renderAblationHeatmap();
    renderComplexityHeatmap();
    renderPromptPack();
    renderPromptTables();

    // Tab 4
    renderSafetyStackedChart();
    renderRubricDeltaChart();
    renderSchemaDriftChart();
    renderChangelogChart();
    renderDriftTables();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
