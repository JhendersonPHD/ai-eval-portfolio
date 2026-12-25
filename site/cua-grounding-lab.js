/* ===========================================================================
   cua-grounding-lab.js — Zero-CDN interactive controllers for
   site/cua-grounding-lab.html (PF-15 / W35-2).
   No external requests, no inline DOM handlers, safe DOM/SVG rendering only.
   =========================================================================== */
(function () {
  "use strict";

  var DATA = window.CUA_GROUNDING_LAB_DATA;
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
    "iou-overlap",
    "locator-decay",
    "trajectory-diff",
    "recovery-matrix"
  ];

  var state = {
    tab: "iou-overlap",
    iouThreshold: 0.50,
    iouRes: "all",
    iouSelectedCat: null,
    locKind: "all",
    locSelectedCell: { loc: "css-primary-class", mut: "M6" },
    repVerdict: "all",
    taxCat: "all",
    taxSelectedTraj: "t04",
    diffVerdict: "all",
    recField: "all"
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
    var wrap = h("div", { class: "cgl-kpi" });
    wrap.appendChild(h("span", { class: "cgl-kpi-label" }, label));
    wrap.appendChild(h("span", { class: "cgl-kpi-val" + (tone ? " cgl-kpi-val--" + tone : "") }, value));
    return wrap;
  }

  function makeTable(caption, headers, rows) {
    var table = h("table", { class: "cgl-table" });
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
        if (cell && typeof cell === "object" && "text" in cell) {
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

  function pct(val, decimals) {
    var d = decimals === undefined ? 1 : decimals;
    return (Number(val) * 100).toFixed(d) + "%";
  }

  function fmt(val, decimals) {
    var d = decimals === undefined ? 2 : decimals;
    return Number(val).toFixed(d);
  }

  // ---------- CSV/JSON Blob export & Clipboard ----------
  function csvCell(v) {
    var str = v === null || v === undefined ? "" : String(v);
    if (/[",\r\n]/.test(str)) {
      return '"' + str.replace(/"/g, '""') + '"';
    }
    return str;
  }

  function toCsv(headers, rows) {
    var lines = [headers.map(csvCell).join(",")];
    for (var i = 0; i < rows.length; i++) {
      lines.push(rows[i].map(csvCell).join(","));
    }
    return lines.join("\n") + "\n";
  }

  function downloadBlob(filename, content, mimeType, statusEl) {
    var blob = new Blob([content], { type: mimeType });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 1000);
    if (statusEl) {
      statusEl.textContent = "Exported " + filename + " (" + content.length + " bytes)";
    }
  }

  function buildExport(lab, kind) {
    if (lab === "iou-overlap") {
      var details = filteredIouDetails();
      if (kind === "json") {
        return {
          name: "cua-grounding-lab-iou-overlap.json",
          mime: "application/json",
          body: JSON.stringify({
            schema: "l3-portfolio/cua-grounding-lab-export-iou/v1",
            active_threshold: state.iouThreshold,
            active_resolution: state.iouRes,
            predictions: details,
            click_target_overlap: DATA.click_target_overlap
          }, null, 2)
        };
      }
      return {
        name: "cua-grounding-lab-iou-overlap.csv",
        mime: "text/csv;charset=utf-8",
        body: toCsv(
          ["id", "resolution", "category", "iou", "passes_active_threshold"],
          details.map(function (d) {
            return [d.id, d.resolution, d.category, d.iou, d.iou >= state.iouThreshold];
          })
        )
      };
    }
    if (lab === "locator-decay") {
      var locs = DATA.a11y_locator_resilience.locators;
      if (kind === "json") {
        return {
          name: "cua-grounding-lab-locators-decay.json",
          mime: "application/json",
          body: JSON.stringify({
            schema: "l3-portfolio/cua-grounding-lab-export-locators/v1",
            a11y_locator_resilience: DATA.a11y_locator_resilience,
            selector_stability_decay: DATA.selector_stability_decay,
            selector_repair_diff: DATA.selector_repair_diff
          }, null, 2)
        };
      }
      return {
        name: "cua-grounding-lab-locators-decay.csv",
        mime: "text/csv;charset=utf-8",
        body: toCsv(
          ["locator", "kind", "expr", "survived", "pairs", "rate_pct", "first_broken"],
          locs.map(function (l) {
            return [l.name, l.kind, l.expr, l.survived, l.pairs, l.rate, l.first_broken || "none"];
          })
        )
      };
    }
    if (lab === "trajectory-diff") {
      var rows = DATA.dom_action_diff.rows;
      if (kind === "json") {
        return {
          name: "cua-grounding-lab-trajectory-diff.json",
          mime: "application/json",
          body: JSON.stringify({
            schema: "l3-portfolio/cua-grounding-lab-export-trajectory/v1",
            trajectory_failure_taxonomy: DATA.trajectory_failure_taxonomy,
            dom_action_diff: DATA.dom_action_diff
          }, null, 2)
        };
      }
      return {
        name: "cua-grounding-lab-trajectory-diff.csv",
        mime: "text/csv;charset=utf-8",
        body: toCsv(
          ["row", "verdict", "diff_fields"],
          rows.map(function (r) {
            return [r.row, r.verdict, (r.diffs || []).join("|")];
          })
        )
      };
    }
    if (kind === "json") {
      return {
        name: "cua-grounding-lab-recovery-matrix.json",
        mime: "application/json",
        body: JSON.stringify({
          schema: "l3-portfolio/cua-grounding-lab-export-recovery/v1",
          form_error_recovery: DATA.form_error_recovery,
          focus_order_verifier: DATA.focus_order_verifier,
          multi_tab_context_switch: DATA.multi_tab_context_switch
        }, null, 2)
      };
    }
    return {
      name: "cua-grounding-lab-recovery-matrix.csv",
      mime: "text/csv;charset=utf-8",
      body: toCsv(
        ["episode_id", "field", "attempts", "focus_rate", "capture_rate", "converged", "retries_to_fix"],
        DATA.form_error_recovery.episodes.map(function (e) {
          return [e.episode_id, e.field, e.attempts, e.focus_rate, e.capture_rate, e.converged, e.retries_to_fix === null ? "" : e.retries_to_fix];
        })
      )
    };
  }

  // ---------- Tab Controller ----------
  function activateTab(tabId, focusTab) {
    if (TAB_IDS.indexOf(tabId) === -1) {
      return;
    }
    state.tab = tabId;
    for (var i = 0; i < TAB_IDS.length; i++) {
      var id = TAB_IDS[i];
      var isSelected = id === tabId;
      var btn = document.getElementById("tab-" + id);
      var panel = document.getElementById("panel-" + id);
      if (btn) {
        btn.setAttribute("aria-selected", isSelected ? "true" : "false");
        btn.setAttribute("tabindex", isSelected ? "0" : "-1");
        if (isSelected && focusTab) {
          btn.focus();
        }
      }
      if (panel) {
        if (isSelected) {
          panel.removeAttribute("hidden");
        } else {
          panel.setAttribute("hidden", "");
        }
      }
    }
  }

  function bindTabs() {
    var tabs = document.querySelectorAll('[role="tab"][data-tab]');
    for (var i = 0; i < tabs.length; i++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          activateTab(btn.getAttribute("data-tab"), false);
        });
        btn.addEventListener("keydown", function (ev) {
          var idx = TAB_IDS.indexOf(btn.getAttribute("data-tab"));
          if (ev.key === "ArrowRight") {
            ev.preventDefault();
            activateTab(TAB_IDS[(idx + 1) % TAB_IDS.length], true);
          } else if (ev.key === "ArrowLeft") {
            ev.preventDefault();
            activateTab(TAB_IDS[(idx - 1 + TAB_IDS.length) % TAB_IDS.length], true);
          } else if (ev.key === "Home") {
            ev.preventDefault();
            activateTab(TAB_IDS[0], true);
          } else if (ev.key === "End") {
            ev.preventDefault();
            activateTab(TAB_IDS[TAB_IDS.length - 1], true);
          }
        });
      })(tabs[i]);
    }
  }

  // ---------- LAB 01: DOM/BBox IoU Threshold & Overlap Inspector ----------
  function filteredIouDetails() {
    var list = DATA.dom_bbox_iou.details;
    if (state.iouRes === "all") {
      return list;
    }
    return list.filter(function (d) {
      return d.resolution === state.iouRes;
    });
  }

  function calcIouStats(list, threshold) {
    var n = list.length;
    var sum = 0;
    var passed = 0;
    var basePassed = 0;
    for (var i = 0; i < n; i++) {
      sum += list[i].iou;
      if (list[i].iou >= threshold) {
        passed++;
      }
      if (list[i].iou >= 0.50) {
        basePassed++;
      }
    }
    var mean = n ? sum / n : 0;
    var rate = n ? passed / n : 0;
    var baseRate = n ? basePassed / n : 0;
    var ok = mean >= DATA.dom_bbox_iou.min_mean_iou && rate >= DATA.dom_bbox_iou.min_pass_rate;
    return {
      n: n,
      mean: mean,
      passed: passed,
      rate: rate,
      baseRate: baseRate,
      delta: rate - baseRate,
      ok: ok
    };
  }

  function renderIouCurve(list, st) {
    var wrap = document.getElementById("iou-curve-chart");
    clear(wrap);
    var W = 540;
    var H = 250;
    var pad = { l: 48, r: 20, t: 24, b: 36 };
    var pw = W - pad.l - pad.r;
    var ph = H - pad.t - pad.b;

    var svg = svgOpen("svg-iou-curve", W, H, "IoU threshold calibration curve showing pass rate across thresholds 0.00 to 1.00");

    // Y gridlines
    var yTicks = [0, 0.25, 0.50, 0.65, 0.75, 1.0];
    for (var yi = 0; yi < yTicks.length; yi++) {
      var yv = yTicks[yi];
      var yy = pad.t + ph * (1 - yv);
      var isFloor = yv === 0.65;
      svg.appendChild(s("line", {
        x1: pad.l,
        y1: yy,
        x2: pad.l + pw,
        y2: yy,
        stroke: isFloor ? COL.cy : COL.grid,
        "stroke-width": isFloor ? 1.5 : 1,
        "stroke-dasharray": isFloor ? "5 4" : null
      }));
      svg.appendChild(s("text", {
        x: pad.l - 6,
        y: yy + 4,
        fill: isFloor ? COL.cy : COL.fg3,
        "font-size": 10,
        "text-anchor": "end"
      }, Math.round(yv * 100) + "%"));
    }

    // X ticks
    var xTicks = [0, 0.25, 0.50, 0.75, 0.90, 1.0];
    for (var xi = 0; xi < xTicks.length; xi++) {
      var xv = xTicks[xi];
      var xx = pad.l + pw * xv;
      svg.appendChild(s("line", {
        x1: xx,
        y1: pad.t,
        x2: xx,
        y2: pad.t + ph,
        stroke: COL.grid,
        "stroke-width": 1
      }));
      svg.appendChild(s("text", {
        x: xx,
        y: pad.t + ph + 16,
        fill: COL.fg3,
        "font-size": 10,
        "text-anchor": "middle"
      }, xv.toFixed(2)));
    }

    // Axes
    svg.appendChild(s("line", { x1: pad.l, y1: pad.t, x2: pad.l, y2: pad.t + ph, stroke: COL.axis, "stroke-width": 1.2 }));
    svg.appendChild(s("line", { x1: pad.l, y1: pad.t + ph, x2: pad.l + pw, y2: pad.t + ph, stroke: COL.axis, "stroke-width": 1.2 }));

    // Build pass rate curve
    var pts = [];
    for (var step = 0; step <= 100; step++) {
      var thr = step / 100;
      var cnt = 0;
      for (var j = 0; j < list.length; j++) {
        if (list[j].iou >= thr) {
          cnt++;
        }
      }
      var pr = list.length ? cnt / list.length : 0;
      pts.push((pad.l + pw * thr).toFixed(1) + "," + (pad.t + ph * (1 - pr)).toFixed(1));
    }

    svg.appendChild(s("polyline", {
      points: pts.join(" "),
      fill: "none",
      stroke: COL.em,
      "stroke-width": 2.6,
      "stroke-linejoin": "round"
    }));

    // Active threshold cursor
    var cx = pad.l + pw * state.iouThreshold;
    var cy = pad.t + ph * (1 - st.rate);
    svg.appendChild(s("line", {
      x1: cx,
      y1: pad.t,
      x2: cx,
      y2: pad.t + ph,
      stroke: COL.am,
      "stroke-width": 1.8,
      "stroke-dasharray": "4 3"
    }));
    svg.appendChild(s("circle", {
      cx: cx,
      cy: cy,
      r: 5.5,
      fill: COL.am,
      stroke: COL.bg,
      "stroke-width": 2
    }));

    var labelAnchor = state.iouThreshold > 0.72 ? "end" : "start";
    var labelX = state.iouThreshold > 0.72 ? cx - 9 : cx + 9;
    svg.appendChild(s("text", {
      x: labelX,
      y: Math.max(pad.t + 14, cy - 8),
      fill: COL.am,
      "font-size": 11,
      "font-weight": "700",
      "text-anchor": labelAnchor
    }, "thr " + state.iouThreshold.toFixed(2) + ": " + pct(st.rate)));

    svg.appendChild(s("text", {
      x: pad.l + pw / 2,
      y: H - 6,
      fill: COL.fg2,
      "font-size": 10.5,
      "text-anchor": "middle"
    }, "IoU threshold (" + state.iouRes + ", N = " + st.n + ")"));

    wrap.appendChild(svg);
  }

  function renderIouCategoryChart(list) {
    var wrap = document.getElementById("iou-category-chart");
    clear(wrap);
    var cats = ["dialog", "button", "menu", "canvas", "form"];
    var stats = cats.map(function (c) {
      var rows = list.filter(function (d) { return d.category === c; });
      var mean = rows.length ? rows.reduce(function (a, b) { return a + b.iou; }, 0) / rows.length : 0;
      var pass = rows.filter(function (d) { return d.iou >= state.iouThreshold; }).length;
      return {
        cat: c,
        n: rows.length,
        mean: mean,
        pass: pass,
        rate: rows.length ? pass / rows.length : 0
      };
    });

    var W = 540;
    var H = 220;
    var pad = { l: 74, r: 90, t: 18, b: 28 };
    var pw = W - pad.l - pad.r;
    var rowH = 34;

    var svg = svgOpen("svg-iou-category", W, H, "Mean IoU and active pass rate by DOM element category");

    // Threshold line on mean IoU scale
    var tx = pad.l + pw * state.iouThreshold;
    svg.appendChild(s("line", {
      x1: tx,
      y1: pad.t,
      x2: tx,
      y2: pad.t + cats.length * rowH,
      stroke: COL.am,
      "stroke-width": 1.6,
      "stroke-dasharray": "4 3"
    }));

    for (var i = 0; i < stats.length; i++) {
      (function (item, idx) {
        var y = pad.t + idx * rowH + 6;
        var bw = Math.max(2, pw * item.mean);
        var color = item.rate >= 0.65 ? COL.em : (item.rate > 0 ? COL.am : COL.rd);
        var g = s("g", { style: "cursor:pointer" });
        g.appendChild(s("text", {
          x: pad.l - 10,
          y: y + 14,
          fill: state.iouSelectedCat === item.cat ? COL.cy : COL.fg2,
          "font-size": 11,
          "font-weight": state.iouSelectedCat === item.cat ? "700" : "400",
          "text-anchor": "end"
        }, item.cat));
        g.appendChild(s("rect", {
          x: pad.l,
          y: y,
          width: pw,
          height: 20,
          rx: 4,
          fill: COL.panel
        }));
        g.appendChild(s("rect", {
          x: pad.l,
          y: y,
          width: bw,
          height: 20,
          rx: 4,
          fill: color,
          opacity: state.iouSelectedCat && state.iouSelectedCat !== item.cat ? 0.45 : 0.9
        }));
        g.appendChild(s("text", {
          x: pad.l + pw + 8,
          y: y + 14,
          fill: COL.fg,
          "font-size": 10.5
        }, fmt(item.mean, 2) + " (" + item.pass + "/" + item.n + ")"));
        g.addEventListener("click", function () {
          state.iouSelectedCat = state.iouSelectedCat === item.cat ? null : item.cat;
          renderIouOverlap();
        });
        svg.appendChild(g);
      })(stats[i], i);
    }

    svg.appendChild(s("text", {
      x: pad.l,
      y: H - 8,
      fill: COL.fg3,
      "font-size": 10
    }, "Bar = mean IoU · label = mean (pass/N at " + state.iouThreshold.toFixed(2) + ")"));

    wrap.appendChild(svg);
  }

  function renderOverlapChart() {
    var wrap = document.getElementById("iou-overlap-chart");
    clear(wrap);
    var ov = DATA.click_target_overlap;
    var W = 1080;
    var H = 200;
    var svg = svgOpen("svg-iou-overlap", W, H, "Click-target overlap pairs and undersized hit-target heights versus 24px minimum");

    // Left section: Overlapping pairs
    svg.appendChild(s("text", { x: 20, y: 22, fill: COL.fg, "font-size": 12, "font-weight": "700" }, "Overlapping Pairs (N = 2)"));
    for (var i = 0; i < ov.overlaps.length; i++) {
      var p = ov.overlaps[i];
      var y = 42 + i * 68;
      var pairColor = p.contained ? COL.rd : COL.am;
      svg.appendChild(s("rect", { x: 20, y: y, width: 490, height: 54, rx: 8, fill: COL.panel, stroke: pairColor, "stroke-width": 1.4 }));
      svg.appendChild(s("text", { x: 34, y: y + 22, fill: COL.fg, "font-size": 12, "font-weight": "700" }, p.id_a + " (" + p.role_a + ")  ∩  " + p.id_b + " (" + p.role_b + ")"));
      svg.appendChild(s("text", { x: 34, y: y + 40, fill: COL.fg2, "font-size": 10.5 }, "overlap " + p.overlap_px + " px · IoU " + p.iou.toFixed(3) + " · coverage " + pct(p.coverage) + (p.contained ? " · CONTAINED" : " · partial")));
      // Coverage mini bar
      svg.appendChild(s("rect", { x: 370, y: y + 20, width: 120, height: 14, rx: 4, fill: COL.bg }));
      svg.appendChild(s("rect", { x: 370, y: y + 20, width: Math.max(4, Math.round(120 * p.coverage)), height: 14, rx: 4, fill: pairColor }));
    }

    // Right section: Undersized hit targets vs 24px min floor
    svg.appendChild(s("text", { x: 550, y: 22, fill: COL.fg, "font-size": 12, "font-weight": "700" }, "Undersized Hit Targets vs. 24 px Floor (N = 2)"));
    var floorX = 550 + 210 + 340 * (24 / 32);
    svg.appendChild(s("line", { x1: floorX, y1: 36, x2: floorX, y2: 170, stroke: COL.em, "stroke-width": 2, "stroke-dasharray": "5 3" }));
    svg.appendChild(s("text", { x: floorX, y: 186, fill: COL.em, "font-size": 10, "text-anchor": "middle" }, "min_size = 24 px"));

    for (var u = 0; u < ov.undersized.length; u++) {
      var t = ov.undersized[u];
      var uy = 54 + u * 62;
      var minDim = Math.min(t.w, t.h);
      var barW = Math.round(340 * (minDim / 32));
      svg.appendChild(s("text", { x: 550, y: uy + 14, fill: COL.fg, "font-size": 11.5, "font-weight": "700" }, t.id + " · " + t.name));
      svg.appendChild(s("text", { x: 550, y: uy + 30, fill: COL.fg3, "font-size": 10 }, t.role + " · " + t.w + "×" + t.h + " px (shortfall " + t.shortfall + " px)"));
      svg.appendChild(s("rect", { x: 760, y: uy + 4, width: 300, height: 22, rx: 4, fill: COL.panel }));
      svg.appendChild(s("rect", { x: 760, y: uy + 4, width: barW, height: 22, rx: 4, fill: COL.rd }));
      svg.appendChild(s("text", { x: 760 + barW + 8, y: uy + 19, fill: COL.rd, "font-size": 10.5, "font-weight": "700" }, minDim + " px"));
    }

    wrap.appendChild(svg);
  }

  function renderIouOverlap() {
    var list = filteredIouDetails();
    var st = calcIouStats(list, state.iouThreshold);
    document.getElementById("iou-threshold-val").textContent = state.iouThreshold.toFixed(2);

    var badge = document.getElementById("iou-verdict-badge");
    badge.textContent = "IoU: " + (st.ok ? "PASS" : "FAIL") + " · OVERLAP: FAIL";
    badge.className = "cgl-badge " + (st.ok ? "cgl-badge--pass" : "cgl-badge--fail");

    // Sync preset chips
    var presetBtns = document.querySelectorAll("[data-iou-preset]");
    for (var i = 0; i < presetBtns.length; i++) {
      var val = parseFloat(presetBtns[i].getAttribute("data-iou-preset"));
      presetBtns[i].setAttribute("aria-pressed", Math.abs(val - state.iouThreshold) < 0.005 ? "true" : "false");
    }

    // KPIs
    var kpis = document.getElementById("iou-kpis");
    clear(kpis);
    kpis.appendChild(makeKpi("Pass Rate", pct(st.rate), st.rate >= 0.65 ? "em" : "rd"));
    kpis.appendChild(makeKpi("Passing", st.passed + "/" + st.n, "cy"));
    kpis.appendChild(makeKpi("Mean IoU", fmt(st.mean, 4), st.mean >= 0.55 ? "em" : "rd"));
    kpis.appendChild(makeKpi("vs 0.50 Base", (st.delta >= 0 ? "+" : "") + pct(st.delta), st.delta >= 0 ? "em" : "am"));

    // Detail box
    var detail = document.getElementById("iou-detail");
    if (state.iouSelectedCat) {
      var catRows = list.filter(function (d) { return d.category === state.iouSelectedCat; });
      var passIds = catRows.filter(function (d) { return d.iou >= state.iouThreshold; }).map(function (d) { return d.id; });
      var failIds = catRows.filter(function (d) { return d.iou < state.iouThreshold; }).map(function (d) { return d.id; });
      detail.textContent = "Category: " + state.iouSelectedCat + " (" + catRows.length + " rows) · pass: [" + (passIds.join(", ") || "none") + "] · fail: [" + (failIds.join(", ") || "none") + "]";
    } else {
      detail.textContent = "Gate rule: PASS iff mean_iou >= 0.55 and pass_rate >= 0.65. Current slice (" + state.iouRes + "): " + (st.ok ? "PASS" : "FAIL") + ". Click a category bar to inspect item IDs.";
    }

    renderIouCurve(list, st);
    renderIouCategoryChart(list);
    renderOverlapChart();

    // Accessible table twin
    var tbl = document.getElementById("iou-table");
    clear(tbl);
    tbl.appendChild(makeTable(
      "DOM/BBox IoU Predictions (" + state.iouRes + ", threshold = " + state.iouThreshold.toFixed(2) + ")",
      ["ID", "Resolution", "Category", "IoU", "Status @ " + state.iouThreshold.toFixed(2)],
      list.map(function (d) {
        var pass = d.iou >= state.iouThreshold;
        return [d.id, d.resolution, d.category, d.iou.toFixed(4), { text: pass ? "PASS" : "FAIL", cls: pass ? "cgl-cell-pass" : "cgl-cell-fail" }];
      })
    ));
    tbl.appendChild(makeTable(
      "Click-Target Overlap Pairs (runs/cua-click-target-overlap-detector/result.json)",
      ["Pair", "Roles", "Overlap px", "IoU", "Coverage", "Contained"],
      DATA.click_target_overlap.overlaps.map(function (p) {
        return [p.id_a + " / " + p.id_b, p.role_a + " / " + p.role_b, String(p.overlap_px), p.iou.toFixed(3), pct(p.coverage), { text: p.contained ? "YES" : "NO", cls: p.contained ? "cgl-cell-fail" : "cgl-cell-warn" }];
      })
    ));
    tbl.appendChild(makeTable(
      "Undersized Hit Targets (min_size = 24 px)",
      ["ID", "Name", "Role", "Size (w×h)", "Shortfall px"],
      DATA.click_target_overlap.undersized.map(function (t) {
        return [t.id, t.name, t.role, t.w + "×" + t.h, { text: String(t.shortfall), cls: "cgl-cell-fail" }];
      })
    ));
  }

  // ---------- LAB 02: A11y Locator Resilience, Decay Curves & Repair Diff ----------
  function renderLocatorHeatmap() {
    var wrap = document.getElementById("loc-heatmap-chart");
    clear(wrap);
    var a11y = DATA.a11y_locator_resilience;
    var locs = state.locKind === "all" ? a11y.locators : a11y.locators.filter(function (l) { return l.kind === state.locKind; });
    var muts = a11y.mutations;
    var W = 540;
    var rowH = 30;
    var pad = { l: 138, t: 32, r: 58, b: 18 };
    var H = pad.t + locs.length * rowH + pad.b;
    var cw = (W - pad.l - pad.r) / muts.length;

    var svg = svgOpen("svg-loc-heatmap", W, H, "Locator resilience heatmap across 8 DOM mutations M1 through M8");

    for (var m = 0; m < muts.length; m++) {
      svg.appendChild(s("text", {
        x: pad.l + m * cw + cw / 2,
        y: 20,
        fill: muts[m].id === "M6" ? COL.am : COL.fg3,
        "font-size": 10.5,
        "font-weight": muts[m].id === "M6" ? "700" : "400",
        "text-anchor": "middle"
      }, muts[m].id));
    }
    svg.appendChild(s("text", { x: W - 28, y: 20, fill: COL.fg3, "font-size": 10, "text-anchor": "middle" }, "rate"));

    for (var r = 0; r < locs.length; r++) {
      var loc = locs[r];
      var y = pad.t + r * rowH;
      svg.appendChild(s("text", {
        x: pad.l - 8,
        y: y + 18,
        fill: COL.fg2,
        "font-size": 10,
        "text-anchor": "end"
      }, loc.name));

      for (var c = 0; c < muts.length; c++) {
        (function (lc, mt, cellVal, cx, cy) {
          var fill = cellVal === "survived" ? "rgba(62,224,168,0.22)" : (cellVal === "ambiguous" ? "rgba(247,185,85,0.28)" : "rgba(255,123,137,0.28)");
          var stroke = (state.locSelectedCell.loc === lc.name && state.locSelectedCell.mut === mt.id) ? COL.cy : (cellVal === "survived" ? COL.em : (cellVal === "ambiguous" ? COL.am : COL.rd));
          var glyph = cellVal === "survived" ? "Y" : (cellVal === "ambiguous" ? "A" : "X");
          var textCol = cellVal === "survived" ? COL.em : (cellVal === "ambiguous" ? COL.am : COL.rd);
          var g = s("g", { style: "cursor:pointer" });
          g.appendChild(s("rect", {
            x: cx + 2,
            y: cy + 3,
            width: cw - 4,
            height: rowH - 6,
            rx: 4,
            fill: fill,
            stroke: stroke,
            "stroke-width": state.locSelectedCell.loc === lc.name && state.locSelectedCell.mut === mt.id ? 2 : 1
          }));
          g.appendChild(s("text", {
            x: cx + cw / 2,
            y: cy + 19,
            fill: textCol,
            "font-size": 11,
            "font-weight": "700",
            "text-anchor": "middle"
          }, glyph));
          g.addEventListener("click", function () {
            state.locSelectedCell = { loc: lc.name, mut: mt.id };
            renderLocatorDecay();
          });
          svg.appendChild(g);
        })(loc, muts[c], loc.cells[c], pad.l + c * cw, y);
      }

      svg.appendChild(s("text", {
        x: W - 28,
        y: y + 18,
        fill: loc.rate === 100 ? COL.em : (loc.rate >= 75 ? COL.fg : COL.rd),
        "font-size": 10.5,
        "font-weight": "700",
        "text-anchor": "middle"
      }, loc.rate.toFixed(0) + "%"));
    }

    wrap.appendChild(svg);
  }

  function renderDecayChart() {
    var wrap = document.getElementById("loc-decay-chart");
    clear(wrap);
    var dec = DATA.selector_stability_decay;
    var W = 540;
    var H = 240;
    var pad = { l: 48, r: 24, t: 20, b: 36 };
    var pw = W - pad.l - pad.r;
    var ph = H - pad.t - pad.b;

    var svg = svgOpen("svg-loc-decay", W, H, "Selector stability decay curve across simulated DOM revisions 0 through 3");

    var ys = [0, 0.25, 0.50, 0.60, 0.75, 1.0];
    for (var yi = 0; yi < ys.length; yi++) {
      var yv = ys[yi];
      var yy = pad.t + ph * (1 - yv);
      var isGate = Math.abs(yv - dec.gate.min_survival) < 0.001;
      svg.appendChild(s("line", {
        x1: pad.l,
        y1: yy,
        x2: pad.l + pw,
        y2: yy,
        stroke: isGate ? COL.em : COL.grid,
        "stroke-width": isGate ? 1.6 : 1,
        "stroke-dasharray": isGate ? "5 4" : null
      }));
      svg.appendChild(s("text", {
        x: pad.l - 6,
        y: yy + 4,
        fill: isGate ? COL.em : COL.fg3,
        "font-size": 10,
        "text-anchor": "end"
      }, Math.round(yv * 100) + "%"));
    }

    var pts = [];
    for (var i = 0; i < dec.per_revision.length; i++) {
      var rev = dec.per_revision[i];
      var x = pad.l + (pw * i) / (dec.per_revision.length - 1);
      var y = pad.t + ph * (1 - rev.survival_rate);
      pts.push(x.toFixed(1) + "," + y.toFixed(1));
    }

    svg.appendChild(s("polyline", { points: pts.join(" "), fill: "none", stroke: COL.cy, "stroke-width": 2.8 }));

    for (var j = 0; j < dec.per_revision.length; j++) {
      var rv = dec.per_revision[j];
      var px = pad.l + (pw * j) / (dec.per_revision.length - 1);
      var py = pad.t + ph * (1 - rv.survival_rate);
      var below = rv.survival_rate < dec.gate.min_survival;
      svg.appendChild(s("circle", { cx: px, cy: py, r: 6, fill: below ? COL.rd : COL.cy, stroke: COL.bg, "stroke-width": 2 }));
      svg.appendChild(s("text", {
        x: px,
        y: below ? py + 18 : py - 11,
        fill: below ? COL.rd : COL.fg,
        "font-size": 10.5,
        "font-weight": "700",
        "text-anchor": "middle"
      }, pct(rv.survival_rate, 0) + " (" + rv.alive + "/5)"));
      svg.appendChild(s("text", { x: px, y: pad.t + ph + 18, fill: COL.fg3, "font-size": 10.5, "text-anchor": "middle" }, "rev " + rv.revision));
    }

    svg.appendChild(s("text", { x: pad.l + pw / 2, y: H - 4, fill: COL.fg2, "font-size": 10, "text-anchor": "middle" }, "Simulated DOM Revision (pooled gate floor = 60%)"));
    wrap.appendChild(svg);
  }

  function renderRepairChart() {
    var wrap = document.getElementById("loc-repair-chart");
    clear(wrap);
    var reps = DATA.selector_repair_diff.repairs;
    var filtered = state.repVerdict === "all" ? reps : reps.filter(function (r) { return r.verdict === state.repVerdict; });
    var W = 1080;
    var rowH = 38;
    var pad = { l: 210, r: 220, t: 28, b: 22 };
    var H = pad.t + Math.max(1, filtered.length) * rowH + pad.b;
    var pw = W - pad.l - pad.r;
    var zeroX = pad.l + pw * (2 / 6); // range -2 .. +4

    var svg = svgOpen("svg-loc-repair", W, H, "Selector repair diff tier delta chart across proposals s1 through s8");

    // Zero axis
    svg.appendChild(s("line", { x1: zeroX, y1: pad.t - 6, x2: zeroX, y2: H - pad.b, stroke: COL.axis, "stroke-width": 1.5 }));
    [-2, 0, 2, 4].forEach(function (tick) {
      var tx = pad.l + pw * ((tick + 2) / 6);
      svg.appendChild(s("text", { x: tx, y: 16, fill: COL.fg3, "font-size": 10, "text-anchor": "middle" }, (tick > 0 ? "+" : "") + tick + " tier"));
    });

    for (var i = 0; i < filtered.length; i++) {
      var r = filtered[i];
      var y = pad.t + i * rowH + 6;
      var col = r.verdict === "adopt" ? COL.em : (r.verdict === "review" ? COL.am : (r.verdict === "reject" ? COL.rd : COL.pu));
      var endX = pad.l + pw * ((r.tier_delta + 2) / 6);
      var bx = Math.min(zeroX, endX);
      var bw = Math.max(6, Math.abs(endX - zeroX));

      svg.appendChild(s("text", { x: pad.l - 10, y: y + 17, fill: COL.fg, "font-size": 11, "text-anchor": "end" }, r.id + " · " + r.element));
      svg.appendChild(s("rect", { x: bx, y: y + 3, width: bw, height: 18, rx: 4, fill: col }));
      svg.appendChild(s("text", {
        x: W - pad.r + 10,
        y: y + 17,
        fill: col,
        "font-size": 10.5,
        "font-weight": "700"
      }, r.verdict.toUpperCase() + " (" + r.before_strategy + "→" + r.after_strategy + ", conf " + Math.round(r.confidence * 100) + "%)"));
    }

    wrap.appendChild(svg);
  }

  function renderLocatorDecay() {
    var dec = DATA.selector_stability_decay;
    var kpis = document.getElementById("loc-kpis");
    clear(kpis);
    kpis.appendChild(makeKpi("Pooled Survival", pct(dec.pooled.survival_rate), "em"));
    kpis.appendChild(makeKpi("Stable / Broken", dec.pooled.n_stable + " / " + dec.pooled.n_broken, "cy"));
    kpis.appendChild(makeKpi("Mean 1st Break", fmt(dec.pooled.mean_first_break, 2), "am"));

    // Selected heatmap cell detail
    var selLoc = DATA.a11y_locator_resilience.locators.filter(function (l) { return l.name === state.locSelectedCell.loc; })[0] || DATA.a11y_locator_resilience.locators[0];
    var mIdx = 0;
    for (var i = 0; i < DATA.a11y_locator_resilience.mutations.length; i++) {
      if (DATA.a11y_locator_resilience.mutations[i].id === state.locSelectedCell.mut) {
        mIdx = i;
      }
    }
    var selMut = DATA.a11y_locator_resilience.mutations[mIdx];
    document.getElementById("loc-detail").textContent =
      selLoc.name + " (" + selLoc.expr + ") × " + selMut.id + " (" + selMut.label + ") => " + selLoc.cells[mIdx].toUpperCase();

    renderLocatorHeatmap();
    renderDecayChart();
    renderRepairChart();

    var tbl = document.getElementById("loc-table");
    clear(tbl);
    tbl.appendChild(makeTable(
      "A11y Locator Resilience Matrix (runs/a11y-locator-resilience/results.json)",
      ["Locator", "Kind", "Expression", "Survived", "Rate", "1st Broken"],
      DATA.a11y_locator_resilience.locators.map(function (l) {
        return [l.name, l.kind, l.expr, l.survived + "/" + l.pairs, l.rate.toFixed(1) + "%", l.first_broken || "none"];
      })
    ));
    tbl.appendChild(makeTable(
      "Selector Stability Decay per Revision (runs/selector-stability-decay/report.json)",
      ["Revision", "Alive", "Broken", "Survival Rate"],
      dec.per_revision.map(function (rv) {
        var below = rv.survival_rate < dec.gate.min_survival;
        return ["rev " + rv.revision, String(rv.alive), String(rv.broken), { text: pct(rv.survival_rate), cls: below ? "cgl-cell-fail" : "cgl-cell-pass" }];
      })
    ));
    tbl.appendChild(makeTable(
      "Selector Repair Diff Proposals (runs/selector-repair-diff/results.json)",
      ["ID", "Element", "Page", "Before", "After", "Tier Δ", "Conf", "Verdict"],
      DATA.selector_repair_diff.repairs.map(function (r) {
        var cls = r.verdict === "adopt" ? "cgl-cell-pass" : (r.verdict === "review" ? "cgl-cell-warn" : (r.verdict === "reject" ? "cgl-cell-fail" : "cgl-cell-pu"));
        return [r.id, r.element, r.page, r.before, r.after, (r.tier_delta > 0 ? "+" : "") + r.tier_delta, Math.round(r.confidence * 100) + "%", { text: r.verdict, cls: cls }];
      })
    ));
  }

  // ---------- LAB 03: Trajectory Failure Taxonomy & DOM Action Diff ----------
  function buildTaxCatChips() {
    var box = document.getElementById("tax-cat-chips");
    clear(box);
    var cats = Object.keys(DATA.trajectory_failure_taxonomy.categories);
    var items = ["all"].concat(cats);
    for (var i = 0; i < items.length; i++) {
      (function (cat) {
        var label = cat === "all" ? "All classes (7)" : cat;
        var btn = h("button", {
          type: "button",
          class: "cgl-chip",
          "data-tax-cat": cat,
          "aria-pressed": state.taxCat === cat ? "true" : "false"
        }, label);
        btn.addEventListener("click", function () {
          state.taxCat = cat;
          renderTrajectoryDiff();
        });
        box.appendChild(btn);
      })(items[i]);
    }
  }

  function renderTaxBarChart() {
    var wrap = document.getElementById("tax-bar-chart");
    clear(wrap);
    var cats = DATA.trajectory_failure_taxonomy.categories;
    var keys = Object.keys(cats).sort(function (a, b) { return cats[b].count - cats[a].count || a.localeCompare(b); });
    var W = 540;
    var rowH = 30;
    var pad = { l: 158, r: 94, t: 16, b: 18 };
    var H = pad.t + keys.length * rowH + pad.b;
    var pw = W - pad.l - pad.r;
    var maxCnt = 2;

    var svg = svgOpen("svg-tax-bars", W, H, "Trajectory failure taxonomy category counts across 8 failed steps");
    for (var i = 0; i < keys.length; i++) {
      (function (k, idx) {
        var item = cats[k];
        var y = pad.t + idx * rowH + 4;
        var active = state.taxCat === "all" || state.taxCat === k;
        var col = item.count >= 2 ? COL.rd : COL.am;
        var bw = Math.max(8, pw * (item.count / maxCnt));
        var g = s("g", { style: "cursor:pointer", opacity: active ? 1 : 0.35 });
        g.appendChild(s("text", { x: pad.l - 8, y: y + 15, fill: COL.fg2, "font-size": 10.5, "text-anchor": "end" }, k));
        g.appendChild(s("rect", { x: pad.l, y: y, width: pw, height: 20, rx: 4, fill: COL.panel }));
        g.appendChild(s("rect", { x: pad.l, y: y, width: bw, height: 20, rx: 4, fill: col }));
        g.appendChild(s("text", { x: pad.l + pw + 8, y: y + 14, fill: COL.fg, "font-size": 10.5 }, item.count + " (" + pct(item.share_of_failed_steps) + ")"));
        g.addEventListener("click", function () {
          state.taxCat = state.taxCat === k ? "all" : k;
          renderTrajectoryDiff();
        });
        svg.appendChild(g);
      })(keys[i], i);
    }
    wrap.appendChild(svg);
  }

  function renderTaxTrajChart() {
    var wrap = document.getElementById("tax-traj-chart");
    clear(wrap);
    var trajs = DATA.trajectory_failure_taxonomy.trajectories;
    var W = 540;
    var rowH = 34;
    var pad = { l: 132, r: 62, t: 20, b: 28 };
    var H = pad.t + trajs.length * rowH + pad.b;
    var pw = W - pad.l - pad.r;
    var maxSteps = 7;

    var svg = svgOpen("svg-tax-traj", W, H, "Trajectory step timeline showing clean runs and first failure step markers");

    for (var sIdx = 1; sIdx <= maxSteps; sIdx++) {
      var gx = pad.l + (pw * sIdx) / maxSteps;
      svg.appendChild(s("line", { x1: gx, y1: pad.t, x2: gx, y2: H - pad.b, stroke: COL.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: gx, y: H - 10, fill: COL.fg3, "font-size": 9.5, "text-anchor": "middle" }, "s" + sIdx));
    }

    for (var i = 0; i < trajs.length; i++) {
      (function (tr, idx) {
        var y = pad.t + idx * rowH + 8;
        var matchesCat = state.taxCat === "all" || tr.failed_categories.indexOf(state.taxCat) !== -1;
        var col = tr.n_failures === 0 ? COL.em : COL.rd;
        var bw = (pw * tr.n_steps) / maxSteps;
        var g = s("g", { style: "cursor:pointer", opacity: matchesCat ? 1 : 0.28 });
        g.appendChild(s("text", {
          x: pad.l - 8,
          y: y + 13,
          fill: state.taxSelectedTraj === tr.id ? COL.cy : COL.fg2,
          "font-size": 10.5,
          "font-weight": state.taxSelectedTraj === tr.id ? "700" : "400",
          "text-anchor": "end"
        }, tr.id + " · " + tr.task));
        g.appendChild(s("rect", { x: pad.l, y: y, width: bw, height: 18, rx: 4, fill: col, opacity: 0.72 }));
        if (tr.first_failure_step !== null) {
          var fx = pad.l + (pw * tr.first_failure_step) / maxSteps;
          var cy = y + 9;
          g.appendChild(s("polygon", {
            points: fx + "," + (cy - 6) + " " + (fx + 6) + "," + cy + " " + fx + "," + (cy + 6) + " " + (fx - 6) + "," + cy,
            fill: COL.am,
            stroke: COL.bg,
            "stroke-width": 1.2
          }));
        }
        g.appendChild(s("text", { x: pad.l + pw + 8, y: y + 13, fill: col, "font-size": 10.5, "font-weight": "700" }, tr.n_failures + " fail"));
        g.addEventListener("click", function () {
          state.taxSelectedTraj = tr.id;
          renderTrajectoryDiff();
        });
        svg.appendChild(g);
      })(trajs[i], i);
    }
    wrap.appendChild(svg);
  }

  function renderDiffChart() {
    var wrap = document.getElementById("tax-diff-chart");
    clear(wrap);
    var rows = DATA.dom_action_diff.rows;
    var filtered = state.diffVerdict === "all" ? rows : rows.filter(function (r) { return r.verdict === state.diffVerdict; });
    var W = 1080;
    var H = 132;
    var pad = { l: 24, r: 24, t: 26, b: 36 };
    var cw = (W - pad.l - pad.r) / Math.max(1, filtered.length);

    var svg = svgOpen("svg-tax-diff", W, H, "DOM action diff alignment strip across baseline and candidate traces");
    for (var i = 0; i < filtered.length; i++) {
      var r = filtered[i];
      var x = pad.l + i * cw + 3;
      var w = Math.max(24, cw - 6);
      var col = r.verdict === "SAME" ? COL.em : (r.verdict === "CHANGED" ? COL.am : COL.pu);
      svg.appendChild(s("rect", { x: x, y: pad.t, width: w, height: 64, rx: 6, fill: COL.panel, stroke: col, "stroke-width": 1.6 }));
      svg.appendChild(s("text", { x: x + w / 2, y: pad.t + 20, fill: col, "font-size": 11, "font-weight": "700", "text-anchor": "middle" }, "r" + r.row));
      svg.appendChild(s("text", { x: x + w / 2, y: pad.t + 38, fill: COL.fg, "font-size": 9, "text-anchor": "middle" }, r.verdict === "CANDIDATE_ONLY" ? "CAND+" : r.verdict));
      svg.appendChild(s("text", { x: x + w / 2, y: pad.t + 54, fill: COL.fg3, "font-size": 8.5, "text-anchor": "middle" }, r.diffs.length ? r.diffs.join(",") : "—"));
    }
    svg.appendChild(s("text", { x: W / 2, y: H - 10, fill: COL.fg2, "font-size": 10.5, "text-anchor": "middle" },
      "base-checkout-7 (12 steps) vs. cand-checkout-7 (13 steps) · match rate " + DATA.dom_action_diff.match_rate_pct.toFixed(1) + "%"));
    wrap.appendChild(svg);
  }

  function renderTrajectoryDiff() {
    var tax = DATA.trajectory_failure_taxonomy;
    var diff = DATA.dom_action_diff;
    document.getElementById("diff-safe-title").textContent = diff.title;

    var kpis = document.getElementById("tax-kpis");
    clear(kpis);
    kpis.appendChild(makeKpi("Total Steps", String(tax.census.n_steps), "cy"));
    kpis.appendChild(makeKpi("Failed Steps", String(tax.census.n_failed_steps), "rd"));
    kpis.appendChild(makeKpi("Clean Traj", tax.census.zero_failure_trajectories + "/" + tax.census.n_trajectories, "em"));

    var sel = tax.trajectories.filter(function (t) { return t.id === state.taxSelectedTraj; })[0] || tax.trajectories[0];
    document.getElementById("tax-detail").textContent =
      sel.id + " (" + sel.task + ") · steps " + sel.n_steps + " · failures " + sel.n_failures +
      " · first_failure_step " + (sel.first_failure_step === null ? "none" : sel.first_failure_step) +
      " · categories: " + (sel.failed_categories.join(", ") || "none");

    buildTaxCatChips();
    renderTaxBarChart();
    renderTaxTrajChart();
    renderDiffChart();

    var tbl = document.getElementById("tax-table");
    clear(tbl);
    tbl.appendChild(makeTable(
      "CUA Failure Trajectories (runs/cua-trajectory-failure-taxonomy/result.json)",
      ["ID", "Task", "Steps", "Failures", "1st Failure", "Categories"],
      tax.trajectories.map(function (t) {
        return [t.id, t.task, String(t.n_steps), { text: String(t.n_failures), cls: t.n_failures === 0 ? "cgl-cell-pass" : "cgl-cell-fail" }, t.first_failure_step === null ? "none" : "step " + t.first_failure_step, t.failed_categories.join(", ") || "none"];
      })
    ));
    tbl.appendChild(makeTable(
      "DOM Action Diff Rows (runs/dom-action-diff-viewer/results.json)",
      ["Row", "Verdict", "Changed Fields"],
      diff.rows.map(function (r) {
        var cls = r.verdict === "SAME" ? "cgl-cell-pass" : (r.verdict === "CHANGED" ? "cgl-cell-warn" : "cgl-cell-pu");
        return ["row " + r.row, { text: r.verdict, cls: cls }, r.diffs.join(", ") || "—"];
      })
    ));
  }

  // ---------- LAB 04: Form Recovery, Focus Order & Multi-Tab Switch Matrix ----------
  function renderFormChart() {
    var wrap = document.getElementById("rec-form-chart");
    clear(wrap);
    var pf = DATA.form_error_recovery.per_field;
    var fields = state.recField === "all" ? DATA.form_error_recovery.fields : [state.recField];
    var W = 540;
    var H = 230;
    var pad = { l: 48, r: 20, t: 22, b: 40 };
    var pw = W - pad.l - pad.r;
    var ph = H - pad.t - pad.b;

    var svg = svgOpen("svg-rec-form", W, H, "Form validation error-recovery grouped bar chart for focus, capture, and convergence rates");

    [0, 0.25, 0.50, 0.75, 1.0].forEach(function (yv) {
      var yy = pad.t + ph * (1 - yv);
      svg.appendChild(s("line", { x1: pad.l, y1: yy, x2: pad.l + pw, y2: yy, stroke: COL.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: pad.l - 6, y: yy + 4, fill: COL.fg3, "font-size": 10, "text-anchor": "end" }, Math.round(yv * 100) + "%"));
    });

    var groupW = pw / fields.length;
    for (var i = 0; i < fields.length; i++) {
      var f = fields[i];
      var d = pf[f];
      var gx = pad.l + i * groupW + groupW * 0.16;
      var bw = Math.min(34, (groupW * 0.68) / 3 - 4);
      var metrics = [
        { val: d.focus_rate, col: COL.cy },
        { val: d.capture_rate, col: COL.am },
        { val: d.convergence_rate, col: COL.em }
      ];
      for (var m = 0; m < metrics.length; m++) {
        var bx = gx + m * (bw + 4);
        var bh = ph * metrics[m].val;
        svg.appendChild(s("rect", { x: bx, y: pad.t + ph - bh, width: bw, height: Math.max(2, bh), rx: 4, fill: metrics[m].col }));
        svg.appendChild(s("text", { x: bx + bw / 2, y: pad.t + ph - bh - 5, fill: metrics[m].col, "font-size": 9.5, "text-anchor": "middle" }, Math.round(metrics[m].val * 100) + "%"));
      }
      svg.appendChild(s("text", { x: pad.l + i * groupW + groupW / 2, y: pad.t + ph + 18, fill: COL.fg, "font-size": 11, "font-weight": "700", "text-anchor": "middle" }, f + " (n=" + d.episodes + ")"));
    }
    svg.appendChild(s("text", { x: pad.l + pw / 2, y: H - 6, fill: COL.fg3, "font-size": 9.5, "text-anchor": "middle" }, "Bars: Focus · Message Capture · Convergence"));
    wrap.appendChild(svg);
  }

  function renderFocusChart() {
    var wrap = document.getElementById("rec-focus-chart");
    clear(wrap);
    var W = 540;
    var H = 205;
    var svg = svgOpen("svg-rec-focus", W, H, "Focus-order trap cycle n05 to n06 to n08, escaped cycle, and heading skip h2 to h4");

    var pos = {
      n05: { x: 110, y: 110, col: COL.rd },
      n06: { x: 220, y: 52, col: COL.rd },
      n08: { x: 220, y: 162, col: COL.rd },
      n04: { x: 325, y: 66, col: COL.cy },
      n07: { x: 325, y: 148, col: COL.cy }
    };

    // Escaped edges
    [["n06", "n04"], ["n04", "n07"], ["n07", "n06"]].forEach(function (e) {
      svg.appendChild(s("line", { x1: pos[e[0]].x, y1: pos[e[0]].y, x2: pos[e[1]].x, y2: pos[e[1]].y, stroke: COL.cy, "stroke-width": 2, "stroke-dasharray": "5 3" }));
    });
    // Trap edges
    [["n05", "n06"], ["n06", "n08"], ["n08", "n05"]].forEach(function (e) {
      svg.appendChild(s("line", { x1: pos[e[0]].x, y1: pos[e[0]].y, x2: pos[e[1]].x, y2: pos[e[1]].y, stroke: COL.rd, "stroke-width": 2.6 }));
    });

    Object.keys(pos).forEach(function (id) {
      var p = pos[id];
      svg.appendChild(s("circle", { cx: p.x, cy: p.y, r: 20, fill: COL.panel, stroke: p.col, "stroke-width": 2.4 }));
      svg.appendChild(s("text", { x: p.x, y: p.y + 4, fill: COL.fg, "font-size": 11, "font-weight": "700", "text-anchor": "middle" }, id));
    });

    // Heading skip mini card
    svg.appendChild(s("rect", { x: 378, y: 38, width: 146, height: 122, rx: 10, fill: COL.panel, stroke: COL.am, "stroke-width": 1.6 }));
    svg.appendChild(s("text", { x: 451, y: 64, fill: COL.am, "font-size": 10.5, "font-weight": "700", "text-anchor": "middle" }, "HEADING SKIP"));
    svg.appendChild(s("text", { x: 451, y: 92, fill: COL.fg, "font-size": 12, "text-anchor": "middle" }, "hd02 (h2) → hd03 (h4)"));
    svg.appendChild(s("text", { x: 451, y: 116, fill: COL.rd, "font-size": 10.5, "text-anchor": "middle" }, "missing level: h3"));
    svg.appendChild(s("text", { x: 451, y: 142, fill: COL.fg3, "font-size": 9.5, "text-anchor": "middle" }, "unreached: 1 node"));

    svg.appendChild(s("text", { x: 185, y: 192, fill: COL.rd, "font-size": 10, "text-anchor": "middle" }, "TRAP: n05→n06→n08→n05 (no escape)"));
    wrap.appendChild(svg);
  }

  function renderTabConfusionChart() {
    var wrap = document.getElementById("rec-tab-chart");
    clear(wrap);
    var mt = DATA.multi_tab_context_switch;
    var W = 1080;
    var H = 200;
    var svg = svgOpen("svg-rec-tabs", W, H, "Multi-tab context-switch confusion matrix and per-session wrong-tab rates versus 25 percent budget");

    // Left: 3x3 confusion matrix
    svg.appendChild(s("text", { x: 24, y: 22, fill: COL.fg, "font-size": 12, "font-weight": "700" }, "Intent → Actual Confusion Matrix"));
    var tabs = ["t0", "t1", "t2"];
    var cell = 44;
    var ox = 72;
    var oy = 46;
    for (var ti = 0; ti < tabs.length; ti++) {
      svg.appendChild(s("text", { x: ox + ti * cell + cell / 2, y: oy - 8, fill: COL.fg3, "font-size": 10.5, "text-anchor": "middle" }, "act " + tabs[ti]));
      svg.appendChild(s("text", { x: ox - 10, y: oy + ti * cell + cell / 2 + 4, fill: COL.fg3, "font-size": 10.5, "text-anchor": "end" }, "int " + tabs[ti]));
      for (var tj = 0; tj < tabs.length; tj++) {
        var cnt = 0;
        for (var ci = 0; ci < mt.confusion.length; ci++) {
          if (mt.confusion[ci].intent === tabs[ti] && mt.confusion[ci].actual === tabs[tj]) {
            cnt = mt.confusion[ci].count;
          }
        }
        var col = cnt > 0 ? COL.rd : COL.panel;
        svg.appendChild(s("rect", { x: ox + tj * cell + 2, y: oy + ti * cell + 2, width: cell - 4, height: cell - 4, rx: 6, fill: cnt > 0 ? "rgba(255,123,137,0.3)" : col, stroke: cnt > 0 ? COL.rd : COL.grid, "stroke-width": 1.4 }));
        svg.appendChild(s("text", { x: ox + tj * cell + cell / 2, y: oy + ti * cell + cell / 2 + 5, fill: cnt > 0 ? COL.rd : COL.fg3, "font-size": cnt > 0 ? 14 : 11, "font-weight": cnt > 0 ? "700" : "400", "text-anchor": "middle" }, String(cnt)));
      }
    }

    // Right: Per-session wrong-tab rate vs 25% budget
    svg.appendChild(s("text", { x: 310, y: 22, fill: COL.fg, "font-size": 12, "font-weight": "700" }, "Per-Session Wrong-Tab Rate vs. 25% Budget (N = 3)"));
    var bx0 = 490;
    var bwMax = 420;
    var budgetX = bx0 + bwMax * 0.25;
    svg.appendChild(s("line", { x1: budgetX, y1: 36, x2: budgetX, y2: 170, stroke: COL.am, "stroke-width": 1.8, "stroke-dasharray": "5 3" }));
    svg.appendChild(s("text", { x: budgetX, y: 186, fill: COL.am, "font-size": 10, "text-anchor": "middle" }, "25% budget"));

    for (var si = 0; si < mt.sessions.length; si++) {
      var ses = mt.sessions[si];
      var sy = 48 + si * 42;
      var scol = ses.within_budget ? COL.em : COL.rd;
      var sw = Math.max(4, bwMax * ses.wrong_rate);
      svg.appendChild(s("text", { x: bx0 - 12, y: sy + 16, fill: COL.fg, "font-size": 11, "text-anchor": "end" }, ses.session_id + " · " + ses.task_id));
      svg.appendChild(s("rect", { x: bx0, y: sy + 2, width: bwMax, height: 22, rx: 4, fill: COL.panel }));
      svg.appendChild(s("rect", { x: bx0, y: sy + 2, width: sw, height: 22, rx: 4, fill: scol }));
      svg.appendChild(s("text", { x: bx0 + bwMax + 10, y: sy + 17, fill: scol, "font-size": 10.5, "font-weight": "700" }, pct(ses.wrong_rate, 0) + (ses.unrecovered > 0 ? " · UNRECOVERED" : (ses.recovered > 0 ? " · rec " + ses.mean_latency.toFixed(1) + "s" : " · OK"))));
    }
    wrap.appendChild(svg);
  }

  function renderRecoveryMatrix() {
    var foc = DATA.focus_order_verifier.census;
    var fkpis = document.getElementById("rec-focus-kpis");
    clear(fkpis);
    fkpis.appendChild(makeKpi("Traps / Cycles", foc.traps + " / " + foc.cycles, "rd"));
    fkpis.appendChild(makeKpi("Heading Skips", String(foc.heading_skips), "am"));
    fkpis.appendChild(makeKpi("Unreached", String(foc.unreached_focusable), "cy"));

    document.getElementById("rec-detail").textContent =
      "Multi-tab FAIL reasons: " + DATA.multi_tab_context_switch.reasons.join(" · ");

    renderFormChart();
    renderFocusChart();
    renderTabConfusionChart();

    var episodes = state.recField === "all"
      ? DATA.form_error_recovery.episodes
      : DATA.form_error_recovery.episodes.filter(function (e) { return e.field === state.recField; });

    var tbl = document.getElementById("rec-table");
    clear(tbl);
    tbl.appendChild(makeTable(
      "Form Error-Recovery Episodes (runs/cua-form-error-recovery/envelope.json)",
      ["Episode", "Field", "Attempts", "Focus Rate", "Capture Rate", "Converged", "Retries"],
      episodes.map(function (e) {
        return [e.episode_id, e.field, String(e.attempts), pct(e.focus_rate), pct(e.capture_rate), { text: e.converged ? "YES" : "NO", cls: e.converged ? "cgl-cell-pass" : "cgl-cell-fail" }, e.retries_to_fix === null ? "n/a" : String(e.retries_to_fix)];
      })
    ));
    tbl.appendChild(makeTable(
      "Focus-Order Cycles (runs/cua-focus-order-verifier/result.json)",
      ["Cycle Path", "Length", "Escaped", "Trap"],
      DATA.focus_order_verifier.cycles.map(function (c) {
        return [c.ids.join(" → "), String(c.length), c.escaped ? "yes" : "no", { text: c.trap ? "TRAP" : "ok", cls: c.trap ? "cgl-cell-fail" : "cgl-cell-pass" }];
      })
    ));
    tbl.appendChild(makeTable(
      "Multi-Tab Sessions (runs/cua-multi-tab-context-switch/envelope.json)",
      ["Session", "Task", "Tabs", "Actions", "Wrong", "Wrong Rate", "Unrecovered", "Budget"],
      DATA.multi_tab_context_switch.sessions.map(function (ses) {
        return [ses.session_id, ses.task_id, ses.tabs.join(","), String(ses.actions), String(ses.wrong), pct(ses.wrong_rate), String(ses.unrecovered), { text: ses.within_budget ? "PASS" : "FAIL", cls: ses.within_budget ? "cgl-cell-pass" : "cgl-cell-fail" }];
      })
    ));
  }

  // ---------- Event Bindings ----------
  function bindControls() {
    var slider = document.getElementById("iou-threshold");
    slider.addEventListener("input", function () {
      state.iouThreshold = parseFloat(slider.value);
      renderIouOverlap();
    });

    var presets = document.querySelectorAll("[data-iou-preset]");
    for (var i = 0; i < presets.length; i++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          var v = parseFloat(btn.getAttribute("data-iou-preset"));
          state.iouThreshold = v;
          slider.value = v.toFixed(2);
          renderIouOverlap();
        });
      })(presets[i]);
    }

    function bindGroup(attr, onPick) {
      var btns = document.querySelectorAll("[" + attr + "]");
      for (var j = 0; j < btns.length; j++) {
        (function (btn) {
          btn.addEventListener("click", function () {
            var val = btn.getAttribute(attr);
            for (var k = 0; k < btns.length; k++) {
              btns[k].setAttribute("aria-pressed", btns[k] === btn ? "true" : "false");
            }
            onPick(val);
          });
        })(btns[j]);
      }
    }

    bindGroup("data-iou-res", function (v) { state.iouRes = v; renderIouOverlap(); });
    bindGroup("data-loc-kind", function (v) { state.locKind = v; renderLocatorDecay(); });
    bindGroup("data-rep-verdict", function (v) { state.repVerdict = v; renderLocatorDecay(); });
    bindGroup("data-diff-verdict", function (v) { state.diffVerdict = v; renderTrajectoryDiff(); });
    bindGroup("data-rec-field", function (v) { state.recField = v; renderRecoveryMatrix(); });

    // Exports
    var expBtns = document.querySelectorAll("[data-export][data-lab]");
    for (var e = 0; e < expBtns.length; e++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          var lab = btn.getAttribute("data-lab");
          var kind = btn.getAttribute("data-export");
          var statusId = lab === "iou-overlap" ? "iou-status" : (lab === "locator-decay" ? "loc-status" : (lab === "trajectory-diff" ? "tax-status" : "rec-status"));
          var pack = buildExport(lab, kind);
          downloadBlob(pack.name, pack.body, pack.mime, document.getElementById(statusId));
        });
      })(expBtns[e]);
    }

    // Copy CLI buttons
    var copyBtns = document.querySelectorAll("[data-copy-target]");
    for (var c = 0; c < copyBtns.length; c++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          var target = document.getElementById(btn.getAttribute("data-copy-target"));
          if (!target) {
            return;
          }
          var txt = target.textContent || "";
          var orig = btn.textContent;
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(txt).then(function () {
              btn.textContent = "Copied!";
              setTimeout(function () { btn.textContent = orig; }, 1400);
            }).catch(function () {
              btn.textContent = "Select & Copy";
              setTimeout(function () { btn.textContent = orig; }, 1400);
            });
          } else {
            btn.textContent = "Select & Copy";
            setTimeout(function () { btn.textContent = orig; }, 1400);
          }
        });
      })(copyBtns[c]);
    }
  }

  bindTabs();
  bindControls();
  renderIouOverlap();
  renderLocatorDecay();
  renderTrajectoryDiff();
  renderRecoveryMatrix();
})();
