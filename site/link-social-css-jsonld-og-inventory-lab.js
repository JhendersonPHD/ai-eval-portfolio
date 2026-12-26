/* link-social-css-jsonld-og-inventory-lab.js -- PF-55 / W115-2 zero-CDN controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.LINK_SOCIAL_CSS_JSONLD_OG_DATA;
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
    activeTab: "link-anchor-canonical-docs-lab",
    laFilter: "all",
    laSearch: "",
    laAdvCap: 20,
    soFilter: "all",
    soSearch: "",
    soByteCap: 250,
    ctFilter: "all",
    ctSearch: "",
    ctKbCap: 250,
    jlFilter: "all",
    jlSearch: "",
    jlReadinessFloor: 70
  };

  var exportRows = {
    "link-anchor-canonical-docs-lab": [],
    "social-card-og-inventory-lab": [],
    "css-tier2-weight-budget-lab": [],
    "jsonld-two-tier-readiness-lab": []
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
    var card = el("div", "lsg-kpi");
    card.appendChild(el("span", "lsg-kpi-val" + (toneClass ? " " + toneClass : ""), value));
    card.appendChild(el("span", "lsg-kpi-label", label));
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
      var card = el("article", "lsg-cli-card");
      var top = el("div", "lsg-cli-top");
      top.appendChild(el("span", "lsg-cli-name", cli.dir + "/" + cli.name));
      top.appendChild(el("span", "lsg-cli-size", cli.wave + " \u00b7 " + cli.lines + "L / " + cli.bytes.toLocaleString() + "B"));
      card.appendChild(top);
      card.appendChild(el("span", "lsg-cli-prov", cli.provenance));
      card.appendChild(el("p", "lsg-cli-role", cli.role));
      card.appendChild(el("pre", "lsg-cli-cmd", cli.cmd));
      var btn = el("button", "lsg-copy-btn", "Copy CLI");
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
    var td = el("td", "lsg-empty", msg);
    td.setAttribute("colspan", String(colSpan));
    tr.appendChild(td);
    tbody.appendChild(tr);
  }

  /* =========================================================================
     VIEW 01: Internal Link & Phantom-Anchor Graph (W325) + Canonical/Docs
     ========================================================================= */
  function renderView01() {
    var d = DATA.link_canonical_docs;
    var w325 = d.w325_census;
    var w264 = d.w264_canonical;
    var w255 = d.w255_docs;
    var cap = state.laAdvCap;
    var withinCap = w325.advisories_total <= cap;

    var outVal = document.getElementById("la-adv-cap-val");
    if (outVal) {
      outVal.textContent = cap + " advisories";
    }
    var badge = document.getElementById("la-status-badge");
    if (badge) {
      badge.textContent = "ADV CAP: " + cap + " (" + w325.advisories_total + (withinCap ? " LIVE OK)" : " LIVE OVER)");
      badge.className = "lsg-badge " + (withinCap ? "lsg-badge-ok" : "lsg-badge-warn");
    }

    var kpis = document.getElementById("la-kpis");
    if (kpis) {
      clearNode(kpis);
      kpis.appendChild(makeKpi("3,730 / 3,747", "W325 true vs regex refs (17 A1)", "lsg-kpi-val-cy"));
      kpis.appendChild(makeKpi("4,137 / 4,147", "W325 true vs regex IDs (9 A2)", "lsg-kpi-val-pu"));
      kpis.appendChild(makeKpi("8 B4 · 28 Adv", "0 B1-B3/E1-E3 · 312 ok #frags", "lsg-kpi-val-am"));
      kpis.appendChild(makeKpi("0 K4 · 1,153 MD", "W264 137/138 · W255 41 MD clean", "lsg-kpi-val-ok"));
    }

    // SVG 01: W325 Phantom Gap & Findings/Advisories Breakdown vs Cap
    var slot1 = document.getElementById("la-graph-svg");
    if (slot1) {
      clearNode(slot1);
      var svg1 = makeSvgRoot(
        560,
        280,
        "svg-lsg-01-link-graph",
        "W325 internal link and phantom-anchor findings breakdown",
        "Horizontal bars showing live W325 B4 errors (8), A1 phantom refs (17), A2 phantom IDs (9), A4 external data-paths (2), and total advisories (28) against the interactive advisory ceiling slider."
      );
      var bars = [
        { label: "Total Advisories (A1+A2+A4)", val: w325.advisories_total, max: 35, color: withinCap ? COLORS.em : COLORS.am, note: "28 live vs cap " + cap },
        { label: "A1 Phantom Refs (<script>)", val: w325.advisory_counts.A1, max: 35, color: COLORS.cy, note: "17 (3,747-3,730)" },
        { label: "A2 Phantom IDs (<script>)", val: w325.advisory_counts.A2, max: 35, color: COLORS.pu, note: "9 (4,147-4,137*)" },
        { label: "B4 Dir Index Missing (Error)", val: w325.law_counts.B4, max: 35, color: COLORS.rd, note: "8 (arch-map:280)" },
        { label: "A4 data-cs-source Outside Site", val: w325.advisory_counts.A4, max: 35, color: COLORS.am, note: "2 (runs/*.json)" }
      ];
      var left = 212;
      var width = 210;
      var tickX = left + Math.round((cap / 35) * width);
      svg1.appendChild(svgEl("line", { x1: tickX, y1: 20, x2: tickX, y2: 248, stroke: COLORS.am, "stroke-width": 1.5, "stroke-dasharray": "4 3" }));
      svg1.appendChild(svgEl("text", { x: tickX, y: 15, fill: COLORS.am, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, "cap=" + cap));

      bars.forEach(function (b, i) {
        var y = 32 + i * 44;
        var bw = Math.max(8, Math.round((b.val / b.max) * width));
        svg1.appendChild(svgEl("text", { x: left - 8, y: y + 16, fill: COLORS.fg2, "font-size": 10.5, "font-family": "sans-serif", "text-anchor": "end" }, shortLabel(b.label, 30)));
        svg1.appendChild(svgEl("rect", { x: left, y: y, width: width, height: 22, rx: 5, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg1.appendChild(svgEl("rect", { x: left, y: y, width: bw, height: 22, rx: 5, fill: b.color }));
        svg1.appendChild(svgEl("text", { x: left + width + 8, y: y + 15, fill: COLORS.fg, "font-size": 10, "font-family": "monospace" }, b.note));
      });
      svg1.appendChild(svgEl("text", { x: 14, y: 268, fill: COLORS.fg3, "font-size": 9.5, "font-family": "monospace" }, "W325 live 138p: 0 B1/B2/B3/E1/E2/E3 · 312 ok #frags · 30 js_concat_skipped · 1 W100 excluded"));
      slot1.appendChild(svg1);
    }

    // SVG 02: W264 Canonical + W255 Docs/Case-Studies Link & Heading Parity
    var slot2 = document.getElementById("la-canon-svg");
    if (slot2) {
      clearNode(slot2);
      var svg2 = makeSvgRoot(
        560,
        280,
        "svg-lsg-02-canon-docs",
        "W264 canonical collision guard and W255 Markdown docs link and heading parity",
        "Compares W264 canonical coverage (137 of 138 pages, 0 K4 collisions) with W255 Markdown audit counts across docs (8 files, 827 links) and case-studies (33 files, 326 links, 523 total headings, 0 errors)."
      );
      var rows2 = [
        { label: "W264 Canonical Coverage", val: w264.with_canonical, max: 138, color: COLORS.em, tag: "137/138 (1 K1 page.html)" },
        { label: "W264 K4 Collisions (Errors)", val: 0, max: 10, color: COLORS.em, tag: "0 collisions (rc=0 core)" },
        { label: "W255 docs/ Links (8 MD)", val: w255.docs_links, max: 1153, color: COLORS.cy, tag: "827 links · 74 headings" },
        { label: "W255 case-studies/ (33 MD)", val: w255.case_study_links, max: 1153, color: COLORS.pu, tag: "326 links · 449 headings" },
        { label: "W255 Total Findings (L1-L3/A1)", val: 0, max: 10, color: COLORS.em, tag: "0 errors · 0 advisories" }
      ];
      var left2 = 200;
      var width2 = 190;
      rows2.forEach(function (r, idx) {
        var y = 30 + idx * 45;
        var bw = r.val === 0 ? 6 : Math.max(12, Math.round((r.val / r.max) * width2));
        svg2.appendChild(svgEl("text", { x: left2 - 8, y: y + 16, fill: COLORS.fg2, "font-size": 10.5, "font-family": "sans-serif", "text-anchor": "end" }, shortLabel(r.label, 28)));
        svg2.appendChild(svgEl("rect", { x: left2, y: y, width: width2, height: 22, rx: 5, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg2.appendChild(svgEl("rect", { x: left2, y: y, width: bw, height: 22, rx: 5, fill: r.color }));
        svg2.appendChild(svgEl("text", { x: left2 + width2 + 8, y: y + 15, fill: COLORS.fg, "font-size": 10, "font-family": "monospace" }, r.tag));
      });
      svg2.appendChild(svgEl("text", { x: 14, y: 268, fill: COLORS.fg3, "font-size": 9.5, "font-family": "monospace" }, "W264 distinct=137 | W255 total: 41 MD, 1,153 file-relative links, 523 ATX headings, rc=0"));
      slot2.appendChild(svg2);
    }

    // Table Twin & Export
    var tbody = document.getElementById("la-tbody");
    var rows = [];
    if (state.laFilter === "all" || state.laFilter === "laws") {
      d.w325_laws.forEach(function (l) {
        if (matchesQuery([l.code, l.slug, l.severity, l.detail], state.laSearch)) {
          rows.push({
            provenance: l.provenance,
            subject: l.code + " " + l.slug,
            state: l.severity.toUpperCase(),
            metric: String(l.live_hits) + " live",
            detail: l.detail,
            tone: l.live_hits > 0 ? (l.severity === "error" ? "lsg-tone-err" : "lsg-tone-warn") : "lsg-tone-ok"
          });
        }
      });
    }
    if (state.laFilter === "all" || state.laFilter === "live") {
      d.live_findings_and_advisories.forEach(function (f) {
        if (matchesQuery([f.law, f.page, f.target, f.detail], state.laSearch)) {
          rows.push({
            provenance: "Live W325 site scan",
            subject: f.law + " · " + f.page,
            state: f.severity,
            metric: f.target,
            detail: f.detail,
            tone: f.severity === "ERROR" ? "lsg-tone-err" : "lsg-tone-warn"
          });
        }
      });
    }
    if (state.laFilter === "all" || state.laFilter === "canondocs") {
      d.canonical_docs_rows.forEach(function (c) {
        if (matchesQuery([c.gate, c.scope, c.metric, c.status, c.detail], state.laSearch)) {
          rows.push({
            provenance: "Live W264/W255 scan",
            subject: c.gate,
            state: c.status,
            metric: c.metric,
            detail: c.detail,
            tone: c.status.indexOf("K1") !== -1 ? "lsg-tone-warn" : "lsg-tone-ok"
          });
        }
      });
    }
    exportRows["link-anchor-canonical-docs-lab"] = rows;

    if (tbody) {
      clearNode(tbody);
      if (!rows.length) {
        appendEmptyRow(tbody, 5, "No link-graph, canonical, or docs audit rows match the active filter.");
      } else {
        rows.forEach(function (r) {
          appendTableRow(tbody, [
            { text: r.provenance, cls: "lsg-mono" },
            { text: r.subject, code: true },
            { text: r.state, cls: r.tone },
            { text: r.metric, cls: "lsg-mono" },
            { text: r.detail }
          ]);
        });
      }
    }
  }

  /* =========================================================================
     VIEW 02: Social-Card Declaration Integrity (W326) & OG Inventory (W185)
     ========================================================================= */
  function renderView02() {
    var s = DATA.social_og;
    var w326 = s.w326_census;
    var w185 = s.w185_inventory;
    var capKb = state.soByteCap;
    var overCap = s.top_og_assets.filter(function (a) {
      return a.kb > capKb;
    }).length;

    var outVal = document.getElementById("so-byte-cap-val");
    if (outVal) {
      outVal.textContent = capKb + " KiB";
    }
    var badge = document.getElementById("so-status-badge");
    if (badge) {
      badge.textContent = "BYTE CEILING: " + capKb + " KiB (" + overCap + (overCap === 0 ? " OVER · ALL OK)" : " OVER)");
      badge.className = "lsg-badge " + (overCap === 0 ? "lsg-badge-ok" : "lsg-badge-warn");
    }

    var kpis = document.getElementById("so-kpis");
    if (kpis) {
      clearNode(kpis);
      kpis.appendChild(makeKpi("136 / 91 / 0", "W185 instances / assets / lies", "lsg-kpi-val-ok"));
      kpis.appendChild(makeKpi("58 / 58 PASS", "W326 public pairs judged (0 E1-E3)", "lsg-kpi-val-cy"));
      kpis.appendChild(makeKpi("64 PNG · 72 WebP", "1200x630 matched vs 16:9 posters", "lsg-kpi-val-pu"));
      kpis.appendChild(makeKpi("0 TW Err · 33 FB", "W343 meta clean · max 327.1 KiB", "lsg-kpi-val-am"));
    }

    // SVG 03: W326 Declaration Truth + W185 Inventory Composition
    var slot3 = document.getElementById("so-truth-svg");
    if (slot3) {
      clearNode(slot3);
      var svg3 = makeSvgRoot(
        560,
        280,
        "svg-lsg-03-social-truth",
        "W326 social card declaration truth and W185 OG image dimension inventory",
        "Shows W185 136 resolved OG instances across 91 unique assets (64 PNG 1200x630 matched with 0 lies, 71 WebP 1280x720, 1 WebP 1280x704) alongside W326 0 errors and W343 33 Twitter fallback advisories."
      );
      var rows3 = [
        { label: "W185 Resolved OG Instances", val: w185.assets_resolved, max: 136, color: COLORS.em, tag: "136 / 136 local (0 miss)" },
        { label: "1200x630 PNG Hint=Pixels Match", val: w185.hint_matches, max: 136, color: COLORS.cy, tag: "64 / 64 MATCH (0 lies)" },
        { label: "1280x720 + 704 WebP Posters", val: w185.webp_instances, max: 136, color: COLORS.pu, tag: "71 + 1 (no w/h hint)" },
        { label: "W326 Public Judged Pairs", val: w326.asset_judged, max: 136, color: COLORS.em, tag: "58 / 58 clean (0 E1-E3)" },
        { label: "W343 Twitter Fallback Adv", val: s.w405_w343_live.twitter_advisories, max: 136, color: COLORS.am, tag: "33 adv · 0 M1-M4 errors" }
      ];
      var left3 = 216;
      var width3 = 180;
      rows3.forEach(function (r, idx) {
        var y = 30 + idx * 45;
        var bw = Math.max(10, Math.round((r.val / r.max) * width3));
        svg3.appendChild(svgEl("text", { x: left3 - 8, y: y + 16, fill: COLORS.fg2, "font-size": 10.5, "font-family": "sans-serif", "text-anchor": "end" }, shortLabel(r.label, 30)));
        svg3.appendChild(svgEl("rect", { x: left3, y: y, width: width3, height: 22, rx: 5, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg3.appendChild(svgEl("rect", { x: left3, y: y, width: bw, height: 22, rx: 5, fill: r.color }));
        svg3.appendChild(svgEl("text", { x: left3 + width3 + 8, y: y + 15, fill: COLORS.fg, "font-size": 10, "font-family": "monospace" }, r.tag));
      });
      svg3.appendChild(svgEl("text", { x: 14, y: 268, fill: COLORS.fg3, "font-size": 9.5, "font-family": "monospace" }, "W185 report: 70,711 B JSON / 30,950 B MD | W326: 122 alt surfaces, 0 phantom social tags, 0 body meta"));
      slot3.appendChild(svg3);
    }

    // SVG 04: Top Heavy & Shared OG Assets vs Byte Ceiling Slider
    var slot4 = document.getElementById("so-bytes-svg");
    if (slot4) {
      clearNode(slot4);
      var svg4 = makeSvgRoot(
        560,
        280,
        "svg-lsg-04-og-bytes",
        "Top OG image assets by file size against interactive byte ceiling",
        "Horizontal bar chart comparing the largest and most-shared OG image files in W185 against the interactive byte ceiling slider from 50 to 350 KiB."
      );
      var left4 = 224;
      var width4 = 205;
      var maxKb = 350;
      var tickX4 = left4 + Math.round((capKb / maxKb) * width4);
      svg4.appendChild(svgEl("line", { x1: tickX4, y1: 18, x2: tickX4, y2: 250, stroke: COLORS.am, "stroke-width": 1.5, "stroke-dasharray": "4 3" }));
      svg4.appendChild(svgEl("text", { x: tickX4, y: 14, fill: COLORS.am, "font-size": 9.5, "font-family": "monospace", "text-anchor": "middle" }, capKb + " KiB"));

      var top7 = s.top_og_assets.slice(0, 6).concat([s.top_og_assets[9]]);
      top7.forEach(function (a, idx) {
        var y = 26 + idx * 32;
        var bw = Math.max(8, Math.round((a.kb / maxKb) * width4));
        var isOver = a.kb > capKb;
        var baseName = a.asset.split("/").pop();
        svg4.appendChild(svgEl("text", { x: left4 - 8, y: y + 15, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, shortLabel(baseName, 29)));
        svg4.appendChild(svgEl("rect", { x: left4, y: y, width: width4, height: 20, rx: 4, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg4.appendChild(svgEl("rect", { x: left4, y: y, width: bw, height: 20, rx: 4, fill: isOver ? COLORS.rd : COLORS.em }));
        svg4.appendChild(svgEl("text", { x: left4 + width4 + 8, y: y + 14, fill: isOver ? COLORS.rd : COLORS.fg, "font-size": 9.5, "font-family": "monospace" }, a.kb.toFixed(1) + " KiB (" + a.pages + "p)"));
      });
      svg4.appendChild(svgEl("text", { x: 14, y: 268, fill: COLORS.fg3, "font-size": 9.5, "font-family": "monospace" }, "Interactive ceiling: " + overCap + " / 10 tracked assets exceed " + capKb + " KiB | PF-55 OG PNG < 256 KiB"));
      slot4.appendChild(svg4);
    }

    // Table Twin & Export
    var tbody = document.getElementById("so-tbody");
    var rows = [];
    if (state.soFilter === "all" || state.soFilter === "laws") {
      s.w326_laws.forEach(function (l) {
        if (matchesQuery([l.code, l.slug, l.severity, l.detail], state.soSearch)) {
          rows.push({
            provenance: l.provenance,
            subject: l.code + " " + l.slug,
            state: l.severity.toUpperCase(),
            metric: String(l.live_hits) + " live",
            detail: l.detail,
            tone: "lsg-tone-ok"
          });
        }
      });
    }
    if (state.soFilter === "all" || state.soFilter === "buckets") {
      s.w185_buckets.forEach(function (b) {
        if (matchesQuery([b.bucket, b.hint_truth, b.detail], state.soSearch)) {
          rows.push({
            provenance: "Live W185 inventory",
            subject: b.bucket,
            state: b.hint_truth,
            metric: b.instances + " inst / " + b.unique + " files",
            detail: b.detail,
            tone: b.hint_truth.indexOf("MATCH") !== -1 || b.hint_truth.indexOf("0 missing") !== -1 ? "lsg-tone-ok" : "lsg-tone-info"
          });
        }
      });
    }
    if (state.soFilter === "all" || state.soFilter === "assets") {
      s.top_og_assets.forEach(function (a) {
        if (matchesQuery([a.asset, a.dims, a.hint], state.soSearch)) {
          var isOver = a.kb > capKb;
          rows.push({
            provenance: "W185 asset probe",
            subject: a.asset,
            state: a.dims + " · " + (isOver ? "OVER CAP" : "OK"),
            metric: a.kb.toFixed(1) + " KiB (" + a.pages + "p)",
            detail: a.bytes.toLocaleString() + " bytes · hint=" + a.hint + " · vs " + capKb + " KiB ceiling.",
            tone: isOver ? "lsg-tone-err" : "lsg-tone-ok"
          });
        }
      });
    }
    exportRows["social-card-og-inventory-lab"] = rows;

    if (tbody) {
      clearNode(tbody);
      if (!rows.length) {
        appendEmptyRow(tbody, 5, "No W326 social-card laws or W185 OG assets match the active filter.");
      } else {
        rows.forEach(function (r) {
          appendTableRow(tbody, [
            { text: r.provenance, cls: "lsg-mono" },
            { text: r.subject, code: true },
            { text: r.state, cls: r.tone },
            { text: r.metric, cls: "lsg-mono" },
            { text: r.detail }
          ]);
        });
      }
    }
  }

  /* =========================================================================
     VIEW 03: CSS Second-Tier @import/url() Weight Budget (W327)
     ========================================================================= */
  function renderView03() {
    var c = DATA.css_tier2;
    var w327 = c.w327_census;
    var kbCap = state.ctKbCap;
    var e1Probes = c.overhaul_probes.filter(function (p) {
      return p.law === "E1" && p.kb > kbCap;
    }).length;

    var outVal = document.getElementById("ct-kb-cap-val");
    if (outVal) {
      outVal.textContent = kbCap + " KiB";
    }
    var badge = document.getElementById("ct-status-badge");
    if (badge) {
      badge.textContent = "E1 BUDGET: " + kbCap + " KiB (" + e1Probes + " PROBE" + (e1Probes === 1 ? "" : "S") + " OVER)";
      badge.className = "lsg-badge " + (e1Probes > 0 ? "lsg-badge-pu" : "lsg-badge-ok");
    }

    var kpis = document.getElementById("ct-kpis");
    if (kpis) {
      clearNode(kpis);
      kpis.appendChild(makeKpi("0 B Tier-2", "Live across 138p / 262 sheets", "lsg-kpi-val-ok"));
      kpis.appendChild(makeKpi("Depth 1 / 4", "Max live chain vs E2 ceiling", "lsg-kpi-val-cy"));
      kpis.appendChild(makeKpi("1.28 MB / 74 CSS", "100% HTML-visible tier-1 weight", "lsg-kpi-val-pu"));
      kpis.appendChild(makeKpi(e1Probes + " / 3 E1 Probes", "Synthetic probes > " + kbCap + " KiB", "lsg-kpi-val-am"));
    }

    // SVG 05: W327 Live Tier-1 vs Synthetic Tier-2 Overhaul Probes
    var slot5 = document.getElementById("ct-budget-svg");
    if (slot5) {
      clearNode(slot5);
      var svg5 = makeSvgRoot(
        560,
        280,
        "svg-lsg-05-css-budget",
        "W327 CSS second-tier byte budget simulator and top live stylesheets",
        "Compares live zero-byte second-tier baseline and largest first-tier stylesheets against synthetic @font-face and background url() overhaul probes relative to the interactive --max-asset-kb threshold."
      );
      var left5 = 216;
      var width5 = 210;
      var maxKb5 = 400;
      var tickX5 = left5 + Math.round((kbCap / maxKb5) * width5);
      svg5.appendChild(svgEl("line", { x1: tickX5, y1: 18, x2: tickX5, y2: 250, stroke: COLORS.am, "stroke-width": 1.5, "stroke-dasharray": "4 3" }));
      svg5.appendChild(svgEl("text", { x: tickX5, y: 14, fill: COLORS.am, "font-size": 9.5, "font-family": "monospace", "text-anchor": "middle" }, "E1>" + kbCap + "K"));

      var items5 = [
        { label: "Live Site Tier-2 Total (262 sh)", kb: 0, kind: "live", note: "0.0 KiB (CLEAN)" },
        { label: "style.css (Tier-1 live)", kb: 100.8, kind: "tier1", note: "100.8 KiB (HTML)" },
        { label: "landing.css (Tier-1 live)", kb: 91.3, kind: "tier1", note: "91.3 KiB (HTML)" },
        { label: "Probe: Inter-Subset.woff2", kb: 92, kind: "probe", note: "92 KiB " + (92 > kbCap ? "E1 FAIL" : "PASS") },
        { label: "Probe: Variable-Full.woff2", kb: 295, kind: "probe", note: "295 KiB " + (295 > kbCap ? "E1 FAIL" : "PASS") },
        { label: "Probe: hero-poster-2x.png", kb: 340, kind: "probe", note: "340 KiB " + (340 > kbCap ? "E1 FAIL" : "PASS") }
      ];
      items5.forEach(function (it, idx) {
        var y = 28 + idx * 36;
        var bw = it.kb === 0 ? 6 : Math.max(8, Math.round((it.kb / maxKb5) * width5));
        var col = it.kind === "live" ? COLORS.em : (it.kind === "tier1" ? COLORS.cy : (it.kb > kbCap ? COLORS.rd : COLORS.em));
        svg5.appendChild(svgEl("text", { x: left5 - 8, y: y + 15, fill: COLORS.fg2, "font-size": 10, "font-family": "sans-serif", "text-anchor": "end" }, shortLabel(it.label, 30)));
        svg5.appendChild(svgEl("rect", { x: left5, y: y, width: width5, height: 22, rx: 4, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg5.appendChild(svgEl("rect", { x: left5, y: y, width: bw, height: 22, rx: 4, fill: col }));
        svg5.appendChild(svgEl("text", { x: left5 + width5 + 8, y: y + 15, fill: col === COLORS.rd ? COLORS.rd : COLORS.fg, "font-size": 9.5, "font-family": "monospace" }, it.note));
      });
      svg5.appendChild(svgEl("text", { x: 14, y: 268, fill: COLORS.fg3, "font-size": 9.5, "font-family": "monospace" }, "Strict > law: size == " + kbCap + " KiB PASSES | Live 74 CSS sheets carry 0 @import & 0 url()"));
      slot5.appendChild(svg5);
    }

    // SVG 06: Critical Request Chain Depth & Cycle / Late-Import Laws
    var slot6 = document.getElementById("ct-chain-svg");
    if (slot6) {
      clearNode(slot6);
      var svg6 = makeSvgRoot(
        560,
        280,
        "svg-lsg-06-import-chains",
        "W327 CSS @import chain depth, cycle detection, and late @import law diagram",
        "Visualizes the live depth-1 link chain against the default --max-depth 4 budget, a 5-hop E2 failure probe, an E3 cyclic @import loop, an A1 unresolved CSS 404, and an A2 late @import rule."
      );
      var rows6 = [
        { name: "Live Portfolio (138p)", chain: "HTML -> <link> sheet.css (depth 1)", verdict: "PASS (<= 4)", color: COLORS.em },
        { name: "E2 Budget Ceiling", chain: "HTML -> s1 -> s2 -> s3 -> s4 (depth 4)", verdict: "BOUNDARY OK", color: COLORS.cy },
        { name: "E2 Chain Too Deep", chain: "HTML -> a -> b -> c -> d -> e.css (5)", verdict: "E2 ERROR (rc=1)", color: COLORS.rd },
        { name: "E3 Import Cycle", chain: "tokens.css -> theme.css -> tokens.css", verdict: "E3 ERROR (rc=1)", color: COLORS.rd },
        { name: "A1 Unresolved URL", chain: "url('../fonts/missing.woff2') -> 404", verdict: "A1 ADVISORY", color: COLORS.am },
        { name: "A2 Late @import", chain: "body{} followed by @import 'grid.css'", verdict: "A2 IGNORED", color: COLORS.am }
      ];
      rows6.forEach(function (r, idx) {
        var y = 18 + idx * 39;
        svg6.appendChild(svgEl("rect", { x: 14, y: y, width: 532, height: 31, rx: 6, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg6.appendChild(svgEl("rect", { x: 14, y: y, width: 6, height: 31, rx: 3, fill: r.color }));
        svg6.appendChild(svgEl("text", { x: 28, y: y + 19, fill: COLORS.fg, "font-size": 10.5, "font-weight": "700", "font-family": "sans-serif" }, r.name));
        svg6.appendChild(svgEl("text", { x: 162, y: y + 19, fill: COLORS.fg2, "font-size": 9.8, "font-family": "monospace" }, shortLabel(r.chain, 38)));
        svg6.appendChild(svgEl("text", { x: 536, y: y + 19, fill: r.color, "font-size": 9.8, "font-weight": "700", "font-family": "monospace", "text-anchor": "end" }, r.verdict));
      });
      svg6.appendChild(svgEl("text", { x: 14, y: 268, fill: COLORS.fg3, "font-size": 9.5, "font-family": "monospace" }, "Live W327 census: external=0, data=0, fragment=0, unresolved=0, errors=0, advisories=0"));
      slot6.appendChild(svg6);
    }

    // Table Twin & Export
    var tbody = document.getElementById("ct-tbody");
    var rows = [];
    if (state.ctFilter === "all" || state.ctFilter === "laws") {
      c.w327_laws.forEach(function (l) {
        if (matchesQuery([l.code, l.slug, l.severity, l.detail], state.ctSearch)) {
          rows.push({
            provenance: l.provenance,
            subject: l.code + " " + l.slug,
            state: l.severity.toUpperCase(),
            metric: String(l.live_hits) + " live",
            detail: l.detail,
            tone: "lsg-tone-ok"
          });
        }
      });
    }
    if (state.ctFilter === "all" || state.ctFilter === "probes") {
      c.overhaul_probes.forEach(function (p) {
        if (matchesQuery([p.label, p.kind, p.law, p.detail], state.ctSearch)) {
          var fails = (p.law === "E1" && p.kb > kbCap) || p.law === "E2" || p.law === "E3";
          var adv = p.law === "A2";
          var verdict = p.law === "E1" ? (p.kb > kbCap ? "E1 FAIL" : "PASS <= " + kbCap + "K") : (p.law + (adv ? " ADV" : " FAIL"));
          rows.push({
            provenance: p.provenance,
            subject: p.label,
            state: p.kind + " · depth " + p.depth,
            metric: p.kb + " KiB · " + verdict,
            detail: p.detail,
            tone: fails ? "lsg-tone-err" : (adv ? "lsg-tone-warn" : "lsg-tone-ok")
          });
        }
      });
    }
    if (state.ctFilter === "all" || state.ctFilter === "sheets") {
      c.top_first_tier_sheets.forEach(function (sh) {
        if (matchesQuery([sh.sheet, sh.detail], state.ctSearch)) {
          rows.push({
            provenance: "Live W327 CSS scan",
            subject: "site/" + sh.sheet,
            state: "tier-1 · depth " + sh.depth,
            metric: sh.kb.toFixed(1) + " KiB (0 B tier-2)",
            detail: sh.detail,
            tone: "lsg-tone-info"
          });
        }
      });
    }
    exportRows["css-tier2-weight-budget-lab"] = rows;

    if (tbody) {
      clearNode(tbody);
      if (!rows.length) {
        appendEmptyRow(tbody, 5, "No W327 laws, overhaul probes, or stylesheets match the active filter.");
      } else {
        rows.forEach(function (r) {
          appendTableRow(tbody, [
            { text: r.provenance, cls: "lsg-mono" },
            { text: r.subject, code: true },
            { text: r.state, cls: "lsg-mono" },
            { text: r.metric, cls: r.tone },
            { text: r.detail }
          ]);
        });
      }
    }
  }

  /* =========================================================================
     VIEW 04: JSON-LD Two-Tier Readiness Matrix (W328)
     ========================================================================= */
  function fmtPct(v) {
    return v === null || v === undefined ? "\u2014" : v.toFixed(1) + "%";
  }

  function effectiveScore(r) {
    if (r.req_pct !== null && r.req_pct !== undefined) {
      return r.req_pct;
    }
    return r.rec_pct !== null && r.rec_pct !== undefined ? r.rec_pct : 0;
  }

  function renderView04() {
    var j = DATA.jsonld_readiness;
    var w328 = j.w328_census;
    var floor = state.jlReadinessFloor;
    var clearing = j.contract_type_rows.filter(function (r) {
      return effectiveScore(r) >= floor;
    }).length;

    var outVal = document.getElementById("jl-readiness-floor-val");
    if (outVal) {
      outVal.textContent = floor + "% min";
    }
    var badge = document.getElementById("jl-status-badge");
    if (badge) {
      badge.textContent = "GATE: " + floor + "% (" + clearing + " / " + j.contract_type_rows.length + " TYPES CLEAR)";
      badge.className = "lsg-badge " + (clearing >= 6 ? "lsg-badge-ok" : "lsg-badge-cy");
    }

    var kpis = document.getElementById("jl-kpis");
    if (kpis) {
      clearNode(kpis);
      kpis.appendChild(makeKpi("645 Nodes · 26 Types", "181 declared / 464 embedded", "lsg-kpi-val-cy"));
      kpis.appendChild(makeKpi("140 Blocks · 0 Bad", "125 / 137 HTML pages typed", "lsg-kpi-val-ok"));
      kpis.appendChild(makeKpi("99 / 99 VideoObject", "100.0% req & 100.0% rec (17p)", "lsg-kpi-val-ok"));
      kpis.appendChild(makeKpi(clearing + " / 10 Types >= " + floor + "%", "324 page x type readiness rows", "lsg-kpi-val-pu"));
    }

    // SVG 07: Site x Type Paired Required % vs Recommended %
    var slot7 = document.getElementById("jl-site-svg");
    if (slot7) {
      clearNode(slot7);
      var svg7 = makeSvgRoot(
        560,
        290,
        "svg-lsg-07-site-type",
        "W328 JSON-LD site by type required and recommended property fill chart",
        "Paired horizontal bar chart displaying Google Search Central required and recommended fill percentages across all 10 grounded schema.org types against the interactive readiness gate slider."
      );
      var left7 = 148;
      var width7 = 265;
      var tickX7 = left7 + Math.round((floor / 100) * width7);
      svg7.appendChild(svgEl("line", { x1: tickX7, y1: 18, x2: tickX7, y2: 262, stroke: COLORS.am, "stroke-width": 1.5, "stroke-dasharray": "4 3" }));
      svg7.appendChild(svgEl("text", { x: tickX7, y: 13, fill: COLORS.am, "font-size": 9.5, "font-family": "monospace", "text-anchor": "middle" }, floor + "%"));

      j.contract_type_rows.forEach(function (r, idx) {
        var y = 22 + idx * 24;
        var reqW = r.req_pct === null ? 0 : Math.max(4, Math.round((r.req_pct / 100) * width7));
        var recW = r.rec_pct === null ? 0 : Math.max(4, Math.round((r.rec_pct / 100) * width7));
        var reqCol = r.req_pct === null ? COLORS.grid : (r.req_pct >= floor ? COLORS.em : COLORS.rd);
        var recCol = r.rec_pct === null ? COLORS.grid : (r.rec_pct >= floor ? COLORS.pu : COLORS.am);

        svg7.appendChild(svgEl("text", { x: left7 - 8, y: y + 13, fill: COLORS.fg2, "font-size": 9.8, "font-family": "monospace", "text-anchor": "end" }, shortLabel(r.type, 19)));
        svg7.appendChild(svgEl("rect", { x: left7, y: y + 1, width: width7, height: 8, rx: 3, fill: COLORS.panel2, stroke: COLORS.grid }));
        if (reqW > 0) {
          svg7.appendChild(svgEl("rect", { x: left7, y: y + 1, width: reqW, height: 8, rx: 3, fill: reqCol }));
        }
        svg7.appendChild(svgEl("rect", { x: left7, y: y + 11, width: width7, height: 8, rx: 3, fill: COLORS.panel2, stroke: COLORS.grid }));
        if (recW > 0) {
          svg7.appendChild(svgEl("rect", { x: left7, y: y + 11, width: recW, height: 8, rx: 3, fill: recCol }));
        }
        svg7.appendChild(svgEl("text", { x: left7 + width7 + 8, y: y + 13, fill: COLORS.fg, "font-size": 9.2, "font-family": "monospace" }, "R:" + fmtPct(r.req_pct) + " C:" + fmtPct(r.rec_pct)));
      });
      svg7.appendChild(svgEl("text", { x: 14, y: 279, fill: COLORS.fg3, "font-size": 9.2, "font-family": "monospace" }, "Top bar = Required % (green/red) · Bottom bar = Recommended % (purple/amber) · dash = no Google tier"));
      slot7.appendChild(svg7);
    }

    // SVG 08: Worst Page x Type Backlog & Declared/Embedded Split
    var slot8 = document.getElementById("jl-page-svg");
    if (slot8) {
      clearNode(slot8);
      var svg8 = makeSvgRoot(
        560,
        290,
        "svg-lsg-08-page-type",
        "W328 worst page by type JSON-LD backlog and declared versus embedded node distribution",
        "Highlights the lowest-readiness page-by-type rows alongside the 100% VideoObject benchmark and the 181 declared versus 464 embedded node split across 125 pages."
      );
      var samplePages = [
        j.worst_page_rows[0],
        j.worst_page_rows[1],
        j.worst_page_rows[2],
        j.worst_page_rows[5],
        j.worst_page_rows[6],
        j.worst_page_rows[7],
        j.worst_page_rows[10],
        j.worst_page_rows[11]
      ];
      var left8 = 236;
      var width8 = 185;
      var tickX8 = left8 + Math.round((floor / 100) * width8);
      svg8.appendChild(svgEl("line", { x1: tickX8, y1: 18, x2: tickX8, y2: 244, stroke: COLORS.am, "stroke-width": 1.5, "stroke-dasharray": "4 3" }));
      svg8.appendChild(svgEl("text", { x: tickX8, y: 13, fill: COLORS.am, "font-size": 9.5, "font-family": "monospace", "text-anchor": "middle" }, floor + "%"));

      samplePages.forEach(function (p, idx) {
        var y = 22 + idx * 27;
        var score = effectiveScore(p);
        var bw = Math.max(8, Math.round((score / 100) * width8));
        var col = score >= floor ? COLORS.em : (score >= 50 ? COLORS.am : COLORS.rd);
        svg8.appendChild(svgEl("text", { x: left8 - 8, y: y + 14, fill: COLORS.fg2, "font-size": 9.6, "font-family": "monospace", "text-anchor": "end" }, shortLabel(p.page.replace(".html", "") + " · " + p.type, 34)));
        svg8.appendChild(svgEl("rect", { x: left8, y: y + 2, width: width8, height: 17, rx: 4, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg8.appendChild(svgEl("rect", { x: left8, y: y + 2, width: bw, height: 17, rx: 4, fill: col }));
        svg8.appendChild(svgEl("text", { x: left8 + width8 + 8, y: y + 14, fill: col, "font-size": 9.3, "font-family": "monospace" }, fmtPct(p.req_pct) + " / " + fmtPct(p.rec_pct)));
      });
      svg8.appendChild(svgEl("text", { x: 14, y: 263, fill: COLORS.cy, "font-size": 9.5, "font-family": "monospace" }, "Node split: 181 declared (28.1%) + 464 embedded (71.9%) = 645 nodes across 16 unmapped + 10 contract types"));
      svg8.appendChild(svgEl("text", { x: 14, y: 279, fill: COLORS.fg3, "font-size": 9.2, "font-family": "monospace" }, "Worst-first queue: offers & rating_or_review on apps; datePublished on TechArticle; VideoObject 100%"));
      slot8.appendChild(svg8);
    }

    // Table Twin & Export
    var tbody = document.getElementById("jl-tbody");
    var rows = [];
    if (state.jlFilter === "all" || state.jlFilter === "types") {
      j.contract_type_rows.forEach(function (r) {
        if (matchesQuery([r.type, r.family, r.doc, r.gaps], state.jlSearch)) {
          var score = effectiveScore(r);
          rows.push({
            provenance: "Live W328 site x type",
            subject: r.type + " (" + r.pages + "p)",
            state: r.nodes + " (" + r.declared + "/" + r.embedded + ")",
            metric: "Req " + fmtPct(r.req_pct) + " · Rec " + fmtPct(r.rec_pct),
            detail: r.gaps === "none" ? "Zero missing required or recommended slots (" + r.doc + " contract)." : "Missing: " + r.gaps + " (" + r.doc + " contract).",
            tone: score >= floor ? "lsg-tone-ok" : (score >= 50 ? "lsg-tone-warn" : "lsg-tone-err")
          });
        }
      });
    }
    if (state.jlFilter === "all" || state.jlFilter === "pages") {
      j.worst_page_rows.forEach(function (p) {
        if (matchesQuery([p.page, p.type, p.gaps], state.jlSearch)) {
          var score = effectiveScore(p);
          rows.push({
            provenance: "Live W328 page x type",
            subject: p.page + " [" + p.type + "]",
            state: p.nodes + " (" + p.dec_emb + ")",
            metric: "Req " + fmtPct(p.req_pct) + " · Rec " + fmtPct(p.rec_pct),
            detail: p.gaps,
            tone: score >= floor ? "lsg-tone-ok" : (score >= 50 ? "lsg-tone-warn" : "lsg-tone-err")
          });
        }
      });
    }
    if (state.jlFilter === "all" || state.jlFilter === "census") {
      j.unmapped_census_rows.forEach(function (u) {
        if (matchesQuery([u.type], state.jlSearch)) {
          rows.push({
            provenance: "Live W328 census only",
            subject: u.type,
            state: u.nodes + " (" + u.declared + "/" + u.embedded + ")",
            metric: "\u2014 / \u2014",
            detail: "Outside Google two-tier contract map; " + u.pages + " page(s) scanned (required-name law in W346).",
            tone: "lsg-tone-info"
          });
        }
      });
    }
    exportRows["jsonld-two-tier-readiness-lab"] = rows;

    if (tbody) {
      clearNode(tbody);
      if (!rows.length) {
        appendEmptyRow(tbody, 5, "No W328 JSON-LD readiness or census rows match the active filter.");
      } else {
        rows.forEach(function (r) {
          appendTableRow(tbody, [
            { text: r.provenance, cls: "lsg-mono" },
            { text: r.subject, code: true },
            { text: r.state, cls: "lsg-mono" },
            { text: r.metric, cls: r.tone },
            { text: r.detail }
          ]);
        });
      }
    }
  }

  /* =========================================================================
     Tab Switching, Filters, Sliders & Formula-Safe CSV/JSON Export
     ========================================================================= */
  var TABS = [
    "link-anchor-canonical-docs-lab",
    "social-card-og-inventory-lab",
    "css-tier2-weight-budget-lab",
    "jsonld-two-tier-readiness-lab"
  ];

  function activateTab(tabId, moveFocus) {
    state.activeTab = tabId;
    TABS.forEach(function (id) {
      var btn = document.getElementById("tab-" + id);
      var panel = document.getElementById("panel-" + id);
      var active = id === tabId;
      if (btn) {
        btn.setAttribute("aria-selected", active ? "true" : "false");
        btn.setAttribute("tabindex", active ? "0" : "-1");
        if (active && moveFocus) {
          btn.focus();
        }
      }
      if (panel) {
        panel.hidden = !active;
      }
    });
  }

  function wireTabs() {
    TABS.forEach(function (id, idx) {
      var btn = document.getElementById("tab-" + id);
      if (!btn) {
        return;
      }
      btn.addEventListener("click", function () {
        activateTab(id, false);
      });
      btn.addEventListener("keydown", function (ev) {
        if (ev.key === "ArrowRight") {
          ev.preventDefault();
          activateTab(TABS[(idx + 1) % TABS.length], true);
        } else if (ev.key === "ArrowLeft") {
          ev.preventDefault();
          activateTab(TABS[(idx - 1 + TABS.length) % TABS.length], true);
        } else if (ev.key === "Home") {
          ev.preventDefault();
          activateTab(TABS[0], true);
        } else if (ev.key === "End") {
          ev.preventDefault();
          activateTab(TABS[TABS.length - 1], true);
        }
      });
    });
  }

  function wireChipGroup(attrName, onSelect) {
    var btns = document.querySelectorAll("[" + attrName + "]");
    Array.prototype.forEach.call(btns, function (btn) {
      btn.addEventListener("click", function () {
        var val = btn.getAttribute(attrName);
        Array.prototype.forEach.call(btns, function (other) {
          other.setAttribute("aria-pressed", other === btn ? "true" : "false");
        });
        onSelect(val);
      });
    });
  }

  function wireExports() {
    var statusMap = {
      "link-anchor-canonical-docs-lab": "la-status",
      "social-card-og-inventory-lab": "so-status",
      "css-tier2-weight-budget-lab": "ct-status",
      "jsonld-two-tier-readiness-lab": "jl-status"
    };
    var btns = document.querySelectorAll("[data-export]");
    Array.prototype.forEach.call(btns, function (btn) {
      btn.addEventListener("click", function () {
        var fmt = btn.getAttribute("data-export");
        var lab = btn.getAttribute("data-lab");
        var rows = exportRows[lab] || [];
        var statusId = statusMap[lab];
        if (fmt === "csv") {
          var headers = ["provenance", "subject", "state_or_scope", "metric_or_verdict", "detail"];
          var lines = [headers.map(safeCsvCell).join(",")];
          rows.forEach(function (r) {
            var line = [
              r.provenance || "",
              r.subject || "",
              r.state || "",
              r.metric || "",
              r.detail || ""
            ];
            lines.push(line.map(safeCsvCell).join(","));
          });
          downloadBlob("pf55-" + lab + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " formula-safe CSV rows.");
        } else {
          var payload = {
            schema: DATA.schema,
            feature_id: DATA.feature_id,
            wave: DATA.wave,
            view: lab,
            row_count: rows.length,
            rows: rows
          };
          downloadBlob("pf55-" + lab + ".json", JSON.stringify(payload, null, 2) + "\n", "application/json;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " JSON rows.");
        }
      });
    });
  }

  function wireControls() {
    wireChipGroup("data-la-filter", function (v) { state.laFilter = v; renderView01(); });
    wireChipGroup("data-so-filter", function (v) { state.soFilter = v; renderView02(); });
    wireChipGroup("data-ct-filter", function (v) { state.ctFilter = v; renderView03(); });
    wireChipGroup("data-jl-filter", function (v) { state.jlFilter = v; renderView04(); });

    var laSearch = document.getElementById("la-search");
    if (laSearch) {
      laSearch.addEventListener("input", function () { state.laSearch = laSearch.value.trim(); renderView01(); });
    }
    var soSearch = document.getElementById("so-search");
    if (soSearch) {
      soSearch.addEventListener("input", function () { state.soSearch = soSearch.value.trim(); renderView02(); });
    }
    var ctSearch = document.getElementById("ct-search");
    if (ctSearch) {
      ctSearch.addEventListener("input", function () { state.ctSearch = ctSearch.value.trim(); renderView03(); });
    }
    var jlSearch = document.getElementById("jl-search");
    if (jlSearch) {
      jlSearch.addEventListener("input", function () { state.jlSearch = jlSearch.value.trim(); renderView04(); });
    }

    var laSlider = document.getElementById("la-adv-cap");
    if (laSlider) {
      laSlider.addEventListener("input", function () { state.laAdvCap = Number(laSlider.value); renderView01(); });
    }
    var soSlider = document.getElementById("so-byte-cap");
    if (soSlider) {
      soSlider.addEventListener("input", function () { state.soByteCap = Number(soSlider.value); renderView02(); });
    }
    var ctSlider = document.getElementById("ct-kb-cap");
    if (ctSlider) {
      ctSlider.addEventListener("input", function () { state.ctKbCap = Number(ctSlider.value); renderView03(); });
    }
    var jlSlider = document.getElementById("jl-readiness-floor");
    if (jlSlider) {
      jlSlider.addEventListener("input", function () { state.jlReadinessFloor = Number(jlSlider.value); renderView04(); });
    }

    ["lsg-la-form", "lsg-so-form", "lsg-ct-form", "lsg-jl-form"].forEach(function (fid) {
      var f = document.getElementById(fid);
      if (f) {
        f.addEventListener("submit", function (ev) {
          ev.preventDefault();
        });
      }
    });
  }

  function init() {
    wireTabs();
    wireControls();
    wireExports();
    renderCliDeck("la-cli-deck", "link-anchor-canonical-docs-lab", "la-status");
    renderCliDeck("so-cli-deck", "social-card-og-inventory-lab", "so-status");
    renderCliDeck("ct-cli-deck", "css-tier2-weight-budget-lab", "ct-status");
    renderCliDeck("jl-cli-deck", "jsonld-two-tier-readiness-lab", "jl-status");
    renderView01();
    renderView02();
    renderView03();
    renderView04();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
