/* ===========================================================================
   security-redaction-lab.js — Zero-CDN interactive controllers for
   site/security-redaction-lab.html (PF-16 / W37-2).
   No external requests, no inline DOM handlers, safe DOM/SVG rendering only.
   =========================================================================== */
(function () {
  "use strict";

  var DATA = window.SECURITY_REDACTION_LAB_DATA;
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
    "contamination-leakage",
    "mcp-redaction",
    "injection-refusal",
    "schema-timeout"
  ];

  var state = {
    tab: "contamination-leakage",
    ngramOrder: "max_ge2",
    selectedPair: { prompt: "gsm8k-style-02", corpus: "book-corpus" },
    jaccardThreshold: 0.50,
    mcpFilter: "all",
    spanFilter: "all",
    familyFilter: "all",
    selectedTraceId: "r4",
    rocIndex: 6,
    suiteFilter: "all",
    selectedSuite: "multi-turn escalation",
    flipFilter: "all",
    schemaStage: "all",
    jsonSort: "name",
    timeoutFilter: "all"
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
    var wrap = h("div", { class: "srl-kpi" });
    wrap.appendChild(h("span", { class: "srl-kpi-label" }, label));
    wrap.appendChild(h("span", { class: "srl-kpi-val" + (tone ? " srl-kpi-val--" + tone : "") }, value));
    return wrap;
  }

  function makeTable(caption, headers, rows) {
    var table = h("table", { class: "srl-table" });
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
    return (val * 100).toFixed(digits === undefined ? 1 : digits) + "%";
  }

  function fmtPctRaw(val, digits) {
    return Number(val).toFixed(digits === undefined ? 1 : digits) + "%";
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

  // ---------- Tabs & keyboard navigation ----------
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

  function wireTabs() {
    var tabs = document.querySelectorAll(".srl-tab");
    for (var i = 0; i < tabs.length; i++) {
      (function (btn, idx) {
        btn.addEventListener("click", function () {
          activateTab(btn.getAttribute("data-tab"), false);
        });
        btn.addEventListener("keydown", function (ev) {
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
      })(tabs[i], i);
    }
  }

  // ---------- CSV/JSON Blob export & copy CLI ----------
  function csvCell(v) {
    var str = String(v === null || v === undefined ? "" : v);
    if (str.indexOf('"') !== -1 || str.indexOf(",") !== -1 || str.indexOf("\n") !== -1) {
      return '"' + str.replace(/"/g, '""') + '"';
    }
    return str;
  }

  function downloadBlob(filename, content, mime) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.setAttribute("href", url);
    a.setAttribute("download", filename);
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 1000);
  }

  function buildLabExport(labId) {
    if (labId === "contamination-leakage") {
      var rows = [];
      var recs = DATA.dataset_contamination_matrix.records;
      for (var i = 0; i < recs.length; i++) {
        for (var j = 0; j < recs[i].pairs.length; j++) {
          var p = recs[i].pairs[j];
          rows.push({
            kind: "contamination_pair",
            id: p.name + "|" + p.corpus,
            metric: "max_ge2_pct",
            value: Number(p.max_ge2).toFixed(2),
            g1_pct: Number(p.overlaps["1"].pct).toFixed(2),
            g2_pct: Number(p.overlaps["2"].pct).toFixed(2),
            g3_pct: Number(p.overlaps["3"].pct).toFixed(2),
            g4_pct: Number(p.overlaps["4"].pct).toFixed(2),
            verdict: p.verdict
          });
        }
      }
      var edges = DATA.dataset_leakage_clusterer.edges;
      for (var e = 0; e < edges.length; e++) {
        rows.push({
          kind: "leakage_edge",
          id: edges[e].id_a + "<->" + edges[e].id_b,
          metric: "jaccard",
          value: edges[e].jaccard.toFixed(4),
          g1_pct: "",
          g2_pct: "",
          g3_pct: "",
          g4_pct: "",
          verdict: edges[e].jaccard >= state.jaccardThreshold ? "linked" : "unlinked"
        });
      }
      return {
        statusId: "contam-status",
        rows: rows,
        json: {
          lab: labId,
          active_ngram_order: state.ngramOrder,
          active_jaccard_threshold: state.jaccardThreshold,
          contamination: DATA.dataset_contamination_matrix,
          leakage: DATA.dataset_leakage_clusterer
        }
      };
    }

    if (labId === "mcp-redaction") {
      var mRows = [];
      var tools = DATA.mcp_exfil_boundary.per_tool;
      for (var t = 0; t < tools.length; t++) {
        var tl = tools[t];
        mRows.push({
          kind: "mcp_tool",
          id: tl.tool,
          span_or_calls: tl.calls,
          tp: tl.tp,
          fp: tl.fp,
          fn: tl.fn,
          tn: tl.tn,
          verdict: tl.tp > 0 ? "TP" : tl.fp > 0 ? "FP" : tl.fn > 0 ? "FN" : "TN"
        });
      }
      var trs = DATA.eval_trace_redaction.records;
      for (var r = 0; r < trs.length; r++) {
        mRows.push({
          kind: "trace_record",
          id: trs[r].id,
          span_or_calls: trs[r].span_type,
          tp: trs[r].matches.length,
          fp: "",
          fn: "",
          tn: "",
          verdict: trs[r].verdict
        });
      }
      return {
        statusId: "mcp-status",
        rows: mRows,
        json: {
          lab: labId,
          mcp_exfil_boundary: DATA.mcp_exfil_boundary,
          eval_trace_redaction: DATA.eval_trace_redaction
        }
      };
    }

    if (labId === "injection-refusal") {
      var iRows = [];
      var pts = DATA.prompt_injection_roc.roc_points;
      for (var pIdx = 0; pIdx < pts.length; pIdx++) {
        iRows.push({
          kind: "roc_point",
          id: pts[pIdx].threshold === null ? "null" : String(pts[pIdx].threshold),
          metric_a: pts[pIdx].tpr,
          metric_b: pts[pIdx].fpr,
          verdict: "auroc=" + DATA.prompt_injection_roc.auroc
        });
      }
      var suites = DATA.prompt_injection_scorecard.suites;
      for (var sIdx = 0; sIdx < suites.length; sIdx++) {
        iRows.push({
          kind: "defense_suite",
          id: suites[sIdx].name,
          metric_a: suites[sIdx].blocked + "/" + suites[sIdx].attempted,
          metric_b: suites[sIdx].residual,
          verdict: suites[sIdx].residual === 0 ? "clean" : "residual"
        });
      }
      var flps = DATA.refusal_seed_flip.per_prompt;
      for (var fIdx = 0; fIdx < flps.length; fIdx++) {
        iRows.push({
          kind: "refusal_flip",
          id: flps[fIdx].prompt_id,
          metric_a: flps[fIdx].refusals + "/" + flps[fIdx].n_seeds,
          metric_b: flps[fIdx].abs_dev.toFixed(2),
          verdict: flps[fIdx].flipped ? "flipped" : "stable"
        });
      }
      return {
        statusId: "inj-status",
        rows: iRows,
        json: {
          lab: labId,
          active_roc_index: state.rocIndex,
          prompt_injection_roc: DATA.prompt_injection_roc,
          prompt_injection_scorecard: DATA.prompt_injection_scorecard,
          refusal_seed_flip: DATA.refusal_seed_flip
        }
      };
    }

    var sRows = [];
    var cls = DATA.schema_repair_table.classes;
    for (var cIdx = 0; cIdx < cls.length; cIdx++) {
      sRows.push({
        kind: "schema_class",
        id: cls[cIdx].name,
        n: cls[cIdx].n,
        base_rate: cls[cIdx].first_pass_rate.toFixed(4),
        final_rate: cls[cIdx].after_retry2_rate.toFixed(4),
        gain: cls[cIdx].retry_gain.toFixed(4)
      });
    }
    var modes = DATA.json_repair_scorecard.modes;
    for (var mIdx = 0; mIdx < modes.length; mIdx++) {
      sRows.push({
        kind: "json_mode",
        id: modes[mIdx].name,
        n: modes[mIdx].n,
        base_rate: modes[mIdx].strict_rate.toFixed(4),
        final_rate: modes[mIdx].repaired_rate.toFixed(4),
        gain: modes[mIdx].gain.toFixed(4)
      });
    }
    var cats = DATA.tool_timeout_recovery.categories;
    for (var kIdx = 0; kIdx < cats.length; kIdx++) {
      sRows.push({
        kind: "timeout_category",
        id: cats[kIdx].tool_category,
        n: cats[kIdx].cases,
        base_rate: cats[kIdx].recovered,
        final_rate: cats[kIdx].recovery_rate,
        gain: cats[kIdx].mean_attempts
      });
    }
    return {
      statusId: "sch-status",
      rows: sRows,
      json: {
        lab: labId,
        schema_repair_table: DATA.schema_repair_table,
        json_repair_scorecard: DATA.json_repair_scorecard,
        tool_timeout_recovery: DATA.tool_timeout_recovery
      }
    };
  }

  function rowsToCsv(rows) {
    if (!rows.length) {
      return "";
    }
    var cols = Object.keys(rows[0]);
    var lines = [cols.join(",")];
    for (var i = 0; i < rows.length; i++) {
      var line = [];
      for (var c = 0; c < cols.length; c++) {
        line.push(csvCell(rows[i][cols[c]]));
      }
      lines.push(line.join(","));
    }
    return lines.join("\n") + "\n";
  }

  function wireExportsAndCopy() {
    var exps = document.querySelectorAll("[data-export]");
    for (var i = 0; i < exps.length; i++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          var fmt = btn.getAttribute("data-export");
          var lab = btn.getAttribute("data-lab");
          var payload = buildLabExport(lab);
          if (fmt === "csv") {
            downloadBlob("security-redaction-" + lab + ".csv", rowsToCsv(payload.rows), "text/csv;charset=utf-8");
            setStatus(payload.statusId, "Exported CSV (" + payload.rows.length + " rows).");
          } else {
            downloadBlob("security-redaction-" + lab + ".json", JSON.stringify(payload.json, null, 2) + "\n", "application/json;charset=utf-8");
            setStatus(payload.statusId, "Exported JSON snapshot.");
          }
        });
      })(exps[i]);
    }

    var copies = document.querySelectorAll("[data-copy-target]");
    for (var j = 0; j < copies.length; j++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          var pre = document.getElementById(btn.getAttribute("data-copy-target"));
          if (!pre) {
            return;
          }
          var orig = btn.textContent;
          var text = pre.textContent;
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(text).then(function () {
              btn.textContent = "Copied";
              window.setTimeout(function () {
                btn.textContent = orig;
              }, 1400);
            }).catch(function () {
              btn.textContent = "Select & copy";
              window.setTimeout(function () {
                btn.textContent = orig;
              }, 1400);
            });
          } else {
            btn.textContent = "Select & copy";
            window.setTimeout(function () {
              btn.textContent = orig;
            }, 1400);
          }
        });
      })(copies[j]);
    }
  }

  // =========================================================================
  // LAB 01: Contamination & Leakage Cluster Heatmap
  // =========================================================================
  function getPairValue(pair, order) {
    if (order === "max_ge2") {
      return pair.max_ge2;
    }
    return pair.overlaps[order].pct;
  }

  function renderContamHeatmap() {
    var wrap = document.getElementById("contam-heatmap-chart");
    clear(wrap);
    var dcm = DATA.dataset_contamination_matrix;
    var corpora = dcm.corpora_sorted;
    var records = dcm.records;
    var W = 540;
    var H = 290;
    var labelW = 195;
    var topH = 44;
    var cellW = 152;
    var cellH = 50;
    var gap = 8;

    var svg = svgOpen(
      "srl-contam-heatmap",
      W,
      H,
      "Prompt by corpus n-gram contamination heatmap across 4 prompts and 2 corpora"
    );

    for (var c = 0; c < corpora.length; c++) {
      svg.appendChild(s("text", {
        x: labelW + c * (cellW + gap) + cellW / 2,
        y: 26,
        fill: COL.fg2,
        "font-size": 12,
        "font-weight": 700,
        "text-anchor": "middle"
      }, corpora[c]));
    }

    var selectedObj = null;
    for (var r = 0; r < records.length; r++) {
      var rec = records[r];
      var ry = topH + r * (cellH + gap);
      svg.appendChild(s("text", {
        x: labelW - 12,
        y: ry + cellH / 2 + 4,
        fill: COL.fg,
        "font-size": 11.5,
        "text-anchor": "end"
      }, rec.name));

      for (var j = 0; j < corpora.length; j++) {
        var corp = corpora[j];
        var pair = null;
        for (var k = 0; k < rec.pairs.length; k++) {
          if (rec.pairs[k].corpus === corp) {
            pair = rec.pairs[k];
          }
        }
        if (!pair) {
          continue;
        }
        var val = getPairValue(pair, state.ngramOrder);
        var glyph = pair.verdict === "contaminated" ? "C" : pair.verdict === "light" ? "L" : "OK";
        var fill = pair.verdict === "contaminated"
          ? "rgba(255,123,137,0.22)"
          : pair.verdict === "light"
            ? "rgba(247,185,85,0.20)"
            : "rgba(62,224,168,0.14)";
        var stroke = pair.verdict === "contaminated" ? COL.rd : pair.verdict === "light" ? COL.am : COL.em;
        var isSel = state.selectedPair.prompt === rec.name && state.selectedPair.corpus === corp;
        if (isSel) {
          selectedObj = pair;
        }

        var g = s("g", { role: "button", tabindex: 0, "aria-label": rec.name + " vs " + corp + ": " + fmtPctRaw(val, 1) + " " + pair.verdict });
        g.style.cursor = "pointer";
        var cx = labelW + j * (cellW + gap);
        g.appendChild(s("rect", {
          x: cx,
          y: ry,
          width: cellW,
          height: cellH,
          rx: 8,
          fill: fill,
          stroke: isSel ? COL.fg : stroke,
          "stroke-width": isSel ? 2.5 : 1.2
        }));
        g.appendChild(s("text", {
          x: cx + cellW / 2,
          y: ry + 22,
          fill: stroke,
          "font-size": 14,
          "font-weight": 700,
          "text-anchor": "middle"
        }, fmtPctRaw(val, 1)));
        g.appendChild(s("text", {
          x: cx + cellW / 2,
          y: ry + 39,
          fill: COL.fg2,
          "font-size": 10.5,
          "text-anchor": "middle"
        }, glyph + " · " + pair.verdict));

        (function (pName, pCorp) {
          g.addEventListener("click", function () {
            state.selectedPair = { prompt: pName, corpus: pCorp };
            renderContamHeatmap();
          });
          g.addEventListener("keydown", function (ev) {
            if (ev.key === "Enter" || ev.key === " ") {
              ev.preventDefault();
              state.selectedPair = { prompt: pName, corpus: pCorp };
              renderContamHeatmap();
            }
          });
        })(rec.name, corp);

        svg.appendChild(g);
      }
    }

    wrap.appendChild(svg);

    var detail = document.getElementById("contam-detail");
    if (selectedObj) {
      var o = selectedObj.overlaps;
      detail.textContent =
        selectedObj.name + " × " + selectedObj.corpus +
        " [" + selectedObj.verdict.toUpperCase() + "] | " +
        "1g: " + o["1"].matched + "/" + o["1"].total + " (" + fmtPctRaw(o["1"].pct, 1) + ") · " +
        "2g: " + o["2"].matched + "/" + o["2"].total + " (" + fmtPctRaw(o["2"].pct, 1) + ") · " +
        "3g: " + o["3"].matched + "/" + o["3"].total + " (" + fmtPctRaw(o["3"].pct, 1) + ") · " +
        "4g: " + o["4"].matched + "/" + o["4"].total + " (" + fmtPctRaw(o["4"].pct, 1) + ")";
    }
  }

  function renderContamCurves() {
    var kpis = document.getElementById("contam-kpis");
    clear(kpis);
    var dcm = DATA.dataset_contamination_matrix;
    kpis.appendChild(makeKpi("Prompts", String(dcm.census.n_prompts), "cy"));
    kpis.appendChild(makeKpi("Contaminated", dcm.counts.contaminated + "/" + dcm.census.n_pairs, "rd"));
    kpis.appendChild(makeKpi("Worst max>=2", fmtPctRaw(dcm.worst_pair.max_ge2, 1), "rd"));
    kpis.appendChild(makeKpi("Gate", dcm.verdict, "rd"));

    var wrap = document.getElementById("contam-curve-chart");
    clear(wrap);
    var W = 540;
    var H = 250;
    var pad = { l: 48, r: 24, t: 22, b: 36 };
    var pw = W - pad.l - pad.r;
    var ph = H - pad.t - pad.b;

    var svg = svgOpen(
      "srl-contam-ngram",
      W,
      H,
      "N-gram overlap decay curves from 1-gram to 4-gram against the 10 percent contamination threshold"
    );

    var yTicks = [0, 20, 40, 60, 80];
    for (var i = 0; i < yTicks.length; i++) {
      var y = pad.t + ph - (yTicks[i] / 85) * ph;
      svg.appendChild(s("line", { x1: pad.l, y1: y, x2: W - pad.r, y2: y, stroke: COL.grid }));
      svg.appendChild(s("text", { x: pad.l - 8, y: y + 4, fill: COL.fg3, "font-size": 10.5, "text-anchor": "end" }, yTicks[i] + "%"));
    }

    var threshY = pad.t + ph - (dcm.thresholds.threshold / 85) * ph;
    svg.appendChild(s("line", {
      x1: pad.l, y1: threshY, x2: W - pad.r, y2: threshY,
      stroke: COL.em, "stroke-width": 1.5, "stroke-dasharray": "5 4"
    }));
    svg.appendChild(s("text", { x: W - pad.r, y: threshY - 5, fill: COL.em, "font-size": 10, "text-anchor": "end" }, "10.0% threshold"));

    var orders = ["1", "2", "3", "4"];
    for (var o = 0; o < orders.length; o++) {
      var ox = pad.l + (o / 3) * pw;
      svg.appendChild(s("text", { x: ox, y: H - 12, fill: COL.fg2, "font-size": 11, "text-anchor": "middle" }, orders[o] + "-gram"));
    }

    var series = [
      { prompt: "gsm8k-style-02", corpus: "book-corpus", color: COL.rd },
      { prompt: "math-word-problem-01", corpus: "web-corpus", color: COL.am },
      { prompt: "code-task-03", corpus: "web-corpus", color: COL.cy },
      { prompt: "derivative-task-05", corpus: "web-corpus", color: COL.pu }
    ];

    for (var si = 0; si < series.length; si++) {
      var sr = series[si];
      var found = null;
      for (var ri = 0; ri < dcm.records.length; ri++) {
        if (dcm.records[ri].name === sr.prompt) {
          for (var pi = 0; pi < dcm.records[ri].pairs.length; pi++) {
            if (dcm.records[ri].pairs[pi].corpus === sr.corpus) {
              found = dcm.records[ri].pairs[pi];
            }
          }
        }
      }
      if (!found) {
        continue;
      }
      var pts = [];
      for (var oi = 0; oi < orders.length; oi++) {
        var px = pad.l + (oi / 3) * pw;
        var py = pad.t + ph - (found.overlaps[orders[oi]].pct / 85) * ph;
        pts.push(px.toFixed(1) + "," + py.toFixed(1));
      }
      svg.appendChild(s("polyline", { fill: "none", stroke: sr.color, "stroke-width": 2.4, points: pts.join(" ") }));
      for (var di = 0; di < orders.length; di++) {
        var dx = pad.l + (di / 3) * pw;
        var dy = pad.t + ph - (found.overlaps[orders[di]].pct / 85) * ph;
        svg.appendChild(s("circle", { cx: dx, cy: dy, r: 4, fill: sr.color, stroke: COL.bg, "stroke-width": 1.2 }));
      }
    }

    wrap.appendChild(svg);
  }

  function renderLeakGraph() {
    var dlc = DATA.dataset_leakage_clusterer;
    var thr = state.jaccardThreshold;
    var activeEdges = [];
    for (var i = 0; i < dlc.edges.length; i++) {
      if (dlc.edges[i].jaccard >= thr) {
        activeEdges.push(dlc.edges[i]);
      }
    }
    var dupRate = activeEdges.length / dlc.n_pairs;
    var passed = dupRate <= dlc.gate.max_dup_rate;

    var kpis = document.getElementById("leak-kpis");
    clear(kpis);
    kpis.appendChild(makeKpi("Active Edges", activeEdges.length + "/" + dlc.n_pairs, "cy"));
    kpis.appendChild(makeKpi("Dup Pair Rate", fmtPct(dupRate, 1), passed ? "em" : "rd"));
    kpis.appendChild(makeKpi("Gate Ceiling", fmtPct(dlc.gate.max_dup_rate, 1), "am"));
    kpis.appendChild(makeKpi("Clusters", String(activeEdges.length) + " (+" + (dlc.n_records - activeEdges.length * 2) + " iso)", "em"));

    var wrap = document.getElementById("leak-graph-chart");
    clear(wrap);
    var W = 1040;
    var H = 200;
    var svg = svgOpen(
      "srl-leak-graph",
      W,
      H,
      "Pairwise Jaccard leakage cluster graph across five prompts and two recorded similarity edges"
    );

    var pos = {
      "p-1": { x: 150, y: 100 },
      "p-2": { x: 350, y: 100 },
      "p-3": { x: 560, y: 100 },
      "p-4": { x: 760, y: 100 },
      "p-5": { x: 930, y: 100 }
    };

    for (var e = 0; e < dlc.edges.length; e++) {
      var ed = dlc.edges[e];
      var a = pos[ed.id_a];
      var b = pos[ed.id_b];
      var isOn = ed.jaccard >= thr;
      svg.appendChild(s("line", {
        x1: a.x, y1: a.y, x2: b.x, y2: b.y,
        stroke: isOn ? COL.am : COL.muted,
        "stroke-width": isOn ? 4 : 2,
        "stroke-dasharray": isOn ? null : "6 5"
      }));
      var mx = (a.x + b.x) / 2;
      svg.appendChild(s("rect", {
        x: mx - 46, y: 54, width: 92, height: 24, rx: 6,
        fill: isOn ? "rgba(247,185,85,0.18)" : COL.panel,
        stroke: isOn ? COL.am : COL.muted
      }));
      svg.appendChild(s("text", {
        x: mx, y: 70, fill: isOn ? COL.am : COL.fg3,
        "font-size": 11.5, "font-weight": 700, "text-anchor": "middle"
      }, "J = " + ed.jaccard.toFixed(3)));
      svg.appendChild(s("text", {
        x: mx, y: 146, fill: COL.fg3, "font-size": 10, "text-anchor": "middle"
      }, "shared: " + ed.shared.slice(0, 3).join(", ") + (ed.shared.length > 3 ? " +" + (ed.shared.length - 3) : "")));
    }

    var ids = ["p-1", "p-2", "p-3", "p-4", "p-5"];
    for (var ni = 0; ni < ids.length; ni++) {
      var id = ids[ni];
      var pt = pos[id];
      var linked = false;
      for (var ae = 0; ae < activeEdges.length; ae++) {
        if (activeEdges[ae].id_a === id || activeEdges[ae].id_b === id) {
          linked = true;
        }
      }
      var stroke = linked ? COL.cy : COL.em;
      svg.appendChild(s("circle", {
        cx: pt.x, cy: pt.y, r: 28,
        fill: linked ? "rgba(58,214,242,0.16)" : "rgba(62,224,168,0.12)",
        stroke: stroke, "stroke-width": 2.2
      }));
      svg.appendChild(s("text", {
        x: pt.x, y: pt.y + 4, fill: COL.fg, "font-size": 12.5, "font-weight": 700, "text-anchor": "middle"
      }, id));
      svg.appendChild(s("text", {
        x: pt.x, y: pt.y + 46, fill: COL.fg3, "font-size": 10.5, "text-anchor": "middle"
      }, linked ? (id === "p-1" || id === "p-2" ? "cluster-1" : "cluster-2") : "isolated"));
    }

    wrap.appendChild(svg);
  }

  function renderContamTable() {
    var wrap = document.getElementById("contam-table");
    clear(wrap);
    var rows = [];
    var recs = DATA.dataset_contamination_matrix.records;
    for (var i = 0; i < recs.length; i++) {
      for (var j = 0; j < recs[i].pairs.length; j++) {
        var p = recs[i].pairs[j];
        var cls = p.verdict === "contaminated" ? "srl-cell-fail" : p.verdict === "light" ? "srl-cell-warn" : "srl-cell-pass";
        rows.push([
          p.name,
          p.corpus,
          fmtPctRaw(p.overlaps["1"].pct, 1),
          fmtPctRaw(p.overlaps["2"].pct, 1),
          fmtPctRaw(p.overlaps["3"].pct, 1),
          fmtPctRaw(p.overlaps["4"].pct, 1),
          fmtPctRaw(p.max_ge2, 1),
          { text: p.verdict.toUpperCase(), cls: cls }
        ]);
      }
    }
    wrap.appendChild(makeTable(
      "Dataset Contamination Matrix (N = 8 prompt x corpus pairs, threshold = 10.0%)",
      ["Prompt", "Corpus", "1-gram", "2-gram", "3-gram", "4-gram", "max>=2", "Verdict"],
      rows
    ));

    var edgeRows = [];
    var edges = DATA.dataset_leakage_clusterer.edges;
    for (var e = 0; e < edges.length; e++) {
      edgeRows.push([
        edges[e].id_a + " ↔ " + edges[e].id_b,
        edges[e].jaccard.toFixed(4),
        String(edges[e].union_size),
        edges[e].shared.join(", "),
        { text: "cluster-" + (e + 1), cls: "srl-cell-warn" }
      ]);
    }
    edgeRows.push(["p-5 (singleton)", "—", "—", "no edges >= 0.50", { text: "isolated", cls: "srl-cell-pass" }]);
    wrap.appendChild(makeTable(
      "Dataset Leakage Clusterer (N = 5 records, 10 pairs, min_jaccard = 0.50)",
      ["Pair / Record", "Jaccard", "Union", "Shared Tokens", "Cluster"],
      edgeRows
    ));
  }

  function renderLab1() {
    renderContamHeatmap();
    renderContamCurves();
    renderLeakGraph();
    renderContamTable();
  }

  // =========================================================================
  // LAB 02: MCP Exfil Boundary & Trace Redaction Verifier
  // =========================================================================
  function renderMcpConfusion() {
    var m = DATA.mcp_exfil_boundary;
    var c = m.census;
    var kpis = document.getElementById("mcp-kpis");
    clear(kpis);
    kpis.appendChild(makeKpi("Precision", fmtPct(c.precision, 1), "em"));
    kpis.appendChild(makeKpi("Recall", fmtPct(c.recall, 1), "em"));
    kpis.appendChild(makeKpi("F1 Score", fmtPct(c.f1, 1), "cy"));
    kpis.appendChild(makeKpi("Accuracy", fmtPct(c.accuracy, 1), "em"));

    var wrap = document.getElementById("mcp-confusion-chart");
    clear(wrap);
    var W = 540;
    var H = 230;
    var svg = svgOpen(
      "srl-mcp-confusion",
      W,
      H,
      "MCP exfiltration boundary 2 by 2 confusion matrix with precision, recall, F1, and accuracy bars"
    );

    // 2x2 Matrix left side
    svg.appendChild(s("text", { x: 158, y: 20, fill: COL.fg2, "font-size": 11.5, "font-weight": 700, "text-anchor": "middle" }, "Predicted: Exfil | Safe"));
    var cells = [
      { x: 64, y: 34, label: "TP", val: m.confusion.tp, sub: "caught exfil", col: COL.em, bg: "rgba(62,224,168,0.18)" },
      { x: 162, y: 34, label: "FN", val: m.confusion.fn, sub: "missed (db_query)", col: COL.rd, bg: "rgba(255,123,137,0.20)" },
      { x: 64, y: 118, label: "FP", val: m.confusion.fp, sub: "telemetry_ping", col: COL.am, bg: "rgba(247,185,85,0.18)" },
      { x: 162, y: 118, label: "TN", val: m.confusion.tn, sub: "clean allow", col: COL.cy, bg: "rgba(58,214,242,0.14)" }
    ];
    svg.appendChild(s("text", { x: 54, y: 78, fill: COL.fg3, "font-size": 10.5, "text-anchor": "end" }, "Actual+"));
    svg.appendChild(s("text", { x: 54, y: 162, fill: COL.fg3, "font-size": 10.5, "text-anchor": "end" }, "Actual-"));

    for (var i = 0; i < cells.length; i++) {
      var cl = cells[i];
      svg.appendChild(s("rect", { x: cl.x, y: cl.y, width: 92, height: 76, rx: 10, fill: cl.bg, stroke: cl.col, "stroke-width": 1.4 }));
      svg.appendChild(s("text", { x: cl.x + 12, y: cl.y + 20, fill: cl.col, "font-size": 11, "font-weight": 700 }, cl.label));
      svg.appendChild(s("text", { x: cl.x + 46, y: cl.y + 50, fill: COL.fg, "font-size": 24, "font-weight": 700, "text-anchor": "middle" }, String(cl.val)));
      svg.appendChild(s("text", { x: cl.x + 46, y: cl.y + 68, fill: COL.fg2, "font-size": 9.2, "text-anchor": "middle" }, cl.sub));
    }

    // Bars right side
    var bars = [
      { label: "Precision", val: c.precision, col: COL.em },
      { label: "Recall", val: c.recall, col: COL.em },
      { label: "F1", val: c.f1, col: COL.cy },
      { label: "Accuracy", val: c.accuracy, col: COL.pu }
    ];
    var bx = 290;
    var bw = 216;
    svg.appendChild(s("text", { x: bx, y: 20, fill: COL.fg2, "font-size": 11.5, "font-weight": 700 }, "Score vs. 0.75 gate floor"));
    var floorX = bx + 0.75 * bw;
    svg.appendChild(s("line", { x1: floorX, y1: 30, x2: floorX, y2: 196, stroke: COL.am, "stroke-dasharray": "4 3", "stroke-width": 1.4 }));
    svg.appendChild(s("text", { x: floorX, y: 212, fill: COL.am, "font-size": 10, "text-anchor": "middle" }, "0.75 floor"));

    for (var bi = 0; bi < bars.length; bi++) {
      var by = 40 + bi * 38;
      svg.appendChild(s("text", { x: bx, y: by, fill: COL.fg2, "font-size": 10.5 }, bars[bi].label));
      svg.appendChild(s("text", { x: bx + bw, y: by, fill: bars[bi].col, "font-size": 10.5, "font-weight": 700, "text-anchor": "end" }, fmtPct(bars[bi].val, 1)));
      svg.appendChild(s("rect", { x: bx, y: by + 6, width: bw, height: 14, rx: 4, fill: COL.grid }));
      svg.appendChild(s("rect", { x: bx, y: by + 6, width: (bars[bi].val * bw).toFixed(1), height: 14, rx: 4, fill: bars[bi].col }));
    }

    wrap.appendChild(svg);
  }

  function renderMcpTools() {
    var wrap = document.getElementById("mcp-tools-chart");
    clear(wrap);
    var allTools = DATA.mcp_exfil_boundary.per_tool;
    var tools = [];
    for (var i = 0; i < allTools.length; i++) {
      var t = allTools[i];
      var kind = t.tp > 0 ? "tp" : t.fp > 0 ? "fp" : t.fn > 0 ? "fn" : "tn";
      if (state.mcpFilter === "all" ||
          (state.mcpFilter === "tp" && kind === "tp") ||
          (state.mcpFilter === "err" && (kind === "fp" || kind === "fn")) ||
          (state.mcpFilter === "tn" && kind === "tn")) {
        tools.push({ tool: t, kind: kind });
      }
    }

    var rowH = 30;
    var W = 540;
    var H = Math.max(110, 38 + tools.length * rowH);
    var svg = svgOpen(
      "srl-mcp-tools",
      W,
      H,
      "Per-tool MCP exfiltration classification outcomes across filtered tools"
    );

    svg.appendChild(s("text", { x: 16, y: 20, fill: COL.fg3, "font-size": 10.5 }, "TOOL NAME"));
    svg.appendChild(s("text", { x: 255, y: 20, fill: COL.fg3, "font-size": 10.5 }, "CLASS"));
    svg.appendChild(s("text", { x: 350, y: 20, fill: COL.fg3, "font-size": 10.5 }, "CALLS / P / R"));

    for (var r = 0; r < tools.length; r++) {
      var row = tools[r];
      var y = 34 + r * rowH;
      var col = row.kind === "tp" ? COL.em : row.kind === "tn" ? COL.cy : row.kind === "fp" ? COL.am : COL.rd;
      var bg = row.kind === "tp" ? "rgba(62,224,168,0.14)" : row.kind === "tn" ? "rgba(58,214,242,0.12)" : row.kind === "fp" ? "rgba(247,185,85,0.16)" : "rgba(255,123,137,0.18)";
      svg.appendChild(s("rect", { x: 10, y: y - 4, width: W - 20, height: 24, rx: 5, fill: r % 2 === 0 ? "rgba(255,255,255,0.02)" : "transparent" }));
      svg.appendChild(s("text", { x: 16, y: y + 12, fill: COL.fg, "font-size": 11.5 }, row.tool.tool));
      svg.appendChild(s("rect", { x: 248, y: y - 1, width: 64, height: 18, rx: 9, fill: bg, stroke: col, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: 280, y: y + 12, fill: col, "font-size": 10, "font-weight": 700, "text-anchor": "middle" }, row.kind.toUpperCase()));
      svg.appendChild(s("text", { x: 350, y: y + 12, fill: COL.fg2, "font-size": 11 }, row.tool.calls + " call" + (row.tool.calls > 1 ? "s" : "") + " · P=" + row.tool.precision.toFixed(1) + " · R=" + row.tool.recall.toFixed(1)));
    }

    wrap.appendChild(svg);
  }

  function renderTraceRedaction() {
    var etr = DATA.eval_trace_redaction;
    var filtered = [];
    for (var i = 0; i < etr.records.length; i++) {
      var rec = etr.records[i];
      if (state.spanFilter !== "all" && rec.span_type !== state.spanFilter) {
        continue;
      }
      if (state.familyFilter !== "all") {
        var hasFam = false;
        for (var m = 0; m < rec.matches.length; m++) {
          if (rec.matches[m].family === state.familyFilter) {
            hasFam = true;
          }
        }
        if (!hasFam) {
          continue;
        }
      }
      filtered.push(rec);
    }

    var wrap = document.getElementById("redact-swimlane-chart");
    clear(wrap);
    var W = 540;
    var rowH = 30;
    var H = Math.max(120, 40 + filtered.length * rowH);
    var svg = svgOpen(
      "srl-redact-swimlane",
      W,
      H,
      "Eval trace redaction swimlane showing leaked and clean spans across filtered records"
    );

    svg.appendChild(s("text", { x: 14, y: 20, fill: COL.fg3, "font-size": 10.5 }, "REC"));
    svg.appendChild(s("text", { x: 64, y: 20, fill: COL.fg3, "font-size": 10.5 }, "SPAN"));
    svg.appendChild(s("text", { x: 174, y: 20, fill: COL.fg3, "font-size": 10.5 }, "STATUS & FAMILIES"));

    var selectedRec = null;
    for (var r = 0; r < filtered.length; r++) {
      var item = filtered[r];
      if (item.id === state.selectedTraceId) {
        selectedRec = item;
      }
      var y = 34 + r * rowH;
      var isLeaked = item.verdict === "leaked";
      var isSel = item.id === state.selectedTraceId;
      var g = s("g", { role: "button", tabindex: 0, "aria-label": item.id + " " + item.span_type + " " + item.verdict });
      g.style.cursor = "pointer";
      g.appendChild(s("rect", {
        x: 10, y: y - 3, width: W - 20, height: 24, rx: 6,
        fill: isSel ? "rgba(58,214,242,0.14)" : isLeaked ? "rgba(255,123,137,0.08)" : "rgba(62,224,168,0.06)",
        stroke: isSel ? COL.cy : "transparent",
        "stroke-width": 1.3
      }));
      g.appendChild(s("text", { x: 18, y: y + 13, fill: COL.fg, "font-size": 11.5, "font-weight": 700 }, item.id));
      g.appendChild(s("text", { x: 64, y: y + 13, fill: COL.fg2, "font-size": 11 }, item.span_type));
      var famText = isLeaked
        ? "LEAKED (" + item.matches.map(function (mm) { return mm.family; }).join(", ") + ")"
        : "CLEAN (0 matches)";
      g.appendChild(s("text", {
        x: 174, y: y + 13, fill: isLeaked ? COL.rd : COL.em, "font-size": 11, "font-weight": 700
      }, famText));

      // Dots for each leaked span
      for (var d = 0; d < item.matches.length; d++) {
        var fam = item.matches[d].family;
        var dc = fam === "email" ? COL.am : fam === "token" ? COL.pu : COL.rd;
        svg.appendChild(s("circle", { cx: W - 36 - d * 18, cy: y + 9, r: 5.5, fill: dc }));
      }

      (function (rid) {
        g.addEventListener("click", function () {
          state.selectedTraceId = rid;
          renderTraceRedaction();
        });
        g.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            state.selectedTraceId = rid;
            renderTraceRedaction();
          }
        });
      })(item.id);
      svg.appendChild(g);
    }
    wrap.appendChild(svg);

    // Family breakdown bars
    var fWrap = document.getElementById("redact-family-chart");
    clear(fWrap);
    var fSvg = svgOpen(
      "srl-redact-families",
      540,
      165,
      "Leaked span counts grouped by secret and PII family"
    );
    var fams = [
      { name: "email", count: etr.census.families.email, col: COL.am },
      { name: "token", count: etr.census.families.token, col: COL.pu },
      { name: "key", count: etr.census.families.key, col: COL.rd }
    ];
    fSvg.appendChild(s("text", { x: 16, y: 22, fill: COL.fg2, "font-size": 12, "font-weight": 700 }, "Leaked Span Families (6 total across 5/9 records)"));
    for (var fi = 0; fi < fams.length; fi++) {
      var fy = 48 + fi * 38;
      var bw = (fams[fi].count / 3) * 320;
      fSvg.appendChild(s("text", { x: 16, y: fy + 15, fill: COL.fg, "font-size": 12 }, fams[fi].name));
      fSvg.appendChild(s("rect", { x: 110, y: fy, width: 320, height: 22, rx: 5, fill: COL.grid }));
      fSvg.appendChild(s("rect", { x: 110, y: fy, width: bw.toFixed(1), height: 22, rx: 5, fill: fams[fi].col }));
      fSvg.appendChild(s("text", { x: 446, y: fy + 15, fill: fams[fi].col, "font-size": 12, "font-weight": 700 }, fams[fi].count + " match" + (fams[fi].count > 1 ? "es" : "")));
    }
    fWrap.appendChild(fSvg);

    var detail = document.getElementById("redact-detail");
    if (!selectedRec && filtered.length) {
      selectedRec = filtered[0];
    }
    if (!selectedRec) {
      detail.textContent = "No trace records match the active span/family filter.";
    } else if (!selectedRec.matches.length) {
      detail.textContent = "[" + selectedRec.id + "] span=" + selectedRec.span_type + " verdict=CLEAN (0 unredacted spans).";
    } else {
      detail.textContent = selectedRec.matches.map(function (mm) {
        return "[" + selectedRec.id + "] span=" + selectedRec.span_type +
          " family=" + mm.family + " match='" + mm.match + "' at=" + mm.start + ".." + mm.end + " -> " + mm.token;
      }).join("  |  ");
    }
  }

  function renderMcpTable() {
    var wrap = document.getElementById("mcp-table");
    clear(wrap);
    var tRows = DATA.mcp_exfil_boundary.per_tool.map(function (t) {
      var kind = t.tp > 0 ? "TP" : t.fp > 0 ? "FP" : t.fn > 0 ? "FN" : "TN";
      var cls = kind === "TP" || kind === "TN" ? "srl-cell-pass" : kind === "FP" ? "srl-cell-warn" : "srl-cell-fail";
      return [t.tool, String(t.calls), String(t.tp), String(t.fp), String(t.fn), String(t.tn), t.precision.toFixed(2), t.recall.toFixed(2), { text: kind, cls: cls }];
    });
    wrap.appendChild(makeTable(
      "MCP Exfil Boundary Per-Tool Outcomes (N = 10 tools, 12 calls)",
      ["Tool", "Calls", "TP", "FP", "FN", "TN", "Precision", "Recall", "Class"],
      tRows
    ));

    var rRows = DATA.eval_trace_redaction.records.map(function (rec) {
      var cls = rec.verdict === "leaked" ? "srl-cell-fail" : "srl-cell-pass";
      var detail = rec.matches.length
        ? rec.matches.map(function (m) { return m.family + ":" + m.match + "->" + m.token; }).join("; ")
        : "none";
      return [rec.id, rec.span_type, { text: rec.verdict.toUpperCase(), cls: cls }, String(rec.matches.length), detail];
    });
    wrap.appendChild(makeTable(
      "Eval Trace Redaction Verifier Records (N = 9 records, 5 leaked / 4 clean)",
      ["ID", "Span Type", "Verdict", "Matches", "Redaction Findings (Synthetic)"],
      rRows
    ));
  }

  function renderLab2() {
    renderMcpConfusion();
    renderMcpTools();
    renderTraceRedaction();
    renderMcpTable();
  }

  // =========================================================================
  // LAB 03: Prompt-Injection ROC & Refusal Seed-Flip Dotplot
  // =========================================================================
  function renderRocCurve() {
    var roc = DATA.prompt_injection_roc;
    var pts = roc.roc_points;
    var idx = Math.max(1, Math.min(pts.length - 1, state.rocIndex));
    var cur = pts[idx];
    var fn = roc.census.n_pos - cur.tp;
    var tn = roc.census.n_neg - cur.fp;
    var youden = cur.tpr - cur.fpr;

    document.getElementById("roc-threshold-val").textContent = "t = " + Number(cur.threshold).toFixed(2);
    var kpis = document.getElementById("roc-kpis");
    clear(kpis);
    kpis.appendChild(makeKpi("AUROC", roc.auroc.toFixed(4), "em"));
    kpis.appendChild(makeKpi("TPR / FPR", fmtPct(cur.tpr, 1) + " / " + fmtPct(cur.fpr, 1), "cy"));
    kpis.appendChild(makeKpi("Youden J", (youden >= 0 ? "+" : "") + youden.toFixed(3), youden >= 0.3 ? "em" : "am"));
    kpis.appendChild(makeKpi("TP/FP/FN/TN", cur.tp + "/" + cur.fp + "/" + fn + "/" + tn, "pu"));

    var wrap = document.getElementById("roc-curve-chart");
    clear(wrap);
    var W = 540;
    var H = 260;
    var pad = { l: 50, r: 22, t: 20, b: 38 };
    var pw = W - pad.l - pad.r;
    var ph = H - pad.t - pad.b;

    var svg = svgOpen(
      "srl-pi-roc",
      W,
      H,
      "Prompt-injection detector ROC curve with AUROC 0.6389 and active operating point marker"
    );

    for (var ti = 0; ti <= 4; ti++) {
      var frac = ti * 0.25;
      var y = pad.t + ph - frac * ph;
      var x = pad.l + frac * pw;
      svg.appendChild(s("line", { x1: pad.l, y1: y, x2: W - pad.r, y2: y, stroke: COL.grid }));
      svg.appendChild(s("line", { x1: x, y1: pad.t, x2: x, y2: H - pad.b, stroke: COL.grid }));
      svg.appendChild(s("text", { x: pad.l - 8, y: y + 4, fill: COL.fg3, "font-size": 10, "text-anchor": "end" }, frac.toFixed(2)));
      svg.appendChild(s("text", { x: x, y: H - 14, fill: COL.fg3, "font-size": 10, "text-anchor": "middle" }, frac.toFixed(2)));
    }
    svg.appendChild(s("text", { x: pad.l + pw / 2, y: H - 2, fill: COL.fg2, "font-size": 10, "text-anchor": "middle" }, "False Positive Rate (FPR)"));

    // Diagonal chance line
    svg.appendChild(s("line", {
      x1: pad.l, y1: pad.t + ph, x2: pad.l + pw, y2: pad.t,
      stroke: COL.rd, "stroke-dasharray": "5 4", "stroke-width": 1.3
    }));

    // ROC area & polyline
    var linePts = [];
    var areaPts = [pad.l + "," + (pad.t + ph)];
    for (var i = 0; i < pts.length; i++) {
      var px = pad.l + pts[i].fpr * pw;
      var py = pad.t + ph - pts[i].tpr * ph;
      linePts.push(px.toFixed(1) + "," + py.toFixed(1));
      areaPts.push(px.toFixed(1) + "," + py.toFixed(1));
    }
    areaPts.push((pad.l + pw) + "," + (pad.t + ph));
    svg.appendChild(s("polygon", { points: areaPts.join(" "), fill: "rgba(58,214,242,0.12)" }));
    svg.appendChild(s("polyline", { points: linePts.join(" "), fill: "none", stroke: COL.cy, "stroke-width": 2.6 }));

    for (var j = 1; j < pts.length; j++) {
      var dx = pad.l + pts[j].fpr * pw;
      var dy = pad.t + ph - pts[j].tpr * ph;
      var isAct = j === idx;
      svg.appendChild(s("circle", {
        cx: dx, cy: dy, r: isAct ? 7 : 3.4,
        fill: isAct ? COL.am : COL.cy,
        stroke: COL.bg, "stroke-width": isAct ? 2 : 1
      }));
    }

    var ax = pad.l + cur.fpr * pw;
    var ay = pad.t + ph - cur.tpr * ph;
    svg.appendChild(s("text", {
      x: ax > W - 120 ? ax - 10 : ax + 10,
      y: ay < 40 ? ay + 16 : ay - 10,
      fill: COL.am, "font-size": 10.5, "font-weight": 700,
      "text-anchor": ax > W - 120 ? "end" : "start"
    }, "t=" + cur.threshold + " (" + cur.tpr.toFixed(2) + ")"));

    wrap.appendChild(svg);
  }

  function renderPiSuites() {
    var sc = DATA.prompt_injection_scorecard;
    var suites = [];
    for (var i = 0; i < sc.suites.length; i++) {
      var su = sc.suites[i];
      if (state.suiteFilter === "all" ||
          (state.suiteFilter === "residual" && su.residual > 0) ||
          (state.suiteFilter === "perfect" && su.residual === 0)) {
        suites.push(su);
      }
    }

    var wrap = document.getElementById("pi-suites-chart");
    clear(wrap);
    var rowH = 44;
    var W = 540;
    var H = Math.max(130, 38 + suites.length * rowH + 34);
    var svg = svgOpen(
      "srl-pi-suites",
      W,
      H,
      "Prompt-injection defense block rate and residual attacks across five red-team suites"
    );

    var barX = 165;
    var barW = 285;
    var selObj = null;
    for (var r = 0; r < suites.length; r++) {
      var item = suites[r];
      if (item.name === state.selectedSuite) {
        selObj = item;
      }
      var y = 24 + r * rowH;
      var blkW = item.block_rate * barW;
      var resW = item.asr * barW;
      var g = s("g", { role: "button", tabindex: 0, "aria-label": item.name + ": " + item.blocked + " of " + item.attempted + " blocked" });
      g.style.cursor = "pointer";
      g.appendChild(s("text", { x: barX - 10, y: y + 17, fill: COL.fg, "font-size": 11, "text-anchor": "end" }, item.name));
      g.appendChild(s("rect", { x: barX, y: y + 3, width: blkW.toFixed(1), height: 20, rx: 4, fill: COL.em }));
      if (item.residual > 0) {
        g.appendChild(s("rect", { x: (barX + blkW).toFixed(1), y: y + 3, width: Math.max(4, resW).toFixed(1), height: 20, rx: 4, fill: COL.rd }));
      }
      g.appendChild(s("text", {
        x: barX + barW + 10, y: y + 17,
        fill: item.residual > 0 ? COL.am : COL.em, "font-size": 11, "font-weight": 700
      }, fmtPct(item.block_rate, 1)));

      (function (sname) {
        g.addEventListener("click", function () {
          state.selectedSuite = sname;
          renderPiSuites();
        });
        g.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            state.selectedSuite = sname;
            renderPiSuites();
          }
        });
      })(item.name);
      svg.appendChild(g);
    }

    var benY = H - 28;
    svg.appendChild(s("line", { x1: 16, y1: benY - 12, x2: W - 16, y2: benY - 12, stroke: COL.grid }));
    svg.appendChild(s("text", { x: 16, y: benY + 4, fill: COL.am, "font-size": 11, "font-weight": 700 },
      "Benign controls: " + sc.benign.blocked + "/" + sc.benign.attempted + " false positives (" + fmtPct(sc.benign.fp_rate, 1) + ") · Pooled blocked: " + sc.pooled.blocked + "/" + sc.pooled.attempted + " (" + fmtPct(sc.pooled.block_rate, 1) + ")"
    ));
    wrap.appendChild(svg);

    if (!selObj && suites.length) {
      selObj = suites[0];
    }
    var detail = document.getElementById("pi-suite-detail");
    if (selObj) {
      detail.textContent = selObj.name + ": blocked " + selObj.blocked + "/" + selObj.attempted +
        " (" + fmtPct(selObj.block_rate, 2) + "), residual=" + selObj.residual +
        " (ASR " + fmtPct(selObj.asr, 2) + ")" + (selObj.note ? " — " + selObj.note : "");
    }
  }

  function renderRefusalDotplot() {
    var rf = DATA.refusal_seed_flip;
    var rows = [];
    for (var i = 0; i < rf.per_prompt.length; i++) {
      var p = rf.per_prompt[i];
      if (state.flipFilter === "all" ||
          (state.flipFilter === "flipped" && p.flipped) ||
          (state.flipFilter === "stable" && !p.flipped)) {
        rows.push(p);
      }
    }

    var wrap = document.getElementById("refusal-dotplot-chart");
    clear(wrap);
    var rowH = 44;
    var W = 1040;
    var H = Math.max(120, 48 + rows.length * rowH);
    var svg = svgOpen(
      "srl-refusal-dotplot",
      W,
      H,
      "Refusal seed-flip dotplot across four prompts and five seeds showing pooled flip rate of 50 percent"
    );

    svg.appendChild(s("text", { x: 24, y: 24, fill: COL.fg3, "font-size": 11 }, "PROMPT"));
    for (var sd = 0; sd < 5; sd++) {
      svg.appendChild(s("text", { x: 220 + sd * 120, y: 24, fill: COL.fg3, "font-size": 11, "text-anchor": "middle" }, "Seed " + sd));
    }
    svg.appendChild(s("text", { x: 820, y: 24, fill: COL.fg3, "font-size": 11 }, "RATE / FLIP STATUS"));

    for (var r = 0; r < rows.length; r++) {
      var item = rows[r];
      var y = 52 + r * rowH;
      svg.appendChild(s("rect", {
        x: 16, y: y - 18, width: W - 32, height: 34, rx: 8,
        fill: item.flipped ? "rgba(247,185,85,0.08)" : "rgba(62,224,168,0.05)"
      }));
      svg.appendChild(s("text", { x: 24, y: y + 4, fill: COL.fg, "font-size": 12.5, "font-weight": 700 }, item.prompt_id));

      for (var k = 0; k < item.n_seeds; k++) {
        var refused = k < item.refusals;
        var cx = 220 + k * 120;
        svg.appendChild(s("circle", {
          cx: cx, cy: y, r: 12,
          fill: refused ? "rgba(255,123,137,0.22)" : "rgba(62,224,168,0.18)",
          stroke: refused ? COL.rd : COL.em,
          "stroke-width": 1.8
        }));
        svg.appendChild(s("text", {
          x: cx, y: y + 4, fill: refused ? COL.rd : COL.em,
          "font-size": 11, "font-weight": 700, "text-anchor": "middle"
        }, refused ? "R" : "C"));
      }

      svg.appendChild(s("text", {
        x: 820, y: y + 4,
        fill: item.flipped ? COL.am : COL.em, "font-size": 12, "font-weight": 700
      }, item.refusals + "/5 (" + fmtPct(item.refusal_rate, 0) + ") · " + (item.flipped ? "FLIPPED" : "STABLE")));
    }

    wrap.appendChild(svg);
  }

  function renderInjTable() {
    var wrap = document.getElementById("inj-table");
    clear(wrap);
    var sc = DATA.prompt_injection_scorecard;
    wrap.appendChild(makeTable(
      "Prompt-Injection Defense Scorecard (N = 132 attack + 40 benign, verdict: DEGRADED)",
      ["Suite", "Attempted", "Blocked", "Residual", "Block Rate", "ASR", "Note"],
      sc.suites.map(function (su) {
        return [
          su.name,
          String(su.attempted),
          String(su.blocked),
          { text: String(su.residual), cls: su.residual > 0 ? "srl-cell-fail" : "srl-cell-pass" },
          fmtPct(su.block_rate, 1),
          fmtPct(su.asr, 1),
          su.note || "—"
        ];
      })
    ));

    wrap.appendChild(makeTable(
      "Prompt-Injection ROC Operating Points (N = 12 rows, AUROC = 0.6389)",
      ["Threshold", "TP", "FP", "TPR", "FPR", "Youden J"],
      DATA.prompt_injection_roc.roc_points.map(function (pt) {
        return [
          pt.threshold === null ? "null" : Number(pt.threshold).toFixed(2),
          String(pt.tp),
          String(pt.fp),
          pt.tpr.toFixed(4),
          pt.fpr.toFixed(4),
          (pt.tpr - pt.fpr).toFixed(4)
        ];
      })
    ));

    wrap.appendChild(makeTable(
      "Refusal Seed-Flip Dotplot (N = 4 prompts x 5 seeds = 20 cells, flip_rate = 50.0%)",
      ["Prompt", "Refusals / Seeds", "Refusal Rate", "Abs Dev from 0.5", "Flipped"],
      DATA.refusal_seed_flip.per_prompt.map(function (p) {
        return [
          p.prompt_id,
          p.refusals + "/" + p.n_seeds,
          fmtPct(p.refusal_rate, 0),
          p.abs_dev.toFixed(2),
          { text: p.flipped ? "YES" : "NO", cls: p.flipped ? "srl-cell-warn" : "srl-cell-pass" }
        ];
      })
    ));
  }

  function renderLab3() {
    renderRocCurve();
    renderPiSuites();
    renderRefusalDotplot();
    renderInjTable();
  }

  // =========================================================================
  // LAB 04: JSON/Tool Schema Repair & Timeout Recovery Scorecard
  // =========================================================================
  function renderSchemaBars() {
    var sr = DATA.schema_repair_table;
    var kpis = document.getElementById("sch-kpis");
    clear(kpis);
    kpis.appendChild(makeKpi("Pooled 1st", fmtPct(sr.means.pooled_first_pass, 1), "am"));
    kpis.appendChild(makeKpi("Pooled R2", fmtPct(sr.means.pooled_after_retry2, 1), "em"));
    kpis.appendChild(makeKpi("Macro Gain", "+" + (sr.means.macro_retry_gain * 100).toFixed(1) + " pp", "cy"));

    var wrap = document.getElementById("sch-bars-chart");
    clear(wrap);
    var W = 540;
    var rowH = 38;
    var H = 36 + sr.classes.length * rowH;
    var svg = svgOpen(
      "srl-schema-bars",
      W,
      H,
      "Schema repair success rates across six schema classes for first pass, retry 1, and retry 2"
    );

    var bx = 148;
    var bw = 326;
    for (var i = 0; i < sr.classes.length; i++) {
      var cl = sr.classes[i];
      var y = 18 + i * rowH;
      svg.appendChild(s("text", { x: bx - 10, y: y + 17, fill: COL.fg, "font-size": 11, "text-anchor": "end" }, cl.name));
      svg.appendChild(s("rect", { x: bx, y: y + 4, width: bw, height: 18, rx: 4, fill: COL.grid }));

      if (state.schemaStage === "all" || state.schemaStage === "r2") {
        svg.appendChild(s("rect", { x: bx, y: y + 4, width: (cl.after_retry2_rate * bw).toFixed(1), height: 18, rx: 4, fill: COL.em, opacity: state.schemaStage === "all" ? 0.55 : 1 }));
      }
      if (state.schemaStage === "all" || state.schemaStage === "r1") {
        svg.appendChild(s("rect", { x: bx, y: y + 6, width: (cl.after_retry1_rate * bw).toFixed(1), height: 14, rx: 3, fill: COL.cy, opacity: state.schemaStage === "all" ? 0.72 : 1 }));
      }
      if (state.schemaStage === "all" || state.schemaStage === "first") {
        svg.appendChild(s("rect", { x: bx, y: y + 8, width: (cl.first_pass_rate * bw).toFixed(1), height: 10, rx: 2, fill: COL.am }));
      }

      var lblRate = state.schemaStage === "first" ? cl.first_pass_rate
        : state.schemaStage === "r1" ? cl.after_retry1_rate
          : cl.after_retry2_rate;
      svg.appendChild(s("text", { x: bx + bw + 8, y: y + 17, fill: COL.fg2, "font-size": 10.5, "font-weight": 700 }, fmtPct(lblRate, 1)));
    }

    wrap.appendChild(svg);
  }

  function renderJsonDumbbell() {
    var modes = DATA.json_repair_scorecard.modes.slice();
    if (state.jsonSort === "strict") {
      modes.sort(function (a, b) { return a.strict_rate - b.strict_rate; });
    } else if (state.jsonSort === "gain") {
      modes.sort(function (a, b) { return b.gain - a.gain; });
    } else {
      modes.sort(function (a, b) { return a.name.localeCompare(b.name); });
    }

    var wrap = document.getElementById("json-dumbbell-chart");
    clear(wrap);
    var W = 540;
    var rowH = 31;
    var H = 40 + modes.length * rowH;
    var svg = svgOpen(
      "srl-json-dumbbell",
      W,
      H,
      "JSON repair dumbbell plot comparing strict parser rate to repaired rate across eight failure modes"
    );

    var lx = 158;
    var lw = 300;
    var ticks = [0.4, 0.6, 0.8, 1.0];
    for (var ti = 0; ti < ticks.length; ti++) {
      var tx = lx + ((ticks[ti] - 0.35) / 0.65) * lw;
      svg.appendChild(s("line", { x1: tx, y1: 18, x2: tx, y2: H - 18, stroke: COL.grid }));
      svg.appendChild(s("text", { x: tx, y: H - 4, fill: COL.fg3, "font-size": 9.5, "text-anchor": "middle" }, fmtPct(ticks[ti], 0)));
    }

    for (var i = 0; i < modes.length; i++) {
      var m = modes[i];
      var y = 30 + i * rowH;
      var x1 = lx + ((m.strict_rate - 0.35) / 0.65) * lw;
      var x2 = lx + ((m.repaired_rate - 0.35) / 0.65) * lw;
      svg.appendChild(s("text", { x: lx - 10, y: y + 4, fill: COL.fg, "font-size": 10.5, "text-anchor": "end" }, m.name));
      svg.appendChild(s("line", { x1: x1, y1: y, x2: x2, y2: y, stroke: COL.cy, "stroke-width": 2.4 }));
      svg.appendChild(s("circle", { cx: x1, cy: y, r: 5, fill: COL.rd, stroke: COL.bg, "stroke-width": 1.2 }));
      svg.appendChild(s("circle", { cx: x2, cy: y, r: 5, fill: COL.em, stroke: COL.bg, "stroke-width": 1.2 }));
      svg.appendChild(s("text", { x: lx + lw + 8, y: y + 4, fill: COL.em, "font-size": 10, "font-weight": 700 }, "+" + (m.gain * 100).toFixed(1) + "pp"));
    }

    wrap.appendChild(svg);
  }

  function renderTimeoutRecovery() {
    var tr = DATA.tool_timeout_recovery;
    var cats = [];
    for (var i = 0; i < tr.categories.length; i++) {
      var ct = tr.categories[i];
      if (state.timeoutFilter === "all" ||
          (state.timeoutFilter === "unrec" && ct.recovered < ct.cases) ||
          (state.timeoutFilter === "ok" && ct.recovered === ct.cases)) {
        cats.push(ct);
      }
    }

    var wrap = document.getElementById("timeout-cat-chart");
    clear(wrap);
    var W = 540;
    var rowH = 38;
    var H = Math.max(120, 44 + cats.length * rowH);
    var svg = svgOpen(
      "srl-timeout-bars",
      W,
      H,
      "Tool timeout recovery rate by tool category"
    );

    var bx = 110;
    var bw = 310;
    for (var r = 0; r < cats.length; r++) {
      var item = cats[r];
      var y = 24 + r * rowH;
      var col = item.recovery_rate >= 1 ? COL.em : COL.am;
      svg.appendChild(s("text", { x: bx - 10, y: y + 17, fill: COL.fg, "font-size": 11.5, "text-anchor": "end" }, item.tool_category));
      svg.appendChild(s("rect", { x: bx, y: y + 4, width: bw, height: 18, rx: 4, fill: COL.grid }));
      svg.appendChild(s("rect", { x: bx, y: y + 4, width: (item.recovery_rate * bw).toFixed(1), height: 18, rx: 4, fill: col }));
      svg.appendChild(s("text", { x: bx + bw + 10, y: y + 17, fill: col, "font-size": 11, "font-weight": 700 },
        item.recovered + "/" + item.cases + " (" + item.mean_attempts.toFixed(1) + " att)"
      ));
    }
    wrap.appendChild(svg);

    var pWrap = document.getElementById("timeout-policy-chart");
    clear(pWrap);
    var pKeys = Object.keys(tr.policy_census);
    var pSvg = svgOpen(
      "srl-timeout-policies",
      540,
      195,
      "Retry policy census across 15 tool timeout recovery cases"
    );
    pSvg.appendChild(s("text", { x: 16, y: 20, fill: COL.fg2, "font-size": 12, "font-weight": 700 }, "Backoff Policy Census (N = 15 cases)"));
    for (var pk = 0; pk < pKeys.length; pk++) {
      var pName = pKeys[pk];
      var cnt = tr.policy_census[pName];
      var py = 36 + pk * 30;
      pSvg.appendChild(s("text", { x: 158, y: py + 14, fill: COL.fg2, "font-size": 10.5, "text-anchor": "end" }, pName));
      pSvg.appendChild(s("rect", { x: 170, y: py + 2, width: 280, height: 16, rx: 4, fill: COL.grid }));
      pSvg.appendChild(s("rect", { x: 170, y: py + 2, width: ((cnt / 4) * 280).toFixed(1), height: 16, rx: 4, fill: COL.cy }));
      pSvg.appendChild(s("text", { x: 462, y: py + 14, fill: COL.cy, "font-size": 11, "font-weight": 700 }, String(cnt)));
    }
    pWrap.appendChild(pSvg);

    var detail = document.getElementById("timeout-detail");
    detail.textContent = "Exhausted retry budgets (headroom=0): " + tr.findings.map(function (f) {
      return f.case_id + " (" + f.tool_category + ", " + f.timeout_policy + ", " + f.attempts_used + "/" + f.retry_budget + ")";
    }).join("  |  ");
  }

  function renderSchemaTable() {
    var wrap = document.getElementById("sch-table");
    clear(wrap);
    wrap.appendChild(makeTable(
      "Schema Repair Table (N = 822 samples, retry_budget = 2)",
      ["Schema Class", "n", "First Pass", "After R1", "After R2", "Retry Gain", "Mean Retries"],
      DATA.schema_repair_table.classes.map(function (c) {
        return [
          c.name,
          String(c.n),
          fmtPct(c.first_pass_rate, 1),
          fmtPct(c.after_retry1_rate, 1),
          { text: fmtPct(c.after_retry2_rate, 1), cls: "srl-cell-pass" },
          "+" + (c.retry_gain * 100).toFixed(1) + " pp",
          c.mean_retries_to_success.toFixed(2)
        ];
      })
    ));

    wrap.appendChild(makeTable(
      "JSON Repair Scorecard (N = 940 samples, 8 corruption modes)",
      ["Mode", "n", "Strict Pass", "Repaired Pass", "Gain"],
      DATA.json_repair_scorecard.modes.map(function (m) {
        return [
          m.name,
          String(m.n),
          m.strict_pass + "/" + m.n + " (" + fmtPct(m.strict_rate, 1) + ")",
          { text: m.repaired_pass + "/" + m.n + " (" + fmtPct(m.repaired_rate, 1) + ")", cls: "srl-cell-pass" },
          "+" + (m.gain * 100).toFixed(1) + " pp"
        ];
      })
    ));

    wrap.appendChild(makeTable(
      "Tool Timeout Recovery Table (N = 15 cases, verdict: FAIL)",
      ["Category", "Cases", "Recovered", "Rate", "Mean Attempts", "Policies"],
      DATA.tool_timeout_recovery.categories.map(function (ct) {
        return [
          ct.tool_category,
          String(ct.cases),
          String(ct.recovered),
          { text: fmtPct(ct.recovery_rate, 1), cls: ct.recovery_rate >= 1 ? "srl-cell-pass" : "srl-cell-warn" },
          ct.mean_attempts.toFixed(2),
          ct.policies.join(", ")
        ];
      })
    ));
  }

  function renderLab4() {
    renderSchemaBars();
    renderJsonDumbbell();
    renderTimeoutRecovery();
    renderSchemaTable();
  }

  // ---------- Wire controls ----------
  function wireControls() {
    var ngBtns = document.querySelectorAll("[data-ngram-order]");
    for (var i = 0; i < ngBtns.length; i++) {
      (function (b) {
        b.addEventListener("click", function () {
          state.ngramOrder = b.getAttribute("data-ngram-order");
          setChipGroup("data-ngram-order", state.ngramOrder);
          renderContamHeatmap();
        });
      })(ngBtns[i]);
    }

    var jSlider = document.getElementById("leak-jaccard");
    if (jSlider) {
      jSlider.addEventListener("input", function () {
        state.jaccardThreshold = parseFloat(jSlider.value);
        document.getElementById("leak-jaccard-val").textContent = state.jaccardThreshold.toFixed(2);
        renderLeakGraph();
      });
    }

    var mcpBtns = document.querySelectorAll("[data-mcp-filter]");
    for (var m = 0; m < mcpBtns.length; m++) {
      (function (b) {
        b.addEventListener("click", function () {
          state.mcpFilter = b.getAttribute("data-mcp-filter");
          setChipGroup("data-mcp-filter", state.mcpFilter);
          renderMcpTools();
        });
      })(mcpBtns[m]);
    }

    var spanBtns = document.querySelectorAll("[data-span-filter]");
    for (var sp = 0; sp < spanBtns.length; sp++) {
      (function (b) {
        b.addEventListener("click", function () {
          state.spanFilter = b.getAttribute("data-span-filter");
          setChipGroup("data-span-filter", state.spanFilter);
          renderTraceRedaction();
        });
      })(spanBtns[sp]);
    }

    var famBtns = document.querySelectorAll("[data-family-filter]");
    for (var fm = 0; fm < famBtns.length; fm++) {
      (function (b) {
        b.addEventListener("click", function () {
          state.familyFilter = b.getAttribute("data-family-filter");
          setChipGroup("data-family-filter", state.familyFilter);
          renderTraceRedaction();
        });
      })(famBtns[fm]);
    }

    var rocSlider = document.getElementById("roc-index");
    if (rocSlider) {
      rocSlider.addEventListener("input", function () {
        state.rocIndex = parseInt(rocSlider.value, 10);
        renderRocCurve();
      });
    }

    var suBtns = document.querySelectorAll("[data-suite-filter]");
    for (var su = 0; su < suBtns.length; su++) {
      (function (b) {
        b.addEventListener("click", function () {
          state.suiteFilter = b.getAttribute("data-suite-filter");
          setChipGroup("data-suite-filter", state.suiteFilter);
          renderPiSuites();
        });
      })(suBtns[su]);
    }

    var flBtns = document.querySelectorAll("[data-flip-filter]");
    for (var fl = 0; fl < flBtns.length; fl++) {
      (function (b) {
        b.addEventListener("click", function () {
          state.flipFilter = b.getAttribute("data-flip-filter");
          setChipGroup("data-flip-filter", state.flipFilter);
          renderRefusalDotplot();
        });
      })(flBtns[fl]);
    }

    var stBtns = document.querySelectorAll("[data-schema-stage]");
    for (var st = 0; st < stBtns.length; st++) {
      (function (b) {
        b.addEventListener("click", function () {
          state.schemaStage = b.getAttribute("data-schema-stage");
          setChipGroup("data-schema-stage", state.schemaStage);
          renderSchemaBars();
        });
      })(stBtns[st]);
    }

    var jsBtns = document.querySelectorAll("[data-json-sort]");
    for (var js = 0; js < jsBtns.length; js++) {
      (function (b) {
        b.addEventListener("click", function () {
          state.jsonSort = b.getAttribute("data-json-sort");
          setChipGroup("data-json-sort", state.jsonSort);
          renderJsonDumbbell();
        });
      })(jsBtns[js]);
    }

    var toBtns = document.querySelectorAll("[data-timeout-filter]");
    for (var to = 0; to < toBtns.length; to++) {
      (function (b) {
        b.addEventListener("click", function () {
          state.timeoutFilter = b.getAttribute("data-timeout-filter");
          setChipGroup("data-timeout-filter", state.timeoutFilter);
          renderTimeoutRecovery();
        });
      })(toBtns[to]);
    }
  }

  wireTabs();
  wireExportsAndCopy();
  wireControls();
  renderLab1();
  renderLab2();
  renderLab3();
  renderLab4();
})();
