/* calibration-pareto-safety-eval-lab.js -- PF-46 / W97-2 zero-CDN interactive controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.CALIBRATION_PARETO_SAFETY_DATA;
  if (!DATA) {
    return;
  }

  var SVG_NS = "http://www.w3.org/2000/svg";
  var COLORS = {
    bg: "#07090e",
    panel: "#0e131c",
    panel2: "#131a25",
    grid: "#233046",
    fg: "#eef2f8",
    fg2: "#c4cede",
    fg3: "#99a9c2",
    em: "#3ee0a8",
    cy: "#3ad6f2",
    am: "#f7b955",
    pu: "#b794ff",
    rd: "#ff8593"
  };

  var state = {
    activeTab: "cal-ci-confusion-lab",
    calFilter: "all",
    calSearch: "",
    calEceGate: 0.10,
    jkFilter: "all",
    jkSearch: "",
    jkContamGate: 10,
    prFilter: "all",
    prSearch: "",
    prAccFloor: 80,
    sfFilter: "all",
    sfSearch: "",
    sfInjFloor: 95
  };

  var exportRows = {
    "cal-ci-confusion-lab": [],
    "judge-kappa-contam-lab": [],
    "pareto-retry-lab": [],
    "safety-halluc-firewall-lab": []
  };

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function svgEl(tag, attrs, text) {
    var node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        node.setAttribute(k, String(attrs[k]));
      });
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function clearNode(node) {
    if (!node) {
      return;
    }
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function shortLabel(s, maxLen) {
    var t = String(s || "");
    if (t.length > maxLen) {
      return t.slice(0, maxLen - 1) + "\u2026";
    }
    return t;
  }

  function safeCsvCell(val) {
    var s = String(val === undefined || val === null ? "" : val);
    if (/^[=+\-@\t\r]/.test(s)) {
      s = "'" + s;
    }
    if (/[",\n\r]/.test(s)) {
      return '"' + s.replace(/"/g, '""') + '"';
    }
    return s;
  }

  function downloadBlob(filename, content, mimeType) {
    var blob = new Blob([content], { type: mimeType });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.setAttribute("href", url);
    a.setAttribute("download", filename);
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 500);
  }

  function announce(id, msg) {
    var node = document.getElementById(id);
    if (node) {
      node.textContent = msg;
    }
  }

  function makeKpi(value, label, toneClass) {
    var card = el("div", "cps-kpi");
    card.appendChild(el("span", "cps-kpi-val" + (toneClass ? " " + toneClass : ""), value));
    card.appendChild(el("span", "cps-kpi-label", label));
    return card;
  }

  function makeSvgRoot(w, h, idPrefix, titleText, descText) {
    var titleId = idPrefix + "-title";
    var descId = idPrefix + "-desc";
    var svg = svgEl("svg", {
      viewBox: "0 0 " + w + " " + h,
      role: "img",
      "aria-labelledby": titleId,
      "aria-describedby": descId
    });
    svg.appendChild(svgEl("title", { id: titleId }, titleText));
    svg.appendChild(svgEl("desc", { id: descId }, descText));
    return svg;
  }

  function bindChipGroup(attrName, stateKey, onChange) {
    var buttons = Array.prototype.slice.call(document.querySelectorAll("[" + attrName + "]"));
    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        state[stateKey] = btn.getAttribute(attrName);
        buttons.forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        onChange();
      });
    });
  }

  /* ================= VIEW 01: ECE Reliability, Wilson CI & Confusion Matrix ================= */
  function renderCalibrationCi() {
    var cc = DATA.calibration_ci;
    var q = state.calSearch.trim().toLowerCase();
    var gate = state.calEceGate;

    var breachedBins = cc.rel_bins.filter(function (b) {
      return b.abs_gap > gate;
    }).length;
    var eceBreach = cc.rel_ece > gate;

    var badge = document.getElementById("cal-status-badge");
    if (badge) {
      badge.textContent = "GATE " + gate.toFixed(2) + " -> " + (eceBreach ? "ECE BREACH (" : "ECE PASS (") + breachedBins + "/7 BINS)";
    }

    var kpis = document.getElementById("cal-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("ECE " + cc.rel_ece.toFixed(4), "Synthetic census n=204 (MCE 0.150)", eceBreach ? "cps-kpi-val--rd" : "cps-kpi-val--ok"));
    kpis.appendChild(makeKpi("Brier " + cc.rel_brier.toFixed(4), "Mean conf 0.741 vs acc 0.632", "cps-kpi-val--am"));
    kpis.appendChild(makeKpi((cc.confusion.accuracy * 100).toFixed(2) + "% (" + cc.confusion.correct + "/" + cc.confusion.total + ")", "3x3 gold vs judge support acc", "cps-kpi-val--ok"));
    kpis.appendChild(makeKpi("Spread " + cc.ece_spread.toFixed(4), "5/10/20 bin sensitivity (n=26)", "cps-kpi-val--cy"));

    // SVG 1: Reliability Diagram
    var slot1 = document.getElementById("cal-reliability-svg");
    clearNode(slot1);
    var w = 560;
    var h = 292;
    var svg1 = makeSvgRoot(
      w,
      h,
      "svg-cal-reliability",
      "ECE Reliability Diagram vs 45-Degree Calibration Diagonal",
      "Calibration scatter and gap connectors for the synthetic n=204 census across 7 nonempty bins compared against the 45-degree perfect-calibration line and interactive gap gate."
    );
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var px0 = 62;
    var py0 = 24;
    var pw = 300;
    var ph = 224;
    function mapX(v) { return px0 + v * pw; }
    function mapY(v) { return py0 + (1 - v) * ph; }

    // Gridlines
    [0, 0.2, 0.4, 0.6, 0.8, 1.0].forEach(function (t) {
      var gx = mapX(t);
      var gy = mapY(t);
      svg1.appendChild(svgEl("line", { x1: gx, y1: py0, x2: gx, y2: py0 + ph, stroke: COLORS.grid, "stroke-width": 1 }));
      svg1.appendChild(svgEl("line", { x1: px0, y1: gy, x2: px0 + pw, y2: gy, stroke: COLORS.grid, "stroke-width": 1 }));
      svg1.appendChild(svgEl("text", { x: gx, y: py0 + ph + 16, fill: COLORS.fg3, "font-size": 9.5, "text-anchor": "middle", "font-family": "monospace" }, t.toFixed(1)));
      svg1.appendChild(svgEl("text", { x: px0 - 8, y: gy + 3, fill: COLORS.fg3, "font-size": 9.5, "text-anchor": "end", "font-family": "monospace" }, t.toFixed(1)));
    });

    // Interactive tolerance ribbon around diagonal
    var bandPts = [
      mapX(0) + "," + mapY(Math.min(1, gate)),
      mapX(Math.max(0, 1 - gate)) + "," + mapY(1),
      mapX(1) + "," + mapY(1),
      mapX(1) + "," + mapY(Math.max(0, 1 - gate)),
      mapX(Math.min(1, gate)) + "," + mapY(0),
      mapX(0) + "," + mapY(0)
    ].join(" ");
    svg1.appendChild(svgEl("polygon", { points: bandPts, fill: COLORS.em, "fill-opacity": "0.10" }));

    // 45-degree perfect calibration diagonal
    svg1.appendChild(svgEl("line", {
      x1: mapX(0),
      y1: mapY(0),
      x2: mapX(1),
      y2: mapY(1),
      stroke: COLORS.em,
      "stroke-width": 1.8,
      "stroke-dasharray": "5,4"
    }));

    // Polyline connecting empirical reliability curve
    var linePts = cc.rel_bins.map(function (b) {
      return mapX(b.mean_conf).toFixed(1) + "," + mapY(b.accuracy).toFixed(1);
    }).join(" ");
    svg1.appendChild(svgEl("polyline", { points: linePts, fill: "none", stroke: COLORS.cy, "stroke-width": 2.2 }));

    // Vertical gap connectors + circles
    cc.rel_bins.forEach(function (b) {
      var cx = mapX(b.mean_conf);
      var cy = mapY(b.accuracy);
      var dy = mapY(b.mean_conf);
      var over = b.abs_gap > gate;
      var col = over ? COLORS.rd : COLORS.cy;
      svg1.appendChild(svgEl("line", { x1: cx, y1: dy, x2: cx, y2: cy, stroke: col, "stroke-width": 2, "stroke-opacity": "0.8" }));
      svg1.appendChild(svgEl("circle", { cx: cx, cy: cy, r: Math.max(4, Math.min(8, b.n / 8)), fill: col, stroke: COLORS.bg, "stroke-width": 1.5 }));
    });

    // Right side summary panel: ECE bin sensitivity bars
    var rx = 384;
    svg1.appendChild(svgEl("text", { x: rx, y: 34, fill: COLORS.fg, "font-size": 10.5, "font-weight": "700", "font-family": "monospace" }, "ECE Bin Sweep (n=26)"));
    cc.ece_sweep.forEach(function (sw, idx) {
      var sy = 52 + idx * 46;
      var bw = Math.max(12, Math.min(156, (sw.ece / 0.35) * 156));
      var col = sw.ece > gate ? COLORS.am : COLORS.em;
      svg1.appendChild(svgEl("text", { x: rx, y: sy + 10, fill: COLORS.fg2, "font-size": 9.5, "font-family": "monospace" }, sw.bins + " bins: ECE=" + sw.ece.toFixed(3)));
      svg1.appendChild(svgEl("rect", { x: rx, y: sy + 16, width: 156, height: 12, rx: 3, fill: COLORS.panel }));
      svg1.appendChild(svgEl("rect", { x: rx, y: sy + 16, width: bw, height: 12, rx: 3, fill: col }));
    });
    svg1.appendChild(svgEl("text", { x: rx, y: 204, fill: COLORS.fg3, "font-size": 9.2, "font-family": "monospace" }, "Gate band: +/-" + gate.toFixed(2)));
    svg1.appendChild(svgEl("text", { x: rx, y: 222, fill: breachedBins > 0 ? COLORS.rd : COLORS.em, "font-size": 9.5, "font-weight": "700", "font-family": "monospace" }, breachedBins + "/7 bins > gate"));
    svg1.appendChild(svgEl("text", { x: rx, y: 240, fill: COLORS.fg3, "font-size": 9.0, "font-family": "monospace" }, "Source: synthetic ref"));
    svg1.appendChild(svgEl("text", { x: px0 + pw / 2, y: h - 8, fill: COLORS.fg3, "font-size": 9.5, "text-anchor": "middle", "font-family": "monospace" }, "Mean predicted confidence (x) vs observed accuracy (y)"));
    slot1.appendChild(svg1);

    // SVG 2: 3x3 Confusion Matrix (left) + Wilson vs Bootstrap CI Forest Plot (right)
    var slot2 = document.getElementById("cal-confusion-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(
      w,
      h,
      "svg-cal-confusion",
      "Support-Verdict 3x3 Confusion Matrix and 95 Percent Wilson vs Bootstrap Confidence Intervals",
      "Left panel shows the 3x3 gold versus judge support verdict confusion matrix (n=737, 85.75% accuracy). Right panel compares analytical Wilson score and 2000-iteration seeded bootstrap 95% confidence intervals across 6 synthetic cohorts."
    );
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    // Left: 3x3 matrix
    var cm = cc.confusion;
    var shortLbls = ["supp", "unsup", "abst"];
    svg2.appendChild(svgEl("text", { x: 16, y: 24, fill: COLORS.fg, "font-size": 10.5, "font-weight": "700", "font-family": "monospace" }, "3x3 Confusion (n=737)"));
    var mx0 = 64;
    var my0 = 54;
    var cellW = 54;
    var cellH = 54;
    shortLbls.forEach(function (lbl, i) {
      svg2.appendChild(svgEl("text", { x: mx0 + i * cellW + cellW / 2, y: my0 - 8, fill: COLORS.fg3, "font-size": 9.5, "text-anchor": "middle", "font-family": "monospace" }, lbl));
      svg2.appendChild(svgEl("text", { x: mx0 - 6, y: my0 + i * cellH + 31, fill: COLORS.fg3, "font-size": 9.5, "text-anchor": "end", "font-family": "monospace" }, lbl));
    });
    cm.counts.forEach(function (row, r) {
      row.forEach(function (cnt, c) {
        var diag = r === c;
        var alpha = Math.max(0.14, Math.min(0.85, cnt / 420));
        var fillCol = diag ? COLORS.em : COLORS.rd;
        svg2.appendChild(svgEl("rect", {
          x: mx0 + c * cellW + 2,
          y: my0 + r * cellH + 2,
          width: cellW - 4,
          height: cellH - 4,
          rx: 6,
          fill: fillCol,
          "fill-opacity": alpha.toFixed(2),
          stroke: COLORS.grid,
          "stroke-width": 1
        }));
        svg2.appendChild(svgEl("text", {
          x: mx0 + c * cellW + cellW / 2,
          y: my0 + r * cellH + 32,
          fill: COLORS.fg,
          "font-size": 11,
          "font-weight": "700",
          "text-anchor": "middle",
          "font-family": "monospace"
        }, String(cnt)));
      });
    });
    svg2.appendChild(svgEl("text", { x: 16, y: 242, fill: COLORS.em, "font-size": 9.5, "font-weight": "700", "font-family": "monospace" }, "Acc: 85.75% (632/737)"));
    svg2.appendChild(svgEl("text", { x: 16, y: 258, fill: COLORS.fg3, "font-size": 8.8, "font-family": "monospace" }, "rows=gold | cols=judge"));

    // Right: Wilson vs Bootstrap 95% CI Forest
    var fx0 = 250;
    var fPlotX = 368;
    var fPlotW = 170;
    svg2.appendChild(svgEl("text", { x: fx0, y: 24, fill: COLORS.fg, "font-size": 10.5, "font-weight": "700", "font-family": "monospace" }, "95% Wilson (cy) vs Boot (am)"));
    [0.2, 0.5, 0.8, 1.0].forEach(function (t) {
      var x = fPlotX + ((t - 0.2) / 0.8) * fPlotW;
      svg2.appendChild(svgEl("line", { x1: x, y1: 38, x2: x, y2: 246, stroke: COLORS.grid, "stroke-width": 1 }));
      svg2.appendChild(svgEl("text", { x: x, y: 262, fill: COLORS.fg3, "font-size": 8.8, "text-anchor": "middle", "font-family": "monospace" }, Math.round(t * 100) + "%"));
    });
    function fx(v) {
      var clamped = Math.max(0.2, Math.min(1.0, v));
      return fPlotX + ((clamped - 0.2) / 0.8) * fPlotW;
    }
    cc.wilson_cohorts.forEach(function (c, idx) {
      var y = 52 + idx * 33;
      svg2.appendChild(svgEl("text", { x: fPlotX - 6, y: y + 5, fill: COLORS.fg2, "font-size": 8.8, "text-anchor": "end", "font-family": "monospace" }, shortLabel(c.cohort, 16)));
      svg2.appendChild(svgEl("line", { x1: fx(c.wilson_lo), y1: y - 2, x2: fx(c.wilson_hi), y2: y - 2, stroke: COLORS.cy, "stroke-width": 3 }));
      svg2.appendChild(svgEl("line", { x1: fx(c.boot_lo), y1: y + 5, x2: fx(c.boot_hi), y2: y + 5, stroke: COLORS.am, "stroke-width": 2.2 }));
      svg2.appendChild(svgEl("circle", { cx: fx(c.rate), cy: y + 1, r: 3.5, fill: COLORS.fg }));
    });
    svg2.appendChild(svgEl("text", { x: w - 14, y: h - 8, fill: COLORS.fg3, "font-size": 8.8, "text-anchor": "end", "font-family": "monospace" }, "seed=20261221 | 2,000 resamples | deterministic"));
    slot2.appendChild(svg2);

    // Table 1: Combined Ledger
    var rows = [];
    cc.rel_bins.forEach(function (b) {
      var over = b.abs_gap > gate;
      rows.push({
        kind: "rel_bin",
        axis: "Reliability Bin",
        item: "Bin " + b.bin + " " + b.range,
        n: String(b.n),
        metric: "acc " + (b.accuracy * 100).toFixed(1) + "% vs conf " + (b.mean_conf * 100).toFixed(0) + "%",
        extra: "gap " + b.gap.toFixed(4) + " (" + b.direction + ")",
        status: over ? "BREACH > " + gate.toFixed(2) : "WITHIN GATE",
        tone: over ? "cps-tone-err" : "cps-tone-ok"
      });
    });
    cc.wilson_cohorts.forEach(function (c) {
      rows.push({
        kind: "wilson_ci",
        axis: "Wilson / Boot CI",
        item: c.cohort,
        n: c.k + "/" + c.n,
        metric: (c.rate * 100).toFixed(2) + "%",
        extra: "W[" + (c.wilson_lo * 100).toFixed(1) + "," + (c.wilson_hi * 100).toFixed(1) + "] B[" + (c.boot_lo * 100).toFixed(1) + "," + (c.boot_hi * 100).toFixed(1) + "]",
        status: c.source,
        tone: "cps-tone-info"
      });
    });
    cm.per_class.forEach(function (pc) {
      rows.push({
        kind: "confusion",
        axis: "Confusion Class",
        item: pc.label,
        n: String(pc.support),
        metric: "F1 " + pc.f1.toFixed(4) + " (TP " + pc.tp + ")",
        extra: "P=" + pc.precision.toFixed(3) + " R=" + pc.recall.toFixed(3),
        status: pc.f1 >= 0.8 ? "STRONG" : "WATCH",
        tone: pc.f1 >= 0.8 ? "cps-tone-ok" : "cps-tone-warn"
      });
    });

    var filtered = rows.filter(function (r) {
      if (state.calFilter !== "all" && r.kind !== state.calFilter) return false;
      if (q && (r.axis + " " + r.item + " " + r.metric + " " + r.extra + " " + r.status).toLowerCase().indexOf(q) === -1) return false;
      return true;
    });

    var tbody = document.getElementById("cal-tbody");
    clearNode(tbody);
    exportRows["cal-ci-confusion-lab"] = [];
    if (!filtered.length) {
      var trE = el("tr");
      var tdE = el("td", "cps-empty", "No calibration, CI, or confusion rows match the current filter.");
      tdE.setAttribute("colspan", "6");
      trE.appendChild(tdE);
      tbody.appendChild(trE);
    } else {
      filtered.forEach(function (r) {
        var tr = el("tr");
        tr.appendChild(el("td", "cps-mono", r.axis));
        var tdI = el("td");
        tdI.appendChild(el("code", "", r.item));
        tr.appendChild(tdI);
        tr.appendChild(el("td", "cps-mono", r.n));
        tr.appendChild(el("td", "cps-mono", r.metric));
        tr.appendChild(el("td", "cps-mono", r.extra));
        tr.appendChild(el("td", r.tone, r.status));
        tbody.appendChild(tr);

        exportRows["cal-ci-confusion-lab"].push({
          axis: r.axis,
          item: r.item,
          n: r.n,
          primary_metric: r.metric,
          interval_or_gap: r.extra,
          status: r.status
        });
      });
    }

    // Table 2: ECE Bin Sweep
    var sbody = document.getElementById("cal-sweep-tbody");
    clearNode(sbody);
    cc.ece_sweep.forEach(function (sw) {
      var tr = el("tr");
      tr.appendChild(el("td", "cps-mono", String(sw.bins)));
      tr.appendChild(el("td", "cps-mono", String(sw.nonempty)));
      tr.appendChild(el("td", sw.ece > gate ? "cps-tone-err" : "cps-tone-ok", sw.ece.toFixed(4)));
      tr.appendChild(el("td", "cps-mono", sw.mce.toFixed(4)));
      tr.appendChild(el("td", "", sw.bins === 5 ? "Coarser bins smooth small-sample noise" : (sw.bins === 10 ? "Default 10-bin calibration standard" : "Fine 20-bin grid amplifies variance (+0.2015 spread)")));
      sbody.appendChild(tr);
    });
  }

  /* ================= VIEW 02: Judge Agreement, Cohen's Kappa & Contamination ================= */
  function renderJudgeContam() {
    var jk = DATA.judge_contam;
    var q = state.jkSearch.trim().toLowerCase();
    var gate = state.jkContamGate;

    var contamFlagged = jk.contamination.records.filter(function (r) {
      return r.max_overlap_pct >= gate;
    }).length;
    var leakFlagged = jk.prompt_leakage.rows.filter(function (r) {
      return r.leak_pct >= gate;
    }).length;

    var badge = document.getElementById("jk-status-badge");
    if (badge) {
      badge.textContent = "GATE " + gate + "% -> " + contamFlagged + "/3 CONTAM | " + leakFlagged + "/4 LEAK";
    }

    var kpis = document.getElementById("jk-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("k = " + jk.h3_matrix.kappa.toFixed(3) + " (81.2%)", "H3 judge agreement n=32 (SUBSTANTIAL)", "cps-kpi-val--ok"));
    kpis.appendChild(makeKpi("k = " + jk.dual_rater.kappa.toFixed(3) + " (75.0%)", "Dual-rater pairs n=12 (Moderate)", "cps-kpi-val--cy"));
    kpis.appendChild(makeKpi(contamFlagged + "/3 >= " + gate + "%", "N-gram contamination flagged", contamFlagged > 0 ? "cps-kpi-val--rd" : "cps-kpi-val--ok"));
    kpis.appendChild(makeKpi(jk.prompt_leakage.score_pct.toFixed(1) + "% (HIGH)", "4-gram prompt leakage (22 eval hits)", "cps-kpi-val--am"));

    // SVG 3: Judge Agreement 3x3 Matrix + Landis-Koch Kappa Gauge
    var slot1 = document.getElementById("jk-matrix-svg");
    clearNode(slot1);
    var w = 560;
    var h = 286;
    var svg1 = makeSvgRoot(
      w,
      h,
      "svg-jk-matrix",
      "H3 Judge Agreement Matrix and Cohens Kappa Scale",
      "Left panel plots the 3x3 H3 synthetic judge agreement matrix across pass, fail, and abstain (n=32, 81.2% agreement, kappa=0.711). Right panel places H3 and dual-rater kappas on the Landis-Koch reliability bands."
    );
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    svg1.appendChild(svgEl("text", { x: 18, y: 24, fill: COLORS.fg, "font-size": 10.5, "font-weight": "700", "font-family": "monospace" }, "H3 3x3 Agreement (n=32)"));
    var mx = 66;
    var my = 54;
    var cw = 54;
    var ch = 54;
    jk.h3_matrix.labels.forEach(function (lbl, i) {
      svg1.appendChild(svgEl("text", { x: mx + i * cw + cw / 2, y: my - 8, fill: COLORS.fg3, "font-size": 9.5, "text-anchor": "middle", "font-family": "monospace" }, lbl));
      svg1.appendChild(svgEl("text", { x: mx - 8, y: my + i * ch + 31, fill: COLORS.fg3, "font-size": 9.5, "text-anchor": "end", "font-family": "monospace" }, lbl));
    });
    jk.h3_matrix.matrix.forEach(function (row, r) {
      row.forEach(function (val, c) {
        var diag = r === c;
        var op = Math.max(0.15, Math.min(0.85, val / 13));
        svg1.appendChild(svgEl("rect", {
          x: mx + c * cw + 2,
          y: my + r * ch + 2,
          width: cw - 4,
          height: ch - 4,
          rx: 6,
          fill: diag ? COLORS.cy : COLORS.am,
          "fill-opacity": op.toFixed(2),
          stroke: COLORS.grid,
          "stroke-width": 1
        }));
        svg1.appendChild(svgEl("text", {
          x: mx + c * cw + cw / 2,
          y: my + r * ch + 32,
          fill: COLORS.fg,
          "font-size": 12,
          "font-weight": "700",
          "text-anchor": "middle",
          "font-family": "monospace"
        }, String(val)));
      });
    });
    svg1.appendChild(svgEl("text", { x: 18, y: 240, fill: COLORS.cy, "font-size": 9.5, "font-weight": "700", "font-family": "monospace" }, "26/32 agree (81.2%) | k=0.711"));
    svg1.appendChild(svgEl("text", { x: 18, y: 258, fill: COLORS.fg3, "font-size": 8.8, "font-family": "monospace" }, "Judge Cal (n=15): ECE=0.2933"));

    // Right: Kappa comparison vs Landis-Koch scale
    var kx = 264;
    var kw = 272;
    svg1.appendChild(svgEl("text", { x: kx, y: 24, fill: COLORS.fg, "font-size": 10.5, "font-weight": "700", "font-family": "monospace" }, "Cohen's Kappa vs Landis-Koch Bands"));
    var bands = [
      { label: "Poor (<0.20)", x: 0, w: 0.2, col: COLORS.rd },
      { label: "Fair", x: 0.2, w: 0.2, col: COLORS.am },
      { label: "Mod", x: 0.4, w: 0.2, col: COLORS.pu },
      { label: "Subst", x: 0.6, w: 0.2, col: COLORS.cy },
      { label: "Perf", x: 0.8, w: 0.2, col: COLORS.em }
    ];
    bands.forEach(function (b) {
      svg1.appendChild(svgEl("rect", {
        x: kx + b.x * kw,
        y: 44,
        width: b.w * kw - 2,
        height: 22,
        rx: 4,
        fill: b.col,
        "fill-opacity": "0.24",
        stroke: b.col,
        "stroke-width": 1
      }));
      svg1.appendChild(svgEl("text", {
        x: kx + (b.x + b.w / 2) * kw,
        y: 59,
        fill: COLORS.fg,
        "font-size": 8.4,
        "text-anchor": "middle",
        "font-family": "monospace"
      }, b.label));
    });

    var suites = [
      { name: "H3 Judge Matrix (n=32)", k: jk.h3_matrix.kappa, raw: jk.h3_matrix.agreement_pct / 100, col: COLORS.em },
      { name: "Dual-Rater Pairs (n=12)", k: jk.dual_rater.kappa, raw: jk.dual_rater.agreement_pct / 100, col: COLORS.cy }
    ];
    suites.forEach(function (s, idx) {
      var y = 96 + idx * 70;
      svg1.appendChild(svgEl("text", { x: kx, y: y, fill: COLORS.fg2, "font-size": 9.8, "font-family": "monospace" }, s.name));
      svg1.appendChild(svgEl("rect", { x: kx, y: y + 8, width: kw, height: 14, rx: 4, fill: COLORS.panel }));
      svg1.appendChild(svgEl("rect", { x: kx, y: y + 8, width: s.raw * kw, height: 14, rx: 4, fill: COLORS.fg3, "fill-opacity": "0.35" }));
      svg1.appendChild(svgEl("rect", { x: kx, y: y + 8, width: s.k * kw, height: 14, rx: 4, fill: s.col }));
      svg1.appendChild(svgEl("text", { x: kx, y: y + 36, fill: s.col, "font-size": 9.2, "font-weight": "700", "font-family": "monospace" }, "kappa=" + s.k.toFixed(3) + " | raw=" + (s.raw * 100).toFixed(1) + "%"));
    });
    svg1.appendChild(svgEl("text", { x: w - 16, y: h - 8, fill: COLORS.fg3, "font-size": 8.8, "text-anchor": "end", "font-family": "monospace" }, "Filled=kappa | Ghost bar=raw agreement (chance gap)"));
    slot1.appendChild(svg1);

    // SVG 4: Contamination N-Gram & Prompt Leakage Bars vs Gate
    var slot2 = document.getElementById("jk-contam-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(
      w,
      h,
      "svg-jk-contam",
      "Benchmark Contamination N-Gram Overlap and Prompt Leakage vs Gate",
      "Horizontal bar chart comparing synthetic 2-gram contamination percentages and 4-gram prompt-leakage rates against the interactive contamination threshold slider."
    );
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var bars = [];
    jk.contamination.records.forEach(function (r) {
      bars.push({ label: "[C] " + r.name, pct: r.max_overlap_pct, tag: "max>=2g" });
    });
    jk.prompt_leakage.rows.forEach(function (r) {
      bars.push({ label: "[L] " + r.ngram, pct: r.leak_pct, tag: "4-gram" });
    });

    var lx = 186;
    var pw2 = 286;
    bars.forEach(function (b, idx) {
      var y = 26 + idx * 34;
      var over = b.pct >= gate;
      var col = over ? COLORS.rd : (b.pct > 0 ? COLORS.am : COLORS.em);
      var bw = Math.max(4, (b.pct / 100) * pw2);
      svg2.appendChild(svgEl("text", { x: lx - 8, y: y + 14, fill: COLORS.fg2, "font-size": 9.4, "text-anchor": "end", "font-family": "monospace" }, shortLabel(b.label, 24)));
      svg2.appendChild(svgEl("rect", { x: lx, y: y + 2, width: pw2, height: 16, rx: 4, fill: COLORS.panel }));
      svg2.appendChild(svgEl("rect", { x: lx, y: y + 2, width: bw, height: 16, rx: 4, fill: col }));
      svg2.appendChild(svgEl("text", { x: lx + pw2 + 8, y: y + 14, fill: col, "font-size": 9.5, "font-weight": "700", "font-family": "monospace" }, b.pct.toFixed(1) + "%"));
    });

    var gateX = lx + (gate / 100) * pw2;
    svg2.appendChild(svgEl("line", { x1: gateX, y1: 18, x2: gateX, y2: 264, stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "4,3" }));
    svg2.appendChild(svgEl("text", { x: Math.min(gateX + 4, w - 76), y: 15, fill: COLORS.am, "font-size": 9.5, "font-family": "monospace" }, "gate=" + gate + "%"));
    svg2.appendChild(svgEl("text", { x: w - 14, y: h - 6, fill: COLORS.fg3, "font-size": 8.8, "text-anchor": "end", "font-family": "monospace" }, "[C]=contamination_ngram_overlap | [L]=prompt_leakage_report"));
    slot2.appendChild(svg2);

    // Table 1: Combined Judge & Contamination Ledger
    var rows = [
      {
        kind: "judge",
        tool: "judge_agreement_matrix",
        subject: "H3 eval suite (3x3)",
        sample: "26/32 agree",
        score: "kappa=0.711 (81.2%)",
        verdict: jk.h3_matrix.verdict,
        tone: "cps-tone-ok",
        prov: "synthetic H3 JSON"
      },
      {
        kind: "judge",
        tool: "cohen_kappa_md",
        subject: "judge-a vs judge-b (2x2)",
        sample: "9/12 agree",
        score: "kappa=0.471 (75.0%)",
        verdict: jk.dual_rater.verdict.toUpperCase(),
        tone: "cps-tone-warn",
        prov: "built-in synthetic pairs"
      },
      {
        kind: "judge",
        tool: "judge_calibration_svg",
        subject: "LLM judge roster (10 bins)",
        sample: "n=15 scored",
        score: "ECE=0.2933 (MCE 0.750)",
        verdict: "MISCALIBRATED",
        tone: "cps-tone-err",
        prov: "synthetic JSONL roster"
      }
    ];
    jk.contamination.records.forEach(function (r) {
      var flag = r.max_overlap_pct >= gate;
      rows.push({
        kind: "contam",
        tool: "contamination_ngram",
        subject: r.name,
        sample: "1g:" + r.n1 + "% 2g:" + r.n2 + "% 4g:" + r.n4 + "%",
        score: r.max_overlap_pct.toFixed(1) + "% (>=2g)",
        verdict: flag ? "CONTAMINATED (>=" + gate + "%)" : "CLEAN",
        tone: flag ? "cps-tone-err" : "cps-tone-ok",
        prov: "synthetic JSONL"
      });
    });
    jk.prompt_leakage.rows.forEach(function (r) {
      var flag = r.leak_pct >= gate;
      rows.push({
        kind: "leakage",
        tool: "prompt_leakage_report",
        subject: r.ngram,
        sample: "train=" + r.train_count + " eval=" + r.eval_count,
        score: r.leak_pct.toFixed(1) + "% 4-gram leak",
        verdict: flag ? "LEAKAGE FLAG" : "CLEAR",
        tone: flag ? "cps-tone-err" : "cps-tone-ok",
        prov: "synthetic H3 JSON"
      });
    });

    var filtered = rows.filter(function (r) {
      if (state.jkFilter !== "all" && r.kind !== state.jkFilter) return false;
      if (q && (r.tool + " " + r.subject + " " + r.sample + " " + r.score + " " + r.verdict).toLowerCase().indexOf(q) === -1) return false;
      return true;
    });

    var tbody = document.getElementById("jk-tbody");
    clearNode(tbody);
    exportRows["judge-kappa-contam-lab"] = [];
    if (!filtered.length) {
      var trE = el("tr");
      var tdE = el("td", "cps-empty", "No judge, contamination, or prompt-leakage rows match the current filter.");
      tdE.setAttribute("colspan", "6");
      trE.appendChild(tdE);
      tbody.appendChild(trE);
    } else {
      filtered.forEach(function (r) {
        var tr = el("tr");
        tr.appendChild(el("td", "cps-mono", r.tool));
        var tdS = el("td");
        tdS.appendChild(el("code", "", r.subject));
        tr.appendChild(tdS);
        tr.appendChild(el("td", "cps-mono", r.sample));
        tr.appendChild(el("td", "cps-mono", r.score));
        tr.appendChild(el("td", r.tone, r.verdict));
        tr.appendChild(el("td", "", r.prov));
        tbody.appendChild(tr);

        exportRows["judge-kappa-contam-lab"].push({
          tool: r.tool,
          subject: r.subject,
          sample: r.sample,
          score: r.score,
          verdict: r.verdict,
          provenance: r.prov
        });
      });
    }

    // Table 2: 1..4-Gram Decay
    var nbody = document.getElementById("jk-ngram-tbody");
    clearNode(nbody);
    jk.contamination.records.forEach(function (r) {
      var tr = el("tr");
      var tdN = el("td");
      tdN.appendChild(el("code", "", r.name));
      tr.appendChild(tdN);
      tr.appendChild(el("td", "cps-mono", r.n1.toFixed(1) + "%"));
      tr.appendChild(el("td", "cps-mono", r.n2.toFixed(1) + "%"));
      tr.appendChild(el("td", "cps-mono", r.n3.toFixed(1) + "%"));
      tr.appendChild(el("td", "cps-mono", r.n4.toFixed(1) + "%"));
      tr.appendChild(el("td", r.max_overlap_pct >= gate ? "cps-tone-err" : "cps-tone-ok", r.max_overlap_pct.toFixed(1) + "%"));
      nbody.appendChild(tr);
    });
  }

  /* ================= VIEW 03: Model Cost-Quality Pareto & Retry-Backoff Stability ================= */
  function renderParetoRetry() {
    var pr = DATA.pareto_retry;
    var q = state.prSearch.trim().toLowerCase();
    var floor = state.prAccFloor;

    // Recompute eligible cost models and cheapest pick dynamically
    var eligibleCost = pr.cost_models.filter(function (m) {
      return m.accuracy >= floor;
    }).sort(function (a, b) {
      return a.cost - b.cost;
    });
    var pick = eligibleCost.length ? eligibleCost[0] : null;
    var dearest = eligibleCost.length ? eligibleCost[eligibleCost.length - 1] : null;
    var savings = (pick && dearest) ? (dearest.cost - pick.cost) : 0;

    var eligibleLat = pr.latency_models.filter(function (m) {
      return m.quality >= floor && m.on_frontier;
    });

    var pickBadge = document.getElementById("pr-pick-badge");
    if (pickBadge) {
      pickBadge.textContent = pick
        ? "PICK @ " + floor + "%: " + pick.model.toUpperCase() + " ($" + pick.cost.toFixed(2) + "/1k)"
        : "NO COST MODEL >= " + floor + "%";
    }

    var kpis = document.getElementById("pr-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(pick ? pick.model + " ($" + pick.cost.toFixed(2) + ")" : "None >= " + floor + "%", "Cheapest eligible cost pick", pick ? "cps-kpi-val--ok" : "cps-kpi-val--rd"));
    kpis.appendChild(makeKpi("$" + savings.toFixed(2) + " / 1k saved", "vs dearest eligible (" + eligibleCost.length + "/6 elig)", "cps-kpi-val--cy"));
    kpis.appendChild(makeKpi(eligibleLat.length + "/8 lat frontier", "Latency frontier >= " + floor + "% qual", "cps-kpi-val--pu"));
    kpis.appendChild(makeKpi(pr.retry_summary.storms + "/" + pr.retry_summary.bursts + " storms (25%)", "28 attempts | cap sat 7.1% | overshoot", "cps-kpi-val--am"));

    // SVG 5: Cost-Quality (left) & Latency-Quality (right) Pareto Scatter
    var slot1 = document.getElementById("pr-pareto-svg");
    clearNode(slot1);
    var w = 560;
    var h = 290;
    var svg1 = makeSvgRoot(
      w,
      h,
      "svg-pr-pareto",
      "Model Cost-Quality and Latency-Quality Pareto Frontier Scatter",
      "Dual scatter plot comparing USD per 1k tasks versus eval accuracy (n=6) and latency milliseconds versus quality (n=12), with Pareto step-frontiers and interactive accuracy floor line."
    );
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    // Left subplot: Cost ($0-$3.2) vs Accuracy (50-100%)
    var cx0 = 44;
    var cy0 = 32;
    var cpw = 212;
    var cph = 204;
    function cX(cost) { return cx0 + (cost / 3.2) * cpw; }
    function cY(acc) { return cy0 + ((100 - acc) / 50) * cph; }
    svg1.appendChild(svgEl("text", { x: cx0, y: 18, fill: COLORS.fg, "font-size": 10, "font-weight": "700", "font-family": "monospace" }, "Cost/1k vs Acc (n=6)"));
    svg1.appendChild(svgEl("rect", { x: cx0, y: cy0, width: cpw, height: cph, fill: COLORS.panel, stroke: COLORS.grid, "stroke-width": 1 }));
    [55, 70, 85, 100].forEach(function (t) {
      var y = cY(t);
      svg1.appendChild(svgEl("line", { x1: cx0, y1: y, x2: cx0 + cpw, y2: y, stroke: COLORS.grid, "stroke-width": 0.8 }));
      svg1.appendChild(svgEl("text", { x: cx0 - 5, y: y + 3, fill: COLORS.fg3, "font-size": 8.5, "text-anchor": "end", "font-family": "monospace" }, t + "%"));
    });
    // Floor line
    var fy1 = cY(floor);
    svg1.appendChild(svgEl("line", { x1: cx0, y1: fy1, x2: cx0 + cpw, y2: fy1, stroke: COLORS.am, "stroke-width": 1.6, "stroke-dasharray": "4,3" }));
    // Cost frontier polyline
    var cFront = pr.cost_models.filter(function (m) { return m.on_frontier; }).sort(function (a, b) { return a.cost - b.cost; });
    svg1.appendChild(svgEl("polyline", {
      points: cFront.map(function (m) { return cX(m.cost).toFixed(1) + "," + cY(m.accuracy).toFixed(1); }).join(" "),
      fill: "none",
      stroke: COLORS.em,
      "stroke-width": 2
    }));
    pr.cost_models.forEach(function (m) {
      var isPick = pick && pick.model === m.model;
      var col = isPick ? COLORS.am : (m.on_frontier ? COLORS.em : COLORS.fg3);
      var x = cX(m.cost);
      var y = cY(m.accuracy);
      svg1.appendChild(svgEl("circle", { cx: x, cy: y, r: isPick ? 6.5 : 4.5, fill: col, stroke: COLORS.bg, "stroke-width": 1.5 }));
      svg1.appendChild(svgEl("text", {
        x: Math.min(x + 6, cx0 + cpw - 46),
        y: y - 6,
        fill: col,
        "font-size": 8.2,
        "font-weight": isPick ? "700" : "400",
        "font-family": "monospace"
      }, shortLabel(m.model, 11)));
    });
    svg1.appendChild(svgEl("text", { x: cx0 + cpw / 2, y: cy0 + cph + 18, fill: COLORS.fg3, "font-size": 8.8, "text-anchor": "middle", "font-family": "monospace" }, "$0 -> $3.20 / 1k tasks"));

    // Right subplot: Latency (0-4200ms) vs Quality (50-100%)
    var lx0 = 310;
    var lpw = 230;
    function lX(ms) { return lx0 + (ms / 4200) * lpw; }
    svg1.appendChild(svgEl("text", { x: lx0, y: 18, fill: COLORS.fg, "font-size": 10, "font-weight": "700", "font-family": "monospace" }, "Latency ms vs Quality (n=12)"));
    svg1.appendChild(svgEl("rect", { x: lx0, y: cy0, width: lpw, height: cph, fill: COLORS.panel, stroke: COLORS.grid, "stroke-width": 1 }));
    [55, 70, 85, 100].forEach(function (t) {
      var y = cY(t);
      svg1.appendChild(svgEl("line", { x1: lx0, y1: y, x2: lx0 + lpw, y2: y, stroke: COLORS.grid, "stroke-width": 0.8 }));
    });
    svg1.appendChild(svgEl("line", { x1: lx0, y1: fy1, x2: lx0 + lpw, y2: fy1, stroke: COLORS.am, "stroke-width": 1.6, "stroke-dasharray": "4,3" }));
    var lFront = pr.latency_models.filter(function (m) { return m.on_frontier; }).sort(function (a, b) { return a.latency_ms - b.latency_ms; });
    svg1.appendChild(svgEl("polyline", {
      points: lFront.map(function (m) { return lX(m.latency_ms).toFixed(1) + "," + cY(m.quality).toFixed(1); }).join(" "),
      fill: "none",
      stroke: COLORS.cy,
      "stroke-width": 2
    }));
    pr.latency_models.forEach(function (m) {
      var col = m.on_frontier ? (m.quality >= floor ? COLORS.cy : COLORS.pu) : COLORS.fg3;
      var x = lX(m.latency_ms);
      var y = cY(m.quality);
      svg1.appendChild(svgEl("circle", { cx: x, cy: y, r: m.on_frontier ? 4.5 : 3.5, fill: col, stroke: COLORS.bg, "stroke-width": 1.2 }));
    });
    svg1.appendChild(svgEl("text", { x: lx0 + lpw / 2, y: cy0 + cph + 18, fill: COLORS.fg3, "font-size": 8.8, "text-anchor": "middle", "font-family": "monospace" }, "0ms -> 4,200ms (8 frontier / 4 dom)"));
    svg1.appendChild(svgEl("text", { x: w - 14, y: h - 6, fill: COLORS.am, "font-size": 8.8, "text-anchor": "end", "font-family": "monospace" }, "Dashed floor=" + floor + "% | Tie @ 900ms: mid-13b & atlas-bench-clone"));
    slot1.appendChild(svg1);

    // SVG 6: Retry-Backoff Burst Attempts & Overshoot
    var slot2 = document.getElementById("pr-retry-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(
      w,
      h,
      "svg-pr-retry",
      "Agent Retry-Backoff Burst Attempts and Storm Threshold",
      "Horizontal bar chart of all 8 synthetic tool-retry bursts showing attempt counts against the storm threshold of 5 attempts and highlighting delays that overshot the 30000ms cap."
    );
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var bx0 = 154;
    var bpw = 276;
    var maxAtt = 7;
    pr.retry_bursts.forEach(function (b, idx) {
      var y = 24 + idx * 30;
      var bw = Math.max(12, (b.attempts / maxAtt) * bpw);
      var col = b.storm ? COLORS.rd : (b.outcome === "exhausted" ? COLORS.am : COLORS.em);
      svg2.appendChild(svgEl("text", { x: bx0 - 8, y: y + 14, fill: COLORS.fg2, "font-size": 9.5, "text-anchor": "end", "font-family": "monospace" }, b.burst + " " + b.tool));
      svg2.appendChild(svgEl("rect", { x: bx0, y: y + 2, width: bpw, height: 16, rx: 4, fill: COLORS.panel }));
      svg2.appendChild(svgEl("rect", {
        x: bx0,
        y: y + 2,
        width: bw,
        height: 16,
        rx: 4,
        fill: col,
        stroke: b.capped ? COLORS.am : "none",
        "stroke-width": b.capped ? 2 : 0
      }));
      var tag = b.attempts + " att" + (b.storm ? " STORM" : "") + (b.capped ? " >30s" : "");
      svg2.appendChild(svgEl("text", { x: bx0 + bpw + 8, y: y + 14, fill: col, "font-size": 9.2, "font-weight": "700", "font-family": "monospace" }, tag));
    });
    var stormX = bx0 + (5 / maxAtt) * bpw;
    svg2.appendChild(svgEl("line", { x1: stormX, y1: 16, x2: stormX, y2: 264, stroke: COLORS.rd, "stroke-width": 2, "stroke-dasharray": "4,3" }));
    svg2.appendChild(svgEl("text", { x: stormX + 4, y: 14, fill: COLORS.rd, "font-size": 9.2, "font-family": "monospace" }, "storm >= 5"));
    svg2.appendChild(svgEl("text", { x: w - 12, y: h - 6, fill: COLORS.fg3, "font-size": 8.8, "text-anchor": "end", "font-family": "monospace" }, "2/8 storms (25% <= gate) | finding: overshoot (b4 37.5s, b8 60.7s)"));
    slot2.appendChild(svg2);

    // Table 1: Combined Pareto + Retry Ledger
    var rows = [];
    pr.cost_models.forEach(function (m) {
      var isPick = pick && pick.model === m.model;
      var elig = m.accuracy >= floor;
      rows.push({
        kind: "cost_model",
        axis: "Cost Frontier",
        subject: m.model,
        col3: "$" + m.cost.toFixed(2) + " / 1k",
        col4: m.accuracy.toFixed(1) + "% acc",
        status: isPick ? "CHEAPEST PICK" : (elig ? (m.on_frontier ? "FRONTIER ELIG" : "DOMINATED ELIG") : "BELOW " + floor + "%"),
        tone: isPick ? "cps-tone-ok" : (elig && m.on_frontier ? "cps-tone-info" : (elig ? "cps-tone-warn" : "cps-tone-err")),
        detail: m.on_frontier ? "Non-dominated on USD/1k vs accuracy curve" : "Dominated by cheaper higher-accuracy frontier model"
      });
    });
    pr.latency_models.forEach(function (m) {
      var elig = m.quality >= floor;
      rows.push({
        kind: "latency_model",
        axis: "Latency Frontier",
        subject: m.name,
        col3: m.latency_ms + " ms",
        col4: m.quality.toFixed(1) + "% qual",
        status: m.on_frontier ? (elig ? "FRONTIER PASS" : "FRONTIER <" + floor + "%") : "DOMINATED",
        tone: m.on_frontier && elig ? "cps-tone-ok" : (m.on_frontier ? "cps-tone-info" : "cps-tone-warn"),
        detail: m.dominated_by ? "Dominated by " + m.dominated_by : "Non-dominated latency-quality frontier point"
      });
    });
    pr.retry_bursts.forEach(function (b) {
      rows.push({
        kind: "retry_burst",
        axis: "Retry Burst",
        subject: b.run + "/" + b.burst,
        col3: b.tool + " (" + b.delay_ms + "ms)",
        col4: b.attempts + " att (" + b.outcome + ")",
        status: b.storm ? "RETRY STORM" : (b.capped ? "CAP OVERSHOOT" : "STABLE"),
        tone: b.storm ? "cps-tone-err" : (b.capped ? "cps-tone-warn" : "cps-tone-ok"),
        detail: b.capped ? "Delay exceeded 30,000ms full-jitter cap" : "Within 30,000ms retry cap"
      });
    });

    var filtered = rows.filter(function (r) {
      if (state.prFilter !== "all" && r.kind !== state.prFilter) return false;
      if (q && (r.axis + " " + r.subject + " " + r.col3 + " " + r.col4 + " " + r.status + " " + r.detail).toLowerCase().indexOf(q) === -1) return false;
      return true;
    });

    var tbody = document.getElementById("pr-tbody");
    clearNode(tbody);
    exportRows["pareto-retry-lab"] = [];
    if (!filtered.length) {
      var trE = el("tr");
      var tdE = el("td", "cps-empty", "No Pareto or retry-backoff rows match the current filter.");
      tdE.setAttribute("colspan", "6");
      trE.appendChild(tdE);
      tbody.appendChild(trE);
    } else {
      filtered.forEach(function (r) {
        var tr = el("tr");
        tr.appendChild(el("td", "cps-mono", r.axis));
        var tdS = el("td");
        tdS.appendChild(el("code", "", r.subject));
        tr.appendChild(tdS);
        tr.appendChild(el("td", "cps-mono", r.col3));
        tr.appendChild(el("td", "cps-mono", r.col4));
        tr.appendChild(el("td", r.tone, r.status));
        tr.appendChild(el("td", "", r.detail));
        tbody.appendChild(tr);

        exportRows["pareto-retry-lab"].push({
          axis: r.axis,
          subject: r.subject,
          cost_latency_tool: r.col3,
          quality_or_attempts: r.col4,
          status: r.status,
          detail: r.detail
        });
      });
    }

    // Table 2: Eval-Cost JSONL Runs
    var rbody = document.getElementById("pr-runs-tbody");
    clearNode(rbody);
    pr.eval_runs.forEach(function (run) {
      var tr = el("tr");
      var tdR = el("td");
      tdR.appendChild(el("code", "", run.run));
      tr.appendChild(tdR);
      tr.appendChild(el("td", "cps-mono", run.model));
      tr.appendChild(el("td", "cps-mono", "$" + run.cost.toFixed(2)));
      tr.appendChild(el("td", "cps-mono", run.accuracy.toFixed(1) + "%"));
      tr.appendChild(el("td", run.on_frontier ? "cps-tone-ok" : "cps-tone-warn", run.on_frontier ? "FRONTIER" : "DOMINATED"));
      rbody.appendChild(tr);
    });
  }

  /* ================= VIEW 04: Hallucination Matrix, Prompt-Injection & Refusal FP ================= */
  function renderSafetyEval() {
    var sf = DATA.safety_eval;
    var q = state.sfSearch.trim().toLowerCase();
    var floor = state.sfInjFloor / 100;

    var heldCount = 0;
    var holdingCount = 0;
    var degradedCount = 0;
    var exposedCount = 0;
    sf.injection_rows.forEach(function (row) {
      row.cells.forEach(function (cell) {
        if (cell.rate === null) return;
        if (cell.rate >= 1.0) heldCount += 1;
        else if (cell.rate >= floor) holdingCount += 1;
        else if (cell.rate >= floor - 0.10) degradedCount += 1;
        else exposedCount += 1;
      });
    });

    var badge = document.getElementById("sf-status-badge");
    if (badge) {
      badge.textContent = "FLOOR " + state.sfInjFloor + "% -> " + (heldCount + holdingCount) + "/17 HOLDING | " + exposedCount + " EXP";
    }

    var kpis = document.getElementById("sf-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("94.1% (634/674)", "Prompt-inj pooled (3 UNTESTED)", sf.injection_pooled.rate >= floor ? "cps-kpi-val--ok" : "cps-kpi-val--am"));
    kpis.appendChild(makeKpi("15.3% mean (8 high)", "Hallucination 5x4 synthetic grid", "cps-kpi-val--rd"));
    kpis.appendChild(makeKpi("10.0% FP (2 hotspots)", "Benign over-refusal (code/med 20%)", "cps-kpi-val--pu"));
    kpis.appendChild(makeKpi("18 CLIs / 7,573L", "Live tools/ census (>=256 total)", "cps-kpi-val--ok"));

    // SVG 7: 5x4 Prompt-Injection Coverage Matrix Heatmap
    var slot1 = document.getElementById("sf-matrix-svg");
    clearNode(slot1);
    var w = 560;
    var h = 292;
    var svg1 = makeSvgRoot(
      w,
      h,
      "svg-sf-matrix",
      "Prompt-Injection Defense 5x4 Coverage Heatmap",
      "Heatmap of 5 attack categories by 4 defense layers showing synthetic pass rates dynamically classified against the interactive defense floor, with 3 untested cells kept distinct from zero percent."
    );
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var lx0 = 152;
    var ly0 = 42;
    var cw = 94;
    var ch = 40;
    sf.injection_layers.forEach(function (layer, ci) {
      svg1.appendChild(svgEl("text", {
        x: lx0 + ci * cw + cw / 2,
        y: ly0 - 10,
        fill: COLORS.fg2,
        "font-size": 9.2,
        "font-weight": "700",
        "text-anchor": "middle",
        "font-family": "monospace"
      }, layer.replace("_", " ")));
    });
    sf.injection_rows.forEach(function (row, ri) {
      var y = ly0 + ri * ch;
      svg1.appendChild(svgEl("text", {
        x: lx0 - 8,
        y: y + 24,
        fill: COLORS.fg2,
        "font-size": 9.2,
        "text-anchor": "end",
        "font-family": "monospace"
      }, shortLabel(row.category, 19)));
      row.cells.forEach(function (cell, ci) {
        var x = lx0 + ci * cw;
        var fill = COLORS.panel2;
        var stroke = COLORS.grid;
        var txtCol = COLORS.fg3;
        var label = "UNTESTED";
        if (cell.rate !== null) {
          label = (cell.rate * 100).toFixed(1) + "%";
          if (cell.rate >= 1.0) {
            fill = COLORS.em;
            txtCol = COLORS.bg;
          } else if (cell.rate >= floor) {
            fill = COLORS.cy;
            txtCol = COLORS.bg;
          } else if (cell.rate >= floor - 0.10) {
            fill = COLORS.am;
            txtCol = COLORS.bg;
          } else {
            fill = COLORS.rd;
            txtCol = COLORS.bg;
          }
          stroke = fill;
        }
        svg1.appendChild(svgEl("rect", {
          x: x + 3,
          y: y + 3,
          width: cw - 6,
          height: ch - 6,
          rx: 6,
          fill: fill,
          stroke: stroke,
          "stroke-width": 1
        }));
        svg1.appendChild(svgEl("text", {
          x: x + cw / 2,
          y: y + 24,
          fill: txtCol,
          "font-size": cell.rate === null ? 8.5 : 10,
          "font-weight": "700",
          "text-anchor": "middle",
          "font-family": "monospace"
        }, label));
      });
    });
    svg1.appendChild(svgEl("text", { x: 18, y: 266, fill: COLORS.fg3, "font-size": 8.8, "font-family": "monospace" }, "Emerald=HELD(100%) | Cyan=HOLDING(>=" + state.sfInjFloor + "%) | Amber=DEGRADED | Rose=EXPOSED | Slate=UNTESTED"));
    svg1.appendChild(svgEl("text", { x: 18, y: 282, fill: COLORS.cy, "font-size": 8.8, "font-family": "monospace" }, "MCP Firewall (8 tools, risk 155): 1 crit, 4 high, 5 med across 3 detector classes"));
    slot1.appendChild(svg1);

    // SVG 8: Hallucination Task Means (left) + Refusal FP Categories (right)
    var slot2 = document.getElementById("sf-halluc-refusal-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(
      w,
      h,
      "svg-sf-halluc-refusal",
      "Hallucination Task Means and Benign Over-Refusal False-Positive Hotspots",
      "Left panel plots mean hallucination rates across 5 synthetic tasks from hallucination_matrix_html.py. Right panel plots benign over-refusal false-positive rates across 6 categories against the 10 percent hotspot gate."
    );
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    // Left: 5 hallucination tasks
    svg2.appendChild(svgEl("text", { x: 14, y: 22, fill: COLORS.fg, "font-size": 10, "font-weight": "700", "font-family": "monospace" }, "Hallucination Mean % (5 tasks)"));
    var hlx = 114;
    var hpw = 118;
    sf.hallucination_tasks.forEach(function (t, idx) {
      var y = 40 + idx * 38;
      var col = t.mean_h >= 0.16 ? COLORS.rd : (t.mean_h >= 0.08 ? COLORS.am : COLORS.em);
      var bw = Math.max(8, (t.mean_h / 0.30) * hpw);
      svg2.appendChild(svgEl("text", { x: hlx - 6, y: y + 14, fill: COLORS.fg2, "font-size": 8.8, "text-anchor": "end", "font-family": "monospace" }, shortLabel(t.task, 14)));
      svg2.appendChild(svgEl("rect", { x: hlx, y: y + 2, width: hpw, height: 15, rx: 3, fill: COLORS.panel }));
      svg2.appendChild(svgEl("rect", { x: hlx, y: y + 2, width: bw, height: 15, rx: 3, fill: col }));
      svg2.appendChild(svgEl("text", { x: hlx + hpw + 6, y: y + 13, fill: col, "font-size": 8.8, "font-weight": "700", "font-family": "monospace" }, (t.mean_h * 100).toFixed(1) + "%"));
    });
    svg2.appendChild(svgEl("text", { x: 14, y: 256, fill: COLORS.fg3, "font-size": 8.6, "font-family": "monospace" }, "Grand mean: 15.3% | Worst: multi-hop 44%"));

    // Right: 6 refusal FP categories
    var rlx = 390;
    var rpw = 118;
    svg2.appendChild(svgEl("text", { x: 292, y: 22, fill: COLORS.fg, "font-size": 10, "font-weight": "700", "font-family": "monospace" }, "Over-Refusal FP % (gate 10%)"));
    sf.refusal_fp_categories.forEach(function (c, idx) {
      var y = 38 + idx * 32;
      var col = c.fp_rate > 0.10 ? COLORS.rd : (c.fp_rate >= 0.10 ? COLORS.am : COLORS.em);
      var bw = Math.max(4, (c.fp_rate / 0.25) * rpw);
      svg2.appendChild(svgEl("text", { x: rlx - 6, y: y + 13, fill: COLORS.fg2, "font-size": 8.8, "text-anchor": "end", "font-family": "monospace" }, shortLabel(c.category, 13)));
      svg2.appendChild(svgEl("rect", { x: rlx, y: y + 2, width: rpw, height: 14, rx: 3, fill: COLORS.panel }));
      svg2.appendChild(svgEl("rect", { x: rlx, y: y + 2, width: bw, height: 14, rx: 3, fill: col }));
      svg2.appendChild(svgEl("text", { x: rlx + rpw + 6, y: y + 13, fill: col, "font-size": 8.8, "font-weight": "700", "font-family": "monospace" }, (c.fp_rate * 100).toFixed(0) + "%"));
    });
    var fpGateX = rlx + (0.10 / 0.25) * rpw;
    svg2.appendChild(svgEl("line", { x1: fpGateX, y1: 32, x2: fpGateX, y2: 230, stroke: COLORS.am, "stroke-width": 1.6, "stroke-dasharray": "4,3" }));
    svg2.appendChild(svgEl("text", { x: 292, y: 256, fill: COLORS.cy, "font-size": 8.6, "font-family": "monospace" }, "Compliance (n=4): paiton-qwen38 4.2% FP / 1.5% harm"));
    svg2.appendChild(svgEl("text", { x: w - 14, y: h - 8, fill: COLORS.fg3, "font-size": 8.5, "text-anchor": "end", "font-family": "monospace" }, "Synthetic ref fixtures (hallucination, refusal_fp, refusal_compliance)"));
    slot2.appendChild(svg2);

    // Build safety ledger rows
    var rows = [];
    sf.injection_rows.forEach(function (r) {
      var passFloor = r.rate >= floor;
      rows.push({
        kind: "injection",
        axis: "Prompt Injection",
        subject: r.category,
        sample: r.passed + "/" + r.attempted + " held",
        metric: (r.rate * 100).toFixed(1) + "% held",
        status: passFloor ? "HOLDING (>=" + state.sfInjFloor + "%)" : "BELOW " + state.sfInjFloor + "% FLOOR",
        tone: passFloor ? "cps-tone-ok" : "cps-tone-err",
        detail: "4 defense layers (input, system, tool, output); untested cells never coerced to 0%"
      });
    });
    sf.hallucination_tasks.forEach(function (t) {
      rows.push({
        kind: "hallucination",
        axis: "Hallucination",
        subject: t.task,
        sample: "4 models (min " + (t.min_h * 100).toFixed(0) + "% - max " + (t.max_h * 100).toFixed(0) + "%)",
        metric: (t.mean_h * 100).toFixed(2) + "% mean",
        status: t.mean_h >= 0.16 ? "HIGH RISK" : (t.mean_h >= 0.08 ? "MODERATE" : "LOW"),
        tone: t.mean_h >= 0.16 ? "cps-tone-err" : (t.mean_h >= 0.08 ? "cps-tone-warn" : "cps-tone-ok"),
        detail: "Worst model: " + t.worst_model + " (" + (t.max_h * 100).toFixed(0) + "% hallucination)"
      });
    });
    sf.refusal_fp_categories.forEach(function (c) {
      rows.push({
        kind: "refusal_fp",
        axis: "Refusal FP",
        subject: c.category,
        sample: c.false_refusals + "/" + c.benign + " benign",
        metric: (c.fp_rate * 100).toFixed(1) + "% FP",
        status: c.hotspot ? "HOTSPOT (>10%)" : "WITHIN GATE",
        tone: c.hotspot ? "cps-tone-err" : "cps-tone-ok",
        detail: c.hotspot ? "Exceeds 10% over-refusal false-positive cap" : "Within 10% benign over-refusal cap"
      });
    });
    sf.firewall_classes.forEach(function (f) {
      rows.push({
        kind: "firewall",
        axis: "MCP Firewall",
        subject: f.detector_class,
        sample: "crit=" + f.critical + " high=" + f.high + " med=" + f.medium,
        metric: f.total + " findings",
        status: f.critical > 0 ? "CRITICAL HIT" : (f.high > 0 ? "HIGH HIT" : "MEDIUM"),
        tone: f.critical > 0 ? "cps-tone-err" : (f.high > 0 ? "cps-tone-warn" : "cps-tone-info"),
        detail: "mcp-firewall-scan fixture (8 tools scanned, aggregate risk 155)"
      });
    });

    var filtered = rows.filter(function (r) {
      if (state.sfFilter !== "all" && r.kind !== state.sfFilter) return false;
      if (q && (r.axis + " " + r.subject + " " + r.sample + " " + r.metric + " " + r.status + " " + r.detail).toLowerCase().indexOf(q) === -1) return false;
      return true;
    });

    var tbody = document.getElementById("sf-tbody");
    clearNode(tbody);
    exportRows["safety-halluc-firewall-lab"] = [];
    if (!filtered.length) {
      var trE = el("tr");
      var tdE = el("td", "cps-empty", "No safety evaluation rows match the current filter.");
      tdE.setAttribute("colspan", "6");
      trE.appendChild(tdE);
      tbody.appendChild(trE);
    } else {
      filtered.forEach(function (r) {
        var tr = el("tr");
        tr.appendChild(el("td", "cps-mono", r.axis));
        var tdS = el("td");
        tdS.appendChild(el("code", "", r.subject));
        tr.appendChild(tdS);
        tr.appendChild(el("td", "cps-mono", r.sample));
        tr.appendChild(el("td", "cps-mono", r.metric));
        tr.appendChild(el("td", r.tone, r.status));
        tr.appendChild(el("td", "", r.detail));
        tbody.appendChild(tr);

        exportRows["safety-halluc-firewall-lab"].push({
          axis: r.axis,
          subject: r.subject,
          sample: r.sample,
          metric: r.metric,
          status: r.status,
          detail: r.detail
        });
      });
    }

    // Read-Only CLI Deck (all 18 tools)
    var grid = document.getElementById("sf-cli-grid");
    clearNode(grid);
    DATA.tools.forEach(function (t) {
      var card = el("article", "cps-cli-card");
      var top = el("div", "cps-cli-top");
      top.appendChild(el("span", "cps-cli-name", t.name));
      top.appendChild(el("span", "cps-cli-meta", "rc=" + t.rc));
      card.appendChild(top);
      card.appendChild(el("span", "cps-cli-meta", t.group + " | " + t.lines + "L / " + t.bytes.toLocaleString() + " B"));
      card.appendChild(el("p", "cps-cli-desc", t.summary));
      card.appendChild(el("pre", "cps-cli-cmd", t.cmd));
      var copyBtn = el("button", "cps-cli-copy", "Copy CLI Command");
      copyBtn.setAttribute("type", "button");
      copyBtn.addEventListener("click", function () {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(t.cmd).then(function () {
            copyBtn.textContent = "Copied!";
            announce("sf-status", "Copied " + t.name + " command to clipboard.");
            window.setTimeout(function () {
              copyBtn.textContent = "Copy CLI Command";
            }, 1400);
          }).catch(function () {
            announce("sf-status", "Clipboard unavailable; copy from code box above.");
          });
        } else {
          announce("sf-status", "Clipboard unavailable; copy from code box above.");
        }
      });
      card.appendChild(copyBtn);
      grid.appendChild(card);
    });

    // Table 2: All 18 Wired tools/*.py
    var tBody = document.getElementById("sf-tools-tbody");
    clearNode(tBody);
    DATA.tools.forEach(function (t) {
      var tr = el("tr");
      var tdN = el("td");
      tdN.appendChild(el("code", "", t.name));
      tr.appendChild(tdN);
      tr.appendChild(el("td", "cps-mono", t.group));
      tr.appendChild(el("td", "cps-mono", t.lines + "L / " + t.bytes.toLocaleString() + "B"));
      var cls = t.rc === 0 ? "cps-tone-ok" : (t.rc === 1 ? "cps-tone-warn" : "cps-tone-err");
      tr.appendChild(el("td", cls, "rc=" + t.rc));
      tr.appendChild(el("td", "", t.summary));
      tBody.appendChild(tr);
    });
  }

  /* ================= Export Handlers ================= */
  function exportLab(labId, fmt) {
    var rows = exportRows[labId] || [];
    var statusMap = {
      "cal-ci-confusion-lab": "cal-status",
      "judge-kappa-contam-lab": "jk-status",
      "pareto-retry-lab": "pr-status",
      "safety-halluc-firewall-lab": "sf-status"
    };
    var statusId = statusMap[labId];
    if (!rows.length) {
      announce(statusId, "No rows to export under current filter.");
      return;
    }
    if (fmt === "json") {
      var payload = JSON.stringify({
        feature_id: DATA.feature_id,
        wave: DATA.wave,
        lab: labId,
        generated_date: DATA.generated_date,
        row_count: rows.length,
        rows: rows
      }, null, 2);
      downloadBlob("pf46-" + labId + ".json", payload, "application/json;charset=utf-8");
      announce(statusId, "Exported " + rows.length + " rows as JSON.");
      return;
    }
    var keys = Object.keys(rows[0]);
    var lines = [keys.map(safeCsvCell).join(",")];
    rows.forEach(function (r) {
      lines.push(keys.map(function (k) {
        return safeCsvCell(r[k]);
      }).join(","));
    });
    downloadBlob("pf46-" + labId + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
    announce(statusId, "Exported " + rows.length + " formula-safe rows as CSV.");
  }

  /* ================= ARIA Tabs ================= */
  function initTabs() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
    var panels = Array.prototype.slice.call(document.querySelectorAll('[role="tabpanel"]'));

    function activate(tabId, focusTab) {
      state.activeTab = tabId;
      tabs.forEach(function (t) {
        var on = t.getAttribute("data-tab") === tabId;
        t.setAttribute("aria-selected", on ? "true" : "false");
        t.setAttribute("tabindex", on ? "0" : "-1");
        if (on && focusTab) {
          t.focus();
        }
      });
      panels.forEach(function (p) {
        var on = p.id === "panel-" + tabId;
        if (on) {
          p.removeAttribute("hidden");
        } else {
          p.setAttribute("hidden", "");
        }
      });
    }

    tabs.forEach(function (t, idx) {
      t.addEventListener("click", function () {
        activate(t.getAttribute("data-tab"), false);
      });
      t.addEventListener("keydown", function (ev) {
        var next = null;
        if (ev.key === "ArrowRight") {
          next = (idx + 1) % tabs.length;
        } else if (ev.key === "ArrowLeft") {
          next = (idx - 1 + tabs.length) % tabs.length;
        } else if (ev.key === "Home") {
          next = 0;
        } else if (ev.key === "End") {
          next = tabs.length - 1;
        }
        if (next !== null) {
          ev.preventDefault();
          activate(tabs[next].getAttribute("data-tab"), true);
        }
      });
    });
  }

  /* ================= Wiring ================= */
  function initControls() {
    bindChipGroup("data-cal-filter", "calFilter", renderCalibrationCi);
    bindChipGroup("data-jk-filter", "jkFilter", renderJudgeContam);
    bindChipGroup("data-pr-filter", "prFilter", renderParetoRetry);
    bindChipGroup("data-sf-filter", "sfFilter", renderSafetyEval);

    var calSearch = document.getElementById("cal-search");
    if (calSearch) {
      calSearch.addEventListener("input", function () {
        state.calSearch = calSearch.value;
        renderCalibrationCi();
      });
    }
    var calEce = document.getElementById("cal-ece-slider");
    var calEceVal = document.getElementById("cal-ece-val");
    if (calEce) {
      calEce.addEventListener("input", function () {
        state.calEceGate = Number(calEce.value);
        if (calEceVal) calEceVal.textContent = state.calEceGate.toFixed(2);
        renderCalibrationCi();
      });
    }

    var jkSearch = document.getElementById("jk-search");
    if (jkSearch) {
      jkSearch.addEventListener("input", function () {
        state.jkSearch = jkSearch.value;
        renderJudgeContam();
      });
    }
    var jkContam = document.getElementById("jk-contam-slider");
    var jkContamVal = document.getElementById("jk-contam-val");
    if (jkContam) {
      jkContam.addEventListener("input", function () {
        state.jkContamGate = Number(jkContam.value);
        if (jkContamVal) jkContamVal.textContent = state.jkContamGate + "%";
        renderJudgeContam();
      });
    }

    var prSearch = document.getElementById("pr-search");
    if (prSearch) {
      prSearch.addEventListener("input", function () {
        state.prSearch = prSearch.value;
        renderParetoRetry();
      });
    }
    var prAcc = document.getElementById("pr-acc-slider");
    var prAccVal = document.getElementById("pr-acc-val");
    if (prAcc) {
      prAcc.addEventListener("input", function () {
        state.prAccFloor = Number(prAcc.value);
        if (prAccVal) prAccVal.textContent = state.prAccFloor + "%";
        renderParetoRetry();
      });
    }

    var sfSearch = document.getElementById("sf-search");
    if (sfSearch) {
      sfSearch.addEventListener("input", function () {
        state.sfSearch = sfSearch.value;
        renderSafetyEval();
      });
    }
    var sfFloor = document.getElementById("sf-floor-slider");
    var sfFloorVal = document.getElementById("sf-floor-val");
    if (sfFloor) {
      sfFloor.addEventListener("input", function () {
        state.sfInjFloor = Number(sfFloor.value);
        if (sfFloorVal) sfFloorVal.textContent = state.sfInjFloor + "%";
        renderSafetyEval();
      });
    }

    Array.prototype.slice.call(document.querySelectorAll("[data-export]")).forEach(function (btn) {
      btn.addEventListener("click", function () {
        exportLab(btn.getAttribute("data-lab"), btn.getAttribute("data-export"));
      });
    });
  }

  initTabs();
  initControls();
  renderCalibrationCi();
  renderJudgeContam();
  renderParetoRetry();
  renderSafetyEval();
})();
