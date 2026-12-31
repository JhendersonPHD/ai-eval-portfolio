/* landmark-font-og-print-anchor-governance-lab.js -- PF-61 / W127-2 zero-CDN controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.LANDMARK_FONT_OG_PRINT_ANCHOR_DATA;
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
    activeTab: "landmark-roles-unique-lab",
    w202Filter: "all",
    w202Search: "",
    w202MinLandmarks: 10,
    w203Filter: "all",
    w203Search: "",
    w203SubsetBStart: 128,
    w204Filter: "all",
    w204Search: "",
    w204AdoptCount: 0,
    w340Filter: "all",
    w340Search: "",
    w340FixCount: 0,
    w341Filter: "all",
    w341Search: "",
    w341TargetPct: 25
  };

  var exportRows = {
    "landmark-roles-unique-lab": [],
    "font-preload-parity-lab": [],
    "og-asset-parity-lab": [],
    "print-css-coverage-lab": [],
    "heading-anchor-space-lab": []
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

  function fmtHexCp(n) {
    var h = Number(n).toString(16).toUpperCase();
    while (h.length < 4) {
      h = "0" + h;
    }
    return "U+" + h;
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
    var card = el("div", "lfp-kpi");
    card.appendChild(el("span", "lfp-kpi-val" + (toneClass ? " " + toneClass : ""), value));
    card.appendChild(el("span", "lfp-kpi-label", label));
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
      var card = el("article", "lfp-cli-card");
      var top = el("div", "lfp-cli-top");
      top.appendChild(el("span", "lfp-cli-name", cli.dir + "/" + cli.name));
      top.appendChild(el("span", "lfp-cli-size", cli.wave + " \u00b7 " + cli.lines + "L / " + cli.bytes.toLocaleString() + "B"));
      card.appendChild(top);
      card.appendChild(el("span", "lfp-cli-prov", cli.provenance));
      card.appendChild(el("p", "lfp-cli-role", cli.role));
      card.appendChild(el("pre", "lfp-cli-cmd", cli.cmd));
      var btn = el("button", "lfp-copy-btn", "Copy CLI");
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
        td.className = "lfp-mono";
        td.textContent = String(val);
      } else {
        td.textContent = String(val);
      }
      tr.appendChild(td);
    });
    tbody.appendChild(tr);
  }

  /* =========================================================================
     VIEW 01: ARIA Landmark-Role Uniqueness (W202)
     ========================================================================= */
  function renderW202View() {
    var W = DATA.w202;
    var minLm = state.w202MinLandmarks;
    var above = W.repeat_pages.filter(function (p) {
      return p.landmarks >= minLm;
    });

    var outEl = document.getElementById("w202-min-val");
    if (outEl) {
      outEl.textContent = "min=" + minLm + " (" + above.length + "/20 top pages \u2265 " + minLm + ")";
    }
    var badge = document.getElementById("w202-status-badge");
    if (badge) {
      badge.textContent = "MIN LANDMARKS \u2265 " + minLm + ": " + above.length + "/20 TOP PAGES";
      badge.className = "lfp-badge " + (above.length >= 10 ? "lfp-badge-cy" : "lfp-badge-pu");
    }

    var kpiHost = document.getElementById("w202-kpis");
    clearNode(kpiHost);
    kpiHost.appendChild(makeKpi("678 Judged", "873 total (195 generic, 0 exempt)", "lfp-kpi-val-ok"));
    kpiHost.appendChild(makeKpi("0 E1 / 0 A1 / 0 A2", "Spoken collision, generic & dangling clean", "lfp-kpi-val-ok"));
    kpiHost.appendChild(makeKpi("40 Repeat Pages", above.length + " top pages at \u2265 " + minLm + " landmarks", "lfp-kpi-val-cy"));
    kpiHost.appendChild(makeKpi("1 L7 / 0 U1", "Censused shadows (W268 L7 & W145 U1)", "lfp-kpi-val-pu"));

    // SVG 01: HTML-AAM Role Distribution
    var s1 = document.getElementById("w202-roles-svg");
    clearNode(s1);
    var w = 560;
    var h = 290;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-lfp-w202-roles",
      "W202 HTML-AAM landmark role distribution across 678 judged landmarks",
      "Horizontal bar chart comparing counts for all 8 HTML-AAM landmark roles across 141 scanned HTML pages, led by region (213) and navigation (151)."
    );
    var lx = 128;
    var rx = 496;
    var maxRole = 220;
    W.role_counts.forEach(function (item, idx) {
      var y = 20 + idx * 30;
      var bw = item.count > 0 ? Math.max(6, Math.round((item.count / maxRole) * (rx - lx))) : 3;
      var col = item.role === "region" ? COLORS.em : (item.role === "navigation" ? COLORS.cy : (item.count > 0 ? COLORS.pu : COLORS.grid));
      svg.appendChild(svgEl("text", { x: lx - 8, y: y + 14, fill: COLORS.fg2, "font-size": 10.5, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, item.role));
      svg.appendChild(svgEl("rect", { x: lx, y: y + 2, width: rx - lx, height: 16, fill: COLORS.panel2, rx: 3 }));
      svg.appendChild(svgEl("rect", { x: lx, y: y + 2, width: bw, height: 16, fill: col, rx: 3 }));
      svg.appendChild(svgEl("text", { x: lx + bw + 8, y: y + 14, fill: item.count > 0 ? COLORS.fg : COLORS.fg3, "font-size": 10, "font-family": "ui-monospace, monospace" }, String(item.count)));
    });
    svg.appendChild(svgEl("text", { x: 18, y: h - 10, fill: COLORS.fg3, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "141 files scanned (143 live) \u00b7 195 unnamed section/form elements stay generic"));
    s1.appendChild(svg);

    // SVG 02: Top 10 Repeated-Role Pages Stacked Density
    var s2 = document.getElementById("w202-pages-svg");
    clearNode(s2);
    var svg2 = makeSvgRoot(
      w,
      h,
      "svg-lfp-w202-pages",
      "Top repeated-role pages ranked by judged landmark density",
      "Stacked horizontal bar chart of the 10 highest-density repeated-role pages split by region, navigation, and other landmarks against the active cutoff line."
    );
    var lx2 = 216;
    var rx2 = 504;
    var maxLm = 16;
    var top10 = W.repeat_pages.slice(0, 10);
    var cutX = lx2 + Math.round((minLm / maxLm) * (rx2 - lx2));
    top10.forEach(function (pg, idx) {
      var y = 18 + idx * 24;
      var other = Math.max(0, pg.landmarks - pg.region - pg.nav);
      var wReg = Math.round((pg.region / maxLm) * (rx2 - lx2));
      var wNav = Math.round((pg.nav / maxLm) * (rx2 - lx2));
      var wOth = Math.round((other / maxLm) * (rx2 - lx2));
      var hi = pg.landmarks >= minLm;
      svg2.appendChild(svgEl("text", { x: lx2 - 8, y: y + 13, fill: hi ? COLORS.fg : COLORS.fg3, "font-size": 9.5, "font-weight": hi ? "700" : "400", "text-anchor": "end", "font-family": "ui-monospace, monospace" }, shortLabel(pg.page, 28)));
      svg2.appendChild(svgEl("rect", { x: lx2, y: y + 2, width: rx2 - lx2, height: 14, fill: COLORS.panel2, rx: 3 }));
      if (wReg > 0) {
        svg2.appendChild(svgEl("rect", { x: lx2, y: y + 2, width: wReg, height: 14, fill: COLORS.em, opacity: hi ? "0.95" : "0.4", rx: 2 }));
      }
      if (wNav > 0) {
        svg2.appendChild(svgEl("rect", { x: lx2 + wReg, y: y + 2, width: wNav, height: 14, fill: COLORS.cy, opacity: hi ? "0.95" : "0.4", rx: 2 }));
      }
      if (wOth > 0) {
        svg2.appendChild(svgEl("rect", { x: lx2 + wReg + wNav, y: y + 2, width: wOth, height: 14, fill: COLORS.pu, opacity: hi ? "0.95" : "0.4", rx: 2 }));
      }
      svg2.appendChild(svgEl("text", { x: lx2 + wReg + wNav + wOth + 6, y: y + 13, fill: hi ? COLORS.fg : COLORS.fg3, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, String(pg.landmarks)));
    });
    svg2.appendChild(svgEl("line", { x1: cutX, y1: 12, x2: cutX, y2: 258, stroke: COLORS.am, "stroke-width": 1.6, "stroke-dasharray": "4 3" }));
    svg2.appendChild(svgEl("rect", { x: 18, y: 266, width: 10, height: 10, fill: COLORS.em, rx: 2 }));
    svg2.appendChild(svgEl("text", { x: 32, y: 275, fill: COLORS.fg2, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "region"));
    svg2.appendChild(svgEl("rect", { x: 86, y: 266, width: 10, height: 10, fill: COLORS.cy, rx: 2 }));
    svg2.appendChild(svgEl("text", { x: 100, y: 275, fill: COLORS.fg2, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "navigation"));
    svg2.appendChild(svgEl("rect", { x: 178, y: 266, width: 10, height: 10, fill: COLORS.pu, rx: 2 }));
    svg2.appendChild(svgEl("text", { x: 192, y: 275, fill: COLORS.fg2, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "other"));
    svg2.appendChild(svgEl("text", { x: 540, y: 275, fill: COLORS.am, "font-size": 9.5, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, "Cutoff \u2265 " + minLm + " (" + above.length + " pages)"));
    s2.appendChild(svg2);

    // Table rows
    var allRows = [];
    W.repeat_pages.forEach(function (p) {
      allRows.push({
        group: "pages",
        provenance: "W202 Report",
        name: p.page,
        verdict: p.landmarks >= minLm ? "clean (high density)" : "clean (0 E1/A1/A2)",
        metric: p.landmarks + " lm \u00b7 " + p.repeats,
        detail: "Repeated landmark roles verified unique after spoken normalization (0 E1, 0 A1, 0 A2)."
      });
    });
    W.role_counts.forEach(function (r) {
      allRows.push({
        group: "roles",
        provenance: "HTML-AAM Role",
        name: "role=\"" + r.role + "\"",
        verdict: r.count > 0 ? "active role" : "zero instances",
        metric: r.count + " judged",
        detail: r.scope + " \u2014 " + r.note
      });
    });
    W.laws.forEach(function (l) {
      allRows.push({
        group: "laws",
        provenance: "W202 Law",
        name: l.code + " " + l.name,
        verdict: l.kind + " (" + l.report_count + " report)",
        metric: l.code,
        detail: l.rule
      });
    });
    W.synthetic_probes.forEach(function (pr) {
      allRows.push({
        group: "probes",
        provenance: pr.code === "PF-61" ? "PF-61 Dogfood" : "Synthetic Probe",
        name: pr.code + " " + pr.name,
        verdict: pr.code === "PF-61" ? "pass (dogfood)" : "contract probe",
        metric: pr.code,
        detail: pr.detail
      });
    });

    var filtered = allRows.filter(function (r) {
      if (state.w202Filter !== "all" && r.group !== state.w202Filter) {
        return false;
      }
      return matchesQuery([r.provenance, r.name, r.verdict, r.metric, r.detail], state.w202Search);
    });
    exportRows["landmark-roles-unique-lab"] = filtered;

    var tbody = document.getElementById("w202-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "lfp-empty", "No W202 landmark rows match the active filter and search query.");
      td.setAttribute("colspan", "5");
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    filtered.forEach(function (r) {
      var tone = r.verdict.indexOf("clean") !== -1 || r.verdict.indexOf("pass") !== -1 || r.verdict.indexOf("(0 ") !== -1 ? "lfp-tone-ok" :
        (r.verdict.indexOf("probe") !== -1 ? "lfp-tone-info" : "lfp-tone-warn");
      appendTableRow(tbody, [r.provenance, r.name, r.verdict, r.metric, r.detail], 2, tone);
    });
  }

  /* =========================================================================
     VIEW 02: @font-face & Font-Preload Parity (W203)
     ========================================================================= */
  function renderW203View() {
    var F = DATA.w203;
    var bStart = state.w203SubsetBStart;
    var aLo = 0;
    var aHi = 255; // U+00FF
    var bLo = bStart;
    var bHi = Math.min(511, bStart + 191);
    var ovLo = Math.max(aLo, bLo);
    var ovHi = Math.min(aHi, bHi);
    var hasOverlap = ovLo <= ovHi;
    var ovCount = hasOverlap ? (ovHi - ovLo + 1) : 0;

    var outEl = document.getElementById("w203-unicode-val");
    if (outEl) {
      outEl.textContent = hasOverlap
        ? fmtHexCp(bLo) + " (A1 OVERLAP: " + fmtHexCp(ovLo) + "-" + fmtHexCp(ovHi) + ")"
        : fmtHexCp(bLo) + " (DISJOINT: 0 overlap, clean)";
    }
    var badge = document.getElementById("w203-status-badge");
    if (badge) {
      badge.textContent = hasOverlap
        ? "PROBE " + fmtHexCp(bLo) + ": A1 OVERLAP (" + ovCount + " CODEPOINTS)"
        : "PROBE " + fmtHexCp(bLo) + ": DISJOINT SUBSETS (CLEAN)";
      badge.className = "lfp-badge " + (hasOverlap ? "lfp-badge-warn" : "lfp-badge-ok");
    }

    var kpiHost = document.getElementById("w203-kpis");
    clearNode(kpiHost);
    kpiHost.appendChild(makeKpi("0 @font-face", "78 CSS + 141 HTML scanned (80/143 live)", "lfp-kpi-val-ok"));
    kpiHost.appendChild(makeKpi("0 Preloads", "0 W266 F1 orphans \u00b7 0 external CDNs", "lfp-kpi-val-ok"));
    kpiHost.appendChild(makeKpi("0 KB Webfonts", "100% system font stack (0 FOIT/FOUT)", "lfp-kpi-val-cy"));
    kpiHost.appendChild(makeKpi(hasOverlap ? "A1 Overlap" : "Disjoint", "Probe: " + ovCount + " shared codepoints", hasOverlap ? "lfp-kpi-val-am" : "lfp-kpi-val-ok"));

    // SVG 03: Unicode-Range Subset Overlap Simulator
    var s1 = document.getElementById("w203-unicode-svg");
    clearNode(s1);
    var w = 560;
    var h = 290;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-lfp-w203-unicode",
      "Synthetic unicode-range subset overlap simulator for W203 A1",
      "Number-line chart over U+0000 to U+01FF showing Latin Subset A (U+0000-00FF), interactive Subset B, and any intersecting codepoint span that triggers W203 A1 cascade shadowing."
    );
    var x0 = 54;
    var x1 = 524;
    var maxCp = 512;
    function mapX(cp) {
      return x0 + Math.round((cp / maxCp) * (x1 - x0));
    }

    // Axis ticks
    [0, 128, 256, 384, 511].forEach(function (cp) {
      var xx = mapX(cp);
      svg.appendChild(svgEl("line", { x1: xx, y1: 38, x2: xx, y2: 224, stroke: COLORS.grid, "stroke-width": 1 }));
      svg.appendChild(svgEl("text", { x: xx, y: 242, fill: COLORS.fg3, "font-size": 9.5, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, fmtHexCp(cp)));
    });

    // Subset A bar (U+0000 - U+00FF)
    svg.appendChild(svgEl("text", { x: x0, y: 54, fill: COLORS.cy, "font-size": 10.5, "font-weight": "700", "font-family": "ui-monospace, monospace" }, "Face 1 (Latin Subset A): U+0000-00FF"));
    svg.appendChild(svgEl("rect", { x: mapX(aLo), y: 62, width: mapX(aHi) - mapX(aLo), height: 28, fill: COLORS.cy, opacity: "0.78", rx: 5 }));

    // Subset B bar
    svg.appendChild(svgEl("text", { x: x0, y: 118, fill: COLORS.pu, "font-size": 10.5, "font-weight": "700", "font-family": "ui-monospace, monospace" }, "Face 2 (Subset B): " + fmtHexCp(bLo) + "-" + fmtHexCp(bHi)));
    svg.appendChild(svgEl("rect", { x: mapX(bLo), y: 126, width: Math.max(12, mapX(bHi) - mapX(bLo)), height: 28, fill: COLORS.pu, opacity: "0.82", rx: 5 }));

    // Overlap zone
    svg.appendChild(svgEl("text", { x: x0, y: 182, fill: hasOverlap ? COLORS.am : COLORS.em, "font-size": 10.5, "font-weight": "700", "font-family": "ui-monospace, monospace" }, hasOverlap ? "W203 A1 Intersection (Face 2 shadows Face 1): " + fmtHexCp(ovLo) + "-" + fmtHexCp(ovHi) + " (" + ovCount + " cps)" : "W203 A1 Verdict: CLEAN DISJOINT SUBSETS (0 shared codepoints)"));
    if (hasOverlap) {
      svg.appendChild(svgEl("rect", { x: mapX(ovLo), y: 190, width: Math.max(8, mapX(ovHi) - mapX(ovLo)), height: 24, fill: COLORS.rd, rx: 4 }));
    } else {
      svg.appendChild(svgEl("rect", { x: x0, y: 190, width: x1 - x0, height: 24, fill: COLORS.em, opacity: "0.22", stroke: COLORS.em, rx: 4 }));
      svg.appendChild(svgEl("text", { x: (x0 + x1) / 2, y: 206, fill: COLORS.em, "font-size": 10, "font-weight": "700", "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, "PASS: No overlapping unicode-range codepoints"));
    }
    svg.appendChild(svgEl("text", { x: x0, y: h - 10, fill: COLORS.fg3, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "Synthetic contract probe \u00b7 live site/ carries 0 @font-face rules (rc=0)"));
    s1.appendChild(svg);

    // SVG 04: Six-Law Matrix & Corpus Coverage
    var s2 = document.getElementById("w203-laws-svg");
    clearNode(s2);
    var svg2 = makeSvgRoot(
      w,
      h,
      "svg-lfp-w203-laws",
      "W203 six-law parity matrix and zero-webfont corpus census",
      "Status chart showing 0 hits across E1, E2, F1, F2, A1, and A2 laws alongside the 78 CSS and 141 HTML files verified clean."
    );
    var l2 = 196;
    var r2 = 508;
    F.laws.forEach(function (law, idx) {
      var y = 18 + idx * 32;
      var col = COLORS.em;
      svg2.appendChild(svgEl("text", { x: l2 - 8, y: y + 14, fill: COLORS.fg2, "font-size": 9.8, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, law.code + " " + shortLabel(law.name, 18)));
      svg2.appendChild(svgEl("rect", { x: l2, y: y + 1, width: r2 - l2, height: 18, fill: COLORS.panel2, rx: 4 }));
      svg2.appendChild(svgEl("rect", { x: l2, y: y + 1, width: 10, height: 18, fill: col, rx: 4 }));
      svg2.appendChild(svgEl("text", { x: l2 + 18, y: y + 14, fill: col, "font-size": 9.8, "font-weight": "700", "font-family": "ui-monospace, monospace" }, "0 (" + law.kind + " \u00b7 " + shortLabel(law.owner, 22) + ")"));
    });

    // Bottom zero-webfont bar
    svg2.appendChild(svgEl("rect", { x: 24, y: 220, width: 512, height: 32, fill: COLORS.panel2, stroke: COLORS.em, "stroke-width": 1.2, rx: 6 }));
    svg2.appendChild(svgEl("text", { x: 280, y: 240, fill: COLORS.em, "font-size": 10.5, "font-weight": "700", "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, "219 SCANNED FILES (78 CSS + 141 HTML) \u00b7 0 @font-face \u00b7 0 PRELOADS (RC=0)"));
    svg2.appendChild(svgEl("text", { x: 24, y: h - 10, fill: COLORS.fg3, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "Live site/ currently scans 80 CSS + 143 HTML = 223 files with 0 font debt"));
    s2.appendChild(svg2);

    // Table rows
    var allRows = [];
    F.laws.forEach(function (l) {
      allRows.push({
        group: "laws",
        provenance: "W203 Law",
        name: l.code + " " + l.name,
        verdict: l.kind + " (0 report)",
        metric: l.owner,
        detail: l.rule
      });
    });
    F.corpus_surfaces.forEach(function (sf) {
      allRows.push({
        group: "surfaces",
        provenance: "W203 Report",
        name: sf.surface,
        verdict: "clean (0 faces)",
        metric: sf.count + " report / " + sf.live + " live",
        detail: sf.verdict
      });
    });
    F.synthetic_probes.forEach(function (pr) {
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
      if (state.w203Filter !== "all" && r.group !== state.w203Filter) {
        return false;
      }
      return matchesQuery([r.provenance, r.name, r.verdict, r.metric, r.detail], state.w203Search);
    });
    exportRows["font-preload-parity-lab"] = filtered;

    var tbody = document.getElementById("w203-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "lfp-empty", "No W203 font-parity rows match the active filter and search query.");
      td.setAttribute("colspan", "5");
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    filtered.forEach(function (r) {
      var tone = r.verdict.indexOf("clean") !== -1 || r.verdict.indexOf("(0 ") !== -1 ? "lfp-tone-ok" : "lfp-tone-info";
      appendTableRow(tbody, [r.provenance, r.name, r.verdict, r.metric, r.detail], 2, tone);
    });
  }

  /* =========================================================================
     VIEW 03: Per-Asset og:image Declaration Parity (W204)
     ========================================================================= */
  function renderW204View() {
    var O = DATA.w204;
    var adopt = state.w204AdoptCount;
    var isSplit = adopt > 0 && adopt < 36;
    var simA1 = isSplit ? 1 : 0;
    var simA2 = isSplit ? 1 : 0;

    var outEl = document.getElementById("w204-adopt-val");
    if (outEl) {
      outEl.textContent = adopt === 0
        ? "0/36 pages typed (clean: uniform none)"
        : (adopt === 36
          ? "36/36 pages typed (clean: full parity)"
          : adopt + "/36 pages typed (A1+A2 SPLIT!)");
    }
    var badge = document.getElementById("w204-status-badge");
    if (badge) {
      badge.textContent = isSplit
        ? "REEL-POSTER " + adopt + "/36 TYPED: A1/A2 SPLIT ADVISORY"
        : "REEL-POSTER " + adopt + "/36 TYPED: CLEAN (0 SPLIT)";
      badge.className = "lfp-badge " + (isSplit ? "lfp-badge-warn" : "lfp-badge-ok");
    }

    var kpiHost = document.getElementById("w204-kpis");
    clearNode(kpiHost);
    kpiHost.appendChild(makeKpi("142 -> 97 Assets", "142 og:image instances, 9 reused (\u22652p)", "lfp-kpi-val-cy"));
    kpiHost.appendChild(makeKpi("70 / 70 Sniffed", "100% magic-byte MIME parity (0 E1)", "lfp-kpi-val-ok"));
    kpiHost.appendChild(makeKpi("0 Ext / 0 Missing", "97/97 decoded dims \u00b7 0 E2 conflicts", "lfp-kpi-val-ok"));
    kpiHost.appendChild(makeKpi(simA1 + " A1 / " + simA2 + " A2", "Simulated split on reel-poster (" + adopt + "/36)", isSplit ? "lfp-kpi-val-am" : "lfp-kpi-val-ok"));

    // SVG 05: All 9 Reused Assets Bar Chart
    var s1 = document.getElementById("w204-reused-svg");
    clearNode(s1);
    var w = 560;
    var h = 290;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-lfp-w204-reused",
      "All 9 reused og:image assets ranked by referencing pages",
      "Horizontal bar chart of all 9 local og:image assets referenced by two or more pages, including interactive partial-adoption split simulation on media/reel-poster.webp."
    );
    var lx = 236;
    var rx = 500;
    var maxPages = 36;
    O.reused_assets.forEach(function (item, idx) {
      var y = 18 + idx * 27;
      var shortName = item.asset.replace("media/videos/", "videos/").replace("media/", "");
      var bw = Math.max(10, Math.round((item.pages / maxPages) * (rx - lx)));
      svg.appendChild(svgEl("text", { x: lx - 8, y: y + 13, fill: COLORS.fg2, "font-size": 9.2, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, shortLabel(shortName, 31)));
      svg.appendChild(svgEl("rect", { x: lx, y: y + 2, width: rx - lx, height: 15, fill: COLORS.panel2, rx: 3 }));
      if (idx === 0) {
        var typedW = Math.round((adopt / 36) * bw);
        svg.appendChild(svgEl("rect", { x: lx, y: y + 2, width: bw, height: 15, fill: isSplit ? COLORS.am : (adopt === 36 ? COLORS.em : COLORS.cy), opacity: isSplit ? "0.45" : "0.9", rx: 3 }));
        if (typedW > 0) {
          svg.appendChild(svgEl("rect", { x: lx, y: y + 2, width: typedW, height: 15, fill: isSplit ? COLORS.am : COLORS.em, rx: 3 }));
        }
        svg.appendChild(svgEl("text", { x: lx + bw + 6, y: y + 13, fill: isSplit ? COLORS.am : COLORS.fg, "font-size": 9.2, "font-family": "ui-monospace, monospace" }, isSplit ? adopt + "/36 A1+A2" : item.pages + "p"));
      } else {
        svg.appendChild(svgEl("rect", { x: lx, y: y + 2, width: bw, height: 15, fill: COLORS.pu, rx: 3 }));
        svg.appendChild(svgEl("text", { x: lx + bw + 6, y: y + 13, fill: COLORS.fg, "font-size": 9.2, "font-family": "ui-monospace, monospace" }, item.pages + "p"));
      }
    });
    svg.appendChild(svgEl("text", { x: 18, y: h - 10, fill: COLORS.fg3, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "All 9 reused assets are local .webp \u00b7 uniform declarations hold 0 E2 / 0 A1-A2"));
    s1.appendChild(svg);

    // SVG 06: Corpus Asset Coverage & Four-Law Gate
    var s2 = document.getElementById("w204-coverage-svg");
    clearNode(s2);
    var svg2 = makeSvgRoot(
      w,
      h,
      "svg-lfp-w204-coverage",
      "W204 four-law gate and corpus og:image hint declaration coverage",
      "Visualizes W204 E1, E2, A1, and A2 counts under the active shared-asset simulation alongside the 70 typed vs 72 untyped og:image instance split."
    );
    var lawRows = [
      { code: "E1 declared_type_mismatch", val: 0, kind: "error", col: COLORS.em },
      { code: "E2 shared_asset_conflict", val: 0, kind: "error", col: COLORS.em },
      { code: "A1 shared_asset_hint_split", val: simA1, kind: "advisory", col: simA1 > 0 ? COLORS.am : COLORS.em },
      { code: "A2 shared_asset_type_split", val: simA2, kind: "advisory", col: simA2 > 0 ? COLORS.am : COLORS.em }
    ];
    var l2 = 204;
    var r2 = 508;
    lawRows.forEach(function (lr, idx) {
      var y = 22 + idx * 36;
      var bw = lr.val > 0 ? 110 : 10;
      svg2.appendChild(svgEl("text", { x: l2 - 8, y: y + 15, fill: COLORS.fg2, "font-size": 9.8, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, lr.code));
      svg2.appendChild(svgEl("rect", { x: l2, y: y + 1, width: r2 - l2, height: 20, fill: COLORS.panel2, rx: 4 }));
      svg2.appendChild(svgEl("rect", { x: l2, y: y + 1, width: bw, height: 20, fill: lr.col, rx: 4 }));
      svg2.appendChild(svgEl("text", { x: l2 + bw + 8, y: y + 15, fill: lr.col, "font-size": 10, "font-weight": "700", "font-family": "ui-monospace, monospace" }, lr.val + " (" + lr.kind + ")"));
    });

    // Bottom instance coverage bar
    var typedTotal = 70 + adopt;
    var pctTyped = ((typedTotal / 142) * 100).toFixed(1);
    svg2.appendChild(svgEl("text", { x: 24, y: 194, fill: COLORS.fg2, "font-size": 10, "font-family": "ui-monospace, monospace" }, "Instances with explicit og:image:type + w/h pair: " + typedTotal + " / 142 (" + pctTyped + "%)"));
    svg2.appendChild(svgEl("rect", { x: 24, y: 204, width: 512, height: 24, fill: COLORS.panel2, stroke: COLORS.grid, rx: 6 }));
    svg2.appendChild(svgEl("rect", { x: 24, y: 204, width: Math.round((typedTotal / 142) * 512), height: 24, fill: isSplit ? COLORS.am : COLORS.em, rx: 6 }));
    svg2.appendChild(svgEl("text", { x: 280, y: 220, fill: COLORS.bg, "font-size": 10.2, "font-weight": "700", "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, isSplit ? "SPLIT ADVISORY ACTIVE (" + adopt + "/36 ON REEL-POSTER)" : "CLEAN PARITY (" + typedTotal + "/142 MAGIC-VERIFIED)"));
    svg2.appendChild(svgEl("text", { x: 24, y: h - 14, fill: COLORS.fg3, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "Paired with W101 (1200x630 PNG clean_strict) & W343 (0 M1-M4 findings)"));
    s2.appendChild(svg2);

    // Table rows
    var allRows = [];
    O.reused_assets.forEach(function (a, idx) {
      var st = (idx === 0 && isSplit) ? "simulated A1+A2 split" : "clean parity (0 E2/A1/A2)";
      var met = idx === 0 && adopt > 0 ? (adopt + "/36 typed \u00b7 " + a.mime) : (a.pages + " pages \u00b7 " + a.mime);
      allRows.push({
        group: "reused",
        provenance: "W204 Report",
        name: a.asset,
        verdict: st,
        metric: met,
        detail: a.note
      });
    });
    O.laws.forEach(function (l) {
      allRows.push({
        group: "laws",
        provenance: "W204 Law",
        name: l.code + " " + l.name,
        verdict: l.kind + " (" + l.report_count + " report)",
        metric: l.code,
        detail: l.rule
      });
    });
    O.synthetic_probes.forEach(function (pr) {
      allRows.push({
        group: "probes",
        provenance: pr.code === "PF-61" ? "PF-61 Dogfood" : "Synthetic Probe",
        name: pr.code + " " + pr.name,
        verdict: pr.code === "PF-61" ? "pass (dogfood)" : "contract probe",
        metric: pr.code,
        detail: pr.detail
      });
    });

    var filtered = allRows.filter(function (r) {
      if (state.w204Filter !== "all" && r.group !== state.w204Filter) {
        return false;
      }
      return matchesQuery([r.provenance, r.name, r.verdict, r.metric, r.detail], state.w204Search);
    });
    exportRows["og-asset-parity-lab"] = filtered;

    var tbody = document.getElementById("w204-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "lfp-empty", "No W204 OG-asset rows match the active filter and search query.");
      td.setAttribute("colspan", "5");
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    filtered.forEach(function (r) {
      var tone = r.verdict.indexOf("split") !== -1 ? "lfp-tone-warn" :
        (r.verdict.indexOf("clean") !== -1 || r.verdict.indexOf("pass") !== -1 || r.verdict.indexOf("(0 ") !== -1 ? "lfp-tone-ok" : "lfp-tone-info");
      appendTableRow(tbody, [r.provenance, r.name, r.verdict, r.metric, r.detail], 2, tone);
    });
  }

  /* =========================================================================
     VIEW 04: Print-CSS Coverage Ledger (W340)
     ========================================================================= */
  function renderW340View() {
    var P = DATA.w340;
    var fixN = state.w340FixCount;
    var totalPages = P.live_meta.html_pages;
    var remP1 = Math.max(0, P.live_meta.pages_uncovered - fixN);
    var covered = totalPages - remP1;
    var pct = ((covered / totalPages) * 100).toFixed(1);
    var simRc = remP1 === 0 ? 0 : 1;

    var outEl = document.getElementById("w340-fix-val");
    if (outEl) {
      outEl.textContent = fixN + "/3 fixed (" + covered + "/" + totalPages + " = " + pct + "%, rc=" + simRc + ")";
    }
    var badge = document.getElementById("w340-status-badge");
    if (badge) {
      badge.textContent = "SIM FIX " + fixN + "/3: " + remP1 + " P1 OPEN (" + pct + "%, RC=" + simRc + ")";
      badge.className = "lfp-badge " + (remP1 === 0 ? "lfp-badge-ok" : "lfp-badge-pu");
    }

    var kpiHost = document.getElementById("w340-kpis");
    clearNode(kpiHost);
    kpiHost.appendChild(makeKpi(covered + " / " + totalPages + " (" + pct + "%)", "Print-covered HTML pages (rc=" + simRc + ")", remP1 === 0 ? "lfp-kpi-val-ok" : "lfp-kpi-val-cy"));
    kpiHost.appendChild(makeKpi(remP1 + " P1 / 0 P2", "Uncovered pages / dead media routes", remP1 === 0 ? "lfp-kpi-val-ok" : "lfp-kpi-val-rd"));
    kpiHost.appendChild(makeKpi("79 / 80 CSS", "Print-carrying sheets (0 A1 orphans)", "lfp-kpi-val-ok"));
    kpiHost.appendChild(makeKpi("101 A4 / 0 A1-A3", "Shared-sheet-only blast radius census", "lfp-kpi-val-am"));

    // SVG 07: Coverage Modes + Remediation Gauge
    var s1 = document.getElementById("w340-status-svg");
    clearNode(s1);
    var w = 560;
    var h = 290;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-lfp-w340-status",
      "W340 print-CSS coverage modes across 143 HTML pages",
      "Horizontal bar chart comparing sheet-only (101), inline plus sheet (21), inline-only (18), P1 uncovered (3 minus simulated fixes), and P2 dead-route (0) pages."
    );
    var modeRows = [
      { label: "covered_sheet (A4)", count: 101 + fixN, col: COLORS.cy },
      { label: "covered_inline_and_sheet", count: 21, col: COLORS.em },
      { label: "covered_inline", count: 18, col: COLORS.pu },
      { label: "P1 uncovered", count: remP1, col: remP1 > 0 ? COLORS.rd : COLORS.em },
      { label: "P2 dead_routes_only", count: 0, col: COLORS.em }
    ];
    var lx = 192;
    var rx = 498;
    modeRows.forEach(function (mr, idx) {
      var y = 20 + idx * 34;
      var bw = mr.count > 0 ? Math.max(8, Math.round((mr.count / 110) * (rx - lx))) : 6;
      svg.appendChild(svgEl("text", { x: lx - 8, y: y + 14, fill: COLORS.fg2, "font-size": 9.8, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, mr.label));
      svg.appendChild(svgEl("rect", { x: lx, y: y + 2, width: rx - lx, height: 18, fill: COLORS.panel2, rx: 4 }));
      svg.appendChild(svgEl("rect", { x: lx, y: y + 2, width: bw, height: 18, fill: mr.col, rx: 4 }));
      svg.appendChild(svgEl("text", { x: lx + bw + 8, y: y + 15, fill: mr.col, "font-size": 10, "font-weight": "700", "font-family": "ui-monospace, monospace" }, String(mr.count)));
    });

    // Coverage progress gauge
    svg.appendChild(svgEl("text", { x: 24, y: 206, fill: COLORS.fg2, "font-size": 10, "font-family": "ui-monospace, monospace" }, "Site-wide @media print reachability: " + covered + " / " + totalPages + " pages (" + pct + "%)"));
    svg.appendChild(svgEl("rect", { x: 24, y: 216, width: 512, height: 24, fill: COLORS.panel2, stroke: COLORS.grid, rx: 6 }));
    svg.appendChild(svgEl("rect", { x: 24, y: 216, width: Math.round((covered / totalPages) * 512), height: 24, fill: remP1 === 0 ? COLORS.em : COLORS.cy, rx: 6 }));
    svg.appendChild(svgEl("text", { x: 280, y: 232, fill: COLORS.bg, "font-size": 10.5, "font-weight": "700", "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, remP1 === 0 ? "100.0% COVERED (W340 RC=0)" : pct + "% COVERED (" + remP1 + " P1 OPEN)"));
    svg.appendChild(svgEl("text", { x: 24, y: h - 12, fill: COLORS.fg3, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "Zero P2 media=\"screen\" dead print routes \u00b7 zero A3 missing stylesheet links"));
    s1.appendChild(svg);

    // SVG 08: Print Stylesheet Blast Radius
    var s2 = document.getElementById("w340-sheets-svg");
    clearNode(s2);
    var svg2 = makeSvgRoot(
      w,
      h,
      "svg-lfp-w340-sheets",
      "Top print-carrying CSS stylesheets ranked by linked pages blast radius",
      "Horizontal bar chart comparing how many HTML pages link each shared print stylesheet, led by style.css (64 pages) and site-search.css (58 pages)."
    );
    var sheetBars = [
      { name: "style.css (35 blk)", pages: 64, col: COLORS.am },
      { name: "site-search.css (4 blk)", pages: 58, col: COLORS.cy },
      { name: "hook12.css (1 blk)", pages: 13, col: COLORS.pu },
      { name: "landing.css (34 blk)", pages: 4, col: COLORS.em },
      { name: "meta-mcp-firewall-sim", pages: 1, col: COLORS.fg3 },
      { name: "maf-gates.css (5 blk)", pages: 1, col: COLORS.fg3 },
      { name: "playground.css (5 blk)", pages: 1, col: COLORS.fg3 },
      { name: "72 lab/study sheets", pages: 72, col: COLORS.em }
    ];
    var l2 = 186;
    var r2 = 492;
    sheetBars.forEach(function (sb, idx) {
      var y = 18 + idx * 29;
      var bw = Math.max(8, Math.round((sb.pages / 75) * (r2 - l2)));
      svg2.appendChild(svgEl("text", { x: l2 - 8, y: y + 14, fill: COLORS.fg2, "font-size": 9.5, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, sb.name));
      svg2.appendChild(svgEl("rect", { x: l2, y: y + 2, width: r2 - l2, height: 15, fill: COLORS.panel2, rx: 3 }));
      svg2.appendChild(svgEl("rect", { x: l2, y: y + 2, width: bw, height: 15, fill: sb.col, rx: 3 }));
      svg2.appendChild(svgEl("text", { x: l2 + bw + 6, y: y + 14, fill: COLORS.fg, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, sb.pages + "p"));
    });
    svg2.appendChild(svgEl("text", { x: 18, y: h - 10, fill: COLORS.fg3, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "79/80 CSS files carry @media print (sole exception: hglt.css) \u00b7 0 A1 orphans"));
    s2.appendChild(svg2);

    // Table rows
    var allRows = [];
    P.uncovered_pages.forEach(function (up, idx) {
      var fixedHere = idx < fixN;
      allRows.push({
        group: "uncovered",
        provenance: "W340 Live",
        name: up.page,
        verdict: fixedHere ? "simulated pass (fixed)" : "P1 uncovered (rc=1)",
        metric: fixedHere ? "covered" : "0 print blocks",
        detail: up.detail
      });
    });
    P.top_sheets.forEach(function (sh) {
      allRows.push({
        group: "sheets",
        provenance: "W340 Sheet",
        name: sh.sheet,
        verdict: sh.print_blocks > 0 ? "print-carrying" : "non-print CSS",
        metric: sh.linked_by + "p \u00b7 " + sh.print_blocks + " blk",
        detail: sh.role
      });
    });
    P.laws.forEach(function (l) {
      allRows.push({
        group: "laws",
        provenance: "W340 Law",
        name: l.code + " " + l.name,
        verdict: l.kind + " (" + l.live_count + " live)",
        metric: l.code,
        detail: l.rule
      });
    });
    P.synthetic_probes.forEach(function (pr) {
      allRows.push({
        group: "probes",
        provenance: pr.code === "PF-61" ? "PF-61 Dogfood" : "Synthetic Probe",
        name: pr.code + " " + pr.name,
        verdict: pr.code === "PF-61" ? "pass (dogfood)" : "contract probe",
        metric: pr.code,
        detail: pr.detail
      });
    });

    var filtered = allRows.filter(function (r) {
      if (state.w340Filter !== "all" && r.group !== state.w340Filter) {
        return false;
      }
      return matchesQuery([r.provenance, r.name, r.verdict, r.metric, r.detail], state.w340Search);
    });
    exportRows["print-css-coverage-lab"] = filtered;

    var tbody = document.getElementById("w340-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "lfp-empty", "No W340 print-CSS rows match the active filter and search query.");
      td.setAttribute("colspan", "5");
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    filtered.forEach(function (r) {
      var tone = r.verdict.indexOf("P1 uncovered") !== -1 ? "lfp-tone-err" :
        (r.verdict.indexOf("pass") !== -1 || r.verdict.indexOf("print-carrying") !== -1 || r.verdict.indexOf("(0 ") !== -1 ? "lfp-tone-ok" :
          (r.verdict.indexOf("probe") !== -1 ? "lfp-tone-info" : "lfp-tone-warn"));
      appendTableRow(tbody, [r.provenance, r.name, r.verdict, r.metric, r.detail], 2, tone);
    });
  }

  /* =========================================================================
     VIEW 05: Heading Anchor-Space Collision & Coverage Explorer (W341)
     ========================================================================= */
  function renderW341View() {
    var H = DATA.w341;
    var targetPct = state.w341TargetPct;
    var totalH = H.report_meta.headings_report;
    var explicitBase = H.report_meta.explicit_ids_report;
    var targetIds = Math.ceil((targetPct / 100) * totalH);
    var deltaIds = Math.max(0, targetIds - explicitBase);

    var outEl = document.getElementById("w341-target-val");
    if (outEl) {
      outEl.textContent = targetPct + "% goal (" + targetIds + " IDs: +" + deltaIds + " to author)";
    }
    var badge = document.getElementById("w341-status-badge");
    if (badge) {
      badge.textContent = deltaIds === 0
        ? "TARGET " + targetPct + "%: BASELINE MET (115 IDs)"
        : "TARGET " + targetPct + "%: +" + deltaIds + " EXPLICIT IDS NEEDED";
      badge.className = "lfp-badge " + (deltaIds === 0 ? "lfp-badge-ok" : "lfp-badge-cy");
    }

    var kpiHost = document.getElementById("w341-kpis");
    clearNode(kpiHost);
    kpiHost.appendChild(makeKpi("1,988 Headings", "141 pages in report (143p / 2,026h live)", "lfp-kpi-val-cy"));
    kpiHost.appendChild(makeKpi("0 E1 / 0 E2 / 0 A3", "Zero authored duplicates or malformed IDs", "lfp-kpi-val-ok"));
    kpiHost.appendChild(makeKpi("6 A2 Collisions", "4 audit-sample, 1 index, 1 viewport-card", "lfp-kpi-val-am"));
    kpiHost.appendChild(makeKpi("115 IDs (5.8%)", "47/141 pages \u00b7 +" + deltaIds + " to hit " + targetPct + "%", "lfp-kpi-val-pu"));

    // SVG 09: Top 12 Heading-Dense Pages Stacked Bar
    var s1 = document.getElementById("w341-pages-svg");
    clearNode(s1);
    var w = 560;
    var h = 290;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-lfp-w341-pages",
      "Top 12 heading-dense pages split by explicit IDs and derived slugs",
      "Stacked horizontal bar chart of the 12 pages with the most headings across the 1,988-heading corpus, highlighting explicit IDs, derived slugs, and A2 latent collisions."
    );
    var lx = 204;
    var rx = 492;
    var maxH = 128;
    H.top_heading_pages.forEach(function (pg, idx) {
      var y = 14 + idx * 21;
      var wExp = pg.explicit > 0 ? Math.max(4, Math.round((pg.explicit / maxH) * (rx - lx))) : 0;
      var wDer = Math.max(4, Math.round((pg.derived / maxH) * (rx - lx)));
      svg.appendChild(svgEl("text", { x: lx - 8, y: y + 12, fill: pg.a2 > 0 ? COLORS.am : COLORS.fg2, "font-size": 9.2, "font-weight": pg.a2 > 0 ? "700" : "400", "text-anchor": "end", "font-family": "ui-monospace, monospace" }, shortLabel(pg.page, 27)));
      svg.appendChild(svgEl("rect", { x: lx, y: y + 2, width: rx - lx, height: 13, fill: COLORS.panel2, rx: 3 }));
      if (wExp > 0) {
        svg.appendChild(svgEl("rect", { x: lx, y: y + 2, width: wExp, height: 13, fill: COLORS.em, rx: 2 }));
      }
      svg.appendChild(svgEl("rect", { x: lx + wExp, y: y + 2, width: wDer, height: 13, fill: pg.a2 > 0 ? COLORS.am : COLORS.cy, opacity: "0.78", rx: 2 }));
      svg.appendChild(svgEl("text", { x: lx + wExp + wDer + 6, y: y + 12, fill: pg.a2 > 0 ? COLORS.am : COLORS.fg, "font-size": 9, "font-family": "ui-monospace, monospace" }, pg.headings + "h" + (pg.a2 > 0 ? " (" + pg.a2 + " A2)" : "")));
    });
    svg.appendChild(svgEl("rect", { x: 18, y: 270, width: 10, height: 10, fill: COLORS.em, rx: 2 }));
    svg.appendChild(svgEl("text", { x: 32, y: 279, fill: COLORS.fg2, "font-size": 9.2, "font-family": "ui-monospace, monospace" }, "explicit id"));
    svg.appendChild(svgEl("rect", { x: 112, y: 270, width: 10, height: 10, fill: COLORS.cy, rx: 2 }));
    svg.appendChild(svgEl("text", { x: 126, y: 279, fill: COLORS.fg2, "font-size": 9.2, "font-family": "ui-monospace, monospace" }, "derived slug (A1)"));
    svg.appendChild(svgEl("rect", { x: 244, y: 270, width: 10, height: 10, fill: COLORS.am, rx: 2 }));
    svg.appendChild(svgEl("text", { x: 258, y: 279, fill: COLORS.am, "font-size": 9.2, "font-family": "ui-monospace, monospace" }, "page has A2 collision"));
    s1.appendChild(svg);

    // SVG 10: W341 Five-Rule Matrix & Coverage Target Gauge
    var s2 = document.getElementById("w341-laws-svg");
    clearNode(s2);
    var svg2 = makeSvgRoot(
      w,
      h,
      "svg-lfp-w341-laws",
      "W341 five-rule counts and explicit heading-ID coverage target gauge",
      "Visualizes E1 (0), E2 (0), A1 (1,873), A2 (6), and A3 (0) counts alongside the 5.8% baseline explicit-ID coverage bar compared to the interactive goal marker."
    );
    var ruleRows = [
      { code: "E1 anchor_duplicate", val: 0, max: 10, kind: "error", col: COLORS.em },
      { code: "E2 malformed_anchor", val: 0, max: 10, kind: "error", col: COLORS.em },
      { code: "A1 unaddressable", val: 1873, max: 2000, kind: "advisory", col: COLORS.cy },
      { code: "A2 latent_collision", val: 6, max: 12, kind: "advisory", col: COLORS.am },
      { code: "A3 case_variant", val: 0, max: 10, kind: "advisory", col: COLORS.em }
    ];
    var l2 = 178;
    var r2 = 496;
    ruleRows.forEach(function (rr, idx) {
      var y = 18 + idx * 33;
      var bw = rr.val > 0 ? Math.max(12, Math.round((rr.val / rr.max) * (r2 - l2))) : 8;
      svg2.appendChild(svgEl("text", { x: l2 - 8, y: y + 14, fill: COLORS.fg2, "font-size": 9.8, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, rr.code));
      svg2.appendChild(svgEl("rect", { x: l2, y: y + 1, width: r2 - l2, height: 18, fill: COLORS.panel2, rx: 4 }));
      svg2.appendChild(svgEl("rect", { x: l2, y: y + 1, width: bw, height: 18, fill: rr.col, rx: 4 }));
      svg2.appendChild(svgEl("text", { x: l2 + bw + 8, y: y + 14, fill: rr.col, "font-size": 9.8, "font-weight": "700", "font-family": "ui-monospace, monospace" }, rr.val.toLocaleString() + " (" + rr.kind + ")"));
    });

    // Coverage target gauge
    var gx = 24;
    var gw = 512;
    var baseW = Math.round((5.8 / 100) * gw);
    var goalX = gx + Math.round((targetPct / 100) * gw);
    svg2.appendChild(svgEl("text", { x: gx, y: 204, fill: COLORS.fg2, "font-size": 9.8, "font-family": "ui-monospace, monospace" }, "Explicit-ID coverage: 5.8% baseline (115/1,988) vs " + targetPct + "% goal (" + targetIds + " IDs)"));
    svg2.appendChild(svgEl("rect", { x: gx, y: 214, width: gw, height: 24, fill: COLORS.panel2, stroke: COLORS.grid, rx: 6 }));
    svg2.appendChild(svgEl("rect", { x: gx, y: 214, width: Math.round((targetPct / 100) * gw), height: 24, fill: COLORS.pu, opacity: "0.35", rx: 6 }));
    svg2.appendChild(svgEl("rect", { x: gx, y: 214, width: baseW, height: 24, fill: COLORS.em, rx: 6 }));
    svg2.appendChild(svgEl("line", { x1: goalX, y1: 208, x2: goalX, y2: 244, stroke: COLORS.am, "stroke-width": 2 }));
    svg2.appendChild(svgEl("text", { x: 280, y: 230, fill: COLORS.fg, "font-size": 10, "font-weight": "700", "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, deltaIds === 0 ? "5.8% EXCEEDS GOAL" : "+" + deltaIds + " IDS TO REACH " + targetPct + "%"));
    svg2.appendChild(svgEl("text", { x: gx, y: h - 12, fill: COLORS.em, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "PF-61 dogfoods 100.0% explicit lowercase heading IDs (0 E1/E2/A1/A2/A3 --strict)"));
    s2.appendChild(svg2);

    // Table rows
    var allRows = [];
    H.a2_collisions.forEach(function (c) {
      allRows.push({
        group: "collisions",
        provenance: "W341 A2 Hit",
        name: c.page + " #" + c.anchor,
        verdict: "A2 latent collision (x" + c.count + ")",
        metric: "<" + c.tag + "> L" + c.lines,
        detail: "Heading text '" + c.text + "' repeats " + c.count + "x without explicit ids; add distinct ids before TOC/Deep-Dive export."
      });
    });
    H.top_heading_pages.forEach(function (p) {
      var pctPage = ((p.explicit / p.headings) * 100).toFixed(1);
      var needHere = Math.max(0, Math.ceil((targetPct / 100) * p.headings) - p.explicit);
      allRows.push({
        group: "pages",
        provenance: "W341 Report",
        name: p.page,
        verdict: p.a2 > 0 ? ("A2 (" + p.a2 + ") \u00b7 " + pctPage + "% IDs") : (pctPage + "% explicit IDs"),
        metric: p.explicit + "/" + p.headings + " (+" + needHere + " for " + targetPct + "%)",
        detail: p.derived + " derived-only headings; " + (p.a2 > 0 ? (p.a2 + " latent slug collision(s) flagged.") : "0 latent collisions.")
      });
    });
    H.laws.forEach(function (l) {
      allRows.push({
        group: "laws",
        provenance: "W341 Rule",
        name: l.code + " " + l.name,
        verdict: l.kind + " (" + l.report_count.toLocaleString() + " report)",
        metric: l.code,
        detail: l.rule
      });
    });
    H.synthetic_probes.forEach(function (pr) {
      allRows.push({
        group: "probes",
        provenance: pr.code === "PF-61" ? "PF-61 Dogfood" : "Synthetic Probe",
        name: pr.code + " " + pr.name,
        verdict: pr.code === "PF-61" ? "pass (100% explicit)" : "contract probe",
        metric: pr.code,
        detail: pr.detail
      });
    });

    var filtered = allRows.filter(function (r) {
      if (state.w341Filter !== "all" && r.group !== state.w341Filter) {
        return false;
      }
      return matchesQuery([r.provenance, r.name, r.verdict, r.metric, r.detail], state.w341Search);
    });
    exportRows["heading-anchor-space-lab"] = filtered;

    var tbody = document.getElementById("w341-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "lfp-empty", "No W341 heading-anchor rows match the active filter and search query.");
      td.setAttribute("colspan", "5");
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    filtered.forEach(function (r) {
      var tone = r.verdict.indexOf("A2") !== -1 ? "lfp-tone-warn" :
        (r.verdict.indexOf("pass") !== -1 || r.verdict.indexOf("(0 ") !== -1 ? "lfp-tone-ok" : "lfp-tone-info");
      appendTableRow(tbody, [r.provenance, r.name, r.verdict, r.metric, r.detail], 2, tone);
    });
  }

  /* =========================================================================
     Tabs, Filters, Sliders & Formula-Safe CSV / JSON Export
     ========================================================================= */
  function activateTab(tabId, moveFocus) {
    state.activeTab = tabId;
    var tabs = Array.prototype.slice.call(document.querySelectorAll('.lfp-tab[role="tab"]'));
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
    var tabs = Array.prototype.slice.call(document.querySelectorAll('.lfp-tab[role="tab"]'));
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
      "landmark-roles-unique-lab": "w202-status",
      "font-preload-parity-lab": "w203-status",
      "og-asset-parity-lab": "w204-status",
      "print-css-coverage-lab": "w340-status",
      "heading-anchor-space-lab": "w341-status"
    };
    var buttons = Array.prototype.slice.call(document.querySelectorAll("[data-export][data-lab]"));
    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var fmt = btn.getAttribute("data-export");
        var lab = btn.getAttribute("data-lab");
        var rows = exportRows[lab] || [];
        var statusId = statusMap[lab] || "w202-status";
        if (fmt === "csv") {
          var header = ["provenance", "item", "verdict", "metric", "detail"].map(safeCsvCell).join(",");
          var lines = rows.map(function (r) {
            return [r.provenance, r.name, r.verdict, r.metric, r.detail].map(safeCsvCell).join(",");
          });
          downloadBlob("pf61-" + lab + ".csv", [header].concat(lines).join("\n") + "\n", "text/csv;charset=utf-8");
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
          downloadBlob("pf61-" + lab + ".json", JSON.stringify(payload, null, 2) + "\n", "application/json;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " JSON rows.");
        }
      });
    });
  }

  function init() {
    wireTabs();
    wireExports();

    renderCliDeck("w202-cli-deck", "landmark-roles-unique-lab", "w202-status");
    renderCliDeck("w203-cli-deck", "font-preload-parity-lab", "w203-status");
    renderCliDeck("w204-cli-deck", "og-asset-parity-lab", "w204-status");
    renderCliDeck("w340-cli-deck", "print-css-coverage-lab", "w340-status");
    renderCliDeck("w341-cli-deck", "heading-anchor-space-lab", "w341-status");

    wireChips("data-w202-filter", function (v) { state.w202Filter = v; }, renderW202View);
    wireChips("data-w203-filter", function (v) { state.w203Filter = v; }, renderW203View);
    wireChips("data-w204-filter", function (v) { state.w204Filter = v; }, renderW204View);
    wireChips("data-w340-filter", function (v) { state.w340Filter = v; }, renderW340View);
    wireChips("data-w341-filter", function (v) { state.w341Filter = v; }, renderW341View);

    var s202 = document.getElementById("w202-search");
    if (s202) {
      s202.addEventListener("input", function () {
        state.w202Search = s202.value || "";
        renderW202View();
      });
    }
    var sl202 = document.getElementById("w202-min-slider");
    if (sl202) {
      sl202.addEventListener("input", function () {
        state.w202MinLandmarks = Number(sl202.value) || 10;
        renderW202View();
      });
    }

    var s203 = document.getElementById("w203-search");
    if (s203) {
      s203.addEventListener("input", function () {
        state.w203Search = s203.value || "";
        renderW203View();
      });
    }
    var sl203 = document.getElementById("w203-unicode-slider");
    if (sl203) {
      sl203.addEventListener("input", function () {
        state.w203SubsetBStart = Number(sl203.value) || 128;
        renderW203View();
      });
    }

    var s204 = document.getElementById("w204-search");
    if (s204) {
      s204.addEventListener("input", function () {
        state.w204Search = s204.value || "";
        renderW204View();
      });
    }
    var sl204 = document.getElementById("w204-adopt-slider");
    if (sl204) {
      sl204.addEventListener("input", function () {
        state.w204AdoptCount = Number(sl204.value) || 0;
        renderW204View();
      });
    }

    var s340 = document.getElementById("w340-search");
    if (s340) {
      s340.addEventListener("input", function () {
        state.w340Search = s340.value || "";
        renderW340View();
      });
    }
    var sl340 = document.getElementById("w340-fix-slider");
    if (sl340) {
      sl340.addEventListener("input", function () {
        state.w340FixCount = Number(sl340.value) || 0;
        renderW340View();
      });
    }

    var s341 = document.getElementById("w341-search");
    if (s341) {
      s341.addEventListener("input", function () {
        state.w341Search = s341.value || "";
        renderW341View();
      });
    }
    var sl341 = document.getElementById("w341-target-slider");
    if (sl341) {
      sl341.addEventListener("input", function () {
        state.w341TargetPct = Number(sl341.value) || 25;
        renderW341View();
      });
    }

    renderW202View();
    renderW203View();
    renderW204View();
    renderW340View();
    renderW341View();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
