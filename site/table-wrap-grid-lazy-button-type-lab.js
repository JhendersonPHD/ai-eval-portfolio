/* table-wrap-grid-lazy-button-type-lab.js -- PF-60 / W125-2 zero-CDN controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.TABLE_WRAP_GRID_LAZY_BUTTON_TYPE_DATA;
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
    activeTab: "table-scroll-wrap-lab",
    w199Filter: "all",
    w199Search: "",
    w199MinCols: 6,
    w339Filter: "all",
    w339Search: "",
    w339Rowspan: 2,
    w200Filter: "all",
    w200Search: "",
    w200BudgetKb: 200,
    w201Filter: "all",
    w201Search: "",
    w201FixCount: 0
  };

  var exportRows = {
    "table-scroll-wrap-lab": [],
    "table-grid-semantics-lab": [],
    "img-lazy-policy-lab": [],
    "button-type-audit-lab": []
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
    var card = el("div", "twg-kpi");
    card.appendChild(el("span", "twg-kpi-val" + (toneClass ? " " + toneClass : ""), value));
    card.appendChild(el("span", "twg-kpi-label", label));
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
      var card = el("article", "twg-cli-card");
      var top = el("div", "twg-cli-top");
      top.appendChild(el("span", "twg-cli-name", cli.dir + "/" + cli.name));
      top.appendChild(el("span", "twg-cli-size", cli.wave + " \u00b7 " + cli.lines + "L / " + cli.bytes.toLocaleString() + "B"));
      card.appendChild(top);
      card.appendChild(el("span", "twg-cli-prov", cli.provenance));
      card.appendChild(el("p", "twg-cli-role", cli.role));
      card.appendChild(el("pre", "twg-cli-cmd", cli.cmd));
      var btn = el("button", "twg-copy-btn", "Copy CLI");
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
        td.className = "twg-mono";
        td.textContent = String(val);
      } else {
        td.textContent = String(val);
      }
      tr.appendChild(td);
    });
    tbody.appendChild(tr);
  }

  /* =========================================================================
     VIEW 01: Wide-Table Overflow Wrapper Audit (W199)
     ========================================================================= */
  function renderW199View() {
    var W = DATA.w199;
    var mc = state.w199MinCols;
    var active = W.min_cols_sweep.filter(function (row) {
      return row.min_cols === mc;
    })[0] || W.min_cols_sweep[2];

    var outEl = document.getElementById("w199-cols-val");
    if (outEl) {
      outEl.textContent = "min_cols=" + mc + " (" + active.wide + " wide, " + active.w1 + " W1, " + active.a1 + " A1)";
    }
    var badge = document.getElementById("w199-status-badge");
    if (badge) {
      badge.textContent = "MIN-COLS " + mc + ": " + active.w1 + " W1 \u00b7 " + active.a1 + " A1";
      badge.className = "twg-badge " + (active.w1 > 0 ? "twg-badge-warn" : "twg-badge-ok");
    }

    var kpiHost = document.getElementById("w199-kpis");
    clearNode(kpiHost);
    kpiHost.appendChild(makeKpi(active.wrapped + " / " + active.wide, "Wrapped wide tables at --min-cols " + mc, active.w1 === 0 ? "twg-kpi-val-ok" : "twg-kpi-val-am"));
    kpiHost.appendChild(makeKpi(String(active.w1), "W1 unwrapped wide-table errors", active.w1 === 0 ? "twg-kpi-val-ok" : "twg-kpi-val-rd"));
    kpiHost.appendChild(makeKpi(String(active.a1), "A1 wrappers missing tabindex (WCAG 2.1.1)", active.a1 > 0 ? "twg-kpi-val-am" : "twg-kpi-val-ok"));
    kpiHost.appendChild(makeKpi("19 Classes / 33 Pages", "Committed report: 372 tables, 0 A2", "twg-kpi-val-cy"));

    // SVG 01: Wrapper Classes Horizontal Bar Chart
    var s1 = document.getElementById("w199-classes-svg");
    clearNode(s1);
    var w = 560;
    var h = 290;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-twg-w199-classes",
      "W199 CSS scroll-wrapper classes ranked by A1 tabindex advisories",
      "Horizontal bar chart of the 12 grouped CSS scroll-wrapper classes accounting for all 68 wide-table A1 keyboard-focusability advisories."
    );
    var left = 148;
    var right = 500;
    var maxCount = 24;
    W.wrapper_classes.forEach(function (item, idx) {
      var y = 18 + idx * 21;
      var barW = Math.max(4, Math.round((item.count / maxCount) * (right - left)));
      var col = item.cls === "tw" ? COLORS.am : (idx < 8 ? COLORS.cy : COLORS.pu);
      svg.appendChild(svgEl("text", { x: left - 8, y: y + 12, fill: COLORS.fg2, "font-size": 10, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, shortLabel("." + item.cls, 20)));
      svg.appendChild(svgEl("rect", { x: left, y: y + 2, width: right - left, height: 13, fill: COLORS.panel2, rx: 3 }));
      svg.appendChild(svgEl("rect", { x: left, y: y + 2, width: barW, height: 13, fill: col, rx: 3 }));
      svg.appendChild(svgEl("text", { x: left + barW + 6, y: y + 12, fill: COLORS.fg, "font-size": 10, "font-family": "ui-monospace, monospace" }, item.count + " (" + item.pages + "p)"));
    });
    svg.appendChild(svgEl("text", { x: left, y: h - 6, fill: COLORS.fg3, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "All 68 wide tables wrapped (0 W1) \u00b7 add tabindex=\"0\" to clear 68 A1"));
    s1.appendChild(svg);

    // SVG 02: Live --min-cols Sweep Curve (4..10)
    var s2 = document.getElementById("w199-laws-svg");
    clearNode(s2);
    var svg2 = makeSvgRoot(
      w,
      h,
      "svg-twg-w199-laws",
      "W199 wide-table sensitivity across min-cols 4 through 10",
      "Grouped vertical bars comparing wrapped tables (A1) and unwrapped tables (W1) across live corpus min-cols cutoffs from 4 to 10."
    );
    var gx0 = 56;
    var gx1 = 532;
    var gy0 = 28;
    var gy1 = 230;
    var maxY = 300;
    [0, 100, 200, 300].forEach(function (v) {
      var yy = gy1 - (v / maxY) * (gy1 - gy0);
      svg2.appendChild(svgEl("line", { x1: gx0, y1: yy, x2: gx1, y2: yy, stroke: COLORS.grid, "stroke-width": 1 }));
      svg2.appendChild(svgEl("text", { x: gx0 - 8, y: yy + 4, fill: COLORS.fg3, "font-size": 10, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, v));
    });
    var stepX = (gx1 - gx0) / W.min_cols_sweep.length;
    W.min_cols_sweep.forEach(function (row, idx) {
      var cx = gx0 + idx * stepX + stepX * 0.5;
      var isSel = row.min_cols === mc;
      if (isSel) {
        svg2.appendChild(svgEl("rect", { x: gx0 + idx * stepX + 4, y: gy0 - 6, width: stepX - 8, height: gy1 - gy0 + 12, fill: "rgba(62, 224, 168, 0.12)", stroke: COLORS.em, "stroke-width": 1.2, rx: 5 }));
      }
      var hWrap = (row.wrapped / maxY) * (gy1 - gy0);
      var hW1 = (row.w1 / maxY) * (gy1 - gy0);
      svg2.appendChild(svgEl("rect", { x: cx - 18, y: gy1 - hWrap, width: 16, height: Math.max(2, hWrap), fill: COLORS.cy, rx: 2 }));
      if (row.w1 > 0) {
        svg2.appendChild(svgEl("rect", { x: cx + 2, y: gy1 - hW1, width: 16, height: Math.max(2, hW1), fill: COLORS.rd, rx: 2 }));
      }
      svg2.appendChild(svgEl("text", { x: cx, y: gy1 + 16, fill: isSel ? COLORS.em : COLORS.fg2, "font-size": 10.5, "font-weight": isSel ? "700" : "400", "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, "c=" + row.min_cols));
      svg2.appendChild(svgEl("text", { x: cx, y: gy1 - Math.max(hWrap, hW1) - 6, fill: COLORS.fg, "font-size": 9.5, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, row.w1 > 0 ? row.w1 + " W1" : row.a1 + " A1"));
    });
    // Legend
    svg2.appendChild(svgEl("rect", { x: gx0, y: 260, width: 10, height: 10, fill: COLORS.cy, rx: 2 }));
    svg2.appendChild(svgEl("text", { x: gx0 + 15, y: 269, fill: COLORS.fg2, "font-size": 10, "font-family": "ui-monospace, monospace" }, "Wrapped (A1 tabindex)"));
    svg2.appendChild(svgEl("rect", { x: gx0 + 170, y: 260, width: 10, height: 10, fill: COLORS.rd, rx: 2 }));
    svg2.appendChild(svgEl("text", { x: gx0 + 185, y: 269, fill: COLORS.fg2, "font-size": 10, "font-family": "ui-monospace, monospace" }, "Unwrapped W1 error"));
    svg2.appendChild(svgEl("text", { x: gx1, y: 269, fill: COLORS.em, "font-size": 10, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, "Selected: --min-cols " + mc));
    s2.appendChild(svg2);

    // Table Rows
    var allRows = [];
    W.top_pages.forEach(function (p) {
      allRows.push({
        group: "pages",
        provenance: "W199 Report",
        name: p.page,
        verdict: "A1 advisory (0 W1)",
        metric: p.a1 + " tables \u00b7 ." + p.cls,
        detail: "Lines " + p.lines + ": scroll wrapper carries CSS overflow-x:auto but omits tabindex=\"0\" (WCAG 2.1.1)."
      });
    });
    W.wrapper_classes.forEach(function (c) {
      allRows.push({
        group: "classes",
        provenance: "W199 CSS",
        name: "." + c.cls,
        verdict: "CSS scroll verified",
        metric: c.count + " tables / " + c.pages + " pages",
        detail: c.note
      });
    });
    W.synthetic_probes.forEach(function (pr) {
      allRows.push({
        group: "probes",
        provenance: pr.law === "PF-60" ? "PF-60 Dogfood" : "Synthetic Probe",
        name: pr.law + " " + pr.name,
        verdict: pr.severity,
        metric: pr.metric,
        detail: pr.detail
      });
    });

    var filtered = allRows.filter(function (r) {
      if (state.w199Filter !== "all" && r.group !== state.w199Filter) {
        return false;
      }
      return matchesQuery([r.provenance, r.name, r.verdict, r.metric, r.detail], state.w199Search);
    });
    exportRows["table-scroll-wrap-lab"] = filtered;

    var tbody = document.getElementById("w199-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "twg-empty", "No W199 table-wrap rows match the active filter and search query.");
      td.setAttribute("colspan", "5");
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    filtered.forEach(function (r) {
      var tone = r.verdict.indexOf("error") !== -1 ? "twg-tone-err" :
        (r.verdict.indexOf("pass") !== -1 || r.verdict.indexOf("verified") !== -1 ? "twg-tone-ok" : "twg-tone-warn");
      appendTableRow(tbody, [r.provenance, r.name, r.verdict, r.metric, r.detail], 2, tone);
    });
  }

  /* =========================================================================
     VIEW 02: Rowspan-Aware <th> Grid-Semantics Matrix (W339)
     ========================================================================= */
  function renderW339View() {
    var G = DATA.w339;
    var rs = state.w339Rowspan;
    var nrows = 4;
    var startRow = 1; // 0-indexed row 2
    var overrun = startRow + rs > nrows;
    var effectiveRs = Math.min(rs, nrows - startRow);

    var outEl = document.getElementById("w339-rowspan-val");
    if (outEl) {
      outEl.textContent = overrun
        ? "rowspan=" + rs + " (G3 OVERRUN: clamped to " + effectiveRs + " rows)"
        : "rowspan=" + rs + " (valid, spans rows 2.." + (startRow + rs) + ")";
    }
    var badge = document.getElementById("w339-status-badge");
    if (badge) {
      badge.textContent = overrun
        ? "SIM ROWSPAN=" + rs + ": G3 ROWSPAN_OVERRUN (RC=1)"
        : "SIM ROWSPAN=" + rs + ": VALID 4x4 GRID (RC=0)";
      badge.className = "twg-badge " + (overrun ? "twg-badge-warn" : "twg-badge-ok");
    }

    var kpiHost = document.getElementById("w339-kpis");
    clearNode(kpiHost);
    kpiHost.appendChild(makeKpi("0 Findings", "G1-G4 clean across 143 live pages", "twg-kpi-val-ok"));
    kpiHost.appendChild(makeKpi("390 Tables", "211 data tables \u00b7 1,807 th / 5,357 td", "twg-kpi-val-cy"));
    kpiHost.appendChild(makeKpi("168 A3 / 10 A4", "JS-hydrated headers & H63 corners", "twg-kpi-val-pu"));
    kpiHost.appendChild(makeKpi(overrun ? "G3 Overrun" : "Fits 4x4", "Synthetic probe: row 2 + rs=" + rs + " vs 4", overrun ? "twg-kpi-val-rd" : "twg-kpi-val-ok"));

    // SVG 03: Interactive 4x4 WHATWG Grid Placement Simulator
    var s1 = document.getElementById("w339-grid-svg");
    clearNode(s1);
    var w = 560;
    var h = 290;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-twg-w339-grid",
      "Interactive WHATWG 4x4 rowspan placement and G3 overrun diagram",
      "Visualizes how a rowspan attribute starting in row 2 column 0 occupies vertical slots, shifts subsequent cells right, and triggers G3 clamping past row 4."
    );
    var gx = 72;
    var gy = 34;
    var cellW = 104;
    var cellH = 44;
    var colNames = ["Col 0 (th)", "Col 1 (th)", "Col 2 (th)", "Col 3 (th)"];

    colNames.forEach(function (lbl, c) {
      var x = gx + c * cellW;
      svg.appendChild(svgEl("rect", { x: x, y: gy, width: cellW - 4, height: cellH - 4, fill: COLORS.panel2, stroke: COLORS.cy, "stroke-width": 1.3, rx: 5 }));
      svg.appendChild(svgEl("text", { x: x + (cellW - 4) / 2, y: gy + 24, fill: COLORS.cy, "font-size": 10.5, "font-weight": "700", "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, lbl));
    });

    for (var r = 1; r < nrows; r += 1) {
      svg.appendChild(svgEl("text", { x: gx - 10, y: gy + r * cellH + 24, fill: COLORS.fg3, "font-size": 10, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, "Row " + (r + 1)));
      for (var c = 0; c < 4; c += 1) {
        if (c === 0 && r >= startRow && r < startRow + effectiveRs) {
          continue; // Drawn as merged span box
        }
        var shifted = c > 0 && r > startRow && r < startRow + effectiveRs;
        var x = gx + c * cellW;
        var y = gy + r * cellH;
        svg.appendChild(svgEl("rect", {
          x: x,
          y: y,
          width: cellW - 4,
          height: cellH - 4,
          fill: shifted ? "rgba(183, 148, 255, 0.16)" : COLORS.panel,
          stroke: shifted ? COLORS.pu : COLORS.grid,
          "stroke-width": 1.1,
          rx: 5
        }));
        svg.appendChild(svgEl("text", {
          x: x + (cellW - 4) / 2,
          y: y + 23,
          fill: shifted ? COLORS.pu : COLORS.fg2,
          "font-size": 9.5,
          "text-anchor": "middle",
          "font-family": "ui-monospace, monospace"
        }, shifted ? "shifted td(" + (r + 1) + "," + c + ")" : "td(" + (r + 1) + "," + c + ")"));
      }
    }

    // Merged rowspan box in col 0
    var spanH = effectiveRs * cellH - 4;
    svg.appendChild(svgEl("rect", {
      x: gx,
      y: gy + startRow * cellH,
      width: cellW - 4,
      height: spanH,
      fill: overrun ? "rgba(255, 133, 147, 0.18)" : "rgba(62, 224, 168, 0.18)",
      stroke: overrun ? COLORS.rd : COLORS.em,
      "stroke-width": 2,
      rx: 6
    }));
    svg.appendChild(svgEl("text", {
      x: gx + (cellW - 4) / 2,
      y: gy + startRow * cellH + spanH / 2 - 3,
      fill: overrun ? COLORS.rd : COLORS.em,
      "font-size": 10.5,
      "font-weight": "700",
      "text-anchor": "middle",
      "font-family": "ui-monospace, monospace"
    }, "rowspan=" + rs));
    svg.appendChild(svgEl("text", {
      x: gx + (cellW - 4) / 2,
      y: gy + startRow * cellH + spanH / 2 + 12,
      fill: COLORS.fg2,
      "font-size": 9,
      "text-anchor": "middle",
      "font-family": "ui-monospace, monospace"
    }, overrun ? "clamped -> " + effectiveRs : "scope=rowgroup"));

    // Overrun ghost box below row 4
    var clampY = gy + nrows * cellH + 4;
    svg.appendChild(svgEl("line", { x1: gx - 8, y1: clampY - 2, x2: gx + 4 * cellW, y2: clampY - 2, stroke: overrun ? COLORS.rd : COLORS.grid, "stroke-width": 1.2, "stroke-dasharray": "5 4" }));
    if (overrun) {
      var extraRows = startRow + rs - nrows;
      svg.appendChild(svgEl("rect", { x: gx, y: clampY + 4, width: cellW - 4, height: 30, fill: "rgba(255, 133, 147, 0.12)", stroke: COLORS.rd, "stroke-dasharray": "4 3", rx: 5 }));
      svg.appendChild(svgEl("text", { x: gx + (cellW - 4) / 2, y: clampY + 23, fill: COLORS.rd, "font-size": 9.5, "font-weight": "700", "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, "+" + extraRows + " clamped (G3)"));
    }
    svg.appendChild(svgEl("text", { x: gx + 114, y: clampY + 23, fill: overrun ? COLORS.rd : COLORS.em, "font-size": 10, "font-family": "ui-monospace, monospace" }, overrun ? "G3: r+rs=" + (startRow + rs) + " > nrows=4 (merge silently lost)" : "All 4 <th scope=col> bind >=1 <td> (G1-G4 clean)"));
    svg.appendChild(svgEl("text", { x: gx, y: h - 10, fill: COLORS.fg3, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "WHATWG table algorithm: occupied cells skip right; >50 clamps -> G2"));
    s1.appendChild(svg);

    // SVG 04: Top <th>-Dense Pages Bar Chart
    var s2 = document.getElementById("w339-laws-svg");
    clearNode(s2);
    var svg2 = makeSvgRoot(
      w,
      h,
      "svg-twg-w339-laws",
      "W339 top th-dense pages across 390 live portfolio tables",
      "Horizontal bar chart showing the 10 pages with the highest th cell counts across the 143-page corpus, all passing G1-G4 with zero errors."
    );
    var l2 = 210;
    var r2 = 496;
    var maxTh = 56;
    G.top_th_pages.forEach(function (p, idx) {
      var y = 18 + idx * 24;
      var bw = Math.max(6, Math.round((p.th / maxTh) * (r2 - l2)));
      svg2.appendChild(svgEl("text", { x: l2 - 8, y: y + 13, fill: COLORS.fg2, "font-size": 9.5, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, shortLabel(p.page, 28)));
      svg2.appendChild(svgEl("rect", { x: l2, y: y + 2, width: r2 - l2, height: 14, fill: COLORS.panel2, rx: 3 }));
      svg2.appendChild(svgEl("rect", { x: l2, y: y + 2, width: bw, height: 14, fill: idx < 6 ? COLORS.em : COLORS.cy, rx: 3 }));
      svg2.appendChild(svgEl("text", { x: l2 + bw + 6, y: y + 13, fill: COLORS.fg, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, p.th + " th / " + p.tables + "t"));
    });
    svg2.appendChild(svgEl("text", { x: 16, y: h - 8, fill: COLORS.fg3, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "Live G1=0 G2=0 G3=0 G4=0 \u00b7 A1=0 A2=0 A3=168 A4=10 (H63 corner th)"));
    s2.appendChild(svg2);

    // Table Rows
    var allRows = [];
    G.laws.forEach(function (l) {
      allRows.push({
        group: "laws",
        provenance: "W339 Law",
        name: l.code + " " + l.name,
        verdict: l.kind === "error" ? (l.live_count === 0 ? "error law (0 live)" : "error (" + l.live_count + ")") : "advisory (" + l.live_count + " live)",
        metric: l.live_count + " live hits",
        detail: l.rule
      });
    });
    G.a4_live_hits.forEach(function (a) {
      allRows.push({
        group: "a4",
        provenance: "W339 Live A4",
        name: a.page + " (table #" + a.table + ")",
        verdict: "A4 H63 corner th",
        metric: "line " + a.line,
        detail: a.detail
      });
    });
    G.top_th_pages.forEach(function (p) {
      allRows.push({
        group: "pages",
        provenance: "W339 Live Page",
        name: p.page,
        verdict: "clean (0 G1-G4)",
        metric: p.tables + "t / " + p.th + " th / " + p.td + " td",
        detail: "Every <th> cell passes WHATWG 2D binding and span legality checks."
      });
    });
    G.synthetic_probes.forEach(function (pr) {
      allRows.push({
        group: "probes",
        provenance: "Synthetic Probe",
        name: pr.code + " " + pr.name,
        verdict: "contract probe",
        metric: pr.code + " rc=1",
        detail: pr.detail
      });
    });

    var filtered = allRows.filter(function (r) {
      if (state.w339Filter !== "all" && r.group !== state.w339Filter) {
        return false;
      }
      return matchesQuery([r.provenance, r.name, r.verdict, r.metric, r.detail], state.w339Search);
    });
    exportRows["table-grid-semantics-lab"] = filtered;

    var tbody = document.getElementById("w339-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "twg-empty", "No W339 grid-semantics rows match the active filter and search query.");
      td.setAttribute("colspan", "5");
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    filtered.forEach(function (r) {
      var tone = r.verdict.indexOf("clean") === 0 || r.verdict.indexOf("0 live") !== -1 ? "twg-tone-ok" :
        (r.verdict.indexOf("probe") !== -1 ? "twg-tone-info" : "twg-tone-warn");
      appendTableRow(tbody, [r.provenance, r.name, r.verdict, r.metric, r.detail], 2, tone);
    });
  }

  /* =========================================================================
     VIEW 03: Below-Fold Eager-Image Byte-Debt Inspector (W200)
     ========================================================================= */
  function renderW200View() {
    var I = DATA.w200;
    var budgetKb = state.w200BudgetKb;
    var debtKb = I.report_meta.eager_debt_kb;
    var headroom = budgetKb - debtKb;
    var breachesE1 = debtKb > budgetKb;

    var outEl = document.getElementById("w200-budget-val");
    if (outEl) {
      outEl.textContent = budgetKb + " KB (" + (breachesE1 ? "E1 BREACH by " + Math.abs(headroom).toFixed(1) + " KB" : "PASS: " + headroom.toFixed(1) + " KB headroom") + ")";
    }
    var badge = document.getElementById("w200-status-badge");
    if (badge) {
      badge.textContent = breachesE1
        ? "BUDGET " + budgetKb + " KB: E1 BREACH (+ " + Math.abs(headroom).toFixed(1) + " KB OVER)"
        : "BUDGET " + budgetKb + " KB: PASS (+" + headroom.toFixed(1) + " KB HEADROOM)";
      badge.className = "twg-badge " + (breachesE1 ? "twg-badge-warn" : "twg-badge-ok");
    }

    var kpiHost = document.getElementById("w200-kpis");
    clearNode(kpiHost);
    kpiHost.appendChild(makeKpi("138.6 KB", "Total corpus below-fold eager debt (141,972 B)", breachesE1 ? "twg-kpi-val-rd" : "twg-kpi-val-ok"));
    kpiHost.appendChild(makeKpi("4 / 109 Imgs", "All 4 debt imgs on videos.html (0 A1/A3)", "twg-kpi-val-cy"));
    kpiHost.appendChild(makeKpi("61.3 KB (2 A2)", "Recoverable from 2 far-below-fold posters", "twg-kpi-val-am"));
    kpiHost.appendChild(makeKpi(breachesE1 ? "E1 FAIL" : "14/15 Clean", "Pages at 0 KB debt + PF-60 OG 1200x630", breachesE1 ? "twg-kpi-val-rd" : "twg-kpi-val-ok"));

    // SVG 05: videos.html Eager Image Waterfall vs --max-eager-kb Budget
    var s1 = document.getElementById("w200-waterfall-svg");
    clearNode(s1);
    var w = 560;
    var h = 290;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-twg-w200-waterfall",
      "W200 videos.html eager image byte-debt waterfall against budget",
      "Horizontal bar chart of the 3 above-fold hero posters and 4 below-fold eager debt posters on videos.html alongside the cumulative 138.6 KB debt bar and interactive max-eager-kb budget line."
    );
    var lx = 196;
    var rx = 516;
    var maxScale = 260;
    I.videos_imgs.forEach(function (img, idx) {
      var y = 18 + idx * 27;
      var bw = Math.max(4, Math.round((img.kb / maxScale) * (rx - lx)));
      var fill = img.zone === "above-fold" ? COLORS.cy : (img.law === "A2" ? COLORS.am : COLORS.pu);
      svg.appendChild(svgEl("text", { x: lx - 8, y: y + 13, fill: COLORS.fg2, "font-size": 9.5, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, "#" + img.ordinal + " " + shortLabel(img.src.split("/").pop(), 22)));
      svg.appendChild(svgEl("rect", { x: lx, y: y + 2, width: rx - lx, height: 15, fill: COLORS.panel2, rx: 3 }));
      svg.appendChild(svgEl("rect", { x: lx, y: y + 2, width: bw, height: 15, fill: fill, rx: 3 }));
      svg.appendChild(svgEl("text", { x: lx + bw + 6, y: y + 13, fill: COLORS.fg, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, img.kb.toFixed(1) + " KB (" + img.law + ")"));
    });

    // Cumulative below-fold debt bar
    var cy = 220;
    var cumW = Math.round((debtKb / maxScale) * (rx - lx));
    svg.appendChild(svgEl("text", { x: lx - 8, y: cy + 14, fill: COLORS.fg, "font-size": 10, "font-weight": "700", "text-anchor": "end", "font-family": "ui-monospace, monospace" }, "SUM BELOW-FOLD"));
    svg.appendChild(svgEl("rect", { x: lx, y: cy + 1, width: rx - lx, height: 18, fill: COLORS.panel2, rx: 4 }));
    svg.appendChild(svgEl("rect", { x: lx, y: cy + 1, width: cumW, height: 18, fill: breachesE1 ? COLORS.rd : COLORS.em, rx: 4 }));
    svg.appendChild(svgEl("text", { x: lx + cumW + 6, y: cy + 14, fill: breachesE1 ? COLORS.rd : COLORS.em, "font-size": 10, "font-weight": "700", "font-family": "ui-monospace, monospace" }, debtKb.toFixed(1) + " KB"));

    // Interactive budget line
    var bx = lx + Math.round((budgetKb / maxScale) * (rx - lx));
    svg.appendChild(svgEl("line", { x1: bx, y1: 14, x2: bx, y2: 248, stroke: breachesE1 ? COLORS.rd : COLORS.am, "stroke-width": 2, "stroke-dasharray": "5 3" }));
    svg.appendChild(svgEl("text", { x: Math.min(bx, rx - 40), y: 266, fill: breachesE1 ? COLORS.rd : COLORS.am, "font-size": 10, "font-weight": "700", "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, "Budget " + budgetKb + " KB"));
    svg.appendChild(svgEl("text", { x: 16, y: 282, fill: COLORS.fg3, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "Cyan: fold<3 hero \u00b7 Purple: below-fold \u00b7 Amber: A2 far-below-fold"));
    s1.appendChild(svg);

    // SVG 06: Corpus Image Lazy-Loading Compliance across Top Pages
    var s2 = document.getElementById("w200-pages-svg");
    clearNode(s2);
    var svg2 = makeSvgRoot(
      w,
      h,
      "svg-twg-w200-pages",
      "W200 corpus image lazy-loading compliance across image-bearing pages",
      "Stacked horizontal bar chart comparing lazy vs eager img counts across the top 10 image-bearing portfolio pages."
    );
    var pLx = 216;
    var pRx = 500;
    var maxImgs = 50;
    I.img_pages.slice(0, 10).forEach(function (pg, idx) {
      var y = 18 + idx * 24;
      var totalW = Math.max(6, Math.round((pg.imgs / maxImgs) * (pRx - pLx)));
      var lazyW = Math.round((pg.lazy / maxImgs) * (pRx - pLx));
      var debtW = Math.round((pg.debt_imgs / maxImgs) * (pRx - pLx));
      var heroEagerW = Math.max(0, totalW - lazyW - debtW);
      svg2.appendChild(svgEl("text", { x: pLx - 8, y: y + 13, fill: COLORS.fg2, "font-size": 9.5, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, shortLabel(pg.page, 28)));
      svg2.appendChild(svgEl("rect", { x: pLx, y: y + 2, width: pRx - pLx, height: 14, fill: COLORS.panel2, rx: 3 }));
      if (lazyW > 0) {
        svg2.appendChild(svgEl("rect", { x: pLx, y: y + 2, width: lazyW, height: 14, fill: COLORS.em, rx: 2 }));
      }
      if (heroEagerW > 0) {
        svg2.appendChild(svgEl("rect", { x: pLx + lazyW, y: y + 2, width: heroEagerW, height: 14, fill: COLORS.cy, rx: 2 }));
      }
      if (debtW > 0) {
        svg2.appendChild(svgEl("rect", { x: pLx + lazyW + heroEagerW, y: y + 2, width: debtW, height: 14, fill: COLORS.am, rx: 2 }));
      }
      svg2.appendChild(svgEl("text", { x: pLx + totalW + 6, y: y + 13, fill: COLORS.fg, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, pg.lazy + "/" + pg.imgs + " lazy"));
    });
    svg2.appendChild(svgEl("text", { x: 16, y: h - 8, fill: COLORS.fg3, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "Green: loading=lazy \u00b7 Cyan: hero eager \u00b7 Amber: below-fold debt (4 on videos.html)"));
    s2.appendChild(svg2);

    // Table Rows
    var allRows = [];
    I.videos_imgs.forEach(function (img) {
      allRows.push({
        group: "videos",
        provenance: "W200 videos.html",
        name: img.src,
        verdict: img.law === "A2" ? "A2 far-below-fold" : (img.zone === "below-fold" ? "below-fold debt" : "above-fold hero"),
        metric: img.bytes.toLocaleString() + " B (" + img.kb.toFixed(1) + " KB)",
        detail: "Ordinal #" + img.ordinal + ", line " + img.line + ", width/height reserved (box_ok=true). " + (img.zone === "above-fold" ? "Exempt (ordinal < 3)." : "Add loading=\"lazy\" to recover " + img.kb.toFixed(1) + " KB.")
      });
    });
    I.img_pages.forEach(function (pg) {
      allRows.push({
        group: "pages",
        provenance: "W200 Corpus Page",
        name: pg.page,
        verdict: pg.debt_bytes === 0 ? "clean (0 KB debt)" : (breachesE1 ? "E1 breach at " + budgetKb + " KB" : "within budget (2 A2)"),
        metric: pg.lazy + "/" + pg.imgs + " lazy \u00b7 " + (pg.debt_bytes / 1024).toFixed(1) + " KB",
        detail: pg.debt_bytes === 0 ? "Zero eager below-fold image byte debt." : pg.debt_imgs + " eager below-fold images (" + pg.debt_bytes.toLocaleString() + " B) on critical path."
      });
    });
    I.synthetic_probes.forEach(function (pr) {
      allRows.push({
        group: "probes",
        provenance: "Synthetic Probe",
        name: pr.law + " " + pr.name,
        verdict: pr.law.indexOf("E") === 0 ? "error probe" : "advisory probe",
        metric: pr.law,
        detail: pr.detail
      });
    });

    var filtered = allRows.filter(function (r) {
      if (state.w200Filter !== "all" && r.group !== state.w200Filter) {
        return false;
      }
      return matchesQuery([r.provenance, r.name, r.verdict, r.metric, r.detail], state.w200Search);
    });
    exportRows["img-lazy-policy-lab"] = filtered;

    var tbody = document.getElementById("w200-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "twg-empty", "No W200 lazy-image rows match the active filter and search query.");
      td.setAttribute("colspan", "5");
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    filtered.forEach(function (r) {
      var tone = r.verdict.indexOf("clean") === 0 || r.verdict.indexOf("hero") !== -1 ? "twg-tone-ok" :
        (r.verdict.indexOf("E1") === 0 || r.verdict.indexOf("error") === 0 ? "twg-tone-err" : "twg-tone-warn");
      appendTableRow(tbody, [r.provenance, r.name, r.verdict, r.metric, r.detail], 2, tone);
    });
  }

  /* =========================================================================
     VIEW 04: Explicit <button type> Implicit-Submit Auditor (W201)
     ========================================================================= */
  function renderW201View() {
    var B = DATA.w201;
    var fixCount = state.w201FixCount;
    var totalButtons = B.report_meta.buttons_total_report;
    var remainingB1 = Math.max(0, B.report_meta.b1_errors - fixCount);
    var typedCount = totalButtons - remainingB1;
    var pct = ((typedCount / totalButtons) * 100).toFixed(2);
    var simRc = remainingB1 === 0 ? 0 : 1;

    var outEl = document.getElementById("w201-fix-val");
    if (outEl) {
      outEl.textContent = fixCount + "/38 fixed (" + pct + "% typed, rc=" + simRc + ")";
    }
    var badge = document.getElementById("w201-status-badge");
    if (badge) {
      badge.textContent = "SIM FIX " + fixCount + "/38: " + remainingB1 + " B1 REMAINING (RC=" + simRc + ")";
      badge.className = "twg-badge " + (remainingB1 === 0 ? "twg-badge-ok" : "twg-badge-pu");
    }

    var kpiHost = document.getElementById("w201-kpis");
    clearNode(kpiHost);
    kpiHost.appendChild(makeKpi(pct + "%", typedCount.toLocaleString() + " / " + totalButtons.toLocaleString() + " explicit typed", remainingB1 === 0 ? "twg-kpi-val-ok" : "twg-kpi-val-cy"));
    kpiHost.appendChild(makeKpi(remainingB1 + " B1 / " + remainingB1 + " A1", "Remaining implicit-submit hits (rc=" + simRc + ")", remainingB1 === 0 ? "twg-kpi-val-ok" : "twg-kpi-val-am"));
    kpiHost.appendChild(makeKpi("0 B2 / 0 A2 / 0 A3", "Zero invalid tokens, ghost forms, or dupes", "twg-kpi-val-ok"));
    kpiHost.appendChild(makeKpi("2 In-Form", "100% of in-form buttons explicitly typed", "twg-kpi-val-pu"));

    // Simulate clearing findings in ranked page order
    var budget = fixCount;
    var simPages = B.pages_ranked.map(function (pg) {
      var fixedHere = Math.min(pg.b1, budget);
      budget -= fixedHere;
      return {
        page: pg.page,
        b1: pg.b1,
        remaining: pg.b1 - fixedHere,
        fixedHere: fixedHere,
        buttons: pg.buttons,
        lines: pg.lines,
        tier: pg.tier
      };
    });

    // SVG 07: Ranked Bar Chart of B1 Findings by Page
    var s1 = document.getElementById("w201-pages-svg");
    clearNode(s1);
    var w = 560;
    var h = 290;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-twg-w201-pages",
      "W201 implicit-submit B1 findings ranked by page with simulated remediation",
      "Horizontal bar chart of the top pages carrying B1 untyped buttons plus the remaining single-hit tail, showing live cleared vs remaining counts as the remediation slider moves."
    );
    var lx = 212;
    var rx = 498;
    var topSlice = simPages.slice(0, 8);
    var tailRemaining = simPages.slice(8).reduce(function (acc, r) { return acc + r.remaining; }, 0);
    var tailTotal = simPages.slice(8).reduce(function (acc, r) { return acc + r.b1; }, 0);
    var chartItems = topSlice.map(function (r) {
      return { label: r.page, total: r.b1, rem: r.remaining, maxScale: 6 };
    });

    chartItems.forEach(function (item, idx) {
      var y = 18 + idx * 25;
      var totalW = Math.max(12, Math.round((item.total / 6) * (rx - lx)));
      var remW = Math.round((item.rem / 6) * (rx - lx));
      svg.appendChild(svgEl("text", { x: lx - 8, y: y + 13, fill: COLORS.fg2, "font-size": 9.5, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, shortLabel(item.label, 28)));
      svg.appendChild(svgEl("rect", { x: lx, y: y + 2, width: rx - lx, height: 14, fill: COLORS.panel2, rx: 3 }));
      svg.appendChild(svgEl("rect", { x: lx, y: y + 2, width: totalW, height: 14, fill: COLORS.em, opacity: "0.35", rx: 3 }));
      if (remW > 0) {
        svg.appendChild(svgEl("rect", { x: lx, y: y + 2, width: remW, height: 14, fill: item.total > 1 ? COLORS.rd : COLORS.am, rx: 3 }));
      }
      svg.appendChild(svgEl("text", { x: lx + totalW + 6, y: y + 13, fill: item.rem === 0 ? COLORS.em : COLORS.fg, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, item.rem === 0 ? "FIXED (" + item.total + ")" : item.rem + "/" + item.total + " B1"));
    });

    // Tail summary bar (21 remaining single-hit pages)
    var ty = 226;
    var tailTotalW = rx - lx;
    var tailRemW = Math.round((tailRemaining / tailTotal) * tailTotalW);
    svg.appendChild(svgEl("text", { x: lx - 8, y: ty + 14, fill: COLORS.fg, "font-size": 9.5, "font-weight": "700", "text-anchor": "end", "font-family": "ui-monospace, monospace" }, "21 single-hit pages"));
    svg.appendChild(svgEl("rect", { x: lx, y: ty + 2, width: tailTotalW, height: 16, fill: COLORS.em, opacity: "0.28", rx: 3 }));
    if (tailRemW > 0) {
      svg.appendChild(svgEl("rect", { x: lx, y: ty + 2, width: tailRemW, height: 16, fill: COLORS.am, rx: 3 }));
    }
    svg.appendChild(svgEl("text", { x: lx + 8, y: ty + 14, fill: COLORS.fg, "font-size": 9.5, "font-weight": "700", "font-family": "ui-monospace, monospace" }, tailRemaining + " / " + tailTotal + " remaining"));
    svg.appendChild(svgEl("text", { x: 16, y: h - 10, fill: COLORS.fg3, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "Red/Amber: open B1 \u00b7 Green tint: cleared by simulated type=\"button\" patch"));
    s1.appendChild(svg);

    // SVG 08: Five-Law Matrix (B1-B2 / A1-A3) & Compliance Bar
    var s2 = document.getElementById("w201-laws-svg");
    clearNode(s2);
    var svg2 = makeSvgRoot(
      w,
      h,
      "svg-twg-w201-laws",
      "W201 five-law counts B1-B2 and A1-A3 plus corpus compliance gauge",
      "Visualizes B1, B2, A1, A2, and A3 counts under the active simulated patch count alongside the explicit-type compliance bar over 2,623 buttons."
    );
    var lawData = [
      { code: "B1 implicit_submit", val: remainingB1, kind: "error", color: remainingB1 > 0 ? COLORS.rd : COLORS.em },
      { code: "B2 invalid_token", val: 0, kind: "error", color: COLORS.em },
      { code: "A1 submit_no_form", val: remainingB1, kind: "advisory", color: remainingB1 > 0 ? COLORS.am : COLORS.em },
      { code: "A2 ghost_form_ref", val: 0, kind: "advisory", color: COLORS.em },
      { code: "A3 duplicate_type", val: 0, kind: "advisory", color: COLORS.em }
    ];
    var l2 = 176;
    var r2 = 496;
    lawData.forEach(function (ld, idx) {
      var y = 24 + idx * 34;
      var bw = ld.val > 0 ? Math.max(8, Math.round((ld.val / 40) * (r2 - l2))) : 6;
      svg2.appendChild(svgEl("text", { x: l2 - 8, y: y + 14, fill: COLORS.fg2, "font-size": 10, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, ld.code));
      svg2.appendChild(svgEl("rect", { x: l2, y: y + 1, width: r2 - l2, height: 18, fill: COLORS.panel2, rx: 4 }));
      svg2.appendChild(svgEl("rect", { x: l2, y: y + 1, width: bw, height: 18, fill: ld.color, rx: 4 }));
      svg2.appendChild(svgEl("text", { x: l2 + bw + 8, y: y + 14, fill: ld.color, "font-size": 10, "font-weight": "700", "font-family": "ui-monospace, monospace" }, ld.val + " (" + ld.kind + ")"));
    });

    // Bottom compliance gauge
    var gy = 216;
    svg2.appendChild(svgEl("text", { x: 24, y: gy - 6, fill: COLORS.fg2, "font-size": 10, "font-family": "ui-monospace, monospace" }, "Corpus explicit <button type> coverage: " + typedCount.toLocaleString() + " / " + totalButtons.toLocaleString() + " (" + pct + "%)"));
    svg2.appendChild(svgEl("rect", { x: 24, y: gy + 4, width: 512, height: 22, fill: COLORS.panel2, stroke: COLORS.grid, rx: 6 }));
    svg2.appendChild(svgEl("rect", { x: 24, y: gy + 4, width: Math.round((typedCount / totalButtons) * 512), height: 22, fill: COLORS.em, rx: 6 }));
    svg2.appendChild(svgEl("text", { x: 280, y: gy + 19, fill: COLORS.bg, "font-size": 10.5, "font-weight": "700", "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, remainingB1 === 0 ? "100.00% CLEAN (RC=0)" : pct + "% EXPLICIT (" + remainingB1 + " B1 OPEN)"));
    svg2.appendChild(svgEl("text", { x: 24, y: h - 12, fill: COLORS.fg3, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "PF-60 dogfoods 100% explicit type=\"button\" across every static & JS control"));
    s2.appendChild(svg2);

    // Table Rows
    var allRows = [];
    simPages.forEach(function (pg) {
      allRows.push({
        group: pg.tier,
        provenance: "W201 Report",
        name: pg.page,
        verdict: pg.remaining === 0 ? "simulated pass (fixed)" : "B1 + A1 (" + pg.remaining + " open)",
        metric: pg.b1 + " hits / " + pg.buttons + " btns (L" + pg.lines + ")",
        detail: "Outside <form>: missing type attribute defaults to submit per WHATWG; declare type=\"button\"."
      });
    });
    B.laws.forEach(function (l) {
      allRows.push({
        group: "laws",
        provenance: "W201 Law",
        name: l.code + " " + l.name,
        verdict: l.kind + " (" + l.live_count + " report)",
        metric: l.code,
        detail: l.rule
      });
    });
    B.synthetic_probes.forEach(function (pr) {
      allRows.push({
        group: "probes",
        provenance: "Synthetic Probe",
        name: pr.code + " " + pr.name,
        verdict: "contract probe",
        metric: pr.code,
        detail: pr.detail
      });
    });

    var filtered = allRows.filter(function (r) {
      if (state.w201Filter !== "all" && r.group !== state.w201Filter) {
        return false;
      }
      return matchesQuery([r.provenance, r.name, r.verdict, r.metric, r.detail], state.w201Search);
    });
    exportRows["button-type-audit-lab"] = filtered;

    var tbody = document.getElementById("w201-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "twg-empty", "No W201 button-type rows match the active filter and search query.");
      td.setAttribute("colspan", "5");
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    filtered.forEach(function (r) {
      var tone = r.verdict.indexOf("pass") !== -1 || r.verdict.indexOf("(0 ") !== -1 ? "twg-tone-ok" :
        (r.verdict.indexOf("probe") !== -1 ? "twg-tone-info" :
          (r.verdict.indexOf("B1") === 0 ? "twg-tone-err" : "twg-tone-warn"));
      appendTableRow(tbody, [r.provenance, r.name, r.verdict, r.metric, r.detail], 2, tone);
    });
  }

  /* =========================================================================
     Tabs, Filters, Sliders & Formula-Safe CSV / JSON Export
     ========================================================================= */
  function activateTab(tabId, moveFocus) {
    state.activeTab = tabId;
    var tabs = Array.prototype.slice.call(document.querySelectorAll('.twg-tab[role="tab"]'));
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
    var tabs = Array.prototype.slice.call(document.querySelectorAll('.twg-tab[role="tab"]'));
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
      "table-scroll-wrap-lab": "w199-status",
      "table-grid-semantics-lab": "w339-status",
      "img-lazy-policy-lab": "w200-status",
      "button-type-audit-lab": "w201-status"
    };
    var buttons = Array.prototype.slice.call(document.querySelectorAll("[data-export][data-lab]"));
    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var fmt = btn.getAttribute("data-export");
        var lab = btn.getAttribute("data-lab");
        var rows = exportRows[lab] || [];
        var statusId = statusMap[lab] || "w199-status";
        if (fmt === "csv") {
          var header = ["provenance", "item", "verdict", "metric", "detail"].map(safeCsvCell).join(",");
          var lines = rows.map(function (r) {
            return [r.provenance, r.name, r.verdict, r.metric, r.detail].map(safeCsvCell).join(",");
          });
          downloadBlob("pf60-" + lab + ".csv", [header].concat(lines).join("\n") + "\n", "text/csv;charset=utf-8");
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
          downloadBlob("pf60-" + lab + ".json", JSON.stringify(payload, null, 2) + "\n", "application/json;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " JSON rows.");
        }
      });
    });
  }

  function init() {
    wireTabs();
    wireExports();

    renderCliDeck("w199-cli-deck", "table-scroll-wrap-lab", "w199-status");
    renderCliDeck("w339-cli-deck", "table-grid-semantics-lab", "w339-status");
    renderCliDeck("w200-cli-deck", "img-lazy-policy-lab", "w200-status");
    renderCliDeck("w201-cli-deck", "button-type-audit-lab", "w201-status");

    wireChips("data-w199-filter", function (v) { state.w199Filter = v; }, renderW199View);
    wireChips("data-w339-filter", function (v) { state.w339Filter = v; }, renderW339View);
    wireChips("data-w200-filter", function (v) { state.w200Filter = v; }, renderW200View);
    wireChips("data-w201-filter", function (v) { state.w201Filter = v; }, renderW201View);

    var s199 = document.getElementById("w199-search");
    if (s199) {
      s199.addEventListener("input", function () {
        state.w199Search = s199.value || "";
        renderW199View();
      });
    }
    var sl199 = document.getElementById("w199-cols-slider");
    if (sl199) {
      sl199.addEventListener("input", function () {
        state.w199MinCols = Number(sl199.value) || 6;
        renderW199View();
      });
    }

    var s339 = document.getElementById("w339-search");
    if (s339) {
      s339.addEventListener("input", function () {
        state.w339Search = s339.value || "";
        renderW339View();
      });
    }
    var sl339 = document.getElementById("w339-rowspan-slider");
    if (sl339) {
      sl339.addEventListener("input", function () {
        state.w339Rowspan = Number(sl339.value) || 2;
        renderW339View();
      });
    }

    var s200 = document.getElementById("w200-search");
    if (s200) {
      s200.addEventListener("input", function () {
        state.w200Search = s200.value || "";
        renderW200View();
      });
    }
    var sl200 = document.getElementById("w200-budget-slider");
    if (sl200) {
      sl200.addEventListener("input", function () {
        state.w200BudgetKb = Number(sl200.value) || 200;
        renderW200View();
      });
    }

    var s201 = document.getElementById("w201-search");
    if (s201) {
      s201.addEventListener("input", function () {
        state.w201Search = s201.value || "";
        renderW201View();
      });
    }
    var sl201 = document.getElementById("w201-fix-slider");
    if (sl201) {
      sl201.addEventListener("input", function () {
        state.w201FixCount = Number(sl201.value) || 0;
        renderW201View();
      });
    }

    renderW199View();
    renderW339View();
    renderW200View();
    renderW201View();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
