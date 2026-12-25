/* ===========================================================================
   inference-economics-lab.js — Zero-CDN interactive controllers for
   site/inference-economics-lab.html (PF-14 / W33-2).
   No external requests, no inline DOM handlers, safe DOM/SVG rendering only.
   =========================================================================== */
(function () {
  "use strict";

  var DATA = window.INFERENCE_ECONOMICS_LAB_DATA;
  if (!DATA) {
    return;
  }

  var SVG_NS = "http://www.w3.org/2000/svg";

  var COL = {
    bg: "#07090e",
    panel: "#0e131c",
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
    "pareto-sla",
    "cache-savings",
    "oss-diff",
    "failure-clusters"
  ];

  var state = {
    tab: "pareto-sla",
    psTier: "all",
    psFrontierOnly: false,
    psSloMs: 250,
    psSelectedModel: "open-moe-35b-a3b",
    csVolumeK: 500,
    csHitPct: 60,
    csRoutePct: 70,
    odStatus: "all",
    odKey: "all",
    odSort: "delta",
    odQuery: "",
    fcSev: "all",
    fcSelectedClass: "hallucinated_total",
    fcVerdict: "all"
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
    var wrap = h("div", { class: "iel-kpi" });
    wrap.appendChild(h("span", { class: "iel-kpi-label" }, label));
    wrap.appendChild(h("span", { class: "iel-kpi-val" + (tone ? " iel-kpi-val--" + tone : "") }, value));
    return wrap;
  }

  function makeTable(caption, headers, rows) {
    var table = h("table", { class: "iel-table" });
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

  function fmtUsd(val, decimals) {
    var d = decimals === undefined ? 0 : decimals;
    var sign = val < 0 ? "-" : "";
    return sign + "$" + Math.abs(val).toLocaleString("en-US", {
      minimumFractionDigits: d,
      maximumFractionDigits: d
    });
  }

  function fmtNum(val, decimals) {
    var d = decimals === undefined ? 1 : decimals;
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
      statusEl.textContent = "Exported " + filename + " (" + blob.size + " bytes, offline Blob)";
    }
  }

  function handleExport(lab, fmt) {
    var statusMap = {
      "pareto-sla": "ps-status",
      "cache-savings": "cs-status",
      "oss-diff": "od-status",
      "failure-clusters": "fc-status"
    };
    var statusEl = document.getElementById(statusMap[lab]);

    if (lab === "pareto-sla") {
      var models = filteredScatterModels();
      if (fmt === "csv") {
        var csv = toCsv(
          ["model", "tier", "throughput_tok_per_s", "cost_usd_per_mtok", "accuracy_pct", "acc_per_usd", "frontier"],
          models.map(function (m) {
            return [m.name, m.tier, m.throughput_tok_per_s, m.cost_usd_per_mtok, m.accuracy_pct, m.acc_per_usd, m.frontier];
          })
        );
        downloadBlob("inference-pareto-sla.csv", csv, "text/csv;charset=utf-8", statusEl);
      } else {
        var payload = {
          lab: lab,
          slo_ms: state.psSloMs,
          tier_filter: state.psTier,
          frontier_only: state.psFrontierOnly,
          models: models,
          frontier_eval: computeFrontierAtSlo(state.psSloMs),
          sla_rows: DATA.latency_sla.rows
        };
        downloadBlob("inference-pareto-sla.json", JSON.stringify(payload, null, 2) + "\n", "application/json", statusEl);
      }
      return;
    }

    if (lab === "cache-savings") {
      var sim = computeCacheSimulation();
      if (fmt === "csv") {
        var cCsv = toCsv(
          ["hit_ratio_pct", "cost_per_1k_usd", "monthly_cost_usd", "monthly_saved_usd", "annual_saved_usd", "ttft_ms", "ttft_saved_pct"],
          DATA.context_cache.curve.map(function (pt) {
            var mCost = pt.cost_usd * state.csVolumeK;
            var mSaved = pt.cost_saved_usd * state.csVolumeK;
            return [pt.hit_ratio_pct, pt.cost_usd, fmtNum(mCost, 2), fmtNum(mSaved, 2), fmtNum(mSaved * 12, 2), pt.ttft_ms, pt.ttft_saved_pct];
          })
        );
        downloadBlob("kv-cache-savings.csv", cCsv, "text/csv;charset=utf-8", statusEl);
      } else {
        downloadBlob(
          "kv-cache-savings.json",
          JSON.stringify({
            lab: lab,
            inputs: { volume_k_per_mo: state.csVolumeK, hit_ratio_pct: state.csHitPct, route_share_pct: state.csRoutePct },
            projection: sim,
            curve: DATA.context_cache.curve,
            eval_cost_cards: DATA.cost_savings.cards
          }, null, 2) + "\n",
          "application/json",
          statusEl
        );
      }
      return;
    }

    if (lab === "oss-diff") {
      var rows = filteredOssRows();
      if (fmt === "csv") {
        var oCsv = toCsv(
          DATA.oss_diff.columns,
          rows.map(function (r) {
            return DATA.oss_diff.columns.map(function (k) { return r[k]; });
          })
        );
        downloadBlob("oss-benchmark-diff.csv", oCsv, "text/csv;charset=utf-8", statusEl);
      } else {
        downloadBlob("oss-benchmark-diff.json", JSON.stringify({ lab: lab, filters: { status: state.odStatus, key: state.odKey, sort: state.odSort, query: state.odQuery }, rows: rows }, null, 2) + "\n", "application/json", statusEl);
      }
      return;
    }

    if (lab === "failure-clusters") {
      if (fmt === "csv") {
        var fCsv = toCsv(
          ["failure_class", "total", "high", "med", "low", "share_pct", "r0", "r1", "r2", "trend_verdict"],
          DATA.failure_clusters.clusters.map(function (cl) {
            var m = DATA.failure_trends.matrix[cl.failure_class];
            var d = DATA.failure_trends.deltas[cl.failure_class];
            return [cl.failure_class, cl.count, cl.sev.high, cl.sev.med, cl.sev.low, cl.share_pct, m ? m.r0 : "", m ? m.r1 : "", m ? m.r2 : "", d ? d.verdict : ""];
          })
        );
        downloadBlob("failure-clusters-trends.csv", fCsv, "text/csv;charset=utf-8", statusEl);
      } else {
        downloadBlob(
          "failure-clusters-trends.json",
          JSON.stringify({
            lab: lab,
            severity_filter: state.fcSev,
            verdict_filter: state.fcVerdict,
            clusters: DATA.failure_clusters,
            trends: DATA.failure_trends
          }, null, 2) + "\n",
          "application/json",
          statusEl
        );
      }
    }
  }

  function copyText(text, btn) {
    var orig = btn.textContent;
    function done(label) {
      btn.textContent = label;
      setTimeout(function () {
        btn.textContent = orig;
      }, 1500);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        done("Copied!");
      }, function () {
        done("Select text");
      });
    } else {
      done("Select text");
    }
  }

  // ---------- TAB 1: Pareto & SLA Percentiles ----------
  function filteredScatterModels() {
    return DATA.latency_cost_scatter.models.filter(function (m) {
      if (state.psTier !== "all" && m.tier !== state.psTier) {
        return false;
      }
      if (state.psFrontierOnly && !m.frontier) {
        return false;
      }
      return true;
    });
  }

  function computeFrontierAtSlo(sloMs) {
    var models = DATA.latency_throughput_frontier.models;
    var evaluated = models.map(function (m) {
      var within = m.configs.filter(function (c) { return c.latency_ms <= sloMs; });
      var best = null;
      for (var i = 0; i < within.length; i++) {
        var c = within[i];
        if (!best || c.throughput_tok_s > best.throughput_tok_s || (c.throughput_tok_s === best.throughput_tok_s && c.latency_ms < best.latency_ms)) {
          best = c;
        }
      }
      return {
        model: m.model,
        configs: m.configs,
        n_within_slo: within.length,
        meets_slo: Boolean(best),
        slo_config: best ? best.config : null,
        slo_throughput: best ? best.throughput_tok_s : null,
        slo_latency_ms: best ? best.latency_ms : null,
        headroom_ms: best ? Number((sloMs - best.latency_ms).toFixed(1)) : null,
        tok_per_ms: best ? Number((best.throughput_tok_s / best.latency_ms).toFixed(3)) : null
      };
    });

    var met = evaluated.filter(function (x) { return x.meets_slo; }).slice().sort(function (a, b) {
      if (b.slo_throughput !== a.slo_throughput) { return b.slo_throughput - a.slo_throughput; }
      if (a.slo_latency_ms !== b.slo_latency_ms) { return a.slo_latency_ms - b.slo_latency_ms; }
      return a.model.localeCompare(b.model);
    });

    var champion = met.length ? met[0].model : null;
    for (var r = 0; r < met.length; r++) {
      if (r > 0 && met[r].slo_throughput === met[r - 1].slo_throughput) {
        met[r].rank = met[r - 1].rank;
      } else {
        met[r].rank = r + 1;
      }
    }
    return { evaluated: evaluated, champion: champion, metCount: met.length, bestModel: met[0] || null };
  }

  function renderLab1() {
    var models = filteredScatterModels();
    var allModels = DATA.latency_cost_scatter.models;

    // 1A. Scatter SVG (throughput linear vs cost log10)
    var sw = 680;
    var sh = 350;
    var ml = 62;
    var mr = 24;
    var mt = 24;
    var mb = 46;
    var pw = sw - ml - mr;
    var ph = sh - mt - mb;
    var minX = 0;
    var maxX = 820;
    var minLogY = Math.log10(0.03);
    var maxLogY = Math.log10(32);

    function sx(v) { return ml + ((v - minX) / (maxX - minX)) * pw; }
    function sy(v) {
      var lv = Math.log10(v);
      return mt + ((maxLogY - lv) / (maxLogY - minLogY)) * ph;
    }

    var scatterWrap = document.getElementById("ps-scatter-chart");
    clear(scatterWrap);
    var svg = svgOpen("svg-ps-scatter", sw, sh, "Throughput vs log10 cost per million tokens Pareto scatter plot across 20 models");

    var yTicks = [0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 25];
    for (var yi = 0; yi < yTicks.length; yi++) {
      var yv = yTicks[yi];
      var yy = sy(yv);
      svg.appendChild(s("line", { x1: ml, y1: yy, x2: sw - mr, y2: yy, stroke: COL.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: ml - 8, y: yy + 4, fill: COL.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, "$" + yv));
    }
    var xTicks = [0, 200, 400, 600, 800];
    for (var xi = 0; xi < xTicks.length; xi++) {
      var xv = xTicks[xi];
      var xx = sx(xv);
      svg.appendChild(s("line", { x1: xx, y1: mt, x2: xx, y2: sh - mb, stroke: COL.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: xx, y: sh - mb + 16, fill: COL.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, xv));
    }
    svg.appendChild(s("line", { x1: ml, y1: sh - mb, x2: sw - mr, y2: sh - mb, stroke: COL.axis, "stroke-width": 1.2 }));
    svg.appendChild(s("line", { x1: ml, y1: mt, x2: ml, y2: sh - mb, stroke: COL.axis, "stroke-width": 1.2 }));
    svg.appendChild(s("text", { x: ml + pw / 2, y: sh - 8, fill: COL.fg2, "font-size": 11, "text-anchor": "middle" }, "Throughput (tokens/sec) -> higher is faster"));
    svg.appendChild(s("text", { x: 16, y: mt + ph / 2, fill: COL.fg2, "font-size": 11, "text-anchor": "middle", transform: "rotate(-90 16 " + (mt + ph / 2) + ")" }, "Cost USD / MTok (log10)"));

    // Frontier polyline connecting visible frontier models sorted by throughput
    var fPts = models.filter(function (m) { return m.frontier; }).slice().sort(function (a, b) {
      return a.throughput_tok_per_s - b.throughput_tok_per_s;
    });
    if (fPts.length > 1) {
      var dStr = fPts.map(function (m, idx) {
        return (idx === 0 ? "M" : "L") + sx(m.throughput_tok_per_s).toFixed(1) + "," + sy(m.cost_usd_per_mtok).toFixed(1);
      }).join(" ");
      svg.appendChild(s("path", { d: dStr, fill: "none", stroke: COL.em, "stroke-width": 1.8, "stroke-dasharray": "5 4", opacity: 0.75 }));
    }

    var selectedObj = allModels[0];
    for (var sm = 0; sm < allModels.length; sm++) {
      if (allModels[sm].name === state.psSelectedModel) {
        selectedObj = allModels[sm];
        break;
      }
    }

    // Draw dominated before frontier
    var ordered = models.slice().sort(function (a, b) { return (a.frontier ? 1 : 0) - (b.frontier ? 1 : 0); });
    for (var mi = 0; mi < ordered.length; mi++) {
      (function (m) {
        var cx = sx(m.throughput_tok_per_s);
        var cy = sy(m.cost_usd_per_mtok);
        var r = 4.5 + ((m.accuracy_pct - 50) / 45) * 8.5;
        var isSel = m.name === state.psSelectedModel;
        var fill = isSel ? COL.am : (m.frontier ? COL.em : COL.rd);
        var g = s("g", { class: "iel-svg-btn", role: "button", tabindex: "0", "aria-label": m.name + ": " + m.throughput_tok_per_s + " tok/s, $" + m.cost_usd_per_mtok + "/MTok, " + m.accuracy_pct + "% accuracy" });
        g.appendChild(s("circle", { cx: cx, cy: cy, r: r, fill: fill, "fill-opacity": m.frontier ? 0.82 : 0.55, stroke: isSel ? COL.fg : (m.frontier ? COL.fg : COL.rd), "stroke-width": isSel ? 2.5 : 1 }));
        if (isSel || m.name === "edge-1b" || m.name === "reasoning-slow" || m.name === "open-moe-35b-a3b") {
          var anchor = cx > sw - 150 ? "end" : "start";
          var dx = anchor === "end" ? -(r + 5) : (r + 5);
          g.appendChild(s("text", { x: cx + dx, y: cy + 3, fill: isSel ? COL.am : COL.fg2, "font-size": 10, "font-family": "monospace", "text-anchor": anchor }, m.name));
        }
        function pick() {
          state.psSelectedModel = m.name;
          renderLab1();
        }
        g.addEventListener("click", pick);
        g.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            pick();
          }
        });
        svg.appendChild(g);
      })(ordered[mi]);
    }
    scatterWrap.appendChild(svg);

    // 1B. Batch Frontier vs SLO SVG
    var sloVal = document.getElementById("ps-slo-ms-val");
    if (sloVal) { sloVal.textContent = state.psSloMs + " ms"; }
    var fe = computeFrontierAtSlo(state.psSloMs);

    var fw = 480;
    var fh = 270;
    var fml = 52;
    var fmr = 18;
    var fmtp = 20;
    var fmb = 42;
    var fpw = fw - fml - fmr;
    var fph = fh - fmtp - fmb;
    var fMaxX = 560;
    var fMaxY = 440;
    function fx(v) { return fml + (v / fMaxX) * fpw; }
    function fy(v) { return fmtp + ((fMaxY - v) / fMaxY) * fph; }

    var fWrap = document.getElementById("ps-frontier-chart");
    clear(fWrap);
    var fSvg = svgOpen("svg-ps-frontier", fw, fh, "Latency vs throughput batch curves with interactive SLA ceiling at " + state.psSloMs + " milliseconds");

    [100, 200, 300, 400].forEach(function (yv) {
      fSvg.appendChild(s("line", { x1: fml, y1: fy(yv), x2: fw - fmr, y2: fy(yv), stroke: COL.grid, "stroke-width": 1 }));
      fSvg.appendChild(s("text", { x: fml - 6, y: fy(yv) + 4, fill: COL.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, yv));
    });
    [0, 150, 300, 450].forEach(function (xv) {
      fSvg.appendChild(s("line", { x1: fx(xv), y1: fmtp, x2: fx(xv), y2: fh - fmb, stroke: COL.grid, "stroke-width": 1 }));
      fSvg.appendChild(s("text", { x: fx(xv), y: fh - fmb + 15, fill: COL.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, xv));
    });
    fSvg.appendChild(s("text", { x: fml + fpw / 2, y: fh - 6, fill: COL.fg2, "font-size": 10, "text-anchor": "middle" }, "Throughput (tok/s) -> higher is better"));
    fSvg.appendChild(s("text", { x: 14, y: fmtp + fph / 2, fill: COL.fg2, "font-size": 10, "text-anchor": "middle", transform: "rotate(-90 14 " + (fmtp + fph / 2) + ")" }, "Latency (ms)"));

    // SLO line drawn before points
    var sloY = fy(state.psSloMs);
    fSvg.appendChild(s("rect", { x: fml, y: sloY, width: fpw, height: (fh - fmb) - sloY, fill: COL.em, "fill-opacity": 0.06 }));
    fSvg.appendChild(s("line", { x1: fml, y1: sloY, x2: fw - fmr, y2: sloY, stroke: COL.rd, "stroke-width": 1.8, "stroke-dasharray": "6 4" }));
    fSvg.appendChild(s("text", { x: fw - fmr - 4, y: Math.max(fmtp + 11, sloY - 5), fill: COL.rd, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, "SLO " + state.psSloMs + " ms"));

    var modelColors = { "frontier-xl": COL.pu, "mid-moe": COL.em, "edge-nano": COL.cy, "open-32b": COL.am };
    fe.evaluated.forEach(function (m) {
      var col = modelColors[m.model] || COL.fg2;
      var pts = m.configs.slice().sort(function (a, b) { return a.latency_ms - b.latency_ms; });
      var pathD = pts.map(function (c, i) {
        return (i === 0 ? "M" : "L") + fx(c.throughput_tok_s).toFixed(1) + "," + fy(c.latency_ms).toFixed(1);
      }).join(" ");
      fSvg.appendChild(s("path", { d: pathD, fill: "none", stroke: col, "stroke-width": 1.6, opacity: 0.85 }));
      pts.forEach(function (c) {
        var within = c.latency_ms <= state.psSloMs;
        var isChampCfg = m.model === fe.champion && c.config === m.slo_config;
        fSvg.appendChild(s("circle", {
          cx: fx(c.throughput_tok_s),
          cy: fy(c.latency_ms),
          r: isChampCfg ? 6.5 : (within ? 4.5 : 3.5),
          fill: within ? col : COL.bg,
          stroke: isChampCfg ? COL.fg : col,
          "stroke-width": isChampCfg ? 2.2 : 1.5
        }));
      });
      var last = pts[pts.length - 1];
      fSvg.appendChild(s("text", { x: Math.min(fw - fmr - 2, fx(last.throughput_tok_s) + 5), y: fy(last.latency_ms) + 3, fill: col, "font-size": 9.5, "font-family": "monospace", "text-anchor": fx(last.throughput_tok_s) > fw - 95 ? "end" : "start" }, m.model));
    });
    fWrap.appendChild(fSvg);

    // KPIs & detail
    var kpiBox = document.getElementById("ps-kpis");
    clear(kpiBox);
    kpiBox.appendChild(makeKpi("SLO Champion", fe.champion || "NONE", fe.champion ? "em" : "rd"));
    kpiBox.appendChild(makeKpi("Models Meeting SLO", fe.metCount + " / 4", fe.metCount === 4 ? "em" : (fe.metCount === 0 ? "rd" : "am")));
    kpiBox.appendChild(makeKpi("Peak In-SLO tok/s", fe.bestModel ? fmtNum(fe.bestModel.slo_throughput, 0) + " (" + fe.bestModel.slo_config + ")" : "—", "cy"));
    kpiBox.appendChild(makeKpi("Headroom", fe.bestModel ? fmtNum(fe.bestModel.headroom_ms, 1) + " ms" : "—", "pu"));

    var detailBox = document.getElementById("ps-detail");
    clear(detailBox);
    detailBox.appendChild(h("strong", null, selectedObj.name + " (" + selectedObj.tier + ")"));
    detailBox.appendChild(document.createTextNode(
      " — " + selectedObj.throughput_tok_per_s + " tok/s, " +
      fmtUsd(selectedObj.cost_usd_per_mtok, 2) + "/MTok, " +
      selectedObj.accuracy_pct + "% accuracy (" + fmtNum(selectedObj.acc_per_usd, 1) + " acc/$). " +
      (selectedObj.frontier ? "Status: ON 3-objective Pareto frontier." : "Status: Dominated by faster/cheaper/more accurate peer.")
    ));

    // 1C. SLA Percentile Bar Chart
    var slaRows = DATA.latency_sla.rows;
    var bw = 960;
    var bh = 300;
    var bml = 178;
    var bmr = 115;
    var bmt = 22;
    var bRowH = 26;
    var bpw = bw - bml - bmr;
    var maxMs = 2100;
    function bx(v) { return bml + (v / maxMs) * bpw; }

    var slaWrap = document.getElementById("ps-sla-chart");
    clear(slaWrap);
    var slaSvg = svgOpen("svg-ps-sla", bw, bh, "Endpoint p50, p95, and p99 latency bars compared against SLA ceilings with breach and thin-tail markers");

    [0, 500, 1000, 1500, 2000].forEach(function (tv) {
      slaSvg.appendChild(s("line", { x1: bx(tv), y1: bmt, x2: bx(tv), y2: bmt + slaRows.length * bRowH, stroke: COL.grid, "stroke-width": 1 }));
      slaSvg.appendChild(s("text", { x: bx(tv), y: bmt + slaRows.length * bRowH + 16, fill: COL.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, tv + " ms"));
    });

    slaRows.forEach(function (r, idx) {
      var y = bmt + idx * bRowH;
      var lbl = r.endpoint + " · " + r.percentile;
      slaSvg.appendChild(s("text", { x: bml - 10, y: y + 15, fill: r.breach ? COL.rd : COL.fg2, "font-size": 11, "font-family": "monospace", "text-anchor": "end" }, lbl));
      slaSvg.appendChild(s("rect", { x: bml, y: y + 4, width: bpw, height: 15, rx: 3, fill: COL.panel }));
      var barW = Math.max(4, (r.measured_ms / maxMs) * bpw);
      slaSvg.appendChild(s("rect", { x: bml, y: y + 4, width: barW, height: 15, rx: 3, fill: r.breach ? COL.rd : COL.em }));
      // SLA marker tick
      var sxPos = bx(r.sla_ms);
      slaSvg.appendChild(s("line", { x1: sxPos, y1: y + 1, x2: sxPos, y2: y + 22, stroke: COL.am, "stroke-width": 2.4 }));
      var note = r.measured_ms + " / " + r.sla_ms + " ms";
      if (r.breach) { note += " BREACH"; }
      if (r.thin_tail) { note += " [THIN]"; }
      slaSvg.appendChild(s("text", { x: bml + barW + 8, y: y + 15, fill: r.breach ? COL.rd : (r.thin_tail ? COL.am : COL.fg2), "font-size": 10, "font-family": "monospace" }, note));
    });
    slaWrap.appendChild(slaSvg);

    // Table twin
    var tWrap = document.getElementById("ps-table");
    clear(tWrap);
    tWrap.appendChild(makeTable(
      "Pareto Scatter Models (N = 20, filtered view shows " + models.length + ")",
      ["Model", "Tier", "Tok/s", "USD/MTok", "Acc %", "Acc/$", "Frontier"],
      models.map(function (m) {
        return [
          m.name,
          m.tier,
          fmtNum(m.throughput_tok_per_s, 1),
          fmtUsd(m.cost_usd_per_mtok, 2),
          fmtNum(m.accuracy_pct, 1) + "%",
          fmtNum(m.acc_per_usd, 1),
          { text: m.frontier ? "FRONTIER" : "dominated", cls: m.frontier ? "iel-td-em" : "iel-td-rd" }
        ];
      })
    ));
    tWrap.appendChild(makeTable(
      "Endpoint Latency SLA Percentiles (N = 9 rendered / 10 raw; row 10 duplicate_row)",
      ["Row", "Endpoint", "Pct", "Measured ms", "SLA ms", "Headroom ms", "Samples", "Verdict"],
      slaRows.map(function (r) {
        return [
          r.row,
          r.endpoint,
          r.percentile,
          fmtNum(r.measured_ms, 1),
          fmtNum(r.sla_ms, 1),
          fmtNum(r.headroom_ms, 1),
          r.context && r.context.samples ? Math.round(r.context.samples) : "—",
          {
            text: (r.breach ? "BREACH" : "PASS") + (r.thin_tail ? " (THIN TAIL)" : ""),
            cls: r.breach ? "iel-td-rd" : (r.thin_tail ? "iel-td-am" : "iel-td-em")
          }
        ];
      })
    ));
  }

  // ---------- TAB 2: KV-Cache Hit-Rate Savings Simulator ----------
  function computeCacheSimulation() {
    var cce = DATA.context_cache;
    var ecs = DATA.cost_savings;
    var h = state.csHitPct / 100;
    var r = state.csRoutePct / 100;
    var volK = state.csVolumeK; // thousands of requests / mo

    // Exact closed-form formula from runs/context-cache-explorer/results.json
    var inTok = cce.workload.input_tokens_per_prompt;
    var outTok = cce.workload.output_tokens_per_prompt;
    var pIn = cce.pricing_usd_per_mtok.input;
    var pCache = cce.pricing_usd_per_mtok.cache_read;
    var pOut = cce.pricing_usd_per_mtok.output;

    var basePer1k = 1000 * (inTok * pIn + outTok * pOut) / 1e6;
    var activePer1k = 1000 * ((1 - h) * inTok * pIn + h * inTok * pCache + outTok * pOut) / 1e6;
    var savedPer1k = basePer1k - activePer1k;
    var savedPct = basePer1k > 0 ? (savedPer1k / basePer1k) * 100 : 0;

    var ttft0 = cce.ttft_model.floor_ms + cce.ttft_model.prefill_ms;
    var ttftH = cce.ttft_model.floor_ms + cce.ttft_model.prefill_ms * (1 - h);
    var ttftSavedPct = ((ttft0 - ttftH) / ttft0) * 100;

    // Exact cache-then-route composition from runs/eval-cost-savings-card/results.json
    var eInTok = ecs.workload.input_tokens_per_task;
    var eOutTok = ecs.workload.output_tokens_per_task;
    var ePIn = ecs.pricing.input_usd_per_1m;
    var ePOut = ecs.pricing.output_usd_per_1m;
    var cacheRatio = 0.25;
    var routeInRatio = 0.4;
    var routeOutRatio = 0.5;
    var eBasePer1k = 1000 * (eInTok * ePIn + eOutTok * ePOut) / 1e6;
    var eCachedIn = eInTok * ((1 - h) + h * cacheRatio) * ePIn;
    var eRoutedIn = eCachedIn * ((1 - r) + r * routeInRatio);
    var eRoutedOut = (eOutTok * ePOut) * ((1 - r) + r * routeOutRatio);
    var eActivePer1k = 1000 * (eRoutedIn + eRoutedOut) / 1e6;
    var eSavedPct = eBasePer1k > 0 ? ((eBasePer1k - eActivePer1k) / eBasePer1k) * 100 : 0;

    return {
      baseMonthlyUsd: basePer1k * volK,
      activeMonthlyUsd: activePer1k * volK,
      savedMonthlyUsd: savedPer1k * volK,
      savedAnnualUsd: savedPer1k * volK * 12,
      savedPct: savedPct,
      ttftMs: ttftH,
      ttftSavedPct: ttftSavedPct,
      evalBaseMonthlyUsd: eBasePer1k * volK,
      evalActiveMonthlyUsd: eActivePer1k * volK,
      evalSavedMonthlyUsd: (eBasePer1k - eActivePer1k) * volK,
      evalSavedPct: eSavedPct
    };
  }

  function renderLab2() {
    var volLabel = document.getElementById("cs-volume-val");
    var hitLabel = document.getElementById("cs-hit-rate-val");
    var routeLabel = document.getElementById("cs-route-share-val");
    if (volLabel) { volLabel.textContent = state.csVolumeK.toLocaleString("en-US") + "k req/mo"; }
    if (hitLabel) { hitLabel.textContent = state.csHitPct + "%"; }
    if (routeLabel) { routeLabel.textContent = state.csRoutePct + "%"; }

    var sim = computeCacheSimulation();
    var badge = document.getElementById("cs-savings-badge");
    if (badge) { badge.textContent = "SAVE: " + fmtUsd(sim.savedMonthlyUsd, 0) + "/MO"; }

    // 2A. Dual-curve SVG (Cost USD & TTFT ms vs Hit ratio)
    var curve = DATA.context_cache.curve;
    var cw = 680;
    var ch = 340;
    var ml = 60;
    var mr = 64;
    var mt = 24;
    var mb = 44;
    var pw = cw - ml - mr;
    var ph = ch - mt - mb;
    function cx(pct) { return ml + (pct / 95) * pw; }
    function cyCost(usd) { return mt + ((34 - usd) / 34) * ph; }
    function cyTtft(ms) { return mt + ((1050 - ms) / 1050) * ph; }

    var cWrap = document.getElementById("cs-curve-chart");
    clear(cWrap);
    var cSvg = svgOpen("svg-cs-curve", cw, ch, "Context cache hit ratio vs cost per 1000 prompts and TTFT latency curve");

    [0, 10, 20, 30].forEach(function (v) {
      cSvg.appendChild(s("line", { x1: ml, y1: cyCost(v), x2: cw - mr, y2: cyCost(v), stroke: COL.grid, "stroke-width": 1 }));
      cSvg.appendChild(s("text", { x: ml - 8, y: cyCost(v) + 4, fill: COL.em, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, "$" + v));
    });
    [0, 250, 500, 750, 1000].forEach(function (v) {
      cSvg.appendChild(s("text", { x: cw - mr + 8, y: cyTtft(v) + 4, fill: COL.cy, "font-size": 10, "font-family": "monospace", "text-anchor": "start" }, v + " ms"));
    });
    [0, 20, 40, 60, 80, 95].forEach(function (pct) {
      cSvg.appendChild(s("line", { x1: cx(pct), y1: mt, x2: cx(pct), y2: ch - mb, stroke: COL.grid, "stroke-width": 1 }));
      cSvg.appendChild(s("text", { x: cx(pct), y: ch - mb + 16, fill: COL.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, pct + "%"));
    });
    cSvg.appendChild(s("text", { x: ml + pw / 2, y: ch - 8, fill: COL.fg2, "font-size": 11, "text-anchor": "middle" }, "KV / Prefix-Cache Hit Ratio (%)"));

    var costPath = curve.map(function (pt, i) {
      return (i === 0 ? "M" : "L") + cx(pt.hit_ratio_pct).toFixed(1) + "," + cyCost(pt.cost_usd).toFixed(1);
    }).join(" ");
    var ttftPath = curve.map(function (pt, i) {
      return (i === 0 ? "M" : "L") + cx(pt.hit_ratio_pct).toFixed(1) + "," + cyTtft(pt.ttft_ms).toFixed(1);
    }).join(" ");
    cSvg.appendChild(s("path", { d: costPath, fill: "none", stroke: COL.em, "stroke-width": 2.6 }));
    cSvg.appendChild(s("path", { d: ttftPath, fill: "none", stroke: COL.cy, "stroke-width": 2.4, "stroke-dasharray": "6 3" }));

    // Active crosshair
    var curPt = curve.filter(function (p) { return p.hit_ratio_pct === state.csHitPct; })[0] || curve[0];
    var xCur = cx(curPt.hit_ratio_pct);
    cSvg.appendChild(s("line", { x1: xCur, y1: mt, x2: xCur, y2: ch - mb, stroke: COL.am, "stroke-width": 1.8, "stroke-dasharray": "4 3" }));
    cSvg.appendChild(s("circle", { cx: xCur, cy: cyCost(curPt.cost_usd), r: 6, fill: COL.em, stroke: COL.fg, "stroke-width": 2 }));
    cSvg.appendChild(s("circle", { cx: xCur, cy: cyTtft(curPt.ttft_ms), r: 6, fill: COL.cy, stroke: COL.fg, "stroke-width": 2 }));
    var tagAnchor = xCur > cw - 200 ? "end" : "start";
    var tagDx = tagAnchor === "end" ? -10 : 10;
    cSvg.appendChild(s("text", { x: xCur + tagDx, y: mt + 14, fill: COL.am, "font-size": 10.5, "font-family": "monospace", "text-anchor": tagAnchor }, curPt.hit_ratio_pct + "% -> $" + fmtNum(curPt.cost_usd, 2) + "/1k · " + fmtNum(curPt.ttft_ms, 0) + " ms"));
    cWrap.appendChild(cSvg);

    // KPIs & detail
    var kpiBox = document.getElementById("cs-kpis");
    clear(kpiBox);
    kpiBox.appendChild(makeKpi("Monthly Saved (KV)", fmtUsd(sim.savedMonthlyUsd, 0), "em"));
    kpiBox.appendChild(makeKpi("Annual Saved (KV)", fmtUsd(sim.savedAnnualUsd, 0), "em"));
    kpiBox.appendChild(makeKpi("Cost Reduction", fmtNum(sim.savedPct, 1) + "%", "cy"));
    kpiBox.appendChild(makeKpi("Projected TTFT", fmtNum(sim.ttftMs, 1) + " ms (-" + fmtNum(sim.ttftSavedPct, 1) + "%)", "am"));

    var dBox = document.getElementById("cs-detail");
    clear(dBox);
    dBox.appendChild(h("strong", null, "At " + state.csVolumeK.toLocaleString("en-US") + "k req/mo: "));
    dBox.appendChild(document.createTextNode(
      "Context-cache workload drops from " + fmtUsd(sim.baseMonthlyUsd, 0) + "/mo to " + fmtUsd(sim.activeMonthlyUsd, 0) + "/mo (saving " +
      fmtUsd(sim.savedMonthlyUsd, 0) + "/mo). On the smaller 1.2k/300 eval-cost workload, combining " + state.csHitPct +
      "% cache + " + state.csRoutePct + "% cheap routing cuts spend from " + fmtUsd(sim.evalBaseMonthlyUsd, 0) + "/mo to " +
      fmtUsd(sim.evalActiveMonthlyUsd, 0) + "/mo (" + fmtNum(sim.evalSavedPct, 1) + "% saved)."
    ));

    // 2B. Strategy comparison bar chart scaled to monthly volume
    var bars = DATA.cost_savings.cards.map(function (card) {
      return {
        label: card.name,
        usd: card.cost_usd_raw * state.csVolumeK,
        pct: card.savings_pct,
        color: card.verdict === "BEST" ? COL.em : (card.is_baseline || card.degenerate ? COL.rd : COL.cy)
      };
    });
    bars.push({
      label: "your-sliders",
      usd: sim.evalActiveMonthlyUsd,
      pct: sim.evalSavedPct,
      color: COL.am
    });

    var sw2 = 960;
    var sh2 = 240;
    var sml = 160;
    var smr = 165;
    var smt = 18;
    var rowH = 32;
    var spw = sw2 - sml - smr;
    var maxUsd = Math.max(1, sim.evalBaseMonthlyUsd);

    var sWrap = document.getElementById("cs-strategy-chart");
    clear(sWrap);
    var sSvg = svgOpen("svg-cs-strategy", sw2, sh2, "Monthly USD cost comparison across baseline, cache, routing, best fixture, and live slider projection");
    bars.forEach(function (b, idx) {
      var y = smt + idx * rowH;
      sSvg.appendChild(s("text", { x: sml - 10, y: y + 17, fill: b.label === "your-sliders" ? COL.am : COL.fg2, "font-size": 11, "font-family": "monospace", "text-anchor": "end" }, b.label));
      sSvg.appendChild(s("rect", { x: sml, y: y + 4, width: spw, height: 19, rx: 4, fill: COL.panel }));
      var wPx = Math.max(4, (b.usd / maxUsd) * spw);
      sSvg.appendChild(s("rect", { x: sml, y: y + 4, width: wPx, height: 19, rx: 4, fill: b.color }));
      sSvg.appendChild(s("text", { x: sml + wPx + 8, y: y + 17, fill: COL.fg, "font-size": 10.5, "font-family": "monospace" }, fmtUsd(b.usd, 0) + "/mo (" + (b.pct > 0 ? "-" + fmtNum(b.pct, 1) + "%" : "0.0%") + ")"));
    });
    sWrap.appendChild(sSvg);

    // Table twin
    var tWrap = document.getElementById("cs-table");
    clear(tWrap);
    tWrap.appendChild(makeTable(
      "Context/KV-Cache Curve Scaled to " + state.csVolumeK.toLocaleString("en-US") + "k req/mo (N = 20 grid pts)",
      ["Hit %", "Cost/1k", "Monthly USD", "Monthly Saved", "Annual Saved", "TTFT ms", "TTFT Cut %"],
      curve.map(function (pt) {
        var mCost = pt.cost_usd * state.csVolumeK;
        var mSaved = pt.cost_saved_usd * state.csVolumeK;
        return [
          pt.hit_ratio_pct + "%",
          fmtUsd(pt.cost_usd, 2),
          fmtUsd(mCost, 0),
          { text: fmtUsd(mSaved, 0), cls: pt.hit_ratio_pct === state.csHitPct ? "iel-td-em" : "" },
          fmtUsd(mSaved * 12, 0),
          fmtNum(pt.ttft_ms, 1),
          fmtNum(pt.ttft_saved_pct, 1) + "%"
        ];
      })
    ));
    tWrap.appendChild(makeTable(
      "Eval-Cost Savings Strategies (eval-cost-savings-card/v1, N = 5, 1,000 synthetic tasks)",
      ["Strategy", "Cache %", "Route %", "Task $/1k", "Monthly USD", "Savings %", "Acc Delta", "Verdict"],
      DATA.cost_savings.cards.map(function (c) {
        return [
          c.name,
          c.cache_hit_pct + "%",
          c.route_hit_pct + "%",
          fmtUsd(c.cost_usd_raw, 2),
          fmtUsd(c.cost_usd_raw * state.csVolumeK, 0),
          fmtNum(c.savings_pct, 1) + "%",
          c.accuracy_delta_pct === null ? "—" : (c.accuracy_delta_pct + "%"),
          { text: c.verdict || (c.is_baseline ? "BASELINE" : (c.degenerate ? "DEGENERATE" : "—")), cls: c.verdict === "BEST" ? "iel-td-em" : (c.degenerate ? "iel-td-am" : "") }
        ];
      })
    ));
  }

  // ---------- TAB 3: OSS Benchmark Diff Table ----------
  function filteredOssRows() {
    var q = state.odQuery.trim().toLowerCase();
    var rows = DATA.oss_diff.rows.filter(function (r) {
      if (state.odStatus !== "all" && r.status !== state.odStatus) { return false; }
      if (state.odKey !== "all" && r.key !== state.odKey) { return false; }
      if (q && r.tool.toLowerCase().indexOf(q) === -1 && r.key.toLowerCase().indexOf(q) === -1 && r.label.toLowerCase().indexOf(q) === -1) {
        return false;
      }
      return true;
    }).slice();

    rows.sort(function (a, b) {
      if (state.odSort === "tool") {
        var c = a.tool.localeCompare(b.tool);
        return c !== 0 ? c : a.key.localeCompare(b.key);
      }
      if (state.odSort === "candidate") {
        return b.candidate_value - a.candidate_value || a.tool.localeCompare(b.tool);
      }
      return b.delta - a.delta || a.tool.localeCompare(b.tool);
    });
    return rows;
  }

  function renderLab3() {
    var allRows = DATA.oss_diff.rows;
    var passRows = allRows.filter(function (r) { return r.key === "pytest_passed"; }).slice().sort(function (a, b) {
      return b.delta - a.delta || b.candidate_value - a.candidate_value;
    });

    var baseSum = passRows.reduce(function (acc, r) { return acc + r.baseline_value; }, 0);
    var candSum = passRows.reduce(function (acc, r) { return acc + r.candidate_value; }, 0);
    var improvedCnt = allRows.filter(function (r) { return r.status === "improved"; }).length;
    var tieCnt = allRows.filter(function (r) { return r.status === "tie"; }).length;

    // 3A. Dumbbell SVG
    var dw = 680;
    var dh = 310;
    var dml = 186;
    var dmr = 92;
    var dmt = 22;
    var rowH = 31;
    var dpw = dw - dml - dmr;
    var maxPass = 105;
    function dx(v) { return dml + (v / maxPass) * dpw; }

    var dWrap = document.getElementById("od-dumbbell-chart");
    clear(dWrap);
    var dSvg = svgOpen("svg-od-dumbbell", dw, dh, "Pytest passed count progression from wave-440 baseline to wave-441 candidate across all 8 OSS eval tools");
    [0, 25, 50, 75, 100].forEach(function (tv) {
      dSvg.appendChild(s("line", { x1: dx(tv), y1: dmt, x2: dx(tv), y2: dmt + passRows.length * rowH, stroke: COL.grid, "stroke-width": 1 }));
      dSvg.appendChild(s("text", { x: dx(tv), y: dmt + passRows.length * rowH + 16, fill: COL.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, tv));
    });
    passRows.forEach(function (r, idx) {
      var y = dmt + idx * rowH + 13;
      var x0 = dx(r.baseline_value);
      var x1 = dx(r.candidate_value);
      dSvg.appendChild(s("text", { x: dml - 10, y: y + 4, fill: r.delta > 0 ? COL.fg : COL.fg2, "font-size": 11, "font-family": "monospace", "text-anchor": "end" }, r.tool));
      if (r.delta > 0) {
        dSvg.appendChild(s("line", { x1: x0, y1: y, x2: x1, y2: y, stroke: COL.em, "stroke-width": 3 }));
      }
      dSvg.appendChild(s("circle", { cx: x0, cy: y, r: 5, fill: COL.bg, stroke: COL.cy, "stroke-width": 2 }));
      dSvg.appendChild(s("circle", { cx: x1, cy: y, r: 6, fill: r.delta > 0 ? COL.em : COL.pu, stroke: COL.fg, "stroke-width": 1.2 }));
      var lbl = r.baseline_value + "→" + r.candidate_value + (r.delta > 0 ? " (+" + r.delta + ")" : " (tie)");
      dSvg.appendChild(s("text", { x: Math.max(x0, x1) + 10, y: y + 4, fill: r.delta > 0 ? COL.em : COL.fg3, "font-size": 10, "font-family": "monospace" }, lbl));
    });
    dWrap.appendChild(dSvg);

    // 3B. Summary KPIs + status bar chart
    var kBox = document.getElementById("od-kpis");
    clear(kBox);
    kBox.appendChild(makeKpi("Total Passed", baseSum + "→" + candSum, "em"));
    kBox.appendChild(makeKpi("Net Delta", "+" + (candSum - baseSum), "em"));
    kBox.appendChild(makeKpi("Regressed", "0 / 16", "cy"));

    var sWrap = document.getElementById("od-summary-chart");
    clear(sWrap);
    var sSvg = svgOpen("svg-od-summary", 460, 148, "OSS benchmark diff status counts: 5 improved, 11 tie, 0 regressed");
    var statBars = [
      { label: "Improved", count: improvedCnt, color: COL.em },
      { label: "Tie (0 fail)", count: tieCnt, color: COL.pu },
      { label: "Regressed", count: 0, color: COL.rd }
    ];
    statBars.forEach(function (sb, i) {
      var y = 24 + i * 38;
      sSvg.appendChild(s("text", { x: 100, y: y + 15, fill: COL.fg2, "font-size": 11, "font-family": "monospace", "text-anchor": "end" }, sb.label));
      sSvg.appendChild(s("rect", { x: 112, y: y + 2, width: 280, height: 20, rx: 4, fill: COL.panel }));
      if (sb.count > 0) {
        sSvg.appendChild(s("rect", { x: 112, y: y + 2, width: (sb.count / 16) * 280, height: 20, rx: 4, fill: sb.color }));
      }
      sSvg.appendChild(s("text", { x: 400, y: y + 16, fill: sb.color, "font-size": 11, "font-family": "monospace" }, sb.count + "/16"));
    });
    sWrap.appendChild(sSvg);

    var filtered = filteredOssRows();
    var det = document.getElementById("od-detail");
    clear(det);
    det.appendChild(h("strong", null, "Showing " + filtered.length + " of " + allRows.length + " rows. "));
    det.appendChild(document.createTextNode("Biggest gain: h3-video-eval (+40 pytest checks, 32→72), followed by jepa-occlusion-probe (+33, 46→79) and judge-drift-check (+28, 63→91)."));

    // Interactive table
    var iWrap = document.getElementById("od-interactive-table");
    clear(iWrap);
    iWrap.appendChild(makeTable(
      "Filtered OSS Benchmark Diff (" + filtered.length + " matching rows)",
      ["Tool", "Metric", "Baseline (w440)", "Candidate (w441)", "Delta", "Status"],
      filtered.map(function (r) {
        return [
          r.tool,
          r.key,
          r.baseline_value,
          r.candidate_value,
          { text: r.delta > 0 ? "+" + r.delta : String(r.delta), cls: r.delta > 0 ? "iel-td-em" : "" },
          { text: r.status.toUpperCase(), cls: r.status === "improved" ? "iel-td-em" : "iel-td-cy" }
        ];
      })
    ));

    // Full raw table inside <details>
    var rawWrap = document.getElementById("od-table");
    clear(rawWrap);
    rawWrap.appendChild(makeTable(
      "Full Unfiltered OSS Benchmark Diff Export (N = 16 rows)",
      ["Baseline", "Candidate", "Tool", "Key", "Base Val", "Cand Val", "Delta", "Status"],
      allRows.map(function (r) {
        return [r.baseline_label, r.candidate_label, r.tool, r.key, r.baseline_value, r.candidate_value, r.delta, r.status];
      })
    ));
  }

  // ---------- TAB 4: Failure-Cluster & Trend Explorer ----------
  function renderLab4() {
    var safeTitle = document.getElementById("fc-safe-title");
    var trendTitle = document.getElementById("fc-trend-safe-title");
    if (safeTitle) { safeTitle.textContent = DATA.failure_clusters.title; }
    if (trendTitle) { trendTitle.textContent = DATA.failure_trends.title; }

    var clusters = DATA.failure_clusters.clusters;

    // 4A. Stacked severity bar chart
    var cw = 540;
    var ch = 260;
    var cml = 158;
    var cmr = 56;
    var cmt = 22;
    var crowH = 48;
    var cpw = cw - cml - cmr;
    var maxCnt = 3;
    function cx(v) { return (v / maxCnt) * cpw; }

    var cWrap = document.getElementById("fc-cluster-chart");
    clear(cWrap);
    var cSvg = svgOpen("svg-fc-clusters", cw, ch, "Failure clusters stacked by high, medium, and low severity");

    [0, 1, 2, 3].forEach(function (tv) {
      cSvg.appendChild(s("line", { x1: cml + cx(tv), y1: cmt, x2: cml + cx(tv), y2: cmt + clusters.length * crowH, stroke: COL.grid, "stroke-width": 1 }));
      cSvg.appendChild(s("text", { x: cml + cx(tv), y: cmt + clusters.length * crowH + 16, fill: COL.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, tv));
    });

    clusters.forEach(function (cl, idx) {
      (function (cluster) {
        var y = cmt + idx * crowH + 10;
        var g = s("g", { class: "iel-svg-btn", role: "button", tabindex: "0", "aria-label": cluster.failure_class + ": " + cluster.count + " total (" + cluster.sev.high + " high, " + cluster.sev.med + " med, " + cluster.sev.low + " low)" });
        var isSel = state.fcSelectedClass === cluster.failure_class;
        g.appendChild(s("text", { x: cml - 10, y: y + 17, fill: isSel ? COL.em : COL.fg2, "font-size": 11, "font-family": "monospace", "font-weight": isSel ? "700" : "400", "text-anchor": "end" }, cluster.failure_class));
        g.appendChild(s("rect", { x: cml, y: y, width: cpw, height: 24, rx: 4, fill: COL.panel, stroke: isSel ? COL.em : "none", "stroke-width": 1.5 }));

        var curX = cml;
        var segs = [
          { key: "high", val: cluster.sev.high, col: COL.rd },
          { key: "med", val: cluster.sev.med, col: COL.am },
          { key: "low", val: cluster.sev.low, col: COL.cy }
        ];
        var shownTotal = 0;
        segs.forEach(function (sg) {
          if (sg.val <= 0) { return; }
          if (state.fcSev !== "all" && state.fcSev !== sg.key) { return; }
          var wPx = cx(sg.val);
          g.appendChild(s("rect", { x: curX, y: y, width: wPx, height: 24, fill: sg.col }));
          g.appendChild(s("text", { x: curX + wPx / 2, y: y + 16, fill: COL.bg, "font-size": 10.5, "font-family": "monospace", "font-weight": "700", "text-anchor": "middle" }, sg.val));
          curX += wPx;
          shownTotal += sg.val;
        });
        g.appendChild(s("text", { x: cml + cpw + 8, y: y + 16, fill: COL.fg2, "font-size": 10, "font-family": "monospace" }, shownTotal + " (" + cluster.share_pct + "%)"));
        function pick() {
          state.fcSelectedClass = cluster.failure_class;
          renderLab4();
        }
        g.addEventListener("click", pick);
        g.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            pick();
          }
        });
        cSvg.appendChild(g);
      })(cl);
    });
    cWrap.appendChild(cSvg);

    // Model census pills
    var mBox = document.getElementById("fc-model-census");
    clear(mBox);
    var mc = DATA.failure_clusters.model_census;
    for (var mName in mc) {
      if (Object.prototype.hasOwnProperty.call(mc, mName)) {
        var pill = h("span", { class: "iel-model-pill" });
        pill.appendChild(h("strong", null, mName));
        pill.appendChild(document.createTextNode(": " + mc[mName]));
        mBox.appendChild(pill);
      }
    }

    // 4B. Multi-run trend lines (r0 -> r1 -> r2)
    var ft = DATA.failure_trends;
    var tw = 540;
    var th = 260;
    var tml = 48;
    var tmr = 132;
    var tmt = 26;
    var tmb = 40;
    var tpw = tw - tml - tmr;
    var tph = th - tmt - tmb;
    function tx(idx) { return tml + (idx / (ft.runs.length - 1)) * tpw; }
    function ty(v) { return tmt + ((2.4 - v) / 2.4) * tph; }

    var trWrap = document.getElementById("fc-trend-chart");
    clear(trWrap);
    var tSvg = svgOpen("svg-fc-trends", tw, th, "Run-over-run failure counts across r0, r1, and r2 with verdict labels");

    [0, 1, 2].forEach(function (yv) {
      tSvg.appendChild(s("line", { x1: tml, y1: ty(yv), x2: tw - tmr, y2: ty(yv), stroke: COL.grid, "stroke-width": 1 }));
      tSvg.appendChild(s("text", { x: tml - 10, y: ty(yv) + 4, fill: COL.fg3, "font-size": 10.5, "font-family": "monospace", "text-anchor": "end" }, yv));
    });
    ft.runs.forEach(function (rk, idx) {
      tSvg.appendChild(s("line", { x1: tx(idx), y1: tmt, x2: tx(idx), y2: th - tmb, stroke: COL.grid, "stroke-width": 1 }));
      tSvg.appendChild(s("text", { x: tx(idx), y: th - tmb + 18, fill: COL.fg2, "font-size": 11, "font-family": "monospace", "text-anchor": "middle" }, rk + " (" + ft.run_totals[rk] + " tot)"));
    });

    var verdictCol = { IMPROVED: COL.em, FLAT: COL.cy, REGRESSED: COL.rd };
    var offsetMap = { hallucinated_total: 0, missed_cue: -10, bbox_drift: 12 };
    ft.classes.forEach(function (cls) {
      var d = ft.deltas[cls];
      if (state.fcVerdict !== "all" && d.verdict !== state.fcVerdict) { return; }
      var col = verdictCol[d.verdict] || COL.fg2;
      var vals = ft.runs.map(function (rk) { return ft.matrix[cls][rk]; });
      var pathD = vals.map(function (v, i) {
        return (i === 0 ? "M" : "L") + tx(i).toFixed(1) + "," + ty(v).toFixed(1);
      }).join(" ");
      tSvg.appendChild(s("path", { d: pathD, fill: "none", stroke: col, "stroke-width": 2.8 }));
      vals.forEach(function (v, i) {
        tSvg.appendChild(s("circle", { cx: tx(i), cy: ty(v), r: 5.5, fill: col, stroke: COL.bg, "stroke-width": 1.6 }));
      });
      var yEnd = ty(vals[vals.length - 1]) + (offsetMap[cls] || 0);
      tSvg.appendChild(s("text", { x: tw - tmr + 10, y: yEnd + 4, fill: col, "font-size": 10, "font-family": "monospace", "font-weight": "700" }, cls.split("_")[0] + ": " + d.verdict));
    });
    trWrap.appendChild(tSvg);

    // KPIs & detail
    var fkBox = document.getElementById("fc-kpis");
    clear(fkBox);
    fkBox.appendChild(makeKpi("Regressed", "bbox_drift (+1)", "rd"));
    fkBox.appendChild(makeKpi("Improved", "hallucinated (-1)", "em"));
    fkBox.appendChild(makeKpi("Flat", "missed_cue (0)", "cy"));

    var selCluster = clusters.filter(function (c) { return c.failure_class === state.fcSelectedClass; })[0] || clusters[0];
    var selDelta = ft.deltas[selCluster.failure_class];
    var fDet = document.getElementById("fc-detail");
    clear(fDet);
    fDet.appendChild(h("strong", null, selCluster.failure_class));
    fDet.appendChild(document.createTextNode(
      " — " + selCluster.count + " cluster records (" + selCluster.share_pct + "%): " +
      selCluster.sev.high + " high, " + selCluster.sev.med + " med, " + selCluster.sev.low + " low. " +
      (selDelta ? ("Trend r0→r2: " + selDelta.first + " → " + selDelta.last + " (" + selDelta.verdict + ").") : "No trend row in r0–r2 fixture.")
    ));

    // Table twin
    var tbWrap = document.getElementById("fc-table");
    clear(tbWrap);
    tbWrap.appendChild(makeTable(
      "Failure Clusters (N = 9 records across 4 classes) & Trend Verdicts (N = 12 records across r0-r2)",
      ["Failure Class", "Total", "Share %", "High", "Med", "Low", "r0", "r1", "r2", "Verdict"],
      clusters.map(function (cl) {
        var m = ft.matrix[cl.failure_class];
        var d = ft.deltas[cl.failure_class];
        var clsStyle = d ? (d.verdict === "REGRESSED" ? "iel-td-rd" : (d.verdict === "IMPROVED" ? "iel-td-em" : "iel-td-cy")) : "";
        return [
          cl.failure_class,
          cl.count,
          cl.share_pct + "%",
          cl.sev.high,
          cl.sev.med,
          cl.sev.low,
          m ? m.r0 : "—",
          m ? m.r1 : "—",
          m ? m.r2 : "—",
          { text: d ? d.verdict : "—", cls: clsStyle }
        ];
      })
    ));
  }

  // ---------- Tabs & Control Binding ----------
  function activateTab(tabId, focusTab) {
    state.tab = tabId;
    for (var i = 0; i < TAB_IDS.length; i++) {
      var id = TAB_IDS[i];
      var tabEl = document.getElementById("tab-" + id);
      var panelEl = document.getElementById("panel-" + id);
      var selected = id === tabId;
      if (tabEl) {
        tabEl.setAttribute("aria-selected", selected ? "true" : "false");
        tabEl.setAttribute("tabindex", selected ? "0" : "-1");
        if (selected && focusTab) { tabEl.focus(); }
      }
      if (panelEl) {
        if (selected) { panelEl.removeAttribute("hidden"); } else { panelEl.setAttribute("hidden", ""); }
      }
    }
  }

  function bindTabs() {
    for (var i = 0; i < TAB_IDS.length; i++) {
      (function (id, idx) {
        var tabEl = document.getElementById("tab-" + id);
        if (!tabEl) { return; }
        tabEl.addEventListener("click", function () {
          activateTab(id, false);
        });
        tabEl.addEventListener("keydown", function (ev) {
          var nextIdx = -1;
          if (ev.key === "ArrowRight") { nextIdx = (idx + 1) % TAB_IDS.length; }
          else if (ev.key === "ArrowLeft") { nextIdx = (idx - 1 + TAB_IDS.length) % TAB_IDS.length; }
          else if (ev.key === "Home") { nextIdx = 0; }
          else if (ev.key === "End") { nextIdx = TAB_IDS.length - 1; }
          if (nextIdx >= 0) {
            ev.preventDefault();
            activateTab(TAB_IDS[nextIdx], true);
          }
        });
      })(TAB_IDS[i], i);
    }
  }

  function bindGroup(selector, attr, onPick) {
    var btns = document.querySelectorAll(selector);
    for (var i = 0; i < btns.length; i++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          for (var j = 0; j < btns.length; j++) {
            btns[j].setAttribute("aria-pressed", btns[j] === btn ? "true" : "false");
          }
          onPick(btn.getAttribute(attr), btn);
        });
      })(btns[i]);
    }
  }

  function bindControls() {
    // Lab 1
    bindGroup("[data-ps-tier]", "data-ps-tier", function (val) {
      state.psTier = val;
      renderLab1();
    });
    var fOnly = document.getElementById("ps-frontier-only");
    if (fOnly) {
      fOnly.addEventListener("click", function () {
        state.psFrontierOnly = !state.psFrontierOnly;
        fOnly.setAttribute("aria-pressed", state.psFrontierOnly ? "true" : "false");
        renderLab1();
      });
    }
    var sloEl = document.getElementById("ps-slo-ms");
    if (sloEl) {
      sloEl.addEventListener("input", function () {
        state.psSloMs = Number(sloEl.value);
        renderLab1();
      });
    }

    // Lab 2
    var volEl = document.getElementById("cs-volume");
    var hitEl = document.getElementById("cs-hit-rate");
    var routeEl = document.getElementById("cs-route-share");
    bindGroup("[data-cs-preset]", "data-cs-preset", function (val) {
      state.csVolumeK = Number(val);
      if (volEl) { volEl.value = String(val); }
      renderLab2();
    });
    if (volEl) {
      volEl.addEventListener("input", function () {
        state.csVolumeK = Number(volEl.value);
        var presets = document.querySelectorAll("[data-cs-preset]");
        for (var i = 0; i < presets.length; i++) {
          presets[i].setAttribute("aria-pressed", Number(presets[i].getAttribute("data-cs-preset")) === state.csVolumeK ? "true" : "false");
        }
        renderLab2();
      });
    }
    if (hitEl) {
      hitEl.addEventListener("input", function () {
        state.csHitPct = Number(hitEl.value);
        renderLab2();
      });
    }
    if (routeEl) {
      routeEl.addEventListener("input", function () {
        state.csRoutePct = Number(routeEl.value);
        renderLab2();
      });
    }

    // Lab 3
    bindGroup("[data-od-status]", "data-od-status", function (val) {
      state.odStatus = val;
      renderLab3();
    });
    bindGroup("[data-od-key]", "data-od-key", function (val) {
      state.odKey = val;
      renderLab3();
    });
    bindGroup("[data-od-sort]", "data-od-sort", function (val) {
      state.odSort = val;
      renderLab3();
    });
    var odSearch = document.getElementById("od-search");
    if (odSearch) {
      odSearch.addEventListener("input", function () {
        state.odQuery = odSearch.value;
        renderLab3();
      });
    }

    // Lab 4
    bindGroup("[data-fc-sev]", "data-fc-sev", function (val) {
      state.fcSev = val;
      renderLab4();
    });
    bindGroup("[data-fc-verdict]", "data-fc-verdict", function (val) {
      state.fcVerdict = val;
      renderLab4();
    });

    // Exports
    var expBtns = document.querySelectorAll("[data-export]");
    for (var ei = 0; ei < expBtns.length; ei++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          handleExport(btn.getAttribute("data-lab"), btn.getAttribute("data-export"));
        });
      })(expBtns[ei]);
    }

    // Copy CLI buttons
    var copyBtns = document.querySelectorAll("[data-copy-target]");
    for (var ci = 0; ci < copyBtns.length; ci++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          var target = document.getElementById(btn.getAttribute("data-copy-target"));
          if (target) {
            copyText(target.textContent, btn);
          }
        });
      })(copyBtns[ci]);
    }
  }

  bindTabs();
  bindControls();
  renderLab1();
  renderLab2();
  renderLab3();
  renderLab4();
})();
