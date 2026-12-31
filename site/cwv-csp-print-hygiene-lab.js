/* cwv-csp-print-hygiene-lab.js -- PF-47 / W99-2 zero-CDN interactive controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.CWV_CSP_PRINT_HYGIENE_DATA;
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
    activeTab: "cwv-svg-font-lab",
    cwvFilter: "all",
    cwvSearch: "",
    cwvLcpGate: 2500,
    cspFilter: "all",
    cspSearch: "",
    cspTolGate: 0,
    pmfFilter: "all",
    pmfSearch: "",
    pmfContrastFloor: 4.5,
    vmtFilter: "all",
    vmtSearch: "",
    vmtTailTol: 10
  };

  var exportRows = {
    "cwv-svg-font-lab": [],
    "csp-headers-robots-lab": [],
    "print-motion-contrast-focus-lab": [],
    "vtt-manifest-read-trend-lab": []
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
    var card = el("div", "ccp-kpi");
    card.appendChild(el("span", "ccp-kpi-val" + (toneClass ? " " + toneClass : ""), value));
    card.appendChild(el("span", "ccp-kpi-label", label));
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

  function appendTableRow(tbody, cells) {
    var tr = el("tr");
    cells.forEach(function (c) {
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

  /* ================= VIEW 01: CWV, Inline-SVG & Font-Preload Envelope ================= */
  function renderCwvSvgFont() {
    var cfg = DATA.cwv_svg_font;
    var q = state.cwvSearch.trim().toLowerCase();
    var lcpGate = state.cwvLcpGate;

    var onBudgetCount = cfg.snapshots.filter(function (s) {
      return s.lcp_ms <= lcpGate && s.cls <= cfg.budgets.cls && s.inp_ms <= cfg.budgets.inp_ms && s.bytes <= cfg.budgets.bytes;
    }).length;

    var badge = document.getElementById("cwv-status-badge");
    if (badge) {
      badge.textContent = "LCP <= " + lcpGate + "ms -> " + onBudgetCount + "/3 ON-BUDGET";
    }

    var kpis = document.getElementById("cwv-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(onBudgetCount + " / 3 ON-BUDGET", "CWV snapshots @ LCP <=" + lcpGate + "ms", onBudgetCount >= 2 ? "ccp-kpi-val--ok" : "ccp-kpi-val--rd"));
    kpis.appendChild(makeKpi("2,400ms / 0.04 / 180ms", "Single-origin audit (3/3 GOOD)", "ccp-kpi-val--cy"));
    kpis.appendChild(makeKpi("453B vs 16,511B", "Inline SVG clean vs defective (8 laws)", "ccp-kpi-val--am"));
    kpis.appendChild(makeKpi(cfg.preload_font_live.pages_scanned + " pages / 0 err", "Live site preload & font budget", "ccp-kpi-val--ok"));

    renderCwvSnapshotsSvg(cfg, lcpGate);
    renderSvgFontEnvelopeSvg(cfg);

    var rows = [];
    cfg.snapshots.forEach(function (s) {
      var lcpPass = s.lcp_ms <= lcpGate;
      var allPass = lcpPass && s.cls <= cfg.budgets.cls && s.inp_ms <= cfg.budgets.inp_ms && s.bytes <= cfg.budgets.bytes;
      rows.push({
        group: "cwv_snap",
        axis: "CWV Snapshot",
        target: s.label,
        measured: "LCP " + s.lcp_ms + "ms, CLS " + s.cls.toFixed(2) + ", INP " + s.inp_ms + "ms, " + Math.round(s.bytes / 1000) + "KB",
        ceiling: "LCP <=" + lcpGate + "ms / CLS <=0.10 / INP <=200ms",
        status: allPass ? "ON-BUDGET" : (lcpPass ? "METRIC OVER" : "LCP BREACH"),
        tone: allPass ? "ccp-tone-ok" : "ccp-tone-err",
        detail: s.provenance
      });
    });

    cfg.inline_svg_budget.findings_list.forEach(function (f) {
      rows.push({
        group: "svg_law",
        axis: "Inline-SVG Law",
        target: f.law + " " + f.kind + " (L" + f.line + ")",
        measured: "defective.html",
        ceiling: "4,096B SVG / 16,384B page",
        status: "FAIL (" + f.law + ")",
        tone: "ccp-tone-err",
        detail: f.detail
      });
    });

    rows.push({
      group: "preload_live",
      axis: "Live Preload/Font",
      target: "site/ (" + cfg.preload_font_live.pages_scanned + " HTML pages)",
      measured: "0 findings / 0B webfonts",
      ceiling: "Hero <=300KB / Font <=150KB",
      status: "PASS (rc=0)",
      tone: "ccp-tone-ok",
      detail: cfg.preload_font_live.provenance
    });
    rows.push({
      group: "preload_live",
      axis: "Live Preload Advisory",
      target: "jepa-vs-llm-eval-translation-matrix.html",
      measured: "1 advisory (hero_budget_unknown)",
      ceiling: "Advisory only (non-blocking)",
      status: "ADVISORY",
      tone: "ccp-tone-warn",
      detail: cfg.preload_font_live.advisory_detail
    });

    var filtered = rows.filter(function (r) {
      if (state.cwvFilter !== "all" && r.group !== state.cwvFilter) {
        return false;
      }
      if (q) {
        var hay = (r.axis + " " + r.target + " " + r.measured + " " + r.status + " " + r.detail).toLowerCase();
        return hay.indexOf(q) !== -1;
      }
      return true;
    });

    exportRows["cwv-svg-font-lab"] = filtered;

    var tbody = document.getElementById("cwv-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "ccp-empty", "No matching CWV, inline-SVG, or preload records.");
      td.setAttribute("colspan", "6");
      tr.appendChild(td);
      tbody.appendChild(tr);
    } else {
      filtered.forEach(function (r) {
        appendTableRow(tbody, [
          { text: r.axis, cls: "ccp-mono" },
          { text: r.target, code: true },
          { text: r.measured, cls: "ccp-mono" },
          { text: r.ceiling, cls: "ccp-mono" },
          { text: r.status, cls: r.tone },
          { text: r.detail }
        ]);
      });
    }

    var docsTbody = document.getElementById("cwv-docs-tbody");
    clearNode(docsTbody);
    appendTableRow(docsTbody, [
      { text: "core_web_vitals_budget_md.py (LCP)", code: true },
      { text: cfg.single_audit.lcp_ms + " ms", cls: "ccp-mono" },
      { text: "<= " + lcpGate + " ms", cls: "ccp-mono" },
      { text: "0 findings", cls: "ccp-mono" },
      { text: cfg.single_audit.lcp_ms <= lcpGate ? "GOOD / WITHIN" : "OVER GATE", cls: cfg.single_audit.lcp_ms <= lcpGate ? "ccp-tone-ok" : "ccp-tone-err" }
    ]);
    appendTableRow(docsTbody, [
      { text: "core_web_vitals_budget_md.py (CLS / INP)", code: true },
      { text: "CLS 0.04 / INP 180 ms", cls: "ccp-mono" },
      { text: "CLS <=0.10 / INP <=200 ms", cls: "ccp-mono" },
      { text: "0 findings", cls: "ccp-mono" },
      { text: "GOOD / WITHIN", cls: "ccp-tone-ok" }
    ]);
    cfg.inline_svg_budget.documents.forEach(function (doc) {
      appendTableRow(docsTbody, [
        { text: "inline_svg_budget/" + doc.name, code: true },
        { text: doc.svgs + " SVGs (" + doc.svg_bytes + " B)", cls: "ccp-mono" },
        { text: "<= 16,384 B page / 4,096 B SVG", cls: "ccp-mono" },
        { text: doc.findings + " findings / " + doc.advisories + " adv", cls: "ccp-mono" },
        { text: doc.status, cls: doc.status === "PASS" ? "ccp-tone-ok" : "ccp-tone-err" }
      ]);
    });
  }

  function renderCwvSnapshotsSvg(cfg, lcpGate) {
    var slot = document.getElementById("cwv-snapshots-svg");
    clearNode(slot);
    var w = 560;
    var h = 250;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-cwv-snapshots",
      "Core Web Vitals Snapshot LCP, INP and Transfer Progression vs Interactive LCP Gate",
      "Horizontal grouped bars showing LCP milliseconds across 3 synthetic snapshots compared against the interactive LCP gate of " + lcpGate + " ms."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var padL = 132;
    var padR = 64;
    var padT = 32;
    var plotW = w - padL - padR;
    var maxMs = 3500;

    svg.appendChild(svgEl("text", { x: padL, y: 18, fill: COLORS.fg2, "font-size": 11, "font-family": "ui-monospace, monospace" }, "LCP (ms) vs interactive gate (" + lcpGate + "ms) & INP/CLS badges"));

    [0, 1000, 2000, 2500, 3000, 3500].forEach(function (tick) {
      var x = padL + (tick / maxMs) * plotW;
      svg.appendChild(svgEl("line", { x1: x, y1: padT, x2: x, y2: 192, stroke: COLORS.grid, "stroke-width": 1 }));
      svg.appendChild(svgEl("text", { x: x, y: 208, fill: COLORS.fg3, "font-size": 9.5, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, tick + "ms"));
    });

    cfg.snapshots.forEach(function (s, idx) {
      var y = padT + 14 + idx * 52;
      var bw = Math.min(plotW, (s.lcp_ms / maxMs) * plotW);
      var pass = s.lcp_ms <= lcpGate;
      svg.appendChild(svgEl("text", { x: padL - 8, y: y + 14, fill: COLORS.fg, "font-size": 11, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, s.short));
      svg.appendChild(svgEl("rect", { x: padL, y: y, width: bw, height: 20, rx: 4, fill: pass ? COLORS.em : COLORS.rd, opacity: 0.88 }));
      svg.appendChild(svgEl("text", { x: padL + bw + 6, y: y + 14, fill: pass ? COLORS.em : COLORS.rd, "font-size": 10.5, "font-weight": 700, "font-family": "ui-monospace, monospace" }, s.lcp_ms + "ms"));
      svg.appendChild(svgEl("text", { x: padL, y: y + 34, fill: COLORS.fg3, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "CLS " + s.cls.toFixed(2) + " | INP " + s.inp_ms + "ms | " + Math.round(s.bytes / 1000) + "KB"));
    });

    var gateX = padL + (lcpGate / maxMs) * plotW;
    svg.appendChild(svgEl("line", { x1: gateX, y1: padT - 4, x2: gateX, y2: 196, stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "5 4" }));
    svg.appendChild(svgEl("text", { x: Math.min(w - 52, gateX), y: 230, fill: COLORS.am, "font-size": 10, "font-weight": 700, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, "GATE " + lcpGate + "ms"));

    slot.appendChild(svg);
  }

  function renderSvgFontEnvelopeSvg(cfg) {
    var slot = document.getElementById("cwv-svg-font-svg");
    clearNode(slot);
    var w = 560;
    var h = 250;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-svg-font-envelope",
      "Inline-SVG Per-Element Byte Budget and Live 130-Page Preload Font Envelope",
      "Bar chart of inline SVG byte sizes from clean.html and defective.html against the 4,096 byte single-SVG ceiling alongside live 130-page zero-finding preload and font budget summary."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var bars = cfg.inline_svg_budget.bars;
    var maxB = 10500;
    var padL = 44;
    var padT = 30;
    var plotW = 330;
    var plotH = 148;

    svg.appendChild(svgEl("text", { x: padL, y: 18, fill: COLORS.fg2, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "Inline-SVG bytes vs 4,096B D5 ceiling"));

    var capY = padT + plotH - (4096 / maxB) * plotH;
    svg.appendChild(svgEl("line", { x1: padL, y1: capY, x2: padL + plotW, y2: capY, stroke: COLORS.am, "stroke-width": 1.6, "stroke-dasharray": "4 3" }));
    svg.appendChild(svgEl("text", { x: padL + plotW - 2, y: capY - 4, fill: COLORS.am, "font-size": 9, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, "4,096B cap"));

    var step = plotW / bars.length;
    bars.forEach(function (b, idx) {
      var bh = Math.max(4, (b.bytes / maxB) * plotH);
      var bx = padL + idx * step + 5;
      var by = padT + plotH - bh;
      var fill = b.bytes > 4096 ? COLORS.rd : (b.doc === "clean.html" ? COLORS.em : COLORS.cy);
      svg.appendChild(svgEl("rect", { x: bx, y: by, width: step - 10, height: bh, rx: 3, fill: fill, opacity: 0.88 }));
      svg.appendChild(svgEl("text", { x: bx + (step - 10) / 2, y: padT + plotH + 14, fill: COLORS.fg3, "font-size": 8.5, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, String(idx + 1)));
    });
    svg.appendChild(svgEl("text", { x: padL, y: padT + plotH + 30, fill: COLORS.fg3, "font-size": 9, "font-family": "ui-monospace, monospace" }, "1-3: clean.html (453B) | 4-9: defective.html (16,511B, #7=9,890B D5)"));

    // Right panel: Live 130-page preload/font scorecard
    var rx = 392;
    svg.appendChild(svgEl("rect", { x: rx, y: 24, width: 154, height: 196, rx: 10, fill: COLORS.panel2, stroke: COLORS.grid }));
    svg.appendChild(svgEl("text", { x: rx + 12, y: 46, fill: COLORS.cy, "font-size": 10.5, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "LIVE SITE SCAN"));
    svg.appendChild(svgEl("text", { x: rx + 12, y: 78, fill: COLORS.em, "font-size": 22, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "130 / 130"));
    svg.appendChild(svgEl("text", { x: rx + 12, y: 96, fill: COLORS.fg2, "font-size": 10, "font-family": "ui-monospace, monospace" }, "HTML pages clean"));
    svg.appendChild(svgEl("text", { x: rx + 12, y: 124, fill: COLORS.em, "font-size": 13, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "0 Findings"));
    svg.appendChild(svgEl("text", { x: rx + 12, y: 146, fill: COLORS.cy, "font-size": 12, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "0 B Webfonts"));
    svg.appendChild(svgEl("text", { x: rx + 12, y: 168, fill: COLORS.am, "font-size": 10, "font-family": "ui-monospace, monospace" }, "1 Advisory (data-URI)"));
    svg.appendChild(svgEl("text", { x: rx + 12, y: 192, fill: COLORS.fg3, "font-size": 9, "font-family": "ui-monospace, monospace" }, "Cap: 300KB hero/150KB"));

    slot.appendChild(svg);
  }

  /* ================= VIEW 02: CSP Policy, Security Headers & Robots Crawl-Trap Gate ================= */
  function renderCspHeadersRobots() {
    var cfg = DATA.csp_headers_robots;
    var q = state.cspSearch.trim().toLowerCase();
    var tol = state.cspTolGate;

    var passingProfiles = cfg.security_headers.profiles.filter(function (p) {
      return p.findings <= tol;
    }).length;

    var badge = document.getElementById("csp-status-badge");
    if (badge) {
      badge.textContent = "GATE <=" + tol + " FINDS -> " + passingProfiles + "/10 PROFILES PASS";
    }

    var kpis = document.getElementById("csp-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(cfg.csp_policy.directives_count + " Directives / 0 Err", "Strict static-site CSP policy", "ccp-kpi-val--ok"));
    kpis.appendChild(makeKpi(passingProfiles + " / 10 Pass @ <=" + tol, "Security-header fixture profiles", passingProfiles >= 5 ? "ccp-kpi-val--cy" : "ccp-kpi-val--am"));
    kpis.appendChild(makeKpi("14 Finds / 8 Adv", "check_security_headers.py fixtures", "ccp-kpi-val--rd"));
    kpis.appendChild(makeKpi("9 Groups / 0 Traps", "Live site/robots.txt (rc=0 CLEAN)", "ccp-kpi-val--ok"));

    renderCspHeadersSvg(cfg, tol);
    renderRobotsSvg(cfg, tol);

    var rows = [];
    cfg.csp_policy.directives.forEach(function (d) {
      rows.push({
        group: "csp_dir",
        axis: "CSP Directive",
        target: d.name,
        meta: d.sources,
        counts: "0 violations / 0 warnings",
        status: "ENFORCED",
        tone: "ccp-tone-ok",
        detail: d.role
      });
    });

    cfg.security_headers.profiles.forEach(function (p) {
      var pass = p.findings <= tol;
      rows.push({
        group: "header_site",
        axis: "Header Profile",
        target: p.name,
        meta: p.file.split("/").pop(),
        counts: p.findings + " findings / " + p.advisories + " adv",
        status: pass ? "PASS @ GATE" : "BLOCK (" + p.findings + ")",
        tone: pass ? (p.advisories > 0 ? "ccp-tone-warn" : "ccp-tone-ok") : "ccp-tone-err",
        detail: p.issue
      });
    });

    cfg.robots_crawl_traps.drafts.forEach(function (d) {
      var pass = d.findings <= tol;
      rows.push({
        group: "robots_doc",
        axis: "Robots Draft",
        target: d.name,
        meta: d.groups + " groups / " + d.rules + " rules",
        counts: d.findings + " findings (" + d.laws + ")",
        status: pass ? "PASS @ GATE" : "TRAP (" + d.findings + ")",
        tone: pass ? "ccp-tone-ok" : "ccp-tone-err",
        detail: d.detail
      });
    });

    var filtered = rows.filter(function (r) {
      if (state.cspFilter !== "all" && r.group !== state.cspFilter) {
        return false;
      }
      if (q) {
        var hay = (r.axis + " " + r.target + " " + r.meta + " " + r.counts + " " + r.status + " " + r.detail).toLowerCase();
        return hay.indexOf(q) !== -1;
      }
      return true;
    });

    exportRows["csp-headers-robots-lab"] = filtered;

    var tbody = document.getElementById("csp-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "ccp-empty", "No matching CSP directives, header profiles, or robots drafts.");
      td.setAttribute("colspan", "6");
      tr.appendChild(td);
      tbody.appendChild(tr);
    } else {
      filtered.forEach(function (r) {
        appendTableRow(tbody, [
          { text: r.axis, cls: "ccp-mono" },
          { text: r.target, code: true },
          { text: r.meta, cls: "ccp-mono" },
          { text: r.counts, cls: "ccp-mono" },
          { text: r.status, cls: r.tone },
          { text: r.detail }
        ]);
      });
    }

    var hdrTbody = document.getElementById("csp-header-tbody");
    clearNode(hdrTbody);
    cfg.csp_policy.directives.forEach(function (d) {
      appendTableRow(hdrTbody, [
        { text: d.name, code: true },
        { text: d.sources, cls: "ccp-mono" },
        { text: d.role }
      ]);
    });
  }

  function renderCspHeadersSvg(cfg, tol) {
    var slot = document.getElementById("csp-headers-svg");
    clearNode(slot);
    var w = 560;
    var h = 250;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-csp-headers-matrix",
      "Security Header Profile Findings and Advisories Across 10 Fixture Profiles",
      "Horizontal stacked bar chart of findings and advisories across 10 security-header profiles evaluated against the max-findings gate of " + tol + "."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var profiles = cfg.security_headers.profiles;
    var padL = 152;
    var plotW = 350;
    var maxCount = 5;

    svg.appendChild(svgEl("text", { x: padL, y: 16, fill: COLORS.fg2, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "Findings (rose/emerald) + Advisories (amber) | Gate <=" + tol));

    profiles.forEach(function (p, idx) {
      var y = 26 + idx * 21;
      var fW = (p.findings / maxCount) * plotW;
      var aW = (p.advisories / maxCount) * plotW;
      var pass = p.findings <= tol;

      svg.appendChild(svgEl("text", { x: padL - 8, y: y + 12, fill: pass ? COLORS.fg : COLORS.rd, "font-size": 10, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, shortLabel(p.name, 22)));
      svg.appendChild(svgEl("rect", { x: padL, y: y + 2, width: plotW, height: 12, rx: 3, fill: COLORS.panel2 }));
      if (fW > 0) {
        svg.appendChild(svgEl("rect", { x: padL, y: y + 2, width: fW, height: 12, rx: 3, fill: pass ? COLORS.cy : COLORS.rd }));
      }
      if (aW > 0) {
        svg.appendChild(svgEl("rect", { x: padL + fW, y: y + 2, width: aW, height: 12, rx: 3, fill: COLORS.am, opacity: 0.85 }));
      }
      svg.appendChild(svgEl("text", { x: padL + plotW + 8, y: y + 12, fill: pass ? COLORS.em : COLORS.rd, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, p.findings + "F/" + p.advisories + "A"));
    });

    slot.appendChild(svg);
  }

  function renderRobotsSvg(cfg, tol) {
    var slot = document.getElementById("csp-robots-svg");
    clearNode(slot);
    var w = 560;
    var h = 250;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-robots-crawl-gate",
      "Live site/robots.txt vs Synthetic Crawl-Trap Draft Findings",
      "Comparison chart of live site/robots.txt with 9 user-agent groups and 0 traps against clean.txt, missing_sitemap.txt (T5), and trap.txt (7 findings T1 through T7)."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    svg.appendChild(svgEl("text", { x: 20, y: 20, fill: COLORS.fg2, "font-size": 11, "font-family": "ui-monospace, monospace" }, "Robots.txt Crawl-Trap Law Gate (T1-T7) | Live vs Synthetic Drafts"));

    var drafts = cfg.robots_crawl_traps.drafts;
    drafts.forEach(function (d, idx) {
      var y = 38 + idx * 48;
      var pass = d.findings <= tol;
      var barW = Math.max(8, (d.findings / 8) * 260);
      svg.appendChild(svgEl("rect", { x: 18, y: y, width: 524, height: 38, rx: 8, fill: COLORS.panel2, stroke: pass ? COLORS.em : COLORS.rd, "stroke-width": 1.2 }));
      svg.appendChild(svgEl("text", { x: 30, y: y + 16, fill: COLORS.fg, "font-size": 11, "font-weight": 700, "font-family": "ui-monospace, monospace" }, d.name));
      svg.appendChild(svgEl("text", { x: 30, y: y + 30, fill: COLORS.fg3, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, d.groups + " UA groups | " + d.rules + " rules | " + d.laws));
      svg.appendChild(svgEl("rect", { x: 256, y: y + 11, width: d.findings === 0 ? 12 : barW, height: 16, rx: 4, fill: d.findings === 0 ? COLORS.em : (pass ? COLORS.am : COLORS.rd) }));
      svg.appendChild(svgEl("text", { x: 530, y: y + 23, fill: pass ? COLORS.em : COLORS.rd, "font-size": 10.5, "font-weight": 700, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, d.findings === 0 ? "0 TRAPS" : d.findings + " FINDS"));
    });

    svg.appendChild(svgEl("text", { x: 20, y: 240, fill: COLORS.cy, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "Strict CSP compiled: 12 directives (default-src/script-src 'self', object-src/frame-ancestors 'none')"));

    slot.appendChild(svg);
  }

  /* ================= VIEW 03: Print-Media, Reduced-Motion, Contrast & Focus-Outline ================= */
  function renderPrintMotionContrastFocus() {
    var cfg = DATA.print_motion_contrast_focus;
    var q = state.pmfSearch.trim().toLowerCase();
    var floor = state.pmfContrastFloor;

    var passPairs = cfg.contrast_pairs.filter(function (c) {
      return c.ratio >= floor;
    }).length;

    var badge = document.getElementById("pmf-status-badge");
    if (badge) {
      badge.textContent = "FLOOR " + floor.toFixed(1) + ":1 -> " + passPairs + "/" + cfg.contrast_pairs.length + " PASS";
    }

    var kpis = document.getElementById("pmf-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(passPairs + " / " + cfg.contrast_pairs.length + " Pass", "Contrast pairs >= " + floor.toFixed(1) + ":1", passPairs >= 7 ? "ccp-kpi-val--ok" : "ccp-kpi-val--am"));
    kpis.appendChild(makeKpi("66 CSS / 305 Finds", "Live site print-media scan (9 fix)", "ccp-kpi-val--am"));
    kpis.appendChild(makeKpi("4 Motion / 4 Focus", "R1-R3 reduced-motion & K1-K4 order", "ccp-kpi-val--rd"));
    kpis.appendChild(makeKpi("5 OK / 5 Flagged", "WCAG 2.4.7 focus-outline verifier", "ccp-kpi-val--cy"));

    renderContrastRatioSvg(cfg, floor);
    renderPrintMotionFocusBoardSvg(cfg);

    var rows = [];
    cfg.contrast_pairs.forEach(function (c) {
      var pass = c.ratio >= floor;
      rows.push({
        group: "contrast",
        axis: "Contrast Pair",
        target: c.pair,
        source: c.source,
        metric: c.ratio.toFixed(2) + ":1",
        status: pass ? "PASS (>=" + floor.toFixed(1) + ")" : "FAIL (<" + floor.toFixed(1) + ")",
        tone: pass ? "ccp-tone-ok" : "ccp-tone-err",
        detail: c.detail
      });
    });

    cfg.reduced_motion.laws.forEach(function (l) {
      rows.push({
        group: "print_motion",
        axis: "Reduced Motion",
        target: l.law + " " + l.kind,
        source: "check_reduced_motion_example.css",
        metric: l.count + "x",
        status: l.law === "A1" ? "ADVISORY" : "FAIL (" + l.law + ")",
        tone: l.law === "A1" ? "ccp-tone-warn" : "ccp-tone-err",
        detail: l.detail
      });
    });

    cfg.focus_order.findings.forEach(function (f) {
      rows.push({
        group: "focus",
        axis: "Focus Order",
        target: f.law + " " + f.kind,
        source: "check_focus_order_example.html",
        metric: "L" + f.line,
        status: "FAIL (" + f.law + ")",
        tone: "ccp-tone-err",
        detail: f.detail
      });
    });

    cfg.focus_outline.rules.forEach(function (r) {
      var ok = r.verdict === "ok";
      rows.push({
        group: "focus",
        axis: "Focus Outline",
        target: r.selector + " (" + r.kind + ")",
        source: "focus_outline_example.css",
        metric: "L" + r.line,
        status: ok ? "OK (" + r.replacement + ")" : "FLAGGED (WCAG 2.4.7)",
        tone: ok ? "ccp-tone-ok" : "ccp-tone-err",
        detail: ok ? "Visible keyboard focus replacement verified: " + r.replacement : "Removes outline with no visible :focus/:focus-visible replacement"
      });
    });

    var filtered = rows.filter(function (r) {
      if (state.pmfFilter !== "all" && r.group !== state.pmfFilter) {
        return false;
      }
      if (q) {
        var hay = (r.axis + " " + r.target + " " + r.source + " " + r.metric + " " + r.status + " " + r.detail).toLowerCase();
        return hay.indexOf(q) !== -1;
      }
      return true;
    });

    exportRows["print-motion-contrast-focus-lab"] = filtered;

    var tbody = document.getElementById("pmf-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "ccp-empty", "No matching contrast, reduced-motion, or focus rules.");
      td.setAttribute("colspan", "6");
      tr.appendChild(td);
      tbody.appendChild(tr);
    } else {
      filtered.forEach(function (r) {
        appendTableRow(tbody, [
          { text: r.axis, cls: "ccp-mono" },
          { text: r.target, code: true },
          { text: r.source, cls: "ccp-mono" },
          { text: r.metric, cls: "ccp-mono" },
          { text: r.status, cls: r.tone },
          { text: r.detail }
        ]);
      });
    }

    var pTbody = document.getElementById("pmf-print-tbody");
    clearNode(pTbody);
    cfg.print_media.live_breakdown.forEach(function (item) {
      appendTableRow(pTbody, [
        { text: item.kind, code: true },
        { text: String(item.count), cls: "ccp-mono" },
        { text: item.kind === "print_media_missing" ? "1 auxiliary stylesheet missing @media print block" : "Live site/*.css audit (66 files total); PF-47 ships full @media print brief" }
      ]);
    });
  }

  function renderContrastRatioSvg(cfg, floor) {
    var slot = document.getElementById("pmf-contrast-svg");
    clearNode(slot);
    var w = 560;
    var h = 260;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-contrast-ratio-bars",
      "Chart Palette and CSS Token Contrast Ratios vs Interactive WCAG Floor",
      "Horizontal bar chart of 11 contrast ratios from 1.24:1 to 16.27:1 compared against the interactive WCAG floor of " + floor.toFixed(1) + ":1."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var padL = 166;
    var plotW = 326;
    var maxRatio = 17.5;

    svg.appendChild(svgEl("text", { x: padL, y: 16, fill: COLORS.fg2, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "Contrast ratio (:1) vs interactive floor (" + floor.toFixed(1) + ":1)"));

    cfg.contrast_pairs.forEach(function (c, idx) {
      var y = 26 + idx * 20;
      var bw = Math.min(plotW, (c.ratio / maxRatio) * plotW);
      var pass = c.ratio >= floor;
      svg.appendChild(svgEl("text", { x: padL - 8, y: y + 11, fill: COLORS.fg2, "font-size": 9.5, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, shortLabel(c.pair, 24)));
      svg.appendChild(svgEl("rect", { x: padL, y: y + 2, width: bw, height: 11, rx: 3, fill: pass ? (c.ratio >= 7 ? COLORS.em : COLORS.cy) : COLORS.rd, opacity: 0.9 }));
      svg.appendChild(svgEl("text", { x: padL + bw + 6, y: y + 11, fill: pass ? COLORS.em : COLORS.rd, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, c.ratio.toFixed(2) + ":1"));
    });

    var floorX = padL + (floor / maxRatio) * plotW;
    svg.appendChild(svgEl("line", { x1: floorX, y1: 22, x2: floorX, y2: 244, stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "5 3" }));
    svg.appendChild(svgEl("text", { x: floorX + 4, y: 254, fill: COLORS.am, "font-size": 9.5, "font-weight": 700, "font-family": "ui-monospace, monospace" }, floor.toFixed(1) + ":1 FLOOR"));

    slot.appendChild(svg);
  }

  function renderPrintMotionFocusBoardSvg(cfg) {
    var slot = document.getElementById("pmf-board-svg");
    clearNode(slot);
    var w = 560;
    var h = 260;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-print-motion-focus-board",
      "Print-Media, Reduced-Motion, Focus-Order and Focus-Outline Audit Board",
      "Two-column visual summary showing live 66-CSS print-media finding counts on the left and reduced-motion R1-R3, focus-order K1-K4, and focus-outline 5 ok vs 5 flagged counts on the right."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    // Left: live print-media breakdown
    svg.appendChild(svgEl("text", { x: 16, y: 20, fill: COLORS.cy, "font-size": 10.5, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "LIVE 66-CSS PRINT-MEDIA GAPS"));
    cfg.print_media.live_breakdown.forEach(function (item, idx) {
      var y = 34 + idx * 29;
      var bw = Math.max(4, (item.count / 70) * 140);
      svg.appendChild(svgEl("text", { x: 16, y: y + 12, fill: COLORS.fg2, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, shortLabel(item.kind, 21)));
      svg.appendChild(svgEl("rect", { x: 152, y: y + 2, width: bw, height: 13, rx: 3, fill: item.count > 40 ? COLORS.am : COLORS.cy, opacity: 0.85 }));
      svg.appendChild(svgEl("text", { x: 152 + bw + 6, y: y + 12, fill: COLORS.fg, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, String(item.count)));
    });

    // Right: motion + focus + outline cards
    var rx = 336;
    var boxes = [
      { title: "REDUCED MOTION", big: "4 Finds / 1 Adv", sub: "R1 anim, R2x2 trans, R3 query", color: COLORS.am },
      { title: "FOCUS ORDER (HTML)", big: "4 Finds / 1 Adv", sub: "K1 tab=3, K2 onclick, K3, K4", color: COLORS.rd },
      { title: "OUTLINE VERIFIER", big: "5 OK / 5 Flagged", sub: "WCAG 2.4.7 focus-visible check", color: COLORS.em }
    ];
    boxes.forEach(function (b, idx) {
      var y = 26 + idx * 74;
      svg.appendChild(svgEl("rect", { x: rx, y: y, width: 208, height: 64, rx: 10, fill: COLORS.panel2, stroke: b.color, "stroke-width": 1.2 }));
      svg.appendChild(svgEl("text", { x: rx + 12, y: y + 18, fill: COLORS.fg3, "font-size": 9.5, "font-weight": 700, "font-family": "ui-monospace, monospace" }, b.title));
      svg.appendChild(svgEl("text", { x: rx + 12, y: y + 38, fill: b.color, "font-size": 14, "font-weight": 700, "font-family": "ui-monospace, monospace" }, b.big));
      svg.appendChild(svgEl("text", { x: rx + 12, y: y + 54, fill: COLORS.fg2, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, b.sub));
    });

    slot.appendChild(svg);
  }

  /* ================= VIEW 04: VTT, Webmanifest, Reading-Level & Latency/Pass-Rate Trends ================= */
  function renderVttManifestReadTrend() {
    var cfg = DATA.vtt_manifest_read_trend;
    var q = state.vmtSearch.trim().toLowerCase();
    var tol = state.vmtTailTol;

    var regCount = cfg.latency_tail.rows.filter(function (r) {
      return r.p95_pct >= tol || r.p99_pct >= tol;
    }).length;

    var badge = document.getElementById("vmt-status-badge");
    if (badge) {
      badge.textContent = "TAIL GATE +" + tol + "% -> " + regCount + "/6 REGRESSIONS";
    }

    var kpis = document.getElementById("vmt-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(regCount + " / 6 Regressed", "Tail p95/p99 >= +" + tol + "% (+1 unpaired)", regCount > 0 ? "ccp-kpi-val--rd" : "ccp-kpi-val--ok"));
    kpis.appendChild(makeKpi("-7.2pp (within noise)", "r01 95.0% -> r08 87.8% (MAD 4.94pp)", "ccp-kpi-val--am"));
    kpis.appendChild(makeKpi("15 VTT / 10 PWA / 6 MD", "Fixture defect coverage across 8 docs", "ccp-kpi-val--cy"));
    kpis.appendChild(makeKpi("18 CLIs / 8,674L", "358,322B across >=256 tools (Cmd+K 103)", "ccp-kpi-val--pu"));

    renderLatencyTailSvg(cfg, tol);
    renderPassrateVttSvg(cfg);

    var rows = [];
    cfg.latency_tail.rows.forEach(function (r) {
      var reg = r.p95_pct >= tol || r.p99_pct >= tol;
      rows.push({
        group: "latency",
        axis: "Latency Tail Diff",
        target: r.tool,
        base: "p95 " + r.p95_base + "ms / p99 " + r.p99_base + "ms (n=20)",
        metric: "p95 " + (r.p95_pct >= 0 ? "+" : "") + r.p95_pct.toFixed(1) + "% / p99 " + (r.p99_pct >= 0 ? "+" : "") + r.p99_pct.toFixed(1) + "%",
        status: reg ? "REGRESSION (>=" + tol + "%)" : (r.p99_pct < 0 ? "IMPROVED" : "WITHIN TOL"),
        tone: reg ? "ccp-tone-err" : (r.p99_pct < 0 ? "ccp-tone-ok" : "ccp-tone-info"),
        detail: "Candidate p50=" + r.p50_cand + "ms, p95=" + r.p95_cand + "ms, p99=" + r.p99_cand + "ms"
      });
    });

    cfg.pass_rate_trend.runs.forEach(function (run) {
      rows.push({
        group: "passrate",
        axis: "Pass-Rate Run",
        target: run.run,
        base: run.passed + " / " + run.total + " cases",
        metric: run.rate.toFixed(1) + "%",
        status: run.run === "r07" ? "WORST (83.3%)" : (run.run === "r03" ? "BEST (95.6%)" : "WITHIN NOISE"),
        tone: run.run === "r07" ? "ccp-tone-warn" : "ccp-tone-ok",
        detail: "Series endpoint delta -7.2pp vs 4.94pp MAD noise (move_is_real=false)"
      });
    });

    cfg.vtt_syntax.docs.forEach(function (d) {
      rows.push({
        group: "vtt_doc",
        axis: "WebVTT Syntax",
        target: d.file,
        base: d.cues + " cues / " + d.blocks + " blocks",
        metric: d.findings + " finds / " + d.advisories + " adv",
        status: d.status,
        tone: d.status === "PASS" ? "ccp-tone-ok" : "ccp-tone-err",
        detail: "Header: " + d.header + " (check_vtt_syntax.py)"
      });
    });

    cfg.webmanifest.docs.forEach(function (d) {
      rows.push({
        group: "vtt_doc",
        axis: "Webmanifest PWA",
        target: d.file,
        base: d.icons + " icons (" + d.satisfied + " sizes)",
        metric: d.findings + " findings",
        status: d.status,
        tone: d.status === "PASS" ? "ccp-tone-ok" : "ccp-tone-err",
        detail: "Required launcher icons: " + d.required
      });
    });

    cfg.reading_level.docs.forEach(function (d) {
      rows.push({
        group: "vtt_doc",
        axis: "Reading Level",
        target: d.file,
        base: "avg " + d.avg_words + "w / max " + d.longest_words + "w",
        metric: "passive " + d.passive_pct + "% / jargon " + d.jargon_pct + "%",
        status: d.findings === 0 ? "PASS" : "FAIL (" + d.laws + ")",
        tone: d.findings === 0 ? "ccp-tone-ok" : "ccp-tone-err",
        detail: d.findings + " findings (check_reading_level_score.py)"
      });
    });

    var filtered = rows.filter(function (r) {
      if (state.vmtFilter !== "all" && r.group !== state.vmtFilter) {
        return false;
      }
      if (q) {
        var hay = (r.axis + " " + r.target + " " + r.base + " " + r.metric + " " + r.status + " " + r.detail).toLowerCase();
        return hay.indexOf(q) !== -1;
      }
      return true;
    });

    exportRows["vtt-manifest-read-trend-lab"] = filtered;

    var tbody = document.getElementById("vmt-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "ccp-empty", "No matching latency, pass-rate, VTT, manifest, or reading-level records.");
      td.setAttribute("colspan", "6");
      tr.appendChild(td);
      tbody.appendChild(tr);
    } else {
      filtered.forEach(function (r) {
        appendTableRow(tbody, [
          { text: r.axis, cls: "ccp-mono" },
          { text: r.target, code: true },
          { text: r.base, cls: "ccp-mono" },
          { text: r.metric, cls: "ccp-mono" },
          { text: r.status, cls: r.tone },
          { text: r.detail }
        ]);
      });
    }
  }

  function renderLatencyTailSvg(cfg, tol) {
    var slot = document.getElementById("vmt-latency-svg");
    clearNode(slot);
    var w = 560;
    var h = 250;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-latency-tail-diff",
      "Agent Tool Latency Tail Regression Diff (p95 and p99) vs Tolerance Gate",
      "Diverging horizontal bar chart of p99 and p95 latency percentage changes for 6 paired tools compared against the interactive tolerance gate of plus " + tol + " percent."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var zeroX = 270;
    var scale = 5.4; // pixels per 1%
    svg.appendChild(svgEl("text", { x: 18, y: 18, fill: COLORS.fg2, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "p99 delta % (solid) & p95 delta % (marker) | Gate +" + tol + "%"));

    svg.appendChild(svgEl("line", { x1: zeroX, y1: 28, x2: zeroX, y2: 218, stroke: COLORS.fg3, "stroke-width": 1.2 }));
    var gateX = zeroX + tol * scale;
    svg.appendChild(svgEl("line", { x1: gateX, y1: 28, x2: gateX, y2: 218, stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "5 3" }));
    svg.appendChild(svgEl("text", { x: gateX, y: 234, fill: COLORS.am, "font-size": 9.5, "font-weight": 700, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, "+" + tol + "% GATE"));

    cfg.latency_tail.rows.forEach(function (r, idx) {
      var y = 36 + idx * 30;
      var reg = r.p95_pct >= tol || r.p99_pct >= tol;
      var dx = r.p99_pct * scale;
      var bx = dx >= 0 ? zeroX : zeroX + dx;
      var bw = Math.max(4, Math.abs(dx));
      var fill = reg ? COLORS.rd : (r.p99_pct < 0 ? COLORS.em : COLORS.cy);

      svg.appendChild(svgEl("text", { x: 144, y: y + 13, fill: COLORS.fg, "font-size": 10.5, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, r.tool));
      svg.appendChild(svgEl("rect", { x: bx, y: y + 2, width: bw, height: 14, rx: 3, fill: fill, opacity: 0.9 }));

      var p95X = zeroX + r.p95_pct * scale;
      svg.appendChild(svgEl("circle", { cx: p95X, cy: y + 9, r: 3.5, fill: COLORS.fg, stroke: COLORS.bg, "stroke-width": 1 }));

      var labelX = dx >= 0 ? zeroX + bw + 6 : zeroX - bw - 6;
      var anchor = dx >= 0 ? "start" : "end";
      svg.appendChild(svgEl("text", { x: labelX, y: y + 13, fill: fill, "font-size": 9.5, "font-weight": 700, "text-anchor": anchor, "font-family": "ui-monospace, monospace" }, (r.p99_pct >= 0 ? "+" : "") + r.p99_pct.toFixed(1) + "%"));
    });

    svg.appendChild(svgEl("text", { x: 18, y: 238, fill: COLORS.fg3, "font-size": 9, "font-family": "ui-monospace, monospace" }, "+1 unpaired tool: ocr-extract (baseline only)"));
    slot.appendChild(svg);
  }

  function renderPassrateVttSvg(cfg) {
    var slot = document.getElementById("vmt-spark-svg");
    clearNode(slot);
    var w = 560;
    var h = 250;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-passrate-vtt-deck",
      "Eval-Suite 8-Run Pass-Rate Sparkline and VTT, Webmanifest and Reading-Level Findings",
      "Line sparkline of pass rates from r01 at 95.0 percent to r08 at 87.8 percent with MAD noise band of 4.94 percentage points, plus summary finding bars for VTT, webmanifest, and reading-level checks."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var runs = cfg.pass_rate_trend.runs;
    var padL = 46;
    var plotW = 486;
    var topY = 28;
    var plotH = 112;
    var minY = 78;
    var maxY = 100;

    function mapY(rate) {
      return topY + plotH - ((rate - minY) / (maxY - minY)) * plotH;
    }

    svg.appendChild(svgEl("text", { x: padL, y: 16, fill: COLORS.fg2, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "Pass-Rate Sparkline (r01..r08) | Delta -7.2pp vs 4.94pp MAD -> within noise"));

    // Noise band around mean 91.0%
    var bandTop = mapY(91.0 + 4.94);
    var bandBot = mapY(91.0 - 4.94);
    svg.appendChild(svgEl("rect", { x: padL, y: bandTop, width: plotW, height: bandBot - bandTop, fill: COLORS.am, opacity: 0.14 }));

    [80, 90, 100].forEach(function (tick) {
      var ty = mapY(tick);
      svg.appendChild(svgEl("line", { x1: padL, y1: ty, x2: padL + plotW, y2: ty, stroke: COLORS.grid, "stroke-width": 1 }));
      svg.appendChild(svgEl("text", { x: padL - 6, y: ty + 3, fill: COLORS.fg3, "font-size": 9, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, tick + "%"));
    });

    var pts = runs.map(function (r, idx) {
      var x = padL + (idx / (runs.length - 1)) * plotW;
      var y = mapY(r.rate);
      return { x: x, y: y, r: r };
    });

    var dStr = pts.map(function (p, i) {
      return (i === 0 ? "M" : "L") + p.x.toFixed(1) + " " + p.y.toFixed(1);
    }).join(" ");
    svg.appendChild(svgEl("path", { d: dStr, fill: "none", stroke: COLORS.cy, "stroke-width": 2.4 }));

    pts.forEach(function (p) {
      var col = p.r.run === "r07" ? COLORS.rd : (p.r.run === "r03" ? COLORS.em : COLORS.cy);
      svg.appendChild(svgEl("circle", { cx: p.x, cy: p.y, r: 4.5, fill: col, stroke: COLORS.bg, "stroke-width": 1.2 }));
      svg.appendChild(svgEl("text", { x: p.x, y: topY + plotH + 14, fill: COLORS.fg3, "font-size": 9, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, p.r.run));
    });

    // Bottom strip: VTT / Webmanifest / Reading-level summary tiles
    var tiles = [
      { label: "VTT SYNTAX", val: "15 Finds / 4 Adv", sub: "2 files / 8 cues", color: COLORS.rd },
      { label: "WEBMANIFEST", val: "10 Finds / 4 Adv", sub: "1 installable / 2 fail", color: COLORS.am },
      { label: "READING LEVEL", val: "6 Finds (3 MD)", sub: "clean 8.75w vs 40w", color: COLORS.pu }
    ];
    tiles.forEach(function (t, idx) {
      var tx = 18 + idx * 178;
      svg.appendChild(svgEl("rect", { x: tx, y: 172, width: 168, height: 64, rx: 9, fill: COLORS.panel2, stroke: t.color, "stroke-width": 1.1 }));
      svg.appendChild(svgEl("text", { x: tx + 10, y: 190, fill: COLORS.fg3, "font-size": 9, "font-weight": 700, "font-family": "ui-monospace, monospace" }, t.label));
      svg.appendChild(svgEl("text", { x: tx + 10, y: 209, fill: t.color, "font-size": 12.5, "font-weight": 700, "font-family": "ui-monospace, monospace" }, t.val));
      svg.appendChild(svgEl("text", { x: tx + 10, y: 226, fill: COLORS.fg2, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, t.sub));
    });

    slot.appendChild(svg);
  }

  function renderCliDeckAndInventory() {
    var grid = document.getElementById("vmt-cli-grid");
    var invTbody = document.getElementById("vmt-tools-tbody");
    clearNode(grid);
    clearNode(invTbody);

    DATA.tools.forEach(function (t) {
      var card = el("article", "ccp-cli-card");
      var top = el("div", "ccp-cli-top");
      top.appendChild(el("span", "ccp-cli-name", t.name));
      top.appendChild(el("span", "ccp-cli-meta", t.lines + "L / " + t.bytes + "B (rc=" + t.rc + ")"));
      card.appendChild(top);
      card.appendChild(el("p", "ccp-cli-desc", t.summary));
      card.appendChild(el("pre", "ccp-cli-cmd", t.cmd));

      var btn = el("button", "ccp-cli-copy", "Copy CLI Command");
      btn.setAttribute("type", "button");
      btn.addEventListener("click", function () {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(t.cmd).catch(function () {});
        }
        announce("vmt-status", "Copied command for " + t.name + ".");
      });
      card.appendChild(btn);
      grid.appendChild(card);

      appendTableRow(invTbody, [
        { text: t.name, code: true },
        { text: t.view, cls: "ccp-mono" },
        { text: t.lines + " / " + t.bytes, cls: "ccp-mono" },
        { text: String(t.rc), cls: t.rc === 0 ? "ccp-tone-ok" : "ccp-tone-warn" },
        { text: t.summary }
      ]);
    });
  }

  /* ================= Exports (Formula-Safe CSV & JSON Blob) ================= */
  function bindExports() {
    var btns = Array.prototype.slice.call(document.querySelectorAll("[data-export][data-lab]"));
    btns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var fmt = btn.getAttribute("data-export");
        var lab = btn.getAttribute("data-lab");
        var rows = exportRows[lab] || [];
        var statusId = lab === "cwv-svg-font-lab" ? "cwv-status" :
          (lab === "csp-headers-robots-lab" ? "csp-status" :
            (lab === "print-motion-contrast-focus-lab" ? "pmf-status" : "vmt-status"));

        if (fmt === "json") {
          var payload = JSON.stringify({
            schema: DATA.schema,
            feature_id: DATA.feature_id,
            view: lab,
            exported_rows: rows.length,
            rows: rows
          }, null, 2);
          downloadBlob("pf47-" + lab + ".json", payload, "application/json;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " rows to pf47-" + lab + ".json.");
        } else {
          var cols = rows.length ? Object.keys(rows[0]) : ["empty"];
          var lines = [cols.map(safeCsvCell).join(",")];
          rows.forEach(function (r) {
            lines.push(cols.map(function (c) { return safeCsvCell(r[c]); }).join(","));
          });
          downloadBlob("pf47-" + lab + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " rows to pf47-" + lab + ".csv (formula-safe).");
        }
      });
    });
  }

  /* ================= ARIA Tabs & Keyboard Nav ================= */
  function bindTabs() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"][data-tab]'));
    function activate(tabEl, focusTab) {
      var targetId = tabEl.getAttribute("data-tab");
      state.activeTab = targetId;
      tabs.forEach(function (t) {
        var isSel = t === tabEl;
        t.setAttribute("aria-selected", isSel ? "true" : "false");
        t.setAttribute("tabindex", isSel ? "0" : "-1");
        var panel = document.getElementById("panel-" + t.getAttribute("data-tab"));
        if (panel) {
          if (isSel) {
            panel.removeAttribute("hidden");
          } else {
            panel.setAttribute("hidden", "");
          }
        }
      });
      if (focusTab) {
        tabEl.focus();
      }
    }

    tabs.forEach(function (tab, idx) {
      tab.addEventListener("click", function () {
        activate(tab, false);
      });
      tab.addEventListener("keydown", function (ev) {
        var nextIdx = idx;
        if (ev.key === "ArrowRight") {
          nextIdx = (idx + 1) % tabs.length;
        } else if (ev.key === "ArrowLeft") {
          nextIdx = (idx - 1 + tabs.length) % tabs.length;
        } else if (ev.key === "Home") {
          nextIdx = 0;
        } else if (ev.key === "End") {
          nextIdx = tabs.length - 1;
        } else {
          return;
        }
        ev.preventDefault();
        activate(tabs[nextIdx], true);
      });
    });
  }

  /* ================= Wire Controls & Boot ================= */
  function init() {
    bindTabs();
    bindExports();

    bindChipGroup("data-cwv-filter", "cwvFilter", renderCwvSvgFont);
    var cwvSearch = document.getElementById("cwv-search");
    if (cwvSearch) {
      cwvSearch.addEventListener("input", function () {
        state.cwvSearch = cwvSearch.value;
        renderCwvSvgFont();
      });
    }
    var cwvSlider = document.getElementById("cwv-lcp-slider");
    var cwvVal = document.getElementById("cwv-lcp-val");
    if (cwvSlider) {
      cwvSlider.addEventListener("input", function () {
        state.cwvLcpGate = Number(cwvSlider.value);
        if (cwvVal) { cwvVal.textContent = state.cwvLcpGate + " ms"; }
        renderCwvSvgFont();
      });
    }

    bindChipGroup("data-csp-filter", "cspFilter", renderCspHeadersRobots);
    var cspSearch = document.getElementById("csp-search");
    if (cspSearch) {
      cspSearch.addEventListener("input", function () {
        state.cspSearch = cspSearch.value;
        renderCspHeadersRobots();
      });
    }
    var cspSlider = document.getElementById("csp-tol-slider");
    var cspVal = document.getElementById("csp-tol-val");
    if (cspSlider) {
      cspSlider.addEventListener("input", function () {
        state.cspTolGate = Number(cspSlider.value);
        if (cspVal) { cspVal.textContent = state.cspTolGate + (state.cspTolGate === 1 ? " finding" : " findings"); }
        renderCspHeadersRobots();
      });
    }

    bindChipGroup("data-pmf-filter", "pmfFilter", renderPrintMotionContrastFocus);
    var pmfSearch = document.getElementById("pmf-search");
    if (pmfSearch) {
      pmfSearch.addEventListener("input", function () {
        state.pmfSearch = pmfSearch.value;
        renderPrintMotionContrastFocus();
      });
    }
    var pmfSlider = document.getElementById("pmf-contrast-slider");
    var pmfVal = document.getElementById("pmf-contrast-val");
    if (pmfSlider) {
      pmfSlider.addEventListener("input", function () {
        state.pmfContrastFloor = Number(pmfSlider.value);
        var tag = state.pmfContrastFloor >= 7.0 ? " (AAA)" : (state.pmfContrastFloor >= 4.5 ? " (AA)" : " (UI)");
        if (pmfVal) { pmfVal.textContent = state.pmfContrastFloor.toFixed(1) + ":1" + tag; }
        renderPrintMotionContrastFocus();
      });
    }

    bindChipGroup("data-vmt-filter", "vmtFilter", renderVttManifestReadTrend);
    var vmtSearch = document.getElementById("vmt-search");
    if (vmtSearch) {
      vmtSearch.addEventListener("input", function () {
        state.vmtSearch = vmtSearch.value;
        renderVttManifestReadTrend();
      });
    }
    var vmtSlider = document.getElementById("vmt-tol-slider");
    var vmtVal = document.getElementById("vmt-tol-val");
    if (vmtSlider) {
      vmtSlider.addEventListener("input", function () {
        state.vmtTailTol = Number(vmtSlider.value);
        if (vmtVal) { vmtVal.textContent = "+" + state.vmtTailTol + "%"; }
        renderVttManifestReadTrend();
      });
    }

    renderCwvSvgFont();
    renderCspHeadersRobots();
    renderPrintMotionContrastFocus();
    renderVttManifestReadTrend();
    renderCliDeckAndInventory();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
