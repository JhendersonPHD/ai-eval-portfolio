/* ===========================================================================
 * semantic-html-csp-lab.js — Zero-CDN offline interactive engine for
 * site/semantic-html-csp-lab.html (PF-30 / W65-2).
 * Strict textContent-only DOM construction; no raw HTML string injection or
 * inline style mutation. Formula-safe CSV & JSON Blob export.
 * =========================================================================== */
(function () {
  "use strict";

  var DATA = window.SEMANTIC_HTML_CSP_DATA;
  if (!DATA) {
    return;
  }

  var SVG_NS = "http://www.w3.org/2000/svg";
  var COLORS = {
    bg: "#07090e",
    panel: "#0e131c",
    panel2: "#131a25",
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

  var LAB_IDS = ["table-a11y", "integrity", "contrast-cls", "csp-runbook"];

  var state = {
    taRule: "all",
    taSearch: "",
    inDomain: "all",
    inWordBudget: 2500,
    ccCode: "all",
    ccFontPageKiB: 300,
    crWave: "all",
    cspFixInline: false,
    cspFixEval: false,
    cspFixWildcard: false,
    cspFixFrame: false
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

  function fmtBytes(n) {
    var v = Number(n);
    if (isNaN(v)) { return "n/a"; }
    if (Math.abs(v) >= 1048576) { return (v / 1048576).toFixed(2) + " MiB"; }
    if (Math.abs(v) >= 1024) { return (v / 1024).toFixed(1) + " KiB"; }
    return v + " B";
  }

  function trunc(s, maxLen) {
    var str = String(s || "");
    if (str.length <= maxLen) { return str; }
    return str.slice(0, maxLen - 1) + "\u2026";
  }

  function baseName(path) {
    var s = String(path || "");
    var idx = s.lastIndexOf("/");
    return idx >= 0 ? s.slice(idx + 1) : s;
  }

  function setStatus(id, msg) {
    var node = byId(id);
    if (node) {
      node.textContent = msg;
    }
  }

  function makeSvg(w, h, titleText) {
    var svg = svgEl("svg", {
      viewBox: "0 0 " + w + " " + h,
      class: "shc-svg",
      role: "img",
      "aria-label": titleText
    });
    svg.appendChild(svgEl("title", null, titleText));
    return svg;
  }

  function addKpis(container, items) {
    clear(container);
    items.forEach(function (item) {
      var cls = "shc-kpi" + (item.tone ? " shc-kpi--" + item.tone : "");
      var card = el("div", { class: cls });
      card.appendChild(el("div", { class: "shc-kpi-label" }, item.label));
      card.appendChild(el("div", { class: "shc-kpi-val" }, item.val));
      if (item.sub) {
        card.appendChild(el("div", { class: "shc-kpi-sub" }, item.sub));
      }
      container.appendChild(card);
    });
  }

  function buildTable(captionText, columns, rows) {
    var table = el("table", { class: "shc-table" });
    table.appendChild(el("caption", null, captionText));
    var thead = el("thead");
    var htr = el("tr");
    columns.forEach(function (col) {
      htr.appendChild(el("th", { scope: "col" }, col));
    });
    thead.appendChild(htr);
    table.appendChild(thead);

    var tbody = el("tbody");
    if (!rows.length) {
      var etr = el("tr");
      etr.appendChild(el("td", { colspan: String(columns.length) }, "No matching rows for the current filter."));
      tbody.appendChild(etr);
    } else {
      rows.forEach(function (row) {
        var tr = el("tr");
        row.forEach(function (cell) {
          tr.appendChild(el("td", null, cell === null || cell === undefined ? "" : String(cell)));
        });
        tbody.appendChild(tr);
      });
    }
    table.appendChild(tbody);
    return table;
  }

  /* ---------------- Formula-Safe CSV & JSON Blob Export ---------------- */
  function csvCell(val) {
    var s = val === null || val === undefined ? "" : String(val);
    if (/^[=+\-@\t\r]/.test(s)) {
      s = "'" + s;
    }
    if (/[",\r\n]/.test(s)) {
      s = '"' + s.replace(/"/g, '""') + '"';
    }
    return s;
  }

  function downloadBlob(filename, mime, content) {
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

  function copyText(text, statusId, label) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        setStatus(statusId, "Copied " + label + " to clipboard.");
      }).catch(function () {
        setStatus(statusId, "Clipboard unavailable — select and copy text manually.");
      });
    } else {
      setStatus(statusId, "Clipboard API unavailable — select and copy text manually.");
    }
  }

  /* ---------------- Normalized Datasets ---------------- */
  var INTEGRITY_FINDINGS = (function () {
    var rows = [];
    (DATA.heading_skip_links.findings || []).forEach(function (f) {
      var parts = String(f.finding || "").split(" ");
      rows.push({
        domain: "heading",
        source: "heading-skip-links.json",
        code: parts[0] || "H",
        location: f.page || "",
        detail: f.finding || ""
      });
    });
    (DATA.fragment_targets.findings || []).forEach(function (f) {
      rows.push({
        domain: "fragment",
        source: "fragment-targets-audit.json",
        code: f.rule || "duplicate_id",
        location: f.page || "",
        detail: f.detail || ""
      });
    });
    (DATA.accessibility_label.findings || []).forEach(function (f) {
      rows.push({
        domain: "video",
        source: "accessibility-label-audit.json",
        code: f.law || "A2",
        location: (f.file || "") + ":" + (f.line || 0),
        detail: f.detail || ""
      });
    });
    (DATA.word_budget_reading_time.findings || []).forEach(function (f) {
      rows.push({
        domain: "word",
        source: "word-budget-reading-time-audit.json",
        code: f.law || "B2",
        location: f.page || "",
        detail: f.detail || ""
      });
    });
    (DATA.docs_link_heading.findings || []).forEach(function (f) {
      var det = f.dest ? ("broken link -> " + f.dest) : ("heading jump h" + f.from + " -> h" + f.to);
      rows.push({
        domain: "docs",
        source: "docs-link-heading-audit-2026-12-24.json",
        code: f.code || "L",
        location: (f.file || "") + ":" + (f.line || 0),
        detail: det
      });
    });
    return rows;
  })();

  /* ---------------- Reusable Horizontal Bar SVG ---------------- */
  function renderBarSvg(container, title, items, opts) {
    clear(container);
    opts = opts || {};
    var w = opts.width || 620;
    var labelW = opts.labelW || 185;
    var rightW = opts.rightW || 72;
    var barH = opts.barH || 20;
    var rowGap = opts.rowGap || 12;
    var topPad = opts.topPad || 18;
    var bottomPad = opts.bottomPad || 20;
    var h = topPad + Math.max(1, items.length) * (barH + rowGap) + bottomPad;
    var plotW = w - labelW - rightW;
    var maxVal = opts.maxVal || Math.max(1, items.reduce(function (m, it) {
      return Math.max(m, Number(it.value) || 0);
    }, 0));

    var svg = makeSvg(w, h, title);
    if (!items.length) {
      svg.appendChild(svgEl("text", {
        x: String(w / 2),
        y: String(h / 2),
        fill: COLORS.fg3,
        "font-size": "12",
        "text-anchor": "middle"
      }, "No matching items."));
      container.appendChild(svg);
      return;
    }

    if (opts.thresholdVal !== undefined && opts.thresholdVal !== null) {
      var tx = labelW + Math.min(1, opts.thresholdVal / maxVal) * plotW;
      svg.appendChild(svgEl("line", {
        x1: tx.toFixed(1),
        y1: String(topPad - 8),
        x2: tx.toFixed(1),
        y2: String(h - bottomPad + 4),
        stroke: COLORS.cy,
        "stroke-width": "1.6",
        "stroke-dasharray": "4 3"
      }));
      if (opts.thresholdLabel) {
        svg.appendChild(svgEl("text", {
          x: Math.min(w - 8, Math.max(labelW + 4, tx)).toFixed(1),
          y: String(topPad - 10),
          fill: COLORS.cy,
          "font-size": "9.5",
          "font-family": "ui-monospace, monospace",
          "text-anchor": tx > w - 95 ? "end" : "middle"
        }, opts.thresholdLabel));
      }
    }

    items.forEach(function (it, i) {
      var y = topPad + i * (barH + rowGap);
      var g = svgEl("g", { class: it.onClick ? "shc-svg-hit" : "" });
      if (it.onClick) {
        g.setAttribute("tabindex", "0");
        g.setAttribute("role", "button");
        g.setAttribute("aria-label", it.label + ": " + (it.valText || it.value));
        g.addEventListener("click", it.onClick);
        g.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            it.onClick();
          }
        });
      }
      g.appendChild(svgEl("text", {
        x: String(labelW - 8),
        y: String(y + barH * 0.68),
        fill: COLORS.fg2,
        "font-size": "11",
        "font-family": "ui-monospace, monospace",
        "text-anchor": "end"
      }, trunc(it.label, opts.maxLabel || 26)));

      g.appendChild(svgEl("rect", {
        x: String(labelW),
        y: String(y),
        width: String(plotW),
        height: String(barH),
        rx: "5",
        fill: COLORS.panel2
      }));

      var bw = Math.max(it.value > 0 ? 3 : 0, (Math.min(maxVal, Number(it.value) || 0) / maxVal) * plotW);
      g.appendChild(svgEl("rect", {
        x: String(labelW),
        y: String(y),
        width: bw.toFixed(1),
        height: String(barH),
        rx: "5",
        fill: it.color || COLORS.cy,
        class: it.onClick ? "shc-bar-hover" : ""
      }));

      g.appendChild(svgEl("text", {
        x: String(labelW + plotW + 8),
        y: String(y + barH * 0.68),
        fill: COLORS.fg,
        "font-size": "11",
        "font-family": "ui-monospace, monospace"
      }, it.valText !== undefined ? String(it.valText) : fmtInt(it.value)));

      svg.appendChild(g);
    });

    container.appendChild(svg);
  }

  /* ---------------- LAB 01: Data-Table A11y ---------------- */
  function getFilteredTableFindings() {
    var q = state.taSearch.trim().toLowerCase();
    return (DATA.table_a11y.findings || []).filter(function (f) {
      if (state.taRule !== "all" && f.rule !== state.taRule) { return false; }
      if (q && String(f.page || "").toLowerCase().indexOf(q) === -1) { return false; }
      return true;
    });
  }

  function renderTableA11y() {
    var d = DATA.table_a11y;
    var filtered = getFilteredTableFindings();
    var labeledTables = d.tables_total - (d.counts.table_missing_label || 0);
    var scopedTh = d.th_tags_total - (d.counts.th_missing_scope || 0);

    var ruleLabelMap = {
      all: "All Rules (" + filtered.length + ")",
      table_missing_label: "Missing Label (" + filtered.length + ")",
      th_missing_scope: "Missing Scope (" + filtered.length + ")",
      labelledby_target_missing: "Bad labelledby (" + filtered.length + ")"
    };
    byId("ta-filter-label").textContent = ruleLabelMap[state.taRule] || ("Filtered (" + filtered.length + ")");
    byId("ta-count-label").textContent = fmtInt(filtered.length) + " findings";
    byId("ta-status-badge").textContent = fmtInt(filtered.length) + " SHOWN";

    addKpis(byId("ta-kpis"), [
      { label: "Pages Scanned", val: fmtInt(d.pages_scanned), sub: "site-audit (table-a11y-audit.json)", tone: "info" },
      { label: "Labeled Tables", val: labeledTables + " / " + d.tables_total, sub: ((labeledTables / d.tables_total) * 100).toFixed(1) + "% pass caption/aria-label", tone: "warn" },
      { label: "Scoped <th>", val: scopedTh + " / " + d.th_tags_total, sub: ((scopedTh / d.th_tags_total) * 100).toFixed(1) + "% carry explicit scope", tone: "warn" },
      { label: "Bad labelledby", val: fmtInt(d.counts.labelledby_target_missing), sub: "0 dangling idrefs detected", tone: "ok" }
    ]);

    renderBarSvg(
      byId("ta-coverage-chart"),
      "Coverage of tables with labels and th tags with explicit scope",
      [
        { label: "Tables labeled", value: labeledTables, valText: labeledTables + "/" + d.tables_total, color: COLORS.em },
        { label: "Tables missing", value: d.counts.table_missing_label, valText: d.counts.table_missing_label + "/" + d.tables_total, color: COLORS.cy },
        { label: "th scoped", value: scopedTh, valText: scopedTh + "/" + d.th_tags_total, color: COLORS.em },
        { label: "th missing scope", value: d.counts.th_missing_scope, valText: d.counts.th_missing_scope + "/" + d.th_tags_total, color: COLORS.am }
      ],
      { width: 520, labelW: 135, rightW: 78, maxVal: d.th_tags_total }
    );

    renderBarSvg(
      byId("ta-rules-chart"),
      "Table accessibility finding counts by rule",
      [
        {
          label: "th_missing_scope",
          value: d.counts.th_missing_scope,
          color: COLORS.am,
          onClick: function () { setTaRule("th_missing_scope"); }
        },
        {
          label: "table_missing_label",
          value: d.counts.table_missing_label,
          color: COLORS.cy,
          onClick: function () { setTaRule("table_missing_label"); }
        },
        {
          label: "labelledby_missing",
          value: d.counts.labelledby_target_missing,
          color: COLORS.em,
          onClick: function () { setTaRule("labelledby_target_missing"); }
        }
      ],
      { width: 520, labelW: 150, rightW: 54, maxVal: 500 }
    );

    // Aggregate per page
    var pageMap = {};
    filtered.forEach(function (f) {
      var p = f.page || "(unknown)";
      if (!pageMap[p]) {
        pageMap[p] = { page: p, label: 0, scope: 0, labelledby: 0, total: 0, sample: f.detail || "" };
      }
      if (f.rule === "table_missing_label") { pageMap[p].label += 1; }
      else if (f.rule === "th_missing_scope") { pageMap[p].scope += 1; }
      else { pageMap[p].labelledby += 1; }
      pageMap[p].total += 1;
    });
    var pageRows = Object.keys(pageMap).map(function (k) { return pageMap[k]; }).sort(function (a, b) {
      return b.total - a.total || a.page.localeCompare(b.page);
    });

    // Stacked horizontal SVG for top 12 pages
    var pagesWrap = byId("ta-pages-chart");
    clear(pagesWrap);
    var topPages = pageRows.slice(0, 12);
    var w = 780, labelW = 240, rightW = 90, barH = 19, gap = 10, topPad = 26, bottomPad = 14;
    var h = topPad + Math.max(1, topPages.length) * (barH + gap) + bottomPad;
    var plotW = w - labelW - rightW;
    var maxTot = Math.max(1, topPages.reduce(function (m, r) { return Math.max(m, r.total); }, 0));
    var svg = makeSvg(w, h, "Top portfolio pages by table accessibility findings");

    // Legend
    svg.appendChild(svgEl("rect", { x: String(labelW), y: "6", width: "10", height: "10", rx: "2", fill: COLORS.cy }));
    svg.appendChild(svgEl("text", { x: String(labelW + 15), y: "15", fill: COLORS.fg2, "font-size": "10", "font-family": "ui-monospace, monospace" }, "missing label"));
    svg.appendChild(svgEl("rect", { x: String(labelW + 118), y: "6", width: "10", height: "10", rx: "2", fill: COLORS.am }));
    svg.appendChild(svgEl("text", { x: String(labelW + 133), y: "15", fill: COLORS.fg2, "font-size": "10", "font-family": "ui-monospace, monospace" }, "missing th[scope]"));

    if (!topPages.length) {
      svg.appendChild(svgEl("text", { x: String(w / 2), y: String(h / 2), fill: COLORS.fg3, "font-size": "12", "text-anchor": "middle" }, "No pages match the active rule/search filter."));
    } else {
      topPages.forEach(function (r, idx) {
        var y = topPad + idx * (barH + gap);
        var g = svgEl("g", { class: "shc-svg-hit", tabindex: "0", role: "button", "aria-label": r.page + ": " + r.total + " findings" });
        var onPick = function () {
          byId("ta-detail").textContent = r.page + " — total: " + r.total + " (table_missing_label: " + r.label + ", th_missing_scope: " + r.scope + ", labelledby_target_missing: " + r.labelledby + "). Sample: " + r.sample;
        };
        g.addEventListener("click", onPick);
        g.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); onPick(); }
        });
        g.appendChild(svgEl("text", { x: String(labelW - 8), y: String(y + 13), fill: COLORS.fg2, "font-size": "10.5", "font-family": "ui-monospace, monospace", "text-anchor": "end" }, trunc(baseName(r.page), 32)));
        g.appendChild(svgEl("rect", { x: String(labelW), y: String(y), width: String(plotW), height: String(barH), rx: "4", fill: COLORS.panel2, class: "shc-bar-hover" }));
        var lw = (r.label / maxTot) * plotW;
        var sw = (r.scope / maxTot) * plotW;
        if (lw > 0) {
          g.appendChild(svgEl("rect", { x: String(labelW), y: String(y), width: lw.toFixed(1), height: String(barH), rx: "4", fill: COLORS.cy }));
        }
        if (sw > 0) {
          g.appendChild(svgEl("rect", { x: (labelW + lw).toFixed(1), y: String(y), width: sw.toFixed(1), height: String(barH), rx: "3", fill: COLORS.am }));
        }
        g.appendChild(svgEl("text", { x: String(labelW + plotW + 8), y: String(y + 13), fill: COLORS.fg, "font-size": "10.5", "font-family": "ui-monospace, monospace" }, r.total + " (" + r.label + "+" + r.scope + ")"));
        svg.appendChild(g);
      });
    }
    pagesWrap.appendChild(svg);

    var tblWrap = byId("ta-tables");
    clear(tblWrap);
    tblWrap.appendChild(buildTable(
      "Per-page table accessibility rollup (" + pageRows.length + " pages with findings)",
      ["Page", "Total", "table_missing_label", "th_missing_scope", "labelledby_missing", "Sample detail"],
      pageRows.map(function (r) { return [r.page, r.total, r.label, r.scope, r.labelledby, r.sample]; })
    ));
  }

  function setTaRule(rule) {
    state.taRule = rule;
    document.querySelectorAll("[data-ta-rule]").forEach(function (btn) {
      btn.setAttribute("aria-pressed", btn.getAttribute("data-ta-rule") === rule ? "true" : "false");
    });
    renderTableA11y();
  }

  /* ---------------- LAB 02: Heading-Skip, Fragment & Label Integrity ---------------- */
  function getFilteredIntegrityFindings() {
    if (state.inDomain === "all") { return INTEGRITY_FINDINGS; }
    return INTEGRITY_FINDINGS.filter(function (f) { return f.domain === state.inDomain; });
  }

  function renderIntegrity() {
    var filtered = getFilteredIntegrityFindings();
    var wb = DATA.word_budget_reading_time;
    var pagesOver = (wb.per_page || []).filter(function (p) { return p.prose_words > state.inWordBudget; }).length;

    byId("in-filter-label").textContent = (state.inDomain === "all" ? "All Domains" : state.inDomain) + " (" + filtered.length + " findings)";
    byId("in-budget-val").textContent = fmtInt(state.inWordBudget) + " words" + (state.inWordBudget === 2500 ? " (audit)" : " (sim)");

    addKpis(byId("in-kpis"), [
      { label: "Heading / Skip", val: "10", sub: "9 S1 skip_link_missing, 1 H2 h1_multiple", tone: "warn" },
      { label: "Duplicate IDs", val: "10", sub: "0 broken fragments / 54 pages", tone: "warn" },
      { label: "Video Labels (A2)", val: "37", sub: "69 pages audited (accessibility-label)", tone: "bad" },
      { label: "Pages > Word Cap", val: pagesOver + " / " + wb.pages, sub: "at " + fmtInt(state.inWordBudget) + " prose words (docs: 2)", tone: pagesOver === 0 ? "ok" : "warn" }
    ]);

    renderBarSvg(
      byId("in-summary-chart"),
      "Integrity finding counts across five live site audits",
      [
        { label: "A2 video_label", value: 37, color: COLORS.rd, onClick: function () { setInDomain("video"); } },
        { label: "S1 skip_link", value: 9, color: COLORS.am, onClick: function () { setInDomain("heading"); } },
        { label: "duplicate_id", value: 10, color: COLORS.pu, onClick: function () { setInDomain("fragment"); } },
        { label: "H2 h1_multiple", value: 1, color: COLORS.am, onClick: function () { setInDomain("heading"); } },
        { label: "B2 word_budget", value: 1, color: COLORS.cy, onClick: function () { setInDomain("word"); } },
        { label: "L3/L1 docs", value: 2, color: COLORS.em, onClick: function () { setInDomain("docs"); } }
      ],
      { width: 520, labelW: 135, rightW: 48, maxVal: 40 }
    );

    var wordItems = (wb.per_page || []).map(function (p) {
      return {
        label: baseName(p.path),
        value: p.prose_words,
        valText: fmtInt(p.prose_words) + "w",
        color: p.prose_words > state.inWordBudget ? COLORS.rd : COLORS.em,
        onClick: function () {
          byId("in-detail").textContent = p.path + " — prose: " + p.prose_words + " words, code: " + (p.zone_words ? p.zone_words.code : 0) + ", chrome: " + (p.zone_words ? p.zone_words.chrome : 0) + ", avg reading time: " + (p.minutes ? p.minutes.avg : "?") + " min.";
        }
      };
    });
    renderBarSvg(
      byId("in-words-chart"),
      "Case-study prose word counts against simulated word-budget ceiling",
      wordItems,
      {
        width: 520,
        labelW: 195,
        rightW: 58,
        maxVal: 3600,
        maxLabel: 28,
        thresholdVal: state.inWordBudget,
        thresholdLabel: fmtInt(state.inWordBudget) + "w"
      }
    );

    var slice = filtered.slice(0, 16);
    var domainColor = { heading: COLORS.am, fragment: COLORS.pu, video: COLORS.rd, word: COLORS.cy, docs: COLORS.em };
    renderBarSvg(
      byId("in-findings-chart"),
      "Filtered integrity findings inspector",
      slice.map(function (f) {
        return {
          label: baseName(f.location),
          value: 1,
          valText: f.code,
          color: domainColor[f.domain] || COLORS.cy,
          onClick: function () {
            byId("in-detail").textContent = "[" + f.source + "] " + f.code + " @ " + f.location + " — " + f.detail;
          }
        };
      }),
      { width: 760, labelW: 260, rightW: 110, maxVal: 1, barH: 16, rowGap: 7, maxLabel: 35 }
    );

    var tblWrap = byId("in-tables");
    clear(tblWrap);
    tblWrap.appendChild(buildTable(
      "Integrity findings (" + filtered.length + " rows)",
      ["Domain", "Source Report", "Code / Rule", "Location", "Detail"],
      filtered.map(function (f) { return [f.domain, f.source, f.code, f.location, f.detail]; })
    ));
    tblWrap.appendChild(buildTable(
      "Case-study prose word budgets (N = " + (wb.per_page || []).length + ", default ceiling 2,500w)",
      ["Page", "Prose Words", "Code Words", "Avg Min", "Over " + fmtInt(state.inWordBudget) + "w?"],
      (wb.per_page || []).map(function (p) {
        return [
          p.path,
          p.prose_words,
          p.zone_words ? p.zone_words.code : 0,
          p.minutes ? p.minutes.avg : "",
          p.prose_words > state.inWordBudget ? "YES" : "NO"
        ];
      })
    ));
    tblWrap.appendChild(buildTable(
      "Reading-time advisories (" + (wb.advisories || []).length + " rows)",
      ["Law", "Page", "Detail"],
      (wb.advisories || []).map(function (a) { return [a.law, a.page, a.detail]; })
    ));
  }

  function setInDomain(dom) {
    state.inDomain = dom;
    document.querySelectorAll("[data-in-domain]").forEach(function (btn) {
      btn.setAttribute("aria-pressed", btn.getAttribute("data-in-domain") === dom ? "true" : "false");
    });
    renderIntegrity();
  }

  /* ---------------- LAB 03: Color-Token Contrast, Font-Subset & CLS ---------------- */
  function renderContrastCls() {
    var ct = DATA.color_token_contrast;
    var fs = DATA.font_subset_budget;
    var ic = DATA.img_lazy_cls;
    var fc = ct.finding_codes || {};

    var filteredErrors = (ct.error_list || []).filter(function (e) {
      return state.ccCode === "all" || e.code === state.ccCode;
    });
    var filteredAdvs = (ct.advisory_list || []).filter(function (a) {
      return state.ccCode === "all" || a.code === state.ccCode;
    });
    var totalShown = (state.ccCode === "A1") ? filteredAdvs.length : (state.ccCode === "all" ? filteredErrors.length + filteredAdvs.length : filteredErrors.length);

    byId("cc-code-label").textContent = state.ccCode === "all" ? "All Codes (85E + 34A)" : (state.ccCode + " (" + totalShown + " listed)");
    byId("cc-font-val").textContent = state.ccFontPageKiB + " KiB" + (state.ccFontPageKiB === 300 ? " (audit)" : " (sim)");

    var fontBudgetBytes = state.ccFontPageKiB * 1024;
    var perPage = fs.census.per_page_bytes || {};
    var fontOverCount = Object.keys(perPage).filter(function (k) { return perPage[k] > fontBudgetBytes; }).length;

    addKpis(byId("cc-kpis"), [
      { label: "Contrast Pairs", val: fmtInt(ct.pairs_measured), sub: ct.errors + " errors (80 listed) · " + ct.advisories + " A1", tone: "warn" },
      { label: "Theme Drift Pairs", val: fmtInt(ct.drift_pairs), sub: ct.sheets + " sheets · " + ct.tokens_declared + " tokens", tone: "ok" },
      { label: "Font Pages > Cap", val: fontOverCount + " / " + fs.census.pages, sub: "SYNTHETIC · woff2 share " + (fs.census.woff2_share * 100).toFixed(1) + "%", tone: fontOverCount === 0 ? "ok" : "bad" },
      { label: "Img Lazy / CLS", val: ic.findings.length + "F / " + ic.advisories.length + "A", sub: ic.imgs_seen + " imgs · " + ic.pages_scanned + " pages", tone: "warn" }
    ]);

    renderBarSvg(
      byId("cc-contrast-chart"),
      "Color-token contrast audit finding codes",
      [
        { label: "E2 UI/Border (<3:1)", value: fc.E2 || 0, color: COLORS.rd, onClick: function () { setCcCode("E2"); } },
        { label: "A1 AAA miss (<7:1)", value: fc.A1 || 0, color: COLORS.am, onClick: function () { setCcCode("A1"); } },
        { label: "E3 Undef var()", value: fc.E3 || 0, color: COLORS.pu, onClick: function () { setCcCode("E3"); } },
        { label: "E1 Text (<4.5:1)", value: fc.E1 || 0, color: COLORS.cy, onClick: function () { setCcCode("E1"); } }
      ],
      { width: 520, labelW: 155, rightW: 48, maxVal: 50 }
    );

    var ur = ct.unresolved_reasons || {};
    var urItems = Object.keys(ur).map(function (k) {
      return { label: k.replace("unsupported-function:", "fn:"), value: ur[k], color: k === "no_background_in_block" ? COLORS.fg3 : COLORS.pu };
    }).sort(function (a, b) { return b.value - a.value; });
    renderBarSvg(
      byId("cc-unresolved-chart"),
      "Unresolved CSS declarations by reason",
      urItems,
      { width: 520, labelW: 185, rightW: 62, maxLabel: 25 }
    );

    var fontItems = Object.keys(perPage).sort(function (a, b) { return perPage[b] - perPage[a]; }).map(function (pg) {
      var b = perPage[pg];
      return {
        label: pg + " (synth)",
        value: Math.round(b / 1024),
        valText: (b / 1024).toFixed(1) + " KiB",
        color: b > fontBudgetBytes ? COLORS.rd : COLORS.em,
        onClick: function () {
          byId("cc-detail").textContent = "Synthetic font fixture page '" + pg + "': " + fmtInt(b) + " B (" + (b / 1024).toFixed(1) + " KiB) vs simulated cap " + state.ccFontPageKiB + " KiB -> " + (b > fontBudgetBytes ? "OVER BUDGET" : "WITHIN BUDGET") + ".";
        }
      };
    });
    renderBarSvg(
      byId("cc-font-chart"),
      "Synthetic font-subset bytes per page vs ceiling",
      fontItems,
      {
        width: 520,
        labelW: 130,
        rightW: 78,
        maxVal: 920,
        thresholdVal: state.ccFontPageKiB,
        thresholdLabel: state.ccFontPageKiB + " KiB"
      }
    );

    renderBarSvg(
      byId("cc-cls-chart"),
      "Image lazy-loading, CLS box reservation, and hero LCP advisories",
      [
        { label: "L1 img_lazy_missing", value: ic.by_kind.img_lazy_missing || 0, color: COLORS.am },
        { label: "L2 cls_size_unresv", value: ic.by_kind.cls_size_unreserved || 0, color: COLORS.rd },
        { label: "hero_lazy_lcp_risk", value: (ic.advisories || []).length, color: COLORS.cy }
      ],
      { width: 520, labelW: 165, rightW: 48, maxVal: 14 }
    );

    var sample = state.ccCode === "A1" ? filteredAdvs[0] : filteredErrors[0];
    if (sample) {
      byId("cc-detail").textContent = "[" + sample.code + "] @ " + sample.where + " — " + sample.detail;
    }

    var tblWrap = byId("cc-tables");
    clear(tblWrap);
    var combinedCt = (state.ccCode === "A1" ? [] : filteredErrors).concat(state.ccCode === "all" || state.ccCode === "A1" ? filteredAdvs : []);
    tblWrap.appendChild(buildTable(
      "Color-token contrast findings (" + combinedCt.length + " rows shown; full report errors=85 capped at 80 rows in error_list)",
      ["Code", "Location", "Detail"],
      combinedCt.map(function (r) { return [r.code, r.where, r.detail]; })
    ));
    tblWrap.appendChild(buildTable(
      "Synthetic font-subset findings (" + fs.findings.length + " findings + " + fs.advisories.length + " advisory)",
      ["Severity", "Law", "Page", "Family", "Detail"],
      fs.findings.map(function (f) { return [f.severity, f.law, f.page, f.font_family, f.detail]; }).concat(
        fs.advisories.map(function (a) { return ["advisory", a.law, a.page, a.font_family, a.detail]; })
      )
    ));
    tblWrap.appendChild(buildTable(
      "Image lazy-loading & CLS audit (" + ic.findings.length + " findings + " + ic.advisories.length + " advisories)",
      ["Type", "Law/Kind", "Page:Line", "Detail"],
      ic.findings.map(function (f) { return ["finding", f.law + " " + f.kind, f.page + ":" + f.line, f.detail]; }).concat(
        ic.advisories.map(function (a) { return ["advisory", a.kind, a.page + ":" + a.line, a.detail]; })
      )
    ));
  }

  function setCcCode(code) {
    state.ccCode = code;
    document.querySelectorAll("[data-cc-code]").forEach(function (btn) {
      btn.setAttribute("aria-pressed", btn.getAttribute("data-cc-code") === code ? "true" : "false");
    });
    renderContrastCls();
  }

  /* ---------------- LAB 04: CSP Hardening & Semantic HTML Runbook Deck ---------------- */
  function computeSimCspScore() {
    var score = 20;
    var active = 4;
    if (state.cspFixInline) { score += 25; active -= 1; }
    if (state.cspFixEval) { score += 25; active -= 1; }
    if (state.cspFixWildcard) { score += 20; active -= 1; }
    if (state.cspFixFrame) { score += 10; active -= 1; }
    var grade = score >= 90 ? "A" : score >= 75 ? "B" : score >= 55 ? "C" : "D";
    return { score: score, grade: grade, active: active };
  }

  function getFilteredScripts() {
    var waveMap = {
      "table-fig": { W144: true, W149: true, W150: true },
      "aria-head": { W148: true, W154: true },
      "w300": { W300: true, W301: true, W302: true }
    };
    if (state.crWave === "all") { return DATA.parity_scripts; }
    var allow = waveMap[state.crWave] || {};
    return DATA.parity_scripts.filter(function (s) { return !!allow[s.wave]; });
  }

  function renderCspRunbook() {
    var csp = DATA.csp_hardening;
    var sim = computeSimCspScore();
    var scripts = getFilteredScripts();
    var shownLines = scripts.reduce(function (s, x) { return s + x.lines; }, 0);

    byId("cr-script-label").textContent = scripts.length + " Scripts (" + fmtInt(shownLines) + "L)";
    byId("cr-sim-summary").textContent =
      "Simulated loose-policy score: " + sim.score + " / 100 (Grade " + sim.grade + ") — " +
      sim.active + " F-findings remaining" + (sim.active === 0 ? " (matches Hardened baseline!)." : " + 1 A2 advisory.");

    addKpis(byId("cr-kpis"), [
      { label: "Hardened Baseline", val: "100 / A", sub: "9 directives · 0 findings (synthetic)", tone: "ok" },
      { label: "Loose Baseline", val: "20 / D", sub: "5 directives · 4F + 1A (synthetic)", tone: "bad" },
      { label: "Simulated Score", val: sim.score + " / " + sim.grade, sub: "+" + (sim.score - 20) + " pts from remediation toggles", tone: sim.score >= 90 ? "ok" : "warn" },
      { label: "Semantic Auditors", val: DATA.n_parity_scripts + " CLIs", sub: fmtInt(DATA.parity_scripts_lines_total) + " lines (W144, W148–W302)", tone: "info" }
    ]);

    renderBarSvg(
      byId("cr-csp-chart"),
      "CSP hardening score comparison: hardened, simulated loose, and raw loose baseline",
      [
        { label: "Hardened (baseline)", value: 100, valText: "100 (A)", color: COLORS.em },
        { label: "Loose (simulated)", value: sim.score, valText: sim.score + " (" + sim.grade + ")", color: sim.score >= 90 ? COLORS.em : sim.score >= 55 ? COLORS.am : COLORS.rd },
        { label: "Loose (baseline)", value: 20, valText: "20 (D)", color: COLORS.rd },
        { label: "Baseline mean", value: Math.round(csp.score_summary.mean), valText: csp.score_summary.mean.toFixed(1), color: COLORS.cy }
      ],
      { width: 520, labelW: 165, rightW: 72, maxVal: 100 }
    );

    var grid = byId("cr-scripts-grid");
    clear(grid);
    scripts.forEach(function (sc) {
      var card = el("article", { class: "shc-script-card" });
      var head = el("div", { class: "shc-script-head" });
      head.appendChild(el("span", { class: "shc-script-name" }, sc.name));
      head.appendChild(el("span", { class: "shc-script-wave" }, sc.wave));
      card.appendChild(head);
      card.appendChild(el("div", { class: "shc-script-meta" }, sc.label + " · " + fmtInt(sc.lines) + " lines · " + fmtBytes(sc.bytes)));
      card.appendChild(el("p", { class: "shc-script-desc" }, sc.description));
      card.appendChild(el("div", { class: "shc-script-laws" }, "Laws: " + sc.laws));
      card.appendChild(el("pre", { class: "shc-script-cmd" }, sc.cmd));
      var foot = el("div", { class: "shc-script-foot" });
      foot.appendChild(el("span", { class: "shc-script-laws" }, sc.flags.length + " CLI flags"));
      var copyBtn = el("button", { type: "button", class: "shc-chip" }, "Copy CLI");
      copyBtn.addEventListener("click", function () {
        copyText(sc.cmd, "cr-status", sc.name);
      });
      foot.appendChild(copyBtn);
      card.appendChild(foot);
      grid.appendChild(card);
    });

    var tblWrap = byId("cr-tables");
    clear(tblWrap);
    tblWrap.appendChild(buildTable(
      "Synthetic CSP policy baseline (" + csp.files.length + " policies)",
      ["Path", "Score", "Grade", "Directives", "Findings", "Advisories"],
      csp.files.map(function (f) {
        return [f.path, f.score, f.grade, f.counts.directives, f.counts.findings, f.counts.advisories];
      })
    ));
    tblWrap.appendChild(buildTable(
      "CSP findings and advisories (" + csp.findings.length + "F + " + csp.advisories.length + "A)",
      ["Type", "Law", "Directives", "Detail"],
      csp.findings.map(function (f) {
        return ["finding", f.law, (f.directives || []).join(", "), f.detail];
      }).concat(csp.advisories.map(function (a) {
        return ["advisory", a.law, (a.directives || []).join(", "), a.detail];
      }))
    ));
    tblWrap.appendChild(buildTable(
      "Read-only semantic HTML auditors (" + scripts.length + " shown of " + DATA.n_parity_scripts + ")",
      ["Wave", "Script", "Lines", "Bytes", "Laws", "Command"],
      scripts.map(function (s) {
        return [s.wave, s.rel_path, s.lines, s.bytes, s.laws, s.cmd];
      })
    ));
  }

  /* ---------------- Provenance Registry & Print Brief ---------------- */
  function renderProvenance() {
    var wrap = byId("shc-prov-table");
    clear(wrap);
    wrap.appendChild(buildTable(
      "Source provenance registry (" + DATA.n_datasets + " reports, " + fmtInt(DATA.sources_total_bytes) + " bytes, N = " + fmtInt(DATA.n_primary_total) + ")",
      ["Key", "Report Path", "Provenance", "Lab", "N Primary", "Bytes", "Summary"],
      DATA.sources.map(function (s) {
        return [s.key, s.path, s.provenance, s.lab, s.n_primary, fmtInt(s.bytes), s.note];
      })
    ));
  }

  function renderPrintBrief() {
    var brief = byId("shc-print-brief");
    clear(brief);
    brief.appendChild(el("h2", null, "Executive Summary — PF-30 / W65-2 Compliance Snapshot"));
    var grid = el("div", { class: "shc-print-grid" });
    [
      ["Table A11y (Site-Audit, N=614)", "54 pages · 136 tables (4 labeled, 132 missing) · 622 th cells (140 scoped, 482 missing) · 0 dangling labelledby."],
      ["Headings, Fragments & Labels", "Skip-links S1:9, H2:1 (53 scanned) · dup IDs:10 (0 broken) · video A2:37 (69 pages) · word-cap B2:1 · docs:2."],
      ["Contrast, Fonts & CLS", "292 pairs · 85 contrast errors (E1:15, E2:45, E3:25) + 34 A1 · 0 drift · 8 img/CLS findings + 11 hero LCP advisories · font budget SYNTHETIC (19F)."],
      ["CSP & Semantic Runbooks", "CSP SYNTHETIC: Hardened Grade A (100) vs Loose Grade D (20), mean 60.0 · 8 read-only l3-portfolio/scripts/*.py CLIs (4,619L)."]
    ].forEach(function (pair) {
      var box = el("div", { class: "shc-print-box" });
      box.appendChild(el("h3", null, pair[0]));
      box.appendChild(el("p", null, pair[1]));
      grid.appendChild(box);
    });
    brief.appendChild(grid);

    brief.appendChild(el("h2", null, "Source Reports Registry (10 Read-Only JSONs, 185,358 Bytes, pii_paths=0)"));
    brief.appendChild(buildTable(
      "Audited report inventory",
      ["Report", "Provenance", "N", "Bytes"],
      DATA.sources.map(function (s) { return [s.path, s.provenance, s.n_primary, s.bytes]; })
    ));

    brief.appendChild(el("h2", null, "Semantic HTML Auditor Deck (8 Read-Only Scripts, 4,619 Lines)"));
    brief.appendChild(buildTable(
      "Copy-only CLI auditors",
      ["Wave", "Script", "Lines", "Laws"],
      DATA.parity_scripts.map(function (s) { return [s.wave, s.name, s.lines, s.laws]; })
    ));
  }

  /* ---------------- Exports ---------------- */
  function buildExportData(lab) {
    if (lab === "table-a11y") {
      var rows = getFilteredTableFindings();
      return {
        filename: "pf30-table-a11y-audit",
        headers: ["page", "rule", "detail"],
        rows: rows.map(function (r) { return [r.page, r.rule, r.detail]; }),
        json: { lab: lab, provenance: "site-audit", count: rows.length, rows: rows }
      };
    }
    if (lab === "integrity") {
      var rows2 = getFilteredIntegrityFindings();
      return {
        filename: "pf30-integrity-audit",
        headers: ["domain", "source", "code", "location", "detail"],
        rows: rows2.map(function (r) { return [r.domain, r.source, r.code, r.location, r.detail]; }),
        json: { lab: lab, provenance: "site-audit", word_budget_sim: state.inWordBudget, count: rows2.length, rows: rows2 }
      };
    }
    if (lab === "contrast-cls") {
      var ct = DATA.color_token_contrast;
      var combined = (ct.error_list || []).concat(ct.advisory_list || []).filter(function (r) {
        return state.ccCode === "all" || r.code === state.ccCode;
      });
      return {
        filename: "pf30-contrast-font-cls-audit",
        headers: ["code", "where", "detail"],
        rows: combined.map(function (r) { return [r.code, r.where, r.detail]; }),
        json: {
          lab: lab,
          font_page_budget_kib_sim: state.ccFontPageKiB,
          contrast_finding_codes: ct.finding_codes,
          contrast_sample_rows: combined,
          img_lazy_cls: DATA.img_lazy_cls.by_kind,
          font_subset_synthetic_bytes: DATA.font_subset_budget.census.per_page_bytes
        }
      };
    }
    var sim = computeSimCspScore();
    var scs = getFilteredScripts();
    return {
      filename: "pf30-csp-semantic-runbooks",
      headers: ["wave", "name", "lines", "bytes", "laws", "cmd"],
      rows: scs.map(function (s) { return [s.wave, s.name, s.lines, s.bytes, s.laws, s.cmd]; }),
      json: { lab: lab, csp_baseline: DATA.csp_hardening.score_summary, csp_simulated: sim, scripts: scs }
    };
  }

  function handleExport(kind, lab) {
    var ex = buildExportData(lab);
    var statusMap = {
      "table-a11y": "ta-status",
      "integrity": "in-status",
      "contrast-cls": "cc-status",
      "csp-runbook": "cr-status"
    };
    if (kind === "csv") {
      var lines = [ex.headers.map(csvCell).join(",")];
      ex.rows.forEach(function (r) { lines.push(r.map(csvCell).join(",")); });
      downloadBlob(ex.filename + ".csv", "text/csv;charset=utf-8", lines.join("\n") + "\n");
      setStatus(statusMap[lab], "Exported " + ex.filename + ".csv (" + ex.rows.length + " rows, formula-safe).");
    } else {
      downloadBlob(ex.filename + ".json", "application/json;charset=utf-8", JSON.stringify(ex.json, null, 2) + "\n");
      setStatus(statusMap[lab], "Exported " + ex.filename + ".json.");
    }
  }

  /* ---------------- ARIA Tabs & Events ---------------- */
  function activateTab(tabId, focusTab) {
    LAB_IDS.forEach(function (id) {
      var isSelected = id === tabId;
      var btn = byId("tab-" + id);
      var panel = byId("panel-" + id);
      if (btn) {
        btn.setAttribute("aria-selected", isSelected ? "true" : "false");
        btn.setAttribute("tabindex", isSelected ? "0" : "-1");
        if (isSelected && focusTab) {
          btn.focus();
        }
      }
      if (panel) {
        if (isSelected) { panel.removeAttribute("hidden"); }
        else { panel.setAttribute("hidden", ""); }
      }
    });
  }

  function bindEvents() {
    var tabs = LAB_IDS.map(function (id) { return byId("tab-" + id); }).filter(Boolean);
    tabs.forEach(function (tab, idx) {
      tab.addEventListener("click", function () {
        activateTab(tab.getAttribute("data-tab"), false);
      });
      tab.addEventListener("keydown", function (ev) {
        var nextIdx = idx;
        if (ev.key === "ArrowRight") { nextIdx = (idx + 1) % tabs.length; }
        else if (ev.key === "ArrowLeft") { nextIdx = (idx - 1 + tabs.length) % tabs.length; }
        else if (ev.key === "Home") { nextIdx = 0; }
        else if (ev.key === "End") { nextIdx = tabs.length - 1; }
        else { return; }
        ev.preventDefault();
        activateTab(tabs[nextIdx].getAttribute("data-tab"), true);
      });
    });

    document.querySelectorAll("[data-ta-rule]").forEach(function (btn) {
      btn.addEventListener("click", function () { setTaRule(btn.getAttribute("data-ta-rule")); });
    });
    byId("ta-search").addEventListener("input", function (ev) {
      state.taSearch = ev.target.value || "";
      renderTableA11y();
    });

    document.querySelectorAll("[data-in-domain]").forEach(function (btn) {
      btn.addEventListener("click", function () { setInDomain(btn.getAttribute("data-in-domain")); });
    });
    byId("in-budget-slider").addEventListener("input", function (ev) {
      state.inWordBudget = Number(ev.target.value) || 2500;
      renderIntegrity();
    });

    document.querySelectorAll("[data-cc-code]").forEach(function (btn) {
      btn.addEventListener("click", function () { setCcCode(btn.getAttribute("data-cc-code")); });
    });
    byId("cc-font-slider").addEventListener("input", function (ev) {
      state.ccFontPageKiB = Number(ev.target.value) || 300;
      renderContrastCls();
    });

    document.querySelectorAll("[data-cr-wave]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.crWave = btn.getAttribute("data-cr-wave");
        document.querySelectorAll("[data-cr-wave]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderCspRunbook();
      });
    });

    ["csp-fix-inline", "csp-fix-eval", "csp-fix-wildcard", "csp-fix-frame"].forEach(function (id) {
      byId(id).addEventListener("change", function () {
        state.cspFixInline = byId("csp-fix-inline").checked;
        state.cspFixEval = byId("csp-fix-eval").checked;
        state.cspFixWildcard = byId("csp-fix-wildcard").checked;
        state.cspFixFrame = byId("csp-fix-frame").checked;
        renderCspRunbook();
      });
    });

    document.querySelectorAll("[data-export]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        handleExport(btn.getAttribute("data-export"), btn.getAttribute("data-lab"));
      });
    });

    document.querySelectorAll("[data-copy-target]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var targetId = btn.getAttribute("data-copy-target");
        var pre = byId(targetId);
        if (!pre) { return; }
        var statusId = targetId === "repro-ta" ? "ta-status"
          : targetId === "repro-in" ? "in-status"
          : targetId === "repro-cc" ? "cc-status"
          : "cr-status";
        copyText(pre.textContent || "", statusId, targetId);
      });
    });
  }

  /* ---------------- Init ---------------- */
  bindEvents();
  renderTableA11y();
  renderIntegrity();
  renderContrastCls();
  renderCspRunbook();
  renderProvenance();
  renderPrintBrief();
})();
