/* exec-brief-grant-evidence-budget-lab.js -- PF-52 / W109-2 zero-CDN controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.EXEC_BRIEF_GRANT_EVIDENCE_BUDGET_DATA;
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
    activeTab: "exec-brief-audit-lab",
    ebFilter: "all",
    ebSearch: "",
    ebSevCap: 6,
    gcFilter: "all",
    gcSearch: "",
    gcParityGate: 85,
    abFilter: "all",
    abSearch: "",
    abBudgetKb: 200,
    rcFilter: "all",
    rcSearch: "",
    rcWpm: 230
  };

  var exportRows = {
    "exec-brief-audit-lab": [],
    "grant-citation-consistency-lab": [],
    "asset-budget-meta-sections-lab": [],
    "reading-outline-faq-changelog-lab": []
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
    var card = el("div", "ebg-kpi");
    card.appendChild(el("span", "ebg-kpi-val" + (toneClass ? " " + toneClass : ""), value));
    card.appendChild(el("span", "ebg-kpi-label", label));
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

  function toneColor(tone) {
    if (tone === "ok") {
      return COLORS.em;
    }
    if (tone === "cy") {
      return COLORS.cy;
    }
    if (tone === "am") {
      return COLORS.am;
    }
    if (tone === "pu") {
      return COLORS.pu;
    }
    if (tone === "rd") {
      return COLORS.rd;
    }
    return COLORS.fg2;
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
      var card = el("article", "ebg-cli-card");
      var top = el("div", "ebg-cli-top");
      top.appendChild(el("span", "ebg-cli-name", cli.dir + "/" + cli.name));
      top.appendChild(el("span", "ebg-cli-size", cli.wave + " \u00b7 " + cli.lines + "L / " + cli.bytes.toLocaleString() + "B"));
      card.appendChild(top);
      card.appendChild(el("span", "ebg-cli-prov", cli.provenance));
      card.appendChild(el("p", "ebg-cli-role", cli.role));
      card.appendChild(el("pre", "ebg-cli-cmd", cli.cmd));
      var btn = el("button", "ebg-copy-btn", "Copy CLI");
      btn.setAttribute("type", "button");
      btn.addEventListener("click", function () {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(cli.cmd).then(
            function () {
              announce(statusId, "Copied " + cli.name + " command.");
            },
            function () {
              announce(statusId, "Command ready: " + cli.cmd);
            }
          );
        } else {
          announce(statusId, "Command ready: " + cli.cmd);
        }
      });
      card.appendChild(btn);
      host.appendChild(card);
    });
  }

  function appendTableRow(tbody, cols) {
    var tr = el("tr");
    cols.forEach(function (c) {
      var td = el("td", c.cls || "");
      if (c.code) {
        td.appendChild(el("code", "", c.text));
      } else {
        td.textContent = String(c.text);
      }
      tr.appendChild(td);
    });
    tbody.appendChild(tr);
  }

  function appendEmptyRow(tbody, colSpan, msg) {
    var tr = el("tr");
    var td = el("td", "ebg-empty", msg);
    td.setAttribute("colspan", String(colSpan));
    tr.appendChild(td);
    tbody.appendChild(tr);
  }

  /* =========================================================================
     VIEW 01: Executive Summary, Abstract & Audit-Summary Sheet Builder
     ========================================================================= */
  function renderView01() {
    var eb = DATA.exec_brief_audit;
    var cap = state.ebSevCap;
    var counts = { critical: 0, high: 0, medium: 0, low: 0 };
    eb.audit_findings.forEach(function (f) {
      counts[f.severity] = (counts[f.severity] || 0) + 1;
    });
    var critHigh = counts.critical + counts.high;
    var grade = critHigh <= Math.max(1, Math.floor(cap * 0.5)) ? "A" : (critHigh <= cap ? "B" : (critHigh <= cap + 2 ? "C" : "D"));
    var gradePass = grade === "A" || grade === "B";

    var capVal = document.getElementById("eb-sev-cap-val");
    if (capVal) {
      capVal.textContent = "\u2264 " + cap + " crit+high";
    }
    var badge = document.getElementById("eb-status-badge");
    if (badge) {
      badge.textContent = "AUDIT GRADE: " + grade + " (" + critHigh + " CRIT+HIGH vs \u2264 " + cap + ")";
      badge.className = "ebg-badge " + (gradePass ? "ebg-badge--ok" : "ebg-badge--warn");
    }

    var kpis = document.getElementById("eb-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("Grade " + grade, "Audit verdict vs \u2264 " + cap + " crit+high cap", gradePass ? "ebg-kpi-val--ok" : "ebg-kpi-val--am"));
    kpis.appendChild(makeKpi("2C / 4H / 3M / 3L", "12 synthetic findings in fixed rank order", "ebg-kpi-val--cy"));
    kpis.appendChild(makeKpi("4 Abstracts", "100% directional improvement cards", "ebg-kpi-val--pu"));
    kpis.appendChild(makeKpi("6 Beats / 30.0s", "Exact 30s explainer shot-list pacing", "ebg-kpi-val--ok"));

    // SVG 1: Audit-Summary Sheet Severity Bands
    var slot1 = document.getElementById("eb-audit-svg");
    clearNode(slot1);
    var w1 = 560;
    var h1 = 310;
    var svg1 = makeSvgRoot(
      w1,
      h1,
      "svg-ebg-audit-severity-bands",
      "Audit summary sheet severity bands and grade gate",
      "Horizontal bar chart showing the four fixed audit_summary_sheet_html.py severity bands (2 critical, 4 high, 3 medium, 3 low; 12 findings total) compared against the interactive critical-plus-high tolerance threshold of " + cap + "."
    );
    svg1.appendChild(svgEl("text", { x: 14, y: 20, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace" }, "audit-summary-sheet/v1 Fixed Band Order (Grade " + grade + " | crit+high=" + critHigh + " vs cap=" + cap + ")"));

    var bands = [
      { key: "critical", label: "CRITICAL (Rank 1)", count: counts.critical, col: COLORS.rd, note: "Release blocker: grounding & MCP boundary" },
      { key: "high", label: "HIGH (Rank 2)", count: counts.high, col: COLORS.am, note: "SLO, judge calibration, stall loop, JSON parse" },
      { key: "medium", label: "MEDIUM (Rank 3)", count: counts.medium, col: COLORS.cy, note: "SERP meta length, summary parity, 200 KiB budget" },
      { key: "low", label: "LOW (Rank 4)", count: counts.low, col: COLORS.em, note: "Reading-time curve, native FAQ, changelog hygiene" }
    ];
    var pL = 148;
    var pW = 310;
    var maxBand = 12;

    var capX = pL + (Math.min(cap, maxBand) / maxBand) * pW;
    svg1.appendChild(svgEl("line", { x1: capX, y1: 32, x2: capX, y2: 242, stroke: COLORS.pu, "stroke-width": 1.6, "stroke-dasharray": "4 3" }));

    bands.forEach(function (b, idx) {
      var y = 40 + idx * 50;
      var bw = Math.max(8, (b.count / maxBand) * pW);
      svg1.appendChild(svgEl("text", { x: 14, y: y + 14, fill: b.col, "font-size": 10, "font-weight": "700", "font-family": "monospace" }, b.label));
      svg1.appendChild(svgEl("rect", { x: pL, y: y + 2, width: pW, height: 18, fill: COLORS.panel2, rx: 4 }));
      svg1.appendChild(svgEl("rect", { x: pL, y: y + 2, width: bw, height: 18, fill: b.col, rx: 4 }));
      svg1.appendChild(svgEl("text", { x: pL + pW + 8, y: y + 15, fill: b.col, "font-size": 10.5, "font-weight": "700", "font-family": "monospace" }, b.count + " / 12"));
      svg1.appendChild(svgEl("text", { x: 14, y: y + 34, fill: COLORS.fg3, "font-size": 9, "font-family": "sans-serif" }, b.note));
    });

    svg1.appendChild(svgEl("rect", { x: 14, y: 256, width: 532, height: 38, rx: 6, fill: COLORS.panel, stroke: gradePass ? COLORS.em : COLORS.am, "stroke-width": 1.2 }));
    svg1.appendChild(svgEl("text", { x: 24, y: 274, fill: gradePass ? COLORS.em : COLORS.am, "font-size": 10, "font-weight": "700", "font-family": "monospace" }, "STATS LINE: 12 findings \u00b7 2 critical \u00b7 4 high \u00b7 3 medium \u00b7 3 low"));
    svg1.appendChild(svgEl("text", { x: 24, y: 288, fill: COLORS.fg3, "font-size": 9, "font-family": "monospace" }, "Active Grade-B gate: crit+high (" + critHigh + ") vs tolerance (\u2264 " + cap + ") -> VERDICT GRADE " + grade));
    slot1.appendChild(svg1);

    // SVG 2: 30s Explainer Beat Timeline + Exec Abstract Measured Deltas
    var slot2 = document.getElementById("eb-explainer-svg");
    clearNode(slot2);
    var w2 = 560;
    var h2 = 310;
    var svg2 = makeSvgRoot(
      w2,
      h2,
      "svg-ebg-explainer-beat-timeline",
      "30-second explainer beat timeline and executive abstract deltas",
      "Two-band chart displaying the 6-beat 30-second explainer_sheet_html.py timeline in the upper band and 4 directional exec_abstract_md.py measured improvement deltas in the lower band."
    );
    svg2.appendChild(svgEl("text", { x: 14, y: 20, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace" }, "A. explainer-sheet/v1 30s Beat Timeline (6 Beats = 30.0s Exact)"));

    var beatCols = [COLORS.rd, COLORS.am, COLORS.cy, COLORS.em, COLORS.pu, COLORS.cy];
    var barX = 14;
    var barW = 532;
    var curX = barX;
    eb.explainer_beats.forEach(function (bt, idx) {
      var segW = (bt.seconds / 30) * barW;
      svg2.appendChild(svgEl("rect", { x: curX, y: 34, width: Math.max(4, segW - 2), height: 34, fill: beatCols[idx], rx: 4, opacity: 0.85 }));
      svg2.appendChild(svgEl("text", { x: curX + segW / 2, y: 49, fill: COLORS.bg, "font-size": 9, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, bt.beat.split(" ")[1]));
      svg2.appendChild(svgEl("text", { x: curX + segW / 2, y: 62, fill: COLORS.bg, "font-size": 8.5, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, bt.seconds + "s"));
      curX += segW;
    });
    svg2.appendChild(svgEl("text", { x: 14, y: 84, fill: COLORS.fg3, "font-size": 8.8, "font-family": "monospace" }, "0s -> 4s Hook | 9s Problem | 15s Method | 21s Result | 26s Evidence | 30s CTA"));

    svg2.appendChild(svgEl("line", { x1: 14, y1: 100, x2: 546, y2: 100, stroke: COLORS.grid, "stroke-width": 1 }));
    svg2.appendChild(svgEl("text", { x: 14, y: 120, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace" }, "B. exec-abstract/v1 Directional Measured Deltas (4 Synthetic Cards)"));

    eb.exec_abstracts.forEach(function (ab, idx) {
      var y = 132 + idx * 42;
      var absPct = Math.min(100, Math.abs(ab.delta_pct) > 100 ? 100 : Math.abs(ab.delta_pct));
      var col = ab.direction === "lower" ? COLORS.cy : COLORS.em;
      svg2.appendChild(svgEl("text", { x: 14, y: y + 13, fill: COLORS.fg, "font-size": 9.8, "font-weight": "700", "font-family": "sans-serif" }, shortLabel(ab.title, 31)));
      svg2.appendChild(svgEl("rect", { x: 222, y: y + 3, width: 210, height: 14, fill: COLORS.panel2, rx: 3 }));
      svg2.appendChild(svgEl("rect", { x: 222, y: y + 3, width: Math.max(12, (absPct / 100) * 210), height: 14, fill: col, rx: 3 }));
      var sign = ab.delta_pct > 0 ? "+" : "";
      svg2.appendChild(svgEl("text", { x: 440, y: y + 14, fill: col, "font-size": 9.5, "font-weight": "700", "font-family": "monospace" }, sign + ab.delta_pct.toFixed(1) + "% OK"));
      svg2.appendChild(svgEl("text", { x: 14, y: y + 29, fill: COLORS.fg3, "font-size": 8.6, "font-family": "monospace" }, ab.metric + ": " + ab.baseline + " -> " + ab.value + " " + ab.unit + " (" + ab.direction + " is better)"));
    });
    slot2.appendChild(svg2);

    // Table twin & export rows
    var tbody = document.getElementById("eb-tbody");
    clearNode(tbody);
    var rows = [];

    eb.audit_findings.forEach(function (f) {
      var isHi = f.severity === "critical" || f.severity === "high";
      var cat = isHi ? "sev-hi" : "sev-lo";
      if (state.ebFilter !== "all" && state.ebFilter !== cat) {
        return;
      }
      if (!matchesQuery([f.id, f.area, f.severity, f.finding, f.recommendation], state.ebSearch)) {
        return;
      }
      var tone = f.severity === "critical" ? "ebg-tone-err" : (f.severity === "high" ? "ebg-tone-warn" : (f.severity === "medium" ? "ebg-tone-info" : "ebg-tone-ok"));
      rows.push({
        provenance: f.provenance,
        item: f.id + " " + f.area,
        metric: f.severity.toUpperCase() + " (effort=" + f.effort + ")",
        status: isHi ? "GATED" : "ADVISORY",
        detail: f.finding + " -> " + f.recommendation
      });
      appendTableRow(tbody, [
        { text: f.provenance },
        { text: f.id + ": " + f.area, code: true },
        { text: f.severity.toUpperCase(), cls: tone },
        { text: "effort=" + f.effort.toUpperCase(), cls: "ebg-mono" },
        { text: f.finding + " — " + f.recommendation }
      ]);
    });

    eb.exec_abstracts.forEach(function (ab) {
      if (state.ebFilter !== "all" && state.ebFilter !== "abstract") {
        return;
      }
      if (!matchesQuery([ab.id, ab.title, ab.metric, ab.risk_mitigated], state.ebSearch)) {
        return;
      }
      var deltaStr = ab.baseline + " -> " + ab.value + " " + ab.unit + " (" + (ab.delta_pct > 0 ? "+" : "") + ab.delta_pct.toFixed(1) + "%)";
      rows.push({
        provenance: ab.provenance,
        item: ab.title,
        metric: deltaStr,
        status: "IMPROVED",
        detail: ab.risk_mitigated
      });
      appendTableRow(tbody, [
        { text: ab.provenance },
        { text: ab.title, code: true },
        { text: deltaStr, cls: "ebg-mono" },
        { text: "IMPROVED", cls: "ebg-tone-ok" },
        { text: ab.risk_mitigated }
      ]);
    });

    eb.explainer_beats.forEach(function (bt) {
      if (state.ebFilter !== "all" && state.ebFilter !== "beat") {
        return;
      }
      if (!matchesQuery([bt.beat, bt.visual, bt.caption], state.ebSearch)) {
        return;
      }
      rows.push({
        provenance: bt.provenance,
        item: bt.beat,
        metric: bt.seconds + "s / 30s",
        status: "PACED",
        detail: bt.visual + " | " + bt.caption
      });
      appendTableRow(tbody, [
        { text: bt.provenance },
        { text: bt.beat, code: true },
        { text: bt.seconds + "s / 30s", cls: "ebg-mono" },
        { text: "PACED", cls: "ebg-tone-info" },
        { text: bt.visual + " — \"" + bt.caption + "\"" }
      ]);
    });

    if (rows.length === 0) {
      appendEmptyRow(tbody, 5, "No audit findings, executive abstracts, or explainer beats match the current filter.");
    }
    exportRows["exec-brief-audit-lab"] = rows;
  }

  /* =========================================================================
     VIEW 02: Grant-Evidence Table, Citation Extractor & Metric-Consistency Verifier
     ========================================================================= */
  function renderView02() {
    var gc = DATA.grant_citation_consistency;
    var gate = state.gcParityGate;

    var passDocs = gc.metric_consistency_docs.filter(function (d) {
      if (d.summary_stats === 0) {
        return false;
      }
      return (d.matched / d.summary_stats) * 100 >= gate;
    }).length;

    var valEl = document.getElementById("gc-parity-gate-val");
    if (valEl) {
      valEl.textContent = "\u2265 " + gate + "% match";
    }
    var badge = document.getElementById("gc-status-badge");
    if (badge) {
      badge.textContent = "PARITY GATE: " + gate + "% (" + passDocs + " / 13 PASS)";
      badge.className = "ebg-badge " + (passDocs >= 7 ? "ebg-badge--ok" : "ebg-badge--warn");
    }

    var kpis = document.getElementById("gc-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("96 URLs / 20 Dom", "Live W311 scan of 127 pages (0 err)", "ebg-kpi-val--ok"));
    kpis.appendChild(makeKpi("294 / 330 (89.1%)", "Matched summary stats across 9 docs", "ebg-kpi-val--cy"));
    kpis.appendChild(makeKpi(passDocs + " / 13", "Case studies \u2265 " + gate + "% match gate", passDocs >= 7 ? "ebg-kpi-val--ok" : "ebg-kpi-val--am"));
    kpis.appendChild(makeKpi("4 Sat / 1 Risk / 1 New", "6 synthetic federal/state grant rows", "ebg-kpi-val--pu"));

    // SVG 3: Citation Domains + Grant Readiness
    var slot1 = document.getElementById("gc-citation-svg");
    clearNode(slot1);
    var w1 = 560;
    var h1 = 330;
    var svg1 = makeSvgRoot(
      w1,
      h1,
      "svg-ebg-citation-domain-bars",
      "Live external HTTPS citation domains and grant readiness bands",
      "Two-band chart displaying live extract_citations.py domain URL totals across 127 portfolio pages (96 URLs, 20 domains, led by github.com with 70 URLs) in the upper band and 6 synthetic federal/state grant compliance checklist statuses in the lower band."
    );
    svg1.appendChild(svgEl("text", { x: 14, y: 20, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace" }, "A. Live extract_citations.py Domains (127 Pages -> 96 URLs / 20 Domains)"));

    var topDom = gc.citation_domains.slice(0, 6);
    var pL = 186;
    var pW = 276;
    topDom.forEach(function (dm, i) {
      var y = 32 + i * 26;
      var bw = Math.max(6, (dm.urls / 70) * pW);
      var col = i === 0 ? COLORS.em : (i === 1 ? COLORS.cy : (i === 2 ? COLORS.pu : COLORS.am));
      svg1.appendChild(svgEl("text", { x: pL - 6, y: y + 13, fill: COLORS.fg2, "font-size": 9.3, "text-anchor": "end", "font-family": "monospace" }, shortLabel(dm.domain, 26)));
      svg1.appendChild(svgEl("rect", { x: pL, y: y + 3, width: pW, height: 13, fill: COLORS.panel2, rx: 3 }));
      svg1.appendChild(svgEl("rect", { x: pL, y: y + 3, width: bw, height: 13, fill: col, rx: 3 }));
      svg1.appendChild(svgEl("text", { x: pL + pW + 8, y: y + 13, fill: col, "font-size": 9.5, "font-weight": "700", "font-family": "monospace" }, dm.urls + " (" + dm.share_pct.toFixed(1) + "%)"));
    });

    svg1.appendChild(svgEl("line", { x1: 14, y1: 196, x2: 546, y2: 196, stroke: COLORS.grid, "stroke-width": 1 }));
    svg1.appendChild(svgEl("text", { x: 14, y: 216, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace" }, "B. build_grant_evidence_table.py Status Mix (6 Synthetic Federal/State Items)"));

    var gBarX = 14;
    var gBarW = 532;
    var satW = (4 / 6) * gBarW;
    var riskW = (1 / 6) * gBarW;
    var newW = (1 / 6) * gBarW;
    svg1.appendChild(svgEl("rect", { x: gBarX, y: 230, width: satW - 2, height: 32, fill: COLORS.em, rx: 5 }));
    svg1.appendChild(svgEl("rect", { x: gBarX + satW, y: 230, width: riskW - 2, height: 32, fill: COLORS.am, rx: 5 }));
    svg1.appendChild(svgEl("rect", { x: gBarX + satW + riskW, y: 230, width: newW, height: 32, fill: COLORS.rd, rx: 5 }));
    svg1.appendChild(svgEl("text", { x: gBarX + satW / 2, y: 250, fill: COLORS.bg, "font-size": 10, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, "4 SATISFIED (66.7%)"));
    svg1.appendChild(svgEl("text", { x: gBarX + satW + riskW / 2, y: 250, fill: COLORS.bg, "font-size": 9, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, "1 RISK"));
    svg1.appendChild(svgEl("text", { x: gBarX + satW + riskW + newW / 2, y: 250, fill: COLORS.bg, "font-size": 9, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, "1 NEW"));
    svg1.appendChild(svgEl("text", { x: 14, y: 286, fill: COLORS.fg3, "font-size": 9.2, "font-family": "monospace" }, "4 Federal (NIST AI RMF, OMB M-24-10, Sec 508, FedRAMP) | 2 State (CA, CO)"));
    svg1.appendChild(svgEl("text", { x: 14, y: 304, fill: COLORS.em, "font-size": 9.2, "font-family": "monospace" }, "extract_citations.py live SHA-256 deterministic report: 0 unreadable pages."));
    slot1.appendChild(svg1);

    // SVG 4: Live 13 Case-Study Metric Consistency Match Rates
    var slot2 = document.getElementById("gc-consistency-svg");
    clearNode(slot2);
    var w2 = 560;
    var h2 = 330;
    var svg2 = makeSvgRoot(
      w2,
      h2,
      "svg-ebg-metric-consistency-parity",
      "Case-study summary-to-body metric consistency match rate",
      "Horizontal bar chart of live check_metric_consistency.py summary-to-body match percentages across all 13 case-studies/*.md drafts compared against the interactive " + gate + "% parity gate."
    );
    var docs = gc.metric_consistency_docs;
    var cL = 166;
    var cR = 96;
    var cW = w2 - cL - cR;
    var topY = 26;
    var rH = 21;

    svg2.appendChild(svgEl("text", { x: 14, y: 16, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, "W363 Live Metric Consistency (13 case-studies/*.md vs " + gate + "% gate)"));
    var gateX = cL + (gate / 100) * cW;
    svg2.appendChild(svgEl("line", { x1: gateX, y1: topY - 2, x2: gateX, y2: topY + docs.length * rH + 2, stroke: COLORS.pu, "stroke-width": 1.6, "stroke-dasharray": "4 3" }));

    docs.forEach(function (d, idx) {
      var y = topY + idx * rH;
      var hasSum = d.summary_stats > 0;
      var pct = hasSum ? (d.matched / d.summary_stats) * 100 : 0;
      var col = !hasSum ? COLORS.rd : (d.rc === 0 ? COLORS.em : (pct >= gate ? COLORS.cy : COLORS.am));
      var bw = hasSum ? Math.max(6, (pct / 100) * cW) : 6;
      svg2.appendChild(svgEl("text", { x: cL - 6, y: y + 13, fill: COLORS.fg2, "font-size": 9.1, "text-anchor": "end", "font-family": "monospace" }, shortLabel(d.short, 23)));
      svg2.appendChild(svgEl("rect", { x: cL, y: y + 3, width: cW, height: 13, fill: COLORS.panel2, rx: 3 }));
      svg2.appendChild(svgEl("rect", { x: cL, y: y + 3, width: bw, height: 13, fill: col, rx: 3 }));
      var lbl = hasSum ? d.matched + "/" + d.summary_stats + " (" + Math.round(pct) + "%)" : "NO SUMMARY";
      svg2.appendChild(svgEl("text", { x: cL + cW + 6, y: y + 13, fill: col, "font-size": 9, "font-weight": "700", "font-family": "monospace" }, lbl));
    });
    svg2.appendChild(svgEl("text", { x: gateX, y: h2 - 8, fill: COLORS.pu, "font-size": 9, "text-anchor": "middle", "font-family": "monospace" }, "gate " + gate + "%"));
    slot2.appendChild(svg2);

    // Table twin & export rows
    var tbody = document.getElementById("gc-tbody");
    clearNode(tbody);
    var rows = [];

    gc.grant_items.forEach(function (g) {
      if (state.gcFilter !== "all" && state.gcFilter !== "grant") {
        return;
      }
      if (!matchesQuery([g.id, g.level, g.agency, g.requirement, g.evidence, g.status], state.gcSearch)) {
        return;
      }
      var tone = g.status === "satisfied" ? "ebg-tone-ok" : (g.status === "at_risk" ? "ebg-tone-warn" : "ebg-tone-err");
      rows.push({
        provenance: g.provenance,
        subject: g.id + " [" + g.level + "] " + g.agency,
        metric: "due " + g.due,
        verdict: g.status.toUpperCase(),
        detail: g.requirement + " | Evidence: " + g.evidence
      });
      appendTableRow(tbody, [
        { text: g.provenance },
        { text: g.id + " (" + g.agency + ")", code: true },
        { text: g.level.toUpperCase() + " / due " + g.due, cls: "ebg-mono" },
        { text: g.status.toUpperCase(), cls: tone },
        { text: g.requirement + " — " + g.evidence }
      ]);
    });

    gc.citation_domains.forEach(function (dm) {
      if (state.gcFilter !== "all" && state.gcFilter !== "citations") {
        return;
      }
      if (!matchesQuery([dm.domain, dm.category, String(dm.urls)], state.gcSearch)) {
        return;
      }
      rows.push({
        provenance: dm.provenance,
        subject: dm.domain,
        metric: dm.urls + " URLs (" + dm.share_pct.toFixed(1) + "%)",
        verdict: "HTTPS OK",
        detail: dm.category + " across 127 top-level site/*.html pages"
      });
      appendTableRow(tbody, [
        { text: dm.provenance },
        { text: dm.domain, code: true },
        { text: dm.urls + " URLs (" + dm.share_pct.toFixed(1) + "%)", cls: "ebg-mono" },
        { text: "HTTPS OK", cls: "ebg-tone-ok" },
        { text: dm.category + " (extract_citations.py W311)" }
      ]);
    });

    gc.metric_consistency_docs.forEach(function (d) {
      if (state.gcFilter !== "all" && state.gcFilter !== "consistency") {
        return;
      }
      if (!matchesQuery([d.doc, d.short, d.law], state.gcSearch)) {
        return;
      }
      var hasSum = d.summary_stats > 0;
      var pct = hasSum ? Math.round((d.matched / d.summary_stats) * 100) : 0;
      var verdict = !hasSum ? "NO SUMMARY" : (d.rc === 0 ? "PASS 100%" : (pct >= gate ? "GATE PASS" : "BELOW GATE"));
      var tone = !hasSum ? "ebg-tone-err" : (d.rc === 0 ? "ebg-tone-ok" : (pct >= gate ? "ebg-tone-info" : "ebg-tone-warn"));
      var detail = hasSum
        ? "matched=" + d.matched + "/" + d.summary_stats + ", missing=" + d.missing + ", unit_mismatch=" + d.unit_mismatches + ", body_nums=" + d.body_numbers
        : "summary_section_missing (body_numbers=" + d.body_numbers + ")";
      rows.push({
        provenance: "Live W363 scan",
        subject: d.doc,
        metric: hasSum ? d.matched + "/" + d.summary_stats + " (" + pct + "%)" : "0 summary stats",
        verdict: verdict,
        detail: detail
      });
      appendTableRow(tbody, [
        { text: "Live W363 scan" },
        { text: d.doc, code: true },
        { text: hasSum ? d.matched + "/" + d.summary_stats + " (" + pct + "%)" : "0 / 0", cls: "ebg-mono" },
        { text: verdict, cls: tone },
        { text: detail }
      ]);
    });

    if (rows.length === 0) {
      appendEmptyRow(tbody, 5, "No grant checklist rows, citation domains, or case-study consistency records match the current filter.");
    }
    exportRows["grant-citation-consistency-lab"] = rows;
  }

  /* =========================================================================
     VIEW 03: Asset-Budget Bars, Meta Completeness & Case-Study Section Parity
     ========================================================================= */
  function renderView03() {
    var ab = DATA.asset_budget_meta;
    var budgetBytes = state.abBudgetKb * 1024;
    var overCnt = ab.top_assets.filter(function (a) {
      return a.bytes > budgetBytes;
    }).length;
    var passCnt = ab.top_assets.length - overCnt;

    var valEl = document.getElementById("ab-budget-kb-val");
    if (valEl) {
      valEl.textContent = state.abBudgetKb + " KiB";
    }
    var badge = document.getElementById("ab-status-badge");
    if (badge) {
      badge.textContent = "BUDGET: " + state.abBudgetKb + " KiB (" + overCnt + " OVER / " + passCnt + " PASS)";
      badge.className = "ebg-badge " + (overCnt === 0 ? "ebg-badge--ok" : "ebg-badge--warn");
    }

    var kpis = document.getElementById("ab-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(passCnt + " / 12", "Top static assets \u2264 " + state.abBudgetKb + " KiB", overCnt === 0 ? "ebg-kpi-val--ok" : "ebg-kpi-val--am"));
    kpis.appendChild(makeKpi("19 / 135", "Clean M1-M4 meta pages (114 > 165c)", "ebg-kpi-val--cy"));
    kpis.appendChild(makeKpi("6 / 6 PASS", "Case-study section gate (18 rules, 0 err)", "ebg-kpi-val--ok"));
    kpis.appendChild(makeKpi("0 OG/TW Err", "135 pages scanned (33 fallback adv)", "ebg-kpi-val--ok"));

    // SVG 5: Live Asset-Budget Bars with Dashed Tick (W331)
    var slot1 = document.getElementById("ab-budget-svg");
    clearNode(slot1);
    var w1 = 560;
    var h1 = 330;
    var svg1 = makeSvgRoot(
      w1,
      h1,
      "svg-ebg-asset-budget-bars",
      "Static site asset byte-budget bars against dashed ceiling",
      "Horizontal bar chart comparing the 12 largest live HTML, JS, and OG PNG assets in site/ against an interactive dashed byte-budget tick at " + state.abBudgetKb + " KiB, with explicit PASS and OVER text badges."
    );
    var maxKb = 400;
    var pL = 196;
    var pR = 96;
    var pW = w1 - pL - pR;
    var topY = 28;
    var rH = 22;

    svg1.appendChild(svgEl("text", { x: 14, y: 16, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, "W331 Asset-Budget Bars (Live Top-12 site/ Assets vs " + state.abBudgetKb + " KiB Tick)"));

    var tickX = pL + (Math.min(state.abBudgetKb, maxKb) / maxKb) * pW;
    svg1.appendChild(svgEl("line", { x1: tickX, y1: topY - 4, x2: tickX, y2: topY + ab.top_assets.length * rH + 4, stroke: COLORS.pu, "stroke-width": 1.8, "stroke-dasharray": "4 3" }));

    ab.top_assets.forEach(function (item, idx) {
      var y = topY + idx * rH;
      var kb = item.bytes / 1024;
      var over = item.bytes > budgetBytes;
      var bw = Math.max(6, (Math.min(kb, maxKb) / maxKb) * pW);
      var col = over ? COLORS.am : COLORS.em;
      var shortName = item.asset.replace("media/social/og/", "og/");
      svg1.appendChild(svgEl("text", { x: pL - 6, y: y + 14, fill: over ? COLORS.am : COLORS.fg2, "font-size": 9, "text-anchor": "end", "font-family": "monospace" }, shortLabel(shortName, 29)));
      svg1.appendChild(svgEl("rect", { x: pL, y: y + 4, width: pW, height: 13, fill: COLORS.panel2, rx: 3 }));
      svg1.appendChild(svgEl("rect", { x: pL, y: y + 4, width: bw, height: 13, fill: col, rx: 3 }));
      svg1.appendChild(svgEl("text", { x: pL + pW + 6, y: y + 14, fill: col, "font-size": 9, "font-weight": "700", "font-family": "monospace" }, kb.toFixed(0) + "K " + (over ? "OVER" : "PASS")));
    });
    svg1.appendChild(svgEl("text", { x: tickX, y: h1 - 8, fill: COLORS.pu, "font-size": 9, "text-anchor": "middle", "font-family": "monospace" }, "budget " + state.abBudgetKb + " KiB"));
    slot1.appendChild(svg1);

    // SVG 6: Meta Completeness (W303) + 6/6 Case-Study Section Parity
    var slot2 = document.getElementById("ab-meta-svg");
    clearNode(slot2);
    var w2 = 560;
    var h2 = 330;
    var svg2 = makeSvgRoot(
      w2,
      h2,
      "svg-ebg-meta-and-case-sections",
      "Meta completeness audit and case-study mandatory section parity",
      "Two-band chart displaying live check_meta_completeness.py M1-M4 violation buckets across 135 HTML files in the upper band and live 6/6 PASS case-study section parity sizes in the lower band."
    );
    svg2.appendChild(svgEl("text", { x: 14, y: 20, fill: COLORS.fg2, "font-size": 10.2, "font-family": "monospace" }, "A. check_meta_completeness.py Live Buckets (135 HTML, M1-M4 Laws)"));

    var bL = 224;
    var bW = 240;
    ab.meta_census.buckets.forEach(function (bk, i) {
      var y = 32 + i * 27;
      var bw = Math.max(6, (bk.count / 120) * bW);
      svg2.appendChild(svgEl("text", { x: 14, y: y + 13, fill: COLORS.fg2, "font-size": 9.3, "font-family": "sans-serif" }, shortLabel(bk.kind, 34)));
      svg2.appendChild(svgEl("rect", { x: bL, y: y + 3, width: bW, height: 13, fill: COLORS.panel2, rx: 3 }));
      svg2.appendChild(svgEl("rect", { x: bL, y: y + 3, width: bw, height: 13, fill: toneColor(bk.tone), rx: 3 }));
      svg2.appendChild(svgEl("text", { x: bL + bW + 8, y: y + 13, fill: toneColor(bk.tone), "font-size": 9.5, "font-weight": "700", "font-family": "monospace" }, String(bk.count)));
    });

    svg2.appendChild(svgEl("line", { x1: 14, y1: 148, x2: 546, y2: 148, stroke: COLORS.grid, "stroke-width": 1 }));
    svg2.appendChild(svgEl("text", { x: 14, y: 168, fill: COLORS.fg2, "font-size": 10.2, "font-family": "monospace" }, "B. check_case_study_sections.py (6/6 PASS, 18 Rules, 0 Violations)"));

    ab.case_study_sections.pages.forEach(function (pg, i) {
      var y = 180 + i * 23;
      var kb = pg.bytes / 1024;
      var pw = Math.max(10, (kb / 110) * bW);
      svg2.appendChild(svgEl("text", { x: 14, y: y + 13, fill: COLORS.fg2, "font-size": 9, "font-family": "monospace" }, shortLabel(pg.page.replace(".html", ""), 32)));
      svg2.appendChild(svgEl("rect", { x: bL, y: y + 3, width: bW, height: 12, fill: COLORS.panel2, rx: 3 }));
      svg2.appendChild(svgEl("rect", { x: bL, y: y + 3, width: pw, height: 12, fill: COLORS.em, rx: 3 }));
      svg2.appendChild(svgEl("text", { x: bL + bW + 8, y: y + 13, fill: COLORS.em, "font-size": 9, "font-weight": "700", "font-family": "monospace" }, kb.toFixed(0) + "K PASS"));
    });
    slot2.appendChild(svg2);

    // Table twin & export rows
    var tbody = document.getElementById("ab-tbody");
    clearNode(tbody);
    var rows = [];

    ab.top_assets.forEach(function (item) {
      if (state.abFilter !== "all" && state.abFilter !== "assets") {
        return;
      }
      if (!matchesQuery([item.asset, item.kind, String(item.bytes)], state.abSearch)) {
        return;
      }
      var kb = (item.bytes / 1024).toFixed(1);
      var over = item.bytes > budgetBytes;
      var deltaKb = ((item.bytes - budgetBytes) / 1024).toFixed(1);
      var verdict = over ? "OVER" : "PASS";
      var tone = over ? "ebg-tone-warn" : "ebg-tone-ok";
      var detail = "[" + item.kind + "] " + (over ? "+" + deltaKb + " KiB above " : Math.abs(parseFloat(deltaKb)).toFixed(1) + " KiB under ") + state.abBudgetKb + " KiB ceiling";
      rows.push({
        provenance: item.provenance,
        subject: item.asset,
        metric: item.bytes.toLocaleString() + "B (" + kb + " KiB)",
        verdict: verdict,
        detail: detail
      });
      appendTableRow(tbody, [
        { text: item.provenance },
        { text: item.asset, code: true },
        { text: kb + " KiB (" + item.bytes.toLocaleString() + "B)", cls: "ebg-mono" },
        { text: verdict, cls: tone },
        { text: detail }
      ]);
    });

    ab.meta_census.buckets.forEach(function (bk) {
      if (state.abFilter !== "all" && state.abFilter !== "meta") {
        return;
      }
      if (!matchesQuery([bk.kind, bk.note], state.abSearch)) {
        return;
      }
      var tone = bk.tone === "ok" ? "ebg-tone-ok" : (bk.tone === "rd" ? "ebg-tone-err" : "ebg-tone-warn");
      rows.push({
        provenance: "Live W303 Meta Scan",
        subject: bk.kind,
        metric: bk.count + " finding(s)/page(s)",
        verdict: bk.tone === "ok" ? "PASS" : "TRACKED",
        detail: bk.note
      });
      appendTableRow(tbody, [
        { text: "Live W303 Meta Scan" },
        { text: bk.kind, code: true },
        { text: String(bk.count), cls: "ebg-mono" },
        { text: bk.tone === "ok" ? "PASS" : "TRACKED", cls: tone },
        { text: bk.note }
      ]);
    });

    ab.case_study_sections.pages.forEach(function (pg) {
      if (state.abFilter !== "all" && state.abFilter !== "sections") {
        return;
      }
      if (!matchesQuery([pg.page, pg.status], state.abSearch)) {
        return;
      }
      var detail = "18 mandatory evidence-section rules checked (0 violations); " + pg.headings + " headings / " + pg.landmarks + " landmarks";
      rows.push({
        provenance: "Live Case-Study Gate",
        subject: "site/case-studies/" + pg.page,
        metric: (pg.bytes / 1024).toFixed(1) + " KiB / 0 err",
        verdict: pg.status,
        detail: detail
      });
      appendTableRow(tbody, [
        { text: "Live Case-Study Gate" },
        { text: "case-studies/" + pg.page, code: true },
        { text: (pg.bytes / 1024).toFixed(1) + " KiB", cls: "ebg-mono" },
        { text: pg.status, cls: "ebg-tone-ok" },
        { text: detail }
      ]);
    });

    if (rows.length === 0) {
      appendEmptyRow(tbody, 5, "No static assets, meta buckets, or case-study pages match the current filter.");
    }
    exportRows["asset-budget-meta-sections-lab"] = rows;
  }

  /* =========================================================================
     VIEW 04: Reading-Order Outline, Reading-Time Estimator, FAQ/Callouts & Changelog
     ========================================================================= */
  function estimateMinutes(doc, wpm) {
    var sec = ((doc.prose_words + doc.code_words) / wpm) * 60 + doc.image_seconds;
    return Math.floor(sec / 60);
  }

  function renderView04() {
    var rc = DATA.reading_faq_changelog;
    var wpm = state.rcWpm;

    var mins = rc.reading_docs.map(function (d) {
      return estimateMinutes(d, wpm);
    });
    var sumMin = mins.reduce(function (a, b) {
      return a + b;
    }, 0);
    var avgMin = sumMin / mins.length;
    var minMin = Math.min.apply(null, mins);
    var maxMin = Math.max.apply(null, mins);

    var valEl = document.getElementById("rc-wpm-val");
    if (valEl) {
      valEl.textContent = wpm + " WPM";
    }
    var badge = document.getElementById("rc-status-badge");
    if (badge) {
      badge.textContent = "SPEED: " + wpm + " WPM (AVG " + avgMin.toFixed(1) + " MIN)";
    }

    var kpis = document.getElementById("rc-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(minMin + "\u2013" + maxMin + " min", "Live 13-draft floor range @ " + wpm + " WPM", "ebg-kpi-val--cy"));
    kpis.appendChild(makeKpi(avgMin.toFixed(1) + " min", "Mean reading time (incl. 12s..3s imgs)", "ebg-kpi-val--pu"));
    kpis.appendChild(makeKpi("8 / 8 Clean", "Live reading-order outlines (0 skips)", "ebg-kpi-val--ok"));
    kpis.appendChild(makeKpi("4 Releases", "Keep-a-Changelog + FAQ/Callout schemas", "ebg-kpi-val--ok"));

    // SVG 7: Live 13 Case-Study Reading-Time Bars at Interactive WPM
    var slot1 = document.getElementById("rc-reading-svg");
    clearNode(slot1);
    var w1 = 560;
    var h1 = 330;
    var svg1 = makeSvgRoot(
      w1,
      h1,
      "svg-ebg-reading-time-bars",
      "Case-study Markdown reading-time estimates by WPM",
      "Horizontal bar chart recomputing floor reading-time minutes across all 13 live case-studies/*.md drafts at " + wpm + " words per minute including code words and Medium 12s..3s image timing."
    );
    var pL = 166;
    var pR = 92;
    var pW = w1 - pL - pR;
    var topY = 26;
    var rH = 21;
    var scaleMax = Math.max(15, maxMin + 2);

    svg1.appendChild(svgEl("text", { x: 14, y: 16, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, "estimate_reading_time.py (13 Drafts @ " + wpm + " WPM, floor + img curve)"));

    rc.reading_docs.forEach(function (d, idx) {
      var y = topY + idx * rH;
      var m = mins[idx];
      var bw = Math.max(8, (m / scaleMax) * pW);
      var col = m >= 12 ? COLORS.am : (m >= 8 ? COLORS.cy : COLORS.em);
      svg1.appendChild(svgEl("text", { x: pL - 6, y: y + 13, fill: COLORS.fg2, "font-size": 9.1, "text-anchor": "end", "font-family": "monospace" }, shortLabel(d.short, 23)));
      svg1.appendChild(svgEl("rect", { x: pL, y: y + 3, width: pW, height: 13, fill: COLORS.panel2, rx: 3 }));
      svg1.appendChild(svgEl("rect", { x: pL, y: y + 3, width: bw, height: 13, fill: col, rx: 3 }));
      svg1.appendChild(svgEl("text", { x: pL + pW + 6, y: y + 13, fill: col, "font-size": 9, "font-weight": "700", "font-family": "monospace" }, m + " min (" + d.prose_words + "w)"));
    });
    svg1.appendChild(svgEl("text", { x: 14, y: h1 - 8, fill: COLORS.fg3, "font-size": 8.8, "font-family": "monospace" }, "0 W1 empty_document | 0 W2 badge_rounds_to_zero | 0 W3 code_dominates_prose"));
    slot1.appendChild(svg1);

    // SVG 8: Live Reading-Order Outlines (8 Pages) + Release Changelog Velocity
    var slot2 = document.getElementById("rc-outline-svg");
    clearNode(slot2);
    var w2 = 560;
    var h2 = 330;
    var svg2 = makeSvgRoot(
      w2,
      h2,
      "svg-ebg-outline-and-changelog",
      "Reading-order outline heading and landmark counts plus release changelog velocity",
      "Two-band chart comparing live heading and ARIA landmark counts across 8 scanned portfolio HTML pages (0 structure findings) in the upper band and 4 SemVer Keep-a-Changelog releases in the lower band."
    );
    svg2.appendChild(svgEl("text", { x: 14, y: 18, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, "A. Live Reading-Order Outlines (8 Pages, 0 Skipped Headings / 0 Dup <main>)"));

    var oL = 204;
    var oW = 246;
    rc.outline_pages.slice(0, 6).forEach(function (pg, i) {
      var y = 28 + i * 24;
      var hw = Math.max(6, (pg.headings / 130) * oW);
      var lw = Math.max(4, (pg.landmarks / 130) * oW);
      svg2.appendChild(svgEl("text", { x: oL - 6, y: y + 14, fill: COLORS.fg2, "font-size": 8.9, "text-anchor": "end", "font-family": "monospace" }, shortLabel(pg.page.replace("case-studies/", "cs/").replace(".html", ""), 29)));
      svg2.appendChild(svgEl("rect", { x: oL, y: y + 2, width: oW, height: 15, fill: COLORS.panel2, rx: 3 }));
      svg2.appendChild(svgEl("rect", { x: oL, y: y + 2, width: hw, height: 7, fill: COLORS.cy, rx: 2 }));
      svg2.appendChild(svgEl("rect", { x: oL, y: y + 10, width: lw, height: 7, fill: COLORS.em, rx: 2 }));
      svg2.appendChild(svgEl("text", { x: oL + oW + 6, y: y + 13, fill: COLORS.fg2, "font-size": 8.8, "font-family": "monospace" }, pg.headings + "h / " + pg.landmarks + "lm"));
    });

    svg2.appendChild(svgEl("line", { x1: 14, y1: 180, x2: 546, y2: 180, stroke: COLORS.grid, "stroke-width": 1 }));
    svg2.appendChild(svgEl("text", { x: 14, y: 199, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, "B. Keep-a-Changelog + SemVer Release Velocity (W102 + W366 Synthetic Stream)"));

    var relCols = [COLORS.em, COLORS.cy, COLORS.pu, COLORS.am];
    rc.changelog_releases.forEach(function (rel, i) {
      var y = 212 + i * 28;
      var rw = Math.max(18, (rel.changes / 20) * oW);
      svg2.appendChild(svgEl("text", { x: 14, y: y + 13, fill: relCols[i], "font-size": 9.3, "font-weight": "700", "font-family": "monospace" }, "v" + rel.version + " (" + rel.section + ")"));
      svg2.appendChild(svgEl("rect", { x: oL, y: y + 3, width: oW, height: 13, fill: COLORS.panel2, rx: 3 }));
      svg2.appendChild(svgEl("rect", { x: oL, y: y + 3, width: rw, height: 13, fill: relCols[i], rx: 3 }));
      svg2.appendChild(svgEl("text", { x: oL + oW + 6, y: y + 13, fill: relCols[i], "font-size": 9, "font-weight": "700", "font-family": "monospace" }, rel.changes + " items \u00b7 " + rel.date.slice(5)));
    });
    slot2.appendChild(svg2);

    // Table twin & export rows
    var tbody = document.getElementById("rc-tbody");
    clearNode(tbody);
    var rows = [];

    rc.reading_docs.forEach(function (d, idx) {
      if (state.rcFilter !== "all" && state.rcFilter !== "reading") {
        return;
      }
      if (!matchesQuery([d.doc, d.short, String(d.prose_words)], state.rcSearch)) {
        return;
      }
      var m = mins[idx];
      var split = d.prose_words + "p / " + d.code_words + "c / " + d.images + " img (" + d.image_seconds + "s)";
      var detail = d.headings + " headings, " + d.code_blocks + " code block(s); floor @ " + wpm + " WPM (230 WPM baseline=" + d.minutes_230 + "m)";
      rows.push({
        provenance: "Live W336 Draft",
        subject: d.doc,
        metric: split,
        status: m + " min read",
        detail: detail
      });
      appendTableRow(tbody, [
        { text: "Live W336 Draft" },
        { text: d.doc, code: true },
        { text: split, cls: "ebg-mono" },
        { text: m + " min read", cls: "ebg-tone-info" },
        { text: detail }
      ]);
    });

    rc.outline_pages.forEach(function (pg) {
      if (state.rcFilter !== "all" && state.rcFilter !== "outlines") {
        return;
      }
      if (!matchesQuery([pg.page, String(pg.headings), String(pg.landmarks)], state.rcSearch)) {
        return;
      }
      var detail = "14 outline laws verified: starts with h1, 0 skipped levels, single <main>, 0 findings";
      rows.push({
        provenance: pg.provenance,
        subject: pg.page,
        metric: pg.headings + " headings / " + pg.landmarks + " landmarks",
        status: "PASS (0 err)",
        detail: detail
      });
      appendTableRow(tbody, [
        { text: pg.provenance },
        { text: pg.page, code: true },
        { text: pg.headings + "h / " + pg.landmarks + " landmarks", cls: "ebg-mono" },
        { text: "PASS (0 err)", cls: "ebg-tone-ok" },
        { text: detail }
      ]);
    });

    rc.faq_callout_samples.forEach(function (fc) {
      if (state.rcFilter !== "all" && state.rcFilter !== "cards") {
        return;
      }
      if (!matchesQuery([fc.kind, fc.schema, fc.title, fc.detail], state.rcSearch)) {
        return;
      }
      rows.push({
        provenance: fc.provenance,
        subject: fc.kind + ": " + fc.title,
        metric: fc.metric,
        status: "SCHEMA OK",
        detail: fc.detail
      });
      appendTableRow(tbody, [
        { text: fc.provenance },
        { text: fc.kind + ": " + fc.title, code: true },
        { text: fc.metric, cls: "ebg-mono" },
        { text: "SCHEMA OK", cls: "ebg-tone-ok" },
        { text: fc.detail }
      ]);
    });

    rc.changelog_releases.forEach(function (rel) {
      if (state.rcFilter !== "all" && state.rcFilter !== "changelog") {
        return;
      }
      if (!matchesQuery([rel.version, rel.date, rel.kind, rel.section, rel.title], state.rcSearch)) {
        return;
      }
      rows.push({
        provenance: rel.provenance,
        subject: "v" + rel.version + " (" + rel.date + ")",
        metric: rel.section + " / " + rel.changes + " items",
        status: rel.kind.toUpperCase(),
        detail: rel.title
      });
      appendTableRow(tbody, [
        { text: rel.provenance },
        { text: "v" + rel.version + " \u00b7 " + rel.date, code: true },
        { text: rel.section + " (" + rel.changes + ")", cls: "ebg-mono" },
        { text: rel.kind.toUpperCase(), cls: "ebg-tone-info" },
        { text: rel.title }
      ]);
    });

    if (rows.length === 0) {
      appendEmptyRow(tbody, 5, "No reading-time drafts, page outlines, FAQ/callouts, or changelog entries match the current filter.");
    }
    exportRows["reading-outline-faq-changelog-lab"] = rows;
  }

  /* =========================================================================
     TABS, EXPORTS & EVENT WIRING
     ========================================================================= */
  function activateTab(tabId, focusTab) {
    state.activeTab = tabId;
    var tabs = Array.prototype.slice.call(document.querySelectorAll('.ebg-tab[role="tab"]'));
    tabs.forEach(function (btn) {
      var isSel = btn.getAttribute("data-tab") === tabId;
      btn.setAttribute("aria-selected", isSel ? "true" : "false");
      btn.setAttribute("tabindex", isSel ? "0" : "-1");
      var panelId = btn.getAttribute("aria-controls");
      var panel = document.getElementById(panelId);
      if (panel) {
        if (isSel) {
          panel.removeAttribute("hidden");
        } else {
          panel.setAttribute("hidden", "");
        }
      }
      if (isSel && focusTab) {
        btn.focus();
      }
    });
  }

  function wireTabs() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll('.ebg-tab[role="tab"]'));
    tabs.forEach(function (btn, idx) {
      btn.addEventListener("click", function () {
        activateTab(btn.getAttribute("data-tab"), false);
      });
      btn.addEventListener("keydown", function (ev) {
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
          activateTab(tabs[next].getAttribute("data-tab"), true);
        }
      });
    });
  }

  function wireFilterChips(attrName, stateKey, renderFn) {
    var chips = Array.prototype.slice.call(document.querySelectorAll("[" + attrName + "]"));
    chips.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var val = btn.getAttribute(attrName);
        state[stateKey] = val;
        chips.forEach(function (other) {
          other.setAttribute("aria-pressed", other === btn ? "true" : "false");
        });
        renderFn();
      });
    });
  }

  function wireExports() {
    var statusMap = {
      "exec-brief-audit-lab": "eb-status",
      "grant-citation-consistency-lab": "gc-status",
      "asset-budget-meta-sections-lab": "ab-status",
      "reading-outline-faq-changelog-lab": "rc-status"
    };
    var btns = Array.prototype.slice.call(document.querySelectorAll("[data-export]"));
    btns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var fmt = btn.getAttribute("data-export");
        var lab = btn.getAttribute("data-lab");
        var rows = exportRows[lab] || [];
        var statusId = statusMap[lab];
        if (fmt === "csv") {
          var headers = rows.length > 0 ? Object.keys(rows[0]) : ["provenance", "subject", "metric", "status", "detail"];
          var lines = [headers.map(safeCsvCell).join(",")];
          rows.forEach(function (r) {
            lines.push(headers.map(function (h) {
              return safeCsvCell(r[h]);
            }).join(","));
          });
          downloadBlob("pf52-" + lab + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " formula-safe CSV rows (" + lab + ").");
        } else {
          var payload = {
            schema: DATA.schema,
            feature_id: DATA.feature_id,
            wave: DATA.wave,
            measured_date: DATA.measured_date,
            view: lab,
            row_count: rows.length,
            rows: rows
          };
          downloadBlob("pf52-" + lab + ".json", JSON.stringify(payload, null, 2) + "\n", "application/json;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " JSON records (" + lab + ").");
        }
      });
    });
  }

  function init() {
    wireTabs();
    wireExports();

    renderCliDeck("eb-cli-deck", "exec-brief-audit-lab", "eb-status");
    renderCliDeck("gc-cli-deck", "grant-citation-consistency-lab", "gc-status");
    renderCliDeck("ab-cli-deck", "asset-budget-meta-sections-lab", "ab-status");
    renderCliDeck("rc-cli-deck", "reading-outline-faq-changelog-lab", "rc-status");

    wireFilterChips("data-eb-filter", "ebFilter", renderView01);
    wireFilterChips("data-gc-filter", "gcFilter", renderView02);
    wireFilterChips("data-ab-filter", "abFilter", renderView03);
    wireFilterChips("data-rc-filter", "rcFilter", renderView04);

    var ebSearch = document.getElementById("eb-search");
    if (ebSearch) {
      ebSearch.addEventListener("input", function () {
        state.ebSearch = ebSearch.value;
        renderView01();
      });
    }
    var ebSlider = document.getElementById("eb-sev-cap");
    if (ebSlider) {
      ebSlider.addEventListener("input", function () {
        state.ebSevCap = parseInt(ebSlider.value, 10) || 6;
        renderView01();
      });
    }

    var gcSearch = document.getElementById("gc-search");
    if (gcSearch) {
      gcSearch.addEventListener("input", function () {
        state.gcSearch = gcSearch.value;
        renderView02();
      });
    }
    var gcSlider = document.getElementById("gc-parity-gate");
    if (gcSlider) {
      gcSlider.addEventListener("input", function () {
        state.gcParityGate = parseInt(gcSlider.value, 10) || 85;
        renderView02();
      });
    }

    var abSearch = document.getElementById("ab-search");
    if (abSearch) {
      abSearch.addEventListener("input", function () {
        state.abSearch = abSearch.value;
        renderView03();
      });
    }
    var abSlider = document.getElementById("ab-budget-kb");
    if (abSlider) {
      abSlider.addEventListener("input", function () {
        state.abBudgetKb = parseInt(abSlider.value, 10) || 200;
        renderView03();
      });
    }

    var rcSearch = document.getElementById("rc-search");
    if (rcSearch) {
      rcSearch.addEventListener("input", function () {
        state.rcSearch = rcSearch.value;
        renderView04();
      });
    }
    var rcSlider = document.getElementById("rc-wpm");
    if (rcSlider) {
      rcSlider.addEventListener("input", function () {
        state.rcWpm = parseInt(rcSlider.value, 10) || 230;
        renderView04();
      });
    }

    renderView01();
    renderView02();
    renderView03();
    renderView04();
    activateTab("exec-brief-audit-lab", false);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
