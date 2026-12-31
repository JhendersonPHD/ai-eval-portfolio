/* ===========================================================================
 * seo-route-budget-observatory.js — Zero-CDN offline interactive engine for
 * site/seo-route-budget-observatory.html (PF-29 / W63-2).
 * Strict textContent-only DOM construction; no raw HTML string injection or
 * inline style mutation.
 * =========================================================================== */
(function () {
  "use strict";

  var DATA = window.SEO_ROUTE_BUDGET_DATA;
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

  var LAB_IDS = ["route-webfont", "link-graph", "seo-matrix", "ci-duration"];

  var state = {
    rwRoute: "planted",
    rwJsCapPct: 40,
    lgFilter: "all",
    lgSearch: "",
    smFilter: "all",
    ciJob: "all",
    ciDomPct: 40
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

  function setStatus(id, msg) {
    var node = byId(id);
    if (node) {
      node.textContent = msg;
    }
  }

  function makeSvg(w, h, titleText) {
    var svg = svgEl("svg", {
      viewBox: "0 0 " + w + " " + h,
      class: "srb-svg",
      role: "img",
      "aria-label": titleText
    });
    svg.appendChild(svgEl("title", null, titleText));
    return svg;
  }

  function addKpis(container, items) {
    clear(container);
    items.forEach(function (item) {
      var cls = "srb-kpi" + (item.tone ? " srb-kpi--" + item.tone : "");
      var card = el("div", { class: cls });
      card.appendChild(el("div", { class: "srb-kpi-label" }, item.label));
      card.appendChild(el("div", { class: "srb-kpi-val" }, item.val));
      if (item.sub) {
        card.appendChild(el("div", { class: "srb-kpi-sub" }, item.sub));
      }
      container.appendChild(card);
    });
  }

  function buildTable(title, columns, rows) {
    var wrap = el("div");
    if (title) {
      wrap.appendChild(el("h4", { class: "srb-table-title" }, title));
    }
    var table = el("table", { class: "srb-table" });
    var thead = el("thead");
    var hr = el("tr");
    columns.forEach(function (c) {
      hr.appendChild(el("th", { scope: "col", class: c.num ? "num" : null }, c.label));
    });
    thead.appendChild(hr);
    table.appendChild(thead);

    var tbody = el("tbody");
    rows.forEach(function (row) {
      var tr = el("tr");
      columns.forEach(function (c, i) {
        var val = row[i];
        tr.appendChild(el("td", { class: c.num ? "num" : null }, val === null || val === undefined ? "" : String(val)));
      });
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    wrap.appendChild(table);
    return wrap;
  }

  /* ---------------- CSV / JSON Export ---------------- */
  function csvCell(val) {
    var s = val === null || val === undefined ? "" : String(val);
    if (/^[=+\-@\t\r]/.test(s)) {
      s = "'" + s;
    }
    if (/[",\r\n]/.test(s)) {
      return "\"" + s.replace(/"/g, "\"\"") + "\"";
    }
    return s;
  }

  function downloadBlob(filename, content, mime) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = el("a", { href: url, download: filename });
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 1000);
  }

  function getExportPayload(labId) {
    if (labId === "route-webfont") {
      var r = DATA.route_weight_budget.routes.find(function (x) { return x.id === state.rwRoute; }) || DATA.route_weight_budget.routes[0];
      var rows = r.assets_detail.map(function (a) {
        return {
          route: r.id,
          asset_id: a.id,
          kind: a.kind,
          bytes: a.bytes,
          transfer_bytes: a.transfer_bytes,
          measured: a.measured,
          ceiling: a.ceiling,
          ceiling_source: a.ceiling_source
        };
      });
      return {
        filename: "pf29-route-weight-" + r.id,
        headers: ["route", "asset_id", "kind", "bytes", "transfer_bytes", "measured", "ceiling", "ceiling_source"],
        rows: rows,
        json: {
          provenance: "synthetic",
          route: r,
          simulated_js_share_cap_pct: state.rwJsCapPct,
          webfont_hints: DATA.webfont_hints
        }
      };
    }
    if (labId === "link-graph") {
      var merged = getFilteredLinkPages();
      return {
        filename: "pf29-link-graph-" + state.lgFilter,
        headers: ["page", "depth", "inbound", "out_edges", "has_breadcrumb", "crumb_depth", "anchors", "blank_links", "external_plain"],
        rows: merged,
        json: {
          provenance: "site-audit",
          filter: state.lgFilter,
          search: state.lgSearch,
          pages: merged
        }
      };
    }
    if (labId === "seo-matrix") {
      var seoRows = buildSeoExportRows();
      return {
        filename: "pf29-seo-matrix-" + state.smFilter,
        headers: ["category", "page", "law_or_verdict", "detail", "provenance"],
        rows: seoRows,
        json: {
          filter: state.smFilter,
          jsonld_summary: DATA.jsonld_required_fields.summary,
          og_dims_summary: DATA.og_image_dims.summary,
          og_parity_stats: DATA.og_card_parity.stats,
          robots_sitemap_summary: DATA.robots_sitemap_count.summary,
          robots_meta_stats: DATA.robots_meta_interplay.stats,
          rows: seoRows
        }
      };
    }
    var ciRows = getFilteredCiRows();
    return {
      filename: "pf29-ci-duration-" + state.ciJob,
      headers: ["job", "step", "duration_s", "share_pct", "over_simulated_cap"],
      rows: ciRows.map(function (row) {
        var share = (row.duration_s / DATA.ci_duration_budget.stats.run_total_s) * 100;
        return {
          job: row.job,
          step: row.step,
          duration_s: row.duration_s,
          share_pct: Number(share.toFixed(2)),
          over_simulated_cap: share > state.ciDomPct
        };
      }),
      json: {
        provenance: "ci-audit",
        verdict: DATA.ci_duration_budget.verdict,
        stats: DATA.ci_duration_budget.stats,
        simulated_dominant_pct: state.ciDomPct,
        rows: ciRows,
        parity_scripts: DATA.parity_scripts
      }
    };
  }

  function handleExport(kind, labId) {
    var payload = getExportPayload(labId);
    var statusMap = {
      "route-webfont": "rw-status",
      "link-graph": "lg-status",
      "seo-matrix": "sm-status",
      "ci-duration": "ci-status"
    };
    if (kind === "json") {
      downloadBlob(payload.filename + ".json", JSON.stringify(payload.json, null, 2), "application/json");
      setStatus(statusMap[labId], "Exported " + payload.filename + ".json");
      return;
    }
    var lines = [payload.headers.map(csvCell).join(",")];
    payload.rows.forEach(function (row) {
      lines.push(payload.headers.map(function (h) { return csvCell(row[h]); }).join(","));
    });
    downloadBlob(payload.filename + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
    setStatus(statusMap[labId], "Exported " + payload.filename + ".csv (" + payload.rows.length + " rows)");
  }

  /* ---------------- Clipboard Copy ---------------- */
  function copyText(text, btn, statusId) {
    function done(ok) {
      var orig = btn.getAttribute("data-orig-label") || btn.textContent;
      if (!btn.getAttribute("data-orig-label")) {
        btn.setAttribute("data-orig-label", orig);
      }
      btn.textContent = ok ? "Copied" : "Copy ready";
      if (statusId) {
        setStatus(statusId, ok ? "Copied CLI command to clipboard." : "Select command text to copy.");
      }
      window.setTimeout(function () {
        btn.textContent = orig;
      }, 1500);
    }

    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        done(true);
      }).catch(function () {
        done(false);
      });
      return;
    }
    try {
      var ta = el("textarea", { "aria-hidden": "true" }, text);
      document.body.appendChild(ta);
      ta.select();
      var ok = document.execCommand("copy");
      document.body.removeChild(ta);
      done(!!ok);
    } catch (_err) {
      done(false);
    }
  }

  /* ---------------- ARIA Tabs ---------------- */
  function activateTab(tabId, focusTab) {
    LAB_IDS.forEach(function (id) {
      var tab = byId("tab-" + id);
      var panel = byId("panel-" + id);
      var active = id === tabId;
      if (tab) {
        tab.setAttribute("aria-selected", active ? "true" : "false");
        tab.setAttribute("tabindex", active ? "0" : "-1");
        if (active && focusTab) {
          tab.focus();
        }
      }
      if (panel) {
        if (active) {
          panel.removeAttribute("hidden");
        } else {
          panel.setAttribute("hidden", "");
        }
      }
    });
  }

  function wireTabs() {
    LAB_IDS.forEach(function (id, idx) {
      var tab = byId("tab-" + id);
      if (!tab) { return; }
      tab.addEventListener("click", function () {
        activateTab(id, false);
      });
      tab.addEventListener("keydown", function (ev) {
        var nextIdx = idx;
        if (ev.key === "ArrowRight") {
          nextIdx = (idx + 1) % LAB_IDS.length;
        } else if (ev.key === "ArrowLeft") {
          nextIdx = (idx - 1 + LAB_IDS.length) % LAB_IDS.length;
        } else if (ev.key === "Home") {
          nextIdx = 0;
        } else if (ev.key === "End") {
          nextIdx = LAB_IDS.length - 1;
        } else {
          return;
        }
        ev.preventDefault();
        activateTab(LAB_IDS[nextIdx], true);
      });
    });
  }

  /* ---------------- LAB 01: Route-Weight & Webfont Hints ---------------- */
  function renderLab1() {
    var rw = DATA.route_weight_budget;
    var wf = DATA.webfont_hints;
    var route = rw.routes.find(function (r) { return r.id === state.rwRoute; }) || rw.routes[0];
    var jsExceeded = route.js_share_pct > state.rwJsCapPct;

    byId("rw-route-label").textContent = route.id + " (" + route.path + ")";
    byId("rw-js-cap-val").textContent = state.rwJsCapPct + (state.rwJsCapPct === 40 ? "% (builtin)" : "% (simulated)");

    addKpis(byId("rw-kpis"), [
      {
        label: "Route Total Bytes",
        val: fmtBytes(route.total_bytes),
        sub: "Budget: " + fmtBytes(route.total_budget),
        tone: route.over_budget ? "rd" : "em"
      },
      {
        label: "Headroom",
        val: (route.headroom_bytes >= 0 ? "+" : "") + fmtBytes(route.headroom_bytes),
        sub: route.over_budget ? "OVER BUDGET (synthetic)" : "Within 1 MiB ceiling",
        tone: route.headroom_bytes < 0 ? "rd" : "em"
      },
      {
        label: "JS Share vs. Cap",
        val: route.js_share_pct.toFixed(1) + "%",
        sub: jsExceeded ? "Exceeds " + state.rwJsCapPct + "% cap (A2)" : "Under " + state.rwJsCapPct + "% cap",
        tone: jsExceeded ? "am" : "cy"
      },
      {
        label: "Webfont Hints (rc=1)",
        val: wf.findings.length + "F / " + wf.advisories.length + "A",
        sub: wf.census.font_preloads_seen + " preloads · " + wf.census.fontface_blocks_seen + " @font-face",
        tone: "rd"
      }
    ]);

    /* Asset transfer bytes vs ceiling chart */
    var assets = route.assets_detail.slice();
    var w = 780;
    var rowH = 38;
    var padTop = 30;
    var padLeft = 152;
    var padRight = 132;
    var plotW = w - padLeft - padRight;
    var h = padTop + assets.length * rowH + 26;
    var maxVal = 1;
    assets.forEach(function (a) {
      maxVal = Math.max(maxVal, Math.abs(a.measured || 0), a.ceiling || 0);
    });
    var svg = makeSvg(w, h, "Asset measured transfer bytes versus built-in ceiling for route " + route.id);
    svg.appendChild(svgEl("text", { x: padLeft, y: 18, fill: COLORS.fg3, "font-size": 11, "font-family": "ui-monospace, monospace" }, "Measured Bytes (bar) vs. Per-Kind Ceiling (vertical marker)"));

    assets.forEach(function (a, i) {
      var y = padTop + i * rowH;
      var over = a.ceiling !== null && a.measured > a.ceiling;
      var bad = a.measured <= 0 || a.kind === "None";
      var barColor = over ? COLORS.rd : (bad ? COLORS.am : COLORS.cy);
      var barW = Math.max(a.measured > 0 ? 4 : 2, (Math.max(0, a.measured) / maxVal) * plotW);

      svg.appendChild(svgEl("text", { x: padLeft - 10, y: y + 18, fill: COLORS.fg2, "font-size": 12, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, trunc(a.id, 18)));
      svg.appendChild(svgEl("rect", { x: padLeft, y: y + 5, width: plotW, height: 18, rx: 4, fill: COLORS.panel2 }));

      var hit = svgEl("g", { class: "srb-svg-hit", tabindex: "0", role: "button", "aria-label": "Inspect asset " + a.id });
      hit.appendChild(svgEl("rect", { x: padLeft, y: y + 5, width: barW, height: 18, rx: 4, fill: barColor }));
      if (a.ceiling !== null && a.ceiling > 0) {
        var cx = padLeft + Math.min(plotW, (a.ceiling / maxVal) * plotW);
        hit.appendChild(svgEl("line", { x1: cx, y1: y + 1, x2: cx, y2: y + 27, stroke: COLORS.em, "stroke-width": 2, "stroke-dasharray": "3 2" }));
      }
      hit.appendChild(svgEl("text", { x: padLeft + plotW + 10, y: y + 18, fill: over ? COLORS.rd : COLORS.fg3, "font-size": 11, "font-family": "ui-monospace, monospace" }, fmtBytes(a.measured) + (over ? " OVER" : "")));

      function selectAsset() {
        byId("rw-asset-detail").textContent =
          "Route " + route.id + " / " + a.id + " (kind=" + a.kind + "): raw=" + fmtBytes(a.bytes) +
          ", transfer=" + (a.transfer_bytes === null ? "null" : fmtBytes(a.transfer_bytes)) +
          ", measured=" + fmtBytes(a.measured) +
          ", ceiling=" + (a.ceiling === null ? "none" : fmtBytes(a.ceiling) + " [" + a.ceiling_source + "]") +
          (over ? " \u2192 OVER CEILING" : "");
      }
      hit.addEventListener("click", selectAsset);
      hit.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          selectAsset();
        }
      });
      svg.appendChild(hit);
    });
    var chartWrap = byId("rw-assets-chart");
    clear(chartWrap);
    chartWrap.appendChild(svg);

    /* Finding kinds chart */
    var fkEntries = Object.keys(rw.finding_kinds).map(function (k) {
      return { label: k, count: rw.finding_kinds[k], color: COLORS.rd };
    });
    fkEntries.push({ label: "js_dominant (A2 adv)", count: rw.advisories.length, color: COLORS.am });
    var fkSvg = makeSvg(460, 260, "Route-weight finding kinds count");
    var maxFk = 3;
    fkEntries.forEach(function (item, idx) {
      var y = 20 + idx * 29;
      var bw = (item.count / maxFk) * 190;
      fkSvg.appendChild(svgEl("text", { x: 196, y: y + 14, fill: COLORS.fg2, "font-size": 11, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, item.label));
      fkSvg.appendChild(svgEl("rect", { x: 206, y: y + 2, width: 190, height: 16, rx: 4, fill: COLORS.panel2 }));
      fkSvg.appendChild(svgEl("rect", { x: 206, y: y + 2, width: bw, height: 16, rx: 4, fill: item.color }));
      fkSvg.appendChild(svgEl("text", { x: 406, y: y + 14, fill: COLORS.fg, "font-size": 11, "font-family": "ui-monospace, monospace" }, item.count));
    });
    clear(byId("rw-findings-chart"));
    byId("rw-findings-chart").appendChild(fkSvg);

    /* Webfont hints chart */
    var wfItems = [
      { label: "font_preloads_seen", count: wf.census.font_preloads_seen, color: COLORS.cy },
      { label: "fontface_blocks_seen", count: wf.census.fontface_blocks_seen, color: COLORS.cy },
      { label: "fontface_display_decl", count: wf.census.fontface_display_declared, color: COLORS.em },
      { label: "missing_crossorigin", count: wf.by_law.font_preload_missing_crossorigin || 0, color: COLORS.rd },
      { label: "display_non_swap", count: wf.by_law.fontface_display_non_swap || 0, color: COLORS.rd },
      { label: "missing_font_display", count: wf.by_law.fontface_missing_font_display || 0, color: COLORS.rd },
      { label: "missing_type (adv)", count: wf.by_code.font_preload_missing_type || 0, color: COLORS.am }
    ];
    var wfSvg = makeSvg(460, 232, "Webfont hints census and findings");
    wfItems.forEach(function (item, idx) {
      var y = 20 + idx * 29;
      var bw = (item.count / 3) * 190;
      wfSvg.appendChild(svgEl("text", { x: 196, y: y + 14, fill: COLORS.fg2, "font-size": 11, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, item.label));
      wfSvg.appendChild(svgEl("rect", { x: 206, y: y + 2, width: 190, height: 16, rx: 4, fill: COLORS.panel2 }));
      wfSvg.appendChild(svgEl("rect", { x: 206, y: y + 2, width: bw, height: 16, rx: 4, fill: item.color }));
      wfSvg.appendChild(svgEl("text", { x: 406, y: y + 14, fill: COLORS.fg, "font-size": 11, "font-family": "ui-monospace, monospace" }, item.count));
    });
    clear(byId("rw-webfont-chart"));
    byId("rw-webfont-chart").appendChild(wfSvg);

    /* Tables */
    var tables = byId("rw-tables");
    clear(tables);
    var assetRows = [];
    rw.routes.forEach(function (rt) {
      rt.assets_detail.forEach(function (a) {
        assetRows.push([rt.id, a.id, a.kind, a.bytes, a.transfer_bytes === null ? "null" : a.transfer_bytes, a.measured, a.ceiling === null ? "none" : a.ceiling]);
      });
    });
    tables.appendChild(buildTable("Route-Weight Fixture Assets (N = 8)", [
      { label: "Route" }, { label: "Asset" }, { label: "Kind" },
      { label: "Raw B", num: true }, { label: "Transfer B", num: true },
      { label: "Measured B", num: true }, { label: "Ceiling B", num: true }
    ], assetRows));

    var rwFrows = rw.findings.map(function (f) {
      return ["finding", f.route, f.law, f.kind, f.detail];
    }).concat(rw.advisories.map(function (a) {
      return ["advisory", a.route, a.law, a.kind, a.detail];
    }));
    tables.appendChild(buildTable("W192 Route-Weight Findings (10) & Advisories (1)", [
      { label: "Severity" }, { label: "Route" }, { label: "Law" }, { label: "Kind" }, { label: "Detail" }
    ], rwFrows));

    var wfRows = wf.findings.map(function (f) {
      return ["finding", f.law, f.line, f.detail];
    }).concat(wf.advisories.map(function (a) {
      return ["advisory", a.law, a.line, a.detail];
    }));
    tables.appendChild(buildTable("Webfont Hints Fixture Findings (3) & Advisories (1)", [
      { label: "Severity" }, { label: "Law" }, { label: "Line", num: true }, { label: "Detail" }
    ], wfRows));
  }

  /* ---------------- LAB 02: Link-Graph, Depth & rel="noopener" ---------------- */
  function getMergedLinkPages() {
    var bcMap = {};
    DATA.breadcrumb_nav_depth.pages.forEach(function (p) {
      bcMap[p.page] = p;
    });
    var relMap = {};
    DATA.link_target_rel.pages.forEach(function (p) {
      var anchors = p.anchors || [];
      var blank = 0;
      var extPlain = 0;
      anchors.forEach(function (a) {
        if (a.target === "_blank") { blank += 1; }
        if (a.verdict === "external_plain") { extPlain += 1; }
      });
      relMap[p.page] = { anchors: anchors.length, blank_links: blank, external_plain: extPlain };
    });

    return DATA.internal_anchor_depth.pages.map(function (p) {
      var bc = bcMap[p.page] || { has_nav: false, chain_depth: 0 };
      var rl = relMap[p.page] || { anchors: 0, blank_links: 0, external_plain: 0 };
      return {
        page: p.page,
        depth: p.depth,
        inbound: p.inbound,
        out_edges: p.out_edges,
        has_breadcrumb: !!bc.has_nav,
        crumb_depth: bc.chain_depth || 0,
        anchors: rl.anchors,
        blank_links: rl.blank_links,
        external_plain: rl.external_plain
      };
    });
  }

  var MERGED_LINK_PAGES = getMergedLinkPages();

  function getFilteredLinkPages() {
    var q = state.lgSearch.trim().toLowerCase();
    return MERGED_LINK_PAGES.filter(function (p) {
      if (q && p.page.toLowerCase().indexOf(q) === -1) { return false; }
      if (state.lgFilter === "0-1") { return p.depth !== null && p.depth <= 1; }
      if (state.lgFilter === "2") { return p.depth === 2; }
      if (state.lgFilter === "3-4") { return p.depth !== null && p.depth >= 3; }
      if (state.lgFilter === "orphan") { return p.depth === null; }
      if (state.lgFilter === "breadcrumb") { return p.has_breadcrumb; }
      return true;
    }).sort(function (a, b) {
      return (b.inbound - a.inbound) || a.page.localeCompare(b.page);
    });
  }

  function renderLab2() {
    var ia = DATA.internal_anchor_depth;
    var bc = DATA.breadcrumb_nav_depth;
    var lr = DATA.link_target_rel;
    var filtered = getFilteredLinkPages();

    var labelMap = {
      all: "All Pages (89)",
      "0-1": "Depth 0\u20131 (52)",
      "2": "Depth 2 (19)",
      "3-4": "Depth 3\u20134 (3)",
      orphan: "Orphans (15)",
      breadcrumb: "Has Breadcrumb (7)"
    };
    byId("lg-filter-label").textContent = labelMap[state.lgFilter] || "All";
    byId("lg-count-label").textContent = filtered.length + " shown";

    addKpis(byId("lg-kpis"), [
      { label: "Reachable / Orphans", val: ia.census.reachable + " / " + ia.census.orphans, sub: ia.census.edges + " internal edges", tone: "cy" },
      { label: "Max Click Depth", val: String(ia.census.max_depth_observed), sub: "Budget: " + ia.max_depth + " (1 D1 finding)", tone: "am" },
      { label: "Breadcrumb <nav>", val: bc.summary.pages_with_nav + " / " + bc.summary.pages, sub: bc.summary.crumbs_checked + " crumbs · 0 findings", tone: "em" },
      { label: "rel=\"noopener\" Gate", val: lr.summary.blank_links + " / " + lr.summary.blank_links, sub: "0 missing · " + lr.summary.advisories + " plain ext adv", tone: "em" }
    ]);

    /* Histogram */
    var bins = [
      { key: "0", label: "d=0", val: ia.histogram["0"] || 0, color: COLORS.em },
      { key: "1", label: "d=1", val: ia.histogram["1"] || 0, color: COLORS.cy },
      { key: "2", label: "d=2", val: ia.histogram["2"] || 0, color: COLORS.cy },
      { key: "3", label: "d=3", val: ia.histogram["3"] || 0, color: COLORS.am },
      { key: "4", label: "d=4 (>3)", val: ia.histogram["4"] || 0, color: COLORS.rd },
      { key: "unreachable", label: "Orphan", val: ia.histogram.unreachable || 0, color: COLORS.pu }
    ];
    var hSvg = makeSvg(460, 220, "BFS click-depth histogram from index.html");
    var maxBin = 55;
    bins.forEach(function (b, i) {
      var x = 36 + i * 68;
      var bh = (b.val / maxBin) * 145;
      var y = 172 - bh;
      var hit = svgEl("g", { class: "srb-svg-hit", tabindex: "0", role: "button", "aria-label": "Inspect depth " + b.label });
      hit.appendChild(svgEl("rect", { x: x, y: y, width: 48, height: Math.max(2, bh), rx: 5, fill: b.color }));
      hit.appendChild(svgEl("text", { x: x + 24, y: y - 6, fill: COLORS.fg, "font-size": 12, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, b.val));
      hit.appendChild(svgEl("text", { x: x + 24, y: 194, fill: COLORS.fg3, "font-size": 11, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, b.label));

      function pickBin() {
        var matches = MERGED_LINK_PAGES.filter(function (p) {
          return b.key === "unreachable" ? p.depth === null : String(p.depth) === b.key;
        }).map(function (p) { return p.page; });
        byId("lg-depth-detail").textContent =
          "Depth " + b.label + ": " + matches.length + " pages. Sample: " + matches.slice(0, 6).join(", ") + (matches.length > 6 ? " \u2026" : "");
      }
      hit.addEventListener("click", pickBin);
      hit.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); pickBin(); }
      });
      hSvg.appendChild(hit);
    });
    clear(byId("lg-depth-chart"));
    byId("lg-depth-chart").appendChild(hSvg);

    /* rel=noopener summary chart */
    var okInternal = lr.summary.anchors_checked - lr.summary.blank_links - lr.summary.advisories;
    var relItems = [
      { label: "Total checked", val: lr.summary.anchors_checked, color: COLORS.cy },
      { label: "Other ok anchors", val: okInternal, color: COLORS.em },
      { label: "_blank + noopener", val: lr.summary.blank_links, color: COLORS.em },
      { label: "ext_plain (adv)", val: lr.summary.advisories, color: COLORS.am },
      { label: "missing noopener", val: lr.summary.findings, color: COLORS.rd }
    ];
    var rSvg = makeSvg(460, 220, "Link target and rel=noopener audit breakdown");
    relItems.forEach(function (it, i) {
      var y = 26 + i * 36;
      var bw = it.val > 0 ? Math.max(4, (it.val / lr.summary.anchors_checked) * 210) : 0;
      rSvg.appendChild(svgEl("text", { x: 158, y: y + 14, fill: COLORS.fg2, "font-size": 11, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, it.label));
      rSvg.appendChild(svgEl("rect", { x: 168, y: y + 2, width: 210, height: 16, rx: 4, fill: COLORS.panel2 }));
      rSvg.appendChild(svgEl("rect", { x: 168, y: y + 2, width: bw, height: 16, rx: 4, fill: it.color }));
      rSvg.appendChild(svgEl("text", { x: 388, y: y + 14, fill: COLORS.fg, "font-size": 11, "font-family": "ui-monospace, monospace" }, fmtInt(it.val)));
    });
    clear(byId("lg-rel-chart"));
    byId("lg-rel-chart").appendChild(rSvg);

    /* Top inbound hubs chart */
    var topSlice = filtered.slice(0, 14);
    var maxEdge = 10;
    topSlice.forEach(function (p) {
      maxEdge = Math.max(maxEdge, p.inbound, p.out_edges);
    });
    var hsH = Math.max(120, 32 + topSlice.length * 28);
    var hsSvg = makeSvg(860, hsH, "Top inbound hubs and outbound edges");
    hsSvg.appendChild(svgEl("text", { x: 280, y: 18, fill: COLORS.cy, "font-size": 11, "font-family": "ui-monospace, monospace" }, "\u25a0 inbound"));
    hsSvg.appendChild(svgEl("text", { x: 372, y: 18, fill: COLORS.em, "font-size": 11, "font-family": "ui-monospace, monospace" }, "\u25a0 out_edges"));
    topSlice.forEach(function (p, i) {
      var y = 28 + i * 28;
      var inW = p.inbound > 0 ? Math.max(2, (p.inbound / maxEdge) * 440) : 0;
      var outW = p.out_edges > 0 ? Math.max(2, (p.out_edges / maxEdge) * 440) : 0;
      var hit = svgEl("g", { class: "srb-svg-hit", tabindex: "0", role: "button", "aria-label": "Inspect page " + p.page });
      hit.appendChild(svgEl("text", { x: 270, y: y + 15, fill: COLORS.fg2, "font-size": 11, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, trunc(p.page, 34)));
      hit.appendChild(svgEl("rect", { x: 280, y: y + 3, width: 440, height: 18, rx: 3, fill: COLORS.panel2 }));
      hit.appendChild(svgEl("rect", { x: 280, y: y + 3, width: inW, height: 8, rx: 2, fill: COLORS.cy }));
      hit.appendChild(svgEl("rect", { x: 280, y: y + 13, width: outW, height: 8, rx: 2, fill: COLORS.em }));
      hit.appendChild(svgEl("text", { x: 730, y: y + 15, fill: COLORS.fg3, "font-size": 11, "font-family": "ui-monospace, monospace" },
        "in=" + p.inbound + " out=" + p.out_edges + " d=" + (p.depth === null ? "orph" : p.depth)));

      function pickPage() {
        byId("lg-page-detail").textContent =
          p.page + " | depth=" + (p.depth === null ? "unreachable" : p.depth) +
          " | inbound=" + p.inbound + " | out_edges=" + p.out_edges +
          " | breadcrumb_nav=" + (p.has_breadcrumb ? "yes (depth " + p.crumb_depth + ")" : "no") +
          " | anchors=" + p.anchors + " | _blank=" + p.blank_links + " | external_plain=" + p.external_plain;
      }
      hit.addEventListener("click", pickPage);
      hit.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); pickPage(); }
      });
      hsSvg.appendChild(hit);
    });
    if (topSlice.length === 0) {
      hsSvg.appendChild(svgEl("text", { x: 430, y: 64, fill: COLORS.fg3, "font-size": 13, "text-anchor": "middle" }, "No pages match the active filter and search query."));
    }
    clear(byId("lg-hub-chart"));
    byId("lg-hub-chart").appendChild(hsSvg);

    /* Tables */
    var wrap = byId("lg-tables");
    clear(wrap);
    wrap.appendChild(buildTable("Merged Link-Graph Pages (" + filtered.length + " shown of 89)", [
      { label: "Page" }, { label: "Depth", num: true }, { label: "Inbound", num: true },
      { label: "Out", num: true }, { label: "Breadcrumb" }, { label: "Anchors", num: true },
      { label: "_blank", num: true }, { label: "Ext Plain", num: true }
    ], filtered.map(function (p) {
      return [p.page, p.depth === null ? "orphan" : p.depth, p.inbound, p.out_edges, p.has_breadcrumb ? "depth " + p.crumb_depth : "no", p.anchors, p.blank_links, p.external_plain];
    })));

    wrap.appendChild(buildTable("Breadcrumb <nav> Pages (7)", [
      { label: "Page" }, { label: "Chain Depth", num: true }, { label: "Too Deep" }, { label: "Crumbs" }
    ], bc.pages.filter(function (p) { return p.has_nav; }).map(function (p) {
      return [p.page, p.chain_depth, p.chain_too_deep ? "yes" : "no", p.crumbs.map(function (c) { return c.href || "(current)"; }).join(" > ")];
    })));

    wrap.appendChild(buildTable("External Plain Link Advisories (80)", [
      { label: "Page" }, { label: "Index", num: true }, { label: "Href" }
    ], lr.advisories.map(function (a) {
      return [a.page, a.idx, a.href];
    })));
  }

  /* ---------------- LAB 03: JSON-LD, OG-Card Parity & robots/Sitemap ---------------- */
  function buildSeoExportRows() {
    var rows = [];
    if (state.smFilter === "all" || state.smFilter === "jsonld") {
      DATA.jsonld_required_fields.findings.forEach(function (f) {
        rows.push({ category: "jsonld", page: f.page, law_or_verdict: f.law, detail: f.path + " (" + f.detail + ")", provenance: "site-audit" });
      });
    }
    if (state.smFilter === "all" || state.smFilter === "og-dims") {
      DATA.og_image_dims.findings.forEach(function (f) {
        rows.push({ category: "og-dims", page: f.page, law_or_verdict: f.verdict, detail: (f.actual_wh || []).join("x") + " " + f.asset_path, provenance: "site-audit" });
      });
    }
    if (state.smFilter === "all" || state.smFilter === "og-parity") {
      DATA.og_card_parity.findings.forEach(function (f) {
        rows.push({ category: "og-parity", page: f.page, law_or_verdict: f.law + " " + f.kind, detail: f.detail, provenance: "site-audit" });
      });
    }
    if (state.smFilter === "all" || state.smFilter === "sitemap") {
      DATA.robots_sitemap_count.findings.forEach(function (f) {
        rows.push({ category: "sitemap", page: f.page, law_or_verdict: f.law, detail: "Local HTML page absent from sitemap.xml snapshot", provenance: "site-audit" });
      });
    }
    return rows;
  }

  function renderLab3() {
    var jl = DATA.jsonld_required_fields;
    var od = DATA.og_image_dims;
    var op = DATA.og_card_parity;
    var ob = DATA.og_image_budget;
    var rs = DATA.robots_sitemap_count;
    var rm = DATA.robots_meta_interplay;
    var sa = DATA.sitemap_audit;

    var filterLabels = {
      all: "All Live Findings (119)",
      jsonld: "JSON-LD Missing (11)",
      "og-dims": "OG Dims (75)",
      "og-parity": "OG Parity F3 (25)",
      sitemap: "Not in Sitemap (8)"
    };
    byId("sm-filter-label").textContent = filterLabels[state.smFilter] || "All";

    addKpis(byId("sm-kpis"), [
      { label: "JSON-LD Nodes", val: fmtInt(jl.summary.nodes), sub: jl.summary.blocks + " blocks · " + jl.summary.findings + " findings", tone: "am" },
      { label: "OG Image Dims", val: od.summary.pages_with_og + " / " + od.summary.pages, sub: od.summary.by_law.aspect_mismatch + " aspect · " + od.summary.by_law.below_guideline + " small", tone: "rd" },
      { label: "OG Card Parity", val: op.verdict, sub: op.census.F3 + " F3 · " + op.advisories.length + " advisories", tone: "rd" },
      { label: "robots / Sitemap", val: rs.summary.matched + " / " + rs.summary.local_pages, sub: "0 noindex · meta " + rm.verdict, tone: "em" }
    ]);

    /* Surface grid chart */
    var grid = op.stats.surface_grid;
    var gKeys = Object.keys(grid);
    var gSvg = makeSvg(460, 275, "Open Graph and Twitter Card surface coverage out of 89 pages");
    gKeys.forEach(function (k, i) {
      var y = 18 + i * 28;
      var val = grid[k];
      var bw = (val / 89) * 235;
      var col = val >= 75 ? COLORS.em : COLORS.am;
      gSvg.appendChild(svgEl("text", { x: 158, y: y + 14, fill: COLORS.fg2, "font-size": 11, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, k));
      gSvg.appendChild(svgEl("rect", { x: 168, y: y + 2, width: 235, height: 16, rx: 4, fill: COLORS.panel2 }));
      gSvg.appendChild(svgEl("rect", { x: 168, y: y + 2, width: bw, height: 16, rx: 4, fill: col }));
      gSvg.appendChild(svgEl("text", { x: 412, y: y + 14, fill: COLORS.fg, "font-size": 11, "font-family": "ui-monospace, monospace" }, val + "/89"));
    });
    clear(byId("sm-surface-chart"));
    byId("sm-surface-chart").appendChild(gSvg);

    /* Sync & aspect chart */
    var syncItems = [
      { label: "sitemap matched", val: rs.summary.matched, max: 89, color: COLORS.em },
      { label: "not in sitemap", val: rs.summary.page_not_in_sitemap, max: 89, color: COLORS.am },
      { label: "noindex pages", val: rm.stats.noindex_pages.length, max: 89, color: COLORS.em },
      { label: "OG aspect mismatch", val: od.summary.by_law.aspect_mismatch, max: 89, color: COLORS.rd },
      { label: "OG below guideline", val: od.summary.by_law.below_guideline, max: 89, color: COLORS.rd },
      { label: "OG meta absent", val: od.summary.og_meta_absent, max: 89, color: COLORS.pu },
      { label: "budget fixture (syn)", val: ob.findings.length, max: 10, color: COLORS.em }
    ];
    var sSvg = makeSvg(460, 275, "OG aspect mismatch and robots/sitemap synchronization counts");
    syncItems.forEach(function (it, i) {
      var y = 22 + i * 34;
      var bw = it.val > 0 ? Math.max(4, (it.val / it.max) * 210) : 0;
      sSvg.appendChild(svgEl("text", { x: 170, y: y + 14, fill: COLORS.fg2, "font-size": 11, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, it.label));
      sSvg.appendChild(svgEl("rect", { x: 180, y: y + 2, width: 210, height: 16, rx: 4, fill: COLORS.panel2 }));
      sSvg.appendChild(svgEl("rect", { x: 180, y: y + 2, width: bw, height: 16, rx: 4, fill: it.color }));
      sSvg.appendChild(svgEl("text", { x: 400, y: y + 14, fill: COLORS.fg, "font-size": 11, "font-family": "ui-monospace, monospace" }, it.val));
    });
    clear(byId("sm-sync-chart"));
    byId("sm-sync-chart").appendChild(sSvg);

    /* Combined findings bar chart */
    var bars = [
      { id: "jsonld", label: "JSON-LD name_missing", val: jl.summary.by_law.name_missing || 0, color: COLORS.am, info: "Offer nodes audited for name/headline/text carrier parity across published JSON-LD blocks (incl. eval-drift-judge-bias-explorer, tradeoff-calculator)." },
      { id: "jsonld", label: "JSON-LD type_missing", val: jl.summary.by_law.type_missing || 0, color: COLORS.am, info: "JSON-LD @graph nodes checked for explicit @type declarations across all published routes." },
      { id: "og-dims", label: "OG aspect_mismatch", val: od.summary.by_law.aspect_mismatch || 0, color: COLORS.rd, info: "73 pages use 1280x720 (16:9, 1.78) vs 1200x630 (1.91:1, 6.7% deviation > 1% tolerance)." },
      { id: "og-dims", label: "OG below_guideline", val: od.summary.by_law.below_guideline || 0, color: COLORS.rd, info: "2 pages point og:image to 832x480 WebP (mcp-firewall-scan-walkthrough.html, oss-tools-hub.html)." },
      { id: "og-parity", label: "OG parity F3 mismatch", val: op.census.F3 || 0, color: COLORS.rd, info: "25 pages declare og:video tags while og:type='article' instead of video.*." },
      { id: "sitemap", label: "page_not_in_sitemap", val: rs.summary.page_not_in_sitemap || 0, color: COLORS.pu, info: "8 HTML files absent from the Dec 24 sitemap snapshot (print-checklist.html, page.html, etc.)." },
      { id: "synth", label: "sitemap fixture (syn)", val: sa.findings.length, color: COLORS.fg3, info: "Synthetic example XML fixture: duplicate_url, lastmod_stale_format, non_https_loc." }
    ];
    var fSvg = makeSvg(860, 240, "SEO, JSON-LD, OG-card and sitemap findings breakdown");
    bars.forEach(function (b, i) {
      var y = 18 + i * 30;
      var bw = b.val > 0 ? Math.max(4, (b.val / 75) * 510) : 0;
      var active = state.smFilter === "all" || state.smFilter === b.id;
      var hit = svgEl("g", { class: "srb-svg-hit", tabindex: "0", role: "button", "aria-label": "Inspect " + b.label });
      hit.appendChild(svgEl("text", { x: 226, y: y + 15, fill: active ? COLORS.fg2 : COLORS.fg3, "font-size": 11, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, b.label));
      hit.appendChild(svgEl("rect", { x: 236, y: y + 2, width: 510, height: 18, rx: 4, fill: COLORS.panel2 }));
      hit.appendChild(svgEl("rect", { x: 236, y: y + 2, width: bw, height: 18, rx: 4, fill: b.color, opacity: active ? "1" : "0.35" }));
      hit.appendChild(svgEl("text", { x: 758, y: y + 15, fill: COLORS.fg, "font-size": 11, "font-family": "ui-monospace, monospace" }, b.val));

      function pickBar() {
        byId("sm-detail").textContent = b.label + " (" + b.val + "): " + b.info;
      }
      hit.addEventListener("click", pickBar);
      hit.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); pickBar(); }
      });
      fSvg.appendChild(hit);
    });
    clear(byId("sm-findings-chart"));
    byId("sm-findings-chart").appendChild(fSvg);

    /* Tables */
    var wrap = byId("sm-tables");
    clear(wrap);
    wrap.appendChild(buildTable("JSON-LD Required-Fields Findings (11)", [
      { label: "Page" }, { label: "Law" }, { label: "Type" }, { label: "Path" }, { label: "Detail" }
    ], jl.findings.map(function (f) {
      return [f.page, f.law, f.type || "null", f.path, f.detail];
    })));

    wrap.appendChild(buildTable("Unregistered Pages Not in Dec 24 Sitemap Snapshot (8)", [
      { label: "Page" }, { label: "Law" }
    ], rs.findings.map(function (f) {
      return [f.page, f.law];
    })));

    wrap.appendChild(buildTable("OG Image Dims Findings (75)", [
      { label: "Page" }, { label: "Verdict" }, { label: "W×H" }, { label: "Asset" }
    ], od.findings.map(function (f) {
      return [f.page, f.verdict, (f.actual_wh || []).join("x"), f.asset_path];
    })));

    wrap.appendChild(buildTable("OG Card Parity F3 Findings (25)", [
      { label: "Page" }, { label: "Law" }, { label: "Kind" }, { label: "Value" }
    ], op.findings.map(function (f) {
      return [f.page, f.law, f.kind, f.value];
    })));

    wrap.appendChild(buildTable("Synthetic Sitemap & OG-Budget Fixtures (6 entries)", [
      { label: "Fixture" }, { label: "Severity" }, { label: "Law" }, { label: "Detail" }
    ], sa.findings.map(function (f) {
      return ["sitemap-audit.json", "finding", f.law, f.detail];
    }).concat(sa.advisories.map(function (a) {
      return ["sitemap-audit.json", "advisory", a.law, a.detail];
    })).concat([["og-image-budget-audit.json", "clean", "none", "1 entry checked, 0 findings, 0 advisories"]])));
  }

  /* ---------------- LAB 04: CI Duration Budget & 8 Repro Cards ---------------- */
  function getFilteredCiRows() {
    return DATA.ci_duration_budget.rows.filter(function (r) {
      if (state.ciJob === "eval") { return r.job !== "deploy"; }
      if (state.ciJob === "deploy") { return r.job === "deploy"; }
      return true;
    }).sort(function (a, b) {
      return (b.duration_s - a.duration_s) || a.step.localeCompare(b.step);
    });
  }

  function renderScriptCards() {
    var grid = byId("ci-scripts-grid");
    clear(grid);
    DATA.parity_scripts.forEach(function (sc, idx) {
      var card = el("article", { class: "srb-script-card" });
      var head = el("div", { class: "srb-script-head" });
      head.appendChild(el("span", { class: "srb-script-name" }, sc.name));
      head.appendChild(el("span", { class: "srb-script-meta" }, sc.lines + "L \u00b7 " + fmtInt(sc.bytes) + "B \u00b7 " + sc.lab.toUpperCase()));
      card.appendChild(head);
      card.appendChild(el("p", { class: "srb-script-role" }, sc.role));
      card.appendChild(el("pre", { class: "srb-script-cmd", id: "sc-cmd-" + idx }, sc.cmd));

      var btn = el("button", { type: "button", class: "srb-chip" }, "Copy Command");
      btn.addEventListener("click", function () {
        copyText(sc.cmd, btn, "ci-status");
      });
      card.appendChild(btn);
      grid.appendChild(card);
    });
  }

  function renderLab4() {
    var ci = DATA.ci_duration_budget;
    var rows = getFilteredCiRows();
    var totalS = ci.stats.run_total_s;
    var sliceS = rows.reduce(function (acc, r) { return acc + r.duration_s; }, 0);
    var maxStep = rows.length ? rows[0] : { step: "n/a", duration_s: 0 };
    var maxShare = totalS > 0 ? (maxStep.duration_s / totalS) * 100 : 0;
    var flagged = rows.filter(function (r) { return (r.duration_s / totalS) * 100 > state.ciDomPct; }).length;

    byId("ci-job-label").textContent = state.ciJob === "all" ? "All Jobs (22 steps)" : (state.ciJob === "eval" ? "Eval Gate (15 steps)" : "deploy (7 steps)");
    byId("ci-dom-val").textContent = state.ciDomPct + "% (--dominant-pct)";

    addKpis(byId("ci-kpis"), [
      { label: "Total Run Time", val: sliceS.toFixed(1) + "s", sub: ci.verdict + " · " + ci.stats.budgets + " budgets active", tone: "em" },
      { label: "Slowest Step", val: maxStep.duration_s.toFixed(1) + "s", sub: maxShare.toFixed(1) + "% of 72.0s run", tone: maxShare > state.ciDomPct ? "am" : "cy" },
      { label: "Dominant Flags (A1)", val: String(flagged), sub: "Steps > " + state.ciDomPct + "% simulated cap", tone: flagged > 0 ? "am" : "em" },
      { label: "Auditor Scripts", val: DATA.n_parity_scripts + " CLIs", sub: fmtInt(DATA.parity_scripts_lines_total) + " lines (copy-only)", tone: "pu" }
    ]);

    /* Step duration waterfall SVG */
    var maxS = 35;
    var w = 860;
    var padL = 330;
    var padR = 110;
    var plotW = w - padL - padR;
    var h = 34 + rows.length * 24;
    var svg = makeSvg(w, h, "CI workflow step duration waterfall");
    var capSec = (state.ciDomPct / 100) * totalS;
    if (capSec <= maxS) {
      var capX = padL + (capSec / maxS) * plotW;
      svg.appendChild(svgEl("line", { x1: capX, y1: 18, x2: capX, y2: h - 10, stroke: COLORS.cy, "stroke-width": 2, "stroke-dasharray": "4 3" }));
      svg.appendChild(svgEl("text", { x: capX, y: 12, fill: COLORS.cy, "font-size": 10, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, state.ciDomPct + "% (" + capSec.toFixed(1) + "s)"));
    }

    rows.forEach(function (r, i) {
      var y = 24 + i * 24;
      var share = (r.duration_s / totalS) * 100;
      var isOver = share > state.ciDomPct;
      var col = isOver ? COLORS.am : (r.job === "deploy" ? COLORS.pu : COLORS.em);
      var bw = r.duration_s > 0 ? Math.max(3, (r.duration_s / maxS) * plotW) : 1;

      var hit = svgEl("g", { class: "srb-svg-hit", tabindex: "0", role: "button", "aria-label": "Inspect step " + r.step });
      hit.appendChild(svgEl("text", { x: padL - 10, y: y + 13, fill: COLORS.fg2, "font-size": 11, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, trunc(r.step, 40)));
      hit.appendChild(svgEl("rect", { x: padL, y: y + 2, width: plotW, height: 14, rx: 3, fill: COLORS.panel2 }));
      hit.appendChild(svgEl("rect", { x: padL, y: y + 2, width: bw, height: 14, rx: 3, fill: col }));
      hit.appendChild(svgEl("text", { x: padL + plotW + 10, y: y + 13, fill: isOver ? COLORS.am : COLORS.fg3, "font-size": 11, "font-family": "ui-monospace, monospace" }, r.duration_s.toFixed(1) + "s (" + share.toFixed(1) + "%)"));

      function pickStep() {
        byId("ci-step-detail").textContent =
          "[" + r.job + "] " + r.step + " \u2014 " + r.duration_s.toFixed(1) + "s (" + share.toFixed(1) + "% of 72.0s run)" +
          (isOver ? " \u2192 EXCEEDS simulated " + state.ciDomPct + "% A1 cap" : " \u2192 within simulated cap");
      }
      hit.addEventListener("click", pickStep);
      hit.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); pickStep(); }
      });
      svg.appendChild(hit);
    });
    clear(byId("ci-steps-chart"));
    byId("ci-steps-chart").appendChild(svg);

    /* Tables */
    var wrap = byId("ci-tables");
    clear(wrap);
    wrap.appendChild(buildTable("CI Timing Steps (" + rows.length + " shown of 22)", [
      { label: "Job" }, { label: "Step" }, { label: "Seconds", num: true }, { label: "Share %", num: true }
    ], rows.map(function (r) {
      return [r.job, r.step, r.duration_s.toFixed(1), ((r.duration_s / totalS) * 100).toFixed(1) + "%"];
    })));
    wrap.appendChild(buildTable("Copy-Only Auditor Scripts (8 files, 2,692 lines)", [
      { label: "Script" }, { label: "Lab" }, { label: "Lines", num: true }, { label: "Bytes", num: true }, { label: "CLI Flags" }
    ], DATA.parity_scripts.map(function (sc) {
      return [sc.name, sc.lab.toUpperCase(), sc.lines, sc.bytes, sc.flags.join(" ")];
    })));
  }

  /* ---------------- Provenance Matrix ---------------- */
  function renderProvenance() {
    var wrap = byId("srb-prov-table");
    clear(wrap);
    wrap.appendChild(buildTable(null, [
      { label: "Path" }, { label: "Lab" }, { label: "Provenance" },
      { label: "N", num: true }, { label: "Findings", num: true },
      { label: "Advisories", num: true }, { label: "Bytes", num: true }
    ], DATA.sources.map(function (s) {
      return [s.path, s.lab.toUpperCase(), s.provenance.toUpperCase(), fmtInt(s.n_primary), s.findings, s.advisories, fmtInt(s.bytes)];
    })));
  }

  /* ---------------- Print Brief (<= 2 pages) ---------------- */
  function renderPrintBrief() {
    var brief = byId("srb-print-brief");
    clear(brief);
    brief.appendChild(el("h2", null, "SEO & Performance Gates Summary (PF-29 / W63-2)"));

    var grid = el("div", { class: "srb-print-grid" });
    var cards = [
      {
        t: "Lab 01 \u2014 Route-Weight & Webfont Hints (SYNTHETIC)",
        p: "2 planted routes, 8 assets, 10 W192 findings + 1 JS-dominant advisory (77.2% vs 40%). Webfont fixture: 2 preloads, 3 @font-face, 3 findings, 1 advisory. Zero-CDN system font stacks used in production."
      },
      {
        t: "Lab 02 \u2014 Internal Link Graph & rel=noopener (SITE-AUDIT)",
        p: "89 pages, 714 edges, 74 reachable, 15 orphans, max depth 4 (tradeoff-calculator.html). Breadcrumbs: 7/89 pages with <nav>, 0 findings. Anchors: 1,816 checked, 214/214 _blank pass noopener (0 findings), 80 plain ext advisories."
      },
      {
        t: "Lab 03 \u2014 JSON-LD, OG Parity & robots/Sitemap (MIXED)",
        p: "JSON-LD: 405 nodes, 91 blocks, 11 findings. OG dims: 75 tags (73 aspect, 2 below 1200x630). OG parity: FAIL (25 F3, 128 adv). Sitemap sync: 81/89 matched, 0 noindex (PASS). Synthetic fixtures separated."
      },
      {
        t: "Lab 04 \u2014 CI Duration Budget & 8 Repro Scripts (CI-SNAPSHOT)",
        p: "PASS: 2 jobs, 22 steps, 15 budgets, 72.0s total (slowest step 22.0s = 30.6% < 40% A1 cap). Paired with 8 copy-only scripts/*.py repro cards (2,692 lines, 112,762 bytes)."
      }
    ];
    cards.forEach(function (c) {
      var box = el("div", { class: "srb-print-box" });
      box.appendChild(el("h3", null, c.t));
      box.appendChild(el("p", null, c.p));
      grid.appendChild(box);
    });
    brief.appendChild(grid);

    brief.appendChild(el("h2", null, "13 Read-Only Source Audits (463,120 Bytes, N = 2,783, pii_paths = 0)"));
    brief.appendChild(buildTable(null, [
      { label: "Report Path" }, { label: "Prov." }, { label: "N", num: true },
      { label: "F", num: true }, { label: "A", num: true }, { label: "Bytes", num: true }
    ], DATA.sources.map(function (s) {
      return [s.path, s.provenance, s.n_primary, s.findings, s.advisories, s.bytes];
    })));

    brief.appendChild(el("h2", null, "8 Copy-Only scripts/*.py Auditors (2,692 Lines)"));
    brief.appendChild(buildTable(null, [
      { label: "Script" }, { label: "Lab" }, { label: "Lines", num: true }, { label: "Role" }
    ], DATA.parity_scripts.map(function (sc) {
      return [sc.name, sc.lab.toUpperCase(), sc.lines, sc.role];
    })));
  }

  /* ---------------- Wire Controls ---------------- */
  function wireControls() {
    document.querySelectorAll("[data-export]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        handleExport(btn.getAttribute("data-export"), btn.getAttribute("data-lab"));
      });
    });

    document.querySelectorAll("[data-copy-target]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var pre = byId(btn.getAttribute("data-copy-target"));
        if (pre) {
          copyText(pre.textContent, btn, null);
        }
      });
    });

    document.querySelectorAll("[data-rw-route]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.rwRoute = btn.getAttribute("data-rw-route");
        document.querySelectorAll("[data-rw-route]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderLab1();
      });
    });

    byId("rw-js-cap-slider").addEventListener("input", function (ev) {
      state.rwJsCapPct = Number(ev.target.value);
      renderLab1();
    });

    document.querySelectorAll("[data-lg-filter]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.lgFilter = btn.getAttribute("data-lg-filter");
        document.querySelectorAll("[data-lg-filter]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderLab2();
      });
    });

    byId("lg-search").addEventListener("input", function (ev) {
      state.lgSearch = ev.target.value || "";
      renderLab2();
    });

    document.querySelectorAll("[data-sm-filter]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.smFilter = btn.getAttribute("data-sm-filter");
        document.querySelectorAll("[data-sm-filter]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderLab3();
      });
    });

    document.querySelectorAll("[data-ci-job]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.ciJob = btn.getAttribute("data-ci-job");
        document.querySelectorAll("[data-ci-job]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderLab4();
      });
    });

    byId("ci-dom-slider").addEventListener("input", function (ev) {
      state.ciDomPct = Number(ev.target.value);
      renderLab4();
    });
  }

  /* ---------------- Init ---------------- */
  wireTabs();
  wireControls();
  renderScriptCards();
  renderLab1();
  renderLab2();
  renderLab3();
  renderLab4();
  renderProvenance();
  renderPrintBrief();
})();
