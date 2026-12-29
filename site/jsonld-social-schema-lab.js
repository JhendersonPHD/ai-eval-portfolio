/* ===========================================================================
 * jsonld-social-schema-lab.js — Zero-CDN offline interactive engine for
 * site/jsonld-social-schema-lab.html (PF-32 / W69-2).
 * Strict textContent-only DOM construction; no raw HTML string injection or
 * inline style mutation. Formula-safe CSV & JSON Blob export.
 * =========================================================================== */
(function () {
  "use strict";

  var DATA = window.JSONLD_SOCIAL_SCHEMA_DATA;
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

  var LAB_IDS = ["jsonld-person", "social-meta", "anchor-align", "cli-runbooks"];

  var state = {
    ldFilter: "all",
    ldSearch: "",
    smFilter: "all",
    smSearch: "",
    smTitleMax: 60,
    smDescMax: 160,
    aaFilter: "all",
    aaSearch: "",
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
      class: "jss-svg",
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
      var cls = "jss-kpi-val" + (it.tone ? " jss-kpi-val--" + it.tone : "");
      var card = el("div", { class: "jss-kpi", role: "group", "aria-label": it.label + ": " + it.value });
      if (it.tone) { card.setAttribute("data-tone", it.tone); }
      card.appendChild(el("span", { class: cls }, it.value));
      card.appendChild(el("span", { class: "jss-kpi-lbl" }, it.label));
      box.appendChild(card);
    });
  }

  function setValidationSummary(id, msg) {
    var node = byId(id);
    if (node) { node.textContent = msg; }
  }

  /* ---------------- Formula-Safe CSV / JSON Export ---------------- */
  function csvCell(val) {
    var s = String(val === null || val === undefined ? "" : val);
    if (/^[=+\-@\t\r]/.test(s)) {
      s = "'" + s;
    }
    return "\"" + s.replace(/"/g, "\"\"") + "\"";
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

  function exportCsv(filename, headers, rows, statusId) {
    var lines = [headers.map(csvCell).join(",")];
    rows.forEach(function (r) {
      lines.push(r.map(csvCell).join(","));
    });
    downloadBlob(filename, lines.join("\n") + "\n", "text/csv;charset=utf-8");
    setStatus(statusId, "Exported " + rows.length + " rows to " + filename);
  }

  function exportJson(filename, payload, statusId) {
    downloadBlob(filename, JSON.stringify(payload, null, 2) + "\n", "application/json;charset=utf-8");
    setStatus(statusId, "Exported JSON snapshot to " + filename);
  }

  /* ---------------- Reusable Horizontal Bar SVG ---------------- */
  function drawBarChart(targetId, titleText, items, opts) {
    var slot = byId(targetId);
    if (!slot) { return; }
    clear(slot);
    var rowH = (opts && opts.rowH) || 26;
    var labelW = (opts && opts.labelW) || 190;
    var W = 560;
    var padTop = 18;
    var padRight = 58;
    var H = Math.max(120, padTop + items.length * rowH + 16);
    var svg = makeSvg(W, H, titleText);
    var maxVal = 1;
    items.forEach(function (it) { if (it.value > maxVal) { maxVal = it.value; } });
    var plotW = W - labelW - padRight;

    items.forEach(function (it, idx) {
      var y = padTop + idx * rowH;
      var bw = Math.max(it.value > 0 ? 3 : 0, Math.round((it.value / maxVal) * plotW));
      svg.appendChild(svgEl("text", {
        x: labelW - 8,
        y: y + 14,
        "text-anchor": "end",
        fill: COLORS.fg2,
        "font-size": "11",
        "font-family": "ui-monospace, Menlo, monospace"
      }, trunc(it.label, 26)));
      svg.appendChild(svgEl("rect", {
        x: labelW,
        y: y + 3,
        width: plotW,
        height: 14,
        rx: 4,
        fill: COLORS.line
      }));
      svg.appendChild(svgEl("rect", {
        x: labelW,
        y: y + 3,
        width: bw,
        height: 14,
        rx: 4,
        fill: it.color || COLORS.cy
      }));
      svg.appendChild(svgEl("text", {
        x: labelW + plotW + 6,
        y: y + 14,
        fill: COLORS.fg,
        "font-size": "11",
        "font-weight": "700",
        "font-family": "ui-monospace, Menlo, monospace"
      }, it.valText || fmtInt(it.value)));
    });
    slot.appendChild(svg);
  }

  /* ---------------- LAB 01: JSON-LD & Person Schema ---------------- */
  function buildLab1Rows() {
    var rows = [];
    var person = DATA.person_jsonld_schema;
    person.findings.forEach(function (f) {
      rows.push({
        source: "person-jsonld-schema-audit.json",
        group: f.law,
        law: f.law + " " + f.id,
        page: f.page,
        detail: f.detail
      });
    });
    var fields = DATA.jsonld_fields;
    fields.findings.forEach(function (f) {
      rows.push({
        source: "jsonld-fields-audit.json",
        group: "fields",
        law: f.law + " " + f.kind,
        page: f.page,
        detail: f.detail
      });
    });
    DATA.jsonld_inventory.pages_without_ld.forEach(function (pg) {
      rows.push({
        source: "jsonld-inventory.json",
        group: "nold",
        law: "NO-LD",
        page: pg,
        detail: "Page carries zero application/ld+json script blocks."
      });
    });
    return rows;
  }

  var lab1AllRows = buildLab1Rows();

  function filteredLab1Rows() {
    var q = state.ldSearch.trim().toLowerCase();
    return lab1AllRows.filter(function (r) {
      if (state.ldFilter !== "all" && r.group !== state.ldFilter) { return false; }
      if (!q) { return true; }
      return (r.source + " " + r.law + " " + r.page + " " + r.detail).toLowerCase().indexOf(q) >= 0;
    });
  }

  function renderLab1() {
    var inv = DATA.jsonld_inventory;
    var person = DATA.person_jsonld_schema;
    var fields = DATA.jsonld_fields;
    var rows = filteredLab1Rows();

    renderKpis("ld-kpis", [
      { value: fmtInt(inv.nodes), label: "JSON-LD nodes (" + inv.pages_scanned + " pages)", tone: "cy" },
      { value: fmtInt(inv.type_rollup.length), label: "Schema.org types (0 parse err)", tone: "em" },
      { value: fmtInt(person.findings.length), label: "Person drift (S1:13, S3:19)", tone: "am" },
      { value: fmtInt(fields.findings.length), label: "Required-field findings (59 pg)", tone: "rd" }
    ]);
    setValidationSummary("ld-validation-summary", "Validation: " + fmtInt(inv.nodes) + " JSON-LD nodes across " + fmtInt(inv.pages_scanned) + " pages, " + fmtInt(inv.type_rollup.length) + " Schema.org types, 0 parse errors. Showing " + fmtInt(rows.length) + " filtered findings.");

    var typesSorted = inv.type_rollup.slice().sort(function (a, b) {
      return b.nodes - a.nodes;
    }).slice(0, 10);
    drawBarChart(
      "ld-types-svg",
      "Top 10 Schema.org types by node count across 88 pages",
      typesSorted.map(function (t, i) {
        return {
          label: t.type,
          value: t.nodes,
          color: i < 2 ? COLORS.cy : i < 5 ? COLORS.em : COLORS.pu
        };
      }),
      { labelW: 160, rowH: 24 }
    );

    var variantBars = Object.keys(person.name_variants).map(function (k) {
      return {
        label: trunc(k, 25),
        value: person.name_variants[k],
        color: k === person.canonical_name ? COLORS.em : COLORS.am
      };
    });
    variantBars.push({
      label: "S1 person_url_drift",
      value: person.findings.filter(function (f) { return f.law === "S1"; }).length,
      color: COLORS.rd
    });
    variantBars.push({
      label: "LD field missing",
      value: fields.summary.jsonld_field_missing,
      color: COLORS.rd
    });
    variantBars.push({
      label: "Author unresolved",
      value: fields.summary.jsonld_author_unresolved,
      color: COLORS.pu
    });
    variantBars.push({
      label: "Pages without LD",
      value: inv.pages_without_ld.length,
      color: COLORS.cy
    });
    drawBarChart(
      "ld-person-svg",
      "Person name variants and JSON-LD schema drift findings",
      variantBars,
      { labelW: 185, rowH: 28 }
    );

    byId("ld-table-count").textContent = fmtInt(rows.length);
    var tbody = byId("ld-table-body");
    clear(tbody);
    if (!rows.length) {
      var emptyTr = el("tr");
      emptyTr.appendChild(el("td", { colspan: 4, class: "jss-empty" }, "No rows match the current filter."));
      tbody.appendChild(emptyTr);
      return;
    }
    rows.slice(0, 120).forEach(function (r) {
      var tr = el("tr");
      tr.appendChild(el("td", null, r.source));
      tr.appendChild(el("td", null, r.law));
      tr.appendChild(el("td", null, el("code", null, r.page)));
      tr.appendChild(el("td", null, r.detail));
      tbody.appendChild(tr);
    });
  }

  /* ---------------- LAB 02: Social-Card, OG-Canonical & Meta Bounds ---------------- */
  function buildLab2Rows() {
    var rows = [];
    DATA.social_card_parity.findings.forEach(function (f) {
      rows.push({
        source: "social-card-parity.json",
        bucket: "social",
        rule: String(f.finding || "").split(":")[0],
        page: f.page,
        severity: "warn",
        detail: f.finding
      });
    });
    DATA.og_canonical_parity.findings.forEach(function (f) {
      rows.push({
        source: "og-canonical-parity-audit.json",
        bucket: "og",
        rule: f.kind,
        page: f.file,
        severity: "warn",
        detail: (f.law || "") + " line " + f.line + ": " + f.detail
      });
    });
    DATA.meta_description_bounds.findings.forEach(function (f) {
      rows.push({
        source: "meta-description-bounds.json",
        bucket: "meta",
        rule: f.rule,
        page: f.page,
        severity: f.severity || "warn",
        detail: f.detail
      });
    });
    return rows;
  }

  var lab2AllRows = buildLab2Rows();

  function filteredLab2Rows() {
    var q = state.smSearch.trim().toLowerCase();
    return lab2AllRows.filter(function (r) {
      if (state.smFilter !== "all" && r.bucket !== state.smFilter) { return false; }
      if (!q) { return true; }
      return (r.source + " " + r.rule + " " + r.page + " " + r.detail).toLowerCase().indexOf(q) >= 0;
    });
  }

  function renderLab2() {
    var meta = DATA.meta_description_bounds;
    var og = DATA.og_canonical_parity;
    var soc = DATA.social_card_parity;
    var rows = filteredLab2Rows();

    var overTitle = 0;
    var overDesc = 0;
    var bothOk = 0;
    meta.pages.forEach(function (p) {
      var t = Number(p.title_chars) || 0;
      var d = Number(p.description_chars) || 0;
      var tBad = t > state.smTitleMax || t === 0;
      var dBad = d > state.smDescMax || d === 0;
      if (t > state.smTitleMax) { overTitle += 1; }
      if (d > state.smDescMax) { overDesc += 1; }
      if (!tBad && !dBad) { bothOk += 1; }
    });

    renderKpis("sm-kpis", [
      { value: fmtInt(soc.findings.length), label: "Social-card parity (53 scanned)", tone: "am" },
      { value: fmtInt(og.total_findings), label: "OG/canonical findings (81 pg)", tone: "rd" },
      { value: fmtInt(overTitle) + " / " + fmtInt(overDesc), label: "Over title / desc budget", tone: "cy" },
      { value: fmtInt(bothOk) + " / " + meta.pages_audited, label: "Within active bounds", tone: "em" }
    ]);
    setValidationSummary("sm-validation-summary", "Validation: " + fmtInt(bothOk) + " of " + fmtInt(meta.pages_audited) + " pages within active title/desc bounds (" + fmtInt(overTitle) + " over title, " + fmtInt(overDesc) + " over desc). Showing " + fmtInt(rows.length) + " filtered findings.");

    // Scatter plot: title_chars vs description_chars
    var slot = byId("sm-scatter-svg");
    clear(slot);
    var W = 560;
    var H = 250;
    var ml = 48;
    var mr = 18;
    var mt = 20;
    var mb = 36;
    var pw = W - ml - mr;
    var ph = H - mt - mb;
    var maxX = Math.max(120, Math.min(240, Number(meta.max_title_chars_seen) + 10));
    var maxY = Math.max(360, Number(meta.max_description_chars_seen) + 20);
    var svg = makeSvg(W, H, "Scatter plot of title length vs meta-description length for 60 audited pages");

    // Threshold box (in-budget zone)
    var tx = ml + Math.min(pw, (state.smTitleMax / maxX) * pw);
    var ty = mt + ph - Math.min(ph, (state.smDescMax / maxY) * ph);
    svg.appendChild(svgEl("rect", {
      x: ml,
      y: ty,
      width: Math.max(0, tx - ml),
      height: Math.max(0, mt + ph - ty),
      fill: "rgba(62,224,168,0.12)",
      stroke: COLORS.em,
      "stroke-dasharray": "4 3",
      "stroke-width": 1
    }));

    // Axes
    svg.appendChild(svgEl("line", { x1: ml, y1: mt, x2: ml, y2: mt + ph, stroke: COLORS.line2 }));
    svg.appendChild(svgEl("line", { x1: ml, y1: mt + ph, x2: ml + pw, y2: mt + ph, stroke: COLORS.line2 }));

    // Active threshold lines
    svg.appendChild(svgEl("line", { x1: tx, y1: mt, x2: tx, y2: mt + ph, stroke: COLORS.cy, "stroke-dasharray": "3 3" }));
    svg.appendChild(svgEl("line", { x1: ml, y1: ty, x2: ml + pw, y2: ty, stroke: COLORS.am, "stroke-dasharray": "3 3" }));

    meta.pages.forEach(function (p) {
      var tv = Number(p.title_chars) || 0;
      var dv = Number(p.description_chars) || 0;
      var cx = ml + Math.min(1, tv / maxX) * pw;
      var cy = mt + ph - Math.min(1, dv / maxY) * ph;
      var ok = tv > 0 && dv > 0 && tv <= state.smTitleMax && dv <= state.smDescMax;
      var dot = svgEl("circle", {
        cx: cx.toFixed(1),
        cy: cy.toFixed(1),
        r: ok ? "4.5" : "4",
        fill: ok ? COLORS.em : (tv === 0 || dv === 0 ? COLORS.rd : COLORS.am),
        opacity: "0.85"
      });
      dot.appendChild(svgEl("title", null, p.page + ": title=" + tv + " chars, desc=" + dv + " chars"));
      svg.appendChild(dot);
    });

    svg.appendChild(svgEl("text", { x: ml + pw / 2, y: H - 8, "text-anchor": "middle", fill: COLORS.fg3, "font-size": "11" }, "Title length (chars, max line = " + state.smTitleMax + ")"));
    svg.appendChild(svgEl("text", { x: 14, y: mt + ph / 2, "text-anchor": "middle", fill: COLORS.fg3, "font-size": "11", transform: "rotate(-90 14 " + (mt + ph / 2) + ")" }, "Description (chars)"));
    slot.appendChild(svg);

    var kindItems = Object.keys(og.counts_by_kind).map(function (k) {
      return { label: k, value: og.counts_by_kind[k], color: COLORS.rd };
    });
    Object.keys(soc.by_law).forEach(function (k) {
      kindItems.push({ label: k, value: soc.by_law[k], color: COLORS.am });
    });
    kindItems.sort(function (a, b) { return b.value - a.value; });
    drawBarChart(
      "sm-kinds-svg",
      "OG/canonical and social-card parity findings by rule kind",
      kindItems.slice(0, 10),
      { labelW: 215, rowH: 23 }
    );

    byId("sm-table-count").textContent = fmtInt(rows.length);
    var tbody = byId("sm-table-body");
    clear(tbody);
    if (!rows.length) {
      var emptyTr = el("tr");
      emptyTr.appendChild(el("td", { colspan: 5, class: "jss-empty" }, "No rows match the current filter."));
      tbody.appendChild(emptyTr);
      return;
    }
    rows.slice(0, 140).forEach(function (r) {
      var tr = el("tr");
      tr.appendChild(el("td", null, r.source));
      tr.appendChild(el("td", null, r.rule));
      tr.appendChild(el("td", null, el("code", null, r.page)));
      tr.appendChild(el("td", { class: r.severity === "error" ? "jss-sev-err" : "jss-sev-warn" }, r.severity));
      tr.appendChild(el("td", null, r.detail));
      tbody.appendChild(tr);
    });
  }

  /* ---------------- LAB 03: Anchor rel="noopener", Link-Graph & Feed/Sitemap ---------------- */
  function buildLab3Summary() {
    var noopener = DATA.anchor_rel_noopener;
    var graph = DATA.link_anchor_graph;
    var lastmod = DATA.sitemap_lastmod_parity;
    var feed = DATA.feed_site_parity;
    var robots = DATA.robots_sitemap_alignment;
    var roster = DATA.index_roster_parity;
    var rcanon = DATA.robots_canonical;
    return [
      { name: "anchor-rel-noopener", findings: noopener.errors, advisories: noopener.advisories, n: noopener.blank_links },
      { name: "link-anchor-graph", findings: graph.findings.length, advisories: graph.orphan_pages.length, n: graph.pages },
      { name: "sitemap-lastmod-parity", findings: lastmod.finding_count, advisories: 0, n: lastmod.urls },
      { name: "feed-site-parity", findings: feed.counts.findings, advisories: feed.counts.advisories, n: 126 },
      { name: "robots-sitemap-align", findings: 0, advisories: robots.counts.advisories, n: robots.announced_urls },
      { name: "index-roster-parity", findings: roster.counts.findings, advisories: roster.counts.advisories, n: roster.counts.locs },
      { name: "robots-canonical", findings: rcanon.findings.length, advisories: rcanon.advisories.length, n: rcanon.pages_scanned }
    ];
  }

  function buildLab3Rows() {
    var rows = [];
    buildLab3Summary().forEach(function (s) {
      rows.push({
        audit: s.name,
        cat: s.findings === 0 ? "clean" : "findings",
        target: "N = " + s.n,
        detail: "findings=" + s.findings + ", advisories/orphans=" + s.advisories
      });
    });
    DATA.link_anchor_graph.orphan_pages.forEach(function (pg) {
      rows.push({
        audit: "link-anchor-graph.json",
        cat: "advisories",
        target: pg,
        detail: "Unreachable from entry index.html (orphan candidate)."
      });
    });
    DATA.feed_site_parity.advisories.forEach(function (a) {
      rows.push({
        audit: "feed-site-parity",
        cat: "advisories",
        target: a.entry,
        detail: a.kind + ": " + a.detail
      });
    });
    DATA.robots_sitemap_alignment.advisories.forEach(function (a) {
      rows.push({
        audit: "robots-sitemap-align",
        cat: "advisories",
        target: a.group,
        detail: a.kind + ": " + a.detail
      });
    });
    DATA.robots_canonical.advisories.forEach(function (a) {
      rows.push({
        audit: "robots-canonical",
        cat: "advisories",
        target: a.source,
        detail: a.rule + ": " + a.detail
      });
    });
    DATA.sitemap_lastmod_parity.findings.slice(0, 30).forEach(function (f) {
      rows.push({
        audit: "sitemap-lastmod-parity",
        cat: "findings",
        target: f.loc,
        detail: f.law + ": " + f.detail
      });
    });
    DATA.anchor_rel_noopener.findings.slice(0, 25).forEach(function (f) {
      rows.push({
        audit: "anchor-rel-noopener",
        cat: "advisories",
        target: f.page + " (" + f.where + ")",
        detail: f.code + ": " + f.detail
      });
    });
    return rows;
  }

  var lab3Summary = buildLab3Summary();
  var lab3AllRows = buildLab3Rows();

  function filteredLab3Rows() {
    var q = state.aaSearch.trim().toLowerCase();
    return lab3AllRows.filter(function (r) {
      if (state.aaFilter !== "all" && r.cat !== state.aaFilter) { return false; }
      if (!q) { return true; }
      return (r.audit + " " + r.cat + " " + r.target + " " + r.detail).toLowerCase().indexOf(q) >= 0;
    });
  }

  function renderLab3() {
    var noopener = DATA.anchor_rel_noopener;
    var graph = DATA.link_anchor_graph;
    var robots = DATA.robots_sitemap_alignment;
    var lastmod = DATA.sitemap_lastmod_parity;
    var rows = filteredLab3Rows();

    renderKpis("aa-kpis", [
      { value: noopener.safe_blank_links + "/" + noopener.blank_links, label: "Safe target=_blank (noopener)", tone: "em" },
      { value: fmtInt(graph.refs_total), label: "Graph refs (0 broken, 15 orphans)", tone: "cy" },
      { value: fmtInt(robots.announced_urls), label: "Robots announced URLs (9 bots)", tone: "pu" },
      { value: fmtInt(lastmod.finding_count), label: "Sitemap lastmod findings (L4:55)", tone: "am" }
    ]);
    setValidationSummary("aa-validation-summary", "Validation: " + fmtInt(noopener.safe_blank_links) + "/" + fmtInt(noopener.blank_links) + " target=_blank links safe, " + fmtInt(graph.refs_total) + " graph refs. Showing " + fmtInt(rows.length) + " filtered alignment rows.");

    // Scorecard chart
    drawBarChart(
      "aa-matrix-svg",
      "Findings and advisories across the 7 alignment site-audits",
      lab3Summary.map(function (s) {
        return {
          label: s.name,
          value: s.findings + s.advisories,
          valText: s.findings + "f / " + s.advisories + "a",
          color: s.findings > 0 ? COLORS.am : (s.advisories > 0 ? COLORS.cy : COLORS.em)
        };
      }),
      { labelW: 190, rowH: 29 }
    );

    // Robots + Link-graph skips chart
    var botItems = robots.groups.map(function (g) {
      var name = g.agents.join(",");
      var blocked = robots.advisories.some(function (a) { return a.group === name; });
      return {
        label: "bot: " + name,
        value: blocked ? 129 : 100,
        valText: blocked ? "blocked" : "allowed",
        color: blocked ? COLORS.rd : COLORS.em
      };
    });
    drawBarChart(
      "aa-robots-svg",
      "Robots.txt crawler policy across 9 declared user-agent groups",
      botItems,
      { labelW: 170, rowH: 23 }
    );

    byId("aa-table-count").textContent = fmtInt(rows.length);
    var tbody = byId("aa-table-body");
    clear(tbody);
    if (!rows.length) {
      var emptyTr = el("tr");
      emptyTr.appendChild(el("td", { colspan: 4, class: "jss-empty" }, "No rows match the current filter."));
      tbody.appendChild(emptyTr);
      return;
    }
    rows.forEach(function (r) {
      var tr = el("tr");
      tr.appendChild(el("td", null, r.audit));
      tr.appendChild(el("td", { class: r.cat === "clean" ? "jss-sev-ok" : (r.cat === "findings" ? "jss-sev-err" : "jss-sev-warn") }, r.cat));
      tr.appendChild(el("td", null, el("code", null, r.target)));
      tr.appendChild(el("td", null, r.detail));
      tbody.appendChild(tr);
    });
  }

  /* ---------------- LAB 04: 8 Read-Only CLI Runbooks ---------------- */
  function filteredScripts() {
    var q = state.cliSearch.trim().toLowerCase();
    return DATA.parity_scripts.filter(function (s) {
      if (state.cliFilter !== "all" && s.category !== state.cliFilter) { return false; }
      if (!q) { return true; }
      return (s.name + " " + s.category + " " + s.summary + " " + s.flags.join(" ")).toLowerCase().indexOf(q) >= 0;
    });
  }

  function copyText(text, statusId, label) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        setStatus(statusId, "Copied command for " + label);
      }, function () {
        setStatus(statusId, "Clipboard blocked — select command manually for " + label);
      });
    } else {
      setStatus(statusId, "Clipboard unavailable — copy manually for " + label);
    }
  }

  function renderLab4() {
    var scripts = filteredScripts();
    var totalFlags = 0;
    var totalLines = 0;
    scripts.forEach(function (s) {
      totalFlags += s.flag_count;
      totalLines += s.lines;
    });

    renderKpis("cli-kpis", [
      { value: fmtInt(scripts.length) + " / " + DATA.n_parity_scripts, label: "Scripts shown", tone: "cy" },
      { value: fmtInt(totalLines), label: "Lines of Python (filtered)", tone: "em" },
      { value: fmtInt(DATA.parity_scripts_bytes_total), label: "Total bytes (all 8 CLIs)", tone: "pu" },
      { value: fmtInt(totalFlags), label: "CLI flags (filtered)", tone: "am" }
    ]);
    setValidationSummary("cli-validation-summary", "Validation: showing " + fmtInt(scripts.length) + " of " + fmtInt(DATA.n_parity_scripts) + " read-only CLIs, " + fmtInt(totalLines) + " lines, " + fmtInt(totalFlags) + " flags (filtered).");

    drawBarChart(
      "cli-footprint-svg",
      "Line count footprint for the filtered read-only scripts/*.py auditors",
      scripts.slice().sort(function (a, b) { return b.lines - a.lines; }).map(function (s) {
        var c = s.category === "CSS & A11y" ? COLORS.cy : (s.category === "Meta & Readtime" ? COLORS.em : COLORS.pu);
        return {
          label: s.name.replace(/_cli\.py$/, ""),
          value: s.lines,
          valText: s.lines + "L · " + s.flag_count + "f",
          color: c
        };
      }),
      { labelW: 215, rowH: 26 }
    );

    var grid = byId("cli-card-grid");
    clear(grid);
    if (!scripts.length) {
      grid.appendChild(el("p", { class: "jss-empty" }, "No scripts match the active filter."));
    }
    scripts.forEach(function (s) {
      var card = el("article", { class: "jss-cli-card", "data-category": s.category, "aria-label": s.path + " — " + s.category + ", " + fmtInt(s.lines) + " lines, " + fmtInt(s.flag_count) + " flags" });
      var head = el("div", { class: "jss-cli-head" });
      head.appendChild(el("h3", { class: "jss-cli-name" }, s.path));
      head.appendChild(el("span", { class: "jss-cli-meta" }, s.lines + "L · " + fmtInt(s.bytes) + " B"));
      card.appendChild(head);
      card.appendChild(el("p", { class: "jss-cli-desc" }, s.summary));
      card.appendChild(el("pre", { class: "jss-cli-cmd" }, s.command));
      var foot = el("div", { class: "jss-cli-foot" });
      foot.appendChild(el("span", { class: "jss-cli-tags" }, s.category + " · " + s.flag_count + " flags"));
      var copyBtn = el("button", { type: "button", class: "jss-btn", "aria-label": "Copy command for " + s.name }, "Copy CLI");
      copyBtn.addEventListener("click", function () {
        copyText(s.command, "cli-status", s.name);
      });
      foot.appendChild(copyBtn);
      card.appendChild(foot);
      grid.appendChild(card);
    });

    byId("cli-table-count").textContent = fmtInt(scripts.length);
    var tbody = byId("cli-table-body");
    clear(tbody);
    scripts.forEach(function (s) {
      var tr = el("tr");
      tr.appendChild(el("td", null, el("code", null, s.path)));
      tr.appendChild(el("td", null, s.category));
      tr.appendChild(el("td", null, fmtInt(s.lines)));
      tr.appendChild(el("td", null, fmtInt(s.bytes)));
      tr.appendChild(el("td", null, String(s.flag_count)));
      tr.appendChild(el("td", null, el("code", null, s.command)));
      tbody.appendChild(tr);
    });
  }

  /* ---------------- Print Brief Tables ---------------- */
  function renderPrintBrief() {
    var srcBody = byId("print-sources-body");
    if (srcBody) {
      clear(srcBody);
      DATA.sources.forEach(function (s) {
        var tr = el("tr");
        tr.appendChild(el("td", null, s.path.replace(/^reports\//, "")));
        tr.appendChild(el("td", null, s.lab.toUpperCase()));
        tr.appendChild(el("td", null, fmtInt(s.primary_n)));
        tr.appendChild(el("td", null, fmtInt(s.bytes)));
        srcBody.appendChild(tr);
      });
    }
    var scrBody = byId("print-scripts-body");
    if (scrBody) {
      clear(scrBody);
      DATA.parity_scripts.forEach(function (s) {
        var tr = el("tr");
        tr.appendChild(el("td", null, s.name));
        tr.appendChild(el("td", null, fmtInt(s.lines)));
        tr.appendChild(el("td", null, String(s.flag_count)));
        scrBody.appendChild(tr);
      });
    }
  }

  /* ---------------- ARIA Tabs & Keyboard Nav ---------------- */
  function activateTab(tabId, focusBtn) {
    LAB_IDS.forEach(function (id) {
      var tab = byId("tab-" + id);
      var panel = byId("panel-" + id);
      var active = id === tabId;
      if (tab) {
        tab.setAttribute("aria-selected", active ? "true" : "false");
        tab.setAttribute("tabindex", active ? "0" : "-1");
        if (active && focusBtn) {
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
    var tabs = document.querySelectorAll(".jss-tab");
    tabs.forEach(function (tab, idx) {
      tab.addEventListener("click", function () {
        activateTab(tab.getAttribute("data-tab"), false);
      });
      tab.addEventListener("keydown", function (ev) {
        var nextIdx = -1;
        if (ev.key === "ArrowRight") { nextIdx = (idx + 1) % LAB_IDS.length; }
        else if (ev.key === "ArrowLeft") { nextIdx = (idx - 1 + LAB_IDS.length) % LAB_IDS.length; }
        else if (ev.key === "Home") { nextIdx = 0; }
        else if (ev.key === "End") { nextIdx = LAB_IDS.length - 1; }
        if (nextIdx >= 0) {
          ev.preventDefault();
          activateTab(LAB_IDS[nextIdx], true);
        }
      });
    });
  }

  /* ---------------- Wire Controls & Exports ---------------- */
  function wireFilterChips(attr, stateKey, onUpdate) {
    var btns = document.querySelectorAll("[" + attr + "]");
    btns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        state[stateKey] = btn.getAttribute(attr);
        btns.forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        onUpdate();
      });
    });
  }

  function wireExports() {
    document.querySelectorAll("[data-export]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var kind = btn.getAttribute("data-export");
        var lab = btn.getAttribute("data-lab");
        if (lab === "jsonld-person") {
          var r1 = filteredLab1Rows();
          if (kind === "csv") {
            exportCsv("pf32-jsonld-person.csv", ["source", "law", "page", "detail"], r1.map(function (x) { return [x.source, x.law, x.page, x.detail]; }), "ld-status");
          } else {
            exportJson("pf32-jsonld-person.json", { lab: lab, count: r1.length, rows: r1 }, "ld-status");
          }
        } else if (lab === "social-meta") {
          var r2 = filteredLab2Rows();
          if (kind === "csv") {
            exportCsv("pf32-social-meta.csv", ["source", "rule", "page", "severity", "detail"], r2.map(function (x) { return [x.source, x.rule, x.page, x.severity, x.detail]; }), "sm-status");
          } else {
            exportJson("pf32-social-meta.json", { lab: lab, title_max: state.smTitleMax, desc_max: state.smDescMax, count: r2.length, rows: r2 }, "sm-status");
          }
        } else if (lab === "anchor-align") {
          var r3 = filteredLab3Rows();
          if (kind === "csv") {
            exportCsv("pf32-anchor-alignment.csv", ["audit", "category", "target", "detail"], r3.map(function (x) { return [x.audit, x.cat, x.target, x.detail]; }), "aa-status");
          } else {
            exportJson("pf32-anchor-alignment.json", { lab: lab, summary: lab3Summary, count: r3.length, rows: r3 }, "aa-status");
          }
        } else if (lab === "cli-runbooks") {
          var r4 = filteredScripts();
          if (kind === "csv") {
            exportCsv("pf32-cli-runbooks.csv", ["path", "category", "lines", "bytes", "flag_count", "command"], r4.map(function (x) { return [x.path, x.category, x.lines, x.bytes, x.flag_count, x.command]; }), "cli-status");
          } else {
            exportJson("pf32-cli-runbooks.json", { lab: lab, count: r4.length, scripts: r4 }, "cli-status");
          }
        }
      });
    });
  }

  function init() {
    wireTabs();
    wireFilterChips("data-ld-filter", "ldFilter", renderLab1);
    wireFilterChips("data-sm-filter", "smFilter", renderLab2);
    wireFilterChips("data-aa-filter", "aaFilter", renderLab3);
    wireFilterChips("data-cli-filter", "cliFilter", renderLab4);
    wireExports();

    byId("ld-search").addEventListener("input", function (ev) { state.ldSearch = ev.target.value; renderLab1(); });
    byId("sm-search").addEventListener("input", function (ev) { state.smSearch = ev.target.value; renderLab2(); });
    byId("aa-search").addEventListener("input", function (ev) { state.aaSearch = ev.target.value; renderLab3(); });
    byId("cli-search").addEventListener("input", function (ev) { state.cliSearch = ev.target.value; renderLab4(); });

    byId("sm-title-max").addEventListener("input", function (ev) {
      state.smTitleMax = Number(ev.target.value) || 60;
      byId("sm-title-val").textContent = String(state.smTitleMax);
      renderLab2();
    });
    byId("sm-desc-max").addEventListener("input", function (ev) {
      state.smDescMax = Number(ev.target.value) || 160;
      byId("sm-desc-val").textContent = String(state.smDescMax);
      renderLab2();
    });

    renderLab1();
    renderLab2();
    renderLab3();
    renderLab4();
    renderPrintBrief();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
