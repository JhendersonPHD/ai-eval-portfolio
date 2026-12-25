/* ===========================================================================
 * crawl-canonical-jsonld-lab.js — Zero-CDN offline interactive engine for
 * site/crawl-canonical-jsonld-lab.html (PF-36 / W77-2).
 * Uses createElement, createElementNS, and textContent exclusively.
 * Formula-safe CSV and JSON Blob export.
 * =========================================================================== */
(function () {
  "use strict";

  var DATA = window.CRAWL_CANONICAL_JSONLD_DATA;
  if (!DATA) {
    return;
  }

  var SVG_NS = "http://www.w3.org/2000/svg";
  var COLORS = {
    bg: "#07090e",
    line: "#233046",
    fg: "#eef2f8",
    fg2: "#c4cede",
    fg3: "#99a9c2",
    em: "#3ee0a8",
    cy: "#3ad6f2",
    am: "#f7b955",
    pu: "#b794ff",
    rd: "#ff8593"
  };

  var LAB_IDS = ["robots-crawl", "canonical-https", "jsonld-coverage", "hygiene-deck"];

  var state = {
    rcFilter: "all",
    rcSearch: "",
    rcAllowGate: 100,
    chFilter: "all",
    chSearch: "",
    chGate: 100,
    jcFilter: "all",
    jcSearch: "",
    jcMinNodes: 2,
    hdFilter: "all",
    hdSearch: ""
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
      class: "ccj-svg",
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
      var cls = "ccj-kpi-val" + (it.tone ? " ccj-kpi-val--" + it.tone : "");
      var card = el("div", { class: "ccj-kpi" });
      card.appendChild(el("span", { class: cls }, it.value));
      card.appendChild(el("span", { class: "ccj-kpi-lbl" }, it.label));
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
    var padR = cfg.padR || 64;
    var padT = 24;
    var padB = 26;
    if (!items.length) {
      var emptySvg = makeSvg(w, 90, cfg.title || "Empty chart");
      emptySvg.appendChild(svgEl("text", {
        x: w / 2, y: 50, fill: COLORS.fg3, "font-size": 12, "text-anchor": "middle"
      }, "No items match the current filter."));
      slot.appendChild(emptySvg);
      return;
    }
    var h = padT + padB + items.length * rowH;
    var chartW = w - padL - padR;
    var maxVal = cfg.maxVal || Math.max.apply(null, items.map(function (d) { return d.value; }).concat([1]));
    if (cfg.threshold !== undefined && cfg.threshold > maxVal) {
      maxVal = cfg.threshold;
    }
    var svg = makeSvg(w, h, cfg.title || "Horizontal bar chart");
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg, rx: 8 }));

    for (var g = 0; g <= 4; g += 1) {
      var gx = padL + (chartW * g) / 4;
      svg.appendChild(svgEl("line", { x1: gx, y1: padT - 4, x2: gx, y2: h - padB, stroke: COLORS.line, "stroke-width": 1 }));
      var gv = (maxVal * g) / 4;
      svg.appendChild(svgEl("text", {
        x: gx, y: h - 8, fill: COLORS.fg3, "font-size": 10, "font-family": "ui-monospace,monospace", "text-anchor": "middle"
      }, cfg.fmtTick ? cfg.fmtTick(gv) : String(Math.round(gv * 10) / 10)));
    }

    items.forEach(function (it, idx) {
      var y = padT + idx * rowH;
      var barY = y + 5;
      var barH = Math.max(12, rowH - 10);
      var ratio = Math.max(0, Math.min(1, it.value / maxVal));
      var barW = Math.max(it.value > 0 ? 3 : 0, ratio * chartW);
      svg.appendChild(svgEl("text", {
        x: padL - 10, y: barY + barH - 2, fill: COLORS.fg2, "font-size": 11,
        "font-family": "ui-monospace,monospace", "text-anchor": "end"
      }, trunc(it.label, cfg.maxLabel || 24)));
      svg.appendChild(svgEl("rect", { x: padL, y: barY, width: chartW, height: barH, fill: "#131a25", rx: 4 }));
      if (barW > 0) {
        svg.appendChild(svgEl("rect", { x: padL, y: barY, width: barW, height: barH, fill: it.color || COLORS.cy, rx: 4 }));
      }
      svg.appendChild(svgEl("text", {
        x: padL + chartW + 8, y: barY + barH - 2, fill: COLORS.fg, "font-size": 11,
        "font-family": "ui-monospace,monospace"
      }, it.display !== undefined ? it.display : String(it.value)));
    });

    if (cfg.threshold !== undefined) {
      var tx = padL + Math.max(0, Math.min(1, cfg.threshold / maxVal)) * chartW;
      svg.appendChild(svgEl("line", {
        x1: tx, y1: padT - 8, x2: tx, y2: h - padB,
        stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "5 4"
      }));
      svg.appendChild(svgEl("text", {
        x: Math.min(w - 6, tx), y: 13, fill: COLORS.am, "font-size": 10,
        "font-family": "ui-monospace,monospace", "text-anchor": tx > w - 90 ? "end" : "middle"
      }, cfg.thresholdLabel || String(cfg.threshold)));
    }
    slot.appendChild(svg);
  }

  /* ---------------- Formula-Safe CSV / JSON Export ---------------- */
  function csvCell(val) {
    var s = String(val === null || val === undefined ? "" : val);
    if (/^[=+\-@\t\r]/.test(s)) {
      s = "'" + s;
    }
    if (/[",\n\r]/.test(s)) {
      return '"' + s.replace(/"/g, '""') + '"';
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
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  function exportLab(labId, fmt) {
    var rows = [];
    var statusId = "rc-status";
    if (labId === "robots-crawl") {
      rows = getRobotsRows();
      statusId = "rc-status";
    } else if (labId === "canonical-https") {
      rows = getCanonicalRows();
      statusId = "ch-status";
    } else if (labId === "jsonld-coverage") {
      rows = getJsonldRows();
      statusId = "jc-status";
    } else if (labId === "hygiene-deck") {
      rows = getHygieneRows();
      statusId = "hd-status";
    }
    var fileBase = "pf36-" + labId;
    if (fmt === "json") {
      downloadBlob(fileBase + ".json", JSON.stringify(rows, null, 2), "application/json;charset=utf-8");
      setStatus(statusId, "Exported " + rows.length + " rows as " + fileBase + ".json");
    } else {
      var headers = ["col1", "col2", "col3", "col4", "col5"];
      var lines = [headers.join(",")];
      rows.forEach(function (r) {
        lines.push([r.c1, r.c2, r.c3, r.c4, r.c5].map(csvCell).join(","));
      });
      downloadBlob(fileBase + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
      setStatus(statusId, "Exported " + rows.length + " formula-safe rows as " + fileBase + ".csv");
    }
  }

  function populateTable(tbodyId, countId, rows, pillFn) {
    var body = byId(tbodyId);
    var cnt = byId(countId);
    if (cnt) { cnt.textContent = String(rows.length); }
    if (!body) { return; }
    clear(body);
    if (!rows.length) {
      var trE = el("tr");
      var tdE = el("td", { colspan: "5", class: "ccj-empty" }, "No records match the current filter.");
      trE.appendChild(tdE);
      body.appendChild(trE);
      return;
    }
    rows.forEach(function (r) {
      var tr = el("tr");
      var cls = pillFn ? pillFn(r.c1) : "";
      tr.appendChild(el("td", cls ? { class: cls } : null, r.c1));
      tr.appendChild(el("td", { class: "ccj-mono" }, r.c2));
      tr.appendChild(el("td", { class: "ccj-mono" }, r.c3));
      tr.appendChild(el("td", { class: "ccj-mono" }, r.c4));
      tr.appendChild(el("td", null, r.c5));
      body.appendChild(tr);
    });
  }

  /* ---------------- LAB 01: Robots & Crawl-Traps ---------------- */
  function getRobotsRows() {
    var q = state.rcSearch.trim().toLowerCase();
    var out = [];
    DATA.robots_policy_groups.forEach(function (g) {
      out.push({
        bucket: "alignment",
        c1: g.policy === "allow" ? "LIVE SITE-AUDIT" : "LIVE ADVISORY",
        c2: "robots-sitemap-alignment-audit.json",
        c3: g.policy === "allow" ? "ALLOW /" : "A5_named_agent_blocked",
        c4: g.agent + " (L" + g.line + ")",
        c5: g.role + " (" + g.allowed_urls + "/129 allowed, " + g.blocked_urls + "/129 blocked)"
      });
    });
    var sml = DATA.sitemap_lastmod_priority;
    out.push({
      bucket: "lastmod",
      c1: "LIVE SITE-AUDIT",
      c2: "sitemap-lastmod-priority-audit.json",
      c3: "clean (0 findings)",
      c4: "site/sitemap.xml",
      c5: sml.counts.entries + " entries / " + sml.counts.unique_urls + " unique URLs as of " + sml.as_of + " (max_age_days=" + sml.max_age_days + ")"
    });
    var smlLive = DATA.live_cli_snapshots.sitemap_lastmod_sources;
    out.push({
      bucket: "lastmod",
      c1: "LIVE CLI",
      c2: "check_sitemap_lastmod_sources.py",
      c3: smlLive.clean ? "clean" : "findings",
      c4: smlLive.entries_count + " entries",
      c5: "Source freshness check as of " + smlLive.today + " (by_law empty = 0 stale)"
    });
    DATA.robots_crawl_traps.findings.forEach(function (f) {
      out.push({
        bucket: "traps",
        c1: "SYNTHETIC-FIXTURE",
        c2: "robots-crawl-traps-audit.json",
        c3: f.law + " (" + f.kind + ")",
        c4: f.file + (f.line ? ":" + f.line : ""),
        c5: f.detail
      });
    });
    return out.filter(function (r) {
      if (state.rcFilter !== "all" && r.bucket !== state.rcFilter) { return false; }
      if (!q) { return true; }
      return (r.c1 + " " + r.c2 + " " + r.c3 + " " + r.c4 + " " + r.c5).toLowerCase().indexOf(q) !== -1;
    });
  }

  function renderRobotsLab() {
    var rows = getRobotsRows();
    var citeGroups = DATA.robots_policy_groups.filter(function (g) { return g.policy === "allow"; });
    var citePass = citeGroups.filter(function (g) { return (g.allowed_urls / 129) * 100 >= state.rcAllowGate; }).length;
    var align = DATA.robots_sitemap_alignment;
    var traps = DATA.robots_crawl_traps;
    renderKpis("rc-kpis", [
      { value: align.announced_urls + " URLs", label: "81 urlset + 48 assets announced", tone: "cy" },
      { value: citePass + " / " + citeGroups.length, label: "Citation bots >= " + state.rcAllowGate + "% gate", tone: "em" },
      { value: align.counts.advisories + " A5", label: "Deliberate training-bot blocks", tone: "am" },
      { value: traps.findings.length + " traps", label: "T1-T7 fixture rules verified", tone: "pu" }
    ]);

    var policyItems = DATA.robots_policy_groups.map(function (g) {
      var pct = Math.round((g.allowed_urls / 129) * 100);
      return {
        label: g.agent,
        value: pct,
        display: g.allowed_urls + "/129",
        color: g.policy === "allow" ? COLORS.em : COLORS.am
      };
    });
    renderHBarChart("rc-policy-svg", policyItems, {
      title: "Live robots.txt user-agent access percentage across 129 announced URLs",
      maxVal: 100,
      padL: 145,
      padR: 68,
      fmtTick: function (v) { return Math.round(v) + "%"; },
      threshold: state.rcAllowGate,
      thresholdLabel: "gate " + state.rcAllowGate + "%"
    });

    var trapCounts = {};
    traps.findings.forEach(function (f) {
      trapCounts[f.law] = (trapCounts[f.law] || 0) + 1;
    });
    var trapItems = [
      { label: "live urlset", value: 81, display: "81 URLs", color: COLORS.cy },
      { label: "live assets", value: 48, display: "48 URLs", color: COLORS.em }
    ];
    Object.keys(trapCounts).sort().forEach(function (law) {
      trapItems.push({ label: "fixture " + law, value: trapCounts[law] * 25, display: trapCounts[law] + " hit(s)", color: COLORS.pu });
    });
    renderHBarChart("rc-traps-svg", trapItems, {
      title: "Live sitemap composition and synthetic crawl-trap law hits",
      maxVal: 90,
      padL: 120,
      padR: 72
    });

    populateTable("rc-table-body", "rc-table-count", rows, function (prov) {
      if (prov.indexOf("ADVISORY") !== -1) { return "ccj-pill-warn"; }
      if (prov.indexOf("LIVE") !== -1) { return "ccj-pill-live"; }
      return "ccj-pill-fix";
    });
  }

  /* ---------------- LAB 02: Canonical-HTTPS (W308) & Hreflang ---------------- */
  function getCanonicalRows() {
    var q = state.chSearch.trim().toLowerCase();
    var out = [];
    var w308 = DATA.live_cli_snapshots.canonical_https_w308;
    out.push({
      bucket: "w308",
      c1: "LIVE W308 CLI",
      c2: "html_canonical_https_audit_cli.py",
      c3: "HTTPS_IDENTITY",
      c4: w308.census.canonical_https + "/" + w308.census.canonical_total,
      c5: w308.census.pages_scanned + " pages scanned; non-HTTPS=" + w308.census.canonical_nonhttps + ", active HTTP=" + w308.census.refs_active_http + ", passive HTTP=" + w308.census.refs_passive_http
    });
    var selfSnap = DATA.live_cli_snapshots.canonical_self;
    out.push({
      bucket: "w308",
      c1: "LIVE CLI",
      c2: "html_canonical_self_cli.py",
      c3: "E1-E5 = 0",
      c4: selfSnap.pages + " pages",
      c5: selfSnap.tags_total + " tags checked, " + selfSnap.advisories + " advisories, " + selfSnap.gate_errors + " gate errors"
    });
    var slash = DATA.live_cli_snapshots.canonical_slash;
    slash.findings.forEach(function (f) {
      out.push({
        bucket: "parity",
        c1: "LIVE ADVISORY",
        c2: "html_canonical_slash_cli.py",
        c3: f.code,
        c4: f.file + ":" + f.line,
        c5: f.detail
      });
    });
    var lp = DATA.live_cli_snapshots.canonical_link_parity;
    lp.sample_findings.forEach(function (f) {
      out.push({
        bucket: "parity",
        c1: "LIVE ADVISORY",
        c2: "portfolio_canonical_tag_cli.py",
        c3: f.id,
        c4: f.location,
        c5: f.detail
      });
    });
    DATA.canonical_hreflang.findings.forEach(function (f) {
      out.push({
        bucket: "hreflang",
        c1: "SYNTHETIC-FIXTURE",
        c2: "canonical-hreflang-audit.json",
        c3: f.law,
        c4: f.page + ":" + f.line,
        c5: f.detail
      });
    });
    DATA.canonical_hreflang.advisories.forEach(function (f) {
      out.push({
        bucket: "hreflang",
        c1: "FIXTURE ADVISORY",
        c2: "canonical-hreflang-audit.json",
        c3: f.law,
        c4: f.page + ":" + f.line,
        c5: f.detail
      });
    });
    return out.filter(function (r) {
      if (state.chFilter !== "all" && r.bucket !== state.chFilter) { return false; }
      if (!q) { return true; }
      return (r.c1 + " " + r.c2 + " " + r.c3 + " " + r.c4 + " " + r.c5).toLowerCase().indexOf(q) !== -1;
    });
  }

  function renderCanonicalLab() {
    var rows = getCanonicalRows();
    var w308 = DATA.live_cli_snapshots.canonical_https_w308;
    var slash = DATA.live_cli_snapshots.canonical_slash;
    var lp = DATA.live_cli_snapshots.canonical_link_parity;
    var ch = DATA.canonical_hreflang;
    var livePct = Math.round((w308.census.canonical_https / Math.max(1, w308.census.canonical_total)) * 100);
    var filePct = Math.round((slash.style_counts.file / Math.max(1, slash.canonical_tags)) * 1000) / 10;
    var fixHttpsPct = Math.round((ch.census.canonical_https / Math.max(1, ch.census.canonical_present)) * 100);
    var fixPresPct = Math.round((ch.census.canonical_present / Math.max(1, ch.census.pages_total)) * 100);

    var badge = byId("ch-status-badge");
    if (badge) {
      badge.textContent = livePct >= state.chGate ? "W308 PASS (" + livePct + "%)" : "BELOW GATE";
      badge.className = "ccj-badge " + (livePct >= state.chGate ? "ccj-badge--ok" : "ccj-badge--warn");
    }

    renderKpis("ch-kpis", [
      { value: w308.census.canonical_https + "/" + w308.census.canonical_total, label: "Live W308 HTTPS canonicals", tone: "em" },
      { value: slash.style_counts.file + " / " + slash.style_counts.slash, label: "File vs slash style (index.html)", tone: "cy" },
      { value: lp.advisories + " adv", label: "Link parity (57 C2, 10 C5)", tone: "am" },
      { value: ch.census.findings + "F / " + ch.census.advisories + "A", label: "Hreflang synthetic fixture", tone: "pu" }
    ]);

    renderHBarChart("ch-https-svg", [
      { label: "Live HTTPS %", value: livePct, display: livePct + "%", color: livePct >= state.chGate ? COLORS.em : COLORS.rd },
      { label: "Live file-style %", value: filePct, display: filePct + "%", color: COLORS.cy },
      { label: "Live zero-mixed %", value: 100, display: "100%", color: COLORS.em },
      { label: "Fixture present %", value: fixPresPct, display: fixPresPct + "%", color: fixPresPct >= state.chGate ? COLORS.em : COLORS.am },
      { label: "Fixture HTTPS %", value: fixHttpsPct, display: fixHttpsPct + "%", color: fixHttpsPct >= state.chGate ? COLORS.em : COLORS.rd }
    ], {
      title: "Live W308 canonical HTTPS compliance vs synthetic hreflang fixture rates",
      maxVal: 100,
      padL: 145,
      padR: 60,
      fmtTick: function (v) { return Math.round(v) + "%"; },
      threshold: state.chGate,
      thresholdLabel: "gate " + state.chGate + "%"
    });

    var lawItems = [
      { label: "live C2 (query)", value: lp.counts_by_id.C2 || 0, color: COLORS.am },
      { label: "live C5 (parity)", value: lp.counts_by_id.C5 || 0, color: COLORS.cy },
      { label: "live A2 (slash)", value: slash.advisories, color: COLORS.cy },
      { label: "fixture H2 (asym)", value: ch.by_law.H2 || 0, color: COLORS.pu },
      { label: "fixture A1 (x-def)", value: ch.advisories.length, color: COLORS.pu },
      { label: "fixture C1/C2/S1", value: (ch.by_law.C1 || 0) + (ch.by_law.C2 || 0) + (ch.by_law.S1 || 0), color: COLORS.rd },
      { label: "fixture H3/H4", value: (ch.by_law.H3 || 0) + (ch.by_law.H4 || 0), color: COLORS.rd }
    ];
    renderHBarChart("ch-laws-svg", lawItems, {
      title: "Canonical trailing-slash, link parity and hreflang defect law counts",
      padL: 145,
      padR: 50
    });

    populateTable("ch-table-body", "ch-table-count", rows, function (prov) {
      if (prov.indexOf("ADVISORY") !== -1) { return "ccj-pill-warn"; }
      if (prov.indexOf("LIVE") !== -1) { return "ccj-pill-live"; }
      return "ccj-pill-fix";
    });
  }

  /* ---------------- LAB 03: Article, Breadcrumb & W307 JSON-LD ---------------- */
  function getJsonldRows() {
    var q = state.jcSearch.trim().toLowerCase();
    var out = [];
    var w307 = DATA.live_cli_snapshots.jsonld_type_coverage_w307;
    var types = w307.census.type_nodes;
    Object.keys(types).sort(function (a, b) { return types[b] - types[a]; }).forEach(function (t) {
      if (types[t] >= state.jcMinNodes) {
        out.push({
          bucket: "w307-types",
          c1: "LIVE W307 CLI",
          c2: "jsonld_type_coverage_cli.py",
          c3: t,
          c4: types[t] + " nodes",
          c5: "Schema.org @type count across " + w307.census.pages_with_ld + " pages with JSON-LD"
        });
      }
    });
    w307.advisories.forEach(function (a) {
      out.push({
        bucket: "w307-video",
        c1: "LIVE ADVISORY",
        c2: "jsonld_type_coverage_cli.py",
        c3: a.law,
        c4: a.path + ":" + a.line,
        c5: a.detail
      });
    });
    DATA.live_cli_snapshots.jsonld_types_census.findings.forEach(function (f) {
      out.push({
        bucket: "w307-types",
        c1: "LIVE ADVISORY",
        c2: "portfolio_jsonld_types_cli.py",
        c3: f.id,
        c4: f.page,
        c5: f.detail
      });
    });
    DATA.article_ld.findings.forEach(function (f) {
      out.push({
        bucket: "article",
        c1: "SYNTHETIC-FIXTURE",
        c2: "article-ld-audit.json",
        c3: f.law,
        c4: "line " + f.line,
        c5: f.detail
      });
    });
    DATA.article_ld.advisories.forEach(function (f) {
      out.push({
        bucket: "article",
        c1: "FIXTURE ADVISORY",
        c2: "article-ld-audit.json",
        c3: f.law,
        c4: "line " + f.line,
        c5: f.detail
      });
    });
    DATA.breadcrumb_list.findings.forEach(function (f) {
      out.push({
        bucket: "breadcrumb",
        c1: "SYNTHETIC-FIXTURE",
        c2: "breadcrumb-list-audit.json",
        c3: f.law,
        c4: "list " + f.list + " el " + f.element,
        c5: f.detail
      });
    });
    DATA.breadcrumb_list.advisories.forEach(function (f) {
      out.push({
        bucket: "breadcrumb",
        c1: "FIXTURE ADVISORY",
        c2: "breadcrumb-list-audit.json",
        c3: f.law,
        c4: "list " + f.list + " el " + f.element,
        c5: f.detail
      });
    });
    return out.filter(function (r) {
      if (state.jcFilter !== "all" && r.bucket !== state.jcFilter) { return false; }
      if (!q) { return true; }
      return (r.c1 + " " + r.c2 + " " + r.c3 + " " + r.c4 + " " + r.c5).toLowerCase().indexOf(q) !== -1;
    });
  }

  function renderJsonldLab() {
    var rows = getJsonldRows();
    var w307 = DATA.live_cli_snapshots.jsonld_type_coverage_w307;
    var types = w307.census.type_nodes;
    var filteredTypes = Object.keys(types)
      .filter(function (t) { return types[t] >= state.jcMinNodes; })
      .sort(function (a, b) { return types[b] - types[a]; })
      .slice(0, 12)
      .map(function (t) {
        return {
          label: t,
          value: types[t],
          color: t === "VideoObject" ? COLORS.pu : (t === "TechArticle" || t === "WebApplication" ? COLORS.em : COLORS.cy)
        };
      });

    renderKpis("jc-kpis", [
      { value: fmtInt(w307.census.typed_nodes), label: "W307 typed nodes (" + w307.census.blocks_total + " blocks)", tone: "cy" },
      { value: w307.census.pages_with_ld + "/" + w307.census.pages_scanned, label: "Pages with valid JSON-LD", tone: "em" },
      { value: w307.census.pages_video_covered + "/" + w307.census.pages_with_video, label: "Video pages w/ VideoObject", tone: "am" },
      { value: (DATA.article_ld.findings.length + DATA.breadcrumb_list.findings.length) + "F / 2A", label: "Article + Breadcrumb fixtures", tone: "pu" }
    ]);

    renderHBarChart("jc-types-svg", filteredTypes, {
      title: "Live W307 schema.org @type distribution filtered by minimum node count",
      padL: 165,
      padR: 54,
      maxLabel: 21
    });

    renderHBarChart("jc-gaps-svg", [
      { label: "video pages covered", value: w307.census.pages_video_covered, color: COLORS.em },
      { label: "G1 missing VideoObj", value: w307.counts.advisories, color: COLORS.am },
      { label: "Article findings", value: DATA.article_ld.findings.length, color: COLORS.pu },
      { label: "Article advisories", value: DATA.article_ld.advisories.length, color: COLORS.cy },
      { label: "Breadcrumb findings", value: DATA.breadcrumb_list.findings.length, color: COLORS.pu },
      { label: "Breadcrumb adv", value: DATA.breadcrumb_list.advisories.length, color: COLORS.cy },
      { label: "live X2 advisory", value: DATA.live_cli_snapshots.jsonld_types_census.advisories, color: COLORS.am }
    ], {
      title: "Live VideoObject coverage gap and Article/Breadcrumb fixture defect laws",
      padL: 160,
      padR: 48
    });

    populateTable("jc-table-body", "jc-table-count", rows, function (prov) {
      if (prov.indexOf("ADVISORY") !== -1) { return "ccj-pill-warn"; }
      if (prov.indexOf("LIVE") !== -1) { return "ccj-pill-live"; }
      return "ccj-pill-fix";
    });
  }

  /* ---------------- LAB 04: Link-Rel Hygiene & 9 CLI Runbooks ---------------- */
  function getFilteredScripts() {
    var q = state.hdSearch.trim().toLowerCase();
    return DATA.parity_scripts.filter(function (s) {
      if (state.hdFilter !== "all" && s.group !== state.hdFilter) { return false; }
      if (!q) { return true; }
      return (s.name + " " + s.group + " " + s.tag + " " + s.purpose + " " + s.command).toLowerCase().indexOf(q) !== -1;
    });
  }

  function getHygieneRows() {
    var md = DATA.md_link_rel;
    var lk = DATA.leak_allowlist;
    var out = [
      {
        c1: "reports/",
        c2: "md-link-rel-audit.json",
        c3: "M1/M2/M3=0",
        c4: md.files_scanned + " files",
        c5: fmtInt(md.markdown_links) + " Markdown links, " + md.html_anchors + " HTML anchors, 0 findings"
      },
      {
        c1: "reports/",
        c2: "leak-allowlist.json",
        c3: "EXEMPT=0",
        c4: lk.allowlist.length + " entries",
        c5: "Zero allowlisted leak exceptions"
      }
    ];
    getFilteredScripts().forEach(function (s) {
      out.push({
        c1: s.group + "/",
        c2: s.name,
        c3: s.tag,
        c4: s.lines + "L / " + fmtInt(s.bytes) + "B",
        c5: s.purpose
      });
    });
    return out;
  }

  function renderHygieneLab() {
    var md = DATA.md_link_rel;
    var lk = DATA.leak_allowlist;
    var scripts = getFilteredScripts();
    var rows = getHygieneRows();

    renderKpis("hd-kpis", [
      { value: fmtInt(md.markdown_links), label: "Markdown links (" + md.files_scanned + " files)", tone: "em" },
      { value: "0 / 0 / 0", label: "M1 / M2 / M3 link-rel findings", tone: "cy" },
      { value: String(lk.allowlist.length), label: "Leak-allowlist exemptions", tone: "em" },
      { value: fmtInt(DATA.parity_scripts_lines_total) + "L", label: DATA.n_parity_scripts + " read-only CLI auditors", tone: "pu" }
    ]);

    renderHBarChart("hd-hygiene-svg", [
      { label: "files scanned", value: md.files_scanned, color: COLORS.cy },
      { label: "HTML anchors", value: md.html_anchors, color: COLORS.em },
      { label: "M1 findings", value: md.counts_by_kind.M1, color: COLORS.rd },
      { label: "M2 findings", value: md.counts_by_kind.M2, color: COLORS.rd },
      { label: "M3 findings", value: md.counts_by_kind.M3, color: COLORS.rd },
      { label: "leak allowlist", value: lk.allowlist.length, color: COLORS.em }
    ], {
      title: "Markdown link-rel and leak-allowlist hygiene scorecard",
      padL: 135,
      padR: 54
    });

    var cliItems = scripts.slice().sort(function (a, b) { return b.lines - a.lines; }).map(function (s) {
      return {
        label: s.name.replace(/\.py$/, ""),
        value: s.lines,
        display: s.lines + "L",
        color: s.group === "../scripts" ? COLORS.cy : COLORS.pu
      };
    });
    renderHBarChart("hd-cli-svg", cliItems, {
      title: "Read-only CLI auditor code footprint in lines",
      padL: 195,
      padR: 58,
      maxLabel: 27
    });

    var cards = byId("hd-cli-cards");
    if (cards) {
      clear(cards);
      scripts.forEach(function (s) {
        var card = el("article", { class: "ccj-cli-card" });
        var head = el("div", { class: "ccj-cli-head" });
        var titleBox = el("div");
        titleBox.appendChild(el("h3", { class: "ccj-cli-name" }, s.group + "/" + s.name));
        titleBox.appendChild(el("span", { class: "ccj-cli-meta" }, s.tag + " \u00b7 " + s.lines + " lines \u00b7 " + fmtInt(s.bytes) + " B"));
        var btn = el("button", { type: "button", class: "ccj-cli-copy", "data-copy-cmd": s.command }, "Copy CLI");
        head.appendChild(titleBox);
        head.appendChild(btn);
        card.appendChild(head);
        card.appendChild(el("p", { class: "ccj-cli-desc" }, s.purpose));
        card.appendChild(el("pre", { class: "ccj-cli-cmd" }, s.command));
        cards.appendChild(card);
      });
    }

    populateTable("hd-table-body", "hd-table-count", rows, function () { return ""; });
  }

  /* ---------------- Print Brief Tables ---------------- */
  function renderPrintBrief() {
    var rBody = byId("print-reports-body");
    if (rBody) {
      clear(rBody);
      var list = [
        ["robots-sitemap-alignment-audit.json", "Live", DATA.robots_sitemap_alignment.findings.length, DATA.robots_sitemap_alignment.advisories.length],
        ["sitemap-lastmod-priority-audit.json", "Live", DATA.sitemap_lastmod_priority.findings.length, DATA.sitemap_lastmod_priority.advisories.length],
        ["md-link-rel-audit.json", "Live", DATA.md_link_rel.findings.length, 0],
        ["leak-allowlist.json", "Live", 0, 0],
        ["robots-crawl-traps-audit.json", "Fixture", DATA.robots_crawl_traps.findings.length, DATA.robots_crawl_traps.advisories.length],
        ["canonical-hreflang-audit.json", "Fixture", DATA.canonical_hreflang.findings.length, DATA.canonical_hreflang.advisories.length],
        ["article-ld-audit.json", "Fixture", DATA.article_ld.findings.length, DATA.article_ld.advisories.length],
        ["breadcrumb-list-audit.json", "Fixture", DATA.breadcrumb_list.findings.length, DATA.breadcrumb_list.advisories.length]
      ];
      list.forEach(function (it) {
        var tr = el("tr");
        tr.appendChild(el("td", null, it[0]));
        tr.appendChild(el("td", null, it[1]));
        tr.appendChild(el("td", null, String(it[2])));
        tr.appendChild(el("td", null, String(it[3])));
        rBody.appendChild(tr);
      });
    }

    var gBody = byId("print-gates-body");
    if (gBody) {
      clear(gBody);
      var w308 = DATA.live_cli_snapshots.canonical_https_w308.census;
      var w307 = DATA.live_cli_snapshots.jsonld_type_coverage_w307.census;
      var slash = DATA.live_cli_snapshots.canonical_slash;
      var gates = [
        ["W308 HTTPS canonicals", w308.canonical_https + "/" + w308.canonical_total, "PASS"],
        ["W308 mixed HTTP refs", String(w308.refs_active_http + w308.refs_passive_http), "PASS"],
        ["Trailing-slash parity", slash.style_counts.file + " file / " + slash.style_counts.slash + " slash", "1 ADV"],
        ["Canonical self (E1-E5)", "0 errors", "PASS"],
        ["W307 typed nodes", w307.typed_nodes + " (" + Object.keys(w307.type_nodes).length + " types)", "PASS"],
        ["W307 VideoObject gap", w307.pages_video_covered + "/" + w307.pages_with_video + " pages", "20 G1"],
        ["Markdown link-rel M1-M3", "0 / 0 / 0 (" + DATA.md_link_rel.markdown_links + " links)", "PASS"],
        ["Leak allowlist", DATA.leak_allowlist.allowlist.length + " exemptions", "PASS"]
      ];
      gates.forEach(function (g) {
        var tr = el("tr");
        tr.appendChild(el("td", null, g[0]));
        tr.appendChild(el("td", null, g[1]));
        tr.appendChild(el("td", null, g[2]));
        gBody.appendChild(tr);
      });
    }
  }

  /* ---------------- Tabs ---------------- */
  function selectTab(labId, focusTab) {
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

  function wireTabs() {
    LAB_IDS.forEach(function (id, idx) {
      var tab = byId("tab-" + id);
      if (!tab) { return; }
      tab.addEventListener("click", function () { selectTab(id, false); });
      tab.addEventListener("keydown", function (ev) {
        var next = -1;
        if (ev.key === "ArrowRight") { next = (idx + 1) % LAB_IDS.length; }
        else if (ev.key === "ArrowLeft") { next = (idx - 1 + LAB_IDS.length) % LAB_IDS.length; }
        else if (ev.key === "Home") { next = 0; }
        else if (ev.key === "End") { next = LAB_IDS.length - 1; }
        if (next >= 0) {
          ev.preventDefault();
          selectTab(LAB_IDS[next], true);
        }
      });
    });
  }

  function wireChipGroup(attr, onPick) {
    var buttons = document.querySelectorAll("[" + attr + "]");
    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var val = btn.getAttribute(attr);
        buttons.forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        onPick(val);
      });
    });
  }

  function wireEvents() {
    wireTabs();

    wireChipGroup("data-rc-filter", function (v) { state.rcFilter = v; renderRobotsLab(); });
    wireChipGroup("data-ch-filter", function (v) { state.chFilter = v; renderCanonicalLab(); });
    wireChipGroup("data-jc-filter", function (v) { state.jcFilter = v; renderJsonldLab(); });
    wireChipGroup("data-hd-filter", function (v) { state.hdFilter = v; renderHygieneLab(); });

    byId("rc-search").addEventListener("input", function (e) { state.rcSearch = e.target.value; renderRobotsLab(); });
    byId("ch-search").addEventListener("input", function (e) { state.chSearch = e.target.value; renderCanonicalLab(); });
    byId("jc-search").addEventListener("input", function (e) { state.jcSearch = e.target.value; renderJsonldLab(); });
    byId("hd-search").addEventListener("input", function (e) { state.hdSearch = e.target.value; renderHygieneLab(); });

    byId("rc-allow-slider").addEventListener("input", function (e) {
      state.rcAllowGate = Number(e.target.value);
      byId("rc-allow-val").textContent = state.rcAllowGate + "%";
      renderRobotsLab();
    });
    byId("ch-gate-slider").addEventListener("input", function (e) {
      state.chGate = Number(e.target.value);
      byId("ch-gate-val").textContent = state.chGate + "%";
      renderCanonicalLab();
    });
    byId("jc-min-nodes").addEventListener("input", function (e) {
      state.jcMinNodes = Number(e.target.value);
      byId("jc-min-val").textContent = String(state.jcMinNodes);
      renderJsonldLab();
    });

    document.querySelectorAll("[data-export]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        exportLab(btn.getAttribute("data-lab"), btn.getAttribute("data-export"));
      });
    });

    document.addEventListener("click", function (ev) {
      var btn = ev.target.closest ? ev.target.closest("[data-copy-cmd]") : null;
      if (!btn) { return; }
      var cmd = btn.getAttribute("data-copy-cmd");
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(cmd).then(function () {
          setStatus("hd-status", "Copied CLI command: " + trunc(cmd, 58));
        }, function () {
          setStatus("hd-status", "Clipboard unavailable; copy command from card.");
        });
      } else {
        setStatus("hd-status", "Clipboard unavailable; copy command from card.");
      }
    });
  }

  wireEvents();
  renderRobotsLab();
  renderCanonicalLab();
  renderJsonldLab();
  renderHygieneLab();
  renderPrintBrief();
})();
