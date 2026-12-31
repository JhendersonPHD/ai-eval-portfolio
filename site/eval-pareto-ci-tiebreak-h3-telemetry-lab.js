/* eval-pareto-ci-tiebreak-h3-telemetry-lab.js -- PF-59 / W123-2 zero-CDN controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.EVAL_PARETO_CI_TIEBREAK_H3_DATA;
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
    activeTab: "eval-cost-pareto-lab",
    paretoFilter: "all",
    paretoSearch: "",
    paretoMaxCpc: 5000,
    ciFilter: "all",
    ciSearch: "",
    ciZ: 1.96,
    phFilter: "all",
    phSearch: "",
    phDeclareCount: 0,
    h3Filter: "all",
    h3Search: "",
    h3TolPct: 15
  };

  var exportRows = {
    "eval-cost-pareto-lab": [],
    "leaderboard-ci-tiebreak-lab": [],
    "prompt-placeholder-audit-lab": [],
    "h3-clip-telemetry-lab": []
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
    var card = el("div", "ept-kpi");
    card.appendChild(el("span", "ept-kpi-val" + (toneClass ? " " + toneClass : ""), value));
    card.appendChild(el("span", "ept-kpi-label", label));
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
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg, rx: 8 }));
    return svg;
  }

  function matchesQuery(parts, q) {
    if (!q) {
      return true;
    }
    var needle = q.toLowerCase();
    return parts.join(" ").toLowerCase().indexOf(needle) !== -1;
  }

  function renderCliDeck(containerId, viewId, statusId) {
    var host = document.getElementById(containerId);
    if (!host) {
      return;
    }
    clearNode(host);
    var items = DATA.clis.filter(function (c) {
      return c.view === viewId;
    });
    items.forEach(function (cli) {
      var card = el("article", "ept-cli-card");
      var top = el("div", "ept-cli-top");
      top.appendChild(el("span", "ept-cli-name", cli.dir + "/" + cli.name));
      top.appendChild(el("span", "ept-cli-size", cli.wave + " \u00b7 " + cli.lines + "L / " + cli.bytes.toLocaleString() + "B"));
      card.appendChild(top);
      card.appendChild(el("span", "ept-cli-prov", cli.provenance));
      card.appendChild(el("p", "ept-cli-role", cli.role));
      card.appendChild(el("pre", "ept-cli-cmd", cli.cmd));
      var btn = el("button", "ept-copy-btn", "Copy CLI");
      btn.setAttribute("type", "button");
      btn.addEventListener("click", function () {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(cli.cmd).then(
            function () {
              announce(statusId, "Copied " + cli.name + " command.");
            },
            function () {
              announce(statusId, "Command ready to copy from card: " + cli.name);
            }
          );
        } else {
          announce(statusId, "Command ready to copy from card: " + cli.name);
        }
      });
      card.appendChild(btn);
      host.appendChild(card);
    });
  }

  function appendTableRow(tbody, cols, toneIdx, toneClass) {
    var tr = el("tr");
    cols.forEach(function (val, idx) {
      var td = el("td");
      if (idx === 1) {
        td.appendChild(el("code", "", val));
      } else if (idx === toneIdx && toneClass) {
        td.className = toneClass;
        td.textContent = String(val);
      } else if (idx === 3) {
        td.className = "ept-mono";
        td.textContent = String(val);
      } else {
        td.textContent = String(val);
      }
      tr.appendChild(td);
    });
    tbody.appendChild(tr);
  }

  function wilsonInterval(k, n, z) {
    var p = k / n;
    var z2 = z * z;
    var den = 1.0 + z2 / n;
    var center = (p + z2 / (2 * n)) / den;
    var half = (z / den) * Math.sqrt((p * (1 - p)) / n + z2 / (4 * n * n));
    return {
      p: p,
      lo: Math.max(0, center - half),
      hi: Math.min(1, center + half)
    };
  }

  function computeWilsonBands(rows, z) {
    var enriched = rows.map(function (r) {
      var iv = wilsonInterval(r.k, r.n, z);
      return {
        model: r.model,
        k: r.k,
        n: r.n,
        p: iv.p,
        lo: iv.lo,
        hi: iv.hi,
        provenance: r.provenance
      };
    });
    enriched.sort(function (a, b) {
      if (b.p !== a.p) {
        return b.p - a.p;
      }
      return a.model.localeCompare(b.model);
    });
    var bands = [];
    enriched.forEach(function (item) {
      var placed = false;
      for (var i = 0; i < bands.length; i += 1) {
        var b = bands[i];
        var overlapsAny = b.some(function (o) {
          return item.lo <= o.hi && o.lo <= item.hi;
        });
        if (overlapsAny) {
          b.push(item);
          placed = true;
          break;
        }
      }
      if (!placed) {
        bands.push([item]);
      }
    });
    var bandMap = {};
    var bandSizes = {};
    bands.forEach(function (b, idx) {
      b.forEach(function (m) {
        bandMap[m.model] = idx + 1;
        bandSizes[m.model] = b.length;
      });
    });
    var entries = enriched.map(function (item, idx) {
      return {
        rank: idx + 1,
        model: item.model,
        k: item.k,
        n: item.n,
        p: item.p,
        lo: item.lo,
        hi: item.hi,
        band: bandMap[item.model],
        tied: bandSizes[item.model] > 1,
        provenance: item.provenance
      };
    });
    return {
      entries: entries,
      championSet: bands.length ? bands[0].map(function (x) { return x.model; }) : [],
      tieBands: bands.filter(function (b) { return b.length > 1; })
    };
  }

  /* =========================================================================
     VIEW 01: Eval Cost-vs-Accuracy Pareto Frontier (W333)
     ========================================================================= */
  function renderParetoView() {
    var P = DATA.pareto;
    var maxCpc = state.paretoMaxCpc;
    var eligibleLive = P.live_candidates.filter(function (c) {
      return c.cpc <= maxCpc;
    });
    var filteredLive = P.live_candidates.filter(function (c) {
      return c.cpc > maxCpc;
    });
    var frontierCount = eligibleLive.filter(function (c) {
      return c.status === "frontier";
    }).length;

    var outEl = document.getElementById("pareto-cpc-cap-val");
    if (outEl) {
      outEl.textContent = maxCpc.toLocaleString() + " tok/correct (" + eligibleLive.length + "/5 eligible)";
    }
    var badge = document.getElementById("pareto-status-badge");
    if (badge) {
      badge.textContent = "CAP " + maxCpc.toLocaleString() + " TOK/CORR: " + frontierCount + " FRONTIER \u00b7 " + filteredLive.length + " FILTERED";
    }

    var kpiHost = document.getElementById("pareto-kpis");
    clearNode(kpiHost);
    kpiHost.appendChild(makeKpi("1 Frontier / 4 Dom", "Live tokens basis (27 JSONL)", "ept-kpi-val-ok"));
    kpiHost.appendChild(makeKpi("1,784.3 tok", "Best CPC (production_oneline 44/44)", "ept-kpi-val-cy"));
    kpiHost.appendChild(makeKpi(eligibleLive.length + " / 5 Eligible", "Live rows under --max-cpc " + maxCpc.toLocaleString(), filteredLive.length ? "ept-kpi-val-am" : "ept-kpi-val-ok"));
    kpiHost.appendChild(makeKpi("220 / 2,199", "Usable / parsed rows (1,979 skipped)", "ept-kpi-val-pu"));

    // SVG 01: Pareto Scatter (Cost-per-Correct vs Accuracy)
    var s1 = document.getElementById("pareto-scatter-svg");
    clearNode(s1);
    var w = 560;
    var h = 290;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-ept-pareto-scatter",
      "W333 Cost-per-correct vs accuracy Pareto scatter plot",
      "Plots five live token-basis candidates plus synthetic co-frontier twins against the active max cost-per-correct cutoff line."
    );
    var x0 = 66;
    var x1 = 528;
    var y0 = 28;
    var y1 = 236;
    var maxX = 5200;

    [0.25, 0.5, 0.75, 1.0].forEach(function (acc) {
      var y = y1 - acc * (y1 - y0);
      svg.appendChild(svgEl("line", { x1: x0, y1: y, x2: x1, y2: y, stroke: COLORS.grid, "stroke-width": 1 }));
      svg.appendChild(svgEl("text", { x: x0 - 8, y: y + 4, fill: COLORS.fg3, "font-size": 10, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, Math.round(acc * 100) + "%"));
    });
    [1000, 2000, 3000, 4000, 5000].forEach(function (tok) {
      var x = x0 + (tok / maxX) * (x1 - x0);
      svg.appendChild(svgEl("line", { x1: x, y1: y0, x2: x, y2: y1, stroke: COLORS.grid, "stroke-width": 1, "stroke-dasharray": "3 3" }));
      svg.appendChild(svgEl("text", { x: x, y: y1 + 16, fill: COLORS.fg3, "font-size": 10, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, tok));
    });
    svg.appendChild(svgEl("text", { x: (x0 + x1) / 2, y: 274, fill: COLORS.fg2, "font-size": 10, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, "Cost per Correct Answer (tokens, lower is better)"));

    // Active --max-cpc vertical cutoff
    var capX = x0 + (Math.min(maxCpc, maxX) / maxX) * (x1 - x0);
    svg.appendChild(svgEl("line", { x1: capX, y1: y0 - 6, x2: capX, y2: y1, stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "5 4" }));
    svg.appendChild(svgEl("text", { x: Math.min(capX, x1 - 48), y: y0 - 10, fill: COLORS.am, "font-size": 10, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, "--max-cpc " + maxCpc));

    // Frontier staircase joining synthetic co-frontier (1300, 0.7727) -> live production_oneline (1784.3, 1.0)
    var fx1 = x0 + (1300 / maxX) * (x1 - x0);
    var fy1 = y1 - 0.7727 * (y1 - y0);
    var fx2 = x0 + (1784.2727 / maxX) * (x1 - x0);
    var fy2 = y1 - 1.0 * (y1 - y0);
    svg.appendChild(svgEl("polyline", {
      points: fx1.toFixed(1) + "," + fy1.toFixed(1) + " " + fx2.toFixed(1) + "," + fy1.toFixed(1) + " " + fx2.toFixed(1) + "," + fy2.toFixed(1),
      fill: "none",
      stroke: COLORS.em,
      "stroke-width": 2,
      "stroke-dasharray": "4 3"
    }));

    // Plot synthetic co-frontier twins
    svg.appendChild(svgEl("circle", { cx: fx1 - 3, cy: fy1, r: 6, fill: COLORS.cy, stroke: COLORS.fg, "stroke-width": 1.2 }));
    svg.appendChild(svgEl("circle", { cx: fx1 + 4, cy: fy1, r: 6, fill: COLORS.pu, stroke: COLORS.fg, "stroke-width": 1.2 }));
    svg.appendChild(svgEl("text", { x: fx1 + 12, y: fy1 + 4, fill: COLORS.cy, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "probe co-frontier (2x tie)"));

    // Plot live candidates
    P.live_candidates.forEach(function (c, idx) {
      var cx = x0 + (c.cpc / maxX) * (x1 - x0);
      var cy = y1 - c.accuracy * (y1 - y0);
      var isFiltered = c.cpc > maxCpc;
      var fill = isFiltered ? COLORS.fg3 : (c.status === "frontier" ? COLORS.em : COLORS.rd);
      svg.appendChild(svgEl("circle", {
        cx: cx.toFixed(1),
        cy: cy.toFixed(1),
        r: c.status === "frontier" ? 7 : 5.5,
        fill: fill,
        stroke: COLORS.bg,
        "stroke-width": 1.5
      }));
      var lx = cx + 10;
      var ly = cy + (idx === 2 ? 12 : (idx === 1 ? -4 : 4));
      if (cx > 400) {
        lx = cx - 8;
        svg.appendChild(svgEl("text", { x: lx.toFixed(1), y: ly.toFixed(1), fill: fill, "font-size": 9.5, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, shortLabel(c.candidate, 20)));
      } else {
        svg.appendChild(svgEl("text", { x: lx.toFixed(1), y: ly.toFixed(1), fill: fill, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, shortLabel(c.candidate, 22)));
      }
    });
    s1.appendChild(svg);

    // SVG 02: Cost-per-correct bar comparison
    var s2 = document.getElementById("pareto-bars-svg");
    clearNode(s2);
    var svg2 = makeSvgRoot(
      w,
      h,
      "svg-ept-pareto-bars",
      "W333 Cost per correct token bars across live candidates and synthetic probes",
      "Horizontal bar chart comparing live tokens per correct answer from 1,784.3 to 4,718.1 plus the synthetic co-frontier and infinite never_pays guard."
    );
    var rows2 = P.live_candidates.map(function (c) {
      return {
        label: c.candidate,
        val: c.cpc,
        tone: c.cpc > maxCpc ? COLORS.fg3 : (c.status === "frontier" ? COLORS.em : COLORS.rd),
        tag: c.cpc > maxCpc ? "FILTERED" : c.status.toUpperCase()
      };
    }).concat([
      { label: "probe_fast_budget_a/b", val: 1300.0, tone: COLORS.cy, tag: "CO-FRONTIER" },
      { label: "probe_zero_correct", val: 5200.0, tone: COLORS.am, tag: "INF (NEVER PAYS)" }
    ]);
    rows2.forEach(function (r, idx) {
      var y = 26 + idx * 36;
      var bw = Math.max(8, (Math.min(r.val, 5200) / 5200) * 280);
      svg2.appendChild(svgEl("text", { x: 168, y: y + 15, fill: COLORS.fg2, "font-size": 10, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, shortLabel(r.label, 22)));
      svg2.appendChild(svgEl("rect", { x: 176, y: y + 3, width: 280, height: 18, rx: 4, fill: COLORS.panel2 }));
      svg2.appendChild(svgEl("rect", { x: 176, y: y + 3, width: bw.toFixed(1), height: 18, rx: 4, fill: r.tone }));
      var txt = r.tag === "INF (NEVER PAYS)" ? "inf \u00b7 0/44" : Math.round(r.val).toLocaleString() + " \u00b7 " + r.tag;
      svg2.appendChild(svgEl("text", { x: 462, y: y + 15, fill: COLORS.fg, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, shortLabel(txt, 17)));
    });
    s2.appendChild(svg2);

    // Table & Export
    var allRows = [];
    P.live_candidates.forEach(function (c) {
      var st = c.cpc > maxCpc ? "filtered (--max-cpc)" : c.status;
      allRows.push({
        group: "live",
        provenance: "Live runs/ (tokens)",
        name: c.candidate,
        verdict: st,
        metric: c.correct + "/" + c.n + " (" + (c.accuracy * 100).toFixed(1) + "%) \u00b7 " + c.cpc.toFixed(1) + " tok",
        detail: c.dominated_by.length ? "Dominated by: " + c.dominated_by.join(", ") : "Non-dominated frontier; total " + c.cost_total.toLocaleString() + " tok."
      });
    });
    P.synthetic_probes.forEach(function (p) {
      allRows.push({
        group: "probes",
        provenance: "Synthetic probe",
        name: p.candidate,
        verdict: p.status,
        metric: p.cpc === null ? "0/44 \u00b7 inf tok" : p.correct + "/" + p.n + " (" + (p.accuracy * 100).toFixed(1) + "%) \u00b7 " + p.cpc.toFixed(1) + " tok",
        detail: p.note
      });
    });
    P.basis_priority.forEach(function (b) {
      allRows.push({
        group: "basis",
        provenance: "Basis priority #" + b.rank,
        name: b.basis + " (" + b.unit + ")",
        verdict: b.basis === "tokens" ? "active live" : "single-basis rule",
        metric: b.keys,
        detail: b.rule
      });
    });

    var filtered = allRows.filter(function (row) {
      if (state.paretoFilter !== "all" && row.group !== state.paretoFilter) {
        return false;
      }
      return matchesQuery([row.provenance, row.name, row.verdict, row.metric, row.detail], state.paretoSearch);
    });
    exportRows["eval-cost-pareto-lab"] = filtered;

    var tbody = document.getElementById("pareto-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "ept-empty", "No Pareto rows match the active filter and search query.");
      td.setAttribute("colspan", "5");
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    filtered.forEach(function (r) {
      var tone = r.verdict === "frontier" || r.verdict === "co-frontier" ? "ept-tone-ok" :
        (r.verdict.indexOf("dominated") !== -1 ? "ept-tone-err" :
          (r.verdict.indexOf("never") !== -1 || r.verdict.indexOf("filtered") !== -1 ? "ept-tone-warn" : "ept-tone-info"));
      appendTableRow(tbody, [r.provenance, r.name, r.verdict, r.metric, r.detail], 2, tone);
    });
  }

  /* =========================================================================
     VIEW 02: Leaderboard CI-Tiebreak Explorer (W332)
     ========================================================================= */
  function renderCiTiebreakView() {
    var T = DATA.tiebreak;
    var z = state.ciZ;
    var pct = z >= 2.57 ? "99%" : (z >= 1.95 ? "95%" : (z >= 1.64 ? "90%" : "80%"));
    var res = computeWilsonBands(T.wilson_probe, z);
    var champText = res.championSet.length > 1
      ? "CO-FIRST (" + res.championSet.length + "): " + res.championSet.join(", ")
      : "CLEAR LEADER: " + res.championSet[0];

    var outEl = document.getElementById("ci-z-val");
    if (outEl) {
      outEl.textContent = "z=" + z.toFixed(2) + " (~" + pct + " CI)";
    }
    var badge = document.getElementById("ci-status-badge");
    if (badge) {
      badge.textContent = "WILSON PROBE: " + (res.championSet.length > 1 ? res.championSet.length + "-WAY CO-FIRST" : "CLEAR LEADER");
    }

    var kpiHost = document.getElementById("ci-kpis");
    clearNode(kpiHost);
    kpiHost.appendChild(makeKpi("221 JSON / 8 Metrics", "Live runs/ scan (18 usable rows)", "ept-kpi-val-cy"));
    kpiHost.appendChild(makeKpi(res.championSet.length + " Co-First", shortLabel(champText, 30), res.championSet.length > 1 ? "ept-kpi-val-am" : "ept-kpi-val-ok"));
    kpiHost.appendChild(makeKpi(res.tieBands.length + " Tie Band(s)", "Transitive Wilson overlap at z=" + z.toFixed(2), "ept-kpi-val-pu"));
    kpiHost.appendChild(makeKpi("df=4 (t=2.776)", "Student-t replicate latency probe", "ept-kpi-val-ok"));

    // SVG 03: Wilson CI Forest Plot
    var s1 = document.getElementById("ci-forest-svg");
    clearNode(s1);
    var w = 560;
    var h = 290;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-ept-ci-forest",
      "W332 Wilson score CI tie-break forest plot",
      "Horizontal confidence-interval error bars showing live-recomputed Wilson intervals and transitive tie-band membership at the selected z quantile."
    );
    var x0 = 132;
    var x1 = 524;
    [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0].forEach(function (v) {
      var x = x0 + ((v - 0.35) / 0.68) * (x1 - x0);
      svg.appendChild(svgEl("line", { x1: x.toFixed(1), y1: 24, x2: x.toFixed(1), y2: 238, stroke: COLORS.grid, "stroke-width": 1 }));
      svg.appendChild(svgEl("text", { x: x.toFixed(1), y: 256, fill: COLORS.fg3, "font-size": 10, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, Math.round(v * 100) + "%"));
    });
    res.entries.forEach(function (e, idx) {
      var y = 46 + idx * 40;
      var xLo = x0 + ((e.lo - 0.35) / 0.68) * (x1 - x0);
      var xHi = x0 + ((e.hi - 0.35) / 0.68) * (x1 - x0);
      var xP = x0 + ((e.p - 0.35) / 0.68) * (x1 - x0);
      var color = e.band === 1 ? (e.tied ? COLORS.am : COLORS.em) : COLORS.cy;
      svg.appendChild(svgEl("text", { x: x0 - 10, y: y + 4, fill: COLORS.fg, "font-size": 10.5, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, e.rank + (e.tied ? "=" : "") + " " + e.model));
      svg.appendChild(svgEl("line", { x1: xLo.toFixed(1), y1: y, x2: xHi.toFixed(1), y2: y, stroke: color, "stroke-width": 4, "stroke-linecap": "round" }));
      svg.appendChild(svgEl("circle", { cx: xP.toFixed(1), cy: y, r: 5.5, fill: COLORS.bg, stroke: color, "stroke-width": 2.2 }));
      svg.appendChild(svgEl("text", { x: (xHi + 6).toFixed(1), y: y + 3.5, fill: color, "font-size": 9.2, "font-family": "ui-monospace, monospace" }, "B" + e.band + " " + (e.p * 100).toFixed(0) + "%"));
    });
    svg.appendChild(svgEl("text", { x: 280, y: 278, fill: COLORS.fg2, "font-size": 9.5, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, "Wilson (1927) CI; overlap = conservative heuristic (Goldstein & Heagerty 2007)"));
    s1.appendChild(svg);

    // SVG 04: Live runs/ 8-metric leaderboard census
    var s2 = document.getElementById("ci-live-svg");
    clearNode(s2);
    var svg2 = makeSvgRoot(
      w,
      h,
      "svg-ept-ci-live",
      "W332 Live portfolio runs/ leaderboard scores across correlation and judge metrics",
      "Compares live point scores extracted by eval_leaderboard_ci_tiebreak_cli.py from committed runs/ JSON files where single-run rows lack CIs."
    );
    var livePlot = [
      { label: "pearson_r: gpt-4v", score: 0.9912, color: COLORS.em },
      { label: "pearson_r: qwen-vl", score: 0.9841, color: COLORS.cy },
      { label: "pearson_r: joycaption", score: 0.9109, color: COLORS.pu },
      { label: "spearman: gpt-4v", score: 0.9524, color: COLORS.em },
      { label: "kendall: gpt-4v", score: 0.8571, color: COLORS.cy },
      { label: "cua-grounding (runs)", score: 0.8542, color: COLORS.am },
      { label: "models: judge-b (n=12)", score: 0.6667, color: COLORS.em },
      { label: "models: judge-a (n=12)", score: 0.5833, color: COLORS.rd }
    ];
    livePlot.forEach(function (row, idx) {
      var y = 18 + idx * 32;
      var bw = Math.max(8, row.score * 270);
      svg2.appendChild(svgEl("text", { x: 184, y: y + 14, fill: COLORS.fg2, "font-size": 10, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, row.label));
      svg2.appendChild(svgEl("rect", { x: 192, y: y + 2, width: 270, height: 17, rx: 4, fill: COLORS.panel2 }));
      svg2.appendChild(svgEl("rect", { x: 192, y: y + 2, width: bw.toFixed(1), height: 17, rx: 4, fill: row.color }));
      svg2.appendChild(svgEl("text", { x: 468, y: y + 14, fill: COLORS.fg, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, row.score.toFixed(4) + " pt"));
    });
    s2.appendChild(svg2);

    // Table & Export
    var allRows = [];
    res.entries.forEach(function (e) {
      allRows.push({
        group: "wilson",
        provenance: "Synthetic Wilson (z=" + z.toFixed(2) + ")",
        name: e.model,
        verdict: e.band === 1 ? (e.tied ? "Band 1 (co-first)" : "Band 1 (clear leader)") : "Band " + e.band + (e.tied ? " (tied)" : " (separable)"),
        metric: e.p.toFixed(4) + " [" + e.lo.toFixed(4) + ", " + e.hi.toFixed(4) + "]",
        detail: "k=" + e.k + "/n=" + e.n + " binomial Wilson score interval; rank " + e.rank + (e.tied ? "=" : "") + "."
      });
    });
    T.student_t_probe.forEach(function (st) {
      allRows.push({
        group: "student_t",
        provenance: "Synthetic Student-t (lower=better)",
        name: st.model + " (" + st.metric + ")",
        verdict: st.tied ? "Band " + st.band + " (co-first)" : "Band " + st.band + " (separable)",
        metric: st.mean.toFixed(1) + " ms [" + st.lo.toFixed(1) + ", " + st.hi.toFixed(1) + "]",
        detail: "5-seed replicate Student-t (df=" + st.df + ", t95=" + st.t95 + "); direction-aware lowest-first ranking."
      });
    });
    T.live_metrics.forEach(function (m) {
      allRows.push({
        group: "live",
        provenance: "Live runs/ (" + m.source + ")",
        name: m.metric + " :: " + m.model,
        verdict: "rank " + m.rank + " (" + m.basis + ")",
        metric: m.score.toFixed(4) + " (n=" + m.n + ")",
        detail: "Live point score from runs/ without supplied CI or k/n counts; flagged as point(no interval)."
      });
    });

    var filtered = allRows.filter(function (r) {
      if (state.ciFilter !== "all" && r.group !== state.ciFilter) {
        return false;
      }
      return matchesQuery([r.provenance, r.name, r.verdict, r.metric, r.detail], state.ciSearch);
    });
    exportRows["leaderboard-ci-tiebreak-lab"] = filtered;

    var tbody = document.getElementById("ci-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "ept-empty", "No leaderboard rows match the active filter and search query.");
      td.setAttribute("colspan", "5");
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    filtered.forEach(function (r) {
      var tone = r.verdict.indexOf("clear leader") !== -1 ? "ept-tone-ok" :
        (r.verdict.indexOf("co-first") !== -1 ? "ept-tone-warn" :
          (r.verdict.indexOf("point") !== -1 ? "ept-tone-info" : "ept-tone-ok"));
      appendTableRow(tbody, [r.provenance, r.name, r.verdict, r.metric, r.detail], 2, tone);
    });
  }

  /* =========================================================================
     VIEW 03: Prompt-Template Placeholder & Escaping Auditor (W334)
     ========================================================================= */
  function renderPlaceholderView() {
    var PH = DATA.placeholder;
    var declCount = state.phDeclareCount;
    var remUndeclared = Math.max(0, 4 - declCount);
    var remNoDecl = declCount > 0 ? 0 : 1;
    var simTotal = 9 + remUndeclared + remNoDecl;
    var slotNames = ["tool", "schema", "raw", "error"];
    var declaredNow = slotNames.slice(0, declCount);

    var outEl = document.getElementById("ph-decl-val");
    if (outEl) {
      outEl.textContent = declCount === 0 ? "0 --declare (14 live findings)" : declCount + " declared (" + simTotal + " findings)";
    }
    var badge = document.getElementById("ph-status-badge");
    if (badge) {
      badge.textContent = "SIM --DECLARE: " + remUndeclared + " UNDECLARED \u00b7 " + remNoDecl + " NO-DECL";
    }

    var kpiHost = document.getElementById("ph-kpis");
    clearNode(kpiHost);
    kpiHost.appendChild(makeKpi("14 Findings (rc=1)", "Live 223 JSON / 10 templates / 4 slots", "ept-kpi-val-rd"));
    kpiHost.appendChild(makeKpi("9 Traps", "arm_summaries (5) + subset_config (4)", "ept-kpi-val-am"));
    kpiHost.appendChild(makeKpi(remUndeclared + " Undecl / " + remNoDecl + " No-Decl", "results.json after --declare " + declCount + "/4", remUndeclared === 0 ? "ept-kpi-val-ok" : "ept-kpi-val-rd"));
    kpiHost.appendChild(makeKpi(DATA.coverage_baseline.outer_scripts_live_count + " (>=103)", "100% outer l3-portfolio/scripts/*.py", "ept-kpi-val-ok"));

    // SVG 05: 5-kind defect taxonomy bar chart
    var s1 = document.getElementById("ph-kinds-svg");
    clearNode(s1);
    var w = 560;
    var h = 290;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-ept-placeholder-kinds",
      "W334 Prompt placeholder defect taxonomy across 223 parsed runs JSON files",
      "Bar chart of the five W334 finding kinds: trap, undeclared, no-decl, unbalanced, and unused, reflecting live runs/ counts and active --declare simulation."
    );
    var kinds = [
      { name: "trap (str.format JSON)", count: 9, color: COLORS.am, tag: "9 live (arm_summaries + subset)" },
      { name: "undeclared ({slot})", count: remUndeclared, color: remUndeclared ? COLORS.rd : COLORS.em, tag: remUndeclared + " rem (4 live on results.json)" },
      { name: "no-decl (<document>)", count: remNoDecl, color: remNoDecl ? COLORS.pu : COLORS.em, tag: remNoDecl + " rem (1 live on results.json)" },
      { name: "unbalanced ({ or })", count: 0, color: COLORS.cy, tag: "0 live (verified via probe)" },
      { name: "unused (renamed var)", count: 0, color: COLORS.cy, tag: "0 live (verified via probe)" }
    ];
    kinds.forEach(function (k, idx) {
      var y = 24 + idx * 48;
      var bw = Math.max(4, (k.count / 10) * 230);
      svg.appendChild(svgEl("text", { x: 164, y: y + 17, fill: COLORS.fg2, "font-size": 10.5, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, k.name));
      svg.appendChild(svgEl("rect", { x: 172, y: y + 4, width: 230, height: 22, rx: 5, fill: COLORS.panel2 }));
      svg.appendChild(svgEl("rect", { x: 172, y: y + 4, width: bw.toFixed(1), height: 22, rx: 5, fill: k.color }));
      svg.appendChild(svgEl("text", { x: 408, y: y + 18, fill: COLORS.fg, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, shortLabel(k.tag, 25)));
    });
    svg.appendChild(svgEl("text", { x: 280, y: 274, fill: COLORS.fg3, "font-size": 9.5, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, "Live census: 223 parsed, 8 skipped (LAN-IP/JSON), 21 non-template brace strings ignored"));
    s1.appendChild(svg);

    // SVG 06: Slot declaration & str.format brace-escaping matrix
    var s2 = document.getElementById("ph-escape-svg");
    clearNode(s2);
    var svg2 = makeSvgRoot(
      w,
      h,
      "svg-ept-placeholder-esc",
      "W334 Interactive --declare coverage and str.format literal brace escaping matrix",
      "Visualizes the four retry_prompt_template slots transitioning from undeclared to declared as --declare increases, alongside literal JSON double-brace escaping."
    );
    svg2.appendChild(svgEl("text", { x: 20, y: 28, fill: COLORS.fg, "font-size": 11, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "results.json :: /config/retry_prompt_template (4 slots)"));
    slotNames.forEach(function (sn, idx) {
      var bx = 20 + idx * 130;
      var ok = idx < declCount;
      svg2.appendChild(svgEl("rect", { x: bx, y: 42, width: 120, height: 58, rx: 8, fill: COLORS.panel2, stroke: ok ? COLORS.em : COLORS.rd, "stroke-width": 1.6 }));
      svg2.appendChild(svgEl("text", { x: bx + 60, y: 66, fill: ok ? COLORS.em : COLORS.rd, "font-size": 12, "font-weight": 700, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, "{" + sn + "}"));
      svg2.appendChild(svgEl("text", { x: bx + 60, y: 86, fill: COLORS.fg2, "font-size": 9.5, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, ok ? "DECLARED" : "UNDECLARED"));
    });

    svg2.appendChild(svgEl("text", { x: 20, y: 132, fill: COLORS.fg, "font-size": 11, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "str.format Brace-Trap Audit (9 live hits in arm_summaries + subset_config)"));
    svg2.appendChild(svgEl("rect", { x: 20, y: 146, width: 520, height: 52, rx: 8, fill: COLORS.panel2, stroke: COLORS.am, "stroke-width": 1.4 }));
    svg2.appendChild(svgEl("text", { x: 32, y: 168, fill: COLORS.am, "font-size": 10, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "TRAP (rc=1):  Return {\"verdict\": \"SAME|CLOSE|DIFFERENT\", \"score\": <int>}"));
    svg2.appendChild(svgEl("text", { x: 32, y: 186, fill: COLORS.fg2, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "str.format() parses single {...} as replacement field -> KeyError / ValueError at render."));

    svg2.appendChild(svgEl("rect", { x: 20, y: 210, width: 520, height: 52, rx: 8, fill: COLORS.panel2, stroke: COLORS.em, "stroke-width": 1.4 }));
    svg2.appendChild(svgEl("text", { x: 32, y: 232, fill: COLORS.em, "font-size": 10, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "SAFE (rc=0):  Return {{\"verdict\": \"SAME|CLOSE|DIFFERENT\", \"score\": <int>}}"));
    svg2.appendChild(svgEl("text", { x: 32, y: 250, fill: COLORS.fg2, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "Doubled {{ / }} are skipped by scan_braces() as escaped literal JSON braces."));
    s2.appendChild(svg2);

    // Table & Export
    var allRows = [];
    PH.live_findings.forEach(function (f) {
      var resolved = false;
      if (f.kind === "undeclared" && f.slot && declaredNow.indexOf(f.slot) !== -1) {
        resolved = true;
      }
      if (f.kind === "no-decl" && declCount > 0) {
        resolved = true;
      }
      allRows.push({
        group: "live",
        provenance: "Live runs/ (" + f.file + ")",
        name: f.path,
        verdict: resolved ? f.kind + " -> CLEARED (--declare)" : f.kind,
        metric: f.slot ? "slot {" + f.slot + "}" : f.file,
        detail: f.detail
      });
    });
    PH.synthetic_probes.forEach(function (p) {
      allRows.push({
        group: "probes",
        provenance: "Synthetic probe (" + p.file + ")",
        name: p.path,
        verdict: p.kind,
        metric: p.file,
        detail: p.detail
      });
    });
    PH.laws.forEach(function (l) {
      allRows.push({
        group: "laws",
        provenance: "W334 Law",
        name: l.kind,
        verdict: l.live_hits + " live hit(s)",
        metric: "rc 1 on >0",
        detail: l.rule
      });
    });

    var filtered = allRows.filter(function (r) {
      if (state.phFilter !== "all" && r.group !== state.phFilter) {
        return false;
      }
      return matchesQuery([r.provenance, r.name, r.verdict, r.metric, r.detail], state.phSearch);
    });
    exportRows["prompt-placeholder-audit-lab"] = filtered;

    var tbody = document.getElementById("ph-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "ept-empty", "No placeholder audit rows match the active filter and search query.");
      td.setAttribute("colspan", "5");
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    filtered.forEach(function (r) {
      var tone = r.verdict.indexOf("CLEARED") !== -1 || r.verdict === "clean" || r.verdict === "0 live hit(s)" ? "ept-tone-ok" :
        (r.verdict === "trap" || r.verdict === "unused" ? "ept-tone-warn" : "ept-tone-err");
      appendTableRow(tbody, [r.provenance, r.name, r.verdict, r.metric, r.detail], 2, tone);
    });
  }

  /* =========================================================================
     VIEW 04: SFW H3 Clip Bitrate, Keyframe GOP, FPS, Poster-Alt & Slug Telemetry
     ========================================================================= */
  function renderH3TelemetryView() {
    var H3 = DATA.h3;
    var tol = state.h3TolPct;
    var target = H3.bitrate_variance.target_kbps;
    var loBound = target * (1 - tol / 100);
    var hiBound = target * (1 + tol / 100);

    var overCnt = 0;
    var underCnt = 0;
    var edgeCnt = 0;
    var passCnt = 0;
    H3.bitrate_variance.rows.forEach(function (r) {
      var av = Math.abs(r.variance_pct);
      if (av > tol) {
        if (r.variance_pct > 0) {
          overCnt += 1;
        } else {
          underCnt += 1;
        }
      } else {
        passCnt += 1;
        if (av >= (tol * 2) / 3) {
          edgeCnt += 1;
        }
      }
    });

    var outEl = document.getElementById("h3-tol-val");
    if (outEl) {
      outEl.textContent = "\u00b1" + tol + "% (" + Math.round(loBound) + ".." + Math.round(hiBound) + " kbps)";
    }
    var badge = document.getElementById("h3-status-badge");
    if (badge) {
      badge.textContent = "BAND \u00b1" + tol + "%: " + passCnt + "/16 PASS (" + overCnt + " OVER \u00b7 " + underCnt + " UNDER)";
    }

    var kpiHost = document.getElementById("h3-kpis");
    clearNode(kpiHost);
    kpiHost.appendChild(makeKpi("10.417s vs 5.0s", "W196 GOP ceiling: 10 sidecars / 19 err", "ept-kpi-val-rd"));
    kpiHost.appendChild(makeKpi(passCnt + "/16 in \u00b1" + tol + "%", "1850k target: " + overCnt + " over, " + underCnt + " social under", overCnt + underCnt ? "ept-kpi-val-am" : "ept-kpi-val-ok"));
    kpiHost.appendChild(makeKpi("10/10 Uniform 24", "FPS consistency rc=0 (0 mixed reels)", "ept-kpi-val-ok"));
    kpiHost.appendChild(makeKpi("0/16 Alt \u00b7 16 Slugs", "10 prompt drafts \u00b7 0 P3 slug violations", "ept-kpi-val-pu"));

    // SVG 07: Measured Video-Stream Bitrate vs 1850k Target & Interactive Band
    var s1 = document.getElementById("h3-bitrate-svg");
    clearNode(s1);
    var w = 560;
    var h = 320;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-ept-h3-bitrate",
      "SFW H3 clip measured video-stream bitrate vs 1850 kbps target band",
      "Horizontal bar chart of all 16 ffprobe measured video bitrates compared to the 1850 kbps web target and active plus-or-minus tolerance band."
    );
    var x0 = 176;
    var x1 = 516;
    var maxKbps = 4500;
    var tx = x0 + (target / maxKbps) * (x1 - x0);
    var lx = x0 + (Math.max(0, loBound) / maxKbps) * (x1 - x0);
    var hx = x0 + (Math.min(maxKbps, hiBound) / maxKbps) * (x1 - x0);
    var c2500 = x0 + (2500 / maxKbps) * (x1 - x0);

    // Tolerance band shading
    svg.appendChild(svgEl("rect", { x: lx.toFixed(1), y: 20, width: Math.max(2, hx - lx).toFixed(1), height: 274, fill: "rgba(62,224,168,0.12)" }));
    svg.appendChild(svgEl("line", { x1: tx.toFixed(1), y1: 18, x2: tx.toFixed(1), y2: 294, stroke: COLORS.em, "stroke-width": 1.6, "stroke-dasharray": "4 3" }));
    svg.appendChild(svgEl("line", { x1: c2500.toFixed(1), y1: 18, x2: c2500.toFixed(1), y2: 294, stroke: COLORS.am, "stroke-width": 1.2, "stroke-dasharray": "2 3" }));
    svg.appendChild(svgEl("text", { x: tx.toFixed(1), y: 14, fill: COLORS.em, "font-size": 9, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, "1850k"));
    svg.appendChild(svgEl("text", { x: c2500.toFixed(1), y: 14, fill: COLORS.am, "font-size": 9, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, "2500k cap"));

    H3.bitrate_variance.rows.forEach(function (r, idx) {
      var y = 24 + idx * 17;
      var bw = Math.max(4, (r.video_kbps / maxKbps) * (x1 - x0));
      var av = Math.abs(r.variance_pct);
      var col = av > tol ? (r.variance_pct > 0 ? COLORS.rd : COLORS.pu) : (av >= (tol * 2) / 3 ? COLORS.am : COLORS.em);
      svg.appendChild(svgEl("text", { x: x0 - 6, y: y + 10, fill: COLORS.fg2, "font-size": 8.5, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, shortLabel(r.stem, 24)));
      svg.appendChild(svgEl("rect", { x: x0, y: y + 2, width: bw.toFixed(1), height: 10, rx: 2, fill: col }));
      svg.appendChild(svgEl("text", { x: (x0 + bw + 4).toFixed(1), y: y + 10, fill: COLORS.fg, "font-size": 8.2, "font-family": "ui-monospace, monospace" }, Math.round(r.video_kbps) + "k"));
    });
    svg.appendChild(svgEl("text", { x: 280, y: 311, fill: COLORS.fg3, "font-size": 9, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, "Green=in-band \u00b7 Amber=band_edge \u00b7 Red=over_target \u00b7 Purple=social under_target"));
    s1.appendChild(svg);

    // SVG 08: 5-CLI H3 SFW Telemetry Scorecard
    var s2 = document.getElementById("h3-gates-svg");
    clearNode(s2);
    var svg2 = makeSvgRoot(
      w,
      h,
      "svg-ept-h3-gates",
      "SFW H3 5-CLI telemetry gate rollup across keyframe, bitrate, FPS, poster-alt, and slug hygiene",
      "Five horizontal telemetry lanes summarizing declared keyframe GOP interval, measured bitrate variance, cross-tree FPS uniformity, poster alt-text completeness, and slug hygiene."
    );
    var gates = [
      { title: "W196 Keyframe + BPP Envelope", stat: "10 sidecars \u00b7 19 err / 10 warn", ratio: 0.0, detail: "10x GOP 10.417s > 5.0s; 9x 3244 > 2500k (h3_promo 720p ok)", color: COLORS.rd },
      { title: "Bitrate Variance (1850k \u00b1" + tol + "%)", stat: passCnt + "/16 pass \u00b7 " + edgeCnt + " edge", ratio: passCnt / 16, detail: "Peak +124.0% (cua_ruler 4143k); 3 _social previews under", color: COLORS.am },
      { title: "FPS Consistency Summary", stat: "10/10 uniform 24/1 (rc=0)", ratio: 1.0, detail: "0 mixed reels across 3..7 artifact/QA/ffprobe sources", color: COLORS.em },
      { title: "Poster Alt-Text Completeness", stat: "0/16 pass \u00b7 10 prompt drafts", ratio: 10 / 16, detail: "16 missing_alt in mfqa_gallery.json; 10 draft_needs_human", color: COLORS.cy },
      { title: "Asset Slug Hygiene (W193)", stat: "0 P3 viol \u00b7 16 P4 hygiene", ratio: 0.5, detail: "All 16 snake_case posters queue cleanly to kebab-case", color: COLORS.pu }
    ];
    gates.forEach(function (g, idx) {
      var y = 16 + idx * 59;
      svg2.appendChild(svgEl("rect", { x: 16, y: y, width: 528, height: 50, rx: 8, fill: COLORS.panel2, stroke: COLORS.grid, "stroke-width": 1 }));
      svg2.appendChild(svgEl("text", { x: 28, y: y + 18, fill: COLORS.fg, "font-size": 10.5, "font-weight": 700, "font-family": "ui-monospace, monospace" }, g.title));
      svg2.appendChild(svgEl("text", { x: 532, y: y + 18, fill: g.color, "font-size": 10, "font-weight": 700, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, g.stat));
      svg2.appendChild(svgEl("rect", { x: 28, y: y + 25, width: 160, height: 8, rx: 4, fill: COLORS.bg }));
      svg2.appendChild(svgEl("rect", { x: 28, y: y + 25, width: Math.max(6, g.ratio * 160).toFixed(1), height: 8, rx: 4, fill: g.color }));
      svg2.appendChild(svgEl("text", { x: 198, y: y + 33, fill: COLORS.fg2, "font-size": 9, "font-family": "ui-monospace, monospace" }, shortLabel(g.detail, 54)));
    });
    s2.appendChild(svg2);

    // Table & Export
    var allRows = [];
    H3.keyframe_report.rows.forEach(function (k) {
      allRows.push({
        group: "keyframe",
        provenance: "W196 Keyframe JSON",
        name: k.slug,
        verdict: k.verdict + " (GOP " + k.gop_interval_s + "s)",
        metric: k.declared + " @ " + k.fps + "fps \u00b7 crf " + k.crf,
        detail: "bpp hi " + k.bitrate_kbps_hi + " kbps vs " + k.platform_bucket + " cap " + k.platform_ceiling_kbps + " kbps; keyint=250 (x264_default)."
      });
    });
    H3.bitrate_variance.rows.forEach(function (b) {
      var av = Math.abs(b.variance_pct);
      var v = av > tol ? (b.variance_pct > 0 ? "fail (over_target)" : "fail (under_target)") :
        (av >= (tol * 2) / 3 ? "pass (band_edge)" : "pass");
      allRows.push({
        group: "variance",
        provenance: b.social ? "Bitrate Var (_social)" : "Bitrate Var (main)",
        name: b.stem,
        verdict: v,
        metric: b.video_kbps + " kbps (" + (b.variance_pct > 0 ? "+" : "") + b.variance_pct + "%)",
        detail: "Container " + b.container_kbps + " kbps, audio " + b.audio_kbps + " kbps vs 1850 kbps \u00b1" + tol + "% target."
      });
    });
    H3.fps_summary.rows.forEach(function (f) {
      allRows.push({
        group: "fps",
        provenance: "FPS Consistency (rc=0)",
        name: f.family,
        verdict: "pass (uniform 24/1)",
        metric: f.sources + " sources \u00b7 avg " + f.avg,
        detail: "Exact-fraction 24/1 parity across artifact, QA, and ffprobe r_frame_rate sources."
      });
    });
    H3.slug_hygiene.rows.forEach(function (sl) {
      allRows.push({
        group: "alt_slug",
        provenance: "Poster-Alt & Slug",
        name: sl.name,
        verdict: "hygiene + missing_alt",
        metric: sl.underscores + " '_' \u00b7 " + (sl.has_draft ? "draft ready" : "no sidecar"),
        detail: "Suggested slug: " + sl.suggested + " | mfqa_gallery.json alt: missing_alt."
      });
    });

    var filtered = allRows.filter(function (r) {
      if (state.h3Filter !== "all" && r.group !== state.h3Filter) {
        return false;
      }
      return matchesQuery([r.provenance, r.name, r.verdict, r.metric, r.detail], state.h3Search);
    });
    exportRows["h3-clip-telemetry-lab"] = filtered;

    var tbody = document.getElementById("h3-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "ept-empty", "No H3 telemetry rows match the active filter and search query.");
      td.setAttribute("colspan", "5");
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    filtered.forEach(function (r) {
      var tone = r.verdict.indexOf("pass") === 0 ? "ept-tone-ok" :
        (r.verdict.indexOf("hygiene") !== -1 ? "ept-tone-warn" : "ept-tone-err");
      appendTableRow(tbody, [r.provenance, r.name, r.verdict, r.metric, r.detail], 2, tone);
    });
  }

  /* =========================================================================
     Tabs, Filters, Sliders & Formula-Safe CSV / JSON Export
     ========================================================================= */
  function activateTab(tabId, moveFocus) {
    state.activeTab = tabId;
    var tabs = Array.prototype.slice.call(document.querySelectorAll('.ept-tab[role="tab"]'));
    tabs.forEach(function (btn) {
      var isSel = btn.getAttribute("data-tab") === tabId;
      btn.setAttribute("aria-selected", isSel ? "true" : "false");
      btn.setAttribute("tabindex", isSel ? "0" : "-1");
      var panelId = btn.getAttribute("aria-controls");
      var panel = panelId ? document.getElementById(panelId) : null;
      if (panel) {
        if (isSel) {
          panel.removeAttribute("hidden");
        } else {
          panel.setAttribute("hidden", "");
        }
      }
      if (isSel && moveFocus) {
        btn.focus();
      }
    });
  }

  function wireTabs() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll('.ept-tab[role="tab"]'));
    tabs.forEach(function (btn, idx) {
      btn.addEventListener("click", function () {
        activateTab(btn.getAttribute("data-tab"), false);
      });
      btn.addEventListener("keydown", function (ev) {
        var nextIdx = -1;
        if (ev.key === "ArrowRight") {
          nextIdx = (idx + 1) % tabs.length;
        } else if (ev.key === "ArrowLeft") {
          nextIdx = (idx - 1 + tabs.length) % tabs.length;
        } else if (ev.key === "Home") {
          nextIdx = 0;
        } else if (ev.key === "End") {
          nextIdx = tabs.length - 1;
        }
        if (nextIdx !== -1) {
          ev.preventDefault();
          activateTab(tabs[nextIdx].getAttribute("data-tab"), true);
        }
      });
    });
  }

  function wireChips(attr, setter, rerender) {
    var buttons = Array.prototype.slice.call(document.querySelectorAll("[" + attr + "]"));
    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var val = btn.getAttribute(attr);
        setter(val);
        buttons.forEach(function (other) {
          other.setAttribute("aria-pressed", other === btn ? "true" : "false");
        });
        rerender();
      });
    });
  }

  function wireExports() {
    var statusMap = {
      "eval-cost-pareto-lab": "pareto-status",
      "leaderboard-ci-tiebreak-lab": "ci-status",
      "prompt-placeholder-audit-lab": "ph-status",
      "h3-clip-telemetry-lab": "h3-status"
    };
    var buttons = Array.prototype.slice.call(document.querySelectorAll("[data-export][data-lab]"));
    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var fmt = btn.getAttribute("data-export");
        var lab = btn.getAttribute("data-lab");
        var rows = exportRows[lab] || [];
        var statusId = statusMap[lab] || "pareto-status";
        if (fmt === "csv") {
          var header = ["provenance", "item", "verdict", "metric", "detail"].map(safeCsvCell).join(",");
          var lines = rows.map(function (r) {
            return [r.provenance, r.name, r.verdict, r.metric, r.detail].map(safeCsvCell).join(",");
          });
          downloadBlob("pf59-" + lab + ".csv", [header].concat(lines).join("\n") + "\n", "text/csv;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " formula-safe CSV rows.");
        } else {
          var payload = {
            schema: DATA.schema,
            feature_id: DATA.feature_id,
            wave: DATA.wave,
            view: lab,
            exported_rows: rows.length,
            rows: rows
          };
          downloadBlob("pf59-" + lab + ".json", JSON.stringify(payload, null, 2) + "\n", "application/json;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " JSON rows.");
        }
      });
    });
  }

  function init() {
    wireTabs();
    wireExports();

    renderCliDeck("pareto-cli-deck", "eval-cost-pareto-lab", "pareto-status");
    renderCliDeck("ci-cli-deck", "leaderboard-ci-tiebreak-lab", "ci-status");
    renderCliDeck("ph-cli-deck", "prompt-placeholder-audit-lab", "ph-status");
    renderCliDeck("h3-cli-deck", "h3-clip-telemetry-lab", "h3-status");

    wireChips("data-pareto-filter", function (v) { state.paretoFilter = v; }, renderParetoView);
    wireChips("data-ci-filter", function (v) { state.ciFilter = v; }, renderCiTiebreakView);
    wireChips("data-ph-filter", function (v) { state.phFilter = v; }, renderPlaceholderView);
    wireChips("data-h3-filter", function (v) { state.h3Filter = v; }, renderH3TelemetryView);

    var pSearch = document.getElementById("pareto-search");
    if (pSearch) {
      pSearch.addEventListener("input", function () {
        state.paretoSearch = pSearch.value || "";
        renderParetoView();
      });
    }
    var pCap = document.getElementById("pareto-cpc-cap");
    if (pCap) {
      pCap.addEventListener("input", function () {
        state.paretoMaxCpc = Number(pCap.value) || 5000;
        renderParetoView();
      });
    }

    var ciSearch = document.getElementById("ci-search");
    if (ciSearch) {
      ciSearch.addEventListener("input", function () {
        state.ciSearch = ciSearch.value || "";
        renderCiTiebreakView();
      });
    }
    var ciZ = document.getElementById("ci-z-slider");
    if (ciZ) {
      ciZ.addEventListener("input", function () {
        state.ciZ = Number(ciZ.value) || 1.96;
        renderCiTiebreakView();
      });
    }

    var phSearch = document.getElementById("ph-search");
    if (phSearch) {
      phSearch.addEventListener("input", function () {
        state.phSearch = phSearch.value || "";
        renderPlaceholderView();
      });
    }
    var phDecl = document.getElementById("ph-decl-slider");
    if (phDecl) {
      phDecl.addEventListener("input", function () {
        state.phDeclareCount = Number(phDecl.value) || 0;
        renderPlaceholderView();
      });
    }

    var h3Search = document.getElementById("h3-search");
    if (h3Search) {
      h3Search.addEventListener("input", function () {
        state.h3Search = h3Search.value || "";
        renderH3TelemetryView();
      });
    }
    var h3Tol = document.getElementById("h3-tol-slider");
    if (h3Tol) {
      h3Tol.addEventListener("input", function () {
        state.h3TolPct = Number(h3Tol.value) || 15;
        renderH3TelemetryView();
      });
    }

    renderParetoView();
    renderCiTiebreakView();
    renderPlaceholderView();
    renderH3TelemetryView();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
