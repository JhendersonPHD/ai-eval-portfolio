/* ===========================================================================
 * canonical-csp-keyboard-lab.js — Zero-CDN offline interactive engine for
 * site/canonical-csp-keyboard-lab.html (PF-35 / W75-2).
 * Uses createElement, createElementNS, and textContent exclusively.
 * Formula-safe CSV and JSON Blob export.
 * =========================================================================== */
(function () {
  "use strict";

  var DATA = window.CANONICAL_CSP_KEYBOARD_DATA;
  if (!DATA) {
    return;
  }

  var SVG_NS = "http://www.w3.org/2000/svg";
  var COLORS = {
    bg: "#07090e",
    panel: "#0e131c",
    line: "#233046",
    line2: "#31425e",
    fg: "#eef2f8",
    fg2: "#c4cede",
    fg3: "#99a9c2",
    em: "#3ee0a8",
    cy: "#3ad6f2",
    am: "#f7b955",
    pu: "#b794ff",
    rd: "#ff8593"
  };

  var LAB_IDS = ["canonical-feed", "csp-links", "focus-keyboard", "tokens-contrast"];

  var state = {
    cfFilter: "all",
    cfSearch: "",
    clFilter: "all",
    clSearch: "",
    fkFilter: "all",
    fkSearch: "",
    tcRatioMin: 4.5,
    cliFilter: "all",
    cliSearch: ""
  };

  /* ---------------- DOM Helpers ---------------- */
  function el(tag, attrs, text) {
    var node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (attrs[k] !== null && attrs[k] !== undefined) {
          node.setAttribute(k, String(attrs[k]));
        }
      });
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
        if (attrs[k] !== null && attrs[k] !== undefined) {
          node.setAttribute(k, String(attrs[k]));
        }
      });
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function clear(node) {
    if (!node) { return; }
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function byId(id) {
    return document.getElementById(id);
  }

  function fmtInt(n) {
    return Math.round(Number(n) || 0).toLocaleString("en-US");
  }

  function trunc(s, maxLen) {
    var str = String(s || "");
    return str.length <= maxLen ? str : str.slice(0, maxLen - 1) + "\u2026";
  }

  function setStatus(id, msg) {
    var node = byId(id);
    if (node) { node.textContent = msg; }
  }

  function makeSvg(w, h, titleText) {
    var svg = svgEl("svg", {
      viewBox: "0 0 " + w + " " + h,
      class: "cck-svg",
      role: "img",
      "aria-label": titleText
    });
    svg.appendChild(svgEl("title", null, titleText));
    return svg;
  }

  function renderKpis(containerId, items) {
    var box = byId(containerId);
    if (!box) { return; }
    clear(box);
    items.forEach(function (it) {
      var cls = "cck-kpi-val" + (it.tone ? " cck-kpi-val--" + it.tone : "");
      var card = el("div", { class: "cck-kpi" });
      card.appendChild(el("span", { class: cls }, it.value));
      card.appendChild(el("span", { class: "cck-kpi-lbl" }, it.label));
      box.appendChild(card);
    });
  }

  function renderHBarChart(slotId, items, opts) {
    var slot = byId(slotId);
    if (!slot) { return; }
    clear(slot);
    var cfg = opts || {};
    var w = cfg.width || 580;
    var rowH = cfg.rowH || 26;
    var padL = cfg.padL || 175;
    var padR = cfg.padR || 58;
    var padT = 22;
    var padB = 26;
    if (!items.length) {
      var emptySvg = makeSvg(w, 90, cfg.title || "Empty chart");
      emptySvg.appendChild(svgEl("text", { x: w / 2, y: 50, fill: COLORS.fg3, "font-size": 12, "text-anchor": "middle" }, "No items match the current filter."));
      slot.appendChild(emptySvg);
      return;
    }
    var h = padT + padB + items.length * rowH;
    var chartW = w - padL - padR;
    var maxVal = cfg.maxVal || Math.max.apply(null, items.map(function (d) { return d.value; }).concat([1]));
    if (cfg.threshold !== undefined && cfg.threshold > maxVal) {
      maxVal = cfg.threshold * 1.1;
    }
    var svg = makeSvg(w, h, cfg.title || "Horizontal bar chart");
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg, rx: 8 }));

    for (var g = 0; g <= 4; g += 1) {
      var gx = padL + (chartW * g) / 4;
      svg.appendChild(svgEl("line", { x1: gx, y1: padT - 4, x2: gx, y2: h - padB, stroke: COLORS.line, "stroke-width": 1 }));
      var gv = (maxVal * g) / 4;
      svg.appendChild(svgEl("text", {
        x: gx, y: h - 8, fill: COLORS.fg3, "font-size": 10, "font-family": "ui-monospace,monospace", "text-anchor": "middle"
      }, cfg.fmtTick ? cfg.fmtTick(gv) : (Math.round(gv * 10) / 10)));
    }

    items.forEach(function (it, idx) {
      var y = padT + idx * rowH;
      var bw = Math.max(0, Math.min(chartW, (it.value / maxVal) * chartW));
      svg.appendChild(svgEl("text", {
        x: padL - 8, y: y + rowH * 0.64, fill: COLORS.fg2, "font-size": 11, "font-family": "ui-monospace,monospace", "text-anchor": "end"
      }, trunc(it.label, cfg.labelMax || 24)));
      svg.appendChild(svgEl("rect", {
        x: padL, y: y + 4, width: chartW, height: rowH - 10, fill: COLORS.panel, rx: 4
      }));
      svg.appendChild(svgEl("rect", {
        x: padL, y: y + 4, width: Math.max(2, bw), height: rowH - 10, fill: it.color || COLORS.cy, rx: 4
      }));
      svg.appendChild(svgEl("text", {
        x: padL + chartW + 8, y: y + rowH * 0.64, fill: COLORS.fg, "font-size": 10.5, "font-family": "ui-monospace,monospace"
      }, it.valText !== undefined ? it.valText : String(it.value)));
    });

    if (cfg.threshold !== undefined) {
      var tx = padL + Math.max(0, Math.min(chartW, (cfg.threshold / maxVal) * chartW));
      svg.appendChild(svgEl("line", {
        x1: tx, y1: padT - 8, x2: tx, y2: h - padB + 2, stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "5 3"
      }));
      svg.appendChild(svgEl("text", {
        x: tx, y: 13, fill: COLORS.am, "font-size": 10, "font-weight": 700, "font-family": "ui-monospace,monospace", "text-anchor": "middle"
      }, cfg.thresholdLabel || String(cfg.threshold)));
    }
    slot.appendChild(svg);
  }

  /* ---------------- Formula-Safe CSV & JSON Export ---------------- */
  function safeCsvCell(v) {
    var s = String(v === null || v === undefined ? "" : v);
    if (/^[=+\-@\t\r]/.test(s)) {
      s = "'" + s;
    }
    return '"' + s.replace(/"/g, '""') + '"';
  }

  function downloadBlob(filename, content, mime) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = el("a", { href: url, download: filename });
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  function exportRows(lab, kind, rows, statusId) {
    if (kind === "json") {
      downloadBlob("pf35-" + lab + ".json", JSON.stringify({
        feature_id: DATA.feature_id,
        wave: DATA.wave,
        lab: lab,
        count: rows.length,
        rows: rows
      }, null, 2), "application/json;charset=utf-8");
      setStatus(statusId, "Exported " + rows.length + " rows to JSON.");
      return;
    }
    var keys = rows.length ? Object.keys(rows[0]) : ["provenance", "source", "law", "target", "detail"];
    var lines = [keys.map(safeCsvCell).join(",")];
    rows.forEach(function (r) {
      lines.push(keys.map(function (k) { return safeCsvCell(r[k]); }).join(","));
    });
    downloadBlob("pf35-" + lab + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
    setStatus(statusId, "Exported " + rows.length + " formula-safe CSV rows.");
  }

  function matchesSearch(obj, q) {
    if (!q) { return true; }
    var hay = Object.keys(obj).map(function (k) { return String(obj[k] || ""); }).join(" ").toLowerCase();
    return hay.indexOf(q) !== -1;
  }

  function renderTableBody(tbodyId, countId, rows, cols) {
    var tbody = byId(tbodyId);
    var cnt = byId(countId);
    if (cnt) { cnt.textContent = String(rows.length); }
    if (!tbody) { return; }
    clear(tbody);
    if (!rows.length) {
      var trE = el("tr");
      var tdE = el("td", { colspan: String(cols.length), class: "cck-empty" }, "No rows match the active filters.");
      trE.appendChild(tdE);
      tbody.appendChild(trE);
      return;
    }
    rows.forEach(function (r) {
      var tr = el("tr");
      cols.forEach(function (c) {
        var td = el("td");
        var val = r[c.key];
        if (c.code) {
          td.appendChild(el("code", null, String(val === undefined ? "" : val)));
        } else if (c.clsFn) {
          td.appendChild(el("span", { class: c.clsFn(r) }, String(val === undefined ? "" : val)));
        } else {
          td.textContent = String(val === undefined ? "" : val);
        }
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
  }

  /* ---------------- Data Row Builders ---------------- */
  function buildLab1Rows() {
    var rows = [];
    DATA.breadcrumb_jsonld.findings.forEach(function (f) {
      rows.push({
        group: "breadcrumb",
        provenance: "SITE-AUDIT",
        source: "breadcrumb-jsonld.json",
        law: f.law + " (" + f.code + ")",
        target: f.page,
        detail: f.detail,
        severity: "finding"
      });
    });
    DATA.breadcrumb_jsonld.advisories.forEach(function (a) {
      rows.push({
        group: "breadcrumb",
        provenance: "SITE-AUDIT",
        source: "breadcrumb-jsonld.json",
        law: a.law + " (" + a.code + ")",
        target: a.page,
        detail: a.detail,
        severity: "advisory"
      });
    });
    DATA.canonical_host_lint.findings.forEach(function (f) {
      rows.push({
        group: "canonical",
        provenance: "SYNTHETIC-FIXTURE",
        source: "canonical-host-lint-audit.json",
        law: f.law + " (" + f.kind + ")",
        target: f.subject,
        detail: f.detail,
        severity: "finding"
      });
    });
    DATA.canonical_host_lint.advisories.forEach(function (a) {
      rows.push({
        group: "canonical",
        provenance: "SYNTHETIC-FIXTURE",
        source: "canonical-host-lint-audit.json",
        law: a.law + " (" + a.kind + ")",
        target: a.subject,
        detail: a.detail,
        severity: "advisory"
      });
    });
    DATA.feed_validity.findings.forEach(function (f) {
      rows.push({
        group: "feed",
        provenance: "SYNTHETIC-FIXTURE",
        source: "feed-validity-audit.json",
        law: f.law,
        target: f.file + " [" + f.entry_label + "]",
        detail: f.detail,
        severity: "finding"
      });
    });
    DATA.feed_validity.advisories.forEach(function (a) {
      rows.push({
        group: "feed",
        provenance: "SYNTHETIC-FIXTURE",
        source: "feed-validity-audit.json",
        law: a.law,
        target: a.file + " [" + a.entry_label + "]",
        detail: a.detail,
        severity: "advisory"
      });
    });
    return rows;
  }

  function buildLab2Rows() {
    var rows = [];
    DATA.csp_directive_lint.findings.forEach(function (f) {
      rows.push({
        group: "csp",
        provenance: "SYNTHETIC-FIXTURE",
        source: "csp-directive-lint-audit.json",
        law: f.law + " (" + f.kind + ")",
        target: f.route + ":" + f.line,
        detail: f.detail,
        severity: "finding"
      });
    });
    DATA.csp_directive_lint.advisories.forEach(function (a) {
      rows.push({
        group: "csp",
        provenance: "SYNTHETIC-FIXTURE",
        source: "csp-directive-lint-audit.json",
        law: a.advisory + " (" + a.kind + ")",
        target: a.route + ":" + a.line,
        detail: a.detail,
        severity: "advisory"
      });
    });
    DATA.external_link_lint.findings.forEach(function (f) {
      rows.push({
        group: "ext",
        provenance: "SYNTHETIC-FIXTURE",
        source: "external-link-lint-audit.json",
        law: f.law + " (" + f.kind + ")",
        target: f.file + ":" + f.line,
        detail: f.detail,
        severity: "finding"
      });
    });
    DATA.external_link_lint.files.forEach(function (fileObj) {
      (fileObj.advisories || []).forEach(function (a) {
        rows.push({
          group: "ext",
          provenance: "SYNTHETIC-FIXTURE",
          source: "external-link-lint-audit.json",
          law: (a.law || "A1") + (a.kind ? " (" + a.kind + ")" : ""),
          target: (a.file || fileObj.file) + ":" + (a.line || 0),
          detail: a.detail || "",
          severity: "advisory"
        });
      });
    });
    DATA.webmanifest_consistency.findings.forEach(function (f) {
      rows.push({
        group: "manifest",
        provenance: "SYNTHETIC-FIXTURE",
        source: "webmanifest-consistency.json",
        law: f.law + " (" + f.kind + ")",
        target: f.file,
        detail: f.detail,
        severity: "finding"
      });
    });
    DATA.webmanifest_consistency.advisories.forEach(function (a) {
      rows.push({
        group: "manifest",
        provenance: "SYNTHETIC-FIXTURE",
        source: "webmanifest-consistency.json",
        law: a.law + " (" + a.kind + ")",
        target: a.file,
        detail: a.detail,
        severity: "advisory"
      });
    });
    return rows;
  }

  function buildLab3Rows() {
    var rows = [];
    DATA.dialog_focus_trap.findings.forEach(function (f) {
      rows.push({
        group: "dialog",
        provenance: "SYNTHETIC-FIXTURE",
        source: "dialog-focus-trap-defects.json",
        law: f.law,
        target: f.file + " dialog#" + f.dialog + ":" + f.line,
        detail: f.detail,
        severity: "finding"
      });
    });
    DATA.dialog_focus_trap.advisories.forEach(function (a) {
      rows.push({
        group: "dialog",
        provenance: "SYNTHETIC-FIXTURE",
        source: "dialog-focus-trap-defects.json",
        law: a.law,
        target: a.file + ":" + a.line,
        detail: a.detail,
        severity: "advisory"
      });
    });
    DATA.keyboard_parity.findings.forEach(function (f) {
      rows.push({
        group: "keyboard",
        provenance: "SYNTHETIC-FIXTURE",
        source: "keyboard-parity-audit.json",
        law: f.law + " (" + f.name + ")",
        target: f.file + " <" + f.tag + ">:" + f.line,
        detail: f.detail,
        severity: "finding"
      });
    });
    DATA.keyboard_parity.advisories.forEach(function (a) {
      rows.push({
        group: "keyboard",
        provenance: "SYNTHETIC-FIXTURE",
        source: "keyboard-parity-audit.json",
        law: a.law + " (" + a.name + ")",
        target: a.file + " <" + a.tag + ">:" + a.line,
        detail: a.detail,
        severity: "advisory"
      });
    });
    DATA.svg_a11y.findings.forEach(function (f) {
      rows.push({
        group: "svg",
        provenance: "SYNTHETIC-FIXTURE",
        source: "svg-a11y-audit.json",
        law: f.law + " (" + f.kind + ")",
        target: f.file + ":" + f.line,
        detail: f.detail,
        severity: "finding"
      });
    });
    DATA.svg_a11y.advisory_list.forEach(function (a) {
      rows.push({
        group: "svg",
        provenance: "SYNTHETIC-FIXTURE",
        source: "svg-a11y-audit.json",
        law: a.law + " (" + a.kind + ")",
        target: a.file + ":" + a.line,
        detail: a.detail,
        severity: "advisory"
      });
    });
    return rows;
  }

  function buildLab4Rows() {
    var rows = [];
    DATA.css_custom_property.tokens.forEach(function (t) {
      rows.push({
        source: "css-custom-property-audit.json",
        item: t.token,
        metric: "decl=" + t.declaration_count + " / ref=" + t.reference_count,
        status: t.verdict,
        detail: "CSS token audit verdict: " + t.verdict
      });
    });
    DATA.chart_palette_contrast.pairs.forEach(function (p) {
      var pass = Number(p.ratio) >= state.tcRatioMin;
      rows.push({
        source: "chart-palette-contrast.json",
        item: p.a + " vs " + p.b,
        metric: Number(p.ratio).toFixed(2) + ":1",
        status: pass ? "PASS (>=" + state.tcRatioMin.toFixed(1) + ")" : "FAIL (<" + state.tcRatioMin.toFixed(1) + ")",
        detail: p.kind + " (" + p.file.split("/").pop() + ")"
      });
    });
    DATA.contrast_pair.rows.forEach(function (r) {
      var valid = typeof r.ratio === "number" && !isNaN(r.ratio);
      var pass = valid && r.ratio >= state.tcRatioMin;
      rows.push({
        source: "contrast-pair-audit.json",
        item: r.label,
        metric: valid ? r.ratio.toFixed(2) + ":1" : "unparsable",
        status: !valid ? "ERROR" : (pass ? "PASS (>=" + state.tcRatioMin.toFixed(1) + ")" : "FAIL (<" + state.tcRatioMin.toFixed(1) + ")"),
        detail: r.fg + " on " + r.bg + " (" + r.role + ")"
      });
    });
    return rows;
  }

  var ALL_LAB1 = buildLab1Rows();
  var ALL_LAB2 = buildLab2Rows();
  var ALL_LAB3 = buildLab3Rows();

  /* ---------------- Render Labs ---------------- */
  function renderLab1() {
    var q = state.cfSearch.trim().toLowerCase();
    var filtered = ALL_LAB1.filter(function (r) {
      if (state.cfFilter !== "all" && r.group !== state.cfFilter) { return false; }
      return matchesSearch(r, q);
    });
    var fCount = filtered.filter(function (r) { return r.severity === "finding"; }).length;
    var aCount = filtered.filter(function (r) { return r.severity === "advisory"; }).length;
    renderKpis("cf-kpis", [
      { value: fmtInt(DATA.breadcrumb_jsonld.pages), label: "Live breadcrumb pages (SITE-AUDIT)", tone: "cy" },
      { value: fmtInt(DATA.canonical_host_lint.routes.length), label: "Canonical fixture routes", tone: "pu" },
      { value: fmtInt(DATA.feed_validity.entries.length), label: "Atom/RSS fixture entries", tone: "em" },
      { value: fmtInt(fCount) + "F / " + fmtInt(aCount) + "A", label: "Visible findings / advisories", tone: "am" }
    ]);

    var canonKinds = DATA.canonical_host_lint.finding_kinds;
    var canonItems = Object.keys(canonKinds).map(function (k) {
      return { label: k, value: canonKinds[k], color: canonKinds[k] >= 3 ? COLORS.rd : COLORS.am };
    }).sort(function (a, b) { return b.value - a.value; });
    renderHBarChart("cf-canon-svg", canonItems, {
      title: "Canonical host and redirect defect counts by law kind",
      padL: 205, labelMax: 27, rowH: 24
    });

    var feedMap = {};
    DATA.feed_validity.findings.forEach(function (f) {
      var k = f.law.split("_")[0];
      feedMap[k] = (feedMap[k] || 0) + 1;
    });
    var feedItems = [
      { label: "Live: crumbs w/ nav", value: DATA.breadcrumb_jsonld.pages_with_nav, color: COLORS.cy, valText: "6/60" },
      { label: "Live: B1 missing LD", value: DATA.breadcrumb_jsonld.findings.length, color: COLORS.rd },
      { label: "Live: A3 no nav (adv)", value: DATA.breadcrumb_jsonld.advisories.length, color: COLORS.am }
    ];
    Object.keys(feedMap).sort().forEach(function (k) {
      feedItems.push({ label: "Feed law " + k, value: feedMap[k], color: COLORS.pu });
    });
    renderHBarChart("cf-feed-svg", feedItems, {
      title: "Live breadcrumb coverage and synthetic feed validity law counts",
      padL: 165, labelMax: 22, rowH: 26
    });

    renderTableBody("cf-table-body", "cf-table-count", filtered, [
      { key: "provenance", clsFn: function (r) { return r.provenance === "SITE-AUDIT" ? "cck-sev-ok" : ""; } },
      { key: "source", code: true },
      { key: "law", clsFn: function (r) { return r.severity === "finding" ? "cck-sev-err" : "cck-sev-warn"; } },
      { key: "target", code: true },
      { key: "detail" }
    ]);
    return filtered;
  }

  function renderLab2() {
    var q = state.clSearch.trim().toLowerCase();
    var filtered = ALL_LAB2.filter(function (r) {
      if (state.clFilter !== "all" && r.group !== state.clFilter) { return false; }
      return matchesSearch(r, q);
    });
    var fCount = filtered.filter(function (r) { return r.severity === "finding"; }).length;
    var aCount = filtered.filter(function (r) { return r.severity === "advisory"; }).length;
    renderKpis("cl-kpis", [
      { value: fmtInt(DATA.csp_directive_lint.policies.length), label: "CSP policies (31 lines)", tone: "cy" },
      { value: fmtInt(DATA.external_link_lint.links_total), label: "Fixture links (6 external)", tone: "pu" },
      { value: fmtInt(DATA.webmanifest_consistency.files.length), label: "Fixture webmanifests", tone: "em" },
      { value: fmtInt(fCount) + "F / " + fmtInt(aCount) + "A", label: "Visible findings / advisories", tone: "am" }
    ]);

    var cspMap = {};
    DATA.csp_directive_lint.findings.forEach(function (f) {
      cspMap[f.law] = (cspMap[f.law] || 0) + 1;
    });
    var cspItems = Object.keys(cspMap).sort().map(function (k) {
      return { label: k, value: cspMap[k], color: k === "E0" ? COLORS.rd : COLORS.cy };
    });
    renderHBarChart("cl-csp-svg", cspItems, {
      title: "CSP directive lint laws fired across 7 policies",
      padL: 90, labelMax: 12, rowH: 23
    });

    var secMap = {};
    DATA.external_link_lint.findings.forEach(function (f) {
      var k = "EXT " + f.law;
      secMap[k] = (secMap[k] || 0) + 1;
    });
    DATA.webmanifest_consistency.findings.forEach(function (f) {
      var k = "WM " + f.law;
      secMap[k] = (secMap[k] || 0) + 1;
    });
    var secItems = Object.keys(secMap).sort().map(function (k) {
      return { label: k, value: secMap[k], color: k.indexOf("EXT") === 0 ? COLORS.am : COLORS.pu };
    });
    renderHBarChart("cl-sec-svg", secItems, {
      title: "External-link and webmanifest finding counts by law",
      padL: 110, labelMax: 16, rowH: 24
    });

    renderTableBody("cl-table-body", "cl-table-count", filtered, [
      { key: "provenance" },
      { key: "source", code: true },
      { key: "law", clsFn: function (r) { return r.severity === "finding" ? "cck-sev-err" : "cck-sev-warn"; } },
      { key: "target", code: true },
      { key: "detail" }
    ]);
    return filtered;
  }

  function renderLab3() {
    var q = state.fkSearch.trim().toLowerCase();
    var filtered = ALL_LAB3.filter(function (r) {
      if (state.fkFilter !== "all" && r.group !== state.fkFilter) { return false; }
      return matchesSearch(r, q);
    });
    var fCount = filtered.filter(function (r) { return r.severity === "finding"; }).length;
    var aCount = filtered.filter(function (r) { return r.severity === "advisory"; }).length;
    renderKpis("fk-kpis", [
      { value: fmtInt(DATA.dialog_focus_trap.dialogs), label: "Fixture dialogs (F1-F7)", tone: "rd" },
      { value: fmtInt(DATA.keyboard_parity.pages), label: "Keyboard parity pages", tone: "cy" },
      { value: fmtInt(DATA.svg_a11y.svgs_total), label: "Fixture inline SVGs (1 deco)", tone: "pu" },
      { value: fmtInt(fCount) + "F / " + fmtInt(aCount) + "A", label: "Visible findings / advisories", tone: "am" }
    ]);

    var dItems = [];
    Object.keys(DATA.dialog_focus_trap.by_law).sort().forEach(function (k) {
      dItems.push({ label: "Dialog " + k, value: DATA.dialog_focus_trap.by_law[k], color: COLORS.rd });
    });
    Object.keys(DATA.keyboard_parity.by_law).sort().forEach(function (k) {
      dItems.push({ label: "Key " + k, value: DATA.keyboard_parity.by_law[k], color: COLORS.am });
    });
    renderHBarChart("fk-dialog-svg", dItems, {
      title: "Dialog focus-trap and keyboard-parity law counts",
      padL: 115, labelMax: 16, rowH: 24
    });

    var sItems = Object.keys(DATA.svg_a11y.by_law).sort().map(function (k) {
      return { label: "SVG " + k, value: DATA.svg_a11y.by_law[k], color: COLORS.pu };
    });
    sItems.push({ label: "Advisory A1", value: DATA.svg_a11y.advisory_list.length, color: COLORS.em });
    renderHBarChart("fk-svg-svg", sItems, {
      title: "Inline SVG accessibility findings and advisories",
      padL: 120, labelMax: 16, rowH: 30
    });

    renderTableBody("fk-table-body", "fk-table-count", filtered, [
      { key: "provenance" },
      { key: "source", code: true },
      { key: "law", clsFn: function (r) { return r.severity === "finding" ? "cck-sev-err" : "cck-sev-warn"; } },
      { key: "target", code: true },
      { key: "detail" }
    ]);
    return filtered;
  }

  function renderCliCards(scripts) {
    var grid = byId("cli-card-grid");
    if (!grid) { return; }
    clear(grid);
    scripts.forEach(function (s) {
      var card = el("article", { class: "cck-cli-card" });
      var head = el("div", { class: "cck-cli-head" });
      var left = el("div");
      left.appendChild(el("h3", { class: "cck-cli-title" }, s.path));
      left.appendChild(el("p", { class: "cck-cli-sub" }, s.wave + " \u00b7 " + s.category + " \u00b7 " + fmtInt(s.lines) + "L \u00b7 " + (s.bytes / 1024).toFixed(1) + " KiB"));
      head.appendChild(left);
      var btn = el("button", { type: "button", class: "cck-btn cck-btn--sm" }, "Copy");
      btn.addEventListener("click", function () {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(s.command).then(function () {
            setStatus("tc-status", "Copied command for " + s.name);
          }, function () {
            setStatus("tc-status", "Clipboard unavailable: copy manually from card.");
          });
        } else {
          setStatus("tc-status", "Command ready: " + s.name);
        }
      });
      head.appendChild(btn);
      card.appendChild(head);
      card.appendChild(el("p", { class: "cck-cli-desc" }, s.summary));
      card.appendChild(el("pre", { class: "cck-cli-cmd" }, s.command));
      var foot = el("div", { class: "cck-cli-foot" });
      foot.appendChild(el("span", { class: "cck-cli-flags" }, "Flags (" + s.flags.length + "): " + s.flags.slice(0, 6).join(", ") + (s.flags.length > 6 ? " \u2026" : "")));
      card.appendChild(foot);
      grid.appendChild(card);
    });
  }

  function renderLab4() {
    var q = state.cliSearch.trim().toLowerCase();
    var allRows = buildLab4Rows();
    var filteredRows = allRows.filter(function (r) { return matchesSearch(r, q); });
    var scripts = DATA.parity_scripts.filter(function (s) {
      if (state.cliFilter !== "all" && s.category !== state.cliFilter) { return false; }
      return matchesSearch(s, q);
    });

    var ratioItems = [];
    DATA.chart_palette_contrast.pairs.forEach(function (p) {
      var val = Number(p.ratio);
      ratioItems.push({
        label: p.a + "/" + p.b,
        value: val,
        valText: val.toFixed(2) + ":1",
        color: val >= state.tcRatioMin ? COLORS.em : COLORS.rd
      });
    });
    DATA.contrast_pair.rows.forEach(function (r) {
      if (typeof r.ratio === "number" && !isNaN(r.ratio)) {
        ratioItems.push({
          label: r.label,
          value: r.ratio,
          valText: r.ratio.toFixed(2) + ":1",
          color: r.ratio >= state.tcRatioMin ? COLORS.cy : COLORS.rd
        });
      }
    });
    var passCount = ratioItems.filter(function (x) { return x.value >= state.tcRatioMin; }).length;
    renderKpis("tc-kpis", [
      { value: fmtInt(DATA.css_custom_property.tokens.length), label: "CSS custom-property tokens", tone: "cy" },
      { value: fmtInt(passCount) + "/" + fmtInt(ratioItems.length), label: "Pairs >= " + state.tcRatioMin.toFixed(1) + ":1 floor", tone: passCount === ratioItems.length ? "em" : "am" },
      { value: fmtInt(scripts.length) + "/8", label: "Visible stdlib CLI scripts", tone: "pu" },
      { value: fmtInt(DATA.parity_scripts_lines_total), label: "Total CLI auditor lines", tone: "em" }
    ]);

    renderHBarChart("tc-contrast-svg", ratioItems.slice(0, 12), {
      title: "Contrast ratios from chart-palette and contrast-pair fixtures vs slider floor",
      padL: 165, labelMax: 21, rowH: 23,
      threshold: state.tcRatioMin,
      thresholdLabel: state.tcRatioMin.toFixed(1) + ":1",
      fmtTick: function (v) { return v.toFixed(1); }
    });

    var cliItems = scripts.map(function (s) {
      return {
        label: s.name.replace(/\.py$/, ""),
        value: s.lines,
        valText: fmtInt(s.lines) + "L",
        color: s.path.indexOf("../") === 0 ? COLORS.cy : COLORS.em
      };
    }).sort(function (a, b) { return b.value - a.value; });
    renderHBarChart("tc-cli-svg", cliItems, {
      title: "Line count footprint across the 8 read-only stdlib CLI auditors",
      padL: 210, labelMax: 28, rowH: 26
    });

    renderCliCards(scripts);
    renderTableBody("tc-table-body", "tc-table-count", filteredRows, [
      { key: "source", code: true },
      { key: "item", code: true },
      { key: "metric", code: true },
      { key: "status", clsFn: function (r) {
        return r.status.indexOf("PASS") === 0 ? "cck-sev-ok" : (r.status === "ERROR" || r.status.indexOf("FAIL") === 0 || r.status === "unused" ? "cck-sev-err" : "cck-sev-warn");
      } },
      { key: "detail" }
    ]);

    var cliRows = scripts.map(function (s) {
      return {
        script: s.path,
        category: s.category,
        lines: s.lines,
        bytes: s.bytes,
        flags: s.flags.join(", "),
        command: s.command
      };
    });
    renderTableBody("cli-table-body", "cli-table-count", cliRows, [
      { key: "script", code: true },
      { key: "category" },
      { key: "lines" },
      { key: "bytes" },
      { key: "flags", code: true },
      { key: "command", code: true }
    ]);
    return filteredRows;
  }

  function renderPrintBrief() {
    var sb = byId("print-sources-body");
    if (sb) {
      clear(sb);
      DATA.sources_meta.forEach(function (m) {
        var tr = el("tr");
        tr.appendChild(el("td", null, m.name));
        tr.appendChild(el("td", null, m.provenance));
        tr.appendChild(el("td", null, String(m.n_primary)));
        tr.appendChild(el("td", null, m.findings + " / " + m.advisories));
        sb.appendChild(tr);
      });
    }
    var cb = byId("print-scripts-body");
    if (cb) {
      clear(cb);
      DATA.parity_scripts.forEach(function (s) {
        var tr = el("tr");
        tr.appendChild(el("td", null, s.path));
        tr.appendChild(el("td", null, String(s.lines)));
        tr.appendChild(el("td", null, String(s.flags.length)));
        cb.appendChild(tr);
      });
    }
  }

  /* ---------------- Tabs & Events ---------------- */
  function activateTab(labId, focusTab) {
    LAB_IDS.forEach(function (id) {
      var tab = byId("tab-" + id);
      var panel = byId("panel-" + id);
      var active = id === labId;
      if (tab) {
        tab.setAttribute("aria-selected", active ? "true" : "false");
        tab.setAttribute("tabindex", active ? "0" : "-1");
        if (active && focusTab) { tab.focus(); }
      }
      if (panel) {
        panel.hidden = !active;
      }
    });
  }

  function bindEvents() {
    var tabs = document.querySelectorAll(".cck-tab");
    tabs.forEach(function (tab, idx) {
      tab.addEventListener("click", function () {
        activateTab(tab.getAttribute("data-tab"), false);
      });
      tab.addEventListener("keydown", function (ev) {
        var next = null;
        if (ev.key === "ArrowRight") { next = (idx + 1) % LAB_IDS.length; }
        else if (ev.key === "ArrowLeft") { next = (idx - 1 + LAB_IDS.length) % LAB_IDS.length; }
        else if (ev.key === "Home") { next = 0; }
        else if (ev.key === "End") { next = LAB_IDS.length - 1; }
        if (next !== null) {
          ev.preventDefault();
          activateTab(LAB_IDS[next], true);
        }
      });
    });

    function bindChips(attr, stateKey, rerender) {
      var chips = document.querySelectorAll("[" + attr + "]");
      chips.forEach(function (chip) {
        chip.addEventListener("click", function () {
          state[stateKey] = chip.getAttribute(attr);
          chips.forEach(function (c) {
            c.setAttribute("aria-pressed", c === chip ? "true" : "false");
          });
          rerender();
        });
      });
    }

    bindChips("data-cf-filter", "cfFilter", renderLab1);
    bindChips("data-cl-filter", "clFilter", renderLab2);
    bindChips("data-fk-filter", "fkFilter", renderLab3);
    bindChips("data-cli-filter", "cliFilter", renderLab4);

    function bindSearch(id, stateKey, rerender) {
      var inp = byId(id);
      if (inp) {
        inp.addEventListener("input", function () {
          state[stateKey] = inp.value || "";
          rerender();
        });
      }
    }
    bindSearch("cf-search", "cfSearch", renderLab1);
    bindSearch("cl-search", "clSearch", renderLab2);
    bindSearch("fk-search", "fkSearch", renderLab3);
    bindSearch("cli-search", "cliSearch", renderLab4);

    var ratio = byId("tc-ratio-min");
    var ratioVal = byId("tc-ratio-val");
    if (ratio) {
      ratio.addEventListener("input", function () {
        state.tcRatioMin = parseFloat(ratio.value) || 4.5;
        if (ratioVal) { ratioVal.textContent = state.tcRatioMin.toFixed(1); }
        renderLab4();
      });
    }

    document.querySelectorAll("[data-export]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var lab = btn.getAttribute("data-lab");
        var kind = btn.getAttribute("data-export");
        if (lab === "canonical-feed") { exportRows(lab, kind, renderLab1(), "cf-status"); }
        else if (lab === "csp-links") { exportRows(lab, kind, renderLab2(), "cl-status"); }
        else if (lab === "focus-keyboard") { exportRows(lab, kind, renderLab3(), "fk-status"); }
        else if (lab === "tokens-contrast") { exportRows(lab, kind, renderLab4(), "tc-status"); }
      });
    });
  }

  renderLab1();
  renderLab2();
  renderLab3();
  renderLab4();
  renderPrintBrief();
  bindEvents();
})();
